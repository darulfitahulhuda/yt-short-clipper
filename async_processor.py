"""
Async clip processor — runs each clip in its own thread and signals
completion via a thread-safe queue so the UI can react as each clip finishes.
"""

import os
import json
import queue
import threading
import copy
from pathlib import Path
from datetime import datetime
from typing import Callable, Optional

from models.video_task import VideoTask, TaskStatus


def _build_core_config(app):
    """Extract all AutoClipperCore constructor args from the app's config dict.

    Returns a flat dict suitable for ``AutoClipperCore(**config)``.
    """
    from utils.helpers import get_ffmpeg_path, get_ytdlp_path

    ai_providers = app.config.get("ai_providers", {})
    highlight_finder = ai_providers.get("highlight_finder", {})
    system_prompt = (
        highlight_finder.get("system_message")
        or app.config.get("system_prompt", None)
    )

    def progress_cb(status, progress):
        self = app
        self.after(0, lambda s=status, p=progress: self.update_clipping_progress(s, p))

    def token_cb(a, b, c, d):
        pass

    def cancel_check():
        return getattr(app, "cancelled", False)

    return {
        "client": app.client,
        "ffmpeg_path": get_ffmpeg_path(),
        "ytdlp_path": get_ytdlp_path(),
        "output_dir": app.config.get("output_dir", "output"),
        "model": app.config.get("model", "gpt-4.1"),
        "tts_model": app.config.get("tts_model", "tts-1"),
        "temperature": app.config.get("temperature", 1.0),
        "system_prompt": system_prompt,
        "watermark_settings": app.config.get("watermark", {"enabled": False}),
        "credit_watermark_settings": app.config.get("credit_watermark", {"enabled": False}),
        "hook_style_settings": app.config.get("hook_style", {}),
        "export_both_versions": app.config.get("export_both_versions", False),
        "face_tracking_mode": app.config.get("face_tracking_mode", "opencv"),
        "mediapipe_settings": app.config.get("mediapipe_settings", {
            "lip_activity_threshold": 0.15,
            "switch_threshold": 0.3,
            "min_shot_duration": 90,
            "center_weight": 0.3,
        }),
        "ai_providers": copy.deepcopy(ai_providers),
        "subtitle_language": "id",
        "keyword_zoom_settings": app.config.get("keyword_zoom", {}),
        "keyword_highlight_settings": app.config.get("keyword_highlight", {}),
        "progress_callback": progress_cb,
        "token_callback": token_cb,
        "cancel_check": cancel_check,
    }


def _apply_advanced_tools(core, app):
    """Apply advanced-tools config onto a core instance (mirrors app.py)."""
    tools = app.config.get("advanced_tools", {})
    viral = tools.get("viral_ranking", {})
    clip_dur = app.config.get("clip_duration", {})
    try:
        core._viral_prefer_high = bool(viral.get("prefer_high_score", True))
        core._viral_ideal_duration = float(
            clip_dur.get("ideal", viral.get("ideal_duration", 45.0))
        )
        core._min_clip_duration = float(clip_dur.get("min", 30.0))
        core._max_clip_duration = float(clip_dur.get("max", 100.0))
    except Exception:
        pass
    ct = tools.get("caption_template", {})
    try:
        core.caption_template_name = ct.get("name", "capcut")
        cs = ct.get("chunk_size")
        core.caption_chunk_size = int(cs) if cs else None
        core.caption_font_override = ct.get("font_override", "auto")
    except Exception:
        pass
    return core


def _enable_gpu(core, app):
    """Enable GPU acceleration if configured."""
    gpu = app.config.get("gpu_acceleration", {})
    if gpu.get("enabled", False):
        core.enable_gpu_acceleration(True)


def _find_clip_output(clip_folder: Path) -> tuple:
    """Scan clip_folder for timestamped subdir containing master.mp4.

    ``process_clip()`` always writes into ``output_dir / {timestamp}-{index}``,
    so the actual output lives one level deeper than ``clip_folder``.

    Returns (master_mp4_path, actual_folder) or (None, None).
    """
    for d in sorted(clip_folder.iterdir(), reverse=True):
        if d.is_dir():
            mp4 = d / "master.mp4"
            if mp4.exists():
                return mp4, d
    return None, None


