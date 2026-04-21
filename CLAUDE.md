# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

TagSLAM root workspace — a ROS1 (Noetic) catkin workspace for Simultaneous Localization and Mapping using AprilTag fiducial markers. The core algorithm uses GTSAM factor graphs for pose optimization.

Platform: Ubuntu 20.04 + ROS Noetic. C++17.

## Build

```bash
source /opt/ros/noetic/setup.bash
cd ~/apriltag_slam_ws
catkin build
```

Default cmake profile: `-DCMAKE_BUILD_TYPE=RelWithDebInfo`. Catkin tools config lives in `.catkin_tools/profiles/default/config.yaml`.

After building, source the workspace:
```bash
source devel/setup.bash
```

## Import Sub-repos (first time setup)

```bash
vcs import --recursive < apriltag_slam_ws.repos
```

## Run

Offline self-test (no camera needed):
```bash
./scripts/run_tagslam_example.sh
```

Live pipeline with USB camera:
```bash
./scripts/run_tagslam_live.sh --video-device /dev/video4 --pixel-format mjpeg
```

Live capture with auto-dump:
```bash
./scripts/run_tagslam_live_capture.sh
```

Room mapping with precision test:
```bash
./scripts/run_tagslam_room_mapping.sh --precision-test
```

Environment check:
```bash
./scripts/check_tagslam_env.sh
```

## Precision Evaluation

```bash
python3 scripts/evaluate_tagslam_accuracy.py run_outputs/<dir>/out.bag --no-plot
./scripts/batch_evaluate_accuracy.sh
```

## Workspace Packages (under src/)

- **tagslam** — Core SLAM node. Factor graph optimization via GTSAM. Runs as a nodelet or standalone node (`tagslam_node`). Also builds `sync_and_detect_node` for synchronized AprilTag detection.
- **apriltag** — AprilTag detection stack: `apriltag_mit`, `apriltag_ros`, `apriltag_msgs`.
- **flex_sync** — ROS message synchronization filter supporting dynamic topic counts.
- **tagslam_viz** — Visualization utilities (URDF tag models for RViz, camera visualization).

## External Dependencies (under external/)

- **ORB_SLAM3** — Visual SLAM reference (used for trajectory comparison).
- **Pangolin** — Visualization library required by ORB_SLAM3.

System dependencies: `libgtsam-dev`, `ros-noetic-usb-cam`, `ros-noetic-camera-calibration`, `ros-noetic-image-view`, `ros-noetic-rviz`.

## Architecture

TagSLAM models the SLAM problem as a factor graph (GTSAM):
- **Vertices**: camera poses, body poses, tag poses (in `src/tagslam/src/value/`)
- **Factors**: tag projection, absolute/relative pose priors, distance, coordinate constraints (in `src/tagslam/src/factor/`)
- **Bodies**: rigid objects that carry tags — `simple_body`, `board`, `staggered_board`
- **Graph updater** (`graph_updater.cpp`): incrementally adds observations and triggers optimization
- **GTSAM optimizer** (`gtsam_optimizer.cpp`): wraps GTSAM's iSAM2/Levenberg-Marquardt

ROS integration: the `tagslam_nodelet` subscribes to synchronized image + tag detection topics, runs the optimizer, and publishes TF, odometry, and path.

Launch files live in `camera_calibration/` (e.g., `live_pipeline.launch`, `offline_example.launch`).

## Configuration Files

TagSLAM requires three YAML configs (examples in `camera_calibration/` and `src/tagslam/example/`):
- `cameras.yaml` — intrinsics, image/tag topics, rig body assignment
- `camera_poses.yaml` — extrinsic poses of cameras on the rig
- `tagslam.yaml` — tag IDs, sizes, body definitions, static/dynamic flags

## Contribution

Apache 2.0 license. Commits must include `Signed-off-by:` line (DCO).
