# Settings UI: 3-Way Comparison — Desktop vs Frontend vs Backend

## Caption Style Settings

### Feature Comparison

| Fitur | Desktop (Tkinter) | Frontend (React) | Backend (FFmpeg) |
|---|---|---|---|
| **Template/Preset** | ✅ 9 template (CapCut, MrBeast, Minimalist, Neon Glow, Pop Bounce, Karaoke Box, Bouncy Box, News, Opus Style) | ✅ 5 template (Custom, MrBeast, CapCut, Minimal, Neon Glow) — ❌ kurang 5: Pop Bounce, Karaoke Box, Bouncy Box, News, Opus Style | ❌ N/A (styling di .ass) |
| **Font Family** | ✅ OptionMenu — "Auto (Bold)", Anton, Montserrat Black | ✅ Dropdown — 15 web fonts (Inter, Arial, Impact, Montserrat, Orbitron, Anton, Bebas Neue, dll) | ⚠️ `.ass` subtitle via `fontname=` |
| **Font Size** | ✅ Persen video height (2%-8%, default 3%) | ✅ Piksel (12-48px) | ✅ `.ass` Fontsize |
| **Text Color** | ✅ `primary_colour` (template) | ✅ Color picker | ✅ `.ass` PrimaryColour |
| **Active Color** | ✅ **Warna BEDA** untuk kata aktif (hijau/kuning/cyan) | ❌ **Satu warna doang** — semua kata sama | ❌ |
| **Per-word Box** | ✅ `active_box_colour` (filled box behind active word) | ❌ **Tidak ada** | ❌ |
| **Chunk Size** | ✅ Slider 1-8 | ✅ Slider 1-8 | ✅ |
| **Timing Offset** | ❌ Tidak ada | ✅ Slider -1.0 to 1.0s | ✅ |
| **Background / Box** | ✅ Outline/shadow default | ✅ Color picker + opacity slider | ✅ `.ass` BackColour |
| **Caption Position** | ❌ Terpaku di bottom | ✅ Click-to-position + X/Y slider | ✅ |
| **Preview** | ✅ Animated Canvas — word cycling | ✅ Animated — chunk cycling, dots indicator | ❌ N/A |
| **Reset Default** | ✅ Button "Reset to Default (Pop Bounce)" | ✅ Button "Reset to Default" (MrBeast) | ❌ N/A |
| **Save button** | ✅ -> messagebox | ✅ -> API `POST /api/settings/save` | ✅ `_write_config()` |

### Field Mapping: Caption Style

| Field | Desktop Config Key | Frontend Save Key | Backend Config Key | Notes |
|---|---|---|---|---|
| Template | `advanced_tools.caption_template.name` | `template` | `caption_style.template` | Desktop di `advanced_tools`, frontend di `caption_style` |
| Font name | `caption_template.font_name` (Auto/Bundled) | `font` (string nama font) | `caption_style.font` | Desktop pake bundled .ttf, frontend CDN |
| Font size | `caption_template.font_size` — % height (0.03) | `font_size` — px (28) | `caption_style.font_size` | **⚠️ Skala beda** — 0.03 height vs 28px |
| Text color | `primary_colour` → `&H00FFFFFF` | `color` → `#ffffff` | `caption_style.color` | ✅ Sama |
| Active color | `active_colour` → `&H00FFFF` | ❌ Tidak ada | ❌ | ❌ Frontend gak support |
| Active box | `active_box_colour` → `&H0000FFFF` | ❌ Tidak ada | ❌ | ❌ Frontend gak support |
| Animation | Built-in per template | `animation` | `caption_style.animation` | Desktop built-in, frontend dropdown |
| Chunk size | `chunk_size` (int) | `chunk_size` (int) | `caption_style.chunk_size` | ✅ Sama |
| Background color | `active_box_colour` (per-word) | `background_color` (global box) | `caption_style.background_color` | Berbeda fungsi |
| Background opacity | ❌ | `background_opacity` | `caption_style.background_opacity` | ✅ Frontend only |
| Timing offset | ❌ | `timing_offset` | `caption_style.timing_offset` | ✅ Frontend only |
| Position X | ❌ | `position_x` (0-1) | `caption_style.position_x` | ✅ Frontend only |
| Position Y | ❌ | `position_y` (0-1) | `caption_style.position_y` | ✅ Frontend only |

