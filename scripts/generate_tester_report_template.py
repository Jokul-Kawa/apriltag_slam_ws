#!/usr/bin/env python3

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
from xml.sax.saxutils import escape


ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "templates"
XML_PATH = OUT_DIR / "tagslam_test_report_template.xml"
XLSX_PATH = OUT_DIR / "tagslam_test_report_template.xlsx"


def cell(text="", style="input", merge=0):
    return {"text": text, "style": style, "merge": merge}


def section_row(title, width=7):
    return [cell(title, style="section", merge=width - 1)]


def title_row(title, width=7):
    return [cell(title, style="title", merge=width - 1)]


def header_row(values):
    return [cell(value, style="header") for value in values]


def text_row(values):
    return [cell(value, style="text") for value in values]


def blank_row(width):
    return [cell("", style="text") for _ in range(width)]


def xml_cell(entry):
    style = entry.get("style", "input")
    merge = entry.get("merge", 0)
    text = entry.get("text", "")
    attrs = [f'ss:StyleID="{style}"']
    if merge:
        attrs.append(f'ss:MergeAcross="{merge}"')
    if text == "":
        return f"<Cell {' '.join(attrs)}/>"
    return (
        f"<Cell {' '.join(attrs)}>"
        f'<Data ss:Type="String">{escape(str(text))}</Data>'
        f"</Cell>"
    )


def xml_row(entries):
    return "<Row>" + "".join(xml_cell(entry) for entry in entries) + "</Row>"


def max_columns(rows):
    best = 0
    for row in rows:
        count = 0
        for entry in row:
            count += 1 + int(entry.get("merge", 0))
        best = max(best, count)
    return best


def worksheet(name, widths, rows):
    columns = "".join(f'<Column ss:Width="{width}"/>' for width in widths)
    row_xml = "\n".join(xml_row(row) for row in rows)
    return f"""
<Worksheet ss:Name="{escape(name)}">
  <Table ss:ExpandedColumnCount="{max_columns(rows)}" ss:ExpandedRowCount="{len(rows)}" x:FullColumns="1" x:FullRows="1">
    {columns}
    {row_xml}
  </Table>
</Worksheet>""".strip()


