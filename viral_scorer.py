"""
Viral Scorer — AI Viral Scoring & Ranking (High-Impact Feature #2)

The highlight-finder LLM already returns a `virality_score` (1-10). This module
adds a transparent, deterministic ranking layer on top:

1. `rank_highlights()` — sorts highlights best-first using the AI score plus a
   duration-proximity tie-breaker (clips close to the ideal ~90s rank higher).
2. `heuristic_breakdown()` — a local multi-factor signal breakdown (emotion,
   conflict, curiosity, intensity) so the score is explainable in the UI.
3. `ai_rerank()` — optional second-pass LLM call to re-score clips with a
   normalised 0-100 scale and a one-line rationale.

The module is intentionally side-effect free and self-contained so it can be
unit-tested and reused from both the GUI and headless/batch flows.
"""

from __future__ import annotations

import re
from typing import Callable, List, Dict, Any, Optional


# Signal keyword banks (Indonesian-first, English fallback). Matched case-insensitively.
_EMOTION_WORDS = [
    # Bahasa Indonesia
    "bangkrut", "benci", "cinta", "marah", "menangis", "sedih", "takut", "gila",
    "bodoh", "berhutang", "ditipu", "sakit", "putus", "skandal", "dipukul",
    "pengakuan", "jujur", "malu", "bangga", "kecewa", "frustasi", "stres",
    # English
    "bankrupt", "hate", "love", "angry", "cry", "scared", "crazy", "cheated",
    "scandal", "confession", "ashamed", "disappointed", "broke", "addicted",
]
_CONFLICT_WORDS = [
    "tapi", "beda", "salah", "benar", "debate", "debatt", "perdebatan",
    "ngotot", "bertengkar", "ngambek", "protes", "kritik", "bantah",
    "but", "wrong", "right", "fight", "argue", "disagree",
]
_CURIOSITY_WORDS = [
    "rahasia", "ternyata", "fakta", "nyatanya", "taukah", "percaya", "aneh",
    "unik", "jarang", "wah", "seram", "misteri",
    "secret", "actually", "fact", "weird", "rare", "mystery",
]
_INTENSITY_WORDS = [
    "banget", "parah", "gila", "mati", "anjir", "sialan", "akhirnya",
    "selamanya", "paling", "super", "very", "extreme", "insane", "never",
    "always", "forever", "worst", "best",
]


def _count_matches(text: str, words: List[str]) -> int:
    if not text:
        return 0
    lowered = text.lower()
    total = 0
    for w in words:
        total += len(re.findall(r"\b" + re.escape(w) + r"\b", lowered))
    return total


