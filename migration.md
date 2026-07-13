# File Pipeline: Temp sampai master.mp4

Satu sesi → `output/sessions/<TIMESTAMP>/`:

| Langkah | File | Lokasi |
|---------|------|--------|
| 1. Download | `source.mp4` + `source.<lang>.srt` | `sessions/<ts>/_temp/` |
| 2. Cut (FFmpeg) | `temp_landscape.mp4` | `sessions/<ts>/clips/<clip_ts>-NN/` |
| 3. Portrait (face crop) | `temp_portrait.mp4` | sama |
| 4. Hook (TTS) | `temp_hooked.mp4` (skip jika `export_both_versions`) | sama |
| 5. Captions (Whisper+ASS) | `temp_captioned.mp4` (jika watermark aktif) | sama |
| 6. Watermark | `temp_before_credit.mp4` (jika credit aktif) | sama |
| **7. Final** | **`master.mp4`** | sama |
| 8. Hook (post-pipeline) | **`master_hooked.mp4`** (hanya jika `export_both_versions`) | sama |

Semua file `temp_*` dihapus setelah clip selesai. Hanya `master.mp4` (hasil akhir) dan `data.json` (metadata) yang tersisa per clip.

**Export Both Versions** (`config.json: export_both_versions: true`):
- Pipeline skip hook (step 4), lanjut captions → watermark → credit → `master.mp4`
- Setelah pipeline, hook diterapkan ke `master.mp4` → `master_hooked.mp4`
- Kedua file tersimpan: `master.mp4` (tanpa hook) + `master_hooked.mp4` (dengan hook)
- Whisper transkripsi hanya 1x (tanpa TTS audio)
- Metadata `data.json`: `has_hook_export: true`

**"Master video"** ada dua arti:
- `_temp/source.mp4` → video YouTube **asli** hasil download
- `clips/.../master.mp4` → **output final** per clip (bukan source)
