"""
Facebook Uploader - Publish vertical videos as Reels to a Facebook Page.

Uses the Graph API OAuth flow (App ID + App Secret) to obtain a long-lived
user token, resolves the Page access token the user wants to post to, and
uploads the local video file using the resumable start/transfer/finish flow.

Mirrors the structure of youtube_uploader.py so the upload dialogs/settings
can follow the same pattern.
"""

import os
import sys
import json
import webbrowser
import threading
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, urlencode

import requests

GRAPH_API_VERSION = "v21.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_API_VERSION}"
VIDEO_BASE = f"https://graph-video.facebook.com/{GRAPH_API_VERSION}"

# Scopes required to publish Page Reels
FB_SCOPES = [
    "pages_show_list",
    "pages_read_engagement",
    "pages_manage_posts",
    "pages_manage_engagement",
    "publish_video",
]

# Get app directory (same convention as youtube_uploader.py)
if getattr(sys, 'frozen', False):
    APP_DIR = Path(sys.executable).parent
    BUNDLE_DIR = Path(sys._MEIPASS) if hasattr(sys, '_MEIPASS') else APP_DIR
else:
    APP_DIR = Path(__file__).parent
    BUNDLE_DIR = APP_DIR

CONFIG_FILE = APP_DIR / "config.json"
TOKEN_FILE = APP_DIR / "facebook_token.json"

DEFAULT_REDIRECT_PORT = 8085
# Chunk size for the resumable transfer phase (must match what FB expects)
CHUNK_SIZE = 4 * 1024 * 1024  # 4 MB


def _load_facebook_config() -> dict:
    """Read the 'facebook' block from config.json (app credentials + page id)."""
    try:
        if CONFIG_FILE.exists():
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data.get("facebook", {}) or {}
    except Exception:
        pass
    return {}


def _load_env_facebook() -> dict:
    """Read Page token directly from the environment (OAuth-free flow).

    Lets a user connect by setting env vars instead of running the browser
    OAuth dance. Uploading only needs a Page access token, so the minimum
    requirement is:
        FACEBOOK_PAGES_TOKEN  -> Page access token (used to publish)

    Optional:
        FACEBOOK_PAGE_ID      -> Page ID (auto-detected from token via /me
                                 if omitted or wrong)
        FACEBOOK_USER_TOKEN   -> user token (not needed for uploads)

    Returns a dict {page_access_token, page_id?, user_access_token?}. The
    page_id is resolved lazily (only when needed) via the Graph API.
    """
    try:
        from utils.env_loader import load_dotenv
        load_dotenv()
    except Exception:
        pass
    page_tok = os.environ.get("FACEBOOK_PAGES_TOKEN", "").strip()
    if not page_tok:
        return {}
    # Accept both FACEBOOK_PAGE_ID and the legacy FACEBOOK_ID
    page_id = (os.environ.get("FACEBOOK_PAGE_ID", "").strip()
               or os.environ.get("FACEBOOK_ID", "").strip())
    user_tok = os.environ.get("FACEBOOK_USER_TOKEN", "").strip()
    data = {
        "page_access_token": page_tok,
        "user_access_token": user_tok or page_tok,
    }
    if page_id:
        data["page_id"] = page_id
    return data


