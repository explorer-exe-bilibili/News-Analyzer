"""Generate the concise 5-page frontend report DOCX.

Source: docs/progress-report.md
Run:
    python tools/build_frontend_report.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import docx_report_helpers as base  # noqa: E402
from docx import Document  # noqa: E402
from docx.shared import Cm, Pt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "progress-report.md"
OUTPUT = ROOT / "docs" / "新闻热点分析平台-前端开发汇报.docx"


def configure_compact_styles(document):
    base.configure_styles(document)
    normal = document.styles["Normal"]
    normal.font.size = Pt(10)
    normal.paragraph_format.line_spacing = 1.35
    normal.paragraph_format.space_after = Pt(3)

    specs = {
        "Heading 1": (14, 14, 4),
        "Heading 2": (11, 8, 2),
        "Heading 3": (10.5, 6, 2),
    }
    for name, (size, before, after) in specs.items():
        style = document.styles[name]
        style.font.size = Pt(size)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.line_spacing = 1.25


def add_title_block(document):
    eyebrow = document.add_paragraph()
    eyebrow.paragraph_format.space_before = Pt(0)
    eyebrow.paragraph_format.space_after = Pt(2)
    run = eyebrow.add_run("人工智能专业　AI+专业大作业")
    base.set_run_font(run, base.FONT_HEAD, 9.5, color=base.TEAL)

    title = document.add_paragraph()
    title.paragraph_format.space_before = Pt(0)
    title.paragraph_format.space_after = Pt(3)
    run = title.add_run("新闻热点分析平台前端开发汇报")
    base.set_run_font(run, base.FONT_HEAD, 20, bold=True, color=base.INK)

    meta = document.add_paragraph()
    meta.paragraph_format.space_after = Pt(2)
    run = meta.add_run("汇报人：前端开发　　日期：2026 年 12 月 10 日")
    base.set_run_font(run, base.FONT_BODY, 9, color=base.MUTED)

    rule = document.add_paragraph()
    rule.paragraph_format.space_before = Pt(2)
    rule.paragraph_format.space_after = Pt(6)
    base.add_bottom_border(rule, base.RED, 10)


def add_compact_paragraph(document, text):
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.first_line_indent = Pt(20)
    base.add_inline(paragraph, text, size=10)
    return paragraph


def add_bullet(document, text):
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.left_indent = Cm(0.6)
    paragraph.paragraph_format.first_line_indent = Cm(-0.3)
    paragraph.paragraph_format.space_after = Pt(1)
    run = paragraph.add_run("· ")
    base.set_run_font(run, base.FONT_BODY, 10, color=base.RED)
    base.add_inline(paragraph, text, size=10)


def add_numbered(document, number, text):
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.left_indent = Cm(0.6)
    paragraph.paragraph_format.first_line_indent = Cm(-0.6)
    paragraph.paragraph_format.space_after = Pt(1)
    run = paragraph.add_run(f"{number}. ")
    base.set_run_font(run, base.FONT_BODY, 10, color=base.RED)
    base.add_inline(paragraph, text, size=10)


def parse_and_render(document, markdown):
    lines = markdown.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("## 一、"))
    index = start

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()

        if not stripped or stripped == "---":
            index += 1
            continue

        if stripped.startswith("#### "):
            document.add_paragraph(stripped[5:], style="Heading 3")
            index += 1
            continue

        if stripped.startswith("### "):
            document.add_paragraph(stripped[4:], style="Heading 2")
            index += 1
            continue

        if stripped.startswith("## "):
            heading = document.add_paragraph(stripped[3:], style="Heading 1")
            base.add_bottom_border(heading, base.GOLD, 6, 3)
            index += 1
            continue

        if stripped.startswith("|"):
            rows = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                rows.append(lines[index])
                index += 1
            base.add_table(document, rows)
            continue

        bullet = stripped.startswith("- ")
        if bullet:
            add_bullet(document, stripped[2:])
            index += 1
            continue

        numbered = re.match(r"^(\d+)\.\s+(.*)$", stripped)
        if numbered:
            add_numbered(document, numbered.group(1), numbered.group(2))
            index += 1
            continue

        paragraph_lines = [stripped]
        index += 1
        while index < len(lines):
            next_line = lines[index].strip()
            if (
                not next_line
                or next_line == "---"
                or next_line.startswith(("## ", "### ", "#### ", "|", "- "))
                or __import__("re").match(r"^\d+\.\s+", next_line)
            ):
                break
            paragraph_lines.append(next_line)
            index += 1
        add_compact_paragraph(document, " ".join(paragraph_lines))


def build():
    document = Document()
    configure_compact_styles(document)

    section = document.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(1.9)
    section.bottom_margin = Cm(1.8)
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(2.0)

    add_title_block(document)
    base.add_page_number_footer(section)

    markdown = SOURCE.read_text(encoding="utf-8")
    parse_and_render(document, markdown)

    properties = document.core_properties
    properties.title = "新闻热点分析平台前端开发汇报"
    properties.subject = "人工智能专业　AI+专业大作业"
    properties.author = "前端开发"
    document.save(OUTPUT)
    return OUTPUT


if __name__ == "__main__":
    path = build()
    reopened = Document(path)
    text = "\n".join(paragraph.text for paragraph in reopened.paragraphs)
    for expected in ("新闻热点分析平台", "设计思路", "完成情况", "后续计划"):
        assert expected in text, f"missing: {expected}"
    print(f"saved: {path}")
    print(f"paragraphs={len(reopened.paragraphs)} tables={len(reopened.tables)}")
