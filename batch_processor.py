"""
Batch / Playlist Processor — High-Impact Feature #1

Process a whole YouTube playlist, channel, or a list of URLs in one run.

Pipeline:
  1. `extract_videos()` — uses yt-dlp `--flat-playlist` (with cookies) to list
     the video URLs in a playlist/channel. A plain video URL is returned as a
     single-item list so the same code path handles "one video" too.
  2. `estimate()` — rough time + cost estimate for the whole batch.
  3. `process_batch()` — runs the existing `AutoClipperCore.process()` for each
     video sequentially (grouping clips into per-video subfolders), with
     per-video and overall progress callbacks, graceful per-video error
     isolation, and a single results manifest.

Designed to be driven from the GUI in a background thread (blocking) or from a
headless script.
"""

from __future__ import annotations

import json
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


class BatchProcessor:
    """Coordinate batch processing of multiple videos."""

    def __init__(
        self,
        ytdlp_path: str = "yt-dlp",
        output_dir: str = "output",
        cookies_path: Optional[str] = None,
        log_callback: Optional[Callable[[str], None]] = None,
        progress_callback: Optional[Callable[[str, float], None]] = None,
        status_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ):
        self.ytdlp_path = ytdlp_path
        self.output_dir = Path(output_dir)
        self.cookies_path = cookies_path
        self.log = log_callback or print
        self._progress = progress_callback or (lambda s, p: None)
        self._status = status_callback or (lambda d: None)
        self._cancelled = cancel_check or (lambda: False)

    # ------------------------------------------------------------------
    # Cookie resolution
    # ------------------------------------------------------------------
    def _resolve_cookies(self) -> Optional[str]:
        if self.cookies_path and Path(self.cookies_path).exists():
            return str(self.cookies_path)
        for loc in (Path("cookies.txt"), Path(__file__).resolve().parent / "cookies.txt"):
            if loc.exists():
                return str(loc)
        return None

    # ------------------------------------------------------------------
    # 1. Playlist extraction
    # ------------------------------------------------------------------
    def extract_videos(self, url: str, max_videos: int = 20) -> List[Dict[str, Any]]:
        """Return a list of {url, title, duration} for the playlist/channel/video.

        Uses yt-dlp flat-playlist so it is fast (no media download).
        """
        cookies = self._resolve_cookies()
        cmd = [
            self.ytdlp_path,
            "--flat-playlist",
            "--no-warnings",
            "--print", "%(url)s::%(title)s::%(duration)s",
            "--playlist-end", str(max_videos),
            url,
        ]
        if cookies:
            cmd += ["--cookies", cookies]

        self.log(f"  📋 Extracting playlist: {url}")
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        except subprocess.TimeoutExpired:
            raise Exception("Playlist extraction timed out (180s). The playlist may be too large.")
        except FileNotFoundError:
            raise Exception(f"yt-dlp not found at: {self.ytdlp_path}")

        if proc.returncode != 0:
            err = (proc.stderr or "").strip()[:300]
            raise Exception(f"yt-dlp failed to list playlist:\n{err}")

        videos: List[Dict[str, Any]] = []
        for line in (proc.stdout or "").splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split("::")
            vurl = parts[0].strip()
            title = parts[1].strip() if len(parts) > 1 else "Untitled"
            duration = None
            if len(parts) > 2 and parts[2] not in ("NA", "", "None"):
                try:
                    duration = float(parts[2])
                except ValueError:
                    duration = None
            if vurl:
                videos.append({"url": vurl, "title": title, "duration": duration})

        # Dedupe by URL while preserving order
        seen = set()
        unique = []
        for v in videos:
            if v["url"] not in seen:
                seen.add(v["url"])
                unique.append(v)
        self.log(f"  ✓ Found {len(unique)} video(s)")
        return unique[:max_videos]

    # ------------------------------------------------------------------
    # 2. Estimation
    # ------------------------------------------------------------------
    def estimate(
        self,
        videos: List[Dict[str, Any]],
        num_clips_per_video: int = 3,
        avg_clip_seconds: float = 45.0,
        cost_per_clip_usd: float = 0.05,
        seconds_per_minute_proc: float = 45.0,
    ) -> Dict[str, Any]:
        """Rough batch estimate (time + cost)."""
        total_clips = len(videos) * num_clips_per_video
        total_minutes = sum((v.get("duration") or 0) / 60.0 for v in videos)
        # Processing time scales with total source minutes processed
        proc_minutes = (total_minutes * num_clips_per_video) / max(1.0, 8.0)  # heuristic
        est_seconds = max(total_clips * 20, proc_minutes * 60 / max(1.0, seconds_per_minute_proc / 60.0))
        return {
            "videos": len(videos),
            "total_clips": total_clips,
            "source_minutes": round(total_minutes, 1),
            "estimated_seconds": int(est_seconds),
            "estimated_cost_usd": round(total_clips * cost_per_clip_usd, 2),
        }

    # ------------------------------------------------------------------
    # 3. Batch processing
    # ------------------------------------------------------------------
    def process_batch(
        self,
        videos: List[Dict[str, Any]],
        num_clips_per_video: int,
        core_factory: Callable[[str], Any],
        add_captions: bool = True,
        add_hook: bool = True,
    ) -> Dict[str, Any]:
        """Run the full pipeline for every video.

        `core_factory(video_output_dir)` must return an AutoClipperCore whose
        `process(url, num_clips, ...)` runs the standard pipeline. Each video's
        clips are written under its own subfolder.
        """
        total = len(videos)
        results: List[Dict[str, Any]] = []
        batch_root = self.output_dir / f"batch_{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        batch_root.mkdir(parents=True, exist_ok=True)
        start_ts = time.time()

        for idx, v in enumerate(videos, 1):
            if self._cancelled():
                self.log("  ⏹ Batch cancelled by user")
                break

            vurl = v["url"]
            title = v.get("title", "video")
            safe_title = "".join(c for c in title if c.isalnum() or c in (" ", "-", "_")).strip()[:40] or f"video{idx}"
            video_out = batch_root / f"{idx:02d}_{safe_title}"

            self.log(f"\n📦 [{idx}/{total}] {title}")
            self._progress(f"Batch {idx}/{total}: {title[:40]}", (idx - 1) / total)
            self._status({"phase": "video_start", "index": idx, "total": total, "title": title, "url": vurl})

            t0 = time.time()
            try:
                core = core_factory(str(video_out))
                core.process(vurl, num_clips_per_video, add_captions=add_captions, add_hook=add_hook)
                elapsed = time.time() - t0
                clips = self._count_clips(video_out)
                results.append({
                    "index": idx, "title": title, "url": vurl,
                    "status": "ok", "clips": clips, "seconds": round(elapsed, 1),
                    "output_dir": str(video_out),
                })
                self.log(f"  ✅ Done ({clips} clips, {elapsed:.0f}s)")
                self._status({"phase": "video_done", "index": idx, "clips": clips})
            except Exception as e:
                elapsed = time.time() - t0
                results.append({
                    "index": idx, "title": title, "url": vurl,
                    "status": "error", "error": str(e)[:300], "seconds": round(elapsed, 1),
                })
                self.log(f"  ❌ Failed: {e}")
                self._status({"phase": "video_error", "index": idx, "error": str(e)[:200]})

            self._progress(f"Batch {idx}/{total} complete", idx / total)

        # Write manifest
        manifest = {
            "type": "batch",
            "started_at": datetime.fromtimestamp(start_ts).isoformat(),
            "total_videos": total,
            "processed": len(results),
            "succeeded": sum(1 for r in results if r["status"] == "ok"),
            "failed": sum(1 for r in results if r["status"] == "error"),
            "cancelled": self._cancelled(),
            "total_seconds": round(time.time() - start_ts, 1),
            "results": results,
        }
        manifest_path = batch_root / "batch_manifest.json"
        try:
            with open(manifest_path, "w", encoding="utf-8") as f:
                json.dump(manifest, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self.log(f"  ⚠ Could not write manifest: {e}")

        self._status({"phase": "batch_done", "manifest": manifest})
        self.log(f"\n🎉 Batch complete: {manifest['succeeded']}/{total} videos → {batch_root}")
        return manifest

    # ------------------------------------------------------------------
    @staticmethod
    def _count_clips(video_out: Path) -> int:
        """Count produced clip folders (each contains a master.mp4)."""
        if not video_out.exists():
            return 0
        return sum(1 for p in video_out.iterdir() if p.is_dir() and (p / "master.mp4").exists())