class FacebookUploader:
    """Handle Facebook OAuth, Page resolution, and Reel uploads."""

    def __init__(self, status_callback=None):
        self.status_callback = status_callback or (lambda msg: print(msg))
        self.fb_config = _load_facebook_config()
        self.app_id = self.fb_config.get("app_id", "")
        self.app_secret = self.fb_config.get("app_secret", "")
        self.env = _load_env_facebook()  # OAuth-free connection (FACEBOOK_* env)
        self._env_page_name = None
        # Page token stored in config.json (set via UI). Used as fallback when
        # no env token is present.
        self._config_page_token = (self.fb_config.get("page_access_token", "") or "").strip()
        self._config_page_id = (self.fb_config.get("page_id", "") or "").strip()
        self.token = None  # populated by is_authenticated()

    def _active_page_creds(self) -> dict:
        """Resolve the active Page token/id from env first, then config.json.

        Returns {token, id, source} or {} when nothing is set.
        """
        if self.env.get("page_access_token"):
            return {
                "token": self.env["page_access_token"],
                "id": self.env.get("page_id", ""),
                "source": "env",
            }
        if self._config_page_token:
            return {
                "token": self._config_page_token,
                "id": self._config_page_id,
                "source": "config",
            }
        return {}

    # ---------------------------------------------------------------- config
    def is_configured(self) -> bool:
        """Check whether app credentials or page tokens are present."""
        if self._active_page_creds():
            return True
        return bool(self.app_id and self.app_secret)

    # -------------------------------------------------------------- tokens
    def is_authenticated(self) -> bool:
        """Check whether we have a usable (non-expired) token."""
        # Page token (env or config.json) takes priority over the OAuth file.
        if self._active_page_creds():
            if not isinstance(self.token, dict):
                self.token = {}
            return True

        if not TOKEN_FILE.exists():
            return False
        try:
            with open(TOKEN_FILE, "r", encoding="utf-8") as f:
                self.token = json.load(f)
        except Exception:
            return False

        page_token = (self.token or {}).get("page_access_token")
        if not page_token:
            return False

        # Long-lived user tokens expire ~60 days. Page tokens derived from a
        # valid long-lived token don't expire on their own, but if the user
        # token is dead we can no longer refresh pages — re-auth needed.
        expires = (self.token or {}).get("user_token_expires_at", 0)
        if expires and expires < self._now():
            return False
        return True

    @staticmethod
    def _now():
        import time
        return int(time.time())

    def _save_token(self, data: dict):
        with open(TOKEN_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        self.token = data

    def _resolve_env_page(self) -> bool:
        """Resolve and cache the Page ID + name for the env token via /me.

        A Page access token always resolves to the Page it belongs to, so
        we can auto-detect the correct page_id even if FACEBOOK_PAGE_ID is
        wrong or omitted. Safe to call in a background thread.

        Returns True on success.
        """
        token = self.env.get("page_access_token", "")
        if not token:
            return False
        try:
            resp = requests.get(f"{GRAPH_BASE}/me",
                                params={"fields": "id,name", "access_token": token},
                                timeout=15)
            if resp.status_code == 200:
                body = resp.json()
                self.env["page_id"] = body.get("id", self.env.get("page_id", ""))
                self._env_page_name = body.get("name") or "Facebook Page"
                return True
        except Exception:
            pass
        return False

    def get_cached_page(self):
        """Return the currently selected page dict {id, name, access_token} or None.

        This is NON-BLOCKING: it uses whatever page_id/name is already cached.
        Call verify_token()/verify_env_token() (in a background thread) to
        populate the real id/name via the Graph API.
        """
        creds = self._active_page_creds()
        if creds:
            page_id = creds.get("id", "")
            name = self._env_page_name or "Facebook Page"
            page = {
                "id": page_id,
                "name": name,
                "access_token": creds["token"],
            }
            self.token = {
                "page_id": page_id,
                "page_name": name,
                "page_access_token": page["access_token"],
                "pages": [page],
            }
            return page

        if self.is_authenticated() and self.token:
            if self.token.get("page_access_token"):
                return {
                    "id": self.token.get("page_id", ""),
                    "name": self.token.get("page_name", "Facebook Page"),
                    "access_token": self.token["page_access_token"],
                }
        return None

    def verify_token(self, page_token: str, page_id: str = "") -> dict:
        """Verify a Page access token, optionally cross-checked against a page_id.

        Runs three checks so the UI can show exactly what works:
          1. /me                 -> what the token resolves to (page or user)
          2. /{page_id}          -> can this token access the requested page?
          3. /me/permissions     -> does it have publish_video (needed to upload)?

        Does NOT persist anything — call save_page_token() afterwards.

        Returns {success, page_id, page_name, token_identity, permissions,
        can_upload, warnings?, error?}.
        """
        page_token = (page_token or "").strip()
        page_id = (page_id or "").strip()
        if not page_token:
            return {"success": False, "error": "No page token provided"}

        warnings = []

        # 1) Token identity
        try:
            resp = requests.get(
                f"{GRAPH_BASE}/me",
                params={"fields": "id,name", "access_token": page_token},
                timeout=15)
            if resp.status_code != 200:
                msg = resp.json().get("error", {}).get("message", resp.text[:160])
                return {"success": False, "error": msg}
            me = resp.json()
        except Exception as e:
            return {"success": False, "error": str(e)}

        token_identity = {"id": me.get("id", ""), "name": me.get("name", "")}

        # Determine the effective page: the token's own id (page token), or the
        # explicitly requested page_id.
        resolved_page_id = page_id or token_identity["id"]

        # 2) If a page_id was given, verify the token can actually access it.
        page_name = token_identity["name"]
        if page_id:
            try:
                pr = requests.get(
                    f"{GRAPH_BASE}/{page_id}",
                    params={"fields": "id,name", "access_token": page_token},
                    timeout=15)
                if pr.status_code == 200:
                    pbody = pr.json()
                    resolved_page_id = pbody.get("id", page_id)
                    page_name = pbody.get("name", page_name)
                else:
                    # Token can't read that page id directly.
                    pmsg = pr.json().get("error", {}).get("message", pr.text[:120])
                    warnings.append(f"Cannot read page {page_id}: {pmsg}")
                    page_name = f"Page {page_id}"
            except Exception as e:
                warnings.append(f"Page lookup failed: {e}")

        # 3) Permissions — publish_video is required to upload Reels.
        permissions = []
        can_upload = False
        try:
            pr = requests.get(
                f"{GRAPH_BASE}/me/permissions",
                params={"access_token": page_token},
                timeout=15)
            if pr.status_code == 200:
                permissions = [p.get("permission")
                               for p in pr.json().get("data", [])
                               if p.get("status") == "granted"]
                can_upload = "publish_video" in permissions
        except Exception:
            pass
        if not can_upload:
            warnings.append("Missing 'publish_video' permission — upload will fail.")

        # Cache resolved values for get_cached_page()
        self._env_page_name = page_name
        self.env["page_access_token"] = page_token
        self.env["page_id"] = resolved_page_id

        result = {
            "success": True,
            "page_id": resolved_page_id,
            "page_name": page_name,
            "token_identity": token_identity,
            "permissions": permissions,
            "can_upload": can_upload,
        }
        if warnings:
            result["warnings"] = warnings
        return result

    def save_page_token(self, page_id: str, page_name: str, page_token: str) -> bool:
        """Persist a Page token to config.json (facebook block).

        This is what the UI calls after a successful Test Connection so that
        uploads can use the token without re-entering it. Returns True on
        success.
        """
        try:
            data = {}
            if CONFIG_FILE.exists():
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
            fb = data.get("facebook", {}) or {}
            fb["page_id"] = page_id
            fb["page_name"] = page_name
            fb["page_access_token"] = page_token
            # Clear OAuth app creds if empty? No — keep them for OAuth users.
            data["facebook"] = fb
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            # Update in-memory state so subsequent uploads use the new token.
            self.fb_config = _load_facebook_config()
            self._config_page_token = page_token
            self._config_page_id = page_id
            return True
        except Exception:
            return False

    def verify_env_token(self) -> dict:
        """Verify the env-provided Page token and resolve page details.

        Returns {success, page_id?, page_name?, error?}. Safe to call in a
        background thread (used by the UI status check).
        """
        if not self.env.get("page_access_token"):
            return {"success": False, "error": "No FACEBOOK_PAGES_TOKEN set"}
        ok = self._resolve_env_page()
        if not ok:
            return {"success": False,
                    "error": "Token is invalid, expired, or not a Page access token"}
        return {
            "success": True,
            "page_id": self.env.get("page_id", ""),
            "page_name": self._env_page_name or "Facebook Page",
        }

    # ----------------------------------------------------------------- oauth
    def authenticate(self, callback=None):
        """Run the OAuth flow (opens browser) and store a long-lived token.

        Resolves the list of Pages the user manages and, if a page_id was
        preconfigured, picks that one automatically; otherwise the caller/UI
        can select a page via select_page().
        """
        if not self.is_configured():
            raise Exception("Facebook app_id/app_secret not configured. "
                            "Set them in Settings → Facebook API.")

        try:
            code = self._run_oauth_server()
            if not code:
                raise Exception("No authorization code returned by Facebook.")

            # Exchange code -> short-lived user token
            short_token = self._exchange_code_for_token(code)
            # Exchange -> long-lived user token
            long_token, expires_in = self._exchange_long_lived(short_token)
            pages = self._list_pages(long_token)
            if not pages:
                raise Exception("No Facebook Pages found. Create a Page in "
                                "Facebook and ensure you have a Page role.")

            token_data = {
                "user_access_token": long_token,
                "user_token_expires_at": self._now() + expires_in,
                "pages": pages,
            }

            # Auto-select configured page if present
            configured_page_id = self.fb_config.get("page_id")
            chosen = next((p for p in pages if p["id"] == configured_page_id), None)
            if chosen:
                token_data.update(self._page_fields(chosen))
            else:
                token_data.update(self._page_fields(pages[0]))

            self._save_token(token_data)

            if callback:
                callback(True, token_data)
            return True
        except Exception as e:
            if callback:
                callback(False, str(e))
            raise

    def select_page(self, page_id: str):
        """Switch the active Page and persist the choice."""
        if not self.is_authenticated():
            raise Exception("Not authenticated.")
        pages = self.token.get("pages", [])
        chosen = next((p for p in pages if p["id"] == page_id), None)
        if not chosen:
            # OAuth-free path: pages list may be empty; if the requested id
            # matches the active credentials, accept it directly.
            creds = self._active_page_creds()
            if creds and creds.get("token") and page_id in ("", creds.get("id", "")):
                chosen = {
                    "id": creds.get("id", page_id) or page_id,
                    "name": self._env_page_name or "Facebook Page",
                    "access_token": creds["token"],
                }
        if not chosen:
            raise Exception("Selected Page not found. Reconnect Facebook.")
        self.token.update(self._page_fields(chosen))
        self._save_token(self.token)
        return chosen

    @staticmethod
    def _page_fields(page: dict) -> dict:
        return {
            "page_id": page["id"],
            "page_name": page.get("name", "Facebook Page"),
            "page_access_token": page["access_token"],
        }

    def _run_oauth_server(self) -> str:
        """Start a local HTTP server to receive the OAuth redirect, return the code."""
        port = self.fb_config.get("redirect_port") or DEFAULT_REDIRECT_PORT
        redirect_uri = f"http://localhost:{port}/"
        auth_url = (
            f"https://www.facebook.com/{GRAPH_API_VERSION}/dialog/oauth?"
            + urlencode({
                "client_id": self.app_id,
                "redirect_uri": redirect_uri,
                "scope": ",".join(FB_SCOPES),
                "response_type": "code",
                "auth_type": "rerequest",
            })
        )

        webbrowser.open(auth_url)
        self.status_callback("Waiting for Facebook login in your browser...")

        code_holder = {}

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                qs = parse_qs(urlparse(self.path).query)
                if "code" in qs:
                    code_holder["code"] = qs["code"][0]
                    self.send_response(200)
                    self.send_header("Content-type", "text/html")
                    self.end_headers()
                    self.wfile.write(
                        b"<html><body style='font-family:sans-serif;text-align:center;"
                        b"padding-top:60px'><h2>&#9989; Facebook connected!</h2>"
                        b"<p>You can close this tab and return to the app.</p>"
                        b"</body></html>")
                elif "error" in qs:
                    code_holder["error"] = qs.get("error", ["unknown"])[0]
                    self.send_response(400)
                    self.end_headers()
                    self.wfile.write(b"<h2>Authorization failed.</h2>")
                else:
                    self.send_response(404)
                    self.end_headers()

            def log_message(self, *args):
                pass

        # Try a few ports if the configured one is busy
        ports_to_try = [port, 8085, 8095, 9005, 0]
        last_error = None
        for p in ports_to_try:
            try:
                server = HTTPServer(("127.0.0.1", p), Handler)
                redirect_uri = f"http://localhost:{p}/"
                # Reopen the browser with the corrected port only if it changed
                if p != port:
                    auth_url = (
                        f"https://www.facebook.com/{GRAPH_API_VERSION}/dialog/oauth?"
                        + urlencode({
                            "client_id": self.app_id,
                            "redirect_uri": redirect_uri,
                            "scope": ",".join(FB_SCOPES),
                            "response_type": "code",
                            "auth_type": "rerequest",
                        })
                    )
                    webbrowser.open(auth_url)
                server.handle_request()
                server.server_close()
                if code_holder.get("code"):
                    return code_holder["code"]
                if code_holder.get("error"):
                    raise Exception(f"Facebook authorization error: {code_holder['error']}")
                break
            except OSError as e:
                last_error = e
                continue
        raise Exception(f"Could not complete Facebook OAuth. Last error: {last_error}")

    def _exchange_code_for_token(self, code: str) -> str:
        redirect_uri = f"http://localhost:{self.fb_config.get('redirect_port') or DEFAULT_REDIRECT_PORT}/"
        params = {
            "client_id": self.app_id,
            "redirect_uri": redirect_uri,
            "client_secret": self.app_secret,
            "code": code,
        }
        resp = requests.get(f"{GRAPH_BASE}/oauth/access_token", params=params, timeout=30)
        data = resp.json()
        if resp.status_code != 200 or "access_token" not in data:
            raise Exception(f"Token exchange failed: {data.get('error', {}).get('message', data)}")
        return data["access_token"]

    def _exchange_long_lived(self, short_token: str):
        params = {
            "grant_type": "fb_exchange_token",
            "client_id": self.app_id,
            "client_secret": self.app_secret,
            "fb_exchange_token": short_token,
        }
        resp = requests.get(f"{GRAPH_BASE}/oauth/access_token", params=params, timeout=30)
        data = resp.json()
        if resp.status_code != 200 or "access_token" not in data:
            raise Exception(f"Long-lived token exchange failed: "
                            f"{data.get('error', {}).get('message', data)}")
        return data["access_token"], int(data.get("expires_in", 5184000))

    def _list_pages(self, user_token: str):
        resp = requests.get(
            f"{GRAPH_BASE}/me/accounts",
            params={"access_token": user_token,
                    "fields": "id,name,access_token"},
            timeout=30,
        )
        data = resp.json()
        if resp.status_code != 200:
            raise Exception(f"Could not list Pages: "
                            f"{data.get('error', {}).get('message', data)}")
        return data.get("data", [])

    # ---------------------------------------------------------------- upload
    def upload_reel(
        self,
        video_path: str,
        title: str,
        description: str = "",
        progress_callback=None,
    ) -> dict:
        """Upload a local vertical video to the active Page as a Reel.

        Uses the Reels API 3-phase flow:
        1. Initialize (Start)
        2. Transfer (rupload)
        3. Publish (Finish)
        """
        page = self.get_cached_page()
        if not page:
            return {"success": False,
                    "error": "Not authenticated. Connect Facebook in Settings first."}

        if not os.path.exists(video_path):
            return {"success": False, "error": f"Video file not found: {video_path}"}

        file_size = os.path.getsize(video_path)
        page_id = page["id"]
        page_token = page["access_token"]

        try:
            self.status_callback(f"Starting Facebook upload: {title[:50]}")

            # ==========================================
            # 1) FASE START (Inisialisasi Reels)
            # ==========================================
            start_params = {
                "upload_phase": "start",
                "access_token": page_token,
            }
            # Reels menggunakan GRAPH_BASE, bukan VIDEO_BASE
            start_resp = requests.post(
                f"{GRAPH_BASE}/{page_id}/video_reels",
                data=start_params, timeout=60)
            start_data = start_resp.json()
            
            if start_resp.status_code != 200 or "upload_url" not in start_data:
                return self._api_error("Upload start failed", start_data)
            
            video_id = start_data["video_id"]
            upload_url = start_data["upload_url"]

            # ==========================================
            # 2) FASE TRANSFER (Upload File ke rupload)
            # ==========================================
            self.status_callback("Uploading video file...")
            
            # Header wajib untuk rupload.facebook.com
            headers = {
                "Authorization": f"OAuth {page_token}",
                "offset": "0",
                "file_size": str(file_size),
            }
            
            # Upload langsung sebagai raw binary payload, tanpa form-data
            with open(video_path, "rb") as f:
                t_resp = requests.post(
                    upload_url, headers=headers, data=f, timeout=600)
            
            # rupload biasanya mengembalikan HTTP 200 jika berhasil
            if t_resp.status_code != 200:
                err_data = t_resp.json() if t_resp.text else {"error": f"HTTP {t_resp.status_code}"}
                return self._api_error("Upload transfer failed", err_data)
            
            if progress_callback:
                progress_callback(100)

            # ==========================================
            # 3) FASE FINISH (Publikasi)
            # ==========================================
            self.status_callback("Publishing Reel...")
            
            # API Reels menggunakan parameter 'video_state'
            finish_params = {
                "upload_phase": "finish",
                "video_id": video_id,
                "video_state": "DRAFT",  # or "PUBLISHED" if you want to publish immediately
                "description": description, # Caption video
                "access_token": page_token,
            }
            
            finish_resp = requests.post(
                f"{GRAPH_BASE}/{page_id}/video_reels",
                data=finish_params, timeout=120)
            finish_data = finish_resp.json()
            
            if finish_resp.status_code != 200 or not finish_data.get("success"):
                return self._api_error("Upload finish failed", finish_data)

            # Link resmi Reels
            url = f"https://www.facebook.com/reel/{video_id}"
            self.status_callback(f"Facebook upload complete: {url}")
            return {"success": True, "video_id": video_id, "url": url}

        except Exception as e:
            err = f"Facebook upload error: {str(e)}"
            self.status_callback(err)
            return {"success": False, "error": err}

    @staticmethod
    def _api_error(label: str, data: dict) -> dict:
        msg = label
        err = data.get("error") if isinstance(data, dict) else None
        if isinstance(err, dict):
            msg = f"{label}: {err.get('message', err)}"
        elif isinstance(data, dict):
            msg = f"{label}: {data}"
        return {"success": False, "error": msg}

    # ------------------------------------------------------------- account
    def disconnect(self):
        """Remove saved token file and clear stored Page token from config.json."""
        if TOKEN_FILE.exists():
            TOKEN_FILE.unlink()
        # Also wipe the page token stored in config.json (set via UI)
        try:
            if CONFIG_FILE.exists():
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                fb = data.get("facebook", {}) or {}
                cleared = False
                for k in ("page_access_token", "page_id", "page_name"):
                    if k in fb:
                        del fb[k]
                        cleared = True
                if cleared:
                    data["facebook"] = fb
                    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                        json.dump(data, f, indent=2)
        except Exception:
            pass
        self._config_page_token = ""
        self._config_page_id = ""
        self.env = {}
        self._env_page_name = None
        self.token = None
