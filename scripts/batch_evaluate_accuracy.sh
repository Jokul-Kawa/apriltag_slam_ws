#!/usr/bin/env bash
# 批量评估 TagSLAM 输出精度

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPT="$ROOT_DIR/scripts/evaluate_tagslam_accuracy.py"

source /opt/ros/noetic/setup.bash
source "$ROOT_DIR/devel/setup.bash"

echo "======================================================================"
echo "TagSLAM 精度批量评估"
echo "======================================================================"
echo ""

# 查找所有 out.bag 文件
BAG_FILES=$(find "$ROOT_DIR/run_outputs" -name "out.bag" | sort)

if [ -z "$BAG_FILES" ]; then
    echo "未找到任何 out.bag 文件"
    exit 1
fi

SUCCESS_COUNT=0
FAIL_COUNT=0

for bag in $BAG_FILES; do
    rel_path="${bag#$ROOT_DIR/}"
    echo "----------------------------------------------------------------------"
    echo "测试: $rel_path"
    echo "----------------------------------------------------------------------"

    if python3 "$SCRIPT" "$bag" --no-plot 2>&1; then
        SUCCESS_COUNT=$((SUCCESS_COUNT + 1))
    else
        FAIL_COUNT=$((FAIL_COUNT + 1))
    fi

    echo ""
done

echo "======================================================================"
echo "总结"
echo "======================================================================"
echo "成功: $SUCCESS_COUNT"
echo "失败: $FAIL_COUNT"
echo ""
