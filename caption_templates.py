"""
Caption Templates — Content-Quality Feature #8

Replaces the hardcoded CapCut ASS style in `clipper_core.create_ass_subtitle_capcut`
with a selectable preset system. Each preset defines the full ASS `[V4+ Styles]`
line plus optional per-event override tags (e.g. karaoke box, scale animation).

The core reads the selected template name from `config.advanced_tools.caption_template`
and falls back to the original "capcut" preset, so existing behaviour is preserved.

ASS colour format note: colours are in BGR hex as &HAABBGGRR& where AA is alpha
(00=opaque). e.g. yellow = &H00FFFF&, white = &H00FFFFFF&, black = &H00000000&.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional


# Default word grouping per template (overridable via config).
DEFAULT_CHUNK_SIZE = 4

CAPTION_TEMPLATES: Dict[str, Dict[str, Any]] = {
    # ------------------------------------------------------------------
    # capcut — the original style (backward compatible default)
    # ------------------------------------------------------------------
    "capcut": {
        "name": "CapCut (Yellow Highlight)",
        "description": "White text, yellow active word, thick black outline + shadow.",
        "fontname": "Arial Black",
        "fontsize": 65,
        "primary_colour": "&H00FFFFFF&",   # white
        "secondary_colour": "&H000000FF&",
        "outline_colour": "&H00000000&",   # black outline
        "back_colour": "&H80000000&",      # semi-transparent black shadow
        "bold": -1,
        "italic": 0,
        "outline": 4,
        "shadow": 2,
        "alignment": 2,                    # bottom-center
        "margin_v": 400,
        "active_colour": "&H00FFFF&",      # yellow highlight
        "upper_case": True,
        "chunk_size": 4,
        "per_word_event": True,            # word-by-word events for highlight
        "event_tags": "",                  # extra tags prepended to each line
    },

    # ------------------------------------------------------------------
    # mrbeast — huge bold, green/white, punchy
    # ------------------------------------------------------------------
    "mrbeast": {
        "name": "MrBeast (Big Bold)",
        "description": "Oversized bold white text, neon-green active word, heavy outline.",
        "fontname": "Arial Black",
        "fontsize": 78,
        "primary_colour": "&H00FFFFFF&",
        "secondary_colour": "&H000000FF&",
        "outline_colour": "&H00000000&",
        "back_colour": "&H80000000&",
        "bold": -1,
        "italic": 0,
        "outline": 6,
        "shadow": 3,
        "alignment": 2,
        "margin_v": 500,
        "active_colour": "&H0000FF00&",    # neon green
        "upper_case": True,
        "chunk_size": 3,
        "per_word_event": True,
        "event_tags": "",
    },

    # ------------------------------------------------------------------
    # minimalist — clean, no highlight, thin outline
    # ------------------------------------------------------------------
    "minimalist": {
        "name": "Minimalist (Clean)",
        "description": "Smaller clean text, thin outline, no word highlight.",
        "fontname": "Helvetica",
        "fontsize": 52,
        "primary_colour": "&H00FFFFFF&",
        "secondary_colour": "&H000000FF&",
        "outline_colour": "&H00000000&",
        "back_colour": "&H80000000&",
        "bold": 0,
        "italic": 0,
        "outline": 2,
        "shadow": 1,
        "alignment": 2,
        "margin_v": 300,
        "active_colour": "&H00FFFFFF&",    # no contrast highlight
        "upper_case": False,
        "chunk_size": 6,
        "per_word_event": False,           # one event per chunk
        "event_tags": "",
    },

    # ------------------------------------------------------------------
    # karaoke — colored box behind active word
    # ------------------------------------------------------------------
    "karaoke": {
        "name": "Karaoke Box",
        "description": "White text with a filled box behind the active word.",
        "fontname": "Arial Black",
        "fontsize": 64,
        "primary_colour": "&H00FFFFFF&",
        "secondary_colour": "&H00FFFFFF&",
        "outline_colour": "&H00000000&",
        "back_colour": "&H80000000&",
        "bold": -1,
        "italic": 0,
        "outline": 3,
        "shadow": 1,
        "alignment": 2,
        "margin_v": 380,
        "active_colour": "&H00000000&",            # black text inside box
        "upper_case": True,
        "chunk_size": 4,
        "per_word_event": True,
        # Per-event: inactive words normal, active word gets a yellow box + black text
        "event_tags": "",
        "active_box_colour": "&H0000FFFF&",        # yellow box (BGR)
    },

    # ------------------------------------------------------------------
    # news — lower-third banner style, smaller, formal
    # ------------------------------------------------------------------
    "news": {
        "name": "News (Banner)",
        "description": "Compact, formal captions suited for talking-head clips.",
        "fontname": "Arial",
        "fontsize": 48,
        "primary_colour": "&H00FFFFFF&",
        "secondary_colour": "&H000000FF&",
        "outline_colour": "&H00333333&",
        "back_colour": "&H80000000&",
        "bold": 0,
        "italic": 0,
        "outline": 2,
        "shadow": 1,
        "alignment": 2,
        "margin_v": 220,
        "active_colour": "&H0000FFFF&",
        "upper_case": False,
        "chunk_size": 7,
        "per_word_event": False,
        "event_tags": "",
    },
}


def get_template(name: Optional[str]) -> Dict[str, Any]:
    """Return a template dict by name, falling back to 'capcut'."""
    if name and name in CAPTION_TEMPLATES:
        return CAPTION_TEMPLATES[name]
    return CAPTION_TEMPLATES["capcut"]


def template_choices() -> List[tuple]:
    """List of (key, display_name) for UI dropdowns."""
    return [(k, v["name"]) for k, v in CAPTION_TEMPLATES.items()]


def build_style_line(t: Dict[str, Any]) -> str:
    """Build the ASS Style line for a template.

    Format fields:
      Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour,
      BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing,
      Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
    """
    return (
        f"Style: Default,{t['fontname']},{t['fontsize']},"
        f"{t['primary_colour']},{t['secondary_colour']},{t['outline_colour']},{t['back_colour']},"
        f"{t['bold']},{t['italic']},0,0,100,100,0,0,1,"
        f"{t['outline']},{t['shadow']},{t['alignment']},50,50,{t['margin_v']},1"
    )


def build_event_text(t: Dict[str, Any], words: List[str], active_idx: int) -> str:
    """Build the per-chunk ASS dialogue text for a template.

    For per_word_event templates, the active word is recoloured to `active_colour`
    (and optionally boxed for the karaoke template). For chunk-only templates the
    whole chunk is a single event.
    """
    upper = t.get("upper_case", True)
    active = t.get("active_colour", "&H00FFFF&")
    extra = t.get("event_tags", "")

    def fmt(w: str) -> str:
        return w.upper() if upper else w

    if not t.get("per_word_event", True):
        return extra + " ".join(fmt(w) for w in words)

    parts = []
    for k, w in enumerate(words):
        wt = fmt(w)
        if k == active_idx:
            if t.get("active_box_colour"):
                # Karaoke box: 4-colour box around active word
                box = t["active_box_colour"]
                parts.append(
                    f"{{\\3c{active}{{\\4c{box}}}\\c{active}}}{wt}{{\\c{t['primary_colour']}\\3c{t['outline_colour']}\\4c{t['back_colour']}}}"
                )
            else:
                parts.append(f"{{\\c{active}}}{wt}{{\\c{t['primary_colour']}}}")
        else:
            parts.append(wt)
    return extra + " ".join(parts)


def render_ass_header(t: Dict[str, Any], title: str = "Auto-generated captions") -> str:
    """Render the full ASS header (Script Info + V4+ Styles) for a template."""
    style = build_style_line(t)
    return f"""[Script Info]
Title: {title}
ScriptType: v4.00+
WrapStyle: 0
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{style}

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def get_chunk_size(t: Dict[str, Any], config_override: Optional[int] = None) -> int:
    """Resolve effective chunk size (config override > template default > module default)."""
    if config_override and config_override > 0:
        return config_override
    return int(t.get("chunk_size", DEFAULT_CHUNK_SIZE))
