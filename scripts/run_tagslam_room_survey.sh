#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

exec "$ROOT_DIR/scripts/run_tagslam_room_mapping.sh" \
  --room-survey \
  --output-dir "$ROOT_DIR/run_outputs/live_room_survey" \
  "$@"