def build_sheets():
    sheets = []

    sheets.append(
        (
            "使用说明",
            [120, 260, 220, 120, 120, 120, 120],
            [
                title_row("TagSLAM 测试报告模板使用说明"),
                section_row("这份表只给测试员填写，不需要写算法分析；按 T0 -> T5 顺序逐项回填。"),
                header_row(["步骤", "你要做什么", "填到哪个页签", "主要文件", "备注", "", ""]),
                text_row(["1", "先填写基本信息、真值、点位和真实距离", "T0准备", "现场卷尺/激光测距", "先填这个", "", ""]),
                text_row(["2", "执行静态稳定性测试", "T1静态", "precision_test_summary.json", "每轮一行", "", ""]),
                text_row(["3", "执行已知距离测试", "T2距离", "precision_test_summary.json", "抄单轮结果和分段结果", "", ""]),
                text_row(["4", "执行闭环测试", "T3闭环", "precision_test_summary.json / accuracy_eval.txt", "每轮一行", "", ""]),
                text_row(["5", "执行门口进出与复连测试", "T4复连", "precision_test_summary.json", "记 blind event", "", ""]),
                text_row(["6", "执行房间形状与拓扑测试", "T5房间", "survey_summary.json / walls.csv / rooms.csv", "记房间数、门洞数、尺寸误差", "", ""]),
                text_row(["7", "全部做完后填写综合结论", "汇总", "各页统计结果", "最后填写", "", ""]),
                blank_row(7),
                section_row("常用字段抄录位置"),
                header_row(["KPI", "从哪里抄", "填到哪里", "说明", "", "", ""]),
                text_row(["mean_checkpoint_jitter_rms_m", "precision_test_summary.json", "T1静态", "静态抖动均值", "", "", ""]),
                text_row(["mean_abs_error_m", "precision_test_summary.json -> checkpoint_error_stats", "T2距离", "距离平均绝对误差", "", "", ""]),
                text_row(["loop_closure_error_m", "precision_test_summary.json", "T3闭环 / T4复连", "闭环误差", "", "", ""]),
                text_row(["max_tag_gap_sec", "precision_test_summary.json", "T4复连", "最长 tag 盲区", "", "", ""]),
                text_row(["room_count / doorway_count", "survey_summary.json", "T5房间", "房间数与门洞数", "", "", ""]),
                text_row(["墙长 / 面积 / 门洞宽度", "walls.csv / rooms.csv / survey_summary.json", "T5房间", "几何结果", "", "", ""]),
            ],
        )
    )

    sheets.append(
        (
            "T0准备",
            [160, 180, 120, 140, 180, 140, 140],
            [
                title_row("T0 准备信息"),
                section_row("基本信息"),
                header_row(["字段", "填写内容", "字段", "填写内容", "字段", "填写内容", "备注"]),
                text_row(["项目名称", "", "测试日期", "", "测试人员", "", ""]),
                text_row(["场地名称", "", "测试版本", "", "代码commit", "", ""]),
                text_row(["相机型号", "", "分辨率/帧率", "", "tag边长(m)", "", ""]),
                text_row(["Anchor tag", "38", "忽略tag", "2,5", "灯光是否稳定", "", ""]),
                blank_row(7),
                section_row("场地真值"),
                header_row(["项目", "真值", "单位", "测量工具", "备注", "", ""]),
                text_row(["大房间长度", "", "m", "", "", "", ""]),
                text_row(["大房间宽度", "", "m", "", "", "", ""]),
                text_row(["小房间长度", "", "m", "", "", "", ""]),
                text_row(["小房间宽度", "", "m", "", "", "", ""]),
                text_row(["门洞净宽", "", "m", "", "", "", ""]),
                text_row(["真实房间数", "", "个", "", "", "", ""]),
                text_row(["真实门洞数", "", "个", "", "", "", ""]),
                blank_row(7),
                section_row("测试点"),
                header_row(["点位", "位置说明", "备注", "", "", "", ""]),
                text_row(["P0", "", "", "", "", "", ""]),
                text_row(["P1", "", "", "", "", "", ""]),
                text_row(["P2", "", "", "", "", "", ""]),
                text_row(["P3", "", "", "", "", "", ""]),
                text_row(["P4", "", "", "", "", "", ""]),
                text_row(["P5", "", "", "", "", "", ""]),
                blank_row(7),
                section_row("已知距离"),
                header_row(["距离段", "真值距离(m)", "备注", "", "", "", ""]),
                text_row(["P0 -> P1", "", "", "", "", "", ""]),
                text_row(["P1 -> P2", "", "", "", "", "", ""]),
                text_row(["P2 -> P3", "", "", "", "", "", ""]),
                text_row(["P3 -> P4", "", "", "", "", "", ""]),
                text_row(["P4 -> P5", "", "", "", "", "", ""]),
            ],
        )
    )

    def run_rows(prefix, columns):
        rows = []
        for idx in range(1, 6):
            values = [f"run{idx:02d}"] + [""] * (columns - 1)
            rows.append(text_row(values))
        return rows

    sheets.append(
        (
            "T1静态",
            [100, 220, 90, 120, 120, 120, 120, 120, 120, 120, 160],
            [
                title_row("T1 手持稳持测试"),
                section_row("单轮结果"),
                header_row(["Run", "输出目录", "是否完成", "可见tag稳定(Y/N)", "画面明显抖动(Y/N)", "频繁丢tag(Y/N)", "checkpoint数(可选)", "mean_jitter_rms_m(可选)", "max_jitter_max_m(可选)", "判定", "备注"]),
                *run_rows("run", 11),
                blank_row(11),
                section_row("汇总"),
                header_row(["项目", "结果", "说明", "", "", "", "", "", "", "", ""]),
                text_row(["人工通过轮次", "", "", "", "", "", "", "", "", "", ""]),
                text_row(["自动checkpoint轮次", "", "", "", "", "", "", "", "", "", ""]),
                text_row(["mean_jitter_rms_m均值(仅有checkpoint时填)", "", "", "", "", "", "", "", "", "", ""]),
                blank_row(11),
                section_row("异常记录"),
                header_row(["Run", "点位", "现象", "是否看不到tag", "是否画面乱跳", "截图编号", "处理意见", "", "", "", ""]),
                *run_rows("run", 7),
            ],
        )
    )

    t2_rows = [
        title_row("T2 已知距离精度"),
        section_row("单轮结果"),
        header_row(["Run", "输出目录", "checkpoint数", "mean_abs_error_m", "max_abs_error_m", "rmse_m", "判定", "备注"]),
        *run_rows("run", 8),
        blank_row(8),
        section_row("分段距离结果"),
        header_row(["Run", "距离段", "真值(m)", "实测(m)", "绝对误差(m)", "相对误差(%)", "备注", ""]),
    ]
    for idx in range(1, 6):
        for seg in ["cp1 -> cp2", "cp2 -> cp3", "cp3 -> cp4", "cp4 -> cp5", "cp5 -> cp6"]:
            t2_rows.append(text_row([f"run{idx:02d}", seg, "", "", "", "", "", ""]))
    t2_rows.extend(
        [
            blank_row(8),
            section_row("汇总"),
            header_row(["指标", "均值", "标准差", "最好值", "最差值", "结论", "", ""]),
            text_row(["mean_abs_error_m", "", "", "", "", "", "", ""]),
            text_row(["max_abs_error_m", "", "", "", "", "", "", ""]),
            text_row(["rmse_m", "", "", "", "", "", "", ""]),
        ]
    )
    sheets.append(("T2距离", [100, 220, 110, 140, 140, 120, 120, 160], t2_rows))

    sheets.append(
        (
            "T3闭环",
            [100, 220, 120, 140, 160, 120, 120, 160],
            [
                title_row("T3 闭环一致性"),
                section_row("单轮结果"),
                header_row(["Run", "输出目录", "总路径(m)", "闭环误差(m)", "相对闭环误差(%)", "overall_status", "判定", "备注"]),
                *run_rows("run", 8),
                blank_row(8),
                section_row("汇总"),
                header_row(["指标", "均值", "标准差", "最好值", "最差值", "结论", "", ""]),
                text_row(["loop_closure_error_m", "", "", "", "", "", "", ""]),
                text_row(["relative_loop_error_percent", "", "", "", "", "", "", ""]),
                blank_row(8),
                section_row("异常记录"),
                header_row(["Run", "异常位置", "现象", "截图编号", "备注", "", "", ""]),
                *run_rows("run", 5),
            ],
        )
    )

    t4_rows = [
        title_row("T4 门口进出与复连"),
        section_row("单轮结果"),
        header_row(["Run", "输出目录", "max_tag_gap_s", "blind_gap_count", "max_dense_gap_s", "max_sparse_gap_s", "loop_error_m", "判定", "备注"]),
        *run_rows("run", 9),
        blank_row(9),
        section_row("blind event 记录"),
        header_row(["Run", "事件编号", "位置", "方向", "持续时间(s)", "是否恢复", "是否跳变", "备注", ""]),
    ]
    for idx in range(1, 6):
        for event_id in range(1, 4):
            t4_rows.append(text_row([f"run{idx:02d}", str(event_id), "", "", "", "", "", "", ""]))
    t4_rows.extend(
        [
            blank_row(9),
            section_row("汇总"),
            header_row(["指标", "均值", "标准差", "最好值", "最差值", "结论", "", "", ""]),
            text_row(["max_tag_gap_sec", "", "", "", "", "", "", "", ""]),
            text_row(["blind_gap_count", "", "", "", "", "", "", "", ""]),
            text_row(["max_dense_odom_gap_sec", "", "", "", "", "", "", "", ""]),
        ]
    )
    sheets.append(("T4复连", [100, 220, 120, 120, 120, 120, 120, 100, 160], t4_rows))

    t5_rows = [
        title_row("T5 房间形状、尺寸与拓扑"),
        section_row("自动摘要"),
        header_row(["Run", "输出目录", "wall_count", "doorway_count", "room_count", "warnings", "判定", "备注", ""]),
        *run_rows("run", 9),
        blank_row(9),
        section_row("几何对比"),
        header_row(["Run", "项目", "真值", "估计值", "绝对误差", "结论", "备注", "", ""]),
    ]
    for idx in range(1, 6):
        for item in ["大房间长度", "大房间宽度", "小房间长度", "小房间宽度", "门洞宽度"]:
            t5_rows.append(text_row([f"run{idx:02d}", item, "", "", "", "", "", "", ""]))
    t5_rows.extend(
        [
            blank_row(9),
            section_row("拓扑指标"),
            header_row(["Run", "room_count_error", "doorway_count_error", "wall_recall", "false_wall_count", "topology_accuracy", "结论", "备注", ""]),
            *run_rows("run", 9),
            blank_row(9),
            section_row("图形与异常"),
            header_row(["Run", "图号", "是否伪房间", "是否伪门洞", "偏差位置", "备注", "", "", ""]),
            *run_rows("run", 6),
        ]
    )
    sheets.append(("T5房间", [100, 220, 120, 120, 120, 160, 100, 160, 80], t5_rows))

    sheets.append(
        (
            "汇总",
            [160, 180, 100, 100, 100, 100, 100, 100, 140],
            [
                title_row("综合汇总"),
                section_row("关键 KPI 汇总"),
                header_row(["维度", "KPI", "run01", "run02", "run03", "run04", "run05", "均值", "结论"]),
                text_row(["静态稳定性", "mean_checkpoint_jitter_rms_m", "", "", "", "", "", "", ""]),
                text_row(["已知距离", "mean_abs_error_m", "", "", "", "", "", "", ""]),
                text_row(["闭环一致性", "loop_closure_error_m", "", "", "", "", "", "", ""]),
                text_row(["复连鲁棒性", "max_tag_gap_sec", "", "", "", "", "", "", ""]),
                text_row(["房间几何", "主尺寸误差", "", "", "", "", "", "", ""]),
                text_row(["房间拓扑", "topology_accuracy", "", "", "", "", "", "", ""]),
                blank_row(9),
                section_row("最终结论"),
                header_row(["项目", "填写内容", "", "", "", "", "", "", ""]),
                text_row(["是否达到演示级", "", "", "", "", "", "", "", ""]),
                text_row(["是否达到量化汇报级", "", "", "", "", "", "", "", ""]),
                text_row(["最主要问题", "", "", "", "", "", "", "", ""]),
                text_row(["下一步建议", "", "", "", "", "", "", "", ""]),
            ],
        )
    )

    return sheets