---

## Hook Style Settings

### Feature Comparison

| Fitur | Desktop (Tkinter) | Frontend (React) | Backend (Config + FFmpeg) |
|---|---|---|---|
| **Font Family** | ✅ Dropdown all system fonts + `font_path` | ✅ Dropdown 15 web fonts | ⚠️ Stored in config, not used by drawtext |
| **Font Size** | ✅ Slider 0.025-0.10 (ratio of height) | ✅ Slider 14-72 (px) | ✅ `fontsize` in drawtext |
| **Font Color** | ✅ Color picker, default `#FFD700` (gold) | ✅ Color picker, default `#ffffff` (white) | ✅ `fontcolor` in drawtext |
| **Position** | ✅ **Drag langsung di Canvas** — klik teks lalu geser | ✅ **Click-to-position** + X/Y fine-tune slider | ✅ Render request → fallback config |
| **Background Box** | ✅ Toggle + color picker, default `#FFFFFF` | ✅ Toggle + color picker + **opacity slider** | ✅ `box=1` / `box=0` |
| **Background Opacity** | ❌ Tidak ada (full opaque) | ✅ Slider 0-100%, default 55% | ✅ `boxcolor=#hex@alpha` |
| **Corner Radius** | ✅ Slider 0-80px, preview di Canvas | ❌ **Tidak ada** | ❌ drawtext tidak support round rect |
| **Stroke / Outline** | ✅ Toggle + color picker (8-dir offset trick) | ✅ Toggle + color picker | ❌ drawtext tidak support stroke outline |
| **Animation** | ✅ Dropdown — ken_burns+pop, ken_burns, pop, none | ✅ Dropdown — none, fade, slide-up, slide-left, bounce, typewriter | ❌ **Tidak di-render** (stored di config only) |
| **TTS Speed** | ✅ Slider 0.5x - 2.0x, default 1.0x | ✅ Slider 0.25x - 4.0x, default 1.0x | ✅ `_build_tts_kwargs()` → OpenAI `speed=` |
| **Custom Audio Toggle** | ✅ Switch — enable MP3 per-clip | ❌ **Tidak ada** | ❌ Stored di config, tidak dipakai render |
| **Preview** | ✅ Live Canvas — drag, color, stroke realtime | ✅ Static preview — click position + live update | ❌ N/A |
| **Backdrop Blur** | ❌ Tidak ada | ✅ `backdropFilter: blur(4px)` | ❌ N/A |
| **Text Shadow** | ❌ Tidak ada | ✅ `textShadow: 0 2px 12px...` | ❌ drawtext bisa `shadowcolor=` tapi belum dipakai |
| **Reset Default** | ✅ Full reset all fields | ❌ **Tidak ada** | ❌ N/A |
| **Save** | ✅ messagebox + `cfg["hook_style"] = {...}` | ✅ API `POST /api/settings/save` | ✅ `_write_config()` |

### Field Mapping: Hook Style — 3-Way

