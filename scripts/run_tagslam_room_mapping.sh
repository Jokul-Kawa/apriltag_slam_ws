#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEFAULT_OUTPUT_DIR="$ROOT_DIR/run_outputs/live_room"
OUTPUT_DIR="$DEFAULT_OUTPUT_DIR"
VIDEO_DEVICE="/dev/video4"
IMAGE_WIDTH="640"
IMAGE_HEIGHT="480"
PIXEL_FORMAT="mjpeg"
FRAMERATE="30"
TAG_FAMILY="0"
BLACK_BORDER="1"
APRILTAG_TYPE="1"
APRILTAG_DECIMATE="1"
APRILTAG_NTHREADS="4"
ANCHOR_TAG_ID="38"
IGNORED_TAG_IDS="2,5"
FILTERED_TAG_TOPIC="/usb_cam/tags_filtered"
RVIZ_CONFIG="$ROOT_DIR/rviz/tagslam_room.rviz"
AUTO_CLEANUP="1"
SHOW_DETECTION_WINDOW="true"
SHOW_ROOM_SURVEY="false"
SHOW_ROOM_LAYOUT="true"
ROOM_LAYOUT_MIN_WALL_TAG_HEIGHT="0.05"
ROOM_LAYOUT_MIN_WALL_NORMAL_XY="0.45"
ENABLE_ORBSLAM="true"
ORBSLAM_USE_VIEWER="false"
ROOM_LAYOUT_EXPORT_ENABLED="true"
ROOM_LAYOUT_EXPORT_FORMATS="json,csv,png,geojson"
TRAJECTORY_BRIDGE_ALLOW_SOFT_RECOVERY="true"
TRAJECTORY_BRIDGE_INTERPOLATE_ODOM="true"
TRAJECTORY_BLIND_EXTRAPOLATION_ENABLED="true"
TAGSLAM_RESPAWN="true"
OPTIMIZER_SOFT_RECOVERY="true"
OPTIMIZER_SOFT_RECOVERY_VISIBLE_TAGS="2"
ROS_MASTER_PORT=""
OUTPUT_DIR_WAS_SET="0"
PRECISION_TEST="0"
EXPECTED_DISTANCES=""
EXPECTED_TAG_PAIRS=""
PRECISION_STATUS_PERIOD="5.0"
PRECISION_STATIONARY_SEC="2.0"
PRECISION_STATIONARY_RADIUS="0.03"
PRECISION_STATIONARY_DETECTION_RADIUS="0.10"
PRECISION_STATIONARY_DETECTION_DISPLACEMENT="0.06"
PRECISION_STATIONARY_MIN_VISIBLE_RATIO="0.50"
PRECISION_MIN_LOOP_DISTANCE="1.0"
ROSLAUNCH_PID=""
MONITOR_PID=""
PRECISION_CLEANED_UP="0"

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
  --black-border N          AprilTag black border in bits, default 1
  --apriltag-type N         AprilTag detector type, 0=MIT 1=Umich, default 1
  --apriltag-decimate N     AprilTag decimation factor, default 1
  --apriltag-nthreads N     AprilTag detector threads, default 4
  --anchor-tag-id N         Floor anchor tag id, default 38
  --ignored-tag-ids CSV     Comma separated tag ids to ignore, default 2,5
  --precision-test          Enable precision test mode and write summary files
  --expected-distances CSV  Expected distances between checkpoints, e.g. 1.0,1.5,2.0
  --expected-tag-pairs CSV  Expected tag pair distances, e.g. 31-38:1.5,31-42:2.2
  --precision-status-sec N  Precision monitor log period, default 5.0
  --precision-stop-sec N    Stationary checkpoint hold time, default 2.0
  --precision-stop-radius M Strict stationary radius in meters, default 0.03
  --precision-stop-detect-radius M
                          Handheld stationary detection radius in meters, default 0.10
  --precision-stop-detect-drift M
                          Handheld stationary start-end drift in meters, default 0.06
  --precision-stop-visible-ratio V
                          Minimum visible-tag sample ratio for a stationary checkpoint, default 0.50
  --precision-min-loop M    Minimum path length before loop error is treated as meaningful
  --room-survey             Enable room survey markers in RViz
  --no-room-layout          Disable derived room layout markers and exports
  --room-layout-min-wall-tag-height M
                           Minimum wall-tag center height in meters, default 0.05
  --room-layout-min-wall-normal-xy V
                           Minimum XY wall-normal strength, default 0.45
  --disable-orbslam         Disable ORB-SLAM3 visual tracking helper
  --orb-viewer              Enable ORB-SLAM3 viewer window
  --no-survey-export        Disable survey JSON/CSV/PNG exports
  --export-formats LIST     Export formats, default json,csv,png,geojson
  --no-soft-recovery        Disable soft relocalization recovery in sparse relay
  --no-bridge-interpolate   Disable sparse bridge odom interpolation
  --no-blind-extrapolation  Disable blind extrapolation fallback
  --no-tagslam-respawn      Disable automatic tagslam node respawn
  --no-optimizer-soft-recovery
                           Disable low-constraint graph rollback in tagslam
  --soft-recovery-visible-tags N
                           Start rollback checkpointing when <= N tags visible
  --ros-master-port N      ROS master port for this run, default auto-pick free port
  --no-detection-window     Do not open the separate tag detection window
  --no-cleanup              Do not stop older room-mapping processes before launch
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
    --black-border)
      BLACK_BORDER="$2"
      shift 2
      ;;
    --apriltag-type)
      APRILTAG_TYPE="$2"
      shift 2
      ;;
    --apriltag-decimate)
      APRILTAG_DECIMATE="$2"
      shift 2
      ;;
    --apriltag-nthreads)
      APRILTAG_NTHREADS="$2"
      shift 2
      ;;
    --anchor-tag-id)
      ANCHOR_TAG_ID="$2"
      shift 2
      ;;
    --ignored-tag-ids)
      IGNORED_TAG_IDS="$2"
      shift 2
      ;;
    --precision-test)
      PRECISION_TEST="1"
      shift
      ;;
    --expected-distances)
      EXPECTED_DISTANCES="$2"
      shift 2
      ;;
    --expected-tag-pairs)
      EXPECTED_TAG_PAIRS="$2"
      shift 2
      ;;
    --precision-status-sec)
      PRECISION_STATUS_PERIOD="$2"
      shift 2
      ;;
    --precision-stop-sec)
      PRECISION_STATIONARY_SEC="$2"
      shift 2
      ;;
    --precision-stop-radius)
      PRECISION_STATIONARY_RADIUS="$2"
      shift 2
      ;;
    --precision-stop-detect-radius)
      PRECISION_STATIONARY_DETECTION_RADIUS="$2"
      shift 2
      ;;
    --precision-stop-detect-drift)
      PRECISION_STATIONARY_DETECTION_DISPLACEMENT="$2"
      shift 2
      ;;
    --precision-stop-visible-ratio)
      PRECISION_STATIONARY_MIN_VISIBLE_RATIO="$2"
      shift 2
      ;;
    --precision-min-loop)
      PRECISION_MIN_LOOP_DISTANCE="$2"
      shift 2
      ;;
    --room-survey)
      SHOW_ROOM_SURVEY="true"
      shift
      ;;
    --no-room-layout)
      SHOW_ROOM_LAYOUT="false"
      shift
      ;;
    --room-layout-min-wall-tag-height)
      ROOM_LAYOUT_MIN_WALL_TAG_HEIGHT="$2"
      shift 2
      ;;
    --room-layout-min-wall-normal-xy)
      ROOM_LAYOUT_MIN_WALL_NORMAL_XY="$2"
      shift 2
      ;;
    --disable-orbslam)
      ENABLE_ORBSLAM="false"
      shift
      ;;
    --orb-viewer)
      ORBSLAM_USE_VIEWER="true"
      shift
      ;;
    --no-survey-export)
      ROOM_LAYOUT_EXPORT_ENABLED="false"
      shift
      ;;
    --export-formats)
      ROOM_LAYOUT_EXPORT_FORMATS="$2"
      shift 2
      ;;
    --no-soft-recovery)
      TRAJECTORY_BRIDGE_ALLOW_SOFT_RECOVERY="false"
      shift
      ;;
    --no-bridge-interpolate)
      TRAJECTORY_BRIDGE_INTERPOLATE_ODOM="false"
      shift
      ;;
    --no-blind-extrapolation)
      TRAJECTORY_BLIND_EXTRAPOLATION_ENABLED="false"
      shift
      ;;
    --no-tagslam-respawn)
      TAGSLAM_RESPAWN="false"
      shift
      ;;
    --no-optimizer-soft-recovery)
      OPTIMIZER_SOFT_RECOVERY="false"
      shift
      ;;
    --soft-recovery-visible-tags)
      OPTIMIZER_SOFT_RECOVERY_VISIBLE_TAGS="$2"
      shift 2
      ;;
    --ros-master-port)
      ROS_MASTER_PORT="$2"
      shift 2
      ;;
    --no-detection-window)
      SHOW_DETECTION_WINDOW="false"
      shift
      ;;
    --no-cleanup)
      AUTO_CLEANUP="0"
      shift
      ;;
    --output-dir)
      OUTPUT_DIR="$2"
      OUTPUT_DIR_WAS_SET="1"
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

