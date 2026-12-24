"""Classical defect masks: residual, chroma stain, texture, and reference difference."""

from __future__ import annotations

import cv2
import numpy as np

from .params import InspectParams
from .preprocess import denoise_gray, to_gray
from .segment import expected_holes, product_mask


def _odd(value: int) -> int:
    return value if value % 2 == 1 else value + 1


def dark_residual_mask(gray: np.ndarray, inspect_mask: np.ndarray, params: InspectParams) -> np.ndarray:
    median = cv2.medianBlur(gray, 21)
    residual = cv2.subtract(median, gray)
    _, mask = cv2.threshold(residual, params.dark_residual_threshold, 255, cv2.THRESH_BINARY)
    return cv2.bitwise_and(mask, inspect_mask)


def stain_mask(image: np.ndarray, inspect_mask: np.ndarray, params: InspectParams) -> np.ndarray:
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    a = lab[:, :, 1].astype(np.int16)
    b = lab[:, :, 2].astype(np.int16)
    chroma = np.sqrt((a - 128) ** 2 + (b - 128) ** 2)
    inspected = chroma[inspect_mask > 0]
    if inspected.size == 0:
        return np.zeros(inspect_mask.shape, np.uint8)
    # Compare against the product median so a large stain is not absorbed by a local window.
    baseline = float(np.median(inspected))
    mask = ((chroma >= baseline + params.stain_chroma_threshold) & (inspect_mask > 0)).astype(np.uint8) * 255
    return mask


def texture_mask(gray: np.ndarray, inspect_mask: np.ndarray, params: InspectParams) -> np.ndarray:
    blur = cv2.GaussianBlur(gray, (0, 0), 1.2)
    highpass = gray.astype(np.float32) - blur.astype(np.float32)
    energy = cv2.blur(highpass * highpass, (21, 21))
    values = energy[inspect_mask > 0]
    if values.size == 0:
        return np.zeros_like(gray)
    median = float(np.median(values))
    mad = float(np.median(np.abs(values - median))) + 1e-6
    z = (energy - median) / (1.4826 * mad)
    raw = ((z < -params.texture_z_low) | (z > params.texture_z_high)).astype(np.uint8) * 255
    raw = cv2.bitwise_and(raw, inspect_mask)
    raw = cv2.morphologyEx(
        raw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    )
    raw = cv2.morphologyEx(
        raw, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
    )
    count, labels, stats, _ = cv2.connectedComponentsWithStats(raw)
    keep = np.zeros_like(raw)
    for index in range(1, count):
        if stats[index, cv2.CC_STAT_AREA] >= params.texture_min_area:
            keep[labels == index] = 255
    return keep


def reference_mask(
    gray: np.ndarray,
    product: np.ndarray,
    reference_bgr: np.ndarray,
    params: InspectParams,
) -> tuple[np.ndarray, list[dict], list[dict]]:
    if reference_bgr.shape[:2] != gray.shape:
        reference_bgr = cv2.resize(reference_bgr, (gray.shape[1], gray.shape[0]), interpolation=cv2.INTER_AREA)
    ref_gray = denoise_gray(to_gray(reference_bgr), params)
    ref_product = product_mask(ref_gray, params)
    _, sample_holes = expected_holes(gray, product, params)
    _, ref_holes = expected_holes(ref_gray, ref_product, params)
    diff = cv2.absdiff(gray, ref_gray)
    _, mask = cv2.threshold(diff, params.reference_diff_threshold, 255, cv2.THRESH_BINARY)
    mask = cv2.bitwise_and(mask, product)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    return mask, sample_holes, ref_holes


def clean_mask(mask: np.ndarray, params: InspectParams) -> np.ndarray:
    opened = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    closed = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, np.ones((_odd(5), _odd(5)), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(closed)
    keep = np.zeros_like(closed)
    for index in range(1, count):
        if stats[index, cv2.CC_STAT_AREA] >= params.min_region_area:
            keep[labels == index] = 255
    return keep


def regions_from_mask(mask: np.ndarray) -> list[dict]:
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    regions: list[dict] = []
    for contour in contours:
        area = float(cv2.contourArea(contour))
        if area <= 0:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        moments = cv2.moments(contour)
        if moments["m00"]:
            cx = moments["m10"] / moments["m00"]
            cy = moments["m01"] / moments["m00"]
        else:
            cx = x + w / 2
            cy = y + h / 2
        peri = float(cv2.arcLength(contour, True))
        circularity = 0.0 if peri == 0 else float(4 * np.pi * area / (peri * peri))
        (_, _), (rw, rh), _ = cv2.minAreaRect(contour)
        rect_aspect = max(rw, rh) / max(1.0, min(rw, rh))
        fill = area / max(1.0, rw * rh)
        regions.append(
            {
                "x": int(x),
                "y": int(y),
                "w": int(w),
                "h": int(h),
                "area_px": int(round(area)),
                "cx": round(float(cx), 2),
                "cy": round(float(cy), 2),
                "aspect": round(max(w, h) / max(1, min(w, h)), 3),
                "rect_aspect": round(float(rect_aspect), 3),
                "fill": round(float(fill), 3),
                "circularity": round(circularity, 3),
                "contour": [[int(pt[0][0]), int(pt[0][1])] for pt in contour[:: max(1, len(contour) // 40)]],
            }
        )
    regions.sort(key=lambda item: item["area_px"], reverse=True)
    return regions