| Field | Desktop Key | Desktop Value | Frontend Key | Frontend Value | Backend Config Key | Backend Used? | Notes Ketidakcocokan |
|---|---|---|---|---|---|---|---|
| Font name | `font_name` | System font name | `font` | "Inter" | `hook_style.font` | ❌ Not used in FFmpeg | Desktop simpan `font_name` + `font_path`; frontend hanya `font` string |
| Font path | `font_path` | `/path/to/font.ttf` | ❌ | ❌ | `hook_style.font_path` | ❌ | ❌ Frontend tidak support custom font path |
| Font size | `font_size` | **0.054** (ratio) | `font_size` | **42** (px) | `hook_style.font_size` | ✅ drawtext `fontsize=42` | **⚠️ Skala beda!** Desktop = `fraction * video_height`; Frontend = pixel langsung |
| Font color | `font_color` | `"#FFD700"` | `font_color` | `"#ffffff"` | `hook_style.font_color` | ✅ `fontcolor` | **⚠️ Default beda!** Desktop gold `#FFD700`, frontend white `#ffffff` |
| Background enabled | `bg_enabled` | `True` | `bg_enabled` | `True` | `hook_style.bg_enabled` | ✅ `box=1/0` | Sama |
| Background color | `bg_color` | `"#FFFFFF"` | `bg_color` | `"#000000"` | `hook_style.bg_color` | ✅ `boxcolor` | **⚠️ Default beda!** Desktop `white`, frontend `black` |
| Background opacity | ❌ | ❌ | `bg_opacity` | `0.55` | `hook_style.bg_opacity` | ✅ `boxcolor=#hex@alpha` | ✅ Fitur frontend-only |
| Corner radius | `corner_radius` | 0-80px | ❌ | ❌ | `hook_style.corner_radius` | ❌ Tidak dipakai | ❌ Hanya desktop |
| Stroke enabled | `stroke_enabled` | `False` | `stroke_enabled` | `False` | `hook_style.stroke_enabled` | ❌ drawtext tidak support | Sama (both save, backend skip) |
| Stroke color | `stroke_color` | `"#000000"` | `stroke_color` | `"#000000"` | `hook_style.stroke_color` | ❌ drawtext tidak support | Sama |
| Position X | `position_x` | **0.5** (0-1) | `position_x` | **0.5** (0-1) | `hook_style.position_x` | ✅ render fallback | Sama skala ✅ |
| Position Y | `position_y` | **0.333** (0-1) | `position_y` | **0.15** (0-1) | `hook_style.position_y` | ✅ render fallback | **⚠️ Default beda!** Desktop 33%, frontend 15% |
| Animation | `animation` | `"ken_burns+pop"` | `animation` | `"fade"` | `hook_style.animation` | ❌ **Tidak dipakai render** | Backend simpan tapi tidak digunakan dalam FFmpeg |
| TTS Speed | `tts_speed` | 1.0 (0.5-2.0) | `tts_speed` | 1.0 (0.25-4.0) | `hook_style.tts_speed` | ✅ clipper_core `speed=` | Desktop range 0.5-2.0, frontend range 0.25-4.0 |
| Custom audio | `custom_audio_enabled` | `True` | ❌ | ❌ | `hook_style.custom_audio_enabled` | ❌ Tidak dipakai | ❌ Hanya desktop |

### Render Pipeline — Backend `main.py:3112-3161`

| Parameter | Before Change (Hardcode) | After Change (Config-Driven) | Masih Kurang |
|---|---|---|---|
| fontsize | `42` | `hook_style.font_size` (clamp 14-120) | — |
| fontcolor | `white` | `hook_style.font_color` | — |
| box | `box=1` | `hook_style.bg_enabled` | — |
| boxcolor | `black@0.55` | `hook_style.bg_color` + `bg_opacity` | — |
| x position | `(w-text_w)/2` | `(w-text_w) * position_pct/100` | — |
| y position | `h * req.hook_position_y/100` | render request → config fallback | — |
| shadowcolor | ❌ Tidak ada | ❌ Tidak ada | `shadowcolor=` bisa ditambah via config |
| corner radius | ❌ | ❌ | drawtext tidak bisa rounded rect |
| stroke/outline | ❌ | ❌ | drawtext `bordermode=rectangle` saja |
| animation | ❌ | ❌ | Butuh complex multi-step FFmpeg |
| font path | ❌ | ❌ | Butuh `fontfile=` parameter di drawtext |

---

## Ringkasan Gap per Platform

### ✅ Frontend lebih lengkap dari Desktop:
- **Caption timing offset** — slider -1.0 to 1.0s (desktop gak ada)
- **Background opacity** caption & hook (desktop gak ada opacity slider)
- **Caption position** — bisa click-to-position (desktop fixed bottom)
- **Text shadow** + **Backdrop blur** — efek UI-only, gak ke render
- **TTS speed range** — 0.25x - 4.0x vs desktop 0.5x - 2.0x

### ❌ Frontend ketinggalan dari Desktop:
- **Custom font path** — desktop bisa pilih font dari file system
- **Corner radius** slider — desktop bisa atur rounded corners
- **Custom Audio toggle** — desktop bisa enable custom MP3 per-clip
- **Stroke/outline** — desktop render via 8-dir offset trick (frontend simpan tapi backend skip)
- **Animation** — desktop ken_burns + pop ter-render, frontend animation tidak dipakai backend
- **Drag langsung** — desktop drag text box, frontend click-to-position (lebih clunky)
- **Reset Default** — desktop full reset button

