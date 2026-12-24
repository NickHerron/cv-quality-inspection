#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${1:-/tmp/datasets}"
mkdir -p "$DEST"
curl -L --fail --retry 4 --retry-delay 4 \
  -o "$DEST/Class1.zip" \
  "https://zenodo.org/records/12750201/files/Class1.zip?download=1"
unzip -o "$DEST/Class1.zip" -d "$DEST/dagm"
python3 "$ROOT/scripts/prepare_dagm_subset.py"
echo "DAGM Class 1 subset is ready under samples/dagm-class1"
