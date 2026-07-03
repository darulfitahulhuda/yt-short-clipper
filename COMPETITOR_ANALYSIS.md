# Perbandingan: YT-Short-Clipper vs Opus Clip / Vizard.ai

Analisis kompetitif berdasarkan eksplorasi codebase aplikasi.

## Tabel Perbandingan

| Fitur | App Anda | Opus Clip | Vizard.ai |
|---|---|---|---|
| **Jalankan offline** | ✅ Desktop lokal | ❌ Cloud only | ❌ Cloud only |
| **Sumber video** | YouTube (yt-dlp) + manual | Upload/local/URL | Upload/URL |
| **AI highlight** | GPT-4/Gemini/Groq (pilih model) | Proprietary | Proprietary |
| **Kontrol prompt AI** | ✅ `SYSTEM_PROMPT.md` editable | ❌ Black box | ❌ Black box |
| **Active speaker tracking** | ✅ MediaPipe lip-sync + audio gating | ❌ | Sebagian |
| **Hook generator (TTS)** | ✅ OpenAI TTS + overlay style | Sebagian | ❌ |
| **Caption styling** | ✅ `.ass` full custom (warna/animasi) | Terbatas preset | Preset |
| **Auto SEO (title/desc/tags)** | ✅ Multi-bahasa ID | ✅ EN-centric | ✅ |
| **Upload multi-platform** | ✅ YT + FB + Repliz (1 tombol) | ❌ Download manual | ❌ |
| **Credit watermark** | ✅ Dinamis per channel | ❌ | ❌ |
| **GPU encoding** | ✅ (NVENC/QSV/VideoToolbox) | N/A | N/A |
| **Biaya recurring** | Hanya API token | $19/bulan+ | $16/bulan+ |
| **Privacy** | Video tidak upload ke server pihak ke-3 | ❌ | ❌ |

## Keunggulan Utama App Anda

1. **Full control** — prompt AI, encoder CRF, style hook/caption, watermark, semua bisa di-tweak (lawan black-box Opus/Vizard)
2. **Multi-bahasa Indonesia** — prompt & SEO dibuat untuk konten ID, tidak US-centric
3. **Upload langsung** — tidak perlu download lalu re-upload manual
4. **Privacy** — processing lokal, video tidak keluar mesin Anda

## Kekurangan vs Kompetitor

1. **Auto B-roll / zoom dinamis** — Opus auto-zoom saat kata kunci muncul, app Anda belum
2. **Auto-emoji/keyword highlight caption** — Opus bold otomatis kata penting
3. **Template caption viral siap pakai** — Vizard punya banyak preset animasi
4. **Multi-video batch processing UI** — Opus bisa proses banyak source sekaligus lebih smooth
5. **Auto score & emoji analytics** — Opus kasih virality score visual + saran

## Roadmap Fitur untuk Kejar Kompetitor

Prioritas berdasarkan dampak vs effort implementasi:

### 1. Auto-zoom on Keyword ⭐ (Prioritas Tertinggi)
- **Cara kerja:** Zoom in otomatis saat kata dari transcript muncul
- **Data tersedia:** Word-level timestamp dari Whisper sudah tersimpan
- **Dampak:** Visual besar, langsung setara Opus
- **Effort:** Sedang

### 2. Caption Keyword Highlight
- **Cara kerja:** Auto-bold/emoji kata penting di caption
- **Dampak:** Engagement naik
- **Effort:** Rendah (modifikasi generator `.ass`)

### 3. B-roll Insertion
- **Cara kerja:** Sisipkan visual saat jeda bicara
- **Dampak:** Reduce dead air
- **Effort:** Tinggi

---

*Dibuat: 2026-07-03*
