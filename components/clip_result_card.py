import os
import sys
import subprocess
import threading
import customtkinter as ctk
from pathlib import Path
from PIL import Image
from models.video_task import VideoTask, TaskStatus


class ClipResultCard(ctk.CTkFrame):
    """Reactive card for a completed clip.

    Appears dynamically in a scrollable list as each clip finishes.
    Displays clip title and action buttons.
    """

    def __init__(self, parent, task: VideoTask,
                 on_upload=None, on_seo=None):
        super().__init__(parent, fg_color=("gray85", "gray20"), corner_radius=10)
        self.task = task
        self.on_upload = on_upload
        self.on_seo = on_seo

        self._build_ui()

    def _build_ui(self):
        self.pack(fill="x", pady=4, padx=5)

        # Left: thumbnail placeholder
        thumb_frame = ctk.CTkFrame(self, width=100, height=70,
                                   fg_color=("gray75", "gray30"), corner_radius=6)
        thumb_frame.pack(side="left", padx=8, pady=8)
        thumb_frame.pack_propagate(False)

        thumb_label = ctk.CTkLabel(thumb_frame, text="🎬", font=ctk.CTkFont(size=24))
        thumb_label.place(relx=0.5, rely=0.5, anchor="center")

        # Try to load actual thumbnail from video
        self._load_thumb_async(thumb_frame)

        # Middle: info
        info = ctk.CTkFrame(self, fg_color="transparent")
        info.pack(side="left", fill="both", expand=True, pady=8)

        ctk.CTkLabel(info, text=self.task.title[:45],
                     font=ctk.CTkFont(size=13, weight="bold"),
                     anchor="w").pack(fill="x")

        if self.task.hook_text:
            ctk.CTkLabel(info, text=f"💬 {self.task.hook_text[:60]}",
                         font=ctk.CTkFont(size=10),
                         text_color="gray", anchor="w").pack(fill="x")

        status_colors = {
            TaskStatus.COMPLETED: "#27ae60",
            TaskStatus.FAILED: "#e74c3c",
            TaskStatus.PROCESSING: "#3498db",
        }
        sc = status_colors.get(self.task.status, "gray")
        ctk.CTkLabel(info, text=f"✓ Done  ({self.task.duration:.0f}s)" if self.task.duration else "✓ Done",
                     font=ctk.CTkFont(size=10), text_color=sc, anchor="w").pack(fill="x")

        # Right: action buttons
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(side="right", padx=8, pady=8)

        ctk.CTkButton(btn_frame, text="▶", width=40, height=30,
                      fg_color=("gray60", "gray40"),
                      command=self._play).pack(side="left", padx=2)

        ctk.CTkButton(btn_frame, text="📤 Upload", width=65, height=30,
                      fg_color="#e67e22", hover_color="#d35400",
                      command=self._on_upload).pack(side="left", padx=2)

        ctk.CTkButton(btn_frame, text="📝 SEO", width=55, height=30,
                      fg_color="#8e44ad", hover_color="#9b59b6",
                      command=self._on_seo).pack(side="left", padx=2)

    def _load_thumb_async(self, frame: ctk.CTkFrame):
        def extract():
            try:
                import cv2
                vp = self.task.video_path
                if vp is None:
                    return
                cap = cv2.VideoCapture(str(vp))
                cap.set(cv2.CAP_PROP_POS_FRAMES, 15)
                ret, img = cap.read()
                cap.release()
                if ret:
                    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                    pil_img = Image.fromarray(img)
                    pil_img.thumbnail((100, 70), Image.Resampling.LANCZOS)
                    self.after(0, lambda: self._show_thumb(frame, pil_img))
            except Exception:
                pass
        threading.Thread(target=extract, daemon=True).start()

    def _show_thumb(self, frame: ctk.CTkFrame, img: Image.Image):
        for w in frame.winfo_children():
            w.destroy()
        ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=img.size)
        self._thumb_ref = ctk_img
        ctk.CTkLabel(frame, image=ctk_img, text="").place(relx=0.5, rely=0.5, anchor="center")

    def _on_upload(self):
        if not self.on_upload:
            return
        # Show platform picker dialog
        dialog = ctk.CTkToplevel(self)
        dialog.title("Upload Clip")
        dialog.geometry("300x200")
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()

        ctk.CTkLabel(dialog, text=f"Upload: {self.task.title[:35]}",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     anchor="w").pack(fill="x", padx=20, pady=(15, 5))

        yt_var = ctk.BooleanVar(value=True)
        fb_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(dialog, text="📺 YouTube", variable=yt_var).pack(anchor="w", padx=20, pady=4)
        ctk.CTkCheckBox(dialog, text="📘 Facebook", variable=fb_var).pack(anchor="w", padx=20, pady=4)

        def do_upload():
            dialog.destroy()
            if yt_var.get() and fb_var.get():
                self.after(50, lambda: self.on_upload(self.task, "both"))
            elif yt_var.get():
                self.after(50, lambda: self.on_upload(self.task, "youtube"))
            elif fb_var.get():
                self.after(50, lambda: self.on_upload(self.task, "facebook"))

        ctk.CTkButton(dialog, text="⬆ Upload", height=36,
                      fg_color="#e67e22", hover_color="#d35400",
                      command=do_upload).pack(pady=(10, 0))

    def _on_seo(self):
        if self.on_seo:
            self.on_seo(self.task)

    def _play(self):
        if not self.task.video_path or not Path(self.task.video_path).exists():
            return
        p = str(self.task.video_path)
        if sys.platform == "win32":
            os.startfile(p)
        elif sys.platform == "darwin":
            subprocess.run(["open", p])
        else:
            subprocess.run(["xdg-open", p])
