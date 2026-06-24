"""
B-Roll / Emoji Injector — High-Impact Feature #3

Detects emphasis moments in a clip (via word-level timings or plain transcript
segments + keyword matching) and overlays:

  * Emoji stickers (always available — no external API needed) using FFmpeg
    drawtext, AND
  * Optional stock images from Pexels (when a Pexels API key is configured) via
    the overlay filter.

The module is intentionally standalone so it can run as a post-processing step
on any finished clip (exposed from the Advanced Tools page) without touching the
big `process_clip` pipeline.

Public entry point: ``BrollInjector.inject(video_path, output_path, ...)``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

try:
    import requests
except Exception:  # pragma: no cover - requests is a project dependency
    requests = None


# Keyword → emoji map (Indonesian + English). Lower-cased, whole-word matched.
KEYWORD_EMOJI: Dict[str, str] = {
    # emotion / reaction
    "lucu": "😂", "ngakak": "😂", "lawak": "😂", "komedi": "😂", "lelucon": "😂",
    "lol": "😂", "haha": "😂", "funny": "😂",
    "sedih": "😢", "menangis": "😭", "nangis": "😭", "cry": "😭", "sad": "😢",
    "marah": "😡", "benci": "😠", "anger": "😡",
    "cinta": "❤️", "cium": "😘", "love": "❤️",
    "gila": "🤯", "wow": "🤯", "wah": "😮", "kaget": "😲", "shock": "😲",
    "takut": "😨", "seram": "👻", "scary": "👻",
    # money / success
    "uang": "💰", "cuan": "💰", "duit": "💰", "kaya": "🤑", "money": "💰",
    "sukses": "🏆", "menang": "🏆", "berhasil": "🎉",
    "bangkrut": "📉", "rugi": "📉", "hutang": "💸",
    # attention / fire
    "viral": "🔥", "hebat": "🔥", "keren": "🔥", "amazing": "🔥", "mantap": "👍",
    "fakta": "💡", "rahasia": "🤫", "tips": "💡", "info": "ℹ️",
    # misc
    "makan": "🍔", "kuliner": "🍜", "game": "🎮", "tidur": "😴", "pintar": "🧠",
    "bintang": "⭐", "instagram": "📸", "youtube": "▶️", "telepon": "📞",
}

# Whole-word matcher builder
def _build_pattern(keywords: List[str]) -> "re.Pattern":
    escaped = sorted((re.escape(k) for k in keywords), key=len, reverse=True)
    return re.compile(r"\b(" + "|".join(escaped) + r")\b", re.IGNORECASE)


class BrollInjector:
    """Inject emoji / B-roll overlays into a finished clip."""

    def __init__(
        self,
        ffmpeg_path: str = "ffmpeg",
        pexels_api_key: str = "",
        giphy_api_key: str = "",
        emoji_overlay: bool = True,
        max_inserts: int = 5,
        position_y: float = 0.35,
        emoji_fontsize: int = 110,
        min_gap: float = 2.0,
        show_duration: float = 1.6,
        log_callback: Optional[Callable[[str], None]] = None,
        progress_callback: Optional[Callable[[float], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ):
        self.ffmpeg_path = ffmpeg_path
        self.pexels_api_key = (pexels_api_key or "").strip()
        self.giphy_api_key = (giphy_api_key or "").strip()
        self.emoji_overlay = emoji_overlay
        self.max_inserts = max(1, int(max_inserts))
        self.position_y = max(0.05, min(0.9, float(position_y)))
        self.emoji_fontsize = int(emoji_fontsize)
        self.min_gap = float(min_gap)
        self.show_duration = float(show_duration)
        self.log = log_callback or print
        self._progress = progress_callback or (lambda p: None)
        self._cancelled = cancel_check or (lambda: False)

    # ------------------------------------------------------------------
    # Moment detection
    # ------------------------------------------------------------------
    def detect_moments(
        self,
        word_timings: List[Dict[str, Any]],
        keywords: Optional[Dict[str, str]] = None,
    ) -> List[Dict[str, Any]]:
        """Find keyword hits in word timings.

        `word_timings`: list of {"word": str, "start": float, "end": float}.
        Returns at most `max_inserts` moments, spaced at least `min_gap` apart.
        """
        if not word_timings:
            return []
        keyword_map = keywords if keywords is not None else KEYWORD_EMOJI
        if not keyword_map:
            return []

        pattern = _build_pattern(list(keyword_map.keys()))
        moments: List[Dict[str, Any]] = []
        last_time = -1e9

        for w in word_timings:
            word = (w.get("word") or "").strip()
            start = float(w.get("start", 0) or 0)
            end = float(w.get("end", start) or start)
            match = pattern.search(word)
            if match and (start - last_time) >= self.min_gap:
                key = match.group(1).lower()
                emoji = keyword_map.get(key, "✨")
                moments.append({
                    "time": round(start, 2),
                    "end": round(end + self.show_duration, 2),
                    "keyword": key,
                    "emoji": emoji,
                })
                last_time = start
                if len(moments) >= self.max_inserts:
                    break
        return moments

    # ------------------------------------------------------------------
    # Stock fetch (best-effort, Pexels)
    # ------------------------------------------------------------------
    def fetch_stock_image(self, keyword: str, save_dir: Path) -> Optional[Path]:
        """Download a stock image for a keyword from Pexels (if configured)."""
        if not self.pexels_api_key or requests is None:
            return None
        save_dir.mkdir(parents=True, exist_ok=True)
        try:
            resp = requests.get(
                "https://api.pexels.com/v1/search",
                params={"query": keyword, "per_page": 1, "orientation": "portrait"},
                headers={"Authorization": self.pexels_api_key},
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json()
            photos = data.get("photos") or []
            if not photos:
                return None
            img_url = photos[0]["src"]["medium"]
            img_resp = requests.get(img_url, timeout=20)
            img_resp.raise_for_status()
            out = save_dir / f"broll_{keyword}.jpg"
            out.write_bytes(img_resp.content)
            self.log(f"  🖼️ Stock fetched for '{keyword}'")
            return out
        except Exception as e:
            self.log(f"  ⚠ Stock fetch failed for '{keyword}': {e}")
            return None

    # ------------------------------------------------------------------
    # Transcription helper (standalone, OpenAI-compatible)
    # ------------------------------------------------------------------
    def transcribe_words(
        self,
        audio_path: str,
        client: Any,
        whisper_model: str = "whisper-1",
    ) -> List[Dict[str, Any]]:
        """Return word-level timings [{"word","start","end"}, ...] from an audio file."""
        if client is None:
            return []
        try:
            with open(audio_path, "rb") as f:
                resp = client.audio.transcriptions.with_raw_response.create(
                    model=whisper_model,
                    file=f,
                    response_format="verbose_json",
                    timestamp_granularities=["word"],
                )
            data = json.loads(resp.content)
        except Exception:
            # Fallback: standard verbose_json without granularity hint
            try:
                with open(audio_path, "rb") as f:
                    result = client.audio.transcriptions.create(
                        model=whisper_model,
                        file=f,
                        response_format="verbose_json",
                    )
                data = result.model_dump() if hasattr(result, "model_dump") else json.loads(result)
            except Exception as e:
                self.log(f"  ⚠ Transcription failed: {e}")
                return []

        words = []
        for w in data.get("words") or []:
            try:
                words.append({
                    "word": str(w.get("word", "")),
                    "start": float(w.get("start", 0)),
                    "end": float(w.get("end", 0)),
                })
            except (TypeError, ValueError):
                continue
        return words

    # ------------------------------------------------------------------
    # Main inject
    # ------------------------------------------------------------------
    def inject(
        self,
        video_path: str,
        output_path: str,
        word_timings: Optional[List[Dict[str, Any]]] = None,
        transcript_segments: Optional[List[Dict[str, Any]]] = None,
        client: Any = None,
        whisper_model: str = "whisper-1",
        temp_dir: Optional[str] = None,
    ) -> bool:
        """Inject emoji (and optional stock) overlays.

        If `word_timings` is not provided but a `client` is, the audio will be
        extracted and transcribed. If only `transcript_segments`
        ([{"start","end","text"}]) are available, those are used as a fallback.

        Returns True if an output file was produced (with or without overlays).
        """
        import subprocess

        video_path = str(video_path)
        output_path = str(output_path)
        tmp = Path(temp_dir) if temp_dir else Path(output_path).parent / "_broll_temp"
        tmp.mkdir(parents=True, exist_ok=True)

        # 1. Resolve word timings
        if not word_timings and client is not None:
            self.log("  🎙️ Extracting audio for keyword detection...")
            audio_file = tmp / "audio.wav"
            self._run_ffmpeg([
                self.ffmpeg_path, "-y", "-i", video_path, "-vn",
                "-ac", "1", "-ar", "16000", "-f", "wav", str(audio_file),
            ])
            if audio_file.exists():
                word_timings = self.transcribe_words(str(audio_file), client, whisper_model)

        # 2. Fall back to segment-level timings
        if not word_timings and transcript_segments:
            word_timings = self._segments_to_words(transcript_segments)

        moments = self.detect_moments(word_timings or [])
        self.log(f"  🎯 Detected {len(moments)} keyword moments")

        # 3. Resolve stock images (best-effort, parallelisable later)
        stock_inputs: List[Path] = []
        moment_stock: List[Optional[Path]] = []
        for m in moments:
            stock = self.fetch_stock_image(m["keyword"], tmp) if self.pexels_api_key else None
            moment_stock.append(stock)
            if stock:
                stock_inputs.append(stock)

        # 4. Build filter & run
        if not moments:
            self.log("  ⊘ No keyword moments found — copying video unchanged")
            import shutil
            shutil.copy(video_path, output_path)
            return True

        filter_complex, input_count = self._build_filter(moments, moment_stock, stock_inputs)

        cmd = [self.ffmpeg_path, "-y", "-i", video_path]
        for s in stock_inputs:
            cmd += ["-i", str(s)]
        cmd += [
            "-filter_complex", filter_complex,
            "-map", f"[vout]",
            "-map", "0:a?",
            "-c:v", "libx264", "-preset", "fast", "-crf", "20",
            "-c:a", "copy",
            "-movflags", "+faststart",
            output_path,
        ]

        try:
            self._run_ffmpeg(cmd)
        except Exception as e:
            self.log(f"  ⚠ Overlay render failed ({e}); falling back to emoji-only")
            # Retry emoji-only (drop stock inputs) for robustness
            filter_emoji, _ = self._build_filter(moments, [None] * len(moments), [])
            cmd_emoji = [
                self.ffmpeg_path, "-y", "-i", video_path,
                "-vf", filter_emoji,
                "-c:a", "copy",
                "-c:v", "libx264", "-preset", "fast", "-crf", "20",
                "-movflags", "+faststart", output_path,
            ]
            self._run_ffmpeg(cmd_emoji)

        ok = Path(output_path).exists()
        if ok:
            self.log(f"  ✅ B-Roll/emoji injected → {Path(output_path).name}")
        return ok

    # ------------------------------------------------------------------
    # Filter building
    # ------------------------------------------------------------------
    def _build_filter(
        self,
        moments: List[Dict[str, Any]],
        moment_stock: List[Optional[Path]],
        stock_inputs: List[Path],
    ) -> Tuple[str, int]:
        """Construct an FFmpeg filter_complex / -vf string.

        Emoji is drawn with drawtext. When stock images are present they are
        scaled and overlaid via overlay in a filter_complex chain; otherwise a
        plain -vf drawtext chain is returned.
        """
        has_stock = bool(stock_inputs)
        y_expr = f"h*{self.position_y:.2f}"

        drawtext_parts = []
        for m in moments:
            emoji = self._escape_drawtext(m["emoji"])
            t0, t1 = m["time"], m["end"]
            drawtext_parts.append(
                f"drawtext=text='{emoji}':fontsize={self.emoji_fontsize}:"
                f"x=(w-text_w)/2:y={y_expr}"
                f":enable='between(t,{t0},{t1})'"
            )
        drawtext_chain = ",".join(drawtext_parts)

        if not has_stock:
            return drawtext_chain, 0

        # Build filter_complex with stock overlays then emoji drawtext on top.
        # Stock inputs are appended after the main input (index 1..n).
        nodes = []
        prev_label = "0:v"
        stock_idx = 0
        for i, (m, stock) in enumerate(zip(moments, moment_stock)):
            if stock is None:
                continue
            label_scaled = f"s{i}"
            nodes.append(
                f"[{1 + stock_idx}:v]scale=540:-1:force_original_aspect_ratio=decrease,"
                f"format=rgba,colorchannelmixer=aa=0.85[{label_scaled}]"
            )
            t0, t1 = m["time"], m["end"]
            out_label = f"o{i}"
            nodes.append(
                f"[{prev_label}][{label_scaled}]overlay=(W-w)/2:H*{self.position_y:.2f}"
                f":enable='between(t,{t0},{t1})'[v{i}]"
            )
            # Wrap single drawtext for this moment onto the overlay
            emoji = self._escape_drawtext(m["emoji"])
            nodes.append(
                f"[v{i}]drawtext=text='{emoji}':fontsize={self.emoji_fontsize}"
                f":x=(w-text_w)/2:y=h*{self.position_y:.2f}"
                f":enable='between(t,{t0},{t1})'[v{i}d]"
            )
            prev_label = f"v{i}d"
            stock_idx += 1

        # Apply remaining (non-stock) emoji draws on the final stream
        extra = []
        for m, stock in zip(moments, moment_stock):
            if stock is not None:
                continue
            emoji = self._escape_drawtext(m["emoji"])
            t0, t1 = m["time"], m["end"]
            extra.append(
                f"drawtext=text='{emoji}':fontsize={self.emoji_fontsize}"
                f":x=(w-text_w)/2:y=h*{self.position_y:.2f}"
                f":enable='between(t,{t0},{t1})'"
            )

        if extra:
            final_in = prev_label if prev_label != "0:v" else "0:v"
            if prev_label == "0:v":
                nodes.append(f"[0:v]{','.join(extra)}[vout]")
            else:
                nodes.append(f"[{prev_label}]{','.join(extra)}[vout]")
        else:
            nodes.append(f"[{prev_label}]null[vout]")

        return ";".join(nodes), len(stock_inputs)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _escape_drawtext(text: str) -> str:
        """Escape characters that break FFmpeg drawtext text= values."""
        # Escape backslash, single quote, colon, comma
        for ch in ("\\", "'", ":", ","):
            text = text.replace(ch, "\\" + ch)
        return text

    @staticmethod
    def _segments_to_words(segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Approximate word timings from segment timings (evenly spaced)."""
        words: List[Dict[str, Any]] = []
        for seg in segments or []:
            text = (seg.get("text") or "").split()
            start = float(seg.get("start", 0) or 0)
            end = float(seg.get("end", start) or start)
            if not text or end <= start:
                continue
            step = (end - start) / max(1, len(text))
            for j, w in enumerate(text):
                words.append({"word": w, "start": start + j * step, "end": start + (j + 1) * step})
        return words

    def _run_ffmpeg(self, cmd: List[str]) -> None:
        import subprocess
        self.log(f"  ▶ FFmpeg: {' '.join(str(c) for c in cmd)[:160]}...")
        proc = subprocess.run(
            cmd, capture_output=True, text=True,
            creationflags=0 if self._is_windows() else 0,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg failed: {(proc.stderr or '')[-400:]}")
        self._progress(1.0)

    @staticmethod
    def _is_windows() -> bool:
        import os
        return os.name == "nt"
