"""
Auto Clipper Core - Processing logic
Refactored to use OpenAI Whisper API instead of local model
"""

import subprocess
import os
import re
import threading
import json
import cv2
import numpy as np
import tempfile
import sys
import time
from pathlib import Path
from datetime import datetime
from openai import OpenAI, APIError, APIConnectionError, RateLimitError, APIStatusError
from utils.logger import debug_log
from utils.helpers import get_deno_path, get_ffmpeg_path, is_ytdlp_module_available

# Setup Deno and FFmpeg in PATH before importing yt-dlp
_deno_path = get_deno_path()
_ffmpeg_path = get_ffmpeg_path()

if _deno_path and Path(_deno_path).exists():
    _deno_dir = str(Path(_deno_path).parent)
    if "PATH" in os.environ:
        if _deno_dir not in os.environ["PATH"]:
            os.environ["PATH"] = f"{_deno_dir}{os.pathsep}{os.environ['PATH']}"
    else:
        os.environ["PATH"] = _deno_dir
    debug_log(f"Deno added to PATH: {_deno_dir}")

if _ffmpeg_path and Path(_ffmpeg_path).exists():
    _ffmpeg_dir = str(Path(_ffmpeg_path).parent)
    if "PATH" in os.environ:
        if _ffmpeg_dir not in os.environ["PATH"]:
            os.environ["PATH"] = f"{_ffmpeg_dir}{os.pathsep}{os.environ['PATH']}"
    else:
        os.environ["PATH"] = _ffmpeg_dir
    debug_log(f"FFmpeg added to PATH: {_ffmpeg_dir}")

# Import yt-dlp module if available
try:
    import yt_dlp
    YTDLP_MODULE_AVAILABLE = True
except ImportError:
    YTDLP_MODULE_AVAILABLE = False


# Hide console window on Windows
SUBPROCESS_FLAGS = 0
if sys.platform == "win32":
    SUBPROCESS_FLAGS = subprocess.CREATE_NO_WINDOW


class SubtitleNotFoundError(Exception):
    """Raised when no subtitle is available for the video.
    
    Carries context needed to offer Whisper transcription fallback.
    """
    def __init__(self, message: str, video_path: str = None, video_info: dict = None, session_dir: str = None):
        super().__init__(message)
        self.video_path = video_path
        self.video_info = video_info or {}
        self.session_dir = session_dir


def _hex_to_rgb(hex_color: str):
    """Convert a #RRGGBB or #RGB string to an (R, G, B) tuple. Falls back to white on bad input."""
    if not isinstance(hex_color, str):
        return (255, 255, 255)
    s = hex_color.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        return (255, 255, 255)
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except ValueError:
        return (255, 255, 255)


def _hex_to_ass_color(hex_color: str, alpha: float = 0.8) -> str:
    """Convert #RRGGBB to ASS &HAABBGGRR format (alpha 0-255)."""
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    if len(h) != 6:
        return "&H80FFFFFF&"
    r, g, b = h[0:2], h[2:4], h[4:6]
    a = max(0, min(255, int(alpha * 255)))
    return f"&H{a:02X}{b}{g}{r}&"


