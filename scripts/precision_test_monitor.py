#!/usr/bin/env python3

import argparse
import json
import math
import os
import sys
import time
from collections import deque

rosgraph = None
rospy = None
ApriltagArrayStamped = None
Odometry = None
tf = None


def parse_expected_distances(raw_value):
    if not raw_value:
        return []
    values = []
    for chunk in raw_value.split(","):
        text = chunk.strip()
        if not text:
            continue
        values.append(float(text))
    return values


def parse_expected_tag_pairs(raw_value):
    if not raw_value:
        return []

    pairs = []
    for chunk in raw_value.split(","):
        text = chunk.strip()
        if not text:
            continue

        if ":" not in text:
            raise ValueError(
                "invalid tag pair entry '%s', expected format like 31-38:2.10" % text
            )
        pair_text, distance_text = text.split(":", 1)
        pair_text = pair_text.strip()
        distance_text = distance_text.strip()
        if "-" not in pair_text:
            raise ValueError(
                "invalid tag pair entry '%s', expected tag ids like 31-38" % text
            )
        first_text, second_text = pair_text.split("-", 1)
        tag_a = int(first_text.strip())
        tag_b = int(second_text.strip())
        expected_distance = float(distance_text)
        pairs.append(
            {
                "tag_a": min(tag_a, tag_b),
                "tag_b": max(tag_a, tag_b),
                "expected_distance_m": expected_distance,
            }
        )
    return pairs


def euclidean(a, b):
    dx = a[0] - b[0]
    dy = a[1] - b[1]
    dz = a[2] - b[2]
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def mean_position(samples):
    count = float(len(samples))
    return (
        sum(sample["position"][0] for sample in samples) / count,
        sum(sample["position"][1] for sample in samples) / count,
        sum(sample["position"][2] for sample in samples) / count,
    )


def rms_distance(samples, center):
    if not samples:
        return 0.0
    mean_sq = sum(euclidean(sample["position"], center) ** 2 for sample in samples) / float(
        len(samples)
    )
    return math.sqrt(mean_sq)


def percentile(values, ratio):
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    clamped = min(max(ratio, 0.0), 1.0)
    index = int(round(clamped * (len(ordered) - 1)))
    return ordered[index]


def bounding_box(points):
    if not points:
        return {
            "min": [0.0, 0.0, 0.0],
            "max": [0.0, 0.0, 0.0],
            "size": [0.0, 0.0, 0.0],
        }

    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    zs = [point[2] for point in points]
    bbox_min = [min(xs), min(ys), min(zs)]
    bbox_max = [max(xs), max(ys), max(zs)]
    return {
        "min": bbox_min,
        "max": bbox_max,
        "size": [
            bbox_max[0] - bbox_min[0],
            bbox_max[1] - bbox_min[1],
            bbox_max[2] - bbox_min[2],
        ],
    }


def metric_status(value, good_threshold, warn_threshold):
    if value is None:
        return "n/a"
    if value <= good_threshold:
        return "good"
    if value <= warn_threshold:
        return "warn"
    return "fail"


