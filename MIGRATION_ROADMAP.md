# Migration Roadmap — Desktop → Web

Status migrasi YT Short Clipper dari Python (CustomTkinter) ke React + FastAPI.

---

## 📊 Ringkasan Progress

| Bagian | Progress | Detail |
|--------|----------|--------|
| Frontend UI Components | ~100% | 12 halaman (semua selesai) ✅ |
| Backend Endpoints | ~100% | 30/30 endpoint jadi ✅ |
| Frontend ↔ Backend Wiring | ~100% | 10/10 wiring selesai ✅ |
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

### Desktop App (Dipertahankan — processing backbone)

- [x] Fix MediaPipe 0.10.30+ compatibility — refactor `_init_mediapipe` ke `mp.tasks.vision.FaceLandmarker`
- [x] Fix `clip_result_card.py` — skip thumbnail load kalo `video_path=None` (mencegah `cv2.VideoCapture("None")`)

### Backend (FastAPI)

- [x] `GET /api/health` — health check
- [x] `POST /api/process-manual` — trigger manual clip processing
- [x] `POST /api/process-ai` — trigger full AI pipeline
- [x] `GET /api/status/{task_id}` — poll progress
- [x] `POST /api/cancel/{task_id}` — cancel running task
- [x] Lazy import AutoClipperCore (server start tanpa cv2)
- [x] In-memory task store + threading.Lock
- [x] `GET /api/settings` — read config.json
- [x] `POST /api/settings/save` — partial-merge write config.json
- [x] `POST /api/cookies/upload` — upload & validate cookies.txt
- [x] `GET /api/cookies/status` — check cookies existence & validity
- [x] `GET /api/videos` — list output clips (90 ditemukan)
- [x] `GET /api/subtitles` — fetch available subtitles via yt-dlp
- [x] `GET /api/gpu/detect` — detect GPU & hardware encoder (Apple M1)
- [x] `POST /api-validate-api` — test OpenAI API key validity
- [x] `GET /api/models` — return model catalog (20 models)
- [x] `GET /api/token-usage/{task_id}` — return task token usage
- [x] `POST /api/upload/youtube` — upload single video (via YouTubeUploader)
- [x] `POST /api/upload/youtube/batch` — batch YouTube upload
- [x] `POST /api/upload/facebook` — upload FB Reel (via FacebookUploader)
- [x] `POST /api/upload/repliz` — multi-platform via ReplizUploadDialog
- [x] `POST /api/youtube/connect` — start OAuth flow
- [x] `GET /api/youtube/status` — check YT auth status
- [x] `GET /api/facebook/status` — check FB auth status
- [x] `POST /api/highlights/find` — download subtitle + AI highlight extraction
- [x] `POST /api/highlights/process-selected` — background queue selected highlights
- [x] `POST /api/seo` — generate SEO metadata via AI
- [x] `POST /api/seo/batch` — batch SEO generation
- [x] `POST /api/hook/add` — TTS hook injection via add_hook_with_progress
- [x] `POST /api/hook/custom-audio` — custom audio file hook (multipart)
- [x] `POST /api/credit/edit` — credit overlay via CreditEditor.apply
- [x] `POST /api/contact` — submit contact form (webhook + file fallback)
- [x] `POST /api/batch/process` — batch process multiple URLs
- [x] `POST /api/broll/inject` — B-roll emoji/keyword overlays
- [x] `POST /api/music/mix` — background music mix + ducking
- [x] `POST /api/compose` — merge clips with transitions
- [x] `POST /api/hashtag/research` — AI hashtag suggestions

---

## 🔴 Backend — Endpoint Yang Masih Harus Dibuat

### Prioritas 1 — Wajib (Frontend sudah panggil, bakal 404)

| # | Endpoint | Method | Fungsi | Status |
|---|----------|--------|--------|--------|
| 1 | `/api/settings` | GET | Ambil config.json | ✅ |
| 2 | `/api/settings/save` | POST | Simpan config ke config.json | ✅ |
| 3 | `/api/videos` | GET | List semua clip di output (90 clips ditemukan) | ✅ |
| 4 | `/api/cookies/upload` | POST | Upload cookies.txt | ✅ |
| 5 | `/api/cookies/status` | GET | Cek cookies ada/valid | ✅ |
| 6 | `/api/subtitles` | GET | List bahasa subtitle via yt-dlp | ✅ |
| 7 | `/api/gpu/detect` | GET | Deteksi GPU + encoder (Apple M1 detected) | ✅ |
| 8 | `/api/validate-api` | POST | Test API key via OpenAI client | ✅ |
| 9 | `/api/models` | GET | 20 model di 4 role | ✅ |
| 10 | `/api/token-usage/{task_id}` | GET | Token usage per task | ✅ |

### Prioritas 2 — Social Upload

| # | Endpoint | Method | Fungsi | Status |
|---|----------|--------|--------|--------|
| 11 | `/api/upload/youtube` | POST | Upload ke YouTube (OAuth) | ✅ |
| 12 | `/api/upload/youtube/batch` | POST | Batch upload | ✅ |
| 13 | `/api/upload/facebook` | POST | Upload FB Reels | ✅ |
| 14 | `/api/upload/repliz` | POST | Multi-platform via Repliz | ✅ |
| 15 | `/api/youtube/connect` | POST | OAuth connect YouTube | ✅ |
| 16 | `/api/youtube/status` | GET | Status koneksi YouTube | ✅ |
| 17 | `/api/facebook/status` | GET | Status koneksi FB | ✅ |

