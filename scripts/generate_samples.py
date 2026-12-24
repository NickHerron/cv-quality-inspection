#!/usr/bin/env python3
"""Generate the synthetic machined-coupon sample pack and ground-truth masks."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "samples" / "coupons"
SIZE = (480, 640)  # height, width
HOLES = [(150, 140), (490, 140), (150, 340), (490, 340)]
PLATE = (70, 50, 570, 430)


def _blank() -> tuple[np.ndarray, np.ndarray]:
    h, w = SIZE
    img = np.zeros((h, w, 3), np.uint8)
    img[:] = (28, 30, 32)
    plate = np.zeros((h, w), np.uint8)
    x0, y0, x1, y1 = PLATE
    cv2.rectangle(plate, (x0, y0), (x1, y1), 255, -1)
    return img, plate


def _metal(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    h, w = SIZE
    base = np.full((h, w), 168, np.uint8)
    noise = rng.integers(-10, 11, size=(h, w), dtype=np.int16)
    brush = np.tile(np.linspace(-8, 8, w).astype(np.int16), (h, 1))
    metal = np.clip(base.astype(np.int16) + noise + brush, 90, 220).astype(np.uint8)
    color = cv2.cvtColor(metal, cv2.COLOR_GRAY2BGR)
    color[:, :, 0] = np.clip(color[:, :, 0].astype(np.int16) - 8, 0, 255)
    color[:, :, 2] = np.clip(color[:, :, 2].astype(np.int16) + 6, 0, 255)
    return color


def render(kind: str, seed: int) -> tuple[np.ndarray, np.ndarray]:
    img, plate = _blank()
    color = _metal(seed)
    img[plate > 0] = color[plate > 0]
    mask = np.zeros(SIZE, np.uint8)

    skip_hole = 3 if kind == "missing_hole" else None
    for index, (cx, cy) in enumerate(HOLES):
        if skip_hole is not None and index == skip_hole:
            cv2.circle(mask, (cx, cy), 24, 255, -1)
            continue
        cv2.circle(img, (cx, cy), 22, (36, 38, 40), -1)
        cv2.circle(img, (cx, cy), 22, (90, 92, 96), 2)

    if kind == "scratch":
        cv2.line(img, (180, 220), (430, 255), (70, 72, 78), 3)
        cv2.line(mask, (180, 220), (430, 255), 255, 5)
    elif kind == "pits":
        for cx, cy, radius in [(250, 180, 7), (310, 260, 5), (400, 300, 8)]:
            cv2.circle(img, (cx, cy), radius, (55, 58, 62), -1)
            cv2.circle(mask, (cx, cy), radius + 1, 255, -1)
    elif kind == "stain":
        overlay = img.copy()
        cv2.ellipse(overlay, (340, 240), (48, 30), 25, 0, 360, (40, 70, 120), -1)
        img = cv2.addWeighted(overlay, 0.55, img, 0.45, 0)
        img[plate == 0] = (28, 30, 32)
        cv2.ellipse(mask, (340, 240), (48, 30), 25, 0, 360, 255, -1)
    elif kind == "crack":
        pts = np.array([[210, 160], [230, 190], [225, 230], [250, 270], [248, 310]], np.int32)
        cv2.polylines(img, [pts], False, (50, 52, 56), 2)
        cv2.polylines(mask, [pts], False, 255, 4)
    elif kind == "combo":
        cv2.line(img, (190, 200), (360, 214), (70, 72, 78), 3)
        cv2.line(mask, (190, 200), (360, 214), 255, 5)
        cv2.circle(img, (400, 300), 7, (55, 58, 62), -1)
        cv2.circle(mask, (400, 300), 8, 255, -1)

    rng = np.random.default_rng(seed + 99)
    noise = rng.integers(-4, 5, img.shape, dtype=np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    mask[plate == 0] = 0
    return img, mask


CATALOG = [
    {
        "id": "coupon-good-ref",
        "kind": "good",
        "seed": 3,
        "role": "reference",
        "split": "reference",
        "expected_disposition": "accept",
        "expected_categories": [],
        "title": "Accepted coupon reference",
    },
    {
        "id": "coupon-good",
        "kind": "good",
        "seed": 11,
        "role": "acceptable",
        "split": "demo",
        "expected_disposition": "accept",
        "expected_categories": [],
        "title": "Acceptable coupon",
    },
    {
        "id": "coupon-scratch",
        "kind": "scratch",
        "seed": 11,
        "role": "defective",
        "split": "demo",
        "expected_disposition": "reject",
        "expected_categories": ["scratch"],
        "title": "Coupon with a scratch",
    },
    {
        "id": "coupon-pits",
        "kind": "pits",
        "seed": 11,
        "role": "defective",
        "split": "demo",
        "expected_disposition": "review",
        "expected_categories": ["pit"],
        "title": "Coupon with pits",
    },
    {
        "id": "coupon-stain",
        "kind": "stain",
        "seed": 11,
        "role": "defective",
        "split": "demo",
        "expected_disposition": "reject",
        "expected_categories": ["stain"],
        "title": "Coupon with a stain",
    },
    {
        "id": "coupon-crack",
        "kind": "crack",
        "seed": 11,
        "role": "defective",
        "split": "demo",
        "expected_disposition": "reject",
        "expected_categories": ["crack"],
        "title": "Coupon with a crack",
    },
    {
        "id": "coupon-missing-hole",
        "kind": "missing_hole",
        "seed": 11,
        "role": "defective",
        "split": "demo",
        "expected_disposition": "reject",
        "expected_categories": ["missing_feature"],
        "title": "Coupon missing a hole",
    },
    {
        "id": "coupon-combo-holdout",
        "kind": "combo",
        "seed": 21,
        "role": "defective",
        "split": "holdout",
        "expected_disposition": "reject",
        "expected_categories": ["scratch", "pit"],
        "title": "Held-out coupon with scratch and pit",
    },
    {
        "id": "coupon-good-holdout",
        "kind": "good",
        "seed": 21,
        "role": "acceptable",
        "split": "holdout",
        "expected_disposition": "accept",
        "expected_categories": [],
        "title": "Held-out acceptable coupon",
    },
]


def main() -> None:
    image_dir = OUT / "images"
    mask_dir = OUT / "masks"
    image_dir.mkdir(parents=True, exist_ok=True)
    mask_dir.mkdir(parents=True, exist_ok=True)
    records = []
    for item in CATALOG:
        image, mask = render(item["kind"], item["seed"])
        image_name = f"{item['id']}.png"
        mask_name = f"{item['id']}.png"
        cv2.imwrite(str(image_dir / image_name), image)
        cv2.imwrite(str(mask_dir / mask_name), mask)
        inspected = int(((np.arange(SIZE[0])[:, None] >= PLATE[1]) & (np.arange(SIZE[0])[:, None] < PLATE[3]) & (np.arange(SIZE[1])[None, :] >= PLATE[0]) & (np.arange(SIZE[1])[None, :] < PLATE[2])).sum())
        defect_area = int(np.count_nonzero(mask))
        records.append(
            {
                **item,
                "filename": image_name,
                "mask": mask_name,
                "width": SIZE[1],
                "height": SIZE[0],
                "family": "synthetic-coupon",
                "license": "MIT",
                "gt_defect_area_px": defect_area,
                "gt_inspected_area_px": inspected,
                "gt_defect_percent": round(100.0 * defect_area / inspected, 4),
            }
        )
    manifest = {
        "name": "Synthetic machined coupon pack",
        "license": "MIT",
        "generator": "scripts/generate_samples.py",
        "notes": (
            "Original synthetic images created for this repository. "
            "They depict a four-hole metal coupon on a dark background."
        ),
        "samples": records,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(records)} coupon samples to {OUT}")


if __name__ == "__main__":
    main()
