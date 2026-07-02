# 📋 Improvement Roadmap — YT-Short-Clipper

> Dokumen analisis kode & fitur untuk improvement project. Berisi rekomendasi prioritas dengan referensi `file:line` konkret.

---

## 📊 Status Saat Ini (Snapshot)

| Aspek | Status |
|-------|--------|
| **Test coverage** | ❌ 0% — tidak ada test sama sekali |
| **Linter** | ❌ Tidak dikonfigurasi (ruff/black/flake8) |
| **Type checker** | ❌ Tidak dikonfigurasi (mypy/pyright) |
| **Secret management** | ⚠️ Plaintext di `config.json` (sudah `.gitignore` tapi terpapar di disk) |
| **CI/CD** | ❌ Tidak ada |
| **Pre-commit hooks** | ❌ Tidak ada |

### File Terbesar (hotspot refaktor)

| File | Baris | Catatan |
|------|------:|---------|
| `clipper_core.py` | 5.500 | God-class `AutoClipperCore`, ~70 method |
| `pages/settings_page_backup.py` | 2.537 | ❌ **Dead code** (backup, ter-track git) |
| `app.py` | 2.412 | God-class `YTShortClipperApp`, ~95 method |
| `tiktok_uploader.py` | 777 | |
| `pages/status_pages.py` | 761 | |
| `dialogs/repliz_upload.py` | 757 | |
| `pages/settings/hook_style_settings.py` | 612 | |
| `pages/advanced_tools_page.py` | 576 | |
| `utils/gpu_detector.py` | 512 | |

### Method God-function (terpanjang)

| Method | Lokasi | Baris |
|--------|--------|------:|
| `add_hook_with_progress` | `clipper_core.py:4416` | ~398 |
| `process_clip` | `clipper_core.py:2503` | ~314 |
| `_download_video_subprocess` | `clipper_core.py:911` | ~250 |
| `add_hook` | `clipper_core.py:3489` | ~245 |
| `convert_to_portrait_opencv_with_progress` | `clipper_core.py:4024` | ~214 |
| `get_default_prompt` | `clipper_core.py:457` | ~190 |

---

## 🔴 P0 — Keamanan & Hygiene (DARURAT)

### 1. Rotasi semua API key
Ada key live plaintext di lokasi berikut:

| Lokasi | Jenis |
|--------|-------|
| `config.json:13, :30` | Repliz key |
| `config.json:19` | Groq key |
| `config.json:24` | OpenAI key |
| `client_secret.json:8` | Google OAuth client_secret |
| `youtube_credentials.json` | OAuth access + refresh token |

**Aksi:** Rotasi SEMUA key di dashboard masing-masing provider, lalu lanjut ke #2.

### 2. Pindahkan secret ke environment / `.env`
- Skema `.env.example` **sudah ada tapi tidak dipakai**.
- `config.json` sebaiknya hanya simpan preferensi non-sensitif (model, path, opsi).
- Gunakan `python-dotenv` untuk load `.env`.

```python
# Contoh
import os
from dotenv import load_dotenv
load_dotenv()
openai_key = os.getenv("OPENAI_APIKEY")
```

### 3. Tambah secret scanner (gitleaks)
Pasang `pre-commit` hook + gitleaks sebagai safety net:
```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/gitleaks/gitleaks
    rev: v8.18.0
    hooks:
      - id: gitleaks
```

### 4. Hapus dead code
- **Hapus `pages/settings_page_backup.py`** (2.537 baris, ter-track git).
- Hapus `print` debug di `clipper_core.py:2555`.
- Hapus `venv/` (513 MB) — cukup pakai `.venv/` (11 MB).

### 5. Rename modul duplikat
Ada **dua** `credit_editor.py` (root backend + `dialogs/` GUI) → bingung & rawan import shadowing.
- Root: `credit_editor.py` → `credit_renderer.py`
- Dialog: `dialogs/credit_editor.py` → `dialogs/credit_editor_dialog.py`

---

## 🟠 P1 — Refaktor Arsitektur (Nilai Tertinggi)

### 6. Pecah `clipper_core.py` (5.500 baris)
`AutoClipperCore` jadi satu god-class dengan ~70 method. Pecah jadi service cohesive:

