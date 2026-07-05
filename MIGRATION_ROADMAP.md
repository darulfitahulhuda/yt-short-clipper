# Migration Roadmap — Desktop → Web

Status migrasi YT Short Clipper dari Python (CustomTkinter) ke React + FastAPI.

---

## 📊 Ringkasan Progress

| Bagian | Progress | Detail |
|--------|----------|--------|
| Frontend UI Components | ~90% | 10 halaman, sebagian masih placeholder |
| Backend Endpoints | ~15% | 5 dari ~30 endpoint jadi |
| Frontend ↔ Backend Wiring | ~10% | 10 wiring gap |
| Social Upload Integration | 0% | YouTube, FB, Repliz, TikTok |
| Post-Processing | 0% | SEO, Hook, Credit, B-roll, Music |

---

## ✅ Yang Sudah Selesai

### Frontend (React + Vite + Tailwind)

- [x] DashboardPage (`/`) — form URL, subtitle, clip count, cookies, preview
- [x] HighlightSelectionPage (`/select-highlights`) — card list, toggle, virality score
- [x] SettingsPage (`/settings`) — sidebar layout, 6 sub-component
- [x] SettingsPage → `settings/AIApiSettings.jsx` — 3 provider card + 4 nested tab
- [x] SettingsPage → `settings/PerformanceSettings.jsx` — GPU detection + toggle
- [x] SettingsPage → `settings/OutputSettings.jsx` — folder + face tracking radio
- [x] SettingsPage → `settings/WatermarkSettings.jsx` — toggle + slider + 9:16 preview
- [x] SettingsPage → `settings/SocialApiSettings.jsx` — Repliz API keys
- [x] SettingsPage → `settings/AboutSettings.jsx` — info + social links
- [x] ManualClipPage (`/manual-clip`) — dynamic clip rows + enhancements toggle
- [x] ProcessingPage (`/processing`) — step cards + polling + cancel
- [x] ResultsPage (`/results`) — clip cards + action buttons
- [x] SessionBrowserPage (`/session-browser`) — video list + refresh
- [x] ContactPage (`/contact`) — form + validation + submit
- [x] StatusPage (`/status`) — placeholder
- [x] AdvancedToolsPage (`/advanced-tools`) — placeholder
- [x] Routing (`react-router-dom`) — 10 routes
- [x] API service layer (`src/services/api.js`) — axios client + 7 methods

### Backend (FastAPI)

- [x] `GET /api/health` — health check
- [x] `POST /api/process-manual` — trigger manual clip processing
- [x] `POST /api/process-ai` — trigger full AI pipeline
- [x] `GET /api/status/{task_id}` — poll progress
- [x] `POST /api/cancel/{task_id}` — cancel running task
- [x] Lazy import AutoClipperCore (server start tanpa cv2)
- [x] In-memory task store + threading.Lock
- [x] CORS middleware

---

## 🔴 Backend — Endpoint Yang Masih Harus Dibuat

### Prioritas 1 — Wajib (Frontend sudah panggil, bakal 404)

| # | Endpoint | Method | Fungsi | Sumber Python |
|---|----------|--------|--------|---------------|
| 1 | `/api/settings` | GET | Ambil config.json | `webview_app.py` WebAPI |
| 2 | `/api/settings/save` | POST | Simpan config ke config.json | `webview_app.py` WebAPI |
| 3 | `/api/videos` | GET | List semua clip di output | `browse_page.py` |
| 4 | `/api/cookies/upload` | POST | Upload cookies.txt | `app.py` |
| 5 | `/api/cookies/status` | GET | Cek cookies ada/valid | `app.py` |
| 6 | `/api/subtitles` | GET | List bahasa subtitle | `clipper_core.py` `get_available_subtitles()` |
| 7 | `/api/gpu/detect` | GET | Deteksi GPU + encoder | `utils/gpu_detector.py` |
| 8 | `/api/validate-api` | POST | Test API key valid? | `webview_app.py` |
| 9 | `/api/models` | GET | List model tersedia | `webview_app.py` |
| 10 | `/api/token-usage/{task_id}` | GET | Token usage per-model | `app.py` |

