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

import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional


# Default word grouping per template (overridable via config).
DEFAULT_CHUNK_SIZE = 4

# ASS canvas resolution used by render_ass_header (kept in sync with it).
PLAY_RES_X = 1080
PLAY_RES_Y = 1920

# Fonts we ship with the app so captions look identical on every machine,
# regardless of what's installed on the host OS (Content-Quality: bundled
# fonts). Maps the ASS Fontname to its file in assets/fonts.
BUNDLED_FONTS = {
    "Anton": "Anton-Regular.ttf",
    "Montserrat Black": "Montserrat-Black.ttf",
}


def _bundle_root() -> Path:
    """Base directory the app is running from (handles PyInstaller onefile)."""
    if hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


def get_fonts_dir() -> str:
    """Absolute path to the bundled assets/fonts directory (for ffmpeg fontsdir)."""
    return str(_bundle_root() / "assets" / "fonts")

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
        "auto_bold_font": False,            # keep genuinely clean/thin, don't force bold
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
        "auto_bold_font": False,            # formal banner look, not a bold pop font
    },

    # ------------------------------------------------------------------
    # opus — Opus Clip-style word karaoke: one word at a time, bundled
    # heavy font, glowing pulse outline and a rounded capsule behind the
    # active word that hugs its width.
    # ------------------------------------------------------------------
    "opus": {
        "name": "Opus Style (Word Karaoke)",
        "description": "One word at a time, bold bundled font, glow pulse, rounded capsule highlight.",
        "fontname": "Anton",
        "fontsize": 88,
        "primary_colour": "&H00FFFFFF&",
        "secondary_colour": "&H000000FF&",
        "outline_colour": "&H00000000&",
        "back_colour": "&H00000000&",
        "bold": -1,
        "italic": 0,
        "outline": 3,
        "shadow": 0,
        "alignment": 2,
        "margin_v": 460,
        "active_colour": "&H00FFFFFF&",     # word stays white; capsule + glow carry the pop
        "upper_case": True,
        "chunk_size": 1,                    # word-by-word (single active word, Opus style)
        "per_word_event": True,
        "auto_bold_font": True,             # always use the bundled heavy font
        "event_tags": "",
        "pop": True,
        "pop_scale": 116,
        "pop_bounce": 130,
        "glow_pulse": True,                 # animated outline/blur pulse
        "active_glow": "&H0037E5FE&",       # warm amber glow tint (BGR)
        "fade_in": 40,
        "fade_out": 60,
        "rounded_box": True,                # draw a capsule behind the word
        "box_colour": "&H0037E5FE&",        # warm amber-yellow capsule (BGR)
        "box_padding_x": 0.42,              # * fontsize
        "box_padding_y": 0.24,              # * fontsize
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
        pulse_tag = ""
        if t.get("glow_pulse"):
            # Animated outline width + blur pulse for a "glowing" feel.
            base_bord = int(t.get("outline", 3))
            peak_bord = base_bord + 3
            pulse_tag = (
                f"\\t(0,100,\\bord{peak_bord}\\blur2)"
                f"\\t(100,260,\\bord{base_bord}\\blur0)"
            )
        pop_block = (
            f"\\fscx100\\fscy100{glow_tag}{pulse_tag}"
            f"\\t(0,80,\\fscx{peak}\\fscy{peak})"
            f"\\t(80,180,\\fscx{settle}\\fscy{settle})"
        )

    # Smooth fade in/out for word-by-word (chunk_size=1) templates so the
    # previous word dissolves instead of hard-cutting ("kotak-kotak" fix).
    fade_tag_word = ""
    if t.get("per_word_event", True) and (t.get("fade_in") or t.get("fade_out")):
        fade_tag_word = f"\\fad({int(t.get('fade_in', 0))},{int(t.get('fade_out', 0))})"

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
                    f"{{{fade_tag_word}{pop_block}\\3c{active}{{\\4c{box}}}\\c{active}}}{wt}"
                    f"{{\\r}}"
                )
            else:
                parts.append(f"{{{fade_tag_word}{pop_block}\\c{active}}}{wt}{{\\r}}")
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
# Rounded capsule background (Content-Quality: "hugging" box behind text)
# ----------------------------------------------------------------------
def box_center_y(t: Dict[str, Any]) -> int:
    """Vertical center point (ASS canvas coords) for the rounded capsule /
    positioned text, derived from the template's bottom margin."""
    return PLAY_RES_Y - int(t.get("margin_v", 450))


def _estimate_word_width(word: str, fontsize: float) -> float:
    """Rough glyph-width estimate for bold condensed display fonts
    (Anton / Montserrat Black are close to this average)."""
    return len(word) * fontsize * 0.62