pick_ros_master_port() {
  local port
  for port in $(seq 11331 11360); do
    if ! ss -H -ltn "( sport = :$port )" 2>/dev/null | grep -q .; then
      echo "$port"
      return 0
    fi
  done
  return 1
}

make_absolute_path() {
  local path="$1"
  if command -v realpath >/dev/null 2>&1; then
    realpath -m "$path"
  else
    python3 -c 'import os, sys; print(os.path.abspath(sys.argv[1]))' "$path"
  fi
}

if [[ "$PRECISION_TEST" == "1" && "$OUTPUT_DIR_WAS_SET" == "0" ]]; then
  OUTPUT_DIR="$ROOT_DIR/run_outputs/precision_tests/$(date +%Y%m%d_%H%M%S)"
fi

OUTPUT_DIR="$(make_absolute_path "$OUTPUT_DIR")"

cleanup_existing_room() {
  pkill -f "$ROOT_DIR/camera_calibration/live_pipeline_room.launch" 2>/dev/null || true
  pkill -f "/opt/ros/noetic/lib/usb_cam/usb_cam_node.*run_outputs/live_room" 2>/dev/null || true
  pkill -f "$ROOT_DIR/devel/.private/apriltag_ros/lib/apriltag_ros/apriltag_detector_node.*run_outputs/live_room" 2>/dev/null || true
  pkill -f "$ROOT_DIR/devel/.private/tagslam/lib/tagslam/tagslam_node.*run_outputs/live_room" 2>/dev/null || true
  pkill -f "room_outline_from_tf.py" 2>/dev/null || true
  pkill -f "tracking_alert_monitor.py" 2>/dev/null || true
  pkill -f "room_survey_from_tf.py" 2>/dev/null || true
  pkill -f "filter_apriltag_ids.py" 2>/dev/null || true
  pkill -f "path_axes_from_path.py" 2>/dev/null || true
  pkill -f "orbslam3_mono_launcher.py" 2>/dev/null || true
  pkill -f "fused_localization_monitor.py" 2>/dev/null || true
  pkill -f "room_layout_builder.py" 2>/dev/null || true
  pkill -f "/opt/ros/noetic/lib/topic_tools/throttle messages /usb_cam/disp" 2>/dev/null || true
  pkill -f "/opt/ros/noetic/lib/rosbag/record.*live_debug.bag" 2>/dev/null || true
  pkill -f "$ROOT_DIR/external/ORB_SLAM3/Examples/ROS/ORB_SLAM3/Mono" 2>/dev/null || true
  pkill -f "$ROOT_DIR/scripts/precision_test_monitor.py" 2>/dev/null || true
  pkill -f "/opt/ros/noetic/lib/rviz/rviz -d $ROOT_DIR/rviz/tagslam_room.rviz" 2>/dev/null || true
  pkill -f "/opt/ros/noetic/lib/image_view/image_view" 2>/dev/null || true
  pkill -f "/opt/ros/noetic/lib/topic_tools/throttle messages /usb_cam/tags" 2>/dev/null || true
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
  cleanup_existing_room
  wait_for_device_free || true
fi

if fuser "$VIDEO_DEVICE" >/dev/null 2>&1; then
  echo "Camera device $VIDEO_DEVICE is busy. Holders:" >&2
  fuser -v "$VIDEO_DEVICE" >&2 || true
  echo "Close the program using the camera, or rerun after it exits." >&2
  exit 1
fi

stop_roslaunch() {
  local signal="${1:-TERM}"
  if [[ -n "$ROSLAUNCH_PID" ]] && kill -0 "$ROSLAUNCH_PID" >/dev/null 2>&1; then
    kill "-$signal" "$ROSLAUNCH_PID" >/dev/null 2>&1 || true
    wait "$ROSLAUNCH_PID" 2>/dev/null || true
  fi
}

stop_precision_monitor() {
  if [[ -n "$MONITOR_PID" ]] && kill -0 "$MONITOR_PID" >/dev/null 2>&1; then
    kill -INT "$MONITOR_PID" >/dev/null 2>&1 || true
    wait "$MONITOR_PID" 2>/dev/null || true
  fi
}

cleanup_precision_children() {
  if [[ "$PRECISION_CLEANED_UP" == "1" ]]; then
    return
  fi
  PRECISION_CLEANED_UP="1"
  stop_roslaunch "${1:-TERM}"
  stop_precision_monitor
}

handle_precision_interrupt() {
  cleanup_precision_children INT
  exit 130
}

run_precision_postprocess() {
  local accuracy_out
  accuracy_out="$OUTPUT_DIR/accuracy_eval.txt"

  if [[ -f "$OUTPUT_DIR/out.bag" ]]; then
    python3 "$ROOT_DIR/scripts/evaluate_tagslam_accuracy.py" \
      "$OUTPUT_DIR/out.bag" \
      --odom-topic /tagslam/odom/body_camera_rig \
      --no-plot >"$accuracy_out" 2>&1 || true
  fi

  if [[ -f "$OUTPUT_DIR/precision_test_summary.txt" ]]; then
    echo
    cat "$OUTPUT_DIR/precision_test_summary.txt"
  fi

  if [[ -f "$accuracy_out" ]]; then
    echo
    cat "$accuracy_out"
  fi
}

mkdir -p "$OUTPUT_DIR"
export ROS_HOME="$OUTPUT_DIR/ros_home"
mkdir -p "$ROS_HOME/camera_info"

if [[ -z "$ROS_MASTER_PORT" ]]; then
  ROS_MASTER_PORT="$(pick_ros_master_port)" || {
    echo "Failed to find a free ROS master port in 11331-11360" >&2
    exit 1
  }
fi
export ROS_MASTER_URI="http://localhost:$ROS_MASTER_PORT"
printf '%s\n' "$ROS_MASTER_URI" >"$OUTPUT_DIR/ros_master_uri.txt"
echo "Using ROS master: $ROS_MASTER_URI"

CALIBRATION_FILE="$ROOT_DIR/camera_calibration/cameras.yaml"
CAMERA_POSES_FILE="$ROOT_DIR/camera_calibration/camera_poses.yaml"
TAGSLAM_CONFIG_FILE="$ROOT_DIR/camera_calibration/tagslam_room.yaml"
ORBSLAM_SETTINGS_FILE="$ROOT_DIR/camera_calibration/orbslam3_mono_room.yaml"
ORBSLAM_VOCABULARY="$ROOT_DIR/external/ORB_SLAM3/Vocabulary/ORBvoc.txt"
ORBSLAM_BINARY="$ROOT_DIR/external/ORB_SLAM3/Examples/ROS/ORB_SLAM3/Mono"
LAUNCH_FILE="$ROOT_DIR/camera_calibration/live_pipeline_room.launch"

python3 "$ROOT_DIR/scripts/write_usb_cam_calibration.py" \
  --input "$CALIBRATION_FILE" \
  --output "$ROS_HOME/camera_info/head_camera.yaml" \
  --camera-key "cam0" \
  --camera-name "head_camera"

if [[ "$PRECISION_TEST" != "1" ]]; then
  exec roslaunch "$LAUNCH_FILE" \
    "video_device:=$VIDEO_DEVICE" \
    "image_width:=$IMAGE_WIDTH" \
    "image_height:=$IMAGE_HEIGHT" \
    "pixel_format:=$PIXEL_FORMAT" \
    "framerate:=$FRAMERATE" \
    "tag_family:=$TAG_FAMILY" \
    "black_border:=$BLACK_BORDER" \
    "apriltag_type:=$APRILTAG_TYPE" \
    "apriltag_decimate:=$APRILTAG_DECIMATE" \
    "apriltag_nthreads:=$APRILTAG_NTHREADS" \
    "output_dir:=$OUTPUT_DIR" \
    "outbag:=$OUTPUT_DIR/out.bag" \
    "calibration_file:=$CALIBRATION_FILE" \
    "camera_poses_file:=$CAMERA_POSES_FILE" \
    "tagslam_config_file:=$TAGSLAM_CONFIG_FILE" \
    "rviz_config:=$RVIZ_CONFIG" \
    "show_detection_image:=$SHOW_DETECTION_WINDOW" \
    "show_room_survey:=$SHOW_ROOM_SURVEY" \
    "show_room_layout:=$SHOW_ROOM_LAYOUT" \
    "room_layout_export_enabled:=$ROOM_LAYOUT_EXPORT_ENABLED" \
    "room_layout_export_formats:=$ROOM_LAYOUT_EXPORT_FORMATS" \
    "room_layout_min_wall_tag_height:=$ROOM_LAYOUT_MIN_WALL_TAG_HEIGHT" \
    "room_layout_min_wall_normal_xy:=$ROOM_LAYOUT_MIN_WALL_NORMAL_XY" \
    "room_survey_anchor_tag_id:=$ANCHOR_TAG_ID" \
    "ignored_tag_ids:=$IGNORED_TAG_IDS" \
    "enable_orbslam:=$ENABLE_ORBSLAM" \
    "orbslam_use_viewer:=$ORBSLAM_USE_VIEWER" \
    "orbslam_binary:=$ORBSLAM_BINARY" \
    "orbslam_vocabulary:=$ORBSLAM_VOCABULARY" \
    "orbslam_settings:=$ORBSLAM_SETTINGS_FILE" \
    "trajectory_bridge_allow_soft_recovery:=$TRAJECTORY_BRIDGE_ALLOW_SOFT_RECOVERY" \
    "trajectory_bridge_interpolate_odom:=$TRAJECTORY_BRIDGE_INTERPOLATE_ODOM" \
    "trajectory_blind_extrapolation_enabled:=$TRAJECTORY_BLIND_EXTRAPOLATION_ENABLED" \
    "tagslam_respawn:=$TAGSLAM_RESPAWN" \
    "optimizer_soft_recovery:=$OPTIMIZER_SOFT_RECOVERY" \
    "optimizer_soft_recovery_visible_tags:=$OPTIMIZER_SOFT_RECOVERY_VISIBLE_TAGS"
fi

trap handle_precision_interrupt INT TERM
trap 'cleanup_precision_children TERM' EXIT

roslaunch "$LAUNCH_FILE" \
  "video_device:=$VIDEO_DEVICE" \
  "image_width:=$IMAGE_WIDTH" \
  "image_height:=$IMAGE_HEIGHT" \
  "pixel_format:=$PIXEL_FORMAT" \
  "framerate:=$FRAMERATE" \
  "tag_family:=$TAG_FAMILY" \
  "black_border:=$BLACK_BORDER" \
  "apriltag_type:=$APRILTAG_TYPE" \
  "apriltag_decimate:=$APRILTAG_DECIMATE" \
  "apriltag_nthreads:=$APRILTAG_NTHREADS" \
  "output_dir:=$OUTPUT_DIR" \
  "outbag:=$OUTPUT_DIR/out.bag" \
  "calibration_file:=$CALIBRATION_FILE" \
  "camera_poses_file:=$CAMERA_POSES_FILE" \
  "tagslam_config_file:=$TAGSLAM_CONFIG_FILE" \
  "rviz_config:=$RVIZ_CONFIG" \
  "show_detection_image:=$SHOW_DETECTION_WINDOW" \
  "show_room_survey:=$SHOW_ROOM_SURVEY" \
  "show_room_layout:=$SHOW_ROOM_LAYOUT" \
  "room_layout_export_enabled:=$ROOM_LAYOUT_EXPORT_ENABLED" \
  "room_layout_export_formats:=$ROOM_LAYOUT_EXPORT_FORMATS" \
  "room_layout_min_wall_tag_height:=$ROOM_LAYOUT_MIN_WALL_TAG_HEIGHT" \
  "room_layout_min_wall_normal_xy:=$ROOM_LAYOUT_MIN_WALL_NORMAL_XY" \
  "room_survey_anchor_tag_id:=$ANCHOR_TAG_ID" \
  "ignored_tag_ids:=$IGNORED_TAG_IDS" \
  "enable_orbslam:=$ENABLE_ORBSLAM" \
  "orbslam_use_viewer:=$ORBSLAM_USE_VIEWER" \
  "orbslam_binary:=$ORBSLAM_BINARY" \
  "orbslam_vocabulary:=$ORBSLAM_VOCABULARY" \
  "orbslam_settings:=$ORBSLAM_SETTINGS_FILE" \
  "trajectory_bridge_allow_soft_recovery:=$TRAJECTORY_BRIDGE_ALLOW_SOFT_RECOVERY" \
  "trajectory_bridge_interpolate_odom:=$TRAJECTORY_BRIDGE_INTERPOLATE_ODOM" \
  "trajectory_blind_extrapolation_enabled:=$TRAJECTORY_BLIND_EXTRAPOLATION_ENABLED" \
  "tagslam_respawn:=$TAGSLAM_RESPAWN" \
  "optimizer_soft_recovery:=$OPTIMIZER_SOFT_RECOVERY" \
  "optimizer_soft_recovery_visible_tags:=$OPTIMIZER_SOFT_RECOVERY_VISIBLE_TAGS" &
ROSLAUNCH_PID=$!

python3 "$ROOT_DIR/scripts/precision_test_monitor.py" \
  --output-dir "$OUTPUT_DIR" \
  --dense-odom-topic /tagslam/odom/body_camera_rig \
  --sparse-odom-topic /tagslam/odom/body_camera_rig_sparse \
  --tag-topic "$FILTERED_TAG_TOPIC" \
  --expected-distances "$EXPECTED_DISTANCES" \
  --expected-tag-pairs "$EXPECTED_TAG_PAIRS" \
  --status-period "$PRECISION_STATUS_PERIOD" \
  --stationary-min-duration "$PRECISION_STATIONARY_SEC" \
  --stationary-window-sec "$PRECISION_STATIONARY_SEC" \
  --stationary-radius "$PRECISION_STATIONARY_RADIUS" \
  --stationary-detection-radius "$PRECISION_STATIONARY_DETECTION_RADIUS" \
  --stationary-detection-displacement "$PRECISION_STATIONARY_DETECTION_DISPLACEMENT" \
  --stationary-min-visible-ratio "$PRECISION_STATIONARY_MIN_VISIBLE_RATIO" \
  --min-loop-distance "$PRECISION_MIN_LOOP_DISTANCE" \
  >"$OUTPUT_DIR/precision_test_monitor.log" 2>&1 &
MONITOR_PID=$!

if wait "$ROSLAUNCH_PID"; then
  LAUNCH_STATUS=0
else
  LAUNCH_STATUS=$?
fi

trap - INT TERM EXIT
cleanup_precision_children TERM
run_precision_postprocess
exit "$LAUNCH_STATUS"
