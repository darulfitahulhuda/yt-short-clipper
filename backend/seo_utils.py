"""
SEO metadata generation for clip titles/descriptions/tags.
Uses OpenAI client directly — no Google dependencies.
"""

import json
import re
from typing import Optional


def generate_seo_metadata(
    client,
    clip_title: str,
    hook_text: str,
    model: str = "gpt-4.1",
    temperature: float = 1.0,
    platform: str = "youtube",
) -> dict:
    """
    Generate SEO-optimized title and description using GPT.

    Args:
        client: OpenAI client
        clip_title: Original clip title
        hook_text: Hook text from the clip
        model: GPT model to use
        platform: "youtube" or "facebook"

    Returns:
        dict with title, description, tags
    """
    if platform == "facebook":
        prompt = f"""Kamu adalah expert Facebook SEO untuk konten Reels.

Berdasarkan informasi clip berikut, buatkan:
1. Title/caption yang engaging dan shareable (max 100 karakter, include emoji)
2. Description dengan hashtags relevan Facebook/Instagram (max 500 karakter)
3. Tags yang relevan (5-10 tags)

Info Clip:
- Judul: {clip_title}
- Hook: {hook_text}

Format response dalam JSON:
{{
    "title": "caption dengan emoji",
    "description": "deskripsi dengan hashtags",
    "tags": ["tag1", "tag2", "tag3"]
}}

PENTING:
- Title/caption harus under 100 karakter
- Gunakan bahasa Indonesia yang natural
- Include trending hashtags seperti #reels #viral #fyp #foryou
- Buat caption yang mengundang interaksi (komentar, share)
- JANGAN gunakan hashtag #shorts (khusus YouTube)
- Tone lebih casual dan komunitas

Return HANYA JSON, tanpa text lain."""
    else:
        prompt = f"""Kamu adalah expert YouTube SEO untuk konten short-form (Shorts/Reels/TikTok).

Berdasarkan informasi clip berikut, buatkan:
1. Title yang catchy dan SEO-friendly (max 100 karakter, include emoji)
2. Description yang engaging dengan hashtags (max 500 karakter)
3. Tags yang relevan (5-10 tags)

Info Clip:
- Judul: {clip_title}
- Hook: {hook_text}

Format response dalam JSON:
{{
    "title": "judul dengan emoji",
    "description": "deskripsi dengan hashtags",
    "tags": ["tag1", "tag2", "tag3"]
}}

PENTING:
- Title harus under 100 karakter
- Gunakan bahasa Indonesia
- Include trending hashtags seperti #shorts #viral #fyp
- Buat yang clickbait tapi tetap relevan
- JANGAN gunakan hashtag #reels (khusus Facebook)

Return HANYA JSON, tanpa text lain."""

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
        )

        result = response.choices[0].message.content.strip()

        # Parse JSON
        if result.startswith("```"):
            result = re.sub(r"```json?\n?", "", result)
            result = re.sub(r"```\n?", "", result)

        metadata = json.loads(result)

        # Normalise tags — LLM may return string or array
        raw_tags = metadata.get("tags", [])
        if isinstance(raw_tags, str):
            raw_tags = [t.strip() for t in raw_tags.replace("#", "").replace(",", " ").split() if t.strip()]
        elif isinstance(raw_tags, list):
            raw_tags = [t.strip().lstrip("#") for t in raw_tags if t]

        # Validate lengths
        metadata["title"] = metadata.get("title", clip_title)[:100]
        metadata["description"] = metadata.get("description", "")[:5000]
        metadata["tags"] = raw_tags[:15]

        return metadata

    except Exception:
        # Fallback to basic metadata
        if platform == "facebook":
            return {
                "title": f"🔥 {clip_title}"[:100],
                "description": f"{hook_text}\n\n#reels #viral #fyp #foryou",
                "tags": ["reels", "viral", "fyp", "foryou", "indonesia"],
            }
        return {
            "title": f"🔥 {clip_title}"[:100],
            "description": f"{hook_text}\n\n#shorts #viral #fyp #podcast",
            "tags": ["shorts", "viral", "fyp", "podcast", "indonesia"],
        }


def generate_seo_enriched(
    client,
    clip_title: str,
    hook_text: str = "",
    transcript_text: str = "",
    model: str = "gpt-4.1",
    temperature: float = 1.0,
    platform: str = "youtube",
    research_tags: bool = True,
    max_tags: int = 12,
    log_callback=None,
) -> dict:
    """Generate SEO metadata + enrich tags via HashtagResearcher.

    Matches desktop auto-SEO pipeline exactly:
      1. Base LLM metadata (title/description/tags) from generate_seo_metadata
      2. Tag enrichment via HashtagResearcher (niche detection + AI trending suggestions)
    """
    metadata = generate_seo_metadata(client, clip_title, hook_text, model, temperature, platform)

    if research_tags:
        try:
            from hashtag_researcher import HashtagResearcher, enrich_metadata

            researcher = HashtagResearcher(
                client=client,
                model=model,
                temperature=temperature,
                log_callback=log_callback or (lambda m: None),
            )
            metadata = enrich_metadata(
                metadata,
                researcher,
                clip_title=clip_title,
                hook_text=hook_text,
                transcript_text=transcript_text,
                platform=platform,
                max_tags=max_tags,
                use_ai=True,
            )
        except Exception:
            pass  # fallback — metadata already has LLM base tags

    return metadata