### ⚠️ Backend blindspots:
- **Font path** — tidak ada `fontfile=` di drawtext, padahal config bisa simpan path
- **Animation** — disimpan di config tapi tidak di-render via complex filtergraph
- **Stroke** — drawtext `bordermode=rectangle` bukan true stroke outline
- **Corner radius** — drawtext tidak support rounded background rectangle
- **shadowcolor/shadowx/shadowy** — parameter drawtext tersedia tapi belum dipakai

---

## Flow Diagram

```
┌─────────────────────┐     ┌─────────────────────┐
│ CaptionStyleSettings│     │ HookStyleSettings    │
│ (React)             │     │ (React)              │
├─────────────────────┤     ├─────────────────────┤
│ template            │     │ font                 │
│ font                │     │ font_size            │
│ font_size           │     │ font_color           │
│ color               │     │ bg_enabled           │
│ background_color    │     │ bg_color             │
│ background_opacity  │     │ bg_opacity           │
│ animation           │     │ stroke_enabled       │
│ chunk_size          │     │ stroke_color         │
│ timing_offset       │     │ position_x, position_y│
│ position_x, position_y│   │ animation            │
└────────┬────────────┘     │ tts_speed            │
         │                  └────────┬─────────────┘
         │  onSave({...})            │
         └─────────────┬─────────────┘
                       ▼
         ┌─────────────────────────┐
         │  SettingsPage.jsx       │
         │  handleSave(sectionKey, │
         │    sectionData)         │
         └────────┬────────────────┘
                  │ api.saveSettings({ [sectionKey]: data })
                  ▼
         ┌─────────────────────────┐
         │  api.js                 │
         │  POST /api/settings/save│
         │  Body: { settings: {...}}│
         └────────┬────────────────┘
                  │
                  ▼
         ┌─────────────────────────┐
         │  backend/main.py        │
         │  save_settings()        │
         │  _read_config()         │
         │  _strip_api_keys()      │
         │  _merge_config()        │
         │  _write_config()        │
         └────────┬────────────────┘
                  │
                  ▼
         ┌─────────────────────────┐
         │  config.json            │
         │  caption_style: {...}   │
         │  hook_style: {...}      │
         └─────────────────────────┘

              ═══ RENDER TIME ═══

         ┌─────────────────────────┐
         │ VideoStudioEditor.jsx   │
         │ POST /render            │
         │ hook_position_x: 50     │  (0-100 scale)
         │ hook_position_y: 15     │
         └────────┬────────────────┘
                  │
                  ▼
         ┌─────────────────────────┐
         │ _build_trim_render_     │
         │ pipeline()              │
         │                         │
         │ hs = _read_config()     │
         │      .get("hook_style") │
         │                         │
         │ drawtext filter:        │
         │  fontsize=hs.font_size  │
         │  fontcolor=hs.font_color│
         │  box=hs.bg_enabled      │
         │  boxcolor=hs.bg_color   │
         │   @hs.bg_opacity        │
         │  x=(w-text_w)*px/100    │
         │  y=h*py/100             │
         └────────┬────────────────┘
                  │
                  ▼
         ┌─────────────────────────┐
         │  FFmpeg filter graph    │
         │  trim → crop → drawtext │
         │  → captions (ASS/SRT)   │
         └─────────────────────────┘
```

---

## File Locations

| File | Path |
|---|---|
| Desktop caption settings | `pages/settings/caption_style_settings.py` |
| Desktop hook settings | `pages/settings/hook_style_settings.py` |
| Caption templates | `caption_templates.py` |
| Frontend caption settings | `web/src/components/settings/CaptionStyleSettings.jsx` |
| Frontend hook settings | `web/src/components/settings/HookStyleSettings.jsx` |
| Config manager | `config/config_manager.py` |
| Frontend API | `web/src/services/api.js` |
| Backend settings handler | `backend/main.py` lines 806-835 |
| Backend render pipeline | `backend/main.py` lines 2981-3161+ |
| Backend hook_style defaults | `config/config_manager.py` lines 101-131 |
| Backend TTS speed usage | `clipper_core.py` lines 544-556 |
| VideoStudioEditor | `web/src/components/VideoStudioEditor.jsx` |
