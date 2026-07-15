"""
YT Short Clipper Desktop App
"""

import customtkinter as ctk
import threading
import json
import os
import sys
import subprocess
import re
import urllib.request
import io
from pathlib import Path
from tkinter import filedialog, messagebox
from openai import OpenAI
from PIL import Image, ImageTk

# Import version info
from version import __version__, UPDATE_CHECK_URL

# Import utilities
from utils.helpers import get_app_dir, get_bundle_dir, get_ffmpeg_path, get_ytdlp_path, extract_video_id
from utils.logger import debug_log, setup_error_logging, log_error, get_error_log_path
from config.config_manager import ConfigManager
from dialogs.model_selector import SearchableModelDropdown
from dialogs.youtube_upload import YouTubeUploadDialog
from dialogs.terms_of_service import TermsOfServiceDialog
from dialogs.autoklip_promo import AutoKlipPromoDialog
from components.progress_step import ProgressStep
from pages.settings_page import SettingsPage
from pages.browse_page import BrowsePage
from pages.results_page import ResultsPage
from pages.status_pages import APIStatusPage, LibStatusPage
from pages.processing_page import ProcessingPage
from pages.clipping_page import ClippingPage
from pages.contact_page import ContactPage
from pages.highlight_selection_page import HighlightSelectionPage
from pages.manual_clip_page import ManualClipPage
from pages.session_browser_page import SessionBrowserPage

# Fix for PyInstaller windowed mode (console=False)
# When built with console=False, sys.stdout and sys.stderr are None
# This causes 'NoneType' object has no attribute 'flush' errors
if sys.stdout is None:
    sys.stdout = open(os.devnull, 'w')
if sys.stderr is None:
    sys.stderr = open(os.devnull, 'w')

APP_DIR = get_app_dir()
BUNDLE_DIR = get_bundle_dir()

# Setup error logging to file (for production builds)
setup_error_logging(APP_DIR)

CONFIG_FILE = APP_DIR / "config.json"
OUTPUT_DIR = APP_DIR / "output"
ASSETS_DIR = BUNDLE_DIR / "assets"
ICON_PATH = ASSETS_DIR / "icon.png"
ICON_ICO_PATH = ASSETS_DIR / "icon.ico"
COOKIES_FILE = APP_DIR / "cookies.txt"  # NEW: Cookies file path


class YTShortClipperApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        self.config = ConfigManager(CONFIG_FILE, OUTPUT_DIR)
        self.client = None
        self.current_thumbnail = None
        self.processing = False
        self.cancelled = False
        self.token_usage = {"gpt_input": 0, "gpt_output": 0, "whisper_seconds": 0, "tts_chars": 0}
        # Per-model usage breakdown (merged across all AutoClipperCore instances
        # used during the current session — e.g. phase-1 highlight finding core
        # and phase-2 clip-processing core). Keyed by model name.
        self.token_usage_by_model = {}
        self.youtube_connected = False
        self.youtube_channel = None
        self.ytdlp_path = get_ytdlp_path()  # NEW: Store yt-dlp path for subtitle fetching
        self.cookies_path = COOKIES_FILE  # NEW: Store cookies path
        
        # Session data for highlight selection flow
        self.session_data = None  # Will store result from find_highlights_only
        
        self.title("YT Short Clipper")
        self.geometry("780x620")
        self.minsize(640, 520)
        self.resizable(True, True)
        
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        
        # Set app icon after window is created
        self.after(200, self.set_app_icon)
        
        self.container = ctk.CTkFrame(self)
        self.container.pack(fill="both", expand=True)
        
        self.pages = {}
        self.create_home_page()
        self.create_processing_page()
        self.create_clipping_page()
        self.create_highlight_selection_page()
        self.create_manual_clip_page()
        self.create_session_browser_page()
        self.create_results_page()
        self.create_browse_page()
        self.create_advanced_tools_page()
        self.create_settings_page()
        self.create_api_status_page()
        self.create_lib_status_page()
        self.create_contact_page()
        
        self.show_page("home")
        self.load_config()
        self.check_youtube_status()
        
        # Update start button state based on cookies
        self.update_start_button_state()
        
        # Check for updates on startup
        threading.Thread(target=self.check_update_silent, daemon=True).start()
        
        # Show Terms of Service if not yet accepted
        if not self.config.get("tos_accepted", False):
            self.after(300, self._show_tos_dialog)
        else:
            # ToS already accepted in a previous session — show AutoKlip promo
            # one time only.
            self.after(500, self._maybe_show_autoklip_promo)
    
    def _show_tos_dialog(self):
        """Show Terms of Service dialog and block app usage until accepted."""
        def on_accept():
            self.config.set("tos_accepted", True)
            # Queue the AutoKlip promo right after ToS acceptance
            self.after(400, self._maybe_show_autoklip_promo)
        
        TermsOfServiceDialog(self, on_accept)
    
    def _maybe_show_autoklip_promo(self):
        """Show AutoKlip promo modal exactly once per install."""
        if self.config.get("autoklip_promo_shown", False):
            return
        try:
            AutoKlipPromoDialog(self)
        finally:
            # Persist immediately so it never shows again, even if user
            # closes the app without clicking the CTA.
            self.config.set("autoklip_promo_shown", True)
    
    def set_app_icon(self):
        """Set window icon"""
        try:
            if sys.platform == "win32":
                # Use .ico file directly on Windows
                if ICON_ICO_PATH.exists():
                    self.iconbitmap(str(ICON_ICO_PATH))
                elif ICON_PATH.exists():
                    # Convert PNG to ICO if needed
                    img = Image.open(ICON_PATH)
                    ico_path = ASSETS_DIR / "icon.ico"
                    img.save(str(ico_path), format='ICO', sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
                    self.iconbitmap(str(ico_path))
            else:
                if ICON_PATH.exists():
                    icon_img = Image.open(ICON_PATH)
                    photo = ImageTk.PhotoImage(icon_img)
                    self.iconphoto(True, photo)
                    self._icon_photo = photo
        except Exception as e:
            print(f"Icon error: {e}")
    
    def show_page(self, name):
        for page in self.pages.values():
            page.pack_forget()
        self.pages[name].pack(fill="both", expand=True)
        
        # Refresh browse list when showing browse page
        if name == "browse":
            self.pages["browse"].refresh_list()
        
        # Refresh API status when showing api_status page
        if name == "api_status":
            self.pages["api_status"].refresh_status()
        
        # Refresh lib status when showing lib_status page
        if name == "lib_status":
            self.pages["lib_status"].refresh_status()
        
        # Reset home page state when returning to home
        if name == "home":
            self.reset_home_page()
    
    def reset_home_page(self):
        """Reset home page to initial state"""
        # Clear URL input
        self.url_var.set("")
        
        # Reset thumbnail - recreate preview placeholder
        self.current_thumbnail = None
        self.create_preview_placeholder()
        
        # Reset subtitle state (keep visible but disabled)
        self.subtitle_loaded = False
        self.subtitle_loading.pack_forget()
        self.subtitle_dropdown.configure(state="disabled", values=["id - Indonesian"])
        self.subtitle_var.set("id - Indonesian")
        
        # Reset clips input to default
        self.clips_var.set("5")
        
        # Update start button state
        self.update_start_button_state()

    def create_home_page(self):
        page = ctk.CTkFrame(self.container, fg_color=("#1a1a1a", "#0a0a0a"))
        self.pages["home"] = page
        
        # Import header and footer components
        from components.page_layout import PageHeader, PageFooter
        
        # Top header
        header = PageHeader(page, self, show_nav_buttons=True)
        header.pack(fill="x", padx=20, pady=(15, 10))
        
        # Load icons for buttons
        try:
            play_img = Image.open(ASSETS_DIR / "play.png")
            play_img.thumbnail((20, 20), Image.Resampling.LANCZOS)
            self.play_icon = ctk.CTkImage(light_image=play_img, dark_image=play_img, size=(20, 20))
            
            refresh_img = Image.open(ASSETS_DIR / "refresh.png")
            refresh_img.thumbnail((20, 20), Image.Resampling.LANCZOS)
            self.refresh_icon = ctk.CTkImage(light_image=refresh_img, dark_image=refresh_img, size=(20, 20))
        except Exception as e:
            debug_log(f"Icon load error: {e}")
            self.play_icon = None
            self.refresh_icon = None
        
        # ===== TOP ROW: Left config + Right thumbnail =====
        top_row = ctk.CTkFrame(page, fg_color="transparent")
        top_row.pack(fill="x", padx=20, pady=(5, 10))
        
        # Left column - URL, Subtitle, Clip Count
        left_col = ctk.CTkFrame(top_row, fg_color="transparent")
        left_col.pack(side="left", fill="y", padx=(0, 20))
        
        # YouTube URL
        ctk.CTkLabel(left_col, text="YouTube URL", font=ctk.CTkFont(size=11, weight="bold"), 
            anchor="w").pack(fill="x", pady=(0, 3))
        
        url_input_container = ctk.CTkFrame(left_col, fg_color="transparent")
        url_input_container.pack(fill="x", pady=(0, 8))
        
        self.url_var = ctk.StringVar()
        self.url_var.trace_add("write", self.on_url_change)
        self.url_entry = ctk.CTkEntry(url_input_container, textvariable=self.url_var, 
            placeholder_text="Paste YouTube link...", width=220, height=32, border_width=1,
            border_color=("#3a3a3a", "#2a2a2a"), fg_color=("#1a1a1a", "#0a0a0a"))
        self.url_entry.pack(side="left", padx=(0, 5))
        
        self.paste_btn = ctk.CTkButton(url_input_container, text="📋 Paste", width=65, height=32,
            fg_color=("#3a3a3a", "#2a2a2a"), hover_color=("#4a4a4a", "#3a3a3a"),
            font=ctk.CTkFont(size=10), command=self.paste_url)
        self.paste_btn.pack(side="left")
        
        # Subtitle Language
        ctk.CTkLabel(left_col, text="Subtitle Language", font=ctk.CTkFont(size=11, weight="bold"), 
            anchor="w").pack(fill="x", pady=(3, 3))
        
        self.subtitle_frame = ctk.CTkFrame(left_col, fg_color="transparent")
        self.subtitle_frame.pack(fill="x", pady=(0, 8))
        self.subtitle_loaded = False
        
        self.subtitle_var = ctk.StringVar(value="id - Indonesian")
        self.subtitle_dropdown = ctk.CTkOptionMenu(self.subtitle_frame, 
            variable=self.subtitle_var, values=["id - Indonesian"], width=290,
            height=32, fg_color=("#2b2b2b", "#1a1a1a"),
            button_color=("#3a3a3a", "#2a2a2a"), button_hover_color=("#4a4a4a", "#3a3a3a"),
            state="disabled")
        self.subtitle_dropdown.pack(anchor="w")
        
        self.subtitle_loading = ctk.CTkLabel(self.subtitle_frame, text="⏳ Loading...", 
            font=ctk.CTkFont(size=10), text_color="gray")
        
        # Whisper fallback UI (shown only when no subtitle is available).
        # Lets the user transcribe the video with the Caption Maker (Whisper) API.
        self.whisper_fallback_frame = ctk.CTkFrame(self.subtitle_frame, fg_color="transparent")
        
        ctk.CTkLabel(self.whisper_fallback_frame,
            text="No subtitle found. Transcribe with AI instead:",
            font=ctk.CTkFont(size=10), anchor="w", text_color="#e0a020").pack(fill="x", pady=(0, 4))
        
        whisper_model_frame = ctk.CTkFrame(self.whisper_fallback_frame, fg_color="transparent")
        whisper_model_frame.pack(fill="x", pady=(0, 4))
        
        ctk.CTkLabel(whisper_model_frame, text="Whisper Model", font=ctk.CTkFont(size=10),
            text_color="gray").pack(side="left", padx=(0, 6))
        
        # Default to turbo (fast & cheap on Groq). Users can pick a cheaper/other option.
        self.whisper_model_var = ctk.StringVar(value="whisper-large-v3-turbo")
        self.whisper_model_dropdown = ctk.CTkOptionMenu(whisper_model_frame,
            variable=self.whisper_model_var,
            values=[
                "whisper-large-v3-turbo",
                "whisper-large-v3",
                "whisper-1",
            ],
            width=180, height=28, font=ctk.CTkFont(size=10),
            fg_color=("#2b2b2b", "#1a1a1a"),
            button_color=("#3a3a3a", "#2a2a2a"), button_hover_color=("#4a4a4a", "#3a3a3a"))
        self.whisper_model_dropdown.pack(side="left")
        
        self.whisper_start_btn = ctk.CTkButton(self.whisper_fallback_frame,
            text="🎙️ Find Highlights with AI (Whisper)", height=36,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=("#27ae60", "#2ecc71"), hover_color=("#229954", "#27ae60"),
            corner_radius=8, command=self.start_whisper_fallback_processing)
        self.whisper_start_btn.pack(fill="x")
        
        # Clip Count
        ctk.CTkLabel(left_col, text="Clip Count", font=ctk.CTkFont(size=11, weight="bold"), 
            anchor="w").pack(fill="x", pady=(3, 3))
        
        clips_input_frame = ctk.CTkFrame(left_col, fg_color="transparent")
        clips_input_frame.pack(fill="x", pady=(0, 5))
        
        self.clips_var = ctk.StringVar(value="5")
        clips_entry = ctk.CTkEntry(clips_input_frame, textvariable=self.clips_var, width=60, height=32,
            fg_color=("#2b2b2b", "#1a1a1a"), border_width=1, border_color=("#3a3a3a", "#2a2a2a"), justify="center")
        clips_entry.pack(side="left", padx=(0, 8))
        
        ctk.CTkLabel(clips_input_frame, text="(1-10)", font=ctk.CTkFont(size=10), 
            text_color="gray").pack(side="left")
        
        # Right column - Thumbnail 16:9
        right_col = ctk.CTkFrame(top_row, fg_color="transparent")
        right_col.pack(side="right", fill="y")
        
        # Video preview frame 16:9 (400x225)
        self.thumb_frame = ctk.CTkFrame(right_col, width=400, height=225, 
            fg_color=("#2b2b2b", "#1a1a1a"), corner_radius=8)
        self.thumb_frame.pack(anchor="ne")
        self.thumb_frame.pack_propagate(False)
        
        self.create_preview_placeholder()
        
        # ===== MIDDLE ROW: Cookies only (full width) =====
        middle_row = ctk.CTkFrame(page, fg_color="transparent")
        middle_row.pack(fill="x", padx=20, pady=(0, 10))
        
        # YouTube Cookies card (full width)
        cookies_frame = ctk.CTkFrame(middle_row, fg_color=("#2b2b2b", "#1a1a1a"), corner_radius=8)
        cookies_frame.pack(fill="x")
        
        ctk.CTkLabel(cookies_frame, text="YouTube Cookies", font=ctk.CTkFont(size=11, weight="bold"), 
            anchor="w").pack(fill="x", padx=12, pady=(10, 5))
        
        self.cookies_status_label = ctk.CTkLabel(cookies_frame, text="🍪 No cookies", 
            font=ctk.CTkFont(size=10), anchor="w", text_color="gray")
        self.cookies_status_label.pack(fill="x", padx=12, pady=(0, 5))
        
        upload_cookies_btn = ctk.CTkButton(cookies_frame, text="📁 Upload", height=28,
            fg_color=("#3a3a3a", "#2a2a2a"), hover_color=("#4a4a4a", "#3a3a3a"),
            font=ctk.CTkFont(size=10), command=self.upload_cookies)
        upload_cookies_btn.pack(fill="x", padx=12, pady=(0, 10))
        
        # ===== BOTTOM: Generate button + Browse =====
        bottom_section = ctk.CTkFrame(page, fg_color="transparent")
        bottom_section.pack(fill="x", padx=20, pady=(0, 5))
        
        self.start_btn = ctk.CTkButton(bottom_section, text="Find Highlights", image=self.play_icon, 
            compound="left", font=ctk.CTkFont(size=13, weight="bold"),
            height=40, command=self.start_processing, state="disabled", 
            fg_color="gray", hover_color="gray", corner_radius=8)
        self.start_btn.pack(fill="x", pady=(0, 5))
        
        # Manual Clip button (define time ranges manually, no AI highlight detection)
        manual_link = ctk.CTkLabel(bottom_section, text="✂️ Manual Clip (set your own time range)",
            font=ctk.CTkFont(size=10), text_color=("#27ae60", "#2ecc71"), cursor="hand2")
        manual_link.pack(pady=(2, 0))
        manual_link.bind("<Button-1>", lambda e: self.open_manual_clip_mode())
        
        sessions_link = ctk.CTkLabel(bottom_section, text="📋 Browse Sessions", 
            font=ctk.CTkFont(size=10), text_color=("#3B8ED0", "#1F6AA5"), cursor="hand2")
        sessions_link.pack()
        sessions_link.bind("<Button-1>", lambda e: self.show_page("session_browser"))
        
        # ===== LIB STATUS =====
        self.lib_status_frame = ctk.CTkFrame(page, fg_color="transparent")
        self.lib_status_frame.pack(fill="x", padx=20, pady=(5, 0))
        
        self.lib_status_label = ctk.CTkLabel(self.lib_status_frame, text="", 
            font=ctk.CTkFont(size=10), cursor="hand2")
        self.lib_status_label.pack()
        self.lib_status_label.bind("<Button-1>", lambda e: self.show_page("lib_status"))
        
        # Check and update lib status
        self.check_lib_status()
        
        # Check cookies status
        self.check_cookies_status()
        
        # Footer
        footer = PageFooter(page, self)
        footer.pack(fill="x", padx=20, pady=(5, 8), side="bottom")
    
    def create_preview_placeholder(self):
        """Create placeholder content for video preview"""
        # Clear existing content
        for widget in self.thumb_frame.winfo_children():
            widget.destroy()
        
        # Preview content container - centered
        preview_container = ctk.CTkFrame(self.thumb_frame, fg_color="transparent")
        preview_container.place(relx=0.5, rely=0.5, anchor="center")
        
        # Placeholder text
        self.thumb_label = ctk.CTkLabel(preview_container, 
            text="📺 Video thumbnail will appear here", 
            font=ctk.CTkFont(size=12), text_color="gray", justify="center")
        self.thumb_label.pack()
    
    def paste_url(self):
        """Paste URL from clipboard"""
        # Check if cookies exist first
        if not self.cookies_path.exists():
            # Show custom dialog with buttons
            self.show_cookies_required_dialog()
            return
        
        try:
            # Get clipboard content
            clipboard_text = self.clipboard_get()
            if clipboard_text:
                self.url_var.set(clipboard_text.strip())
        except Exception as e:
            debug_log(f"Paste error: {e}")
            # If clipboard is empty or error, do nothing
            pass
    
    def show_cookies_required_dialog(self):
        """Show custom dialog for cookies requirement with clickable buttons"""
        import webbrowser
        
        # Create dialog window
        dialog = ctk.CTkToplevel(self)
        dialog.title("YouTube Cookies Required")
        dialog.geometry("500x220")
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()
        
        # Center dialog on parent window
        dialog.update_idletasks()
        x = self.winfo_x() + (self.winfo_width() // 2) - (dialog.winfo_width() // 2)
        y = self.winfo_y() + (self.winfo_height() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")
        
        # Main content frame
        content_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        content_frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Warning message
        ctk.CTkLabel(content_frame, 
            text="⚠️ Please upload YouTube cookies first!",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=("#e74c3c", "#e74c3c")).pack(pady=(0, 15))
        
        ctk.CTkLabel(content_frame,
            text="Click a button below to open the setup guide:",
            font=ctk.CTkFont(size=12)).pack(pady=(0, 15))
        
        # Buttons frame
        buttons_frame = ctk.CTkFrame(content_frame, fg_color="transparent")
        buttons_frame.pack(pady=(0, 10))
        
        # English guide button
        english_btn = ctk.CTkButton(buttons_frame,
            text="📖 English Guide",
            width=140,
            height=35,
            font=ctk.CTkFont(size=12),
            fg_color=("#3B8ED0", "#1F6AA5"),
            hover_color=("#2E7AB8", "#16527D"),
            command=lambda: [
                webbrowser.open("https://github.com/jipraks/yt-short-clipper/blob/master/GUIDE.md#3-setup-youtube-cookies"),
                dialog.destroy()
            ])
        english_btn.pack(side="left", padx=5)
        
        # Indonesian guide button
        indonesian_btn = ctk.CTkButton(buttons_frame,
            text="📖 Bahasa Indonesia",
            width=140,
            height=35,
            font=ctk.CTkFont(size=12),
            fg_color=("#3B8ED0", "#1F6AA5"),
            hover_color=("#2E7AB8", "#16527D"),
            command=lambda: [
                webbrowser.open("https://github.com/jipraks/yt-short-clipper/blob/master/PANDUAN.md#3-setup-cookies-youtube"),
                dialog.destroy()
            ])
        indonesian_btn.pack(side="left", padx=5)
        
        # Close button
        close_btn = ctk.CTkButton(content_frame,
            text="Close",
            width=100,
            height=35,
            font=ctk.CTkFont(size=12),
            fg_color=("#6c757d", "#5a6268"),
            hover_color=("#5a6268", "#4e555b"),
            command=dialog.destroy)
        close_btn.pack(pady=(10, 0))
    
    def upload_cookies(self):
        """Upload cookies.txt file"""
        file_path = filedialog.askopenfilename(
            title="Select cookies.txt file",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        
        if file_path:
            try:
                # Copy file to app directory
                import shutil
                shutil.copy(file_path, self.cookies_path)
                debug_log(f"Cookies uploaded: {file_path}")
                
                # Update status
                self.check_cookies_status()
                
                # Show success message
                messagebox.showinfo("Success", "cookies.txt uploaded successfully!")
                
            except Exception as e:
                debug_log(f"Upload cookies error: {e}")
                messagebox.showerror("Upload Failed", f"Failed to upload cookies.txt:\n{str(e)}")
    
    def check_cookies_status(self):
        """Check if cookies.txt exists and update UI"""
        if self.cookies_path.exists():
            self.cookies_status_label.configure(
                text="✅ cookies.txt loaded",
                text_color=("#27ae60", "#2ecc71")  # Green
            )
            # Update start button state when cookies status changes
            self.update_start_button_state()
            return True
        else:
            self.cookies_status_label.configure(
                text="🍪 No cookies.txt found",
                text_color="gray"
            )
            # Update start button state when cookies status changes
            self.update_start_button_state()
            return False
    
    def create_processing_page(self):
        """Create processing page as embedded frame"""
        self.pages["processing"] = ProcessingPage(
            self.container,
            self.cancel_processing,
            lambda: self.show_page("home"),
            self.open_output,
            self.show_browse_after_complete
        )
        # Keep reference to steps for update_progress
        self.steps = self.pages["processing"].steps
    
    def create_clipping_page(self):
        """Create clipping page as embedded frame"""
        self.pages["clipping"] = ClippingPage(
            self.container,
            self.cancel_processing,
            lambda: self.show_page("home"),
            self.open_output,
            lambda: self.show_page("session_browser"),
            self.show_seo_metadata,
            self.upload_session_to_youtube,
            self.upload_session_to_facebook
        )
    
    def create_highlight_selection_page(self):
        """Create highlight selection page as embedded frame"""
        self.pages["highlight_selection"] = HighlightSelectionPage(
            self.container,
            lambda: self.show_page("home"),  # Back to home
            self.process_selected_highlights,  # Process callback
            config=self.config  # Pass config for custom_audio_enabled toggle
        )
    
    def create_manual_clip_page(self):
        """Create manual clip page as embedded frame"""
        self.pages["manual_clip"] = ManualClipPage(
            self.container,
            lambda: self.show_page("home"),  # Back to home
            self.start_manual_clipping  # Process callback
        )
    
    def create_session_browser_page(self):
        """Create session browser page as embedded frame"""
        self.pages["session_browser"] = SessionBrowserPage(
            self.container,
            self.config,
            lambda: self.show_page("home"),  # Back to home
            self.resume_session,  # Resume callback
            self  # Pass app reference
        )
    
    def create_results_page(self):
        """Create results page as embedded frame"""
        self.pages["results"] = ResultsPage(
            self.container,
            self.config,
            self.client,
            lambda: self.show_page("processing"),
            lambda: self.show_page("home"),
            self.open_output,
            self.get_youtube_client,
            token_usage_callback=lambda: self.token_usage_by_model,
            app=self
        )
    
    def create_settings_page(self):
        """Create settings page as embedded frame"""
        self.pages["settings"] = SettingsPage(
            self.container, 
            self.config, 
            self.on_settings_saved,
            lambda: self.show_page("home"),
            OUTPUT_DIR,
            self.check_update_manual
        )
    
    def create_api_status_page(self):
        """Create API status page as embedded frame"""
        self.pages["api_status"] = APIStatusPage(
            self.container,
            lambda: self.client,
            lambda: self.config,
            lambda: (self.youtube_connected, self.youtube_channel),
            lambda: self.show_page("home"),
            self.refresh_icon
        )
    
    def create_lib_status_page(self):
        """Create library status page as embedded frame"""
        self.pages["lib_status"] = LibStatusPage(
            self.container,
            lambda: self.show_page("home"),
            self.refresh_icon
        )
    
    def create_browse_page(self):
        """Create browse page as embedded frame"""
        self.pages["browse"] = BrowsePage(
            self.container,
            self.config,
            self.client,
            lambda: self.show_page("home"),
            self.refresh_icon,
            self.get_youtube_client
        )
    
    def create_advanced_tools_page(self):
        """Create the Advanced Tools hub page (High-Impact features)."""
        from pages.advanced_tools_page import AdvancedToolsPage
        self.pages["advanced_tools"] = AdvancedToolsPage(
            self.container,
            self,
            lambda: self.show_page("home"),
        )

    
    def create_contact_page(self):
        """Create contact page as embedded frame"""
        self.pages["contact"] = ContactPage(
            self.container,
            lambda: self.config.get("installation_id", "unknown"),
            lambda: self.show_page("home")
        )
    
    def load_config(self):
        # Prefer the active multi-provider config (highlight_finder);
        # fall back to legacy top-level api_key for backward compatibility.
        ai_providers = self.config.get("ai_providers", {})
        hf_config = ai_providers.get("highlight_finder", {})
        api_key = hf_config.get("api_key", "") or self.config.get("api_key", "")
        base_url = hf_config.get("base_url", "") or self.config.get("base_url", "https://api.openai.com/v1")
        model = hf_config.get("model", "") or self.config.get("model", "")
        
        if api_key:
            try:
                self.client = OpenAI(api_key=api_key, base_url=base_url)
                # Only update UI if widgets exist
                if hasattr(self, 'api_dot'):
                    self.api_dot.configure(text_color="#27ae60")  # Green
                    self.api_status_label.configure(text=model[:15] if model else "Connected")
            except:
                if hasattr(self, 'api_dot'):
                    self.api_dot.configure(text_color="#e74c3c")  # Red
                    self.api_status_label.configure(text="Invalid key")
        else:
            if hasattr(self, 'api_dot'):
                self.api_dot.configure(text_color="#e74c3c")  # Red
                self.api_status_label.configure(text="Not configured")
    
    def check_youtube_status(self):
        """Check YouTube connection status"""
        try:
            from youtube_uploader import YouTubeUploader
            uploader = YouTubeUploader()
            
            if uploader.is_authenticated():
                channel = uploader.get_channel_info()
                if channel:
                    self.youtube_connected = True
                    self.youtube_channel = channel
                    
                    # Only update UI if widgets exist
                    if hasattr(self, 'yt_dot'):
                        self.yt_dot.configure(text_color="#27ae60")  # Green
                        
                        # Show channel name
                        channel_name = channel['title']
                        self.yt_status_label_home.configure(text=f"{channel_name[:20]}")
                    return
            
            self.youtube_connected = False
            if hasattr(self, 'yt_dot'):
                self.yt_dot.configure(text_color="#e74c3c")  # Red
                self.yt_status_label_home.configure(text="Not connected")
        except:
            self.youtube_connected = False
            if hasattr(self, 'yt_dot'):
                self.yt_dot.configure(text_color="#e74c3c")  # Red
                self.yt_status_label_home.configure(text="Not available")
    
    def update_connection_status(self):
        """Update connection status cards (called after settings change)"""
        self.load_config()
        self.check_youtube_status()
    
    def on_settings_saved(self, updated_config):
        """Handle settings saved - accepts config dict"""
        # ConfigManager already saved by settings_page._on_settings_saved.
        # Only update the OpenAI client so the new key takes effect immediately.
        if isinstance(updated_config, dict):
            ai_providers = updated_config.get("ai_providers", {})
            hf_config = ai_providers.get("highlight_finder", {})
            if hf_config.get("api_key"):
                self.client = OpenAI(
                    api_key=hf_config.get("api_key"),
                    base_url=hf_config.get("base_url", "https://api.openai.com/v1")
                )
    
    def get_youtube_client(self):
        """Get OpenAI client for YouTube title generation"""
        ai_providers = self.config.get("ai_providers", {})
        yt_config = ai_providers.get("youtube_title_maker", {})
        
        if yt_config.get("api_key"):
            return OpenAI(
                api_key=yt_config.get("api_key"),
                base_url=yt_config.get("base_url", "https://api.openai.com/v1")
            )
        else:
            # Fallback to main client for backward compatibility
            return self.client
    
    def on_url_change(self, *args):
        url = self.url_var.get().strip()
        video_id = extract_video_id(url)
        if video_id:
            # Reset subtitle loaded flag when URL changes
            self.subtitle_loaded = False
            self.load_thumbnail(video_id)
            self.load_subtitles(url)  # Fetch available subtitles
        else:
            self.current_thumbnail = None
            self.subtitle_loaded = False
            # Recreate placeholder
            self.create_preview_placeholder()
            # Reset subtitle dropdown to disabled state
            self.subtitle_loading.pack_forget()
            self.whisper_fallback_frame.pack_forget()
            self.subtitle_dropdown.configure(state="disabled", values=["id - Indonesian"])
            self.subtitle_var.set("id - Indonesian")
            # Disable start button when URL is invalid or cookies missing
            self.update_start_button_state()
    
    def update_start_button_state(self):
        """Update start button state based on URL, cookies, and library validation"""
        has_cookies = self.cookies_path.exists()
        libs_ok = getattr(self, 'libs_installed', True)  # Default True if not checked yet
        
        # Always keep paste button enabled (so user can see alert)
        self.paste_btn.configure(state="normal")
        
        # If no cookies, disable URL entry and start button
        if not has_cookies:
            self.url_entry.configure(state="disabled")
            self.start_btn.configure(state="disabled", fg_color="gray", hover_color="gray")
            return
        
        # Cookies exist - enable URL input
        self.url_entry.configure(state="normal")
        
        # Check if URL is valid, subtitle is loaded, and libs are installed
        url = self.url_var.get().strip()
        video_id = extract_video_id(url)
        
        if video_id and self.subtitle_loaded and libs_ok:
            self.start_btn.configure(state="normal", fg_color=("#1f538d", "#14375e"), 
                                    hover_color=("#144870", "#0d2a47"))
        else:
            self.start_btn.configure(state="disabled", fg_color="gray", hover_color="gray")
    
    def check_lib_status(self):
        """Check library installation status and update UI"""
        from utils.dependency_manager import check_dependency
        from utils.helpers import get_app_dir, is_ytdlp_module_available
        
        app_dir = get_app_dir()
        
        # Check each dependency
        ffmpeg_ok = check_dependency('ffmpeg', app_dir)
        deno_ok = check_dependency('deno', app_dir)
        ytdlp_ok = is_ytdlp_module_available()
        
        all_ok = ffmpeg_ok and deno_ok and ytdlp_ok
        self.libs_installed = all_ok
        
        if all_ok:
            # All installed - hide lib status
            self.lib_status_frame.pack_forget()
        else:
            # Clear existing widgets
            for widget in self.lib_status_frame.winfo_children():
                widget.destroy()
            
            # Create status row with colored indicators
            status_row = ctk.CTkFrame(self.lib_status_frame, fg_color="transparent")
            status_row.pack()
            
            ctk.CTkLabel(status_row, text="Lib Status:", font=ctk.CTkFont(size=10), 
                text_color="gray").pack(side="left", padx=(0, 5))
            
            # Deno
            deno_color = "#4ade80" if deno_ok else "#f87171"
            ctk.CTkLabel(status_row, text=f"Deno {'✓' if deno_ok else '✗'}", 
                font=ctk.CTkFont(size=10), text_color=deno_color).pack(side="left", padx=(0, 8))
            
            # YT-DLP
            ytdlp_color = "#4ade80" if ytdlp_ok else "#f87171"
            ctk.CTkLabel(status_row, text=f"YT-DLP {'✓' if ytdlp_ok else '✗'}", 
                font=ctk.CTkFont(size=10), text_color=ytdlp_color).pack(side="left", padx=(0, 8))
            
            # FFmpeg
            ffmpeg_color = "#4ade80" if ffmpeg_ok else "#f87171"
            ctk.CTkLabel(status_row, text=f"FFmpeg {'✓' if ffmpeg_ok else '✗'}", 
                font=ctk.CTkFont(size=10), text_color=ffmpeg_color).pack(side="left", padx=(0, 8))
            
            # Install link
            install_link = ctk.CTkLabel(status_row, text="(Install required libraries)", 
                font=ctk.CTkFont(size=10), text_color="#f87171", cursor="hand2")
            install_link.pack(side="left")
            install_link.bind("<Button-1>", lambda e: self.show_page("lib_status"))
            
            self.lib_status_frame.pack(fill="x", padx=20, pady=(5, 0))
        
        # Update start button state
        self.update_start_button_state()
    
    def load_subtitles(self, url: str):
        """Fetch available subtitles for the video"""
        def fetch():
            try:
                # Show loading state
                self.after(0, lambda: self.show_subtitle_loading())
                
                # Import here to avoid circular dependency
                from clipper_core import AutoClipperCore
                
                # Get available subtitles (pass cookies_path)
                debug_log(f"Fetching subtitles for: {url}")
                debug_log(f"Cookies path: {self.cookies_path}")
                debug_log(f"Cookies exists: {self.cookies_path.exists()}")
                
                cookies_str = str(self.cookies_path) if self.cookies_path.exists() else None
                debug_log(f"Passing cookies_path: {cookies_str}")
                
                result = AutoClipperCore.get_available_subtitles(
                    url, 
                    self.ytdlp_path, 
                    cookies_path=cookies_str
                )
                debug_log(f"Subtitle fetch result: {result}")
                
                if result.get("error"):
                    debug_log(f"Subtitle error: {result['error']}")
                    self.after(0, lambda: self.on_subtitle_error(result["error"]))
                    return
                
                # Combine manual and auto-generated subtitles
                all_subs = []
                
                # Prioritize manual subtitles
                for sub in result.get("subtitles", []):
                    all_subs.append({
                        "code": sub["code"],
                        "name": sub["name"],
                        "type": "manual"
                    })
                
                # Add auto-generated subtitles
                for sub in result.get("automatic_captions", []):
                    all_subs.append({
                        "code": sub["code"],
                        "name": f"{sub['name']} (auto)",
                        "type": "auto"
                    })
                
                debug_log(f"Total subtitles found: {len(all_subs)}")
                
                if not all_subs:
                    # No subtitles — allow proceeding with AI transcription fallback
                    self.after(0, lambda: self.show_no_subtitle_fallback())
                    return
                
                self.after(0, lambda: self.show_subtitle_selector(all_subs))
                
            except Exception as e:
                debug_log(f"Exception in load_subtitles: {str(e)}")
                import traceback
                debug_log(traceback.format_exc())
                err_msg = str(e)
                self.after(0, lambda msg=err_msg: self.on_subtitle_error(msg))
        
        threading.Thread(target=fetch, daemon=True).start()
    
    def show_subtitle_loading(self):
        """Show loading state for subtitle selector"""
        # Hide any previously-shown fallback UI so loading label is visible
        self.whisper_fallback_frame.pack_forget()
        # Keep dropdown visible but show loading indicator
        self.subtitle_dropdown.configure(state="disabled")
        self.subtitle_loading.pack(fill="x", padx=(4, 8), pady=(4, 0))
    
    def on_subtitle_error(self, error: str):
        """Handle subtitle fetch error"""
        debug_log(f"Subtitle fetch error: {error}")
        self.subtitle_loaded = False
        # Hide loading + fallback UI, keep dropdown disabled
        self.subtitle_loading.pack_forget()
        self.whisper_fallback_frame.pack_forget()
        self.subtitle_dropdown.configure(state="disabled")
        # Show error to user
        messagebox.showerror("Subtitle Error", f"Failed to fetch subtitles:\n\n{error}")
        # Update button state
        self.update_start_button_state()
    
    def show_subtitle_selector(self, subtitles: list):
        """Show subtitle selector with available options"""
        # Hide loading and any fallback UI
        self.subtitle_loading.pack_forget()
        self.whisper_fallback_frame.pack_forget()
        
        # Create dropdown options
        options = [f"{sub['code']} - {sub['name']}" for sub in subtitles]
        
        # Set default to Indonesian if available, otherwise first option
        default_value = options[0]
        for opt in options:
            if opt.startswith("id "):
                default_value = opt
                break
        
        self.subtitle_var.set(default_value)
        self.subtitle_dropdown.configure(values=options, state="normal")
        
        # Mark subtitles as loaded
        self.subtitle_loaded = True
        
        # Update start button state (subtitles loaded successfully)
        self.update_start_button_state()
    
    def show_no_subtitle_fallback(self):
        """Handle case where no subtitles are available.
        
        Reveals the AI transcription (Whisper) fallback so the user can still
        find highlights by transcribing the video audio with the Caption Maker API.
        """
        # Hide loading
        self.subtitle_loading.pack_forget()
        
        # Set dropdown to show no subtitle message
        no_sub_option = "none - No subtitle available"
        self.subtitle_var.set(no_sub_option)
        self.subtitle_dropdown.configure(values=[no_sub_option], state="disabled")
        
        # Do NOT mark as loaded — this prevents the normal Find Highlights button
        self.subtitle_loaded = False
        
        # Reveal the Whisper fallback UI
        self.whisper_fallback_frame.pack(fill="x", pady=(6, 2))
        
        # Only enable the fallback button if Caption Maker (Whisper) is configured
        ai_providers = self.config.get("ai_providers", {})
        cm_api_key = ai_providers.get("caption_maker", {}).get("api_key", "").strip()
        if cm_api_key:
            self.whisper_start_btn.configure(
                state="normal",
                text="🎙️ Find Highlights with AI (Whisper)")
        else:
            self.whisper_start_btn.configure(
                state="disabled",
                text="🎙️ Configure Caption Maker in Settings first")
        
        # Update start button state (normal button stays disabled)
        self.update_start_button_state()
    
    def load_thumbnail(self, video_id: str):
        def fetch():
            try:
                import ssl
                import certifi
                
                # Try with certifi first, fallback to unverified SSL
                ssl_context = None
                try:
                    ssl_context = ssl.create_default_context(cafile=certifi.where())
                except Exception:
                    pass
                
                if ssl_context is None:
                    # Fallback to unverified SSL (for PyInstaller builds)
                    ssl_context = ssl.create_default_context()
                    ssl_context.check_hostname = False
                    ssl_context.verify_mode = ssl.CERT_NONE
                
                img = None
                for quality in ["maxresdefault", "hqdefault", "mqdefault"]:
                    try:
                        url = f"https://img.youtube.com/vi/{video_id}/{quality}.jpg"
                        with urllib.request.urlopen(url, timeout=5, context=ssl_context) as r:
                            data = r.read()
                        img = Image.open(io.BytesIO(data))
                        if img.size[0] > 120:
                            break
                    except Exception as e:
                        debug_log(f"Thumbnail fetch error ({quality}): {e}")
                        continue
                
                if img is None:
                    raise Exception("All thumbnail qualities failed")
                    
                # Resize to fit preview area in landscape (16:9 aspect ratio)
                # Frame is 400x225
                img.thumbnail((390, 220), Image.Resampling.LANCZOS)
                self.after(0, lambda: self.show_thumbnail(img))
            except Exception as e:
                debug_log(f"Thumbnail load failed: {e}")
                self.after(0, lambda: self.on_thumbnail_error())
        
        # Clear image reference properly before loading new one
        self.current_thumbnail = None
        
        # Show loading state
        for widget in self.thumb_frame.winfo_children():
            widget.destroy()
        
        loading_container = ctk.CTkFrame(self.thumb_frame, fg_color="transparent")
        loading_container.place(relx=0.5, rely=0.5, anchor="center")
        
        self.thumb_label = ctk.CTkLabel(loading_container, text="Loading...", 
            font=ctk.CTkFont(size=13), text_color="gray")
        self.thumb_label.pack()
        
        self.start_btn.configure(state="disabled", fg_color="gray", hover_color="gray")
        threading.Thread(target=fetch, daemon=True).start()
    
    def on_thumbnail_error(self):
        # Clear image reference properly before showing error
        self.current_thumbnail = None
        # Recreate placeholder with error message
        for widget in self.thumb_frame.winfo_children():
            widget.destroy()
        
        preview_container = ctk.CTkFrame(self.thumb_frame, fg_color="transparent")
        preview_container.place(relx=0.5, rely=0.5, anchor="center")
        
        self.thumb_label = ctk.CTkLabel(preview_container, 
            text="⚠️ Could not load thumbnail\nPlease check the URL", 
            font=ctk.CTkFont(size=13), text_color="gray", justify="center")
        self.thumb_label.pack()
        
        self.start_btn.configure(state="disabled", fg_color="gray", hover_color="gray")
    
    def show_thumbnail(self, img):
        try:
            # Clear the preview container and show thumbnail
            for widget in self.thumb_frame.winfo_children():
                widget.destroy()
            
            # Create image with proper size
            ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=img.size)
            self.current_thumbnail = ctk_img
            
            # Show thumbnail centered
            self.thumb_label = ctk.CTkLabel(self.thumb_frame, image=ctk_img, text="")
            self.thumb_label.place(relx=0.5, rely=0.5, anchor="center")
            
            # Update start button state (checks both URL and cookies)
            self.update_start_button_state()
        except Exception as e:
            debug_log(f"Error showing thumbnail: {e}")
            # If thumbnail fails, still update button state
            self.update_start_button_state()

    def start_processing(self):
        # Disable button during validation
        self.start_btn.configure(state="disabled", text="Validating...")
        
        def validate_and_start():
            try:
                from openai import OpenAI
                
                # Validate Highlight Finder (required for all processing)
                ai_providers = self.config.get("ai_providers", {})
                hf_config = ai_providers.get("highlight_finder", {})
                hf_api_key = hf_config.get("api_key", "").strip()
                hf_base_url = hf_config.get("base_url", "https://api.openai.com/v1").strip()
                hf_model = hf_config.get("model", "").strip()
                
                if not hf_api_key or not hf_model:
                    self.after(0, lambda: self._on_validation_failed(
                        "Highlight Finder API is not configured!\n\n" +
                        "This is required to find viral moments in videos.\n\n" +
                        "Please configure it in Settings → AI API Settings → Highlight Finder"))
                    return
                
                # Test Highlight Finder API
                try:
                    hf_client = OpenAI(api_key=hf_api_key, base_url=hf_base_url)
                    
                    # Try to list models to verify API key and model availability
                    try:
                        hf_models = hf_client.models.list()
                        hf_available = [m.id for m in hf_models.data]
                        
                        if hf_model not in hf_available:
                            self.after(0, lambda: self._on_validation_failed(
                                f"Highlight Finder model '{hf_model}' is not available!\n\n" +
                                "Please check your configuration in:\n" +
                                "Settings → AI API Settings → Highlight Finder"))
                            return
                    except Exception as list_error:
                        # If models.list() fails, the API key might still be valid
                        # Some providers don't support models.list()
                        # Just verify the API key is not empty and continue
                        pass
                    
                except Exception as e:
                    self.after(0, lambda: self._on_validation_failed(
                        f"Highlight Finder API validation failed!\n\n" +
                        f"Error: {str(e)[:100]}\n\n" +
                        "Please check your configuration in:\n" +
                        "Settings → AI API Settings → Highlight Finder"))
                    return
                
                # All validations passed, proceed with processing
                self.after(0, self._start_processing_validated)
                
            except Exception as e:
                err_msg = f"Validation error: {str(e)[:100]}"
                self.after(0, lambda msg=err_msg: self._on_validation_failed(msg))
        
        threading.Thread(target=validate_and_start, daemon=True).start()
    
    def _on_validation_failed(self, error_msg):
        """Handle validation failure"""
        self.start_btn.configure(state="normal", text="Find Highlights")
        messagebox.showerror("Validation Failed", error_msg)
    
    def _start_processing_validated(self):
        """Start processing after validation passed"""
        self.start_btn.configure(state="normal", text="Find Highlights")
        
        # Legacy validation (backward compatibility)
        if not self.client:
            messagebox.showerror("Error", "Configure API settings first!\nClick ⚙️ button.")
            return
        
        url = self.url_var.get().strip()
        if not extract_video_id(url):
            messagebox.showerror("Error", "Enter a valid YouTube URL!")
            return
        try:
            num_clips = int(self.clips_var.get())
            if not 1 <= num_clips <= 10:
                raise ValueError()
        except:
            messagebox.showerror("Error", "Clips must be 1-10!")
            return
        
        # Get selected subtitle language (extract code from "id - Indonesian" format)
        subtitle_selection = self.subtitle_var.get()
        subtitle_lang = subtitle_selection.split(" - ")[0] if " - " in subtitle_selection else "id"
        
        # Reset UI
        self.processing = True
        self.cancelled = False
        self.token_usage = {"gpt_input": 0, "gpt_output": 0, "whisper_seconds": 0, "tts_chars": 0}
        self.token_usage_by_model = {}
        
        # Reset processing page UI
        self.pages["processing"].reset_ui()
        
        self.show_page("processing")
        
        output_dir = self.config.get("output_dir", str(OUTPUT_DIR))
        model = self.config.get("model", "gpt-4.1")
        
        # NEW FLOW: Only download subtitle + find highlights (no video download)
        threading.Thread(target=self.run_find_highlights, 
                        args=(url, num_clips, output_dir, model, subtitle_lang), 
                        daemon=True).start()
    
    def _apply_advanced_tools(self, core):
        """Push advanced-tools config (viral ranking, caption template, etc.) onto a core instance."""
        tools = self.config.get("advanced_tools", {})
        viral = tools.get("viral_ranking", {})
        clip_dur = self.config.get("clip_duration", {})
        try:
            core._viral_prefer_high = bool(viral.get("prefer_high_score", True))
            core._viral_ideal_duration = float(
                clip_dur.get("ideal", viral.get("ideal_duration", 45.0))
            )
            core._min_clip_duration = float(clip_dur.get("min", 30.0))
            core._max_clip_duration = float(clip_dur.get("max", 100.0))
        except Exception:
            pass
        # Caption template (Content-Quality Feature #8)
        ct = tools.get("caption_template", {})
        try:
            core.caption_template_name = ct.get("name", "capcut")
            cs = ct.get("chunk_size")
            core.caption_chunk_size = int(cs) if cs else None
            core.caption_font_override = ct.get("font_override", "auto")
        except Exception:
            pass
        return core
    
    def run_processing(self, url, num_clips, output_dir, model, add_captions, add_hook, subtitle_lang="id"):
        try:
            from clipper_core import AutoClipperCore
            
            # Wrapper for log callback that also logs to console in debug mode
            def log_with_debug(msg):
                debug_log(msg)
                self.after(0, lambda: self.update_status(msg))
            
            # Get system prompt from config
            # Priority: ai_providers.highlight_finder.system_message > root system_prompt
            ai_providers = self.config.get("ai_providers", {})
            highlight_finder = ai_providers.get("highlight_finder", {})
            system_prompt = highlight_finder.get("system_message") or self.config.get("system_prompt", None)
            
            temperature = self.config.get("temperature", 1.0)
            tts_model = self.config.get("tts_model", "tts-1")
            watermark_settings = self.config.get("watermark", {"enabled": False})
            credit_watermark_settings = self.config.get("credit_watermark", {"enabled": False})
            hook_style_settings = self.config.get("hook_style", {})
            
            # Get face tracking mode from config (set in settings page)
            face_tracking_mode = self.config.get("face_tracking_mode", "mediapipe")
            
            mediapipe_settings = self.config.get("mediapipe_settings", {
                "lip_activity_threshold": 0.15,
                "switch_threshold": 0.3,
                "min_shot_duration": 90,
                "center_weight": 0.3
            })
            
            core = AutoClipperCore(
                client=self.client,
                ffmpeg_path=get_ffmpeg_path(),
                ytdlp_path=get_ytdlp_path(),
                output_dir=output_dir,
                model=model,
                tts_model=tts_model,
                temperature=temperature,
                system_prompt=system_prompt,
                watermark_settings=watermark_settings,
                credit_watermark_settings=credit_watermark_settings,
                hook_style_settings=hook_style_settings,
                export_both_versions=self.config.get("export_both_versions", False),
                face_tracking_mode=face_tracking_mode,
                mediapipe_settings=mediapipe_settings,
                ai_providers=self.config.get("ai_providers"),
                subtitle_language=subtitle_lang,
                keyword_zoom_settings=self.config.get("keyword_zoom", {}),
                keyword_highlight_settings=self.config.get("keyword_highlight", {}),
                log_callback=log_with_debug,
                progress_callback=lambda s, p: self.after(0, lambda: self.update_progress(s, p)),
                token_callback=lambda a, b, c, d: self.after(0, lambda: self.update_tokens(a, b, c, d)),
                cancel_check=lambda: self.cancelled
            )
            
            # Enable GPU acceleration if configured
            gpu_settings = self.config.get("gpu_acceleration", {})
            if gpu_settings.get("enabled", False):
                core.enable_gpu_acceleration(True)
            
            self._apply_advanced_tools(core)
            
            core.process(url, num_clips, add_captions=add_captions, add_hook=add_hook)
            self._merge_token_usage_by_model(core)
            if not self.cancelled:
                self.after(0, self.on_complete)
        except Exception as e:
            error_msg = str(e)
            debug_log(f"ERROR: {error_msg}")
            
            # Log error to file with full traceback
            log_error(f"Processing failed for URL: {url}", e)
            
            if self.cancelled or "cancel" in error_msg.lower():
                self.after(0, self.on_cancelled)
            else:
                self.after(0, lambda: self.on_error(error_msg))

    def update_status(self, msg):
        self.pages["processing"].update_status(msg)
    
    def update_progress(self, status, progress):
        print(f"[DEBUG] update_progress called: status='{status}', progress={progress}")
        self.pages["processing"].update_status(status)
        
        # Update step indicators based on status text
        status_lower = status.lower()
        
        # Parse progress percentage from status if available
        progress_match = re.search(r'\((\d+(?:\.\d+)?)%\)|(\d+(?:\.\d+)?)%', status)
        if progress_match:
            step_progress = float(progress_match.group(1) or progress_match.group(2)) / 100
        else:
            step_progress = None
        
        print(f"[DEBUG] Parsed step_progress: {step_progress}")
        
        num_steps = len(self.steps)
        
        if "download" in status_lower or "processing downloaded" in status_lower or "subtitle" in status_lower:
            if step_progress is None:
                step_progress = 0.0
            self.steps[0].set_active(status, step_progress)
            for s in self.steps[1:]:
                s.reset()
        elif "transcrib" in status_lower:
            # AI transcription step (3-step mode: step index 1)
            self.steps[0].set_done("Downloaded")
            if num_steps >= 3:
                # 3-step mode: transcription is step 2
                if step_progress is None:
                    step_progress = 0.0
                self.steps[1].set_active(status, step_progress)
                self.steps[2].reset()
            elif num_steps >= 2:
                # 2-step mode fallback
                if step_progress is None:
                    step_progress = 0.0
                self.steps[1].set_active(status, step_progress)
        elif "highlight" in status_lower or "finding" in status_lower:
            self.steps[0].set_done("Downloaded")
            if num_steps >= 3:
                # 3-step mode: highlights is step 3
                self.steps[1].set_done("Transcribed")
                self.steps[2].set_active(status, step_progress)
            elif num_steps >= 2:
                # 2-step mode: highlights is step 2
                self.steps[1].set_active(status, step_progress)
        elif "complete" in status_lower:
            for step in self.steps:
                step.set_done("Complete")
    
    def update_tokens(self, gpt_in, gpt_out, whisper, tts):
        self.token_usage["gpt_input"] += gpt_in
        self.token_usage["gpt_output"] += gpt_out
        self.token_usage["whisper_seconds"] += whisper
        self.token_usage["tts_chars"] += tts
        
        # Update processing page display
        gpt_total = self.token_usage['gpt_input'] + self.token_usage['gpt_output']
        whisper_minutes = self.token_usage['whisper_seconds'] / 60
        tts_chars = self.token_usage['tts_chars']
        self.pages["processing"].update_tokens(gpt_total, whisper_minutes, tts_chars)
    
    def _merge_token_usage_by_model(self, core):
        """Merge a finished AutoClipperCore instance's per-model usage breakdown
        into the running session total (self.token_usage_by_model), so usage
        from multi-phase flows (highlight finding + clip processing use
        separate core instances) accumulates into a single summary."""
        try:
            for model_name, usage in getattr(core, "token_usage_by_model", {}).items():
                entry = self.token_usage_by_model.setdefault(model_name, {
                    "role": usage.get("role", model_name),
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "audio_seconds": 0.0,
                    "tts_chars": 0,
                })
                entry["prompt_tokens"] += usage.get("prompt_tokens", 0)
                entry["completion_tokens"] += usage.get("completion_tokens", 0)
                entry["audio_seconds"] += usage.get("audio_seconds", 0.0)
                entry["tts_chars"] += usage.get("tts_chars", 0)
        except Exception:
            pass
    
    def run_find_highlights(self, url, num_clips, output_dir, model, subtitle_lang="id"):
        """NEW: Phase 1 - Find highlights only (don't process yet)"""
        try:
            from clipper_core import AutoClipperCore, SubtitleNotFoundError
            
            # Wrapper for log callback
            def log_with_debug(msg):
                debug_log(msg)
                self.after(0, lambda: self.update_status(msg))
            
            # Get system prompt from config
            ai_providers = self.config.get("ai_providers", {})
            highlight_finder = ai_providers.get("highlight_finder", {})
            system_prompt = highlight_finder.get("system_message") or self.config.get("system_prompt", None)
            
            temperature = self.config.get("temperature", 1.0)
            
            core = AutoClipperCore(
                client=self.client,
                ffmpeg_path=get_ffmpeg_path(),
                ytdlp_path=get_ytdlp_path(),
                output_dir=output_dir,
                model=model,
                temperature=temperature,
                system_prompt=system_prompt,
                ai_providers=self.config.get("ai_providers"),
                subtitle_language=subtitle_lang,
                log_callback=log_with_debug,
                progress_callback=lambda s, p: self.after(0, lambda: self.update_progress(s, p)),
                token_callback=lambda a, b, c, d: self.after(0, lambda: self.update_tokens(a, b, c, d)),
                cancel_check=lambda: self.cancelled
            )
            
            self._apply_advanced_tools(core)
            
            try:
                # Call find_highlights_only (returns session data - subtitle only, no video)
                result = core.find_highlights_only(url, num_clips)
                self._merge_token_usage_by_model(core)
            except SubtitleNotFoundError as snf:
                # No subtitle found - can't proceed without video for Whisper
                if self.cancelled:
                    self.after(0, self.on_cancelled)
                    return
                
                self.after(0, lambda: self.on_error(
                    f"No subtitle available for language: {subtitle_lang.upper()}\n\n"
                    "This video doesn't have the selected subtitle.\n\n"
                    "Tips:\n"
                    "1. Go back and select a different subtitle language\n"
                    "2. Try a video that has subtitles available"
                ))
                return
            
            if not self.cancelled and result:
                # Store session data for later processing
                self.session_data = result
                
                # Navigate to highlight selection page
                self.after(0, self.show_highlight_selection)
            elif self.cancelled:
                self.after(0, self.on_cancelled)
                
        except Exception as e:
            error_msg = str(e)
            debug_log(f"ERROR: {error_msg}")
            log_error(f"Find highlights failed for URL: {url}", e)
            
            if self.cancelled or "cancel" in error_msg.lower():
                self.after(0, self.on_cancelled)
            else:
                self.after(0, lambda: self.on_error(error_msg))
    
    def start_whisper_fallback_processing(self):
        """Validate inputs and launch the AI-transcription (Whisper) highlight flow.

        Triggered by the 'Find Highlights with AI (Whisper)' button shown when a
        video has no subtitle. Downloads the full video, transcribes it with the
        Caption Maker (Whisper) API, then finds highlights.
        """
        url = self.url_var.get().strip()
        if not extract_video_id(url):
            messagebox.showerror("Error", "Enter a valid YouTube URL!")
            return
        
        # Caption Maker (Whisper) is mandatory for this path
        ai_providers = self.config.get("ai_providers", {})
        cm_config = ai_providers.get("caption_maker", {})
        cm_api_key = cm_config.get("api_key", "").strip()
        if not cm_api_key:
            messagebox.showerror(
                "Caption Maker Not Configured",
                "AI transcription needs the Caption Maker (Whisper) API.\n\n"
                "Please set it up in:\n"
                "Settings → AI API Settings → Caption Maker"
            )
            return
        
        # Highlight Finder is also required
        hf_config = ai_providers.get("highlight_finder", {})
        if not hf_config.get("api_key", "").strip() or not hf_config.get("model", "").strip():
            messagebox.showerror(
                "Highlight Finder Not Configured",
                "Finding highlights needs the Highlight Finder API.\n\n"
                "Please set it up in:\nSettings → AI API Settings → Highlight Finder"
            )
            return
        
        # Clip count validation
        try:
            num_clips = int(self.clips_var.get())
            if not 1 <= num_clips <= 10:
                raise ValueError()
        except Exception:
            messagebox.showerror("Error", "Clips must be 1-10!")
            return
        
        # Desired language for transcription hint (from subtitle dropdown, e.g. "id")
        subtitle_selection = self.subtitle_var.get()
        subtitle_lang = subtitle_selection.split(" - ")[0] if " - " in subtitle_selection else "id"
        # If the only option was the "none" fallback, default to Indonesian
        if not subtitle_lang or subtitle_lang == "none":
            subtitle_lang = "id"
        
        whisper_model = self.whisper_model_var.get().strip() or "whisper-large-v3-turbo"
        
        # Reset UI
        self.processing = True
        self.cancelled = False
        self.token_usage = {"gpt_input": 0, "gpt_output": 0, "whisper_seconds": 0, "tts_chars": 0}
        self.token_usage_by_model = {}
        
        # Use the 3-step transcription layout (Download → Transcribe → Find Highlights)
        self.pages["processing"].switch_to_transcription_mode()
        self.steps = self.pages["processing"].steps
        self.pages["processing"].reset_ui()
        # reset_ui resets the step cards but keeps the 3-step layout intact
        self.pages["processing"].update_status("Downloading video for AI transcription...")
        
        self.show_page("processing")
        
        output_dir = self.config.get("output_dir", str(OUTPUT_DIR))
        model = self.config.get("model", "gpt-4.1")
        
        threading.Thread(
            target=self.run_whisper_fallback,
            args=(url, num_clips, output_dir, model, subtitle_lang, whisper_model),
            daemon=True
        ).start()
    
    def run_whisper_fallback(self, url, num_clips, output_dir, model, subtitle_lang, whisper_model):
        """Background worker: download video → transcribe with Whisper → find highlights."""
        try:
            from clipper_core import AutoClipperCore
            
            def log_with_debug(msg):
                debug_log(msg)
                self.after(0, lambda: self.update_status(msg))
            
            ai_providers = self.config.get("ai_providers", {})
            highlight_finder = ai_providers.get("highlight_finder", {})
            system_prompt = highlight_finder.get("system_message") or self.config.get("system_prompt", None)
            temperature = self.config.get("temperature", 1.0)
            
            # Override the Caption Maker (Whisper) model with the user's choice for this run
            import copy
            ai_providers_override = copy.deepcopy(ai_providers)
            ai_providers_override.setdefault("caption_maker", {})["model"] = whisper_model
            
            core = AutoClipperCore(
                client=self.client,
                ffmpeg_path=get_ffmpeg_path(),
                ytdlp_path=get_ytdlp_path(),
                output_dir=output_dir,
                model=model,
                temperature=temperature,
                system_prompt=system_prompt,
                ai_providers=ai_providers_override,
                subtitle_language=subtitle_lang,
                log_callback=log_with_debug,
                progress_callback=lambda s, p: self.after(0, lambda: self.update_progress(s, p)),
                token_callback=lambda a, b, c, d: self.after(0, lambda: self.update_tokens(a, b, c, d)),
                cancel_check=lambda: self.cancelled
            )
            
            self._apply_advanced_tools(core)
            
            result = core.find_highlights_only_with_whisper(url, num_clips)
            self._merge_token_usage_by_model(core)
            
            if not self.cancelled and result:
                self.session_data = result
                self.after(0, self.show_highlight_selection)
            elif self.cancelled:
                self.after(0, self.on_cancelled)
        
        except Exception as e:
            error_msg = str(e)
            debug_log(f"ERROR (Whisper fallback): {error_msg}")
            log_error(f"Whisper fallback failed for URL: {url}", e)
            
            if self.cancelled or "cancel" in error_msg.lower():
                self.after(0, self.on_cancelled)
            else:
                self.after(0, lambda: self.on_error(error_msg))
    
    def _show_whisper_fallback_dialog(self, core, snf_error, num_clips: int):
        """Show dialog asking user if they want to use Whisper API for transcription.
        
        Called on the main thread when SubtitleNotFoundError is caught.
        """
        # Update processing page to show no subtitle found
        self.steps[0].set_done("Downloaded (no subtitle)")
        self.pages["processing"].update_status("No subtitle found for this video.")
        
        # Check if Caption Maker is configured
        ai_providers = self.config.get("ai_providers", {})
        cm_config = ai_providers.get("caption_maker", {})
        cm_api_key = cm_config.get("api_key", "").strip()
        
        if not cm_api_key:
            self.on_error(
                "No subtitle found for this video.\n\n"
                "You can use AI transcription (Whisper API) as a fallback,\n"
                "but Caption Maker is not configured yet.\n\n"
                "Please set it up in:\n"
                "Settings → AI API Settings → Caption Maker"
            )
            return
        
        # Bring window to front so dialog is visible
        self.lift()
        self.focus_force()
        
        # Show confirmation dialog
        result = messagebox.askyesno(
            "No Subtitle Found",
            "No subtitle available for this video.\n\n"
            "Would you like to use AI transcription (Whisper API) instead?\n\n"
            "This will use your Caption Maker API to transcribe the full video audio.\n"
            "Note: This may take a while and will consume Whisper API credits.",
            icon="question"
        )
        
        if result:
            # Switch processing page to 3-step transcription mode
            self.pages["processing"].switch_to_transcription_mode()
            # Refresh self.steps reference
            self.steps = self.pages["processing"].steps
            
            threading.Thread(
                target=self._run_whisper_transcription,
                args=(core, snf_error.video_path, snf_error.video_info, 
                      num_clips, snf_error.session_dir),
                daemon=True
            ).start()
        else:
            self.on_error(
                "No subtitle available for this video.\n\n"
                "Tips:\n"
                "1. Check available subtitles using 'Check Subtitles'\n"
                "2. Try a different subtitle language\n"
                "3. Use a video that has subtitles"
            )
    
    def _run_whisper_transcription(self, core, video_path: str, video_info: dict, 
                                    num_clips: int, session_dir: str):
        """Run Whisper transcription fallback in background thread."""
        try:
            result = core.find_highlights_with_transcription(
                video_path, video_info, num_clips, session_dir
            )
            
            if not self.cancelled and result:
                self.session_data = result
                self.after(0, self.show_highlight_selection)
            elif self.cancelled:
                self.after(0, self.on_cancelled)
                
        except Exception as e:
            error_msg = str(e)
            debug_log(f"ERROR (Whisper fallback): {error_msg}")
            log_error(f"Whisper transcription fallback failed", e)
            
            if self.cancelled or "cancel" in error_msg.lower():
                self.after(0, self.on_cancelled)
            else:
                self.after(0, lambda: self.on_error(error_msg))
    
    def show_highlight_selection(self):
        """Show highlight selection page with found highlights"""
        if not self.session_data:
            messagebox.showerror("Error", "No highlight data available")
            self.show_page("home")
            return
        
        # Set highlights in selection page (no video_path needed)
        self.pages["highlight_selection"].set_highlights(
            self.session_data["highlights"],
            self.session_data["session_dir"]
        )
        
        # Show the page
        self.show_page("highlight_selection")
        
        # Reset processing flag
        self.processing = False
    
    def resume_session(self, session_data: dict):
        """Resume a previous session"""
        # Store session data
        self.session_data = session_data
        
        # Navigate to highlight selection page
        self.show_highlight_selection()
    
    def load_session_clips(self, clips_dir: Path):
        """Load clips from a session's clips folder and show results page"""
        # Change back button to go to session browser instead of processing
        self.pages["results"].set_back_callback(lambda: self.show_page("session_browser"))
        
        # Load clips from the specific directory
        self.pages["results"].load_clips(clips_dir)
        
        # Show results page
        self.pages["results"].show_results()
        self.show_page("results")
    
    def open_manual_clip_mode(self):
        """Open the manual clip page, pre-filling the URL from the home page."""
        url = self.url_var.get().strip()
        if not extract_video_id(url):
            messagebox.showerror("Invalid URL", "Please enter a valid YouTube URL first.")
            return
        self.pages["manual_clip"].set_url(url)
        self.show_page("manual_clip")
    
    def start_manual_clipping(self, url: str, clips: list, add_captions: bool = False, add_hook: bool = False):
        """Start manual clipping: create session, then reuse the clipping pipeline."""
        if not extract_video_id(url):
            messagebox.showerror("Error", "Enter a valid YouTube URL!")
            return
        
        # Store enhancement options
        self.add_captions = add_captions
        self.add_hook = add_hook
        
        # Reset UI for clipping
        self.processing = True
        self.cancelled = False
        self.token_usage_by_model = {}
        
        self.pages["clipping"].reset_ui()
        self.show_page("clipping")
        
        threading.Thread(
            target=self.run_manual_clipping,
            args=(url, clips, add_captions, add_hook),
            daemon=True
        ).start()
    
    def run_manual_clipping(self, url: str, clips: list, add_captions: bool = False, add_hook: bool = False):
        """Background worker: create a manual session, then process the user-defined clips."""
        try:
            from clipper_core import AutoClipperCore
            
            self.total_clips = len(clips)
            self.current_clip = 0
            
            def log_with_debug(msg):
                debug_log(msg)
                self.after(0, lambda: self.update_clipping_status(msg))
            
            ai_providers = self.config.get("ai_providers", {})
            highlight_finder = ai_providers.get("highlight_finder", {})
            system_prompt = highlight_finder.get("system_message") or self.config.get("system_prompt", None)
            
            temperature = self.config.get("temperature", 1.0)
            tts_model = self.config.get("tts_model", "tts-1")
            watermark_settings = self.config.get("watermark", {"enabled": False})
            credit_watermark_settings = self.config.get("credit_watermark", {"enabled": False})
            hook_style_settings = self.config.get("hook_style", {})
            face_tracking_mode = self.config.get("face_tracking_mode", "mediapipe")
            mediapipe_settings = self.config.get("mediapipe_settings", {
                "lip_activity_threshold": 0.15,
                "switch_threshold": 0.3,
                "min_shot_duration": 90,
                "center_weight": 0.3
            })
            
            output_dir = self.config.get("output_dir", str(OUTPUT_DIR))
            model = self.config.get("model", "gpt-4.1")
            
            core = AutoClipperCore(
                client=self.client,
                ffmpeg_path=get_ffmpeg_path(),
                ytdlp_path=get_ytdlp_path(),
                output_dir=output_dir,
                model=model,
                tts_model=tts_model,
                temperature=temperature,
                system_prompt=system_prompt,
                watermark_settings=watermark_settings,
                credit_watermark_settings=credit_watermark_settings,
                hook_style_settings=hook_style_settings,
                export_both_versions=self.config.get("export_both_versions", False),
                face_tracking_mode=face_tracking_mode,
                mediapipe_settings=mediapipe_settings,
                ai_providers=self.config.get("ai_providers"),
                subtitle_language="id",
                keyword_zoom_settings=self.config.get("keyword_zoom", {}),
                keyword_highlight_settings=self.config.get("keyword_highlight", {}),
                progress_callback=lambda s, p: self.after(0, lambda: self.update_clipping_progress(s, p)),
                token_callback=lambda a, b, c, d: None,
                cancel_check=lambda: self.cancelled
            )
            
            # Enable GPU acceleration if configured
            gpu_settings = self.config.get("gpu_acceleration", {})
            if gpu_settings.get("enabled", False):
                core.enable_gpu_acceleration(True)
            
            self._apply_advanced_tools(core)
            
            # Step 1: Create manual session (fetches video info only)
            session_data = core.create_manual_session(url)
            if self.cancelled or not session_data:
                self.after(0, self.on_clipping_cancelled)
                return
            
            # Store session data so downstream code (browse/results) can use it
            self.session_data = session_data
            
            # Step 2: Process the user-defined clips via the existing pipeline
            core.process_selected_highlights(
                url,
                clips,
                session_data["session_dir"],
                add_captions=add_captions,
                add_hook=add_hook
            )
            self._merge_token_usage_by_model(core)
            
            if not self.cancelled:
                self.after(0, self.on_clipping_complete)
                
        except Exception as e:
            error_msg = str(e)
            debug_log(f"ERROR (manual clipping): {error_msg}")
            log_error(f"Manual clipping failed for URL: {url}", e)
            
            if self.cancelled or "cancel" in error_msg.lower():
                self.after(0, self.on_clipping_cancelled)
            else:
                self.after(0, lambda: self.on_clipping_error(error_msg))
    
    def process_selected_highlights(self, selected_highlights: list, add_captions: bool = False, add_hook: bool = False):
        """Phase 2: Process selected highlights.

        New flow (has URL): launches per-clip threads for async processing;
        cards pop up on the clipping page as each clip finishes.
        Old flow (no URL, has video_path): falls back to sequential processing.
        """
        if not self.session_data:
            messagebox.showerror("Error", "No session data available")
            return
        
        has_url = bool(self.session_data.get("url", ""))
        has_video = bool(self.session_data.get("video_path", ""))
        
        if not has_url and not has_video:
            messagebox.showerror("Error",
                "This session is missing both URL and video path.\n\n"
                "Please start a new session from the home page.")
            return

        if not has_url and has_video:
            video_path = self.session_data["video_path"]
            if not Path(video_path).exists():
                messagebox.showerror("Error",
                    "This is an old session and the video file no longer exists.\n\n"
                    "Please start a new session from the home page.")
                return
            # Fall through to sequential path below

        self.add_captions = add_captions
        self.add_hook = add_hook
        self.processing = True
        self.cancelled = False

        # Reset clipping page UI
        self.pages["clipping"].reset_ui()
        self.show_page("clipping")

        if has_url:
            # ===== ASYNC PATH (new flow) =====
            import queue as q_module
            from async_processor import launch_async_clips

            task_queue = q_module.Queue()
            self._async_task_queue = task_queue

            def log_async(msg):
                debug_log(msg)
                self.after(0, lambda: self.update_clipping_status(msg))

            # Wire the clipping page to receive completed cards
            self.pages["clipping"].set_task_queue(
                task_queue, len(selected_highlights),
                on_card_upload=lambda task, platform: self._upload_card_clip(task, platform),
                on_card_seo=lambda task: self._generate_card_seo(task),
                on_all_done=lambda: self._on_async_clipping_all_done(),
            )

            launch_async_clips(
                app_ref=self,
                highlights=selected_highlights,
                task_queue=task_queue,
                log_callback=log_async,
                add_captions=add_captions,
                add_hook=add_hook,
            )
        else:
            # ===== SEQUENTIAL PATH (old flow, backward compat) =====
            threading.Thread(
                target=self.run_process_selected,
                args=(selected_highlights,),
                daemon=True
            ).start()
    
    def run_process_selected(self, selected_highlights: list):
        """Process selected highlights in background thread"""
        try:
            from clipper_core import AutoClipperCore
            
            # Store total clips for progress tracking
            self.total_clips = len(selected_highlights)
            self.current_clip = 0
            
            # Wrapper for log callback with clipping progress
            def log_with_debug(msg):
                debug_log(msg)
                self.after(0, lambda: self.update_clipping_status(msg))
            
            # Get config
            ai_providers = self.config.get("ai_providers", {})
            highlight_finder = ai_providers.get("highlight_finder", {})
            system_prompt = highlight_finder.get("system_message") or self.config.get("system_prompt", None)
            
            temperature = self.config.get("temperature", 1.0)
            tts_model = self.config.get("tts_model", "tts-1")
            watermark_settings = self.config.get("watermark", {"enabled": False})
            credit_watermark_settings = self.config.get("credit_watermark", {"enabled": False})
            hook_style_settings = self.config.get("hook_style", {})
            face_tracking_mode = self.config.get("face_tracking_mode", "mediapipe")
            mediapipe_settings = self.config.get("mediapipe_settings", {
                "lip_activity_threshold": 0.15,
                "switch_threshold": 0.3,
                "min_shot_duration": 90,
                "center_weight": 0.3
            })
            
            output_dir = self.config.get("output_dir", str(OUTPUT_DIR))
            model = self.config.get("model", "gpt-4.1")
            
            core = AutoClipperCore(
                client=self.client,
                ffmpeg_path=get_ffmpeg_path(),
                ytdlp_path=get_ytdlp_path(),
                output_dir=output_dir,
                model=model,
                tts_model=tts_model,
                temperature=temperature,
                system_prompt=system_prompt,
                watermark_settings=watermark_settings,
                credit_watermark_settings=credit_watermark_settings,
                hook_style_settings=hook_style_settings,
                export_both_versions=self.config.get("export_both_versions", False),
                face_tracking_mode=face_tracking_mode,
                mediapipe_settings=mediapipe_settings,
                ai_providers=self.config.get("ai_providers"),
                subtitle_language="id",  # Already downloaded
                keyword_zoom_settings=self.config.get("keyword_zoom", {}),
                keyword_highlight_settings=self.config.get("keyword_highlight", {}),
                progress_callback=lambda s, p: self.after(0, lambda: self.update_clipping_progress(s, p)),
                token_callback=lambda a, b, c, d: None,  # No token tracking for clipping
                cancel_check=lambda: self.cancelled
            )
            
            # Enable GPU acceleration if configured
            gpu_settings = self.config.get("gpu_acceleration", {})
            if gpu_settings.get("enabled", False):
                core.enable_gpu_acceleration(True)
            
            self._apply_advanced_tools(core)
            
            # Restore channel name from session data so the credit watermark
            # (if enabled) is actually burned into the clips. This core is a
            # fresh instance whose channel_name defaults to "".
            saved_info = self.session_data.get("video_info", {}) or {}
            core.channel_name = (
                saved_info.get("channel")
                or saved_info.get("channel_name")
                or ""
            )
            
            # Process selected highlights
            # New flow: download sections per clip using URL
            # Old flow (backward compat): use existing video_path
            session_url = self.session_data.get("url", "")
            session_video_path = self.session_data.get("video_path", "")
            
            if session_url:
                # New flow: download video sections per clip
                core.process_selected_highlights(
                    session_url,
                    selected_highlights,
                    self.session_data["session_dir"],
                    add_captions=self.add_captions,
                    add_hook=self.add_hook
                )
            elif session_video_path:
                # Old flow (backward compat): process from existing video
                # Use the old method signature with video_path
                self._process_old_session(core, session_video_path, selected_highlights)
            
            self._merge_token_usage_by_model(core)
            
            if not self.cancelled:
                self.after(0, self.on_clipping_complete)
                
        except Exception as e:
            error_msg = str(e)
            debug_log(f"ERROR: {error_msg}")
            log_error(f"Process selected highlights failed", e)
            
            if self.cancelled or "cancel" in error_msg.lower():
                self.after(0, self.on_clipping_cancelled)
            else:
                self.after(0, lambda: self.on_clipping_error(error_msg))
    
    def _process_old_session(self, core, video_path: str, selected_highlights: list):
        """Backward compatibility: process clips from an already-downloaded video (old session format)"""
        from pathlib import Path
        
        session_dir = Path(self.session_data["session_dir"])
        clips_dir = session_dir / "clips"
        clips_dir.mkdir(parents=True, exist_ok=True)
        
        total_clips = len(selected_highlights)
        for i, highlight in enumerate(selected_highlights, 1):
            if self.cancelled:
                return
            
            clip_folder = clips_dir / f"clip_{i:03d}"
            clip_folder.mkdir(parents=True, exist_ok=True)
            
            original_output_dir = core.output_dir
            core.output_dir = clip_folder.parent
            
            try:
                core.process_clip(video_path, highlight, i, total_clips,
                                add_captions=self.add_captions, add_hook=self.add_hook,
                                pre_cut=False)
            finally:
                core.output_dir = original_output_dir
        
        core.set_progress("Cleaning up...", 0.95)
        core.cleanup()
        core.set_progress("Complete!", 1.0)
    
    def update_clipping_status(self, msg: str):
        """Update clipping page status"""
        self.pages["clipping"].update_status(msg)
    
    def update_clipping_progress(self, status: str, progress: float):
        """Update clipping progress from clipper_core"""
        # Always update the progress bar with the raw progress value
        # (caller computes overall progress correctly)
        self.pages["clipping"].set_progress_value(progress)
        
        # Parse status to extract clip number and title
        # Format: "Clip 1/3: Converting to portrait... (50%)"
        if "Clip " in status:
            try:
                # Extract clip number
                clip_part = status.split("Clip ")[1].split(":")[0]  # "1/3"
                current = int(clip_part.split("/")[0])
                total = int(clip_part.split("/")[1])
                
                # Extract title (everything after "Clip X/Y: " and before " (")
                title_part = status.split(": ", 1)[1]
                if " (" in title_part:
                    title = title_part.split(" (")[0]
                else:
                    title = title_part
                
                # Update clip counter text
                self.pages["clipping"].update_progress(current, total, title)
            except:
                pass
        
        # Always update status label and step indicators
        self.pages["clipping"].update_status(status)
    
    def cancel_processing(self):
        if messagebox.askyesno("Cancel", "Are you sure you want to cancel?"):
            self.cancelled = True
            # Update both pages
            if "processing" in self.pages:
                self.pages["processing"].update_status("⚠️ Cancelling... please wait")
                self.pages["processing"].cancel_btn.configure(state="disabled")
            if "clipping" in self.pages:
                self.pages["clipping"].update_status("⚠️ Cancelling... please wait")
                self.pages["clipping"].cancel_btn.configure(state="disabled")
    
    def on_cancelled(self):
        """Called when processing is cancelled"""
        self.processing = False
        self.pages["processing"].on_cancelled()
    
    def on_clipping_cancelled(self):
        """Called when clipping is cancelled"""
        self.processing = False
        self.pages["clipping"].on_cancelled()
    
    def on_complete(self):
        self.processing = False
        self.pages["processing"].on_complete()
        
        # Load created clips in results page
        self.pages["results"].load_clips()

        # Auto-generate SEO metadata (title, description, trending tags)
        self._maybe_auto_generate_seo()
    
    def on_clipping_complete(self):
        """Called when sequential clipping completes successfully"""
        self.processing = False
        self.pages["clipping"].on_complete()
        self._maybe_auto_generate_seo()

    def _on_async_clipping_all_done(self):
        """Called when ALL async per-clip threads have finished."""
        self.processing = False
        self._maybe_auto_generate_seo()

    def show_seo_metadata(self):
        """Open SEO metadata dialog for clips in the current session"""
        if not self.session_data:
            messagebox.showerror("Error", "No session data available")
            return
        
        clips = self._session_clips()
        if not clips:
            messagebox.showerror("Error", "No processed clips found")
            return
        
        yt_client = self.get_youtube_client()
        ai_providers = self.config.get("ai_providers", {})
        yt_config = ai_providers.get("youtube_title_maker", {})
        model = yt_config.get("model", self.config.get("model", "gpt-4.1"))
        temperature = self.config.get("temperature", 1.0)
        
        from dialogs.seo_metadata import SEOMetadataDialog
        SEOMetadataDialog(self, clips, yt_client, model, temperature)
    
    def _session_clips(self) -> list:
        """Collect clip dicts from current session, same format as show_seo_metadata.
        Returns list of {folder, video, title, hook_text} or empty list.
        """
        if not self.session_data:
            return []
        session_dir = Path(self.session_data.get("session_dir", ""))
        clips_dir = session_dir / "clips"
        if not clips_dir.exists():
            return []
        clips = []
        for top in sorted(d for d in clips_dir.iterdir() if d.is_dir()):
            # process_clip writes into top/{timestamp}-{index}/master.mp4
            master_file = top / "master.mp4"
            data_file = top / "data.json"
            if data_file.exists() and master_file.exists():
                pass  # flat layout
            else:
                # nested layout: search one level deeper
                for sub in sorted(top.iterdir(), reverse=True):
                    if sub.is_dir():
                        master_file = sub / "master.mp4"
                        data_file = sub / "data.json"
                        if data_file.exists() and master_file.exists():
                            break
                else:
                    continue
            try:
                with open(data_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                clips.append({
                    "folder": master_file.parent,
                    "video": master_file,
                    "title": data.get("title", "Untitled"),
                    "hook_text": data.get("hook_text", data.get("title", "")),
                })
            except:
                pass
        return clips

    def upload_session_to_youtube(self):
        """Upload all session clips to YouTube, one dialog at a time"""
        from utils.logger import debug_log
        debug_log("[Upload] upload_session_to_youtube called")
        clips = self._session_clips()
        if not clips:
            debug_log("[Upload] _session_clips returned empty")
            from utils.helpers import get_app_dir
            debug_log(f"[Upload] session_data={self.session_data}")
            if self.session_data:
                sd = Path(self.session_data.get("session_dir", ""))
                debug_log(f"[Upload] session_dir={sd}, clips_dir exists={ (sd/'clips').exists() }")
            messagebox.showerror("Error",
                "No processed clips found in this session.\n\n"
                "Make sure clips were created successfully in:\n"
                f"{Path(self.session_data.get('session_dir', '?')).resolve() if self.session_data else 'N/A'}")
            return

        try:
            from youtube_uploader import YouTubeUploader
            uploader = YouTubeUploader()
            if not uploader.is_configured():
                messagebox.showerror("Error", "YouTube not configured.\nPlease add client_secret.json to app folder.")
                return
            if not uploader.is_authenticated():
                messagebox.showinfo("Connect YouTube", "Please connect your YouTube account first.\nGo to Settings → YouTube tab.")
                return
        except ImportError:
            messagebox.showerror("Error", "YouTube upload module not available.\nInstall: pip install google-api-python-client google-auth-oauthlib")
            return
        except Exception as e:
            messagebox.showerror("Error", f"YouTube error: {str(e)}")
            return

        yt_client = self.get_youtube_client()
        ai_providers = self.config.get("ai_providers", {})
        yt_config = ai_providers.get("youtube_title_maker", {})
        model = yt_config.get("model", self.config.get("model", "gpt-4.1"))
        temperature = self.config.get("temperature", 1.0)

        try:
            from dialogs.youtube_upload import YouTubeUploadDialog
            YouTubeUploadDialog(self, clips[0], yt_client, model, temperature)
        except Exception as e:
            messagebox.showerror("Upload Error", f"Failed to open YouTube dialog:\n{str(e)}")

    def upload_session_to_facebook(self):
        """Upload all session clips to Facebook, one dialog at a time"""
        from utils.logger import debug_log
        debug_log("[Upload] upload_session_to_facebook called")
        clips = self._session_clips()
        if not clips:
            debug_log("[Upload] _session_clips returned empty")
            messagebox.showerror("Error",
                "No processed clips found in this session.\n\n"
                f"Session dir: {self.session_data.get('session_dir', '?') if self.session_data else 'N/A'}")
            return

        try:
            from facebook_uploader import FacebookUploader
            fb = FacebookUploader()
            if not fb.is_configured():
                messagebox.showerror("Error", "Facebook not configured.\nPlease set App ID & App Secret in Settings → Facebook API.")
                return
            if not fb.is_authenticated():
                messagebox.showinfo("Connect Facebook", "Please connect your Facebook account first.\nGo to Settings → Facebook API.")
                return
        except ImportError:
            messagebox.showerror("Error", "Facebook upload module not available.\nInstall: pip install requests")
            return
        except Exception as e:
            messagebox.showerror("Error", f"Facebook error: {str(e)}")
            return

        yt_client = self.get_youtube_client()
        ai_providers = self.config.get("ai_providers", {})
        yt_config = ai_providers.get("youtube_title_maker", {})
        model = yt_config.get("model", self.config.get("model", "gpt-4.1"))
        temperature = self.config.get("temperature", 1.0)

        try:
            from dialogs.facebook_upload import FacebookUploadDialog
            FacebookUploadDialog(self, clips[0], yt_client, model, temperature)
        except Exception as e:
            messagebox.showerror("Upload Error", f"Failed to open Facebook dialog:\n{str(e)}")

    def _upload_single_clip_youtube(self, task):
        """Open YouTube upload dialog for a single clip card."""
        if not task or not task.video_path:
            messagebox.showerror("Error", "No video file for this clip")
            return
        video = task.video_path
        if task.folder:
            hooked = task.folder / "master_hooked.mp4"
            if hooked.exists():
                video = hooked
        clip = {
            "folder": task.folder,
            "video": video,
            "title": task.title,
            "hook_text": task.hook_text,
        }
        try:
            from youtube_uploader import YouTubeUploader
            uploader = YouTubeUploader()
            if not uploader.is_configured():
                messagebox.showerror("Error", "YouTube not configured.\nPlease add client_secret.json to app folder.")
                return
            if not uploader.is_authenticated():
                messagebox.showinfo("Connect YouTube", "Please connect your YouTube account first.\nGo to Settings → YouTube tab.")
                return
        except ImportError:
            messagebox.showerror("Error", "YouTube upload module not available.\nInstall: pip install google-api-python-client google-auth-oauthlib")
            return
        except Exception as e:
            messagebox.showerror("Error", f"YouTube error: {str(e)}")
            return

        yt_client = self.get_youtube_client()
        ai_providers = self.config.get("ai_providers", {})
        yt_config = ai_providers.get("youtube_title_maker", {})
        model = yt_config.get("model", self.config.get("model", "gpt-4.1"))
        temperature = self.config.get("temperature", 1.0)

        try:
            from dialogs.youtube_upload import YouTubeUploadDialog
            YouTubeUploadDialog(self, clip, yt_client, model, temperature)
        except Exception as e:
            messagebox.showerror("Upload Error", f"Failed to open YouTube dialog:\n{str(e)}")

    def _upload_single_clip_facebook(self, task):
        """Open Facebook upload dialog for a single clip card."""
        if not task or not task.video_path:
            messagebox.showerror("Error", "No video file for this clip")
            return
        video = task.video_path
        if task.folder:
            hooked = task.folder / "master_hooked.mp4"
            if hooked.exists():
                video = hooked
        clip = {
            "folder": task.folder,
            "video": video,
            "title": task.title,
            "hook_text": task.hook_text,
        }
        try:
            from facebook_uploader import FacebookUploader
            fb = FacebookUploader()
            if not fb.is_configured():
                messagebox.showerror("Error", "Facebook not configured.\nPlease set App ID & App Secret in Settings → Facebook API.")
                return
            if not fb.is_authenticated():
                messagebox.showinfo("Connect Facebook", "Please connect your Facebook account first.\nGo to Settings → Facebook API.")
                return
        except ImportError:
            messagebox.showerror("Error", "Facebook upload module not available.\nInstall: pip install requests")
            return
        except Exception as e:
            messagebox.showerror("Error", f"Facebook error: {str(e)}")
            return

        yt_client = self.get_youtube_client()
        ai_providers = self.config.get("ai_providers", {})
        yt_config = ai_providers.get("youtube_title_maker", {})
        model = yt_config.get("model", self.config.get("model", "gpt-4.1"))
        temperature = self.config.get("temperature", 1.0)

        try:
            from dialogs.facebook_upload import FacebookUploadDialog
            FacebookUploadDialog(self, clip, yt_client, model, temperature)
        except Exception as e:
            messagebox.showerror("Upload Error", f"Failed to open Facebook dialog:\n{str(e)}")

    def _upload_card_clip(self, task, platform: str):
        """Direct upload card clip — reads data.json for SEO metadata, no dialog."""
        if not task or not task.video_path or not task.folder:
            return
        data_file = task.folder / "data.json"
        if data_file.exists():
            try:
                with open(data_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                data = {}
        else:
            data = {}
        privacy = self.config.get("youtube_privacy", "private")

        import threading
        def do_upload():
            try:
                uploaded_youtube = False
                uploaded_facebook = False
                results = []

                if platform == "youtube" or platform == "both":
                    yt_title = data.get("youtube_title") or data.get("title", "Untitled Clip")
                    yt_desc = data.get("youtube_description") or ""
                    yt_tags = data.get("youtube_tags", [])
                    from youtube_uploader import YouTubeUploader
                    yt = YouTubeUploader()
                    if yt.is_configured() and yt.is_authenticated():
                        res = yt.upload_video(
                            str(task.video_path), yt_title, yt_desc, yt_tags,
                            privacy_status=privacy
                        )
                        uploaded_youtube = True
                        results.append(f"YouTube: {res.get('url', 'OK')}")
                    else:
                        results.append("YouTube: not configured")

                if platform == "facebook" or platform == "both":
                    fb_title = data.get("facebook_title") or data.get("youtube_title") or data.get("title", "Untitled Clip")
                    fb_desc = data.get("facebook_description") or data.get("youtube_description") or ""
                    from facebook_uploader import FacebookUploader
                    fb = FacebookUploader()
                    if fb.is_authenticated():
                        res = fb.upload_reel(str(task.video_path), fb_desc or fb_title)
                        uploaded_facebook = True
                        results.append(f"Facebook: OK")
                    else:
                        results.append("Facebook: not configured")

                msg = "\n".join(results) if results else "No uploads performed."
                self.after(0, lambda m=msg: messagebox.showinfo("Upload Complete", m))
            except Exception as e:
                self.after(0, lambda m=str(e): messagebox.showerror("Upload Failed", m))

        threading.Thread(target=do_upload, daemon=True).start()

    def _generate_card_seo(self, task):
        """Generate SEO metadata for a clip card and save to data.json."""
        if not task or not task.folder:
            return
        folder = task.folder
        data_file = folder / "data.json"
        if not data_file.exists():
            return

        import threading
        def worker():
            try:
                from backend.seo_utils import generate_seo_metadata
                with open(data_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                title = data.get("title", "Untitled")
                hook_text = data.get("hook_text", title)

                yt_client = self.get_youtube_client()
                ai_providers = self.config.get("ai_providers", {})
                yt_config = ai_providers.get("youtube_title_maker", {})
                model = yt_config.get("model", self.config.get("model", "gpt-4.1"))
                temperature = self.config.get("temperature", 1.0)

                yt_seo = generate_seo_metadata(yt_client, title, hook_text, model, temperature, platform="youtube")
                fb_seo = generate_seo_metadata(yt_client, title, hook_text, model, temperature, platform="facebook")

                data["youtube_title"] = yt_seo.get("title", title)
                data["youtube_description"] = yt_seo.get("description", "")
                data["youtube_tags"] = yt_seo.get("tags", [])
                data["facebook_title"] = fb_seo.get("title", title)
                data["facebook_description"] = fb_seo.get("description", "")
                with open(data_file, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)

                self.after(0, lambda t=title: messagebox.showinfo("SEO Generated",
                    f"YouTube: {data.get('youtube_title', t)[:60]}...\nFacebook: {data.get('facebook_title', t)[:60]}"))
            except Exception as e:
                self.after(0, lambda msg=str(e): messagebox.showerror("SEO Failed", msg))

        threading.Thread(target=worker, daemon=True).start()

    def _resolve_session_clips_dir(self):
        """Resolve the clips directory for the current session/output.

        Prefers the active 2-phase session folder; falls back to default output dir.
        Returns a Path or None.
        """
        session_dir = self.session_data.get("session_dir") if self.session_data else None
        if session_dir:
            clips_dir = Path(session_dir) / "clips"
            if clips_dir.exists():
                return clips_dir
        output_dir = Path(self.config.get("output_dir", str(OUTPUT_DIR)))
        return output_dir if output_dir.exists() else None

    def _maybe_auto_generate_seo(self):
        """Kick off automatic SEO generation after a clip is finished."""
        seo_config = self.config.get("auto_seo", {})
        if not seo_config.get("enabled", False):
            return

        clips = self._session_clips()
        if not clips:
            return

        if not hasattr(self, "_auto_seo_done"):
            self._auto_seo_done = set()
        already_done = self._auto_seo_done
        pending = [c for c in clips if str(c["folder"]) not in already_done]
        if not pending:
            return

        yt_client = self.get_youtube_client()
        ai_providers = self.config.get("ai_providers", {})
        yt_config = ai_providers.get("youtube_title_maker", {})
        model = yt_config.get("model", self.config.get("model", "gpt-4.1"))
        temperature = self.config.get("temperature", 1.0)
        platform = seo_config.get("platform", "youtube")
        research_tags = seo_config.get("research_trending_tags", True)
        max_tags = int(seo_config.get("max_tags", 12))

        debug_log(f"[Auto SEO] Generating metadata for {len(pending)} clip(s)...")

        def worker():
            try:
                from backend.seo_utils import generate_seo_metadata
                from hashtag_researcher import HashtagResearcher

                researcher = HashtagResearcher(
                    client=yt_client, model=model, temperature=temperature,
                    log_callback=lambda m: debug_log(f"[Auto SEO] {m}"),
                ) if research_tags else None

                for clip in pending:
                    folder = clip["folder"]
                    data_file = folder / "data.json"
                    try:
                        with open(data_file, "r", encoding="utf-8") as f:
                            data = json.load(f)

                        title = data.get("title", "Untitled")
                        hook_text = data.get("hook_text", title)
                        transcript = data.get("transcript_text", "")

                        metadata = generate_seo_metadata(
                            yt_client, title, hook_text, model, temperature
                        )

                        if researcher is not None:
                            trending = researcher.research(
                                clip_title=title,
                                hook_text=hook_text,
                                transcript_text=transcript,
                                platform=platform,
                                max_tags=max_tags,
                                use_ai=True,
                            )
                            base_tags = metadata.get("tags", []) or []
                            seen = set()
                            merged = []
                            for t in base_tags + trending:
                                key = (t or "").lower().lstrip("#").replace(" ", "")
                                if key and key not in seen:
                                    seen.add(key)
                                    merged.append(t)
                            metadata["tags"] = merged[:max_tags]

                        data["youtube_title"] = metadata.get("title", title)
                        data["youtube_description"] = metadata.get("description", "")
                        data["youtube_tags"] = metadata.get("tags", [])

                        with open(data_file, "w", encoding="utf-8") as f:
                            json.dump(data, f, ensure_ascii=False, indent=2)

                        debug_log(f"[Auto SEO] ✓ {folder.name}: {data['youtube_title'][:50]}")
                    except Exception as e:
                        debug_log(f"[Auto SEO] ✗ Failed {folder.name}: {e}")

                debug_log("[Auto SEO] Done.")
            except Exception as e:
                debug_log(f"[Auto SEO] Error: {e}")
            finally:
                for clip in pending:
                    already_done.add(str(clip["folder"]))

        threading.Thread(target=worker, daemon=True).start()
    
    def on_clipping_error(self, error: str):
        """Called when clipping encounters an error"""
        self.processing = False
        self.pages["clipping"].on_error(error)
    
    def show_browse_after_complete(self):
        """Show browse page after processing complete"""
        self.show_page("browse")
    
    def on_error(self, error):
        self.processing = False
        self.pages["processing"].on_error(error)
    
    def open_output(self):
        output_dir = self.config.get("output_dir", str(OUTPUT_DIR))
        if sys.platform == "win32":
            os.startfile(output_dir)
        else:
            subprocess.run(["open" if sys.platform == "darwin" else "xdg-open", output_dir])
    
    def open_discord(self):
        """Open Discord server invite link"""
        import webbrowser
        webbrowser.open("https://s.id/ytsdiscord")
    
    def open_github(self):
        """Open GitHub repository"""
        import webbrowser
        webbrowser.open("https://github.com/jipraks/yt-short-clipper")
    
    def check_update_silent(self):
        """Check for updates silently on startup"""
        try:
            # Get installation_id from config
            installation_id = self.config.get("installation_id", "unknown")
            url = f"{UPDATE_CHECK_URL}?installation_id={installation_id}&app_version={__version__}"
            
            req = urllib.request.Request(url, headers={'User-Agent': 'YT-Short-Clipper'})
            with urllib.request.urlopen(req, timeout=5) as response:
                data = json.loads(response.read().decode())
                latest_version = data.get("version", "")
                download_url = data.get("download_url", "")
                changelog = data.get("changelog", "")
                
                if latest_version and self._compare_versions(latest_version, __version__) > 0:
                    # New version available
                    self.after(0, lambda: self._show_update_notification(latest_version, download_url, changelog))
        except Exception as e:
            debug_log(f"Update check failed: {e}")
    
    def check_update_manual(self):
        """Check for updates manually from settings page"""
        try:
            # Get installation_id from config
            installation_id = self.config.get("installation_id", "unknown")
            url = f"{UPDATE_CHECK_URL}?installation_id={installation_id}&app_version={__version__}"
            
            req = urllib.request.Request(url, headers={'User-Agent': 'YT-Short-Clipper'})
            with urllib.request.urlopen(req, timeout=10) as response:
                data = json.loads(response.read().decode())
                latest_version = data.get("version", "")
                download_url = data.get("download_url", "")
                changelog = data.get("changelog", "")
                
                if not latest_version:
                    messagebox.showinfo("Update Check", "Could not retrieve version information.")
                    return
                
                comparison = self._compare_versions(latest_version, __version__)
                
                if comparison > 0:
                    # New version available
                    msg = f"New version available: {latest_version}\nCurrent version: {__version__}\n\n"
                    if changelog:
                        msg += f"Changelog:\n{changelog}\n\n"
                    msg += f"Download: {download_url}"
                    
                    if messagebox.askyesno("Update Available", msg + "\n\nOpen download page?"):
                        import webbrowser
                        webbrowser.open(download_url)
                elif comparison == 0:
                    messagebox.showinfo("Update Check", f"You are using the latest version ({__version__})")
                else:
                    messagebox.showinfo("Update Check", f"Your version ({__version__}) is newer than the latest release ({latest_version})")
        except Exception as e:
            messagebox.showerror("Update Check Failed", f"Could not check for updates:\n{str(e)}")
    
    def _compare_versions(self, v1: str, v2: str) -> int:
        """Compare two version strings. Returns: 1 if v1 > v2, -1 if v1 < v2, 0 if equal"""
        try:
            parts1 = [int(x) for x in v1.split('.')]
            parts2 = [int(x) for x in v2.split('.')]
            
            # Pad shorter version with zeros
            max_len = max(len(parts1), len(parts2))
            parts1 += [0] * (max_len - len(parts1))
            parts2 += [0] * (max_len - len(parts2))
            
            for p1, p2 in zip(parts1, parts2):
                if p1 > p2:
                    return 1
                elif p1 < p2:
                    return -1
            return 0
        except:
            return 0
    
    def _show_update_notification(self, latest_version: str, download_url: str, changelog: str = ""):
        """Show update notification popup"""
        msg = f"New version available: {latest_version}\nCurrent version: {__version__}\n\n"
        if changelog:
            msg += f"What's new:\n{changelog}\n\n"
        msg += "Would you like to download it?"
        
        if messagebox.askyesno("Update Available", msg):
            import webbrowser
            webbrowser.open(download_url)


def handle_exception(exc_type, exc_value, exc_traceback):
    """Global exception handler to log uncaught exceptions"""
    # Don't log KeyboardInterrupt
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    
    # Log the exception
    log_error("Uncaught exception", exc_value)
    
    # Show error dialog to user
    try:
        import tkinter.messagebox as mb
        error_log = get_error_log_path()
        msg = f"An unexpected error occurred:\n\n{exc_value}\n\n"
        if error_log:
            msg += f"Error details saved to:\n{error_log}\n\n"
        msg += "Please report this issue with the error.log file."
        mb.showerror("Unexpected Error", msg)
    except:
        pass
    
    # Call default handler
    sys.__excepthook__(exc_type, exc_value, exc_traceback)


def main():
    # Set global exception handler
    sys.excepthook = handle_exception
    
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    app = YTShortClipperApp()
    app.mainloop()


if __name__ == "__main__":
    main()
