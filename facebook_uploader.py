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


class FacebookUploader:
    """Handle Facebook OAuth, Page resolution, and Reel uploads."""

    def __init__(self, status_callback=None):
        self.status_callback = status_callback or (lambda msg: print(msg))
        self.fb_config = _load_facebook_config()
        self.app_id = self.fb_config.get("app_id", "")
        self.app_secret = self.fb_config.get("app_secret", "")
        self.token = None  # populated by is_authenticated()

    # ---------------------------------------------------------------- config
    def is_configured(self) -> bool:
        """Check whether app credentials are present."""
        return bool(self.app_id and self.app_secret)

    # -------------------------------------------------------------- tokens
    def is_authenticated(self) -> bool:
        """Check whether we have a usable (non-expired) token file."""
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

    def get_cached_page(self):
        """Return the currently selected page dict {id, name, access_token} or None."""
        if self.is_authenticated() and self.token:
            if self.token.get("page_access_token"):
                return {
                    "id": self.token.get("page_id", ""),
                    "name": self.token.get("page_name", "Facebook Page"),
                    "access_token": self.token["page_access_token"],
                }
        return None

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

        Uses the resumable start/transfer/finish upload flow so large files
        are chunked reliably.

        Returns:
            dict with success, video_id, url on success; success=False + error
            otherwise.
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

            # 1) START
            start_params = {
                "upload_phase": "start",
                "file_size": str(file_size),
                "access_token": page_token,
            }
            start_resp = requests.post(
                f"{VIDEO_BASE}/{page_id}/videos",
                data=start_params, timeout=60)
            start_data = start_resp.json()
            if start_resp.status_code != 200 or "upload_session_id" not in start_data:
                return self._api_error("Upload start failed", start_data)
            session_id = start_data["upload_session_id"]
            video_id = start_data.get("video_id", "")

            # 2) TRANSFER (chunked)
            sent = 0
            with open(video_path, "rb") as f:
                while sent < file_size:
                    chunk = f.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    transfer_params = {
                        "upload_phase": "transfer",
                        "upload_session_id": session_id,
                        "start_offset": str(sent),
                        "access_token": page_token,
                    }
                    files = {"video_file_chunk": ("video.mp4", chunk, "video/mp4")}
                    t_resp = requests.post(
                        f"{VIDEO_BASE}/{page_id}/videos",
                        data=transfer_params, files=files, timeout=600)
                    t_data = t_resp.json()
                    if t_resp.status_code != 200 or "start_offset" not in t_data:
                        return self._api_error("Upload transfer failed", t_data)
                    new_offset = int(t_data["start_offset"])
                    if new_offset <= sent:
                        # No progress made — avoid infinite loop
                        return {"success": False,
                                "error": "Facebook upload stalled (no progress)."}
                    sent = new_offset
                    if progress_callback:
                        progress_callback(int(sent / file_size * 100))

            # 3) FINISH (publish + metadata)
            finish_params = {
                "upload_phase": "finish",
                "upload_session_id": session_id,
                "title": title,
                "description": description,
                "access_token": page_token,
            }
            finish_resp = requests.post(
                f"{VIDEO_BASE}/{page_id}/videos",
                data=finish_params, timeout=120)
            finish_data = finish_resp.json()
            if finish_resp.status_code != 200:
                return self._api_error("Upload finish failed", finish_data)

            video_id = finish_data.get("video_id", video_id)
            url = f"https://www.facebook.com/{page_id}/videos/{video_id}" if video_id else ""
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
        """Remove saved token file."""
        if TOKEN_FILE.exists():
            TOKEN_FILE.unlink()
        self.token = None
