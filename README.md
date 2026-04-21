# TagSLAM Root Workspace

基于 AprilTag 基准标记的视觉 SLAM 系统。通过 GTSAM 因子图优化实现实时相机定位，支持房间测绘、ORB-SLAM3 融合定位和精度评估。

**平台要求：** Ubuntu 20.04 + ROS Noetic，C++17

## 目录

- [系统架构](#系统架构)
- [安装与构建](#安装与构建)
- [配置文件说明](#配置文件说明)
- [快速开始](#快速开始)
- [运行模式详解](#运行模式详解)
- [精度测试](#精度测试)
- [目录结构](#目录结构)
- [脚本参考](#脚本参考)
- [CI/CD](#cicd)
- [贡献指南](#贡献指南)
- [许可证](#许可证)

## 系统架构

### 因子图模型

TagSLAM 将 SLAM 问题建模为 GTSAM 因子图：

- **顶点 (Values)**：相机位姿、刚体位姿、标签位姿
- **因子 (Factors)**：
  - `tag_projection` — 标签角点投影约束（核心观测因子）
  - `absolute_pose_prior` — 绝对位姿先验
  - `relative_pose_prior` — 相对位姿先验
  - `distance` — 距离约束
  - `coordinate` — 坐标约束
- **刚体 (Bodies)**：`simple_body`（简单刚体）、`board`（标签板）、`staggered_board`（交错标签板）

### 数据流

```
USB 相机图像
    │
    ▼
AprilTag 检测 (apriltag_ros)
    │
    ▼
TagSLAM 因子图优化 (tagslam_node)
    │
    ├──▶ TF 变换
    ├──▶ 里程计 (nav_msgs/Odometry)
    ├──▶ 路径 (nav_msgs/Path)
    └──▶ 输出文件 (poses.yaml, out.bag, error_map.txt)
```

在房间测绘模式下，还包含：
- `sparse_trajectory_relay` — 轨迹稀疏化与盲区外推
- `fused_localization_monitor` — TagSLAM + ORB-SLAM3 融合定位
- `room_layout_builder` — 从标签位姿推导房间布局（墙壁、门洞、房间轮廓）
- `tracking_alert_monitor` — 跟踪状态告警

### 工作区包

| 包名 | 说明 |
|------|------|
| `tagslam` | 核心 SLAM 节点。因子图优化，支持 nodelet 和 standalone 两种运行方式 |
| `apriltag` | AprilTag 检测栈，包含 `apriltag_mit`、`apriltag_ros`、`apriltag_msgs` |
| `flex_sync` | ROS 消息同步过滤器，支持动态 topic 数量 |
| `tagslam_viz` | 可视化工具集：标签/相机 3D 模型、房间布局构建、融合定位、跟踪告警等 |

### 外部依赖

| 组件 | 用途 |
|------|------|
| `ORB_SLAM3` | 视觉 SLAM 参考系统，用于融合定位和轨迹对比 |
| `Pangolin` | ORB_SLAM3 的可视化库依赖 |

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

### 2. 克隆仓库并导入子仓库

```bash
git clone https://github.com/berndpfrommer/apriltag_slam_ws.git ~/apriltag_slam_ws
cd ~/apriltag_slam_ws
vcs import --recursive < apriltag_slam_ws.repos
```

### 3. 构建

```bash
source /opt/ros/noetic/setup.bash
cd ~/apriltag_slam_ws
catkin build
```

默认 CMake 配置为 `RelWithDebInfo`。构建完成后 source 工作区：

```bash
source devel/setup.bash
```

### 4. 环境检查

```bash
./scripts/check_tagslam_env.sh
```

该脚本会检查 ROS 环境、GTSAM、catkin 工具链、APT 包、ROS 包、摄像头设备和 video 用户组。

## 配置文件说明

TagSLAM 运行需要三个 YAML 配置文件，位于 `camera_calibration/` 目录下。

### cameras.yaml — 相机内参

```yaml
cam0:
  camera_model: pinhole
  intrinsics: [480.96780, 481.53906, 313.48237, 226.04314]  # fx, fy, cx, cy
  distortion_model: radtan
  distortion_coeffs: [0.18028, -0.21654, -0.00068, -0.00130, 0.00000]
  resolution: [640, 480]
  tagtopic: /usb_cam/tags
  rostopic: /usb_cam/image_raw
  rig_body: camera_rig
```

需要根据实际相机标定结果修改 `intrinsics` 和 `distortion_coeffs`。标定方法详见 [camera_calibration/README.md](camera_calibration/README.md)。

### camera_poses.yaml — 相机外参

定义相机在 rig 刚体上的安装位姿。单相机系统保持默认单位位姿即可。

### tagslam.yaml — SLAM 参数

核心参数：

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `optimizer_mode` | 优化器模式：`full`（完整优化）、`slow`（iSAM2+误差检测）、`fast`（仅 iSAM2） | `fast` |
| `minimum_viewing_angle` | 最小观测角度（度），拒绝浅角度观测 | `15.0` |
| `minimum_tag_area` | 最小标签面积（像素²），拒绝太小的标签 | `200` |
| `pixel_noise` | 标签角点检测误差估计（像素） | `1.0` |
| `max_subgraph_error` | 最大子图误差 | `50.0` |

刚体定义中需要配置：
- `camera_rig`：动态刚体，代表相机 rig
- `static_tags`：静态标签，需要指定锚点标签的 `id` 和 `size`（必须与实物一致）

房间测绘模式使用 `tagslam_room.yaml`，参数更宽松（`minimum_viewing_angle: 10.0`，`minimum_tag_area: 90`）以适应手持扫描场景。

## 快速开始

### 离线自检（不需要相机）

```bash
cd ~/apriltag_slam_ws
./scripts/run_tagslam_example.sh
```

回放内置的 `example.bag`，输出写入 `run_outputs/offline_example/`。如果生成了 `poses.yaml` 和 `error_map.txt`，说明系统工作正常。

### 基础实时运行

```bash
cd ~/apriltag_slam_ws
./scripts/run_tagslam_live.sh --video-device /dev/video4 --pixel-format mjpeg
```

输出写入 `run_outputs/live/`。

## 运行模式详解

### 离线回放

回放已录制的 bag 文件：

```bash
./scripts/run_tagslam_example.sh --bag /path/to/your.bag --max-frames 500
```

主要参数：`--bag`（bag 文件路径）、`--max-frames`（最大帧数）、`--playback-rate`（回放速率）、`--timeout`（超时秒数）。

### 基础实时管线

启动 USB 相机 + AprilTag 检测 + TagSLAM 优化的完整管线：

```bash
./scripts/run_tagslam_live.sh --video-device /dev/video4 --pixel-format mjpeg
```

主要参数：`--video-device`（相机设备）、`--width`/`--height`（分辨率）、`--pixel-format`（像素格式，`mjpeg` 或 `yuyv`）、`--framerate`（帧率）。

### 实时可视化（带 RViz）

在基础管线上叠加 RViz 可视化：

```bash
./scripts/run_tagslam_live_viz.sh --video-device /dev/video4
```

RViz 中可以看到 TF 变换、里程计轨迹和路径。

### 展示模式

带 3D 标签模型、相机模型和飞行器模型的可视化展示：

```bash
./scripts/run_tagslam_live_showcase.sh --video-device /dev/video4
```

主要参数：`--tag-mesh-family`（标签网格族）、`--vehicle-mesh`（飞行器模型名称）、`--vehicle-link`（TF frame）。

### 自动采集导出

自动完成"启动 → 预热 → 等待标签检测 → dump → 停止"的完整流程：

```bash
./scripts/run_tagslam_live_capture.sh --video-device /dev/video4
```

默认预热 8 秒，等待标签检测最多 20 秒，dump 后自动停止。结果写入 `run_outputs/live_capture/`。

### 房间测绘

最完整的运行模式，包含 ORB-SLAM3 融合定位、房间布局构建、RViz 可视化：

```bash
./scripts/run_tagslam_room_mapping.sh --video-device /dev/video4
```

功能包括：
- AprilTag 检测 + TagSLAM 位姿优化
- ORB-SLAM3 视觉跟踪辅助（可用 `--disable-orbslam` 关闭）
- 融合定位监控（TagSLAM + ORB-SLAM3 自动切换）
- 轨迹稀疏化与盲区外推
- 房间布局自动构建（墙壁检测、门洞识别、房间分割）
- 布局导出（JSON、CSV、PNG、GeoJSON）
- RViz 实时可视化
- 跟踪状态告警

输出写入 `run_outputs/live_room/`。

常用参数：
- `--anchor-tag-id N`：地面锚点标签 ID（默认 38）
- `--ignored-tag-ids CSV`：忽略的标签 ID（默认 2,5）
- `--room-survey`：启用房间勘测标记
- `--no-room-layout`：禁用房间布局推导
- `--disable-orbslam`：禁用 ORB-SLAM3
- `--no-detection-window`：不打开标签检测窗口

### 房间勘测

房间测绘的简化模式，启用勘测标记：

```bash
./scripts/run_tagslam_room_survey.sh --video-device /dev/video4
```

## 精度测试

### 精度测试模式

在房间测绘基础上叠加精度监控，自动记录检查点和闭环误差：

```bash
./scripts/run_tagslam_room_mapping.sh --precision-test
```

也可以直接使用快捷脚本：

```bash
./scripts/run_tagslam_precision_test.sh
```

如果有已知距离的测试点，可以传入期望距离：

```bash
./scripts/run_tagslam_room_mapping.sh --precision-test --expected-distances 1.0,1.5,2.0
```

精度测试结果自动写入 `run_outputs/precision_tests/<时间戳>/`，包含：
- `precision_test_summary.txt` / `.json` — 精度摘要
- `precision_test_checkpoints.csv` — 检查点数据
- `accuracy_eval.txt` — 精度评估报告

### 手持快速测试三步法

详见 [docs/tagslam手持快速测试指导书.md](docs/tagslam手持快速测试指导书.md)。

**H1 手持稳持** — 验证标签观测稳定性：

```bash
./scripts/run_tagslam_precision_test.sh \
  --output-dir run_outputs/precision_tests/H1_handheld_hold_run01
```

**H2 房间尺寸精度** — 验证房间长宽测量精度：

```bash
./scripts/run_tagslam_room_mapping.sh --precision-test --room-survey \
  --output-dir run_outputs/precision_tests/H2_room_dimension_run01
```

**H3 闭环测试** — 验证轨迹闭环能力：

```bash
./scripts/run_tagslam_precision_test.sh \
  --output-dir run_outputs/precision_tests/H3_small_loop_run01
```

### 判定标准

| 指标 | 好 | 可用 | 需优化 |
|------|-----|------|--------|
| 房间主尺寸误差 | ≤ 5 cm | ≤ 10 cm | > 10 cm |
| 闭环误差 | ≤ 10 cm | ≤ 20 cm | > 20 cm |
| 相对闭环误差 | ≤ 1% | ≤ 3% | > 3% |

只有 H1~H3 全部通过，才建议进行全屋扫描。

### 精度评估工具

单个 bag 文件评估：

```bash
python3 scripts/evaluate_tagslam_accuracy.py run_outputs/<dir>/out.bag --no-plot
```

批量评估所有输出：

```bash
./scripts/batch_evaluate_accuracy.sh
```

详见 [scripts/ACCURACY_TEST_GUIDE.md](scripts/ACCURACY_TEST_GUIDE.md)。

## 目录结构

```
apriltag_slam_ws/
├── camera_calibration/       # 相机标定、SLAM 配置和 launch 文件
│   ├── cameras.yaml          # 相机内参
│   ├── camera_poses.yaml     # 相机外参
│   ├── tagslam.yaml          # 基础 SLAM 配置
│   ├── tagslam_room.yaml     # 房间测绘 SLAM 配置
│   ├── tagslam_showcase.yaml # 展示模式 SLAM 配置
│   ├── orbslam3_mono_room.yaml # ORB-SLAM3 配置
│   ├── camera.launch         # 单独启动相机
│   ├── offline_example.launch # 离线回放
│   ├── live_pipeline.launch  # 基础实时管线
│   ├── live_pipeline_with_rviz.launch # 带 RViz 的实时管线
│   ├── live_pipeline_room.launch # 房间测绘管线
│   └── live_pipeline_showcase.launch # 展示模式管线
├── docs/                     # 文档
├── external/                 # 外部依赖
│   ├── ORB_SLAM3/            # ORB-SLAM3 视觉 SLAM
│   └── Pangolin/             # 可视化库
├── rviz/                     # RViz 配置文件
│   ├── tagslam_live.rviz
│   ├── tagslam_room.rviz
│   └── tagslam_showcase.rviz
├── scripts/                  # 运行和测试脚本
├── src/                      # catkin 工作区源码
│   ├── tagslam/              # 核心 SLAM 包
│   ├── apriltag/             # AprilTag 检测栈
│   ├── flex_sync/            # 消息同步
│   └── tagslam_viz/          # 可视化工具集
├── run_outputs/              # 运行输出（gitignore）
├── apriltag_slam_ws.repos        # 子仓库定义（vcs import 用）
├── CLAUDE.md                 # Claude Code 项目指引
├── CONTRIBUTING.md           # 贡献指南
└── LICENSE                   # Apache 2.0 许可证
```

## 脚本参考

| 脚本 | 功能 |
|------|------|
| `check_tagslam_env.sh` | 检查系统环境（ROS、GTSAM、相机设备等） |
| `run_tagslam_example.sh` | 离线自检，回放示例 bag |
| `run_tagslam_live.sh` | 基础实时管线（相机 + 检测 + SLAM） |
| `run_tagslam_live_viz.sh` | 实时管线 + RViz 可视化 |
| `run_tagslam_live_showcase.sh` | 展示模式（3D 模型可视化） |
| `run_tagslam_live_capture.sh` | 自动采集并导出结果 |
| `run_tagslam_room_mapping.sh` | 房间测绘（完整管线） |
| `run_tagslam_room_survey.sh` | 房间勘测（测绘简化模式） |
| `run_tagslam_precision_test.sh` | 精度测试（测绘 + 精度监控） |
| `batch_evaluate_accuracy.sh` | 批量精度评估 |
| `evaluate_tagslam_accuracy.py` | 单文件精度评估工具 |
| `precision_test_monitor.py` | 精度测试实时监控 |
| `write_usb_cam_calibration.py` | 标定格式转换（TagSLAM → usb_cam） |

所有 shell 脚本均支持 `--help` 查看完整参数列表。

## CI/CD

项目使用 GitHub Actions 进行持续集成，在 `ubuntu-20.04` + `berndpfrommer/focal_noetic_gtsam` Docker 容器中构建。

触发条件：push 或 PR 到 `master` 分支。

## 贡献指南

本项目采用 Apache 2.0 许可证。提交代码时必须在 commit message 中包含 `Signed-off-by:` 行，以符合 [Developer Certificate of Origin (DCO)](https://developercertificate.org/) 要求。

详见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 许可证

[Apache License 2.0](LICENSE)