class PrecisionTestMonitor:
    def __init__(self, args):
        self.output_dir = args.output_dir
        self.summary_json_path = os.path.join(self.output_dir, "precision_test_summary.json")
        self.summary_text_path = os.path.join(self.output_dir, "precision_test_summary.txt")
        self.checkpoints_path = os.path.join(self.output_dir, "precision_test_checkpoints.csv")
        self.tag_pairs_path = os.path.join(self.output_dir, "precision_test_tag_pairs.csv")

        self.dense_odom_topic = args.dense_odom_topic
        self.sparse_odom_topic = args.sparse_odom_topic
        self.tag_topic = args.tag_topic
        self.expected_distances = parse_expected_distances(args.expected_distances)
        self.expected_tag_pairs = parse_expected_tag_pairs(args.expected_tag_pairs)
        self.tf_fixed_frame = args.tf_fixed_frame
        self.tag_prefix = args.tag_prefix
        self.status_period = max(args.status_period, 1.0)
        self.min_loop_distance = max(args.min_loop_distance, 0.0)
        self.stationary_window_sec = max(args.stationary_window_sec, 0.5)
        self.stationary_min_duration = max(args.stationary_min_duration, 0.5)
        self.stationary_radius = max(args.stationary_radius, 0.002)
        self.stationary_min_separation = max(args.stationary_min_separation, 0.02)
        self.stationary_detection_radius = max(
            args.stationary_detection_radius,
            self.stationary_radius,
            0.10,
        )
        self.stationary_detection_displacement = max(
            args.stationary_detection_displacement,
            self.stationary_radius,
            0.06,
        )
        self.stationary_min_visible_ratio = min(max(args.stationary_min_visible_ratio, 0.0), 1.0)
        self.stale_tag_timeout = max(args.stale_tag_timeout, 0.05)
        self.good_loop_error = max(args.good_loop_error, 0.0)
        self.warn_loop_error = max(args.warn_loop_error, self.good_loop_error)
        self.good_relative_loop_error = max(args.good_relative_loop_error, 0.0)
        self.warn_relative_loop_error = max(
            args.warn_relative_loop_error,
            self.good_relative_loop_error,
        )
        self.good_checkpoint_abs_error = max(args.good_checkpoint_abs_error, 0.0)
        self.warn_checkpoint_abs_error = max(
            args.warn_checkpoint_abs_error,
            self.good_checkpoint_abs_error,
        )
        self.good_jitter_rms = max(args.good_jitter_rms, 0.0)
        self.warn_jitter_rms = max(args.warn_jitter_rms, self.good_jitter_rms)
        self.good_tag_gap = max(args.good_tag_gap, 0.0)
        self.warn_tag_gap = max(args.warn_tag_gap, self.good_tag_gap)
        self.good_dense_gap = max(args.good_dense_gap, 0.0)
        self.warn_dense_gap = max(args.warn_dense_gap, self.good_dense_gap)

        self.recent_samples = deque()
        self.active_stationary_samples = []
        self.stationary_active = False
        self.last_checkpoint_position = None

        self.checkpoints = []
        self.dense_positions = []
        self.first_dense_position = None
        self.last_dense_position = None
        self.first_dense_stamp = None
        self.last_dense_stamp = None
        self.total_distance = 0.0
        self.dense_count = 0
        self.sparse_count = 0
        self.tag_message_count = 0
        self.tag_visible_message_count = 0
        self.max_visible_tags = 0
        self.current_visible_tags = 0
        self.current_visible_tag_ids = []
        self.last_dense_gap = 0.0
        self.last_sparse_stamp = None
        self.max_dense_gap = 0.0
        self.max_sparse_gap = 0.0
        self.last_tag_message_time = None
        self.last_visible_tag_time = None
        self.current_blind_started_at = None
        self.blind_events = []
        self.last_status_print = 0.0
        self.summary_written = False
        self.listener = tf.TransformListener() if self.expected_tag_pairs else None

        rospy.Subscriber(self.dense_odom_topic, Odometry, self.handle_dense_odom, queue_size=100)
        rospy.Subscriber(self.sparse_odom_topic, Odometry, self.handle_sparse_odom, queue_size=100)
        rospy.Subscriber(self.tag_topic, ApriltagArrayStamped, self.handle_tags, queue_size=100)
        self.timer = rospy.Timer(rospy.Duration(self.status_period), self.handle_status_timer)
        rospy.on_shutdown(self.handle_shutdown)

        rospy.loginfo(
            "precision_test_monitor dense=%s sparse=%s tags=%s output=%s expected=%s stationary(radius=%.3f detect_radius=%.3f detect_disp=%.3f visible_ratio>=%.2f)",
            self.dense_odom_topic,
            self.sparse_odom_topic,
            self.tag_topic,
            self.output_dir,
            self.expected_distances,
            self.stationary_radius,
            self.stationary_detection_radius,
            self.stationary_detection_displacement,
            self.stationary_min_visible_ratio,
        )
        if self.expected_tag_pairs:
            rospy.loginfo(
                "precision_test_monitor tag_pair_eval fixed_frame=%s tag_prefix=%s pairs=%s",
                self.tf_fixed_frame,
                self.tag_prefix,
                [
                    "%d-%d:%.3f"
                    % (
                        item["tag_a"],
                        item["tag_b"],
                        item["expected_distance_m"],
                    )
                    for item in self.expected_tag_pairs
                ],
            )

    def ros_time_to_float(self, stamp):
        if stamp is None or stamp == rospy.Time():
            return time.time()
        return stamp.to_sec()

    def make_sample(self, stamp_sec, position):
        return {
            "stamp": stamp_sec,
            "position": position,
            "visible_tags": self.current_visible_tags,
        }

    def handle_dense_odom(self, msg):
        stamp_sec = self.ros_time_to_float(msg.header.stamp)
        position = (
            msg.pose.pose.position.x,
            msg.pose.pose.position.y,
            msg.pose.pose.position.z,
        )

        if self.last_dense_stamp is not None:
            self.last_dense_gap = max(stamp_sec - self.last_dense_stamp, 0.0)
            self.max_dense_gap = max(self.max_dense_gap, self.last_dense_gap)
        self.last_dense_stamp = stamp_sec

        if self.first_dense_position is None:
            self.first_dense_position = position
            self.first_dense_stamp = stamp_sec
        else:
            self.total_distance += euclidean(self.last_dense_position, position)

        self.last_dense_position = position
        self.dense_positions.append(position)
        self.dense_count += 1

        self.recent_samples.append(self.make_sample(stamp_sec, position))
        self.trim_recent_samples(stamp_sec)
        self.update_stationary_state()

    def handle_sparse_odom(self, msg):
        stamp_sec = self.ros_time_to_float(msg.header.stamp)
        if self.last_sparse_stamp is not None:
            self.max_sparse_gap = max(self.max_sparse_gap, max(stamp_sec - self.last_sparse_stamp, 0.0))
        self.last_sparse_stamp = stamp_sec
        self.sparse_count += 1

    def handle_tags(self, msg):
        stamp_sec = self.ros_time_to_float(msg.header.stamp)
        visible_ids = sorted(int(tag.id) for tag in msg.apriltags)
        visible_count = len(visible_ids)

        self.tag_message_count += 1
        self.last_tag_message_time = stamp_sec
        self.current_visible_tags = visible_count
        self.current_visible_tag_ids = visible_ids
        self.max_visible_tags = max(self.max_visible_tags, visible_count)

        if visible_count > 0:
            self.tag_visible_message_count += 1
            self.last_visible_tag_time = stamp_sec
            if self.current_blind_started_at is not None:
                blind_duration = max(stamp_sec - self.current_blind_started_at, 0.0)
                self.blind_events.append(
                    {
                        "start_time": self.current_blind_started_at,
                        "end_time": stamp_sec,
                        "duration_sec": blind_duration,
                    }
                )
                rospy.loginfo(
                    "precision_test_monitor tag gap closed after %.2f s, visible tags=%s",
                    blind_duration,
                    visible_ids,
                )
                self.current_blind_started_at = None
        elif self.current_blind_started_at is None:
            self.current_blind_started_at = stamp_sec

    def trim_recent_samples(self, now_sec):
        min_stamp = now_sec - self.stationary_window_sec
        while self.recent_samples and self.recent_samples[0]["stamp"] < min_stamp:
            self.recent_samples.popleft()

    def window_stationary_metrics(self):
        samples = list(self.recent_samples)
        if len(samples) < 2:
            return None

        duration = samples[-1]["stamp"] - samples[0]["stamp"]
        if duration < self.stationary_min_duration:
            return None

        center = mean_position(samples)
        distances = [euclidean(sample["position"], center) for sample in samples]
        max_radius = max(distances)
        rms_radius = rms_distance(samples, center)
        p90_radius = percentile(distances, 0.90)
        start_position = samples[0]["position"]
        end_position = samples[-1]["position"]
        displacement = euclidean(start_position, end_position)
        visible_ratio = (
            sum(1 for sample in samples if sample["visible_tags"] > 0) / float(len(samples))
        )
        mean_visible_tags = sum(sample["visible_tags"] for sample in samples) / float(len(samples))

        return {
            "duration_sec": duration,
            "center": center,
            "max_radius_m": max_radius,
            "rms_radius_m": rms_radius,
            "p90_radius_m": p90_radius,
            "displacement_m": displacement,
            "visible_ratio": visible_ratio,
            "mean_visible_tags": mean_visible_tags,
        }

    def window_is_stationary(self):
        metrics = self.window_stationary_metrics()
        if metrics is None:
            return False
        if metrics["visible_ratio"] < self.stationary_min_visible_ratio:
            return False

        strict_stationary = (
            metrics["max_radius_m"] <= self.stationary_radius
            and metrics["displacement_m"] <= self.stationary_radius
        )
        if strict_stationary:
            return True

        # Handheld tests often have estimator jitter while the operator is actually stopped.
        # Use a looser detection gate so we still record the checkpoint and report the jitter.
        handheld_stationary = (
            metrics["p90_radius_m"] <= self.stationary_detection_radius
            and metrics["displacement_m"] <= self.stationary_detection_displacement
        )
        return handheld_stationary

    def update_stationary_state(self):
        stable_now = self.window_is_stationary()

        if stable_now:
            if not self.stationary_active:
                self.stationary_active = True
                self.active_stationary_samples = list(self.recent_samples)
            else:
                last_active_stamp = self.active_stationary_samples[-1]["stamp"]
                for sample in self.recent_samples:
                    if sample["stamp"] > last_active_stamp:
                        self.active_stationary_samples.append(sample)
        elif self.stationary_active:
            self.finalize_stationary_checkpoint()

    def finalize_stationary_checkpoint(self):
        self.stationary_active = False
        samples = self.deduplicate_samples(self.active_stationary_samples)
        self.active_stationary_samples = []

        if len(samples) < 2:
            return

        duration = samples[-1]["stamp"] - samples[0]["stamp"]
        if duration < self.stationary_min_duration:
            return

        center = mean_position(samples)
        if (
            self.last_checkpoint_position is not None
            and euclidean(center, self.last_checkpoint_position) < self.stationary_min_separation
        ):
            return

        jitter_rms = rms_distance(samples, center)
        jitter_max = max(euclidean(sample["position"], center) for sample in samples)
        visible_values = [sample["visible_tags"] for sample in samples]

        checkpoint = {
            "index": len(self.checkpoints) + 1,
            "start_time": samples[0]["stamp"],
            "end_time": samples[-1]["stamp"],
            "duration_sec": duration,
            "position": {
                "x": center[0],
                "y": center[1],
                "z": center[2],
            },
            "jitter_rms_m": jitter_rms,
            "jitter_max_m": jitter_max,
            "mean_visible_tags": sum(visible_values) / float(len(visible_values)),
            "max_visible_tags": max(visible_values),
        }
        self.checkpoints.append(checkpoint)
        self.last_checkpoint_position = center

        rospy.loginfo(
            "precision_test_monitor checkpoint %d recorded, duration %.2f s, jitter %.3f m, pos=(%.3f, %.3f, %.3f)",
            checkpoint["index"],
            duration,
            jitter_rms,
            center[0],
            center[1],
            center[2],
        )

    def deduplicate_samples(self, samples):
        deduped = []
        last_stamp = None
        for sample in samples:
            if last_stamp is not None and abs(sample["stamp"] - last_stamp) < 1e-6:
                continue
            deduped.append(sample)
            last_stamp = sample["stamp"]
        return deduped

    def current_blind_duration(self):
        if self.current_blind_started_at is None:
            return 0.0
        if self.last_dense_stamp is not None:
            return max(self.last_dense_stamp - self.current_blind_started_at, 0.0)
        return max(time.time() - self.current_blind_started_at, 0.0)

    def refresh_tag_gap_state(self, now_sec):
        if self.last_visible_tag_time is None:
            return

        if self.current_visible_tags > 0 and self.last_tag_message_time is not None:
            if now_sec - self.last_tag_message_time > self.stale_tag_timeout:
                self.current_visible_tags = 0
                if self.current_blind_started_at is None:
                    self.current_blind_started_at = self.last_tag_message_time

        if self.current_visible_tags == 0 and self.current_blind_started_at is None:
            if now_sec - self.last_visible_tag_time > self.stale_tag_timeout:
                self.current_blind_started_at = self.last_visible_tag_time

    def build_checkpoint_distances(self):
        comparisons = []
        if len(self.checkpoints) < 2:
            return comparisons

        for index in range(len(self.checkpoints) - 1):
            start = self.checkpoints[index]["position"]
            end = self.checkpoints[index + 1]["position"]
            measured = euclidean(
                (start["x"], start["y"], start["z"]),
                (end["x"], end["y"], end["z"]),
            )
            entry = {
                "segment_index": index + 1,
                "from_checkpoint": self.checkpoints[index]["index"],
                "to_checkpoint": self.checkpoints[index + 1]["index"],
                "measured_distance_m": measured,
            }
            if index < len(self.expected_distances):
                expected = self.expected_distances[index]
                abs_error = abs(measured - expected)
                entry["expected_distance_m"] = expected
                entry["abs_error_m"] = abs_error
                entry["relative_error_percent"] = (abs_error / expected * 100.0) if expected > 1e-9 else 0.0
            comparisons.append(entry)
        return comparisons

    def build_checkpoint_error_stats(self, comparisons):
        abs_errors = [
            item["abs_error_m"] for item in comparisons if "abs_error_m" in item
        ]
        if not abs_errors:
            return {
                "count": 0,
                "mean_abs_error_m": None,
                "max_abs_error_m": None,
                "rmse_m": None,
            }
        mean_abs = sum(abs_errors) / float(len(abs_errors))
        rmse = math.sqrt(sum(error * error for error in abs_errors) / float(len(abs_errors)))
        return {
            "count": len(abs_errors),
            "mean_abs_error_m": mean_abs,
            "max_abs_error_m": max(abs_errors),
            "rmse_m": rmse,
        }

    def collect_tag_positions(self):
        positions = {}
        if self.listener is None:
            return positions

        required_ids = sorted(
            {
                item["tag_a"]
                for item in self.expected_tag_pairs
            }
            | {
                item["tag_b"]
                for item in self.expected_tag_pairs
            }
        )
        for tag_id in required_ids:
            frame_name = "%s%d" % (self.tag_prefix, tag_id)
            try:
                translation, _rotation = self.listener.lookupTransform(
                    self.tf_fixed_frame,
                    frame_name,
                    rospy.Time(0),
                )
            except Exception:
                continue
            positions[tag_id] = {
                "x": float(translation[0]),
                "y": float(translation[1]),
                "z": float(translation[2]),
            }
        return positions

    def build_tag_pair_distances(self, tag_positions):
        comparisons = []
        for index, item in enumerate(self.expected_tag_pairs, start=1):
            entry = {
                "pair_index": index,
                "tag_a": item["tag_a"],
                "tag_b": item["tag_b"],
                "expected_distance_m": item["expected_distance_m"],
            }
            tag_a_position = tag_positions.get(item["tag_a"])
            tag_b_position = tag_positions.get(item["tag_b"])
            if tag_a_position is None or tag_b_position is None:
                entry["available"] = False
                comparisons.append(entry)
                continue

            measured = euclidean(
                (
                    tag_a_position["x"],
                    tag_a_position["y"],
                    tag_a_position["z"],
                ),
                (
                    tag_b_position["x"],
                    tag_b_position["y"],
                    tag_b_position["z"],
                ),
            )
            abs_error = abs(measured - item["expected_distance_m"])
            entry["available"] = True
            entry["measured_distance_m"] = measured
            entry["abs_error_m"] = abs_error
            entry["relative_error_percent"] = (
                abs_error / item["expected_distance_m"] * 100.0
                if item["expected_distance_m"] > 1e-9
                else 0.0
            )
            comparisons.append(entry)
        return comparisons

    def build_quality_summary(self, summary, checkpoint_error_stats, tag_pair_error_stats):
        metrics = {}
        loop_ready = summary["loop_eval_ready"]
        loop_value = summary["loop_closure_error_m"] if loop_ready else None
        rel_loop_value = summary["relative_loop_error_percent"] if loop_ready else None

        metrics["loop_closure_error"] = {
            "value": loop_value,
            "unit": "m",
            "status": metric_status(loop_value, self.good_loop_error, self.warn_loop_error),
        }
        metrics["relative_loop_error"] = {
            "value": rel_loop_value,
            "unit": "%",
            "status": metric_status(
                rel_loop_value,
                self.good_relative_loop_error,
                self.warn_relative_loop_error,
            ),
        }
        metrics["checkpoint_mean_abs_error"] = {
            "value": checkpoint_error_stats["mean_abs_error_m"],
            "unit": "m",
            "status": metric_status(
                checkpoint_error_stats["mean_abs_error_m"],
                self.good_checkpoint_abs_error,
                self.warn_checkpoint_abs_error,
            ),
        }
        metrics["checkpoint_max_abs_error"] = {
            "value": checkpoint_error_stats["max_abs_error_m"],
            "unit": "m",
            "status": metric_status(
                checkpoint_error_stats["max_abs_error_m"],
                self.good_checkpoint_abs_error,
                self.warn_checkpoint_abs_error,
            ),
        }
        metrics["tag_pair_mean_abs_error"] = {
            "value": tag_pair_error_stats["mean_abs_error_m"],
            "unit": "m",
            "status": metric_status(
                tag_pair_error_stats["mean_abs_error_m"],
                self.good_checkpoint_abs_error,
                self.warn_checkpoint_abs_error,
            ),
        }
        metrics["tag_pair_max_abs_error"] = {
            "value": tag_pair_error_stats["max_abs_error_m"],
            "unit": "m",
            "status": metric_status(
                tag_pair_error_stats["max_abs_error_m"],
                self.good_checkpoint_abs_error,
                self.warn_checkpoint_abs_error,
            ),
        }
        metrics["checkpoint_jitter_rms"] = {
            "value": summary["mean_checkpoint_jitter_rms_m"],
            "unit": "m",
            "status": metric_status(
                summary["mean_checkpoint_jitter_rms_m"],
                self.good_jitter_rms,
                self.warn_jitter_rms,
            ),
        }
        metrics["max_tag_gap"] = {
            "value": summary["max_tag_gap_sec"],
            "unit": "s",
            "status": metric_status(
                summary["max_tag_gap_sec"],
                self.good_tag_gap,
                self.warn_tag_gap,
            ),
        }
        metrics["max_dense_odom_gap"] = {
            "value": summary["max_dense_odom_gap_sec"],
            "unit": "s",
            "status": metric_status(
                summary["max_dense_odom_gap_sec"],
                self.good_dense_gap,
                self.warn_dense_gap,
            ),
        }

        statuses = [item["status"] for item in metrics.values() if item["status"] != "n/a"]
        if not statuses:
            overall = "n/a"
        elif any(status == "fail" for status in statuses):
            overall = "fail"
        elif any(status == "warn" for status in statuses):
            overall = "warn"
        else:
            overall = "pass"

        return {
            "overall_status": overall,
            "metrics": metrics,
            "thresholds": {
                "good_loop_error_m": self.good_loop_error,
                "warn_loop_error_m": self.warn_loop_error,
                "good_relative_loop_error_percent": self.good_relative_loop_error,
                "warn_relative_loop_error_percent": self.warn_relative_loop_error,
                "good_checkpoint_abs_error_m": self.good_checkpoint_abs_error,
                "warn_checkpoint_abs_error_m": self.warn_checkpoint_abs_error,
                "good_jitter_rms_m": self.good_jitter_rms,
                "warn_jitter_rms_m": self.warn_jitter_rms,
                "good_tag_gap_sec": self.good_tag_gap,
                "warn_tag_gap_sec": self.warn_tag_gap,
                "good_dense_gap_sec": self.good_dense_gap,
                "warn_dense_gap_sec": self.warn_dense_gap,
            },
        }

    def build_summary(self):
        now_sec = self.last_dense_stamp or time.time()
        self.refresh_tag_gap_state(now_sec)

        if self.stationary_active:
            self.finalize_stationary_checkpoint()

        if self.current_blind_started_at is not None:
            current_gap = self.current_blind_duration()
            self.blind_events.append(
                {
                    "start_time": self.current_blind_started_at,
                    "end_time": self.last_dense_stamp or time.time(),
                    "duration_sec": current_gap,
                }
            )
            self.current_blind_started_at = None

        total_duration = 0.0
        loop_closure_error = None
        relative_loop_error = None
        if self.first_dense_stamp is not None and self.last_dense_stamp is not None:
            total_duration = max(self.last_dense_stamp - self.first_dense_stamp, 0.0)
        if self.first_dense_position is not None and self.last_dense_position is not None:
            loop_closure_error = euclidean(self.first_dense_position, self.last_dense_position)
            if self.total_distance > 1e-9:
                relative_loop_error = loop_closure_error / self.total_distance * 100.0

        bbox = bounding_box(self.dense_positions)
        comparisons = self.build_checkpoint_distances()
        checkpoint_error_stats = self.build_checkpoint_error_stats(comparisons)
        tag_positions = self.collect_tag_positions()
        tag_pair_distances = self.build_tag_pair_distances(tag_positions)
        tag_pair_error_stats = self.build_checkpoint_error_stats(tag_pair_distances)
        jitter_values = [checkpoint["jitter_rms_m"] for checkpoint in self.checkpoints]
        max_tag_gap = max([event["duration_sec"] for event in self.blind_events], default=0.0)

        summary = {
            "dense_odom_topic": self.dense_odom_topic,
            "sparse_odom_topic": self.sparse_odom_topic,
            "tag_topic": self.tag_topic,
            "dense_pose_count": self.dense_count,
            "sparse_pose_count": self.sparse_count,
            "tag_message_count": self.tag_message_count,
            "tag_visible_message_count": self.tag_visible_message_count,
            "max_visible_tags": self.max_visible_tags,
            "duration_sec": total_duration,
            "total_distance_m": self.total_distance,
            "loop_closure_error_m": loop_closure_error,
            "relative_loop_error_percent": relative_loop_error,
            "trajectory_bbox": bbox,
            "max_dense_odom_gap_sec": self.max_dense_gap,
            "max_sparse_odom_gap_sec": self.max_sparse_gap,
            "max_tag_gap_sec": max_tag_gap,
            "blind_gap_count": len(self.blind_events),
            "blind_events": self.blind_events,
            "checkpoint_count": len(self.checkpoints),
            "checkpoints": self.checkpoints,
            "checkpoint_distances": comparisons,
            "checkpoint_error_stats": checkpoint_error_stats,
            "expected_distances_m": self.expected_distances,
            "tag_positions": tag_positions,
            "expected_tag_pairs": self.expected_tag_pairs,
            "tag_pair_distances": tag_pair_distances,
            "tag_pair_error_stats": tag_pair_error_stats,
            "mean_checkpoint_jitter_rms_m": (
                sum(jitter_values) / float(len(jitter_values)) if jitter_values else None
            ),
            "checkpoint_detection": {
                "strict_radius_m": self.stationary_radius,
                "handheld_detection_radius_m": self.stationary_detection_radius,
                "handheld_detection_displacement_m": self.stationary_detection_displacement,
                "min_visible_ratio": self.stationary_min_visible_ratio,
            },
            "tag_pair_detection": {
                "fixed_frame": self.tf_fixed_frame,
                "tag_prefix": self.tag_prefix,
            },
            "min_loop_distance_for_eval_m": self.min_loop_distance,
            "loop_eval_ready": self.total_distance >= self.min_loop_distance,
        }
        summary["quality"] = self.build_quality_summary(
            summary,
            checkpoint_error_stats,
            tag_pair_error_stats,
        )
        return summary

    def summary_lines(self, summary):
        lines = []
        lines.append("========================================")
        lines.append("TagSLAM Precision Test Summary")
        lines.append("========================================")
        lines.append("dense poses:        %d" % summary["dense_pose_count"])
        lines.append("sparse poses:       %d" % summary["sparse_pose_count"])
        lines.append("duration:           %.2f s" % summary["duration_sec"])
        lines.append("path length:        %.3f m" % summary["total_distance_m"])

        if summary["loop_closure_error_m"] is None:
            lines.append("loop closure:       unavailable")
        else:
            lines.append("loop closure:       %.3f m" % summary["loop_closure_error_m"])
            if summary["relative_loop_error_percent"] is not None:
                lines.append(
                    "relative loop err:  %.2f%%" % summary["relative_loop_error_percent"]
                )

        bbox = summary["trajectory_bbox"]["size"]
        lines.append(
            "trajectory span:    x=%.2f m  y=%.2f m  z=%.2f m" % (bbox[0], bbox[1], bbox[2])
        )
        lines.append("max dense odom gap: %.3f s" % summary["max_dense_odom_gap_sec"])
        lines.append("max sparse gap:     %.3f s" % summary["max_sparse_odom_gap_sec"])
        lines.append("max tag gap:        %.3f s" % summary["max_tag_gap_sec"])
        lines.append("checkpoints:        %d" % summary["checkpoint_count"])

        mean_jitter = summary["mean_checkpoint_jitter_rms_m"]
        if mean_jitter is not None:
            lines.append("mean checkpoint rms jitter: %.3f m" % mean_jitter)

        checkpoint_error_stats = summary["checkpoint_error_stats"]
        if checkpoint_error_stats["count"] > 0:
            lines.append(
                "mean checkpoint abs err: %.3f m"
                % checkpoint_error_stats["mean_abs_error_m"]
            )
            lines.append(
                "max checkpoint abs err:  %.3f m"
                % checkpoint_error_stats["max_abs_error_m"]
            )

        tag_pair_error_stats = summary["tag_pair_error_stats"]
        if tag_pair_error_stats["count"] > 0:
            lines.append(
                "mean tag-pair abs err:   %.3f m"
                % tag_pair_error_stats["mean_abs_error_m"]
            )
            lines.append(
                "max tag-pair abs err:    %.3f m"
                % tag_pair_error_stats["max_abs_error_m"]
            )

        if not summary["loop_eval_ready"]:
            lines.append(
                "loop evaluation note: path length below %.2f m, treat loop error only as reference"
                % summary["min_loop_distance_for_eval_m"]
            )

        lines.append("----------------------------------------")
        lines.append("Quality Gates")
        lines.append("----------------------------------------")
        quality = summary["quality"]
        lines.append("overall: %s" % quality["overall_status"].upper())
        for metric_name, metric in quality["metrics"].items():
            value = metric["value"]
            if value is None:
                value_text = "n/a"
            else:
                value_text = "%.3f %s" % (value, metric["unit"])
            lines.append(
                "%s: %s (%s)"
                % (metric_name, value_text, metric["status"].upper())
            )

        if summary["checkpoint_distances"]:
            lines.append("----------------------------------------")
            lines.append("Checkpoint Distances")
            lines.append("----------------------------------------")
            for item in summary["checkpoint_distances"]:
                base = "cp%d -> cp%d: %.3f m" % (
                    item["from_checkpoint"],
                    item["to_checkpoint"],
                    item["measured_distance_m"],
                )
                if "expected_distance_m" in item:
                    base += "  expected %.3f m  abs err %.3f m (%.2f%%)" % (
                        item["expected_distance_m"],
                        item["abs_error_m"],
                        item["relative_error_percent"],
                    )
                lines.append(base)

        if summary["tag_pair_distances"]:
            lines.append("----------------------------------------")
            lines.append("Tag Pair Distances")
            lines.append("----------------------------------------")
            for item in summary["tag_pair_distances"]:
                if not item.get("available", False):
                    lines.append(
                        "tag%d <-> tag%d: unavailable"
                        % (item["tag_a"], item["tag_b"])
                    )
                    continue
                lines.append(
                    "tag%d <-> tag%d: %.3f m  expected %.3f m  abs err %.3f m (%.2f%%)"
                    % (
                        item["tag_a"],
                        item["tag_b"],
                        item["measured_distance_m"],
                        item["expected_distance_m"],
                        item["abs_error_m"],
                        item["relative_error_percent"],
                    )
                )

        if summary["checkpoints"]:
            lines.append("----------------------------------------")
            lines.append("Checkpoints")
            lines.append("----------------------------------------")
            for checkpoint in summary["checkpoints"]:
                lines.append(
                    "cp%d: pos=(%.3f, %.3f, %.3f) stay=%.2f s jitter=%.3f m tags(avg/max)=%.1f/%d"
                    % (
                        checkpoint["index"],
                        checkpoint["position"]["x"],
                        checkpoint["position"]["y"],
                        checkpoint["position"]["z"],
                        checkpoint["duration_sec"],
                        checkpoint["jitter_rms_m"],
                        checkpoint["mean_visible_tags"],
                        checkpoint["max_visible_tags"],
                    )
                )

        return lines

    def write_outputs(self, summary):
        os.makedirs(self.output_dir, exist_ok=True)

        with open(self.summary_json_path, "w", encoding="utf-8") as handle:
            json.dump(summary, handle, indent=2, ensure_ascii=False)

        with open(self.summary_text_path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(self.summary_lines(summary)))
            handle.write("\n")

        with open(self.checkpoints_path, "w", encoding="utf-8") as handle:
            handle.write(
                "index,start_time,end_time,duration_sec,x,y,z,jitter_rms_m,jitter_max_m,mean_visible_tags,max_visible_tags\n"
            )
            for checkpoint in summary["checkpoints"]:
                handle.write(
                    "%d,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.3f,%d\n"
                    % (
                        checkpoint["index"],
                        checkpoint["start_time"],
                        checkpoint["end_time"],
                        checkpoint["duration_sec"],
                        checkpoint["position"]["x"],
                        checkpoint["position"]["y"],
                        checkpoint["position"]["z"],
                        checkpoint["jitter_rms_m"],
                        checkpoint["jitter_max_m"],
                        checkpoint["mean_visible_tags"],
                        checkpoint["max_visible_tags"],
                    )
                )

        with open(self.tag_pairs_path, "w", encoding="utf-8") as handle:
            handle.write(
                "pair_index,tag_a,tag_b,expected_distance_m,measured_distance_m,abs_error_m,relative_error_percent,available\n"
            )
            for item in summary["tag_pair_distances"]:
                handle.write(
                    "%d,%d,%d,%.6f,%s,%s,%s,%d\n"
                    % (
                        item["pair_index"],
                        item["tag_a"],
                        item["tag_b"],
                        item["expected_distance_m"],
                        ("%.6f" % item["measured_distance_m"]) if "measured_distance_m" in item else "",
                        ("%.6f" % item["abs_error_m"]) if "abs_error_m" in item else "",
                        ("%.6f" % item["relative_error_percent"]) if "relative_error_percent" in item else "",
                        1 if item.get("available", False) else 0,
                    )
                )

        rospy.loginfo("precision_test_monitor wrote %s", self.summary_text_path)

    def handle_status_timer(self, _event):
        now = time.time()
        if now - self.last_status_print < self.status_period * 0.9:
            return
        self.last_status_print = now
        self.refresh_tag_gap_state(now)

        loop_error = 0.0
        if self.first_dense_position is not None and self.last_dense_position is not None:
            loop_error = euclidean(self.first_dense_position, self.last_dense_position)
        blind_duration = self.current_blind_duration()

        rospy.loginfo(
            "precision_test live path=%.3f m loop=%.3f m checkpoints=%d visible_tags=%d blind=%.2f s",
            self.total_distance,
            loop_error,
            len(self.checkpoints),
            self.current_visible_tags,
            blind_duration,
        )

    def handle_shutdown(self):
        if self.summary_written:
            return
        self.summary_written = True
        summary = self.build_summary()
        self.write_outputs(summary)


