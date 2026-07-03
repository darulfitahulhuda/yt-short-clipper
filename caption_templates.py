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
    # pop — modern TikTok/Reels style: bold, active word bounces + turns green
    # ------------------------------------------------------------------
    "pop": {
        "name": "Pop Bounce (TikTok)",
        "description": "Big bold white text, active word bounces up + turns neon green.",
        "fontname": "Arial Black",
        "fontsize": 72,
        "primary_colour": "&H00FFFFFF&",
        "secondary_colour": "&H000000FF&",
        "outline_colour": "&H00000000&",
        "back_colour": "&H99000000&",       # heavier shadow for pop legibility
        "bold": -1,
        "italic": 0,
        "outline": 5,
        "shadow": 3,
        "alignment": 2,
        "margin_v": 470,
        "active_colour": "&H0000FF00&",     # neon green
        "upper_case": True,
        "chunk_size": 3,
        "per_word_event": True,
        "event_tags": "\\be1",              # slight edge blur (crisp anti-alias)
        "pop": True,                        # enable bounce scale on active word
        "pop_scale": 122,                   # active word ends ~22% bigger
        "pop_bounce": 138,                  # overshoot peak
    },

    # ------------------------------------------------------------------
    # neon — glow look: dark box, active word cyan with glow
    # ------------------------------------------------------------------
    "neon": {
        "name": "Neon Glow",
        "description": "White text on soft shadow, active word glows electric cyan.",
        "fontname": "Arial Black",
        "fontsize": 70,
        "primary_colour": "&H00FFFFFF&",
        "secondary_colour": "&H000000FF&",
        "outline_colour": "&H000033FF&",    # dark blue outline
        "back_colour": "&H80000000&",
        "bold": -1,
        "italic": 0,
        "outline": 6,
        "shadow": 4,
        "alignment": 2,
        "margin_v": 460,
        "active_colour": "&H00FFFF00&",     # electric cyan (BGR)
        "active_glow": "&H000099FF&",       # glow outline tint
        "upper_case": True,
        "chunk_size": 3,
        "per_word_event": True,
        "event_tags": "\\be2",              # heavier blur => glow feel
        "pop": True,
        "pop_scale": 120,
        "pop_bounce": 134,
    },

    # ------------------------------------------------------------------
    # bouncy — active word sits in a colored box + bounces
    # ------------------------------------------------------------------
    "bouncy": {
        "name": "Bouncy Box",
        "description": "White text, active word fills a yellow box and pops.",
        "fontname": "Arial Black",
        "fontsize": 68,
        "primary_colour": "&H00FFFFFF&",
        "secondary_colour": "&H00FFFFFF&",
        "outline_colour": "&H00000000&",
        "back_colour": "&H80000000&",
        "bold": -1,
        "italic": 0,
        "outline": 4,
        "shadow": 2,
        "alignment": 2,
        "margin_v": 450,
        "active_colour": "&H00000000&",            # black text inside box
        "upper_case": True,
        "chunk_size": 3,
        "per_word_event": True,
        "event_tags": "",
        "active_box_colour": "&H0000FFFF&",        # yellow box (BGR)
        "pop": True,
        "pop_scale": 118,
        "pop_bounce": 132,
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


def _is_emphasis_word(word: str, keywords: set, number_re) -> bool:
    """True if a caption word is an emphasis/curiosity token worth highlighting."""
    if not word:
        return False
    # Strip leading/trailing punctuation for matching
    core = word.strip(".,!?\"'()[]{}:;-—–…")
    if not core:
        return False
    low = core.lower()
    if low in keywords:
        return True
    # Numeric emphasis ("5juta", "30%", etc.) even when glued to a unit
    return bool(number_re.search(low))


def build_event_text(t: Dict[str, Any], words: List[str], active_idx: int,
                     emphasis_words: Optional[set] = None) -> str:
    """Build the per-chunk ASS dialogue text for a template.

    For per_word_event templates, the active word is recoloured to `active_colour`
    (and optionally boxed for the karaoke/bouncy templates). For chunk-only
    templates the whole chunk is a single event.

    When ``t['pop']`` is true, the active word also gets a bounce scale
    animation (overshoot then settle) via ASS ``\\t`` transform tags so it pops
    in sync with the spoken word — the modern TikTok/Reels look.

    Emphasis highlight: when ``emphasis_words`` is provided, any word in the
    chunk that is an emphasis/curiosity token (keyword or number) is styled
    with the emphasis colour so it stands out even when it isn't the
    currently-spoken active word. This mirrors the Opus Clip "auto keyword
    highlight" effect.
    """
    import re as _re

    upper = t.get("upper_case", True)
    active = t.get("active_colour", "&H00FFFF&")
    extra = t.get("event_tags", "")

    # Emphasis styling config (Content-Quality Feature #2: keyword highlight)
    emph_cfg = t.get("emphasis") or {}
    emph_enabled = emph_cfg.get("enabled", True) and emphasis_words is not None
    emph_colour = emph_cfg.get("colour", "&H0000BFFF&")   # deep orange (BGR)
    emph_bold = emph_cfg.get("bold", True)
    number_re = _re.compile(
        r"\b\d+(?:[.,]\d+)?\s*(?:%|persen|juta|miliar|milyar|ribu|kali|tahun|jam|menit|detik)\b",
        _re.IGNORECASE,
    )

    # Pre-build the bounce transform block for the active word (modern "pop")
    pop_block = ""
    if t.get("pop") and active_idx >= 0:
        peak = int(t.get("pop_bounce", 135))      # overshoot scale %
        settle = int(t.get("pop_scale", 118))      # resting scale %
        glow = t.get("active_glow")
        glow_tag = f"\\3c{glow}" if glow else ""
        pop_block = (
            f"\\fscx100\\fscy100{glow_tag}"
            f"\\t(0,80,\\fscx{peak}\\fscy{peak})"
            f"\\t(80,180,\\fscx{settle}\\fscy{settle})"
        )

    def fmt(w: str) -> str:
        return w.upper() if upper else w

    if not t.get("per_word_event", True):
        # One event per chunk — add a short fade-in for a clean modern feel
        fade = t.get("fade_in", 0)
        fade_tag = f"{{\\fad({int(fade)},0)}}" if fade and active_idx < 0 else ""
        prefix = "{" + extra + "}" if extra else ""
        # Emphasis can still apply on chunk-only templates (bold/colour keywords)
        if emph_enabled:
            parts = []
            for w in words:
                wt = fmt(w)
                if _is_emphasis_word(w, emphasis_words, number_re):
                    tag = "\\b1" if emph_bold else ""
                    parts.append(f"{{{tag}\\c{emph_colour}}}{wt}{{\\r}}")
                else:
                    parts.append(wt)
            return fade_tag + prefix + " ".join(parts)
        return fade_tag + prefix + " ".join(fmt(w) for w in words)

    parts = []
    for k, w in enumerate(words):
        wt = fmt(w)
        is_emph = emph_enabled and _is_emphasis_word(w, emphasis_words, number_re)
        if k == active_idx:
            if t.get("active_box_colour"):
                # Boxed active word (karaoke / bouncy) with optional bounce
                box = t["active_box_colour"]
                parts.append(
                    f"{{{pop_block}\\3c{active}{{\\4c{box}}}\\c{active}}}{wt}"
                    f"{{\\r}}"
                )
            else:
                parts.append(f"{{{pop_block}\\c{active}}}{wt}{{\\r}}")
        elif is_emph:
            # Emphasis keyword that isn't the currently active word:
            # colour it + bold so it pops throughout the chunk.
            tag = "\\b1" if emph_bold else ""
            parts.append(f"{{{tag}\\c{emph_colour}}}{wt}{{\\r}}")
        else:
            parts.append(wt)
    out = "{" + extra + "}" if extra else ""
    return out + " ".join(parts)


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


# ----------------------------------------------------------------------
# Bold system-font detection (Content-Quality: modern captions)
# ----------------------------------------------------------------------
# Heavily-built font families, ordered by "modern/heavy" preference.
# The first one found on the host becomes the caption font so clips look
# consistent and punchy without bundling extra font files.
_BOLD_FONT_PREFERENCE = [
    "Anton",
    "Arial Black",
    "Helvetica Neue Black",
    "Helvetica Neue Bold",
    "Helvetica Bold",
    "SF Pro Display Black",
    "SF Pro Display Heavy",
    "Arial Bold",
    "Impact",
    "Segoe UI Black",
    "Segoe UI Bold",
    "DejaVu Sans Bold",
    "Liberation Sans Bold",
]

# Module-level cache so we only scan once per process.
_resolved_font: Optional[str] = None


def resolve_caption_font() -> str:
    """Return a heavy/bold font family available on this machine.

    Falls back to ``Arial Black`` if nothing better is found (libass will then
    resolve via fontconfig). Cached after the first call.
    """
    global _resolved_font
    if _resolved_font is not None:
        return _resolved_font

    try:
        from utils.font_scanner import scan_system_fonts
        available = {name for name, _ in scan_system_fonts()}
    except Exception:
        available = set()

    # Direct match against the preference list
    for candidate in _BOLD_FONT_PREFERENCE:
        if candidate in available:
            _resolved_font = candidate
            return candidate

    # Soft match: look for a known family token inside any installed name
    for candidate in _BOLD_FONT_PREFERENCE:
        token = candidate.split()[0].lower()  # e.g. "helvetica", "arial"
        for installed in available:
            if installed.lower().startswith(token) and (
                "black" in installed.lower() or "bold" in installed.lower() or "heavy" in installed.lower()
            ):
                _resolved_font = installed
                return installed

    _resolved_font = "Arial Black"
    return _resolved_font


def apply_resolved_font(t: Dict[str, Any]) -> Dict[str, Any]:
    """Return a copy of template ``t`` with its fontname swapped to a detected
    bold system font (best-effort, never raises)."""
    try:
        resolved = resolve_caption_font()
        t = dict(t)
        t["fontname"] = resolved
    except Exception:
        pass
    return t
