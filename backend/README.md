# YT Short Clipper — Backend

FastAPI server yang wrapping `AutoClipperCore` dari desktop app Python.

## Prasyarat

- Python 3.9+
- Virtual environment (recommended)
- FFmpeg + yt-dlp (lihat [Cara Install](#cara-install-dependencies-berat))

## Instalasi

```bash
# Di root project
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Menjalankan

### Development (hot-reload)

```bash
source .venv/bin/activate
python3 backend/main.py --reload
python3 main.py --reload
```

Server di `http://localhost:8000`.

Tanpa reload:

```bash
python3 backend/main.py
```

## API Endpoints

### Health

```http
GET /api/health
```

Response: `{"status": "ok"}`

### Processing

```http
POST /api/process-ai
Content-Type: application/json

{
  "url": "https://youtube.com/watch?v=...",
  "num_clips": 5,
  "add_captions": true,
  "add_hook": true,
  "subtitle_language": "id"
}
```

Response: `{"task_id": "abc123def456", "status": "pending"}`

```http
POST /api/process-manual
Content-Type: application/json

{
  "url": "https://youtube.com/watch?v=...",
  "clips": [
    {"start_time": "00:01:00", "end_time": "00:01:30", "title": "Clip 1"},
    {"start_time": "00:05:00", "end_time": "00:05:20", "title": "Clip 2"}
  ],
  "add_captions": true,
  "add_hook": false,
  "subtitle_language": "id"
}
```

```http
GET /api/status/{task_id}
```

Response: `{"id": "...", "status": "running", "progress": 0.45, "message": "Downloading...", ...}`

```http
POST /api/cancel/{task_id}
```

### Cookies

```http
POST /api/cookies/upload
Content-Type: multipart/form-data

file: cookies.txt
```

```http
GET /api/cookies/status
```

Response: `{"exists": true, "valid": true, "found": ["SID", "HSID", ...], "detail": "6 auth cookies found"}`

## Cara Install Dependencies Berat

Beberapa dependency mungkin belum terinstall. Jalankan:

```bash
pip install opencv-python-headless yt-dlp openai
```

Cek path FFmpeg + yt-dlp:

```bash
python3 -c "from utils.helpers import get_ffmpeg_path, get_deno_path; print('FFmpeg:', get_ffmpeg_path()); print('Deno:', get_deno_path())"
```

## Cookies.txt

Cookies YouTube WAJIB ada. Letak file: **root project** (`cookies.txt`).

Cara export cookies:
1. Install extension "Get cookies.txt LOCALLY" di Chrome/Edge
2. Buka youtube.com (login dulu)
3. Klik extension → Export
4. Upload file via `POST /api/cookies/upload` atau copy manual ke `cookies.txt`

## Catatan

- Lazy import: server start tanpa `opencv-python`. Processing endpoints baru error kalo dipanggil tanpa OpenCV.
- Task disimpan di memory (dict). Restart server = task history hilang.
- Output folder: `output/` di root project (per-session subfolder).
