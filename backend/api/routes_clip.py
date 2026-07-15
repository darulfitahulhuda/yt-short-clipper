"""
Clip processing and rendering endpoints.
"""
from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import JSONResponse
from typing import Optional

from schemas.requests import (
    ManualClipItem,
    ProcessManualRequest,
    ProcessAIRequest,
    HighlightFindRequest,
    HighlightProcessRequest,
    SelectedHighlightItem,
    HighlightDownloadedRequest,
    ClipDownloadRequest,
    SessionDeleteRequest,
    ClipStatusUpdateRequest,
    RenderClipRequest,
    CaptionSettings,
    HookAddRequest,
    SEORequest,
    SEOBatchRequest,
    SEODataItem,
    SEOSaveRequest,
    BatchProcessRequest,
    BatchProcessItem,
    BRollInjectRequest,
    MusicMixRequest,
    ComposeRequest,
    HashtagResearchRequest,
    CreditEditRequest,
    CreditSettings,
    ContactFormRequest,
)
from core.state import (
    PROJECT_ROOT,
    COOKIES_FILE,
    CONFIG_FILE,
    OUTPUT_DIR_SETTING,
    read_config,
    write_config,
    merge_config,
    resolve_env,
    new_task,
    update_task,
    get_task,
    TASKS,
    get_output_dir,
    migrate_highlights,
)
from core.ffmpeg_pipeline import (
    get_ffmpeg_path,
    find_session_source,
    build_trim_render_pipeline,
    run_clip_download,
    _parse_srt_blocks,
    _ts_to_sec,
)
from utils.helpers import get_deno_path, get_ytdlp_path

logger = logging.getLogger("ytclip")
router = APIRouter()

_TASKS_LOCK = threading.Lock()


# ── Task helpers ──

