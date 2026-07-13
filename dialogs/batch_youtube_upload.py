"""
Batch YouTube upload dialog - upload multiple clips to YouTube at once
"""

import sys
import json
import threading
import customtkinter as ctk
from tkinter import messagebox
from datetime import datetime, timedelta
from pathlib import Path
from PIL import Image


class BatchYouTubeUploadDialog(ctk.CTkToplevel):
    """Dialog for uploading multiple clips to YouTube in one go"""

    def __init__(self, parent, clips: list, openai_client, model: str, temperature: float = 1.0):
        super().__init__(parent)
        self.clips = clips
        self.openai_client = openai_client
        self.model = model
        self.temperature = temperature
        self.uploading = False
        self.cancel_requested = False

        # Per-clip rows: list of dicts with {var, status_label, metadata, result}
        self.clip_rows = []

        self.title("Batch Upload to YouTube")
        self.geometry("640x760")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.set_dialog_icon()
        self.create_ui()

    def set_dialog_icon(self):
        """Set dialog icon to match main window"""
        try:
            from utils.helpers import get_bundle_dir
            BUNDLE_DIR = get_bundle_dir()
            ASSETS_DIR = BUNDLE_DIR / "assets"
            ICON_PATH = ASSETS_DIR / "icon.png"

            if sys.platform == "win32":
                ICON_ICO_PATH = ASSETS_DIR / "icon.ico"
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
        """Create the dialog UI"""
        main = ctk.CTkFrame(self)
        main.pack(fill="both", expand=True, padx=20, pady=20)

        # Header
        ctk.CTkLabel(main, text="📤 Batch Upload to YouTube",
            font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(0, 5))
        ctk.CTkLabel(main, text=f"{len(self.clips)} clips ready · select which to upload",
            text_color="gray", font=ctk.CTkFont(size=11)).pack(pady=(0, 12))

        # Select all
        top_frame = ctk.CTkFrame(main, fg_color="transparent")
        top_frame.pack(fill="x", pady=(0, 5))
        self.select_all_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(top_frame, text="Select all", variable=self.select_all_var,
            command=self.toggle_select_all).pack(side="left")
        self.selected_count_label = ctk.CTkLabel(top_frame, text="", text_color="gray",
            font=ctk.CTkFont(size=11))
        self.selected_count_label.pack(side="right")

        # Clips list (scrollable)
        self.clips_frame = ctk.CTkScrollableFrame(main, height=300)
        self.clips_frame.pack(fill="both", expand=True, pady=(0, 10))
        for clip in self.clips:
            self.create_clip_row(clip)

        # Settings frame
        settings = ctk.CTkFrame(main, fg_color=("gray85", "gray20"))
        settings.pack(fill="x", pady=(0, 10))
        inner = ctk.CTkFrame(settings, fg_color="transparent")
        inner.pack(fill="x", padx=10, pady=10)

        # Privacy
        privacy_frame = ctk.CTkFrame(inner, fg_color="transparent")
        privacy_frame.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(privacy_frame, text="Privacy:",
            font=ctk.CTkFont(weight="bold")).pack(side="left")
        self.privacy_var = ctk.StringVar(value="private")
        for val, text in [("private", "Private"), ("unlisted", "Unlisted"), ("public", "Public")]:
            ctk.CTkRadioButton(privacy_frame, text=text, variable=self.privacy_var,
                value=val).pack(side="left", padx=10)

        # Auto SEO
        self.seo_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(inner, text="Generate SEO metadata (title/description/tags) automatically with AI",
            variable=self.seo_var).pack(fill="x", pady=(0, 8))

        # Schedule
        self.schedule_var = ctk.BooleanVar(value=False)
        self.schedule_check = ctk.CTkCheckBox(inner, text="Schedule publish (stagger each clip)",
            variable=self.schedule_var, command=self.toggle_schedule)
        self.schedule_check.pack(fill="x", pady=(0, 5))

        self.schedule_inputs = ctk.CTkFrame(inner, fg_color="transparent")

        start_frame = ctk.CTkFrame(self.schedule_inputs, fg_color="transparent")
        start_frame.pack(fill="x", pady=(0, 5))
        ctk.CTkLabel(start_frame, text="First publish:",
            font=ctk.CTkFont(size=11)).pack(side="left", padx=(0, 8))
        self.date_entry = ctk.CTkEntry(start_frame, placeholder_text="2026-07-01", width=110, height=30)
        self.date_entry.pack(side="left", padx=(0, 8))
        self.time_entry = ctk.CTkEntry(start_frame, placeholder_text="14:00", width=70, height=30)
        self.time_entry.pack(side="left")

        interval_frame = ctk.CTkFrame(self.schedule_inputs, fg_color="transparent")
        interval_frame.pack(fill="x")
        ctk.CTkLabel(interval_frame, text="Interval between clips:",
            font=ctk.CTkFont(size=11)).pack(side="left", padx=(0, 8))
        self.interval_entry = ctk.CTkEntry(interval_frame, width=50, height=30)
        self.interval_entry.insert(0, "1")
        self.interval_entry.pack(side="left", padx=(0, 8))
        self.interval_unit_var = ctk.StringVar(value="days")
        ctk.CTkSegmentedButton(interval_frame, values=["hours", "days"],
            variable=self.interval_unit_var, width=140).pack(side="left")

        ctk.CTkLabel(self.schedule_inputs, text="⚠️ Times are in UTC. Scheduled videos are forced to Private.",
            font=ctk.CTkFont(size=10), text_color="orange").pack(anchor="w", pady=(5, 0))

        # Progress (hidden until upload)
        self.progress_frame = ctk.CTkFrame(main, fg_color="transparent")
        self.overall_label = ctk.CTkLabel(self.progress_frame, text="", font=ctk.CTkFont(weight="bold"))
        self.overall_label.pack()
        self.overall_bar = ctk.CTkProgressBar(self.progress_frame)
        self.overall_bar.pack(fill="x", pady=3)
        self.overall_bar.set(0)
        self.current_label = ctk.CTkLabel(self.progress_frame, text="", text_color="gray", font=ctk.CTkFont(size=11))
        self.current_label.pack()
        self.current_bar = ctk.CTkProgressBar(self.progress_frame, height=12)
        self.current_bar.pack(fill="x", pady=3)
        self.current_bar.set(0)

        # Buttons
        btn_frame = ctk.CTkFrame(main, fg_color="transparent")
        btn_frame.pack(fill="x", pady=(10, 0))
        ctk.CTkButton(btn_frame, text="Cancel", height=45, fg_color="gray",
            command=self.on_close).pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.upload_btn = ctk.CTkButton(btn_frame, text="⬆️ Upload All", height=45,
            fg_color="#c4302b", hover_color="#ff0000", command=self.start_batch_upload)
        self.upload_btn.pack(side="left", fill="x", expand=True, padx=(5, 0))

        self.update_selected_count()

    def create_clip_row(self, clip: dict):
        """Create one selectable row for a clip"""
        row = ctk.CTkFrame(self.clips_frame, fg_color=("gray88", "gray22"), corner_radius=8)
        row.pack(fill="x", pady=3, padx=3)

        var = ctk.BooleanVar(value=True)
        row_info = {"clip": clip, "var": var, "metadata": None, "result": None}

        check = ctk.CTkCheckBox(row, text="", variable=var, width=22,
            command=self.update_selected_count)
        check.pack(side="left", padx=(8, 4), pady=8)

        info = ctk.CTkFrame(row, fg_color="transparent")
        info.pack(side="left", fill="both", expand=True, pady=8)
        title_lbl = ctk.CTkLabel(info, text=clip["title"][:48],
            font=ctk.CTkFont(size=12, weight="bold"), anchor="w")
        title_lbl.pack(fill="x")
        status_lbl = ctk.CTkLabel(info, text=f"⬜ {clip.get('duration', 0):.0f}s · pending",
            text_color="gray", font=ctk.CTkFont(size=10), anchor="w")
        status_lbl.pack(fill="x")

        row_info["status_label"] = status_lbl
        self.clip_rows.append(row_info)

    def toggle_select_all(self):
        """Select/deselect all clips"""
        val = self.select_all_var.get()
        for r in self.clip_rows:
            r["var"].set(val)
        self.update_selected_count()

    def update_selected_count(self):
        """Update the selected count label and button text"""
        count = sum(1 for r in self.clip_rows if r["var"].get())
        self.selected_count_label.configure(text=f"{count} selected")
        if not self.uploading:
            self.upload_btn.configure(text=f"⬆️ Upload All ({count})" if count else "⬆️ Upload All")

    def toggle_schedule(self):
        """Show/hide schedule inputs"""
        if self.schedule_var.get():
            self.schedule_inputs.pack(fill="x", pady=(0, 5))
            tomorrow = datetime.utcnow() + timedelta(days=1)
            self.date_entry.delete(0, "end")
            self.date_entry.insert(0, tomorrow.strftime("%Y-%m-%d"))
            self.time_entry.delete(0, "end")
            self.time_entry.insert(0, tomorrow.strftime("%H:%M"))
        else:
            self.schedule_inputs.pack_forget()

    def get_selected_clips(self):
        """Return list of selected clip rows"""
        return [r for r in self.clip_rows if r["var"].get()]

    def start_batch_upload(self):
        """Validate and start the batch upload"""
        if self.uploading:
            return

        selected = self.get_selected_clips()
        if not selected:
            messagebox.showerror("Error", "Please select at least one clip to upload")
            return

        # Validate schedule if enabled
        publish_times = None
        if self.schedule_var.get():
            publish_times = self._compute_schedule(len(selected))
            if publish_times is None:
                return  # error already shown

        self.uploading = True
        self.cancel_requested = False
        self.upload_btn.configure(state="disabled", text="Uploading...")
        self.schedule_check.configure(state="disabled")
        self.progress_frame.pack(fill="x", pady=5)
        self.overall_label.configure(text="Preparing...")
        self.overall_bar.set(0)
        self.current_bar.set(0)

        threading.Thread(
            target=self.do_batch_upload,
            args=(selected, publish_times),
            daemon=True
        ).start()

    def _compute_schedule(self, n: int):
        """Compute a list of ISO publish timestamps, one per clip. Returns None on error."""
        date_str = self.date_entry.get().strip()
        time_str = self.time_entry.get().strip()
        if not date_str or not time_str:
            messagebox.showerror("Error", "Please enter both date and time for scheduled upload")
            return None

        try:
            start_dt = datetime.fromisoformat(f"{date_str}T{time_str}:00+00:00")
        except ValueError:
            messagebox.showerror("Error", "Invalid date/time format. Use YYYY-MM-DD and HH:MM")
            return None

        if start_dt <= datetime.now(start_dt.tzinfo):
            messagebox.showerror("Error", "Scheduled start time must be in the future")
            return None

        try:
            amount = float(self.interval_entry.get().strip())
            if amount < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Error", "Interval must be a positive number")
            return None

        unit = self.interval_unit_var.get()
        delta = timedelta(hours=amount) if unit == "hours" else timedelta(days=amount)

        return [(start_dt + delta * i).strftime("%Y-%m-%dT%H:%M:%SZ") for i in range(n)]

    def do_batch_upload(self, selected, publish_times):
        """Worker thread: generate SEO + upload each clip sequentially"""
        try:
            from youtube_uploader import YouTubeUploader, generate_seo_metadata
            uploader = YouTubeUploader(
                status_callback=lambda m: self.after(0, lambda msg=m: self.current_label.configure(text=msg))
            )
        except ImportError:
            self.after(0, lambda: self.on_batch_error(
                "YouTube upload module not available.\n"
                "Install: pip install google-api-python-client google-auth-oauthlib"))
            return

        total = len(selected)
        use_seo = self.seo_var.get()

        for i, row in enumerate(selected):
            if self.cancel_requested:
                break

            clip = row["clip"]
            self.after(0, lambda idx=i: self.set_overall(idx, total))
            self.after(0, lambda r=row: self.set_row_status(r, "🟡 working..."))

            # 1. Generate (or reuse) SEO metadata
            metadata = row["metadata"]
            if use_seo and metadata is None:
                self.after(0, lambda r=row: self.set_row_status(r, "✍️ generating SEO..."))
                try:
                    metadata = generate_seo_metadata(
                        self.openai_client,
                        clip["title"],
                        clip.get("hook_text", ""),
                        self.model,
                        self.temperature,
                        platform="youtube"
                    )
                    row["metadata"] = metadata
                except Exception:
                    metadata = {
                        "title": f"🔥 {clip['title']}"[:100],
                        "description": f"{clip.get('hook_text', '')}\n\n#shorts #viral #fyp",
                        "tags": ["shorts", "viral", "fyp"]
                    }
                    row["metadata"] = metadata
            elif metadata is None:
                metadata = {
                    "title": clip["title"][:100],
                    "description": clip.get("hook_text", ""),
                    "tags": []
                }
                row["metadata"] = metadata

            # 2. Upload
            publish_at = publish_times[i] if publish_times else None
            self.after(0, lambda r=row, t=metadata["title"]: self.set_row_status(r, f"⬆️ uploading... {t[:30]}"))
            self.after(0, lambda: self.current_bar.set(0))

            result = uploader.upload_video(
                video_path=str(clip["video"]),
                title=metadata["title"],
                description=metadata["description"],
                tags=metadata.get("tags", []),
                privacy_status=self.privacy_var.get(),
                publish_at=publish_at,
                progress_callback=lambda p, r=row: self.after(0, lambda pp=p, rr=r: self.on_clip_progress(rr, pp))
            )

            row["result"] = result
            if result.get("success"):
                url = result.get("url", "")
                self.after(0, lambda r=row, u=url, pa=publish_at: self.on_clip_done(r, u, pa))
                self._save_to_data_json(clip, metadata, result)
            else:
                err = result.get("error", "Unknown error")
                self.after(0, lambda r=row, e=err: self.on_clip_failed(r, e))

        self.after(0, lambda: self.on_batch_complete(total))

    def set_overall(self, idx, total):
        self.overall_label.configure(text=f"Uploading clip {idx + 1} of {total}")
        self.overall_bar.set(idx / total if total else 0)

    def set_row_status(self, row, text):
        row["status_label"].configure(text=text, text_color="gray")

    def on_clip_progress(self, row, progress):
        self.current_label.configure(text=f"{row['clip']['title'][:40]} — {progress}%")
        self.current_bar.set(progress / 100)

    def on_clip_done(self, row, url, publish_at):
        if publish_at:
            text = f"✅ scheduled {publish_at}"
        else:
            text = f"✅ uploaded"
        row["status_label"].configure(text=text, text_color="#27ae60")
        row["var"].set(False)  # visually "done" — uncheck so it won't be re-counted

    def on_clip_failed(self, row, error):
        row["status_label"].configure(text=f"❌ {error[:50]}", text_color="#e74c3c")

    def _save_to_data_json(self, clip, metadata, result):
        """Persist generated metadata + upload result to the clip's data.json"""
        try:
            data_file = clip["folder"] / "data.json"
            if data_file.exists():
                with open(data_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
            else:
                data = {}
            data["youtube_title"] = metadata.get("title", "")
            data["youtube_description"] = metadata.get("description", "")
            data["youtube_tags"] = metadata.get("tags", [])
            data["youtube_url"] = result.get("url", "")
            data["youtube_video_id"] = result.get("video_id", "")
            with open(data_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def on_batch_complete(self, total):
        """All clips processed"""
        self.uploading = False
        self.overall_bar.set(1)
        self.current_bar.set(1)

        success = sum(1 for r in self.clip_rows if r.get("result") and r["result"].get("success"))
        failed = sum(1 for r in self.clip_rows if r.get("result") and not r["result"].get("success"))

        self.overall_label.configure(text=f"Done — {success} uploaded, {failed} failed")

        summary_lines = []
        for r in self.clip_rows:
            res = r.get("result")
            if res and res.get("success"):
                summary_lines.append(f"✅ {r['clip']['title'][:35]}")
                if res.get("url"):
                    summary_lines.append(f"    {res['url']}")
            elif res:
                summary_lines.append(f"❌ {r['clip']['title'][:35]} — {res.get('error', '')[:40]}")

        detail = "\n".join(summary_lines) if summary_lines else "No clips processed."
        messagebox.showinfo("Batch Upload Complete",
            f"Successfully uploaded {success}/{success + failed} clips.\n\n{detail}")

        self.upload_btn.configure(state="normal", text="⬆️ Upload All")
        self.update_selected_count()

    def on_batch_error(self, message):
        self.uploading = False
        self.upload_btn.configure(state="normal", text="⬆️ Upload All")
        messagebox.showerror("Batch Upload Error", message)

    def on_close(self):
        if self.uploading:
            if messagebox.askyesno("Cancel upload?",
                "An upload is in progress. Cancel after the current clip finishes?"):
                self.cancel_requested = True
                self.upload_btn.configure(text="Cancelling...")
            return
        self.destroy()