def _worker(
    index: int,
    total: int,
    highlight: dict,
    clips_dir: Path,
    section_path: str,
    clip_folder: Path,
    core_config: dict,
    log_callback: Callable[[str], None],
    task_queue: queue.Queue,
    app_ref,
    add_captions: bool,
    add_hook: bool,
):
    """Process a single clip in a background thread and push a VideoTask to the queue."""
    from clipper_core import AutoClipperCore

    task = VideoTask(
        index=index,
        title=highlight.get("title", f"Clip {index}"),
        hook_text=highlight.get("hook_text", ""),
        highlight=highlight,
        status=TaskStatus.PROCESSING,
    )

    # process_clip creates output_dir/{timestamp}-{index}/master.mp4,
    # so point output_dir to a per-clip folder we can scan afterwards.
    clip_folder.mkdir(parents=True, exist_ok=True)

    cfg = dict(core_config)
    cfg["output_dir"] = str(clip_folder)
    core = AutoClipperCore(**cfg)
    core.temp_dir = clips_dir.parent / "_temp"
    core.channel_name = app_ref and app_ref.session_data.get("video_info", {}).get("channel", "")
    core.srt_path = None

    session_data_file = clips_dir.parent / "session_data.json"
    if session_data_file.exists():
        try:
            with open(session_data_file, "r", encoding="utf-8") as f:
                saved = json.load(f)
            saved_srt = saved.get("srt_path")
            if saved_srt:
                core.srt_path = saved_srt
        except Exception:
            pass

    _apply_advanced_tools(core, app_ref)
    _enable_gpu(core, app_ref)

    try:
        log_callback(f"Clip {index}/{total}: Downloading section...")

        base_progress = (index - 1) / total
        clip_range = 1.0 / total
        video_path = core.download_video_section(
            app_ref.session_data["url"],
            highlight["start_time"],
            highlight["end_time"],
            section_path,
            base_progress=base_progress,
            progress_range=clip_range,
        )

        custom_audio = highlight.get("custom_audio_path") if add_hook else None
        if custom_audio and Path(custom_audio).exists():
            log_callback(f"Clip {index}/{total}: Using custom audio: {Path(custom_audio).name}")
            core.process_clip(video_path, highlight, index, total,
                             add_captions=add_captions, add_hook=add_hook, pre_cut=True,
                             custom_audio_path=str(custom_audio))
        else:
            if custom_audio and not Path(custom_audio).exists():
                log_callback(f"Clip {index}/{total}: Custom audio file not found: {custom_audio}")
            elif add_hook and not custom_audio:
                log_callback(f"Clip {index}/{total}: No custom audio, using TTS")
            core.process_clip(video_path, highlight, index, total,
                             add_captions=add_captions, add_hook=add_hook, pre_cut=True)

        # Note: section file preserved on disk (user wants original video kept)

        master, actual_folder = _find_clip_output(clip_folder)
        duration = highlight.get("duration_seconds", 0)

        if master and master.exists():
            task.status = TaskStatus.COMPLETED
            task.video_path = master
            task.folder = actual_folder
            task.duration = duration
        else:
            task.status = TaskStatus.FAILED
            task.error = "master.mp4 not found after processing"

    except Exception as e:
        task.status = TaskStatus.FAILED
        task.error = str(e)[:200]

    task_queue.put(task)


def launch_async_clips(
    app_ref,
    highlights: list,
    task_queue: queue.Queue,
    log_callback: Callable[[str], None],
    add_captions: bool = False,
    add_hook: bool = False,
):
    """Launch one thread per clip. Each clip processes independently.

    Args:
        app_ref:       The main YTShortClipperApp instance
        highlights:    List of highlight dicts
        task_queue:    queue.Queue — each clip pushes a VideoTask when done
        log_callback:  fn(msg) called from background threads
        add_captions:  Passed to process_clip
        add_hook:      Passed to process_clip
    """
    session_dir = Path(app_ref.session_data["session_dir"])
    clips_dir = session_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    temp_dir = session_dir / "_temp"
    temp_dir.mkdir(parents=True, exist_ok=True)

    core_config = _build_core_config(app_ref)
    total = len(highlights)

    for i, highlight in enumerate(highlights, 1):
        log_callback(f"Queuing clip {i}/{total}: {highlight.get('title', 'Untitled')}")

        clip_folder = clips_dir / f"clip_{i:03d}"
        clip_folder.mkdir(parents=True, exist_ok=True)
        section_path = str(temp_dir / f"section_{i:03d}.mp4")

        t = threading.Thread(
            target=_worker,
            args=(
                i,
                total,
                highlight,
                clips_dir,
                section_path,
                clip_folder,
                core_config,
                log_callback,
                task_queue,
                app_ref,
                add_captions,
                add_hook,
            ),
            daemon=True,
        )
        t.start()
