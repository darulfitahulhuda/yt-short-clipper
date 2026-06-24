# Roadmap Fitur — YT-Short-Clipper

> Daftar ide fitur untuk pengembangan ke depan. Dikelompokkan berdasarkan dampak & kategori.
> Centang / pindahkan ke kolom "In Progress" saat mulai dikerjakan.

---

## Status Legend

- [ ] Belum dimulai
- [~] In Progress
- [x] Selesai

---

## 🔥 High Impact (Prioritas Utama)

- [x] **Batch / Playlist Processing** — Proses seluruh playlist atau channel sekaligus, antrean dengan estimasi waktu & biaya total. → `batch_processor.py` + tab "Batch" di Advanced Tools
- [x] **AI Viral Scoring & Ranking** — Skor (0-100) tiap highlight berdasarkan potensi viral (emosi, keyword, pacing). Urutkan clip terbaik duluan. → `viral_scorer.py` (terintegrasi di `find_highlights` + UI seleksi)
- [x] **B-Roll & Emoji Auto-Insert** — Overlay emoji otomatis (selalu) + stock Pexels opsional pada keyword. → `broll_injector.py` + tab "B-Roll" di Advanced Tools
- [x] **Auto Hashtag & Trending Research** — Hashtag platform-aware + deteksi niche + saran AI, masuk ke metadata. → `hashtag_researcher.py` (tombol "#️⃣ Trending" di SEO dialog)
- [x] **Multi-Clip Composition** — Gabung beberapa highlight jadi 1 video "best of" dengan transisi. → `clip_composer.py` + tab "Compose" di Advanced Tools

---

## 🎨 Kualitas Konten

- [ ] **Auto-Zoom / Punch-In Effect** — Zoom dinamis pada momen emosi (tepat sebelum punchline) untuk retensi viewer. Deteksi via pitch audio/keyword.
- [ ] **Background Music Layering** — Tambah musik dengan auto-ducking (turun volume saat bicara). Library bebas royalti.
- [ ] **Multiple Caption Templates** — Preset caption (CapCut, MrBeast, minimalist) yang bisa di-save & diterapkan. Saat ini styling fixed.
- [ ] **Auto Silence / Filler Removal** — Potong "uhm", jeda kosong, filler word supaya pacing cepat (ala viral shorts).

---

## 📈 Publishing & Workflow

- [ ] **Scheduler & Auto-Post** — Jadwalkan upload multi-platform dengan interval (mis. 2 clip/hari). Sudah ada uploader, tinggal tambah queue + scheduler.
- [ ] **Analytics Dashboard** — Tarik view/like/share per clip dari YT/TikTok API, bandingkan performa tiap template.
- [ ] **A/B Variant Generator** — Buat 2-3 versi (hook berbeda, caption style berbeda) untuk clip yang sama, lalu bandingkan performa.
- [ ] **Template Preset per Niche** — Profile preset: Podcast, Gaming, Tutorial, News — masing-masing beda prompt, caption style, dan musik.

---

## 🛠️ UX & Productivity

- [ ] **Clip Timeline Editor (Trim Manual)** — Preview & geser start/end highlight di UI sebelum proses, bukan cuma terima hasil AI.
- [ ] **Re-process / Re-style Clip** — Ubah caption/hook/watermark clip yang sudah ada tanpa download ulang (reuse master file).
- [ ] **Local Whisper Fallback** — Opsi Whisper lokal (gratis) selain API, hemat biaya untuk user dengan volume besar. Saat ini API-only.
- [ ] **Project History & Search** — Search/filter clip lama berdasarkan judul, channel, atau tag.

---

## ⚡ Teknis

- [ ] **Multi-Format Export** — Export Square (1:1) untuk Feed IG & Landscape (16:9) sekaligus dari 1 highlight.
- [ ] **Resume / Crash Recovery** — Lanjut proses dari titik terakhir kalau app crash di tengah batch.
- [ ] **Cost Dashboard & Budget Limit** — Track spending API real-time, auto-stop kalau melebihi budget harian.

---

## ✅ Rekomendasi Urutan Pengerjaan

Mulai dari kombinasi yang paling langsung menaikkan output **tanpa** mengubah arsitektur besar:

1. ~~Batch / Playlist Processing~~ ✅
2. ~~Auto Silence / Filler Removal~~ (belum)
3. ~~Multiple Caption Templates~~ (belum)
4. ~~Scheduler & Auto-Post~~ (belum)

> **Update:** High-Impact #1–#5 sudah diimplementasikan sebagai modul modular. Lihat bagian "Implemented High-Impact Features" di bawah.

---

## 🚀 Implemented High-Impact Features (1–5)

Semua dibangun sebagai modul terpisah (non-invasif terhadap `clipper_core.py`) + halaman hub **Advanced Tools** (tombol "🧰 Tools" di header, semua halaman) + config default di `config_manager.py` (key `advanced_tools`).

| # | Fitur | Modul | Entry Point UI |
|---|-------|-------|----------------|
| 1 | Batch / Playlist | `batch_processor.py` | Advanced Tools → 📦 Batch |
| 2 | Viral Scoring & Ranking | `viral_scorer.py` | Otomatis (UI seleksi highlight: badge tier + rank) |
| 3 | B-Roll / Emoji | `broll_injector.py` | Advanced Tools → 🖼️ B-Roll |
| 4 | Hashtag Trending | `hashtag_researcher.py` | SEO Dialog → #️⃣ Trending |
| 5 | Multi-Clip Composition | `clip_composer.py` | Advanced Tools → 🎬 Compose |

---

## 📝 Catatan Teknis (Referensi Implementasi)

- **Core logic**: `clipper_core.py` — `AutoClipperCore` (download → parse_srt → find_highlights → process_clip)
- **GUI pages**: `pages/` (tambah page baru di sini, register di `app.py` `show_page`)
- **Settings**: `pages/settings/` + `config/config_manager.py` + `config.json`
- **Upload**: `youtube_uploader.py`, `tiktok_uploader.py` (basis untuk Scheduler)
- **AI providers**: `pages/settings/ai_providers/` + `components/ai_provider_card.py`
- **Prompt highlight**: `SYSTEM_PROMPT.md` (ubah kalau kualitas highlight turun)
- **Caption style**: hardcoded di `clipper_core.py` (area untuk Caption Templates)
- **Threading**: gunakan `threading.Thread` untuk blocking I/O, jangan block main loop tkinter
