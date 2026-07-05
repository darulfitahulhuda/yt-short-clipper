"""
Hook Style Settings Sub-Page

Lets the user customize how the hook scene at the start of each clip looks:
font family, font color, optional background color, optional stroke/outline
color, corner radius, and on-screen position.
"""

import tkinter as tk
from tkinter import colorchooser

import customtkinter as ctk

from pages.settings.base_dialog import BaseSettingsSubPage
from utils.font_scanner import (
    get_font_names,
    get_path_for_name,
    find_default_font,
)


# Defaults match the previous hard-coded look (white BG, gold text, sharp corners)
DEFAULT_FONT_COLOR = "#FFD700"
DEFAULT_BG_ENABLED = True
DEFAULT_BG_COLOR = "#FFFFFF"
DEFAULT_CORNER_RADIUS = 0
DEFAULT_STROKE_ENABLED = False
DEFAULT_STROKE_COLOR = "#000000"
DEFAULT_POS_X = 0.5      # horizontal center
DEFAULT_POS_Y = 0.333    # 1/3 from top (matches the old start_y = height // 3)
DEFAULT_FONT_SIZE = 0.054  # ~58 / 1080, expressed as fraction of video width
DEFAULT_TTS_SPEED = 1.0   # hook voice speech speed (1.0 = normal)
DEFAULT_CUSTOM_AUDIO_ENABLED = True  # Allow custom MP3 per-clip


