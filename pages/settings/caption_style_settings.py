"""
Caption Style Settings Sub-Page

Lets the user pick a caption preset (CapCut, MrBeast, Pop Bounce, Neon Glow,
Bouncy Box, Karaoke, Minimalist, News) and tune the word grouping (chunk size).
A live canvas preview shows roughly how the active word is highlighted.

The selection is stored under ``config.advanced_tools.caption_template``
(name + chunk_size) and read back by the core when burning captions.
"""

import customtkinter as ctk

from pages.settings.base_dialog import BaseSettingsSubPage


# Sample phrase used for the on-screen preview.
_SAMPLE_WORDS = ["THIS", "IS", "VIRAL"]


def _parse_ass_color(col: str) -> str:
    """Convert an ASS BGR colour (&HAABBGGRR&) into a Tk '#RRGGBB' hex string."""
    try:
        c = col.replace("&", "").replace("H", "").strip()
        # Alpha is optional; take last 6 hex digits as BBGGRR.
        bgr = c[-6:]
        b, g, r = bgr[0:2], bgr[2:4], bgr[4:6]
        return f"#{r}{g}{b}"
    except Exception:
        return "#FFFFFF"


class CaptionStyleSettingsSubPage(BaseSettingsSubPage):
    """Sub-page for choosing the caption template and chunk size."""

    PREVIEW_W = 300
    PREVIEW_H = 200

    def __init__(self, parent, config, on_save_callback, on_back_callback):
        self.config = config
        self.on_save_callback = on_save_callback
        super().__init__(parent, "Caption Style", on_back_callback)
        self.create_content()
        self.load_config()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def create_content(self):
        ctk.CTkLabel(
            self.content,
            text="Pick a caption preset. The active word is highlighted as each "
                 "word is spoken. 'Pop' presets add a bounce animation.",
            font=ctk.CTkFont(size=11),
            text_color="gray",
            wraplength=600,
            justify="left",
        ).pack(anchor="w", pady=(0, 15))

        # Load template choices up front — the preview drawn below depends on
        # self._choices/self._keys/self.style_var already existing.
        from caption_templates import template_choices
        self._choices = template_choices()
        self._keys = [k for k, _ in self._choices]
        self._display_names = [n for _, n in self._choices]
        self.style_var = ctk.StringVar(value=self._display_names[0])

        body = ctk.CTkFrame(self.content, fg_color="transparent")
        body.pack(fill="both", expand=True)

        # --- Preview column ---
        preview_col = ctk.CTkFrame(body, fg_color="transparent")
        preview_col.pack(side="left", padx=(0, 20), anchor="n")

        ctk.CTkLabel(preview_col, text="Preview",
                     font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", pady=(0, 5))

        import tkinter as tk
        self.preview = tk.Canvas(preview_col, width=self.PREVIEW_W, height=self.PREVIEW_H,
                                 bg="#0a0a0a", highlightthickness=1, highlightbackground="gray")
        self.preview.pack()

        self.active_step = 1  # which sample word is "active"
        self._draw_preview()

        # Animate the active word to show the highlight cycling
        self._anim_job = None
        self._start_preview_animation()

        # --- Controls column ---
        controls = ctk.CTkFrame(body, fg_color="transparent")
        controls.pack(side="left", fill="both", expand=True, anchor="n")

        ctk.CTkLabel(controls, text="Caption Style",
                     font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", pady=(0, 5))

        self.style_menu = ctk.CTkOptionMenu(
            controls, values=self._display_names, variable=self.style_var,
            command=lambda _v: self._on_template_change(),
            height=36,
        )
        self.style_menu.pack(fill="x", pady=(0, 12))

        # Description
        self.desc_label = ctk.CTkLabel(
            controls, text="", font=ctk.CTkFont(size=10),
            text_color="gray", wraplength=320, justify="left", anchor="w",
        )
        self.desc_label.pack(fill="x", pady=(0, 12))

        # Font family override
        ctk.CTkLabel(controls, text="Font",
                     font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", pady=(0, 5))
        ctk.CTkLabel(
            controls,
            text="'Auto (Bold)' picks the template's own font. Anton and\n"
                 "Montserrat Black are bundled with the app and always work.",
            font=ctk.CTkFont(size=10), text_color="gray", justify="left",
        ).pack(anchor="w", pady=(0, 5))
        from caption_templates import BUNDLED_FONTS
        self._font_choices = ["Auto (Bold)"] + list(BUNDLED_FONTS.keys())
        self.font_var = ctk.StringVar(value=self._font_choices[0])
        self.font_menu = ctk.CTkOptionMenu(
            controls, values=self._font_choices, variable=self.font_var,
            command=lambda _v: self._draw_preview(),
            height=36,
        )
        self.font_menu.pack(fill="x", pady=(0, 12))

        # Chunk size slider
        ctk.CTkLabel(controls, text="Words per line (chunk size)",
                     font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", pady=(0, 5))
        chunk_row = ctk.CTkFrame(controls, fg_color="transparent")
        chunk_row.pack(fill="x", pady=(0, 12))
        self.chunk_var = ctk.IntVar(value=3)
        ctk.CTkSlider(chunk_row, from_=1, to=8, variable=self.chunk_var,
                      number_of_steps=7, command=lambda _v: self._update_chunk_label()
                      ).pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.chunk_label = ctk.CTkLabel(chunk_row, text="3", width=30, anchor="e")
        self.chunk_label.pack(side="right")

        ctk.CTkButton(controls, text="Reset to Default (Pop Bounce)", height=32,
                      fg_color=("gray70", "gray30"), hover_color=("gray60", "gray35"),
                      command=self._reset_defaults).pack(fill="x", pady=(5, 0))

        self.create_save_button(self.save_settings)

        # Initial description
        self._on_template_change()

    # ------------------------------------------------------------------
    # Preview rendering
    # ------------------------------------------------------------------
    def _current_template(self):
        from caption_templates import get_template
        idx = self._safe_idx()
        return get_template(self._keys[idx])

    def _safe_idx(self):
        try:
            idx = [n for _, n in self._choices].index(self.style_var.get())
        except ValueError:
            idx = 0
        return idx

    def _on_template_change(self):
        tpl = self._current_template()
        self.desc_label.configure(text=tpl.get("description", ""))
        self._draw_preview()

    def _update_chunk_label(self):
        self.chunk_label.configure(text=str(int(self.chunk_var.get())))

    def _draw_preview(self):
        self.preview.delete("all")
        tpl = self._current_template()

        primary = _parse_ass_color(tpl.get("primary_colour", "&H00FFFFFF&"))
        active = _parse_ass_color(tpl.get("active_colour", "&H00FFFF&"))
        box = tpl.get("active_box_colour")
        box_hex = _parse_ass_color(box) if box else None
        outline_hex = "#000000"

        words = _SAMPLE_WORDS
        font_choice = getattr(self, "font_var", None).get() if hasattr(self, "font_var") else "Auto (Bold)"
        font_family = font_choice if font_choice != "Auto (Bold)" else "Arial"
        font_size = 26 if tpl.get("per_word_event", True) else 22
        weight = "bold" if tpl.get("bold", -1) else "normal"

        # Measure roughly
        spacing = 14
        # Build per-word widths
        widths = []
        for w in words:
            self.preview.create_text(0, 0, text=w, font=(font_family, font_size, weight))
            bbox = self.preview.bbox(self.preview.find_all()[-1]) if self.preview.find_all() else None
        # Simpler: compute center positions manually
        self.preview.delete("all")

        # Compute widths by drawing offscreen-ish then measuring
        measures = []
        for w in words:
            tid = self.preview.create_text(-200, -200, text=w, font=(font_family, font_size, weight))
            b = self.preview.bbox(tid)
            measures.append((b[2] - b[0]) if b else font_size * len(w))
        self.preview.delete("all")

        gap = 18
        total_w = sum(measures) + gap * (len(words) - 1)
        start_x = (self.PREVIEW_W - total_w) // 2
        cy = self.PREVIEW_H // 2

        x = start_x
        for i, w in enumerate(words):
            is_active = (i == self.active_step)
            color = active if is_active else primary

            if is_active and box_hex:
                pad = 6
                self.preview.create_rectangle(
                    x - pad, cy - font_size - pad,
                    x + measures[i] + pad, cy + 8 + pad,
                    fill=box_hex, outline=outline_hex, width=2,
                )

            self.preview.create_text(
                x + measures[i] // 2, cy, text=w,
                fill=color, font=(font_family, font_size, weight),
            )
            # subtle "pop" indicator for animated templates
            if is_active and tpl.get("pop"):
                self.preview.create_text(
                    x + measures[i] // 2, cy - font_size - 14,
                    text="✦ pop", fill="#00FF66", font=("Arial", 9, "bold"),
                )

            x += measures[i] + gap

    def _start_preview_animation(self):
        def tick():
            self.active_step = (self.active_step + 1) % len(_SAMPLE_WORDS)
            try:
                self._draw_preview()
            except Exception:
                pass
            self._anim_job = self.after(650, tick)
        self._anim_job = self.after(650, tick)

    # ------------------------------------------------------------------
    # Defaults / Load / Save
    # ------------------------------------------------------------------
    def _reset_defaults(self):
        # Pop Bounce is index of "pop" key
        if "pop" in self._keys:
            idx = self._keys.index("pop")
            self.style_var.set(self._choices[idx][1])
        self.chunk_var.set(3)
        self.font_var.set(self._font_choices[0])
        self._update_chunk_label()
        self._on_template_change()

    def _cfg(self):
        if hasattr(self.config, "config"):
            return self.config.config
        return self.config

    def load_config(self):
        cfg = self._cfg()
        ct = (cfg.get("advanced_tools", {}) or {}).get("caption_template", {}) or {}
        name = ct.get("name", "capcut")
        if name in self._keys:
            idx = self._keys.index(name)
            self.style_var.set(self._choices[idx][1])
        cs = ct.get("chunk_size")
        if cs:
            self.chunk_var.set(int(cs))
        font_override = ct.get("font_override", "auto")
        if font_override and font_override != "auto" and font_override in self._font_choices:
            self.font_var.set(font_override)
        else:
            self.font_var.set(self._font_choices[0])
        self._update_chunk_label()
        self._on_template_change()

    def save_settings(self):
        cfg = self._cfg()
        cfg.setdefault("advanced_tools", {})
        idx = self._safe_idx()
        font_choice = self.font_var.get()
        font_override = "auto" if font_choice == self._font_choices[0] else font_choice
        cfg["advanced_tools"]["caption_template"] = {
            "name": self._keys[idx],
            "chunk_size": int(self.chunk_var.get()),
            "font_override": font_override,
        }
        if self.on_save_callback:
            self.on_save_callback(cfg)
        from tkinter import messagebox
        messagebox.showinfo("Success", "Caption style saved!")
        self.on_back()
