"""Inspection report assembly from stored history records."""

from __future__ import annotations

from html import escape

from . import config


def report_payload(record: dict) -> dict:
    categories = sorted({finding.get("category", "unclassified") for finding in record["findings"]})
    return {
        "id": record["id"],
        "created_at": record["created_at"],
        "experimental": True,
        "experimental_label": config.EXPERIMENTAL_LABEL,
        "source_kind": record["source_kind"],
        "source_id": record["source_id"],
        "source_name": record["source_name"],
        "reference_kind": record.get("reference_kind"),
        "reference_id": record.get("reference_id"),
        "width": record["width"],
        "height": record["height"],
        "inspected_area_px": record["inspected_area_px"],
        "defect_area_px": record["defect_area_px"],
        "defect_percent": record["defect_percent"],
        "defect_percent_formula": "100 * defect_mask_area_px / inspected_area_px",
        "disposition": record["disposition"],
        "finding_count": record["finding_count"],
        "categories": categories,
        "findings": record["findings"],
        "params": record["params"],
        "overlay_url": f"/api/inspections/{record['id']}/overlay",
        "source_image_url": (
            f"/api/uploads/{record['source_id']}/image"
            if record["source_kind"] == "upload"
            else f"/api/samples/{record['source_id']}/image"
        ),
    }


def report_html(record: dict) -> str:
    payload = report_payload(record)
    rows = []
    for index, finding in enumerate(payload["findings"], start=1):
        rows.append(
            "<tr>"
            f"<td>{index}</td>"
            f"<td>{escape(str(finding.get('category', 'unclassified')))}</td>"
            f"<td>{finding['x']}, {finding['y']}</td>"
            f"<td>{finding['w']} × {finding['h']}</td>"
            f"<td>{finding['area_px']}</td>"
            "</tr>"
        )
    finding_table = (
        "<table><thead><tr><th>#</th><th>Category</th><th>Origin (px)</th>"
        "<th>Size (px)</th><th>Area (px)</th></tr></thead><tbody>"
        + ("".join(rows) if rows else "<tr><td colspan='5'>No findings</td></tr>")
        + "</tbody></table>"
    )
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Inspection report {escape(payload['id'])}</title>
  <style>
    body {{ font-family: Georgia, serif; margin: 32px; color: #1c1c1c; }}
    .banner {{ border: 1px solid #8a4a24; padding: 10px 12px; background: #f7ebe3; }}
    table {{ border-collapse: collapse; width: 100%; margin-top: 16px; }}
    th, td {{ border: 1px solid #ccc; padding: 6px 8px; text-align: left; }}
    img {{ max-width: 640px; border: 1px solid #ccc; }}
  </style>
</head>
<body>
  <p class="banner">{escape(payload['experimental_label'])}</p>
  <h1>Inspection report</h1>
  <p>Report ID {escape(payload['id'])} · stored {escape(payload['created_at'])} UTC</p>
  <p>Source: {escape(payload['source_name'])} ({escape(payload['source_kind'])})</p>
  <p>Image size: {payload['width']} × {payload['height']} px</p>
  <p>Experimental disposition: {escape(payload['disposition'])}</p>
  <p>Defect percentage: {payload['defect_percent']:.4f}% =
     100 × {payload['defect_area_px']} / {payload['inspected_area_px']} px</p>
  <p>Categories: {escape(', '.join(payload['categories']) or 'none')}</p>
  <h2>Overlay</h2>
  <img src="{escape(payload['overlay_url'])}" alt="Inspection overlay" />
  <h2>Findings</h2>
  {finding_table}
  <p>This report repeats the stored inspection record. It is not a certified quality release.</p>
</body>
</html>
"""
