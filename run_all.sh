#!/usr/bin/env bash
set -euo pipefail

# Usage:
#   bash run_all.sh /path/to/physionet_derived_data
# Or regenerate figures from the included aggregate tables:
#   python3 scripts/02_generate_figures.py

if [ "${1:-}" != "" ]; then
  export DATA_DIR="$1"
  echo "[1/2] Running all-ICU dual-database statistical pipeline..."
  python3 scripts/01_run_all_icu_analyses.py
else
  echo "[1/2] No DATA_DIR provided; using precomputed aggregate tables in results/tables/."
fi

echo "[2/2] Generating Critical Care figures (Times New Roman, 300 dpi)..."
python3 scripts/02_generate_figures.py
echo "Done. Outputs saved to results/tables/ and results/figures/."
