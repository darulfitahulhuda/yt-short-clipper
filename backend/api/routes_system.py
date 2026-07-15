"""
System and settings endpoints: health, config, cookies, GPU, models, validation.
Mirrors exact paths from original main.py.
"""
from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from datetime import datetime

from fastapi import APIRouter, HTTPException, UploadFile, File
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional

from core.state import (
    PROJECT_ROOT,
    COOKIES_FILE,
    CONFIG_FILE,
    read_config,
    write_config,
    merge_config,
    mask_api_keys,
    strip_api_keys_from_patch,
    validate_cookies,
    get_output_dir,
)
from core.ffmpeg_pipeline import get_ffmpeg_path

logger = logging.getLogger("ytclip")
router = APIRouter()

_TASKS_LOCK = threading.Lock()


class SettingsRequest(BaseModel):
    settings: dict


class ValidateAPIRequest(BaseModel):
    api_key: str = ""
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4.1"


# ── Health ──

@router.get("/api/health")
def health():
    return {"status": "ok", "timestamp": time.time(), "python": sys.version}


# ── Settings ──

@router.get("/api/settings")
def get_settings():
    cfg = read_config()
    if not cfg:
        cfg = {
            "ai_providers": {
                "highlight_finder": {"api_key": ""},
                "caption_maker": {"api_key": ""},
                "hook_maker": {"api_key": ""},
                "youtube_title_maker": {"api_key": ""},
            },
            "watermark": {"enabled": False, "image_path": "", "position": "top-left", "size": 10},
            "credit_watermark": {"enabled": False, "text": ""},
            "hook_style": {},
            "caption_style": {},
            "keyword_highlight": {},
            "mediapipe_settings": {},
            "face_tracking_mode": "mediapipe",
            "output_dir": "output",
            "temperature": 1.0,
            "system_prompt": "",
            "export_both_versions": False,
        }
    safe = mask_api_keys(cfg)
    return {"status": "ok", "settings": safe}


@router.post("/api/settings/save")
def save_settings(req: SettingsRequest):
    if not req.settings:
        raise HTTPException(status_code=400, detail="Empty settings payload")
    existing = read_config()
    cleaned = strip_api_keys_from_patch(req.settings)
    if not cleaned:
        return {"status": "skipped", "message": "Only api_key fields sent — ignored"}
    merged = merge_config(existing, cleaned)
    write_config(merged)
    return {"status": "success", "message": "Settings saved"}


@router.patch("/api/settings")
def patch_settings(patch: dict):
    existing = read_config()
    clean = strip_api_keys_from_patch(patch)
    merged = merge_config(existing, clean)
    write_config(merged)
    existing_masked = mask_api_keys(existing)
    return {"status": "patched", "previous": existing_masked, "current": mask_api_keys(merged)}


# ── Cookies ──

@router.get("/api/cookies/status")
def cookies_status():
    exists = COOKIES_FILE.exists() and COOKIES_FILE.stat().st_size > 0
    if not exists:
        return {"exists": False, "valid": False, "found": [], "detail": "cookies.txt not found"}
    validation = validate_cookies(COOKIES_FILE)
    return {
        "exists": True,
        "valid": validation["valid"],
        "found": validation["found"],
        "detail": validation.get("error") or f"{len(validation['found'])} auth cookies found",
    }


@router.post("/api/cookies/upload")
async def upload_cookies(file: UploadFile = File(...)):
    """Upload cookies.txt file. Validates YouTube auth cookies."""
    if not file.filename or not file.filename.endswith(".txt"):
        raise HTTPException(status_code=400, detail="File must be a .txt file")
    try:
        content = await file.read()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read upload: {e}")
    try:
        decoded = content.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="File must be UTF-8 encoded text")
    if not decoded.strip():
        raise HTTPException(status_code=400, detail="File is empty")
    if "\t" not in decoded and not decoded.startswith("# Netscape HTTP Cookie File"):
        raise HTTPException(status_code=400, detail="File does not look like a valid cookies.txt (Netscape format)")
    try:
        COOKIES_FILE.write_text(decoded, encoding="utf-8")
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"Failed to write cookies.txt: {e}")
    validation = validate_cookies(COOKIES_FILE)
    return {
        "status": "ok",
        "message": "cookies.txt uploaded successfully",
        "filename": file.filename,
        "size_bytes": len(decoded),
        "validation": validation,
    }


