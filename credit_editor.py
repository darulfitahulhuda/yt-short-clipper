"""
Credit Editor — Manually add / edit a text credit on a finished clip.

Post-processing tool: burns a customizable credit text overlay (e.g.
"Follow @channel", "Source: ...", "@username") onto an already-produced
video using FFmpeg ``drawtext``. It runs completely standalone (no AI, no
pipeline), so it works on any finished clip from the Results page — letting
you tweak the credit text *after* the video is created without re-rendering
the whole clip.

Public entry: ``CreditEditor.apply(video_path, output_path, text, ...)``.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, List, Optional, Tuple


class CreditEditor:
    """Burn a manual credit text overlay onto a finished video."""

    PRESET_COLORS = {
        "white": "white",
        "yellow": "#FFD700",
        "red": "#FF4444",
        "cyan": "#00E5FF",
        "lime": "#7CFC00",
        "orange": "#FFA500",
    }

    def __init__(
        self,
        ffmpeg_path: str = "ffmpeg",
        log_callback: Optional[Callable[[str], None]] = None,
        progress_callback: Optional[Callable[[float], None]] = None,
    ):
        self.ffmpeg_path = ffmpeg_path or "ffmpeg"
        self.log = log_callback or print
        self._progress = progress_callback or (lambda p: None)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def apply(
        self,
        video_path: str,
        output_path: str,
        text: str,
        position_x: float = 0.5,
        position_y: float = 0.95,
        size: float = 0.03,
        opacity: float = 0.7,
        color: str = "white",
        box: bool = False,
    ) -> str:
        """Burn the credit text overlay onto ``video_path``.

        Args:
            video_path: source finished clip.
            output_path: destination video (e.g. ``clip_credit.mp4``).
            text: credit text. May contain newlines for multi-line credit.
            position_x / position_y: anchor position as fraction of width/height
                (0-1). The block is horizontally centred on x and vertically
                centred on y.
            size: font size as a fraction of video height (e.g. 0.03 = 3%).
            opacity: text opacity 0-1.
            color: any FFmpeg color name or hex (see ``PRESET_COLORS``).
            box: draw a semi-transparent background box behind the text.
        Returns:
            output_path on success.
        """
        if not text or not text.strip():
            raise ValueError("Credit text is empty")
        if not Path(video_path).exists():
            raise FileNotFoundError(f"Video not found: {video_path}")

        width, height, _duration = self._probe(video_path)
        font_prefix = self._font_arg()

        lines = [ln for ln in text.splitlines() if ln.strip()]
        if not lines:
            lines = [text.strip()]

        font_size = max(12, int(height * size))
        opacity = max(0.05, min(1.0, float(opacity)))
        position_x = max(0.0, min(1.0, float(position_x)))
        position_y = max(0.0, min(1.0, float(position_y)))

        resolved_color = self.PRESET_COLORS.get(color, color)

        # Vertically centre the whole text block on the anchor y.
        line_gap = font_size * 1.25
        total_h = line_gap * len(lines)
        top_y = (position_y * height) - (total_h / 2)

        filters: List[str] = []
        for i, ln in enumerate(lines):
            escaped = self._escape(ln)
            y = int(top_y + i * line_gap)
            f = (
                f"{font_prefix}"
                f"text='{escaped}':"
                f"fontsize={font_size}:"
                f"fontcolor={resolved_color}@{opacity:.2f}:"
                f"borderw=2:bordercolor=black@{min(opacity, 0.9):.2f}:"
                f"x=(w*{position_x:.4f})-(text_w/2):"
                f"y={y}"
            )
            if box:
                f += (
                    f":box=1:boxcolor=black@{min(opacity, 0.6):.2f}"
                    f":boxborderw={max(4, font_size // 4)}"
                )
            filters.append("drawtext=" + f)

        vf = ",".join(filters)

        self.log(f"  🏷️ Burning credit: {lines[0][:40]}")
        self._progress(0.2)

        cmd = [
            self.ffmpeg_path, "-y",
            "-i", str(video_path),
            "-vf", vf,
            "-c:v", "libx264", "-preset", "fast", "-crf", "20",
            "-c:a", "copy",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            str(output_path),
        ]
        self._run(cmd, "credit")
        self._progress(1.0)
        self.log(f"  ✅ Credit applied → {Path(output_path).name}")
        return output_path

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _probe(self, path: str) -> Tuple[int, int, float]:
        """Return (width, height, duration_seconds) by parsing ffmpeg stderr."""
        try:
            proc = subprocess.run(
                [self.ffmpeg_path, "-i", str(path)],
                capture_output=True, text=True, timeout=30,
            )
            err = proc.stderr or ""
        except Exception:
            err = ""

        res = re.search(r"(\d{2,5})x(\d{2,5})", err)
        w, h = (int(res.group(1)), int(res.group(2))) if res else (1080, 1920)

        dur = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err)
        duration = 0.0
        if dur:
            duration = int(dur.group(1)) * 3600 + int(dur.group(2)) * 60 + float(dur.group(3))
        return w, h, duration

    @staticmethod
    def _escape(text: str) -> str:
        """Escape text for an FFmpeg drawtext single-quoted argument.

        Mirrors the proven escaping used by the in-pipeline credit watermark:
        only the option-separator (``:``) and the quoting char (``'``) are
        special to the drawtext filter when the value is single-quoted.
        """
        text = text.replace("'", "'\\''").replace(":", "\\:")
        return text

    def _font_arg(self) -> str:
        font = self._find_font()
        if not font:
            return ""
        if sys.platform == "win32":
            font = font.replace("\\", "/").replace(":", "\\:")
        return f"fontfile='{font}':"

    @staticmethod
    def _find_font() -> Optional[str]:
        if sys.platform == "win32":
            cands = [
                "C:/Windows/Fonts/arialbd.ttf",
                "C:/Windows/Fonts/arial.ttf",
                "C:/Windows/Fonts/segoeui.ttf",
                "C:/Windows/Fonts/tahoma.ttf",
            ]
        elif sys.platform == "darwin":
            cands = [
                "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                "/System/Library/Fonts/Supplemental/Arial.ttf",
                "/Library/Fonts/Arial Bold.ttf",
                "/System/Library/Fonts/Helvetica.ttc",
                "/System/Library/Fonts/SFNS.ttf",
            ]
        else:
            cands = [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
            ]
        for c in cands:
            if os.path.exists(c):
                return c
        return None

    def _run(self, cmd: List[str], label: str) -> None:
        self.log(f"  ▶ FFmpeg [{label}]")
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg [{label}] failed: {(proc.stderr or '')[-500:]}")
