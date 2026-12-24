# Computer Vision Quality Inspection

A local prototype that inspects product images, highlights suspected defect regions, and stores an auditable history. Results are **experimental detections**. This is not a production inspection system and not a certified accept/reject station.

## Problem

A reviewer needs to see how classical computer vision can inspect a product image: where the suspected defects are, how large they are relative to the inspected area, and how an acceptable part compares with a defective one. The useful output is an inspectable overlay and a stored report, with the limits of the method left visible.

## What it does

- Upload JPEG, PNG, WebP, or BMP images, with type, size, and decode checks
- Run a classical pipeline: normalization, denoise, thresholding, morphology, contours, and optional reference comparison
- Highlight suspected regions using source-image pixel coordinates
- Categorize findings and compute defect percentage as mask area over inspected area
- Compare acceptable and defective samples
- Generate JSON and printable HTML reports
- Keep inspection history in SQLite
- Evaluate a documented sample set, including failure cases

## Stack

- Python, OpenCV, NumPy, FastAPI, SQLite
- TypeScript, React, Vite
- No paid APIs and no GPU requirement

## Install

```bash
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
cd frontend && npm install
```

Copy `.env.example` to `.env` only if you want to override local paths or upload limits. No secrets are required.

## Run

Terminal 1:

```bash
cd backend
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Terminal 2:

```bash
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

Open http://127.0.0.1:5173

Or run `bash scripts/dev.sh`.

## Use

1. Choose a coupon sample or upload an image.
2. Keep the accepted coupon reference selected when inspecting coupon-like parts.
3. Run classical inspection and review the overlay, categories, and defect percentage.
4. Open Compare to inspect an acceptable coupon beside a scratched coupon.
5. Open History and Report to confirm the stored record.
6. Open Evaluation to see coupon successes and DAGM failure cases.

## Tests

```bash
cd backend
.venv/bin/pytest -q
cd ../frontend
npm run build
```

The backend tests cover fixture region counts, overlay size, defect-percentage math, rejected uploads, and history/report consistency.

## Architecture

See [docs/architecture.md](docs/architecture.md) and [docs/pipeline.md](docs/pipeline.md).

```text
Upload -> validation -> classical detectors -> regions, categories, defect ratio
                                         -> overlay image
                                         -> SQLite inspection record
UI: inspect, compare, history, report, evaluation
```

## Data

Schema bootstrap is automatic on API startup. Runtime files live under `backend/data/` and are not committed.

Sample packs:

- `samples/coupons/` — original MIT synthetic machined coupons with ground-truth masks
- `samples/dagm-class1/` — small CC BY 4.0 subset of DAGM 2007 Class 1

Dataset, license, and subset rules are in [docs/dataset.md](docs/dataset.md). The full DAGM corpus is not committed.

Regenerate coupons:

```bash
python3 scripts/generate_samples.py
```

Refresh the DAGM subset after downloading Class 1:

```bash
bash scripts/fetch_dagm_class1.sh
```

## Evaluation

See [docs/evaluation.md](docs/evaluation.md).

On the coupon pack, the classical pipeline with the accepted reference separated the demo defects from acceptable parts. On DAGM Class 1 texture images, classical residuals produced many false alarms and weak localization. Those failures are part of the product, not hidden.

A learned image-level classifier was measured on the held-out DAGM Class 1 Test split. It improved accuracy but did not clearly beat the classical inspector on F1 and did not produce overlays, so the shipped system remains classical. See [docs/learned_comparison.json](docs/learned_comparison.json).

## Screenshots

Captured from the running local application:

- [Inspect overlay](screenshots/inspect-overlay.png)
- [Compare acceptable and defective](screenshots/compare.png)
- [History](screenshots/history.png)
- [Evaluation with failure cases](screenshots/evaluation.png)

## Limitations

- Experimental detection only. Dispositions are demonstration labels.
- Tuned first for the synthetic coupon family. Other products need new thresholds or a reference image.
- Missing holes require a reference comparison.
- DAGM Class 1 texture defects are a documented failure case for this classical pipeline.
- No multi-user authentication. The local demo stores uploads on the same machine.
- The learned comparison is optional and is not used for live inspection.

## License

Application code and synthetic coupons: MIT.

DAGM subset images: CC BY 4.0. See [LICENSE](LICENSE) and [docs/dataset.md](docs/dataset.md).
