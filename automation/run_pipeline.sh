#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"

echo "[1/2] Running automated unit & data-integrity tests..."
python -m pytest -v tests/

echo "[2/2] Building RRG snapshot & upserting into Neon Postgres (if configured)..."
python -m src.engine.build_snapshot

SNAPSHOT_FILE="${REPO_ROOT}/data/rrg_snapshot.json"
if [[ -f "${SNAPSHOT_FILE}" ]]; then
  SIZE_BYTES="$(wc -c < "${SNAPSHOT_FILE}" | tr -d ' ')"
  echo "Pipeline complete: data/rrg_snapshot.json (${SIZE_BYTES} bytes)"
else
  echo "ERROR: data/rrg_snapshot.json was not generated." >&2
  exit 1
fi
