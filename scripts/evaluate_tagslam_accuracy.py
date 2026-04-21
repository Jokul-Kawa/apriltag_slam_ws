#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TagSLAM 精度评估工具
用于快速评估 TagSLAM 输出的轨迹质量
"""

import rosbag
import numpy as np
import argparse
import sys

try:
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d import Axes3D
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False


def extract_camera_trajectory(bag_file, odom_topic=None):
    """从 bag 文件中提取相机轨迹"""
    bag = rosbag.Bag(bag_file, 'r')

    timestamps = []
    positions = []
    orientations = []

    print(f"正在读取 {bag_file}...")

    # 获取所有 topic 信息
    info = bag.get_type_and_topic_info()
    topics = info.topics

    # 自动查找 odometry topic
    if odom_topic is None:
        odom_topics = [t for t in topics.keys() if 'odom' in t.lower()]
        if len(odom_topics) == 0:
            print(f"错误：在 bag 文件中没有找到 odometry topic")
            print(f"可用的 topics: {list(topics.keys())}")
            bag.close()
            return None, None, None
        odom_topic = odom_topics[0]
        print(f"自动选择 topic: {odom_topic}")

    # 从 odometry topic 读取
    for topic, msg, t in bag.read_messages(topics=[odom_topic]):
        ts = msg.header.stamp.to_sec()
        pos = msg.pose.pose.position
        rot = msg.pose.pose.orientation

        timestamps.append(ts)
        positions.append([pos.x, pos.y, pos.z])
        orientations.append([rot.x, rot.y, rot.z, rot.w])

    bag.close()

    if len(timestamps) == 0:
        print(f"错误：在 {odom_topic} 中没有找到轨迹数据")
        return None, None, None

    timestamps = np.array(timestamps)
    positions = np.array(positions)
    orientations = np.array(orientations)

    print(f"提取了 {len(timestamps)} 个位姿")

    return timestamps, positions, orientations


def compute_trajectory_stats(timestamps, positions):
    """计算轨迹统计信息"""
    if len(positions) < 2:
        return {}

    # 计算总距离
    diffs = np.diff(positions, axis=0)
    distances = np.linalg.norm(diffs, axis=1)
    total_distance = np.sum(distances)

    # 计算时间跨度
    duration = timestamps[-1] - timestamps[0]

    # 计算平均速度
    avg_speed = total_distance / duration if duration > 0 else 0

    # 计算起点和终点距离（闭环误差）
    loop_closure_error = np.linalg.norm(positions[-1] - positions[0])

    # 相对闭环误差
    relative_error = (loop_closure_error / total_distance * 100) if total_distance > 0 else 0

    # 计算轨迹范围
    bbox_min = np.min(positions, axis=0)
    bbox_max = np.max(positions, axis=0)
    bbox_size = bbox_max - bbox_min

    stats = {
        'num_poses': len(positions),
        'duration': duration,
        'total_distance': total_distance,
        'avg_speed': avg_speed,
        'loop_closure_error': loop_closure_error,
        'relative_error': relative_error,
        'bbox_min': bbox_min,
        'bbox_max': bbox_max,
        'bbox_size': bbox_size,
        'start_pos': positions[0],
        'end_pos': positions[-1]
    }

    return stats


def print_stats(stats):
    """打印统计信息"""
    print("\n" + "="*60)
    print("轨迹统计信息")
    print("="*60)
    print(f"位姿数量:        {stats['num_poses']}")
    print(f"时间跨度:        {stats['duration']:.2f} 秒")
    print(f"总路径长度:      {stats['total_distance']:.3f} 米")
    print(f"平均速度:        {stats['avg_speed']:.3f} 米/秒")
    print(f"\n起点位置:        [{stats['start_pos'][0]:.3f}, {stats['start_pos'][1]:.3f}, {stats['start_pos'][2]:.3f}]")
    print(f"终点位置:        [{stats['end_pos'][0]:.3f}, {stats['end_pos'][1]:.3f}, {stats['end_pos'][2]:.3f}]")
    print(f"\n闭环误差:        {stats['loop_closure_error']:.4f} 米")
    print(f"相对误差:        {stats['relative_error']:.2f}%")
    print(f"\n轨迹范围 (米):")
    print(f"  X: [{stats['bbox_min'][0]:.3f}, {stats['bbox_max'][0]:.3f}] (跨度: {stats['bbox_size'][0]:.3f})")
    print(f"  Y: [{stats['bbox_min'][1]:.3f}, {stats['bbox_max'][1]:.3f}] (跨度: {stats['bbox_size'][1]:.3f})")
    print(f"  Z: [{stats['bbox_min'][2]:.3f}, {stats['bbox_max'][2]:.3f}] (跨度: {stats['bbox_size'][2]:.3f})")
    print("="*60)

    # 精度评估
    print("\n精度评估:")
    if stats['loop_closure_error'] < 0.05:
        print("  ✓ 闭环误差很小 (< 5cm)，精度很好")
    elif stats['loop_closure_error'] < 0.2:
        print("  ✓ 闭环误差较小 (< 20cm)，精度良好")
    elif stats['loop_closure_error'] < 0.5:
        print("  ⚠ 闭环误差中等 (< 50cm)，精度一般")
    else:
        print("  ✗ 闭环误差较大 (> 50cm)，可能不是闭环轨迹或精度较差")

    if stats['relative_error'] < 1.0:
        print(f"  ✓ 相对误差 {stats['relative_error']:.2f}% < 1%，非常好")
    elif stats['relative_error'] < 5.0:
        print(f"  ✓ 相对误差 {stats['relative_error']:.2f}% < 5%，良好")
    else:
        print(f"  ⚠ 相对误差 {stats['relative_error']:.2f}% > 5%，可能不是闭环轨迹")


def plot_trajectory(positions, stats, output_file=None):
    """绘制3D轨迹"""
    if not HAS_MATPLOTLIB:
        print("\n警告: matplotlib 未安装，无法绘制图表")
        print("安装方法: pip3 install matplotlib")
        return

    fig = plt.figure(figsize=(12, 10))

    # 3D 轨迹图
    ax1 = fig.add_subplot(221, projection='3d')
    ax1.plot(positions[:, 0], positions[:, 1], positions[:, 2], 'b-', linewidth=1, label='轨迹')
    ax1.scatter(positions[0, 0], positions[0, 1], positions[0, 2],
                c='g', s=100, marker='o', label='起点')
    ax1.scatter(positions[-1, 0], positions[-1, 1], positions[-1, 2],
                c='r', s=100, marker='x', label='终点')
    ax1.set_xlabel('X (米)')
    ax1.set_ylabel('Y (米)')
    ax1.set_zlabel('Z (米)')
    ax1.set_title('3D 轨迹')
    ax1.legend()
    ax1.grid(True)

    # XY 平面投影
    ax2 = fig.add_subplot(222)
    ax2.plot(positions[:, 0], positions[:, 1], 'b-', linewidth=1)
    ax2.scatter(positions[0, 0], positions[0, 1], c='g', s=100, marker='o', label='起点')
    ax2.scatter(positions[-1, 0], positions[-1, 1], c='r', s=100, marker='x', label='终点')
    ax2.set_xlabel('X (米)')
    ax2.set_ylabel('Y (米)')
    ax2.set_title('XY 平面投影')
    ax2.legend()
    ax2.grid(True)
    ax2.axis('equal')

    # XZ 平面投影
    ax3 = fig.add_subplot(223)
    ax3.plot(positions[:, 0], positions[:, 2], 'b-', linewidth=1)
    ax3.scatter(positions[0, 0], positions[0, 2], c='g', s=100, marker='o', label='起点')
    ax3.scatter(positions[-1, 0], positions[-1, 2], c='r', s=100, marker='x', label='终点')
    ax3.set_xlabel('X (米)')
    ax3.set_ylabel('Z (米)')
    ax3.set_title('XZ 平面投影')
    ax3.legend()
    ax3.grid(True)
    ax3.axis('equal')

    # 时间-距离图
    ax4 = fig.add_subplot(224)
    diffs = np.diff(positions, axis=0)
    distances = np.linalg.norm(diffs, axis=1)
    cumulative_dist = np.concatenate([[0], np.cumsum(distances)])
    time_from_start = np.linspace(0, stats['duration'], len(positions))
    ax4.plot(time_from_start, cumulative_dist, 'b-', linewidth=2)
    ax4.set_xlabel('时间 (秒)')
    ax4.set_ylabel('累积距离 (米)')
    ax4.set_title('时间-距离曲线')
    ax4.grid(True)

    plt.tight_layout()

    if output_file:
        plt.savefig(output_file, dpi=150)
        print(f"\n图表已保存到: {output_file}")
    else:
        plt.show()


def main():
    parser = argparse.ArgumentParser(
        description='评估 TagSLAM 输出的轨迹质量',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s out.bag
  %(prog)s out.bag --odom-topic /tagslam/odom/body_rig
  %(prog)s out.bag --plot trajectory.png
        """)

    parser.add_argument('bag_file', help='TagSLAM 输出的 bag 文件')
    parser.add_argument('--odom-topic', default=None,
                        help='Odometry topic 名称 (默认: 自动检测)')
    parser.add_argument('--plot', metavar='FILE',
                        help='保存轨迹图到文件 (如果不指定则显示)')
    parser.add_argument('--no-plot', action='store_true',
                        help='不显示图表')

    args = parser.parse_args()

    # 提取轨迹
    timestamps, positions, orientations = extract_camera_trajectory(
        args.bag_file, args.odom_topic)

    if timestamps is None:
        return 1

    # 计算统计信息
    stats = compute_trajectory_stats(timestamps, positions)

    # 打印统计信息
    print_stats(stats)

    # 绘制轨迹
    if not args.no_plot:
        plot_trajectory(positions, stats, args.plot)

    return 0


if __name__ == '__main__':
    sys.exit(main())