def workbook_xml():
    sheets = build_sheets()
    sheet_xml = "\n".join(worksheet(name, widths, rows) for name, widths, rows in sheets)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<?mso-application progid="Excel.Sheet"?>
<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet"
 xmlns:o="urn:schemas-microsoft-com:office:office"
 xmlns:x="urn:schemas-microsoft-com:office:excel"
 xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet"
 xmlns:html="http://www.w3.org/TR/REC-html40">
<Styles>
  <Style ss:ID="Default" ss:Name="Normal">
    <Alignment ss:Vertical="Center"/>
    <Borders/>
    <Font ss:FontName="Calibri" ss:Size="11"/>
    <Interior/>
    <NumberFormat/>
    <Protection/>
  </Style>
  <Style ss:ID="title">
    <Alignment ss:Vertical="Center"/>
    <Font ss:FontName="Calibri" ss:Size="14" ss:Bold="1"/>
    <Interior ss:Color="#D9EAF7" ss:Pattern="Solid"/>
  </Style>
  <Style ss:ID="section">
    <Alignment ss:Vertical="Center"/>
    <Font ss:FontName="Calibri" ss:Size="11" ss:Bold="1"/>
    <Interior ss:Color="#EAF2D3" ss:Pattern="Solid"/>
  </Style>
  <Style ss:ID="header">
    <Alignment ss:Vertical="Center" ss:WrapText="1"/>
    <Borders>
      <Border ss:Position="Bottom" ss:LineStyle="Continuous" ss:Weight="1"/>
      <Border ss:Position="Left" ss:LineStyle="Continuous" ss:Weight="1"/>
      <Border ss:Position="Right" ss:LineStyle="Continuous" ss:Weight="1"/>
      <Border ss:Position="Top" ss:LineStyle="Continuous" ss:Weight="1"/>
    </Borders>
    <Font ss:FontName="Calibri" ss:Size="11" ss:Bold="1"/>
    <Interior ss:Color="#FCE4D6" ss:Pattern="Solid"/>
  </Style>
  <Style ss:ID="text">
    <Alignment ss:Vertical="Center" ss:WrapText="1"/>
    <Borders>
      <Border ss:Position="Bottom" ss:LineStyle="Continuous" ss:Weight="1"/>
      <Border ss:Position="Left" ss:LineStyle="Continuous" ss:Weight="1"/>
      <Border ss:Position="Right" ss:LineStyle="Continuous" ss:Weight="1"/>
      <Border ss:Position="Top" ss:LineStyle="Continuous" ss:Weight="1"/>
    </Borders>
    <Font ss:FontName="Calibri" ss:Size="11"/>
  </Style>
  <Style ss:ID="input">
    <Alignment ss:Vertical="Center" ss:WrapText="1"/>
    <Borders>
      <Border ss:Position="Bottom" ss:LineStyle="Continuous" ss:Weight="1"/>
      <Border ss:Position="Left" ss:LineStyle="Continuous" ss:Weight="1"/>
      <Border ss:Position="Right" ss:LineStyle="Continuous" ss:Weight="1"/>
      <Border ss:Position="Top" ss:LineStyle="Continuous" ss:Weight="1"/>
    </Borders>
    <Font ss:FontName="Calibri" ss:Size="11"/>
    <Interior ss:Color="#FFF2CC" ss:Pattern="Solid"/>
  </Style>
