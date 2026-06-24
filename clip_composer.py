"""
Multi-Clip Composer — High-Impact Feature #5

Combine several finished clips into a single "best of" compilation video.

Strategy (robust against heterogeneous source clips):
  1. Normalise every input to a common profile (1080x1920, yuv420p, same fps,
     same sample-rate audio) so concatenation never fails on mismatched codecs.
  2. Concatenate with optional cross-fade transitions between clips (FFmpeg
     `xfade` for video, `acrossfade` for audio) — falls back to a hard cut when
     transitions are disabled or a single clip is supplied.
  3. Optionally prepend a simple title card.

Inputs are existing ``master.mp4`` clips (or any mp4). The composer does not
re-run AI; it only stitches already-produced clips.
"""

from __future__ import annotations

import json
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, List, Optional


class ClipComposer:
    """Stitch multiple clips into one compilation."""

    TARGET_WIDTH = 1080
    TARGET_HEIGHT = 1920
    TARGET_FPS = 30
    TARGET_ARATE = 48000

    def __init__(
        self,
        ffmpeg_path: str = "ffmpeg",
        log_callback: Optional[Callable[[str], None]] = None,
        progress_callback: Optional[Callable[[float], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ):
        self.ffmpeg_path = ffmpeg_path
        self.log = log_callback or print
        self._progress = progress_callback or (lambda p: None)
        self._cancelled = cancel_check or (lambda: False)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def compose(
        self,
        clip_paths: List[str],
        output_path: str,
        transition: str = "fade",
        transition_duration: float = 0.5,
        include_title_card: bool = False,
        title_text: str = "",
        temp_dir: Optional[str] = None,
    ) -> str:
        """Compose clips into a single video.

        Args:
            clip_paths: ordered list of input video paths (master.mp4 etc.)
            output_path: final compilation path
            transition: "fade" | "slideleft" | "none" (any ffmpeg xfade transition)
            transition_duration: seconds for each transition
            include_title_card: prepend a simple text title card
            title_text: text for the title card (required if include_title_card)
        Returns:
            output_path on success.
        """
        if not clip_paths:
            raise ValueError("No clips provided for composition")
        if len(clip_paths) == 1:
            self.log("  ⊘ Only one clip — copying as-is (no transitions)")
            import shutil
            shutil.copy(clip_paths[0], output_path)
            return output_path

        tmp = Path(temp_dir) if temp_dir else Path(output_path).parent / "_compose_temp"
        tmp.mkdir(parents=True, exist_ok=True)

        use_transition = transition and transition.lower() != "none" and transition_duration > 0

        # 1. Normalise all inputs
        normalised: List[Path] = []
        for i, cp in enumerate(clip_paths, 1):
            if self._cancelled():
                raise Exception("Composition cancelled")
            norm = tmp / f"norm_{i:02d}.mp4"
            self.log(f"  🔄 Normalising clip {i}/{len(clip_paths)}...")
            self._normalise(cp, norm)
            normalised.append(norm)
            self._progress(i / (len(clip_paths) * 2))

        # 2. Optional title card
        if include_title_card and title_text:
            card = tmp / "title_card.mp4"
            self._make_title_card(card, title_text)
            normalised.insert(0, card)

        # 3. Concatenate
        if use_transition:
            self.log(f"  ✂️ Composing with '{transition}' transitions...")
            self._concat_with_transitions(normalised, output_path, transition.lower(), float(transition_duration))
        else:
            self.log("  ✂️ Composing (hard cuts)...")
            self._concat_hardcut(normalised, output_path)

        self._progress(1.0)
        self.log(f"  ✅ Compilation → {Path(output_path).name}")
        return output_path

    # ------------------------------------------------------------------
    # Normalisation (ensures concat compatibility)
    # ------------------------------------------------------------------
    def _normalise(self, src: str, dst: Path) -> None:
        vf = (
            f"scale={self.TARGET_WIDTH}:{self.TARGET_HEIGHT}:force_original_aspect_ratio=decrease,"
            f"pad={self.TARGET_WIDTH}:{self.TARGET_HEIGHT}:(ow-iw)/2:(oh-ih)/2:color=black,"
            f"fps={self.TARGET_FPS},format=yuv420p"
        )
        cmd = [
            self.ffmpeg_path, "-y", "-i", src,
            "-vf", vf,
            "-r", str(self.TARGET_FPS),
            "-c:v", "libx264", "-preset", "fast", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-ar", str(self.TARGET_ARATE), "-ac", "2",
            "-movflags", "+faststart",
            str(dst),
        ]
        self._run(cmd, f"normalise {Path(src).name}")

    # ------------------------------------------------------------------
    # Title card
    # ------------------------------------------------------------------
    def _make_title_card(self, dst: Path, text: str, duration: float = 3.0) -> None:
        safe = self._escape_text(text)
        # Wrap long titles roughly every ~22 chars onto new lines
        import textwrap
        lines = textwrap.wrap(text, width=22) or [text]
        wrapped = self._escape_text("\n".join(lines))

        cmd = [
            self.ffmpeg_path, "-y",
            "-f", "lavfi", "-i", f"color=c=black:s={self.TARGET_WIDTH}x{self.TARGET_HEIGHT}:d={duration}:r={self.TARGET_FPS}",
            "-f", "lavfi", "-i", f"anullsrc=channel_layout=stereo:sample_rate={self.TARGET_ARATE}",
            "-vf",
            f"drawtext=text='{wrapped}':fontcolor=white:fontsize=72:"
            f"x=(w-text_w)/2:y=(h-text_h)/2",
            "-t", str(duration),
            "-c:v", "libx264", "-preset", "fast", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p",
            "-shortest", str(dst),
        ]
        self._run(cmd, "title card")

    # ------------------------------------------------------------------
    # Concatenation
    # ------------------------------------------------------------------
    def _concat_hardcut(self, clips: List[Path], output: str) -> None:
        """Concat using the demuxer (fast, hard cuts)."""
        list_file = clips[0].parent / "concat_list.txt"
        with open(list_file, "w", encoding="utf-8") as f:
            for c in clips:
                # escape backslashes for the concat demuxer format
                f.write(f"file '{str(c).replace(chr(92), chr(92)*2)}'\n")
        cmd = [
            self.ffmpeg_path, "-y", "-f", "concat", "-safe", "0",
            "-i", str(list_file),
            "-c", "copy", "-movflags", "+faststart", output,
        ]
        try:
            self._run(cmd, "concat (copy)")
        except Exception:
            # If stream-copy concat fails (e.g. tiny param mismatches), re-encode
            self.log("  ⚠ Copy-concat failed, re-encoding...")
            cmd = [
                self.ffmpeg_path, "-y", "-f", "concat", "-safe", "0",
                "-i", str(list_file),
                "-c:v", "libx264", "-preset", "fast", "-crf", "20",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", output,
            ]
            self._run(cmd, "concat (re-encode)")

    def _concat_with_transitions(
        self, clips: List[Path], output: str, transition: str, td: float
    ) -> None:
        """Concat with xfade (video) + acrossfade (audio) between clips."""
        # Probe durations
        durations = [self._probe_duration(c) for c in clips]
        if any(d <= 0 for d in durations):
            self.log("  ⚠ Could not probe some durations — falling back to hard cut")
            self._concat_hardcut(clips, output)
            return

        inputs: List[str] = []
        for c in clips:
            inputs += ["-i", str(c)]

        # Build xfade chain
        filters: List[str] = []
        prev_v = "0:v"
        prev_a = "0:a"
        offset = 0.0
        for i in range(1, len(clips)):
            offset += durations[i - 1] - td
            xv = f"xv{i}"
            xa = f"xa{i}"
            filters.append(
                f"[{prev_v}][{i}:v]xfade=transition={transition}:duration={td}:offset={offset:.3f}[{xv}]"
            )
            filters.append(
                f"[{prev_a}][{i}:a]acrossfade=d={td}[{xa}]"
            )
            prev_v = xv
            prev_a = xa

        filter_complex = ";".join(filters)
        cmd = [
            self.ffmpeg_path, "-y", *inputs,
            "-filter_complex", filter_complex,
            "-map", f"[{prev_v}]", "-map", f"[{prev_a}]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", output,
        ]
        self._run(cmd, f"compose+{transition}")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _probe_duration(self, path: Path) -> float:
        try:
            cmd = [
                self.ffmpeg_path.replace("ffmpeg", "ffprobe"),
                "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(path),
            ]
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            return float(out.stdout.strip() or 0)
        except Exception:
            return 0.0

    @staticmethod
    def _escape_text(text: str) -> str:
        for ch in ("\\", "'", ":", ","):
            text = text.replace(ch, "\\" + ch)
        return text

    def _run(self, cmd: List[str], label: str) -> None:
        self.log(f"  ▶ FFmpeg [{label}]: {' '.join(str(c) for c in cmd)[:140]}...")
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg [{label}] failed: {(proc.stderr or '')[-400:]}")


def write_compilation_metadata(
    output_dir: str,
    compilation_path: str,
    source_clips: List[dict],
    transition: str = "fade",
) -> str:
    """Write a data.json describing the compilation."""
    data = {
        "type": "compilation",
        "title": f"Best Of Compilation ({len(source_clips)} clips)",
        "created_at": datetime.now().isoformat(),
        "compilation_video": str(Path(compilation_path).name),
        "transition": transition,
        "source_clips": source_clips,
    }
    out = Path(output_dir) / "data.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return str(out)
