<div align="center">

# apriltag_slam_ws

**基于 AprilTag + GTSAM 因子图优化的 ROS 视觉 SLAM、室内房间测绘与精度评估工作区**

[![Ubuntu](https://img.shields.io/badge/Ubuntu-20.04%20LTS-E95420?style=flat-square&logo=ubuntu&logoColor=white)](https://releases.ubuntu.com/20.04/)
[![ROS](https://img.shields.io/badge/ROS-Noetic-22314E?style=flat-square&logo=ros&logoColor=white)](http://wiki.ros.org/noetic)
[![C++17](https://img.shields.io/badge/C%2B%2B-17-00599C?style=flat-square&logo=cplusplus&logoColor=white)](#系统架构)
[![Python](https://img.shields.io/badge/Python-3-3776AB?style=flat-square&logo=python&logoColor=white)](#精度评估与测试)
[![License](https://img.shields.io/badge/License-Apache%202.0-2EA44F?style=flat-square)](./LICENSE)

[特性亮点](#特性亮点) · [系统架构](#系统架构) · [安装与构建](#安装与构建) · [快速开始](#快速开始) · [运行模式](#运行模式详解) · [精度测试](#精度评估与测试)

</div>

---

## 项目简介

`apriltag_slam_ws` 是一个面向 **Ubuntu 20.04 + ROS Noetic** 的完整 Catkin SLAM 工作区，基于上游 [berndpfrommer/tagslam_root](https://github.com/berndpfrommer/tagslam_root) 扩展而来。系统以 **AprilTag 基准标记** 为观测输入，使用 **GTSAM 因子图优化** 实现高精度相机实时定位，并集成了 **ORB-SLAM3 融合定位监控**、**室内房间布局自动推导**（墙壁 / 门洞 / 轮廓导出）、**3D 展示可视化** 以及完整的 **手持 H1~H3 精度基准测试链路**。

---

## 特性亮点

- **GTSAM 因子图后端**：联合优化相机位姿、刚体位姿与标签位姿，支持 `tag_projection`、绝对/相对位姿先验、距离与坐标约束，提供 `full` / `slow` / `fast` 三档优化器模式。
- **TagSLAM + ORB-SLAM3 融合测绘**：房间测绘模式集成了视觉跟踪辅助（`fused_localization_monitor`）、轨迹稀疏化与盲区外推（`sparse_trajectory_relay`）以及跟踪状态告警（`tracking_alert_monitor`）。
- **室内布局自动构建与多格式导出**：通过 `room_layout_builder` 从标签观测自动推导墙壁、门洞与房间轮廓，支持导出 **JSON / CSV / PNG / GeoJSON**。
- **标准化手持精度测试体系**：内置离线 bag 自检、H1（手持稳持）/ H2（房间尺寸）/ H3（闭环误差）三步测试流程及批量评估脚本，自动输出精度摘要与检查点报告。
- **开箱即用的脚本化运维**：所有运行、标定转换、采集 dump 与环境诊断均封装为支持 `--help` 的一键脚本，并配有 GitHub Actions 容器化 CI 构建。

---

## 系统架构

```mermaid
flowchart TB
    CAM["USB 相机 / 离线 rosbag<br/>/usb_cam/image_raw"] --> DET["AprilTag 检测<br/>apriltag_ros → /usb_cam/tags"]
    CAM -.->|"房间测绘可选视觉辅助"| ORB["ORB-SLAM3<br/>Monocular Visual Tracking"]
    DET --> SLAM["TagSLAM 因子图优化<br/>GTSAM iSAM2 / LM (tagslam_node)"]
    SLAM --> OUT1["TF · Odometry · Path"]
    SLAM --> OUT2["poses.yaml · out.bag · error_map.txt"]
    SLAM --> FUSE["fused_localization_monitor<br/>TagSLAM + ORB-SLAM3 融合监控"]
    ORB -.-> FUSE
    FUSE --> RELAY["sparse_trajectory_relay<br/>轨迹稀疏化与盲区外推"]
    SLAM --> ROOM["room_layout_builder<br/>墙壁 / 门洞 / 轮廓推导"]
    ROOM --> EXPORT["布局导出<br/>JSON · CSV · PNG · GeoJSON"]
    FUSE --> VIZ["RViz 可视化 & tracking_alert_monitor"]
    OUT2 --> EVAL["精度评估套件<br/>evaluate_tagslam_accuracy.py"]
```

### 核心组件与外部依赖

| 层级 | 包 / 组件 | 职责说明 |
| --- | --- | --- |
| **Catkin 核心包**（`vcs import`） | `tagslam` | 核心 SLAM 节点，GTSAM 因子图优化，支持 nodelet 与 standalone 模式 |
| **Catkin 核心包**（`vcs import`） | `apriltag` | AprilTag 检测栈（`apriltag_mit`、`apriltag_ros`、`apriltag_msgs`） |
| **Catkin 核心包**（`vcs import`） | `flex_sync` | 支持动态 topic 数量的 ROS 消息同步过滤器 |
| **Catkin 核心包**（`vcs import`） | `tagslam_viz` | 3D 标签/相机模型可视化、房间布局构建、融合定位与跟踪告警 |
| **外部依赖**（`external/`） | `ORB_SLAM3` / `Pangolin` | 视觉 SLAM 辅助参考系统及其可视化依赖 |

---

## 安装与构建

### 1. 安装系统依赖

```bash
sudo apt update
sudo apt install -y \
  python3-catkin-tools \
  python3-vcstool \
  libgtsam-dev \
  libgtsam-unstable-dev \
  ros-noetic-usb-cam \
  ros-noetic-camera-calibration \
  ros-noetic-image-view \
  ros-noetic-rviz
```

### 2. 克隆仓库并导入 Catkin 子包

```bash
git clone https://github.com/Jokul-Kawa/apriltag_slam_ws.git ~/apriltag_slam_ws
cd ~/apriltag_slam_ws
vcs import --recursive < apriltag_slam_ws.repos
```

### 3. 编译并校验运行环境

```bash
source /opt/ros/noetic/setup.bash
cd ~/apriltag_slam_ws
catkin build
source devel/setup.bash

# 检查 ROS、GTSAM、catkin、相机设备与 video 用户组
./scripts/check_tagslam_env.sh
```

> 默认 CMake 构建类型为 `RelWithDebInfo`。

---

## 快速开始

### 离线自检（无需实体相机）

```bash
cd ~/apriltag_slam_ws
./scripts/run_tagslam_example.sh
```

回放内置示例 bag，结果输出至 `run_outputs/offline_example/`。若成功生成 `poses.yaml` 和 `error_map.txt`，即表明工作区编译与运行正常。

### 实时相机运行

```bash
# 基础实时管线
./scripts/run_tagslam_live.sh --video-device /dev/video4 --pixel-format mjpeg

# 完整房间测绘（含 ORB-SLAM3 融合定位、布局构建与 RViz）
./scripts/run_tagslam_room_mapping.sh --video-device /dev/video4
```

---

## 配置文件说明

TagSLAM 运行依赖位于 [`camera_calibration/`](./camera_calibration/) 目录下的三类 YAML 配置（标定步骤详见 [`camera_calibration/README.md`](./camera_calibration/README.md)）：

| 配置文件 | 作用说明 | 关键项 |
| --- | --- | --- |
| `cameras.yaml` | 相机内参、畸变模型与 topic 映射 | `intrinsics` (`fx, fy, cx, cy`)、`distortion_coeffs`、`resolution`、`rostopic`、`tagtopic` |
| `camera_poses.yaml` | 相机相对 `camera_rig` 刚体的外参 | 单相机默认保持单位位姿 |
| `tagslam.yaml` / `tagslam_room.yaml` | 因子图优化与标签刚体定义 | `optimizer_mode` (`fast`/`slow`/`full`)、`minimum_viewing_angle`、`minimum_tag_area`、`pixel_noise`、`static_tags` 锚点尺寸 |

> 房间测绘使用 `tagslam_room.yaml`，适当放宽观测角与最小面积阈值（`minimum_viewing_angle: 10.0`、`minimum_tag_area: 90`），更适配手持扫描视角变化。

---

## 运行模式详解

| 模式 | 命令示例 | 输出目录 & 核心能力 |
| --- | --- | --- |
| **离线回放** | `./scripts/run_tagslam_example.sh --bag <your.bag> --max-frames 500` | `run_outputs/offline_example/`，支持 `--playback-rate`、`--timeout` |
| **基础实时管线** | `./scripts/run_tagslam_live.sh --video-device /dev/video4 --pixel-format mjpeg` | `run_outputs/live/`，USB 相机 + AprilTag 检测 + TagSLAM 优化 |
| **实时 + RViz** | `./scripts/run_tagslam_live_viz.sh --video-device /dev/video4` | 叠加 RViz 显示 TF、里程计轨迹、路径与标注图 |
| **3D 展示模式** | `./scripts/run_tagslam_live_showcase.sh --video-device /dev/video4` | 带 3D 标签网格、相机模型与飞行器模型展示 |
| **自动采集导出** | `./scripts/run_tagslam_live_capture.sh --video-device /dev/video4` | `run_outputs/live_capture/`，自动完成“启动 → 预热 → 检出 → dump → 停止” |
| **房间测绘（完整）** | `./scripts/run_tagslam_room_mapping.sh --video-device /dev/video4` | `run_outputs/live_room/`，含 ORB-SLAM3 融合定位、墙壁/门洞推导与多格式导出 |
| **房间勘测（简化）** | `./scripts/run_tagslam_room_survey.sh --video-device /dev/video4` | 启用勘测标记的轻量房间测绘模式 |

> 房间测绘常用开关：`--anchor-tag-id N`（默认 `38`）、`--ignored-tag-ids CSV`（默认 `2,5`）、`--room-survey`、`--no-room-layout`、`--disable-orbslam`、`--no-detection-window`。所有脚本均支持 `--help`。

---

## 精度评估与测试

项目定义了一套三步手持验证流程（操作细则见 [`docs/tagslam手持快速测试指导书.md`](./docs/tagslam手持快速测试指导书.md) 与 [`scripts/ACCURACY_TEST_GUIDE.md`](./scripts/ACCURACY_TEST_GUIDE.md)）：

```bash
# H1 手持稳持：验证标签观测稳定性
./scripts/run_tagslam_precision_test.sh \
  --output-dir run_outputs/precision_tests/H1_handheld_hold_run01

# H2 房间尺寸精度：验证房间主尺寸测量误差
./scripts/run_tagslam_room_mapping.sh --precision-test --room-survey \
  --output-dir run_outputs/precision_tests/H2_room_dimension_run01

# H3 闭环测试：验证轨迹回环精度（可附加 --expected-distances 1.0,1.5,2.0）
./scripts/run_tagslam_precision_test.sh \
  --output-dir run_outputs/precision_tests/H3_small_loop_run01
```

### 精度验收判定标准

| 指标 | 优秀 | 可用 | 需优化 |
| --- | --- | --- | --- |
| **房间主尺寸误差** | `≤ 5 cm` | `≤ 10 cm` | `> 10 cm` |
| **闭环误差** | `≤ 10 cm` | `≤ 20 cm` | `> 20 cm` |
| **相对闭环误差** | `≤ 1%` | `≤ 3%` | `> 3%` |

### 离线评估脚本

```bash
# 单文件评估
python3 scripts/evaluate_tagslam_accuracy.py run_outputs/<dir>/out.bag --no-plot

# 批量评估全部输出目录
./scripts/batch_evaluate_accuracy.sh
```

---

## 目录结构与脚本索引

<details>
<summary>点击展开完整目录结构与脚本参考表</summary>

```text
apriltag_slam_ws/
├── camera_calibration/          # 相机内/外参 YAML、SLAM 参数与 ROS launch 文件
├── docs/                        # 手持快速测试指导书与精度测试报告模板
├── external/                    # 外部视觉 SLAM 依赖（ORB_SLAM3、Pangolin）
├── rviz/                        # live / room / showcase 三套 RViz 视图配置
├── scripts/                     # 环境检查、多模式启动、精度监控与报告生成脚本
├── src/                         # vcs import 拉取的 Catkin 包（tagslam/apriltag/flex_sync/tagslam_viz）
├── apriltag_slam_ws.repos       # vcstool 子仓库清单
├── CONTRIBUTING.md              # DCO 贡献约定
└── LICENSE                      # Apache License 2.0
```

| 脚本 | 功能说明 |
| --- | --- |
| `check_tagslam_env.sh` | 检查 ROS、GTSAM、catkin 工具链、相机设备与权限 |
| `run_tagslam_example.sh` | 离线回放内置或自定义 bag |
| `run_tagslam_live.sh` | 启动基础实时管线（相机 + 检测 + TagSLAM） |
| `run_tagslam_live_viz.sh` | 实时管线 + RViz 可视化 |
| `run_tagslam_live_showcase.sh` | 3D 标签/相机/载体模型展示模式 |
| `run_tagslam_live_capture.sh` | 自动预热、采集并 dump 退出 |
| `run_tagslam_room_mapping.sh` | 完整房间测绘管线（含 ORB-SLAM3 融合与布局推导） |
| `run_tagslam_room_survey.sh` | 简化房间勘测模式 |
| `run_tagslam_precision_test.sh` | 精度测试快捷入口 |
| `evaluate_tagslam_accuracy.py` | 单个 bag 的轨迹与精度评估 |
| `batch_evaluate_accuracy.sh` | 批量执行精度评估 |
| `precision_test_monitor.py` | 实时精度监控与检查点记录 |
| `write_usb_cam_calibration.py` | 标定格式转换（TagSLAM → `usb_cam`） |

</details>

---

## CI / CD 与贡献指南

- **CI**：通过 GitHub Actions（[`.github/workflows/main.yaml`](./.github/workflows/main.yaml)）在 `ubuntu-20.04` + `berndpfrommer/focal_noetic_gtsam` 容器中自动构建验证。
- **贡献规范**：提交需在 commit message 中包含 `Signed-off-by:` 以符合 [DCO](https://developercertificate.org/) 要求，详见 [`CONTRIBUTING.md`](./CONTRIBUTING.md)。
- **许可证**：基于 [Apache License 2.0](./LICENSE) 开源。
