#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUTPUT_DIR="$ROOT_DIR/run_outputs/offline_example"
BAG_FILE="$ROOT_DIR/src/tagslam/example/example.bag"
MAX_FRAMES="100"
PLAYBACK_RATE="20.0"
TIMEOUT_SEC="20"
DRY_RUN="0"

usage() {
  cat <<EOF
Usage: $(basename "$0") [options]

Options:
  --bag PATH              Bag file to use
  --output-dir PATH       Output directory
  --max-frames N          Maximum number of frames to process
  --playback-rate RATE    Playback rate passed to TagSLAM
  --timeout SEC           Auto-stop roslaunch after SEC seconds (0 disables timeout)
  --dry-run               Print the resolved roslaunch command and exit
  -h, --help              Show this help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --bag)
      BAG_FILE="$2"
      shift 2
      ;;
    --output-dir)
      OUTPUT_DIR="$2"
      shift 2
      ;;
    --max-frames)
      MAX_FRAMES="$2"
      shift 2
      ;;
    --playback-rate)
      PLAYBACK_RATE="$2"
      shift 2
      ;;
    --timeout)
      TIMEOUT_SEC="$2"
      shift 2
      ;;
    --dry-run)
      DRY_RUN="1"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

if [[ ! -f /opt/ros/noetic/setup.bash ]]; then
  echo "ROS Noetic not found at /opt/ros/noetic/setup.bash" >&2
  exit 1
fi

# shellcheck disable=SC1091
source /opt/ros/noetic/setup.bash

if [[ ! -f "$ROOT_DIR/devel/setup.bash" ]]; then
  echo "Missing $ROOT_DIR/devel/setup.bash. Build the workspace first with: catkin build" >&2
  exit 1
fi

# shellcheck disable=SC1090
source "$ROOT_DIR/devel/setup.bash"

mkdir -p "$OUTPUT_DIR"
export ROS_HOME="$OUTPUT_DIR/ros_home"
mkdir -p "$ROS_HOME"
rm -f \
  "$OUTPUT_DIR/out.bag" \
  "$OUTPUT_DIR/poses.yaml" \
  "$OUTPUT_DIR/camera_poses.yaml" \
  "$OUTPUT_DIR/calibration.yaml" \
  "$OUTPUT_DIR/error_map.txt" \
  "$OUTPUT_DIR/tag_corners.txt" \
  "$OUTPUT_DIR/tag_diagnostics.txt" \
  "$OUTPUT_DIR/time_diagnostics.txt"

LAUNCH_FILE="$ROOT_DIR/camera_calibration/offline_example.launch"

CMD=(
  roslaunch "$LAUNCH_FILE"
  "bag:=$BAG_FILE"
  "output_dir:=$OUTPUT_DIR"
  "outbag:=$OUTPUT_DIR/out.bag"
  "max_number_of_frames:=$MAX_FRAMES"
  "playback_rate:=$PLAYBACK_RATE"
)

if [[ "$TIMEOUT_SEC" != "0" ]]; then
  CMD=(timeout "${TIMEOUT_SEC}s" "${CMD[@]}")
fi

echo "Output directory: $OUTPUT_DIR"
printf "Command:"
printf " %q" "${CMD[@]}"
printf "\n"

if [[ "$DRY_RUN" == "1" ]]; then
  exit 0
fi

set +e
"${CMD[@]}"
STATUS=$?
set -e

if [[ "$STATUS" -eq 124 && "$TIMEOUT_SEC" != "0" ]]; then
  if [[ -f "$OUTPUT_DIR/poses.yaml" && -f "$OUTPUT_DIR/error_map.txt" ]]; then
    echo "roslaunch hit the timeout after TagSLAM wrote its output files; treating this self-test as successful."
    exit 0
  fi
fi

exit "$STATUS"
