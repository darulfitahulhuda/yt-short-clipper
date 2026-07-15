"""
Pure FFmpeg processing logic for the render pipeline.
Includes trim → crop → hook overlay → caption ASS burn → concat,
progress tracking, and anti-shadowban fingerprint scrambling.
"""
from __future__ import annotations

import json
import math
import logging
import re
import shutil
import subprocess as sp
from pathlib import Path
from subprocess import CalledProcessError as _SubError
from typing import Optional

from schemas.requests import RenderClipRequest
from core.state import (
    PROJECT_ROOT,
    OUTPUT_DIR_SETTING,
    read_config,
    update_task,
    get_output_dir,
)

logger = logging.getLogger("ytclip")


def get_ffmpeg_path() -> str:
    from utils.helpers import get_ffmpeg_path as _get
    return _get() or "ffmpeg"


# ── Helpers ──

def _parse_srt_blocks(srt_text: str) -> list[dict]:
    if not srt_text or not srt_text.strip():
        return []
    srt_text = srt_text.replace("\r\n", "\n")
    blocks = []
    for entry in re.split(r"\n\s*\n", srt_text.strip()):
        lines = entry.strip().split("\n")
        if len(lines) < 3:
            continue
        timecode = lines[1] if len(lines) > 1 else ""
        m = re.match(
            r"(\d{2}:\d{2}:\d{2}[.,]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[.,]\d{3})",
            timecode,
        )
        if not m:
            continue
        start = _ts_to_sec(m.group(1))
        end = _ts_to_sec(m.group(2))
        text = "\n".join(lines[2:]).strip()
        blocks.append({"start": start, "end": end, "text": text})
    return blocks


def _ts_to_sec(ts: str) -> float:
    ts = ts.replace(",", ".")
    parts = ts.split(":")
    if len(parts) == 3:
        return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
    if len(parts) == 2:
        return float(parts[0]) * 60 + float(parts[1])
    return float(parts[0])