def wait_for_ros_master(timeout_sec):
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if rosgraph.is_master_online():
            return True
        time.sleep(0.25)
    return False


def parse_args():
    parser = argparse.ArgumentParser(description="Online precision monitor for TagSLAM tests")
    parser.add_argument("--output-dir", required=True, help="Directory for summary outputs")
    parser.add_argument(
        "--dense-odom-topic",
        default="/tagslam/odom/body_camera_rig",
        help="Dense odometry topic",
    )
    parser.add_argument(
        "--sparse-odom-topic",
        default="/tagslam/odom/body_camera_rig_sparse",
        help="Sparse odometry topic",
    )
    parser.add_argument(
        "--tag-topic",
        default="/usb_cam/tags",
        help="AprilTag detection topic",
    )
    parser.add_argument(
        "--expected-distances",
        default="",
        help="Comma separated expected distances between successive checkpoints, e.g. 1.0,1.5,2.0",
    )
    parser.add_argument(
        "--expected-tag-pairs",
        default="",
        help="Comma separated expected tag pair distances, e.g. 31-38:1.5,31-42:2.2",
    )
    parser.add_argument(
        "--tf-fixed-frame",
        default="map",
        help="Fixed frame used when reading TagSLAM tag poses from TF",
    )
    parser.add_argument(
        "--tag-prefix",
        default="tag_",
        help="TF frame prefix for tags, default tag_ -> tag_38",
    )
    parser.add_argument(
        "--status-period",
        type=float,
        default=5.0,
        help="Live status log period in seconds",
    )
    parser.add_argument(
        "--min-loop-distance",
        type=float,
        default=1.0,
        help="Minimum path length before loop closure error is considered meaningful",
    )
    parser.add_argument(
        "--stationary-window-sec",
        type=float,
        default=2.0,
        help="Sliding window for detecting a stationary checkpoint",
    )
    parser.add_argument(
        "--stationary-min-duration",
        type=float,
        default=2.0,
        help="Minimum stationary duration for a checkpoint",
    )
    parser.add_argument(
        "--stationary-radius",
        type=float,
        default=0.03,
        help="Strict stationary radius in meters used for ideal checkpoint detection",
    )
    parser.add_argument(
        "--stationary-min-separation",
        type=float,
        default=0.12,
        help="Minimum distance between two checkpoints",
    )
    parser.add_argument(
        "--stationary-detection-radius",
        type=float,
        default=0.10,
        help="Looser handheld checkpoint detection radius in meters",
    )
    parser.add_argument(
        "--stationary-detection-displacement",
        type=float,
        default=0.06,
        help="Maximum start-end drift for handheld checkpoint detection in meters",
    )
    parser.add_argument(
        "--stationary-min-visible-ratio",
        type=float,
        default=0.50,
        help="Minimum fraction of samples in the window that must see at least one tag",
    )
    parser.add_argument(
        "--stale-tag-timeout",
        type=float,
        default=0.5,
        help="Reserved for future tag staleness handling",
    )
    parser.add_argument("--good-loop-error", type=float, default=0.05, help="Good loop error threshold in meters")
    parser.add_argument("--warn-loop-error", type=float, default=0.15, help="Warn loop error threshold in meters")
    parser.add_argument("--good-relative-loop-error", type=float, default=1.0, help="Good relative loop error threshold in percent")
    parser.add_argument("--warn-relative-loop-error", type=float, default=3.0, help="Warn relative loop error threshold in percent")
    parser.add_argument("--good-checkpoint-abs-error", type=float, default=0.03, help="Good checkpoint absolute error threshold in meters")
    parser.add_argument("--warn-checkpoint-abs-error", type=float, default=0.08, help="Warn checkpoint absolute error threshold in meters")
    parser.add_argument("--good-jitter-rms", type=float, default=0.01, help="Good checkpoint RMS jitter threshold in meters")
    parser.add_argument("--warn-jitter-rms", type=float, default=0.03, help="Warn checkpoint RMS jitter threshold in meters")
    parser.add_argument("--good-tag-gap", type=float, default=0.30, help="Good max tag gap threshold in seconds")
    parser.add_argument("--warn-tag-gap", type=float, default=0.80, help="Warn max tag gap threshold in seconds")
    parser.add_argument("--good-dense-gap", type=float, default=0.20, help="Good dense odom gap threshold in seconds")
    parser.add_argument("--warn-dense-gap", type=float, default=0.50, help="Warn dense odom gap threshold in seconds")
    parser.add_argument(
        "--wait-for-master",
        type=float,
        default=20.0,
        help="Seconds to wait for ROS master",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    os.makedirs(args.output_dir, exist_ok=True)

    global rosgraph
    global rospy
    global ApriltagArrayStamped
    global Odometry
    global tf

    import rosgraph as rosgraph_module
    import rospy as rospy_module
    import tf as tf_module
    from apriltag_msgs.msg import ApriltagArrayStamped as ApriltagArrayStampedMsg
    from nav_msgs.msg import Odometry as OdometryMsg

    rosgraph = rosgraph_module
    rospy = rospy_module
    tf = tf_module
    ApriltagArrayStamped = ApriltagArrayStampedMsg
    Odometry = OdometryMsg

    if not wait_for_ros_master(args.wait_for_master):
        print("ROS master did not become available in time", file=sys.stderr)
        return 1

    rospy.init_node("precision_test_monitor")
    PrecisionTestMonitor(args)
    rospy.spin()
    return 0


if __name__ == "__main__":
    sys.exit(main())
