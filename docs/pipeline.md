# Classical pipeline

Default path for coupon-like parts:

1. Convert to grayscale and apply bilateral denoise.
2. Threshold the dark field to obtain the inspected product mask.
3. Detect expected circular holes and exclude them from the defect search.
4. Flag dark local residuals and chroma stains inside the remaining product area.
5. If a reference image is supplied, add a registered absolute-difference mask.
6. Open and close the mask, drop regions smaller than 18 px, and extract contours.
7. Categorize each region with documented shape rules.
8. Compute `defect_percent = 100 * defect_mask_area_px / inspected_area_px`.
9. Draw the overlay on a copy of the source image. Overlay width and height equal the source.

Texture-like images that fill the frame use a local texture-energy residual instead of the coupon hole rules.

## Categories

| Category | Rule |
| --- | --- |
| `scratch` | Minimum-area rectangle aspect ≥ 8 and fill ≥ 0.45 |
| `crack` | Minimum-area rectangle aspect ≥ 4, fill < 0.40, circularity < 0.45 |
| `pit` | Circularity ≥ 0.55, area ≤ 450 px, bounding-box aspect ≤ 1.8 |
| `stain` | Area ≥ 800 px and rectangle aspect < 3, or large low-variance region |
| `missing_feature` | Reference hole present, sample hole absent, region centroid inside that hole |
| `surface_anomaly` | Residual region that matches none of the rules above |

## Disposition

These labels are experimental.

- `accept`: defect percent < 0.08 and no findings
- `review`: defect percent ≥ 0.08, or only review-grade findings such as pits
- `reject`: defect percent ≥ 0.35, or any scratch, crack, stain, or missing feature

Thresholds are returned by `GET /api/config` and can be overridden per inspection.
