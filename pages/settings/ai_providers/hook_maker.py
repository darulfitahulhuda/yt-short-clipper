"""
Hook Maker Settings Page
"""

import customtkinter as ctk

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
    # Per-provider model presets
    PROVIDER_MODEL_PRESETS = {
        "groq": ["canopylabs/orpheus-v1-english", "canopylabs/orpheus-arabic-saudi"],
        "openai": ["gpt-4o-mini-tts", "tts-1", "tts-1-hd"],
        "ytclip": ["gpt-4o-mini-tts", "tts-1", "tts-1-hd"],
        "custom": ["gpt-4o-mini-tts", "tts-1", "tts-1-hd", "canopylabs/orpheus-v1-english"],
    }
    # Per-provider voice presets
    PROVIDER_VOICE_PRESETS = {
        "groq": "tara",
        "openai": "nova",
        "ytclip": "nova",
        "custom": "nova",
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
                 "💡 For Indonesian accent: use gpt-4o-mini-tts\n(multilingual). tts-1/tts-1-hd only speak English.", 
            font=ctk.CTkFont(size=10), text_color="gray", justify="left").pack(anchor="w", padx=12, pady=(0, 10))
        
        # Call parent to create standard fields
        super().create_provider_content()
