"""Sample pack discovery for the inspection bench."""

from __future__ import annotations

import json
from pathlib import Path

from . import config


def _read_manifest(path: Path) -> dict:
    if not path.exists():
        return {"samples": []}
    return json.loads(path.read_text(encoding="utf-8"))


def coupon_manifest() -> dict:
    return _read_manifest(config.SAMPLES_DIR / "coupons" / "manifest.json")


def dagm_manifest() -> dict:
    return _read_manifest(config.SAMPLES_DIR / "dagm-class1" / "manifest.json")


def list_samples() -> list[dict]:
    samples: list[dict] = []
    for family, manifest, image_dir in (
        ("synthetic-coupon", coupon_manifest(), config.SAMPLES_DIR / "coupons" / "images"),
        ("dagm-class1", dagm_manifest(), config.SAMPLES_DIR / "dagm-class1" / "images"),
    ):
        for item in manifest.get("samples", []):
            filename = item["filename"]
            path = image_dir / filename
            if not path.exists():
                continue
            samples.append(
                {
                    "id": item["id"],
                    "family": family,
                    "title": item.get("title", item["id"]),
                    "role": item.get("role", "sample"),
                    "split": item.get("split", "demo"),
                    "filename": filename,
                    "width": item.get("width"),
                    "height": item.get("height"),
                    "license": item.get("license") or manifest.get("license"),
                    "expected_disposition": item.get("expected_disposition"),
                    "expected_categories": item.get("expected_categories", []),
                    "image_url": f"/api/samples/{item['id']}/image",
                }
            )
    return samples


def resolve_sample(sample_id: str) -> tuple[dict, Path]:
    for sample in list_samples():
        if sample["id"] == sample_id:
            family_dir = (
                config.SAMPLES_DIR / "coupons" / "images"
                if sample["family"] == "synthetic-coupon"
                else config.SAMPLES_DIR / "dagm-class1" / "images"
            )
            return sample, family_dir / sample["filename"]
    raise KeyError(sample_id)


def sample_mask_path(sample_id: str) -> Path | None:
    coupon = config.SAMPLES_DIR / "coupons" / "masks" / f"{sample_id}.png"
    if coupon.exists():
        return coupon
    dagm = config.SAMPLES_DIR / "dagm-class1" / "masks" / f"{sample_id}.png"
    if dagm.exists():
        return dagm
    return None
