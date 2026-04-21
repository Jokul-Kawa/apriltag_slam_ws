#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

exec "$ROOT_DIR/scripts/run_tagslam_room_mapping.sh" \
  --precision-test \
  --precision-stop-detect-radius 0.12 \
  --precision-stop-detect-drift 0.08 \
  --precision-stop-visible-ratio 0.30 \
  --room-survey \
  --no-room-layout \
  "$@"
