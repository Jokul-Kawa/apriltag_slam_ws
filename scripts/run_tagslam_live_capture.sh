#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUTPUT_DIR="$ROOT_DIR/run_outputs/live_capture"
VIDEO_DEVICE="/dev/video4"
IMAGE_WIDTH="640"
IMAGE_HEIGHT="480"
PIXEL_FORMAT="mjpeg"
FRAMERATE="30"
TAG_FAMILY="0"
WARMUP_SEC="8"
TAG_WAIT_TIMEOUT="20"
POST_DUMP_SEC="2"
KEEP_RUNNING="0"
LAUNCHER_PID=""

usage() {
  cat <<EOF
Usage: $(basename "$0") [options]

Options:
  --video-device PATH     Camera device, default /dev/video4
  --width N               Image width
  --height N              Image height
  --pixel-format FORMAT   usb_cam pixel format, default mjpeg
  --framerate N           Camera frame rate
  --tag-family N          AprilTag family id
  --warmup SEC            Seconds to wait before calling /tagslam/dump
  --wait-for-tag SEC      Wait up to SEC for a non-empty tag observation before dump
  --post-dump SEC         Seconds to wait after dump before stopping
  --output-dir PATH       Output directory
  --keep-running          Leave roslaunch running after dump
  -h, --help              Show this help
EOF
}

cleanup() {
  if [[ -n "$LAUNCHER_PID" ]] && kill -0 "$LAUNCHER_PID" >/dev/null 2>&1; then
    local pgid
    pgid="$(ps -o pgid= -p "$LAUNCHER_PID" | tr -d ' ')"
    if [[ -n "$pgid" ]]; then
      kill -INT "-$pgid" >/dev/null 2>&1 || true
    else
      kill -INT "$LAUNCHER_PID" >/dev/null 2>&1 || true
    fi
    wait "$LAUNCHER_PID" >/dev/null 2>&1 || true
  fi
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --video-device)
      VIDEO_DEVICE="$2"
      shift 2
      ;;
    --width)
      IMAGE_WIDTH="$2"
      shift 2
      ;;
    --height)
      IMAGE_HEIGHT="$2"
      shift 2
      ;;
    --pixel-format)
      PIXEL_FORMAT="$2"
      shift 2
      ;;
    --framerate)
      FRAMERATE="$2"
      shift 2
      ;;
    --tag-family)
      TAG_FAMILY="$2"
      shift 2
      ;;
    --warmup)
      WARMUP_SEC="$2"
      shift 2
      ;;
    --wait-for-tag)
      TAG_WAIT_TIMEOUT="$2"
      shift 2
      ;;
    --post-dump)
      POST_DUMP_SEC="$2"
      shift 2
      ;;
    --output-dir)
      OUTPUT_DIR="$2"
      shift 2
      ;;
    --keep-running)
      KEEP_RUNNING="1"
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

LOG_FILE="$OUTPUT_DIR/live_capture.log"
rm -f \
  "$OUTPUT_DIR/out.bag" \
  "$OUTPUT_DIR/poses.yaml" \
  "$OUTPUT_DIR/camera_poses.yaml" \
  "$OUTPUT_DIR/calibration.yaml" \
  "$OUTPUT_DIR/error_map.txt" \
  "$OUTPUT_DIR/tag_diagnostics.txt" \
  "$OUTPUT_DIR/time_diagnostics.txt" \
  "$ROS_HOME/tag_corners.txt" \
  "$LOG_FILE"

trap cleanup EXIT INT TERM

echo "Launching live TagSLAM into $OUTPUT_DIR"
setsid "$ROOT_DIR/scripts/run_tagslam_live.sh" \
  --video-device "$VIDEO_DEVICE" \
  --width "$IMAGE_WIDTH" \
  --height "$IMAGE_HEIGHT" \
  --pixel-format "$PIXEL_FORMAT" \
  --framerate "$FRAMERATE" \
  --tag-family "$TAG_FAMILY" \
  --output-dir "$OUTPUT_DIR" \
  >"$LOG_FILE" 2>&1 &
LAUNCHER_PID=$!

deadline=$((SECONDS + 20))
until rosservice info /tagslam/dump >/dev/null 2>&1; do
  if ! kill -0 "$LAUNCHER_PID" >/dev/null 2>&1; then
    echo "Live launch exited before /tagslam/dump became available." >&2
    echo "See $LOG_FILE" >&2
    exit 1
  fi
  if ((SECONDS >= deadline)); then
    echo "Timed out waiting for /tagslam/dump service." >&2
    echo "See $LOG_FILE" >&2
    exit 1
  fi
  sleep 1
done

echo "TagSLAM is up. Warming up for ${WARMUP_SEC}s."
sleep "$WARMUP_SEC"

detected="0"
if [[ "$TAG_WAIT_TIMEOUT" != "0" ]]; then
  echo "Waiting up to ${TAG_WAIT_TIMEOUT}s for a non-empty tag observation."
  detect_deadline=$((SECONDS + TAG_WAIT_TIMEOUT))
  while ((SECONDS < detect_deadline)); do
    if rg -q 'sees tags:[[:space:]]+[0-9]' "$LOG_FILE" 2>/dev/null; then
      detected="1"
      break
    fi
    if ! kill -0 "$LAUNCHER_PID" >/dev/null 2>&1; then
      echo "Live launch exited while waiting for a detected tag." >&2
      echo "See $LOG_FILE" >&2
      exit 1
    fi
    sleep 1
  done
fi

if [[ "$detected" == "1" ]]; then
  echo "Observed at least one detected tag. Dumping current state."
else
  echo "No detected tag was observed within the wait window. Dumping current state anyway."
fi

rosservice call /tagslam/dump >/dev/null
echo "Dump completed."

if [[ "$POST_DUMP_SEC" != "0" ]]; then
  sleep "$POST_DUMP_SEC"
fi

if [[ "$KEEP_RUNNING" == "0" ]]; then
  cleanup
  LAUNCHER_PID=""
fi

if [[ -f "$OUTPUT_DIR/poses.yaml" && -f "$OUTPUT_DIR/calibration.yaml" ]]; then
  detections="$(rg -c 'sees tags:[[:space:]]+[0-9]' "$LOG_FILE" 2>/dev/null || true)"
  echo "Saved results to $OUTPUT_DIR"
  echo "Non-empty detection lines: ${detections:-0}"
  exit 0
fi

echo "Dump call succeeded but expected output files were not found in $OUTPUT_DIR" >&2
echo "See $LOG_FILE" >&2
exit 1
