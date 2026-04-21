#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUTPUT_DIR="$ROOT_DIR/run_outputs/live_viz"
VIDEO_DEVICE="/dev/video4"
IMAGE_WIDTH="640"
IMAGE_HEIGHT="480"
PIXEL_FORMAT="mjpeg"
FRAMERATE="30"
TAG_FAMILY="0"
RVIZ_CONFIG="$ROOT_DIR/rviz/tagslam_live.rviz"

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
  --output-dir PATH       Output directory
  --rviz-config PATH      RViz config file
  -h, --help              Show this help
EOF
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
    --output-dir)
      OUTPUT_DIR="$2"
      shift 2
      ;;
    --rviz-config)
      RVIZ_CONFIG="$2"
      shift 2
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

LAUNCH_FILE="$ROOT_DIR/camera_calibration/live_pipeline_with_rviz.launch"
CALIBRATION_FILE="$ROOT_DIR/camera_calibration/cameras.yaml"
CAMERA_POSES_FILE="$ROOT_DIR/camera_calibration/camera_poses.yaml"
TAGSLAM_CONFIG_FILE="$ROOT_DIR/camera_calibration/tagslam.yaml"

exec roslaunch "$LAUNCH_FILE" \
  "video_device:=$VIDEO_DEVICE" \
  "image_width:=$IMAGE_WIDTH" \
  "image_height:=$IMAGE_HEIGHT" \
  "pixel_format:=$PIXEL_FORMAT" \
  "framerate:=$FRAMERATE" \
  "tag_family:=$TAG_FAMILY" \
  "output_dir:=$OUTPUT_DIR" \
  "outbag:=$OUTPUT_DIR/out.bag" \
  "calibration_file:=$CALIBRATION_FILE" \
  "camera_poses_file:=$CAMERA_POSES_FILE" \
  "tagslam_config_file:=$TAGSLAM_CONFIG_FILE" \
  "rviz_config:=$RVIZ_CONFIG"
