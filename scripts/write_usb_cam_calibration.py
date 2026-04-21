#!/usr/bin/env python3

import argparse
from pathlib import Path

import yaml


def to_ros_distortion_model(model: str) -> str:
    mapping = {
        "radtan": "plumb_bob",
        "plumb_bob": "plumb_bob",
        "equidistant": "equidistant",
        "fisheye": "equidistant",
    }
    return mapping.get(model, model)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Convert TagSLAM camera intrinsics to a ROS camera_info YAML file."
    )
    parser.add_argument("--input", required=True, help="Path to cameras.yaml")
    parser.add_argument("--output", required=True, help="Path to output YAML file")
    parser.add_argument(
        "--camera-key",
        default="cam0",
        help="Camera entry to use from cameras.yaml. Defaults to cam0.",
    )
    parser.add_argument(
        "--camera-name",
        default="head_camera",
        help="camera_info camera_name field. Defaults to head_camera.",
    )
    args = parser.parse_args()

    with open(args.input, "r", encoding="utf-8") as handle:
        cameras = yaml.safe_load(handle) or {}

    if args.camera_key:
        if args.camera_key not in cameras:
            raise KeyError(f"camera key '{args.camera_key}' not found in {args.input}")
        camera = cameras[args.camera_key]
    else:
        first_key = next(iter(cameras))
        camera = cameras[first_key]

    fx, fy, cx, cy = camera["intrinsics"]
    width, height = camera["resolution"]
    distortion = list(camera.get("distortion_coeffs", []))
    if len(distortion) < 5:
        distortion.extend([0.0] * (5 - len(distortion)))

    camera_info = {
        "image_width": int(width),
        "image_height": int(height),
        "camera_name": args.camera_name,
        "camera_matrix": {
            "rows": 3,
            "cols": 3,
            "data": [fx, 0.0, cx, 0.0, fy, cy, 0.0, 0.0, 1.0],
        },
        "distortion_model": to_ros_distortion_model(
            camera.get("distortion_model", "plumb_bob")
        ),
        "distortion_coefficients": {
            "rows": 1,
            "cols": len(distortion),
            "data": distortion,
        },
        "rectification_matrix": {
            "rows": 3,
            "cols": 3,
            "data": [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0],
        },
        "projection_matrix": {
            "rows": 3,
            "cols": 4,
            "data": [fx, 0.0, cx, 0.0, 0.0, fy, cy, 0.0, 0.0, 0.0, 1.0, 0.0],
        },
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as handle:
        yaml.safe_dump(camera_info, handle, sort_keys=False)


if __name__ == "__main__":
    main()
