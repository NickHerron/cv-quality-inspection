"""Overlay rendering in source-image pixel coordinates."""

from __future__ import annotations

import cv2
import numpy as np

CATEGORY_COLORS = {
    "scratch": (50, 170, 230),
    "crack": (40, 90, 220),
    "pit": (40, 200, 200),
    "stain": (60, 140, 210),
    "missing_feature": (180, 90, 210),
    "surface_anomaly": (70, 170, 120),
    "unclassified": (80, 180, 220),
}


def render_overlay(
    image: np.ndarray,
    regions: list[dict],
    product: np.ndarray,
    defect_mask: np.ndarray,
) -> np.ndarray:
    overlay = image.copy()
    tint = overlay.copy()
    tint[defect_mask > 0] = (40, 70, 210)
    overlay = cv2.addWeighted(tint, 0.35, overlay, 0.65, 0)
    contours, _ = cv2.findContours(product, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(overlay, contours, -1, (90, 160, 90), 1)
    for index, region in enumerate(regions, start=1):
        color = CATEGORY_COLORS.get(region.get("category", "unclassified"), (80, 180, 220))
        x, y, w, h = region["x"], region["y"], region["w"], region["h"]
        cv2.rectangle(overlay, (x, y), (x + w, y + h), color, 2)
        label = f"{index} {region.get('category', 'region')}"
        text_y = max(18, y - 8)
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
        cv2.rectangle(overlay, (x, text_y - th - 4), (x + tw + 6, text_y + 4), (20, 18, 16), -1)
        cv2.putText(
            overlay,
            label,
            (x + 3, text_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (240, 230, 210),
            2,
            cv2.LINE_AA,
        )
    if overlay.shape[:2] != image.shape[:2]:
        raise RuntimeError("Overlay size drifted from the source image.")
    return overlay
