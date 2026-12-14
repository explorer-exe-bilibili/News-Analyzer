"""Shared python-docx helpers for the frontend report."""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "progress-report.md"

INK = RGBColor(0x10, 0x1C, 0x2C)
RED = RGBColor(0xB4, 0x45, 0x2F)
TEAL = RGBColor(0x1F, 0x6F, 0x6B)
GOLD = RGBColor(0xB1, 0x87, 0x3F)
MUTED = RGBColor(0x6B, 0x66, 0x5C)
PAPER = "F7F3EA"
PAPER_STRONG = "EFE8D9"
ROW_ALT = "FBF8F1"
LINE = "D8D2C4"

FONT_BODY = "宋体"
FONT_HEAD = "微软雅黑"
FONT_MONO = "Consolas"

INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`)")


def set_run_font(run, font=FONT_BODY, size=10.5, bold=None, color=None, italic=None):
    run.font.name = font
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), font)
    rfonts.set(qn("w:hAnsi"), font)
    rfonts.set(qn("w:eastAsia"), font)
    run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if color is not None:
        run.font.color.rgb = color


def add_inline(paragraph, text, size=10.5, color=INK, bold=False):
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            set_run_font(run, FONT_BODY, size, bold=True, color=color)
        elif part.startswith("`") and part.endswith("`"):
            run = paragraph.add_run(part[1:-1])
            set_run_font(run, FONT_MONO, max(size - 1, 8), bold=bold, color=TEAL)
        else:
            run = paragraph.add_run(part)
            set_run_font(run, FONT_BODY, size, bold=bold, color=color)


TCPR_ORDER = (
    "tcW",
    "gridSpan",
    "hMerge",
    "vMerge",
    "tcBorders",
    "shd",
    "noWrap",
    "tcMar",
    "textDirection",
    "tcFitText",
    "vAlign",
    "hideMark",
)


def insert_tcpr_child(tc_pr, element):
    name = element.tag.split("}")[1]
    rank = TCPR_ORDER.index(name)
    for index, child in enumerate(list(tc_pr)):
        child_name = child.tag.split("}")[1]
        if child_name in TCPR_ORDER and TCPR_ORDER.index(child_name) > rank:
            tc_pr.insert(index, element)
            return
    tc_pr.append(element)


def shade(element, fill):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    element.append(shd)


def shade_cell(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    for existing in tc_pr.findall(qn("w:shd")):
        tc_pr.remove(existing)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    insert_tcpr_child(tc_pr, shd)


TBLPR_ORDER = (
    "tblStyle",
    "tblpPr",
    "tblOverlap",
    "bidiVisual",
    "tblStyleRowBandSize",
    "tblStyleColBandSize",
    "tblW",
    "jc",
    "tblCellSpacing",
    "tblInd",
    "tblBorders",
    "shd",
    "tblLayout",
    "tblCellMar",
    "tblLook",
)


def insert_tblpr_child(tbl_pr, element):
    name = element.tag.split("}")[1]
    rank = TBLPR_ORDER.index(name)
    for index, child in enumerate(list(tbl_pr)):
        child_name = child.tag.split("}")[1]
        if child_name in TBLPR_ORDER and TBLPR_ORDER.index(child_name) > rank:
            tbl_pr.insert(index, element)
            return
    tbl_pr.append(element)


def set_cell_margins(table, top=50, bottom=50, left=90, right=90):
    tbl_pr = table._tbl.tblPr
    for existing in tbl_pr.findall(qn("w:tblCellMar")):
        tbl_pr.remove(existing)
    mar = OxmlElement("w:tblCellMar")
    for edge, value in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")
        mar.append(node)
    insert_tblpr_child(tbl_pr, mar)


def set_table_borders(table, color=LINE, size=4):
    tbl_pr = table._tbl.tblPr
    for existing in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(existing)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), str(size))
        node.set(qn("w:space"), "0")
        node.set(qn("w:color"), color)
        borders.append(node)
    insert_tblpr_child(tbl_pr, borders)


def remove_table_borders(table):
    tbl_pr = table._tbl.tblPr
    for existing in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(existing)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), "none")
        borders.append(node)
    insert_tblpr_child(tbl_pr, borders)


def set_table_width(table, percent=100):
    tbl_pr = table._tbl.tblPr
    for existing in tbl_pr.findall(qn("w:tblW")):
        tbl_pr.remove(existing)
    width = OxmlElement("w:tblW")
    width.set(qn("w:w"), str(percent * 50))
    width.set(qn("w:type"), "pct")
    insert_tblpr_child(tbl_pr, width)


def keep_rows_together(table):
    for row in table.rows:
        tr_pr = row._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        tr_pr.append(cant)


def _hex_color(color):
    return color if isinstance(color, str) else str(color)


def add_bottom_border(paragraph, color=GOLD, size=8, space=6):
    p_pr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), str(space))
    bottom.set(qn("w:color"), _hex_color(color))
    borders.append(bottom)
    p_pr.append(borders)


def add_left_border(paragraph, color=RED, size=14):
    p_pr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    left = OxmlElement("w:left")
    left.set(qn("w:val"), "single")
    left.set(qn("w:sz"), str(size))
    left.set(qn("w:space"), "8")
    left.set(qn("w:color"), _hex_color(color))
    borders.append(left)
    p_pr.append(borders)


def add_field(paragraph, instruction):
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), f" {instruction} ")
    run = OxmlElement("w:r")
    text = OxmlElement("w:t")
    text.text = "1"
    run.append(text)
    field.append(run)
    paragraph._p.append(field)


def remove_cell_borders(cell):
    tc_pr = cell._tc.get_or_add_tcPr()
    for existing in tc_pr.findall(qn("w:tcBorders")):
        tc_pr.remove(existing)
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), "none")
        borders.append(node)
    insert_tcpr_child(tc_pr, borders)


def set_cell_borders(cell, color="FFFFFF", size=4):
    tc_pr = cell._tc.get_or_add_tcPr()
    for existing in tc_pr.findall(qn("w:tcBorders")):
        tc_pr.remove(existing)
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), str(size))
        node.set(qn("w:color"), color)
        borders.append(node)
    insert_tcpr_child(tc_pr, borders)


def add_page_number_footer(section):
    footer = section.footer
    footer.is_linked_to_previous = False
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("第 ")
    set_run_font(run, FONT_BODY, 8.5, color=MUTED)
    add_field(paragraph, "PAGE")
    run = paragraph.add_run(" 页 · 共 ")
    set_run_font(run, FONT_BODY, 8.5, color=MUTED)
    add_field(paragraph, "NUMPAGES")
    run = paragraph.add_run(" 页")
    set_run_font(run, FONT_BODY, 8.5, color=MUTED)


def configure_styles(document):
    normal = document.styles["Normal"]
    normal.font.name = FONT_BODY
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = INK
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT_BODY)
    normal.paragraph_format.line_spacing = 1.55
    normal.paragraph_format.space_after = Pt(4)

    specs = {
        "Heading 1": (16, INK, 22, 8),
        "Heading 2": (13, TEAL, 14, 5),
        "Heading 3": (11.5, INK, 10, 3),
    }
    for name, (size, color, before, after) in specs.items():
        style = document.styles[name]
        style.font.name = FONT_HEAD
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = color
        style.element.rPr.rFonts.set(qn("w:eastAsia"), FONT_HEAD)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True
        style.paragraph_format.line_spacing = 1.35
        style.paragraph_format.first_line_indent = Pt(0)


def add_paragraph(document, text):
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.first_line_indent = Pt(21)
    add_inline(paragraph, text)
    return paragraph


def add_quote(document, text):
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.left_indent = Cm(0.5)
    paragraph.paragraph_format.space_before = Pt(6)
    paragraph.paragraph_format.space_after = Pt(10)
    add_left_border(paragraph)
    shade(paragraph._p.get_or_add_pPr(), PAPER)
    add_inline(paragraph, text, size=10.5, color=MUTED)


def add_bullet(document, text):
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.left_indent = Cm(0.8)
    paragraph.paragraph_format.first_line_indent = Cm(-0.4)
    paragraph.paragraph_format.space_after = Pt(2)
    run = paragraph.add_run("·  ")
    set_run_font(run, FONT_BODY, 10.5, color=RED)
    add_inline(paragraph, text)


def add_numbered(document, number, text):
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.left_indent = Cm(0.8)
    paragraph.paragraph_format.first_line_indent = Cm(-0.8)
    paragraph.paragraph_format.space_after = Pt(2)
    run = paragraph.add_run(f"{number}.  ")
    set_run_font(run, FONT_BODY, 10.5, color=RED)
    add_inline(paragraph, text)


def add_code(document, text):
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.left_indent = Cm(0.4)
    paragraph.paragraph_format.right_indent = Cm(0.2)
    paragraph.paragraph_format.space_before = Pt(4)
    paragraph.paragraph_format.space_after = Pt(8)
    paragraph.paragraph_format.line_spacing = 1.15
    shade(paragraph._p.get_or_add_pPr(), "F5F2EA")
    lines = text.splitlines()
    for index, line in enumerate(lines):
        run = paragraph.add_run(line)
        set_run_font(run, FONT_MONO, 8.5, color=RGBColor(0x2A, 0x2A, 0x2A))
        if index < len(lines) - 1:
            run.add_break()


def split_row(line):
    parts = re.split(r"(?<!\\)\|", line.strip())
    return [part.replace("\\|", "|").strip() for part in parts[1:-1]]


def add_table(document, raw_rows):
    rows = [split_row(line) for line in raw_rows]
    if rows and all(re.fullmatch(r":?-{3,}:?", cell) for cell in rows[0]):
        rows = rows[1:]
    rows = [row for row in rows if row and not all(re.fullmatch(r":?-{3,}:?", cell) for cell in row)]
    if not rows:
        return
    columns = max(len(row) for row in rows)
    table = document.add_table(rows=len(rows), cols=columns)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    set_table_width(table)
    set_table_borders(table)
    set_cell_margins(table)

    for row_index, row in enumerate(rows):
        for column in range(columns):
            cell = table.cell(row_index, column)
            text = row[column] if column < len(row) else ""
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.3
            if row_index == 0:
                shade_cell(cell, PAPER_STRONG)
                add_inline(paragraph, text, size=9, color=INK, bold=True)
            else:
                if row_index % 2 == 0:
                    shade_cell(cell, ROW_ALT)
                add_inline(paragraph, text, size=9, color=INK)
    header_row = table.rows[0]._tr.get_or_add_trPr()
    header_row.append(OxmlElement("w:tblHeader"))
    keep_rows_together(table)

    spacer = document.add_paragraph()
    spacer.paragraph_format.space_after = Pt(2)