class ViralScorer:
    """Rank and explain the virality potential of detected highlights."""

    def __init__(
        self,
        ideal_duration: float = 45.0,
        duration_tolerance: float = 15.0,
        log_callback: Optional[Callable[[str], None]] = None,
    ):
        self.ideal_duration = ideal_duration
        self.duration_tolerance = duration_tolerance
        self.log = log_callback or print

    # ------------------------------------------------------------------
    # 1. Ranking (deterministic, no API call)
    # ------------------------------------------------------------------
    def rank_highlights(
        self,
        highlights: List[Dict[str, Any]],
        prefer_high_score: bool = True,
        max_clips: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Sort highlights best-first.

        Primary key: AI virality_score (higher first when `prefer_high_score`).
        Tie-breaker 1: closeness of duration to the ideal target (closer = better).
        Tie-breaker 2: longer duration (more content) — only when below ideal.

        Returns a new sorted list; the originals are annotated with `rank`.
        """
        def sort_key(h: Dict[str, Any]):
            score = float(h.get("virality_score", 5) or 5)
            duration = float(h.get("duration_seconds", 0) or 0)
            ideal = self.ideal_duration
            duration_penalty = abs(duration - ideal) / self.duration_tolerance
            return (
                -score if prefer_high_score else score,
                duration_penalty,
                -duration,  # prefer more content within tolerance band
            )

        ranked = sorted(highlights, key=sort_key)
        if max_clips is not None:
            ranked = ranked[:max_clips]

        for i, h in enumerate(ranked, 1):
            h["rank"] = i

        if ranked:
            top = ranked[0]
            self.log(
                f"  🏆 Ranked {len(ranked)} clips — top: "
                f"{top.get('title', '?')} (score {top.get('virality_score', 0)})"
            )
        return ranked

    # ------------------------------------------------------------------
    # 2. Heuristic signal breakdown (explainable, no API call)
    # ------------------------------------------------------------------
    def heuristic_breakdown(self, highlight: Dict[str, Any]) -> Dict[str, Any]:
        """Compute a 0-100 heuristic viral score from transcript signals.

        Blends the LLM score (weight 60%) with local signals (40%):
        emotion, conflict, curiosity, intensity, punctuation patterns.
        """
        score_ai = float(highlight.get("virality_score", 5) or 5)  # 1-10
        text = " ".join(
            str(highlight.get(k, ""))
            for k in ("hook_text", "description", "title", "transcript_text")
        )

        emotion = _count_matches(text, _EMOTION_WORDS)
        conflict = _count_matches(text, _CONFLICT_WORDS)
        curiosity = _count_matches(text, _CURIOSITY_WORDS)
        intensity = _count_matches(text, _INTENSITY_WORDS)

        exclamations = text.count("!")
        questions = text.count("?")
        # All-caps words (shouting / emphasis)
        caps_words = len(re.findall(r"\b[A-Z]{4,}\b", text))

        # Normalise each signal to ~0-10 then weight
        def clamp(x: float) -> float:
            return max(0.0, min(10.0, x))

        signals = {
            "ai_score": clamp(score_ai),
            "emotion": clamp(emotion * 2.5),
            "conflict": clamp(conflict * 3.0),
            "curiosity": clamp(curiosity * 3.0),
            "intensity": clamp(intensity * 2.0),
            "punctuation": clamp(exclamations * 2 + questions * 1.5 + caps_words),
        }

        # Weighted blend → 0-100
        weights = {
            "ai_score": 0.60,
            "emotion": 0.10,
            "conflict": 0.10,
            "curiosity": 0.08,
            "intensity": 0.07,
            "punctuation": 0.05,
        }
        blended = sum(signals[k] * weights[k] for k in weights)  # 0-10
        score_100 = round(blended * 10, 1)  # 0-100

        # Tier label
        if score_100 >= 75:
            tier = "🔥 Viral"
        elif score_100 >= 55:
            tier = "⚡ Strong"
        elif score_100 >= 35:
            tier = "💫 Moderate"
        else:
            tier = "💤 Weak"

        return {
            "score_100": score_100,
            "tier": tier,
            "signals": {k: round(v, 1) for k, v in signals.items()},
        }

    # ------------------------------------------------------------------
    # 3. Optional AI re-rank (second LLM pass)
    # ------------------------------------------------------------------
    def ai_rerank(
        self,
        highlights: List[Dict[str, Any]],
        client: Any,
        model: str,
        temperature: float = 0.3,
    ) -> List[Dict[str, Any]]:
        """Ask the LLM to re-rank highlights with a normalised 0-100 score.

        On any failure the original list is returned unchanged so callers can
        treat this as a best-effort enhancement.
        """
        import json

        if not highlights or client is None:
            return highlights

        # Build a compact, index-keyed payload to keep tokens low.
        payload = []
        for i, h in enumerate(highlights):
            payload.append({
                "id": i,
                "title": h.get("title", ""),
                "hook_text": h.get("hook_text", ""),
                "description": h.get("description", ""),
            })

        prompt = (
            "Kamu adalah ahli viral short-form. Nilai ulang clip berikut dengan "
            "skor 0-100 berdasarkan potensi viral (emosi, konflik, hook, retensi). "
            "Return HANYA JSON array, sorted dari skor tertinggi ke terendah:\n"
            '[{{"id": 0, "score": 88, "reason": "satu kalimat alasan"}}]\n\n'
            f"Clips:\n{json.dumps(payload, ensure_ascii=False)}"
        )

        try:
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature,
            )
            raw = response.choices[0].message.content.strip()
            if raw.startswith("```"):
                raw = re.sub(r"```json?\n?", "", raw)
                raw = re.sub(r"```\n?", "", raw)
            scored = json.loads(raw)

            # Build lookup id -> {score, reason}
            lookup = {}
            for item in scored:
                try:
                    lookup[int(item["id"])] = item
                except (KeyError, ValueError, TypeError):
                    continue

            # Annotate originals
            order = []
            annotated = []
            for i, h in enumerate(highlights):
                info = lookup.get(i, {})
                h = dict(h)
                if "score" in info:
                    h["viral_score_100"] = float(info["score"])
                if "reason" in info:
                    h["viral_reason"] = str(info["reason"])
                annotated.append(h)

            # Reorder by AI score (fall back to original index)
            scored_ids = []
            for item in sorted(scored, key=lambda x: x.get("score", 0), reverse=True):
                try:
                    scored_ids.append(int(item["id"]))
                except (KeyError, ValueError, TypeError):
                    continue
            remaining = [i for i in range(len(annotated)) if i not in scored_ids]
            final_order = scored_ids + remaining
            reordered = [annotated[i] for i in final_order]

            for rank, h in enumerate(reordered, 1):
                h["rank"] = rank

            self.log("  🤖 AI re-rank complete")
            return reordered
        except Exception as e:
            self.log(f"  ⚠ AI re-rank failed ({e}), keeping heuristic order")
            return highlights


def annotate_all(highlights: List[Dict[str, Any]], scorer: Optional[ViralScorer] = None) -> List[Dict[str, Any]]:
    """Convenience: attach heuristic breakdown to every highlight in-place."""
    scorer = scorer or ViralScorer()
    for h in highlights:
        h["viral_breakdown"] = scorer.heuristic_breakdown(h)
        # Mirror the headline number for easy UI access
        h["viral_score_100"] = h["viral_breakdown"]["score_100"]
        h["viral_tier"] = h["viral_breakdown"]["tier"]
    return highlights