def _build_core(task_id: str, ai_providers: dict | None = None,
                subtitle_language: str = "id", output_dir: str | Path = "output",
                **extra):
    """Factory for AutoClipperCore wired into the shared TASKS dict."""
    from clipper_core import AutoClipperCore
    from openai import OpenAI

    def log_cb(msg: str):
        update_task(task_id, message=msg)

    def progress_cb(msg: str, progress: float):
        update_task(task_id, message=msg, progress=progress)

    def cancel_check() -> bool:
        t = get_task(task_id)
        return t is not None and t["status"] == "cancelled"

    def token_cb(gi: int, go: int, w: float, t: int):
        update_task(task_id, token_usage={
            "gpt_input": gi, "gpt_output": go,
            "whisper_seconds": w, "tts_chars": t,
        })

    ffmpeg_path = get_ffmpeg_path() or "ffmpeg"
    cfg = read_config()
    providers = ai_providers or cfg.get("ai_providers", {}) or {}
    merged_providers = resolve_env({"ai_providers": providers}).get("ai_providers", providers)

    defaults = {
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
    for role, fallback in defaults.items():
        if role not in merged_providers or not merged_providers[role].get("api_key"):
            merged_providers.setdefault(role, fallback)
        else:
            for k, v in fallback.items():
                merged_providers[role].setdefault(k, v)

    dummy_client = OpenAI(api_key="dummy")
    resolved = Path(output_dir).resolve()
    output_path = resolved
    if not (resolved.parent.name == "sessions" and resolved.name[:8].isdigit()):
        session_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = resolved / "sessions" / session_ts
    output_path.mkdir(parents=True, exist_ok=True)

    core = AutoClipperCore(
        client=dummy_client,
        ffmpeg_path=str(ffmpeg_path),
        ytdlp_path=os.getenv("YTDLP_PATH", "yt_dlp_module"),
        output_dir=str(output_path),
        temperature=float(os.getenv("TEMPERATURE", "1.0")),
        ai_providers=merged_providers,
        subtitle_language=subtitle_language,
        face_tracking_mode=cfg.get("face_tracking_mode", "mediapipe"),
        watermark_settings=cfg.get("watermark", {"enabled": False}),
        credit_watermark_settings=cfg.get("credit_watermark", {"enabled": False}),
        hook_style_settings=cfg.get("hook_style", {}),
        caption_style_settings=cfg.get("caption_style", {}),
        mediapipe_settings=cfg.get("mediapipe_settings", {}),
        export_both_versions=cfg.get("export_both_versions", False),
        log_callback=log_cb,
        progress_callback=progress_cb,
        token_callback=token_cb,
        cancel_check=cancel_check,
        **{k: v for k, v in extra.items() if v is not None},
    )
    return core


# ── Process manual / AI ──

@router.post("/api/process-manual")
def process_manual(req: ProcessManualRequest, background: BackgroundTasks):
    task_id = new_task("manual")
    background.add_task(_run_manual_processing, task_id, req)
    return {"task_id": task_id, "status": "pending"}


def _run_manual_processing(task_id: str, req: ProcessManualRequest):
    update_task(task_id, status="running")
    try:
        core = _build_core(task_id, subtitle_language=req.subtitle_language)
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
                update_task(task_id, status="cancelled", message="Cancelled by user")
                return
            highlight = clip.model_dump()
            highlight["transcript_text"] = (
                core.extract_transcript_for_highlight(srt_path, highlight) if srt_path else ""
            )
            core.process_clip(
                video_path, highlight, i, total,
                add_captions=req.add_captions, add_hook=req.add_hook,
            )
            results.append({"title": highlight.get("title", f"Clip {i}"), "status": "done"})
        core.cleanup()
        update_task(task_id, status="done", progress=1.0, message="All clips created", results=results)
    except Exception as e:
        update_task(task_id, status="error", error=str(e), message=f"Failed: {e}")


@router.post("/api/process-ai")
def process_ai(req: ProcessAIRequest, background: BackgroundTasks):
    task_id = new_task("ai")
    background.add_task(_run_ai_processing, task_id, req)
    return {"task_id": task_id, "status": "pending"}


def _run_ai_processing(task_id: str, req: ProcessAIRequest):
    update_task(task_id, status="running")
    try:
        core = _build_core(task_id, subtitle_language=req.subtitle_language)
        core.process(
            url=req.url, num_clips=req.num_clips,
            add_captions=req.add_captions, add_hook=req.add_hook,
        )
        update_task(task_id, status="done", progress=1.0, message="All clips created")
    except Exception as e:
        update_task(task_id, status="error", error=str(e), message=f"Failed: {e}")


# ── Status / cancel ──

@router.get("/api/render-jobs")
def list_render_jobs():
    with _TASKS_LOCK:
        jobs = [t for t in TASKS.values() if t.get("type") == "clip-render"]
    jobs.sort(key=lambda j: j.get("created_at", 0), reverse=True)
    return {"jobs": jobs}


@router.get("/api/status/{task_id}")
def get_status(task_id: str):
    task = get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.post("/api/cancel/{task_id}")
def cancel_task(task_id: str):
    task = get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if task["status"] not in ("pending", "running"):
        raise HTTPException(status_code=400, detail=f"Task is already {task['status']}")
    update_task(task_id, status="cancelled", message="Cancellation requested")
    return {"task_id": task_id, "status": "cancelled"}


# ── Sessions ──

@router.get("/api/sessions")
def list_sessions():
    output_dir = get_output_dir()
    sessions_dir = output_dir / "sessions"
    if not sessions_dir.exists():
        return {"sessions": []}
    result = []
    for session_dir in sorted(sessions_dir.iterdir(), reverse=True):
        if not session_dir.is_dir():
            continue
        session_file = session_dir / "session_data.json"
        if not session_file.exists():
            continue
        try:
            data = json.loads(session_file.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        data = migrate_highlights(data, session_file)
        video_info = data.get("video_info", {}) or {}
        highlights = data.get("highlights", [])
        yt_id = _extract_video_id(data.get("url", ""))
        result.append({
            "id": session_dir.name,
            "title": video_info.get("title", video_info.get("channel", session_dir.name)),
            "status": data.get("status", "unknown"),
            "highlights_count": len(highlights),
            "has_clips": (session_dir / "clips").exists(),
            "created_at": data.get("created_at", ""),
            "session_dir": str(session_dir),
            "url": data.get("url", ""),
            "thumbnail": f"https://img.youtube.com/vi/{yt_id}/mqdefault.jpg" if yt_id else "",
        })
    return {"sessions": result}


@router.get("/api/sessions/{session_id}")
def get_session(session_id: str):
    output_dir = get_output_dir()
    session_dir = output_dir / "sessions" / session_id
    session_file = session_dir / "session_data.json"
    if not session_file.exists():
        raise HTTPException(status_code=404, detail="Session not found")
    try:
        data = json.loads(session_file.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        raise HTTPException(status_code=500, detail="Failed to read session data")
    data = migrate_highlights(data, session_file)
    data["session_dir"] = str(session_dir)
    return data


@router.post("/api/sessions/{session_id}/download")
def download_source_video(session_id: str, background: BackgroundTasks):
    output_dir = get_output_dir()
    session_dir = output_dir / "sessions" / session_id
    session_file = session_dir / "session_data.json"
    if not session_file.exists():
        raise HTTPException(status_code=404, detail="Session not found")
    try:
        data = json.loads(session_file.read_text(encoding="utf-8"))
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to read session data")

    url = data.get("url", "")
    if not url:
        raise HTTPException(status_code=400, detail="Session has no source URL")

    download_dir = session_dir / "_source"
    download_dir.mkdir(exist_ok=True)
    output_path = str(download_dir / "source.mp4")
    media_url = f"/media/sessions/{session_id}/_source/source.mp4"

    if Path(output_path).exists():
        return {"status": "done", "path": output_path, "media_url": media_url,
                "size": Path(output_path).stat().st_size}

    def _download():
        import yt_dlp
        ydl_opts = {
            'outtmpl': output_path,
            'format': 'bestvideo[height<=1080]+bestaudio/best[height<=1080]',
            'merge_output_format': 'mp4', 'quiet': True,
        }
        cookies_path = str(COOKIES_FILE) if COOKIES_FILE.exists() else None
        if cookies_path:
            ydl_opts['cookiefile'] = cookies_path
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        logger.info("Downloaded source video for session %s: %s", session_id, output_path)

    background.add_task(_download)
    return {"status": "downloading", "path": output_path, "media_url": media_url}


@router.post("/api/sessions/delete")
def delete_session(req: SessionDeleteRequest):
    target = Path(req.session_dir)
    if not target.exists() or not target.is_dir():
        raise HTTPException(status_code=404, detail="Session not found")
    import shutil
    shutil.rmtree(target)
    return {"status": "deleted"}


@router.get("/api/sessions/{session_id}/transcript")
def get_session_transcript(session_id: str):
    output_dir = get_output_dir()
    session_dir = output_dir / "sessions" / session_id
    session_file = session_dir / "session_data.json"

    if session_file.exists():
        try:
            data = json.loads(session_file.read_text(encoding="utf-8"))
            all_clip_transcripts = []
            for h in data.get("highlights", []):
                t = h.get("transcript")
                if t and isinstance(t, list) and len(t):
                    all_clip_transcripts.extend(t)
            if all_clip_transcripts:
                return all_clip_transcripts
            saved = data.get("transcript")
            if saved and isinstance(saved, list) and len(saved):
                return saved
        except (json.JSONDecodeError, OSError):
            pass

    srt_path = session_dir / "_temp" / "source.id.srt"
    if not srt_path.exists() and session_file.exists():
        try:
            data = json.loads(session_file.read_text(encoding="utf-8"))
            alt = data.get("srt_path", "")
            if alt:
                srt_path = Path(alt)
        except (json.JSONDecodeError, OSError):
            pass

    if not srt_path.exists():
        raise HTTPException(status_code=404, detail="Transcript not found for this session")
    try:
        raw = srt_path.read_text(encoding="utf-8")
        return _parse_srt_blocks(raw)
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"Failed to read SRT: {e}")


@router.post("/api/sessions/{session_id}/transcribe")
def transcribe_session(session_id: str, clip_id: str = ""):
    from openai import OpenAI

    output_dir = get_output_dir()
    session_dir = output_dir / "sessions" / session_id
    if not session_dir.exists():
        raise HTTPException(404, f"Session {session_id} not found")

    source = find_session_source(session_dir, clip_id)
    if not source:
        raise HTTPException(404, detail="No video file found for this session")

    cfg = read_config()
    cm = cfg.get("ai_providers", {}).get("caption_maker", {})
    api_key = cm.get("api_key") or os.getenv("CM_API_KEY", "")
    base_url = cm.get("base_url") or os.getenv("CM_BASE_URL", "https://api.openai.com/v1")
    model = cm.get("model") or os.getenv("CM_MODEL", "whisper-1")

    if not api_key:
        raise HTTPException(400, detail="Whisper API key not configured")

    ffmpeg = get_ffmpeg_path()
    audio_path = source.with_suffix(".wav")
    try:
        subprocess.run(
            [ffmpeg, "-y", "-i", str(source), "-ar", "16000", "-ac", "1", str(audio_path)],
            capture_output=True, text=True, check=True,
        )
    except subprocess.CalledProcessError as e:
        raise HTTPException(500, detail=f"Audio extraction failed: {e.stderr[:200]}")

    try:
        client = OpenAI(api_key=api_key, base_url=base_url, timeout=600.0)
        with open(audio_path, "rb") as f:
            resp = client.audio.transcriptions.create(
                model=model, file=f, response_format="verbose_json",
                timestamp_granularities=["word"],
            )
        word_blocks = []
        for w in getattr(resp, "words", []):
            word_blocks.append({"start": round(w.start, 3), "end": round(w.end, 3), "text": w.word})
        if not word_blocks and hasattr(resp, "segments"):
            for seg in resp.segments:
                word_blocks.append({"start": round(seg.start, 3), "end": round(seg.end, 3), "text": seg.text.strip()})
        if not word_blocks:
            raise HTTPException(500, detail="Whisper returned no words or segments")

        session_file = session_dir / "session_data.json"
        if session_file.exists():
            try:
                data = json.loads(session_file.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                data = {}
        else:
            data = {}
        data["transcript"] = word_blocks
        data["transcript_model"] = model
        data["transcript_at"] = datetime.now().isoformat()
        if clip_id:
            for h in data.get("highlights", []):
                if h.get("id") == clip_id:
                    h["transcript"] = word_blocks
                    break
        session_file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return {"transcript": word_blocks, "model": model, "words": len(word_blocks)}
    except Exception as e:
        raise HTTPException(500, detail=f"Transcription failed: {e}")
    finally:
        if audio_path.exists():
            audio_path.unlink(missing_ok=True)


@router.get("/api/sessions/{session_id}/clips/{clip_id}/transcript")
def get_clip_transcript(session_id: str, clip_id: str):
    output_dir = get_output_dir()
    session_dir = output_dir / "sessions" / session_id
    session_file = session_dir / "session_data.json"
    if not session_file.exists():
        raise HTTPException(status_code=404, detail="Session not found")
    try:
        data = json.loads(session_file.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        raise HTTPException(status_code=500, detail="Failed to read session data")

    highlights = data.get("highlights", [])
    clip = None
    for h in highlights:
        if h.get("id") == clip_id:
            clip = h
            break
        if h.get("folder") == clip_id or h.get("folder_name") == clip_id:
            clip = h
            break
    if not clip:
        return []

    st = clip.get("start_time", "").replace(",", ".")
    et = clip.get("end_time", "").replace(",", ".")

    full_transcript = data.get("transcript")
    if full_transcript and isinstance(full_transcript, list) and len(full_transcript) and st and et:
        try:
            start_sec = _ts_to_sec(st)
            end_sec = _ts_to_sec(et)
            filtered = [b for b in full_transcript if b["start"] >= start_sec and b["end"] <= end_sec]
            if filtered:
                return filtered
        except (ValueError, KeyError):
            pass

    raw = clip.get("transcript_text", "").strip()
    if raw:
        blocks = _parse_srt_blocks(raw)
        if blocks:
            return blocks

    srt_path = data.get("srt_path", "")
    if srt_path and Path(srt_path).exists():
        if st and et:
            try:
                start_sec = _ts_to_sec(st)
                end_sec = _ts_to_sec(et)
                full_srt = Path(srt_path).read_text(encoding="utf-8")
                all_blocks = _parse_srt_blocks(full_srt)
                filtered = [b for b in all_blocks if b["start"] >= start_sec and b["end"] <= end_sec]
                if filtered:
                    return filtered
            except (OSError, ValueError):
                pass

    fallback = []
    title = clip.get("title", "")
    hook = clip.get("hook_text", "")
    if title:
        description = clip.get("description", "")
        text = hook or title
        if description and description != title:
            text += " — " + description
        st = clip.get("start_time", "00:00:00,000").replace(",", ".")
        et = clip.get("end_time", "00:00:10,000").replace(",", ".")
        fallback.append({"start": _ts_to_sec(st), "end": _ts_to_sec(et), "text": text})
    return fallback


@router.patch("/api/sessions/{session_id}/clips/{clip_id}/status")
def clip_update_status(session_id: str, clip_id: str, body: ClipStatusUpdateRequest):
    output_dir = get_output_dir()
    session_dir = output_dir / "sessions" / session_id
    session_file = session_dir / "session_data.json"
    if not session_file.exists():
        raise HTTPException(status_code=404, detail="Session not found")
    try:
        data = json.loads(session_file.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        raise HTTPException(status_code=500, detail="Failed to read session data")
    data = migrate_highlights(data, session_file)
    for h in data.get("highlights", []):
        if h.get("id") == clip_id:
            if body.is_downloaded is not None:
                h["is_downloaded"] = body.is_downloaded
            if body.pan_segments is not None:
                h["pan_segments"] = body.pan_segments
            session_file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            return {"status": "ok", "clip_id": clip_id}
    raise HTTPException(status_code=404, detail="Clip ID not found in session")


@router.post("/api/sessions/{session_id}/clips/{clip_id}/render")
def render_clip(session_id: str, clip_id: str, req: RenderClipRequest, background: BackgroundTasks):
    task_id = new_task("clip-render")
    background.add_task(build_trim_render_pipeline, task_id, session_id, clip_id, req)
    return {"task_id": task_id, "status": "pending"}


@router.post("/api/sessions/{session_id}/trending-audio")
async def upload_trending_audio(session_id: str, file: UploadFile = File(...)):
    """Upload a trending audio track. Returns absolute path to pass back into
    the render request's `trending_audio_path` field."""
    allowed = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"}
    ext = Path(file.filename or "").suffix.lower()
    if ext not in allowed:
        raise HTTPException(400, detail=f"Unsupported audio format. Allowed: {sorted(allowed)}")
    output_dir = get_output_dir()
    assets_dir = output_dir / "sessions" / session_id / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    dest = assets_dir / f"trending_{uuid.uuid4().hex[:8]}{ext}"
    content = await file.read()
    dest.write_bytes(content)
    logger.info("Trending audio saved: %s (%d bytes)", dest, len(content))
    return {"path": str(dest), "filename": file.filename, "size": len(content)}


@router.post("/api/sessions/{session_id}/clips/{clip_id}/autoframe")
def autoframe_clip(session_id: str, clip_id: str):
    try:
        import cv2
    except ImportError:
        raise HTTPException(400, detail="opencv-python-headless not installed")
    try:
        import mediapipe as mp
        from mediapipe.tasks.python.vision.face_detector import (
            FaceDetector as MPFaceDetector,
            FaceDetectorOptions as MPFaceDetectorOptions,
        )
        from mediapipe.tasks.python.core.base_options import BaseOptions
    except ImportError:
        raise HTTPException(400, detail="mediapipe not installed")

    MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "_models", "blaze_face_short_range.tflite")
    if not os.path.exists(MODEL_PATH):
        MODEL_PATH = "/tmp/blaze_face.tflite"
    if not os.path.exists(MODEL_PATH):
        raise HTTPException(400, detail="Face detection model not found")

    output_dir = get_output_dir()
    session_dir = output_dir / "sessions" / session_id
    session_file = session_dir / "session_data.json"

    source = find_session_source(session_dir, clip_id)
    if not source:
        raise HTTPException(404, detail="Video file not found for this clip")

    data = None
    if session_file.exists():
        try:
            data = json.loads(session_file.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass

    cap = cv2.VideoCapture(str(source))
    if not cap.isOpened():
        raise HTTPException(500, detail="Failed to open video file")

    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration = total_frames / fps if fps > 0 else 0
    if fps == 0:
        cap.release()
        raise HTTPException(500, detail="Could not determine video FPS")

    THRESHOLD = 0.3
    SAMPLE_INTERVAL = 1.0
    opts = MPFaceDetectorOptions(
        base_options=BaseOptions(model_asset_path=str(MODEL_PATH)),
        running_mode=MPFaceDetectorOptions.running_mode.IMAGE,
        min_detection_confidence=THRESHOLD,
    )
    detector = MPFaceDetector.create_from_options(opts)
    raw_samples = []

    frame_idx = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        t = frame_idx / fps
        frame_idx += 1
        if t % SAMPLE_INTERVAL > 0.05 and frame_idx > 1:
            continue
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = detector.detect(mp_img)
        detections = result.detections
        if detections:
            best = max(detections, key=lambda d: d.categories[0].score)
            bbox = best.bounding_box
            frame_w = frame.shape[1]
            cx = ((bbox.origin_x + bbox.width / 2) / frame_w) * 100
            raw_samples.append({"time": round(t, 2), "posX": round(cx, 1)})
        else:
            raw_samples.append({"time": round(t, 2), "posX": None})

    cap.release()
    detector.close()
    if not raw_samples:
        raise HTTPException(500, detail="No faces detected in video")

    SEGMENT_THRESHOLD = 7.0
    segments = []
    current_seg = {"start": 0.0, "end": duration, "posX": 50.0}
    last_valid_posX = 50.0

    for i, s in enumerate(raw_samples):
        if s["posX"] is not None:
            last_valid_posX = s["posX"]
        pos = s["posX"] if s["posX"] is not None else last_valid_posX
        s["posX"] = pos
        if i == 0:
            current_seg = {"start": s["time"], "end": duration, "posX": pos}
            continue
        prev = raw_samples[i - 1]
        prev_pos = prev["posX"] if prev["posX"] is not None else current_seg["posX"]
        if abs(pos - prev_pos) > SEGMENT_THRESHOLD:
            current_seg["end"] = s["time"]
            segments.append(current_seg)
            current_seg = {"start": s["time"], "end": duration, "posX": pos}

    if current_seg not in segments:
        segments.append(current_seg)

    merged = []
    for seg in segments:
        dur = seg["end"] - seg["start"]
        if dur < 1.0 and merged:
            merged[-1]["end"] = seg["end"]
            prev_dur = merged[-1]["end"] - merged[-1]["start"]
            total = prev_dur + dur
            if total > 0:
                merged[-1]["posX"] = round(
                    (merged[-1]["posX"] * prev_dur + seg["posX"] * dur) / total, 1
                )
        else:
            merged.append(seg)

    if data:
        for h in data.get("highlights", []):
            if h.get("id") == clip_id:
                h["pan_segments"] = merged
                break
        try:
            session_file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    return {"pan_segments": merged, "samples_analyzed": len(raw_samples), "duration_sec": round(duration, 1)}


# ── Clip download ──

@router.post("/api/clip/download")
def download_clip_section(req: ClipDownloadRequest):
    import tempfile
    out = tempfile.NamedTemporaryFile(suffix='.mp4', delete=False).name
    ytdlp = os.getenv("YTDLP_PATH", "yt_dlp_module")
    if ytdlp == "yt_dlp_module":
        import yt_dlp
        ydl_opts = {
            'outtmpl': out.replace('.mp4', '.%(ext)s'),
            'format': 'bestaudio/best',
            'download_ranges': lambda info, ctx: [{'start_time': _ts_to_sec(req.start_time), 'end_time': _ts_to_sec(req.end_time)}],
            'force_keyframes_at_cuts': True,
            'quiet': True,
        }
        cookies_path = str(COOKIES_FILE) if COOKIES_FILE.exists() else None
        if cookies_path:
            ydl_opts['cookiefile'] = cookies_path
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([req.url])
    else:
        subprocess.run([ytdlp, "-f", "bestaudio/best", "--download-sections",
                        f"*{req.start_time}-{req.end_time}", "--force-keyframes-at-cuts",
                        "-o", out, req.url], capture_output=True, text=True)

    if not Path(out).exists():
        raise HTTPException(status_code=500, detail="Downloaded section file not found")
    ffmpeg = get_ffmpeg_path()
    final = out.replace('.mp4', '_cut.mp4')
    result = subprocess.run(
        [ffmpeg, "-y", "-i", out, "-c", "copy", "-avoid_negative_ts", "make_zero", final],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise HTTPException(status_code=500, detail=f"FFmpeg cut failed: {result.stderr[:300]}")
    if not Path(final).exists():
        raise HTTPException(status_code=500, detail="FFmpeg did not produce output file")
    return {"path": final, "size": Path(final).stat().st_size}


@router.post("/api/clip/download-async")
def download_clip_section_async(req: ClipDownloadRequest, background: BackgroundTasks):
    task_id = new_task("clip-download")
    background.add_task(run_clip_download, task_id, req)
    return {"task_id": task_id, "status": "pending"}


# ── Highlights ──

@router.post("/api/highlights/find")
def highlights_find(req: HighlightFindRequest):
    from clipper_core import AutoClipperCore
    from openai import OpenAI

    cfg = resolve_env(read_config())
    ap = cfg.get("ai_providers", {})
    hp = ap.get("highlight_finder", {})
    hf_client = OpenAI(api_key=hp.get("api_key", "") or "dummy",
                       base_url=hp.get("base_url", "https://api.openai.com/v1"),
                       timeout=1200.0)
    model = hp.get("model", "gpt-4.1")
    temperature = cfg.get("temperature", 1.0)
    system_prompt = cfg.get("system_prompt",
        "Kamu adalah EDITOR SHORT-FORM TIER A...")
    cookies_path = str(COOKIES_FILE) if COOKIES_FILE.exists() else None
    ytdlp = os.getenv("YTDLP_PATH", "yt_dlp_module")

    try:
        subs = AutoClipperCore.get_available_subtitles(req.url, ytdlp, cookies_path)
        sub_code = None
        lang_code = req.subtitle_language.split(" - ")[0]
        for src_key in ("subtitles", "automatic_captions"):
            for entry in subs.get(src_key, []):
                if entry.get("code") == lang_code:
                    sub_code = entry["code"]; break
            if sub_code: break
        if not sub_code:
            for src_key in ("subtitles", "automatic_captions"):
                for entry in subs.get(src_key, []):
                    if lang_code in entry.get("code", "") or lang_code in entry.get("name", "").lower():
                        sub_code = entry["code"]; break
                if sub_code: break

        import tempfile as _tf
        srt_path = str(PROJECT_ROOT / "_temp" / f"subs_{uuid.uuid4().hex[:8]}.vtt")
        os.makedirs(os.path.dirname(srt_path), exist_ok=True)

        if not sub_code:
            for fb in ["en", "en-US", "en-GB"]:
                for src_key in ("subtitles", "automatic_captions"):
                    for entry in subs.get(src_key, []):
                        if entry.get("code") == fb:
                            sub_code = entry["code"]; break
                    if sub_code: break
                if sub_code: break

        if sub_code:
            import yt_dlp as ydl_mod
            ydl_opts = {
                'skip_download': True, 'writesubtitles': True, 'writeautomaticsub': True,
                'subtitleslangs': [sub_code], 'subtitlesformat': 'srt',
                'outtmpl': srt_path.replace(".vtt", ".%(ext)s"), 'quiet': True,
            }
            if cookies_path:
                ydl_opts['cookiefile'] = cookies_path
            with ydl_mod.YoutubeDL(ydl_opts) as ydl:
                ydl.download([req.url])
            expected_srt = Path(srt_path.replace(".vtt", f".{sub_code}.srt"))
            srt_data = expected_srt.read_text(encoding="utf-8") if expected_srt.exists() else ""
        else:
            srt_data = ""

        if not srt_data:
            if req.whisper_fallback:
                video_path = _download_video_full(req.url, cookies_path)
                try:
                    cm_config = ap.get("caption_maker", {})
                    whisper_client = OpenAI(
                        api_key=cm_config.get("api_key", "") or "dummy",
                        base_url=cm_config.get("base_url", "https://api.openai.com/v1"),
                        timeout=600.0,
                    )
                    wm = cm_config.get("model", req.whisper_model)
                    with open(video_path, "rb") as audio:
                        srt_data = whisper_client.audio.transcriptions.create(
                            model=wm, file=audio, response_format="srt")
                finally:
                    if video_path and Path(video_path).exists():
                        Path(video_path).unlink(missing_ok=True)
            else:
                raise HTTPException(status_code=400,
                    detail=f"No subtitles available for '{req.subtitle_language}' or English.")

        transcript = srt_data
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to download subtitles: {e}")

    video_title = req.url; channel_name = ""
    try:
        import yt_dlp as ydl_mod
        ydl_opts = {'quiet': True, 'skip_download': True}
        if cookies_path:
            ydl_opts['cookiefile'] = cookies_path
        with ydl_mod.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(req.url, download=False)
            video_title = info.get('title', req.url)
            cn = info.get('channel', '') or info.get('uploader', '') or ''
            channel_name = re.sub(r'[^\w\s-]', '', cn).strip().replace(' ', '_')[:20]
    except Exception:
        pass

    request_clips = req.num_clips + 3
    prompt = system_prompt.replace("{num_clips}", str(request_clips))
    prompt = prompt.replace("{transcript}", transcript)
    prompt = prompt.replace("{video_context}", f"Judul: {video_title}\n")

    try:
        response = hf_client.chat.completions.create(
            model=model, messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
        )
        raw = response.choices[0].message.content.strip()
        if raw.startswith("```"):
            raw = re.sub(r"```json?\n?", "", raw)
            raw = re.sub(r"```\n?", "", raw)
        highlights = json.loads(raw) if raw.startswith("{") or raw.startswith("[") else {"highlights": []}
        if isinstance(highlights, dict):
            highlights = highlights.get("highlights", highlights.get("clips", []))

        # Enrich highlights
        saved_srt = None
        if sub_code:
            srt_candidate = Path(srt_path.replace(".vtt", f".{sub_code}.srt"))
            if srt_candidate.exists():
                saved_srt = str(srt_candidate)

        final_highlights = []
        for h in highlights[:req.num_clips]:
            if not h.get("id"):
                h["id"] = uuid.uuid4().hex[:8]
            try:
                st = _ts_to_sec(h.get("start_time", "00:00:00,000"))
                et = _ts_to_sec(h.get("end_time", "00:00:10,000"))
                h["duration_seconds"] = round(max(et - st, 0), 1)
            except Exception:
                h["duration_seconds"] = 10.0
            h.setdefault("is_downloaded", "")
            vs = h.get("virality_score", 5)
            h.setdefault("viral_score_100", round(vs * 10 + 10, 1))
            if not h.get("viral_tier"):
                h["viral_tier"] = "🔥 High" if vs >= 8 else "⚡ Strong" if vs >= 6 else "💫 Moderate" if vs >= 4 else "📉 Low"
            if not h.get("viral_breakdown"):
                h["viral_breakdown"] = {
                    "score_100": h["viral_score_100"],
                    "tier": h["viral_tier"],
                    "signals": {
                        "ai_score": vs, "emotion": round(min(vs * 0.5, 5), 1),
                        "conflict": 0.0, "curiosity": round(min(vs * 0.4, 3), 1),
                        "intensity": 0.0, "punctuation": round(min(vs * 0.3, 2), 1),
                    },
                }
            final_highlights.append(h)

        # Rank by virality_score descending (best first), not chronological
        try:
            from viral_scorer import ViralScorer, annotate_all
            scorer = ViralScorer(
                ideal_duration=45.0,
                log_callback=lambda msg: None,
            )
            annotate_all(final_highlights, scorer)
            final_highlights = scorer.rank_highlights(final_highlights, prefer_high_score=True)
        except Exception:
            # Fallback: sort by virality_score descending
            final_highlights.sort(key=lambda h: h.get("virality_score", 5), reverse=True)
            for i, h in enumerate(final_highlights, 1):
                h["rank"] = i

        session_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_channel = re.sub(r'[^a-zA-Z0-9_-]', '_', (channel_name or ""))[:40]
        folder_name = f"{session_ts}_{safe_channel}" if safe_channel else session_ts
        session_dir = get_output_dir() / "sessions" / folder_name
        session_dir.mkdir(parents=True, exist_ok=True)
        session_data = {
            "url": req.url, "status": "highlights_found",
            "session_dir": str(session_dir),
            "video_info": {"title": video_title, "channel": channel_name},
            "highlights": final_highlights,
            "srt_path": saved_srt,
            "created_at": datetime.now().isoformat(),
        }
        session_file = session_dir / "session_data.json"
        session_file.write_text(json.dumps(session_data, indent=2, ensure_ascii=False))
        return {"highlights": final_highlights, "session_id": folder_name, "session_dir": str(session_dir)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI highlight extraction failed: {e}")


@router.post("/api/highlights/find-async")
def highlights_find_async(req: HighlightFindRequest, background: BackgroundTasks):
    task_id = new_task("highlights-find")
    background.add_task(_run_find_highlights, task_id, req)
    return {"task_id": task_id, "status": "pending"}


def _run_find_highlights(task_id: str, req: HighlightFindRequest):
    update_task(task_id, status="running", progress=0.0, message="Starting...")
    from clipper_core import AutoClipperCore
    from openai import OpenAI

    cfg = resolve_env(read_config())
    ap = cfg.get("ai_providers", {})
    hp = ap.get("highlight_finder", {})
    hf_client = OpenAI(api_key=hp.get("api_key", "") or "dummy",
                       base_url=hp.get("base_url", "https://api.openai.com/v1"), timeout=1200.0)
    model = hp.get("model", "gpt-4.1")
    temperature = cfg.get("temperature", 1.0)
    system_prompt = cfg.get("system_prompt", "Kamu adalah EDITOR SHORT-FORM TIER A...")
    cookies_path = str(COOKIES_FILE) if COOKIES_FILE.exists() else None
    ytdlp = os.getenv("YTDLP_PATH", "yt_dlp_module")

    try:
        update_task(task_id, message="Downloading subtitle...", progress=0.05)
        subs = AutoClipperCore.get_available_subtitles(req.url, ytdlp, cookies_path)
        sub_code = None
        lang_code = req.subtitle_language.split(" - ")[0]
        for src_key in ("subtitles", "automatic_captions"):
            for entry in subs.get(src_key, []):
                if entry.get("code") == lang_code:
                    sub_code = entry["code"]; break
            if sub_code: break
        if not sub_code:
            for src_key in ("subtitles", "automatic_captions"):
                for entry in subs.get(src_key, []):
                    if lang_code in entry.get("code", "") or lang_code in entry.get("name", "").lower():
                        sub_code = entry["code"]; break
                if sub_code: break
        if not sub_code:
            for fb in ["en", "en-US", "en-GB"]:
                for src_key in ("subtitles", "automatic_captions"):
                    for entry in subs.get(src_key, []):
                        if entry.get("code") == fb:
                            sub_code = entry["code"]; break
                    if sub_code: break
                if sub_code: break

        srt_data = ""
        saved_srt_path = None
        if sub_code:
            update_task(task_id, message=f"Downloading subtitle ({sub_code})...", progress=0.08)
            srt_path = str(PROJECT_ROOT / "_temp" / f"subs_{uuid.uuid4().hex[:8]}.vtt")
            os.makedirs(os.path.dirname(srt_path), exist_ok=True)
            import yt_dlp as ydl_mod
            ydl_opts = {
                'skip_download': True, 'writesubtitles': True, 'writeautomaticsub': True,
                'subtitleslangs': [sub_code], 'subtitlesformat': 'srt',
                'outtmpl': srt_path.replace(".vtt", ".%(ext)s"), 'quiet': True,
            }
            if cookies_path: ydl_opts['cookiefile'] = cookies_path
            with ydl_mod.YoutubeDL(ydl_opts) as ydl:
                ydl.download([req.url])
            expected_srt = Path(srt_path.replace(".vtt", f".{sub_code}.srt"))
            if expected_srt.exists():
                srt_data = expected_srt.read_text(encoding="utf-8")
                saved_srt_path = expected_srt

        if not srt_data and req.whisper_fallback:
            update_task(task_id, message="Downloading video for Whisper...", progress=0.15)
            video_path = _download_video_full(req.url, cookies_path)
            update_task(task_id, message="Transcribing with Whisper AI...", progress=0.3)
            try:
                cm_config = ap.get("caption_maker", {})
                whisper_client = OpenAI(
                    api_key=cm_config.get("api_key", "") or "dummy",
                    base_url=cm_config.get("base_url", "https://api.openai.com/v1"),
                    timeout=600.0,
                )
                wm = cm_config.get("model", req.whisper_model)
                with open(video_path, "rb") as audio:
                    srt_data = whisper_client.audio.transcriptions.create(model=wm, file=audio, response_format="srt")
            finally:
                if video_path and Path(video_path).exists():
                    Path(video_path).unlink(missing_ok=True)
        elif not srt_data:
            update_task(task_id, status="error", message="No subtitles available", error="Video has no captions")
            return

        transcript = srt_data
        update_task(task_id, message="Fetching video info...", progress=0.55)
        video_title = req.url; channel_name = ""
        try:
            import yt_dlp as ydl_mod
            ydl_opts = {'quiet': True, 'skip_download': True}
            if cookies_path: ydl_opts['cookiefile'] = cookies_path
            with ydl_mod.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(req.url, download=False)
                video_title = info.get('title', req.url)
                cn = info.get('channel', '') or info.get('uploader', '') or ''
                channel_name = re.sub(r'[^\w\s-]', '', cn).strip().replace(' ', '_')[:20]
        except Exception:
            pass

        update_task(task_id, message="Analyzing with AI...", progress=0.6)
        request_clips = req.num_clips + 3
        prompt = system_prompt.replace("{num_clips}", str(request_clips))
        prompt = prompt.replace("{transcript}", transcript)
        prompt = prompt.replace("{video_context}", f"Judul: {video_title}\n")

        response = hf_client.chat.completions.create(
            model=model, messages=[{"role": "user", "content": prompt}], temperature=temperature,
        )
        raw = response.choices[0].message.content.strip()
        if raw.startswith("```"):
            raw = re.sub(r"```json?\n?", "", raw)
            raw = re.sub(r"```\n?", "", raw)

        # Robust JSON extraction — LLM may return malformed JSON.
        highlights = []
        try:
            parsed = json.loads(raw) if raw.startswith("{") or raw.startswith("[") else {"highlights": []}
        except json.JSONDecodeError:
            logger.warning("LLM returned malformed JSON, attempting extraction...")
            try:
                depth = 0
                start = max(raw.find("["), raw.find("{"))
                if start < 0:
                    raise ValueError("No JSON start found")
                for i, ch in enumerate(raw[start:], start):
                    if ch in ("[", "{"):
                        depth += 1
                    elif ch in ("]", "}"):
                        depth -= 1
                        if depth == 0:
                            snippet = raw[start:i + 1]
                            parsed = json.loads(snippet)
                            break
                else:
                    raise ValueError("Unmatched brackets")
            except Exception:
                logger.warning("Salvage failed, returning empty highlights")
                parsed = {"highlights": []}

        if isinstance(parsed, list):
            highlights = parsed
        elif isinstance(parsed, dict):
            highlights = parsed.get("highlights", parsed.get("clips", []))
        else:
            highlights = []

        update_task(task_id, message="Saving session...", progress=0.9)
        session_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_channel = re.sub(r'[^a-zA-Z0-9_-]', '_', (channel_name or ""))[:40]
        folder_name = f"{session_ts}_{safe_channel}" if safe_channel else session_ts
        session_dir = get_output_dir() / "sessions" / folder_name
        session_dir.mkdir(parents=True, exist_ok=True)

        srt_session_path = None
        if saved_srt_path and saved_srt_path.exists():
            try:
                srt_dest = session_dir / saved_srt_path.name
                import shutil
                shutil.copy2(str(saved_srt_path), str(srt_dest))
                srt_session_path = str(srt_dest)
            except Exception:
                pass

        final_highlights = []
        for h in highlights[:req.num_clips]:
            if not h.get("id"):
                h["id"] = uuid.uuid4().hex[:8]
            try:
                st = _ts_to_sec(h.get("start_time", "00:00:00,000"))
                et = _ts_to_sec(h.get("end_time", "00:00:10,000"))
                h["duration_seconds"] = round(max(et - st, 0), 1)
            except Exception:
                h["duration_seconds"] = 10.0
            h.setdefault("is_downloaded", "")
            vs = h.get("virality_score", 5)
            h.setdefault("viral_score_100", round(vs * 10 + 10, 1))
            if not h.get("viral_tier"):
                h["viral_tier"] = "🔥 High" if vs >= 8 else "⚡ Strong" if vs >= 6 else "💫 Moderate" if vs >= 4 else "📉 Low"
            if not h.get("viral_breakdown"):
                h["viral_breakdown"] = {
                    "score_100": h["viral_score_100"], "tier": h["viral_tier"],
                    "signals": {
                        "ai_score": vs, "emotion": round(min(vs * 0.5, 5), 1),
                        "conflict": 0.0, "curiosity": round(min(vs * 0.4, 3), 1),
                        "intensity": 0.0, "punctuation": round(min(vs * 0.3, 2), 1),
                    },
                }
            final_highlights.append(h)

        # Rank by virality_score descending (best first), not chronological
        try:
            from viral_scorer import ViralScorer, annotate_all
            scorer = ViralScorer(
                ideal_duration=45.0,
                log_callback=lambda msg: None,
            )
            annotate_all(final_highlights, scorer)
            final_highlights = scorer.rank_highlights(final_highlights, prefer_high_score=True)
        except Exception:
            # Fallback: sort by virality_score descending
            final_highlights.sort(key=lambda h: h.get("virality_score", 5), reverse=True)
            for i, h in enumerate(final_highlights, 1):
                h["rank"] = i

        session_data = {
            "url": req.url, "status": "highlights_found",
            "session_dir": str(session_dir),
            "video_info": {"title": video_title, "channel": channel_name},
            "highlights": final_highlights,
            "srt_path": srt_session_path,
            "created_at": datetime.now().isoformat(),
        }
        session_file = session_dir / "session_data.json"
        session_file.write_text(json.dumps(session_data, indent=2, ensure_ascii=False), encoding="utf-8")
        update_task(task_id, status="done", progress=1.0, message="Highlights found!",
                    highlights=final_highlights, session_id=folder_name,
                    session_dir=str(session_dir), url=req.url,
                    num_clips=req.num_clips, subtitle_language=req.subtitle_language)
    except Exception as e:
        update_task(task_id, status="error", error=str(e), message=str(e))
        logger.error("Find highlights failed: %s", e, exc_info=True)


@router.post("/api/highlights/process-selected")
def highlights_process_selected(req: HighlightProcessRequest, background: BackgroundTasks):
    task_id = new_task("highlight-process")
    background.add_task(_run_highlight_processing, task_id, req)
    return {"task_id": task_id, "status": "pending"}


def _run_highlight_processing(task_id: str, req: HighlightProcessRequest):
    update_task(task_id, status="running")
    try:
        if req.session_id and not req.session_dir:
            req.session_dir = str(get_output_dir() / "sessions" / req.session_id)
        if req.session_dir:
            session_dir = Path(req.session_dir)
            session_dir.mkdir(parents=True, exist_ok=True)
            core = _build_core(task_id, output_dir=str(session_dir))
        else:
            core = _build_core(task_id)
            session_dir = Path(core.output_dir)
            session_dir.mkdir(parents=True, exist_ok=True)

        highlights = []
        for h in req.selected_highlights:
            d = h.model_dump()
            custom_audio = d.get("custom_audio_path") or ""
            if custom_audio and not Path(custom_audio).exists():
                d["custom_audio_path"] = ""
            highlights.append(d)

        core.process_selected_highlights(
            url=req.url, selected_highlights=highlights,
            session_dir=session_dir, add_captions=req.add_captions, add_hook=req.add_hook,
        )
        core.cleanup()
        update_task(task_id, status="done", progress=1.0, message="All clips created",
                     session_id=session_dir.name if session_dir else "")

        # ── Auto-SEO after processing (matches desktop _maybe_auto_generate_seo) ──
        seo_config = read_config().get("auto_seo", {})
        if seo_config.get("enabled", False):
            _auto_generate_seo_for_session(session_dir, task_id)
    except Exception as e:
        update_task(task_id, status="error", error=str(e), message=f"Failed: {e}")


def _auto_generate_seo_for_session(session_dir: Path, task_id: str):
    """Auto-generate SEO metadata for all clips in session (matches desktop)."""
    clips_dir = session_dir / "clips"
    if not clips_dir.exists():
        return

    # Collect clips with data.json + master.mp4
    clip_folders = []
    for d in sorted(d for d in clips_dir.iterdir() if d.is_dir()):
        data_file = d / "data.json"
        # Find master.mp4 (possibly nested in timestamp subdir)
        master = d / "master.mp4"
        if not master.exists():
            subs = sorted(
                [s for s in d.iterdir() if s.is_dir() and (s / "master.mp4").exists()],
                reverse=True,
            )
            if subs:
                master = subs[0] / "master.mp4"
        if data_file.exists() and master.exists():
            clip_folders.append(d)

    if not clip_folders:
        return

    cfg = read_config()
    seo_config = cfg.get("auto_seo", {})
    ap = cfg.get("ai_providers", {})
    yt = ap.get("youtube_title_maker", {})
    if not yt.get("api_key"):
        yt = ap.get("highlight_finder", {})

    from openai import OpenAI
    client = OpenAI(
        api_key=yt.get("api_key", "") or "dummy",
        base_url=yt.get("base_url", "https://api.openai.com/v1"),
    )
    model = yt.get("model", "gpt-4.1")
    temperature = cfg.get("temperature", 1.0)
    research_tags = seo_config.get("research_trending_tags", True)
    max_tags = seo_config.get("max_tags", 12)

    from seo_utils import generate_seo_enriched

    def worker():
        for folder in clip_folders:
            try:
                with open(folder / "data.json", "r", encoding="utf-8") as f:
                    data = json.load(f)

                title = data.get("title", "Untitled")
                hook = data.get("hook_text", title)
                transcript = data.get("transcript_text", "")

                # Generate both YouTube + Facebook (matches desktop _generate_card_seo)
                yt_seo = generate_seo_enriched(
                    client, title, hook, transcript, model, temperature,
                    platform="youtube", research_tags=research_tags, max_tags=max_tags,
                )
                fb_seo = generate_seo_enriched(
                    client, title, hook, transcript, model, temperature,
                    platform="facebook", research_tags=research_tags, max_tags=max_tags,
                )

                data["youtube_title"] = yt_seo.get("title", title)
                data["youtube_description"] = yt_seo.get("description", "")
                data["youtube_tags"] = yt_seo.get("tags", [])
                data["facebook_title"] = fb_seo.get("title", title)
                data["facebook_description"] = fb_seo.get("description", "")

                with open(folder / "data.json", "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.warning("Auto-SEO failed for %s: %s", folder.name, e)

    threading.Thread(target=worker, daemon=True).start()


@router.post("/api/highlights/downloaded")
def highlights_mark_downloaded(req: HighlightDownloadedRequest):
    session_file = Path(req.session_dir) / "session_data.json"
    if not session_file.exists():
        raise HTTPException(status_code=404, detail="Session not found")
    try:
        data = json.loads(session_file.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        raise HTTPException(status_code=500, detail="Failed to read session data")
    for h in data.get("highlights", []):
        if h.get("id") == req.highlight_id:
            h["is_downloaded"] = True
            session_file.write_text(json.dumps(data, indent=2, ensure_ascii=False))
            return {"status": "ok", "highlight_id": req.highlight_id}
    raise HTTPException(status_code=404, detail="Highlight ID not found in session")


@router.get("/api/videos")
def list_videos():
    output_dir = get_output_dir()
    sessions_dir = output_dir / "sessions"
    if not sessions_dir.exists():
        return {"videos": []}
    clips = []
    for session_dir in sorted(sessions_dir.iterdir(), reverse=True):
        session_data_file = session_dir / "session_data.json"
        session_info = {}
        if session_data_file.exists():
            try:
                session_info = json.loads(session_data_file.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                pass
        clips_dir = session_dir / "clips"
        if not clips_dir.exists():
            continue
        for clip_folder in sorted(clips_dir.iterdir()):
            if not clip_folder.is_dir():
                continue
            master = clip_folder / "master.mp4"
            if not master.exists():
                subs = [d for d in clip_folder.iterdir() if d.is_dir()]
                for sub in sorted(subs, reverse=True):
                    candidate = sub / "master.mp4"
                    if candidate.exists():
                        master = candidate
                        break
            if not master.exists():
                continue
            data_json = clip_folder / "data.json"
            clip_meta = {
                "id": clip_folder.name, "session": session_dir.name,
                "title": session_info.get("video_info", {}).get("title", clip_folder.name),
                "thumbnail_url": None, "duration": 0, "hook_text": "",
                "folder_name": clip_folder.name,
                "uploaded_to_youtube": False, "youtube_url": None,
                "created_at": clip_folder.name,
            }
            if data_json.exists():
                try:
                    meta = json.loads(data_json.read_text(encoding="utf-8"))
                    clip_meta.update(meta)
                except (json.JSONDecodeError, OSError):
                    pass
            clips.append(clip_meta)
    clips.sort(key=lambda c: c.get("created_at", ""), reverse=True)
    return {"videos": clips}


# ── Hook / Audio ──

@router.post("/api/hook/add")
def hook_add(req: HookAddRequest):
    if not os.path.exists(req.video_path):
        raise HTTPException(status_code=400, detail=f"Video file not found: {req.video_path}")
    from clipper_core import AutoClipperCore
    from openai import OpenAI
    core = _build_core(new_task("hook"))
    output = req.output_path or (Path(req.video_path).parent / "with_hook.mp4")
    try:
        if req.voice_model:
            core.hook_model = req.voice_model
        core.add_hook_with_progress(
            input_path=req.video_path, hook_text=req.hook_text,
            output_path=str(output), progress_callback=lambda p: None,
        )
        core.cleanup()
        return {"status": "success", "new_video_path": str(output)}
    except Exception as e:
        core.cleanup()
        if "quota" in str(e).lower() or "rate" in str(e).lower():
            raise HTTPException(status_code=429, detail=f"TTS rate limit: {e}")
        raise HTTPException(status_code=500, detail=f"Hook generation failed: {e}")


@router.post("/api/hook/custom-audio")
async def hook_custom_audio(
    video_path: str = Form(...),
    hook_text: str = Form(...),
    output_path: str = Form(""),
    audio_file: UploadFile = File(...),
):
    if not os.path.exists(video_path):
        raise HTTPException(status_code=400, detail=f"Video file not found: {video_path}")
    from clipper_core import AutoClipperCore
    from openai import OpenAI

    audio_ext = Path(audio_file.filename or "audio.mp3").suffix
    audio_path = str(PROJECT_ROOT / "_temp" / f"custom_hook_{uuid.uuid4().hex[:8]}{audio_ext}")
    os.makedirs(os.path.dirname(audio_path), exist_ok=True)
    try:
        content = await audio_file.read()
        with open(audio_path, "wb") as f:
            f.write(content)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to save audio: {e}")

    core = _build_core(new_task("hook-custom"))
    output = output_path or (Path(video_path).parent / "with_hook.mp4")
    try:
        core.add_hook_with_progress(
            input_path=video_path, hook_text=hook_text,
            output_path=str(output), progress_callback=lambda p: None,
            audio_path=audio_path,
        )
        core.cleanup()
        return {"status": "success", "new_video_path": str(output)}
    except Exception as e:
        core.cleanup()
        raise HTTPException(status_code=500, detail=f"Custom hook injection failed: {e}")


@router.post("/api/audio/upload")
async def audio_upload(file: UploadFile = File(...)):
    audio_ext = Path(file.filename or "audio.mp3").suffix
    audio_path = str(PROJECT_ROOT / "_temp" / f"custom_audio_{uuid.uuid4().hex[:8]}{audio_ext}")
    os.makedirs(os.path.dirname(audio_path), exist_ok=True)
    try:
        content = await file.read()
        with open(audio_path, "wb") as f:
            f.write(content)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to save audio: {e}")
    return {"path": audio_path, "filename": file.filename}


# ── Credit edit / Contact / SEO ──

@router.post("/api/credit/edit")
def credit_edit(req: CreditEditRequest):
    if not os.path.exists(req.video_path):
        raise HTTPException(status_code=400, detail=f"Video file not found: {req.video_path}")
    from credit_editor import CreditEditor
    ffmpeg = get_ffmpeg_path()
    editor = CreditEditor(ffmpeg_path=ffmpeg)
    video = Path(req.video_path)
    output = video.parent / f"{video.stem}_credit{video.suffix}"
    try:
        editor.apply(
            video_path=req.video_path, output_path=str(output),
            text=req.credit_settings.text or "Thanks for watching!",
            position_x=req.credit_settings.position_x,
            position_y=req.credit_settings.position_y,
            size=req.credit_settings.size, opacity=req.credit_settings.opacity,
            color=req.credit_settings.color, box=req.credit_settings.box,
        )
        return {"status": "success", "new_video_path": str(output)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Credit overlay failed: {e}")


@router.post("/api/contact")
def contact_submit(req: ContactFormRequest):
    import re as _re
    if not _re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', req.email):
        raise HTTPException(status_code=400, detail="Invalid email format")
    payload = {
        "installation_id": read_config().get("installation_id", ""),
        "nama": req.name, "email": req.email, "phone": req.phone,
        "jenis": req.subject, "message": req.message,
    }
    try:
        import urllib.request
        data = json.dumps(payload).encode("utf-8")
        r = urllib.request.Request(
            "https://api.ytclip.org/webhook/yt-clipper/contact-form",
            data=data, headers={"Content-Type": "application/json", "User-Agent": "YT-Short-Clipper-Backend"},
            method="POST",
        )
        with urllib.request.urlopen(r, timeout=10) as resp:
            if resp.status == 200:
                return {"status": "success", "message": "Message sent successfully"}
    except Exception:
        pass
    contact_dir = PROJECT_ROOT / "_contact_submissions"
    contact_dir.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    (contact_dir / f"{stamp}_{req.name.replace(' ', '_')}.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return {"status": "success", "message": "Message saved (webhook unavailable)"}


@router.post("/api/seo")
def seo_generate(req: SEORequest):
    cfg = read_config()
    ap = cfg.get("ai_providers", {})
    yt = ap.get("youtube_title_maker", {})
    # Use youtube_title_maker if configured, else fallback to highlight_finder
    if not yt.get("api_key"):
        yt = ap.get("highlight_finder", {})
    from openai import OpenAI
    client = OpenAI(api_key=yt.get("api_key", "") or "dummy",
                    base_url=yt.get("base_url", "https://api.openai.com/v1"))
    from seo_utils import generate_seo_enriched

    # Load transcript from disk if frontend didn't provide one
    transcript_text = req.clip_data.transcript_text or ""
    if not transcript_text and req.session_id and req.clip_id:
        session_dir = get_output_dir() / "sessions" / req.session_id
        clip_folder = session_dir / "clips" / req.clip_id
        data_file = clip_folder / "data.json"
        if not clip_folder.exists():
            # Try find clip by id in any subfolder
            clips_dir = session_dir / "clips"
            if clips_dir.exists():
                for sub in sorted(clips_dir.iterdir(), reverse=True):
                    df = sub / "data.json"
                    if df.exists():
                        try:
                            d = json.loads(df.read_text(encoding="utf-8"))
                            if d.get("id", sub.name) == req.clip_id:
                                clip_folder = sub
                                data_file = df
                                break
                        except Exception:
                            pass
        if data_file.exists():
            try:
                d = json.loads(data_file.read_text(encoding="utf-8"))
                transcript_text = d.get("transcript_text", "") or transcript_text
            except Exception:
                pass

    metadata = generate_seo_enriched(
        client=client,
        clip_title=req.clip_data.title or "Untitled",
        hook_text=req.clip_data.hook_text or req.clip_data.title or "",
        transcript_text=transcript_text,
        model=yt.get("model") or req.model or "gpt-4.1",
        temperature=req.temperature,
        platform=req.platform,
        research_tags=req.research_tags,
        max_tags=req.max_tags,
    )
    return {"clip": req.clip_data.model_dump(), "seo": metadata}


@router.post("/api/seo/batch")
def seo_generate_batch(req: SEOBatchRequest):
    cfg = read_config()
    ap = cfg.get("ai_providers", {})
    yt = ap.get("youtube_title_maker", {})
    if not yt.get("api_key"):
        yt = ap.get("highlight_finder", {})
    from openai import OpenAI
    client = OpenAI(api_key=yt.get("api_key", "") or "dummy",
                    base_url=yt.get("base_url", "https://api.openai.com/v1"))
    from seo_utils import generate_seo_enriched
    results = []
    for clip in req.clips:
        meta = generate_seo_enriched(
            client=client, clip_title=clip.title or "Untitled",
            hook_text=clip.hook_text or clip.title or "",
            transcript_text=clip.transcript_text or "",
            model=yt.get("model") or req.model or "gpt-4.1",
            temperature=req.temperature,
            platform=req.platform,
            research_tags=req.research_tags,
            max_tags=req.max_tags,
        )
        results.append({"clip": clip.model_dump(), "seo": meta})
    return {"results": results}


@router.post("/api/sessions/{session_id}/clips/{clip_id}/seo")
def seo_save(session_id: str, clip_id: str, req: SEOSaveRequest):
    """Persist SEO metadata to the clip's data.json (mirrors desktop seo_metadata.py)."""
    session_dir = get_output_dir() / "sessions" / session_id
    if not session_dir.exists():
        raise HTTPException(404, f"Session {session_id} not found")

    # Find clip folder – try clips/{clip_id} then any clips/* with matching id
    clips_dir = session_dir / "clips"
    clip_folder = clips_dir / clip_id
    if not clip_folder.exists() and clips_dir.exists():
        # Fallback: search subdirectories for one containing this clip_id in data.json
        for sub in sorted(clips_dir.iterdir(), reverse=True):
            df = sub / "data.json"
            if df.exists():
                try:
                    d = json.loads(df.read_text(encoding="utf-8"))
                    if d.get("id", sub.name) == clip_id:
                        clip_folder = sub
                        break
                except Exception:
                    pass

    data_file = clip_folder / "data.json"
    try:
        if data_file.exists():
            data = json.loads(data_file.read_text(encoding="utf-8"))
        else:
            data = {}
    except Exception:
        data = {}

    data["youtube_title"] = req.youtube_title
    data["youtube_description"] = req.youtube_description
    data["youtube_tags"] = req.youtube_tags

    clip_folder.mkdir(parents=True, exist_ok=True)
    data_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    return {"status": "saved", "clip_id": clip_id, "session_id": session_id, "path": str(data_file)}


# ── Voice hook ──

@router.post("/api/sessions/{session_id}/clips/{clip_id}/voice-hook")
async def voice_hook_upload(
    session_id: str, clip_id: str,
    tts_text: str = Form(""),
    audio_file: UploadFile | None = File(None),
):
    output_dir = get_output_dir()
    session_dir = output_dir / "sessions" / session_id
    if not session_dir.exists():
        raise HTTPException(404, f"Session {session_id} not found")
    temp_dir = session_dir / "_temp"
    temp_dir.mkdir(parents=True, exist_ok=True)
    out_path = temp_dir / f"clip_{clip_id}_voice_hook.mp3"

    final_text = tts_text
    source_type = "upload" if (audio_file and audio_file.filename) else "tts"
    if audio_file and audio_file.filename:
        content = await audio_file.read()
        ext = Path(audio_file.filename).suffix
        if ext.lower() not in (".mp3", ".wav", ".m4a", ".ogg"):
            raise HTTPException(400, detail="Unsupported audio format")
        out_path = temp_dir / f"clip_{clip_id}_voice_hook{ext}"
        with open(out_path, "wb") as f:
            f.write(content)
    elif tts_text.strip():
        cfg = read_config()
        hm = cfg.get("ai_providers", {}).get("hook_maker", {})
        api_key = hm.get("api_key") or os.getenv("HM_API_KEY", "")
        base_url = hm.get("base_url") or os.getenv("HM_BASE_URL", "https://api.openai.com/v1")
        model = hm.get("model") or os.getenv("HM_MODEL", "tts-1")
        voice = hm.get("voice") or os.getenv("HM_VOICE", "nova")
        if not api_key:
            raise HTTPException(400, detail="TTS API key not configured")
        from openai import OpenAI
        client = OpenAI(api_key=api_key, base_url=base_url, timeout=60.0)
        resp = client.audio.speech.create(model=model, voice=voice, input=tts_text)
        resp.stream_to_file(str(out_path))
    else:
        raise HTTPException(400, detail="Provide either tts_text or audio_file")

    if not out_path.exists():
        raise HTTPException(500, detail="Failed to save voice hook audio")

    session_file = session_dir / "session_data.json"
    if session_file.exists():
        try:
            data = json.loads(session_file.read_text(encoding="utf-8"))
            for h in data.get("highlights", []):
                if h.get("id") == clip_id:
                    h["voice_hook_type"] = source_type
                    h["voice_hook_path"] = str(out_path)
                    if final_text:
                        h["voice_hook_text"] = final_text
                    session_file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
                    break
        except (json.JSONDecodeError, OSError):
            pass
    return {"status": "ok", "path": str(out_path), "tts_text": final_text or ""}


# ── Thumbnail time ──

@router.patch("/api/sessions/{session_id}/clips/{clip_id}/thumb")
async def patch_thumbnail(
    session_id: str, clip_id: str,
    thumbnail_time: float = Form(0.0),
):
    output_dir = get_output_dir()
    session_dir = output_dir / "sessions" / session_id
    session_file = session_dir / "session_data.json"
    if not session_file.exists():
        raise HTTPException(404, detail="Session not found")
    try:
        data = json.loads(session_file.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        raise HTTPException(500, detail="Failed to read session data")
    for h in data.get("highlights", []):
        if h.get("id") == clip_id:
            h["thumbnail_time"] = thumbnail_time
            session_file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            return {"status": "ok", "thumbnail_time": thumbnail_time}
    raise HTTPException(404, detail="Clip ID not found in session")


# ── Render (legacy) ──

@router.post("/api/render")
def render_video(job: RenderJob):
    from schemas.requests import RenderJob

    source = Path(job.source_path)
    if not source.exists():
        raise HTTPException(status_code=400, detail=f"Source not found: {job.source_path}")
    output_dir = source.parent / "_renders"
    output_dir.mkdir(exist_ok=True)
    output = str(output_dir / job.output_filename)
    ffmpeg = get_ffmpeg_path()
    duration = job.end - job.start
    if duration <= 0:
        raise HTTPException(status_code=400, detail="end must be greater than start")
    cmd = [ffmpeg, "-y", "-ss", str(job.start), "-i", job.source_path,
           "-t", str(duration), "-c:v", "libx264", "-preset", "fast", "-crf", "18",
           "-c:a", "aac", "-b:a", "192k", output]
    if job.crop == "9:16":
        cmd = [ffmpeg, "-y", "-i", job.source_path,
               "-vf", "crop=ih*9/16:ih", "-ss", str(job.start), "-t", str(duration),
               "-c:v", "libx264", "-preset", "fast", "-crf", "18",
               "-c:a", "aac", "-b:a", "192k", output]
    logger.info("Rendering: %s", " ".join(cmd))
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise HTTPException(status_code=500, detail=f"Render failed: {result.stderr[:300]}")
    return {"status": "done", "path": output, "size": Path(output).stat().st_size}


# ── Subtitles ──

@router.get("/api/subtitles")
def get_subtitles(url: str = Query(..., description="YouTube video URL")):
    """Sync subtitle check — blocks until yt-dlp returns."""
    from clipper_core import AutoClipperCore
    cookies_path = str(COOKIES_FILE) if COOKIES_FILE.exists() else None
    ytdlp = os.getenv("YTDLP_PATH", "yt_dlp_module")
    result = AutoClipperCore.get_available_subtitles(url, ytdlp, cookies_path)
    return result


@router.post("/api/subtitles/async")
def get_subtitles_async(body: dict, background: BackgroundTasks):
    """Async subtitle check — returns task_id, frontend polls /api/status/{id}.
    Body: {\"url\": \"https://youtube.com/...\"}
    """
    from clipper_core import AutoClipperCore

    url = body.get("url", "")
    if not url:
        raise HTTPException(status_code=400, detail="url is required")

    task_id = new_task("subtitles-check")
    cookies_path = str(COOKIES_FILE) if COOKIES_FILE.exists() else None
    ytdlp = os.getenv("YTDLP_PATH", "yt_dlp_module")

    def _check():
        update_task(task_id, status="running", message="Fetching subtitle info...", progress=0.0)
        try:
            result = AutoClipperCore.get_available_subtitles(url, ytdlp, cookies_path)
            has_subtitles = bool(result.get("subtitles") or result.get("automatic_captions"))
            lang_count = len(result.get("subtitles", []) or []) + len(result.get("automatic_captions", []) or [])
            update_task(task_id, status="done", progress=1.0, message="Done",
                        available=has_subtitles, languages=lang_count, subtitles=result)
        except Exception as e:
            update_task(task_id, status="error", error=str(e), message=str(e))

    background.add_task(_check)
    return {"task_id": task_id, "status": "pending"}


# ── Advanced tools ──

@router.post("/api/batch/process")
def batch_process(req: BatchProcessRequest, background: BackgroundTasks):
    from batch_processor import BatchProcessor

    def run_batch():
        batch_id = uuid.uuid4().hex[:12]
        try:
            processor = BatchProcessor(
                ytdlp_path=os.getenv("YTDLP_PATH", "yt_dlp_module"),
                cookies_path=str(COOKIES_FILE) if COOKIES_FILE.exists() else None,
                output_dir=str((PROJECT_ROOT / "output" / f"batch_{batch_id}").resolve()),
                log_callback=lambda m: logger.info("[Batch %s] %s", batch_id, m),
            )
            def core_factory(task_id):
                return _build_core(task_id)
            for item in req.urls:
                video_entries = processor.extract_videos(item.url)
                manifest = processor.process_batch(
                    videos=video_entries, num_clips_per_video=item.num_clips,
                    core_factory=core_factory,
                    add_captions=item.add_captions, add_hook=item.add_hook,
                )
            return {"batch_id": batch_id, "status": "done"}
        except Exception as e:
            return {"batch_id": batch_id, "status": "error", "error": str(e)}

    task_id = new_task("batch")
    background.add_task(run_batch)
    return {"batch_id": task_id, "status": "queued"}


@router.post("/api/broll/inject")
def broll_inject(req: BRollInjectRequest):
    if not os.path.exists(req.main_video_path):
        raise HTTPException(400, detail=f"Video not found: {req.main_video_path}")
    ffmpeg = get_ffmpeg_path()
    from broll_injector import BrollInjector
    injector = BrollInjector(ffmpeg_path=ffmpeg, max_inserts=req.max_inserts,
                             show_duration=req.show_duration)
    out = Path(req.main_video_path).parent / f"{Path(req.main_video_path).stem}_broll{Path(req.main_video_path).suffix}"
    try:
        ok = injector.inject(video_path=req.main_video_path, output_path=str(out),
                             word_timings=None, client=None)
        if ok:
            return {"status": "success", "new_video_path": str(out)}
        raise Exception("B-roll inject returned False")
    except Exception as e:
        raise HTTPException(500, detail=f"B-roll injection failed: {e}")


@router.post("/api/music/mix")
def music_mix(req: MusicMixRequest):
    if not os.path.exists(req.video_path):
        raise HTTPException(400, detail=f"Video not found: {req.video_path}")
    if req.music_path and not os.path.exists(req.music_path):
        raise HTTPException(400, detail=f"Music file not found: {req.music_path}")
    ffmpeg = get_ffmpeg_path()
    from bg_music import BgMusicMixer
    mixer = BgMusicMixer(ffmpeg_path=ffmpeg)
    out = Path(req.video_path).parent / f"{Path(req.video_path).stem}_withmusic{Path(req.video_path).suffix}"
    try:
        ok = mixer.mix(video_path=req.video_path, output_path=str(out),
                       music_path=req.music_path or "", volume=req.bg_volume, ducking=req.ducking)
        if ok:
            return {"status": "success", "new_video_path": str(out)}
        raise Exception("Music mix returned False")
    except Exception as e:
        raise HTTPException(500, detail=f"Music mix failed: {e}")


@router.post("/api/compose")
def compose_clips(req: ComposeRequest):
    for p in req.video_paths:
        if not os.path.exists(p):
            raise HTTPException(400, detail=f"Video not found: {p}")
    if len(req.video_paths) < 2:
        raise HTTPException(400, detail="Need at least 2 videos to compose")
    ffmpeg = get_ffmpeg_path()
    from clip_composer import ClipComposer
    composer = ClipComposer(ffmpeg_path=ffmpeg)
    parent = Path(req.video_paths[0]).parent
    out = str(parent / f"composed_{uuid.uuid4().hex[:8]}.mp4")
    try:
        result = composer.compose(
            clip_paths=req.video_paths, output_path=out,
            transition=req.transition, transition_duration=req.transition_duration,
            include_title_card=bool(req.title_text), title_text=req.title_text,
        )
        return {"status": "success", "new_video_path": result}
    except Exception as e:
        raise HTTPException(500, detail=f"Composition failed: {e}")


@router.post("/api/hashtag/research")
def hashtag_research(req: HashtagResearchRequest):
    cfg = read_config()
    ap = cfg.get("ai_providers", {})
    hp = ap.get("highlight_finder", {})
    from openai import OpenAI
    client = OpenAI(api_key=hp.get("api_key", "") or "dummy",
                    base_url=hp.get("base_url", "https://api.openai.com/v1"))
    from hashtag_researcher import HashtagResearcher
    researcher = HashtagResearcher(client=client, model=hp.get("model", "gpt-4.1"))
    tags = researcher.research(
        clip_title=req.clip_title, hook_text=req.hook_text,
        transcript_text=req.transcript_text, platform=req.platform,
        max_tags=req.max_tags, use_ai=True,
    )
    return {"hashtags": tags, "total": len(tags), "platform": req.platform}


# ── Internal helpers ──

def _extract_video_id(url: str) -> str | None:
    m = re.search(r'(?:v=|youtu\.be/|/shorts/)([a-zA-Z0-9_-]{11})', url)
    return m.group(1) if m else None


def _download_video_full(url: str, cookies_path: str | None = None) -> str:
    import tempfile
    out = tempfile.NamedTemporaryFile(suffix='.mp4', delete=False).name
    fmt = "bestvideo[height>=720][height<=2160]+bestaudio/best[height>=720][height<=2160]/bestvideo+bestaudio/best"
    try:
        import yt_dlp
        ydl_opts = {
            'outtmpl': out.replace('.mp4', '.%(ext)s'),
            'format': fmt, 'merge_output_format': 'mp4', 'quiet': True,
        }
        if cookies_path:
            ydl_opts['cookiefile'] = cookies_path
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
    except ImportError:
        subprocess.run([os.getenv("YTDLP_PATH", "yt-dlp"), "-f", fmt, "--merge-output-format", "mp4",
                        "-o", out.replace('.mp4', '.%(ext)s'), url], capture_output=True, text=True)
    dir_name = Path(out).parent
    stem = Path(out).stem
    found = list(dir_name.glob(f"{stem}.*"))
    if found:
        return str(found[0])
    mp4s = list(dir_name.glob("*.mp4"))
    if mp4s:
        return str(mp4s[0])
    return out


# ── Token usage ──

@router.get("/api/token-usage/{task_id}")
def get_token_usage(task_id: str):
    task = get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"task_id": task_id, "status": task.get("status"),
            "token_usage": task.get("token_usage", {})}