class HookStyleSettingsSubPage(BaseSettingsSubPage):
    """Sub-page for configuring the hook overlay style."""

    # Canvas dimensions (9:16 aspect, scaled down)
    CANVAS_W = 270
    CANVAS_H = 480

    def __init__(self, parent, config, on_save_callback, on_back_callback):
        self.config = config
        self.on_save_callback = on_save_callback

        # Drag state
        self.dragging = False
        self.drag_offset_x = 0
        self.drag_offset_y = 0

        # Canvas item ids (so we can delete + redraw cleanly)
        self.text_items_list = []
        self.main_text_item = None

        super().__init__(parent, "Hook Style", on_back_callback)

        self.create_content()
        self.load_config()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def create_content(self):
        # Info note
        ctk.CTkLabel(
            self.content,
            text="Customize the look of the opening hook scene. Drag the box on the preview to set position.",
            font=ctk.CTkFont(size=11),
            text_color="gray",
            wraplength=600,
            justify="left",
        ).pack(anchor="w", pady=(0, 15))

        # Two-column layout: preview on the left, controls on the right
        body = ctk.CTkFrame(self.content, fg_color="transparent")
        body.pack(fill="both", expand=True)

        # --- Preview column ---
        preview_col = ctk.CTkFrame(body, fg_color=("gray90", "gray17"), corner_radius=10)
        preview_col.pack(side="left", padx=(0, 16), anchor="n")

        ctk.CTkLabel(
            preview_col,
            text="\U0001F441  Live Preview",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w", padx=15, pady=(12, 8))

        canvas_frame = ctk.CTkFrame(preview_col, fg_color=("gray80", "gray14"), corner_radius=8)
        canvas_frame.pack(padx=15)

        self.canvas = tk.Canvas(
            canvas_frame,
            width=self.CANVAS_W,
            height=self.CANVAS_H,
            bg="#1a1a1a",
            highlightthickness=1,
            highlightbackground="gray",
        )
        self.canvas.pack(padx=10, pady=10)

        # 9:16 frame outline + label
        self.canvas.create_rectangle(
            0, 0, self.CANVAS_W, self.CANVAS_H, outline="gray", width=2
        )
        self.canvas.create_text(
            self.CANVAS_W // 2,
            self.CANVAS_H - 20,
            text="9:16 Video Preview",
            fill="gray50",
            font=("Arial", 10),
        )

        # Drag handlers
        self.canvas.bind("<Button-1>", self._on_canvas_click)
        self.canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_canvas_release)

        ctk.CTkLabel(
            preview_col,
            text="\U0001F446 Drag the hook box above to reposition it.",
            font=ctk.CTkFont(size=10),
            text_color="gray",
        ).pack(anchor="w", padx=15, pady=(8, 12))

        # --- Controls column ---
        controls = ctk.CTkFrame(body, fg_color="transparent")
        controls.pack(side="left", fill="both", expand=True, anchor="n")

        # === Card: Font ===
        font_card = self._card(controls, "\U0001F524  Font")

        ctk.CTkLabel(font_card, text="Font Family", font=ctk.CTkFont(size=11)).pack(
            anchor="w", padx=15
        )
        font_names = get_font_names()
        if not font_names:
            font_names = ["Arial"]
        self.font_var = ctk.StringVar(value=font_names[0])
        self.font_dropdown = ctk.CTkComboBox(
            font_card,
            values=font_names,
            variable=self.font_var,
            command=lambda _v: self._update_preview(),
            state="readonly",
            height=36,
        )
        self.font_dropdown.pack(fill="x", padx=15, pady=(5, 12))

        ctk.CTkLabel(font_card, text="Font Size", font=ctk.CTkFont(size=11)).pack(
            anchor="w", padx=15
        )
        size_row = ctk.CTkFrame(font_card, fg_color="transparent")
        size_row.pack(fill="x", padx=15, pady=(5, 14))
        self.font_size_var = ctk.DoubleVar(value=DEFAULT_FONT_SIZE)
        ctk.CTkSlider(
            size_row,
            from_=0.025,
            to=0.10,
            variable=self.font_size_var,
            command=lambda _v: self._update_preview(),
            number_of_steps=30,
        ).pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.font_size_label = ctk.CTkLabel(size_row, text="5.4%", width=50, anchor="e")
        self.font_size_label.pack(side="right")

        # === Card: Colors ===
        color_card = self._card(controls, "\U0001F3A8  Colors")

        # Text color (always on)
        self._build_color_row(color_card, "Text Color", "font", DEFAULT_FONT_COLOR)

        # Background color (optional)
        self._build_color_row(
            color_card, "Background Color", "bg", DEFAULT_BG_COLOR,
            toggle=True, initial_enabled=DEFAULT_BG_ENABLED,
        )

        # Stroke / outline color (optional)
        self._build_color_row(
            color_card, "Stroke Color", "stroke", DEFAULT_STROKE_COLOR,
            toggle=True, initial_enabled=DEFAULT_STROKE_ENABLED,
        )

        ctk.CTkLabel(
            color_card,
            text="Tip: click a color swatch to open the color picker, or type a hex code.\n"
                 "Use the switches to make Background / Stroke optional.",
            font=ctk.CTkFont(size=10),
            text_color="gray",
            justify="left",
        ).pack(anchor="w", padx=15, pady=(0, 14))

        # === Card: Shape & Position ===
        shape_card = self._card(controls, "\U0001F4D0  Shape & Position")

        ctk.CTkLabel(
            shape_card, text="Corner Radius (px)", font=ctk.CTkFont(size=11)
        ).pack(anchor="w", padx=15)
        ctk.CTkLabel(
            shape_card,
            text="In output video pixels (0 = sharp corners).",
            font=ctk.CTkFont(size=10),
            text_color="gray",
        ).pack(anchor="w", padx=15, pady=(2, 0))
        radius_row = ctk.CTkFrame(shape_card, fg_color="transparent")
        radius_row.pack(fill="x", padx=15, pady=(5, 14))
        self.corner_radius_var = ctk.IntVar(value=DEFAULT_CORNER_RADIUS)
        ctk.CTkSlider(
            radius_row,
            from_=0,
            to=80,
            variable=self.corner_radius_var,
            command=lambda _v: self._update_preview(),
            number_of_steps=80,
        ).pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.radius_label = ctk.CTkLabel(radius_row, text="0 px", width=60, anchor="e")
        self.radius_label.pack(side="right")

        ctk.CTkLabel(
            shape_card, text="Position Presets", font=ctk.CTkFont(size=11)
        ).pack(anchor="w", padx=15)
        preset_row = ctk.CTkFrame(shape_card, fg_color="transparent")
        preset_row.pack(fill="x", padx=15, pady=(5, 10))
        for label, y_frac in (("Top", 0.15), ("Middle", 0.5), ("Bottom", 0.85)):
            ctk.CTkButton(
                preset_row, text=label, height=30,
                fg_color=("gray75", "gray25"), hover_color=("gray65", "gray32"),
                command=lambda y=y_frac: self._set_position_preset(y),
            ).pack(side="left", fill="x", expand=True, padx=(0, 6) if label != "Bottom" else (0, 0))

        self.position_label = ctk.CTkLabel(
            shape_card,
            text="X: 50%  Y: 33%",
            font=ctk.CTkFont(size=11),
            text_color="gray",
        )
        self.position_label.pack(anchor="w", padx=15, pady=(0, 14))

        # === Card: Animation & Voice ===
        motion_card = self._card(controls, "\U0001F3AC  Animation & Voice")

        ctk.CTkLabel(motion_card, text="Animation", font=ctk.CTkFont(size=11)).pack(
            anchor="w", padx=15
        )
        ctk.CTkLabel(
            motion_card,
            text="Ken Burns = slow zoom on background. Pop = text pops in.",
            font=ctk.CTkFont(size=10),
            text_color="gray",
        ).pack(anchor="w", padx=15, pady=(2, 0))
        self.animation_values = ["Ken Burns + Pop", "Ken Burns", "Pop Only", "None (Static)"]
        self.animation_keys = ["ken_burns+pop", "ken_burns", "pop", "none"]
        self.animation_var = ctk.StringVar(value=self.animation_values[0])
        ctk.CTkOptionMenu(
            motion_card, values=self.animation_values, variable=self.animation_var,
            height=36,
        ).pack(fill="x", padx=15, pady=(5, 14))

        ctk.CTkLabel(motion_card, text="Voice Speed", font=ctk.CTkFont(size=11)).pack(
            anchor="w", padx=15
        )
        ctk.CTkLabel(
            motion_card,
            text="Talking speed of the hook voice (1.0x = normal).",
            font=ctk.CTkFont(size=10),
            text_color="gray",
        ).pack(anchor="w", padx=15, pady=(2, 0))
        speed_row = ctk.CTkFrame(motion_card, fg_color="transparent")
        speed_row.pack(fill="x", padx=15, pady=(5, 14))
        self.tts_speed_var = ctk.DoubleVar(value=DEFAULT_TTS_SPEED)
        ctk.CTkSlider(
            speed_row,
            from_=0.5,
            to=2.0,
            variable=self.tts_speed_var,
            command=lambda _v: self._update_speed_label(),
            number_of_steps=30,
        ).pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.tts_speed_label = ctk.CTkLabel(speed_row, text="1.0x", width=50, anchor="e")
        self.tts_speed_label.pack(side="right")

        # Custom Hook Audio toggle
        custom_audio_row = ctk.CTkFrame(motion_card, fg_color="transparent")
        custom_audio_row.pack(fill="x", padx=15, pady=(0, 14))
        ctk.CTkLabel(
            custom_audio_row, text="\U0001F3B5  Enable Custom Hook Audio",
            font=ctk.CTkFont(size=11)
        ).pack(side="left")
        self.custom_audio_var = ctk.BooleanVar(value=DEFAULT_CUSTOM_AUDIO_ENABLED)
        ctk.CTkSwitch(
            custom_audio_row, text="", variable=self.custom_audio_var, width=36, height=18,
        ).pack(side="right")

        ctk.CTkButton(
            controls,
            text="\u21BA Reset to Default",
            height=34,
            fg_color=("gray70", "gray30"),
            hover_color=("gray60", "gray35"),
            command=self._reset_defaults,
        ).pack(fill="x", pady=(2, 0))

        # Save button at bottom of content
        self.create_save_button(self.save_settings)

        # Position state vars
        self.pos_x_var = ctk.DoubleVar(value=DEFAULT_POS_X)
        self.pos_y_var = ctk.DoubleVar(value=DEFAULT_POS_Y)

        # Initial preview render
        self.after(100, self._update_preview)

    def _card(self, parent, title):
        """Create a titled card frame (matches the app's section style)."""
        card = ctk.CTkFrame(parent, fg_color=("gray90", "gray17"), corner_radius=10)
        card.pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(
            card, text=title, font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor="w", padx=15, pady=(12, 8))
        return card

    def _set_position_preset(self, y_frac: float):
        self.pos_x_var.set(DEFAULT_POS_X)
        self.pos_y_var.set(y_frac)
        self._update_preview()

    def _build_color_row(self, parent, label, target, initial_hex,
                          toggle=False, initial_enabled=True):
        """Build a swatch + hex-entry color control, optionally with an on/off switch.

        Sets ``self.<target>_color`` / ``self.<target>_color_swatch`` /
        ``self.<target>_color_entry``, and when ``toggle`` is True also
        ``self.<target>_enabled_var``.
        """
        col = ctk.CTkFrame(parent, fg_color="transparent")
        col.pack(fill="x", padx=15, pady=(0, 12))

        header = ctk.CTkFrame(col, fg_color="transparent")
        header.pack(fill="x")
        ctk.CTkLabel(header, text=label, font=ctk.CTkFont(size=11)).pack(side="left")

        if toggle:
            enabled_var = ctk.BooleanVar(value=initial_enabled)
            setattr(self, f"{target}_enabled_var", enabled_var)
            ctk.CTkSwitch(
                header, text="", variable=enabled_var, width=36, height=18,
                command=lambda: self._on_color_toggle(target),
            ).pack(side="right")

        row = ctk.CTkFrame(col, fg_color="transparent")
        row.pack(fill="x", pady=(5, 0))

        setattr(self, f"{target}_color", initial_hex)

        swatch = tk.Frame(
            row, bg=initial_hex, width=32, height=32,
            highlightthickness=1, highlightbackground="gray",
            cursor="hand2" if (not toggle or initial_enabled) else "arrow",
        )
        swatch.pack(side="left", padx=(0, 8))
        swatch.pack_propagate(False)
        swatch.bind("<Button-1>", lambda _e: self._pick_color(target))
        setattr(self, f"{target}_color_swatch", swatch)

        entry = ctk.CTkEntry(row, height=32)
        entry.insert(0, initial_hex)
        entry.bind("<Return>", lambda _e: self._apply_color_entry(target))
        entry.bind("<FocusOut>", lambda _e: self._apply_color_entry(target))
        entry.pack(side="left", fill="x", expand=True)
        if toggle and not initial_enabled:
            entry.configure(state="disabled")
        setattr(self, f"{target}_color_entry", entry)

        return col

    def _on_color_toggle(self, target: str):
        enabled = getattr(self, f"{target}_enabled_var").get()
        entry = getattr(self, f"{target}_color_entry")
        swatch = getattr(self, f"{target}_color_swatch")
        entry.configure(state="normal" if enabled else "disabled")
        swatch.configure(cursor="hand2" if enabled else "arrow")
        self._update_preview()

    # ------------------------------------------------------------------
    # Voice speed label
    # ------------------------------------------------------------------
    def _update_speed_label(self, *_args):
        self.tts_speed_label.configure(text=f"{self.tts_speed_var.get():.1f}x")

    # ------------------------------------------------------------------
    # Color handling
    # ------------------------------------------------------------------
    def _pick_color(self, target: str):
        # Ignore clicks on a disabled (toggled-off) swatch.
        enabled_var = getattr(self, f"{target}_enabled_var", None)
        if enabled_var is not None and not enabled_var.get():
            return
        current = getattr(self, f"{target}_color")
        rgb, hex_str = colorchooser.askcolor(color=current, title=f"Pick {target} color")
        if hex_str:
            self._set_color(target, hex_str)

    def _apply_color_entry(self, target: str):
        entry = getattr(self, f"{target}_color_entry")
        value = entry.get().strip()
        if not value:
            return
        if not value.startswith("#"):
            value = "#" + value
        current = getattr(self, f"{target}_color")
        if not _is_valid_hex(value):
            # Revert entry to current value
            entry.delete(0, "end")
            entry.insert(0, current)
            return
        self._set_color(target, value.upper())

    def _set_color(self, target: str, hex_color: str):
        setattr(self, f"{target}_color", hex_color)
        getattr(self, f"{target}_color_swatch").configure(bg=hex_color)
        entry = getattr(self, f"{target}_color_entry")
        entry.delete(0, "end")
        entry.insert(0, hex_color)
        self._update_preview()

    # ------------------------------------------------------------------
    # Preview rendering
    # ------------------------------------------------------------------
    def _update_preview(self):
        # Update labels
        font_pct = self.font_size_var.get() * 100
        self.font_size_label.configure(text=f"{font_pct:.1f}%")
        self.radius_label.configure(text=f"{int(self.corner_radius_var.get())} px")
        self.position_label.configure(
            text=f"X: {int(self.pos_x_var.get() * 100)}%  Y: {int(self.pos_y_var.get() * 100)}%"
        )

        # Clear previous items
        if hasattr(self, 'text_items_list'):
            for item in self.text_items_list:
                self.canvas.delete(item)
        self.text_items_list = []
        self.main_text_item = None

        scale = self.CANVAS_W / 1080.0
        sample_text = "HOOK PREVIEW"
        video_font_px = int(self.font_size_var.get() * 1080)
        preview_font_px = max(8, int(video_font_px * scale))

        cx = int(self.pos_x_var.get() * self.CANVAS_W)
        cy = int(self.pos_y_var.get() * self.CANVAS_H)

        family = _family_only(self.font_var.get())
        try:
            tk_font = (family, preview_font_px, "bold")
        except Exception:
            tk_font = ("Arial", preview_font_px, "bold")

        # --- Background box (optional) ---
        if self.bg_enabled_var.get():
            text_width = int(0.55 * preview_font_px * len(sample_text))
            text_height = int(preview_font_px * 1.2)
            padding = max(6, int(12 * scale * 4))
            box_w = text_width + padding * 2
            box_h = text_height + padding * 2
            x1, y1 = cx - box_w // 2, cy - box_h // 2
            x2, y2 = x1 + box_w, y1 + box_h

            radius_video = int(self.corner_radius_var.get())
            radius_canvas = max(0, min(int(radius_video * scale), box_w // 2, box_h // 2))
            if radius_canvas <= 0:
                bg_item = self.canvas.create_rectangle(x1, y1, x2, y2, fill=self.bg_color, outline="")
            else:
                bg_item = self._create_rounded_rect(x1, y1, x2, y2, radius_canvas, fill=self.bg_color)
            self.text_items_list.append(bg_item)

        # --- Stroke / outline (optional): 8-direction offset trick for Tk canvas ---
        if self.stroke_enabled_var.get():
            offset = max(1, int(preview_font_px * 0.06))
            offsets = [
                (-offset, -offset), (0, -offset), (offset, -offset),
                (-offset, 0),                     (offset, 0),
                (-offset, offset),  (0, offset),  (offset, offset)
            ]
            for ox, oy in offsets:
                shadow_item = self.canvas.create_text(
                    cx + ox, cy + oy,
                    text=sample_text,
                    fill=self.stroke_color,
                    font=tk_font,
                    anchor="center",
                )
                self.text_items_list.append(shadow_item)

        # Main text on top
        self.main_text_item = self.canvas.create_text(
            cx, cy,
            text=sample_text,
            fill=self.font_color,
            font=tk_font,
            anchor="center",
        )
        self.text_items_list.append(self.main_text_item)

    def _create_rounded_rect(self, x1, y1, x2, y2, r, **kwargs):
        """Create a rounded rectangle on canvas using a smooth polygon."""
        points = [
            x1 + r, y1,
            x2 - r, y1,
            x2, y1,
            x2, y1 + r,
            x2, y2 - r,
            x2, y2,
            x2 - r, y2,
            x1 + r, y2,
            x1, y2,
            x1, y2 - r,
            x1, y1 + r,
            x1, y1,
        ]
        return self.canvas.create_polygon(points, smooth=True, **kwargs)

    # ------------------------------------------------------------------
    # Drag handling
    # ------------------------------------------------------------------
    def _on_canvas_click(self, event):
        # Deteksi klik berdasarkan teks utama, bukan background
        if not hasattr(self, 'main_text_item') or self.main_text_item is None:
            return
        bbox = self.canvas.bbox(self.main_text_item)
        if not bbox:
            return
        
        # Berikan sedikit toleransi padding agar lebih mudah diklik
        pad = 10 
        if (bbox[0] - pad) <= event.x <= (bbox[2] + pad) and (bbox[1] - pad) <= event.y <= (bbox[3] + pad):
            self.dragging = True
            cx = (bbox[0] + bbox[2]) / 2
            cy = (bbox[1] + bbox[3]) / 2
            self.drag_offset_x = event.x - cx
            self.drag_offset_y = event.y - cy

    def _on_canvas_drag(self, event):
        if not self.dragging:
            return
        new_cx = event.x - self.drag_offset_x
        new_cy = event.y - self.drag_offset_y
        # Clamp to canvas bounds
        new_cx = max(0, min(new_cx, self.CANVAS_W))
        new_cy = max(0, min(new_cy, self.CANVAS_H))
        self.pos_x_var.set(new_cx / self.CANVAS_W)
        self.pos_y_var.set(new_cy / self.CANVAS_H)
        self._update_preview()

    def _on_canvas_release(self, _event):
        self.dragging = False

    # ------------------------------------------------------------------
    # Defaults / Load / Save
    # ------------------------------------------------------------------
    def _reset_defaults(self):
        # Pick the system's default font as a sensible starting point
        default = find_default_font()
        if default:
            self.font_var.set(default[0])
        self.font_size_var.set(DEFAULT_FONT_SIZE)
        self._set_color("font", DEFAULT_FONT_COLOR)
        self.bg_enabled_var.set(DEFAULT_BG_ENABLED)
        self._on_color_toggle("bg")
        self._set_color("bg", DEFAULT_BG_COLOR)
        self.corner_radius_var.set(DEFAULT_CORNER_RADIUS)
        self.stroke_enabled_var.set(DEFAULT_STROKE_ENABLED)
        self._on_color_toggle("stroke")
        self._set_color("stroke", DEFAULT_STROKE_COLOR)
        self.pos_x_var.set(DEFAULT_POS_X)
        self.pos_y_var.set(DEFAULT_POS_Y)
        self.animation_var.set(self.animation_values[0])
        self.tts_speed_var.set(DEFAULT_TTS_SPEED)
        self._update_speed_label()
        self.custom_audio_var.set(DEFAULT_CUSTOM_AUDIO_ENABLED)
        self._update_preview()

    def load_config(self):
        if hasattr(self.config, "config"):
            cfg = self.config.config
        else:
            cfg = self.config

        hook = cfg.get("hook_style", {}) or {}

        # Font selection: stored as both name and path; prefer name resolution
        saved_name = hook.get("font_name")
        saved_path = hook.get("font_path")

        names = get_font_names()
        if saved_name and saved_name in names:
            self.font_var.set(saved_name)
        elif saved_path:
            from utils.font_scanner import get_name_for_path
            name = get_name_for_path(saved_path)
            if name:
                self.font_var.set(name)
            else:
                default = find_default_font()
                if default:
                    self.font_var.set(default[0])
        else:
            default = find_default_font()
            if default:
                self.font_var.set(default[0])

        self.font_size_var.set(hook.get("font_size", DEFAULT_FONT_SIZE))
        self._set_color("font", hook.get("font_color", DEFAULT_FONT_COLOR))

        self.bg_enabled_var.set(bool(hook.get("bg_enabled", DEFAULT_BG_ENABLED)))
        self._set_color("bg", hook.get("bg_color", DEFAULT_BG_COLOR))
        self._on_color_toggle("bg")
        self.corner_radius_var.set(int(hook.get("corner_radius", DEFAULT_CORNER_RADIUS)))

        self.stroke_enabled_var.set(bool(hook.get("stroke_enabled", DEFAULT_STROKE_ENABLED)))
        self._set_color("stroke", hook.get("stroke_color", DEFAULT_STROKE_COLOR))
        self._on_color_toggle("stroke")

        self.pos_x_var.set(hook.get("position_x", DEFAULT_POS_X))
        self.pos_y_var.set(hook.get("position_y", DEFAULT_POS_Y))

        # Animation mode
        anim_key = hook.get("animation", "ken_burns+pop")
        if anim_key in self.animation_keys:
            self.animation_var.set(self.animation_values[self.animation_keys.index(anim_key)])
        else:
            self.animation_var.set(self.animation_values[0])

        # Voice speed
        self.tts_speed_var.set(float(hook.get("tts_speed", DEFAULT_TTS_SPEED)))
        self._update_speed_label()

        self.custom_audio_var.set(bool(hook.get("custom_audio_enabled", DEFAULT_CUSTOM_AUDIO_ENABLED)))

        self.after(120, self._update_preview)

    def save_settings(self):
        if hasattr(self.config, "config"):
            cfg = self.config.config
        else:
            cfg = self.config

        font_name = self.font_var.get()
        font_path = get_path_for_name(font_name) or ""

        # Resolve animation dropdown back to its config key
        try:
            anim_idx = self.animation_values.index(self.animation_var.get())
            animation_key = self.animation_keys[anim_idx]
        except ValueError:
            animation_key = "ken_burns+pop"

        cfg["hook_style"] = {
            "font_name": font_name,
            "font_path": font_path,
            "font_size": float(self.font_size_var.get()),
            "font_color": self.font_color,
            "bg_enabled": bool(self.bg_enabled_var.get()),
            "bg_color": self.bg_color,
            "corner_radius": int(self.corner_radius_var.get()),
            "stroke_enabled": bool(self.stroke_enabled_var.get()),
            "stroke_color": self.stroke_color,
            "position_x": float(self.pos_x_var.get()),
            "position_y": float(self.pos_y_var.get()),
            "animation": animation_key,
            "tts_speed": round(float(self.tts_speed_var.get()), 2),
            "custom_audio_enabled": bool(self.custom_audio_var.get()),
        }

        if self.on_save_callback:
            self.on_save_callback(cfg)

        from tkinter import messagebox
        messagebox.showinfo("Success", "Hook style settings saved!")
        self.on_back()


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
def _is_valid_hex(value: str) -> bool:
    if not value.startswith("#"):
        return False
    body = value[1:]
    if len(body) not in (3, 6):
        return False
    try:
        int(body, 16)
        return True
    except ValueError:
        return False


def _family_only(display_name: str) -> str:
    """Strip trailing style words so Tk can match the family name."""
    if not display_name:
        return "Arial"
    suffixes = (" Bold", " Italic", " Regular", " Light", " Medium", " Black",
                " Thin", " Heavy", " Semibold", " ExtraBold", " ExtraLight")
    name = display_name
    changed = True
    while changed:
        changed = False
        for s in suffixes:
            if name.endswith(s):
                name = name[: -len(s)].rstrip()
                changed = True
    return name or display_name
