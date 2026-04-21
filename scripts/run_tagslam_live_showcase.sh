#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUTPUT_DIR="$ROOT_DIR/run_outputs/live_showcase"
VIDEO_DEVICE="/dev/video4"
IMAGE_WIDTH="640"
IMAGE_HEIGHT="480"
PIXEL_FORMAT="mjpeg"
FRAMERATE="30"
TAG_FAMILY="0"
TAG_MESH_FAMILY="36_11"
RVIZ_CONFIG="$ROOT_DIR/rviz/tagslam_showcase.rviz"
VEHICLE_MESH_NAME="hummingbird"
VEHICLE_LINK_NAME="camera_rig"
VEHICLE_YAW="0.0"
AUTO_CLEANUP="1"

usage() {
  cat <<EOF
Usage: $(basename "$0") [options]

Options:
  --video-device PATH       Camera device, default /dev/video4
  --width N                 Image width
  --height N                Image height
  --pixel-format FORMAT     usb_cam pixel format, default mjpeg
  --framerate N             Camera frame rate
  --tag-family N            AprilTag detector family id
  --tag-mesh-family NAME    Mesh family for tagslam_viz, default 36_11
  --vehicle-mesh NAME       Vehicle mesh name in tagslam_viz/urdf, default hummingbird
  --vehicle-link FRAME      TF frame for the vehicle mesh, default camera_rig
  --vehicle-yaw RAD         Extra yaw rotation for the vehicle mesh, default 0.0
  --no-cleanup              Do not stop older showcase processes before launch
  --output-dir PATH         Output directory
  --rviz-config PATH        RViz config file
  -h, --help                Show this help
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
    --tag-mesh-family)
      TAG_MESH_FAMILY="$2"
      shift 2
      ;;
    --vehicle-mesh)
      VEHICLE_MESH_NAME="$2"
      shift 2
      ;;
    --vehicle-link)
      VEHICLE_LINK_NAME="$2"
      shift 2
      ;;
    --vehicle-yaw)
      VEHICLE_YAW="$2"
      shift 2
      ;;
    --no-cleanup)
      AUTO_CLEANUP="0"
      shift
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

cleanup_existing_showcase() {
  # Stop older showcase runs so they don't keep /dev/video4 busy or
  # fight over the same ROS node names on localhost:11311.
  pkill -f "$ROOT_DIR/camera_calibration/live_pipeline_showcase.launch" 2>/dev/null || true
  pkill -f "/opt/ros/noetic/lib/usb_cam/usb_cam_node.*run_outputs/live_showcase" 2>/dev/null || true
  pkill -f "$ROOT_DIR/devel/.private/apriltag_ros/lib/apriltag_ros/apriltag_detector_node.*run_outputs/live_showcase" 2>/dev/null || true
  pkill -f "$ROOT_DIR/devel/.private/tagslam/lib/tagslam/tagslam_node.*run_outputs/live_showcase" 2>/dev/null || true
  pkill -f "/opt/ros/noetic/lib/rviz/rviz -d $ROOT_DIR/rviz/tagslam_showcase.rviz" 2>/dev/null || true
}

wait_for_device_free() {
  local tries=20
  local delay=0.5
  local i
  for ((i=0; i<tries; ++i)); do
    if ! fuser "$VIDEO_DEVICE" >/dev/null 2>&1; then
      return 0
    fi
    sleep "$delay"
  done
  return 1
}

if [[ "$AUTO_CLEANUP" == "1" ]]; then
  cleanup_existing_showcase
  wait_for_device_free || true
fi

if fuser "$VIDEO_DEVICE" >/dev/null 2>&1; then
  echo "Camera device $VIDEO_DEVICE is busy. Holders:" >&2
  fuser -v "$VIDEO_DEVICE" >&2 || true
  echo "Close the program using the camera, or rerun after it exits." >&2
  exit 1
fi

mkdir -p "$OUTPUT_DIR"
export ROS_HOME="$OUTPUT_DIR/ros_home"
mkdir -p "$ROS_HOME/camera_info"

CALIBRATION_FILE="$ROOT_DIR/camera_calibration/cameras.yaml"
CAMERA_POSES_FILE="$ROOT_DIR/camera_calibration/camera_poses.yaml"
TAGSLAM_CONFIG_FILE="$ROOT_DIR/camera_calibration/tagslam_showcase.yaml"
LAUNCH_FILE="$ROOT_DIR/camera_calibration/live_pipeline_showcase.launch"

python3 "$ROOT_DIR/scripts/write_usb_cam_calibration.py" \
  --input "$CALIBRATION_FILE" \
  --output "$ROS_HOME/camera_info/head_camera.yaml" \
  --camera-key "cam0" \
  --camera-name "head_camera"

exec roslaunch "$LAUNCH_FILE" \
  "video_device:=$VIDEO_DEVICE" \
  "image_width:=$IMAGE_WIDTH" \
  "image_height:=$IMAGE_HEIGHT" \
  "pixel_format:=$PIXEL_FORMAT" \
  "framerate:=$FRAMERATE" \
  "tag_family:=$TAG_FAMILY" \
  "tag_mesh_family:=$TAG_MESH_FAMILY" \
  "vehicle_mesh_name:=$VEHICLE_MESH_NAME" \
  "vehicle_link_name:=$VEHICLE_LINK_NAME" \
  "vehicle_yaw:=$VEHICLE_YAW" \
  "output_dir:=$OUTPUT_DIR" \
  "outbag:=$OUTPUT_DIR/out.bag" \
  "calibration_file:=$CALIBRATION_FILE" \
  "camera_poses_file:=$CAMERA_POSES_FILE" \
  "tagslam_config_file:=$TAGSLAM_CONFIG_FILE" \
  "rviz_config:=$RVIZ_CONFIG"
