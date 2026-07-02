"""
Facebook API Settings Sub-Page
"""

import threading
import webbrowser
import customtkinter as ctk
from tkinter import messagebox

from pages.settings.base_dialog import BaseSettingsSubPage


class FacebookAPISettingsSubPage(BaseSettingsSubPage):
    """Sub-page for configuring Facebook app credentials and OAuth."""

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

        self.status_badge = ctk.CTkLabel(header_frame, text="Not connected",
            text_color="gray", font=ctk.CTkFont(size=11))
        self.status_badge.pack(side="right")

        # App credentials section
        cred_section = ctk.CTkFrame(self.content, fg_color=("gray90", "gray17"), corner_radius=10)
        cred_section.pack(fill="x", pady=(0, 15))

        ctk.CTkLabel(cred_section, text="App Credentials",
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
        self.app_secret_entry.pack(fill="x")

        ctk.CTkButton(cred_frame, text="💾 Save Credentials", height=38,
            fg_color="#27ae60", hover_color="#229954",
            command=self.save_credentials).pack(fill="x", pady=(12, 0))

        # Connection status section
        status_section = ctk.CTkFrame(self.content, fg_color=("gray90", "gray17"), corner_radius=10)
        status_section.pack(fill="x", pady=(0, 15))

        ctk.CTkLabel(status_section, text="Connection Status",
            font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=15, pady=(15, 10))

        status_frame = ctk.CTkFrame(status_section, fg_color="transparent")
        status_frame.pack(fill="x", padx=15, pady=(0, 15))

        self.status_label = ctk.CTkLabel(status_frame, text="Checking...",
            font=ctk.CTkFont(size=12), text_color="gray")
        self.status_label.pack(anchor="w")

        self.page_label = ctk.CTkLabel(status_frame, text="",
            font=ctk.CTkFont(size=11), text_color="gray")
        self.page_label.pack(anchor="w", pady=(5, 0))

        # Page selector (shown when connected)
        self.page_frame = ctk.CTkFrame(status_section, fg_color="transparent")
        self.page_frame.pack(fill="x", padx=15, pady=(0, 5))
        ctk.CTkLabel(self.page_frame, text="Active Page:").pack(side="left")
        self.page_menu = ctk.CTkOptionMenu(self.page_frame, values=["-"], height=32,
            command=self.on_page_change)
        self.page_menu.pack(side="left", fill="x", expand=True, padx=(8, 0))

        # Connect / Disconnect
        btn_frame = ctk.CTkFrame(self.content, fg_color="transparent")
        btn_frame.pack(fill="x", pady=(0, 15))

        self.connect_btn = ctk.CTkButton(btn_frame, text="Connect Facebook", height=40,
            fg_color=("#1877F2", "#1877F2"), hover_color=("#155BB0", "#1258A8"),
            command=self.connect_facebook)
        self.connect_btn.pack(fill="x", pady=(0, 10))

        self.disconnect_btn = ctk.CTkButton(btn_frame, text="Disconnect", height=35,
            fg_color="gray", hover_color="#c0392b", command=self.disconnect_facebook)
        self.disconnect_btn.pack(fill="x")
        self.disconnect_btn.pack_forget()

        # Setup instructions
        info_section = ctk.CTkFrame(self.content, fg_color=("gray90", "gray17"), corner_radius=10)
        info_section.pack(fill="x", pady=(0, 15))

        ctk.CTkLabel(info_section, text="Setup Instructions",
            font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=15, pady=(15, 10))

        info_text = """1. Create an app at Meta for Developers
2. Add product: Facebook Login
3. Set OAuth redirect URI:
   http://localhost:8085/
4. Enable Page permissions:
   pages_show_list, pages_manage_posts,
   pages_read_engagement, pages_manage_engagement,
   publish_video
5. Copy App ID & App Secret here, then Connect."""

        ctk.CTkLabel(info_section, text=info_text, justify="left", anchor="w",
            font=ctk.CTkFont(size=11), text_color="gray", wraplength=460).pack(
            anchor="w", padx=15, pady=(0, 15))

        ctk.CTkButton(info_section, text="Open Meta for Developers", height=38,
            fg_color="gray", hover_color=("gray70", "gray30"),
            command=lambda: webbrowser.open("https://developers.facebook.com/apps/")).pack(
            fill="x", padx=15, pady=(0, 15))

    def load_config(self):
        if hasattr(self.config, 'config'):
            config_dict = self.config.config
        else:
            config_dict = self.config

        fb = config_dict.get("facebook", {}) or {}
        if fb.get("app_id"):
            self.app_id_entry.delete(0, "end")
            self.app_id_entry.insert(0, fb["app_id"])
        if fb.get("app_secret"):
            self.app_secret_entry.delete(0, "end")
            self.app_secret_entry.insert(0, fb["app_secret"])

    def save_credentials(self):
        app_id = self.app_id_entry.get().strip()
        app_secret = self.app_secret_entry.get().strip()

        if hasattr(self.config, 'config'):
            config_dict = self.config.config
        else:
            config_dict = self.config

        fb = config_dict.get("facebook", {}) or {}
        fb["app_id"] = app_id
        fb["app_secret"] = app_secret
        config_dict["facebook"] = fb

        if self.on_save_callback:
            self.on_save_callback(config_dict)

        if app_id and app_secret:
            self.status_badge.configure(text="Credentials saved", text_color="green")
            self.connect_btn.configure(state="normal")
        else:
            self.connect_btn.configure(state="disabled")
        messagebox.showinfo("Saved", "Facebook app credentials saved.")

    # --------------------------------------------------------------- status
    def check_status(self):
        def do_check():
            try:
                from facebook_uploader import FacebookUploader
                self.fb_uploader = FacebookUploader()

                if not self.fb_uploader.is_configured():
                    self.after(0, lambda: self._update_status("not_configured"))
                    return

                if self.fb_uploader.is_authenticated():
                    page = self.fb_uploader.get_cached_page()
                    pages = (self.fb_uploader.token or {}).get("pages", [])
                    self.after(0, lambda p=page, ps=pages: self._update_status("connected", p, ps))
                else:
                    self.after(0, lambda: self._update_status("not_connected"))
            except ImportError:
                self.after(0, lambda: self._update_status("module_error"))
            except Exception as e:
                self.after(0, lambda err=str(e): self._update_status("error", error=err))

        threading.Thread(target=do_check, daemon=True).start()

    def _update_status(self, status, page=None, pages=None, error=None):
        if status == "connected" and page:
            self.status_badge.configure(text=f"Connected: {page.get('name', '')}",
                                        text_color="green")
            self.status_label.configure(text="Connected", text_color="green")
            self.page_label.configure(text=f"Page: {page.get('name', '')}")
            self.connect_btn.pack_forget()
            self.disconnect_btn.pack(fill="x")
            # Populate page selector
            if pages:
                names = [p.get("name", "Page") for p in pages]
                self.page_menu.configure(values=names)
                self.page_menu.set(page.get("name", names[0] if names else "-"))
                self._pages = pages
        elif status == "not_configured":
            self.status_badge.configure(text="Not configured", text_color="orange")
            self.status_label.configure(text="Enter App ID & App Secret, then save",
                                        text_color="orange")
            self.connect_btn.configure(state="disabled")
            self.disconnect_btn.pack_forget()
        elif status == "not_connected":
            self.status_badge.configure(text="Not connected", text_color="gray")
            self.status_label.configure(text="Not connected", text_color="gray")
            self.page_label.configure(text="Click 'Connect Facebook' to authorize")
            self.connect_btn.configure(state="normal")
            self.disconnect_btn.pack_forget()
        elif status == "module_error":
            self.status_badge.configure(text="Module error", text_color="orange")
            self.status_label.configure(text="requests library not available", text_color="orange")
            self.connect_btn.configure(state="disabled")
        else:
            self.status_badge.configure(text="Error", text_color="red")
            self.status_label.configure(text="Error", text_color="red")
            self.page_label.configure(text=error[:50] if error else "Unknown error")
            self.connect_btn.configure(state="disabled")

    def on_page_change(self, selected_name):
        pages = getattr(self, "_pages", None)
        if not pages:
            return
        match = next((p for p in pages if p.get("name") == selected_name), None)
        if not match:
            return
        try:
            if not self.fb_uploader:
                from facebook_uploader import FacebookUploader
                self.fb_uploader = FacebookUploader()
            self.fb_uploader.select_page(match["id"])
            # Persist page_id to config too
            if hasattr(self.config, 'config'):
                config_dict = self.config.config
            else:
                config_dict = self.config
            config_dict.setdefault("facebook", {})["page_id"] = match["id"]
            if self.on_save_callback:
                self.on_save_callback(config_dict)
            self.page_label.configure(text=f"Page: {match.get('name', '')}")
        except Exception as e:
            messagebox.showerror("Error", f"Could not switch page:\n{str(e)}")

    # ---------------------------------------------------------------- auth
    def connect_facebook(self):
        # Persist latest credentials before OAuth
        self.save_credentials_silent()
        self.connect_btn.configure(state="disabled", text="Connecting...")

        def do_connect():
            try:
                if not self.fb_uploader:
                    from facebook_uploader import FacebookUploader
                    self.fb_uploader = FacebookUploader()
                self.fb_uploader.fb_config = self._read_config()
                self.fb_uploader.app_id = self.fb_uploader.fb_config.get("app_id", "")
                self.fb_uploader.app_secret = self.fb_uploader.fb_config.get("app_secret", "")
                self.fb_uploader.authenticate(callback=self._on_auth_callback)
            except Exception as e:
                self.after(0, lambda err=str(e): self._on_connect_error(err))

        threading.Thread(target=do_connect, daemon=True).start()

    def save_credentials_silent(self):
        app_id = self.app_id_entry.get().strip()
        app_secret = self.app_secret_entry.get().strip()
        if hasattr(self.config, 'config'):
            config_dict = self.config.config
        else:
            config_dict = self.config
        fb = config_dict.get("facebook", {}) or {}
        fb["app_id"] = app_id
        fb["app_secret"] = app_secret
        config_dict["facebook"] = fb
        if self.on_save_callback:
            self.on_save_callback(config_dict)

    def _read_config(self):
        if hasattr(self.config, 'config'):
            return self.config.config
        return self.config

    def _on_auth_callback(self, success, data):
        if success:
            self.after(0, lambda d=data: self._on_connect_success(d))
        else:
            self.after(0, lambda err=str(data): self._on_connect_error(err))

    def _on_connect_success(self, token_data):
        self.connect_btn.configure(text="Connect Facebook")
        page = {
            "name": token_data.get("page_name", "Facebook Page"),
            "id": token_data.get("page_id", ""),
        }
        pages = token_data.get("pages", [])
        self._update_status("connected", page, pages)
        messagebox.showinfo("Success", f"Connected to Facebook Page: {page.get('name', '')}")

    def _on_connect_error(self, error):
        self.connect_btn.configure(state="normal", text="Connect Facebook")
        self.status_label.configure(text="Connection failed", text_color="red")
        messagebox.showerror("Error", f"Failed to connect:\n{error}")

    def disconnect_facebook(self):
        if not messagebox.askyesno("Disconnect", "Disconnect Facebook account?"):
            return
        try:
            if self.fb_uploader:
                self.fb_uploader.disconnect()
            self._update_status("not_connected")
            self.connect_btn.pack(fill="x", pady=(0, 10))
            messagebox.showinfo("Success", "Facebook account disconnected")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to disconnect:\n{str(e)}")
