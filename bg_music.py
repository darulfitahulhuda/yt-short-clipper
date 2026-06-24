"""
Background Music Layering — Content-Quality Feature #7

Mix a royalty-free / user-supplied music track under a finished clip with
**automatic ducking**: the music volume drops while speech is present and rises
during silent gaps, exactly how viral shorts keep vocals clear.

Implementation notes:
  * Ducking is done entirely in FFmpeg via `sidechaincompress`: the video's
    speech track drives a compressor on the music track. No external deps.
  * If sidechaincompress is unavailable (old FFmpeg), falls back to a fixed
    `volume + amix` blend so output is always produced.
  * The music is looped/trimmed to the clip duration automatically.

Public entry: ``BgMusicMixer.mix(video_path, output_path, music_path, ...)``.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Callable, Optional


class BgMusicMixer:
    """Layer background music under a clip with auto-ducking."""

    def __init__(
        self,
        ffmpeg_path: str = "ffmpeg",
        log_callback: Optional[Callable[[str], None]] = None,
        progress_callback: Optional[Callable[[float], None]] = None,
    ):
        self.ffmpeg_path = ffmpeg_path
        self.log = log_callback or print
        self._progress = progress_callback or (lambda p: None)

    # ------------------------------------------------------------------
    def mix(
        self,
        video_path: str,
        output_path: str,
        music_path: str,
        volume: float = 0.15,
        ducking: bool = True,
        duck_threshold: float = 0.04,
        duck_amount: float = 0.5,
    ) -> bool:
        """Mix music into the video.

        Args:
            video_path: source clip (speech audio is kept).
            output_path: final mixed video.
            music_path: music file (any audio FFmpeg can decode).
            volume: base music volume (0-1) during non-speech.
            ducking: enable sidechain ducking under speech.
            duck_threshold: compressor threshold (lower = needs louder speech).
            duck_amount: how much music is reduced under speech (0-1; higher = quieter music).
        Returns True if output produced.
        """
        if not Path(music_path).exists():
            raise FileNotFoundError(f"Music file not found: {music_path}")
        if not Path(video_path).exists():
            raise FileNotFoundError(f"Video file not found: {video_path}")

        duration = self._probe_duration(video_path)
        if duration <= 0:
            # Fallback: just copy video if we can't probe
            import shutil
            self.log("  ⚠ Could not probe video duration — copying unchanged")
            shutil.copy(video_path, output_path)
            return True

        duck_amount = max(0.0, min(0.95, float(duck_amount)))
        # Music volume under speech = base * (1 - duck_amount)
        ducked_vol = max(0.01, volume * (1.0 - duck_amount))

        if ducking:
            self._mix_sidechain(
                video_path, output_path, music_path,
                duration, volume, ducked_vol, duck_threshold,
            )
        else:
            self._mix_fixed(video_path, output_path, music_path, duration, volume)
        return Path(output_path).exists()

    # ------------------------------------------------------------------
    # Ducking via sidechaincompress
    # ------------------------------------------------------------------
    def _mix_sidechain(
        self, video: str, out: str, music: str, duration: float,
        base_vol: float, ducked_vol: float, threshold: float,
    ) -> None:
        """Two-pass: (1) isolate speech as sidechain key, (2) compress music."""
        # Build filter graph:
        #  - music is trimmed to duration, looped if shorter
        #  - a low-pass on the speech becomes the compressor sidechain key
        #  - sidechaincompress reduces music gain when speech is loud
        #  - final amix combines ducked music + original speech
        music_input = self._music_input(music, duration)
        filt = (
            f"[1:a]atrim=duration={duration:.3f},asetpts=PTS-STARTPTS,"
            f"volume={base_vol:.3f}[bg0];"
            # Build sidechain key from original speech (input 0:a)
            f"[0:a]asplit=2[speech][key];"
            f"[key]lowpass=f=2500,afftdn=nr=12[sc];"
            f"[bg0][sc]sidechaincompress="
            f"threshold={threshold:.3f}:ratio=8:attack=20:release=300:makeup=1[bgd];"
            f"[bgd][speech]amix=inputs=2:duration=first:dropout_transition=0,"
            f"volume=1.4[aout]"
        )

        cmd = [
            self.ffmpeg_path, "-y",
            "-i", video,
            *music_input,
            "-filter_complex", filt,
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy",          # video untouched
            "-c:a", "aac", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart", out,
        ]

        try:
            self._run(cmd, "bg-music+ducking")
        except Exception as e:
            self.log(f"  ⚠ Ducking failed ({e}); falling back to fixed mix")
            self._mix_fixed(video, out, music, duration, base_vol)

    # ------------------------------------------------------------------
    # Fixed blend (no ducking / fallback)
    # ------------------------------------------------------------------
    def _mix_fixed(
        self, video: str, out: str, music: str, duration: float, base_vol: float,
    ) -> None:
        music_input = self._music_input(music, duration)
        # Music quieter + original speech at full
        filt = (
            f"[1:a]atrim=duration={duration:.3f},asetpts=PTS-STARTPTS,"
            f"volume={base_vol:.3f}[bg];"
            f"[bg][0:a]amix=inputs=2:duration=first:weights='1 1.6'[aout]"
        )
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", video,
            *music_input,
            "-filter_complex", filt,
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart", out,
        ]
        self._run(cmd, "bg-music fixed")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _music_input(music: str, duration: float) -> list:
        """Build FFmpeg input args for music, looping if shorter than duration.

        Uses `-stream_loop -1` for infinite loop, then trims via filter.
        """
        return ["-stream_loop", "-1", "-i", music]

    def _probe_duration(self, path: str) -> float:
        try:
            ffprobe = self.ffmpeg_path.replace("ffmpeg", "ffprobe")
            cmd = [
                ffprobe, "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(path),
            ]
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            return float((out.stdout or "").strip() or 0)
        except Exception:
            return 0.0

    def _run(self, cmd: list, label: str) -> None:
        self.log(f"  ▶ FFmpeg [{label}]")
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg [{label}] failed: {(proc.stderr or '')[-400:]}")
        self._progress(1.0)