</Styles>
{sheet_xml}
</Workbook>
"""


def col_letter(index):
    result = ""
    while index > 0:
        index, rem = divmod(index - 1, 26)
        result = chr(65 + rem) + result
    return result


STYLE_IDS = {
    "default": 0,
    "title": 1,
    "section": 2,
    "header": 3,
    "text": 4,
    "input": 5,
}


def xlsx_styles_xml():
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <fonts count="3">
    <font><sz val="11"/><name val="Calibri"/></font>
    <font><b/><sz val="14"/><name val="Calibri"/></font>
    <font><b/><sz val="11"/><name val="Calibri"/></font>
  </fonts>
  <fills count="6">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFD9EAF7"/><bgColor indexed="64"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFEAF2D3"/><bgColor indexed="64"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFCE4D6"/><bgColor indexed="64"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFFF2CC"/><bgColor indexed="64"/></patternFill></fill>
  </fills>
  <borders count="2">
    <border><left/><right/><top/><bottom/><diagonal/></border>
    <border><left style="thin"/><right style="thin"/><top style="thin"/><bottom style="thin"/><diagonal/></border>
  </borders>
  <cellStyleXfs count="1">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>
  </cellStyleXfs>
  <cellXfs count="6">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="2" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="2" fillId="4" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyFont="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="5" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>
  </cellXfs>
  <cellStyles count="1">
    <cellStyle name="Normal" xfId="0" builtinId="0"/>
  </cellStyles>
</styleSheet>
"""