def _fmt_srt(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")


def _ass_ts(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:06.3f}"


def _css_to_ass(hex_str: str, alpha: str = "00") -> str:
    h = hex_str.lstrip("#")
    if len(h) == 6:
        r, g, b = h[0:2], h[2:4], h[4:6]
    else:
        r, g, b = "FF", "FF", "FF"
    return f"&H{alpha}{b}{g}{r}"


# ── Source discovery ──

def find_session_source(session_dir: Path, clip_id: str) -> Path | None:
    """Strict priority source discovery to avoid baked-sub ghost subtitles.

    Priority:
      1. download/{clip_id}.mp4
      2. clips/{clip_id}/video_cut.mp4
      3. clips/clip_{clip_id}/video_cut.mp4
      4. clips/{clip_id}/master.mp4 (fallback)
    """
    candidates = [
        session_dir / "download" / f"{clip_id}.mp4",
        session_dir / "clips" / f"{clip_id}" / "video_cut.mp4",
        session_dir / "clips" / f"clip_{clip_id}" / "video_cut.mp4",
        session_dir / "clips" / f"{clip_id}" / "master.mp4",
    ]
    for c in candidates:
        if c.exists():
            logger.info("Source selected: %s", c)
            return c
    logger.warning("No source found for clip %s in %s", clip_id, session_dir)
    return None


# ── Crop x filter ──

def build_crop_x_filter(
    pan_segments: list[dict],
    input_width: int,
    output_width: int,
    trim_start: float = 0.0,
) -> str:
    """Build FFmpeg ``crop`` x-coordinate expression from pan_segments.

    Segment start/end times are shifted by ``-trim_start`` so they align
    with ``t=0`` after FFmpeg's fast seek.
    """
    iw = input_width
    ow = output_width
    center_px = int((iw - ow) * 0.5)

    if iw <= ow:
        return f"crop={ow}:ih:0:0"
    if not pan_segments:
        return f"crop={ow}:ih:{center_px}:0"

    _SENTINEL_END = 999999

    def _shift(val: float) -> str:
        s = max(0.0, val - trim_start)
        if s == int(s):
            return str(int(s))
        return f"{s:.3f}".rstrip("0").rstrip(".")

    expr = str(center_px)
    for seg in reversed(pan_segments):
        pos_x = seg.get("posX", 50)
        if not isinstance(pos_x, (int, float)):
            pos_x = 50
        offset = int(max(0, min(pos_x / 100.0 * (iw - ow), iw - ow)))

        raw_start = seg.get("start", 0)
        if not isinstance(raw_start, (int, float)):
            raw_start = 0

        raw_end = seg.get("end", float("inf"))
        if not isinstance(raw_end, (int, float)) or raw_end != raw_end:
            raw_end = float("inf")
        effective_end = raw_end if raw_end != float("inf") else float(_SENTINEL_END)

        expr = f"if(between(t\\,{_shift(raw_start)}\\,{_shift(effective_end)})\\,{offset}\\,{expr})"

    result = f"crop={ow}:ih:{expr}:0"
    logger.info("CROP EXPR: %s", result)
    return result


# ── FFmpeg runner with progress ──

def run_ffmpeg(cmd: list[str], task_id: str, total_dur: float,
               prog_start: float = 0.0, prog_range: float = 1.0) -> None:
    proc = sp.Popen(cmd, stdout=sp.PIPE, stderr=sp.PIPE, text=True)
    for line in proc.stdout or []:
        if line.startswith("out_time_us="):
            raw = line.strip().split("=")[1]
            if raw.strip() in ("N/A", "", "nan", "inf"):
                continue
            try:
                us = int(raw)
            except (ValueError, TypeError):
                continue
            sec = us / 1_000_000
            pct_raw = sec / total_dur if total_dur > 0 else 0.0
            pct = prog_start + min(pct_raw, 1.0) * prog_range
            update_task(task_id, progress=min(pct, 0.99),
                        message=f"Encoding… {sec:.1f}s / {total_dur:.1f}s")
    stderr = proc.stderr.read() if proc.stderr else ""
    rc = proc.wait()
    if rc != 0:
        snippet = stderr[-500:] if stderr else "(no stderr)"
        raise _SubError(rc, cmd, stderr=snippet)


# ── SRT shifting ──

def shift_srt(src: Path, dst: Path, offset_sec: float):
    def _shift_line(m):
        def _ts_to_ms(ts: str) -> int:
            ts = ts.replace(",", ".")
            parts = ts.split(":")
            h, m, s = float(parts[0]), float(parts[1]), float(parts[2])
            return int((h * 3600 + m * 60 + s) * 1000)

        def _ms_to_ts(ms: int) -> str:
            total = ms / 1000.0
            h = int(total // 3600)
            m = int((total % 3600) // 60)
            s = total % 60
            return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")

        raw = m.group(0)
        parts = raw.split(" --> ")
        if len(parts) != 2:
            return raw
        start_ms = _ts_to_ms(parts[0]) + int(offset_sec * 1000)
        end_ms = _ts_to_ms(parts[1]) + int(offset_sec * 1000)
        return f"{_ms_to_ts(max(0, start_ms))} --> {_ms_to_ts(max(0, end_ms))}"

    pat = re.compile(r"\d{2}:\d{2}:\d{2}[.,]\d{3} --> \d{2}:\d{2}:\d{2}[.,]\d{3}")
    shifted = pat.sub(_shift_line, src.read_text(encoding="utf-8"))
    dst.write_text(shifted, encoding="utf-8")


# ── Build ASS subtitles from word-level transcript ──

def _build_ass_events(blocks: list[dict], trim_start: float, caption_font: str,
                      caption_settings) -> tuple[str, list[str]]:
    """Generate ASS header + event lines from word-level transcript blocks.

    Fully dynamic — trusts caption_settings from the render payload.
    No hardcoded presets. Uses BorderStyle=3 (opaque box) when bg_opacity > 0,
    BorderStyle=1 (outline) otherwise.
    """
    cs = caption_settings

    # ── Font name: override > font setting > fallback ──
    fn = cs.override.strip() if cs.override and cs.override.strip() else (cs.font or "Impact")

    # ── Font size: 1:1 with frontend (frontend sends px-on-1080-canvas; ASS
    #    Fontsize renders at F * (video_h / PlayResY) = F px since PlayResY=1920
    #    matches a 1920-tall output, giving parity with the CSS preview). ──
    fs_raw = cs.font_size or 65
    fs = max(20, min(260, int(fs_raw)))

    # ── Text color → ASS PrimaryColour ──
    text_col = cs.text_color if cs.text_color else "#ffffff"
    primary_col = _css_to_ass(text_col, "00")

    # ── Background / box logic ──
    bg_opacity = max(0.0, min(1.0, cs.bg_opacity or 0.0))
    bg_hex = cs.bg_color if cs.bg_color else "#000000"
    stroke_hex = cs.stroke_color if isinstance(cs, object) and hasattr(cs, "stroke_color") and cs.stroke_color else "#000000"

    if bg_opacity > 0.01:
        # Opaque box mode — ASS BorderStyle=3
        border_style = 3
        bg_alpha = f"{int(bg_opacity * 255):02X}"
        back_col = _css_to_ass(bg_hex, bg_alpha)
        outline_col = back_col
        outline_w = 2
        shadow_w = 4
    else:
        # Outline-only mode — ASS BorderStyle=1
        border_style = 1
        back_col = "&H00000000"
        outline_col = _css_to_ass(stroke_hex, "00")
        outline_w = 2
        shadow_w = 8

    # ── Bold / spacing: caption-like defaults ──
    bold = -1  # yes
    spacing = 5

    # ── Position from caption_settings ──
    pos_x_pct = max(0.0, min(1.0, cs.position_x or 0.5))
    pos_y_pct = max(0.0, min(1.0, cs.position_y or 0.85))
    ass_x = int(pos_x_pct * 1080)
    ass_y = int(pos_y_pct * 1920)
    pos_tag = f"{{\\an2\\pos({ass_x},{ass_y})}}"

    ass_header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n"
        "WrapStyle: 2\nCollisions: Normal\n\n"
        "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, "
        "Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, "
        "MarginV, Encoding\n"
        f"Style: Default,{fn},{fs},{primary_col},&H000000FF,{outline_col},{back_col},"
        f"{bold},0,0,0,100,100,{spacing},0,{border_style},{outline_w},{shadow_w},2,60,60,50,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )

    events: list[str] = []

    # Sort by start time to fix Whisper hallucinations (out-of-order timestamps)
    blocks = sorted(blocks, key=lambda x: x.get("start", 0))

    n = len(blocks)
    for i in range(n):
        b = blocks[i]
        text = b.get("text", "").strip().replace("\n", " ").replace("\\N", " ")
        if not text:
            continue

        raw_start = b.get("start", 0) - trim_start
        raw_end = b.get("end", 0) - trim_start

        if raw_end <= 0:
            continue

        # 1. Gunakan waktu start dan end murni dari data JSON
        adj_start = max(0.0, raw_start)
        adj_end = raw_end

        # 2. Rem Darurat: Hanya potong waktu 'end' JIKA menabrak kata berikutnya (mencegah teks menumpuk/stacking)
        if i + 1 < n:
            next_start = blocks[i + 1].get("start", 0) - trim_start
            next_start = max(0.0, next_start)

            if adj_end >= next_start:
                # Potong tepat sebelum kata berikutnya muncul
                adj_end = next_start - 0.01

        # 3. Pastikan tidak ada durasi negatif atau 0 detik akibat error AI (minimal 0.05 detik agar FFmpeg tidak crash)
        adj_end = max(adj_end, adj_start + 0.05)

        safe = text.replace("{", "\\{").replace("}", "\\}")

        events.append(
            f"Dialogue: 0,{_ass_ts(adj_start)},{_ass_ts(adj_end)},Default,,0,0,0,,{pos_tag}{safe}\n"
        )

    if not events:
        events.append(
            f"Dialogue: 0,0:00:00.00,0:00:01.00,Default,,0,0,0,,{pos_tag}(no captions)\n"
        )

    return ass_header, events



# ── Hook PNG renderer (PIL — pixel-accurate, matches CSS preview) ──

# Bundled bold fonts used as fallback when config font_path is stale/missing.
_BUNDLED_FONT_DIRS = [
    PROJECT_ROOT / "backend" / "_fonts",
    PROJECT_ROOT / "assets" / "fonts",
]


def _resolve_font_file(font_name: str, font_path: str) -> Path | None:
    """Resolve a usable TTF/OTF path.

    Priority:
      1. Explicit font_path if it exists on disk.
      2. Bundled font matching the requested family name.
      3. Any bundled font as last resort.
    """
    if font_path and Path(font_path).exists():
        return Path(font_path)

    fn = (font_name or "").lower().replace(" ", "")
    for d in _BUNDLED_FONT_DIRS:
        if not d.exists():
            continue
        for f in d.iterdir():
            base = f.stem.lower().replace(" ", "")
            # Match by family token (e.g. "montserratblack" in "montserrat-black")
            if fn and fn in base:
                return f
            # Loose match: requested name contains the file base
            if base and base in fn:
                return f
    # Last resort: first bundled ttf
    for d in _BUNDLED_FONT_DIRS:
        if d.exists():
            for f in d.iterdir():
                if f.suffix.lower() in (".ttf", ".otf"):
                    return f
    return None


def _hex_rgb(h: str) -> tuple[int, int, int]:
    h = (h or "#ffffff").lstrip("#")
    if len(h) == 6:
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    return (255, 255, 255)


def render_hook_overlay_png(
    hook_text: str,
    hs_raw: dict,
    out_path: Path,
) -> tuple[Path, int, int] | None:
    """Render hook text to a transparent PNG using PIL.

    Returns (path, width, height) or None if rendering fails (caller falls
    back to drawtext).

    Why PIL instead of drawtext:
      - drawtext cannot measure rendered glyph width, so char-count wrapping
        drifts and overflows the 1080px frame on bold fonts (Montserrat Black
        averages 0.69× font-size per glyph, not the 0.55× heuristic).
      - PIL measures exact pixel width via font.getlength(), wraps to 90% of
        1080px (parity with the CSS preview's maxWidth: 90%), and draws one
        unified background box around the whole block — matching the preview.
    """
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception as e:
        logger.warning("PIL unavailable, hook falls back to drawtext: %s", e)
        return None

    text = (hook_text or "").strip()
    if not text:
        return None

    font_name = hs_raw.get("font", "") or hs_raw.get("font_name", "")
    font_path_cfg = hs_raw.get("font_path", "")
    font_file = _resolve_font_file(font_name, font_path_cfg)
    if not font_file:
        logger.warning("No font file resolved for hook (font=%r), fallback to drawtext", font_name)
        return None

    # Fontsize 1:1 with frontend (px on 1080-canvas).
    fontsize = max(14, min(200, int(hs_raw.get("font_size", 90))))
    try:
        font = ImageFont.truetype(str(font_file), fontsize)
    except Exception as e:
        logger.warning("Font load failed (%s): %s", font_file, e)
        return None

    # ── Pixel-accurate wrapping to 90% of 1080px ──
    max_width_px = 1080 * 0.6
    line_height = int(fontsize * 1.4)

    wrapped: list[str] = []
    for raw_line in text.split("\n"):
        words = raw_line.split(" ")
        cur = ""
        for w in words:
            trial = w if not cur else f"{cur} {w}"
            if font.getlength(trial) <= max_width_px or not cur:
                cur = trial
            else:
                wrapped.append(cur)
                cur = w
        wrapped.append(cur)
    # Hard-break any single word still exceeding max width
    final_lines: list[str] = []
    for ln in wrapped:
        if font.getlength(ln) <= max_width_px:
            final_lines.append(ln)
        else:
            # Greedy char split
            buf = ""
            for ch in ln:
                if font.getlength(buf + ch) <= max_width_px:
                    buf += ch
                else:
                    if buf:
                        final_lines.append(buf)
                    buf = ch
            if buf:
                final_lines.append(buf)

    if not final_lines:
        return None

    # ── Measure block ──
    line_widths = [font.getlength(ln) for ln in final_lines]
    text_block_w = int(math.ceil(max(line_widths)))
    text_block_h = line_height * len(final_lines)

    # ── Box geometry (mirrors frontend: padding + one unified box) ──
    bg_enabled = hs_raw.get("bg_enabled", True)
    pad_x = int(fontsize * 0.35)
    pad_y = int(fontsize * 0.22)
    box_w = text_block_w + pad_x * 2
    box_h = text_block_h + pad_y * 2

    img = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    if bg_enabled:
        bg_rgb = _hex_rgb(hs_raw.get("bg_color", "#000000"))
        bg_alpha = int(max(0.0, min(1.0, float(hs_raw.get("bg_opacity", 0.6)))) * 255)
        draw.rectangle([0, 0, box_w - 1, box_h - 1], fill=bg_rgb + (bg_alpha,))

    # ── Stroke (outline) — drawn per-glyph via stroke_width ──
    text_rgb = _hex_rgb(hs_raw.get("font_color", "#ffffff"))
    stroke_enabled = hs_raw.get("stroke_enabled", False)
    stroke_w = max(1, int(fontsize * 0.06)) if stroke_enabled else 0
    stroke_rgb = _hex_rgb(hs_raw.get("stroke_color", "#000000")) if stroke_enabled else (0, 0, 0)

    for i, ln in enumerate(final_lines):
        lw = font.getlength(ln)
        x = (box_w - lw) / 2  # centered
        y = pad_y + i * line_height - int(fontsize * 0.12)  # baseline-ish nudge
        draw.text((x, y), ln, font=font, fill=text_rgb + (255,),
                  stroke_width=stroke_w, stroke_fill=stroke_rgb + (255,))

    img.save(str(out_path), "PNG")
    logger.info("Hook PNG rendered: %dx%d, %d lines, font=%s size=%d",
                box_w, box_h, len(final_lines), font_file.name, fontsize)
    return out_path, box_w, box_h


# ── Main render pipeline ──

def build_trim_render_pipeline(
    task_id: str,
    session_id: str,
    clip_id: str,
    req: RenderClipRequest,
):
    """Multi-step FFmpeg pipeline:

    A) Thumbnail extraction
    B) Hook intro (thumbnail + TTS voice)
    C) Main video (trim + pan/crop + hook drawtext + ASS captions)
    D) Concatenate intro + main → final output
    """
    _update_task = update_task
    _update_task(task_id, status="running", progress=0.0, message="Starting render pipeline...")

    output_dir = get_output_dir()
    sessions_dir = output_dir / "sessions"
    session_dir = sessions_dir / session_id
    render_dir = session_dir / "_render"
    render_dir.mkdir(parents=True, exist_ok=True)

    ffmpeg = get_ffmpeg_path()
    temp_files: list[Path] = []

    # ── Read clip metadata ──
    session_file = session_dir / "session_data.json"
    clip_meta = {}
    sdata = {}
    if session_file.exists():
        try:
            sdata = json.loads(session_file.read_text(encoding="utf-8"))
            for h in sdata.get("highlights", []):
                if h.get("id") == clip_id:
                    clip_meta = h
                    break
        except (json.JSONDecodeError, OSError):
            pass

    voice_hook_path_str = clip_meta.get("voice_hook_path", "")
    voice_hook_path = Path(voice_hook_path_str) if voice_hook_path_str else None
    thumbnail_time = clip_meta.get("thumbnail_time", None)
    pan_segments: list[dict] = clip_meta.get("pan_segments", [])
    # Fallback to speaker_segments (MediaPipe active-speaker detection result)
    # when no pan_segments exist (e.g. from autoframe face tracker).
    if not pan_segments:
        speaker_segments = clip_meta.get("speaker_segments", [])
        if speaker_segments:
            pan_segments = speaker_segments
            logger.info("Using speaker_segments as fallback (%d segments)", len(speaker_segments))
    has_intro = voice_hook_path and voice_hook_path.exists()

    # ── Source discovery ──
    source = find_session_source(session_dir, clip_id)
    if not source:
        _update_task(task_id, status="error", error=f"Source clip not found for {clip_id}")
        return

    output = render_dir / f"{clip_id}_final.mp4"
    temp_main = render_dir / f"{clip_id}_temp_main.mp4"
    temp_intro = render_dir / f"{clip_id}_temp_intro.mp4"
    temp_thumb = render_dir / f"{clip_id}_temp_thumb.jpg"

    # ── Probe source dimensions ──
    input_width, input_height = 1920, 1080
    try:
        probe = sp.run([ffmpeg, "-i", str(source), "-f", "null", "-"],
                       capture_output=True, text=True, timeout=15)
        m = re.search(r"Stream.*Video.* (\d+)x(\d+)", probe.stderr)
        if m:
            input_width, input_height = int(m.group(1)), int(m.group(2))
    except Exception:
        pass

    crop_width = min(input_width, int(input_height * 9 / 16)) if req.aspect_ratio == "9:16" else input_width
    total_main_dur = req.trim_end - req.trim_start

    try:
        # ════════════════════════════════════════════════════════════════
        #  STEP A  —  Thumbnail extraction
        # ════════════════════════════════════════════════════════════════
        _update_task(task_id, message="Extracting thumbnail...", progress=0.02)
        if thumbnail_time is not None and float(thumbnail_time) > 0:
            if req.aspect_ratio == "9:16":
                vf = (
                    f"crop={crop_width}:ih:(iw-{crop_width})/2:0,"
                    "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
                )
            else:
                vf = "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080"
            sp.run([
                ffmpeg, "-y", "-ss", str(thumbnail_time),
                "-i", str(source), "-vframes", "1",
                "-vf", vf, str(temp_thumb),
            ], capture_output=True, text=True, check=True, timeout=30)
            temp_files.append(temp_thumb)
            _update_task(task_id, progress=0.05)

        # ════════════════════════════════════════════════════════════════
        #  STEP B  —  Hook intro (thumbnail + voice audio)
        # ════════════════════════════════════════════════════════════════
        has_thumb = temp_thumb.exists()
        audio_dur = 3.0
        if has_intro and has_thumb and voice_hook_path:
            _update_task(task_id, message="Creating hook intro...", progress=0.07)
            try:
                probe_a = sp.run([ffmpeg, "-i", str(voice_hook_path)],
                                 capture_output=True, text=True, timeout=10)
                dur_match = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", probe_a.stderr)
                if dur_match:
                    h, m, s = float(dur_match.group(1)), float(dur_match.group(2)), float(dur_match.group(3))
                    audio_dur = h * 3600 + m * 60 + s
            except Exception:
                pass

            sp.run([
                ffmpeg, "-y",
                "-loop", "1", "-i", str(temp_thumb),
                "-i", str(voice_hook_path),
                "-c:v", "libx264", "-t", str(audio_dur),
                "-pix_fmt", "yuv420p",
                "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2",
                "-c:a", "aac", "-b:a", "128k", "-shortest",
                "-progress", "pipe:1", str(temp_intro),
            ], capture_output=True, text=True, check=True, timeout=120)
            temp_files.append(temp_intro)
            _update_task(task_id, progress=0.10)

        # ════════════════════════════════════════════════════════════════
        #  STEP C  —  Main video (trim + pan/crop + hook + captions)
        # ════════════════════════════════════════════════════════════════
        _update_task(task_id, message="Building filter graph...", progress=0.12)
        filters: list[str] = []

        # ── Pan crop ──
        if req.aspect_ratio == "9:16" and crop_width < input_width and pan_segments:
            filters.append(build_crop_x_filter(pan_segments, input_width, crop_width, req.trim_start))
        elif req.aspect_ratio == "9:16":
            filters.append(f"crop={crop_width}:ih:(iw-crop_width)/2:0")

        # ── Hook text overlay (PNG via PIL — pixel-accurate, matches preview) ──
        hook_png_path: Path | None = None
        if req.hook_text.strip():
            hook_duration = max(5.0, total_main_dur)

            # Prefer payload hook_settings; fall back to config
            if req.hook_settings:
                hs_raw = req.hook_settings.model_dump() if hasattr(req.hook_settings, "model_dump") else req.hook_settings
            else:
                hs_raw = read_config().get("hook_style", {})

            # Studio editor overrides take priority; otherwise use style position
            if req.hook_position_x != 50.0 or req.hook_position_y != 15.0:
                pos_x_pct = req.hook_position_x
                pos_y_pct = req.hook_position_y
            else:
                pos_x_pct = float(hs_raw.get("position_x", 0.5)) * 100
                pos_y_pct = float(hs_raw.get("position_y", 0.15)) * 100

            # Try PIL PNG renderer first (pixel-accurate wrap + unified box).
            hook_png = render_dir / f"{clip_id}_hook.png"
            rendered = render_hook_overlay_png(req.hook_text, hs_raw, hook_png)
            if rendered is not None:
                hook_png_path, png_w, png_h = rendered
                temp_files.append(hook_png_path)
                # Register as 2nd input; overlay centered at (posX, posY).
                hook_input_idx = 1  # input 0 = source; hook is added before any trending audio
                # Compute top-left so the PNG center lands at (1080*posX, 1920*posY).
                ov_x = max(0, int(1080 * pos_x_pct / 100 - png_w / 2))
                ov_y = max(0, int(1920 * pos_y_pct / 100 - png_h / 2))
                # Clamp inside frame
                ov_x = min(ov_x, max(0, 1080 - png_w))
                ov_y = min(ov_y, max(0, 1920 - png_h))
                hook_overlay_spec = (
                    hook_input_idx,
                    f"overlay=x={ov_x}:y={ov_y}"
                    f":enable='between(t,0,{hook_duration:.1f})'",
                )
            else:
                # ── Fallback: drawtext path (only if PIL/font unavailable) ──
                import textwrap
                fontsize = max(14, min(200, int(hs_raw.get("font_size", 90))))
                font_size_safe = max(20, fontsize)
                max_width_px = 1080 * 0.85
                # Bumped 0.55 → 0.72 to better match bold/black font metrics
                # (Montserrat Black ≈ 0.69×). Still approximate; PIL path is preferred.
                avg_char_width = font_size_safe * 0.72
                max_chars = max(10, int(max_width_px / avg_char_width))

                wrapped_lines = []
                for line in req.hook_text.strip().split('\n'):
                    if len(line) > max_chars:
                        wrapped_lines.extend(textwrap.wrap(line, width=max_chars))
                    else:
                        wrapped_lines.append(line)

                fc = hs_raw.get("font_color", "#ffffff").lstrip("#")
                bg_enabled = hs_raw.get("bg_enabled", True)
                if bg_enabled:
                    bg_hex = hs_raw.get("bg_color", "#000000").lstrip("#")
                    bg_opacity = float(hs_raw.get("bg_opacity", 0.6))
                    box_str = f":box=1:boxcolor=#{bg_hex}@{bg_opacity:.2f}:boxborderw=12"
                else:
                    box_str = ":box=0"

                stroke_enabled = hs_raw.get("stroke_enabled", False)
                if stroke_enabled:
                    sc_hex = hs_raw.get("stroke_color", "#000000").lstrip("#")
                    stroke_str = f":borderw=6:bordercolor=#{sc_hex}"
                else:
                    stroke_str = ":borderw=0"

                fontfile_opt = f":fontfile={hs_raw.get('font_path', '')}" if hs_raw.get("font_path") else ""

                def _esc(t):
                    return t.replace(":", r"\:").replace("'", r"\'").replace(",", r"\,")

                line_height = int(fontsize * 1.4)
                total_lines = len(wrapped_lines)
                block_h = total_lines * line_height
                base_y = f"h*{pos_y_pct / 100:.3f}-{block_h // 2}"

                for idx, line_text in enumerate(wrapped_lines):
                    line_esc = _esc(line_text)
                    y_expr = base_y if idx == 0 else f"{base_y}+{idx * line_height}"
                    filters.append(
                        f"drawtext=text='{line_esc}'"
                        f":fontsize={fontsize}"
                        f":fontcolor=#{fc}"
                        f"{fontfile_opt}"
                        f"{box_str}"
                        f"{stroke_str}"
                        f":x=w*{pos_x_pct / 100:.3f}-text_w/2"
                        f":y={y_expr}"
                        f":enable='between(t,0,{hook_duration:.1f})'"
                    )
                hook_overlay_spec = None

        # ── Credit watermark ──
        credit_cfg = read_config().get("credit_watermark", {})
        if credit_cfg.get("enabled", False):
            auto_channel = sdata.get("video_info", {}).get("channel", "")
            credit_text = auto_channel or credit_cfg.get("text", "Thanks for watching!").strip()
            if credit_text:
                ce = credit_text.replace(":", r"\:").replace("'", r"\'").replace(",", r"\,")
                cr_size = max(14, min(80, credit_cfg.get("size", 24)))
                cr_opacity = credit_cfg.get("opacity", 0.8)
                cr_color = credit_cfg.get("color", "#ffffff").lstrip("#")
                cr_pos_x = credit_cfg.get("position_x", 0.5)
                cr_pos_y = credit_cfg.get("position_y", 0.95)
                cr_box = 1 if credit_cfg.get("box", True) else 0
                cr_dur = max(3.0, min(10.0, credit_cfg.get("duration", 5.0)))
                filters.append(
                    f"drawtext=text='{ce}'"
                    f":fontsize={cr_size}:fontcolor=#{cr_color}"
                    f":box={cr_box}:boxcolor=black@{cr_opacity:.2f}:boxborderw=8"
                    f":x=(w-text_w)*{cr_pos_x:.3f}"
                    f":y=h*{cr_pos_y:.3f}"
                    f":enable='gte(t,{max(0, total_main_dur - cr_dur):.1f})'"
                )

        # ── Anti-shadowban video fingerprint scrambler ──
        # Light eq shift scrambles pixel hashes without degrading quality
        filters.append("eq=brightness=0.01:contrast=1.02:saturation=1.02")

        # ── ASS subtitles ──
        if req.captions_enabled:
            sub_path: Path | None = None
            ai_blocks = clip_meta.get("transcript", None)
            if ai_blocks and isinstance(ai_blocks, list) and len(ai_blocks):
                ai_srt = render_dir / f"{clip_id}_ai.srt"
                lines = []
                chunk_size = 1  # group words like processing pipeline
                chunks = [ai_blocks[i:i + chunk_size] for i in range(0, len(ai_blocks), chunk_size)]
                for ci, chunk in enumerate(chunks):
                    start_s = chunk[0].get("start", 0)
                    end_s = chunk[-1].get("end", chunk[-1].get("start", start_s) + 1)
                    chunk_text = " ".join(b.get("text", "").strip() for b in chunk)
                    lines.append(str(ci + 1))
                    lines.append(f"{_fmt_srt(start_s)} --> {_fmt_srt(end_s)}")
                    lines.append(chunk_text)
                    lines.append("")
                ai_srt.write_text("\n".join(lines), encoding="utf-8")
                sub_path = ai_srt
                temp_files.append(ai_srt)

            if sub_path is None:
                spath_str = sdata.get("srt_path", "")
                if spath_str and Path(spath_str).exists():
                    sub_path = Path(spath_str)
            if sub_path is None:
                fallback = session_dir / "_temp" / "source.id.srt"
                if fallback.exists():
                    sub_path = fallback

            if sub_path and sub_path.exists():
                raw = sub_path.read_text(encoding="utf-8")
                blocks = _parse_srt_blocks(raw) if sub_path.suffix == ".srt" else []
                ass_path = render_dir / f"{clip_id}_subs.ass"
                ass_header, events = _build_ass_events(blocks, req.trim_start,
                                                       req.caption_font, req.caption_settings)
                ass_path.write_text(ass_header + "".join(events), encoding="utf-8")
                ass_escaped = str(ass_path).replace(":", r"\:").replace("'", r"\'").replace(",", r"\,")
                filters.append(f"ass='{ass_escaped}'")
                logger.info("ASS events: %d — first 10 lines:\n%s",
                            len(events),
                            "\n".join((ass_header + "".join(events)).splitlines()[:10]))

        _update_task(task_id, message="Trimming main video...", progress=0.20)

        # ── Resolve trending audio overlay (FYP lever) ──
        trending_path: Path | None = None
        if req.trending_audio_path:
            _tp = Path(req.trending_audio_path)
            if _tp.exists():
                trending_path = _tp
            else:
                logger.warning("Trending audio not found, skipping mix: %s", req.trending_audio_path)

        # ── Build main trim command ──
        cmd_main = [ffmpeg, "-y"]
        cmd_main += ["-ss", str(req.trim_start)]
        cmd_main += ["-to", str(req.trim_end)]
        cmd_main += ["-i", str(source)]

        vol = max(0.0, min(1.0, float(req.trending_audio_volume)))
        vfilters = ",".join(filters)

        # Hook PNG becomes input 1 when rendered; trending audio shifts to 2.
        has_hook_overlay = hook_png_path is not None and hook_overlay_spec is not None
        if has_hook_overlay:
            cmd_main += ["-i", str(hook_png_path)]
        trending_idx = 2 if has_hook_overlay else 1

        if trending_path is not None:
            # Trending track as last input, looped to match main duration.
            cmd_main += ["-stream_loop", "-1", "-i", str(trending_path)]

            # Build one filter_complex that runs the video filter chain AND
            # mixes the trending audio under speech. atempo lives here because
            # -af and -filter_complex can't coexist.
            if req.trending_audio_ducking and vol > 0.0:
                # sidechaincompress ducks [bg] whenever speech is present.
                aud_graph = (
                    f"[0:a]atempo=1.02[speech];"
                    f"[{trending_idx}:a]volume={vol:.3f}[bg];"
                    f"[bg][speech]sidechaincompress="
                    f"threshold=0.05:ratio=6:attack=20:release=300[bgduck];"
                    f"[speech][bgduck]amix=inputs=2:duration=first:"
                    f"dropout_transition=50:normalize=0[aout]"
                )
            else:
                aud_graph = (
                    f"[0:a]atempo=1.02[speech];"
                    f"[{trending_idx}:a]volume={vol:.3f}[bg];"
                    f"[speech][bg]amix=inputs=2:duration=first:"
                    f"dropout_transition=50:normalize=0[aout]"
                )

            # Video graph: main filters → (optional) hook overlay → [vout]
            v_parts = []
            if vfilters or has_hook_overlay:
                base = f"[0:v]{vfilters}" if vfilters else "[0:v]copy"
                if has_hook_overlay:
                    v_parts.append(f"{base}[vbase];[vbase][1:v]{hook_overlay_spec[1]}[vout]")
                else:
                    v_parts.append(f"{base}[vout]")
            vc = "".join(v_parts) + aud_graph
            cmd_main += ["-filter_complex", vc]
            cmd_main += ["-map", "[vout]" if (vfilters or has_hook_overlay) else "0:v"]
            cmd_main += ["-map", "[aout]"]
        elif has_hook_overlay:
            # Hook overlay but no trending audio — still need filter_complex
            # because overlay needs the PNG as a 2nd input stream.
            base = f"[0:v]{vfilters}" if vfilters else "[0:v]copy"
            vc = (
                f"{base}[vbase];"
                f"[vbase][1:v]{hook_overlay_spec[1]}[vout];"
                f"[0:a]atempo=1.02[aout]"
            )
            cmd_main += ["-filter_complex", vc]
            cmd_main += ["-map", "[vout]"]
            cmd_main += ["-map", "[aout]"]
        else:
            # No hook overlay, no trending audio — original simple path.
            if vfilters:
                cmd_main += ["-vf", vfilters]
            cmd_main += ["-af", "atempo=1.02"]

        cmd_main += ["-c:a", "aac", "-b:a", "128k"]
        cmd_main += ["-preset", "fast"]
        # ── Metadata annihilation ──
        cmd_main += ["-map_metadata", "-1"]
        cmd_main += ["-fflags", "+bitexact"]
        cmd_main += ["-metadata", "creation_time=now"]
        cmd_main += ["-progress", "pipe:1"]
        cmd_main += [str(temp_main)]

        logger.info("🔥 STEP C CMD: %s", " ".join(cmd_main))

        shifted_sub = render_dir / f"{clip_id}_shifted.srt"
        if shifted_sub.exists():
            temp_files.append(shifted_sub)
        run_ffmpeg(cmd_main, task_id, total_main_dur, prog_start=0.20, prog_range=0.65)
        temp_files.append(temp_main)

        # ════════════════════════════════════════════════════════════════
        #  STEP D  —  Concatenate & finalize
        # ════════════════════════════════════════════════════════════════
        _update_task(task_id, message="Finalizing output...", progress=0.88)

        if has_intro and temp_intro.exists():
            concat_list = render_dir / f"{clip_id}_concat.txt"
            concat_list.write_text(
                f"file '{temp_intro.name}'\nfile '{temp_main.name}'\n", encoding="utf-8"
            )
            cmd_concat = [
                ffmpeg, "-y", "-f", "concat", "-safe", "0",
                "-i", str(concat_list),
                "-c", "copy", "-progress", "pipe:1", str(output),
            ]
            run_ffmpeg(cmd_concat, task_id, total_main_dur + audio_dur,
                       prog_start=0.88, prog_range=0.11)
            concat_list.unlink(missing_ok=True)
        else:
            shutil.copy2(str(temp_main), str(output))

        _update_task(task_id, progress=0.99)
        rel = output.relative_to(output_dir)
        media_url = f"/media/{rel}"

        for fp in set(temp_files):
            try:
                fp.unlink(missing_ok=True)
            except Exception:
                pass

        _update_task(task_id, status="done", progress=1.0, message="Render complete!",
                     path=str(output), media_url=media_url, duration_sec=total_main_dur)

    except _SubError as e:
        _update_task(task_id, status="error",
                     error=f"FFmpeg failed (rc={e.returncode}): {e.stderr[:300] if e.stderr else 'unknown'}")
    except Exception as e:
        _update_task(task_id, status="error", error=str(e))


# ── Clip download background ──

def run_clip_download(task_id: str, req):
    import tempfile
    from openai import OpenAI

    _update_task = update_task
    _update_task(task_id, status="running", message="Starting download...", progress=0.0)

    clip_id = req.clip_id or __import__("uuid").uuid4().hex[:8]
    output_dir = get_output_dir()

    if req.session_dir:
        dl_dir = Path(req.session_dir) / "download"
        dl_dir.mkdir(parents=True, exist_ok=True)
    else:
        dl_dir = Path(tempfile.mkdtemp())
    final_path = dl_dir / f"{clip_id}.mp4"

    tmp_dir = Path(tempfile.mkdtemp())
    out_raw = str(tmp_dir / "raw_section.mp4")
    ffmpeg = get_ffmpeg_path()

    try:
        from clipper_core import AutoClipperCore

        core = AutoClipperCore(
            client=OpenAI(api_key="dummy"),
            ffmpeg_path=ffmpeg,
            ytdlp_path=__import__("os").getenv("YTDLP_PATH", "yt_dlp_module"),
            output_dir=str(tmp_dir),
            progress_callback=lambda msg, p: _update_task(task_id, message=msg, progress=0.15 + p * 0.75),
            log_callback=lambda msg: _update_task(task_id, message=msg),
            cancel_check=lambda: (
                _update_task.__globals__["get_task"](task_id) or {}
            ).get("status") == "cancelled",
        )
        core.temp_dir = tmp_dir

        _update_task(task_id, message="Downloading video section...", progress=0.15)
        video_path = core.download_video_section(req.url, req.start_time, req.end_time, out_raw)

        _update_task(task_id, message="Cutting section with FFmpeg...", progress=0.9)
        result = sp.run(
            [ffmpeg, "-y", "-i", video_path, "-c", "copy", "-avoid_negative_ts", "make_zero", str(final_path)],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            raise Exception(f"FFmpeg cut failed: {result.stderr[:500]}")
        if not final_path.exists():
            raise Exception("FFmpeg did not produce output file")

        try:
            rel = final_path.relative_to(output_dir)
            media_url = f"/media/{rel}"
        except ValueError:
            media_url = str(final_path)

        _update_task(task_id, status="done", progress=1.0, message="Download complete",
                     path=str(final_path), media_url=media_url)
    except Exception as e:
        _update_task(task_id, status="error", error=str(e), message=str(e))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
