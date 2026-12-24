"""End-to-end classical inspection."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from .categorize import apply_categories, disposition_for
from .detect import (
    clean_mask,
    dark_residual_mask,
    reference_mask,
    regions_from_mask,
    stain_mask,
    texture_mask,
)
from .overlay import render_overlay
from .params import InspectParams
from .preprocess import denoise_gray, normalize_bgr, to_gray
from .segment import expected_holes, product_mask


@dataclass
class InspectionResult:
    width: int
    height: int
    inspected_area_px: int
    defect_area_px: int
    defect_percent: float
    regions: list[dict]
    overlay_bgr: np.ndarray
    defect_mask: np.ndarray
    product_mask: np.ndarray
    mode: str
    holes: list[dict]
    reference_holes: list[dict]
    disposition: str
    categories: list[str]


def _uses_coupon_geometry(product: np.ndarray) -> bool:
    coverage = float(np.count_nonzero(product)) / float(product.size)
    return 0.15 <= coverage <= 0.98


def inspect_image(
    image_bgr: np.ndarray,
    params: InspectParams | None = None,
    reference_bgr: np.ndarray | None = None,
) -> InspectionResult:
    params = params or InspectParams()
    image = normalize_bgr(image_bgr)
    height, width = image.shape[:2]
    gray = denoise_gray(to_gray(image), params)
    product = product_mask(gray, params)
    holes_mask, holes = expected_holes(gray, product, params)
    inspect_mask = cv2.bitwise_and(product, cv2.bitwise_not(holes_mask))
    coupon_mode = _uses_coupon_geometry(product)

    if coupon_mode:
        mask = cv2.bitwise_or(
            dark_residual_mask(gray, inspect_mask, params),
            stain_mask(image, inspect_mask, params),
        )
        mode = "coupon-classical"
    else:
        mask = texture_mask(gray, product, params)
        mode = "texture-classical"
        inspect_mask = product

    ref_holes: list[dict] = []
    if reference_bgr is not None:
        ref_diff, holes, ref_holes = reference_mask(gray, product, reference_bgr, params)
        mask = cv2.bitwise_or(mask, ref_diff)
        mode = f"{mode}+reference"

    mask = clean_mask(mask, params)
    mask = cv2.bitwise_and(mask, product)
    regions = apply_categories(regions_from_mask(mask), image, holes, ref_holes)
    categories = sorted({region["category"] for region in regions})

    inspected_area = int(np.count_nonzero(product))
    defect_area = int(np.count_nonzero((mask > 0) & (product > 0)))
    defect_percent = 0.0 if inspected_area == 0 else 100.0 * defect_area / inspected_area
    disposition = disposition_for(defect_percent, categories, params)
    overlay = render_overlay(image, regions, product, mask)
    if overlay.shape[1] != width or overlay.shape[0] != height:
        raise RuntimeError("Overlay coordinates must match the source image size.")
    return InspectionResult(
        width=width,
        height=height,
        inspected_area_px=inspected_area,
        defect_area_px=defect_area,
        defect_percent=round(defect_percent, 4),
        regions=regions,
        overlay_bgr=overlay,
        defect_mask=mask,
        product_mask=product,
        mode=mode,
        holes=holes,
        reference_holes=ref_holes,
        disposition=disposition,
        categories=categories,
    )
