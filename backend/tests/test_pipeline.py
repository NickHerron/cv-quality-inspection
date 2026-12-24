from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from app.vision.params import InspectParams
from app.vision.pipeline import inspect_image

SAMPLES = Path(__file__).resolve().parents[2] / "samples" / "coupons" / "images"
MASKS = Path(__file__).resolve().parents[2] / "samples" / "coupons" / "masks"


def _load(name: str):
    image = cv2.imread(str(SAMPLES / name), cv2.IMREAD_COLOR)
    assert image is not None
    return image


def test_overlay_matches_source_size_and_coordinates():
    image = _load("coupon-scratch.png")
    result = inspect_image(image)
    assert result.overlay_bgr.shape == image.shape
    assert result.width == image.shape[1]
    assert result.height == image.shape[0]
    for region in result.regions:
        assert 0 <= region["x"] < result.width
        assert 0 <= region["y"] < result.height
        assert region["x"] + region["w"] <= result.width
        assert region["y"] + region["h"] <= result.height


def test_defect_percent_is_mask_area_over_inspected_area():
    image = _load("coupon-stain.png")
    result = inspect_image(image)
    expected = 100.0 * result.defect_area_px / result.inspected_area_px
    assert result.defect_percent == round(expected, 4)
    mask_area = int(np.count_nonzero((result.defect_mask > 0) & (result.product_mask > 0)))
    assert mask_area == result.defect_area_px


def test_fixture_region_counts_and_categories():
    reference = _load("coupon-good-ref.png")
    cases = {
        "coupon-good.png": (0, set(), "accept"),
        "coupon-scratch.png": (1, {"scratch"}, "reject"),
        "coupon-pits.png": (3, {"pit"}, "review"),
        "coupon-stain.png": (1, {"stain"}, "reject"),
        "coupon-crack.png": (1, {"crack"}, "reject"),
        "coupon-missing-hole.png": (1, {"missing_feature"}, "reject"),
    }
    for name, (count, categories, disposition) in cases.items():
        result = inspect_image(_load(name), reference_bgr=reference)
        assert len(result.regions) == count, name
        assert set(result.categories) == categories, name
        assert result.disposition == disposition, name


def test_acceptable_reference_is_not_forced_into_a_defect_category():
    reference = _load("coupon-good-ref.png")
    result = inspect_image(reference, reference_bgr=reference)
    assert result.disposition == "accept"
    assert result.categories == []
    assert result.defect_percent < InspectParams().review_percent


def test_scratch_mask_overlaps_ground_truth():
    image = _load("coupon-scratch.png")
    truth = cv2.imread(str(MASKS / "coupon-scratch.png"), cv2.IMREAD_GRAYSCALE)
    result = inspect_image(image)
    inter = np.logical_and(result.defect_mask > 0, truth > 0).sum()
    union = np.logical_or(result.defect_mask > 0, truth > 0).sum()
    assert union > 0
    assert inter / union >= 0.35
