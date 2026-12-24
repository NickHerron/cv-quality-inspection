"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = Path(__file__).resolve().parents[1]


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return int(raw)


DATA_DIR = Path(os.getenv("CVQI_DATA_DIR", str(BACKEND_ROOT / "data"))).resolve()
UPLOAD_DIR = DATA_DIR / "uploads"
OVERLAY_DIR = DATA_DIR / "overlays"
DB_PATH = DATA_DIR / "inspections.sqlite"
SAMPLES_DIR = ROOT / "samples"

MAX_UPLOAD_BYTES = _int("CVQI_MAX_UPLOAD_BYTES", 8 * 1024 * 1024)
MAX_IMAGE_EDGE = _int("CVQI_MAX_IMAGE_EDGE", 4096)
MIN_IMAGE_EDGE = 32

ALLOWED_CONTENT_TYPES = {
    "image/jpeg": {".jpg", ".jpeg"},
    "image/png": {".png"},
    "image/webp": {".webp"},
    "image/bmp": {".bmp"},
}
ALLOWED_EXTENSIONS = {ext for group in ALLOWED_CONTENT_TYPES.values() for ext in group}

HOST = os.getenv("CVQI_HOST", "127.0.0.1")
PORT = _int("CVQI_PORT", 8000)
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CVQI_CORS_ORIGINS",
        "http://127.0.0.1:5173,http://localhost:5173",
    ).split(",")
    if origin.strip()
]

EXPERIMENTAL_LABEL = (
    "Experimental detection. This prototype is not a production inspection system."
)
