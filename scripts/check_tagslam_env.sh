#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

source_if_exists() {
  local file="$1"
  if [[ -f "$file" ]]; then
    # shellcheck disable=SC1090
    source "$file"
  fi
}

have_cmd() {
  command -v "$1" >/dev/null 2>&1
}

check_pkg() {
  dpkg -s "$1" >/dev/null 2>&1
}

print_status() {
  local label="$1"
  local value="$2"
  printf "%-28s %s\n" "$label" "$value"
}

source_if_exists /opt/ros/noetic/setup.bash
source_if_exists "$ROOT_DIR/devel/setup.bash"

export ROS_HOME="$ROOT_DIR/run_outputs/check_env/ros_home"
mkdir -p "$ROS_HOME"

print_status "Workspace" "$ROOT_DIR"
print_status "OS" "$(grep -E '^PRETTY_NAME=' /etc/os-release | cut -d= -f2- | tr -d '"')"
print_status "Kernel" "$(uname -r)"
print_status "ROS_DISTRO" "${ROS_DISTRO:-missing}"
print_status "catkin" "$(command -v catkin || echo missing)"
print_status "cmake" "$(command -v cmake || echo missing)"
print_status "gcc" "$(gcc --version | head -n 1 2>/dev/null || echo missing)"
print_status "gtsam" "$([[ -e /usr/lib/x86_64-linux-gnu/cmake/GTSAM/GTSAMConfig.cmake || -e /lib/x86_64-linux-gnu/libgtsam.so ]] && echo installed || echo missing)"

echo
echo "APT packages:"
for pkg in \
  python3-catkin-tools \
  python3-vcstool \
  libgtsam-dev \
  libgtsam-unstable-dev \
  ros-noetic-usb-cam \
  ros-noetic-camera-calibration \
  ros-noetic-image-view \
  ros-noetic-rviz
do
  if check_pkg "$pkg"; then
    print_status "  $pkg" "ok"
  else
    print_status "  $pkg" "missing"
  fi
done

echo
echo "ROS packages:"
for pkg in tagslam apriltag_ros tagslam_viz flex_sync; do
  if rospack find "$pkg" >/dev/null 2>&1; then
    print_status "  $pkg" "$(rospack find "$pkg")"
  else
    print_status "  $pkg" "not found in ROS_PACKAGE_PATH"
  fi
done

echo
echo "Camera access:"
if id -nG | tr ' ' '\n' | grep -qx video; then
  print_status "  video group" "ok"
else
  print_status "  video group" "missing"
  echo "  hint: run 'sudo usermod -aG video \$USER' and log in again before using /dev/video*"
fi

shopt -s nullglob
video_devices=(/dev/video*)
if ((${#video_devices[@]} == 0)); then
  print_status "  /dev/video*" "none detected"
else
  print_status "  /dev/video*" "${video_devices[*]}"
  if have_cmd v4l2-ctl; then
    echo
    echo "v4l2-ctl --list-devices:"
    v4l2-ctl --list-devices || true
  fi
fi

echo
echo "Recommended next steps:"
echo "  1. Build workspace: cd $ROOT_DIR && source /opt/ros/noetic/setup.bash && catkin build"
echo "  2. Offline test:    cd $ROOT_DIR && ./scripts/run_tagslam_example.sh"
echo "  3. Live run:        cd $ROOT_DIR && ./scripts/run_tagslam_live.sh --video-device /dev/video0"