### Prioritas 3 — Post-Processing

| # | Endpoint | Method | Fungsi | Status |
|---|----------|--------|--------|--------|
| 18 | `/api/highlights/find` | POST | Download subtitle → AI highlight | ✅ |
| 19 | `/api/highlights/process-selected` | POST | Queue selected highlights rendering | ✅ |
| 20 | `/api/seo` | POST | Generate SEO metadata | ✅ |
| 21 | `/api/seo/batch` | POST | Batch SEO generation | ✅ |
| 22 | `/api/hook/add` | POST | TTS hook injection | ✅ |
| 23 | `/api/hook/custom-audio` | POST | Custom audio file hook | ✅ |
| 24 | `/api/credit/edit` | POST | Credit overlay via CreditEditor | ✅ |
| 25 | `/api/contact` | POST | Submit contact form (webhook + file fallback) | ✅ |

### Prioritas 4 — Advanced Tools

| # | Endpoint | Method | Fungsi | Status |
|---|----------|--------|--------|--------|
| 26 | `/api/batch/process` | POST | Batch process multiple URLs | ✅ |
| 27 | `/api/broll/inject` | POST | B-roll emoji/keyword overlays | ✅ |
| 28 | `/api/music/mix` | POST | Background music mix + ducking | ✅ |
| 29 | `/api/compose` | POST | Merge clips with transitions | ✅ |
| 30 | `/api/hashtag/research` | POST | AI hashtag suggestions | ✅ |

---

## 🟠 Frontend — Wiring Yang Belum Connect ke Backend

| # | Halaman | Masalah | Solusi |
|---|---------|---------|--------|
| 1 | DashboardPage | "Find Highlights" langsung navigasi | ✅ Selesai — panggil `api.processAI()` → navigate `/processing` dengan `taskId` |
| 2 | DashboardPage | Subtitle dropdown statis | ✅ Selesai — fetch dari `/api/subtitles` + loading state |
| 5 | HighlightSelectionPage | "Process Selected" cuma alert | ✅ Selesai — panggil `api.processSelectedHighlights()` → navigate |
| 6 | ProcessingPage | Tidak terima `taskId` dari navigasi | ✅ Selesai — tampilkan error + redirect ke Dashboard |
| 7 | SettingsPage | `api.getSettings()` bakal 404 | ✅ Selesai — `GET /api/settings` jadi |
| 8 | SessionBrowserPage | `api.getVideos()` bakal 404 | ✅ Selesai — `GET /api/videos` jadi (90 clips) |
| 9 | ResultsPage | Semua tombol (Play/Upload/SEO/Hook) dummy | ✅ Selesai — semua tombol wired ke API + loading state + toast |
| 10 | StatusPage | Masih placeholder | ✅ Tampilkan API health + dependency check |

---

## ⚪ Frontend — Halaman Masih Placeholder

| # | Halaman | Yang Perlu Dibangun |
|---|---------|---------------------|
| 1 | AdvancedToolsPage | UI B-roll inject, bg music mix, auto-zoom, silence removal | ✅ Selesai — 5 tool tab: Batch, B-Roll, Music, Compose, Hashtag |
| 2 | StatusPage | API status, library check (ffmpeg/yt-dlp), GPU info | ✅ Selesai — 3 status card (API, GPU, Libraries) + refresh |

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
1. ✅ `GET /api/settings` + `POST /api/settings/save`
2. ✅ Wiring DashboardPage → `api.processAI()` + pass `taskId`
3. ✅ Wiring ManualClipPage → `api.processManual()` + pass `taskId`
4. ✅ `POST /api/cookies/upload` + `GET /api/cookies/status`

### Sprint 2 — Browse & Results
5. `GET /api/videos`
6. Wiring SessionBrowserPage → `api.getVideos()`
7. Wiring ResultsPage → load clip data dari API

### Sprint 3 — Highlight Selection Flow
8. ✅ `POST /api/highlights/find`
9. ✅ `POST /api/highlights/process-selected`
10. Wiring HighlightSelectionPage → load highlights dari API

### Sprint 5 — Post-Processing
15. ✅ `/api/seo` + `/api/seo/batch`
16. ✅ `/api/hook/add` + `/api/hook/custom-audio`
17. ✅ `/api/credit/edit`

### Sprint 6 — Advanced Tools & Polish
18. ✅ `/api/gpu/detect` + `/api/validate-api` + `/api/models`
19. ✅ `/api/subtitles` + `/api/token-usage/{task_id}`
20. ✅ `/api/batch/process` + `/api/broll/inject`
21. ✅ `/api/music/mix` + `/api/compose` + `/api/hashtag/research`
22. ✅ AdvancedToolsPage UI — 5 tool tabs (Batch, B-Roll, Music, Compose, Hashtag)
23. ✅ StatusPage real data — API health, GPU detect, library status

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
