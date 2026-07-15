

##  — Fix: caption & hook UI↔video output mismatch

Root causes (frontend preview ≠ rendered video):

**Caption (`backend/core/ffmpeg_pipeline.py` → `_build_ass_events`)**
- Font-size scaling `fs = max(20, min(180, int(fs_raw * 4.5)))` collapsed every slider value (40–200) to ~180px. Removed `* 4.5`, clamp now `max(20, min(260, int(fs_raw)))` — 1:1 with frontend px-on-1080-canvas (ASS Fontsize renders at F·(video_h/PlayResY)=F px since PlayResY=1920).

**Hook (`backend/core/ffmpeg_pipeline.py` → `build_trim_render_pipeline` drawtext)**
- `fontsize` clamp raised from 120 to 200 (frontend slider range 40–200).
- `stroke_enabled`/`stroke_color` were fully ignored → now emit `borderw=6:bordercolor=#hex` (was no-op).
- Position anchor fixed: `x=w*posX-text_w/2`, `y=h*posY-text_h/2` (was `(w-text_w)*posX` / `h*posY`, i.e. top-left anchor — output sat higher than the centered preview which uses `translate(-50%,-50%)`).

**Frontend (`web/src/components/VideoStudioEditor.jsx`)**
- `caption_settings` render payload now forwards `position_x`, `position_y`, `stroke_color` (previously dropped → saved caption position never reached backend).

Files touched:
- backend/core/ffmpeg_pipeline.py
- web/src/components/VideoStudioEditor.jsx


##  — Feat: trending-audio overlay (FYP lever) in render pipeline

When a trending track is supplied, it is mixed low under the speech audio with sidechain ducking — the single biggest For-You-Page distribution lever for clip accounts, and the one thing the old "anti-shadowban" ffmpeg flags could not provide.

**Schema** (`backend/schemas/requests.py` — `RenderClipRequest`)
- `trending_audio_path: str = ""` (absolute path on disk)
- `trending_audio_volume: float = 0.10`
- `trending_audio_ducking: bool = True`

**Pipeline** (`backend/core/ffmpeg_pipeline.py` — `build_trim_render_pipeline`)
- When `trending_audio_path` resolves to an existing file, the main trim command switches from `-vf`/`-af` to a single `-filter_complex` graph:
  - `[0:v]{video filters}[vout]`
  - `[0:a]atempo=1.02[speech]`
  - `[1:a]volume=VOL[bg]` (input 1 is the trending track, `-stream_loop -1` loops it)
  - ducking on:  `[bg][speech]sidechaincompress=threshold=0.05:ratio=6:attack=20:release=300[bgduck]` then `amix` with `normalize=0` (keeps speech at unity, music at VOL)
  - ducking off: `[speech][bg]amix=inputs=2:duration=first:normalize=0`
  - `-map [vout] -map [aout]`
- No trending audio → original `-vf`/`-af` path unchanged (zero regression).
- Verified both branches end-to-end against a real session source (ffmpeg exit 0, valid output).

**Upload endpoint** (`backend/api/routes_clip.py`)
- `POST /api/sessions/{session_id}/trending-audio` (multipart `file`) → saves to `sessions/<id>/assets/trending_<hex>.<ext>` (accepts mp3/wav/m4a/aac/ogg/flac), returns `{path, filename, size}`.

**Frontend** (`web/src/components/VideoStudioEditor.jsx`)
- New "Audio" tab in `InspectorPanel`: upload trending track, mix-volume slider (0–40%, default 10%), ducking toggle.
- `handleTrendingUpload` POSTs `FormData` to the upload endpoint, stores returned path.
- `trending_audio_path`/`_volume`/`_ducking` included in the render payload.
- Production build passes (vite build, 0 errors).

Files touched:
- backend/schemas/requests.py
- backend/core/ffmpeg_pipeline.py
- backend/api/routes_clip.py
- web/src/components/VideoStudioEditor.jsx



http://localhost:8000/api/sessions/20260712_223804_Side_Brothers/clips/66dc0679/render

{
    "clip_id": "66dc0679",
    "trim_start": 0,
    "trim_end": 45.933625,
    "aspect_ratio": "9:16",
    "hook_text": "",
    "hook_position_x": 50,
    "hook_position_y": 15,
    "trending_audio_path": "",
    "trending_audio_volume": 0.1,
    "trending_audio_ducking": true,
    "captions_enabled": true,
    "caption_font": "mrbeast",
    "font_override": "Montserrat Black",
    "caption_settings": {
        "font": "Anton",
        "override": "Montserrat Black",
        "enabled": true,
        "text_color": "#1fe7ea",
        "bg_color": "#000000",
        "font_size": 115,
        "bg_opacity": 0.15,
        "position_x": 0.5,
        "position_y": 0.85,
        "stroke_color": "#000000"
    }
}

http://localhost:8000/api/highlights/process-selected

{
    "url": "https://www.youtube.com/watch?v=lOdTxA1b97U&t=3483s",
    "session_dir": "/Users/mac/clip/yt-short-clipper/output/sessions/20260712_223804_Side_Brothers",
    "session_id": "20260712_223804_Side_Brothers",
    "selected_highlights": [
        {
            "start_time": "00:29:11,080",
            "end_time": "00:29:55,919",
            "title": "Yuka Marah Besar & Grup Dinilai Hancur",
            "hook_text": "Emosi banget, Yuka marah dan bilang grup Side Brothers ini udah hancur terus!",
            "description": "Yuka emosi sampai bilang grup ini hancur karena terus-terusan dipaksa ganti divisi!",
            "virality_score": 10,
            "transcript_text": "00:29:11,080 to 00:29:55,919 = 44 detik. Valid. Konflik tinggi, pengakuan kalau grup hancur dan kesal.",
            "custom_audio_path": "/Users/mac/clip/yt-short-clipper/_temp/custom_audio_6ba2b495.mp3"
        }
    ],
    "add_captions": true,
    "add_hook": true
}

Bocor! Bavy Akui Erica Lebih Enak Jadi Temen 👀💔






DISCEKIK BODYGUARD ARTIS PAS LAGI FOTO?! 😱📸 Brutal!

