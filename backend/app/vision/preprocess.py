"""Color, grayscale, and denoise steps."""

from __future__ import annotations

import cv2
import numpy as np

from .params import InspectParams


def normalize_bgr(image: np.ndarray) -> np.ndarray:
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    if image.shape[2] == 4:
        image = cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
    return image


def to_gray(image: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(normalize_bgr(image), cv2.COLOR_BGR2GRAY)


def clahe_gray(gray: np.ndarray) -> np.ndarray:
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(gray)


def denoise_gray(gray: np.ndarray, params: InspectParams) -> np.ndarray:
    diameter = params.denoise_diameter if params.denoise_diameter % 2 == 1 else params.denoise_diameter + 1
    return cv2.bilateralFilter(
        gray,
        diameter,
        params.denoise_sigma_color,
        params.denoise_sigma_space,
    )
