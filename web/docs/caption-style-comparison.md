# Caption Style: Desktop vs Frontend Comparison

## Template System

| Template | Desktop | Frontend |
|---|---|---|
| CapCut (Yellow Highlight) | ✅ chunk=4, bold, white/yellow | ❌ Frontend punya "CapCut" tp beda |
| MrBeast (Big Bold) | ✅ chunk=3, bold, white/neon-green | ✅ Frontend "MrBeast" — match |
| Minimalist (Clean) | ✅ chunk=6, no bold, all white | ✅ Frontend "Minimal" — mirip |
| Neon Glow | ✅ chunk=3, bold, white/cyan | ✅ Frontend "Neon" — match |
| Pop Bounce (TikTok) | ✅ chunk=3, bold, green active | ❌ **Tidak ada** |
| Karaoke Box | ✅ chunk=4, bold, filled box | ❌ **Tidak ada** |
| Bouncy Box | ✅ chunk=3, bold, yellow box | ❌ **Tidak ada** |
| News (Banner) | ✅ chunk=7, no bold, compact | ❌ **Tidak ada** |
| Opus Style (Word Karaoke) | ✅ chunk=1, bundled font, glow | ❌ **Tidak ada** |
| **Custom** | ❌ Manual override | ✅ Frontend punya "Custom" |

## Font Family

| Desktop | Frontend |
|---|---|
| "Auto (Bold)" — pake font bawaan template | ❌ Tidak ada |
| Anton (bundled `.ttf`) | ✅ |
| Montserrat Black (bundled `.ttf`) | ✅ |
| — | Inter ✅ |
| — | Arial ✅ |
| — | Arial Black ✅ |
| — | Helvetica ✅ |
| — | Impact ✅ |
| — | Orbitron ✅ |
| — | Bebas Neue ✅ |
| — | Russo One ✅ |
| — | Poppins ✅ |
| — | Times New Roman, Courier New, Georgia, Verdana ✅ |

> Desktop bundled fonts: Anton, Montserrat Black (`.ttf` files di `_fonts/`)
> Frontend: 15 fonts via Google Fonts CDN

## Font Size

| Aspek | Desktop | Frontend |
|---|---|---|
| **Satuan** | Persen dari video height (default 3% = 0.03) | Piksel (12-48px) |
| **Slider range** | 2%-8% | 12-48px |
| **Di template** | default 3% dari height (≈57px at 1920p) | 22-28px tergantung template |

## Chunk Size (Words per Line)

| Desktop | Frontend |
|---|---|
| Slider **1-8** words per line | Slider **1-8** ✅ match |
| Default per template (3-7) | ✅ Template override |

## Color System

| Aspek | Desktop (ASS color) | Frontend |
|---|---|---|
| **Primary (text)** | `primary_colour= &H00FFFFFF` (white) | ✅ Color picker `#ffffff` |
| **Active (highlight)** | `active_colour= &H00FFFF` (yellow) atau hijau | ❌ **Tidak ada** active color — cuma satu warna |
| **Active box bg** | `active_box_colour= &H0000FFFF` (cyan/yellow box) | ❌ **Tidak ada** per-word box |
| **Background caption** | Outline/shadow dari ASS | ✅ Global bg box color + opacity |

## Values Mapped to Frontend TEMPLATES

```js
TEMPLATES = {
  mrbeast:  { font: 'Impact',   size: 28, chunk: 3 },
  capcut:   { font: 'Montserrat', size: 26, chunk: 4 },
  minimal:  { font: 'Inter',    size: 22, chunk: 5 },
  neon:     { font: 'Orbitron', size: 24, chunk: 3 },
  custom:   { font: 'Inter',    size: 22, chunk: 4 },
}
```

Desktop MrBeast: chunk=3, bold, white/neon-green → Frontend: Impact, 28px, chunk ✅ sama.
Desktop CapCut: chunk=4, bold, white/yellow → Frontend: Montserrat, 26px, chunk ✅ sisanya beda.
Desktop Minimalist: chunk=6, no bold → Frontend: chunk=5, normal ❌ beda chunk.
Desktop Neon: chunk=3, bold, white/cyan → Frontend: Orbitron, 24px, chunk ✅.

## Yang Kurang di Frontend

| Fitur | Desktop | Frontend |
|---|---|---|
| Active word color | ✅ Warna beda (hijau/kuning/cyan) | ❌ Satu warna doang |
| Per-word background box | ✅ `active_box_colour` | ❌ Gak ada |
| Pop Bounce template | ✅ | ❌ |
| Karaoke Box template | ✅ | ❌ |
| Bouncy Box template | ✅ | ❌ |
| News (Banner) template | ✅ | ❌ |
| Opus Style template | ✅ | ❌ |
| Bundled font path (.ttf) | ✅ Anton & Montserrat Black | ❌ Pake CDN |
| Font size sebagai % height | ✅ | ❌ Piksel |

## File Locations

| File | Path |
|---|---|
| Desktop caption styles page | `pages/settings/caption_style_settings.py` |
| Caption templates (source of truth) | `caption_templates.py` |
| Desktop bundled font list | `caption_templates.py` → `BUNDLED_FONTS` |
| Frontend caption settings | `web/src/components/settings/CaptionStyleSettings.jsx` |
| Backend caption config | `backend/main.py` → `RenderClipRequest` |
