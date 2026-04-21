#!/usr/bin/env python3

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
from xml.sax.saxutils import escape


ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "templates"
XML_PATH = OUT_DIR / "tagslam_handheld_quick_test_report_compact.xml"
XLSX_PATH = OUT_DIR / "tagslam_handheld_quick_test_report_compact.xlsx"


def cell(text="", style="input", merge=0):
    return {"text": text, "style": style, "merge": merge}


def title_row(title, width=8):
    return [cell(title, style="title", merge=width - 1)]


def section_row(title, width=8):
    return [cell(title, style="section", merge=width - 1)]


def header_row(values):
    return [cell(value, style="header") for value in values]


def text_row(values):
    return [cell(value, style="text") for value in values]


def blank_row(width):
    return [cell("", style="text") for _ in range(width)]


def max_columns(rows):
    best = 0
    for row in rows:
        count = 0
        for entry in row:
            count += 1 + int(entry.get("merge", 0))
        best = max(best, count)
    return best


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
                cells_xml.append(
                    f'<c r="{ref}" s="{style_id}" t="inlineStr"><is><t xml:space="preserve">{escape(text)}</t></is></c>'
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


def run_rows(columns, count=5):
    rows = []
    for idx in range(1, count + 1):
        rows.append(text_row([f"run{idx:02d}"] + [""] * (columns - 1)))
    return rows


def build_sheets():
    sheets = []

    sheets.append(
        (
            "说明",
            [120, 320, 180, 180, 120, 120, 120, 120],
            [
                title_row("TagSLAM 手持快速测试简版模板"),
                section_row("这份简版只保留现场最少必填项，适合测试员边走边填。"),
                header_row(["步骤", "做什么", "填到哪", "主要文件", "通过线", "", "", ""]),
                text_row(["1", "填基本信息和真值尺寸", "基本信息", "卷尺 / 现场记录", "先完成", "", "", ""]),
                text_row(["2", "做 H1 手持稳持", "测试记录", "人工观察", "tag稳定/画面不乱跳/不过度丢tag", "", "", ""]),
                text_row(["3", "做 H2 房间尺寸", "测试记录", "survey_summary.json / walls.csv / rooms.csv", "主尺寸误差多数 <= 0.10m", "", "", ""]),
                text_row(["4", "做 H3 回环", "测试记录", "precision_test_summary.json / accuracy_eval.txt", "loop_error <= 0.20m 且轮廓闭合", "", "", ""]),
                text_row(["5", "写最终判断", "结论", "前面三项汇总", "三项过线才允许全屋扫描", "", "", ""]),
            ],
        )
    )

    sheets.append(
        (
            "基本信息",
            [170, 180, 120, 150, 170, 130, 130, 130],
            [
                title_row("基本信息"),
                section_row("测试信息"),
                header_row(["字段", "填写内容", "字段", "填写内容", "字段", "填写内容", "字段", "填写内容"]),
                text_row(["项目名称", "", "测试日期", "", "测试人员", "", "场地名称", ""]),
                text_row(["相机型号", "", "分辨率/帧率", "", "tag边长(m)", "", "Anchor tag", "38"]),
                text_row(["测试版本", "", "代码commit", "", "忽略tag", "2,5", "灯光稳定(Y/N)", ""]),
                blank_row(8),
                section_row("真值尺寸"),
                header_row(["项目", "真值", "单位", "备注", "", "", "", ""]),
                text_row(["大房间长度", "", "m", "", "", "", "", ""]),
                text_row(["大房间宽度", "", "m", "", "", "", "", ""]),
                text_row(["小房间长度", "", "m", "可选", "", "", "", ""]),
                text_row(["小房间宽度", "", "m", "可选", "", "", "", ""]),
                text_row(["门洞净宽", "", "m", "可选", "", "", "", ""]),
                blank_row(8),
                section_row("点位说明"),
                header_row(["点位", "位置说明", "备注", "", "", "", "", ""]),
                text_row(["P0", "", "", "", "", "", "", ""]),
                text_row(["P1", "", "", "", "", "", "", ""]),
                text_row(["P2", "", "", "", "", "", "", ""]),
                text_row(["P3", "", "", "", "", "", "", ""]),
            ],
        )
    )

    record_rows = [
        title_row("测试记录"),
        section_row("H1 手持稳持"),
        header_row(["Run", "输出目录", "tag稳定(Y/N)", "画面乱跳(Y/N)", "频繁丢tag(Y/N)", "通过(Y/N)", "截图编号", "备注"]),
        *run_rows(8),
        blank_row(8),
        section_row("H2 房间尺寸"),
        header_row(["Run", "输出目录", "大房间是否成形", "小房间是否成形", "门洞是否识别", "主尺寸是否通过", "截图编号", "备注"]),
        *run_rows(8),
        blank_row(8),
        section_row("H3 回环"),
        header_row(["Run", "输出目录", "loop_error_m", "relative_loop_error_%", "轮廓闭合(Y/N)", "双层鬼影(Y/N)", "通过(Y/N)", "备注"]),
        *run_rows(8),
    ]
    sheets.append(("测试记录", [90, 220, 120, 120, 120, 110, 120, 180], record_rows))

    sheets.append(
        (
            "结论",
            [160, 160, 120, 120, 120, 160, 160, 160],
            [
                title_row("最终结论"),
                section_row("H1 / H2 / H3 汇总"),
                header_row(["项目", "run01", "run02", "run03", "run04", "run05", "总结果", "说明"]),
                text_row(["H1 手持稳持", "", "", "", "", "", "", ""]),
                text_row(["H2 房间尺寸", "", "", "", "", "", "", ""]),
                text_row(["H3 回环", "", "", "", "", "", "", ""]),
                blank_row(8),
                section_row("是否允许进入全屋扫描"),
                header_row(["项目", "填写内容", "", "", "", "", "", ""]),
                text_row(["允许 / 不允许", "", "", "", "", "", "", ""]),
                text_row(["最主要问题", "", "", "", "", "", "", ""]),
                text_row(["下一步动作", "", "", "", "", "", "", ""]),
            ],
        )
    )

    return sheets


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
  <dc:title>TagSLAM 手持快速测试简版模板</dc:title>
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


def workbook_xml():
    sheets = build_sheets()
    worksheet_xml_parts = []
    for name, widths, rows in sheets:
        cols = "".join(f'<Column ss:Width="{width}"/>' for width in widths)
        rows_xml = []
        for row in rows:
            cells = []
            for entry in row:
                style = entry.get("style", "input")
                merge = int(entry.get("merge", 0))
                attrs = [f'ss:StyleID="{style}"']
                if merge:
                    attrs.append(f'ss:MergeAcross="{merge}"')
                text = entry.get("text", "")
                if text == "":
                    cells.append(f"<Cell {' '.join(attrs)}/>")
                else:
                    cells.append(
                        f"<Cell {' '.join(attrs)}><Data ss:Type=\"String\">{escape(str(text))}</Data></Cell>"
                    )
            rows_xml.append("<Row>%s</Row>" % "".join(cells))
        worksheet_xml_parts.append(
            f"""
<Worksheet ss:Name="{escape(name)}">
  <Table ss:ExpandedColumnCount="{max_columns(rows)}" ss:ExpandedRowCount="{len(rows)}" x:FullColumns="1" x:FullRows="1">
    {cols}
    {' '.join(rows_xml)}
  </Table>
</Worksheet>""".strip()
        )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<?mso-application progid="Excel.Sheet"?>
<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet"
 xmlns:o="urn:schemas-microsoft-com:office:office"
 xmlns:x="urn:schemas-microsoft-com:office:excel"
 xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet"
 xmlns:html="http://www.w3.org/TR/REC-html40">
<Styles>
  <Style ss:ID="Default" ss:Name="Normal"><Alignment ss:Vertical="Center"/><Font ss:FontName="Calibri" ss:Size="11"/></Style>
  <Style ss:ID="title"><Alignment ss:Vertical="Center"/><Font ss:FontName="Calibri" ss:Size="14" ss:Bold="1"/><Interior ss:Color="#D9EAF7" ss:Pattern="Solid"/></Style>
  <Style ss:ID="section"><Alignment ss:Vertical="Center"/><Font ss:FontName="Calibri" ss:Size="11" ss:Bold="1"/><Interior ss:Color="#EAF2D3" ss:Pattern="Solid"/></Style>
  <Style ss:ID="header"><Alignment ss:Vertical="Center" ss:WrapText="1"/><Borders><Border ss:Position="Bottom" ss:LineStyle="Continuous" ss:Weight="1"/><Border ss:Position="Left" ss:LineStyle="Continuous" ss:Weight="1"/><Border ss:Position="Right" ss:LineStyle="Continuous" ss:Weight="1"/><Border ss:Position="Top" ss:LineStyle="Continuous" ss:Weight="1"/></Borders><Font ss:FontName="Calibri" ss:Size="11" ss:Bold="1"/><Interior ss:Color="#FCE4D6" ss:Pattern="Solid"/></Style>
  <Style ss:ID="text"><Alignment ss:Vertical="Center" ss:WrapText="1"/><Borders><Border ss:Position="Bottom" ss:LineStyle="Continuous" ss:Weight="1"/><Border ss:Position="Left" ss:LineStyle="Continuous" ss:Weight="1"/><Border ss:Position="Right" ss:LineStyle="Continuous" ss:Weight="1"/><Border ss:Position="Top" ss:LineStyle="Continuous" ss:Weight="1"/></Borders><Font ss:FontName="Calibri" ss:Size="11"/></Style>
  <Style ss:ID="input"><Alignment ss:Vertical="Center" ss:WrapText="1"/><Borders><Border ss:Position="Bottom" ss:LineStyle="Continuous" ss:Weight="1"/><Border ss:Position="Left" ss:LineStyle="Continuous" ss:Weight="1"/><Border ss:Position="Right" ss:LineStyle="Continuous" ss:Weight="1"/><Border ss:Position="Top" ss:LineStyle="Continuous" ss:Weight="1"/></Borders><Font ss:FontName="Calibri" ss:Size="11"/><Interior ss:Color="#FFF2CC" ss:Pattern="Solid"/></Style>
</Styles>
{' '.join(worksheet_xml_parts)}
</Workbook>
"""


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