def _rounded_rect_path(w: float, h: float, r: float) -> str:
    """Return ASS vector-drawing commands for a rounded rectangle spanning
    (0,0) to (w,h) — i.e. anchored at its own top-left corner. Vector
    drawings in libass are placed with \\pos as their top-left regardless of
    \\an, so callers should pair this with \\an7 and offset \\pos by
    (-w/2, -h/2) from the desired visual center."""
    r = max(0, min(r, w / 2, h / 2))

    def n(v: float) -> str:
        return f"{v:.1f}"

    return (
        f"m {n(r)} 0 "
        f"l {n(w - r)} 0 "
        f"b {n(w - r)} 0 {n(w)} 0 {n(w)} {n(r)} "
        f"l {n(w)} {n(h - r)} "
        f"b {n(w)} {n(h - r)} {n(w)} {n(h)} {n(w - r)} {n(h)} "
        f"l {n(r)} {n(h)} "
        f"b {n(r)} {n(h)} 0 {n(h)} 0 {n(h - r)} "
        f"l 0 {n(r)} "
        f"b 0 {n(r)} 0 0 {n(r)} 0"
    )


def text_pos_prefix(t: Dict[str, Any]) -> str:
    """``\\an5\\pos(x,y)`` override tag centering text at the same anchor
    point used by the rounded capsule, so both line up exactly."""
    x = PLAY_RES_X // 2
    y = box_center_y(t)
    return f"\\an5\\pos({x},{y})"


def build_box_event_text(t: Dict[str, Any], word: str) -> Optional[str]:
    """Build the ASS dialogue text for the rounded capsule drawn behind a
    single active word. Returns None if the template doesn't request one.

    Meant to be emitted as its own Dialogue event on a lower Layer than the
    word's text event, both sharing the same Start/End and centered via
    ``\\an5\\pos`` so the capsule "hugs" the word regardless of its length.
    """
    if not t.get("rounded_box"):
        return None
    fontsize = float(t.get("fontsize", 70))
    pad_x = fontsize * float(t.get("box_padding_x", 0.4))
    pad_y = fontsize * float(t.get("box_padding_y", 0.24))
    w = _estimate_word_width(word, fontsize) + pad_x * 2
    h = fontsize + pad_y * 2
    radius = min(h * 0.45, 32)
    path = _rounded_rect_path(w, h, radius)
    colour = t.get("box_colour", "&H00FFFFFF&")
    cx = PLAY_RES_X // 2
    cy = box_center_y(t)
    # Vector drawings anchor at their own top-left regardless of \an, so
    # shift \pos by half the box size to make (cx, cy) the visual center.
    x = cx - w / 2
    y = cy - h / 2
    return f"{{\\an7\\pos({x:.1f},{y:.1f})\\1c{colour}\\bord0\\shad0\\p1}}{path}{{\\p0}}"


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
    """Return a heavy/bold font family available for captions.

    Prefers the fonts bundled in ``assets/fonts`` (guaranteed present
    regardless of host OS) so captions render identically everywhere.
    Falls back to scanning installed system fonts, then to ``Arial Black``
    (libass resolves that via fontconfig). Cached after the first call.
    """
    global _resolved_font
    if _resolved_font is not None:
        return _resolved_font

    # 1) Bundled fonts shipped with the app — always available, no fontconfig
    #    dependency, consistent across Windows/macOS/Linux.
    fonts_dir = get_fonts_dir()
    for name, filename in BUNDLED_FONTS.items():
        if os.path.isfile(os.path.join(fonts_dir, filename)):
            _resolved_font = name
            return name

    # 2) Scan installed system fonts as a fallback (dev checkouts missing assets).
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
    bold font (bundled first, then system), best-effort, never raises.

    Templates that set ``auto_bold_font: False`` (e.g. "minimalist", "news")
    keep their own lighter fontname untouched.
    """
    if not t.get("auto_bold_font", True):
        return dict(t)
    try:
        resolved = resolve_caption_font()
        t = dict(t)
        t["fontname"] = resolved
    except Exception:
        pass
    return t


def apply_font_override(t: Dict[str, Any], font_override: Optional[str]) -> Dict[str, Any]:
    """Return a copy of ``t`` with ``fontname`` forced to ``font_override``.

    Used when the user explicitly picks a font in the Caption Style settings
    (e.g. "Anton" or "Montserrat Black") instead of the per-template default
    or the auto-resolved bold font. Pass ``None``/``"auto"``/``""`` to leave
    the template's fontname untouched.
    """
    if not font_override or font_override.lower() == "auto":
        return t
    t = dict(t)
    t["fontname"] = font_override
    return t
