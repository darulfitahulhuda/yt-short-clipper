"""
Results page for viewing created clips
"""

import os
import sys
import json
import threading
import subprocess
import customtkinter as ctk
from pathlib import Path
from tkinter import messagebox
from PIL import Image
import cv2

from dialogs.youtube_upload import YouTubeUploadDialog
from utils.logger import debug_log


class ResultsPage(ctk.CTkFrame):
    """Results page - view clips created in current session"""
    
    def __init__(self, parent, config, client, on_back_callback, on_home_callback, open_output_callback, get_youtube_client=None, token_usage_callback=None, app=None):
        super().__init__(parent)
        self.config = config
        self.client = client
        self.app = app
        self.get_youtube_client = get_youtube_client or (lambda: client)
        self.on_back = on_back_callback
        self.on_home = on_home_callback
        self.open_output = open_output_callback
        self.token_usage_callback = token_usage_callback
        self.default_back_callback = on_back_callback  # Store default
        
        self.created_clips = []
        self._thumb_refs = []
        
        self.create_ui()
    
    def set_back_callback(self, callback):
        """Change the back button callback dynamically"""
        self.on_back = callback
    
    def show_token_usage(self):
        """Open the Token Usage dialog showing per-model usage breakdown"""
        from dialogs.token_usage_dialog import TokenUsageDialog
        usage_by_model = self.token_usage_callback() if self.token_usage_callback else {}
        TokenUsageDialog(self, usage_by_model)
    
    def create_ui(self):
        """Create the results page UI"""
        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(15, 10))
        ctk.CTkLabel(header, text="📋 Results", font=ctk.CTkFont(size=22, weight="bold")).pack(side="left")
        
        # Batch SEO button (top right)
        self.seo_batch_btn = ctk.CTkButton(header, text="📝 SEO All", height=32,
            fg_color="#8e44ad", hover_color="#9b59b6", command=self.add_seo_all)
        self.seo_batch_btn.pack(side="right", padx=(0, 8))

        # Batch upload button (top right)
        self.batch_btn = ctk.CTkButton(header, text="📤 Upload All to YT", height=32,
            fg_color="#c4302b", hover_color="#ff0000", command=self.batch_upload_to_youtube)
        self.batch_btn.pack(side="right")

        # Token usage button (top right)
        self.token_usage_btn = ctk.CTkButton(header, text="🔢 Token Usage", height=32,
            fg_color="#34495e", hover_color="#2c3e50", command=self.show_token_usage)
        self.token_usage_btn.pack(side="right", padx=(0, 8))

        # Clips list (scrollable)
        self.clips_frame = ctk.CTkScrollableFrame(self, height=450)
        self.clips_frame.pack(fill="both", expand=True, padx=20, pady=(0, 10))
        
        # Buttons
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=20, pady=(0, 20))
        
        ctk.CTkButton(btn_frame, text="← Back", height=45, command=self.on_back).pack(side="left", fill="x", expand=True, padx=(0, 5))
        ctk.CTkButton(btn_frame, text="📂 Open Folder", height=45, command=self.open_output).pack(side="left", fill="x", expand=True, padx=(5, 5))
        ctk.CTkButton(btn_frame, text="🏠 New Clip", height=45, fg_color="#27ae60", hover_color="#2ecc71", command=self.on_home).pack(side="left", fill="x", expand=True, padx=(5, 0))
    
    def load_clips(self, clips_dir: Path = None):
        """Load info about created clips from output directory or specific clips folder"""
        if clips_dir is None:
            # Default behavior: load from output directory
            output_dir = Path(self.config.get("output_dir", "output"))
            self.created_clips = []
            
            # Find all clip folders (sorted by name = creation time)
            clip_folders = sorted([d for d in output_dir.iterdir() if d.is_dir() and not d.name.startswith("_")], reverse=True)
            
            for folder in clip_folders[:20]:  # Limit to 20 most recent
                data_file = folder / "data.json"
                master_file = folder / "master.mp4"
                
                if data_file.exists() and master_file.exists():
                    try:
                        with open(data_file, "r", encoding="utf-8") as f:
                            data = json.load(f)
                        self.created_clips.append({
                            "folder": folder,
                            "video": master_file,
                            "title": data.get("title", "Untitled"),
                            "hook_text": data.get("hook_text", ""),
                            "duration": data.get("duration_seconds", 0)
                        })
                    except:
                        pass
        else:
            # Load from specific clips directory (session-based)
            self.created_clips = []
            
            if not clips_dir.exists():
                return
            
            # Find all clip folders in the clips directory
            clip_folders = sorted([d for d in clips_dir.iterdir() if d.is_dir()], reverse=True)
            
            for folder in clip_folders:
                data_file = folder / "data.json"
                master_file = folder / "master.mp4"
                
                if not (data_file.exists() and master_file.exists()):
                    # Nested layout: search one level deeper (clip_NNN/timestamp-index/)
                    for sub in sorted(folder.iterdir(), reverse=True):
                        if sub.is_dir():
                            master_file = sub / "master.mp4"
                            data_file = sub / "data.json"
                            if data_file.exists() and master_file.exists():
                                folder = sub
                                break
                    else:
                        continue
                
                if data_file.exists() and master_file.exists():
                    try:
                        with open(data_file, "r", encoding="utf-8") as f:
                            data = json.load(f)
                        self.created_clips.append({
                            "folder": folder,
                            "video": master_file,
                            "title": data.get("title", "Untitled"),
                            "hook_text": data.get("hook_text", ""),
                            "duration": data.get("duration_seconds", 0)
                        })
                    except:
                        pass
    
    def show_results(self):
        """Show results page with clip list"""
        # Clear existing clips
        for widget in self.clips_frame.winfo_children():
            widget.destroy()
        
        # Clear thumbnail references
        self._thumb_refs = []
        
        if not self.created_clips:
            ctk.CTkLabel(self.clips_frame, text="No clips found", text_color="gray").pack(pady=50)
        else:
            for i, clip in enumerate(self.created_clips):
                self.create_clip_card(clip, i)
    
    def create_clip_card(self, clip: dict, index: int):
        """Create a card for a single clip"""
        card = ctk.CTkFrame(self.clips_frame, fg_color=("gray85", "gray20"), corner_radius=10)
        card.pack(fill="x", pady=5, padx=5)
        
        # Left: Thumbnail (extract from video)
        thumb_frame = ctk.CTkFrame(card, width=120, height=80, fg_color=("gray75", "gray30"), corner_radius=8)
        thumb_frame.pack(side="left", padx=10, pady=10)
        thumb_frame.pack_propagate(False)
        
        # Try to load thumbnail
        self.load_video_thumbnail(clip["video"], thumb_frame)
        
        # Middle: Info
        info_frame = ctk.CTkFrame(card, fg_color="transparent")
        info_frame.pack(side="left", fill="both", expand=True, pady=10)
        
        ctk.CTkLabel(info_frame, text=clip["title"][:40], font=ctk.CTkFont(size=13, weight="bold"), anchor="w").pack(fill="x")
        ctk.CTkLabel(info_frame, text=f"Hook: {clip['hook_text'][:50]}...", font=ctk.CTkFont(size=11), 
            text_color="gray", anchor="w", wraplength=200).pack(fill="x")
        ctk.CTkLabel(info_frame, text=f"Duration: {clip['duration']:.0f}s", font=ctk.CTkFont(size=10), 
            text_color="gray", anchor="w").pack(fill="x")
        
        # Right: Buttons
        btn_frame = ctk.CTkFrame(card, fg_color="transparent")
        btn_frame.pack(side="right", padx=10, pady=10)
        
        ctk.CTkButton(btn_frame, text="▶", width=35, height=30, 
            command=lambda v=clip["video"]: self.play_video(v)).pack(side="left", padx=2)
        ctk.CTkButton(btn_frame, text="📂", width=35, height=30, fg_color="gray",
            command=lambda f=clip["folder"]: self.open_folder(f)).pack(side="left", padx=2)
        
        # Repliz upload button
        repliz_btn = ctk.CTkButton(btn_frame, text="📤 Repliz", width=60, height=30, 
            fg_color="#9b59b6", hover_color="#8e44ad",
            command=lambda c=clip: self.upload_to_repliz(c))
        repliz_btn.pack(side="left", padx=2)
        
        # YouTube upload button
        upload_btn = ctk.CTkButton(btn_frame, text="⬆️ YT", width=50, height=30, 
            fg_color="#c4302b", hover_color="#ff0000",
            command=lambda c=clip: self.upload_to_youtube(c))
        upload_btn.pack(side="left", padx=2)
        
        # Facebook Reels upload button
        ctk.CTkButton(btn_frame, text="📘 FB", width=50, height=30, 
            fg_color="#1877F2", hover_color="#1258A8",
            command=lambda c=clip: self.upload_to_facebook(c)).pack(side="left", padx=2)
        
        # SEO metadata button (per-clip)
        ctk.CTkButton(btn_frame, text="📝 SEO", width=60, height=30, 
            fg_color="#8e44ad", hover_color="#9b59b6",
            command=lambda c=clip: self.add_seo_for_clip(c)).pack(side="left", padx=2)
        
        # Hook button (add/regenerate TTS hook)
        ctk.CTkButton(btn_frame, text="🎤 Hook", width=60, height=30, 
            fg_color="#e67e22", hover_color="#d35400",
            command=lambda c=clip: self.add_hook_to_clip(c)).pack(side="left", padx=2)

        # Custom audio hook button (upload your own MP3)
        ctk.CTkButton(btn_frame, text="🎤 MP3", width=60, height=30, 
            fg_color="#8e44ad", hover_color="#7d3c98",
            command=lambda c=clip: self.add_hook_custom_audio(c)).pack(side="left", padx=2)

        # Credit editor button
        ctk.CTkButton(btn_frame, text="🏷️ Credit", width=60, height=30, 
            fg_color="#16a085", hover_color="#1abc9c",
            command=lambda c=clip: self.edit_credit(c)).pack(side="left", padx=2)
    
    def upload_to_youtube(self, clip: dict):
        """Open YouTube upload dialog for a clip"""
        try:
            from youtube_uploader import YouTubeUploader
            uploader = YouTubeUploader()
            
            if not uploader.is_configured():
                messagebox.showerror("Error", "YouTube not configured.\nPlease add client_secret.json to app folder.\nSee README for setup guide.")
                return
            
            if not uploader.is_authenticated():
                messagebox.showinfo("Connect YouTube", "Please connect your YouTube account first.\nGo to Settings → YouTube tab.")
                return
            
            # Get YouTube-specific client and config
            yt_client = self.get_youtube_client()
            ai_providers = self.config.get("ai_providers", {})
            yt_config = ai_providers.get("youtube_title_maker", {})
            model = yt_config.get("model", self.config.get("model", "gpt-4.1"))
            
            # Open upload dialog
            YouTubeUploadDialog(self, clip, yt_client, model, 
                self.config.get("temperature", 1.0))
            
        except ImportError:
            messagebox.showerror("Error", "YouTube upload module not available.\nInstall: pip install google-api-python-client google-auth-oauthlib")
        except Exception as e:
            messagebox.showerror("Error", f"Upload error: {str(e)}")

    def upload_to_facebook(self, clip: dict):
        """Open Facebook Reels upload dialog for a clip"""
        try:
            from facebook_uploader import FacebookUploader
            fb = FacebookUploader()

            if not fb.is_configured():
                messagebox.showerror("Error", "Facebook not configured.\nPlease set App ID & App Secret.\nGo to Settings → Facebook API.")
                return

            if not fb.is_authenticated():
                messagebox.showinfo("Connect Facebook", "Please connect your Facebook account first.\nGo to Settings → Facebook API.")
                return

            # Reuse the YouTube Title Maker client/config for SEO generation
            yt_client = self.get_youtube_client()
            ai_providers = self.config.get("ai_providers", {})
            yt_config = ai_providers.get("youtube_title_maker", {})
            model = yt_config.get("model", self.config.get("model", "gpt-4.1"))

            from dialogs.facebook_upload import FacebookUploadDialog
            FacebookUploadDialog(self, clip, yt_client, model,
                self.config.get("temperature", 1.0))

        except ImportError:
            messagebox.showerror("Error", "Facebook upload module not available.\nInstall: pip install requests")
        except Exception as e:
            messagebox.showerror("Error", f"Upload error: {str(e)}")

    def batch_upload_to_youtube(self):
        """Open batch YouTube upload dialog for all clips"""
        if not self.created_clips:
            messagebox.showinfo("No Clips", "No clips available to upload.")
            return

        try:
            from youtube_uploader import YouTubeUploader
            uploader = YouTubeUploader()

            if not uploader.is_configured():
                messagebox.showerror("Error", "YouTube not configured.\nPlease add client_secret.json to app folder.\nSee README for setup guide.")
                return

            if not uploader.is_authenticated():
                messagebox.showinfo("Connect YouTube", "Please connect your YouTube account first.\nGo to Settings → YouTube tab.")
                return

            from dialogs.batch_youtube_upload import BatchYouTubeUploadDialog
            yt_client = self.get_youtube_client()
            ai_providers = self.config.get("ai_providers", {})
            yt_config = ai_providers.get("youtube_title_maker", {})
            model = yt_config.get("model", self.config.get("model", "gpt-4.1"))

            BatchYouTubeUploadDialog(self, self.created_clips, yt_client, model,
                self.config.get("temperature", 1.0))

        except ImportError:
            messagebox.showerror("Error", "YouTube upload module not available.\nInstall: pip install google-api-python-client google-auth-oauthlib")
        except Exception as e:
            messagebox.showerror("Error", f"Batch upload error: {str(e)}")

    def edit_credit(self, clip: dict):
        """Open the manual credit editor for a finished clip"""
        try:
            from dialogs.credit_editor import CreditEditorDialog
            CreditEditorDialog(self, clip, self.config)
        except Exception as e:
            messagebox.showerror("Error", f"Could not open credit editor:\n{str(e)}")

    def _get_seo_config(self):
        """Resolve yt_client, model, temperature for SEO metadata generation"""
        yt_client = self.get_youtube_client()
        ai_providers = self.config.get("ai_providers", {})
        yt_config = ai_providers.get("youtube_title_maker", {})
        model = yt_config.get("model", self.config.get("model", "gpt-4.1"))
        temperature = self.config.get("temperature", 1.0)
        return yt_client, model, temperature

    def add_seo_all(self):
        """Open SEO metadata dialog for all clips in the list"""
        if not self.created_clips:
            messagebox.showinfo("No Clips", "No clips available to add SEO.")
            return
        try:
            from dialogs.seo_metadata import SEOMetadataDialog
            yt_client, model, temperature = self._get_seo_config()
            SEOMetadataDialog(self, self.created_clips, yt_client, model, temperature)
        except ImportError:
            messagebox.showerror("Error", "SEO metadata module not available.")
        except Exception as e:
            messagebox.showerror("Error", f"Could not open SEO metadata:\n{str(e)}")

    def add_seo_for_clip(self, clip: dict):
        """Open SEO metadata dialog for a single clip"""
        try:
            from dialogs.seo_metadata import SEOMetadataDialog
            yt_client, model, temperature = self._get_seo_config()
            SEOMetadataDialog(self, [clip], yt_client, model, temperature)
        except ImportError:
            messagebox.showerror("Error", "SEO metadata module not available.")
        except Exception as e:
            messagebox.showerror("Error", f"Could not open SEO metadata:\n{str(e)}")
    
    def add_hook_to_clip(self, clip: dict):
        """Add or regenerate TTS hook on an existing clip."""
        hook_text = clip.get("hook_text", "")
        if not hook_text:
            messagebox.showerror("Error", "No hook text available for this clip.\nSet hook text via SEO metadata first.")
            return

        video_path = clip["video"]
        if not Path(video_path).exists():
            messagebox.showerror("Error", "Video file not found.")
            return

        output_path = Path(clip["folder"]) / "master_hooked.mp4"
        backed_up = False

        import threading as _th
        def worker():
            try:
                import copy
                from pathlib import Path as _P
                from utils.helpers import get_ffmpeg_path
                from clipper_core import AutoClipperCore

                ai_providers = copy.deepcopy(self.config.get("ai_providers", {}))
                ffmpeg_path = get_ffmpeg_path()
                hook_style = self.config.get("hook_style", {})

                # Backup master.mp4 first time
                nonlocal backed_up
                orig = _P(video_path)
                backup = orig.with_suffix(".mp4.bak")
                if not backup.exists():
                    import shutil
                    shutil.copy(str(orig), str(backup))
                    backed_up = True

                core = AutoClipperCore(
                    client=self.client,
                    ffmpeg_path=ffmpeg_path,
                    output_dir=str(_P(clip["folder"]).parent),
                    ai_providers=ai_providers,
                    hook_style_settings=hook_style,
                    log_callback=lambda m: debug_log(f"[Add Hook] {m}"),
                )

                self.after(0, lambda: debug_log(f"[Add Hook] Generating hook TTS for: {clip['title'][:40]}"))

                hook_duration = core.add_hook(str(video_path), hook_text, str(output_path))

                if output_path.exists():
                    # Update data.json
                    data_file = _P(clip["folder"]) / "data.json"
                    if data_file.exists():
                        try:
                            with open(data_file, "r", encoding="utf-8") as f:
                                data = json.load(f)
                        except Exception:
                            data = {}
                        data["has_hook"] = True
                        data["hooked_video"] = str(output_path)
                        with open(data_file, "w", encoding="utf-8") as f:
                            json.dump(data, f, indent=2, ensure_ascii=False)

                    self.after(0, lambda d=hook_duration: messagebox.showinfo(
                        "Hook Added",
                        f"Hook added successfully!\n\nDuration: {d:.1f}s\nSaved as: master_hooked.mp4\n\n"
                        f"Original master.mp4 backed up as master.mp4.bak"
                    ))
                else:
                    self.after(0, lambda: messagebox.showerror("Error", "Hook video was not created."))

            except Exception as e:
                err = str(e)
                debug_log(f"[Add Hook] Failed: {err}")
                self.after(0, lambda msg=err: messagebox.showerror("Hook Failed", msg))

        _th.Thread(target=worker, daemon=True).start()

    def add_hook_custom_audio(self, clip: dict):
        """Add hook using a user-selected MP3 file instead of TTS."""
        hook_text = clip.get("hook_text", "")
        if not hook_text:
            messagebox.showerror("Error", "No hook text available. Set it via SEO metadata first.")
            return

        from tkinter import filedialog
        audio_path = filedialog.askopenfilename(
            title="Select voice-over MP3 file",
            filetypes=[("Audio files", "*.mp3 *.wav *.m4a *.ogg"), ("All files", "*.*")]
        )
        if not audio_path:
            return

        video_path = clip["video"]
        if not Path(video_path).exists():
            messagebox.showerror("Error", "Video file not found.")
            return

        output_path = Path(clip["folder"]) / "master_hooked.mp4"

        import threading as _th
        def worker():
            try:
                import copy
                from pathlib import Path as _P
                from utils.helpers import get_ffmpeg_path
                from clipper_core import AutoClipperCore

                ai_providers = copy.deepcopy(self.config.get("ai_providers", {}))
                ffmpeg_path = get_ffmpeg_path()
                hook_style = self.config.get("hook_style", {})

                core = AutoClipperCore(
                    client=self.client,
                    ffmpeg_path=ffmpeg_path,
                    output_dir=str(_P(clip["folder"]).parent),
                    ai_providers=ai_providers,
                    hook_style_settings=hook_style,
                    log_callback=lambda m: debug_log(f"[Custom Hook] {m}"),
                )

                self.after(0, lambda: debug_log(f"[Custom Hook] Using audio: {audio_path}"))

                hook_duration = core.add_hook_custom_audio(
                    str(video_path), hook_text, str(output_path), audio_path
                )

                if output_path.exists():
                    data_file = _P(clip["folder"]) / "data.json"
                    if data_file.exists():
                        try:
                            with open(data_file, "r", encoding="utf-8") as f:
                                data = json.load(f)
                        except Exception:
                            data = {}
                        data["has_hook"] = True
                        data["hooked_video"] = str(output_path)
                        with open(data_file, "w", encoding="utf-8") as f:
                            json.dump(data, f, indent=2, ensure_ascii=False)

                    self.after(0, lambda d=hook_duration: messagebox.showinfo(
                        "Hook Added",
                        f"Custom hook added!\n\nDuration: {d:.1f}s\nSaved as: master_hooked.mp4"
                    ))
                else:
                    self.after(0, lambda: messagebox.showerror("Error", "Hook video was not created."))

            except Exception as e:
                err = str(e)
                debug_log(f"[Custom Hook] Failed: {err}")
                self.after(0, lambda msg=err: messagebox.showerror("Hook Failed", msg))

        _th.Thread(target=worker, daemon=True).start()

    def upload_to_repliz(self, clip: dict):
        """Open Repliz upload dialog for a clip"""
        try:
            # Check if Repliz is configured
            repliz_config = self.config.get("repliz", {})
            access_key = repliz_config.get("access_key", "")
            secret_key = repliz_config.get("secret_key", "")
            
            if not access_key or not secret_key:
                messagebox.showerror("Repliz Not Configured", 
                    "Please configure Repliz API keys in Settings → Repliz tab first.")
                return
            
            # Get OpenAI client and config for metadata generation
            yt_client = self.get_youtube_client()
            ai_providers = self.config.get("ai_providers", {})
            yt_config = ai_providers.get("youtube_title_maker", {})
            model = yt_config.get("model", self.config.get("model", "gpt-4.1"))
            
            # Open Repliz account selection dialog
            from dialogs.repliz_upload import ReplizUploadDialog
            ReplizUploadDialog(self, clip, access_key, secret_key, 
                yt_client, model, self.config.get("temperature", 1.0))
            
        except ImportError:
            messagebox.showerror("Error", "Repliz upload module not available.")
        except Exception as e:
            messagebox.showerror("Error", f"Upload error: {str(e)}")
    
    def load_video_thumbnail(self, video_path: Path, frame: ctk.CTkFrame):
        """Load thumbnail from video file"""
        def extract():
            try:
                cap = cv2.VideoCapture(str(video_path))
                cap.set(cv2.CAP_PROP_POS_FRAMES, 30)  # Get frame at ~1 second
                ret, img = cap.read()
                cap.release()
                
                if ret:
                    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                    pil_img = Image.fromarray(img)
                    pil_img.thumbnail((120, 80), Image.Resampling.LANCZOS)
                    self.after(0, lambda: self.show_video_thumb(frame, pil_img))
            except:
                pass
        
        threading.Thread(target=extract, daemon=True).start()
    
    def show_video_thumb(self, frame: ctk.CTkFrame, img: Image.Image):
        """Display thumbnail in frame"""
        ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=img.size)
        self._thumb_refs.append(ctk_img)  # Store reference to prevent garbage collection
        
        for widget in frame.winfo_children():
            widget.destroy()
        ctk.CTkLabel(frame, image=ctk_img, text="").pack(expand=True)
    
    def play_video(self, video_path: Path):
        """Open video in default player"""
        if sys.platform == "win32":
            os.startfile(str(video_path))
        elif sys.platform == "darwin":
            subprocess.run(["open", str(video_path)])
        else:
            subprocess.run(["xdg-open", str(video_path)])
    
    def open_folder(self, folder_path: Path):
        """Open folder in file explorer"""
        if sys.platform == "win32":
            os.startfile(str(folder_path))
        elif sys.platform == "darwin":
            subprocess.run(["open", str(folder_path)])
        else:
            subprocess.run(["xdg-open", str(folder_path)])
