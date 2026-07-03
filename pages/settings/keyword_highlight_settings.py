"""
Caption Keyword Highlight Settings Sub-Page

Configures automatic bold + colour highlighting of emphasis/curiosity words
inside the burned captions (Opus-Clip-style auto keyword emphasis).
"""

import customtkinter as ctk
from tkinter import messagebox

from pages.settings.base_dialog import BaseSettingsSubPage


# Preset highlight colours (display name -> ASS BGR hex)
EMPH_COLOURS = [
    ("Deep Orange", "&H0000BFFF&"),
    ("Neon Green", "&H0000FF00&"),
    ("Electric Cyan", "&H00FFFF00&"),
    ("Hot Pink", "&H00FF00FF&"),
    ("Bright Yellow", "&H0000FFFF&"),
    ("Red Alert", "&H000000FF&"),
]


class KeywordHighlightSettingsSubPage(BaseSettingsSubPage):
    """Sub-page for configuring caption keyword highlighting."""

    def __init__(self, parent, config, on_save_callback, on_back_callback):
        self.config = config
        self.on_save_callback = on_save_callback

        super().__init__(parent, "Caption Keyword Highlight", on_back_callback)

        self.create_content()
        self.load_config()

    def create_content(self):
        # Explanation card
        info_card = ctk.CTkFrame(self.content, fg_color=("gray90", "gray17"), corner_radius=10)
        info_card.pack(fill="x", pady=(0, 15))

        ctk.CTkLabel(info_card, text="Auto Highlight Keywords in Captions",
            font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=15, pady=(15, 8))

        info = (
            "Kata penekanan / rasa penasaran (mis. \"rahasia\", \"fakta\", "
            "\"ternyata\", angka) otomatis di-bold + diberi warna berbeda di "
            "caption yang dibakar ke video — seperti efek auto keyword Opus Clip.\n\n"
            "Berlaku untuk semua caption template. Nonaktif untuk caption polos."
        )
        ctk.CTkLabel(info_card, text=info, justify="left",
            font=ctk.CTkFont(size=11), text_color="gray", wraplength=600).pack(
            anchor="w", padx=15, pady=(0, 15))

        # Enable toggle
        enable_frame = ctk.CTkFrame(self.content, fg_color=("gray90", "gray17"), corner_radius=10)
        enable_frame.pack(fill="x", pady=(0, 15))

        self.enabled_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(enable_frame, text="Enable keyword highlight in captions",
            variable=self.enabled_var, font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_toggle).pack(anchor="w", padx=15, pady=15)

        # Settings section
        self.settings_section = ctk.CTkFrame(self.content, fg_color=("gray90", "gray17"), corner_radius=10)
        self.settings_section.pack(fill="x", pady=(0, 15))

        # Bold toggle
        bold_frame = ctk.CTkFrame(self.settings_section, fg_color="transparent")
        bold_frame.pack(fill="x", padx=15, pady=(15, 10))
        self.bold_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(bold_frame, text="Bold emphasized words",
            variable=self.bold_var).pack(anchor="w")

        # Colour picker
        colour_frame = ctk.CTkFrame(self.settings_section, fg_color="transparent")
        colour_frame.pack(fill="x", padx=15, pady=(0, 15))

        ctk.CTkLabel(colour_frame, text="Emphasis colour",
            font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(colour_frame,
            text="Warna kata yang di-highlight (selain kata yang sedang aktif).",
            font=ctk.CTkFont(size=10), text_color="gray").pack(anchor="w", pady=(2, 5))

        self.colour_var = ctk.StringVar(value=EMPH_COLOURS[0][1])
        self.colour_menu = ctk.CTkOptionMenu(colour_frame,
            values=[name for name, _ in EMPH_COLOURS],
            command=self._on_colour_change, height=34)
        self.colour_menu.pack(fill="x")

        # Preview swatch
        self.swatch = ctk.CTkLabel(colour_frame, text="Aa", width=60, height=40,
            font=ctk.CTkFont(size=20, weight="bold"), text_color="#FF8C00",
            fg_color=("gray80", "gray25"), corner_radius=8)
        self.swatch.pack(pady=(8, 0))

        # Custom keywords
        kw_frame = ctk.CTkFrame(self.settings_section, fg_color="transparent")
        kw_frame.pack(fill="x", padx=15, pady=(5, 15))

        ctk.CTkLabel(kw_frame, text="Custom keywords (comma-separated)",
            font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(kw_frame,
            text="Kosongkan untuk pakai daftar default penekasan Bahasa Indonesia "
                 "(dipakai bersama auto-zoom).",
            font=ctk.CTkFont(size=10), text_color="gray").pack(anchor="w", pady=(2, 5))

        self.keywords_text = ctk.CTkTextbox(kw_frame, height=70)
        self.keywords_text.pack(fill="x")

        self.create_save_button(self.save_settings)

    def _ass_to_tk(self, ass_hex: str) -> str:
        """Convert ASS BGR &H00BBGGRR& to Tk RGB #RRGGBB."""
        try:
            h = ass_hex.replace("&H", "").replace("&", "")
            b, g, r = int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16)
            return f"#{r:02X}{g:02X}{b:02X}"
        except Exception:
            return "#FF8C00"

    def _on_colour_change(self, name: str):
        hex_val = next((h for n, h in EMPH_COLOURS if n == name), EMPH_COLOURS[0][1])
        self.colour_var.set(hex_val)
        self.swatch.configure(text_color=self._ass_to_tk(hex_val))

    def _on_toggle(self):
        if self.enabled_var.get():
            self.settings_section.pack(fill="x", pady=(0, 15))
        else:
            self.settings_section.pack_forget()

    def load_config(self):
        cfg = self.config.config if hasattr(self.config, 'config') else self.config
        k = cfg.get("keyword_highlight", {}) or {}

        self.enabled_var.set(bool(k.get("enabled", True)))
        self.bold_var.set(bool(k.get("bold", True)))

        colour = k.get("colour", "&H0000BFFF&")
        self.colour_var.set(colour)
        # Find matching display name
        for name, h in EMPH_COLOURS:
            if h == colour:
                self.colour_menu.set(name)
                break
        self.swatch.configure(text_color=self._ass_to_tk(colour))

        custom_kw = k.get("keywords") or []
        if custom_kw:
            self.keywords_text.delete("1.0", "end")
            self.keywords_text.insert("1.0", ", ".join(custom_kw))

        self._on_toggle()

    def save_settings(self):
        cfg = self.config.config if hasattr(self.config, 'config') else self.config

        raw_kw = self.keywords_text.get("1.0", "end-1c").strip()
        keywords = [w.strip() for w in raw_kw.split(",") if w.strip()] if raw_kw else []

        cfg["keyword_highlight"] = {
            "enabled": bool(self.enabled_var.get()),
            "bold": bool(self.bold_var.get()),
            "colour": self.colour_var.get(),
            "keywords": keywords,
        }

        if self.on_save_callback:
            self.on_save_callback(cfg)

        messagebox.showinfo("Saved", "Caption keyword highlight settings saved.")
        self.on_back()
