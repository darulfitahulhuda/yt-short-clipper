"""
Shared application state: task store, config, and project paths.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
import uuid
from pathlib import Path
from typing import Callable

logger = logging.getLogger("ytclip")

# ── Project paths ──
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
COOKIES_FILE = PROJECT_ROOT / "cookies.txt"
CONFIG_FILE = PROJECT_ROOT / "config.json"
ENV_FILE = PROJECT_ROOT / ".env"
YT_CREDENTIALS_FILE = PROJECT_ROOT / "youtube_credentials.json"
YT_CLIENT_SECRET_FILE = PROJECT_ROOT / "client_secret.json"
FB_TOKEN_FILE = PROJECT_ROOT / "facebook_token.json"
OUTPUT_DIR_SETTING: str = "output"  # overridden from config

# ── .env → config key mapping ──
ENV_KEY_MAP: list[tuple[str, str | None, str | None, str]] = [
    ("HF_API_KEY",   "ai_providers", "highlight_finder",    "api_key"),
    ("HIGHLIGHT_FINDER_API_KEY",   "ai_providers", "highlight_finder",    "api_key"),
    ("HF_BASE_URL",  "ai_providers", "highlight_finder",    "base_url"),
    ("HIGHLIGHT_FINDER_BASE_URL",  "ai_providers", "highlight_finder",    "base_url"),
    ("HF_MODEL",     "ai_providers", "highlight_finder",    "model"),
    ("HIGHLIGHT_FINDER_MODEL",     "ai_providers", "highlight_finder",    "model"),
    ("CM_API_KEY",   "ai_providers", "caption_maker",       "api_key"),
    ("CAPTION_MAKER_API_KEY",   "ai_providers", "caption_maker",       "api_key"),
    ("CM_BASE_URL",  "ai_providers", "caption_maker",       "base_url"),
    ("CAPTION_MAKER_BASE_URL",  "ai_providers", "caption_maker",       "base_url"),
    ("CM_MODEL",     "ai_providers", "caption_maker",       "model"),
    ("CAPTION_MAKER_MODEL",     "ai_providers", "caption_maker",       "model"),
    ("HM_API_KEY",   "ai_providers", "hook_maker",          "api_key"),
    ("HOOK_MAKER_API_KEY",   "ai_providers", "hook_maker",          "api_key"),
    ("HM_BASE_URL",  "ai_providers", "hook_maker",          "base_url"),
    ("HOOK_MAKER_BASE_URL",  "ai_providers", "hook_maker",          "base_url"),
    ("HM_MODEL",     "ai_providers", "hook_maker",          "model"),
    ("HOOK_MAKER_MODEL",     "ai_providers", "hook_maker",          "model"),
    ("HM_VOICE",     "ai_providers", "hook_maker",          "voice"),
    ("HOOK_MAKER_VOICE",     "ai_providers", "hook_maker",          "voice"),
    ("YT_API_KEY",   "ai_providers", "youtube_title_maker", "api_key"),
    ("YOUTUBE_TITLE_API_KEY",   "ai_providers", "youtube_title_maker", "api_key"),
    ("YT_BASE_URL",  "ai_providers", "youtube_title_maker", "base_url"),
    ("YOUTUBE_TITLE_BASE_URL",  "ai_providers", "youtube_title_maker", "base_url"),
    ("YT_MODEL",     "ai_providers", "youtube_title_maker", "model"),
    ("YOUTUBE_TITLE_MODEL",     "ai_providers", "youtube_title_maker", "model"),
]

REQUIRED_COOKIES = ['SID', 'HSID', 'SSID', 'APISID', 'SAPISID', 'LOGIN_INFO']
SECURE_PREFIXES = ['__Secure-1P', '__Secure-3P']

# ── In-memory task store ──
TASKS: dict[str, dict] = {}
_TASKS_LOCK = threading.Lock()
_CONFIG_LOCK = threading.Lock()


# ── .env loading ──
if ENV_FILE.exists():
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k:
            os.environ.setdefault(k, v)


# ── Task helpers ──

def new_task(task_type: str) -> str:
    task_id = uuid.uuid4().hex[:12]
    with _TASKS_LOCK:
        TASKS[task_id] = {
            "id": task_id,
            "type": task_type,
            "status": "pending",
            "progress": 0.0,
            "message": "Initializing...",
            "error": None,
            "created_at": time.time(),
            "completed_at": None,
        }
    return task_id


def update_task(task_id: str, **kwargs):
    with _TASKS_LOCK:
        if task_id in TASKS:
            TASKS[task_id].update(kwargs)


def get_task(task_id: str) -> dict | None:
    with _TASKS_LOCK:
        return TASKS.get(task_id)


# ── Config helpers ──

def read_config() -> dict:
    if not CONFIG_FILE.exists():
        return {}
    try:
        raw = CONFIG_FILE.read_text(encoding="utf-8")
        return json.loads(raw) if raw.strip() else {}
    except (json.JSONDecodeError, OSError):
        return {}


def write_config(cfg: dict):
    tmp = CONFIG_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(CONFIG_FILE)


def merge_config(existing: dict, patch: dict) -> dict:
    result = dict(existing)
    for key, new_val in patch.items():
        old_val = result.get(key)
        if isinstance(old_val, dict) and isinstance(new_val, dict):
            merged = dict(old_val)
            merged.update(new_val)
            result[key] = merged
        else:
            result[key] = new_val
    return result


def mask_api_keys(cfg: dict) -> dict:
    masked = json.loads(json.dumps(cfg))
    def _walk(d):
        if isinstance(d, dict):
            for k, v in d.items():
                if k == "api_key" and isinstance(v, str) and v:
                    d[k] = v[:3] + "****" if len(v) > 3 else "****"
                else:
                    _walk(v)
        elif isinstance(d, list):
            for item in d:
                _walk(item)
    _walk(masked)
    return masked


def strip_api_keys_from_patch(patch: dict) -> dict:
    def _clean(d):
        if not isinstance(d, dict):
            return d
        out = {}
        for k, v in d.items():
            if k == "api_key":
                continue
            if isinstance(v, dict):
                cleaned = _clean(v)
                if cleaned:
                    out[k] = cleaned
            else:
                out[k] = v
        return out
    return _clean(patch)


def resolve_env(cfg: dict) -> dict:
    resolved = json.loads(json.dumps(cfg))
    for env_var, *path_parts in ENV_KEY_MAP:
        val = os.environ.get(env_var)
        if val is None or not path_parts:
            continue
        target = resolved
        for part in path_parts[:-1]:
            if part is None:
                break
            if part not in target or not isinstance(target[part], dict):
                target[part] = {}
            target = target[part]
        if isinstance(target, dict):
            target[path_parts[-1]] = val
    return resolved


def validate_cookies(path: Path) -> dict:
    if not path.exists() or path.stat().st_size == 0:
        return {"valid": False, "found": [], "error": "File not found or empty"}
    try:
        content = path.read_text(encoding="utf-8")
    except Exception as e:
        return {"valid": False, "found": [], "error": f"Failed to read: {e}"}
    found = []
    for cookie in REQUIRED_COOKIES:
        if f"\t{cookie}\t" in content or content.endswith(f"\t{cookie}"):
            found.append(cookie)
        else:
            for prefix in SECURE_PREFIXES:
                secure_name = f"{prefix}{cookie}"
                if f"\t{secure_name}\t" in content or content.endswith(f"\t{secure_name}"):
                    found.append(secure_name)
                    break
    if not found:
        return {"valid": False, "found": [], "error": "Missing YouTube auth cookies"}
    return {"valid": True, "found": found, "error": None}


def get_output_dir() -> Path:
    cfg = read_config()
    return PROJECT_ROOT / Path(cfg.get("output_dir", "output"))


# ── Highlight migration ──

def migrate_highlights(data: dict, session_file: Path | None = None) -> dict:
    import uuid as _uuid
    changed = False
    for h in data.get("highlights", []):
        if not h.get("id"):
            h["id"] = _uuid.uuid4().hex[:8]
            changed = True
        if "is_downloaded" not in h:
            h["is_downloaded"] = ""
            changed = True
    if changed and session_file:
        try:
            session_file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass
    return data
