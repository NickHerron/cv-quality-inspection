"""Upload validation and image decoding."""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

import cv2
import numpy as np

from . import config, db


class ImageValidationError(ValueError):
    """Raised when an upload fails type, size, or decode checks."""


def sniff_content_type(filename: str, declared: str | None, payload: bytes) -> str:
    suffix = Path(filename or "").suffix.lower()
    if suffix not in config.ALLOWED_EXTENSIONS:
        raise ImageValidationError(
            "Unsupported file type. Use JPEG, PNG, WebP, or BMP images."
        )
    if declared and declared not in config.ALLOWED_CONTENT_TYPES and declared != "application/octet-stream":
        raise ImageValidationError(
            "Unsupported content type. Use JPEG, PNG, WebP, or BMP images."
        )
    if payload.startswith(b"\xff\xd8\xff"):
        detected = "image/jpeg"
    elif payload.startswith(b"\x89PNG\r\n\x1a\n"):
        detected = "image/png"
    elif payload.startswith(b"RIFF") and payload[8:12] == b"WEBP":
        detected = "image/webp"
    elif payload.startswith(b"BM"):
        detected = "image/bmp"
    else:
        raise ImageValidationError("The file is not a readable JPEG, PNG, WebP, or BMP image.")
    allowed_ext = config.ALLOWED_CONTENT_TYPES[detected]
    if suffix not in allowed_ext:
        raise ImageValidationError("File extension does not match the image contents.")
    return detected


def decode_image(payload: bytes) -> np.ndarray:
    array = np.frombuffer(payload, dtype=np.uint8)
    image = cv2.imdecode(array, cv2.IMREAD_COLOR)
    if image is None:
        raise ImageValidationError("The image could not be decoded. The file may be corrupt.")
    height, width = image.shape[:2]
    if width < config.MIN_IMAGE_EDGE or height < config.MIN_IMAGE_EDGE:
        raise ImageValidationError(
            f"Image is too small. Minimum edge is {config.MIN_IMAGE_EDGE} pixels."
        )
    if width > config.MAX_IMAGE_EDGE or height > config.MAX_IMAGE_EDGE:
        raise ImageValidationError(
            f"Image is too large. Maximum edge is {config.MAX_IMAGE_EDGE} pixels."
        )
    return image


def validate_upload(filename: str, declared_type: str | None, payload: bytes) -> tuple[str, np.ndarray]:
    if not payload:
        raise ImageValidationError("The upload is empty.")
    if len(payload) > config.MAX_UPLOAD_BYTES:
        raise ImageValidationError(
            f"File exceeds the {config.MAX_UPLOAD_BYTES // (1024 * 1024)} MiB upload limit."
        )
    content_type = sniff_content_type(filename, declared_type, payload)
    image = decode_image(payload)
    return content_type, image


def store_upload(filename: str, declared_type: str | None, payload: bytes) -> dict:
    content_type, image = validate_upload(filename, declared_type, payload)
    upload_id = uuid.uuid4().hex
    suffix = Path(filename).suffix.lower()
    stored_name = f"{upload_id}{suffix}"
    db.ensure_data_dirs()
    path = db.upload_path(stored_name)
    path.write_bytes(payload)
    height, width = image.shape[:2]
    record = {
        "id": upload_id,
        "original_name": Path(filename).name,
        "stored_name": stored_name,
        "content_type": content_type,
        "byte_size": len(payload),
        "width": width,
        "height": height,
        "sha256": hashlib.sha256(payload).hexdigest(),
        "created_at": db.utc_now(),
    }
    db.insert_upload(record)
    return record


def load_bgr(path: Path) -> np.ndarray:
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        raise ImageValidationError(f"Could not read image at {path.name}.")
    return image
