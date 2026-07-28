#!/usr/bin/env bash
# Re-download Epoch AI's public datasets into data/raw/epoch.
# Source: https://epoch.ai/data — CC-BY 4.0, credit Epoch AI.
set -euo pipefail
cd "$(dirname "$0")/.."
DEST=data/raw/epoch
mkdir -p "$DEST" && cd "$DEST"

for f in ai_models ai_companies ai_chip_components ai_chip_owners ai_chip_sales ml_hardware benchmark_data; do
  curl -sSLf -O "https://epoch.ai/data/${f}.zip" &
done
curl -sSLf -O "https://epoch.ai/data/data_centers/data_centers.zip" &
curl -sSLf -O "https://epoch.ai/data/gpu_clusters.csv" &
curl -sSLf -O "https://epoch.ai/data/polling_on_ai_usage_mar_2026.csv" &
wait

for z in *.zip; do unzip -qo "$z" -d "${z%.zip}"; done
echo "Epoch datasets refreshed in $DEST"
