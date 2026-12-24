"""Product masking and expected-hole exclusion."""

from __future__ import annotations

import cv2
import numpy as np

from .params import InspectParams


def product_mask(gray: np.ndarray, params: InspectParams) -> np.ndarray:
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    _, mask = cv2.threshold(blur, params.product_threshold, 255, cv2.THRESH_BINARY)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    product = np.zeros_like(mask)
    if not contours:
        product[:] = 255
        return product
    largest = max(contours, key=cv2.contourArea)
    area = cv2.contourArea(largest)
    # A coupon sits on a dark field. Texture datasets fill the frame, so inspect all pixels.
    if area < 0.15 * gray.size or area > 0.98 * gray.size:
        product[:] = 255
        return product
    cv2.drawContours(product, [largest], -1, 255, thickness=-1)
    return product


def expected_holes(
    gray: np.ndarray, product: np.ndarray, params: InspectParams
) -> tuple[np.ndarray, list[dict]]:
    dark = cv2.inRange(gray, 0, 70)
    dark = cv2.bitwise_and(dark, product)
    dark = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(dark)
    holes = np.zeros_like(gray)
    found: list[dict] = []
    for index in range(1, count):
        area = int(stats[index, cv2.CC_STAT_AREA])
        width = int(stats[index, cv2.CC_STAT_WIDTH])
        height = int(stats[index, cv2.CC_STAT_HEIGHT])
        if area < params.hole_min_area or area > params.hole_max_area:
            continue
        aspect = max(width, height) / max(1, min(width, height))
        if aspect > params.hole_max_aspect:
            continue
        holes[labels == index] = 255
        found.append(
            {
                "cx": int(round(centroids[index][0])),
                "cy": int(round(centroids[index][1])),
                "area": area,
                "x": int(stats[index, cv2.CC_STAT_LEFT]),
                "y": int(stats[index, cv2.CC_STAT_TOP]),
                "w": width,
                "h": height,
            }
        )
    if found:
        holes = cv2.dilate(holes, np.ones((7, 7), np.uint8))
    return holes, found