```
clipper_core/
├── __init__.py          # AutoClipperCore facade (backward compat)
├── downloader.py        # download_video, parse_srt
├── transcriber.py       # transcribe_full_video, _whisper_transcribe_words_api
├── highlight_finder.py  # find_highlights
├── caption_renderer.py  # add_captions_api, create_ass_subtitle
├── hook_renderer.py     # add_hook, add_hook_with_progress
├── portrait_converter.py# convert_to_portrait_*
└── pipeline.py          # process_clip orchestration
```

### 7. Eliminasi duplikasi `_with_progress` ⭐ (pangkas ~1.000+ baris)
Ada **25 method** dengan suffix `_with_progress` yang merupakan copy-paste dari versi non-progress, hanya beda sisipan `progress_callback(...)`. Contoh:
- `add_hook` (`:3489`) vs `add_hook_with_progress` (`:4416`)
- `add_captions_api` (`:3734`) vs `add_captions_api_with_progress` (`:4814`)
- `convert_to_portrait_*` vs 3 variant `*_with_progress`

**Solusi:** Setiap method terima `progress_callback: Optional[Callable] = None`, hapus semua varian `_with_progress`.

### 8. Ekstrak `utils/ffmpeg_helpers.py`
Helper berikut di-copy-paste di `clip_composer`, `broll_injector`, `bg_music`, `credit_editor`:
- `_escape_text` / `_escape_drawtext`
- `_probe_duration`
- `_run(cmd, label)` (wrapper subprocess)

**Catatan:** Versi escape di `credit_editor.py:165` sedikit beda dari yang lain — perlu disamakan.

### 9. Pecah `process_clip` (314 baris) jadi pipeline
Sekarang: satu method dengan nested closure (`clip_progress` di `:2541`) + konstruksi FFmpeg inline. Susun ulang jadi `ClipPipeline` dengan step terpisah + progress aggregator.

### 10. Dependency Injection untuk OpenAI client
Sekarang 3 client dibuat inline di `__init__` (`clipper_core.py:117-159`):
```python
self.client = OpenAI(api_key=...)
self.client2 = ...  # Groq/Repliz
```
**Solusi:** Inject via constructor → mudah di-mock saat testing.

### 11. Perbaiki `config_manager.load()` (side-effect tersembunyi)
- `config/config_manager.py:62,67` mutasi + save config saat "load" (mengejutkan).
- Import `AutoClipperCore` saat runtime untuk default prompt (`:30`) → circular risk.
- `open()` tanpa `encoding=`.

**Solusi:** Pisahkan `load()` (murni baca) dari `migrate()` + `save()`. Pakai schema versi.

### 12. Ganti `utils/logger.py` custom → stdlib `logging`
Sekarang membajak `sys.stderr` global (`logger.py:33`) + menelan error silently (`except: pass` di `:52,91`).
**Solusi:** `logging` + `RotatingFileHandler`.

---

## 🟠 P1 — Tooling & Testing

### 13. Tambah tests (mulai dari modul pure)
Target test pertama (mudah, no mocking):
- `viral_scorer.py` (side-effect free)
- `caption_templates.py` (data-driven)
- `hashtag_researcher.py`
- `utils/helpers.extract_video_id`
- `batch_processor.estimate` / `_count_clips`

Dengan mocking FFmpeg:
- `clip_composer`, `bg_music`, `credit_editor`

### 14. Setup `pyproject.toml` + tooling dev
```toml
[tool.ruff]
line-length = 100
target-version = "py310"

[tool.ruff.lint]
select = ["E", "F", "W", "I", "B", "UP", "SIM"]

[tool.mypy]
python_version = "3.10"
ignore_missing_imports = true

[tool.pytest.ini_options]
testpaths = ["tests"]
```

Buat `requirements-dev.txt`:
```
ruff>=0.5.0
mypy>=1.10
pytest>=8.0
pytest-cov>=5.0
pre-commit>=3.7
```

---

## 🟡 P2 — Robustness & Bug Fix

