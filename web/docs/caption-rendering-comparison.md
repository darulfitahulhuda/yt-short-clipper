# Caption Rendering: Editor Preview vs FFmpeg Output

## Perbandingan Style

| Aspek | Editor (CanvasOverlay) | Render (ASS) | Status |
|---|---|---|---|
| **Render engine** | CSS + HTML Canvas | `libass` subtitle rasterizer | — |
| **Background** | `bg-black/40 backdrop-blur-sm rounded-lg` | `BorderStyle=4` opaque box (`BackColour=&HA0000000`) | ⚠️ Flat box, no blur/rounded |
| **Font mrbeast** | `'Impact', 'Arial Black'` uppercase | `Impact` + `\u` tag | ✅ |
| **Font capcut** | `'Montserrat'` 900 uppercase | `Montserrat` + `\u` tag | ✅ |
| **Font minimal** | `'Inter'` 600 normal | `Inter` normal | ✅ |
| **Font neon** | `'Orbitron'` 700 uppercase | `Orbitron` + `\u` tag | ✅ |
| **Font size** | CSS `text-lg` (~16px) | `Fontsize=50-65` at PlayRes 1080×1920 | ✅ |
| **Text transform** | `textTransform: uppercase` | `\u` inline tag per event | ✅ |
| **Letter spacing** | `0.05em` (mrbeast), `0.15em` (neon) | `Spacing=5` / `Spacing=15` | ✅ |
| **Text shadow** | `textShadow: '0 2px 8px rgba(0,0,0,0.7)'` | `Shadow=8, Outline=2` | ✅ |
| **Warna font** | `#fff` | `PrimaryColour=&H00FFFFFF` | ✅ |
| **Posisi caption** | `bottom-16` (CSS, ~20% dari bawah) | `Alignment=2, MarginV=50` (bottom-center) | ✅ |
| **Posisi hook** | Draggable `hookPosition` (default 50%, 15%) | `x=(w-text_w)/2, y=h*{posY/100}` | ✅ |
| **Data sumber** | `transcriptBlocks` (AI Whisper word-level) | `clip_meta.transcript` (AI word-level, Priority 1) | ✅ |
| **Sumber fallback** | — | `sdata["srt_path"]` (SRT YouTube, Priority 2) | ✅ |
| **Non-overlap** | `useMemo` cari active word | ASS events end≤next.start, skip <0.04s | ✅ |
| **Timing shift** | absolute timestamps | `_shift_srt()` by `-trim_start` | ✅ |
| **Hook text style** | `backdrop-blur-md rounded-xl text-xl font-black` | `drawtext`: fontsize=42, box=1, boxcolor=black@0.55 | ✅ |
| **Font Override** | `fontOverride` (input text) | ❌ Not sent to render | ❌ |

## Yang Tidak Bisa Disamakan

| Fitur | Alasan |
|---|---|
| `backdrop-filter: blur()` | libass only supports flat `BackColour` with alpha |
| `border-radius` / `rounded-*` | libass has no rounded corner equivalent |
| Subpixel anti-aliasing | Browser CSS AA vs libass rasterizer (depends on build) |
| Responsive scaling | ASS is fixed at `PlayRes` resolution |
| Font fallback chain | CSS `font-family: 'X', 'Y', sans-serif` vs single `Fontname` in ASS |

## Style Config (Backend)

```python
style_configs = {
    "mrbeast": ("Impact",  65, -1, 4, "&HA0000000", 5,  "\\u"),
    "capcut":  ("Montserrat", 60, -1, 4, "&HA0000000", 0,  "\\u"),
    "minimal": ("Inter",   50,  0, 1, "&H40000000", 0,  ""),
    "neon":    ("Orbitron",  55, -1, 4, "&HA0000000", 15, "\\u"),
}
# Format: (Fontname, Fontsize, Bold, BorderStyle, BackColour, Spacing, Transform)
```

## Data Pipeline

```
Editor preview:
  Whisper API → word blocks [{start, end, text}]
    → session_data.json → data["transcript"] / highlights[].transcript
    → setTranscriptBlocks() → CanvasOverlay renders via currentTime

FFmpeg render:
  clip_meta.transcript (Priority 1) OR sdata.srt_path (Priority 2)
    → _shift_srt() → shift timestamps by -trim_start
    → _parse_srt_blocks() → build ASS events (clamped non-overlap)
    → ass='{path}' filter in -vf chain
```

## Frame Perbedaan Visual

1. **Background caption**: Editor punya `backdrop-blur` (blur di belakang teks) + `rounded-lg` (sudut melengkung). Hasil render cuma kotak solid transparan — tidak bisa blur atau rounded.

2. **Hook text**: Editor pake `backdrop-blur-md rounded-xl text-xl font-black` dengan posisi dragable. Render pake `drawtext` dengan `box=1:boxcolor=black@0.55` — mirip tapi tanpa blur/rounded.

3. **Font rendering**: Browser pake font system dengan anti-aliasing native. libass rasterizer mungkin beda tipis tergantung build.

## File Locations

| File | Path |
|---|---|
| Editor overlay | `web/src/components/CanvasOverlay.jsx` |
| ASS generator | `backend/main.py` → `_build_trim_render_pipeline()` → STEP C |
| Style config | `style_configs` dict in STEP C |
| Hook drawtext | `backend/main.py` → `drawtext=` in STEP C |
| ASS style format | `[V4+ Styles]` → `BorderStyle, BackColour, Spacing, Alignment` |
| Pan crop filter | `backend/main.py` → `_build_crop_x_filter()` |
| SRT shift | `backend/main.py` → `_shift_srt()` |
