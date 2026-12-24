"""Resolve sources and run an inspection."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

import cv2

from . import config, db, images, samples
from .vision.params import InspectParams
from .vision.pipeline import inspect_image


class SourceError(ValueError):
    pass


def resolve_source(kind: str, source_id: str) -> tuple[str, Path, dict[str, Any]]:
    if kind == "upload":
        record = db.get_upload(source_id)
        if record is None:
            raise SourceError("Upload not found.")
        path = db.upload_path(record["stored_name"])
        if not path.exists():
            raise SourceError("Stored upload is missing.")
        return record["original_name"], path, record
    if kind == "sample":
        try:
            sample, path = samples.resolve_sample(source_id)
        except KeyError as exc:
            raise SourceError("Sample not found.") from exc
        return sample["title"], path, sample
    raise SourceError("Source kind must be 'upload' or 'sample'.")


def run_inspection(
    source_kind: str,
    source_id: str,
    reference_kind: str | None = None,
    reference_id: str | None = None,
    params_raw: dict | None = None,
) -> dict:
    source_name, source_path, _ = resolve_source(source_kind, source_id)
    image = images.load_bgr(source_path)
    reference = None
    if reference_kind and reference_id:
        _, ref_path, _ = resolve_source(reference_kind, reference_id)
        reference = images.load_bgr(ref_path)
    params = InspectParams.from_mapping(params_raw)
    result = inspect_image(image, params=params, reference_bgr=reference)
    inspection_id = uuid.uuid4().hex
    overlay_name = f"{inspection_id}.png"
    db.ensure_data_dirs()
    overlay_path = config.OVERLAY_DIR / overlay_name
    cv2.imwrite(str(overlay_path), result.overlay_bgr)
    record = {
        "id": inspection_id,
        "source_kind": source_kind,
        "source_id": source_id,
        "source_name": source_name,
        "reference_kind": reference_kind,
        "reference_id": reference_id,
        "width": result.width,
        "height": result.height,
        "inspected_area_px": result.inspected_area_px,
        "defect_area_px": result.defect_area_px,
        "defect_percent": result.defect_percent,
        "disposition": result.disposition,
        "finding_count": len(result.regions),
        "findings": result.regions,
        "categories": result.categories,
        "defect_percent_formula": "100 * defect_mask_area_px / inspected_area_px",
        "params": params.to_dict(),
        "overlay_name": overlay_name,
        "created_at": db.utc_now(),
        "mode": result.mode,
        "experimental": True,
        "experimental_label": config.EXPERIMENTAL_LABEL,
        "source_image_url": (
            f"/api/uploads/{source_id}/image" if source_kind == "upload" else f"/api/samples/{source_id}/image"
        ),
        "overlay_url": f"/api/inspections/{inspection_id}/overlay",
    }
    db.insert_inspection(record)
    return record
