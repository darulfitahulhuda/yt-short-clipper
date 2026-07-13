You are a Principal Software Architect. Refactor this entire monolithic FastAPI `main.py` backend into a production-ready Clean Architecture in one go.

TARGET FOLDER STRUCTURE TO CREATE:
- `schemas/requests.py`: All Pydantic models (RenderClipRequest, HookSettings, CaptionSettings, ProcessManualRequest, ProcessAIRequest, etc.)
- `api/routes_clip.py`: APIRouter for video rendering, clipping, and auto-framing endpoints.
- `api/routes_social.py`: APIRouter for YouTube, Facebook, TikTok, and Repliz upload endpoints.
- `api/routes_system.py`: APIRouter for health, settings, cookies, models, validation, and GPU detection.
- `core/ffmpeg_pipeline.py`: Pure FFmpeg processing logic, including the anti-scrambler flags (-map_metadata -1, atempo, eq brightness/contrast) and dynamic .ass generation.
- `main.py`: Lean main file that only initializes FastAPI, registers middlewares, and mounts the routers using `app.include_router()`.

INSTRUCTIONS FOR REFACTOR:
1. CREATE the directories `schemas`, `api`, and `core` if they don't exist.
2. EXTRACT all Pydantic models from `main.py` into `schemas/requests.py`.
3. EXTRACT the FFmpeg pipeline and helper functions like `_build_trim_render_pipeline`, `_run_ffmpeg`, `_build_crop_x_filter` into `core/ffmpeg_pipeline.py`. Ensure the anti-shadowban logic (`eq=brightness=0.01:contrast=1.02:saturation=1.02`, `-map_metadata -1`) and dynamic `.ass` hook writing are fully active here.
4. EXTRACT endpoints into respective routers under `api/`:
   - `routes_clip.py`: `/api/process-manual`, `/api/process-ai`, `/api/render`, `/api/clip/download`, `/api/sessions/{session_id}/clips/{clip_id}/render`, etc.
   - `routes_social.py`: `/api/upload/youtube`, `/api/upload/facebook`, `/api/upload/tiktok`, `/api/upload/repliz`, etc.
   - `routes_system.py`: `/api/health`, `/api/settings`, `/api/cookies`, `/api/gpu/detect`, `/api/validate-api`, `/api/models`, etc.
5. REWRITE `main.py` to be clean and minimal, importing all routers and setting up the CORS middleware and static media mount. Ensure all dependencies and imports across these files are correctly linked.