### Prioritas 2 — Social Upload

| # | Endpoint | Method | Fungsi | Sumber Python |
|---|----------|--------|--------|---------------|
| 11 | `/api/upload/youtube` | POST | Upload ke YouTube (OAuth) | `youtube_uploader.py` |
| 12 | `/api/upload/youtube/batch` | POST | Batch upload | `dialogs/batch_youtube_upload` |
| 13 | `/api/upload/facebook` | POST | Upload FB Reels | `facebook_uploader.py` |
| 14 | `/api/upload/repliz` | POST | Multi-platform via Repliz | `dialogs/repliz_upload` |
| 15 | `/api/youtube/connect` | POST | OAuth connect YouTube | `youtube_uploader.py` |
| 16 | `/api/youtube/status` | GET | Status koneksi YouTube | `youtube_uploader.py` |
| 17 | `/api/facebook/status` | GET | Status koneksi FB | `facebook_uploader.py` |

### Prioritas 3 — Post-Processing

| # | Endpoint | Method | Fungsi | Sumber Python |
|---|----------|--------|--------|---------------|
| 18 | `/api/highlights/find` | POST | Download subtitle → AI highlight | `clipper_core.py` |
| 19 | `/api/highlights/process-selected` | POST | Process highlight terpilih | `app.py` |
| 20 | `/api/seo` | POST | Generate SEO metadata | `dialogs/seo_metadata` |
| 21 | `/api/seo/batch` | POST | SEO untuk semua clip | `dialogs/seo_metadata` |
| 22 | `/api/hook/add` | POST | Tambah/regenerate TTS hook | `clipper_core.py` |
| 23 | `/api/hook/custom-audio` | POST | Hook pakai MP3 custom | `clipper_core.py` |
| 24 | `/api/credit/edit` | POST | Edit outro credit | `credit_editor.py` |
| 25 | `/api/contact` | POST | Submit form kontak | `contact_page.py` |

### Prioritas 4 — Advanced Tools

| # | Endpoint | Method | Fungsi | Sumber Python |
|---|----------|--------|--------|---------------|
| 26 | `/api/batch/process` | POST | Process banyak URL | `batch_processor.py` |
| 27 | `/api/broll/inject` | POST | Inject B-roll overlay | `broll_injector.py` |
| 28 | `/api/music/mix` | POST | Mix background music | `bg_music.py` |
| 29 | `/api/compose` | POST | Merge clips jadi compilation | `clip_composer.py` |
| 30 | `/api/hashtag/research` | POST | Research hashtag trending | `hashtag_researcher.py` |

---

## 🟠 Frontend — Wiring Yang Belum Connect ke Backend

| # | Halaman | Masalah | Solusi |
|---|---------|---------|--------|
| 1 | DashboardPage | "Find Highlights" langsung navigasi | Panggil `api.processAI()` → navigate ke `/processing` dengan `taskId` |
| 2 | DashboardPage | Subtitle dropdown statis | Fetch dari `/api/subtitles` |
| 3 | DashboardPage | Tombol cookies "Upload" dummy | Connect ke `/api/cookies/upload` |
| 4 | ManualClipPage | Tombol "Process" cuma `alert()` | Panggil `api.processManual()` → navigate `/processing` |
| 5 | HighlightSelectionPage | "Process Selected" cuma alert | Panggil `/api/highlights/process-selected` |
| 6 | ProcessingPage | Tidak terima `taskId` dari navigasi | Pass `taskId` via `location.state` |
| 7 | SettingsPage | `api.getSettings()` bakal 404 | Setelah backend endpoint jadi, test end-to-end |
| 8 | SessionBrowserPage | `api.getVideos()` bakal 404 | Setelah `/api/videos` jadi |
| 9 | ResultsPage | Semua tombol (Play/Upload/SEO/Hook) dummy | Connect ke masing-masing endpoint |
| 10 | StatusPage | Masih placeholder | Tampilkan API health + dependency check |

