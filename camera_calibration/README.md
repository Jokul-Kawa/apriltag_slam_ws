# 相机标定与在线部署

## 环境检查
先运行：

```bash
cd ~/apriltag_slam_ws
./scripts/check_tagslam_env.sh
```

这个脚本会检查 ROS、GTSAM、catkin 工作区、摄像头设备和当前用户是否在 `video` 组。

## 1. 启动相机
这台机器当前检测到：
- `/dev/video0` 到 `/dev/video3`：内置 `HP HD Camera`
- `/dev/video4` 到 `/dev/video5`：外接 `ROCWARE RC19`

如果你想直接用这台机器上当前的外接相机，推荐从 `/dev/video4` 开始试，并使用 `mjpeg`：

```bash
cd ~/apriltag_slam_ws
source ~/apriltag_slam_ws/devel/setup.bash
roslaunch /home/linux-2004/apriltag_slam_ws/camera_calibration/camera.launch \
  video_device:=/dev/video4 \
  image_width:=640 \
  image_height:=480 \
  pixel_format:=mjpeg \
  framerate:=30
```

## 2. 查看图像
新终端运行：

```bash
source ~/apriltag_slam_ws/devel/setup.bash
rosrun image_view image_view image:=/usb_cam/image_raw
```

## 3. 运行标定
新终端运行：

```bash
source ~/apriltag_slam_ws/devel/setup.bash
rosrun camera_calibration cameracalibrator.py \
  --size 8x6 \
  --square 0.025 \
  image:=/usb_cam/image_raw \
  camera:=/usb_cam
```

注意：
- `--size 8x6` 是棋盘格内角点数量
- `--square 0.025` 是格子边长，单位米，必须按实物修改
- 标定时要覆盖不同距离、角度、位置
- 进度条都变绿后再点 `CALIBRATE`
- 完成后点 `SAVE`

## 4. 转换成 TagSLAM 相机配置
`SAVE` 后通常会得到 `calibrationdata.tar.gz`。转换命令：

```bash
cd /tmp
tar -xzf calibrationdata.tar.gz
source ~/apriltag_slam_ws/devel/setup.bash
rosrun tagslam camerainfo_to_kalibr.py -i ost.yaml -o cameras.yaml
```

把生成的 `cameras.yaml` 内容替换到本目录的 `cameras.yaml`，并确认：
- `tagtopic: /usb_cam/tags`
- `rostopic: /usb_cam/image_raw`
- `rig_body: camera_rig`

## 5. 检查 TagSLAM 配置
你至少要确认这 3 个文件和你的真实系统一致：

- `cameras.yaml`：相机内参、图像 topic、tag topic
- `camera_poses.yaml`：单相机默认可保持单位位姿
- `tagslam.yaml`：静态 tag 的 `id` 和 `size` 要与实物一致

## 6. 在线运行整套链路
如果相机内参和标签参数已经确认，可以直接跑：

```bash
cd ~/apriltag_slam_ws
./scripts/run_tagslam_live.sh --video-device /dev/video4 --pixel-format mjpeg
```

输出文件默认写到 `~/apriltag_slam_ws/run_outputs/live`。

## 7. 一键在线采集并导出结果
如果你希望自动完成“启动 -> 观察 -> dump -> 停止”，直接运行：

```bash
cd ~/apriltag_slam_ws
./scripts/run_tagslam_live_capture.sh
```

默认会：
- 使用 `/dev/video4`
- 使用 `mjpeg`
- 预热 8 秒
- 自动调用 `/tagslam/dump`
- 把结果写到 `~/apriltag_slam_ws/run_outputs/live_capture`
- 自动停止整套 ROS 节点

## 8. 打开 RViz 可视化
如果你想实时看标注图、TF、里程计和路径：

```bash
cd ~/apriltag_slam_ws
./scripts/run_tagslam_live_viz.sh
```

默认会打开：
- `/usb_cam/disp` 标注图
- `TF`
- `/tagslam/odom/body_camera_rig`
- `/tagslam/path/body_camera_rig`

## 9. 离线自检
不接相机也可以先跑官方示例：

```bash
cd ~/apriltag_slam_ws
./scripts/run_tagslam_example.sh
```

输出文件默认写到 `~/apriltag_slam_ws/run_outputs/offline_example`。