| # | Bug/Lokasi | Deskripsi |
|---|-----------|-----------|
| 15 | `broll_injector.py:424` | Dead-code: `creationflags=0 if self._is_windows() else 0` (kedua cabang `0`) |
| 16 | `utils/helpers.py:144` | Type hint bohong: `-> str` padahal return `None` → `Optional[str]` |
| 17 | Project-wide (51 lokasi) | Bare `except:` tanpa log spesifik (core, `webview_app.py:37,78,114`, `dependency_manager.py:30`) |
| 18 | `youtube_uploader.py:89` vs `tiktok_uploader.py:85` | Kolisi port OAuth: keduanya bind `localhost:8080` |
| 19 | `bg_music.py:159` | Param `duration` tidak dipakai padahal docstring bilang "looping if shorter than duration" |
| 20 | `youtube_uploader.py:36-37` | File path hardcoded (`CLIENT_SECRET_FILE`, `CREDENTIALS_FILE`) → inject via constructor |
| 21 | `requirements.txt` | Semua dep `>=` unpinned → pakai `~=` atau lockfile untuk reproducibility |
| 22 | `webview_app.py:96` | Tidak ada URL validation di `start_processing` |
| 23 | `tiktok_uploader.py:42` | Header "TROUBLESHOOTING:" duplikat di docstring |
| 24 | `clipper_core.py:3047,3091,4136,4328` | 4 bare `except:` + 7 `except Exception:` generic (kehilangan traceback) |

---

## 🟢 P3 — Fitur Baru (dari ROADMAP, risiko rendah dulu)

### 25. Auto Silence/Filler Removal
Cocok jadi step post-`cut` di pipeline. Pakai VAD (Voice Activity Detection) atau Whisper word-timestamp untuk deteksi gap.

### 26. Auto-Zoom / Punch-In
Zoom in otomatis saat momen emosi (tertawa, nada tinggi). Bisa pakai keyword dari `viral_scorer` + audio analysis.

### 27. Local Whisper Fallback
Kurangi biaya API: jika budget habis / offline, transcribe pakai `whisper` lokal (`faster-whisper` atau `whisper.cpp`). Sudah ada demand di ROADMAP.

### 28. Cost/Budget Dashboard
Track token usage (sudah ada di `app.py` state) → tampilkan estimasi biaya per klip/sesi. Set budget limit.

### 29. Scheduler & Auto-Post
Uploader (YT + TikTok) sudah ada → tinggal tambah queue/scheduler. Pakai `APScheduler` atau cron-like.

### 30. Resume / Crash Recovery untuk Batch
`batch_processor` sudah tulis manifest → extend untuk resume dari checkpoint saat crash.

### 31. Re-style Clip tanpa Reprocess
Modul post-tools (`credit_editor`, `broll_injector`, `bg_music`) sudah modular. Buat hub di Results page untuk re-render clip dari `master.mp4` tanpa reprocess dari awal — hemat waktu & biaya API.

### 32. Clip Timeline Editor
Trim manual sebelum processing. Bisa pakai komponen slider/timeline sederhana.

### 33. Search/History Sesi
Search/filter past session (sudah ada `session_browser_page` → enhance dengan search & filter).

---

## 🎯 Saran Urutan Eksekusi

```
FASE 1 — Stabilisasi (1-2 hari)
  ├── P0-1: Rotasi semua API key
  ├── P0-2: Migrasi secret ke .env
  ├── P0-4: Hapus settings_page_backup.py + debug print
  └── P1-14: Setup pyproject.toml + ruff + pytest

FASE 2 — Fondasi Test (2-3 hari)
  ├── P1-13: Test untuk viral_scorer, caption_templates, helpers
  └── P1-15: Pre-commit + gitleaks

FASE 3 — Refaktor Besar (3-5 hari)
  ├── P1-7:  Eliminasi _with_progress duplication (pangkas ~1.000 baris)
  ├── P1-8:  utils/ffmpeg_helpers.py
  ├── P1-6:  Pecah clipper_core.py jadi service
  ├── P1-10: DI OpenAI client
  └── P2-15..24: Bug fix selama refaktor

FASE 4 — Fitur Baru (per prioritas ROADMAP)
  ├── P3-25: Auto silence removal
  ├── P3-27: Local Whisper fallback
  ├── P3-28: Cost dashboard
  ├── P3-29: Scheduler auto-post
  └── P3-31: Re-style hub
```

---

## 📈 Metrik Keberhasilan

- [ ] `clipper_core.py` < 2.000 baris (dari 5.500)
- [ ] Test coverage > 40% untuk modul pure
- [ ] 0 bare `except:` di codebase
- [ ] 0 secret plaintext di `config.json`
- [ ] `ruff check` lulus tanpa warning
- [ ] `mypy` lulus untuk core logic
- [ ] CI pipeline (GitHub Actions) green

---

*Diperbarui: 2026-06-29*
