# Architecture

```text
Browser UI (React + Vite)
        |
        |  /api
        v
FastAPI
  upload validation
  sample catalog
  inspection service
        |
        +--> classical vision pipeline (OpenCV + NumPy)
        |      normalize -> denoise -> product mask
        |      residual / stain / texture / reference difference
        |      morphology -> contours -> categories
        |      overlay in source pixel coordinates
        |
        +--> SQLite history
        +--> overlay PNGs
        +--> JSON / HTML reports
```

Frontend responsibilities: upload, sample selection, overlay review, comparison, history, reports, and evaluation display.

Backend responsibilities: validation, inspection math, persistence, and report assembly.

The vision pipeline is a separate package so fixture tests can run without the UI.