def worksheet_xml(widths, rows):
    max_col = max_columns(rows)
    max_row = len(rows)
    cols_xml = "".join(
        f'<col min="{idx}" max="{idx}" width="{max(width / 7.0, 8):.2f}" customWidth="1"/>'
        for idx, width in enumerate(widths, start=1)
    )
    merge_refs = []
    row_xml_parts = []
    for row_idx, row in enumerate(rows, start=1):
        col_idx = 1
        cells_xml = []
        for entry in row:
            style_id = STYLE_IDS.get(entry.get("style", "input"), STYLE_IDS["input"])
            ref = f"{col_letter(col_idx)}{row_idx}"
            text = str(entry.get("text", ""))
            if text:
                text_xml = escape(text)
                cells_xml.append(
                    f'<c r="{ref}" s="{style_id}" t="inlineStr"><is><t xml:space="preserve">{text_xml}</t></is></c>'
                )
            else:
                cells_xml.append(f'<c r="{ref}" s="{style_id}"/>')

            merge = int(entry.get("merge", 0))
            if merge > 0:
                end_ref = f"{col_letter(col_idx + merge)}{row_idx}"
                merge_refs.append(f"{ref}:{end_ref}")
            col_idx += 1 + merge
        row_xml_parts.append(f'<row r="{row_idx}">{"".join(cells_xml)}</row>')

    merge_xml = ""
    if merge_refs:
        merge_xml = "<mergeCells count=\"%d\">%s</mergeCells>" % (
            len(merge_refs),
            "".join(f'<mergeCell ref="{ref}"/>' for ref in merge_refs),
        )

    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <dimension ref="A1:%s%d"/>
  <sheetViews><sheetView workbookViewId="0"/></sheetViews>
  <sheetFormatPr defaultRowHeight="18"/>
  <cols>%s</cols>
  <sheetData>%s</sheetData>
  %s
