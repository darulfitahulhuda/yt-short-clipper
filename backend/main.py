"""
YT Short Clipper — FastAPI Backend (Clean Architecture)
======================================================
Lean initializer: imports routers from api/, wires middleware + static mounts.
"""
from __future__ import annotations

import logging
import sys
import traceback
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# ── Logging ──

class EndpointFilter(logging.Filter):
    """Suppress uvicorn access logs for GET /api/status (frontend polling)."""
    def filter(self, record: logging.LogRecord) -> bool:
        if not record.args:
            return True
        msg = str(record.args)
        return "GET" not in msg or "/api/status" not in msg

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s:%(lineno)d — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    force=True,
)
logging.getLogger("uvicorn.access").addFilter(EndpointFilter())

logger = logging.getLogger("ytclip")

# ── Load .env ──
try:
    from utils.env_loader import load_dotenv
    load_dotenv()
except Exception:
    pass

# ── App ──
app = FastAPI(title="YT Short Clipper API", version="0.3.0")

# ── Global exception handler ──
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception on %s %s", request.method, request.url)
    traceback.print_exc()
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal server error: {type(exc).__name__}: {exc}"},
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Static mounts ──
from core.state import PROJECT_ROOT, get_output_dir
_media_dir = PROJECT_ROOT / get_output_dir()
_media_dir.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=str(_media_dir)), name="media")

# ── Import routers ──
from api.routes_clip import router as clip_router
from api.routes_social import router as social_router
from api.routes_system import router as system_router

app.include_router(clip_router)
app.include_router(social_router)
app.include_router(system_router)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--reload", action="store_true", help="Enable hot-reload (dev mode)")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    uvicorn.run("main:app", host="0.0.0.0", port=args.port, reload=args.reload, log_config=None)
