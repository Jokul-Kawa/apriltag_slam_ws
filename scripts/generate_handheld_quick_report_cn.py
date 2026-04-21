#!/usr/bin/env python3

from pathlib import Path

import generate_handheld_quick_report_template as base


ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "templates"

base.OUT_DIR = OUT_DIR
base.XML_PATH = OUT_DIR / "手持快速测试报告模板.xml"
base.XLSX_PATH = OUT_DIR / "手持快速测试报告模板.xlsx"


if __name__ == "__main__":
    base.main()
