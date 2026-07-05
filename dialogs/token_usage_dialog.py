"""
Token / usage summary dialog.

Shows a per-model breakdown of AI usage accumulated during the current
session: GPT tokens (Highlight Finder), audio duration processed
(Caption Maker / Whisper), and characters synthesized (Hook Voice / TTS).
"""

import sys
import customtkinter as ctk
from PIL import Image


class TokenUsageDialog(ctk.CTkToplevel):
    """Dialog showing per-model token/usage breakdown for the current session."""

    def __init__(self, parent, usage_by_model: dict):
        super().__init__(parent)
        self.usage_by_model = usage_by_model or {}

        self.title("Token Usage")
        self.geometry("440x460")
        self.transient(parent)
        self.grab_set()

        self.set_dialog_icon()

        ctk.CTkLabel(
            self, text="🔢 Token / Usage Summary",
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(anchor="w", padx=16, pady=(16, 4))

        ctk.CTkLabel(
            self, text="Usage accumulated this session, broken down by model.",
            font=ctk.CTkFont(size=11), text_color="gray60"
        ).pack(anchor="w", padx=16, pady=(0, 10))

        scroll = ctk.CTkScrollableFrame(self)
        scroll.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        if not self.usage_by_model:
            ctk.CTkLabel(
                scroll,
                text="No usage recorded yet.\nProcess a video to see token usage here.",
                text_color="gray60", justify="left"
            ).pack(anchor="w", padx=8, pady=20)
        else:
            for model_name, usage in self.usage_by_model.items():
                self._build_model_card(scroll, model_name, usage)

        ctk.CTkButton(self, text="Close", width=100, command=self.destroy).pack(pady=(0, 14))

    def _build_model_card(self, parent, model_name: str, usage: dict):
        card = ctk.CTkFrame(parent, fg_color=("gray85", "gray20"), corner_radius=8)
        card.pack(fill="x", pady=6, padx=2)

        role = usage.get("role") or model_name
        ctk.CTkLabel(
            card, text=role, font=ctk.CTkFont(size=13, weight="bold"), anchor="w"
        ).pack(anchor="w", padx=12, pady=(10, 0))

        ctk.CTkLabel(
            card, text=f"Model: {model_name}", font=ctk.CTkFont(size=11),
            text_color="gray60", anchor="w"
        ).pack(anchor="w", padx=12, pady=(0, 6))

        prompt_tokens = usage.get("prompt_tokens", 0)
        completion_tokens = usage.get("completion_tokens", 0)
        audio_seconds = usage.get("audio_seconds", 0.0)
        tts_chars = usage.get("tts_chars", 0)

        lines = []
        if prompt_tokens or completion_tokens:
            lines.append(f"Input tokens: {prompt_tokens:,}")
            lines.append(f"Output tokens: {completion_tokens:,}")
            lines.append(f"Total tokens: {prompt_tokens + completion_tokens:,}")
        if audio_seconds:
            lines.append(f"Audio processed: {audio_seconds / 60:.1f} min ({audio_seconds:.0f}s)")
        if tts_chars:
            lines.append(f"Characters synthesized: {tts_chars:,}")
        if not lines:
            lines.append("No usage recorded.")

        for line in lines:
            ctk.CTkLabel(
                card, text=line, font=ctk.CTkFont(size=12), anchor="w"
            ).pack(anchor="w", padx=12, pady=1)

        ctk.CTkLabel(card, text="", height=4).pack()

    def set_dialog_icon(self):
        """Set dialog icon to match main window"""
        try:
            from utils.helpers import get_bundle_dir
            BUNDLE_DIR = get_bundle_dir()
            ASSETS_DIR = BUNDLE_DIR / "assets"
            ICON_PATH = ASSETS_DIR / "icon.png"
            ICON_ICO_PATH = ASSETS_DIR / "icon.ico"

            if sys.platform == "win32":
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
