"""Documented and adjustable inspection thresholds."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass
class InspectParams:
    denoise_diameter: int = 7
    denoise_sigma_color: float = 40.0
    denoise_sigma_space: float = 40.0
    product_threshold: int = 60
    dark_residual_threshold: int = 16
    stain_chroma_threshold: int = 8
    reference_diff_threshold: int = 22
    min_region_area: int = 18
    hole_min_area: int = 700
    hole_max_area: int = 2500
    hole_max_aspect: float = 1.35
    texture_z_low: float = 1.8
    texture_z_high: float = 2.6
    texture_min_area: int = 120
    review_percent: float = 0.08
    reject_percent: float = 0.35

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_mapping(cls, raw: dict | None) -> "InspectParams":
        params = cls()
        if not raw:
            return params
        for key, value in raw.items():
            if hasattr(params, key) and value is not None:
                current = getattr(params, key)
                setattr(params, key, type(current)(value))
        return params
