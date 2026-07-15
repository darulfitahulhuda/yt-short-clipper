"""
Hashtag Researcher — Auto Hashtag & Trending Research (High-Impact Feature #4)

Generates platform-aware, trending-style hashtags for a clip by blending:

1. A local base set of always-relevant viral/shorts tags.
2. Niche detection from the transcript (podcast, gaming, finance, motivation...).
3. An optional LLM pass that proposes contextual, currently-trending-flavoured
   hashtags based on the clip title / hook / transcript.

Designed to be a drop-in enrichment for the existing SEO metadata flow
(`youtube_uploader.generate_seo_metadata`) and the SEO dialog. Every method is
safe to call without an LLM client — it falls back to heuristics on failure.
"""

from __future__ import annotations

import re
from typing import Any, Callable, List, Optional


# Always-relevant short-form base tags (Indonesian-leaning audience).
_BASE_TAGS = [
    "shorts", "reels", "tiktok", "fyp", "viral", "foryou", "explore",
    "shortsvideo", "trending", "viralvideo",
]

# Niche keyword → tag-set mapping (Indonesian + English triggers).
_NICHE_MAP = {
    "podcast": {
        "triggers": ["podcast", "podcaster", "ngobrol", "curhat", "interview"],
        "tags": ["podcast", "podcaster", "podcastindonesia", "ngobrol", "curhat"],
    },
    "comedy": {
        "triggers": ["lucu", "ngakak", "lawak", "comedy", "lelucon", "lol"],
        "tags": ["lucu", "ngakak", "komedi", "lawak", "comedyclip"],
    },
    "finance": {
        "triggers": ["uang", "investasi", "saham", "crypto", "finansial", "money", "bisnis"],
        "tags": ["finansial", "investasi", "uang", "bisnis", "edukasifinansial"],
    },
    "motivation": {
        "triggers": ["motivasi", "sukses", "bangkit", "semangat", "quotes", "hustle"],
        "tags": ["motivasi", "sukses", "inspirasi", "mindset", "selfimprovement"],
    },
    "gaming": {
        "triggers": ["game", "gaming", "gamer", "mobile legends", "valorant", "stream"],
        "tags": ["gaming", "gamer", "gameplay", "gamingindonesia"],
    },
    "relationship": {
        "triggers": ["pacar", "cinta", "putus", "komitmen", "relationship", "couple"],
        "tags": ["relationship", "cinta", "relasi", "couplegoals"],
    },
    "food": {
        "triggers": ["makan", "kuliner", "resep", "food", "masak", "enak"],
        "tags": ["kuliner", "makanan", "foodie", "resep", "foodporn"],
    },
}

_PLATFORM_REQUIRED = {
    "youtube": ["shorts", "youtube", "youtubeshorts"],
    "tiktok": ["fyp", "foryou", "tiktok"],
    "instagram": ["reels", "reel", "instagram"],
}


def _detect_niches(text: str) -> List[str]:
    lowered = (text or "").lower()
    niches = []
    for niche, cfg in _NICHE_MAP.items():
        for trig in cfg["triggers"]:
            if trig.strip() and trig in lowered:
                niches.append(niche)
                break
    return niches


def _normalise_tag(tag: str) -> str:
    """Lower-case, strip, remove spaces and leading #."""
    tag = tag.strip().lstrip("#").strip()
    # collapse internal whitespace to nothing (multi-word → joined)
    tag = re.sub(r"\s+", "", tag)
    return tag.lower()


class HashtagResearcher:
    """Produce trending, niche-aware hashtags for a clip."""

    def __init__(
        self,
        client: Any = None,
        model: str = "gpt-4.1",
        temperature: float = 0.7,
        log_callback: Optional[Callable[[str], None]] = None,
    ):
        self.client = client
        self.model = model
        self.temperature = temperature
        self.log = log_callback or print

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def research(
        self,
        clip_title: str,
        hook_text: str = "",
        transcript_text: str = "",
        platform: str = "youtube",
        max_tags: int = 12,
        use_ai: bool = True,
    ) -> List[str]:
        """Return a deduplicated, ordered hashtag list (without leading #).

        Pipeline: platform base → niche tags → AI suggestions → global base.
        Always returns at least the platform-required tags.
        """
        platform = (platform or "youtube").lower()
        context = " ".join([clip_title, hook_text, transcript_text])

        tags: List[str] = []

        # 1. Platform-required tags
        tags.extend(_PLATFORM_REQUIRED.get(platform, _PLATFORM_REQUIRED["youtube"]))

        # 2. Niche-detected tags
        for niche in _detect_niches(context):
            tags.extend(_NICHE_MAP[niche]["tags"])

        # 3. AI suggestions (best-effort)
        if use_ai and self.client is not None:
            tags.extend(self._ai_suggestions(clip_title, hook_text, transcript_text, platform))

        # 4. Global viral base (lowest priority)
        tags.extend(_BASE_TAGS)

        # Dedupe preserving order, cap at max_tags
        seen = set()
        ordered = []
        for t in tags:
            nt = _normalise_tag(t)
            if not nt or nt in seen:
                continue
            seen.add(nt)
            ordered.append(nt)
            if len(ordered) >= max_tags:
                break

        self.log(f"  #️⃣ Generated {len(ordered)} hashtags ({platform})")
        return ordered

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _ai_suggestions(
        self,
        clip_title: str,
        hook_text: str,
        transcript_text: str,
        platform: str,
    ) -> List[str]:
        import json

        snippet = (transcript_text or "")[:600]
        prompt = (
            f"Kamu ahli social media growth untuk {platform}. Berdasarkan clip di bawah, "
            f"berikan 8 hashtag yang RELEVAN dan punya potensi trending (campuran broad & niche). "
            f"Hanya kata kunci dengan tanda #. Return HANYA JSON array of string.\n\n"
            f"Judul: {clip_title}\nHook: {hook_text}\nTranskrip: {snippet}"
        )

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=self.temperature,
            )
            raw = response.choices[0].message.content.strip()
            if raw.startswith("```"):
                raw = re.sub(r"```json?\n?", "", raw)
                raw = re.sub(r"```\n?", "", raw)
            suggestions = json.loads(raw)
            if isinstance(suggestions, list):
                return [str(s) for s in suggestions if s]
        except Exception as e:
            self.log(f"  ⚠ Hashtag AI suggestions failed: {e}")
        return []


def enrich_metadata(
    metadata: dict,
    researcher: HashtagResearcher,
    clip_title: str,
    hook_text: str = "",
    transcript_text: str = "",
    platform: str = "youtube",
    max_tags: int = 12,
    use_ai: bool = True,
) -> dict:
    """Replace/augment the `tags` field of an SEO metadata dict in-place.

    Keeps any user-provided tags at the front, then appends researched tags.
    """
    existing = metadata.get("tags") or []
    existing = [_normalise_tag(t) for t in existing if t]

    researched = researcher.research(
        clip_title, hook_text, transcript_text, platform, max_tags, use_ai
    )

    seen = set(existing)
    merged = list(existing)
    for t in researched:
        if t not in seen:
            seen.add(t)
            merged.append(t)
        if len(merged) >= max_tags:
            break

    metadata["tags"] = merged
    return metadata
