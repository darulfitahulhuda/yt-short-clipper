"""
Configuration manager for YT Short Clipper
"""

import json
import uuid
from pathlib import Path


class ConfigManager:
    """Manages application configuration"""
    
    def __init__(self, config_file: Path, output_dir: Path):
        self.config_file = config_file
        self.output_dir = output_dir
        self.config = self.load()
        # Apply .env overrides (highest priority). Done after load() so env
        # values win over both the file and the defaults, but are NOT persisted
        # back to config.json (the .env file remains the single source of truth).
        try:
            from utils.env_loader import apply_env_overrides
            apply_env_overrides(self.config)
        except Exception:
            pass
    
    def load(self):
        """Load configuration from file"""
        if self.config_file.exists():
            with open(self.config_file, "r") as f:
                config = json.load(f)
                
                # Migrate old config to new multi-provider structure
                if "api_key" in config and "ai_providers" not in config:
                    config = self._migrate_to_multi_provider(config)
                
                # Add default system_prompt if not exists
                if "system_prompt" not in config:
                    from clipper_core import AutoClipperCore
                    config["system_prompt"] = AutoClipperCore.get_default_prompt()
                # Add default temperature if not exists
                if "temperature" not in config:
                    config["temperature"] = 1.0
                # Add default tts_model if not exists (for backward compatibility)
                if "tts_model" not in config:
                    config["tts_model"] = "tts-1"
                # Add default watermark settings if not exists
                if "watermark" not in config:
                    config["watermark"] = {
                        "enabled": False,
                        "image_path": "",
                        "position_x": 0.85,  # 0-1 (percentage from left)
                        "position_y": 0.05,  # 0-1 (percentage from top)
                        "opacity": 0.8,      # 0-1
                        "scale": 0.15        # 0-1 (percentage of video width)
                    }
                # Add default face tracking mode if not exists
                if "face_tracking_mode" not in config:
                    config["face_tracking_mode"] = "opencv"  # "opencv" or "mediapipe"
                # Add default MediaPipe settings if not exists
                if "mediapipe_settings" not in config:
                    config["mediapipe_settings"] = {
                        "lip_activity_threshold": 0.15,
                        "switch_threshold": 0.3,
                        "min_shot_duration": 90,
                        "center_weight": 0.3
                    }
                # Generate installation_id if not exists
                if "installation_id" not in config:
                    config["installation_id"] = str(uuid.uuid4())
                    self.save_config(config)
                
                # Ensure ai_providers structure exists
                if "ai_providers" not in config:
                    config["ai_providers"] = self._get_default_ai_providers()
                    self.save_config(config)
                
                # Add default Repliz settings if not exists
                if "repliz" not in config:
                    config["repliz"] = {
                        "access_key": "",
                        "secret_key": ""
                    }
                
                # Add default GPU settings if not exists
                if "gpu_acceleration" not in config:
                    config["gpu_acceleration"] = {
                        "enabled": False
                    }
                
                # Add default credit watermark settings if not exists (enabled by default)
                if "credit_watermark" not in config:
                    config["credit_watermark"] = {
                        "enabled": True,
                        "position_x": 0.5,
                        "position_y": 0.95,
                        "size": 0.03,
                        "opacity": 0.7
                    }
                
                # Add default hook style settings if not exists (modern animation on)
                if "hook_style" not in config:
                    config["hook_style"] = {
                        "animation": "fade",
                        "font": "Inter",
                        "font_size": 42,
                        "font_color": "#ffffff",
                        "bg_enabled": True,
                        "bg_color": "#000000",
                        "bg_opacity": 0.55,
                        "corner_radius": 0,
                        "stroke_enabled": False,
                        "stroke_color": "#000000",
                        "position_x": 0.5,
                        "position_y": 0.15,
                        "tts_speed": 1.0,
                    }
                else:
                    # Backfill new sub-keys (e.g. animation) without overwriting user values
                    hs_defaults = {
                        "animation": "fade",
                        "font": "Inter",
                        "font_size": 42,
                        "font_color": "#ffffff",
                        "bg_enabled": True,
                        "bg_color": "#000000",
                        "bg_opacity": 0.55,
                        "corner_radius": 0,
                        "stroke_enabled": False,
                        "stroke_color": "#000000",
                        "position_x": 0.5,
                        "position_y": 0.15,
                        "tts_speed": 1.0,
                    }
                    for k, v in hs_defaults.items():
                        config["hook_style"].setdefault(k, v)
                
                # Add default advanced-tools settings if not exists
                if "advanced_tools" not in config:
                    config["advanced_tools"] = self._get_default_advanced_tools()
                else:
                    # Merge to backfill any new sub-keys added in later versions
                    defaults = self._get_default_advanced_tools()
                    merged = {**defaults, **config["advanced_tools"]}
                    for k, v in defaults.items():
                        merged.setdefault(k, v)
                        if isinstance(v, dict):
                            merged[k] = {**v, **merged.get(k, {})}
                    config["advanced_tools"] = merged

                # Add default auto-seo settings if not exists (enabled by default)
                if "auto_seo" not in config:
                    config["auto_seo"] = {
                        "enabled": True,
                        "research_trending_tags": True,
                        "platform": "youtube",
                        "max_tags": 12,
                    }
                else:
                    seo_defaults = {
                        "enabled": True,
                        "research_trending_tags": True,
                        "platform": "youtube",
                        "max_tags": 12,
                    }
                    for k, v in seo_defaults.items():
                        config["auto_seo"].setdefault(k, v)

                # Add default export_both_versions if not exists
                if "export_both_versions" not in config:
                    config["export_both_versions"] = False

                # Add default clip duration settings if not exists
                if "clip_duration" not in config:
                    config["clip_duration"] = {
                        "min": 30.0,
                        "max": 100.0,
                        "ideal": 45.0,
                    }
                else:
                    cd_defaults = {"min": 30.0, "max": 100.0, "ideal": 45.0}
                    for k, v in cd_defaults.items():
                        config["clip_duration"].setdefault(k, v)

                return config
        
        # Default config with system prompt
        from clipper_core import AutoClipperCore
        config = {
            "api_key": "",  # Kept for backward compatibility
            "base_url": "https://api.openai.com/v1",  # Kept for backward compatibility
            "model": "gpt-4.1",  # Kept for backward compatibility
            "tts_model": "tts-1",  # Kept for backward compatibility
            "temperature": 1.0,
            "output_dir": str(self.output_dir),
            "system_prompt": AutoClipperCore.get_default_prompt(),
            "installation_id": str(uuid.uuid4()),
            "ai_providers": self._get_default_ai_providers(),
            "watermark": {
                "enabled": False,
                "image_path": "",
                "position_x": 0.85,
                "position_y": 0.05,
                "opacity": 0.8,
                "scale": 0.15
            },
            "face_tracking_mode": "opencv",
            "mediapipe_settings": {
                "lip_activity_threshold": 0.15,
                "switch_threshold": 0.3,
                "min_shot_duration": 90,
                "center_weight": 0.3
            },
            "repliz": {
                "access_key": "",
                "secret_key": ""
            },
            "gpu_acceleration": {
                "enabled": False
            },
            "credit_watermark": {
                "enabled": True,
                "position_x": 0.5,
                "position_y": 0.95,
                "size": 0.03,
                "opacity": 0.7
            },
            "hook_style": {
                "animation": "fade",
                "font": "Inter",
                "font_size": 42,
                "font_color": "#ffffff",
                "bg_enabled": True,
                "bg_color": "#000000",
                "bg_opacity": 0.55,
                "corner_radius": 0,
                "stroke_enabled": False,
                "stroke_color": "#000000",
                "position_x": 0.5,
                "position_y": 0.15,
                "tts_speed": 1.3,
            },
            "auto_seo": {
                "enabled": True,
                "research_trending_tags": True,
                "platform": "youtube",
                "max_tags": 12,
            },
            "export_both_versions": False,
            "advanced_tools": self._get_default_advanced_tools(),
            "clip_duration": {
                "min": 30.0,
                "max": 100.0,
                "ideal": 45.0,
            },
        }
        self.save_config(config)
        return config
    
    def _get_default_ai_providers(self):
        """Get default AI provider configuration"""
        return {
            "highlight_finder": {
                "base_url": "https://api.openai.com/v1",
                "api_key": "",
                "model": "gpt-4.1"
            },
            "caption_maker": {
                "base_url": "https://api.groq.com/openai/v1",
                "api_key": "",
                "model": "whisper-large-v3-turbo"
            },
            "hook_maker": {
                "base_url": "https://api.groq.com/openai/v1",
                "api_key": "",
                "model": "canopylabs/orpheus-v1-english",
                "voice": "tara"
            },
            "youtube_title_maker": {
                "base_url": "https://api.openai.com/v1",
                "api_key": "",
                "model": "gpt-4.1"
            }
        }
    
    def _get_default_advanced_tools(self):
        """Get default advanced-tools configuration (High-Impact roadmap features)."""
        return {
            "viral_ranking": {
                "enabled": True,
                "prefer_high_score": True,
                "ideal_duration": 45.0
            },
            "hashtag_research": {
                "enabled": True,
                "max_hashtags": 12,
                "platform": "youtube"
            },
            "broll": {
                "enabled": False,
                "emoji_overlay": True,
                "pexels_api_key": "",
                "giphy_api_key": "",
                "max_inserts": 5,
                "position_y": 0.35
            },
            "batch": {
                "max_videos": 20,
                "num_clips_per_video": 3
            },
            "composition": {
                "transition": "fade",
                "transition_duration": 0.5,
                "include_title_card": False
            },
            "caption_template": {
                "name": "capcut",
                "chunk_size": 4,
                "font_override": "auto"
            },
            "bg_music": {
                "music_path": "",
                "volume": 0.15,
                "ducking": True,
                "duck_threshold": 0.04,
                "duck_amount": 0.5
            },
            "auto_zoom": {
                "zoom_factor": 1.15,
                "zoom_duration": 1.2,
                "min_gap": 3.0,
                "max_inserts": 6
            },
            "silence_removal": {
                "min_silence": 0.6,
                "remove_fillers": True,
                "padding": 0.08
            }
        }
    
    def _migrate_to_multi_provider(self, old_config):
        """Migrate old single-provider config to new multi-provider structure"""
        api_key = old_config.get("api_key", "")
        base_url = old_config.get("base_url", "https://api.openai.com/v1")
        model = old_config.get("model", "gpt-4.1")
        tts_model = old_config.get("tts_model", "tts-1")
        
        old_config["ai_providers"] = {
            "highlight_finder": {
                "base_url": base_url,
                "api_key": api_key,
                "model": model
            },
            "caption_maker": {
                "base_url": base_url,
                "api_key": api_key,
                "model": "whisper-1"
            },
            "hook_maker": {
                "base_url": base_url,
                "api_key": api_key,
                "model": tts_model
            },
            "youtube_title_maker": {
                "base_url": base_url,
                "api_key": api_key,
                "model": model
            }
        }
        
        return old_config

    def save(self):
        """Save configuration to file"""
        self.save_config(self.config)
    
    def save_config(self, config):
        """Save configuration dict to file"""
        with open(self.config_file, "w") as f:
            json.dump(config, f, indent=2)
    
    def get(self, key, default=None):
        """Get configuration value"""
        return self.config.get(key, default)
    
    def set(self, key, value):
        """Set configuration value and save"""
        self.config[key] = value
        self.save()
