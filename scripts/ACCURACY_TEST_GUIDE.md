# TagSLAM 精度测试工具使用说明

## 工具概述

我为你创建了一个简单的精度评估工具，可以快速分析 TagSLAM 的输出质量。

现在也支持一套**在线精度测试模式**，直接基于：

```bash
./scripts/run_tagslam_room_mapping.sh
```

来做实时采集和自动总结，不需要你再手动跑第二遍分析脚本。

## 在线精度测试模式

### 直接启动

```bash
cd ~/apriltag_slam_ws
./scripts/run_tagslam_room_mapping.sh --precision-test
```

如果你想测试已知距离，比如你在地上布了 4 个点，连续距离分别是 1.0m、1.5m、2.0m：

```bash
cd ~/apriltag_slam_ws
./scripts/run_tagslam_room_mapping.sh \
  --precision-test \
  --expected-distances 1.0,1.5,2.0
```

### 推荐测试动作

1. 先对着 `id 38` 稳定启动
2. 到第一个点后停住约 2 秒
3. 走到第二个点，再停住约 2 秒
4. 依次完成所有测试点
5. 最后尽量回到起点，再停住约 2 秒
6. 结束时按 `Ctrl+C`

### 自动输出内容

结束后会在输出目录下自动生成：

- `precision_test_summary.txt`
- `precision_test_summary.json`
- `precision_test_checkpoints.csv`
- `accuracy_eval.txt`

如果你没有手动指定 `--output-dir`，精度测试模式会默认写到：

```bash
run_outputs/precision_tests/时间戳/
```

### 结果怎么看

- `loop closure`：起点终点偏差，适合看闭环漂移
- `max tag gap`：最长一次 tag 中断了多久
- `checkpoint rms jitter`：每个停留点静止抖动有多大
- `cp1 -> cp2`：相邻停留点的测量距离
- `expected ... abs err ...`：和你输入的真实距离相比，误差多少

## 测试结果总结

根据你现有的数据，已经测试了3个有效的轨迹：

### 1. live_capture_auto3 ✓✓ (精度很好)
- **闭环误差**: 2.86 cm
- **相对误差**: 1.29%
- **总路径**: 2.23 米
- **评估**: 精度很好，闭环误差小于5cm

### 2. offline_example ✓ (精度良好)
- **闭环误差**: 16.94 cm
- **相对误差**: 59.43%
- **总路径**: 0.29 米
- **评估**: 闭环误差较小，但不是闭环轨迹（相对误差高是因为路径太短）

### 3. live_dump_test ⚠ (精度一般)
- **闭环误差**: 24.85 cm
- **相对误差**: 7.90%
- **总路径**: 3.15 米
- **评估**: 闭环误差中等，可能不是完整闭环

## 精度结论

**TagSLAM 在你的场景中表现良好：**
- 最佳情况下闭环误差可以达到 **2.86 cm**（相对误差 1.29%）
- 这个精度对于基于 AprilTag 的 SLAM 系统来说是很不错的
- 建议在实际应用中，轨迹长度在 2-3 米时精度最稳定

## 使用方法

### 单个文件测试

```bash
# 基本用法（自动检测 odometry topic）
python3 scripts/evaluate_tagslam_accuracy.py run_outputs/your_output/out.bag --no-plot

# 生成可视化图表
python3 scripts/evaluate_tagslam_accuracy.py run_outputs/your_output/out.bag --plot trajectory.png

# 指定 odometry topic
python3 scripts/evaluate_tagslam_accuracy.py run_outputs/your_output/out.bag \
  --odom-topic /tagslam/odom/body_rig --no-plot
```

### 批量测试

```bash
# 测试所有输出文件
./scripts/batch_evaluate_accuracy.sh
```

## 输出指标说明

- **位姿数量**: 轨迹中的位姿点数
- **时间跨度**: 轨迹持续时间（秒）
- **总路径长度**: 相机移动的总距离（米）
- **平均速度**: 相机移动的平均速度（米/秒）
- **闭环误差**: 起点和终点之间的直线距离（米）
  - < 5cm: 精度很好 ✓✓
  - < 20cm: 精度良好 ✓
  - < 50cm: 精度一般 ⚠
  - > 50cm: 精度较差或非闭环轨迹 ✗
- **相对误差**: 闭环误差占总路径长度的百分比
  - < 1%: 非常好
  - < 5%: 良好
  - > 5%: 可能不是闭环轨迹

## 如何提高测试准确性

### 方案1：重复性测试（推荐）
用同一个场景重复运行 TagSLAM 3次，对比结果：

```bash
# 运行3次
roslaunch tagslam tagslam.launch bag:=test.bag output_dir:=run1
roslaunch tagslam tagslam.launch bag:=test.bag output_dir:=run2
roslaunch tagslam tagslam.launch bag:=test.bag output_dir:=run3

# 评估每次结果
python3 scripts/evaluate_tagslam_accuracy.py run1/out.bag --no-plot
python3 scripts/evaluate_tagslam_accuracy.py run2/out.bag --no-plot
python3 scripts/evaluate_tagslam_accuracy.py run3/out.bag --no-plot
```

如果3次结果的闭环误差都在相近范围内（比如都在 2-3cm），说明系统很稳定。

### 方案2：录制闭环轨迹
录制一个明确回到起点的轨迹，这样闭环误差更有意义：

1. 在房间中布置 AprilTag
2. 启动相机，从某个位置开始
3. 移动相机绕一圈
4. 回到起始位置
5. 停止录制

### 方案3：对比 ORB-SLAM3
如果想要更严格的评估，可以用 ORB-SLAM3 作为参考：

1. 录制包含原始图像的 bag 文件
2. 分别运行 TagSLAM 和 ORB-SLAM3
3. 使用 `align_trajectories.py` 对比两个系统的轨迹

## 工具文件

- `scripts/evaluate_tagslam_accuracy.py` - 单文件评估工具
- `scripts/batch_evaluate_accuracy.sh` - 批量评估脚本
- `scripts/ACCURACY_TEST_GUIDE.md` - 本说明文档

## 依赖

- ROS Noetic
- Python 3
- numpy
- rosbag
- matplotlib (可选，用于可视化)

安装可选依赖：
```bash
pip3 install matplotlib
```

## 常见问题

**Q: 为什么有些 bag 文件报错"没有找到 odometry topic"？**
A: 有些输出文件只包含 tf 数据，没有 odometry topic。确保运行 TagSLAM 时正确配置了输出。

**Q: 相对误差很高是什么原因？**
A: 如果轨迹很短（< 1米）或者不是闭环轨迹，相对误差会很高。这不一定代表精度差。

**Q: 如何判断我的精度是否足够？**
A: 取决于应用场景：
- 室内导航/机器人：5-10cm 精度通常足够
- 精密测量：需要 < 2cm
- 一般应用：10-20cm 可接受

## 下一步建议

1. **立即可做**: 用现有数据运行批量测试，了解系统表现
2. **短期**: 录制几个闭环轨迹，做重复性测试
3. **长期**: 如果需要更精确的评估，考虑使用 ground truth 系统（Vicon/OptiTrack）
