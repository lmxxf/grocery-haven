#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
artifact_root="${CELLGEMMA_ARTIFACT_ROOT:-$HOME/work/ica-lens-qwen38-27b-v3/experiments/cellgemma_demo_20261204_artifacts}"
python_bin="${CELLGEMMA_PYTHON:-$artifact_root/runtime/.venv/bin/python}"
if [[ ! -x "$python_bin" ]]; then python_bin=python3; fi
"$python_bin" run_experiments.py --batch-size 4
"$python_bin" analyze.py
"$python_bin" prefix_audit.py
"$python_bin" validate_outputs.py
"$python_bin" build_report.py
"$python_bin" artifact_io.py