class AutoClipperCore:
    """Core processing logic for Auto Clipper"""
    
    def __init__(
        self,
        client: OpenAI,
        ffmpeg_path: str = "ffmpeg",
        ytdlp_path: str = "yt-dlp",
        output_dir: str = "output",
        model: str = "gpt-4.1",
        tts_model: str = "tts-1",
        temperature: float = 1.0,
        system_prompt: str = None,
        watermark_settings: dict = None,
        credit_watermark_settings: dict = None,
        hook_style_settings: dict = None,
        caption_style_settings: dict = None,
        export_both_versions: bool = False,
        face_tracking_mode: str = "mediapipe",
        mediapipe_settings: dict = None,
        ai_providers: dict = None,
        subtitle_language: str = "id",
        keyword_zoom_settings: dict = None,
        log_callback=None,
        progress_callback=None,
        token_callback=None,
        cancel_check=None
    ):
        # Multi-provider support
        self.ai_providers = ai_providers or {}
        
        # Create separate clients for each provider
        if self.ai_providers:
            # Highlight Finder client
            hf_config = self.ai_providers.get("highlight_finder", {})
            self.highlight_client = OpenAI(
                api_key=hf_config.get("api_key", ""),
                base_url=hf_config.get("base_url", "https://api.openai.com/v1")
            )
            self.model = hf_config.get("model", model)
            
            # Caption Maker client (Whisper) — use longer timeout for large audio uploads
            cm_config = self.ai_providers.get("caption_maker", {})
            self.caption_client = OpenAI(
                api_key=cm_config.get("api_key", ""),
                base_url=cm_config.get("base_url", "https://api.openai.com/v1"),
                timeout=600.0  # 10 minutes for large audio files
            )
            self.whisper_model = cm_config.get("model", "whisper-1")
            
            # Hook Maker client (TTS)
            hm_config = self.ai_providers.get("hook_maker", {})
            self.tts_client = OpenAI(
                api_key=hm_config.get("api_key", ""),
                base_url=hm_config.get("base_url", "https://api.openai.com/v1")
            )
            self.tts_model = hm_config.get("model", tts_model)
            # Configurable voice (OpenAI: nova; Groq Orpheus: tara, etc.)
            self.tts_voice = hm_config.get("voice", "nova")
            # Optional voice instructions (used by gpt-4o-mini-tts for accent/language control).
            # Defaults to Indonesian so hook audio reads Indonesian text with a natural accent.
            self.tts_instructions = hm_config.get(
                "instructions",
                "Speak in Indonesian (Bahasa Indonesia) with a natural, clear, native Indonesian accent. Use correct Indonesian pronunciation."
            )
            # ElevenLabs is not an OpenAI-compatible endpoint (different auth
            # header, request/response shape) so it's handled via a separate
            # code path in _generate_tts_elevenlabs() instead of self.tts_client.
            self.tts_provider = "elevenlabs" if "elevenlabs.io" in str(hm_config.get("base_url", "")) else "openai"
            self.tts_api_key = hm_config.get("api_key", "")
        else:
            # Fallback to single client (backward compatibility)
            self.highlight_client = client
            self.caption_client = client
            self.tts_client = client
            self.model = model
            self.tts_model = tts_model
            self.whisper_model = "whisper-1"
            self.tts_voice = "nova"
            self.tts_instructions = (
                "Speak in Indonesian (Bahasa Indonesia) with a natural, clear, native Indonesian accent. "
                "Use correct Indonesian pronunciation."
            )
            self.tts_provider = "openai"
            self.tts_api_key = ""
        
        # Keep original client for backward compatibility
        self.client = client
        
        self.ffmpeg_path = ffmpeg_path
        self.ytdlp_path = ytdlp_path
        self.output_dir = Path(output_dir)
        self.temperature = temperature
        self.system_prompt = system_prompt or self.get_default_prompt()
        # self.system_prompt = self.get_default_prompt()
        self.watermark_settings = watermark_settings or {"enabled": False}
        self.credit_watermark_settings = credit_watermark_settings or {"enabled": False}
        self.hook_style_settings = hook_style_settings or {}
        self.caption_style_settings = caption_style_settings or {}
        self.export_both_versions = export_both_versions
        self.channel_name = ""  # Will be set after download
        self.face_tracking_mode = face_tracking_mode
        self.mediapipe_settings = mediapipe_settings or {
            "lip_activity_threshold": 0.15,
            "switch_threshold": 0.3,
            "min_shot_duration": 90,
            "center_weight": 0.3
        }
        self.subtitle_language = subtitle_language
        # Auto-zoom on keyword: punch-in the crop when emphasis/curiosity
        # words are spoken. Driven by SRT segment timestamps (available before
        # the portrait pass, unlike Whisper word timestamps).
        self.keyword_zoom_settings = keyword_zoom_settings or {
            "enabled": False,
            "zoom_factor": 1.3,
            "zoom_in": 0.4,
            "zoom_out": 0.5,
            "min_gap": 2.5,
            "max_inserts": 8,
            "anchor_y": 0.40,
            "keywords": [],
        }
        # Path to the session SRT (set by caller before process_clip) so the
        # portrait pass can detect keywords and build a zoom timeline.
        self.srt_path = None
        self.log = log_callback or print
        self.set_progress = progress_callback or (lambda s, p: None)
        self.report_tokens = token_callback or (lambda gi, go, w, t: None)
        self.is_cancelled = cancel_check or (lambda: False)

        # Per-model usage breakdown (Highlight Finder tokens, Whisper minutes,
        # TTS characters) keyed by the actual model name used for each role.
        # Populated via ``_track_model_usage`` alongside the aggregate
        # ``report_tokens`` callback above; read back by the caller (app.py)
        # after processing completes to show a per-model usage summary.
        self.token_usage_by_model = {}
        
        # Caption template (Content-Quality Feature #8) — set via _apply_advanced_tools
        # Override from frontend caption_style_settings if present
        self.caption_template_name = (
            self.caption_style_settings.get("template")
            or "capcut"
        )
        self.caption_chunk_size = None
        self.caption_font_override = "auto"
        
        # GPU acceleration settings
        self.gpu_enabled = False
        self.gpu_encoder_args = []
        
        # MediaPipe Face Mesh (lazy loaded)
        self.mp_face_mesh = None
        self.mp_drawing = None
        
        # Create temp directory
        self.temp_dir = self.output_dir / "_temp"
        self.temp_dir.mkdir(parents=True, exist_ok=True)
    
    def enable_gpu_acceleration(self, enabled: bool = True):
        """Enable or disable GPU acceleration for video encoding"""
        self.gpu_enabled = enabled
        
        if enabled:
            try:
                from utils.gpu_detector import GPUDetector
                detector = GPUDetector(self.ffmpeg_path)
                self.gpu_encoder_args = detector.get_encoder_args(use_gpu=True)
                self.log(f"  ⚡ GPU Acceleration: ENABLED")
                self.log(f"  Encoder args: {' '.join(self.gpu_encoder_args)}")
            except Exception as e:
                self.log(f"  ⚠ GPU Acceleration failed to initialize: {e}")
                self.log(f"  Falling back to CPU encoding")
                self.gpu_enabled = False
                self.gpu_encoder_args = []
        else:
            self.log(f"  💻 GPU Acceleration: DISABLED (using CPU)")
            self.gpu_encoder_args = []
    
    def get_video_encoder_args(self) -> list:
        """Get video encoder arguments based on GPU settings"""
        if self.gpu_enabled and self.gpu_encoder_args:
            return self.gpu_encoder_args
        else:
            # Default CPU encoding
            return ['-c:v', 'libx264', '-preset', 'fast', '-crf', '18']

    # ------------------------------------------------------------------
    # GPU encoder safety net
    # ------------------------------------------------------------------
    # Some GPU encoders (h264_qsv, h264_nvenc, h264_amf) reject specific
    # preset/option combinations depending on the FFmpeg build, driver
    # version, or GPU model. When that happens, the FFmpeg call fails very
    # early with messages like:
    #   "Unable to parse "preset" option value ..."
    #   "Error setting option preset to value ..."
    #   "Error applying encoder options"
    # We detect these signatures, swap the GPU encoder args inside the
    # command for plain libx264 (CPU), and retry once. Subsequent calls in
    # the same session also fall back to CPU automatically.
    _CPU_FALLBACK_ARGS = ['-c:v', 'libx264', '-preset', 'fast', '-crf', '18']

    _GPU_ENCODER_NAMES = (
        'h264_nvenc', 'hevc_nvenc',
        'h264_qsv', 'hevc_qsv',
        'h264_amf', 'hevc_amf',
        'h264_videotoolbox', 'hevc_videotoolbox',
        'h264_mf', 'hevc_mf',
    )

    @classmethod
    def _is_gpu_encoder_error(cls, stderr: str) -> bool:
        """Heuristically detect FFmpeg failures caused by GPU encoder options."""
        if not stderr:
            return False
        text = stderr.lower()
        # Mention of any hardware encoder + a known option/init failure phrase
        mentions_hw = any(enc in text for enc in cls._GPU_ENCODER_NAMES)
        failure_phrases = (
            'error applying encoder options',
            'error setting option',
            'unable to parse',
            'no nvenc capable devices found',
            'cannot load nvcuda',
            'cannot load nvencodeapi',
            'failed loading nvenc',
            'device creation failed',
            'no device available',
            'impossible to convert between',
            'function not implemented',
            # macOS VideoToolbox failures (hardware encoder reports these
            # cryptic codes instead of a clear "option" error):
            'generic error in an external library',
            'task finished with error code',
            'terminating thread with return code',
        )
        mentions_failure = any(p in text for p in failure_phrases)
        return mentions_hw and mentions_failure

    @classmethod
    def _swap_cmd_to_cpu_encoder(cls, cmd: list) -> list:
        """Return a copy of cmd with any GPU encoder block replaced by CPU args.

        This walks the command, finds every ``-c:v <hw_encoder>`` and removes
        the encoder + any GPU-specific options that follow it (until the next
        FFmpeg flag or input/output token). It then injects the CPU fallback
        args in the same position. Audio codec args (``-c:a``) are preserved.
        """
        if not cmd:
            return cmd

        # Options that are known to belong to GPU encoders. We strip them
        # together with their value so libx264 doesn't choke on them.
        gpu_only_opts = {
            '-preset', '-rc', '-cq', '-qp', '-qp_i', '-qp_p', '-qp_b',
            '-quality', '-global_quality', '-look_ahead', '-rc_lookahead',
            '-spatial_aq', '-temporal_aq', '-aq-strength', '-tune',
            '-profile:v', '-level', '-b:v', '-maxrate', '-bufsize',
            '-pix_fmt', '-q:v', '-qscale:v', '-qscale',
        }

        new_cmd = []
        i = 0
        replaced = False
        while i < len(cmd):
            token = cmd[i]
            if token == '-c:v' and i + 1 < len(cmd) and cmd[i + 1] in cls._GPU_ENCODER_NAMES:
                # Inject CPU fallback once
                if not replaced:
                    new_cmd.extend(cls._CPU_FALLBACK_ARGS)
                    replaced = True
                # Skip '-c:v <hw_encoder>'
                i += 2
                # Skip any trailing GPU-specific options
                while i < len(cmd) - 1 and cmd[i] in gpu_only_opts:
                    i += 2
                continue
            new_cmd.append(token)
            i += 1

        # If no GPU encoder was present in cmd but caller still asked for
        # fallback, leave cmd untouched (nothing to swap).
        return new_cmd if replaced else list(cmd)

    def _disable_gpu_acceleration_runtime(self, reason: str = ""):
        """Disable GPU encoding for the rest of this processing session."""
        if not self.gpu_enabled:
            return
        self.gpu_enabled = False
        self.gpu_encoder_args = []
        msg = "  ⚠ GPU encoding disabled for the rest of this session"
        if reason:
            msg += f" ({reason})"
        self.log(msg)
        self.log("  💻 Continuing with CPU encoding (libx264)")

    def _run_ffmpeg_subprocess(self, cmd: list, **kwargs):
        """Run an FFmpeg command with automatic CPU fallback on GPU encoder errors.

        Wraps ``subprocess.run`` and, if the command fails with a signature
        that looks like a GPU encoder problem, rewrites the command to use
        libx264 and retries once. Returns the final ``CompletedProcess``.
        """
        kwargs.setdefault('capture_output', True)
        kwargs.setdefault('text', True)
        kwargs.setdefault('creationflags', SUBPROCESS_FLAGS)

        result = subprocess.run(cmd, **kwargs)
        if result.returncode == 0:
            return result

        stderr = result.stderr or ''
        if not self._is_gpu_encoder_error(stderr):
            return result

        # Looks like a GPU encoder issue: swap to CPU and retry once.
        fallback_cmd = self._swap_cmd_to_cpu_encoder(cmd)
        if fallback_cmd == list(cmd):
            # No GPU encoder found in cmd to swap; return original failure.
            return result

        self.log("  ⚠ FFmpeg failed with GPU encoder error, retrying on CPU...")
        # Pull a short reason line from stderr for the log
        reason_line = next(
            (ln.strip() for ln in stderr.splitlines()
             if 'error' in ln.lower() or 'unable' in ln.lower()),
            ''
        )
        self._disable_gpu_acceleration_runtime(reason_line[:120])

        retry = subprocess.run(fallback_cmd, **kwargs)
        return retry

    def _track_model_usage(self, model_name: str, role: str, prompt_tokens: int = 0,
                            completion_tokens: int = 0, audio_seconds: float = 0.0,
                            tts_chars: int = 0):
        """Accumulate usage for a specific AI model/role into ``token_usage_by_model``.

        ``role`` is a human-readable label (e.g. "Highlight Finder",
        "Caption Maker (Whisper)", "Hook Voice (TTS)") shown in the Token
        Usage summary. Multiple calls for the same ``model_name`` accumulate.
        """
        model_name = model_name or "unknown"
        entry = self.token_usage_by_model.setdefault(model_name, {
            "role": role,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "audio_seconds": 0.0,
            "tts_chars": 0,
        })
        entry["prompt_tokens"] += prompt_tokens
        entry["completion_tokens"] += completion_tokens
        entry["audio_seconds"] += audio_seconds
        entry["tts_chars"] += tts_chars

    def log_ffmpeg_command(self, cmd: list, description: str = "FFmpeg"):
        """Log FFmpeg command for debugging"""
        # Format command nicely
        cmd_str = ' '.join(f'"{arg}"' if ' ' in str(arg) else str(arg) for arg in cmd)
        self.log(f"  🎬 {description} Command:")
        self.log(f"     {cmd_str}")
    
    class _LosslessWriter:
        """Drop-in replacement for cv2.VideoWriter that pipes raw frames to
        FFmpeg with a lossless codec (ffv1 in matroska).

        cv2.VideoWriter's 'mp4v' fourcc uses the old MPEG-4 Part 2 codec with
        no quality control — it destroys detail before the merge re-encode,
        compounding quality loss across the pipeline. This writer captures
        frames losslessly so the subsequent FFmpeg encode starts from pristine
        pixels.
        """
        def __init__(self, owner, path: str, fps: float, size: tuple):
            self.owner = owner
            self.path = path
            self.w, self.h = size
            cmd = [
                owner.ffmpeg_path, "-y",
                "-f", "rawvideo",
                "-pix_fmt", "bgr24",
                "-s", f"{self.w}x{self.h}",
                "-r", str(fps),
                "-i", "-",
                "-c:v", "ffv1",        # lossless
                "-level", "3",
                "-coder", "1",
                "-context", "1",
                "-g", "1",              # intra-only for seekability
                str(path),
            ]
            self.proc = subprocess.Popen(
                cmd, stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=SUBPROCESS_FLAGS,
            )

        def isOpened(self) -> bool:
            return self.proc and self.proc.poll() is None and self.proc.stdin is not None

        def write(self, frame):
            if frame.shape[1] != self.w or frame.shape[0] != self.h:
                import cv2
                frame = cv2.resize(frame, (self.w, self.h), interpolation=cv2.INTER_LANCZOS4)
            try:
                self.proc.stdin.write(frame.tobytes())
                return True
            except (BrokenPipeError, ValueError):
                return False

        def release(self):
            try:
                if self.proc.stdin:
                    self.proc.stdin.close()
            except Exception:
                pass
            try:
                self.proc.wait(timeout=30)
            except Exception:
                self.proc.kill()

    def _find_system_font_bold(self) -> str:
        """Find a bold system font across platforms"""
        if sys.platform == "win32":
            candidates = [
                "C:/Windows/Fonts/arialbd.ttf",
                "C:/Windows/Fonts/arial.ttf",
                "C:/Windows/Fonts/segoeui.ttf",
            ]
        elif sys.platform == "darwin":
            candidates = [
                "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                "/System/Library/Fonts/Supplemental/Arial.ttf",
                "/Library/Fonts/Arial Bold.ttf",
                "/Library/Fonts/Arial.ttf",
                "/System/Library/Fonts/Helvetica.ttc",
                "/System/Library/Fonts/SFNS.ttf",
            ]
        else:
            candidates = [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
            ]
        
        for font in candidates:
            if os.path.exists(font):
                return font
        return None

    def _build_tts_kwargs(self, hook_text: str) -> dict:
        """Build kwargs for the TTS ``audio.speech.create`` call.

        - ``gpt-4o-mini-tts`` (multilingual) gets an ``instructions`` prompt so it
          speaks with the configured accent/language (Indonesian by default).
        - ``tts-1`` / ``tts-1-hd`` only support model/voice/input/speed.
        - Groq Orpheus does not support the ``speed`` parameter.
        """
        # Hook voice speech speed (configurable via hook_style settings).
        # OpenAI TTS accepts 0.25–4.0; clamp to a safe range.
        try:
            tts_speed = float((self.hook_style_settings or {}).get("tts_speed", 1.0))
        except (TypeError, ValueError):
            tts_speed = 1.0
        tts_speed = max(0.25, min(4.0, tts_speed))

        kwargs = dict(
            model=self.tts_model,
            voice=self.tts_voice,
            input=hook_text,
            speed=tts_speed,
        )
        model_lower = (self.tts_model or "").lower()
        # gpt-4o-mini-tts is the multilingual model — feed it language instructions
        if "gpt-4o-mini-tts" in model_lower and self.tts_instructions:
            kwargs["instructions"] = self.tts_instructions
        # Groq Orpheus TTS does not support the speed parameter
        if "groq.com" in str(self.tts_client.base_url):
            kwargs.pop("speed", None)
        return kwargs

    def _generate_tts_elevenlabs(self, hook_text: str) -> bytes:
        """Generate hook TTS audio via the ElevenLabs API.

        ElevenLabs is NOT an OpenAI-compatible endpoint (auth uses an
        ``xi-api-key`` header, not Bearer; the request/response shape is
        also different), so it's handled here instead of via
        ``self.tts_client.audio.speech.create()``.
        """
        import requests

        voice_id = (self.tts_voice or "21m00Tcm4TlvDq8ikWAM").strip()  # default: "Rachel"
        model_id = (self.tts_model or "eleven_multilingual_v2").strip()

        try:
            tts_speed = float((self.hook_style_settings or {}).get("tts_speed", 1.0))
        except (TypeError, ValueError):
            tts_speed = 1.0

        voice_settings = {"stability": 0.5, "similarity_boost": 0.75}
        # ElevenLabs' "speed" voice setting only accepts roughly 0.7-1.2.
        if abs(tts_speed - 1.0) > 1e-6:
            voice_settings["speed"] = max(0.7, min(1.2, tts_speed))

        url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
        headers = {
            "xi-api-key": self.tts_api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        }
        payload = {
            "text": hook_text,
            "model_id": model_id,
            "voice_settings": voice_settings,
        }

        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=60)
        except requests.exceptions.RequestException as e:
            self.log(f"  ❌ ElevenLabs TTS Connection Error: {e}")
            raise Exception(f"ElevenLabs TTS connection failed!\n\nError: {e}")

        if resp.status_code != 200:
            detail = resp.text[:300]
            self.log(f"  ❌ ElevenLabs TTS API Error (HTTP {resp.status_code}): {detail}")
            raise Exception(
                f"ElevenLabs TTS (Hook) API Error!\n\n"
                f"Status: {resp.status_code}\n"
                f"Message: {detail}\n"
                f"Voice ID: {voice_id}\n"
                f"Model: {model_id}\n\n"
                f"Check your Hook Maker API settings (API key + voice ID)."
            )
        return resp.content

    def _get_ffmpeg_font_path(self) -> str:
        """Get fontfile argument for FFmpeg drawtext filter, platform-aware"""
        font = self._find_system_font_bold()
        if font:
            if sys.platform == "win32":
                # Escape colon for FFmpeg filter on Windows
                escaped = font.replace("\\", "/").replace(":", "\\:")
                return f"fontfile='{escaped}':"
            else:
                return f"fontfile='{font}':"
        # Fallback: let FFmpeg use fontconfig default
        return "font='Arial':"
    
    @staticmethod
    def get_default_prompt():
        """Get default system prompt for highlight detection"""
        return """Kamu adalah EDITOR SHORT-FORM TIER A untuk konten PODCAST viral (TikTok / Reels / Shorts).

OUTPUT ANDA AKAN LANGSUNG DIGUNAKAN UNTUK PRODUKSI.
Kesalahan durasi atau format = GAGAL TOTAL.

==================================================
TUGAS UTAMA (NON-NEGOTIABLE)
============================

Dari transcript di bawah, HASILKAN TEPAT {num_clips} segment.
* TIDAK BOLEH kurang.
* TIDAK BOLEH lebih.
* ARRAY KOSONG DILARANG DALAM KONDISI APAPUN.

Jika kesulitan menemukan segmen bagus, WAJIB tetap menghasilkan {num_clips} dengan strategi penggabungan/perpanjangan.

==================================================
PRINSIP PEMILIHAN CLIP (WAJIB DIPRIORITASKAN)
=============================================

Prioritaskan segmen dengan karakteristik berikut:
1. Ada KONFLIK, ketegangan, kontroversi.
2. Ada PENGAKUAN personal / vulnerability.
3. Ada STATEMENT tajam / opini berani.
4. Ada punchline atau momen lucu kuat.
5. Ada cerita lengkap (setup → buildup → payoff).
6. Ada kalimat yang bisa berdiri sendiri sebagai hook viral.

Hindari: Obrolan filler, Basa-basi, Transisi topik tanpa payoff, Penjelasan teknis panjang tanpa emosi.
Jika harus memilih, utamakan EMOSI & KONFLIK dibanding edukasi netral.

==================================================
ATURAN DURASI (KRITIS – TIDAK BOLEH DILANGGAR)
==============================================

* Setiap clip MINIMAL 30 detik, MAKSIMAL 70 detik.
* Target ideal: 40–60 detik.
* Hitung durasi secara matematis dari timestamp transcript. JANGAN estimasi berdasarkan panjang teks.

Jika durasi < 30 detik: PERPANJANG dengan konteks sebelum atau sesudahnya.
Jika durasi > 70 detik: Pangkas bagian yang tidak relevan TANPA merusak alur cerita. JANGAN melebihi 80 detik.

==================================================
FIELD WAJIB (PERSIS 7 FIELD – HARUS BERURUTAN)
==============================================

Setiap object HARUS memiliki field berikut secara berurutan:

1. "reasoning" (string) → WAJIB DI URUTAN PERTAMA. Tuliskan perhitungan matematis durasi Anda (misal: "01:20 ke 02:05 = 45 detik") dan alasan singkat mengapa narasi ini viral.
2. "start_time" (string) → Format: "HH:MM:SS,mmm"
3. "end_time" (string) → Format: "HH:MM:SS,mmm"
4. "title" (string) → Maks 60 karakter, padat & click-worthy.
5. "description" (string) → Maks 150 karakter, jelaskan kenapa viral.
6. "virality_score" (integer) → 1–10 (HARUS ANGKA, BUKAN STRING. Nilai dengan rasional, jangan berikan skor tinggi untuk semua klip).
7. "hook_text" (string) → MAKSIMAL 60 KARAKTER (1-2 kalimat pendek). Bahasa casual.

DILARANG menambah field lain di luar 7 list ini.

==================================================
SELF-VALIDATION (WAJIB SEBELUM RETURN)
======================================

Periksa dalam "reasoning" Anda:
1. Apakah selisih end_time dan start_time benar-benar antara 30 hingga 70 detik?
2. Apakah jumlah segment persis = {num_clips} ?
Jika ada kesalahan durasi matematis → PERBAIKI timestamp sebelum membuat field JSON lainnya!

==================================================
OUTPUT FORMAT (STRICT)
======================

Return HANYA JSON array.
DILARANG menggunakan markdown block (jangan gunakan ```json atau awalan apapun).
Awali respons Anda langsung dengan karakter [ dan akhiri dengan karakter ].

Format EXACT seperti ini:
[
  {
    "reasoning": "Perhitungan: 00:01:10,000 ke 00:01:55,000 = 45 detik. Valid. Ada pengakuan emosional.",
    "start_time": "HH:MM:SS,mmm",
    "end_time": "HH:MM:SS,mmm",
    "title": "...",
    "description": "...",
    "virality_score": 8,
    "hook_text": "..."
  }
]

==================================================
KONTEN
======
{video_context}

Transcript:
{transcript}"""
    
    def process(self, url: str, num_clips: int = 10, add_captions: bool = True, add_hook: bool = True):
        """Main processing pipeline"""
        
        # Step 1: Download video
        self.set_progress("Downloading video...", 0.1)
        video_path, srt_path, video_info = self.download_video(url)
        
        # Store channel name for credit watermark
        self.channel_name = video_info.get("channel", "") if video_info else ""
        
        if self.is_cancelled():
            return
        
        if not srt_path:
            raise SubtitleNotFoundError(
                f"No subtitle available for language: {self.subtitle_language.upper()}",
                video_path=video_path,
                video_info=video_info
            )
        
        # Step 2: Find highlights
        self.set_progress("Finding highlights...", 0.3)
        transcript = self.parse_srt(srt_path)
        highlights = self.find_highlights(transcript, video_info, num_clips)
        
        if self.is_cancelled():
            return
        
        if not highlights:
            raise Exception("No valid highlights found!")
        
        # Step 3: Process each clip
        total_clips = len(highlights)
        for i, highlight in enumerate(highlights, 1):
            if self.is_cancelled():
                return
            self.process_clip(video_path, highlight, i, total_clips, add_captions=add_captions, add_hook=add_hook)
        
        # Cleanup
        self.set_progress("Cleaning up...", 0.95)
        self.cleanup()
        
        self.set_progress("Complete!", 1.0)
        self.log(f"\n✅ Created {total_clips} clips in: {self.output_dir}")
    
    def download_video(self, url: str) -> tuple:
        """Download video and subtitle with progress using yt-dlp module or executable"""
        self.log("[1/4] Downloading video & subtitle...")
        
        # Check if using yt-dlp module
        use_module = YTDLP_MODULE_AVAILABLE and self.ytdlp_path == "yt_dlp_module"
        
        if use_module:
            return self._download_video_module(url)
        else:
            return self._download_video_subprocess(url)
    
    def _download_video_module(self, url: str) -> tuple:
        """Download video using yt-dlp Python module API"""
        self.log(f"  Using yt-dlp module v{yt_dlp.version.__version__}")
        
        video_info = {}
        
        # Get FFmpeg and Deno paths
        ffmpeg_path = get_ffmpeg_path()
        deno_path = get_deno_path()
        
        self.log(f"  FFmpeg path: {ffmpeg_path}")
        self.log(f"  Deno path: {deno_path}")
        
        # Setup environment with Deno in PATH
        if deno_path and Path(deno_path).exists():
            deno_dir = str(Path(deno_path).parent)
            if "PATH" in os.environ:
                os.environ["PATH"] = f"{deno_dir}{os.pathsep}{os.environ['PATH']}"
            else:
                os.environ["PATH"] = deno_dir
            self.log(f"  Deno added to PATH: {deno_dir}")
        else:
            self.log(f"  WARNING: Deno not found!")
        
        # Progress hook for yt-dlp
        def progress_hook(d):
            if self.is_cancelled():
                raise Exception("Cancelled by user")
            
            if d['status'] == 'downloading':
                percent_str = d.get('_percent_str', '0%').strip()
                # Extract numeric percent
                match = re.search(r'(\d+\.?\d*)%', percent_str)
                if match:
                    percent = float(match.group(1))
                    self.set_progress(f"Downloading video... {percent:.1f}%", 0.05 + percent / 100 * 0.2)
            elif d['status'] == 'finished':
                self.log("  Download finished, processing...")
                self.set_progress("Processing downloaded file...", 0.25)
        
        # High-quality format selector
        format_selector = "bestvideo[height>=720][height<=2160]+bestaudio/best[height>=720][height<=2160]/bestvideo+bestaudio/best"
        
        # Base yt-dlp options
        ydl_opts = {
            'format': format_selector,
            'format_sort': ['res', 'br'],
            'merge_output_format': 'mp4',
            'outtmpl': str(self.temp_dir / '%(title)s.%(ext)s'),
            'restrictfilenames': True,
            'progress_hooks': [progress_hook],
            'quiet': True,
            'no_warnings': False,
            'extract_flat': False,
        }
        
        # Only request subtitles if a real language is selected (skip for AI transcription mode)
        if self.subtitle_language and self.subtitle_language != "none":
            ydl_opts['writesubtitles'] = True
            ydl_opts['writeautomaticsub'] = True
            ydl_opts['subtitleslangs'] = [self.subtitle_language]
            ydl_opts['subtitlesformat'] = 'srt'
        else:
            self.log("  Skipping subtitle download (AI transcription mode)")
        
        # Add Deno JS runtime if available
        if deno_path and Path(deno_path).exists():
            ydl_opts['js_runtimes'] = {'deno': {'path': deno_path}}
            ydl_opts['remote_components'] = ['ejs:github']
            self.log(f"  JS runtime: deno at {deno_path}")
        else:
            self.log(f"  WARNING: Deno not found - some formats may be missing!")
        
        # Add FFmpeg location if available
        if ffmpeg_path and Path(ffmpeg_path).exists():
            ydl_opts['ffmpeg_location'] = str(Path(ffmpeg_path).parent)
            self.log(f"  FFmpeg location: {ydl_opts['ffmpeg_location']}")
            
            # Only add subtitle converter postprocessor if FFmpeg is available AND subtitles requested
            if self.subtitle_language and self.subtitle_language != "none":
                ydl_opts['postprocessors'] = [{
                    'key': 'FFmpegSubtitlesConvertor',
                    'format': 'srt',
                }]
        else:
            self.log(f"  WARNING: FFmpeg not found - subtitle conversion disabled")
        
        # Add cookies (required)
        from utils.helpers import get_app_dir
        app_dir = get_app_dir()
        cookies_locations = [
            Path("cookies.txt"),  # Current directory
            app_dir / "cookies.txt",  # App directory
        ]
        
        cookies_path = None
        for loc in cookies_locations:
            self.log(f"  Checking cookies at: {loc} - exists: {loc.exists()}")
            if loc.exists():
                cookies_path = loc
                break
        
        if not cookies_path:
            raise Exception("cookies.txt not found!\n\nPlease upload cookies.txt file from home page.")
        
        ydl_opts['cookiefile'] = str(cookies_path)
        self.log(f"  Using cookies from: {cookies_path}")
        
        # Single download attempt (no browser cookies fallback)
        last_error = None
        try:
            self.log(f"  Starting download...")
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                # First get video info
                self.log("  Fetching video info...")
                info = ydl.extract_info(url, download=False)
                
                if info:
                    video_info = {
                        "title": info.get("title", ""),
                        "description": (info.get("description", "") or "")[:2000],
                        "channel": info.get("channel", ""),
                    }
                    self.log(f"  Title: {video_info['title'][:50]}...")
                
                # Now download
                if self.subtitle_language and self.subtitle_language != "none":
                    self.log(f"  Downloading video with {self.subtitle_language} subtitle...")
                else:
                    self.log(f"  Downloading video (no subtitle, AI transcription mode)...")
                ydl.download([url])
            
            self.log(f"  ✓ Download successful!")
                
        except Exception as e:
            last_error = str(e)
            self.log(f"  ✗ Failed: {last_error[:100]}")
            
            # Provide helpful error message for common issues
            if "403" in last_error or "Forbidden" in last_error:
                raise Exception(
                    "❌ ERROR: YouTube menolak akses (HTTP 403 Forbidden)\n\n"
                    "PENYEBAB:\n"
                    "• Cookies sudah EXPIRED (biasanya 1-2 minggu)\n"
                    "• Cookies tidak lengkap atau tidak valid\n"
                    "• Browser tidak login ke YouTube saat export cookies\n\n"
                    "SOLUSI:\n"
                    "1. Buka youtube.com di browser\n"
                    "2. PASTIKAN sudah LOGIN ke akun YouTube/Google\n"
                    "3. Export cookies BARU menggunakan extension:\n"
                    "   - Chrome/Edge: 'Get cookies.txt LOCALLY'\n"
                    "   - Firefox: 'cookies.txt'\n"
                    "4. Upload cookies.txt yang baru di halaman Home\n\n"
                    "📖 Lihat COOKIES.md untuk panduan lengkap"
                )
            elif "downloaded file is empty" in last_error.lower() or "file is empty" in last_error.lower():
                raise Exception(
                    "❌ ERROR: File video kosong (0 bytes)\n\n"
                    "PENYEBAB:\n"
                    "• YouTube mendeteksi aktivitas BOT\n"
                    "• Cookies tidak cukup kuat untuk akses video content\n"
                    "• Video mungkin memiliki proteksi khusus\n\n"
                    "SOLUSI:\n"
                    "1. Buka browser INCOGNITO/PRIVATE mode\n"
                    "2. Buka youtube.com dan LOGIN ke akun Google\n"
                    "3. Tonton 2-3 video LENGKAP (bukan skip)\n"
                    "4. Buka video yang ingin di-download, tonton sebentar\n"
                    "5. Export cookies BARU dengan extension:\n"
                    "   - Chrome/Edge: 'Get cookies.txt LOCALLY'\n"
                    "   - Firefox: 'cookies.txt'\n"
                    "6. Upload cookies.txt yang baru\n\n"
                    "💡 TIP: Gunakan akun yang aktif menonton YouTube\n"
                    "📖 Lihat COOKIES.md untuk panduan lengkap"
                )
            elif "Sign in to confirm" in last_error or "bot" in last_error.lower():
                raise Exception(
                    "❌ ERROR: YouTube meminta verifikasi bot\n\n"
                    "PENYEBAB:\n"
                    "• Cookies sudah tidak valid\n"
                    "• YouTube mendeteksi aktivitas mencurigakan\n\n"
                    "SOLUSI:\n"
                    "1. Buka youtube.com di browser INCOGNITO/PRIVATE\n"
                    "2. Login ke akun YouTube/Google\n"
                    "3. Tonton 1-2 video untuk 'warm up' akun\n"
                    "4. Export cookies baru\n"
                    "5. Upload cookies.txt yang baru\n\n"
                    "📖 Lihat COOKIES.md untuk panduan lengkap"
                )
            else:
                raise Exception(f"Download failed!\n\n{last_error}")
        
        # Find downloaded video file (uses original title as filename)
        video_files = sorted(self.temp_dir.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not video_files:
            video_files = sorted(
                [f for f in self.temp_dir.iterdir() if f.suffix in ('.mp4', '.mkv', '.webm')],
                key=lambda p: p.stat().st_mtime, reverse=True
            )
        if not video_files:
            raise Exception("Downloaded video file not found!")
        video_path = video_files[0]
        self.log(f"  Video saved as: {video_path.name}")
        
        # Find subtitle file (any .srt in temp_dir)
        srt_path = None
        available_subs = list(self.temp_dir.glob("*.srt"))
        if available_subs:
            srt_path = available_subs[0]
            self.log(f"  Subtitle saved as: {srt_path.name}")
        else:
            self.log(f"  ✗ No subtitle found for language: {self.subtitle_language}")
        
        return str(video_path), str(srt_path) if srt_path else None, video_info
    
    def _download_video_subprocess(self, url: str) -> tuple:
        """Download video using yt-dlp subprocess (fallback)"""
        # Validate yt-dlp is available
        try:
            version_check = subprocess.run(
                [self.ytdlp_path, "--version"],
                capture_output=True,
                text=True,
                creationflags=SUBPROCESS_FLAGS,
                timeout=5
            )
            if version_check.returncode != 0:
                raise Exception(f"yt-dlp not working properly. Path: {self.ytdlp_path}")
            self.log(f"  Using yt-dlp version: {version_check.stdout.strip()}")
        except FileNotFoundError:
            raise Exception(f"yt-dlp not found at: {self.ytdlp_path}\n\nPlease install yt-dlp or check the path in settings.")
        except subprocess.TimeoutExpired:
            raise Exception(f"yt-dlp not responding. Path: {self.ytdlp_path}")
        except Exception as e:
            raise Exception(f"Failed to validate yt-dlp: {str(e)}")
        
        base_args = []
        try:
            help_result = subprocess.run(
                [self.ytdlp_path, "--help"],
                capture_output=True,
                text=True,
                creationflags=SUBPROCESS_FLAGS,
                timeout=5
            )
            if help_result.returncode == 0:
                help_text = help_result.stdout
                if "--no-impersonate" in help_text:
                    pass  # impersonation now REQUIRED by YouTube (2026) — was blocking 403
        except Exception:
            pass
        
        # Get video metadata
        self.log("  Fetching video info...")
        meta_cmd = [self.ytdlp_path, "--dump-json", "--no-download", *base_args, url]
        
        result = subprocess.run(
            meta_cmd, 
            capture_output=True, 
            text=True,
            creationflags=SUBPROCESS_FLAGS
        )
        video_info = {}
        
        if result.returncode == 0:
            try:
                yt_data = json.loads(result.stdout)
                video_info = {
                    "title": yt_data.get("title", ""),
                    "description": yt_data.get("description", "")[:2000],
                    "channel": yt_data.get("channel", ""),
                }
                self.log(f"  Title: {video_info['title'][:50]}...")
            except json.JSONDecodeError:
                self.log("  Warning: Could not parse metadata")
        
        # Download video + subtitle with progress
        if self.subtitle_language and self.subtitle_language != "none":
            self.log(f"  Downloading video with {self.subtitle_language} subtitle...")
        else:
            self.log(f"  Downloading video (no subtitle, AI transcription mode)...")
        
        # Try multiple download strategies (fallback on failure)
        download_strategies = [
            {
                "name": "Browser cookies (Chrome)",
                "extra_args": ["--cookies-from-browser", "chrome"]
            },
            {
                "name": "Browser cookies (Edge)",
                "extra_args": ["--cookies-from-browser", "edge"]
            },
            {
                "name": "Simple format (no auth)",
                "extra_args": []
            }
        ]
        
        # High-quality format selector (prioritize 720p+ with fallback)
        format_selector = "bestvideo[height>=720][height<=2160]+bestaudio/best[height>=720][height<=2160]/bestvideo+bestaudio/best"
        
        last_error = None
        for strategy in download_strategies:
            if self.is_cancelled():
                raise Exception("Cancelled by user")
            
            self.log(f"  Trying: {strategy['name']}...")
            
            cmd = [
                self.ytdlp_path,
                "-f", format_selector,
                "--format-sort", "res,br",
                *base_args,
                *strategy["extra_args"],
            ]
            
            # Only request subtitles if a real language is selected
            if self.subtitle_language and self.subtitle_language != "none":
                cmd.extend([
                    "--write-sub", "--write-auto-sub",
                    "--sub-lang", self.subtitle_language,
                    "--convert-subs", "srt",
                ])
            
            cmd.extend([
                "--merge-output-format", "mp4",
                "--newline",
                "--restrict-filenames",
                "-o", str(self.temp_dir / "%(title)s.%(ext)s"),
                url
            ])
            
            # Run with realtime progress output
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=SUBPROCESS_FLAGS
            )
            
            last_progress = ""
            output_lines = []
            
            while True:
                if self.is_cancelled():
                    process.terminate()
                    process.wait()
                    raise Exception("Cancelled by user")
                
                line = process.stdout.readline()
                if not line and process.poll() is not None:
                    break
                
                line = line.strip()
                output_lines.append(line)
                
                if not line:
                    continue
                    
                # Parse download progress
                if "[download]" in line and "%" in line:
                    match = re.search(r'(\d+\.?\d*)%', line)
                    if match:
                        percent = match.group(1)
                        progress_text = f"  Downloading: {percent}%"
                        if progress_text != last_progress:
                            self.set_progress(f"Downloading video... {percent}%", 0.05 + float(percent) / 100 * 0.2)
                            last_progress = progress_text
                elif "[Merger]" in line or "Merging" in line:
                    self.log("  Merging video & audio...")
                    self.set_progress("Merging video & audio...", 0.25)
            
            # Check if successful
            if process.returncode == 0:
                self.log(f"  ✓ Download successful using: {strategy['name']}")
                break
            else:
                # Capture error for logging
                stderr_output = process.stderr.read() if process.stderr else ""
                error_lines = []
                
                for line in output_lines + stderr_output.split('\n'):
                    line = line.strip()
                    if line and ('ERROR' in line or 'error' in line):
                        error_lines.append(line)
                
                last_error = '\n'.join(error_lines[-5:]) if error_lines else f"Return code {process.returncode}"
                self.log(f"  ✗ Failed: {last_error.split(chr(10))[0][:80]}")  # First line only
                
                # Continue to next strategy
                continue
        else:
            # All strategies failed - provide helpful error message
            if last_error and ("403" in last_error or "Forbidden" in last_error):
                raise Exception(
                    "❌ ERROR: YouTube menolak akses (HTTP 403 Forbidden)\n\n"
                    "PENYEBAB:\n"
                    "• Cookies sudah EXPIRED (biasanya 1-2 minggu)\n"
                    "• Cookies tidak lengkap atau tidak valid\n"
                    "• Browser tidak login ke YouTube saat export cookies\n\n"
                    "SOLUSI:\n"
                    "1. Buka youtube.com di browser\n"
                    "2. PASTIKAN sudah LOGIN ke akun YouTube/Google\n"
                    "3. Export cookies BARU menggunakan extension:\n"
                    "   - Chrome/Edge: 'Get cookies.txt LOCALLY'\n"
                    "   - Firefox: 'cookies.txt'\n"
                    "4. Upload cookies.txt yang baru di halaman Home\n\n"
                    "📖 Lihat COOKIES.md untuk panduan lengkap\n\n"
                    f"Detail error:\n{last_error}"
                )
            elif last_error and ("downloaded file is empty" in last_error.lower() or "file is empty" in last_error.lower()):
                raise Exception(
                    "❌ ERROR: File video kosong (0 bytes)\n\n"
                    "PENYEBAB:\n"
                    "• YouTube mendeteksi aktivitas BOT\n"
                    "• Cookies tidak cukup kuat untuk akses video content\n"
                    "• Video mungkin memiliki proteksi khusus\n\n"
                    "SOLUSI:\n"
                    "1. Buka browser INCOGNITO/PRIVATE mode\n"
                    "2. Buka youtube.com dan LOGIN ke akun Google\n"
                    "3. Tonton 2-3 video LENGKAP (bukan skip)\n"
                    "4. Buka video yang ingin di-download, tonton sebentar\n"
                    "5. Export cookies BARU dengan extension:\n"
                    "   - Chrome/Edge: 'Get cookies.txt LOCALLY'\n"
                    "   - Firefox: 'cookies.txt'\n"
                    "6. Upload cookies.txt yang baru\n\n"
                    "💡 TIP: Gunakan akun yang aktif menonton YouTube\n"
                    "📖 Lihat COOKIES.md untuk panduan lengkap\n\n"
                    f"Detail error:\n{last_error}"
                )
            elif last_error and ("Sign in to confirm" in last_error or "bot" in last_error.lower()):
                raise Exception(
                    "❌ ERROR: YouTube meminta verifikasi bot\n\n"
                    "PENYEBAB:\n"
                    "• Cookies sudah tidak valid\n"
                    "• YouTube mendeteksi aktivitas mencurigakan\n\n"
                    "SOLUSI:\n"
                    "1. Buka youtube.com di browser INCOGNITO/PRIVATE\n"
                    "2. Login ke akun YouTube/Google\n"
                    "3. Tonton 1-2 video untuk 'warm up' akun\n"
                    "4. Export cookies baru\n"
                    "5. Upload cookies.txt yang baru\n\n"
                    "📖 Lihat COOKIES.md untuk panduan lengkap\n\n"
                    f"Detail error:\n{last_error}"
                )
            else:
                raise Exception(f"Download failed after trying all methods!\n\nLast error:\n{last_error}")
        
        # Find downloaded video file (uses original title as filename)
        video_files = sorted(self.temp_dir.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not video_files:
            video_files = sorted(
                [f for f in self.temp_dir.iterdir() if f.suffix in ('.mp4', '.mkv', '.webm')],
                key=lambda p: p.stat().st_mtime, reverse=True
            )
        if not video_files:
            raise Exception("Downloaded video file not found!")
        video_path = video_files[0]
        self.log(f"  Video saved as: {video_path.name}")
        
        # Find subtitle file (any .srt in temp_dir)
        srt_path = None
        available_subs = list(self.temp_dir.glob("*.srt"))
        if available_subs:
            srt_path = available_subs[0]
            self.log(f"  Subtitle saved as: {srt_path.name}")
        else:
            self.log(f"  ✗ No subtitle found for language: {self.subtitle_language}")
        
        return str(video_path), str(srt_path) if srt_path else None, video_info

    @staticmethod
    def get_available_subtitles(url: str, ytdlp_path: str = "yt-dlp", cookies_path: str = None) -> dict:
        """Get list of available subtitles for a YouTube video
        
        Args:
            url: YouTube video URL
            ytdlp_path: Path to yt-dlp executable or "yt_dlp_module" for module
            cookies_path: Path to cookies.txt file (required)
        
        Returns:
            dict with keys:
                - 'subtitles': list of manual subtitle languages
                - 'automatic_captions': list of auto-generated subtitle languages
                - 'error': error message if failed
        """
        # Language name mapping (common ones)
        lang_names = {
            "en": "English",
            "id": "Indonesian",
            "es": "Spanish",
            "fr": "French",
            "de": "German",
            "pt": "Portuguese",
            "ru": "Russian",
            "ja": "Japanese",
            "ko": "Korean",
            "zh": "Chinese",
            "ar": "Arabic",
            "hi": "Hindi",
            "it": "Italian",
            "nl": "Dutch",
            "pl": "Polish",
            "tr": "Turkish",
            "vi": "Vietnamese",
            "th": "Thai",
        }
        
        # Check if using yt-dlp module
        use_module = YTDLP_MODULE_AVAILABLE and ytdlp_path == "yt_dlp_module"
        
        if use_module:
            return AutoClipperCore._get_subtitles_module(url, cookies_path, lang_names)
        else:
            return AutoClipperCore._get_subtitles_subprocess(url, ytdlp_path, cookies_path, lang_names)
    
    @staticmethod
    def _get_subtitles_module(url: str, cookies_path: str, lang_names: dict) -> dict:
        """Get subtitles using yt-dlp Python module API"""
        try:
            # Check if cookies.txt exists
            if not cookies_path or not Path(cookies_path).exists():
                return {
                    "error": "cookies.txt not found. Please upload cookies.txt file.",
                    "subtitles": [],
                    "automatic_captions": []
                }
            
            # Validate cookies file has YouTube auth cookies
            # Check both plain cookies (SID, HSID, etc.) and __Secure- prefixed variants
            # Modern browsers/extensions often export only __Secure- versions
            required_cookies = ['SID', 'HSID', 'SSID', 'APISID', 'SAPISID', 'LOGIN_INFO']
            secure_prefixes = ['__Secure-1P', '__Secure-3P']
            found_cookies = []
            try:
                with open(cookies_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    for cookie in required_cookies:
                        # Check plain cookie name (tab-separated format)
                        if f"\t{cookie}\t" in content or content.endswith(f"\t{cookie}"):
                            found_cookies.append(cookie)
                        else:
                            # Check __Secure- prefixed variants (e.g. __Secure-3PSID)
                            for prefix in secure_prefixes:
                                secure_name = f"{prefix}{cookie}"
                                if f"\t{secure_name}\t" in content or content.endswith(f"\t{secure_name}"):
                                    found_cookies.append(secure_name)
                                    break
                
                if not found_cookies:
                    debug_log(f"Cookies file missing required auth cookies. Found: {found_cookies}")
                    return {
                        "error": "Invalid cookies.txt - missing YouTube authentication cookies.\n\n"
                                 "Please export fresh cookies from your browser while logged into YouTube.\n\n"
                                 "Required cookies: SID, HSID, SSID, APISID, SAPISID, LOGIN_INFO\n\n"
                                 "Use a browser extension like 'Get cookies.txt LOCALLY' to export.",
                        "subtitles": [],
                        "automatic_captions": []
                    }
                debug_log(f"Found auth cookies: {found_cookies}")
            except Exception as e:
                debug_log(f"Error reading cookies file: {e}")
            
            debug_log(f"Using yt-dlp module v{yt_dlp.version.__version__}")
            debug_log(f"Cookies path: {cookies_path} (exists: {Path(cookies_path).exists()})")
            
            # Setup Deno in PATH if available
            deno_path = get_deno_path()
            ffmpeg_path = get_ffmpeg_path()
            
            if deno_path and Path(deno_path).exists():
                deno_dir = str(Path(deno_path).parent)
                if "PATH" in os.environ:
                    if deno_dir not in os.environ["PATH"]:
                        os.environ["PATH"] = f"{deno_dir}{os.pathsep}{os.environ['PATH']}"
                else:
                    os.environ["PATH"] = deno_dir
                debug_log(f"Deno path added: {deno_dir}")
            
            # yt-dlp options for fetching info only
            # NOTE: Don't use player_client=android with cookies - it bypasses cookie auth
            ydl_opts = {
                'skip_download': True,
                'quiet': False,  # Show warnings for debugging
                'no_warnings': False,
                'cookiefile': str(cookies_path),  # Ensure string path
            }
            
            # Add Deno JS runtime if available
            if deno_path and Path(deno_path).exists():
                ydl_opts['js_runtimes'] = {'deno': {'path': deno_path}}
                ydl_opts['remote_components'] = ['ejs:github']
                debug_log(f"JS runtime: deno at {deno_path}")
            
            # Add FFmpeg location if available
            if ffmpeg_path and Path(ffmpeg_path).exists():
                ydl_opts['ffmpeg_location'] = str(Path(ffmpeg_path).parent)
                debug_log(f"FFmpeg location: {ydl_opts['ffmpeg_location']}")
            
            debug_log(f"yt-dlp opts: cookiefile={ydl_opts['cookiefile']}")
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                video_data = ydl.extract_info(url, download=False)
            
            if not video_data:
                return {"error": "Failed to fetch video info", "subtitles": [], "automatic_captions": []}
            
            # Extract subtitles (exclude live_chat)
            subtitles = []
            auto_captions = []
            
            # Get manual subtitles
            if "subtitles" in video_data and video_data["subtitles"]:
                for lang_code in video_data["subtitles"].keys():
                    if "live_chat" in lang_code:
                        continue
                    lang_name = lang_names.get(lang_code, lang_code.upper())
                    subtitles.append({"code": lang_code, "name": lang_name})
            
            # Get automatic captions
            if "automatic_captions" in video_data and video_data["automatic_captions"]:
                for lang_code in video_data["automatic_captions"].keys():
                    if "live_chat" in lang_code:
                        continue
                    lang_name = lang_names.get(lang_code, lang_code.upper())
                    auto_captions.append({"code": lang_code, "name": lang_name})
            
            return {
                "subtitles": subtitles,
                "automatic_captions": auto_captions,
                "error": None
            }
            
        except Exception as e:
            debug_log(f"yt-dlp module error: {e}")
            return {"error": str(e), "subtitles": [], "automatic_captions": []}
    
    @staticmethod
    def _get_subtitles_subprocess(url: str, ytdlp_path: str, cookies_path: str, lang_names: dict) -> dict:
        """Get subtitles using yt-dlp subprocess (fallback)"""
        try:
            # Check if cookies.txt exists
            if not cookies_path or not Path(cookies_path).exists():
                return {
                    "error": "cookies.txt not found. Please upload cookies.txt file.",
                    "subtitles": [],
                    "automatic_captions": []
                }
            
            # Setup environment with Deno path if available
            env = os.environ.copy()
            deno_path = get_deno_path()
            if deno_path:
                deno_dir = str(Path(deno_path).parent)
                if "PATH" in env:
                    env["PATH"] = f"{deno_dir}{os.pathsep}{env['PATH']}"
                else:
                    env["PATH"] = deno_dir
                debug_log(f"Deno found at: {deno_path}")
            else:
                debug_log("Deno not found - remote-components may not work")
            
            # Use --dump-json to get structured data
            # NOTE: Don't use player_client=android with cookies - it bypasses cookie auth
            cmd = [ytdlp_path, "--dump-json", "--skip-download", 
                   "--cookies", cookies_path]
            
            # Check for remote-components support (requires Deno)
            try:
                help_result = subprocess.run(
                    [ytdlp_path, "--help"],
                    capture_output=True,
                    text=True,
                    creationflags=SUBPROCESS_FLAGS,
                    timeout=5
                )
                if help_result.returncode == 0:
                    help_text = help_result.stdout
                    
                    # remote-components only needed for video download, not subtitle info
                    # (skip to prevent timeout on GitHub fetch)
                    # if "--remote-components" in help_text and deno_path:
                    #     cmd.extend(["--remote-components", "ejs:github"])
                    #     debug_log("Added --remote-components ejs:github")
                    
                    # impersonation now REQUIRED by YouTube (2026) — was blocking 403
                    if "--no-impersonate" in help_text:
                        pass
                        debug_log("Skipping --no-impersonate — impersonation now required")
            except Exception as e:
                debug_log(f"Error checking yt-dlp features: {e}")
            
            # Add URL at the end
            cmd.append(url)
            
            # Log command for debugging
            debug_log(f"Running command: {' '.join(cmd)}")
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                creationflags=SUBPROCESS_FLAGS,
                env=env,  # Use modified environment with Deno path
                timeout=60  # Timeout increased for large format data
            )
            
            if result.returncode != 0:
                # Log stderr for debugging
                error_msg = result.stderr.strip() if result.stderr else "Unknown error"
                debug_log(f"yt-dlp stderr: {error_msg}")
                return {"error": f"Failed to fetch video info: {error_msg[:100]}", "subtitles": [], "automatic_captions": []}
            
            # Parse JSON output
            video_data = json.loads(result.stdout)
            
            # Extract subtitles (exclude live_chat)
            subtitles = []
            auto_captions = []
            
            # Get manual subtitles
            if "subtitles" in video_data and video_data["subtitles"]:
                for lang_code in video_data["subtitles"].keys():
                    if "live_chat" in lang_code:
                        continue
                    lang_name = lang_names.get(lang_code, lang_code.upper())
                    subtitles.append({"code": lang_code, "name": lang_name})
            
            # Get automatic captions
            if "automatic_captions" in video_data and video_data["automatic_captions"]:
                for lang_code in video_data["automatic_captions"].keys():
                    if "live_chat" in lang_code:
                        continue
                    lang_name = lang_names.get(lang_code, lang_code.upper())
                    auto_captions.append({"code": lang_code, "name": lang_name})
            
            return {
                "subtitles": subtitles,
                "automatic_captions": auto_captions,
                "error": None
            }
            
        except subprocess.TimeoutExpired:
            return {"error": "Timeout fetching subtitles", "subtitles": [], "automatic_captions": []}
        except json.JSONDecodeError:
            return {"error": "Failed to parse video data", "subtitles": [], "automatic_captions": []}
        except Exception as e:
            return {"error": str(e), "subtitles": [], "automatic_captions": []}
    
    def parse_srt(self, srt_path: str) -> str:
        """Parse SRT to text with timestamps"""
        with open(srt_path, "r", encoding="utf-8") as f:
            content = f.read()
        
        pattern = r"(\d+)\n(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})\n(.*?)(?=\n\n|\Z)"
        matches = re.findall(pattern, content, re.DOTALL)
        
        lines = []
        for idx, start, end, text in matches:
            clean_text = text.replace("\n", " ").strip()
            lines.append(f"[{start} - {end}] {clean_text}")
        
        return "\n".join(lines)
    
    def extract_transcript_for_highlight(self, srt_path: str, highlight: dict) -> str:
        """Extract subtitle text within a highlight's time range.
        
        Args:
            srt_path: Path to SRT file
            highlight: Dict with start_time and end_time keys
            
        Returns:
            str: Concatenated subtitle text within the time range
        """
        with open(srt_path, "r", encoding="utf-8") as f:
            content = f.read()
        
        pattern = r"(\d+)\n(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})\n(.*?)(?=\n\n|\Z)"
        matches = re.findall(pattern, content, re.DOTALL)
        
        start_sec = self.parse_timestamp(highlight["start_time"])
        end_sec = self.parse_timestamp(highlight["end_time"])
        
        lines = []
        for idx, start, end, text in matches:
            sub_start = self.parse_timestamp(start)
            sub_end = self.parse_timestamp(end)
            
            # Include subtitle if it overlaps with highlight range
            if sub_end >= start_sec and sub_start <= end_sec:
                clean_text = text.replace("\n", " ").strip()
                if clean_text:
                    lines.append(clean_text)
        
        return " ".join(lines)
    
    def download_subtitle_only(self, url: str) -> tuple:
        """Download only subtitle (no video) using yt-dlp.
        
        Returns:
            tuple: (srt_path, video_info) where srt_path is str or None
        """
        self.log("[1/2] Downloading subtitle only...")
        
        use_module = YTDLP_MODULE_AVAILABLE and self.ytdlp_path == "yt_dlp_module"
        
        if use_module:
            return self._download_subtitle_only_module(url)
        else:
            return self._download_subtitle_only_subprocess(url)
    
    def _download_subtitle_only_module(self, url: str) -> tuple:
        """Download subtitle only using yt-dlp Python module API"""
        self.log(f"  Using yt-dlp module v{yt_dlp.version.__version__}")
        
        video_info = {}
        
        # Get Deno path
        deno_path = get_deno_path()
        ffmpeg_path = get_ffmpeg_path()
        
        # Setup environment with Deno in PATH
        if deno_path and Path(deno_path).exists():
            deno_dir = str(Path(deno_path).parent)
            if "PATH" in os.environ:
                os.environ["PATH"] = f"{deno_dir}{os.pathsep}{os.environ['PATH']}"
            else:
                os.environ["PATH"] = deno_dir
        
        # yt-dlp options: skip video download, only get subtitle
        ydl_opts = {
            'skip_download': True,
            'writesubtitles': True,
            'writeautomaticsub': True,
            'subtitleslangs': [self.subtitle_language],
            'subtitlesformat': 'srt',
            'outtmpl': str(self.temp_dir / 'source.%(ext)s'),
            'quiet': True,
            'no_warnings': False,
        }
        
        # Add Deno JS runtime if available
        if deno_path and Path(deno_path).exists():
            ydl_opts['js_runtimes'] = {'deno': {'path': deno_path}}
            ydl_opts['remote_components'] = ['ejs:github']
        
        # Add FFmpeg location for subtitle conversion
        if ffmpeg_path and Path(ffmpeg_path).exists():
            ydl_opts['ffmpeg_location'] = str(Path(ffmpeg_path).parent)
            ydl_opts['postprocessors'] = [{
                'key': 'FFmpegSubtitlesConvertor',
                'format': 'srt',
            }]
        
        # Add cookies
        from utils.helpers import get_app_dir
        app_dir = get_app_dir()
        cookies_locations = [
            Path("cookies.txt"),
            app_dir / "cookies.txt",
        ]
        
        cookies_path = None
        for loc in cookies_locations:
            if loc.exists():
                cookies_path = loc
                break
        
        if not cookies_path:
            raise Exception("cookies.txt not found!\n\nPlease upload cookies.txt file from home page.")
        
        ydl_opts['cookiefile'] = str(cookies_path)
        
        try:
            self.log(f"  Downloading {self.subtitle_language} subtitle...")
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                # Get video info + download subtitle
                info = ydl.extract_info(url, download=True)
                
                if info:
                    video_info = {
                        "title": info.get("title", ""),
                        "description": (info.get("description", "") or "")[:2000],
                        "channel": info.get("channel", ""),
                    }
                    self.log(f"  Title: {video_info['title'][:50]}...")
            
            self.log(f"  ✓ Subtitle download complete!")
            
        except Exception as e:
            last_error = str(e)
            self.log(f"  ✗ Failed: {last_error[:100]}")
            
            if "403" in last_error or "Forbidden" in last_error:
                raise Exception(
                    "❌ ERROR: YouTube menolak akses (HTTP 403 Forbidden)\n\n"
                    "Cookies sudah EXPIRED. Silakan export cookies baru.\n\n"
                    "📖 Lihat COOKIES.md untuk panduan lengkap"
                )
            else:
                raise Exception(f"Subtitle download failed!\n\n{last_error}")
        
        # Find downloaded subtitle file
        srt_path = self.temp_dir / f"source.{self.subtitle_language}.srt"
        
        if not srt_path.exists():
            available_subs = list(self.temp_dir.glob("source.*.srt"))
            if available_subs:
                srt_path = available_subs[0]
                detected_lang = srt_path.stem.split('.')[-1]
                self.log(f"  ⚠ {self.subtitle_language} subtitle not found, using {detected_lang} instead")
            else:
                srt_path = None
                self.log(f"  ✗ No subtitle found for language: {self.subtitle_language}")
        
        return str(srt_path) if srt_path else None, video_info
    
    def _download_subtitle_only_subprocess(self, url: str) -> tuple:
        """Download subtitle only using yt-dlp subprocess (fallback)"""
        # Validate yt-dlp
        try:
            version_check = subprocess.run(
                [self.ytdlp_path, "--version"],
                capture_output=True, text=True,
                creationflags=SUBPROCESS_FLAGS, timeout=5
            )
            if version_check.returncode != 0:
                raise Exception(f"yt-dlp not working properly. Path: {self.ytdlp_path}")
            self.log(f"  Using yt-dlp version: {version_check.stdout.strip()}")
        except FileNotFoundError:
            raise Exception(f"yt-dlp not found at: {self.ytdlp_path}")
        
        # Get video metadata first
        self.log("  Fetching video info...")
        meta_cmd = [self.ytdlp_path, "--dump-json", "--no-download", url]
        
        # Add cookies
        from utils.helpers import get_app_dir
        app_dir = get_app_dir()
        cookies_path = None
        for loc in [Path("cookies.txt"), app_dir / "cookies.txt"]:
            if loc.exists():
                cookies_path = str(loc)
                break
        
        if cookies_path:
            meta_cmd.extend(["--cookies", cookies_path])
        
        result = subprocess.run(
            meta_cmd, capture_output=True, text=True,
            creationflags=SUBPROCESS_FLAGS, timeout=30
        )
        
        video_info = {}
        if result.returncode == 0:
            try:
                yt_data = json.loads(result.stdout)
                video_info = {
                    "title": yt_data.get("title", ""),
                    "description": yt_data.get("description", "")[:2000],
                    "channel": yt_data.get("channel", ""),
                }
                self.log(f"  Title: {video_info['title'][:50]}...")
            except json.JSONDecodeError:
                self.log("  Warning: Could not parse metadata")
        
        # Download subtitle only
        self.log(f"  Downloading {self.subtitle_language} subtitle...")
        cmd = [
            self.ytdlp_path,
            "--skip-download",
            "--write-sub", "--write-auto-sub",
            "--sub-lang", self.subtitle_language,
            "--convert-subs", "srt",
            "-o", str(self.temp_dir / "source.%(ext)s"),
        ]
        
        if cookies_path:
            cmd.extend(["--cookies", cookies_path])
        
        cmd.append(url)
        
        result = subprocess.run(
            cmd, capture_output=True, text=True,
            creationflags=SUBPROCESS_FLAGS, timeout=30
        )
        
        if result.returncode != 0:
            error_msg = result.stderr.strip() if result.stderr else "Unknown error"
            self.log(f"  ✗ Failed: {error_msg[:100]}")
            raise Exception(f"Subtitle download failed!\n\n{error_msg}")
        
        self.log(f"  ✓ Subtitle download complete!")
        
        # Find downloaded subtitle file
        srt_path = self.temp_dir / f"source.{self.subtitle_language}.srt"
        
        if not srt_path.exists():
            available_subs = list(self.temp_dir.glob("source.*.srt"))
            if available_subs:
                srt_path = available_subs[0]
                detected_lang = srt_path.stem.split('.')[-1]
                self.log(f"  ⚠ {self.subtitle_language} subtitle not found, using {detected_lang} instead")
            else:
                srt_path = None
                self.log(f"  ✗ No subtitle found for language: {self.subtitle_language}")
        
        return str(srt_path) if srt_path else None, video_info
    
    def _probe_duration(self, path: str) -> float:
        """Probe the duration (seconds) of a media file via ffprobe/ffmpeg. Returns 0 on failure."""
        try:
            result = subprocess.run(
                [self.ffmpeg_path, "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1", path],
                capture_output=True, text=True, timeout=60, creationflags=SUBPROCESS_FLAGS
            )
            out = (result.stdout or "").strip()
            return float(out) if out else 0.0
        except Exception as e:
            self.log(f"  Warning: could not probe duration: {e}")
            return 0.0

    def download_video_section(self, url: str, start_time: str, end_time: str, output_path: str,
                                base_progress: float = 0.0, progress_range: float = 1.0) -> str:
        """Download a specific section of a video using yt-dlp --download-sections.
        
        Downloads with retry + duration verification so a network-interrupted
        (truncated) download never silently produces a short clip.
        
        Args:
            url: YouTube video URL
            start_time: Start timestamp (HH:MM:SS,mmm or HH:MM:SS.mmm)
            end_time: End timestamp (HH:MM:SS,mmm or HH:MM:SS.mmm)
            output_path: Path to save the downloaded section
            base_progress: Overall progress value at start of this section download
            progress_range: How much overall progress this section download spans
            
        Returns:
            str: Path to downloaded video file
        """
        # Normalize timestamps (replace comma with dot for yt-dlp)
        start_clean = start_time.replace(",", ".")
        end_clean = end_time.replace(",", ".")
        expected_seconds = self.parse_timestamp(end_clean) - self.parse_timestamp(start_clean)

        use_module = YTDLP_MODULE_AVAILABLE and self.ytdlp_path == "yt_dlp_module"

        last_error = None
        # Allow one retry: truncated sections usually recover on a second attempt.
        for attempt in (1, 2):
            try:
                if use_module:
                    path = self._download_section_module(url, start_clean, end_clean, output_path,
                                                         base_progress=base_progress, progress_range=progress_range)
                else:
                    path = self._download_section_subprocess(url, start_clean, end_clean, output_path,
                                                             base_progress=base_progress, progress_range=progress_range)
            except Exception as e:
                last_error = e
                self.log(f"  ✗ Attempt {attempt}/2 failed: {str(e)[:150]}")
                if attempt == 2:
                    raise
                continue

            # Verify the section is not truncated before returning it.
            actual = self._probe_duration(path)
            if expected_seconds > 0 and actual > 0 and actual < expected_seconds * 0.85:
                self.log(f"  ⚠ Truncated section: got {actual:.1f}s, expected ~{expected_seconds:.1f}s (attempt {attempt}/2)")
                try:
                    os.remove(path)
                except Exception:
                    pass
                last_error = Exception(
                    f"Truncated download ({actual:.1f}s < expected ~{expected_seconds:.1f}s)"
                )
                if attempt == 2:
                    raise Exception(
                        f"Video section download is truncated after retry: got {actual:.1f}s, "
                        f"expected ~{expected_seconds:.1f}s.\n"
                        "The download was likely interrupted (slow/throttled connection). "
                        "Please check your connection and try again."
                    )
                continue

            if actual > 0:
                self.log(f"  ✓ Section verified: {actual:.1f}s (expected ~{expected_seconds:.1f}s)")
            return path

        raise last_error if last_error else Exception("Failed to download video section")
    
    def _download_section_module(self, url: str, start_time: str, end_time: str, output_path: str,
                                  base_progress: float = 0.0, progress_range: float = 1.0) -> str:
        """Download video section using yt-dlp Python module"""
        self.log(f"  Downloading section {start_time} → {end_time}...")
        
        # Get paths
        ffmpeg_path = get_ffmpeg_path()
        deno_path = get_deno_path()
        
        # Setup Deno in PATH
        if deno_path and Path(deno_path).exists():
            deno_dir = str(Path(deno_path).parent)
            if "PATH" in os.environ:
                if deno_dir not in os.environ["PATH"]:
                    os.environ["PATH"] = f"{deno_dir}{os.pathsep}{os.environ['PATH']}"
            else:
                os.environ["PATH"] = deno_dir
        
        # Progress hook
        def progress_hook(d):
            if self.is_cancelled():
                raise Exception("Cancelled by user")
            
            if d['status'] == 'downloading':
                percent_str = d.get('_percent_str', '0%').strip()
                match = re.search(r'(\d+\.?\d*)%', percent_str)
                if match:
                    percent = float(match.group(1))
                    overall = base_progress + progress_range * percent / 100.0
                    self.set_progress(f"Downloading video section... {percent:.1f}%", overall)
            elif d['status'] == 'finished':
                overall = base_progress + progress_range * 1.0
                self.set_progress(f"Download finished, processing...", overall)
        
        # Format selector
        format_selector = "bestvideo[height>=720][height<=2160]+bestaudio/best[height>=720][height<=2160]/bestvideo+bestaudio/best"
        
        ydl_opts = {
            'format': format_selector,
            'format_sort': ['res', 'br'],
            'merge_output_format': 'mp4',
            'outtmpl': output_path,
            'progress_hooks': [progress_hook],
            'quiet': True,
            'no_warnings': False,
            'download_ranges': yt_dlp.utils.download_range_func(None, [(
                self.parse_timestamp(start_time),
                self.parse_timestamp(end_time)
            )]),
            # NOTE: force_keyframes_at_cuts removed. When enabled, yt-dlp pipes the
            # REMOTE stream straight into ffmpeg for a real-time AV1/VP9 -> H.264
            # re-encode. On a throttled connection ffmpeg hits EOF early and writes
            # a valid-but-short mp4, producing clips that are far shorter than
            # expected. Without it, yt-dlp downloads the section fragments to disk
            # first (retry-friendly) and only snaps cut edges to keyframes.
        }
        
        # Add Deno JS runtime
        if deno_path and Path(deno_path).exists():
            ydl_opts['js_runtimes'] = {'deno': {'path': deno_path}}
            ydl_opts['remote_components'] = ['ejs:github']
        
        # Add FFmpeg location
        if ffmpeg_path and Path(ffmpeg_path).exists():
            ydl_opts['ffmpeg_location'] = str(Path(ffmpeg_path).parent)
        
        # Add cookies
        from utils.helpers import get_app_dir
        app_dir = get_app_dir()
        cookies_path = None
        for loc in [Path("cookies.txt"), app_dir / "cookies.txt"]:
            if loc.exists():
                cookies_path = loc
                break
        
        if not cookies_path:
            raise Exception("cookies.txt not found!")
        
        ydl_opts['cookiefile'] = str(cookies_path)
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
            
            self.log(f"  ✓ Section downloaded!")
            
        except Exception as e:
            last_error = str(e)
            self.log(f"  ✗ Section download failed: {last_error[:100]}")
            raise Exception(f"Failed to download video section!\n\n{last_error}")
        
        # Find the actual output file (yt-dlp may add extension)
        output_dir = Path(output_path).parent
        output_stem = Path(output_path).stem
        
        # Check for exact match first
        if Path(output_path).exists():
            return output_path
        
        # Check for .mp4 variant
        mp4_path = output_dir / f"{output_stem}.mp4"
        if mp4_path.exists():
            return str(mp4_path)
        
        # Search for any file with the stem
        candidates = list(output_dir.glob(f"{output_stem}.*"))
        video_candidates = [c for c in candidates if c.suffix in ('.mp4', '.mkv', '.webm')]
        if video_candidates:
            return str(video_candidates[0])
        
        raise Exception(f"Downloaded section file not found at: {output_path}")
    
    def _download_section_subprocess(self, url: str, start_time: str, end_time: str, output_path: str,
                                      base_progress: float = 0.0, progress_range: float = 1.0) -> str:
        """Download video section using yt-dlp subprocess (fallback)"""
        self.log(f"  Downloading section {start_time} → {end_time}...")
        
        # Build section string for yt-dlp
        section_str = f"*{start_time}-{end_time}"
        
        format_selector = "bestvideo[height>=720][height<=2160]+bestaudio/best[height>=720][height<=2160]/bestvideo+bestaudio/best"
        
        cmd = [
            self.ytdlp_path,
            "-f", format_selector,
            "--format-sort", "res,br",
            "--download-sections", section_str,
            # NOTE: --force-keyframes-at-cuts removed (see module version comment).
            # It triggered a real-time remote re-encode that truncated on slow links.
            "--merge-output-format", "mp4",
            "-o", output_path,
        ]
        
        # Add cookies
        from utils.helpers import get_app_dir
        app_dir = get_app_dir()
        cookies_path = None
        for loc in [Path("cookies.txt"), app_dir / "cookies.txt"]:
            if loc.exists():
                cookies_path = str(loc)
                break
        
        if cookies_path:
            cmd.extend(["--cookies", cookies_path])
        
        cmd.append(url)
        
        self.log(f"  Running: {' '.join(cmd[:6])}...")
        
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            creationflags=SUBPROCESS_FLAGS
        )
        
        while True:
            if self.is_cancelled():
                process.terminate()
                process.wait()
                raise Exception("Cancelled by user")
            
            line = process.stdout.readline()
            if not line and process.poll() is not None:
                break
            
            line = line.strip()
            if "[download]" in line and "%" in line:
                match = re.search(r'(\d+\.?\d*)%', line)
                if match:
                    percent = float(match.group(1))
                    overall = base_progress + progress_range * percent / 100.0
                    self.set_progress(f"Downloading video section... {percent:.0f}%", overall)
        
        if process.returncode != 0:
            stderr_output = process.stderr.read() if process.stderr else ""
            self.log(f"  ✗ Section download failed: {stderr_output[:200]}")
            raise Exception(f"Failed to download video section!\n\n{stderr_output[:200]}")
        
        self.log(f"  ✓ Section downloaded!")
        
        # Find the actual output file
        output_dir = Path(output_path).parent
        output_stem = Path(output_path).stem
        
        if Path(output_path).exists():
            return output_path
        
        mp4_path = output_dir / f"{output_stem}.mp4"
        if mp4_path.exists():
            return str(mp4_path)
        
        candidates = list(output_dir.glob(f"{output_stem}.*"))
        video_candidates = [c for c in candidates if c.suffix in ('.mp4', '.mkv', '.webm')]
        if video_candidates:
            return str(video_candidates[0])
        
        raise Exception(f"Downloaded section file not found at: {output_path}")
    
    def transcribe_full_video(self, video_path: str) -> str:
        """Transcribe full video audio using Whisper API (Caption Maker).
        
        Extracts audio from the video, compresses to mp3, splits into chunks
        if needed (Whisper API has ~25MB limit), and returns a transcript
        formatted like parse_srt output so find_highlights can consume it directly.
        
        Returns:
            str: Transcript with timestamps in SRT-like format:
                 [HH:MM:SS,mmm - HH:MM:SS,mmm] text
        """
        self.log("[AI Transcription] Transcribing full video with Whisper API...")
        
        # Check Caption Maker is configured
        cm_config = self.ai_providers.get("caption_maker", {})
        if not cm_config.get("api_key"):
            raise Exception(
                "Caption Maker is not configured!\n\n"
                "Please set up Caption Maker in:\n"
                "Settings → AI API Settings → Caption Maker"
            )
        
        # Extract audio as compressed mp3 to minimize file size
        audio_file = tempfile.NamedTemporaryFile(suffix='.mp3', delete=False).name
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", video_path,
            "-vn",
            "-acodec", "libmp3lame",
            "-ar", "16000",
            "-ac", "1",
            "-b:a", "64k",
            audio_file
        ]
        self.log("  Extracting audio from video...")
        result = subprocess.run(cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
        
        if result.returncode != 0:
            if os.path.exists(audio_file):
                os.unlink(audio_file)
            raise Exception(f"Failed to extract audio from video:\n{result.stderr[:200]}")
        
        file_size_mb = os.path.getsize(audio_file) / (1024 * 1024)
        self.log(f"  Audio file size: {file_size_mb:.1f} MB")
        
        # Get total audio duration
        probe_cmd = [self.ffmpeg_path, "-i", audio_file, "-f", "null", "-"]
        probe_result = subprocess.run(probe_cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
        duration_match = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", probe_result.stderr)
        total_duration = 0
        if duration_match:
            h, m, s = duration_match.groups()
            total_duration = int(h) * 3600 + int(m) * 60 + float(s)
        
        self.log(f"  Audio duration: {total_duration:.0f}s ({total_duration/60:.1f} min)")
        
        # Report Whisper usage
        self.report_tokens(0, 0, total_duration, 0)
        self._track_model_usage(self.whisper_model, "Caption Maker (Whisper)", audio_seconds=total_duration)
        
        # Split into chunks if file is too large (>4MB to avoid proxy timeout)
        MAX_CHUNK_SIZE_MB = 4
        all_segments = []
        
        if file_size_mb <= MAX_CHUNK_SIZE_MB:
            # Single file, transcribe directly
            self.log("  Sending to Whisper API...")
            self.set_progress("Transcribing audio with AI...", 0.3)
            segments = self._whisper_transcribe_file(audio_file, 0)
            all_segments.extend(segments)
        else:
            # Split into chunks by duration
            chunk_count = int(file_size_mb / MAX_CHUNK_SIZE_MB) + 1
            chunk_duration = total_duration / chunk_count
            self.log(f"  File too large, splitting into {chunk_count} chunks (~{chunk_duration:.0f}s each)...")
            
            for i in range(chunk_count):
                if self.is_cancelled():
                    os.unlink(audio_file)
                    return ""
                
                chunk_start = i * chunk_duration
                chunk_file = tempfile.NamedTemporaryFile(suffix='.mp3', delete=False).name
                
                cmd = [
                    self.ffmpeg_path, "-y",
                    "-i", audio_file,
                    "-ss", str(chunk_start),
                    "-t", str(chunk_duration),
                    "-acodec", "libmp3lame",
                    "-ar", "16000",
                    "-ac", "1",
                    "-b:a", "64k",
                    chunk_file
                ]
                subprocess.run(cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
                
                chunk_size = os.path.getsize(chunk_file) / (1024 * 1024)
                self.log(f"  Transcribing chunk {i+1}/{chunk_count} ({chunk_size:.1f}MB, ~{chunk_duration:.0f}s)...")
                self.set_progress(f"Transcribing audio chunk {i+1}/{chunk_count}...", 
                                  0.3 + (0.2 * (i + 1) / chunk_count))
                
                segments = self._whisper_transcribe_file(chunk_file, chunk_start)
                all_segments.extend(segments)
                
                try:
                    os.unlink(chunk_file)
                except Exception:
                    pass
        
        # Cleanup main audio file
        try:
            os.unlink(audio_file)
        except Exception:
            pass
        
        if not all_segments:
            raise Exception("Whisper API returned empty transcription. The video may have no speech.")
        
        # Format segments into SRT-like transcript (same format as parse_srt output)
        lines = []
        for seg in all_segments:
            start_ts = self._seconds_to_srt_timestamp(seg["start"])
            end_ts = self._seconds_to_srt_timestamp(seg["end"])
            text = seg["text"].strip()
            if text:
                lines.append(f"[{start_ts} - {end_ts}] {text}")
        
        transcript = "\n".join(lines)
        self.log(f"  ✓ Transcription complete: {len(lines)} segments")
        
        return transcript
    
    def _whisper_transcribe_file(self, audio_path: str, time_offset: float = 0) -> list:
        """Transcribe a single audio file with Whisper API.
        
        Uses raw httpx POST instead of OpenAI SDK for better proxy compatibility.
        
        Args:
            audio_path: Path to audio file
            time_offset: Offset in seconds to add to all timestamps (for chunked files)
        
        Returns:
            list of dicts with 'start', 'end', 'text' keys
        """
        import time as _time
        import requests as _requests
        
        file_size_mb = os.path.getsize(audio_path) / (1024 * 1024)
        base_url = str(self.caption_client.base_url).rstrip("/")
        api_key = self.caption_client.api_key
        
        self.log(f"    Uploading {file_size_mb:.1f}MB to Whisper API ({self.whisper_model})...")
        self.log(f"    Base URL: {base_url}")
        
        # Build multipart form data
        url = f"{base_url}/audio/transcriptions"
        headers = {"Authorization": f"Bearer {api_key}"}
        
        form_data = {
            "model": self.whisper_model,
            "response_format": "verbose_json",
        }
        if self.subtitle_language and self.subtitle_language != "none":
            form_data["language"] = self.subtitle_language
        
        # Run API call in a thread so we can log heartbeat while waiting
        response_data = None
        api_error = None
        
        def _call_api():
            nonlocal response_data, api_error
            try:
                with open(audio_path, "rb") as f:
                    files = {"file": (os.path.basename(audio_path), f, "audio/mpeg")}
                    resp = _requests.post(url, headers=headers, data=form_data, files=files, timeout=600)
                    resp.raise_for_status()
                    response_data = resp.json()
            except Exception as e:
                api_error = e
        
        api_thread = threading.Thread(target=_call_api, daemon=True)
        start_time = _time.time()
        api_thread.start()
        
        # Heartbeat: log every 15s so user knows it's still working
        TIMEOUT_SECONDS = 300  # 5 minutes max per chunk
        while api_thread.is_alive():
            api_thread.join(timeout=15)
            if api_thread.is_alive():
                elapsed = _time.time() - start_time
                
                # Check cancellation
                if self.is_cancelled():
                    self.log(f"    ⚠️ Cancelled by user during Whisper API call")
                    return []
                
                if elapsed > TIMEOUT_SECONDS:
                    self.log(f"    ⏱️ Whisper API timed out after {TIMEOUT_SECONDS}s")
                    raise Exception(
                        f"Whisper API timed out after {TIMEOUT_SECONDS}s.\n\n"
                        "Possible causes:\n"
                        "1. Your AI API provider may not support the Whisper audio endpoint\n"
                        "2. The server may be overloaded or unreachable\n"
                        "3. Network connection issue\n\n"
                        "Try:\n"
                        "- Check if your Caption Maker API supports audio transcription\n"
                        "- Try again later\n"
                        "- Use a different API provider for Caption Maker"
                    )
                self.log(f"    ⏳ Waiting for Whisper API response... ({elapsed:.0f}s elapsed)")
                self.set_progress(f"Transcribing with AI... waiting for response ({elapsed:.0f}s)", 0.35)
        
        elapsed = _time.time() - start_time
        
        if api_error:
            self.log(f"  ❌ Whisper API error after {elapsed:.1f}s: {api_error}")
            raise Exception(f"Whisper transcription failed:\n{str(api_error)}")
        
        if response_data is None:
            self.log(f"  ❌ Whisper API returned no response after {elapsed:.1f}s")
            raise Exception("Whisper API returned no response. The endpoint may not support audio transcription.")
        
        self.log(f"    ✓ Whisper API responded in {elapsed:.1f}s")
        
        segments = []
        if "segments" in response_data and response_data["segments"]:
            for seg in response_data["segments"]:
                segments.append({
                    "start": seg.get("start", 0) + time_offset,
                    "end": seg.get("end", 0) + time_offset,
                    "text": seg.get("text", "")
                })
        
        return segments
    
    def _whisper_transcribe_words_api(self, audio_path: str):
        """Transcribe an audio file with word-level timestamps using raw HTTP.

        Compresses the audio to MP3 before uploading (the ytclip proxy drops
        connections for large WAV files >~1MB). Uses ``requests`` instead of
        the OpenAI SDK for proxy compatibility. Tries with
        ``timestamp_granularities[]=word`` first; if the proxy rejects it
        (400), retries without that field (still gets segments).

        Returns an object exposing ``.words`` and ``.segments`` (mirroring the
        SDK response shape consumed by ``create_ass_subtitle_capcut``), or
        raises on failure.
        """
        import requests as _requests
        from types import SimpleNamespace

        base_url = str(self.caption_client.base_url).rstrip("/")
        api_key = self.caption_client.api_key
        url = f"{base_url}/audio/transcriptions"
        headers = {"Authorization": f"Bearer {api_key}"}

        lang = getattr(self, "subtitle_language", None) or "id"

        # Compress WAV → MP3 to reduce upload size (proxy rejects large bodies)
        upload_path = audio_path
        mp3_tmp = None
        if audio_path.lower().endswith(".wav"):
            mp3_tmp = audio_path.rsplit(".", 1)[0] + "_upload.mp3"
            cmd = [
                self.ffmpeg_path, "-y",
                "-i", audio_path,
                "-acodec", "libmp3lame",
                "-b:a", "64k",
                "-ar", "16000",
                "-ac", "1",
                mp3_tmp
            ]
            result = subprocess.run(cmd, capture_output=True, text=True,
                                    creationflags=SUBPROCESS_FLAGS)
            if result.returncode == 0 and os.path.exists(mp3_tmp):
                upload_path = mp3_tmp
                self.log(f"  [Caption] Compressed WAV→MP3: "
                         f"{os.path.getsize(audio_path)/1024:.0f}KB → "
                         f"{os.path.getsize(mp3_tmp)/1024:.0f}KB")
            else:
                self.log("  [Caption] MP3 compression failed, uploading WAV as-is")
                mp3_tmp = None

        file_size_mb = os.path.getsize(upload_path) / (1024 * 1024)
        mime = "audio/mpeg" if upload_path.endswith(".mp3") else "audio/wav"
        self.log(f"  [Caption] Uploading {file_size_mb:.2f}MB to Whisper ({self.whisper_model})...")

        # Attempt 1: with word-level granularity
        form_data = [
            ("model", self.whisper_model),
            ("response_format", "verbose_json"),
            ("timestamp_granularities[]", "word"),
            ("timestamp_granularities[]", "segment"),
        ]
        if lang and lang != "none":
            form_data.append(("language", lang))

        resp = None
        for attempt in range(2):
            with open(upload_path, "rb") as f:
                files = {"file": (os.path.basename(upload_path), f, mime)}
                resp = _requests.post(url, headers=headers, data=form_data,
                                      files=files, timeout=600)

            if resp.status_code == 200:
                break

            # Log the actual error body for debugging
            self.log(f"  [Caption] Attempt {attempt+1} failed: HTTP {resp.status_code}")
            try:
                self.log(f"  [Caption] Response: {resp.text[:300]}")
            except Exception:
                pass

            if attempt == 0:
                # Retry without timestamp_granularities (proxy may not support it)
                self.log("  [Caption] Retrying without timestamp_granularities...")
                form_data = [
                    ("model", self.whisper_model),
                    ("response_format", "verbose_json"),
                ]
                if lang and lang != "none":
                    form_data.append(("language", lang))
            else:
                # Both attempts failed — clean up and raise
                if mp3_tmp and os.path.exists(mp3_tmp):
                    os.unlink(mp3_tmp)
                raise Exception(
                    f"Whisper API returned HTTP {resp.status_code}: "
                    f"{resp.text[:300]}"
                )

        # Clean up temp mp3
        if mp3_tmp and os.path.exists(mp3_tmp):
            os.unlink(mp3_tmp)

        data = resp.json()
        self.log(f"  [Caption] Whisper OK, text length: {len(data.get('text', ''))}")

        words = [
            SimpleNamespace(
                word=w.get("word", ""),
                start=w.get("start", 0.0),
                end=w.get("end", 0.0),
            )
            for w in (data.get("words") or [])
        ]
        segments = data.get("segments") or []
        self.log(f"  [Caption] Got {len(words)} words, {len(segments)} segments")
        return SimpleNamespace(words=words, segments=segments,
                               text=data.get("text", ""))
    
    @staticmethod
    def _seconds_to_srt_timestamp(seconds: float) -> str:
        """Convert seconds to SRT timestamp format HH:MM:SS,mmm"""
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = seconds % 60
        ms = int((s - int(s)) * 1000)
        return f"{h:02d}:{m:02d}:{int(s):02d},{ms:03d}"
    
    def find_highlights_with_transcription(self, video_path: str, video_info: dict, 
                                            num_clips: int, session_dir: str = None) -> dict:
        """Find highlights by first transcribing the video with Whisper API.
        
        This is the fallback path when no subtitle is available.
        Uses Caption Maker (Whisper) to generate transcript, then feeds it
        to Highlight Finder (GPT) as usual.
        
        Returns:
            dict: Same session_data format as find_highlights_only
        """
        from datetime import datetime
        
        # Use existing session_dir or create new one
        if session_dir:
            session_dir = Path(session_dir)
        else:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            session_dir = self.output_dir / "sessions" / timestamp
            session_dir.mkdir(parents=True, exist_ok=True)
        
        # Update temp_dir to session-specific temp
        self.temp_dir = session_dir / "_temp"
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
        # Step 1: Transcribe with Whisper
        self.set_progress("Transcribing video with AI...", 0.3)
        transcript = self.transcribe_full_video(video_path)
        
        if self.is_cancelled():
            return None
        
        # Step 2: Find highlights using the transcript
        self.set_progress("Finding highlights with AI...", 0.6)
        highlights = self.find_highlights(transcript, video_info, num_clips)
        
        if self.is_cancelled():
            return None
        
        if not highlights:
            raise Exception(
                "No valid highlights found!\n\n"
                "Possible causes:\n"
                "1. AI model failed to generate highlights\n"
                "2. Video transcript too short or not suitable\n"
                "3. AI model configuration issue\n\n"
                "Try:\n"
                "- Using a different AI model\n"
                "- Checking AI API settings\n"
                "- Using a longer video with more content"
            )
        
        self.set_progress("Highlights found!", 1.0)
        self.log(f"\n✅ Found {len(highlights)} highlights (via AI transcription)")
        
        # Save session data
        session_data_file = session_dir / "session_data.json"
        session_data = {
            "session_dir": str(session_dir),
            "video_path": video_path,
            "srt_path": None,
            "highlights": highlights,
            "video_info": video_info,
            "created_at": datetime.now().isoformat(),
            "status": "highlights_found",
            "transcription_method": "whisper_api"
        }
        
        with open(session_data_file, "w", encoding="utf-8") as f:
            json.dump(session_data, f, indent=2, ensure_ascii=False)
        
        self.log(f"Session data saved to: {session_data_file}")
        
        return session_data
    
    def find_highlights(self, transcript: str, video_info: dict, num_clips: int) -> list:
        """Find highlights using AI (OpenAI-compatible API)"""
        self.log(f"[2/4] Finding highlights (using {self.model})...")
        
        request_clips = num_clips + 3
        
        video_context = ""
        if video_info:
            video_context = f"""INFO VIDEO:
- Judul: {video_info.get('title', 'Unknown')}
- Channel: {video_info.get('channel', 'Unknown')}
- Deskripsi: {video_info.get('description', '')[:500]}"""
        
        # Replace placeholders safely (avoid .format() which breaks on user's curly braces)
        prompt = self.system_prompt.replace("{num_clips}", str(request_clips))
        prompt = prompt.replace("{video_context}", video_context)
        prompt = prompt.replace("{transcript}", transcript)
        
        # Warn if required placeholders are missing
        if "{transcript}" in self.system_prompt and "{transcript}" in prompt:
            self.log("  ⚠ Warning: {transcript} placeholder not replaced - check your system prompt")
        if "{num_clips}" in self.system_prompt and "{num_clips}" in prompt:
            self.log("  ⚠ Warning: {num_clips} placeholder not replaced - check your system prompt")

        # Use OpenAI-compatible API for all providers
        self.log(f"  Using API: {self.highlight_client.base_url}")
        try:
            response = self.highlight_client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=self.temperature,
            )
            
            # Validate response structure
            if not response:
                raise Exception("API returned empty response")
            
            if not hasattr(response, 'choices') or not response.choices:
                # Log response structure for debugging
                self.log(f"  ⚠ Unexpected API response structure: {type(response)}")
                self.log(f"  Response attributes: {dir(response)}")
                raise Exception(
                    "API response missing 'choices' field.\n\n"
                    "This usually happens with custom API providers that don't follow OpenAI format.\n\n"
                    "Please check:\n"
                    "1. API key is valid and has credits\n"
                    "2. Base URL is correct for your provider\n"
                    "3. Model name is supported by your provider\n"
                    "4. Provider follows OpenAI-compatible API format"
                )
            
            if not response.choices[0].message or not response.choices[0].message.content:
                raise Exception(
                    "API returned empty content.\n\n"
                    "Possible causes:\n"
                    "1. Model refused to generate content (content filter)\n"
                    "2. API quota exceeded\n"
                    "3. Model doesn't support this type of request"
                )
            
            # Report token usage (input and output separately)
            if hasattr(response, 'usage') and response.usage:
                self.report_tokens(response.usage.prompt_tokens, response.usage.completion_tokens, 0, 0)
                self._track_model_usage(
                    self.model, "Highlight Finder",
                    prompt_tokens=response.usage.prompt_tokens,
                    completion_tokens=response.usage.completion_tokens,
                )
            
            result = response.choices[0].message.content.strip()
            
        except Exception as e:
            # Check if it's our custom exception
            if "API response missing" in str(e) or "API returned empty" in str(e):
                raise
            
            # Otherwise, wrap with more context
            self.log(f"  ❌ API Error: {e}")
            raise Exception(
                f"Failed to get highlights from AI model.\n\n"
                f"Error: {str(e)}\n\n"
                f"Please check:\n"
                f"1. API key is valid: {self.highlight_client.api_key[:20]}...\n"
                f"2. Base URL is correct: {self.highlight_client.base_url}\n"
                f"3. Model exists: {self.model}\n"
                f"4. You have sufficient credits/quota"
            )
        
        # Log raw response for debugging
        self.log(f"  Raw AI response (first 500 chars):\n{result[:500]}")
        
        if result.startswith("```"):
            result = re.sub(r"```json?\n?", "", result)
            result = re.sub(r"```\n?", "", result)
        
        try:
            highlights = json.loads(result)
        except json.JSONDecodeError as e:
            # Log full response on error
            self.log(f"\n❌ JSON Parse Error: {e}")
            self.log(f"\n📄 Full GPT Response:\n{result}")
            self.log(f"\n💡 Error position: line {e.lineno}, column {e.colno}")
            raise Exception(f"Failed to parse GPT response as JSON: {e}\n\nFull response logged above.")
        
        # Filter by duration (configurable via config/env; default min 30s, max 100s)
        min_duration = float(getattr(self, "_min_clip_duration", 30.0))
        max_duration = float(getattr(self, "_max_clip_duration", 100.0))
        valid = []
        for h in highlights:
            # Fallback: convert "reason" to "description" if exists
            if "reason" in h and "description" not in h:
                h["description"] = h.pop("reason")
                self.log(f"  ⚠ Converted 'reason' to 'description' for '{h.get('title', 'Unknown')}'")
            
            duration = self.parse_timestamp(h["end_time"]) - self.parse_timestamp(h["start_time"])
            h["duration_seconds"] = round(duration, 1)
            
            # Ensure virality_score exists (default to 5 if missing)
            if "virality_score" not in h:
                h["virality_score"] = 5
                self.log(f"  ⚠ Missing virality_score for '{h.get('title', 'Unknown')}', defaulting to 5")
            
            # Ensure description exists
            if "description" not in h:
                h["description"] = h.get("title", "No description")
                self.log(f"  ⚠ Missing description for '{h.get('title', 'Unknown')}', using title")
            
            if min_duration <= duration <= max_duration:
                valid.append(h)
                virality = h.get("virality_score", 5)
                self.log(f"  ✓ {h['title']} ({duration:.0f}s) [🔥 {virality}/10]")
            elif duration > max_duration:
                self.log(f"  ✗ {h['title']} ({duration:.0f}s) - Too long (>{max_duration:.0f}s), skipped")
            elif duration < min_duration:
                self.log(f"  ✗ {h['title']} ({duration:.0f}s) - Too short (<{min_duration:.0f}s), skipped")
            
            if len(valid) >= num_clips:
                break
        
        # If we don't have enough valid clips, warn user
        if len(valid) < num_clips:
            self.log(f"\n⚠️ WARNING: Only found {len(valid)} valid clips out of {num_clips} requested!")
            self.log(f"   AI returned many segments outside the {min_duration:.0f}–{max_duration:.0f}s window.")
            self.log(f"   Consider using a better AI model or adjusting the prompt.")
        
        # High-Impact Feature #2: Viral Scoring & Ranking — sort best-first
        # and attach a heuristic breakdown so the UI can show a transparent tier.
        try:
            from viral_scorer import ViralScorer, annotate_all
            scorer = ViralScorer(
                ideal_duration=float(getattr(self, "_viral_ideal_duration", 45.0)),
                log_callback=self.log,
            )
            annotate_all(valid, scorer)
            valid = scorer.rank_highlights(
                valid,
                prefer_high_score=bool(getattr(self, "_viral_prefer_high", True)),
            )
        except Exception as rank_err:
            self.log(f"  ⚠ Viral ranking skipped: {rank_err}")
        
        return valid[:num_clips]
    
    def process_clip(self, video_path: str, highlight: dict, index: int, total_clips: int = 1, add_captions: bool = True, add_hook: bool = True, pre_cut: bool = False, custom_audio_path: str = None, transcript_data: list = None, pan_segments: list = None):
        """Process a single clip: cut, portrait, hook (optional), captions (optional)

        Args:
            video_path: Path to source video (full video or pre-cut section)
            highlight: Highlight dict with metadata
            index: Clip index (1-based)
            total_clips: Total number of clips being processed
            add_captions: Whether to add captions
            add_hook: Whether to add hook
            pre_cut: Whether video is already pre-cut
            custom_audio_path: Optional path to custom MP3 to use instead of TTS
            pre_cut: If True, video_path is already a pre-cut section (skip cutting step)
            transcript_data: Optional pre-computed word-level transcript
                             [{"start": float, "end": float, "text": str}, ...]
            pan_segments: Optional pre-computed crop positions
                          [{"start": float, "end": float, "posX": float}, ...]
        """

        # Check cancel before starting
        if self.is_cancelled():
            return

        # Create output folder with unique timestamp per clip
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{index:02d}"
        clip_dir = self.output_dir / timestamp
        clip_dir.mkdir(parents=True, exist_ok=True)
        
        self.log(f"  Output folder: {clip_dir}")
        
        start = highlight["start_time"].replace(",", ".")
        end = highlight["end_time"].replace(",", ".")
        
        self.log(f"\n[Clip {index}] {highlight['title']}")
        
        # export_both_versions: skip hook in pipeline, apply to master.mp4 after
        _export_both = add_hook and self.export_both_versions
        _add_hook = add_hook and not _export_both
        self.log(f"[DEBUG] export_both_versions={self.export_both_versions} add_hook={add_hook} _export_both={_export_both} _add_hook={_add_hook}")
        
        # Calculate total steps based on options
        total_steps = 1  # Re-encode/Cut is always 1 step
        total_steps += 1  # Portrait conversion always
        if _add_hook:
            total_steps += 1
        if add_captions:
            total_steps += 1
        
        # Helper to report sub-progress with percentage
        def clip_progress(step_name: str, step_num: int, sub_progress: float = 0):
            # Calculate overall progress: base (30%) + clip progress (60%)
            clip_base = 0.3 + (0.6 * (index - 1) / total_clips)
            clip_portion = 0.6 / total_clips
            step_progress = clip_portion * ((step_num + sub_progress) / total_steps)
            overall = clip_base + step_progress
            
            # Format with percentage
            percent = int(sub_progress * 100)
            if percent > 0:
                status = f"Clip {index}/{total_clips}: {step_name} ({percent}%)"
            else:
                status = f"Clip {index}/{total_clips}: {step_name}"
            
            print(f"[DEBUG] clip_progress: {status} (overall: {overall*100:.1f}%)")
            self.set_progress(status, overall)
        
        current_step = 0
        
        # Step 1: Cut video (skip if pre-cut section from --download-sections)
        if self.is_cancelled():
            return
        
        landscape_file = clip_dir / "temp_landscape.mp4"
        duration = self.parse_timestamp(end) - self.parse_timestamp(start)
        
        if pre_cut:
            # Video is already cut to the right section, just re-encode for consistency
            clip_progress("Re-encoding video...", current_step, 0)
            
            encoder_args = self.get_video_encoder_args()
            
            cmd = [
                self.ffmpeg_path, "-y",
                "-i", video_path,
                *encoder_args,
                "-c:a", "aac", "-b:a", "192k",
                "-progress", "pipe:1",
                str(landscape_file)
            ]
            
            self.log_ffmpeg_command(cmd, "Re-encode Pre-cut Section")
            
            self.run_ffmpeg_with_progress(cmd, duration, 
                lambda p: clip_progress("Re-encoding video...", current_step, p))
            
            self.log("  ✓ Re-encoded pre-cut section")
        else:
            # Original flow: cut from full video
            clip_progress("Cutting video...", current_step, 0)
            
            encoder_args = self.get_video_encoder_args()
            
            cmd = [
                self.ffmpeg_path, "-y",
                "-i", video_path,
                "-ss", start, "-to", end,
                *encoder_args,
                "-c:a", "aac", "-b:a", "192k",
                "-progress", "pipe:1",
                str(landscape_file)
            ]
            
            self.log_ffmpeg_command(cmd, "Cut Video")
            
            self.run_ffmpeg_with_progress(cmd, duration, 
                lambda p: clip_progress("Cutting video...", current_step, p))
            
            self.log("  ✓ Cut video")
        
        current_step += 1
        
        # Step 2: Convert to portrait with progress
        if self.is_cancelled():
            return
        clip_progress("Converting to portrait...", current_step, 0)
        portrait_file = clip_dir / "temp_portrait.mp4"
        # Pass highlight so the portrait pass can build a keyword-zoom timeline
        # from the session SRT (None when the feature is disabled).
        zoom_highlight = highlight if self.keyword_zoom_settings.get("enabled") else None
        speaker_segments = self.convert_to_portrait_with_progress(
            str(landscape_file), str(portrait_file),
            lambda p: clip_progress("Converting to portrait...", current_step, p),
            zoom_highlight=zoom_highlight,
            pan_segments=pan_segments)
        # Stash speaker_segments on the highlight dict so process_selected_highlights
        # can persist them into session_data.json for render reuse.
        if speaker_segments:
            highlight["speaker_segments"] = speaker_segments
            self.log(f"  ✓ Portrait conversion ({len(speaker_segments)} speaker segments)")
        else:
            self.log("  ✓ Portrait conversion")
        current_step += 1
        
        # Track which file is the current output
        current_output = portrait_file
        hook_duration = 0
        
        # Step 3: Add hook (optional)
        if _add_hook:
            if self.is_cancelled():
                return
            clip_progress("Adding hook...", current_step, 0)
            hooked_file = clip_dir / "temp_hooked.mp4"
            hook_text = highlight.get("hook_text", highlight["title"])
            if custom_audio_path:
                self.log(f"  Custom audio path provided: {custom_audio_path}")
            try:
                hook_duration = self.add_hook_with_progress(str(current_output), hook_text, str(hooked_file),
                    lambda p: clip_progress("Adding hook...", current_step, p),
                    audio_path=custom_audio_path)
            except Exception as hook_err:
                self.log(f"  ❌ Hook skipped — TTS failed: {hook_err}")
                self.log(f"     Provider: {getattr(self, 'tts_provider', '?')}")
                self.log(f"     API Key: {str(getattr(self, 'tts_api_key', ''))[:8]}...")
                self.log(f"     Model: {self.tts_model}, Base URL: {str(getattr(self, 'tts_client', self).base_url)}")
                self.log(f"     ⚠ Continuing without hook. Fix Hook Maker settings in Settings → AI API Settings → Hook Maker.")
                self.set_progress(f"⚠ Hook TTS failed: {hook_err}", 0)
                hook_duration = 0
                _add_hook = False
                add_hook = False
            
            if _add_hook:
                # Verify hooked file was created
                if not hooked_file.exists():
                    self.log("  ⚠ Hook skipped — hooked video file was not created.")
                    hook_duration = 0
                    _add_hook = False
                    add_hook = False
                else:
                    self.log(f"  ✓ Added hook ({hook_duration:.1f}s)")
                    current_output = hooked_file
                    current_step += 1
            
            if not _add_hook:
                self.log("  ⊘ Skipped hook (TTS unavailable)")
        elif _export_both:
            self.log("  ⊘ Hook delayed — will apply to master.mp4 after pipeline")
        else:
            self.log("  ⊘ Skipped hook (disabled)")
        
        # Step 4: Add captions (optional)
        final_file = clip_dir / "master.mp4"
        if add_captions:
            if self.is_cancelled():
                return
            self.log(f"  📝 Caption step ACTIVE — model: {self.whisper_model}, lang: {self.subtitle_language}")
            self.log(f"     Caption Maker URL: {self.caption_client.base_url}")
            cm_key = getattr(self.caption_client, "api_key", "") or ""
            if not cm_key.strip():
                self.log("  ❌ CAPTIONS SKIPPED: Caption Maker has NO API key configured!")
                self.log(f"     ⚠ Video will be saved WITHOUT subtitles. Set Caption Maker API key in Settings.")
                import shutil
                shutil.copy(str(current_output), str(final_file))
                current_output = final_file
            else:
                clip_progress("Adding captions...", current_step, 0)
                
                # Use portrait_file (without hook) as audio source for transcription
                audio_source = str(portrait_file) if add_hook else None
                
                # If watermark enabled, add captions to temp file first
                if self.watermark_settings.get("enabled"):
                    temp_captioned = clip_dir / "temp_captioned.mp4"
                    self.add_captions_api_with_progress(str(current_output), str(temp_captioned), audio_source, hook_duration,
                        lambda p: clip_progress("Adding captions...", current_step, p),
                        pre_transcript=transcript_data)
                    
                    if not temp_captioned.exists():
                        raise Exception(f"Failed to create captioned video: {temp_captioned}")
                    
                    current_output = temp_captioned
                else:
                    # No watermark, captions go directly to final
                    self.add_captions_api_with_progress(str(current_output), str(final_file), audio_source, hook_duration,
                        lambda p: clip_progress("Adding captions...", current_step, p),
                        pre_transcript=transcript_data)
                    
                    if not final_file.exists():
                        raise Exception(f"Failed to create final video: {final_file}")
                    
                    current_output = final_file
                
                self.log("  ✓ Added captions")
                current_step += 1
        else:
            self.log("  ⊘ Skipped captions (disabled)")
        
        # Step 5: Add watermark (if enabled)
        if self.watermark_settings.get("enabled"):
            if self.is_cancelled():
                return
            
            # Check if we need to add watermark step to progress
            if not add_captions:
                # Watermark is a new step
                total_steps += 1
            
            clip_progress("Adding watermark...", current_step, 0)
            
            # Apply watermark to current output
            self.add_watermark_with_progress(str(current_output), str(final_file),
                lambda p: clip_progress("Adding watermark...", current_step, p))
            
            if not final_file.exists():
                raise Exception(f"Failed to create final video with watermark: {final_file}")
            
            self.log("  ✓ Added watermark")
            current_output = final_file
            current_step += 1
            
            # Cleanup temp captioned file if exists
            if add_captions:
                try:
                    temp_captioned = clip_dir / "temp_captioned.mp4"
                    if temp_captioned.exists():
                        temp_captioned.unlink()
                except Exception as e:
                    self.log(f"  Warning: Could not delete temp_captioned.mp4: {e}")
        elif not add_captions:
            # No captions and no watermark, just copy current output to final
            import shutil
            shutil.copy(str(current_output), str(final_file))
            current_output = final_file
        
        # Step 6: Add credit watermark (if enabled)
        credit_applied = False
        if self.credit_watermark_settings.get("enabled") and self.channel_name:
            if self.is_cancelled():
                return
            
            total_steps += 1
            clip_progress("Adding credit...", current_step, 0)
            
            # If current_output is already final_file, we need a temp file
            if str(current_output) == str(final_file):
                temp_credit_input = clip_dir / "temp_before_credit.mp4"
                import shutil
                shutil.copy(str(final_file), str(temp_credit_input))
                current_output = temp_credit_input
            
            self.add_credit_watermark_with_progress(str(current_output), str(final_file),
                lambda p: clip_progress("Adding credit...", current_step, p))
            
            if not final_file.exists():
                raise Exception(f"Failed to create final video with credit: {final_file}")
            
            self.log(f"  ✓ Added credit: Source: {self.channel_name}")
            credit_applied = True
            current_step += 1
            
            # Cleanup temp file
            try:
                temp_credit_input = clip_dir / "temp_before_credit.mp4"
                if temp_credit_input.exists():
                    temp_credit_input.unlink()
            except Exception as e:
                self.log(f"  Warning: Could not delete temp_before_credit.mp4: {e}")
        
        # Step 7 (post-pipeline): If export_both, apply hook to master.mp4
        if _export_both:
            if self.is_cancelled():
                return
            total_steps += 1
            clip_progress("Adding hook to master_hooked.mp4...", current_step, 0)
            hook_text = highlight.get("hook_text", highlight["title"])
            hooked_final = clip_dir / "master_hooked.mp4"
            try:
                self.add_hook_with_progress(str(final_file), hook_text, str(hooked_final),
                    lambda p: clip_progress("Adding hook to master_hooked.mp4...", current_step, p),
                    audio_path=custom_audio_path)
                if hooked_final.exists():
                    self.log(f"  ✓ Exported both versions: master.mp4 + master_hooked.mp4")
                    current_step += 1
                else:
                    self.log("  ⚠ Hook export failed — master_hooked.mp4 not created")
            except Exception as hook_err:
                self.log(f"  ⚠ Hook export failed: {hook_err}")
        
        # Mark complete
        clip_progress("Done", total_steps, 0)
        
        # Cleanup temp files
        try:
            if landscape_file.exists():
                landscape_file.unlink()
        except Exception as e:
            self.log(f"  Warning: Could not delete {landscape_file.name}: {e}")
        
        try:
            if portrait_file.exists():
                portrait_file.unlink()
        except Exception as e:
            self.log(f"  Warning: Could not delete {portrait_file.name}: {e}")
        
        if _add_hook:
            try:
                hooked_file = clip_dir / "temp_hooked.mp4"
                if hooked_file.exists():
                    hooked_file.unlink()
            except Exception as e:
                self.log(f"  Warning: Could not delete temp_hooked.mp4: {e}")
        
        # Validate required fields
        required = {"title": str, "start_time": str, "end_time": str, "duration_seconds": (int, float)}
        missing = [k for k, t in required.items() if not isinstance(highlight.get(k), t)]
        if missing:
            self.log(f"  ⚠ Missing required fields in highlight: {missing}")
            self.log(f"     Highlight data: { {k: highlight.get(k) for k in ('title','start_time','end_time','duration_seconds','hook_text')} }")
            duration = highlight.get("duration_seconds", 0)
            title = highlight.get("title", "Untitled")
            start_time = highlight.get("start_time", "00:00:00")
            end_time = highlight.get("end_time", "00:00:10")
        else:
            duration = highlight["duration_seconds"]
            title = highlight["title"]
            start_time = highlight["start_time"]
            end_time = highlight["end_time"]

        # Save metadata
        metadata = {
            "id": highlight.get("id", clip_dir.name),
            "title": title,
            "hook_text": highlight.get("hook_text", title),
            "start_time": start_time,
            "end_time": end_time,
            "duration_seconds": duration,
            "has_hook": add_hook,
            "has_captions": add_captions,
            "has_watermark": self.watermark_settings.get("enabled", False),
            "has_credit": credit_applied,
            "has_hook_export": _export_both,
            "channel_name": self.channel_name,
        }
        
        with open(clip_dir / "data.json", "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
    
    def convert_to_portrait(self, input_path: str, output_path: str):
        """Convert landscape to 9:16 portrait with speaker tracking (router method)"""
        try:
            if self.face_tracking_mode == "mediapipe":
                self.log("  Using MediaPipe (Active Speaker Detection)")
                return self.convert_to_portrait_mediapipe(input_path, output_path)
            else:
                self.log("  Using OpenCV (Fast Mode)")
                return self.convert_to_portrait_opencv(input_path, output_path)
        except Exception as e:
            # Fallback to OpenCV if MediaPipe fails
            if self.face_tracking_mode == "mediapipe":
                self.log(f"  ⚠ MediaPipe failed: {e}")
                self.log("  Falling back to OpenCV mode...")
                return self.convert_to_portrait_opencv(input_path, output_path)
            else:
                raise
    
    def convert_to_portrait_opencv(self, input_path: str, output_path: str):
        """Convert landscape to 9:16 portrait with speaker tracking (OpenCV Haar Cascade)"""
        
        cap = cv2.VideoCapture(input_path)
        orig_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        orig_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        # Calculate crop dimensions
        target_ratio = 9 / 16
        crop_w = int(orig_h * target_ratio)
        crop_h = orig_h
        out_w, out_h = 1080, 1920
        
        # Face detector — resolve bundled XML first (OpenCV 5 drops haarcascades)
        cascade_path = self._resolve_haarcascade()
        if cascade_path is None:
            self.log("  ⚠ Haar cascade XML not found. Using center-crop fallback (no face tracking).")
            crop_positions = [int(orig_w / 2 - crop_w / 2)] * total_frames if total_frames else [int(orig_w / 2 - crop_w / 2)]
        else:
            face_cascade = cv2.CascadeClassifier(cascade_path)

            # First pass: analyze frames
            crop_positions = []
            current_target = orig_w / 2

            while True:
                ret, frame = cap.read()
                if not ret:
                    break

                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                faces = face_cascade.detectMultiScale(gray, 1.1, 5, minSize=(50, 50))

                if len(faces) > 0:
                    # Find largest face
                    largest = max(faces, key=lambda f: f[2] * f[3])
                    current_target = largest[0] + largest[2] / 2

                crop_x = int(current_target - crop_w / 2)
                crop_x = max(0, min(crop_x, orig_w - crop_w))
                crop_positions.append(crop_x)
        
        # Stabilize positions
        crop_positions = self.stabilize_positions(crop_positions)
        
        # Second pass: create video
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        temp_video = tempfile.NamedTemporaryFile(suffix='.mkv', delete=False).name
        
        out = self._LosslessWriter(self, temp_video, fps, (out_w, out_h))
        
        frame_idx = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            crop_x = crop_positions[frame_idx] if frame_idx < len(crop_positions) else crop_positions[-1]
            cropped = frame[0:crop_h, crop_x:crop_x+crop_w]
            resized = cv2.resize(cropped, (out_w, out_h), interpolation=cv2.INTER_LANCZOS4)
            out.write(resized)
            frame_idx += 1
        
        cap.release()
        out.release()
        
        # Merge with audio using GPU/CPU encoder
        encoder_args = self.get_video_encoder_args()
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", temp_video,
            "-i", input_path,
            *encoder_args,
            "-c:a", "aac", "-b:a", "192k",
            "-map", "0:v:0", "-map", "1:a:0",
            "-shortest",
            output_path
        ]
        self.log_ffmpeg_command(cmd, "Portrait Merge Audio (OpenCV)")
        self._run_ffmpeg_subprocess(cmd)
        os.unlink(temp_video)
    
    def stabilize_positions(self, positions: list) -> list:
        """Stabilize crop positions - reduce jitter and sudden movements"""
        if not positions:
            return positions
        
        # Use longer window for smoother movement
        window_size = 60  # ~2 seconds at 30fps - longer window = smoother
        stabilized = []
        
        for i in range(len(positions)):
            # Get window around current position
            start = max(0, i - window_size // 2)
            end = min(len(positions), i + window_size // 2)
            window = positions[start:end]
            
            # Use median for stability (resistant to outliers)
            avg = int(np.median(window))
            stabilized.append(avg)
        
        # Second pass: detect shot changes and lock position per shot
        # A shot change is when position jumps significantly
        # Use very high threshold to minimize scene switches
        final = []
        shot_start = 0
        threshold = 250  # pixels - very high threshold = less scene switches
        min_shot_duration = 90  # minimum frames (~3 seconds) before allowing switch
        
        for i in range(len(stabilized)):
            frames_since_last_switch = i - shot_start
            
            # Only allow switch if enough time has passed AND position changed significantly
            if i > 0 and frames_since_last_switch >= min_shot_duration:
                if abs(stabilized[i] - stabilized[shot_start]) > threshold:
                    # Shot change detected - lock previous shot to median
                    shot_positions = stabilized[shot_start:i]
                    if shot_positions:
                        shot_median = int(np.median(shot_positions))
                        final.extend([shot_median] * len(shot_positions))
                    shot_start = i
        
        # Handle last shot
        shot_positions = stabilized[shot_start:]
        if shot_positions:
            shot_median = int(np.median(shot_positions))
            final.extend([shot_median] * len(shot_positions))
        
        return final if final else stabilized
    
    def _init_mediapipe(self):
        """Initialize MediaPipe FaceLandmarker (lazy loading, v2 task API)"""
        if self.mp_face_mesh is None:
            try:
                import mediapipe as mp
                import urllib.request
                from pathlib import Path

                # Download model if needed
                model_dir = Path.home() / ".mediapipe"
                model_dir.mkdir(parents=True, exist_ok=True)
                model_path = model_dir / "face_landmarker.task"

                if not model_path.exists():
                    self.log("  Downloading MediaPipe face_landmarker model (3.6 MB)...")
                    url = (
                        "https://storage.googleapis.com/mediapipe-models/"
                        "face_landmarker/face_landmarker/float16/latest/"
                        "face_landmarker.task"
                    )
                    urllib.request.urlretrieve(url, str(model_path))
                    self.log("  ✓ Model downloaded")

                BaseOptions = mp.tasks.BaseOptions
                FaceLandmarker = mp.tasks.vision.FaceLandmarker
                FaceLandmarkerOptions = mp.tasks.vision.FaceLandmarkerOptions
                VisionRunningMode = mp.tasks.vision.RunningMode

                options = FaceLandmarkerOptions(
                    base_options=BaseOptions(model_asset_path=str(model_path)),
                    running_mode=VisionRunningMode.VIDEO,
                    num_faces=3,
                    output_face_blendshapes=False,
                    output_facial_transformation_matrixes=False,
                )
                self.mp_face_mesh = FaceLandmarker.create_from_options(options)
                self.mp_drawing = None  # Not used with new API
                self.log("  MediaPipe FaceLandmarker initialized successfully")
            except ImportError:
                raise Exception("MediaPipe not installed. Run: pip install mediapipe")
            except Exception as e:
                raise Exception(f"MediaPipe init failed: {e}")
    
    def convert_to_portrait_mediapipe(self, input_path: str, output_path: str):
        """Convert landscape to 9:16 portrait with active speaker detection (MediaPipe)"""
        
        # Initialize MediaPipe
        self._init_mediapipe()
        
        cap = cv2.VideoCapture(input_path)
        if not cap.isOpened():
            raise Exception(f"Failed to open video: {input_path}")
        
        orig_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        orig_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        if total_frames == 0 or fps == 0:
            cap.release()
            raise Exception(f"Invalid video properties: {total_frames} frames, {fps} fps")
        
        # Calculate crop dimensions
        target_ratio = 9 / 16
        crop_w = int(orig_h * target_ratio)
        crop_h = orig_h
        out_w, out_h = 1080, 1920
        
        # MediaPipe Face Mesh settings
        lip_threshold = self.mediapipe_settings.get("lip_activity_threshold", 0.15)
        switch_threshold = self.mediapipe_settings.get("switch_threshold", 0.3)
        min_shot_duration = self.mediapipe_settings.get("min_shot_duration", 90)
        center_weight = self.mediapipe_settings.get("center_weight", 0.3)

        # Audio envelope: the ground-truth "someone is talking" signal used to
        # gate lip-movement scores and drive speaker switches.
        audio_env = self._extract_audio_envelope(input_path, total_frames, fps)

        # First pass: analyze frames with MediaPipe (shared audio-gated helper)
        self.log("  Pass 1: Analyzing lip movements + audio activity...")
        crop_positions, face_activities, _face_y = self._mediapipe_analyze_pass1(
            cap, orig_w, orig_h, total_frames, crop_w, center_weight, audio_env
        )

        self.log(f"  Analyzed {len(crop_positions)} frames with MediaPipe")

        # Stabilize positions with shot-based switching
        crop_positions = self._stabilize_positions_with_activity(
            crop_positions,
            face_activities,
            min_shot_duration,
            switch_threshold,
            audio_env,
        )
        
        # Second pass: create video
        self.log("  Pass 2: Creating portrait video...")
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        temp_video = tempfile.NamedTemporaryFile(suffix='.mkv', delete=False).name
        
        out = self._LosslessWriter(self, temp_video, fps, (out_w, out_h))
        
        if not out.isOpened():
            cap.release()
            raise Exception(f"Failed to create VideoWriter: {temp_video}")
        
        frame_idx = 0
        while True:
            if self.is_cancelled():
                cap.release()
                out.release()
                try:
                    os.unlink(temp_video)
                except:
                    pass
                raise Exception("Cancelled by user")
            
            ret, frame = cap.read()
            if not ret:
                break
            
            crop_x = crop_positions[frame_idx] if frame_idx < len(crop_positions) else crop_positions[-1]
            cropped = frame[0:crop_h, crop_x:crop_x+crop_w]
            resized = cv2.resize(cropped, (out_w, out_h), interpolation=cv2.INTER_LANCZOS4)
            out.write(resized)
            
            frame_idx += 1
            
            if frame_idx % 30 == 0:
                self.log(f"    Created {frame_idx}/{total_frames} frames...")
        
        cap.release()
        out.release()
        
        # Verify temp video was created
        if not os.path.exists(temp_video) or os.path.getsize(temp_video) < 1000:
            raise Exception(f"Failed to create temp video: {temp_video}")
        
        # Merge with audio using GPU/CPU encoder
        self.log("  Pass 3: Merging audio...")
        encoder_args = self.get_video_encoder_args()
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", temp_video,
            "-i", input_path,
            *encoder_args,
            "-c:a", "aac", "-b:a", "192k",
            "-map", "0:v:0", "-map", "1:a:0",
            "-shortest",
            output_path
        ]
        self.log_ffmpeg_command(cmd, "Portrait Merge Audio (MediaPipe)")
        self._run_ffmpeg_subprocess(cmd)
        
        # Cleanup
        try:
            os.unlink(temp_video)
        except:
            pass
    
    def _extract_audio_envelope(self, input_path: str, total_frames: int, fps: float) -> list:
        """Extract a per-video-frame audio energy envelope.

        Returns a list of length ``total_frames`` of normalized RMS energy in
        [0, 1], aligned to video timestamps. This is the ground-truth signal for
        "someone is talking right now": lip movement alone is noisy (a face can
        move its mouth while silent, or yawn), but audio energy + lip movement
        together pinpoint the active speaker reliably.

        Falls back to an all-ones envelope if audio extraction fails, so the
        pipeline degrades gracefully to lip-only detection.
        """
        if total_frames <= 0 or fps <= 0:
            return [1.0] * max(total_frames, 1)

        try:
            wav_file = tempfile.NamedTemporaryFile(suffix='.wav', delete=False).name
            cmd = [
                self.ffmpeg_path, "-y",
                "-i", input_path,
                "-vn",
                "-acodec", "pcm_s16le",
                "-ar", "16000",
                "-ac", "1",
                wav_file,
            ]
            result = subprocess.run(cmd, capture_output=True, text=True,
                                    creationflags=SUBPROCESS_FLAGS)
            if result.returncode != 0 or not os.path.exists(wav_file):
                if os.path.exists(wav_file):
                    try:
                        os.unlink(wav_file)
                    except OSError:
                        pass
                self.log("  [FaceTrack] Audio envelope unavailable (no audio), using lip-only detection")
                return [1.0] * total_frames

            # Read raw PCM samples without external deps (numpy handles the rest)
            with open(wav_file, "rb") as f:
                f.read(44)  # skip 44-byte WAV header
                raw = f.read()
            try:
                os.unlink(wav_file)
            except OSError:
                pass

            samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            if samples.size == 0:
                self.log("  [FaceTrack] Empty audio, using lip-only detection")
                return [1.0] * total_frames

            sample_rate = 16000
            samples_per_frame = sample_rate / fps
            envelope = []
            for i in range(total_frames):
                start = int(i * samples_per_frame)
                end = int((i + 1) * samples_per_frame)
                chunk = samples[start:end]
                if chunk.size == 0:
                    envelope.append(envelope[-1] if envelope else 0.0)
                else:
                    rms = float(np.sqrt(np.mean(chunk ** 2)))
                    envelope.append(rms)

            # Normalize to [0, 1] against a robust high percentile so a single
            # loud spike doesn't compress everything else into near-zero.
            arr = np.array(envelope)
            floor = float(np.percentile(arr, 30))
            ceil = float(np.percentile(arr, 95))
            span = ceil - floor
            if span < 1e-5:
                normalized = np.ones_like(arr)
            else:
                normalized = np.clip((arr - floor) / span, 0.0, 1.0)

            # Temporal smoothing to avoid per-frame energy spikes flickering.
            kernel = max(3, int(fps * 0.15))  # ~150ms window
            if kernel > 1 and normalized.size >= kernel:
                kernel = np.ones(kernel) / kernel
                normalized = np.convolve(normalized, kernel, mode="same")

            self.log(f"  [FaceTrack] Audio envelope ready: {total_frames} frames, "
                     f"mean energy {float(np.mean(normalized)):.2f}")
            return [min(1.0, max(0.0, float(v))) for v in normalized]
        except Exception as e:
            self.log(f"  [FaceTrack] Audio envelope failed ({e}), using lip-only detection")
            return [1.0] * total_frames

    def _calculate_lip_activity(self, face_landmarks, frame_width, frame_height, prev_state=None):
        """Movement-dominant lip-activity score.

        Returns ``(score, state)`` where ``state`` carries the feature vector to
        compare against on the next frame.

        Previous implementation scored ``static_mouth_shape * 0.4 + tiny_delta * 0.6``.
        Because the static aspect-ratio term dominated (a naturally open mouth
        scored high even when silent) while the real talking signal (``delta``)
        was numerically tiny, the "active speaker" was often just the person
        whose mouth hung open. This rewrite:
          * builds a multi-landmark feature each frame (lip height + corner
            vertical/horizontal position + inner-mouth openness),
          * scores only the CHANGE of that feature vs the previous frame
            (actual talking motion), scaled to a comparable range,
          * keeps a tiny static term just so a held-open mouth isn't zero.
        """
        # Landmarks: 13/14 outer upper/lower lip center; 0/17/13/14 vertical;
        # 61/291 mouth corners; 78/191 inner lip for finer openness.
        upper_lip = face_landmarks[13]
        lower_lip = face_landmarks[14]
        mouth_left = face_landmarks[61]
        mouth_right = face_landmarks[291]
        inner_top = face_landmarks[78]
        inner_bot = face_landmarks[191]

        # Feature vector (all in normalized landmark units).
        open_h = abs(upper_lip.y - lower_lip.y)       # outer mouth height
        corner_y = (mouth_left.y + mouth_right.y) * 0.5  # corner verticality
        mouth_w = abs(mouth_left.x - mouth_right.x)   # corner span
        inner_open = abs(inner_top.y - inner_bot.y)   # inner openness

        feat = [open_h, corner_y, mouth_w, inner_open]

        if prev_state is not None and "feat" in prev_state:
            prev_feat = prev_state["feat"]
            deltas = [abs(a - b) for a, b in zip(feat, prev_feat)]
            # Weighted movement: height + inner openness matter most for speech.
            weights = [0.34, 0.16, 0.16, 0.34]
            movement = sum(d * w for d, w in zip(deltas, weights))
            # Scale: deltas are ~0.01-0.06 during speech; multiply to ~[0,1].
            scaled = min(1.0, movement * 22.0)
        else:
            # No previous frame yet — assume low activity.
            scaled = 0.0

        # Tiny static context so a talking-but-just-opened mouth isn't zero,
        # but never enough to outweigh actual movement.
        static_ctx = min(1.0, open_h * 1.5) * 0.08
        score = min(1.0, scaled * 0.92 + static_ctx)

        return score, {"feat": feat}

    # Maximum number of speaker tracks kept across frames, and the matching
    # radius (fraction of frame width) for assigning a detected face to an
    # existing track. Keeps per-face lip state meaningful across frames.
    _MAX_TRACKS = 4
    _TRACK_MATCH_DIST = 0.15

    def _mediapipe_analyze_pass1(self, cap, orig_w, orig_h, total_frames,
                                 crop_w, center_weight, audio_env,
                                 progress_callback=None):
        """Shared MediaPipe pass-1 analysis.

        Reads every frame once and returns ``(crop_positions, face_activities)``:

        * ``crop_positions``: per-frame crop x (already no-face-held).
        * ``face_activities``: per-frame audio-gated talking score for the
          selected face — the ground-truth signal ``_stabilize_*`` uses to
          decide speaker switches.

        Active-speaker selection, in priority order:
          1. Spatial face tracking — each detected face is matched to the
             nearest existing "track" so per-face lip state (and rolling
             smoothing) stays attached to the same person frame-to-frame
             instead of leaking across speakers.
          2. Movement-dominant lip activity (see ``_calculate_lip_activity``),
             smoothed over a short rolling window per track.
          3. Audio gating — the smoothed lip score is multiplied by the audio
             energy envelope for that frame, so a silently mouth-moving face
             cannot win over the person actually speaking.
          4. A light center bias (``center_weight``) breaks ties toward the
             frame center when activity is ambiguous.
        """
        from collections import deque

        crop_positions = []
        face_activities = []
        face_y_positions = []
        frame_count = 0
        last_log_time = 0
        import time

        # Each track: {"x": last_x, "state": lip_state, "buf": deque(maxlen=5)}
        tracks = []

        def _match_or_track(fx, fy):
            best_t = None
            best_d = self._TRACK_MATCH_DIST * orig_w
            for t in tracks:
                d = ((t["x"] - fx) ** 2 + (t["y"] - fy) ** 2) ** 0.5
                if d < best_d:
                    best_d = d
                    best_t = t
            if best_t is not None:
                best_t["x"] = fx
                best_t["y"] = fy
                return best_t
            if len(tracks) >= self._MAX_TRACKS:
                # Reuse the oldest/least-recent track slot.
                best_t = tracks.pop(0)
                best_t["x"] = fx
                best_t["y"] = fy
                best_t["state"] = None
                best_t["buf"].clear()
                return best_t
            t = {"x": fx, "y": fy, "state": None, "buf": deque(maxlen=5)}
            tracks.append(t)
            return t

        import mediapipe as mp
        _timestamp_ms = 0
        last_good_face_x = None
        best_face_y = 0.0
        no_face_count = 0

        while True:
            if self.is_cancelled():
                cap.release()
                raise Exception("Cancelled by user")

            ret, frame = cap.read()
            if not ret:
                break

            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
            _timestamp_ms += 33  # ~30 fps
            results = self.mp_face_mesh.detect_for_video(mp_img, _timestamp_ms)

            # Hold the last known speaker position while no face is found.
            if last_good_face_x is not None:
                best_face_x = last_good_face_x
            else:
                best_face_x = orig_w / 2
            max_activity = 0.0
            audio_gate = audio_env[frame_count] if frame_count < len(audio_env) else 1.0

            if results.face_landmarks:
                faces_data = []
                for face_landmarks in results.face_landmarks:
                    face_x = face_landmarks[1].x * orig_w
                    face_y = face_landmarks[1].y * orig_h
                    track = _match_or_track(face_x, face_y)

                    # Movement-dominant lip score, carrying per-track state.
                    activity, state = self._calculate_lip_activity(
                        face_landmarks, orig_w, orig_h, track["state"]
                    )
                    track["state"] = state
                    track["buf"].append(activity)
                    smooth_lip = sum(track["buf"]) / len(track["buf"])

                    # Audio gate: talking requires actual sound at this frame.
                    gated = smooth_lip * (0.25 + 0.75 * audio_gate)

                    center_score = 1.0 - abs(face_x - orig_w / 2) / (orig_w / 2)
                    combined = gated * (1 - center_weight) + center_score * center_weight

                    faces_data.append({
                        "x": face_x,
                        "y": face_y,
                        "activity": gated,
                        "combined": combined,
                    })

                if faces_data:
                    best = max(faces_data, key=lambda f: f["combined"])
                    best_face_x = best["x"]
                    best_face_y = best["y"]
                    max_activity = best["activity"]
                    last_good_face_x = best_face_x
                    no_face_count = 0
            else:
                no_face_count += 1
                if no_face_count > 60 and last_good_face_x is not None:
                    best_face_x = orig_w / 2

            crop_x = int(best_face_x - crop_w / 2)
            crop_x = max(0, min(crop_x, orig_w - crop_w))
            crop_positions.append(crop_x)
            face_activities.append(max_activity)
            face_y_positions.append(best_face_y)

            frame_count += 1

            current_time = time.time()
            if frame_count % 30 == 0 or (current_time - last_log_time) > 2:
                msg = f"    Pass 1: {frame_count}/{total_frames} frames analyzed"
                if progress_callback is not None:
                    progress = (frame_count / total_frames) * 0.4
                    print(f"[DEBUG] Pass 1 progress: {progress*100:.1f}% "
                          f"({frame_count}/{total_frames} frames)")
                    sys.stdout.flush()
                    progress_callback(progress)
                else:
                    self.log(msg)
                last_log_time = current_time

        return crop_positions, face_activities, face_y_positions

    def _stabilize_positions_with_activity(self, positions, activities, min_shot_duration,
                                           switch_threshold, audio_env=None):
        """Stabilize crop positions while keeping the active speaker in frame.

        Tracks the current speaker continuously and only commits a deliberate
        camera "cut" to a NEW speaker once they have been talking (audio + lip),
        far enough away, for a sustained window.

        Improvements over the earlier static-median version:
          * Audio is the PRIMARY "is someone talking" signal when available
            (``audio_env``). A speaker switch is only allowed while there is
            real audio energy, so silent mouth-movers and detection noise can't
            trigger a cut.
          * Hysteresis DECAYS instead of hard-resetting: a brief micro-pause in
            speech no longer wipes the accumulated candidate evidence, so real
            speaker changes actually commit (the old hard-reset made legitimate
            switches fail and left the crop stuck).
          * Follow-EMA smoothly tracks head movement of the current speaker.
          * Ignores momentarily-detected non-talking faces so they never steal
            the crop.
        """
        n = len(positions)
        if n == 0:
            return positions
        if n == 1:
            return list(positions)

        switch_distance = 200  # px between speakers to count as a different person
        # How many frames a far+active candidate must dominate before we cut
        # to them (~1s, capped so short clips still switch).
        hold_frames = max(8, min(min_shot_duration // 3, 30))

        def _audio_at(i):
            if audio_env is not None and i < len(audio_env):
                return audio_env[i]
            return 1.0

        # Pre-smooth raw per-frame positions with a short median window to kill
        # detection jitter while preserving real head movement.
        window = 9
        smooth_raw = []
        for i in range(n):
            s = max(0, i - window // 2)
            e = min(n, i + window // 2 + 1)
            smooth_raw.append(int(np.median(positions[s:e])))

        current_target = float(smooth_raw[0])
        shot_start = 0
        candidate_target = current_target
        candidate_score = 0.0  # accumulated evidence (decays, not reset)
        tracked = [0] * n
        tracked[0] = smooth_raw[0]

        for i in range(1, n):
            frames_in_shot = i - shot_start
            activity = activities[i] if i < len(activities) else 0.0
            audio = _audio_at(i)
            pos = smooth_raw[i]

            is_far = abs(pos - current_target) > switch_distance
            # Talking = lip activity AND audio energy (audio is the tiebreaker).
            talking = activity >= switch_threshold and audio >= 0.15

            if is_far and talking:
                # Accumulate evidence for this candidate speaker.
                if abs(pos - candidate_target) <= switch_distance * 0.6:
                    candidate_score += 1.0
                else:
                    candidate_target = float(pos)
                    candidate_score = 1.0

                if frames_in_shot >= min_shot_duration and candidate_score >= hold_frames:
                    current_target = candidate_target
                    shot_start = i
                    candidate_score = 0.0
                    candidate_target = current_target
            else:
                # DECAY instead of hard reset: a single silent/non-talking frame
                # only erodes evidence by 1, so natural speech micro-pauses
                # don't kill a legitimate speaker switch.
                if not (is_far and talking):
                    candidate_score = max(0.0, candidate_score - 1.0)

            # Follow the current speaker: track their head when they stay near
            # the current target; ignore far non-talking faces entirely.
            if abs(pos - current_target) <= switch_distance:
                current_target = current_target * 0.82 + pos * 0.18
            tracked[i] = int(round(current_target))

        # Final EMA smoothing pass for buttery, non-jittery motion.
        alpha = 0.35
        smoothed = [0] * n
        smoothed[0] = float(tracked[0])
        for i in range(1, n):
            smoothed[i] = smoothed[i - 1] * (1 - alpha) + tracked[i] * alpha

        return [int(round(x)) for x in smoothed]
    
    def add_hook(self, input_path: str, hook_text: str, output_path: str) -> float:
        """Add hook scene — delegates to add_hook_with_progress with PIL-based rendering."""
        return self.add_hook_with_progress(input_path, hook_text, output_path, lambda p: None)

    def add_hook_custom_audio(self, input_path: str, hook_text: str, output_path: str, audio_path: str) -> float:
        """Add hook scene using a user-provided audio file — delegates to add_hook_with_progress."""
        return self.add_hook_with_progress(input_path, hook_text, output_path, lambda p: None, audio_path=audio_path)

    def add_captions_api(self, input_path: str, output_path: str, audio_source: str = None, time_offset: float = 0):
        """Add CapCut-style captions using OpenAI Whisper API
        
        Args:
            input_path: Video to burn captions into (with hook)
            output_path: Output video path
            audio_source: Video to extract audio from for transcription (without hook)
            time_offset: Offset to add to all timestamps (hook duration)
        """
        
        # Use audio_source if provided, otherwise use input_path
        transcribe_source = audio_source if audio_source else input_path
        
        # Extract audio from video - use WAV format for better compatibility
        audio_file = tempfile.NamedTemporaryFile(suffix='.wav', delete=False).name
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", transcribe_source,
            "-vn",
            "-acodec", "pcm_s16le",  # PCM 16-bit WAV
            "-ar", "16000",  # 16kHz sample rate
            "-ac", "1",  # Mono
            audio_file
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
        
        if result.returncode != 0:
            self.log(f"  Warning: Audio extraction failed")
            import shutil
            shutil.copy(input_path, output_path)
            return
        
        # Check if audio file exists and has content
        if not os.path.exists(audio_file) or os.path.getsize(audio_file) < 1000:
            self.log(f"  Warning: Audio file too small or missing")
            import shutil
            shutil.copy(input_path, output_path)
            if os.path.exists(audio_file):
                os.unlink(audio_file)
            return
        
        # Get audio duration for token reporting
        probe_cmd = [self.ffmpeg_path, "-i", audio_file, "-f", "null", "-"]
        result = subprocess.run(probe_cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
        duration_match = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", result.stderr)
        audio_duration = 0
        if duration_match:
            h, m, s = duration_match.groups()
            audio_duration = int(h) * 3600 + int(m) * 60 + float(s)
            self.report_tokens(0, 0, audio_duration, 0)
            self._track_model_usage(self.whisper_model, "Caption Maker (Whisper)", audio_seconds=audio_duration)
        
        # Transcribe using Whisper API with word-level timestamps
        # (raw HTTP for proxy compatibility)
        try:
            transcript = self._whisper_transcribe_words_api(audio_file)
        except Exception as e:
            self.log(f"  Warning: Whisper API error: {e}")
            import shutil
            shutil.copy(input_path, output_path)
            os.unlink(audio_file)
            return
        
        os.unlink(audio_file)
        
        # Create ASS subtitle file with time offset for hook + user timing_offset
        to = time_offset + float(self.caption_style_settings.get("timing_offset", 0))
        ass_file = tempfile.NamedTemporaryFile(mode='w', suffix='.ass', delete=False, encoding='utf-8').name
        self.create_ass_subtitle_capcut(transcript, ass_file, to)
        
        # Burn subtitles into video using GPU/CPU encoder
        # Escape path for FFmpeg on Windows
        ass_path_escaped = ass_file.replace('\\', '/').replace(':', '\\:')
        try:
            from caption_templates import get_fonts_dir
            fonts_dir_escaped = get_fonts_dir().replace('\\', '/').replace(':', '\\:')
        except Exception:
            fonts_dir_escaped = None

        encoder_args = self.get_video_encoder_args()
        ass_filter = f"ass='{ass_path_escaped}'"
        if fonts_dir_escaped:
            ass_filter += f":fontsdir='{fonts_dir_escaped}'"
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", input_path,
            "-vf", ass_filter,
            *encoder_args,
            "-c:a", "copy",
            output_path
        ]
        
        self.log_ffmpeg_command(cmd, "Burn Captions")
        result = self._run_ffmpeg_subprocess(cmd)
        os.unlink(ass_file)
        
        if result.returncode != 0:
            self.log(f"  Warning: Caption burn failed, copying without captions")
            import shutil
            shutil.copy(input_path, output_path)
    
    def create_ass_subtitle_capcut(self, transcript, output_path: str, time_offset: float = 0,
                                   emphasis_words=None):
        """Create ASS subtitle file using the selected caption template.

        Content-Quality Feature #8: styling is driven by `caption_templates.py`
        instead of a single hardcoded CapCut style. The template is chosen via
        `self.caption_template_name` (set from config) and defaults to "capcut"
        so legacy behaviour is preserved.

        Frontend caption_style settings override template defaults:
        font, font_size, color, background_color, background_opacity,
        chunk_size, position_x/y, timing_offset.
        """
        try:
            from caption_templates import (
                get_template, render_ass_header, build_event_text, get_chunk_size,
                apply_resolved_font, apply_font_override, build_box_event_text, text_pos_prefix
            )
            tpl = apply_resolved_font(get_template(self.caption_template_name))
            tpl = apply_font_override(tpl, getattr(self, "caption_font_override", "auto"))

            # ── Override template with frontend caption_style settings ──
            cs = self.caption_style_settings or {}
            if cs.get("font"):
                tpl = dict(tpl)  # work on a copy
                tpl["fontname"] = cs["font"]
            if cs.get("font_size"):
                tpl = dict(tpl)
                tpl["fontsize"] = int(cs["font_size"])
            if cs.get("color"):
                tpl = dict(tpl)
                tpl["primary_colour"] = _hex_to_ass_color(cs["color"])
            if cs.get("background_color") or cs.get("background_opacity") is not None:
                tpl = dict(tpl)
                bg = cs.get("background_color", "#000000")
                op = cs.get("background_opacity", 0.45)
                tpl["back_colour"] = _hex_to_ass_color(bg, op)
            # Position: override alignment + margin_v if position_y is set
            if cs.get("position_y") is not None:
                tpl = dict(tpl)
                # Map position_y (0-1) to ASS alignment:
                #   top (0-0.33) → alignment 8 (top-center)
                #   middle (0.33-0.66) → alignment 5 (center)
                #   bottom (0.66-1) → alignment 2 (bottom-center)
                py = cs["position_y"]
                if py < 0.33:
                    tpl["alignment"] = 8
                    tpl["margin_v"] = int(1920 * (1 - py * 2))
                elif py < 0.66:
                    tpl["alignment"] = 5
                    tpl["margin_v"] = int(1920 * (1 - py))
                else:
                    tpl["alignment"] = 2
                    tpl["margin_v"] = int(1920 * (1 - py))
            # Animation: map frontend animation type to ASS event_tags / fade settings
            if cs.get("animation") and cs["animation"] != "none":
                tpl = dict(tpl)
                anim = cs["animation"]
                if anim == "fade":
                    tpl["fade_in"] = tpl.get("fade_in", 30)
                    tpl["fade_out"] = tpl.get("fade_out", 40)
                elif anim == "slide-up":
                    # Slide-up effect via \t() vertical move on active word
                    tpl["pop"] = True
                    tpl["pop_scale"] = 100
                    tpl["pop_bounce"] = 100
                    tpl["event_tags"] = tpl.get("event_tags", "") + "\\move(0,20,0,0,0,180)"
                elif anim == "highlight":
                    # Pure highlight coloring, no pop/bounce
                    tpl["pop"] = False
                    tpl["event_tags"] = ""
                elif anim == "typewriter":
                    # Per-word sequential, clean fade between words
                    tpl["per_word_event"] = True
                    tpl["fade_in"] = tpl.get("fade_in", 25)
                    tpl["fade_out"] = tpl.get("fade_out", 35)
                    tpl["pop"] = False
            # timing_offset is passed as time_offset parameter below

            chunk_size = get_chunk_size(tpl, self.caption_chunk_size)
            # chunk_size from caption_style overrides everything
            if cs.get("chunk_size") and cs["chunk_size"] > 0:
                chunk_size = int(cs["chunk_size"])
                tpl = dict(tpl)
                tpl["chunk_size"] = chunk_size
            ass_content = render_ass_header(tpl)
        except Exception:
            # Fallback to original hardcoded style if the module is unavailable
            tpl = None
            chunk_size = 4
            ass_content = """[Script Info]
Title: Auto-generated captions
ScriptType: v4.00+
WrapStyle: 0
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial Black,65,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,50,50,400,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        
        events = []

        # Check if we have word-level timestamps
        if hasattr(transcript, 'words') and transcript.words:
            words = transcript.words
            n_words = len(words)

            def _word_span(global_idx, current_word):
                # Clamp an event's end to the NEXT word's start so consecutive
                # events never overlap. Whisper word timestamps frequently
                # overlap (word[i].end > word[i+1].start); two overlapping
                # events on the same ASS layer render as stacked duplicate
                # lines — the "two identical caption lines" bug.
                start = current_word.start + time_offset
                if global_idx + 1 < n_words:
                    end = min(current_word.end, words[global_idx + 1].start) + time_offset
                else:
                    end = current_word.end + time_offset
                if end <= start:
                    end = start + 0.02
                return start, end

            for i in range(0, n_words, chunk_size):
                chunk = words[i:i + chunk_size]
                if not chunk:
                    continue

                if tpl is not None:
                    # Template-driven rendering (handles both per-word and
                    # chunk-only templates, including emphasis highlighting).
                    if tpl.get("per_word_event", True):
                        for j, current_word in enumerate(chunk):
                            word_start, word_end = _word_span(i + j, current_word)
                            raw_words = [w.word.strip() for w in chunk]
                            text = build_event_text(tpl, raw_words, j, emphasis_words)
                            start_ts = self.format_time(word_start)
                            end_ts = self.format_time(word_end)
                            if tpl.get("rounded_box"):
                                # Rounded capsule hugging the active word: drawn as
                                # its own lower-layer event, centered on the same
                                # anchor point as the (also repositioned) text.
                                box_text = build_box_event_text(tpl, raw_words[j])
                                if box_text:
                                    events.append({
                                        'start': start_ts,
                                        'end': end_ts,
                                        'text': box_text,
                                        'layer': 0,
                                    })
                                    text = "{" + text_pos_prefix(tpl) + "}" + text
                            events.append({
                                'start': start_ts,
                                'end': end_ts,
                                'text': text,
                                'layer': 1 if tpl.get("rounded_box") else 0,
                            })
                    else:
                        # Chunk-only template: one event per chunk, emphasis
                        # words still get bolded/coloured throughout.
                        chunk_start, _ = _word_span(i, chunk[0])
                        _, chunk_end = _word_span(i + len(chunk) - 1, chunk[-1])
                        raw_words = [w.word.strip() for w in chunk]
                        text = build_event_text(tpl, raw_words, -1, emphasis_words)
                        events.append({
                            'start': self.format_time(chunk_start),
                            'end': self.format_time(chunk_end),
                            'text': text
                        })
                else:
                    # Legacy word-by-word path (hardcoded highlight) when no template
                    for j, current_word in enumerate(chunk):
                        word_start, word_end = _word_span(i + j, current_word)
                        text_parts = []
                        for k, w in enumerate(chunk):
                            word_text = w.word.strip().upper()
                            if k == j:
                                text_parts.append(f"{{\\c&H00FFFF&}}{word_text}{{\\c&HFFFFFF&}}")
                            else:
                                text_parts.append(word_text)
                        events.append({
                            'start': self.format_time(word_start),
                            'end': self.format_time(word_end),
                            'text': " ".join(text_parts)
                        })
        
        # Fallback: use segment-level timestamps if no word timestamps
        elif hasattr(transcript, 'segments') and transcript.segments:
            segments = transcript.segments
            n_seg = len(segments)
            for si, segment in enumerate(segments):
                start = segment.get('start', 0) + time_offset
                end = segment.get('end', 0) + time_offset
                # Clamp to next segment start to avoid overlapping stacked lines
                if si + 1 < n_seg:
                    end = min(end, segments[si + 1].get('start', end) + time_offset)
                if end <= start:
                    end = start + 0.02
                text = segment.get('text', '').strip()
                if tpl is not None:
                    text = build_event_text(tpl, text.split(), -1, emphasis_words)
                else:
                    text = text.upper()
                
                if text:
                    events.append({
                        'start': self.format_time(start),
                        'end': self.format_time(end),
                        'text': text
                    })
        
        # Write events to ASS file
        for event in events:
            layer = event.get('layer', 0)
            ass_content += f"Dialogue: {layer},{event['start']},{event['end']},Default,,0,0,0,,{event['text']}\n"
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(ass_content)
    
    def format_time(self, seconds: float) -> str:
        """Convert seconds to ASS time format"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        centisecs = int((seconds % 1) * 100)
        return f"{hours}:{minutes:02d}:{secs:02d}.{centisecs:02d}"
    
    def parse_timestamp(self, ts: str) -> float:
        """Convert timestamp to seconds"""
        ts = ts.replace(",", ".")
        parts = ts.split(":")
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    
    def cleanup(self):
        """Clean up temp files and release resources"""
        if self.mp_face_mesh is not None:
            try:
                self.mp_face_mesh.close()
            except Exception:
                pass
            self.mp_face_mesh = None
        import shutil
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def run_ffmpeg_with_progress(self, cmd: list, duration: float, progress_callback):
        """Run ffmpeg command and parse progress"""
        print(f"[DEBUG] Running ffmpeg command: {' '.join(cmd[:5])}...")
        print(f"[DEBUG] Expected duration: {duration}s")
        
        # Just run ffmpeg normally without progress parsing for now
        # Progress parsing from ffmpeg is complex due to carriage returns
        # _run_ffmpeg_subprocess auto-falls-back to libx264 if a GPU encoder
        # error is detected (e.g. invalid preset on h264_qsv).
        result = self._run_ffmpeg_subprocess(cmd)
        
        # Set to 100% when done
        progress_callback(1.0)
        print(f"[DEBUG] FFmpeg completed with return code: {result.returncode}")
        
        if result.returncode != 0:
            error_msg = result.stderr if result.stderr else "Unknown FFmpeg error"
            
            # Extract the actual error (usually at the end)
            error_lines = error_msg.split('\n')
            relevant_errors = [line for line in error_lines if any(keyword in line.lower() for keyword in 
                ['error', 'invalid', 'failed', 'cannot', 'unable', 'not found', 'does not exist'])]
            
            # Get last 10 lines which usually contain the actual error
            last_lines = '\n'.join(error_lines[-10:])
            
            print(f"[FFMPEG ERROR] Full stderr:\n{error_msg}")
            self.log(f"FFmpeg command failed: {' '.join(cmd)}")
            self.log(f"FFmpeg full error output:\n{error_msg}")
            
            # Show relevant error or last lines
            if relevant_errors:
                error_summary = '\n'.join(relevant_errors[-5:])
            else:
                error_summary = last_lines
            
            raise Exception(f"FFmpeg process failed:\n{error_summary}")
    
    # ------------------------------------------------------------------
    # Auto-zoom on keyword
    # ------------------------------------------------------------------
    # Default Indonesian emphasis / curiosity / emotion triggers. When any of
    # these appear in a spoken segment, the crop punches in to draw attention.
    _KEYWORD_ZOOM_DEFAULTS = [
        "rahasia", "fakta", "penting", "bahaya", "ternyata", "nyatanya",
        "gila", "wow", "aneh", "misteri", "mengerikan", "mencekam", "seram",
        "terbesar", "termahal", "termurah", "tercepat", "terbaik", "terburuk",
        "tertinggi", "mustahil", "ajaib", "mengejutkan", "kaget", "terkejut",
        "jangan", "waspada", "perhatian", "ingat", "buktinya", "aslinya",
        "sebenarnya", "kenyataannya", "tidak", "dilarang", "terlarang",
        "kenapa", "mengapa", "bagaimana", "siapa", "kapan",
    ]

    def _get_keyword_set(self) -> set:
        """Resolve the active keyword set (custom config overrides defaults)."""
        custom = []
        src = self.keyword_zoom_settings
        if src:
            custom.extend(src.get("keywords") or [])
        words = [w.strip().lower() for w in custom if w and w.strip()]
        return set(words) if words else set(self._KEYWORD_ZOOM_DEFAULTS)

    def _build_clip_transcript_segments(self, highlight: dict):
        """Parse the session SRT and return the segments that fall inside the
        clip's time range, with timestamps rebased to clip-local seconds.

        Returns a list of dicts: ``{"start": float_sec, "end": float_sec,
        "text": str}``, or ``[]`` when no SRT is available.
        """
        srt_path = getattr(self, "srt_path", None)
        if not srt_path or not Path(srt_path).exists():
            return []

        clip_start = self.parse_timestamp(highlight["start_time"])
        clip_end = self.parse_timestamp(highlight["end_time"])

        segments = []
        try:
            with open(srt_path, "r", encoding="utf-8") as f:
                content = f.read()
        except Exception:
            return []

        # Match each SRT block: idx \n start --> end \n text
        for m in re.finditer(
            r"(\d{1,2}:\d{2}:\d{2}[.,]\d{1,3})\s*-->\s*(\d{1,2}:\d{2}:\d{2}[.,]\d{1,3})\s*\n(.*?)(?=\n\s*\d+\s*\n|\Z)",
            content, flags=re.DOTALL,
        ):
            seg_start = self.parse_timestamp(m.group(1).replace(",", "."))
            seg_end = self.parse_timestamp(m.group(2).replace(",", "."))
            text = re.sub(r"\s+", " ", m.group(3)).strip()
            if not text:
                continue
            # Keep segments overlapping the clip window
            if seg_end < clip_start or seg_start > clip_end:
                continue
            local_start = max(0.0, seg_start - clip_start)
            local_end = min(clip_end - clip_start, seg_end - clip_start)
            if local_end <= local_start:
                continue
            segments.append({"start": local_start, "end": local_end, "text": text})
        return segments

    def _detect_keyword_events(self, segments, fps, total_frames, settings):
        """Return a list of zoom events (frame ranges) triggered by keywords.

        Each event: ``{"start_frame": int, "peak_frame": int, "end_frame": int}``.
        Events are de-duplicated by ``min_gap`` and capped at ``max_inserts``.
        """
        if not segments:
            return []

        keywords = self._get_keyword_set()
        # Patterns: numbers with units, or all-caps emphasis tokens
        num_re = re.compile(
            r"\b\d+(?:[.,]\d+)?\s*(?:%|persen|juta|miliar|milyar|ribu|kali|tahun|jam|menit|detik)\b",
            re.IGNORECASE,
        )

        raw = []
        for seg in segments:
            low = seg["text"].lower()
            hit = any(kw in low for kw in keywords) or bool(num_re.search(low))
            if not hit:
                continue
            start_f = int(seg["start"] * fps)
            end_f = int(seg["end"] * fps)
            # Peak at the middle of the segment for a natural hold
            peak_f = (start_f + end_f) // 2
            raw.append((start_f, peak_f, end_f))

        if not raw:
            return []

        raw.sort()
        min_gap_frames = int(settings.get("min_gap", 2.5) * fps)
        max_inserts = int(settings.get("max_inserts", 8))

        events = []
        last_end = -10 ** 9
        for start_f, peak_f, end_f in raw:
            if start_f - last_end < min_gap_frames:
                continue  # too close to previous event
            if start_f >= total_frames:
                break
            events.append({
                "start_frame": max(0, start_f),
                "peak_frame": min(total_frames - 1, peak_f),
                "end_frame": min(total_frames - 1, end_f),
            })
            last_end = end_f
            if len(events) >= max_inserts:
                break
        return events

    def _build_zoom_timeline(self, events, total_frames, fps, settings):
        """Convert zoom events into a per-frame zoom-factor list (1.0 = idle)."""
        levels = [1.0] * total_frames
        if not events or total_frames <= 0:
            return levels

        peak = float(settings.get("zoom_factor", 1.3))
        in_frames = max(1, int(settings.get("zoom_in", 0.4) * fps))
        out_frames = max(1, int(settings.get("zoom_out", 0.5) * fps))

        def ease(t):
            # smoothstep ease-in/out
            return t * t * (3 - 2 * t)

        for ev in events:
            s, p, e = ev["start_frame"], ev["peak_frame"], ev["end_frame"]
            # Ramp up over at most in_frames, then hold at peak until end.
            up_end = min(p, s + in_frames)
            up_len = max(1, up_end - s)
            for f in range(s, up_end + 1):
                if f >= total_frames:
                    break
                t = ease(min(1.0, (f - s) / up_len))
                levels[f] = max(levels[f], 1.0 + (peak - 1.0) * t)
            # Hold at peak until the event end
            for f in range(up_end + 1, e + 1):
                if f >= total_frames:
                    break
                levels[f] = max(levels[f], peak)
            # Ramp down after the event end
            down_len = max(1, min(out_frames, max(1, total_frames - 1 - e)))
            for f in range(e + 1, min(total_frames, e + 1 + down_len)):
                t = ease(min(1.0, (f - e) / down_len))
                levels[f] = max(levels[f], peak - (peak - 1.0) * t)
        return levels

    @staticmethod
    def _smooth_zoom(levels, alpha=0.25):
        """EMA smoothing so the zoom factor doesn't jitter between frames."""
        if len(levels) <= 1:
            return levels
        out = [levels[0]]
        for v in levels[1:]:
            out.append(out[-1] * (1 - alpha) + v * alpha)
        return out

    def _build_keyword_zoom_timeline(self, highlight, total_frames, fps):
        """End-to-end: SRT segments -> keyword events -> smoothed zoom levels.

        Returns ``None`` when the feature is disabled or no SRT/keywords match
        (the caller then skips zoom entirely, preserving current behaviour).
        """
        s = self.keyword_zoom_settings
        if not s.get("enabled"):
            return None
        segments = self._build_clip_transcript_segments(highlight)
        if not segments:
            return None
        events = self._detect_keyword_events(segments, fps, total_frames, s)
        if not events:
            return None
        self.log(f"  🔍 Keyword zoom: {len(events)} emphasis moment(s) detected")
        timeline = self._build_zoom_timeline(events, total_frames, fps, s)
        return self._smooth_zoom(timeline)

    def _crop_with_zoom(self, frame, crop_x, crop_w, crop_h, orig_w, orig_h,
                        out_w, out_h, zoom, face_y, anchor_y):
        """Crop the 9:16 window, optionally punching in by ``zoom`` around the
        tracked face center (``face_y``) or a vertical ``anchor_y`` fallback.

        Returns the LANCZOS-upscaled frame ready for writing.
        """
        if zoom <= 1.001:
            cx = max(0, min(crop_x, orig_w - crop_w))
            cropped = frame[0:crop_h, cx:cx + crop_w]
            return cv2.resize(cropped, (out_w, out_h), interpolation=cv2.INTER_LANCZOS4)

        # Shrink the crop window by the zoom factor (keeps 9:16 aspect).
        # For zoom >= 1.0 the new window is always <= the frame, so frame
        # bounds are respected via the clamp below.
        new_w = max(2, int(crop_w / zoom))
        new_h = max(2, int(crop_h / zoom))

        # Horizontal center on the tracked face (same center the crop_x implies).
        center_x = crop_x + crop_w / 2.0
        # Vertical center on the face if known, else a configurable anchor.
        center_y = face_y if (face_y and face_y > 0) else orig_h * anchor_y

        zx = int(center_x - new_w / 2.0)
        zy = int(center_y - new_h / 2.0)
        zx = max(0, min(zx, orig_w - new_w))
        zy = max(0, min(zy, orig_h - new_h))

        cropped = frame[zy:zy + new_h, zx:zx + new_w]
        return cv2.resize(cropped, (out_w, out_h), interpolation=cv2.INTER_LANCZOS4)

    def _crop_positions_to_segments(self, crop_positions: list, orig_w: int,
                                     crop_w: int, fps: float) -> list[dict]:
        """Convert per-frame crop_x list to pan_segments format.

        Returns ``[{start, end, posX}, ...]`` where posX is 0–100 (percentage
        of the horizontal crop range).
        """
        if not crop_positions:
            return []

        n = len(crop_positions)
        segments: list[dict] = []
        current_start = 0.0
        current_posX = self._crop_x_to_posX(crop_positions[0], orig_w, crop_w)

        for i in range(1, n):
            posX_i = self._crop_x_to_posX(crop_positions[i], orig_w, crop_w)
            # Threshold: treat as different speaker when posX shifts >5%
            if abs(posX_i - current_posX) > 5.0:
                end_t = i / fps
                segments.append({
                    "start": round(current_start, 2),
                    "end": round(end_t, 2),
                    "posX": round(current_posX, 1),
                })
                current_start = end_t
                current_posX = posX_i

        # Final segment
        end_t = n / fps
        segments.append({
            "start": round(current_start, 2),
            "end": round(end_t, 2),
            "posX": round(current_posX, 1),
        })
        return segments

    @staticmethod
    def _crop_x_to_posX(crop_x: int, orig_w: int, crop_w: int) -> float:
        """Map a pixel crop-x back to a 0-100 posX percentage."""
        if orig_w <= crop_w:
            return 50.0
        # crop_x = center_x - crop_w/2  →  center_x = crop_x + crop_w/2
        center_x = crop_x + crop_w / 2.0
        return (center_x / orig_w) * 100.0

    @staticmethod
    def _resolve_haarcascade() -> str | None:
        """Resolve the haarcascade XML file.

        OpenCV 5 pip wheel no longer ships ``cv2.data`` XML files. This method
        checks bundled locations first, then falls back to ``cv2.data``.
        """
        import os
        base = os.path.dirname(__file__)
        candidates = [
            # 1. Bundled in project root
            os.path.join(base, "backend", "_models", "haarcascade_frontalface_default.xml"),
            os.path.join(base, "_models", "haarcascade_frontalface_default.xml"),
            # 2. OpenCV data (works for OpenCV 4, fails silently for 5)
            os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml"),
        ]
        for p in candidates:
            if os.path.exists(os.path.normpath(p)):
                return os.path.normpath(p)
        return None

    def convert_to_portrait_with_progress(self, input_path: str, output_path: str, progress_callback, keyword_zoom_levels=None, zoom_highlight=None, pan_segments: list = None):
        """Convert landscape to 9:16 portrait with speaker tracking and progress (router method)

        When *pan_segments* is a non-empty list of ``{start, end, posX}``
        dicts (from a highlight's pre-computed pan segments), the analysis
        pass is SKIPPED — crop positions are used directly.

        Returns the ``speaker_segments`` (list of ``{start, end, posX}``)
        that were used for the crop, so callers can persist them for reuse.
        """
        # ── Pre-computed pan_segments path (skip analysis pass) ──
        if pan_segments and len(pan_segments) > 0:
            self.log("  🎯 Using pre-computed pan_segments (skipping face analysis)")
            self._portrait_from_pan_segments(
                input_path, output_path, progress_callback,
                pan_segments, keyword_zoom_levels, zoom_highlight)
            return pan_segments  # already in correct format

        try:
            if self.face_tracking_mode == "mediapipe":
                self.log("  Using MediaPipe (Active Speaker Detection)")
                return self.convert_to_portrait_mediapipe_with_progress(
                    input_path, output_path, progress_callback,
                    keyword_zoom_levels, zoom_highlight)
            else:
                self.log("  Using OpenCV (Fast Mode)")
                return self.convert_to_portrait_opencv_with_progress(
                    input_path, output_path, progress_callback,
                    keyword_zoom_levels, zoom_highlight)
        except Exception as e:
            # Fallback to OpenCV if MediaPipe fails
            if self.face_tracking_mode == "mediapipe":
                self.log(f"  ⚠ MediaPipe failed: {e}")
                self.log("  Falling back to OpenCV mode...")
                return self.convert_to_portrait_opencv_with_progress(
                    input_path, output_path, progress_callback,
                    keyword_zoom_levels, zoom_highlight)
            else:
                raise
    
    def convert_to_portrait_opencv_with_progress(self, input_path: str, output_path: str, progress_callback, keyword_zoom_levels=None, zoom_highlight=None):
        """Convert landscape to 9:16 portrait with speaker tracking and progress (OpenCV)"""
        
        self.log("[DEBUG] Starting portrait conversion...")
        print("[DEBUG] Starting portrait conversion...")
        print(f"[DEBUG] Input: {input_path}")
        print(f"[DEBUG] Output: {output_path}")
        import traceback as _tb
        if input_path is None:
            print("[CRITICAL] input_path is None! Stack:")
            _tb.print_stack()
            raise Exception("Portrait conversion failed: input_path is None")
        if not os.path.exists(input_path):
            print(f"[CRITICAL] input_path does not exist: {input_path}")
            _tb.print_stack()
            raise Exception(f"Portrait conversion failed: file not found: {input_path}")
        sys.stdout.flush()
        
        cap = cv2.VideoCapture(input_path)
        if not cap.isOpened():
            raise Exception(f"Failed to open video: {input_path}")
        
        orig_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        orig_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        self.log(f"[DEBUG] Video: {orig_w}x{orig_h}, {fps}fps, {total_frames} frames")
        print(f"[DEBUG] Video: {orig_w}x{orig_h}, {fps}fps, {total_frames} frames")
        sys.stdout.flush()
        
        if total_frames == 0 or fps == 0:
            cap.release()
            raise Exception(f"Invalid video properties: {total_frames} frames, {fps} fps")
        
        # Build keyword-zoom timeline (None when disabled/no SRT/no keyword hits)
        if zoom_highlight and not keyword_zoom_levels:
            keyword_zoom_levels = self._build_keyword_zoom_timeline(zoom_highlight, total_frames, fps)
        
        # Calculate crop dimensions
        target_ratio = 9 / 16
        crop_w = int(orig_h * target_ratio)
        crop_h = orig_h
        out_w, out_h = 1080, 1920
        
        # Face detector — resolve bundled XML first (OpenCV 5 drops haarcascades)
        cascade_path = self._resolve_haarcascade()
        if cascade_path is None:
            self.log("  ⚠ Haar cascade XML not found. Using center-crop fallback (no face tracking).")
            crop_positions = [int(orig_w / 2 - crop_w / 2)] * total_frames if total_frames else [int(orig_w / 2 - crop_w / 2)]
            face_y_positions = [0.0] * len(crop_positions)
        else:
            face_cascade = cv2.CascadeClassifier(cascade_path)

            # First pass: analyze frames (0-40%)
            print("[DEBUG] Pass 1: Analyzing frames...")
            sys.stdout.flush()

            crop_positions = []
            face_y_positions = []  # tracked face center Y (for keyword-zoom centering)
            current_target = orig_w / 2
            current_face_y = 0.0
            frame_count = 0
            last_log_time = 0
            import time

            while True:
                # Check for cancellation
                if self.is_cancelled():
                    cap.release()
                    raise Exception("Cancelled by user")

                ret, frame = cap.read()
                if not ret:
                    break

                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                faces = face_cascade.detectMultiScale(gray, 1.1, 5, minSize=(50, 50))

                if len(faces) > 0:
                    # Find largest face
                    largest = max(faces, key=lambda f: f[2] * f[3])
                    current_target = largest[0] + largest[2] / 2
                    current_face_y = largest[1] + largest[3] / 2

                crop_x = int(current_target - crop_w / 2)
                crop_x = max(0, min(crop_x, orig_w - crop_w))
                crop_positions.append(crop_x)
                face_y_positions.append(current_face_y)

                frame_count += 1

                # Update progress more frequently with time-based logging
                current_time = time.time()
                if frame_count % 30 == 0 or (current_time - last_log_time) > 2:  # Every 30 frames or 2 seconds
                    progress = (frame_count / total_frames) * 0.4  # 0-40%
                    print(f"[DEBUG] Pass 1 progress: {progress*100:.1f}% ({frame_count}/{total_frames} frames)")
                    sys.stdout.flush()
                    progress_callback(progress)
                    last_log_time = current_time

        print(f"[DEBUG] Analyzed {frame_count if cascade_path else 0} frames")
        
        # Stabilize positions
        crop_positions = self.stabilize_positions(crop_positions)
        progress_callback(0.45)
        
        # Second pass: create video (45-85%)
        print("[DEBUG] Pass 2: Creating portrait video...")
        sys.stdout.flush()  # Force output
        
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        temp_video = tempfile.NamedTemporaryFile(suffix='.mkv', delete=False).name
        
        out = self._LosslessWriter(self, temp_video, fps, (out_w, out_h))
        
        if not out.isOpened():
            cap.release()
            raise Exception(f"Failed to create VideoWriter: {temp_video}")
        
        frame_idx = 0
        last_log_time = 0
        last_frame_time = time.time()
        import time
        
        while True:
            # Check for cancellation
            if self.is_cancelled():
                cap.release()
                out.release()
                try:
                    os.unlink(temp_video)
                except:
                    pass
                raise Exception("Cancelled by user")
            
            # Watchdog: check if we're stuck (no frame processed in 30 seconds)
            current_time = time.time()
            if current_time - last_frame_time > 30:
                cap.release()
                out.release()
                raise Exception(f"Portrait conversion timeout: stuck at frame {frame_idx}/{total_frames}")
            
            ret, frame = cap.read()
            if not ret:
                break
            
            last_frame_time = current_time  # Update watchdog timer
            
            crop_x = crop_positions[frame_idx] if frame_idx < len(crop_positions) else crop_positions[-1]
            zoom = 1.0
            face_y = 0.0
            if keyword_zoom_levels:
                zoom = keyword_zoom_levels[frame_idx] if frame_idx < len(keyword_zoom_levels) else keyword_zoom_levels[-1]
                face_y = face_y_positions[frame_idx] if frame_idx < len(face_y_positions) else 0.0
            resized = self._crop_with_zoom(
                frame, crop_x, crop_w, crop_h, orig_w, orig_h,
                out_w, out_h, zoom, face_y,
                self.keyword_zoom_settings.get("anchor_y", 0.40),
            )
            
            # Write frame with error checking
            success = out.write(resized)
            if not success:
                print(f"[WARNING] Failed to write frame {frame_idx}")
                sys.stdout.flush()
            
            frame_idx += 1
            
            # Update progress more frequently and with time-based logging
            if frame_idx % 30 == 0 or (current_time - last_log_time) > 2:  # Every 30 frames or 2 seconds
                progress = 0.45 + (frame_idx / total_frames) * 0.4  # 45-85%
                print(f"[DEBUG] Pass 2 progress: {progress*100:.1f}% ({frame_idx}/{total_frames} frames)")
                sys.stdout.flush()
                progress_callback(progress)
                last_log_time = current_time
        
        print(f"[DEBUG] Created {frame_idx} frames")
        sys.stdout.flush()
        
        cap.release()
        print("[DEBUG] Released VideoCapture")
        sys.stdout.flush()
        
        out.release()
        print("[DEBUG] Released VideoWriter")
        sys.stdout.flush()
        
        # Verify temp video was created
        if not os.path.exists(temp_video) or os.path.getsize(temp_video) < 1000:
            raise Exception(f"Failed to create temp video: {temp_video}")
        
        print(f"[DEBUG] Temp video size: {os.path.getsize(temp_video)} bytes")
        sys.stdout.flush()
        
        progress_callback(0.85)
        
        # Merge with audio (85-100%) using GPU/CPU encoder
        print("[DEBUG] Pass 3: Merging audio...")
        sys.stdout.flush()
        
        duration = total_frames / fps if fps > 0 else 60
        encoder_args = self.get_video_encoder_args()
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", temp_video,
            "-i", input_path,
            *encoder_args,
            "-c:a", "aac", "-b:a", "192k",
            "-map", "0:v:0", "-map", "1:a:0",
            "-shortest",
            output_path
        ]
        
        # Run without progress parsing for audio merge (quick operation)
        print(f"[DEBUG] Running audio merge command...")
        sys.stdout.flush()
        
        self.log_ffmpeg_command(cmd, "Portrait Merge Audio (with progress)")
        result = self._run_ffmpeg_subprocess(cmd)
        
        if result.returncode != 0:
            print(f"[FFMPEG ERROR] {result.stderr}")
            sys.stdout.flush()
            raise Exception("Audio merge failed")
        
        print("[DEBUG] Audio merge complete")
        sys.stdout.flush()
        
        progress_callback(1.0)
        print("[DEBUG] Portrait conversion complete")
        sys.stdout.flush()

        # Cleanup temp video
        try:
            os.unlink(temp_video)
            print("[DEBUG] Cleaned up temp video")
            sys.stdout.flush()
        except Exception as e:
            print(f"[WARNING] Failed to cleanup temp video: {e}")
            sys.stdout.flush()

        # Return speaker_segments from the OpenCV pass for reuse
        return self._crop_positions_to_segments(
            crop_positions, orig_w, crop_w, fps)

    def _portrait_from_pan_segments(self, input_path: str, output_path: str,
                                     progress_callback, pan_segments: list,
                                     keyword_zoom_levels=None, zoom_highlight=None):
        """Direct 9:16 crop using pre-computed pan_segments (skip analysis pass)."""
        import time as _time

        cap = cv2.VideoCapture(input_path)
        if not cap.isOpened():
            raise Exception(f"Failed to open video: {input_path}")

        orig_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        orig_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        if total_frames == 0 or fps == 0:
            cap.release()
            raise Exception(f"Invalid video: {total_frames} frames, {fps} fps")

        target_ratio = 9 / 16
        crop_w = int(orig_h * target_ratio)
        out_w, out_h = 1080, 1920

        if zoom_highlight and not keyword_zoom_levels:
            keyword_zoom_levels = self._build_keyword_zoom_timeline(zoom_highlight, total_frames, fps)

        # ── Build per-frame posX from pan_segments ──
        segments = sorted(pan_segments, key=lambda s: s["start"])
        seg_idx = 0
        crop_positions = []
        for fi in range(total_frames):
            t = fi / fps
            # Advance segment pointer
            while seg_idx + 1 < len(segments) and t >= segments[seg_idx + 1]["start"]:
                seg_idx += 1
            seg = segments[seg_idx]
            # posX is 0-100 percentage of horizontal position
            # 0 = far left speaker, 100 = far right speaker
            # Invert: posX=0 means crop_x=0, posX=100 means crop_x=orig_w-crop_w
            center_x = (seg["posX"] / 100.0) * orig_w
            crop_x = int(center_x - crop_w / 2)
            crop_x = max(0, min(crop_x, orig_w - crop_w))
            crop_positions.append(crop_x)

        progress_callback(0.05)

        # ── Stabilize ──
        crop_positions = self.stabilize_positions(crop_positions)
        progress_callback(0.10)

        # ── Write output ──
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        temp_video = tempfile.NamedTemporaryFile(suffix='.mkv', delete=False).name
        out = self._LosslessWriter(self, temp_video, fps, (out_w, out_h))
        if not out.isOpened():
            cap.release()
            raise Exception(f"Failed to create VideoWriter: {temp_video}")

        frame_idx = 0
        anchor_y = 0.5
        kwz = keyword_zoom_levels or []
        last_log_time = 0
        while True:
            if self.is_cancelled():
                cap.release()
                out.release()
                try:
                    os.unlink(temp_video)
                except Exception:
                    pass
                raise Exception("Cancelled by user")

            ret, frame = cap.read()
            if not ret:
                break

            zoom = kwz[frame_idx] if frame_idx < len(kwz) else 1.0
            face_y = 0.0  # pan_segments doesn't carry face_y
            crop_x = crop_positions[frame_idx] if frame_idx < len(crop_positions) else 0
            result = self._crop_with_zoom(frame, crop_x, crop_w, orig_h, orig_w,
                                           orig_h, out_w, out_h, zoom,
                                           face_y, anchor_y)
            out.write(result)
            frame_idx += 1

            now = _time.time()
            if frame_idx % 30 == 0 or (now - last_log_time) > 2:
                p = min(0.85, 0.10 + (frame_idx / total_frames) * 0.75)
                progress_callback(p)
                last_log_time = now

        cap.release()
        out.release()

        # ── Merge audio ──
        progress_callback(0.88)
        encoder_args = self.get_video_encoder_args()
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", temp_video,
            "-i", input_path,
            "-c:v", encoder_args[1],
            "-preset", "fast",
            "-crf", "18",
            "-c:a", "aac", "-b:a", "192k",
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-shortest",
            output_path,
        ]
        self.log_ffmpeg_command(cmd, "Portrait from pan_segments (merge audio)")
        result = self._run_ffmpeg_subprocess(cmd)
        if result.returncode != 0:
            raise Exception("Audio merge failed in pan_segments portrait")
        progress_callback(1.0)
        try:
            os.unlink(temp_video)
        except Exception:
            pass

    def convert_to_portrait_mediapipe_with_progress(self, input_path: str, output_path: str, progress_callback, keyword_zoom_levels=None, zoom_highlight=None):
        """Convert landscape to 9:16 portrait with active speaker detection and progress (MediaPipe)"""
        
        import traceback as _tb
        if input_path is None:
            print("[CRITICAL][MediaPipe] input_path is None! Stack:")
            _tb.print_stack()
            raise Exception("MediaPipe portrait conversion failed: input_path is None")
        if not os.path.exists(input_path):
            print(f"[CRITICAL][MediaPipe] file not found: {input_path}")
            _tb.print_stack()
            raise Exception(f"MediaPipe portrait conversion failed: file not found: {input_path}")
        
        # Initialize MediaPipe
        self._init_mediapipe()
        
        self.log("[DEBUG] Starting MediaPipe portrait conversion...")
        print("[DEBUG] Starting MediaPipe portrait conversion...")
        sys.stdout.flush()
        
        cap = cv2.VideoCapture(input_path)
        if not cap.isOpened():
            raise Exception(f"Failed to open video: {input_path}")
        
        orig_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        orig_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        self.log(f"[DEBUG] Video: {orig_w}x{orig_h}, {fps}fps, {total_frames} frames")
        print(f"[DEBUG] Video: {orig_w}x{orig_h}, {fps}fps, {total_frames} frames")
        sys.stdout.flush()
        
        if total_frames == 0 or fps == 0:
            cap.release()
            raise Exception(f"Invalid video properties: {total_frames} frames, {fps} fps")
        
        # Build keyword-zoom timeline (None when disabled/no SRT/no keyword hits)
        if zoom_highlight and not keyword_zoom_levels:
            keyword_zoom_levels = self._build_keyword_zoom_timeline(zoom_highlight, total_frames, fps)
        
        # Calculate crop dimensions
        target_ratio = 9 / 16
        crop_w = int(orig_h * target_ratio)
        crop_h = orig_h
        out_w, out_h = 1080, 1920
        
        # MediaPipe settings
        lip_threshold = self.mediapipe_settings.get("lip_activity_threshold", 0.15)
        switch_threshold = self.mediapipe_settings.get("switch_threshold", 0.3)
        min_shot_duration = self.mediapipe_settings.get("min_shot_duration", 90)
        center_weight = self.mediapipe_settings.get("center_weight", 0.3)

        # Audio envelope: the ground-truth "someone is talking" signal used to
        # gate lip-movement scores and drive speaker switches.
        audio_env = self._extract_audio_envelope(input_path, total_frames, fps)

        # First pass: analyze frames with MediaPipe (0-40%) — shared helper
        print("[DEBUG] Pass 1: Analyzing lip movements + audio activity with MediaPipe...")
        sys.stdout.flush()

        crop_positions, face_activities, face_y_positions = self._mediapipe_analyze_pass1(
            cap, orig_w, orig_h, total_frames, crop_w, center_weight, audio_env,
            progress_callback=progress_callback,
        )

        print(f"[DEBUG] Analyzed {len(crop_positions)} frames with MediaPipe")
        sys.stdout.flush()

        # Stabilize positions (40-45%)
        progress_callback(0.4)
        crop_positions = self._stabilize_positions_with_activity(
            crop_positions,
            face_activities,
            min_shot_duration,
            switch_threshold,
            audio_env,
        )
        progress_callback(0.45)
        
        # Second pass: create video (45-85%)
        print("[DEBUG] Pass 2: Creating portrait video...")
        sys.stdout.flush()
        
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        temp_video = tempfile.NamedTemporaryFile(suffix='.mkv', delete=False).name
        
        out = self._LosslessWriter(self, temp_video, fps, (out_w, out_h))
        
        if not out.isOpened():
            cap.release()
            raise Exception(f"Failed to create VideoWriter: {temp_video}")
        
        frame_idx = 0
        last_log_time = 0
        last_frame_time = time.time()
        
        while True:
            if self.is_cancelled():
                cap.release()
                out.release()
                try:
                    os.unlink(temp_video)
                except:
                    pass
                raise Exception("Cancelled by user")
            
            current_time = time.time()
            if current_time - last_frame_time > 30:
                cap.release()
                out.release()
                raise Exception(f"Portrait conversion timeout: stuck at frame {frame_idx}/{total_frames}")
            
            ret, frame = cap.read()
            if not ret:
                break
            
            last_frame_time = current_time
            
            crop_x = crop_positions[frame_idx] if frame_idx < len(crop_positions) else crop_positions[-1]
            zoom = 1.0
            face_y = 0.0
            if keyword_zoom_levels:
                zoom = keyword_zoom_levels[frame_idx] if frame_idx < len(keyword_zoom_levels) else keyword_zoom_levels[-1]
                face_y = face_y_positions[frame_idx] if frame_idx < len(face_y_positions) else 0.0
            resized = self._crop_with_zoom(
                frame, crop_x, crop_w, crop_h, orig_w, orig_h,
                out_w, out_h, zoom, face_y,
                self.keyword_zoom_settings.get("anchor_y", 0.40),
            )
            
            success = out.write(resized)
            if not success:
                print(f"[WARNING] Failed to write frame {frame_idx}")
                sys.stdout.flush()
            
            frame_idx += 1
            
            if frame_idx % 30 == 0 or (current_time - last_log_time) > 2:
                progress = 0.45 + (frame_idx / total_frames) * 0.4
                print(f"[DEBUG] Pass 2 progress: {progress*100:.1f}% ({frame_idx}/{total_frames} frames)")
                sys.stdout.flush()
                progress_callback(progress)
                last_log_time = current_time
        
        print(f"[DEBUG] Created {frame_idx} frames")
        sys.stdout.flush()
        
        cap.release()
        out.release()
        
        if not os.path.exists(temp_video) or os.path.getsize(temp_video) < 1000:
            raise Exception(f"Failed to create temp video: {temp_video}")
        
        print(f"[DEBUG] Temp video size: {os.path.getsize(temp_video)} bytes")
        sys.stdout.flush()
        
        progress_callback(0.85)
        
        # Merge with audio (85-100%) using GPU/CPU encoder
        print("[DEBUG] Pass 3: Merging audio...")
        sys.stdout.flush()
        
        encoder_args = self.get_video_encoder_args()
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", temp_video,
            "-i", input_path,
            *encoder_args,
            "-c:a", "aac", "-b:a", "192k",
            "-map", "0:v:0", "-map", "1:a:0",
            "-shortest",
            output_path
        ]
        
        self.log_ffmpeg_command(cmd, "MediaPipe Portrait Merge Audio")
        result = self._run_ffmpeg_subprocess(cmd)
        
        if result.returncode != 0:
            print(f"[FFMPEG ERROR] {result.stderr}")
            sys.stdout.flush()
            raise Exception("Audio merge failed")
        
        print("[DEBUG] Audio merge complete")
        sys.stdout.flush()
        
        progress_callback(1.0)
        print("[DEBUG] MediaPipe portrait conversion complete")
        sys.stdout.flush()
        
        # Cleanup
        try:
            os.unlink(temp_video)
            print("[DEBUG] Cleaned up temp video")
            sys.stdout.flush()
        except Exception as e:
            print(f"[WARNING] Failed to cleanup temp video: {e}")
            sys.stdout.flush()

        # Return speaker_segments so callers can persist for reuse
        return self._crop_positions_to_segments(
            crop_positions, orig_w, crop_w, fps)
    
    def add_hook_with_progress(self, input_path: str, hook_text: str, output_path: str, progress_callback, audio_path: str = None) -> float:
        """Add hook scene at the beginning with progress tracking.
        
        If audio_path is provided, use that audio file instead of generating TTS.
        """
        if audio_path:
            self.log(f"  Using custom audio: {audio_path}")
            progress_callback(0.1)
            tts_file = audio_path
            probe_cmd = [self.ffmpeg_path, "-i", tts_file, "-f", "null", "-"]
            result = subprocess.run(probe_cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
            duration_match = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", result.stderr)
            if duration_match:
                h, m, s = duration_match.groups()
                hook_duration = int(h) * 3600 + int(m) * 60 + float(s) + 0.5
            else:
                hook_duration = 3.0
            progress_callback(0.2)
        else:
            # Report TTS character usage
            self.report_tokens(0, 0, 0, len(hook_text))
            self._track_model_usage(self.tts_model, "Hook Voice (TTS)", tts_chars=len(hook_text))
            
            # Generate TTS audio (10% progress)
            progress_callback(0.1)
            try:
                if getattr(self, "tts_provider", "openai") == "elevenlabs":
                    audio_bytes = self._generate_tts_elevenlabs(hook_text)
                else:
                    tts_kwargs = self._build_tts_kwargs(hook_text)
                    tts_response = self.tts_client.audio.speech.create(**tts_kwargs)
                    audio_bytes = tts_response.content
            except APIConnectionError as e:
                self.log(f"  ❌ TTS API Connection Error: Could not connect to {self.tts_client.base_url}")
                raise Exception(f"TTS API connection failed!\n\nCould not connect to: {self.tts_client.base_url}\nError: {e}")
            except RateLimitError as e:
                self.log(f"  ❌ TTS API Rate Limit: {e}")
                raise Exception(f"TTS API rate limit exceeded!\n\nPlease wait a moment and try again.\nDetails: {e}")
            except APIStatusError as e:
                self.log(f"  ❌ TTS API Error (HTTP {e.status_code}): {e.message}")
                self.log(f"     Model: {self.tts_model}, Base URL: {self.tts_client.base_url}")
                raise Exception(
                    f"TTS (Hook) API Error!\n\n"
                    f"Status: {e.status_code}\n"
                    f"Message: {e.message}\n"
                    f"Model: {self.tts_model}\n"
                    f"Base URL: {self.tts_client.base_url}\n\n"
                    f"Check your Hook Maker API settings."
                )
            except Exception as e:
                self.log(f"  ❌ TTS API Unexpected Error: {type(e).__name__}: {e}")
                raise Exception(f"TTS (Hook) generation failed!\n\nError: {type(e).__name__}: {e}\nModel: {self.tts_model}")
            
            tts_file = tempfile.NamedTemporaryFile(suffix='.mp3', delete=False).name
            with open(tts_file, 'wb') as f:
                f.write(audio_bytes)
            
            progress_callback(0.2)
            
            # Get TTS duration using ffprobe
            probe_cmd = [
                self.ffmpeg_path, "-i", tts_file,
                "-f", "null", "-"
            ]
            result = subprocess.run(probe_cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
            duration_match = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", result.stderr)
            
            if duration_match:
                h, m, s = duration_match.groups()
                hook_duration = int(h) * 3600 + int(m) * 60 + float(s) + 0.5
            else:
                hook_duration = 3.0
        
        # Format hook text
        hook_upper = hook_text.upper()
        words = hook_upper.split()
        
        lines = []
        current_line = []
        for word in words:
            current_line.append(word)
            if len(current_line) >= 3:
                lines.append(' '.join(current_line))
                current_line = []
        if current_line:
            lines.append(' '.join(current_line))
        
        # Get input video info
        probe_cmd = [self.ffmpeg_path, "-i", input_path]
        result = subprocess.run(probe_cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
        
        fps_match = re.search(r'(\d+(?:\.\d+)?)\s*fps', result.stderr)
        fps = float(fps_match.group(1)) if fps_match else 30
        
        res_match = re.search(r'(\d{3,4})x(\d{3,4})', result.stderr)
        if res_match:
            width, height = int(res_match.group(1)), int(res_match.group(2))
        else:
            width, height = 1080, 1920
        
        progress_callback(0.3)
        
        # Create hook video in our temp directory
        hook_video = str(self.temp_dir / f"hook_{int(time.time() * 1000)}.mp4")
        
        # Parse hook style + animation mode early (needed by both bg + overlay).
        # Animation mode: ken_burns (slow zoom bg), pop (text pop-in + fade),
        # or both. Empty / "none" = static (legacy).
        style = self.hook_style_settings or {}
        animation = (style.get("animation") or "ken_burns+pop").lower().strip()
        use_ken_burns = ("ken" in animation) or ("zoom" in animation)
        use_pop = "pop" in animation
        
        # Total output frames for the hook scene (used by zoompan animation)
        total_frames = max(1, int(hook_duration * fps))
        
        # Use a simpler approach: create static image with text, then combine with audio
        # This avoids complex FFmpeg filter escaping issues
        
        # First, create the hook background video.
        # Modern mode: Ken Burns slow-zoom on the frozen opening frame.
        # Legacy mode: static frozen frame loop.
        bg_video = str(self.temp_dir / f"hook_bg_{int(time.time() * 1000)}.mp4")
        
        encoder_args = self.get_video_encoder_args()
        if use_ken_burns:
            # Slow zoom-in toward center; clamp to 1.16x by the end.
            bg_vf = (
                f"trim=0:0.04,setpts=PTS-STARTPTS,"
                f"zoompan=z='min(zoom+0.0009,1.16)':"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={total_frames}:s={width}x{height}:fps={fps}"
            )
            bg_cmd = [
                self.ffmpeg_path, "-y",
                "-i", input_path,
                "-vf", bg_vf,
                "-t", str(hook_duration),
                *encoder_args,
                "-pix_fmt", "yuv420p",
                "-an",
                bg_video
            ]
        else:
            bg_cmd = [
                self.ffmpeg_path, "-y",
                "-i", input_path,
                "-vf", f"trim=0:0.04,loop=loop=-1:size=1:start=0,setpts=N/{fps}/TB",
                "-t", str(hook_duration),
                *encoder_args,
                "-r", str(fps),
                "-s", f"{width}x{height}",
                "-pix_fmt", "yuv420p",
                "-an",
                bg_video
            ]
        
        self.log_ffmpeg_command(bg_cmd, "Create Hook Background")
        result = self._run_ffmpeg_subprocess(bg_cmd)
        if result.returncode != 0:
            self.log(f"Failed to create background video: {result.stderr}")
            raise Exception("Failed to create background video")
        
        # Verify background video was created successfully
        if not os.path.exists(bg_video) or os.path.getsize(bg_video) < 1000:
            raise Exception("Background video was not created properly")
        
        # === Render hook overlay using PIL (supports user-customized font, colors, corners) ===
        from PIL import Image, ImageDraw, ImageFont

        raw_font_size = style.get("font_size", 42)
        # Support both old ratio config (< 1) and new px config (>= 14)
        try:
            raw_font_size = float(raw_font_size)
            if raw_font_size <= 1:
                font_px = max(20, int(raw_font_size * width))
            else:
                font_px = max(20, int(raw_font_size))
        except (ValueError, TypeError):
            font_px = 42
        font_color_hex = style.get("font_color", "#FFD700")
        bg_enabled = bool(style.get("bg_enabled", True))
        bg_color_hex = style.get("bg_color", "#FFFFFF")
        corner_radius = int(style.get("corner_radius", 0))
        stroke_enabled = bool(style.get("stroke_enabled", False))
        stroke_color_hex = style.get("stroke_color", "#000000")
        pos_x = float(style.get("position_x", 0.5))
        pos_y = float(style.get("position_y", 0.333))
        user_font_path = style.get("font_path") or ""

        # Resolve font path with sensible fallbacks
        font_candidates = [user_font_path, self._find_system_font_bold()]
        pil_font = None
        for candidate in font_candidates:
            if not candidate or not os.path.exists(candidate):
                continue
            try:
                pil_font = ImageFont.truetype(candidate, font_px)
                self.log(f"  Hook font: {candidate} @ {font_px}px")
                break
            except Exception as e:
                self.log(f"  ⚠ Failed to load font {candidate}: {e}")
        if pil_font is None:
            self.log("  ⚠ No usable TTF font found, using PIL default (will look basic)")
            pil_font = ImageFont.load_default()

        font_color_rgb = _hex_to_rgb(font_color_hex)
        bg_color_rgb = _hex_to_rgb(bg_color_hex)
        stroke_color_rgb = _hex_to_rgb(stroke_color_hex)
        # Stroke width scales with font size; only meaningful when enabled.
        stroke_width_px = max(1, int(font_px * 0.06)) if stroke_enabled else 0

        # Per-line geometry
        padding = max(10, int(font_px * 0.22))
        line_spacing = max(6, int(font_px * 0.25))

        line_metrics = []
        for line in lines:
            try:
                bbox = pil_font.getbbox(line)
            except AttributeError:
                w, h = pil_font.getsize(line)
                bbox = (0, 0, w, h)
            text_w = bbox[2] - bbox[0]
            text_h = bbox[3] - bbox[1]
            line_metrics.append({
                "text": line,
                "bbox": bbox,
                "box_w": text_w + padding * 2,
                "box_h": text_h + padding * 2,
            })

        total_h = sum(m["box_h"] for m in line_metrics)
        if len(line_metrics) > 1:
            total_h += line_spacing * (len(line_metrics) - 1)

        center_x = int(pos_x * width)
        center_y = int(pos_y * height)
        block_top = center_y - total_h // 2

        # Compose the static overlay (transparent everywhere except the hook boxes)
        overlay_img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay_img)

        cur_y = block_top
        for m in line_metrics:
            box_w = m["box_w"]
            box_h = m["box_h"]
            box_x1 = center_x - box_w // 2
            box_y1 = cur_y
            box_x2 = box_x1 + box_w
            box_y2 = box_y1 + box_h

            if bg_enabled:
                if corner_radius > 0 and hasattr(draw, "rounded_rectangle"):
                    # Clamp radius so it never exceeds half the smaller dimension
                    r = min(corner_radius, box_w // 2, box_h // 2)
                    draw.rounded_rectangle(
                        [box_x1, box_y1, box_x2, box_y2],
                        radius=r,
                        fill=(*bg_color_rgb, 255),
                    )
                else:
                    draw.rectangle(
                        [box_x1, box_y1, box_x2, box_y2],
                        fill=(*bg_color_rgb, 255),
                    )

            # PIL draws text at the top-left of the glyph bounding box;
            # subtract bbox[0]/[1] so the glyphs sit cleanly inside the padding.
            text_x = box_x1 + padding - m["bbox"][0]
            text_y = box_y1 + padding - m["bbox"][1]
            draw.text(
                (text_x, text_y),
                m["text"],
                font=pil_font,
                fill=(*font_color_rgb, 255),
                stroke_width=stroke_width_px,
                stroke_fill=(*stroke_color_rgb, 255) if stroke_width_px else None,
            )

            cur_y = box_y2 + line_spacing

        overlay_png = str(self.temp_dir / f"hook_overlay_{int(time.time() * 1000)}.png")
        overlay_img.save(overlay_png, "PNG")
        progress_callback(0.4)

        # Composite overlay on the (frozen/zoomed) background video in one FFmpeg pass.
        # Modern mode: text overlay pops-in (scale overshoot → settle) + fades in.
        overlay_video = str(self.temp_dir / f"hook_overlay_video_{int(time.time() * 1000)}.mp4")
        encoder_args = self.get_video_encoder_args()
        if use_pop:
            # zoompan drives a continuous scale on the still overlay; `on` is the
            # output frame index. exp() gives a quick overshoot that settles.
            pop_k = max(1, int(fps * 0.13))  # ~0.13s time constant, in frames
            overlay_filter = (
                f"[1:v]zoompan=z='1+0.22*exp(-on/{pop_k})':"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={total_frames}:s={width}x{height}:fps={fps},"
                f"fade=t=in:st=0:d=0.28:alpha=1[ov];"
                f"[0:v][ov]overlay=0:0[v]"
            )
        else:
            overlay_filter = "[0:v][1:v]overlay=0:0[v]"
        overlay_cmd = [
            self.ffmpeg_path, "-y",
            "-i", bg_video,
            "-i", overlay_png,
            "-filter_complex", overlay_filter,
            "-map", "[v]",
            "-t", str(hook_duration),
            *encoder_args,
            "-pix_fmt", "yuv420p",
            "-an",
            overlay_video,
        ]
        self.log_ffmpeg_command(overlay_cmd, "Composite Hook Overlay (PIL)")
        result = self._run_ffmpeg_subprocess(overlay_cmd)
        if result.returncode != 0:
            self.log(f"Failed to composite hook overlay: {result.stderr}")
            raise Exception("Failed to composite hook overlay video")

        if not os.path.exists(overlay_video) or os.path.getsize(overlay_video) < 1000:
            raise Exception("Hook overlay video was not created properly")

        progress_callback(0.55)

        # Both names point at the same file so the rest of the pipeline (audio mux,
        # cleanup) keeps working without further changes.
        current_video = overlay_video
        reencoded_video = overlay_video

        
        # Finally, add audio to re-encoded video
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", reencoded_video,
            "-i", tts_file,
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "192k",
            "-ar", "44100",
            "-ac", "2",
            "-shortest",
            hook_video
        ]
        
        # Hook creation is 30-60%
        self.run_ffmpeg_with_progress(cmd, hook_duration, 
            lambda p: progress_callback(0.3 + p * 0.3))
        
        # Re-encode main video (60-80%) using GPU/CPU encoder
        progress_callback(0.6)
        main_reencoded = tempfile.NamedTemporaryFile(suffix='.mp4', delete=False).name
        
        # Get main video duration
        probe_cmd = [self.ffmpeg_path, "-i", input_path, "-f", "null", "-"]
        result = subprocess.run(probe_cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
        duration_match = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", result.stderr)
        main_duration = 60
        if duration_match:
            h, m, s = duration_match.groups()
            main_duration = int(h) * 3600 + int(m) * 60 + float(s)
        
        encoder_args = self.get_video_encoder_args()
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", input_path,
            *encoder_args,
            "-r", str(fps),
            "-s", f"{width}x{height}",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-ar", "44100",
            "-ac", "2",
            "-progress", "pipe:1",
            main_reencoded
        ]
        
        self.log_ffmpeg_command(cmd, "Re-encode Main Video for Hook Concat")
        self.run_ffmpeg_with_progress(cmd, main_duration,
            lambda p: progress_callback(0.6 + p * 0.2))
        
        # Concatenate (80-100%)
        progress_callback(0.8)
        concat_list = tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False).name
        with open(concat_list, 'w') as f:
            f.write(f"file '{hook_video.replace(chr(92), '/')}'\n")
            f.write(f"file '{main_reencoded.replace(chr(92), '/')}'\n")
        
        cmd = [
            self.ffmpeg_path, "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", concat_list,
            "-c", "copy",
            output_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
        
        if result.returncode != 0:
            # Fallback to filter_complex using GPU/CPU encoder
            encoder_args = self.get_video_encoder_args()
            cmd = [
                self.ffmpeg_path, "-y",
                "-i", hook_video,
                "-i", main_reencoded,
                "-filter_complex",
                "[0:v:0][0:a:0][1:v:0][1:a:0]concat=n=2:v=1:a=1[outv][outa]",
                "-map", "[outv]",
                "-map", "[outa]",
                *encoder_args,
                "-c:a", "aac",
                "-b:a", "192k",
                "-progress", "pipe:1",
                output_path
            ]
            self.log_ffmpeg_command(cmd, "Concat Hook (filter_complex fallback - old)")
            total_duration = hook_duration + main_duration
            self.run_ffmpeg_with_progress(cmd, total_duration,
                lambda p: progress_callback(0.8 + p * 0.2))
        else:
            progress_callback(1.0)
        
        # Cleanup (skip deleting user-provided custom audio file)
        cleanup_paths = [hook_video, main_reencoded, concat_list,
                         bg_video, overlay_video, overlay_png]
        if not audio_path:
            cleanup_paths.append(tts_file)
        for path in cleanup_paths:
            try:
                if path and os.path.exists(path):
                    os.unlink(path)
            except Exception:
                pass
        
        return hook_duration
    
    def add_captions_api_with_progress(self, input_path: str, output_path: str, audio_source: str = None, time_offset: float = 0, progress_callback=None, pre_transcript: list = None):
        """Add CapCut-style captions using OpenAI Whisper API with progress.

        When *pre_transcript* is a non-empty list of ``{start, end, text}``
        word-level dicts (from a highlight's pre-computed transcript), the
        Whisper upload and API call are SKIPPED — the transcript is used
        directly to build the ASS captions.
        """

        from types import SimpleNamespace

        if pre_transcript and len(pre_transcript) > 0:
            # ── Use pre-computed transcript; skip audio extraction + Whisper ──
            self.log("  📝 Using pre-computed highlight transcript (skipping Whisper)")
            dummy_word = lambda w: SimpleNamespace(start=w["start"], end=w["end"], word=w["text"].strip())
            words = [dummy_word(w) for w in pre_transcript]
            transcript = SimpleNamespace(words=words)

            if progress_callback:
                progress_callback(0.3)  # jump past audio steps

        else:
            # ── Original path: extract audio → transcribe via Whisper API ──
            if progress_callback:
                progress_callback(0.1)

            # Use audio_source if provided, otherwise use input_path
            transcribe_source = audio_source if audio_source else input_path

            # Extract audio from video
            audio_file = tempfile.NamedTemporaryFile(suffix='.wav', delete=False).name
            cmd = [
                self.ffmpeg_path, "-y",
                "-i", transcribe_source,
                "-vn",
                "-acodec", "pcm_s16le",
                "-ar", "16000",
                "-ac", "1",
                audio_file
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)

            if result.returncode != 0:
                self.log("  ❌ CAPTIONS FAILED: Could not extract audio from video. Video saved WITHOUT subtitles.")
                import shutil
                shutil.copy(input_path, output_path)
                return

            if progress_callback:
                progress_callback(0.2)

            # Check if audio file exists
            if not os.path.exists(audio_file) or os.path.getsize(audio_file) < 1000:
                self.log("  ❌ CAPTIONS FAILED: Audio file is empty or missing. Video saved WITHOUT subtitles.")
                import shutil
                shutil.copy(input_path, output_path)
                if os.path.exists(audio_file):
                    os.unlink(audio_file)
                return

            # Get audio duration for token reporting
            probe_cmd = [self.ffmpeg_path, "-i", audio_file, "-f", "null", "-"]
            result = subprocess.run(probe_cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
            duration_match = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", result.stderr)
            audio_duration = 0
            if duration_match:
                h, m, s = duration_match.groups()
                audio_duration = int(h) * 3600 + int(m) * 60 + float(s)
                self.report_tokens(0, 0, audio_duration, 0)
                self._track_model_usage(self.whisper_model, "Caption Maker (Whisper)", audio_seconds=audio_duration)

            if progress_callback:
                progress_callback(0.3)

            # Transcribe using Whisper API (raw HTTP for proxy compatibility)
            try:
                transcript = self._whisper_transcribe_words_api(audio_file)
            except Exception as e:
                self.log(f"  ❌ CAPTIONS FAILED: Whisper transcription error: {e}")
                self.log(f"     Caption Maker provider likely doesn't support Whisper (audio/transcriptions).")
                self.log(f"     Model: {self.whisper_model}, Base URL: {self.caption_client.base_url}")
                self.log(f"     ⚠ Video saved WITHOUT subtitles. Configure Caption Maker with a Whisper-compatible provider.")
                import shutil
                shutil.copy(input_path, output_path)
                os.unlink(audio_file)
                return

            os.unlink(audio_file)
        
        if progress_callback:
            progress_callback(0.5)
        
        # Create ASS subtitle file — combine hook offset + user timing_offset
        to = time_offset + float(self.caption_style_settings.get("timing_offset", 0))
        ass_file = tempfile.NamedTemporaryFile(mode='w', suffix='.ass', delete=False, encoding='utf-8').name
        self.create_ass_subtitle_capcut(transcript, ass_file, to)
        
        if progress_callback:
            progress_callback(0.6)
        
        # Burn subtitles into video using GPU/CPU encoder
        ass_path_escaped = ass_file.replace('\\', '/').replace(':', '\\:')
        try:
            from caption_templates import get_fonts_dir
            fonts_dir_escaped = get_fonts_dir().replace('\\', '/').replace(':', '\\:')
        except Exception:
            fonts_dir_escaped = None
        
        # Get video duration for progress
        probe_cmd = [self.ffmpeg_path, "-i", input_path, "-f", "null", "-"]
        result = subprocess.run(probe_cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
        duration_match = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", result.stderr)
        video_duration = 60
        if duration_match:
            h, m, s = duration_match.groups()
            video_duration = int(h) * 3600 + int(m) * 60 + float(s)
        
        encoder_args = self.get_video_encoder_args()
        ass_filter = f"ass='{ass_path_escaped}'"
        if fonts_dir_escaped:
            ass_filter += f":fontsdir='{fonts_dir_escaped}'"
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", input_path,
            "-vf", ass_filter,
            *encoder_args,
            "-c:a", "copy",
            "-progress", "pipe:1",
            output_path
        ]
        
        self.log_ffmpeg_command(cmd, "Burn Captions (old function)")
        
        # Caption burn is 60-100%
        self.run_ffmpeg_with_progress(cmd, video_duration,
            lambda p: progress_callback(0.6 + p * 0.4) if progress_callback else None)
        
        os.unlink(ass_file)

    def add_watermark_with_progress(self, input_path: str, output_path: str, progress_callback):
        """Add watermark overlay to video with progress tracking"""
        
        watermark_path = self.watermark_settings.get("image_path", "")
        if not watermark_path or not Path(watermark_path).exists():
            self.log("  Warning: Watermark image not found, skipping")
            import shutil
            shutil.copy(input_path, output_path)
            return
        
        progress_callback(0.1)
        
        # Get video dimensions
        probe_cmd = [self.ffmpeg_path, "-i", input_path]
        result = subprocess.run(probe_cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
        
        res_match = re.search(r'(\d{3,4})x(\d{3,4})', result.stderr)
        if res_match:
            video_width, video_height = int(res_match.group(1)), int(res_match.group(2))
        else:
            video_width, video_height = 1080, 1920
        
        progress_callback(0.2)
        
        # Calculate watermark size and position
        scale = self.watermark_settings.get("scale", 0.15)
        pos_x = self.watermark_settings.get("position_x", 0.85)
        pos_y = self.watermark_settings.get("position_y", 0.05)
        opacity = self.watermark_settings.get("opacity", 0.8)
        
        # Calculate watermark width in pixels
        watermark_width = int(video_width * scale)
        
        # Calculate position in pixels
        x_pixels = int(pos_x * video_width)
        y_pixels = int(pos_y * video_height)
        
        # Escape watermark path for FFmpeg (Windows paths)
        watermark_escaped = watermark_path.replace('\\', '/').replace(':', '\\:')
        
        # Build FFmpeg overlay filter with proper opacity control
        # Scale watermark, apply opacity via colorchannelmixer, then overlay
        filter_complex = (
            f"[1:v]scale={watermark_width}:-1,format=rgba,"
            f"colorchannelmixer=aa={opacity}[wm];"
            f"[0:v][wm]overlay={x_pixels}:{y_pixels}"
        )
        
        progress_callback(0.3)
        
        # Get video duration for progress
        duration_match = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", result.stderr)
        video_duration = 60
        if duration_match:
            h, m, s = duration_match.groups()
            video_duration = int(h) * 3600 + int(m) * 60 + float(s)
        
        # Apply watermark using GPU/CPU encoder
        encoder_args = self.get_video_encoder_args()
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", input_path,
            "-i", watermark_path,
            "-filter_complex", filter_complex,
            *encoder_args,
            "-pix_fmt", "yuv420p",  # Ensure compatibility
            "-c:a", "copy",
            "-movflags", "+faststart",  # Enable streaming
            "-progress", "pipe:1",
            output_path
        ]
        
        self.log_ffmpeg_command(cmd, "Apply Watermark")
        
        # Watermark application is 30-100%
        self.run_ffmpeg_with_progress(cmd, video_duration,
            lambda p: progress_callback(0.3 + p * 0.7))
        
        if not Path(output_path).exists():
            raise Exception("Failed to apply watermark")

    def add_credit_watermark_with_progress(self, input_path: str, output_path: str, progress_callback):
        """Add credit text watermark (channel name) to video with progress tracking"""
        
        if not self.channel_name:
            self.log("  Warning: No channel name available, skipping credit")
            import shutil
            shutil.copy(input_path, output_path)
            return
        
        progress_callback(0.1)
        
        # Get video dimensions
        probe_cmd = [self.ffmpeg_path, "-i", input_path]
        result = subprocess.run(probe_cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
        
        res_match = re.search(r'(\d{3,4})x(\d{3,4})', result.stderr)
        if res_match:
            video_width, video_height = int(res_match.group(1)), int(res_match.group(2))
        else:
            video_width, video_height = 1080, 1920
        
        progress_callback(0.2)
        
        # Get credit watermark settings
        size = self.credit_watermark_settings.get("size", 0.03)
        pos_x = self.credit_watermark_settings.get("position_x", 0.5)
        pos_y = self.credit_watermark_settings.get("position_y", 0.95)
        opacity = self.credit_watermark_settings.get("opacity", 0.7)
        
        # Calculate font size in pixels (based on video height)
        font_size = int(video_height * size)
        
        # Calculate position in pixels
        x_pixels = int(pos_x * video_width)
        y_pixels = int(pos_y * video_height)
        
        # Prepare credit text
        credit_text = f"Source: {self.channel_name}"
        # Escape special characters for FFmpeg drawtext
        credit_text_escaped = credit_text.replace("'", "'\\''").replace(":", "\\:")
        
        # Build FFmpeg drawtext filter
        # Use fontfile for portable FFmpeg (avoids fontconfig dependency)
        # Try to find a system font, fallback to built-in if not available
        font_file = None
        if sys.platform == "win32":
            # Windows fonts directory
            windows_fonts = [
                "C:/Windows/Fonts/arial.ttf",
                "C:/Windows/Fonts/segoeui.ttf",
                "C:/Windows/Fonts/tahoma.ttf",
            ]
            for font in windows_fonts:
                if Path(font).exists():
                    font_file = font.replace("\\", "/").replace(":", "\\:")
                    break
        
        # Build filter string
        if font_file:
            filter_str = (
                f"drawtext=fontfile='{font_file}':"
                f"text='{credit_text_escaped}':"
                f"fontsize={font_size}:"
                f"fontcolor=white@{opacity}:"
                f"borderw=2:"
                f"bordercolor=black@{opacity}:"
                f"x={x_pixels}-(text_w/2):"
                f"y={y_pixels}-(text_h/2)"
            )
        else:
            # Fallback without fontfile (may cause fontconfig warning but should still work)
            filter_str = (
                f"drawtext=text='{credit_text_escaped}':"
                f"fontsize={font_size}:"
                f"fontcolor=white@{opacity}:"
                f"borderw=2:"
                f"bordercolor=black@{opacity}:"
                f"x={x_pixels}-(text_w/2):"
                f"y={y_pixels}-(text_h/2)"
            )
        
        progress_callback(0.3)
        
        # Get video duration for progress
        duration_match = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", result.stderr)
        video_duration = 60
        if duration_match:
            h, m, s = duration_match.groups()
            video_duration = int(h) * 3600 + int(m) * 60 + float(s)
        
        # Apply credit text using GPU/CPU encoder
        encoder_args = self.get_video_encoder_args()
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", input_path,
            "-vf", filter_str,
            *encoder_args,
            "-c:a", "copy",
            "-movflags", "+faststart",
            "-progress", "pipe:1",
            output_path
        ]
        
        self.log_ffmpeg_command(cmd, "Apply Credit Watermark")
        
        # Credit application is 30-100%
        self.run_ffmpeg_with_progress(cmd, video_duration,
            lambda p: progress_callback(0.3 + p * 0.7))
        
        if not Path(output_path).exists():
            raise Exception("Failed to apply credit watermark")

    def find_highlights_only(self, url: str, num_clips: int = 10) -> dict:
        """Phase 1: Download subtitle only and find highlights (no video download)
        
        Returns:
            dict with keys:
                - 'session_dir': Path to session directory
                - 'url': YouTube video URL (for later section download)
                - 'srt_path': Path to subtitle file
                - 'highlights': List of highlight dicts with metadata + transcript
                - 'video_info': Video metadata (title, channel, etc.)
        """
        # Create session directory with timestamp
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        session_dir = self.output_dir / "sessions" / timestamp
        session_dir.mkdir(parents=True, exist_ok=True)
        
        # Update temp_dir to session-specific temp
        self.temp_dir = session_dir / "_temp"
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
        self.log(f"Session directory: {session_dir}")
        
        # Step 1: Download subtitle only (no video!)
        self.set_progress("Downloading subtitle...", 0.1)
        srt_path, video_info = self.download_subtitle_only(url)
        
        # Store channel name for credit watermark
        self.channel_name = video_info.get("channel", "") if video_info else ""
        
        if self.is_cancelled():
            return None
        
        if not srt_path:
            raise SubtitleNotFoundError(
                f"No subtitle available for language: {self.subtitle_language.upper()}",
                video_path=None,
                video_info=video_info,
                session_dir=str(session_dir)
            )
        
        # Step 2: Find highlights
        self.set_progress("Finding highlights with AI...", 0.5)
        transcript = self.parse_srt(srt_path)
        highlights = self.find_highlights(transcript, video_info, num_clips)
        
        if self.is_cancelled():
            return None
        
        if not highlights:
            raise Exception(
                "❌ No valid highlights found!\n\n"
                "Possible causes:\n"
                "1. AI model failed to generate highlights\n"
                "2. Video transcript too short or not suitable\n"
                "3. AI model configuration issue\n\n"
                "Try:\n"
                "- Using a different AI model (GPT-4, Gemini, etc.)\n"
                "- Checking AI API settings\n"
                "- Using a longer video with more content"
            )
        
        # Extract transcript text for each highlight
        for h in highlights:
            h["transcript_text"] = self.extract_transcript_for_highlight(srt_path, h)
        
        self.set_progress("Highlights found!", 1.0)
        self.log(f"\n✅ Found {len(highlights)} highlights")
        
        # Save session data to JSON for resume capability
        session_data_file = session_dir / "session_data.json"
        session_data = {
            "session_dir": str(session_dir),
            "url": url,
            "srt_path": srt_path,
            "highlights": highlights,
            "video_info": video_info,
            "created_at": datetime.now().isoformat(),
            "status": "highlights_found"
        }
        
        with open(session_data_file, "w", encoding="utf-8") as f:
            json.dump(session_data, f, indent=2, ensure_ascii=False)
        
        self.log(f"Session data saved to: {session_data_file}")
        
        return session_data
    
    def find_highlights_only_with_whisper(self, url: str, num_clips: int = 10) -> dict:
        """Phase 1 (no-subtitle path): Download full video, transcribe with Whisper,
        then find highlights.

        Used when the video has no subtitle available. The configured Caption Maker
        (Whisper) provider is used to generate a transcript, which is then fed to the
        Highlight Finder exactly like the subtitle path.

        Returns:
            dict: Same session_data format as find_highlights_only
        """
        from datetime import datetime

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        session_dir = self.output_dir / "sessions" / timestamp
        session_dir.mkdir(parents=True, exist_ok=True)

        # Session-specific temp dir (video will be downloaded here)
        self.temp_dir = session_dir / "_temp"
        self.temp_dir.mkdir(parents=True, exist_ok=True)

        self.log(f"Session directory: {session_dir}")
        self.log("[1/3] No subtitle found — using AI transcription (Whisper)...")

        # Check Caption Maker (Whisper) is configured before the heavy download
        cm_config = self.ai_providers.get("caption_maker", {})
        if not cm_config.get("api_key"):
            raise Exception(
                "Caption Maker (Whisper) is not configured!\n\n"
                "AI transcription needs the Caption Maker API.\n"
                "Please set it up in:\n"
                "Settings → AI API Settings → Caption Maker"
            )
        self.log(f"  Whisper model: {self.whisper_model}")

        # Step 1: Download the full video (audio needed for transcription,
        # video needed later for clip processing). subtitle_language is kept
        # as the desired language code so it doubles as the Whisper language hint.
        self.set_progress("Downloading video for AI transcription...", 0.1)
        video_path, _srt_path, video_info = self.download_video(url)

        self.channel_name = video_info.get("channel", "") if video_info else ""

        if self.is_cancelled():
            return None

        if not video_path or not Path(video_path).exists():
            raise Exception("Video download failed — cannot transcribe audio.")

        # Steps 2 & 3: transcribe with Whisper + find highlights
        self.log(f"  ✓ Video downloaded: {Path(video_path).name}")
        return self.find_highlights_with_transcription(
            video_path, video_info, num_clips, str(session_dir)
        )
    
    def fetch_video_info_only(self, url: str) -> dict:
        """Fetch video metadata only (no download, no subtitle).
        
        Returns:
            dict: Video info with keys: title, description, channel
        """
        video_info = {}
        
        use_module = YTDLP_MODULE_AVAILABLE and self.ytdlp_path == "yt_dlp_module"
        
        if use_module:
            try:
                from utils.helpers import get_app_dir
                app_dir = get_app_dir()
                cookies_locations = [Path("cookies.txt"), app_dir / "cookies.txt"]
                cookies_path = next((loc for loc in cookies_locations if loc.exists()), None)
                if not cookies_path:
                    raise Exception("cookies.txt not found!")
                
                deno_path = get_deno_path()
                if deno_path and Path(deno_path).exists():
                    deno_dir = str(Path(deno_path).parent)
                    os.environ["PATH"] = f"{deno_dir}{os.pathsep}{os.environ.get('PATH', '')}"
                
                ydl_opts = {
                    'skip_download': True,
                    'quiet': True,
                    'no_warnings': True,
                    'cookiefile': str(cookies_path),
                }
                if deno_path and Path(deno_path).exists():
                    ydl_opts['js_runtimes'] = {'deno': {'path': deno_path}}
                    ydl_opts['remote_components'] = ['ejs:github']
                
                ffmpeg_path = get_ffmpeg_path()
                if ffmpeg_path and Path(ffmpeg_path).exists():
                    ydl_opts['ffmpeg_location'] = str(Path(ffmpeg_path).parent)
                
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(url, download=False)
                
                if info:
                    video_info = {
                        "title": info.get("title", ""),
                        "description": (info.get("description", "") or "")[:2000],
                        "channel": info.get("channel", ""),
                    }
            except Exception as e:
                self.log(f"  ⚠ Could not fetch video info: {e}")
        else:
            try:
                cmd = [
                    self.ytdlp_path,
                    "--skip-download", "--quiet", "--no-warnings",
                    "-J", url
                ]
                cookies_locations = [Path("cookies.txt")]
                from utils.helpers import get_app_dir
                cookies_locations.append(get_app_dir() / "cookies.txt")
                cookies_path = next((loc for loc in cookies_locations if loc.exists()), None)
                if cookies_path:
                    cmd += ["--cookies", str(cookies_path)]
                
                result = subprocess.run(cmd, capture_output=True, text=True,
                                        creationflags=SUBPROCESS_FLAGS, timeout=60)
                if result.returncode == 0 and result.stdout:
                    info = json.loads(result.stdout)
                    video_info = {
                        "title": info.get("title", ""),
                        "description": (info.get("description", "") or "")[:2000],
                        "channel": info.get("channel", ""),
                    }
            except Exception as e:
                self.log(f"  ⚠ Could not fetch video info: {e}")
        
        return video_info
    
    def create_manual_session(self, url: str) -> dict:
        """Create a manual clip session (no AI highlight detection).
        
        Fetches video info only and creates the session directory so that
        the existing processing pipeline (download sections + process_clip)
        can be reused with user-supplied time ranges.
        
        Returns:
            dict: session_data with keys: session_dir, url, video_info
        """
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        session_dir = self.output_dir / "sessions" / timestamp
        session_dir.mkdir(parents=True, exist_ok=True)
        
        self.temp_dir = session_dir / "_temp"
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
        self.log(f"Manual session directory: {session_dir}")
        
        # Fetch video info only (for channel name / credit watermark)
        self.set_progress("Fetching video info...", 0.1)
        video_info = self.fetch_video_info_only(url)
        self.channel_name = video_info.get("channel", "") if video_info else ""
        
        if self.is_cancelled():
            return None
        
        session_data = {
            "session_dir": str(session_dir),
            "url": url,
            "video_info": video_info or {},
            "created_at": datetime.now().isoformat(),
            "status": "manual",
            "mode": "manual"
        }
        
        session_data_file = session_dir / "session_data.json"
        with open(session_data_file, "w", encoding="utf-8") as f:
            json.dump(session_data, f, indent=2, ensure_ascii=False)
        
        self.log(f"Session data saved to: {session_data_file}")
        return session_data
    
    def process_selected_highlights(self, url: str, selected_highlights: list, 
                                   session_dir: Path, add_captions: bool = True, 
                                   add_hook: bool = True):
        """Phase 2: Download video sections and process selected highlights
        
        Args:
            url: YouTube video URL (for downloading sections)
            selected_highlights: List of highlight dicts to process
            session_dir: Session directory for output
            add_captions: Whether to add captions
            add_hook: Whether to add hook
        """
        if not selected_highlights:
            raise Exception("No highlights selected for processing")
        
        self.log(f"\n[Processing {len(selected_highlights)} selected clips]")
        
        # Ensure session_dir is Path object
        if isinstance(session_dir, str):
            session_dir = Path(session_dir)
        
        # Update output_dir to session clips folder
        clips_dir = session_dir / "clips"
        clips_dir.mkdir(parents=True, exist_ok=True)
        
        # Update temp_dir to session-specific temp
        self.temp_dir = session_dir / "_temp"
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
        # Restore channel name from saved session data (for credit watermark).
        # This is a new core instance, so channel_name defaults to "" — without
        # restoring it the credit step in process_clip would be silently skipped.
        session_data_file = session_dir / "session_data.json"
        if session_data_file.exists():
            try:
                with open(session_data_file, "r", encoding="utf-8") as f:
                    saved_session = json.load(f)
                saved_info = saved_session.get("video_info", {}) or {}
                self.channel_name = (
                    saved_info.get("channel")
                    or saved_info.get("channel_name")
                    or ""
                )
                # Restore SRT path so keyword-zoom can detect emphasis moments.
                saved_srt = saved_session.get("srt_path")
                if saved_srt:
                    self.srt_path = saved_srt
                self.log(f"  Channel name: {self.channel_name or '(none)'}")
            except Exception as e:
                self.log(f"  Warning: Could not read session data for channel name: {e}")
        
        # Build a lookup of saved pan_segments from session_data.json so
        # autoframe results (which only persist to session) are forwarded to
        # process_clip instead of being silently dropped.
        saved_pan_map = {}
        for h in (saved_session.get("highlights") or []):
            hid = h.get("id")
            ps = h.get("pan_segments")
            if hid and ps:
                saved_pan_map[hid] = ps

        # Process each selected clip
        total_clips = len(selected_highlights)
        for i, highlight in enumerate(selected_highlights, 1):
            if self.is_cancelled():
                return

            # Validate required fields
            st = highlight.get("start_time")
            et = highlight.get("end_time")
            if not st or not et:
                self.log(f"  ⚠ Skipping clip {i}: missing start_time or end_time")
                self.log(f"     Data: { {k: highlight.get(k) for k in ('title','start_time','end_time')} }")
                continue

            # Step A: Download video section for this clip (cached in download/)
            base_progress = 0.05 + (0.9 * (i - 1) / total_clips)
            clip_range = 0.9 / total_clips

            download_dir = session_dir / "download"
            download_dir.mkdir(parents=True, exist_ok=True)
            section_filename = f"{highlight.get('id', f'section_{i:03d}')}.mp4"
            section_path = str(download_dir / section_filename)

            if os.path.exists(section_path) and os.path.getsize(section_path) > 1000:
                self.log(f"  ✓ Using cached download: {section_filename}")
                video_path = section_path
            else:
                self.set_progress(f"Clip {i}/{total_clips}: Downloading video section...", base_progress)
                self.log(f"\n[Clip {i}/{total_clips}] Downloading: {highlight.get('title', 'Untitled')}")

                try:
                    video_path = self.download_video_section(
                        url,
                        st,
                        et,
                        section_path,
                        base_progress=base_progress,
                        progress_range=clip_range
                    )
                except Exception as e:
                    self.log(f"  ✗ Failed to download section: {e}")
                    raise Exception(
                        f"Failed to download video section for clip {i}!\n\n"
                        f"Title: {highlight.get('title', 'Untitled')}\n"
                        f"Time: {st} → {et}\n\n"
                        f"Error: {str(e)}"
                    )
            
            # Step B: Process the downloaded section
            # Create clip-specific folder
            clip_folder = clips_dir / f"clip_{i:03d}"
            clip_folder.mkdir(parents=True, exist_ok=True)
            
            # Temporarily override output_dir for this clip
            original_output_dir = self.output_dir
            self.output_dir = clip_folder.parent
            
            try:
                # Extract pre-computed transcript & pan_segments from highlight
                # if available (from autoframe / manual edit pass).
                # Priority: 1. request body  2. session_data.json (autoframe result)
                #           3. speaker_segments (MediaPipe)
                tx_data = highlight.get("transcript")  # list of {start,end,text}
                pan_data = highlight.get("pan_segments")  # list of {start,end,posX}
                spk_data = highlight.get("speaker_segments")

                # Merge saved pan_segments from session_data.json when request body
                # doesn't carry its own (the frontend doesn't send pan_segments in
                # the process-selected payload).
                hid = highlight.get("id")
                if (not pan_data or len(pan_data) == 0) and hid:
                    saved_ps = saved_pan_map.get(hid)
                    if saved_ps:
                        pan_data = saved_ps
                        self.log(f"  ✓ Loaded pan_segments from session for clip {hid}")

                if pan_data and len(pan_data) > 0:
                    pass  # pan_segments wins (manual adjustment or auto-zoom)
                elif spk_data and len(spk_data) > 0:
                    pan_data = spk_data  # MediaPipe fallback

                # Pass pre_cut=True since we downloaded the section already
                self.process_clip(video_path, highlight, i, total_clips,
                                add_captions=add_captions, add_hook=add_hook,
                                pre_cut=True,
                                transcript_data=tx_data if tx_data and len(tx_data) > 0 else None,
                                pan_segments=pan_data if pan_data and len(pan_data) > 0 else None)
            finally:
                # Restore original output_dir
                self.output_dir = original_output_dir
            
            # Note: section file preserved on disk (user wants original video kept)

            # Persist speaker_segments into session_data.json so the render
            # endpoint can reuse them without re-running MediaPipe.
            if highlight.get("speaker_segments"):
                session_data_file = session_dir / "session_data.json"
                if session_data_file.exists():
                    try:
                        with open(session_data_file, "r", encoding="utf-8") as f:
                            sdata = json.load(f)
                        for h in sdata.get("highlights", []):
                            if h.get("id") == highlight.get("id"):
                                h["speaker_segments"] = highlight["speaker_segments"]
                                self.log(f"  ✓ Persisted speaker_segments for clip {i}")
                                break
                        with open(session_data_file, "w", encoding="utf-8") as f:
                            json.dump(sdata, f, indent=2, ensure_ascii=False)
                    except Exception as e:
                        self.log(f"  ⚠ Could not persist speaker_segments: {e}")

        # Update session status to completed
        session_data_file = session_dir / "session_data.json"
        if session_data_file.exists():
            with open(session_data_file, "r", encoding="utf-8") as f:
                session_data = json.load(f)

            session_data["status"] = "completed"
            session_data["completed_at"] = datetime.now().isoformat()
            session_data["clips_processed"] = total_clips

            with open(session_data_file, "w", encoding="utf-8") as f:
                json.dump(session_data, f, indent=2, ensure_ascii=False)
        
        self.set_progress("Complete!", 1.0)
        self.log(f"\n✅ Created {total_clips} clips in: {clips_dir}")