</worksheet>
""" % (
        col_letter(max_col),
        max_row,
        cols_xml,
        "".join(row_xml_parts),
        merge_xml,
    )


def workbook_xlsx_files():
    sheets = build_sheets()
    content_types = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
        '<Default Extension="xml" ContentType="application/xml"/>',
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
        '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>',
        '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>',
    ]
    for idx in range(1, len(sheets) + 1):
        content_types.append(
            f'<Override PartName="/xl/worksheets/sheet{idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
    content_types.append("</Types>")

    workbook = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">',
        "<sheets>",
    ]
    workbook_rels = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
    ]
    for idx, (name, _widths, _rows) in enumerate(sheets, start=1):
        workbook.append(f'<sheet name="{escape(name)}" sheetId="{idx}" r:id="rId{idx}"/>')
        workbook_rels.append(
            f'<Relationship Id="rId{idx}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{idx}.xml"/>'
        )
    styles_rel_id = len(sheets) + 1
    workbook_rels.append(
        f'<Relationship Id="rId{styles_rel_id}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    )
    workbook.extend(["</sheets>", "</workbook>"])
    workbook_rels.append("</Relationships>")

    root_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>
"""

    app_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">
  <Application>Codex</Application>
</Properties>
"""

    core_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <dc:title>TagSLAM 测试报告模板</dc:title>
  <dc:creator>Codex</dc:creator>
</cp:coreProperties>
"""

    files = {
        "[Content_Types].xml": "\n".join(content_types),
        "_rels/.rels": root_rels,
        "docProps/app.xml": app_xml,
        "docProps/core.xml": core_xml,
        "xl/workbook.xml": "\n".join(workbook),
        "xl/_rels/workbook.xml.rels": "\n".join(workbook_rels),
        "xl/styles.xml": xlsx_styles_xml(),
    }
    for idx, (_name, widths, rows) in enumerate(sheets, start=1):
        files[f"xl/worksheets/sheet{idx}.xml"] = worksheet_xml(widths, rows)
    return files


def write_xlsx():
    with ZipFile(XLSX_PATH, "w", compression=ZIP_DEFLATED) as zf:
        for path, content in workbook_xlsx_files().items():
            zf.writestr(path, content)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    XML_PATH.write_text(workbook_xml(), encoding="utf-8")
    write_xlsx()
    print(f"wrote {XML_PATH}")
    print(f"wrote {XLSX_PATH}")


if __name__ == "__main__":
    main()
