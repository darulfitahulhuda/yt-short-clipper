"""
Facebook API Settings Sub-Page

Dynamic UI: editable Page ID + Page Token fields that the user can change and
test live (no .env or OAuth required). A "Test Connection" runs three Graph API
checks — token identity, page access, and upload permissions — and shows the
result. Verified tokens are saved to config.json so uploads work immediately.
"""

import threading
import webbrowser
import customtkinter as ctk
from tkinter import messagebox

from pages.settings.base_dialog import BaseSettingsSubPage


class FacebookAPISettingsSubPage(BaseSettingsSubPage):
    """Sub-page for configuring Facebook Page token / OAuth."""

    def __init__(self, parent, config, on_save_callback, on_back_callback):
        self.config = config
        self.on_save_callback = on_save_callback
        self.fb_uploader = None

        super().__init__(parent, "Facebook API Settings", on_back_callback)

        self.create_content()
        self.load_config()
        self.check_status()

    def create_content(self):
        # Header
        header_frame = ctk.CTkFrame(self.content, fg_color="transparent")
        header_frame.pack(fill="x", pady=(0, 15))

        ctk.CTkLabel(header_frame, text="Facebook",
            font=ctk.CTkFont(size=16, weight="bold")).pack(side="left")

        self.status_badge = ctk.CTkLabel(header_frame, text="Checking...",
            text_color="gray", font=ctk.CTkFont(size=11))
        self.status_badge.pack(side="right")

        # ---- Page Token section (primary, dynamic) ----
        tok_section = ctk.CTkFrame(self.content, fg_color=("gray90", "gray17"), corner_radius=10)
        tok_section.pack(fill="x", pady=(0, 15))

        ctk.CTkLabel(tok_section, text="Page Token (OAuth-free)",
            font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=15, pady=(15, 4))
        ctk.CTkLabel(tok_section,
            text="Paste a Page access token to upload without OAuth.\n"
                 "Page ID is optional — auto-detected from the token.",
            font=ctk.CTkFont(size=11), text_color="gray", justify="left"
            ).pack(anchor="w", padx=15, pady=(0, 10))

        tok_frame = ctk.CTkFrame(tok_section, fg_color="transparent")
        tok_frame.pack(fill="x", padx=15, pady=(0, 15))

        ctk.CTkLabel(tok_frame, text="Page ID",
            font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w")
        self.page_id_entry = ctk.CTkEntry(tok_frame, height=38,
            placeholder_text="Page ID (optional — auto-detected)")
        self.page_id_entry.pack(fill="x", pady=(2, 10))

        ctk.CTkLabel(tok_frame, text="Page Access Token",
            font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w")
        self.page_token_entry = ctk.CTkEntry(tok_frame, height=38, show="*",
            placeholder_text="FACEBOOK_PAGES_TOKEN")
        self.page_token_entry.pack(fill="x", pady=(2, 6))

        # show/hide token toggle
        self._token_visible = False
        self.toggle_token_btn = ctk.CTkButton(tok_frame, text="Show token",
            height=26, width=90, fg_color="gray", hover_color=("gray70", "gray30"),
            font=ctk.CTkFont(size=11), command=self.toggle_token_visibility)
        self.toggle_token_btn.pack(anchor="w", pady=(0, 12))

        ctk.CTkButton(tok_frame, text="🔍 Test Connection", height=38,
            fg_color="#1877F2", hover_color="#155BB0",
            command=self.test_connection).pack(fill="x", pady=(0, 8))

        ctk.CTkButton(tok_frame, text="💾 Save Token", height=38,
            fg_color="#27ae60", hover_color="#229954",
            command=self.save_page_token_ui).pack(fill="x")

        # ---- Result panel (populated after a test) ----
        self.result_section = ctk.CTkFrame(self.content, fg_color=("gray95", "gray20"), corner_radius=10)
        self.result_section.pack(fill="x", pady=(0, 15))
        ctk.CTkLabel(self.result_section, text="Test Result",
            font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=15, pady=(15, 8))
        self.result_label = ctk.CTkLabel(self.result_section, text="No test run yet.",
            font=ctk.CTkFont(size=11), text_color="gray", justify="left", anchor="w", wraplength=460)
        self.result_label.pack(anchor="w", padx=15, pady=(0, 15))

        # ---- Connection status section ----
        status_section = ctk.CTkFrame(self.content, fg_color=("gray90", "gray17"), corner_radius=10)
        status_section.pack(fill="x", pady=(0, 15))

        ctk.CTkLabel(status_section, text="Saved Connection",
            font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=15, pady=(15, 10))

        status_frame = ctk.CTkFrame(status_section, fg_color="transparent")
        status_frame.pack(fill="x", padx=15, pady=(0, 15))

        self.status_label = ctk.CTkLabel(status_frame, text="Checking...",
            font=ctk.CTkFont(size=12), text_color="gray")
        self.status_label.pack(anchor="w")

        self.page_label = ctk.CTkLabel(status_frame, text="",
            font=ctk.CTkFont(size=11), text_color="gray")
        self.page_label.pack(anchor="w", pady=(5, 0))

        self.disconnect_btn = ctk.CTkButton(status_frame, text="Disconnect / Clear",
            height=32, fg_color="gray", hover_color="#c0392b",
            command=self.disconnect_facebook)
        self.disconnect_btn.pack(anchor="w", pady=(8, 0))
        self.disconnect_btn.pack_forget()

        # ---- OAuth credentials (optional alternative) ----
        cred_section = ctk.CTkFrame(self.content, fg_color=("gray90", "gray17"), corner_radius=10)
        cred_section.pack(fill="x", pady=(0, 15))

        ctk.CTkLabel(cred_section, text="OAuth App Credentials (alternative)",
            font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=15, pady=(15, 10))

        cred_frame = ctk.CTkFrame(cred_section, fg_color="transparent")
        cred_frame.pack(fill="x", padx=15, pady=(0, 15))

        ctk.CTkLabel(cred_frame, text="App ID",
            font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w")
        self.app_id_entry = ctk.CTkEntry(cred_frame, height=38,
            placeholder_text="Your Meta App ID")
        self.app_id_entry.pack(fill="x", pady=(2, 10))

        ctk.CTkLabel(cred_frame, text="App Secret",
            font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w")
        self.app_secret_entry = ctk.CTkEntry(cred_frame, height=38, show="*",
            placeholder_text="Your Meta App Secret")
        self.app_secret_entry.pack(fill="x", pady=(2, 10))

        ctk.CTkButton(cred_frame, text="💾 Save Credentials", height=38,
            fg_color="#27ae60", hover_color="#229954",
            command=self.save_credentials).pack(fill="x", pady=(0, 8))

        self.connect_btn = ctk.CTkButton(cred_frame, text="Connect Facebook (OAuth)", height=38,
            fg_color=("#1877F2", "#1877F2"), hover_color=("#155BB0", "#1258A8"),
            command=self.connect_facebook)
        self.connect_btn.pack(fill="x")

        # ---- Setup instructions ----
        info_section = ctk.CTkFrame(self.content, fg_color=("gray90", "gray17"), corner_radius=10)
        info_section.pack(fill="x", pady=(0, 15))

        ctk.CTkLabel(info_section, text="How to get a Page Token",
            font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=15, pady=(15, 10))

        info_text = """Easiest way (no OAuth):
1. Go to Graph API Explorer → select your Page
2. Generate a Page Access Token with permissions:
   publish_video, pages_manage_posts,
   pages_manage_engagement, pages_read_engagement
3. Paste it in "Page Access Token" above, then Test.

Page ID is optional — if you leave it blank the token's
own Page is detected automatically."""

        ctk.CTkLabel(info_section, text=info_text, justify="left", anchor="w",
            font=ctk.CTkFont(size=11), text_color="gray", wraplength=460).pack(
            anchor="w", padx=15, pady=(0, 15))

        ctk.CTkButton(info_section, text="Open Graph API Explorer", height=38,
            fg_color="gray", hover_color=("gray70", "gray30"),
            command=lambda: webbrowser.open(
                "https://developers.facebook.com/tools/explorer/")).pack(
            fill="x", padx=15, pady=(0, 15))

    def toggle_token_visibility(self):
        self._token_visible = not self._token_visible
        self.page_token_entry.configure(show="" if self._token_visible else "*")
        self.toggle_token_btn.configure(text="Hide token" if self._token_visible else "Show token")

    def load_config(self):
        config_dict = self._config_dict()
        fb = config_dict.get("facebook", {}) or {}

        # Pre-fill page token fields from config.json OR env
        try:
            from facebook_uploader import FacebookUploader
            up = FacebookUploader()
        except Exception:
            up = None

        page_id = fb.get("page_id", "")
        page_token = fb.get("page_access_token", "")
        # Env fallbacks (don't override config)
        if up:
            if not page_token and up.env.get("page_access_token"):
                page_token = up.env["page_access_token"]
            if not page_id and up.env.get("page_id"):
                page_id = up.env["page_id"]

        if page_id:
            self.page_id_entry.insert(0, page_id)
        if page_token:
            self.page_token_entry.insert(0, page_token)

        if fb.get("app_id"):
            self.app_id_entry.insert(0, fb["app_id"])
        if fb.get("app_secret"):
            self.app_secret_entry.insert(0, fb["app_secret"])

    def _config_dict(self):
        if hasattr(self.config, 'config'):
            return self.config.config
        return self.config

    def save_credentials(self):
        app_id = self.app_id_entry.get().strip()
        app_secret = self.app_secret_entry.get().strip()
        config_dict = self._config_dict()
        fb = config_dict.get("facebook", {}) or {}
        fb["app_id"] = app_id
        fb["app_secret"] = app_secret
        config_dict["facebook"] = fb
        if self.on_save_callback:
            self.on_save_callback(config_dict)
        messagebox.showinfo("Saved", "Facebook app credentials saved.")

    # --------------------------------------------------------------- status
    def check_status(self):
        """Non-blocking: report whether a saved token (config/env) exists."""
        def do_check():
            try:
                from facebook_uploader import FacebookUploader
                self.fb_uploader = FacebookUploader()
            except ImportError:
                self.after(0, lambda: self._update_status("module_error"))
                return
            except Exception as e:
                self.after(0, lambda err=str(e): self._update_status("error", error=err))
                return

            if self.fb_uploader._active_page_creds():
                page = self.fb_uploader.get_cached_page()
                self.after(0, lambda p=page: self._update_status("connected", p))
            elif self.fb_uploader.is_configured():
                self.after(0, lambda: self._update_status("not_connected"))
            else:
                self.after(0, lambda: self._update_status("not_configured"))

        threading.Thread(target=do_check, daemon=True).start()

    def _update_status(self, status, page=None, error=None):
        if status == "connected" and page:
            src = "(config)" if self.fb_uploader and not self.fb_uploader.env.get("page_access_token") else "(env)"
            self.status_badge.configure(text=f"Connected {src}", text_color="green")
            self.status_label.configure(text="Page token saved", text_color="green")
            self.page_label.configure(
                text=f"Page: {page.get('name', 'unknown')} ({page.get('id', '')})")
            self.disconnect_btn.pack(anchor="w", pady=(8, 0))
        elif status == "not_connected":
            self.status_badge.configure(text="Not connected", text_color="gray")
            self.status_label.configure(text="OAuth creds present but not connected", text_color="gray")
            self.page_label.configure(text="")
            self.disconnect_btn.pack_forget()
        elif status == "not_configured":
            self.status_badge.configure(text="Not configured", text_color="orange")
            self.status_label.configure(text="Enter a Page token or App credentials above", text_color="orange")
            self.page_label.configure(text="")
            self.disconnect_btn.pack_forget()
        elif status == "module_error":
            self.status_badge.configure(text="Module error", text_color="orange")
            self.status_label.configure(text="requests library not available", text_color="orange")
        else:
            self.status_badge.configure(text="Error", text_color="red")
            self.status_label.configure(text="Error", text_color="red")
            self.page_label.configure(text=error[:60] if error else "Unknown error")

    # --------------------------------------------------------------- test
    def test_connection(self):
        page_id = self.page_id_entry.get().strip()
        page_token = self.page_token_entry.get().strip()
        if not page_token:
            messagebox.showwarning("Missing token", "Please enter a Page Access Token first.")
            return

        self.result_label.configure(text="Testing...", text_color="gray")

        def do_test():
            try:
                from facebook_uploader import FacebookUploader
                up = FacebookUploader()
                result = up.verify_token(page_token, page_id)
                self._last_result = result
                self.after(0, lambda r=result: self._show_result(r, page_id))
            except Exception as e:
                self.after(0, lambda e=str(e): self._show_result(
                    {"success": False, "error": str(e)}, page_id))

        threading.Thread(target=do_test, daemon=True).start()

    def _show_result(self, r, requested_id):
        if not r.get("success"):
            self.result_label.configure(
                text=f"❌ FAILED\n{r.get('error', 'Unknown error')}",
                text_color="red")
            return

        lines = ["✅ Token valid"]
        ti = r.get("token_identity") or {}
        lines.append(f"Token resolves to: {ti.get('name', '?')} ({ti.get('id', '?')})")
        lines.append(f"Page: {r.get('page_name', '?')} ({r.get('page_id', '?')})")
        perms = r.get("permissions") or []
        lines.append(f"Permissions: {', '.join(perms) if perms else 'none'}")
        lines.append(f"Can upload: {'Yes' if r.get('can_upload') else 'NO'}")
        if r.get("warnings"):
            lines.append("⚠ " + " | ".join(r["warnings"]))

        color = "green" if r.get("can_upload") and not r.get("warnings") else "orange"
        self.result_label.configure(text="\n".join(lines), text_color=color)

        # Auto-fill page id/name if blank or different
        if not self.page_id_entry.get().strip():
            self.page_id_entry.insert(0, r.get("page_id", ""))

        messagebox.showinfo(
            "Test Result",
            f"Page: {r.get('page_name', '?')}\n"
            f"Can upload: {'Yes' if r.get('can_upload') else 'NO'}"
            + ("\n\nIssues:\n" + "\n".join(r["warnings"]) if r.get("warnings") else ""))

    # --------------------------------------------------------------- save
    def save_page_token_ui(self):
        page_id = self.page_id_entry.get().strip()
        page_token = self.page_token_entry.get().strip()
        if not page_token:
            messagebox.showwarning("Missing token", "Please enter a Page Access Token.")
            return

        def do_save():
            try:
                from facebook_uploader import FacebookUploader
                up = FacebookUploader()
                # Verify first so we store the correct id/name
                r = up.verify_token(page_token, page_id)
                if not r.get("success"):
                    self.after(0, lambda: messagebox.showerror(
                        "Token invalid", r.get("error", "Verification failed")))
                    return
                ok = up.save_page_token(
                    r.get("page_id", page_id),
                    r.get("page_name", "Facebook Page"),
                    page_token)
                # Also persist into the live config dict
                config_dict = self._config_dict()
                fb = config_dict.setdefault("facebook", {})
                fb["page_id"] = r.get("page_id", page_id)
                fb["page_name"] = r.get("page_name", "Facebook Page")
                fb["page_access_token"] = page_token
                if self.on_save_callback:
                    self.on_save_callback(config_dict)
                self.after(0, lambda r=r: self._on_saved(r, ok))
            except Exception as e:
                self.after(0, lambda e=str(e): messagebox.showerror("Error", e))

        threading.Thread(target=do_save, daemon=True).start()

    def _on_saved(self, r, ok):
        self._update_status("connected", {
            "id": r.get("page_id", ""),
            "name": r.get("page_name", "Facebook Page"),
        })
        messagebox.showinfo(
            "Saved",
            f"Saved Page token for: {r.get('page_name', '?')}\n"
            f"Uploads will now use this token.")

    # ---------------------------------------------------------------- auth
    def connect_facebook(self):
        self.save_credentials_silent()
        self.connect_btn.configure(state="disabled", text="Connecting...")

        def do_connect():
            try:
                if not self.fb_uploader:
                    from facebook_uploader import FacebookUploader
                    self.fb_uploader = FacebookUploader()
                self.fb_uploader.fb_config = self._config_dict().get("facebook", {})
                self.fb_uploader.app_id = self.fb_uploader.fb_config.get("app_id", "")
                self.fb_uploader.app_secret = self.fb_uploader.fb_config.get("app_secret", "")
                self.fb_uploader.authenticate(callback=self._on_auth_callback)
            except Exception as e:
                self.after(0, lambda err=str(e): self._on_connect_error(err))

        threading.Thread(target=do_connect, daemon=True).start()

    def save_credentials_silent(self):
        config_dict = self._config_dict()
        fb = config_dict.get("facebook", {}) or {}
        fb["app_id"] = self.app_id_entry.get().strip()
        fb["app_secret"] = self.app_secret_entry.get().strip()
        config_dict["facebook"] = fb
        if self.on_save_callback:
            self.on_save_callback(config_dict)

    def _on_auth_callback(self, success, data):
        if success:
            self.after(0, lambda d=data: self._on_connect_success(d))
        else:
            self.after(0, lambda err=str(data): self._on_connect_error(err))

    def _on_connect_success(self, token_data):
        self.connect_btn.configure(state="normal", text="Connect Facebook (OAuth)")
        messagebox.showinfo("Success",
            f"Connected via OAuth: {token_data.get('page_name', '')}")

    def _on_connect_error(self, error):
        self.connect_btn.configure(state="normal", text="Connect Facebook (OAuth)")
        messagebox.showerror("Error", f"Failed to connect:\n{error}")

    def disconnect_facebook(self):
        if not messagebox.askyesno("Disconnect", "Clear the saved Page token?"):
            return
        try:
            from facebook_uploader import FacebookUploader
            up = FacebookUploader()
            up.disconnect()
            self.page_id_entry.delete(0, "end")
            self.page_token_entry.delete(0, "end")
            self._update_status("not_configured")
            messagebox.showinfo("Cleared", "Saved Page token removed.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to clear:\n{str(e)}")