@router.post("/api/cookies")
def upload_cookies_json(data: dict):
    """Alternative cookies upload via JSON body."""
    raw = data.get("cookies", "")
    if not raw:
        raise HTTPException(status_code=400, detail="No cookies data provided")
    COOKIES_FILE.parent.mkdir(parents=True, exist_ok=True)
    try:
        COOKIES_FILE.write_text(raw, encoding="utf-8")
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"Failed to write cookies: {e}")
    validation = validate_cookies(COOKIES_FILE)
    return {"status": "saved", "validation": validation}


@router.post("/api/cookies/clear")
def clear_cookies():
    if COOKIES_FILE.exists():
        COOKIES_FILE.unlink()
    return {"status": "cleared"}


# ── GPU Detection ──

@router.get("/api/gpu/detect")
def detect_gpu():
    result = {"cuda": False, "nvenc": False, "rocm": False, "vulkan": False, "device": "cpu"}
    try:
        out = subprocess.run(
            [get_ffmpeg_path() or "ffmpeg", "-encoders"], capture_output=True, text=True, timeout=30
        ).stdout or ""
        result["nvenc"] = "h264_nvenc" in out
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    try:
        import torch
        if torch.cuda.is_available():
            result["cuda"] = True
            result["device"] = f"cuda:{torch.cuda.current_device()}"
            result["gpu_name"] = torch.cuda.get_device_name(0)
    except ImportError:
        pass
    return result


# ── API validation ──

@router.post("/api/validate-api")
def validate_api(req: ValidateAPIRequest):
    try:
        from openai import OpenAI
        client = OpenAI(api_key=req.api_key or "dummy", base_url=req.base_url)
        models = client.models.list()
        return {"valid": True, "message": f"API key valid — {len(models)} models available"}
    except Exception as e:
        err = str(e).lower()
        if "401" in err or "unauthorized" in err or "invalid" in err:
            return {"valid": False, "message": "Invalid API key or unauthorized"}
        if "404" in err:
            return {"valid": False, "message": f"Base URL not found: {req.base_url}"}
        if "connect" in err or "timeout" in err or "dns" in err:
            return {"valid": False, "message": f"Cannot reach {req.base_url} — check network / Base URL"}
        return {"valid": False, "message": str(e)[:200]}


@router.post("/api/validate-api-key")
def validate_api_key(req: dict):
    """Legacy endpoint — validates API key with model list."""
    api_key = req.get("api_key", "")
    base_url = req.get("base_url", "https://api.openai.com/v1")
    model = req.get("model", "gpt-4o-mini")
    if not api_key:
        raise HTTPException(status_code=400, detail="API key is required")
    from openai import OpenAI
    client = OpenAI(api_key=api_key, base_url=base_url, timeout=10.0)
    try:
        resp = client.models.list()
        model_ids = [m.id for m in resp.data]
        found = any(model in mid for mid in model_ids)
        return {"valid": True, "model_found": found, "models_available": model_ids[:10]}
    except Exception as e:
        return {"valid": False, "error": str(e)}


# ── Models catalog ──

@router.get("/api/models")
def get_models():
    return {
        "highlight": [
            "gpt-4.1", "gpt-4o", "gpt-4o-mini", "gpt-4-turbo",
            "gemini/gemini-2.0-flash", "gemini/gemini-2.5-flash",
            "groq/llama-3.3-70b-versatile",
        ],
        "caption": [
            "whisper-1", "whisper-large-v3-turbo",
            "groq/whisper-large-v3-turbo",
        ],
        "tts": [
            "tts-1", "tts-1-hd",
            "canopylabs/orpheus-v1-english", "canopylabs/orpheus-v1-multilingual",
            "cartesia/cartesia-sonic",
        ],
        "youtube_title": [
            "gpt-4.1", "gpt-4o", "gpt-4o-mini",
            "gemini/gemini-2.0-flash",
            "groq/llama-3.3-70b-versatile",
        ],
    }


# ── FFmpeg path info ──

@router.get("/api/ffmpeg-path")
def get_ffmpeg_path_info():
    path = get_ffmpeg_path()
    return {"ffmpeg_path": path or "ffmpeg (system)", "exists": Path(path).exists() if path else True}


# ── Deno path info ──

@router.get("/api/deno-path")
def get_deno_path_info():
    try:
        from utils.helpers import get_deno_path
        path = get_deno_path()
        return {"deno_path": path, "exists": Path(path).exists() if path else False}
    except ImportError:
        return {"deno_path": None, "exists": False}


# ── YouTube cookies check ──

@router.get("/api/youtube-cookies-check")
def youtube_cookies_check():
    return validate_cookies(COOKIES_FILE)


# ── Installation info ──

@router.get("/api/installation-id")
def get_installation_id():
    cfg = read_config()
    install_id = cfg.get("installation_id", "")
    return {"installation_id": install_id}
