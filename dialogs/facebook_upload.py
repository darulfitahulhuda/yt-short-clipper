"""
Facebook Reels upload dialog with SEO metadata generation.
"""

import sys
import json
import threading
import customtkinter as ctk
from tkinter import messagebox
from pathlib import Path
from PIL import Image


class FacebookUploadDialog(ctk.CTkToplevel):
    """Dialog for uploading a video to Facebook as a Reel with SEO metadata."""

    def __init__(self, parent, clip: dict, openai_client, model: str, temperature: float = 1.0):
        super().__init__(parent)
        self.clip = clip
        self.openai_client = openai_client
        self.model = model
        self.temperature = temperature
        self.uploading = False

        self.title("Upload to Facebook Reels")
        self.geometry("550x720")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.set_dialog_icon()
        self.create_ui()
        existing = self._load_existing_seo()
        if existing:
            self.set_metadata(existing)
        else:
            self.generate_seo_metadata()

    def set_dialog_icon(self):
        """Set dialog icon to match main window."""
        try:
            from utils.helpers import get_bundle_dir
            BUNDLE_DIR = get_bundle_dir()
            ASSETS_DIR = BUNDLE_DIR / "assets"
            ICON_PATH = ASSETS_DIR / "icon.png"
            ICON_ICO_PATH = ASSETS_DIR / "icon.ico"

            if sys.platform == "win32":
                if ICON_ICO_PATH.exists():
                    self.iconbitmap(str(ICON_ICO_PATH))
                elif ICON_PATH.exists():
                    img = Image.open(ICON_PATH)
                    ico_path = ASSETS_DIR / "icon.ico"
                    img.save(str(ico_path), format='ICO', sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
                    self.iconbitmap(str(ico_path))
            else:
                if ICON_PATH.exists():
                    from tkinter import PhotoImage
                    icon_img = Image.open(ICON_PATH)
                    photo = PhotoImage(icon_img)
                    self.iconphoto(True, photo)
                    self._icon_photo = photo
        except Exception:
            pass

    def create_ui(self):
        """Create the dialog UI."""
        main = ctk.CTkFrame(self)
        main.pack(fill="both", expand=True, padx=20, pady=20)

        # Header
        ctk.CTkLabel(main, text="📘 Upload to Facebook Reels",
            font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(0, 15))

        # Video info
        info_frame = ctk.CTkFrame(main, fg_color=("gray85", "gray20"))
        info_frame.pack(fill="x", pady=(0, 15))
        ctk.CTkLabel(info_frame, text=f"📹 {self.clip['title'][:50]}",
            anchor="w").pack(fill="x", padx=10, pady=10)

        # Scrollable content
        scroll_frame = ctk.CTkScrollableFrame(main, height=420)
        scroll_frame.pack(fill="both", expand=True, pady=(0, 10))

        # Title (becomes the reel caption heading)
        ctk.CTkLabel(scroll_frame, text="Title", anchor="w",
            font=ctk.CTkFont(weight="bold")).pack(fill="x", pady=(5, 0))
        self.title_entry = ctk.CTkEntry(scroll_frame, height=40)
        self.title_entry.pack(fill="x", pady=(5, 0))

        # Description / caption
        ctk.CTkLabel(scroll_frame, text="Description / Caption", anchor="w",
            font=ctk.CTkFont(weight="bold")).pack(fill="x", pady=(10, 0))
        self.desc_text = ctk.CTkTextbox(scroll_frame, height=140)
        self.desc_text.pack(fill="x", pady=(5, 0))
        self.desc_count = ctk.CTkLabel(scroll_frame, text="0 chars",
            text_color="gray", anchor="e")
        self.desc_count.pack(fill="x")
        self.desc_text.bind("<KeyRelease>", self.update_desc_count)

        # Page selector
        page_frame = ctk.CTkFrame(scroll_frame, fg_color="transparent")
        page_frame.pack(fill="x", pady=(15, 10))
        ctk.CTkLabel(page_frame, text="Facebook Page:",
            font=ctk.CTkFont(weight="bold")).pack(side="left")
        self.page_menu = ctk.CTkOptionMenu(page_frame, values=["Loading..."], height=34)
        self.page_menu.pack(side="left", fill="x", expand=True, padx=(10, 0))
        self._load_pages()

        # Generate button
        self.generate_btn = ctk.CTkButton(scroll_frame, text="🔄 Regenerate SEO",
            height=35, fg_color="gray", command=self.generate_seo_metadata)
        self.generate_btn.pack(fill="x", pady=(10, 0))

        # Progress
        self.progress_frame = ctk.CTkFrame(main, fg_color="transparent")
        self.progress_label = ctk.CTkLabel(self.progress_frame, text="", text_color="gray")
        self.progress_label.pack()
        self.progress_bar = ctk.CTkProgressBar(self.progress_frame)
        self.progress_bar.pack(fill="x", pady=5)
        self.progress_bar.set(0)

        # Buttons
        btn_frame = ctk.CTkFrame(main, fg_color="transparent")
        btn_frame.pack(fill="x", pady=(10, 0))

        ctk.CTkButton(btn_frame, text="Cancel", height=45, fg_color="gray",
            command=self.destroy).pack(side="left", fill="x", expand=True, padx=(0, 5))

        self.upload_btn = ctk.CTkButton(btn_frame, text="📘 Upload Reel", height=45,
            fg_color="#1877F2", hover_color="#1258A8", command=self.start_upload)
        self.upload_btn.pack(side="left", fill="x", expand=True, padx=(5, 0))

    def update_desc_count(self, event=None):
        count = len(self.desc_text.get("1.0", "end-1c"))
        self.desc_count.configure(text=f"{count} chars")

    def _load_pages(self):
        """Populate the page dropdown from the saved token (config/env).

        Non-blocking: shows the cached page immediately, then resolves the real
        page name via the Graph API in a background thread.
        """
        def do_load():
            try:
                from facebook_uploader import FacebookUploader
                fb = FacebookUploader()
                if not fb.is_authenticated():
                    self.after(0, lambda: self.page_menu.configure(values=["Not connected"]))
                    return
                # get_cached_page() populates fb.token["pages"] (env/config path
                # leaves it empty after is_authenticated() alone).
                page = fb.get_cached_page()
                pages = (fb.token or {}).get("pages", [])
                active = (fb.token or {}).get("page_id")
                if pages:
                    self.after(0, lambda: self._set_pages(pages, active))

                # Resolve the real page name in the background so the dropdown
                # shows "D Clips" instead of the "Facebook Page" placeholder.
                creds = fb._active_page_creds()
                if creds and creds.get("token"):
                    token = creds["token"]
                    page_id = creds.get("id", "")
                    try:
                        from facebook_uploader import GRAPH_BASE
                        import requests
                        url = f"{GRAPH_BASE}/{page_id}" if page_id else f"{GRAPH_BASE}/me"
                        r = requests.get(url, params={"fields": "id,name",
                                                      "access_token": token}, timeout=15)
                        if r.status_code == 200:
                            b = r.json()
                            resolved = [{
                                "id": b.get("id", page_id),
                                "name": b.get("name", "Facebook Page"),
                                "access_token": token,
                            }]
                            self.after(0, lambda: self._set_pages(
                                resolved, resolved[0]["id"]))
                    except Exception:
                        pass
            except Exception:
                self.after(0, lambda: self.page_menu.configure(values=["Not connected"]))
        threading.Thread(target=do_load, daemon=True).start()

    def _set_pages(self, pages, active_id):
        if not pages:
            self.page_menu.configure(values=["No pages"])
            return
        names = [p.get("name", "Page") for p in pages]
        self.page_menu.configure(values=names)
        idx = next((i for i, p in enumerate(pages) if p["id"] == active_id), 0)
        self.page_menu.set(names[idx])
        self._pages = pages

    def _load_existing_seo(self):
        """Load previously saved SEO from data.json, if any."""
        try:
            data_file = self.clip['folder'] / "data.json"
            if data_file.exists():
                with open(data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                if data.get('facebook_title'):
                    return {
                        'title': data['facebook_title'],
                        'description': data.get('facebook_description', ''),
                        'tags': data.get('facebook_tags', []),
                    }
        except Exception:
            pass
        return None

    def generate_seo_metadata(self):
        """Generate SEO-optimized title and description using GPT."""
        self.generate_btn.configure(state="disabled", text="Generating...")
        self.title_entry.delete(0, "end")
        self.title_entry.insert(0, "Generating...")
        self.desc_text.delete("1.0", "end")
        self.desc_text.insert("1.0", "Generating SEO metadata...")

        def do_generate():
            try:
                from youtube_uploader import generate_seo_metadata
                metadata = generate_seo_metadata(
                    self.openai_client,
                    self.clip['title'],
                    self.clip['hook_text'],
                    self.model,
                    self.temperature,
                    platform="facebook"
                )
                self.after(0, lambda: self.set_metadata(metadata))
            except Exception:
                self.after(0, lambda: self.set_metadata({
                    'title': f"🔥 {self.clip['title']}"[:100],
                    'description': f"{self.clip['hook_text']}\n\n#reels #viral #fyp #foryou",
                    'tags': []
                }))

        threading.Thread(target=do_generate, daemon=True).start()

    def set_metadata(self, metadata: dict):
        self.title_entry.delete(0, "end")
        self.title_entry.insert(0, metadata.get('title', ''))
        self.desc_text.delete("1.0", "end")
        self.desc_text.insert("1.0", metadata.get('description', ''))
        self.generate_btn.configure(state="normal", text="🔄 Regenerate SEO")
        self.update_desc_count()
        self.save_metadata_to_clip(metadata)

    def save_metadata_to_clip(self, metadata: dict):
        try:
            data_file = self.clip['folder'] / "data.json"
            if data_file.exists():
                with open(data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            else:
                data = {}
            data['facebook_title'] = metadata.get('title', '')
            data['facebook_description'] = metadata.get('description', '')
            with open(data_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def start_upload(self):
        if self.uploading:
            return

        title = self.title_entry.get().strip()
        description = self.desc_text.get("1.0", "end-1c").strip()

        if not title:
            messagebox.showerror("Error", "Title is required")
            return

        # Resolve selected page
        page_id = None
        pages = getattr(self, "_pages", None)
        if pages:
            selected_name = self.page_menu.get()
            match = next((p for p in pages if p.get("name") == selected_name), None)
            if match:
                page_id = match["id"]

        self.uploading = True
        self.upload_btn.configure(state="disabled", text="Uploading...")
        self.generate_btn.configure(state="disabled")
        self.progress_frame.pack(fill="x", pady=5)
        self.progress_label.configure(text="Starting upload...")

        def do_upload():
            try:
                from facebook_uploader import FacebookUploader
                fb = FacebookUploader(
                    status_callback=lambda m: self.after(0, lambda: self.progress_label.configure(text=m))
                )

                if page_id:
                    try:
                        fb.select_page(page_id)
                    except Exception:
                        pass

                result = fb.upload_reel(
                    video_path=str(self.clip['video']),
                    title=title,
                    description=description,
                    progress_callback=lambda p: self.after(0, lambda: self.update_upload_progress(p))
                )
                self.after(0, lambda: self.on_upload_complete(result))
            except Exception as e:
                err_msg = str(e)
                self.after(0, lambda msg=err_msg: self.on_upload_error(msg))

        threading.Thread(target=do_upload, daemon=True).start()

    def update_upload_progress(self, progress: int):
        self.progress_bar.set(progress / 100)
        self.progress_label.configure(text=f"Uploading... {progress}%")

    def on_upload_complete(self, result: dict):
        self.uploading = False
        if result.get('success'):
            video_url = result.get('url', '')
            messagebox.showinfo("Success", f"Reel uploaded to Facebook!\n\n{video_url}")

            try:
                data_file = self.clip['folder'] / "data.json"
                if data_file.exists():
                    with open(data_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    data['facebook_url'] = video_url
                    data['facebook_video_id'] = result.get('video_id', '')
                    with open(data_file, 'w', encoding='utf-8') as f:
                        json.dump(data, f, ensure_ascii=False, indent=2)
            except Exception:
                pass
            self.destroy()
        else:
            self.on_upload_error(result.get('error', 'Unknown error'))

    def on_upload_error(self, error: str):
        self.uploading = False
        self.upload_btn.configure(state="normal", text="📘 Upload Reel")
        self.generate_btn.configure(state="normal")
        self.progress_label.configure(text=f"Error: {error[:50]}")
        messagebox.showerror("Upload Failed", error)
