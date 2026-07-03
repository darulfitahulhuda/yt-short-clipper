"""
Keyword Auto-Zoom Settings Sub-Page

Configures the "punch-in on emphasis" behaviour: the portrait crop zooms in
when emphasis / curiosity keywords are spoken in the source transcript.
"""

import customtkinter as ctk
from tkinter import messagebox

from pages.settings.base_dialog import BaseSettingsSubPage

# Default keyword list shown in the textarea (mirrors the engine defaults).
DEFAULT_KEYWORDS = (
    "rahasia, fakta, penting, bahaya, ternyata, nyatanya, gila, wow, aneh, "
    "misteri, mengerikan, mencekam, seram, terbesar, termahal, termurah, "
    "tercepat, terbaik, terburuk, tertinggi, mustahil, ajaib, mengejutkan, "
    "kaget, terkejut, jangan, waspada, perhatian, ingat, buktinya, aslinya, "
    "sebenarnya, kenyataannya, dilarang, terlarang, kenapa, mengapa, "
    "bagaimana, siapa, kapan"
)


class KeywordZoomSettingsSubPage(BaseSettingsSubPage):
    """Sub-page for configuring keyword auto-zoom."""

    def __init__(self, parent, config, on_save_callback, on_back_callback):
        self.config = config
        self.on_save_callback = on_save_callback

        super().__init__(parent, "Keyword Auto-Zoom", on_back_callback)

        self.create_content()
        self.load_config()

    def create_content(self):
        # Explanation card
        info_card = ctk.CTkFrame(self.content, fg_color=("gray90", "gray17"), corner_radius=10)
        info_card.pack(fill="x", pady=(0, 15))

        ctk.CTkLabel(info_card, text="Auto-Zoom on Keyword",
            font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=15, pady=(15, 8))

        info = (
            "Saat kata penekanan / rasa penasaran diucapkan (mis. "
            "\"rahasia\", \"fakta\", \"ternyata\", angka), kamera otomatis "
            "zoom-in ke wajah, lalu zoom-out kembali — seperti edit Opus Clip.\n\n"
            "Dideteksi dari transcript (SRT) yang tersedia saat proses portrait. "
            "Matikan jika tidak ingin efek zoom."
        )
        ctk.CTkLabel(info_card, text=info, justify="left",
            font=ctk.CTkFont(size=11), text_color="gray", wraplength=600).pack(
            anchor="w", padx=15, pady=(0, 15))

        # Enable toggle
        enable_frame = ctk.CTkFrame(self.content, fg_color=("gray90", "gray17"), corner_radius=10)
        enable_frame.pack(fill="x", pady=(0, 15))

        self.enabled_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(enable_frame, text="Enable auto-zoom on keyword",
            variable=self.enabled_var, font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_enable_toggle).pack(anchor="w", padx=15, pady=15)

        # Settings section (toggled by the checkbox)
        self.settings_section = ctk.CTkFrame(self.content, fg_color=("gray90", "gray17"), corner_radius=10)

        # Zoom strength
        self.zoom_factor_var = ctk.DoubleVar(value=1.3)
        self._make_slider_row(self.settings_section,
            "Zoom strength", "zoom_factor", self.zoom_factor_var,
            1.1, 2.0, 0.05, "{:.2f}x")

        # Zoom-in duration
        self.zoom_in_var = ctk.DoubleVar(value=0.4)
        self._make_slider_row(self.settings_section,
            "Zoom-in duration (s)", "zoom_in", self.zoom_in_var,
            0.1, 1.5, 0.1, "{:.1f}s")

        # Zoom-out duration
        self.zoom_out_var = ctk.DoubleVar(value=0.5)
        self._make_slider_row(self.settings_section,
            "Zoom-out duration (s)", "zoom_out", self.zoom_out_var,
            0.1, 2.0, 0.1, "{:.1f}s")

        # Min gap between events
        self.min_gap_var = ctk.DoubleVar(value=2.5)
        self._make_slider_row(self.settings_section,
            "Min gap between zooms (s)", "min_gap", self.min_gap_var,
            1.0, 8.0, 0.5, "{:.1f}s")

        # Max inserts per clip
        self.max_inserts_var = ctk.IntVar(value=8)
        self._make_slider_row(self.settings_section,
            "Max zoom moments per clip", "max_inserts", self.max_inserts_var,
            1, 20, 1, "{}")

        # Vertical anchor (fallback when face Y unknown)
        self.anchor_y_var = ctk.DoubleVar(value=0.40)
        self._make_slider_row(self.settings_section,
            "Vertical focus point (face fallback)", "anchor_y", self.anchor_y_var,
            0.2, 0.6, 0.05, "{:.2f}")

        # Custom keywords
        kw_frame = ctk.CTkFrame(self.settings_section, fg_color="transparent")
        kw_frame.pack(fill="x", padx=15, pady=(5, 15))

        ctk.CTkLabel(kw_frame, text="Custom keywords (comma-separated)",
            font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(kw_frame,
            text="Kosongkan untuk pakai daftar default (penekasan Bahasa Indonesia).",
            font=ctk.CTkFont(size=10), text_color="gray").pack(anchor="w", pady=(2, 5))

        self.keywords_text = ctk.CTkTextbox(kw_frame, height=70)
        self.keywords_text.pack(fill="x")
        self.keywords_text.insert("1.0", DEFAULT_KEYWORDS)

        self.create_save_button(self.save_settings)

    def _make_slider_row(self, parent, label, key, var, mn, mx, step, fmt):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=15, pady=(10, 0))

        top = ctk.CTkFrame(row, fg_color="transparent")
        top.pack(fill="x")
        ctk.CTkLabel(top, text=label, font=ctk.CTkFont(size=12)).pack(side="left")
        val_label = ctk.CTkLabel(top, text=fmt.format(var.get()),
            font=ctk.CTkFont(size=11), text_color="gray", width=50)
        val_label.pack(side="right")

        def on_change(_=None):
            val_label.configure(text=fmt.format(var.get()))

        slider = ctk.CTkSlider(row, from_=mn, to=mx, number_of_steps=int((mx - mn) / step),
            variable=var, command=on_change)
        slider.pack(fill="x", pady=(5, 0))
        return slider

    def _on_enable_toggle(self):
        if self.enabled_var.get():
            self.settings_section.pack(fill="x", pady=(0, 15))
            # Repack save button below settings
            self.create_save_button(self.save_settings)
        else:
            self.settings_section.pack_forget()

    def load_config(self):
        if hasattr(self.config, 'config'):
            cfg = self.config.config
        else:
            cfg = self.config
        k = cfg.get("keyword_zoom", {}) or {}

        self.enabled_var.set(bool(k.get("enabled", False)))
        self.zoom_factor_var.set(float(k.get("zoom_factor", 1.3)))
        self.zoom_in_var.set(float(k.get("zoom_in", 0.4)))
        self.zoom_out_var.set(float(k.get("zoom_out", 0.5)))
        self.min_gap_var.set(float(k.get("min_gap", 2.5)))
        self.max_inserts_var.set(int(k.get("max_inserts", 8)))
        self.anchor_y_var.set(float(k.get("anchor_y", 0.40)))

        custom_kw = k.get("keywords") or []
        if custom_kw:
            self.keywords_text.delete("1.0", "end")
            self.keywords_text.insert("1.0", ", ".join(custom_kw))

        self._on_enable_toggle()

    def save_settings(self):
        if hasattr(self.config, 'config'):
            cfg = self.config.config
        else:
            cfg = self.config

        raw_kw = self.keywords_text.get("1.0", "end-1c").strip()
        keywords = [w.strip() for w in raw_kw.split(",") if w.strip()] if raw_kw else []

        cfg["keyword_zoom"] = {
            "enabled": bool(self.enabled_var.get()),
            "zoom_factor": round(float(self.zoom_factor_var.get()), 2),
            "zoom_in": round(float(self.zoom_in_var.get()), 2),
            "zoom_out": round(float(self.zoom_out_var.get()), 2),
            "min_gap": round(float(self.min_gap_var.get()), 2),
            "max_inserts": int(self.max_inserts_var.get()),
            "anchor_y": round(float(self.anchor_y_var.get()), 2),
            "keywords": keywords,
        }

        if self.on_save_callback:
            self.on_save_callback(cfg)

        messagebox.showinfo("Saved", "Keyword auto-zoom settings saved.")
        self.on_back()
