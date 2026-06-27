"""
Manual Credit Editor dialog

Opens from the Results page. Lets the user type / edit a credit text and
customise its look (position, size, opacity, colour, optional background box),
then burns it onto an already-finished clip via ``credit_editor.CreditEditor``.

The render runs in a background thread so the UI never freezes.
"""

import sys
import threading
from pathlib import Path
from tkinter import messagebox

import tkinter as tk
import customtkinter as ctk


class CreditEditorDialog(ctk.CTkToplevel):
    """Dialog for manually adding / editing a credit on a finished clip."""

    # 9:16 preview canvas dimensions (represents a 1080x1920 frame)
    CANVAS_W = 270
    CANVAS_H = 480

    def __init__(self, parent, clip: dict, config):
        super().__init__(parent)
        self.clip = clip
        self.config = config
        self.applying = False
        self.text_item = None
        self.dragging = False
        self.drag_offset_x = 0
        self.drag_offset_y = 0

        self.title("Edit Credit")
        self.geometry("620x720")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.set_dialog_icon()
        self._load_defaults()
        self.create_ui()
        self.after(120, self._update_preview)

    # ------------------------------------------------------------------
    # Setup helpers
    # ------------------------------------------------------------------
    def set_dialog_icon(self):
        try:
            from PIL import Image
            from utils.helpers import get_bundle_dir
            assets = get_bundle_dir() / "assets"
            icon_png = assets / "icon.png"
            icon_ico = assets / "icon.ico"
            if sys.platform == "win32":
                if icon_ico.exists():
                    self.iconbitmap(str(icon_ico))
                elif icon_png.exists():
                    img = Image.open(icon_png)
                    tmp = assets / "icon.ico"
                    img.save(str(tmp), format="ICO",
                             sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
                    self.iconbitmap(str(tmp))
            elif icon_png.exists():
                photo = tk.PhotoImage(file=str(icon_png))
                self.iconphoto(True, photo)
                self._icon_photo = photo
        except Exception:
            pass

    def _config_dict(self) -> dict:
        if hasattr(self.config, "config"):
            return self.config.config
        return self.config or {}

    def _load_defaults(self):
        cfg = self._config_dict()
        credit = cfg.get("credit_watermark", {})
        self._pos_x = credit.get("position_x", 0.5)
        self._pos_y = credit.get("position_y", 0.95)
        self._size = credit.get("size", 0.03)
        self._opacity = credit.get("opacity", 0.7)

        channel = cfg.get("channel_name", "") or ""
        default_text = f"Source: {channel}" if channel else "Source: @channel"
        self._default_text = default_text

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------
    def create_ui(self):
        main = ctk.CTkFrame(self)
        main.pack(fill="both", expand=True, padx=20, pady=20)

        ctk.CTkLabel(main, text="🏷️ Edit Credit",
                     font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(0, 10))

        # Clip info
        info = ctk.CTkFrame(main, fg_color=("gray85", "gray20"))
        info.pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(info, text=f"📹 {self.clip.get('title', 'Untitled')[:50]}",
                     anchor="w").pack(fill="x", padx=10, pady=8)

        scroll = ctk.CTkScrollableFrame(main, height=420)
        scroll.pack(fill="both", expand=True, pady=(0, 10))

        # --- Credit text ---
        ctk.CTkLabel(scroll, text="Credit Text", anchor="w",
                     font=ctk.CTkFont(weight="bold")).pack(fill="x", pady=(4, 0))
        ctk.CTkLabel(scroll,
                     text="Type the credit shown on the video. Press Enter for a new line.",
                     anchor="w", font=ctk.CTkFont(size=10), text_color="gray").pack(fill="x")
        self.text_box = ctk.CTkTextbox(scroll, height=70)
        self.text_box.pack(fill="x", pady=(4, 0))
        self.text_box.insert("1.0", self._default_text)
        self.text_box.bind("<KeyRelease>", lambda _e: self._update_preview())

        # --- Position (drag on 9:16 canvas) ---
        ctk.CTkLabel(scroll, text="Position", anchor="w",
                     font=ctk.CTkFont(weight="bold")).pack(fill="x", pady=(14, 0))
        ctk.CTkLabel(scroll, text="Drag the text to move it on the video.",
                     anchor="w", font=ctk.CTkFont(size=10), text_color="gray").pack(fill="x")

        canvas_wrap = ctk.CTkFrame(scroll, fg_color=("gray85", "gray20"))
        canvas_wrap.pack(fill="x", pady=(4, 6))
        self.canvas = tk.Canvas(canvas_wrap, width=self.CANVAS_W, height=self.CANVAS_H,
                                bg="#1a1a1a", highlightthickness=1,
                                highlightbackground="gray")
        self.canvas.pack(padx=10, pady=10)
        self.canvas.create_rectangle(0, 0, self.CANVAS_W, self.CANVAS_H,
                                     outline="gray", width=2)
        self.canvas.create_text(self.CANVAS_W / 2, self.CANVAS_H / 2,
                                text="9:16 Preview", fill="gray45",
                                font=("Arial", 11))
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)

        # --- Size + Opacity sliders ---
        size_frame = ctk.CTkFrame(scroll, fg_color="transparent")
        size_frame.pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(size_frame, text="Size", width=60, anchor="w").pack(side="left")
        self.size_var = ctk.DoubleVar(value=self._size)
        self.size_slider = ctk.CTkSlider(size_frame, from_=0.02, to=0.09,
                                         variable=self.size_var,
                                         command=lambda _v: self._update_preview(),
                                         number_of_steps=35)
        self.size_slider.pack(side="left", fill="x", expand=True, padx=(4, 8))
        self.size_label = ctk.CTkLabel(size_frame, text="3%", width=42, anchor="e")
        self.size_label.pack(side="left")

        opa_frame = ctk.CTkFrame(scroll, fg_color="transparent")
        opa_frame.pack(fill="x", pady=(6, 0))
        ctk.CTkLabel(opa_frame, text="Opacity", width=60, anchor="w").pack(side="left")
        self.opacity_var = ctk.DoubleVar(value=self._opacity)
        self.opacity_slider = ctk.CTkSlider(opa_frame, from_=0.1, to=1.0,
                                            variable=self.opacity_var,
                                            command=lambda _v: self._update_preview(),
                                            number_of_steps=18)
        self.opacity_slider.pack(side="left", fill="x", expand=True, padx=(4, 8))
        self.opacity_label = ctk.CTkLabel(opa_frame, text="70%", width=42, anchor="e")
        self.opacity_label.pack(side="left")

        # --- Colour + background box ---
        style_frame = ctk.CTkFrame(scroll, fg_color="transparent")
        style_frame.pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(style_frame, text="Colour", width=60, anchor="w").pack(side="left")
        self.color_var = ctk.StringVar(value="white")
        ctk.CTkOptionMenu(style_frame, variable=self.color_var,
                          values=["white", "yellow", "red", "cyan", "lime", "orange"],
                          width=110, height=28,
                          command=lambda _v: self._update_preview()).pack(side="left", padx=(4, 16))
        self.box_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(style_frame, text="Background box",
                        variable=self.box_var,
                        command=self._update_preview).pack(side="left")

        # --- Progress + buttons ---
        self.status_label = ctk.CTkLabel(main, text="", text_color="gray",
                                         anchor="w", font=ctk.CTkFont(size=11))
        self.status_label.pack(fill="x")
        self.progress_bar = ctk.CTkProgressBar(main)
        self.progress_bar.pack(fill="x", pady=(4, 10))
        self.progress_bar.set(0)

        btn_frame = ctk.CTkFrame(main, fg_color="transparent")
        btn_frame.pack(fill="x")
        ctk.CTkButton(btn_frame, text="Cancel", height=42, fg_color="gray",
                      command=self.destroy).pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.apply_btn = ctk.CTkButton(btn_frame, text="✅ Apply Credit", height=42,
                                       fg_color="#27ae60", hover_color="#2ecc71",
                                       command=self.start_apply)
        self.apply_btn.pack(side="left", fill="x", expand=True, padx=(5, 0))

    # ------------------------------------------------------------------
    # Canvas preview
    # ------------------------------------------------------------------
    def _preview_text(self) -> str:
        raw = self.text_box.get("1.0", "end-1c").strip()
        return raw if raw else self._default_text

    def _update_preview(self, *_args):
        try:
            size_pct = int(self.size_var.get() * 100)
            self.size_label.configure(text=f"{size_pct}%")
            opa_pct = int(self.opacity_var.get() * 100)
            self.opacity_label.configure(text=f"{opa_pct}%")
        except Exception:
            pass

        if self.text_item:
            self.canvas.delete(self.text_item)
            self.text_item = None

        font_size = max(8, min(int(1920 * self.size_var.get() * 0.25), 28))
        gray = int(255 * self.opacity_var.get())
        color = "#%02x%02x%02x" % (gray, gray, gray)

        x = self._pos_x * self.CANVAS_W
        y = self._pos_y * self.CANVAS_H

        self.text_item = self.canvas.create_text(
            x, y, text=self._preview_text(), fill=color,
            font=("Arial", font_size, "bold"), anchor="center", justify="center",
        )

    def _on_click(self, event):
        if not self.text_item:
            return
        bbox = self.canvas.bbox(self.text_item)
        if not bbox:
            return
        margin = 12
        if (bbox[0] - margin <= event.x <= bbox[2] + margin and
                bbox[1] - margin <= event.y <= bbox[3] + margin):
            self.dragging = True
            cx = (bbox[0] + bbox[2]) / 2
            cy = (bbox[1] + bbox[3]) / 2
            self.drag_offset_x = event.x - cx
            self.drag_offset_y = event.y - cy

    def _on_drag(self, event):
        if not self.dragging:
            return
        nx = max(20, min(event.x - self.drag_offset_x, self.CANVAS_W - 20))
        ny = max(15, min(event.y - self.drag_offset_y, self.CANVAS_H - 15))
        self._pos_x = nx / self.CANVAS_W
        self._pos_y = ny / self.CANVAS_H
        self._update_preview()

    def _on_release(self, _event):
        self.dragging = False

    # ------------------------------------------------------------------
    # Render
    # ------------------------------------------------------------------
    def start_apply(self):
        if self.applying:
            return
        text = self._preview_text()
        if not text.strip():
            messagebox.showerror("Error", "Credit text cannot be empty.", parent=self)
            return

        src = Path(self.clip.get("video", ""))
        if not src.exists():
            messagebox.showerror("Error", f"Video not found:\n{src}", parent=self)
            return

        out_path = str(src.with_name(f"{src.stem}_credit{src.suffix}"))

        # Snapshot settings (read on worker thread)
        settings = dict(
            text=text,
            position_x=float(self._pos_x),
            position_y=float(self._pos_y),
            size=float(self.size_var.get()),
            opacity=float(self.opacity_var.get()),
            color=self.color_var.get(),
            box=bool(self.box_var.get()),
        )

        self.applying = True
        self.apply_btn.configure(state="disabled", text="Applying...")
        self.progress_bar.set(0)
        self.status_label.configure(text="Rendering credit...")

        def work():
            try:
                from credit_editor import CreditEditor
                from utils.helpers import get_ffmpeg_path
                editor = CreditEditor(
                    ffmpeg_path=get_ffmpeg_path(),
                    log_callback=lambda m: self.after(0, lambda mm=m: self.status_label.configure(text=mm[:140])),
                    progress_callback=lambda p: self.after(0, lambda pp=p: self.progress_bar.set(pp)),
                )
                editor.apply(str(src), out_path, **settings)
                self.after(0, lambda: self._on_done(True, out_path, None))
            except Exception as e:
                self.after(0, lambda: self._on_done(False, None, str(e)))

        threading.Thread(target=work, daemon=True).start()

    def _on_done(self, ok, out_path, err):
        self.applying = False
        self.apply_btn.configure(state="normal", text="✅ Apply Credit")
        if ok:
            self.progress_bar.set(1.0)
            self.status_label.configure(text=f"✅ Saved: {Path(out_path).name}",
                                        text_color="#2ecc71")
            if messagebox.askyesno("Credit Applied",
                                   f"Credit added to:\n{out_path}\n\nOpen the file?",
                                   parent=self):
                self._open_file(out_path)
        else:
            self.status_label.configure(text=f"❌ {err}", text_color="#e74c3c")
            messagebox.showerror("Credit Error", f"Failed:\n\n{err}", parent=self)

    @staticmethod
    def _open_file(path):
        import subprocess
        import os
        if sys.platform == "win32":
            os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.run(["open", path])
        else:
            subprocess.run(["xdg-open", path])
