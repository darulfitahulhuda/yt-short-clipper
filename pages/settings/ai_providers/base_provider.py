"""
Base class for AI Provider settings pages
"""

import threading
import customtkinter as ctk
from tkinter import messagebox

from pages.settings.base_dialog import BaseSettingsSubPage


class BaseProviderSettingsPage(BaseSettingsSubPage):
    """Base class for AI provider settings pages"""
    
    # Override in child class for fixed model list (None = load from API)
    FIXED_MODELS = None
    # Override in child class to use manual input instead of dropdown
    USE_MANUAL_INPUT = False
    # Default model value when using manual input
    DEFAULT_MODEL = ""
    # Suggested models to pre-populate the dynamic dropdown (Load mode).
    # Lets providers like TTS/Whisper show sensible defaults while still
    # allowing the user to fetch more models from a custom API via Load.
    SUGGESTED_MODELS = []
    # Show a Voice field (e.g. for TTS / Hook Maker providers)
    SHOW_VOICE_FIELD = False
    DEFAULT_VOICE = "nova"
    # Per-provider model presets, applied when the provider dropdown changes.
    # Keys are provider type keys: ytclip / openai / groq / custom.
    PROVIDER_MODEL_PRESETS = {}
    # Per-provider voice presets (only used when SHOW_VOICE_FIELD is True).
    PROVIDER_VOICE_PRESETS = {}
    # Provider type dropdown options. Override in a subclass to add
    # provider-specific entries (e.g. ElevenLabs for Hook Maker).
    PROVIDER_TYPE_OPTIONS = ["🎬 YT CLIP AI", "🤖 OPEN AI", "⚡ GROQ", "⚙️ CUSTOM"]
    
    def __init__(self, parent, title, provider_key, config, on_save_callback, on_back_callback):
        self.config = config
        self.provider_key = provider_key
        self.on_save_callback = on_save_callback
        self.models_list = []
        
        super().__init__(parent, title, on_back_callback)
        
        self.create_provider_content()
        self.load_config()
    
    def create_provider_content(self):
        """Create provider settings content"""
        # Provider Type Section
        type_section = self.create_section("Provider Type")
        
        type_frame = ctk.CTkFrame(type_section, fg_color="transparent")
        type_frame.pack(fill="x", padx=15, pady=(0, 12))
        
        ctk.CTkLabel(type_frame, text="Select API Provider", font=ctk.CTkFont(size=11)).pack(anchor="w")
        
        self.provider_type_var = ctk.StringVar(value="ytclip")
        self.provider_dropdown = ctk.CTkOptionMenu(type_frame, 
            values=self.PROVIDER_TYPE_OPTIONS,
            variable=self.provider_type_var, height=36,
            command=self._on_provider_type_changed)
        self.provider_dropdown.pack(fill="x", pady=(5, 0))
        
        # System Message Section (optional, can be overridden by child)
        self.system_message_textbox = None
        
        # URL Section (only visible for custom)
        self.url_section = self.create_section("Base URL")
        self.url_section.pack_forget()  # Hidden by default
        
        url_frame = ctk.CTkFrame(self.url_section, fg_color="transparent")
        url_frame.pack(fill="x", padx=15, pady=(0, 12))
        
        ctk.CTkLabel(url_frame, text="API Base URL", font=ctk.CTkFont(size=11)).pack(anchor="w")
        self.url_entry = ctk.CTkEntry(url_frame, placeholder_text="https://api.openai.com/v1", height=36)
        self.url_entry.pack(fill="x", pady=(5, 0))
        
        # API Key Section
        key_section = self.create_section("API Key")
        
        key_frame = ctk.CTkFrame(key_section, fg_color="transparent")
        key_frame.pack(fill="x", padx=15, pady=(0, 12))
        
        ctk.CTkLabel(key_frame, text="API Key", font=ctk.CTkFont(size=11)).pack(anchor="w")
        self.key_entry = ctk.CTkEntry(key_frame, placeholder_text="sk-...", show="•", height=36)
        self.key_entry.pack(fill="x", pady=(5, 0))
        
        # Model Section
        self.model_section = self.create_section("Model")
        
        model_frame = ctk.CTkFrame(self.model_section, fg_color="transparent")
        model_frame.pack(fill="x", padx=15, pady=(0, 12))
        
        ctk.CTkLabel(model_frame, text="Model Name", font=ctk.CTkFont(size=11)).pack(anchor="w")
        
        model_row = ctk.CTkFrame(model_frame, fg_color="transparent")
        model_row.pack(fill="x", pady=(5, 0))
        
        # Check if using manual input mode
        if self.USE_MANUAL_INPUT:
            # Manual input mode - use CTkEntry
            self.model_entry = ctk.CTkEntry(model_row, 
                placeholder_text=f"e.g., {self.DEFAULT_MODEL}", height=36)
            self.model_entry.pack(fill="x")
            self.model_dropdown = None
            self.model_var = None
            self.load_btn = None
        else:
            # Dropdown mode
            self.model_var = ctk.StringVar(value="")
            self.model_entry = None
            
            # Check if using fixed models or load from API
            if self.FIXED_MODELS:
                # Fixed dropdown - no load button needed
                self.model_dropdown = ctk.CTkOptionMenu(model_row, 
                    values=self.FIXED_MODELS,
                    variable=self.model_var, height=36)
                self.model_dropdown.pack(fill="x")
                self.load_btn = None
            else:
                # Dynamic dropdown with load button
                initial_values = list(self.SUGGESTED_MODELS) if self.SUGGESTED_MODELS else ["-- Click Load to fetch models --"]
                self.model_dropdown = ctk.CTkOptionMenu(model_row, 
                    values=initial_values,
                    variable=self.model_var, height=36, width=200)
                self.model_dropdown.pack(side="left", fill="x", expand=True, padx=(0, 5))
                
                self.load_btn = ctk.CTkButton(model_row, text="🔄 Load", width=80, height=36,
                    command=self.load_models)
                self.load_btn.pack(side="right")
        
        # Voice section (optional, e.g. for TTS / Hook Maker)
        self.voice_entry = None
        if self.SHOW_VOICE_FIELD:
            voice_section = self.create_section("Voice")
            voice_frame = ctk.CTkFrame(voice_section, fg_color="transparent")
            voice_frame.pack(fill="x", padx=15, pady=(0, 12))
            ctk.CTkLabel(voice_frame, text="Voice name", font=ctk.CTkFont(size=11)).pack(anchor="w")
            self.voice_entry = ctk.CTkEntry(voice_frame, placeholder_text=self.DEFAULT_VOICE, height=36)
            self.voice_entry.pack(fill="x", pady=(5, 0))
            ctk.CTkLabel(voice_frame,
                text="OpenAI: nova, alloy, echo, onyx, shimmer...\nGroq: tara, leah, josh, hannah, dan...",
                font=ctk.CTkFont(size=9), text_color="gray", justify="left").pack(anchor="w", pady=(4, 0))
        
        # Actions
        actions_frame = ctk.CTkFrame(self.content, fg_color="transparent")
        actions_frame.pack(fill="x", pady=(10, 0))
        
        ctk.CTkButton(actions_frame, text="🔍 Validate Configuration", height=40,
            fg_color=("#3B8ED0", "#1F6AA5"), hover_color=("#36719F", "#144870"),
            command=self.validate_config).pack(fill="x", pady=(0, 10))
        
        # Save button
        self.create_save_button(self.save_settings)
    
    def _on_provider_type_changed(self, value):
        """Handle provider type dropdown change"""
        ptype = self._get_provider_type_key()
        # Show base URL section for CUSTOM and GROQ (pre-filled for Groq)
        if ptype in ("custom", "groq"):
            self.url_section.pack(fill="x", pady=(0, 10), after=self.content.winfo_children()[1])
            if ptype == "groq":
                self.url_entry.delete(0, "end")
                self.url_entry.insert(0, "https://api.groq.com/openai/v1")
        else:
            self.url_section.pack_forget()
        # Apply provider-specific model/voice presets
        self._apply_provider_presets(ptype)
    
    def _apply_provider_presets(self, ptype):
        """Apply provider-specific model and voice presets."""
        models = self.PROVIDER_MODEL_PRESETS.get(ptype)
        if not self.USE_MANUAL_INPUT and self.model_dropdown is not None and models:
            current_values = [v for v in self.model_dropdown.cget("values") if not v.startswith("--")]
            merged = list(dict.fromkeys(models + current_values))
            self.model_dropdown.configure(values=merged)
            self.model_var.set(models[0])
        if self.SHOW_VOICE_FIELD and self.voice_entry is not None:
            voice = self.PROVIDER_VOICE_PRESETS.get(ptype, self.DEFAULT_VOICE)
            self.voice_entry.delete(0, "end")
            self.voice_entry.insert(0, voice)
    
    def _get_provider_type_key(self):
        """Get provider type key from dropdown value"""
        value = self.provider_type_var.get()
        if "YT CLIP" in value:
            return "ytclip"
        elif "OPEN AI" in value:
            return "openai"
        elif "GROQ" in value:
            return "groq"
        else:
            return "custom"
    
    def get_base_url(self):
        """Get base URL based on provider type"""
        ptype = self._get_provider_type_key()
        if ptype == "ytclip":
            return "https://ai-api.ytclip.org/v1"
        elif ptype == "openai":
            return "https://api.openai.com/v1"
        elif ptype == "groq":
            return self.url_entry.get().strip() or "https://api.groq.com/openai/v1"
        else:
            return self.url_entry.get().strip() or "https://api.openai.com/v1"
    
    def load_models(self):
        """Load available models from API"""
        if self.FIXED_MODELS:
            return  # No need to load for fixed models
            
        api_key = self.key_entry.get().strip()
        
        if not api_key:
            messagebox.showerror("Error", "Please enter API Key first")
            return
        
        url = self.get_base_url()
        self.load_btn.configure(state="disabled", text="Loading...")
        
        def do_load():
            try:
                from openai import OpenAI
                client = OpenAI(api_key=api_key, base_url=url)
                models_response = client.models.list()
                models = [m.id for m in models_response.data]
                models.sort()
                
                self.after(0, lambda: self._on_models_loaded(models))
            except Exception as e:
                err_msg = str(e)
                self.after(0, lambda msg=err_msg: self._on_models_error(msg))
        
        threading.Thread(target=do_load, daemon=True).start()
    
    def _on_models_loaded(self, models):
        """Handle models loaded"""
        self.load_btn.configure(state="normal", text="🔄 Load")
        self.models_list = models
        
        if models:
            # Merge loaded models with current dropdown values (keeps
            # suggested models), drop placeholder hints, dedupe (preserve order)
            current_values = [v for v in self.model_dropdown.cget("values") if not v.startswith("--")]
            merged = list(dict.fromkeys(current_values + models))
            self.model_dropdown.configure(values=merged)
            # Keep current selection if still valid, otherwise select first
            current = self.model_var.get()
            if current not in merged:
                self.model_var.set(merged[0])
            messagebox.showinfo("Success", f"Loaded {len(models)} models")
        else:
            messagebox.showwarning("Warning", "No models found")
    
    def _on_models_error(self, error):
        """Handle models load error"""
        self.load_btn.configure(state="normal", text="🔄 Load")
        messagebox.showerror("Error", f"Failed to load models:\n{error}")
    
    def validate_config(self):
        """Validate provider configuration"""
        api_key = self.key_entry.get().strip()
        if self.USE_MANUAL_INPUT:
            model = self.model_entry.get().strip() if self.model_entry else ""
        else:
            model = self.model_var.get().strip() if self.model_var else ""
        url = self.get_base_url()
        
        if not api_key:
            messagebox.showerror("Error", "API Key is required")
            return
        
        if not model or model.startswith("--"):
            messagebox.showerror("Error", "Please select a model")
            return
        
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key, base_url=url)
            client.models.list()
            messagebox.showinfo("Success", f"✓ Configuration valid!\n\nModel: {model}\nURL: {url}")
        except Exception as e:
            messagebox.showerror("Error", f"Validation failed:\n{str(e)}")
    
    def load_config(self):
        """Load config into UI"""
        # Handle both ConfigManager and dict
        if hasattr(self.config, 'config'):
            config_dict = self.config.config
        else:
            config_dict = self.config
            
        ai_providers = config_dict.get("ai_providers", {})
        provider = ai_providers.get(self.provider_key, {})
        
        # Determine provider type from URL
        base_url = provider.get("base_url", "")
        if "ytclip" in base_url:
            self.provider_type_var.set("🎬 YT CLIP AI")
        elif "groq" in base_url:
            self.provider_type_var.set("⚡ GROQ")
            self.url_section.pack(fill="x", pady=(0, 10), after=self.content.winfo_children()[1])
        elif "openai.com" in base_url:
            self.provider_type_var.set("🤖 OPEN AI")
        else:
            self.provider_type_var.set("⚙️ CUSTOM")
            self.url_section.pack(fill="x", pady=(0, 10), after=self.content.winfo_children()[1])
        
        self.url_entry.delete(0, "end")
        self.url_entry.insert(0, base_url)
        
        self.key_entry.delete(0, "end")
        self.key_entry.insert(0, provider.get("api_key", ""))
        
        # Ensure model dropdown includes presets for the current provider type
        ptype = self._get_provider_type_key()
        preset_models = self.PROVIDER_MODEL_PRESETS.get(ptype)
        if not self.USE_MANUAL_INPUT and self.model_dropdown is not None and preset_models:
            current_values = [v for v in self.model_dropdown.cget("values") if not v.startswith("--")]
            merged = list(dict.fromkeys(preset_models + current_values))
            self.model_dropdown.configure(values=merged)
        
        saved_model = provider.get("model", "")
        
        # Load model based on input type
        if self.USE_MANUAL_INPUT:
            # Manual input mode
            self.model_entry.delete(0, "end")
            if saved_model:
                self.model_entry.insert(0, saved_model)
            else:
                self.model_entry.insert(0, self.DEFAULT_MODEL)
        else:
            # Dropdown mode
            selected = saved_model or self.DEFAULT_MODEL
            
            if self.FIXED_MODELS:
                # Fixed dropdown
                if selected in self.FIXED_MODELS:
                    self.model_var.set(selected)
                else:
                    self.model_var.set(self.FIXED_MODELS[0])
            else:
                # Dynamic dropdown (with Load button)
                current_values = [v for v in self.model_dropdown.cget("values") if not v.startswith("--")]
                if selected:
                    self.model_var.set(selected)
                    if selected not in current_values:
                        current_values = [selected] + current_values
                    self.model_dropdown.configure(values=current_values)
                elif current_values:
                    self.model_var.set(current_values[0])
        
        # Load system message if textbox exists
        if self.system_message_textbox:
            # Try provider-specific system_message first, fallback to root system_prompt
            system_message = provider.get("system_message", "")
            if not system_message:
                system_message = config_dict.get("system_prompt", "")
            self.system_message_textbox.delete("1.0", "end")
            self.system_message_textbox.insert("1.0", system_message)
        
        # Load voice if voice field exists
        if self.voice_entry is not None:
            saved_voice = provider.get("voice", "")
            self.voice_entry.delete(0, "end")
            if saved_voice:
                self.voice_entry.insert(0, saved_voice)
            else:
                # Use the preset/default voice for the current provider
                self.voice_entry.insert(0, self.PROVIDER_VOICE_PRESETS.get(ptype, self.DEFAULT_VOICE))
    
    def save_settings(self):
        """Save settings"""
        api_key = self.key_entry.get().strip()
        
        # Get model from entry or dropdown
        if self.USE_MANUAL_INPUT:
            model = self.model_entry.get().strip()
            if not model:
                model = self.DEFAULT_MODEL
        else:
            model = self.model_var.get().strip()
        
        url = self.get_base_url()
        
        if not api_key:
            messagebox.showerror("Error", "API Key is required")
            return
        
        if not model or model.startswith("--"):
            messagebox.showerror("Error", "Please select a model")
            return
        
        # Handle both ConfigManager and dict
        if hasattr(self.config, 'config'):
            config_dict = self.config.config
        else:
            config_dict = self.config
        
        # Update config
        if "ai_providers" not in config_dict:
            config_dict["ai_providers"] = {}
        
        provider_config = {
            "base_url": url,
            "api_key": api_key,
            "model": model
        }
        
        # Save system message if textbox exists
        if self.system_message_textbox:
            system_message = self.system_message_textbox.get("1.0", "end").strip()
            if system_message:
                provider_config["system_message"] = system_message
        
        # Save voice if voice field exists
        if self.voice_entry is not None:
            voice = self.voice_entry.get().strip()
            if voice:
                provider_config["voice"] = voice
        
        config_dict["ai_providers"][self.provider_key] = provider_config
        
        # Call save callback with the full config dict (not just ai_providers)
        if self.on_save_callback:
            self.on_save_callback(config_dict)
        
        messagebox.showinfo("Success", f"{self.title} settings saved!")
        self.on_back()
