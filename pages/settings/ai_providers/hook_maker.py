"""
Hook Maker Settings Page
"""

import threading
import customtkinter as ctk
from tkinter import messagebox

from pages.settings.ai_providers.base_provider import BaseProviderSettingsPage


class HookMakerSettingsPage(BaseProviderSettingsPage):
    """Settings page for Hook Maker AI provider"""
    
    # Use dynamic dropdown with Load button (like Highlight Finder),
    # pre-seeded with common TTS models so custom API providers are supported.
    FIXED_MODELS = None
    USE_MANUAL_INPUT = False
    DEFAULT_MODEL = "gpt-4o-mini-tts"
    SUGGESTED_MODELS = ["gpt-4o-mini-tts", "tts-1", "tts-1-hd", "canopylabs/orpheus-v1-english"]
    # Hook Maker supports a configurable Voice
    SHOW_VOICE_FIELD = True
    DEFAULT_VOICE = "nova"
    # Hook Maker also supports ElevenLabs (not OpenAI-compatible)
    PROVIDER_TYPE_OPTIONS = ["🎬 YT CLIP AI", "🤖 OPEN AI", "⚡ GROQ", "🎙️ ELEVENLABS", "⚙️ CUSTOM"]
    # Per-provider model presets
    PROVIDER_MODEL_PRESETS = {
        "groq": ["canopylabs/orpheus-v1-english", "canopylabs/orpheus-arabic-saudi"],
        "openai": ["gpt-4o-mini-tts", "tts-1", "tts-1-hd"],
        "ytclip": ["gpt-4o-mini-tts", "tts-1", "tts-1-hd"],
        "custom": ["gpt-4o-mini-tts", "tts-1", "tts-1-hd", "canopylabs/orpheus-v1-english"],
        "elevenlabs": ["eleven_multilingual_v2", "eleven_turbo_v2_5", "eleven_flash_v2_5"],
    }
    # Per-provider voice presets
    PROVIDER_VOICE_PRESETS = {
        "groq": "tara",
        "openai": "nova",
        "ytclip": "nova",
        "custom": "nova",
        "elevenlabs": "21m00Tcm4TlvDq8ikWAM",  # "Rachel" default voice
    }
    
    def __init__(self, parent, config, on_save_callback, on_back_callback):
        super().__init__(
            parent=parent,
            title="Hook Maker",
            provider_key="hook_maker",
            config=config,
            on_save_callback=on_save_callback,
            on_back_callback=on_back_callback
        )
    
    def create_provider_content(self):
        """Create provider settings content with additional info"""
        # Info box
        info_frame = ctk.CTkFrame(self.content, fg_color=("gray85", "gray20"), corner_radius=8)
        info_frame.pack(fill="x", pady=(0, 10))
        
        ctk.CTkLabel(info_frame, text="🎤 About Hook Maker", 
            font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", padx=12, pady=(10, 5))
        ctk.CTkLabel(info_frame, 
            text="Uses TTS (Text-to-Speech) API to generate engaging\nhook audio for the beginning of your clips.\n\n"
                 "💡 For Indonesian accent: use gpt-4o-mini-tts\n(multilingual). tts-1/tts-1-hd only speak English.\n"
                 "💡 ElevenLabs: paste a voice_id into the Voice field\n(use 🔄 Load to fetch your available voices).", 
            font=ctk.CTkFont(size=10), text_color="gray", justify="left").pack(anchor="w", padx=12, pady=(0, 10))
        
        # Call parent to create standard fields
        super().create_provider_content()

    def _get_provider_type_key(self):
        """Get provider type key from dropdown value, including ElevenLabs"""
        if "ELEVENLABS" in self.provider_type_var.get():
            return "elevenlabs"
        return super()._get_provider_type_key()

    def get_base_url(self):
        """ElevenLabs uses a fixed, non-OpenAI-compatible base URL"""
        if self._get_provider_type_key() == "elevenlabs":
            return "https://api.elevenlabs.io/v1"
        return super().get_base_url()

    def load_config(self):
        """Load config into UI, including ElevenLabs provider detection"""
        super().load_config()

        config_dict = self.config.config if hasattr(self.config, 'config') else self.config
        provider = config_dict.get("ai_providers", {}).get(self.provider_key, {})
        base_url = provider.get("base_url", "")

        if "elevenlabs.io" in base_url:
            self.provider_type_var.set("🎙️ ELEVENLABS")
            self.url_section.pack_forget()
            self._apply_provider_presets("elevenlabs")

            saved_model = provider.get("model", "")
            if saved_model and self.model_var is not None:
                current_values = [v for v in self.model_dropdown.cget("values") if not v.startswith("--")]
                if saved_model not in current_values:
                    current_values = [saved_model] + current_values
                    self.model_dropdown.configure(values=current_values)
                self.model_var.set(saved_model)

            saved_voice = provider.get("voice", "")
            if saved_voice and self.voice_entry is not None:
                self.voice_entry.delete(0, "end")
                self.voice_entry.insert(0, saved_voice)

    def validate_config(self):
        """Validate configuration; ElevenLabs uses a dedicated REST check"""
        if self._get_provider_type_key() != "elevenlabs":
            super().validate_config()
            return

        api_key = self.key_entry.get().strip()
        if not api_key:
            messagebox.showerror("Error", "API Key is required")
            return

        try:
            import requests
            resp = requests.get(
                "https://api.elevenlabs.io/v1/user",
                headers={"xi-api-key": api_key}, timeout=15
            )
            if resp.status_code == 200:
                sub = resp.json().get("subscription", {})
                remaining = sub.get("character_limit", 0) - sub.get("character_count", 0)
                messagebox.showinfo("Success", f"✓ ElevenLabs API key valid!\n\nCharacters remaining: {remaining}")
            else:
                messagebox.showerror("Error", f"Validation failed:\nHTTP {resp.status_code}: {resp.text[:200]}")
        except Exception as e:
            messagebox.showerror("Error", f"Validation failed:\n{str(e)}")

    def load_models(self):
        """For ElevenLabs, fetch the account's available voices instead of models"""
        if self._get_provider_type_key() != "elevenlabs":
            super().load_models()
            return

        api_key = self.key_entry.get().strip()
        if not api_key:
            messagebox.showerror("Error", "Please enter API Key first")
            return

        self.load_btn.configure(state="disabled", text="Loading...")

        def do_load():
            try:
                import requests
                resp = requests.get(
                    "https://api.elevenlabs.io/v1/voices",
                    headers={"xi-api-key": api_key}, timeout=15
                )
                resp.raise_for_status()
                voices = resp.json().get("voices", [])
                lines = [f"{v.get('name')}: {v.get('voice_id')}" for v in voices]
                self.after(0, lambda: self._on_voices_loaded(lines))
            except Exception as e:
                err_msg = str(e)
                self.after(0, lambda msg=err_msg: self._on_models_error(msg))

        threading.Thread(target=do_load, daemon=True).start()

    def _on_voices_loaded(self, lines):
        self.load_btn.configure(state="normal", text="🔄 Load")
        if lines:
            messagebox.showinfo(
                "Available ElevenLabs Voices",
                "Copy a voice_id into the Voice field:\n\n" + "\n".join(lines[:30])
            )
        else:
            messagebox.showwarning("Warning", "No voices found")