---

## ⚪ Frontend — Halaman Masih Placeholder

| # | Halaman | Yang Perlu Dibangun |
|---|---------|---------------------|
| 1 | AdvancedToolsPage | UI B-roll inject, bg music mix, auto-zoom, silence removal |
| 2 | StatusPage | API status, library check (ffmpeg/yt-dlp), GPU info |

---

## 🗂️ Struktur File Saat Ini

```
yt-short-clipper/
├── backend/
│   ├── main.py                    # FastAPI server (5 endpoint)
│   └── requirements.txt
├── web/
│   ├── src/
│   │   ├── components/
│   │   │   ├── settings/
│   │   │   │   ├── shared.jsx
│   │   │   │   ├── AIApiSettings.jsx
│   │   │   │   ├── PerformanceSettings.jsx
│   │   │   │   ├── OutputSettings.jsx
│   │   │   │   ├── WatermarkSettings.jsx
│   │   │   │   ├── SocialApiSettings.jsx
│   │   │   │   └── AboutSettings.jsx
│   │   │   ├── DashboardPage.jsx
│   │   │   ├── HighlightSelectionPage.jsx
│   │   │   ├── SettingsPage.jsx
│   │   │   ├── ManualClipPage.jsx
│   │   │   ├── ProcessingPage.jsx
│   │   │   ├── ResultsPage.jsx
│   │   │   ├── SessionBrowserPage.jsx
│   │   │   ├── ContactPage.jsx
│   │   │   ├── StatusPage.jsx
│   │   │   └── AdvancedToolsPage.jsx
│   │   ├── services/
│   │   │   └── api.js              # axios client (7 method)
│   │   ├── App.jsx                 # router
│   │   └── main.jsx
│   ├── package.json
│   └── vite.config.js
├── clipper_core.py                 # Core logic (belum full ported)
├── youtube_uploader.py             # Belum di-port
├── facebook_uploader.py            # Belum di-port
├── batch_processor.py              # Belum di-port
└── ... (file Python lainnya)
```

---

## 🚀 Urutan Pengerjaan Rekomendasi

### Sprint 1 — Core Flow End-to-End
1. `POST /api/settings/save` + `GET /api/settings`
2. Wiring DashboardPage → `api.processAI()` + pass `taskId`
3. Wiring ManualClipPage → `api.processManual()` + pass `taskId`
4. `POST /api/cookies/upload` + `GET /api/cookies/status`

### Sprint 2 — Browse & Results
5. `GET /api/videos`
6. Wiring SessionBrowserPage → `api.getVideos()`
7. Wiring ResultsPage → load clip data dari API

### Sprint 3 — Highlight Selection Flow
8. `POST /api/highlights/find`
9. `POST /api/highlights/process-selected`
10. Wiring HighlightSelectionPage → load highlights dari API

### Sprint 4 — Social Upload
11. `/api/youtube/connect` + `/api/youtube/status`
12. `/api/upload/youtube` + `/api/upload/youtube/batch`
13. `/api/upload/facebook`
14. `/api/upload/repliz`

### Sprint 5 — Post-Processing
15. `/api/seo` + `/api/seo/batch`
16. `/api/hook/add` + `/api/hook/custom-audio`
17. `/api/credit/edit`

### Sprint 6 — Advanced Tools & Polish
18. `/api/gpu/detect` + `/api/validate-api` + `/api/models`
19. `/api/subtitles` + `/api/token-usage/{task_id}`
20. AdvancedToolsPage UI
21. StatusPage real data

---

## 🛠️ Cara Menjalankan

### Backend

```bash
cd /Users/mac/clip/yt-short-clipper
source .venv/bin/activate
pip install -r backend/requirements.txt
python3 backend/main.py --reload
# Server: http://localhost:8000
```

### Frontend

```bash
cd /Users/mac/clip/yt-short-clipper/web
npm install
npm run dev
# Frontend: http://localhost:5173
```

### Dependencies Berat (opsional, untuk processing penuh)

```bash
pip install opencv-python-headless yt-dlp
```
