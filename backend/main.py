"""
YT Short Clipper — FastAPI Backend
====================================
Wraps ``AutoClipperCore`` from ``clipper_core.py`` into async HTTP endpoints.

Requires:
  pip install fastapi uvicorn python-multipart
"""

from __future__ import annotations

import os
import json
import time
import shutil
import uuid
import threading
from pathlib import Path
from typing import Optional

import uvicorn
from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# ── App-level imports (must be importable from project root) ──────────
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# ── Lazy imports (clipper_core pulls in cv2/yt-dlp at module level) ──
from utils.helpers import get_ffmpeg_path, get_deno_path

# ── App instance ─────────────────────────────────────────────────────
app = FastAPI(title="YT Short Clipper API", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── In-memory task store ─────────────────────────────────────────────
# Thread-safe because GIL serialises dict reads/writes at the bytecode
# level for simple key assignments. For heavier concurrent access add
# threading.Lock (see below).
TASKS: dict[str, dict] = {}
_TASKS_LOCK = threading.Lock()


def _new_task(task_type: str) -> str:
    """Create a fresh task entry and return its id."""
    task_id = uuid.uuid4().hex[:12]
    with _TASKS_LOCK:
        TASKS[task_id] = {
            "id": task_id,
            "type": task_type,
            "status": "pending",          # pending | running | done | error | cancelled
            "progress": 0.0,
            "message": "Initializing...",
            "error": None,
            "created_at": time.time(),
            "completed_at": None,
        }
    return task_id


def _update_task(task_id: str, **kwargs):
    """Thread-safe partial update of a task entry."""
    with _TASKS_LOCK:
        if task_id in TASKS:
            TASKS[task_id].update(kwargs)


def _get_task(task_id: str) -> dict | None:
    with _TASKS_LOCK:
        return TASKS.get(task_id)


# ── Pydantic models ─────────────────────────────────────────────────

class ManualClipItem(BaseModel):
    start_time: str = Field(..., description="HH:MM:SS,mmm")
    end_time: str = Field(..., description="HH:MM:SS,mmm")
    duration_seconds: float = 0
    title: str = ""
    hook_text: str = ""
    description: str = ""
    virality_score: int = 0


class ProcessManualRequest(BaseModel):
    url: str
    clips: list[ManualClipItem]
    add_captions: bool = False
    add_hook: bool = False
    subtitle_language: str = "id"


class ProcessAIRequest(BaseModel):
    url: str
    num_clips: int = 5
    add_captions: bool = True
    add_hook: bool = True
    subtitle_language: str = "id"


# ── Dependency: build an AutoClipperCore instance ──────────────────

def build_core(
    task_id: str,
    ai_providers: dict | None = None,
    subtitle_language: str = "id",
    output_dir: str | Path = "output",
    **extra,
) -> "AutoClipperCore":
    """Factory that creates a fully-configured ``AutoClipperCore``.

    The core is wired to write progress/status back into the shared
    ``TASKS`` dict so ``GET /api/status/{task_id}`` can serve live
    progress to the frontend.

    Imports ``clipper_core`` lazily so the API server can start without
    heavy dependencies like OpenCV installed. Processing endpoints will
    fail at runtime with a clear error if deps are missing.
    """
    from clipper_core import AutoClipperCore
    from openai import OpenAI

    def log_callback(msg: str):
        _update_task(task_id, message=msg)

    def progress_callback(msg: str, progress: float):
        _update_task(task_id, message=msg, progress=progress)

    def cancel_check() -> bool:
        t = _get_task(task_id)
        return t is not None and t["status"] == "cancelled"

    def token_callback(gi: int, go: int, w: float, t: int):
        _update_task(task_id, token_usage={
            "gpt_input": gi, "gpt_output": go,
            "whisper_seconds": w, "tts_chars": t,
        })

    ffmpeg_path = get_ffmpeg_path() or "ffmpeg"
    deno_path = get_deno_path()

    # Resolve output directory (use a sub-dir per server session)
    output_path = Path(output_dir).resolve() / f"session_{uuid.uuid4().hex[:6]}"
    output_path.mkdir(parents=True, exist_ok=True)

    # Build minimal ai_providers dict so the core can create its clients.
    # In production these should be loaded from a DB or config file. Here
    # we fall back to env vars or empty strings (the core handles blanks
    # gracefully → raises an auth error at runtime).
    providers = ai_providers or {
        "highlight_finder": {
            "base_url": os.getenv("HF_BASE_URL", "https://api.openai.com/v1"),
            "api_key": os.getenv("HF_API_KEY", ""),
            "model": os.getenv("HF_MODEL", "gpt-4.1"),
        },
        "caption_maker": {
            "base_url": os.getenv("CM_BASE_URL", "https://api.openai.com/v1"),
            "api_key": os.getenv("CM_API_KEY", ""),
            "model": os.getenv("CM_MODEL", "whisper-1"),
        },
        "hook_maker": {
            "base_url": os.getenv("HM_BASE_URL", "https://api.openai.com/v1"),
            "api_key": os.getenv("HM_API_KEY", ""),
            "model": os.getenv("HM_MODEL", "tts-1"),
            "voice": os.getenv("HM_VOICE", "nova"),
        },
        "youtube_title_maker": {
            "base_url": os.getenv("YT_BASE_URL", "https://api.openai.com/v1"),
            "api_key": os.getenv("YT_API_KEY", ""),
            "model": os.getenv("YT_MODEL", "gpt-4.1"),
        },
    }

    # A dummy OpenAI client — the core's multi-provider initialisation
    # creates its own per-role clients from ``ai_providers`` so the
    # top-level ``client`` is only used for backward compat.
    dummy_client = OpenAI(api_key="dummy")

    core = AutoClipperCore(
        client=dummy_client,
        ffmpeg_path=str(ffmpeg_path),
        ytdlp_path=os.getenv("YTDLP_PATH", "yt_dlp_module"),
        output_dir=str(output_path),
        temperature=float(os.getenv("TEMPERATURE", "1.0")),
        ai_providers=providers,
        subtitle_language=subtitle_language,
        log_callback=log_callback,
        progress_callback=progress_callback,
        token_callback=token_callback,
        cancel_check=cancel_check,
        **{k: v for k, v in extra.items() if v is not None},
    )
    return core


# ── Background workers ──────────────────────────────────────────────

def _run_manual_processing(task_id: str, req: ProcessManualRequest):
    """Background worker for manual clip processing."""
    _update_task(task_id, status="running")
    try:
        core = build_core(
            task_id,
            subtitle_language=req.subtitle_language,
        )
        # Manual mode: only download + run process_clip for each user-defined clip.
        # (skips the AI highlight-finding step.)
        core.set_progress("Downloading video...", 0.05)
        video_path, srt_path, video_info = core.download_video(req.url)

        if not srt_path:
            core.log("No SRT available — transcript will be empty.")
            transcript = ""
        else:
            transcript = core.parse_srt(srt_path)

        total = len(req.clips)
        results = []
        for i, clip in enumerate(req.clips, 1):
            if core.is_cancelled():
                _update_task(task_id, status="cancelled", message="Cancelled by user")
                return
            highlight = clip.model_dump()
            highlight["transcript_text"] = core.extract_transcript_for_highlight(
                srt_path, highlight
            ) if srt_path else ""
            core.process_clip(
                video_path, highlight, i, total,
                add_captions=req.add_captions,
                add_hook=req.add_hook,
            )
            results.append({"title": highlight.get("title", f"Clip {i}"), "status": "done"})

        core.cleanup()
        _update_task(task_id, status="done", progress=1.0, message="All clips created", results=results)

    except Exception as e:
        _update_task(task_id, status="error", error=str(e), message=f"Failed: {e}")


def _run_ai_processing(task_id: str, req: ProcessAIRequest):
    """Background worker for AI-driven processing (full pipeline)."""
    _update_task(task_id, status="running")
    try:
        core = build_core(
            task_id,
            subtitle_language=req.subtitle_language,
        )
        core.process(
            url=req.url,
            num_clips=req.num_clips,
            add_captions=req.add_captions,
            add_hook=req.add_hook,
        )
        _update_task(task_id, status="done", progress=1.0, message="All clips created")

    except Exception as e:
        _update_task(task_id, status="error", error=str(e), message=f"Failed: {e}")


# ── API Endpoints ───────────────────────────────────────────────────

@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/process-manual")
def process_manual(req: ProcessManualRequest, background: BackgroundTasks):
    """Accept user-defined clip timestamps and process them."""
    task_id = _new_task("manual")
    background.add_task(_run_manual_processing, task_id, req)
    return {"task_id": task_id, "status": "pending"}


@app.post("/api/process-ai")
def process_ai(req: ProcessAIRequest, background: BackgroundTasks):
    """Full AI pipeline: download → find highlights → process clips."""
    task_id = _new_task("ai")
    background.add_task(_run_ai_processing, task_id, req)
    return {"task_id": task_id, "status": "pending"}


@app.get("/api/status/{task_id}")
def get_status(task_id: str):
    """Return the current progress of a processing task."""
    task = _get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@app.post("/api/cancel/{task_id}")
def cancel_task(task_id: str):
    """Signal a running task to cancel. The background thread checks
    ``is_cancelled()`` at each processing step and will exit cleanly."""
    task = _get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if task["status"] not in ("pending", "running"):
        raise HTTPException(status_code=400, detail=f"Task is already {task['status']}")
    _update_task(task_id, status="cancelled", message="Cancellation requested")
    return {"task_id": task_id, "status": "cancelled"}


# ── Entry point ─────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--reload", action="store_true", help="Enable hot-reload (dev mode)")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    uvicorn.run("main:app", host="0.0.0.0", port=args.port, reload=args.reload)
