"""Shape, area, and contrast rules for experimental defect categories."""

from __future__ import annotations

import numpy as np

from .params import InspectParams

REJECT_CATEGORIES = {"scratch", "crack", "stain", "missing_feature"}


def _near_missing_hole(region: dict, sample_holes: list[dict], reference_holes: list[dict]) -> bool:
    if not reference_holes:
        return False
    sample_centers = {(hole["cx"], hole["cy"]) for hole in sample_holes}
    for hole in reference_holes:
        matched = any(abs(hole["cx"] - sx) <= 12 and abs(hole["cy"] - sy) <= 12 for sx, sy in sample_centers)
        if matched:
            continue
        if hole["x"] - 8 <= region["cx"] <= hole["x"] + hole["w"] + 8 and hole["y"] - 8 <= region["cy"] <= hole["y"] + hole["h"] + 8:
            return True
    return False


def categorize_region(
    region: dict,
    image: np.ndarray,
    sample_holes: list[dict],
    reference_holes: list[dict],
) -> str:
    if _near_missing_hole(region, sample_holes, reference_holes):
        return "missing_feature"

    x, y, w, h = region["x"], region["y"], region["w"], region["h"]
    patch = image[y : y + h, x : x + w]
    if patch.size:
        lab_std = float(np.std(patch.astype(np.float32)))
    else:
        lab_std = 0.0

    aspect = region["aspect"]
    rect_aspect = region.get("rect_aspect", aspect)
    fill = region.get("fill", 1.0)
    area = region["area_px"]
    circularity = region["circularity"]

    if rect_aspect >= 8 and fill >= 0.45 and area >= 80:
        return "scratch"
    if rect_aspect >= 4 and fill < 0.40 and circularity < 0.45:
        return "crack"
    if circularity >= 0.55 and area <= 450 and aspect <= 1.8:
        return "pit"
    if area >= 800 and rect_aspect < 3.0:
        return "stain"
    if lab_std < 18 and area >= 400:
        return "stain"
    return "surface_anomaly"


def disposition_for(defect_percent: float, categories: list[str], params: InspectParams) -> str:
    if any(category in REJECT_CATEGORIES for category in categories):
        return "reject"
    if defect_percent >= params.reject_percent:
        return "reject"
    if defect_percent >= params.review_percent or categories:
        return "review"
    return "accept"


def apply_categories(
    regions: list[dict],
    image: np.ndarray,
    sample_holes: list[dict],
    reference_holes: list[dict],
) -> list[dict]:
    labeled = []
    for region in regions:
        item = dict(region)
        item["category"] = categorize_region(item, image, sample_holes, reference_holes)
        labeled.append(item)
    return labeled
