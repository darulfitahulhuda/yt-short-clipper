"""
.env loader for YT-Short-Clipper.

Loads settings from a `.env` file (next to the app / project root) and applies
them as OVERRIDES on top of config.json. Precedence (highest wins):

    .env  >  config.json  >  built-in defaults

This makes `.env` the single, easy place to tweak everything without touching
the GUI: API keys, models, temperature, min/max clip duration, output dir, etc.

Public API:
    load_dotenv(path=None)        # populate os.environ from a .env file
    apply_env_overrides(config)   # mutate a config dict in-place using env vars
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# .env file discovery + parsing
# ---------------------------------------------------------------------------

def _candidate_paths() -> List[Path]:
    """Locations to look for a .env file (most specific first)."""
    here = Path(__file__).resolve().parent          # .../utils
    app_dir = here.parent                            # project / app root
    return [
        Path.cwd() / ".env",
        app_dir / ".env",
    ]


def _find_dotenv() -> Optional[Path]:
    for cand in _candidate_paths():
        if cand.is_file():
            return cand
    return None


def _parse_manual(path: Path) -> Dict[str, str]:
    """Tiny dependency-free .env parser (fallback when python-dotenv missing)."""
    data: Dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        if "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        if not key:
            continue
        val = val.strip()
        # strip matching surrounding quotes
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        data[key] = val
    return data


def load_dotenv(path: Optional[Path] = None, override: bool = False) -> bool:
    """Load variables from a .env file into os.environ.

    By default it does NOT overwrite vars already present in the real
    environment (so real shell exports win). Pass override=True to force.
    Returns True if a file was loaded.
    """
    target = path or _find_dotenv()
    if target is None or not target.is_file():
        return False

    parsed: Dict[str, str] = {}
    try:
        from dotenv import dotenv_values  # type: ignore
        parsed = {k: v for k, v in dotenv_values(target).items() if v is not None}
    except Exception:
        try:
            parsed = _parse_manual(target)
        except Exception:
            return False

    for key, val in parsed.items():
        if override or key not in os.environ:
            os.environ[key] = val
    return True


# ---------------------------------------------------------------------------
# Type coercion helpers
# ---------------------------------------------------------------------------

def _as_str(val: str) -> str:
    return val


def _as_bool(val: str) -> bool:
    return val.strip().lower() in ("1", "true", "yes", "y", "on", "enable", "enabled")


def _as_int(val: str) -> int:
    return int(float(val))


def _as_float(val: str) -> float:
    return float(val)


# ---------------------------------------------------------------------------
# Mapping:  ENV_VAR  ->  (config path, coerce fn)
# ---------------------------------------------------------------------------

# Nested paths are written as lists; missing intermediate dicts are created.
MAPPING: Dict[str, Tuple[List[str], Callable[[str], Any]]] = {
    # --- Legacy / default OpenAI-compatible provider (root of config.json) ---
    "OPENAI_API_KEY":    (["api_key"], _as_str),
    "OPENAI_BASE_URL":   (["base_url"], _as_str),
    "OPENAI_MODEL":      (["model"], _as_str),

    # --- Highlight finder (LLM that picks the clips) ---
    "HIGHLIGHT_FINDER_API_KEY":  (["ai_providers", "highlight_finder", "api_key"], _as_str),
    "HIGHLIGHT_FINDER_BASE_URL": (["ai_providers", "highlight_finder", "base_url"], _as_str),
    "HIGHLIGHT_FINDER_MODEL":    (["ai_providers", "highlight_finder", "model"], _as_str),

    # --- Caption maker (Whisper transcription for burned-in captions) ---
    "CAPTION_MAKER_API_KEY":  (["ai_providers", "caption_maker", "api_key"], _as_str),
    "CAPTION_MAKER_BASE_URL": (["ai_providers", "caption_maker", "base_url"], _as_str),
    "CAPTION_MAKER_MODEL":    (["ai_providers", "caption_maker", "model"], _as_str),

    # --- Hook maker (TTS voice-over for the opening hook) ---
    "HOOK_MAKER_API_KEY":  (["ai_providers", "hook_maker", "api_key"], _as_str),
    "HOOK_MAKER_BASE_URL": (["ai_providers", "hook_maker", "base_url"], _as_str),
    "HOOK_MAKER_MODEL":    (["ai_providers", "hook_maker", "model"], _as_str),
    "HOOK_MAKER_VOICE":    (["ai_providers", "hook_maker", "voice"], _as_str),

    # --- YouTube title/description maker (LLM) ---
    "YOUTUBE_TITLE_API_KEY":  (["ai_providers", "youtube_title_maker", "api_key"], _as_str),
    "YOUTUBE_TITLE_BASE_URL": (["ai_providers", "youtube_title_maker", "base_url"], _as_str),
    "YOUTUBE_TITLE_MODEL":    (["ai_providers", "youtube_title_maker", "model"], _as_str),

    # --- General generation settings ---
    "TTS_MODEL":     (["tts_model"], _as_str),
    "TEMPERATURE":   (["temperature"], _as_float),
    "OUTPUT_DIR":    (["output_dir"], _as_str),
    "FACE_TRACKING_MODE": (["face_tracking_mode"], _as_str),
    "GPU_ACCELERATION":   (["gpu_acceleration", "enabled"], _as_bool),

    # --- Clip duration (hard filter used when validating AI segments) ---
    "MIN_CLIP_DURATION":    (["clip_duration", "min"], _as_float),
    "MAX_CLIP_DURATION":    (["clip_duration", "max"], _as_float),
    "IDEAL_CLIP_DURATION":  (["clip_duration", "ideal"], _as_float),

    # --- Other common knobs ---
    "DEFAULT_NUM_CLIPS": (["default_num_clips"], _as_int),
    "WHISPER_MODEL":     (["whisper_model"], _as_str),
}


# ---------------------------------------------------------------------------
# Override application
# ---------------------------------------------------------------------------

def _set_nested(config: Dict[str, Any], path: List[str], value: Any) -> None:
    cur: Any = config
    for key in path[:-1]:
        nxt = cur.get(key)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[key] = nxt
        cur = nxt
    cur[path[-1]] = value


def apply_env_overrides(config: Dict[str, Any]) -> Dict[str, Any]:
    """Apply .env / environment overrides onto a config dict (in-place).

    Empty / unset env vars are ignored, so config.json keeps its value.
    """
    load_dotenv()
    for env_key, (path, coerce) in MAPPING.items():
        raw = os.environ.get(env_key)
        if raw is None or raw.strip() == "":
            continue
        try:
            _set_nested(config, path, coerce(raw))
        except (ValueError, TypeError):
            # Bad value -> keep existing config value, do not crash the app.
            continue
    return config


if __name__ == "__main__":
    # Quick manual test: print which env vars are currently set.
    load_dotenv(override=False)
    print("Active overrides:")
    for env_key in MAPPING:
        v = os.environ.get(env_key)
        if v:
            print(f"  {env_key} = {v}")
