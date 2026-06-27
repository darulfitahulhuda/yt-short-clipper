"""
Auto SEO Settings Sub-Page
Automatic SEO metadata (title, description, trending tags) generation
"""

import customtkinter as ctk
from tkinter import messagebox

from pages.settings.base_dialog import BaseSettingsSubPage


class AutoSEOSettingsSubPage(BaseSettingsSubPage):
    """Sub-page for configuring automatic SEO generation"""

    def __init__(self, parent, config, on_save_callback, on_back_callback):
        self.config = config
        self.on_save_callback = on_save_callback
        super().__init__(parent, "Auto SEO", on_back_callback)
        self.create_content()
        self.load_config()

    def create_content(self):
        # Enable toggle
        enable_frame = ctk.CTkFrame(self.content, fg_color="transparent")
        enable_frame.pack(fill="x", pady=(0, 15))

        self.seo_enabled = ctk.BooleanVar(value=True)
        ctk.CTkSwitch(enable_frame, text="Enable Auto SEO",
            variable=self.seo_enabled,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self.toggle_seo).pack(side="left")

        # Settings container
        self.seo_settings_frame = ctk.CTkFrame(self.content, fg_color="transparent")
        self.seo_settings_frame.pack(fill="both", expand=True)

        ctk.CTkLabel(self.seo_settings_frame,
            text="Automatically generates SEO-optimized title, description and trending tags for each clip after processing.",
            font=ctk.CTkFont(size=11), text_color="gray").pack(anchor="w", pady=(0, 15))

        # Trending tags toggle
        trending_frame = ctk.CTkFrame(self.seo_settings_frame, fg_color="transparent")
        trending_frame.pack(fill="x", pady=(0, 15))

        self.research_tags = ctk.BooleanVar(value=True)
        ctk.CTkSwitch(trending_frame, text="Research Trending Tags",
            variable=self.research_tags,
            font=ctk.CTkFont(size=13, weight="bold")).pack(side="left")
        ctk.CTkLabel(trending_frame,
            text="(blends platform base + niche + AI suggestions)",
            font=ctk.CTkFont(size=10), text_color="gray").pack(side="left", padx=(10, 0))

        # Platform dropdown
        ctk.CTkLabel(self.seo_settings_frame, text="Platform",
            font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", pady=(10, 5))

        self.platform_var = ctk.StringVar(value="youtube")
        self.platform_menu = self.create_dropdown_row(
            self.seo_settings_frame, "Target platform for trending tags",
            ["youtube", "tiktok", "instagram"], variable=self.platform_var)

        # Max tags slider
        ctk.CTkLabel(self.seo_settings_frame, text="Max Tags",
            font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", pady=(10, 5))

        tags_frame = ctk.CTkFrame(self.seo_settings_frame, fg_color="transparent")
        tags_frame.pack(fill="x", pady=(5, 15))

        self.max_tags = ctk.IntVar(value=12)
        tags_slider = ctk.CTkSlider(tags_frame, from_=5, to=20,
            variable=self.max_tags,
            command=self._update_tags_label, number_of_steps=15)
        tags_slider.pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.tags_label = ctk.CTkLabel(tags_frame, text="12", width=50, anchor="e")
        self.tags_label.pack(side="right")

        # Save button
        self.create_save_button(self.save_settings)

        self.toggle_seo()

    def _update_tags_label(self, *args):
        self.tags_label.configure(text=f"{int(self.max_tags.get())}")

    def toggle_seo(self):
        if self.seo_enabled.get():
            self._set_children_state(self.seo_settings_frame, "normal")
        else:
            self._set_children_state(self.seo_settings_frame, "disabled")

    def _set_children_state(self, widget, state):
        for child in widget.winfo_children():
            widget_type = child.winfo_class()
            if widget_type in ('Frame', 'Label', 'Canvas'):
                if widget_type == 'Frame':
                    self._set_children_state(child, state)
                continue
            try:
                if hasattr(child, 'configure'):
                    child.configure(state=state)
            except Exception:
                try:
                    self._set_children_state(child, state)
                except:
                    pass

    def load_config(self):
        if hasattr(self.config, 'config'):
            config_dict = self.config.config
        else:
            config_dict = self.config

        seo = config_dict.get("auto_seo", {})
        self.seo_enabled.set(seo.get("enabled", True))
        self.research_tags.set(seo.get("research_trending_tags", True))
        self.platform_var.set(seo.get("platform", "youtube"))
        self.max_tags.set(seo.get("max_tags", 12))
        self._update_tags_label()
        self.toggle_seo()

    def save_settings(self):
        if hasattr(self.config, 'config'):
            config_dict = self.config.config
        else:
            config_dict = self.config

        config_dict["auto_seo"] = {
            "enabled": self.seo_enabled.get(),
            "research_trending_tags": self.research_tags.get(),
            "platform": self.platform_var.get(),
            "max_tags": int(self.max_tags.get()),
        }

        if self.on_save_callback:
            self.on_save_callback(config_dict)

        messagebox.showinfo("Success", "Auto SEO settings saved!")
        self.on_back()
