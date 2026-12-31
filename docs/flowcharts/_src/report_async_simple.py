#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""观澜 GUANLAN 第17周 · 03 舆情简报异步流程 · PPT 简版（1600x900）

生成 docs/flowcharts/simple/03-report-async-simple.svg / .drawio，
--png 时用 Edge headless 截图为 1600x900 PNG。
内容只保留 7 步主链 + 一处失败回退 + 一个“异步 job + 流式进度”亮点条。
用法：python docs/flowcharts/_src/report_async_simple.py [--png]
"""

from __future__ import annotations

import html
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs" / "flowcharts" / "simple"
PREFIX = "03-report-async-simple"
SVG_PATH = OUT / (PREFIX + ".svg")
DRAWIO_PATH = OUT / (PREFIX + ".drawio")
PNG_PATH = OUT / (PREFIX + ".png")
EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"

FONT = "Microsoft YaHei, Segoe UI, sans-serif"
MONO = "Consolas, 'Cascadia Code', monospace"

C = {
    "bg": "#F4F0E7", "card": "#FFFDF8", "ink": "#101C2C", "body": "#1D2836",
    "muted": "#756E61", "line": "#D5CBB8",
    "teal": "#1F6F6B", "teal_bg": "#E3EFEB",
    "gold": "#B1873F", "gold_bg": "#F6ECD8",
    "blue": "#436B8E", "blue_bg": "#E7EDF5",
    "red": "#B4452F", "red_bg": "#F8E7DF",
    "green": "#2F7D5D", "green_bg": "#E4F0E9",
}

KIND = {
    "blue": (C["blue_bg"], C["blue"]),
    "teal": (C["teal_bg"], C["teal"]),
    "gold": (C["gold_bg"], C["gold"]),
    "green": (C["green_bg"], C["green"]),
}

HEAD = dict(
    eyebrow="GUANLAN · CORE FLOW 03 / AI REPORT ASYNC JOB · PPT SIMPLE",
    title="AI 舆情简报：异步生成，进度可见",
    desc="点击生成 → 立即返回 202 + jobId → 后台流式生成 → 校验归档（失败回退模板）→ 前端每 600ms 轮询 → 报告页。",
    pill1="第17周 · 系统分析",
    pill2="PPT 简版 · 7 步看懂",
)

FOOT = dict(
    left="观澜 GUANLAN · 2026-12 · 可编辑矢量图（draw.io / SVG）",
    center="主链 7 步 · 异步 job + 流式进度",
    right="图 03 简版 · 03 / 06",
)

# 7 张同高卡片，单行从左到右；第 2 张略宽以容纳接口名。
CARD_X = [64, 272, 510, 718, 926, 1134, 1342]
CARD_W = [192, 222, 192, 192, 192, 192, 194]
CARD_Y, CARD_H = 220, 304

CARDS = [
    dict(id="S1", x=CARD_X[0], w=CARD_W[0], kind="blue", title="点击生成",
         items=[dict(type="body", text="选择时间范围", fs=17.0),
                dict(type="body", text="点击「开始生成」", fs=17.0)]),
    dict(id="S2", x=CARD_X[1], w=CARD_W[1], kind="blue", title="提交任务",
         items=[dict(type="body", text="POST /api/reports/generate", fs=12.5, mono=True, color=C["ink"]),
                dict(type="body", text="202 + jobId，立即返回", fs=17.0)]),
    dict(id="S3", x=CARD_X[2], w=CARD_W[2], kind="teal", title="组装数据",
         items=[dict(type="body", text="热榜 + 事件 + 评论", fs=16.8),
                dict(type="func", text="buildData()", fs=13.0)]),
    dict(id="S4", x=CARD_X[3], w=CARD_W[3], kind="gold", title="流式生成",
         items=[dict(type="body", text="deepseek 逐字输出", fs=17.0),
                dict(type="func", text="chatStream()", fs=13.0)]),
    dict(id="S5", x=CARD_X[4], w=CARD_W[4], kind="green", title="校验归档",
         items=[dict(type="body", text="归档 reports.json", fs=16.4),
                dict(type="body", text="失败 → 模板 rules", fs=16.4, color=C["red"])]),
    dict(id="S6", x=CARD_X[5], w=CARD_W[5], kind="blue", title="轮询进度",
         items=[dict(type="body", text="每 600ms 轮询 job", fs=16.8),
                dict(type="body", text="思考中 / 已生成 N 字", fs=16.2)]),
    dict(id="S7", x=CARD_X[6], w=CARD_W[6], kind="green", title="报告页",
         items=[dict(type="body", text="AI 生成 · 需人工复核", fs=16.2),
                dict(type="body", text="完成后查看简报", fs=16.4)]),
]
for card in CARDS:
    card["y"], card["h"] = CARD_Y, CARD_H

CARD_BY_ID = {card["id"]: card for card in CARDS}

EDGES = []
for i in range(len(CARDS) - 1):
    left, right = CARDS[i], CARDS[i + 1]
    EDGES.append(dict(
        id="e%02d" % (i + 1), src=left["id"], dst=right["id"],
        x1=left["x"] + left["w"] + 1, y1=CARD_Y + CARD_H / 2.0,
        x2=right["x"] - 2, y2=CARD_Y + CARD_H / 2.0,
        dashed=(i == 1),  # S2 -> S3：后台线程异步继续
        color=(C["muted"] if i == 1 else "#314355"),
    ))

BAND = dict(x=64, y=592, w=1472, h=148, rx=20)
TILES = [
    dict(id="hl_tile1", x=1056, y=614, w=208, h=104, rx=16, stroke=C["gold"],
         big="202 + jobId", big_fs=21.0, caption="立即返回", cap_fs=15.2),
    dict(id="hl_tile2", x=1280, y=614, w=224, h=104, rx=16, stroke=C["gold"],
         big="600ms", big_fs=24.0, caption="轮询流式进度", cap_fs=15.2),
]

PILLS = [
    dict(id="pill1", x=1296, y=28, w=240, h=32, rx=16, fill=C["ink"], stroke=C["ink"]),
    dict(id="pill2", x=1296, y=68, w=240, h=28, rx=14, fill=C["gold_bg"], stroke=C["gold"]),
]

# 文本：x, top, text, fs, color, bold, anchor, mono, spacing
# 普通文本与卡片文本统一由布局函数生成。
EXTRA_TEXTS = [
    dict(id="tx_eyebrow", x=64, top=24.0, text=HEAD["eyebrow"], fs=12.5, color=C["teal"], bold=True, spacing=1.6),
    dict(id="tx_title", x=64, top=42.0, text=HEAD["title"], fs=36.0, color=C["ink"], bold=True),
    dict(id="tx_desc", x=64, top=92.0, text=HEAD["desc"], fs=15.2, color=C["body"]),
    dict(id="tx_pill1", x=1416, top=36.5, text=HEAD["pill1"], fs=14.0, color=C["card"], bold=True, anchor="middle"),
    dict(id="tx_pill2", x=1416, top=75.0, text=HEAD["pill2"], fs=13.2, color=C["ink"], bold=True, anchor="middle"),
    dict(id="tx_hl_label", x=114, top=607.0, text="PPT 亮点 · ASYNC JOB + STREAMING", fs=13.2, color=C["gold_bg"], bold=True, spacing=1.3),
    dict(id="tx_hl_head", x=114, top=630.0, text="异步 job + 流式进度", fs=26.0, color=C["card"], bold=True),
    dict(id="tx_hl_sub", x=114, top=674.0, text="提交即返回，后台生成时前端实时看到进度", fs=16.2, color=C["gold_bg"]),
    dict(id="tx_foot_left", x=64, top=869.0, text=FOOT["left"], fs=13.0, color=C["muted"]),
    dict(id="tx_foot_center", x=800, top=869.0, text=FOOT["center"], fs=12.5, color=C["muted"], anchor="middle"),
    dict(id="tx_foot_right", x=1536, top=869.0, text=FOOT["right"], fs=13.0, color=C["muted"], anchor="end"),
]

WARNINGS = []


def blend(hex_a: str, hex_b: str, ratio: float) -> str:
    a = [int(hex_a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(hex_b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join("%02X" % round(x * ratio + y * (1 - ratio)) for x, y in zip(a, b))


def text_width(s: str, fs: float, mono: bool = False, bold: bool = False) -> float:
    total = 0.0
    for ch in s:
        o = ord(ch)
        if o >= 0x2E80 or ch in "　“”‘’—…":
            w = fs
        elif mono:
            if ch == " ":
                w = fs * 0.34
            elif ch in ".,:;|!'\"()[]{}/\\-":
                w = fs * 0.42
            else:
                w = fs * 0.60
        else:
            if ch == " ":
                w = fs * 0.32
            elif ch in "ilI.,:;|!'":
                w = fs * 0.32
            elif ch in "mwMW@":
                w = fs * 0.88
            elif ch.isupper():
                w = fs * 0.66
            elif ch.isdigit():
                w = fs * 0.57
            elif ch.islower():
                w = fs * 0.55
            else:
                w = fs * 0.55
        if bold:
            w *= 1.045
        total += w
    return total


def check(label: str, text: str, limit: float, fs: float, mono: bool = False, bold: bool = False):
    w = text_width(text, fs, mono, bold)
    if w > limit:
        WARNINGS.append("%s: width %.1f > %.1f :: %s" % (label, w, limit, text))
    return w


# 布局结果统一结构：
# text: id, owner, x, top, text, fs, color, bold, anchor, mono, spacing
# shape: id, kind(rect), x, y, w, h, rx, fill, stroke, stroke_width, dashed
def layout():
    shapes = []
    texts = []
    # 页眉胶囊
    for p in PILLS:
        shapes.append(dict(id=p["id"], x=p["x"], y=p["y"], w=p["w"], h=p["h"], rx=p["rx"],
                           fill=p["fill"], stroke=p["stroke"], sw=1.4))
    # 高亮条
    shapes.append(dict(id="highlight", x=BAND["x"], y=BAND["y"], w=BAND["w"], h=BAND["h"], rx=BAND["rx"],
                       fill=C["ink"], stroke=C["ink"], sw=1.4))
    shapes.append(dict(id="hl_bar", x=88, y=616, w=6, h=100, rx=3, fill=C["gold"], stroke=C["gold"], sw=0))
    for tile in TILES:
        shapes.append(dict(id=tile["id"], x=tile["x"], y=tile["y"], w=tile["w"], h=tile["h"], rx=tile["rx"],
                           fill=C["card"], stroke=tile["stroke"], sw=1.4))
        cx = tile["x"] + tile["w"] / 2.0
        texts.append(dict(id=tile["id"] + "_big", x=cx, top=tile["y"] + 15.0, text=tile["big"],
                          fs=tile["big_fs"], color=C["ink"], bold=True, anchor="middle"))
        texts.append(dict(id=tile["id"] + "_cap", x=cx, top=tile["y"] + 59.0, text=tile["caption"],
                          fs=tile["cap_fs"], color=C["muted"], bold=False, anchor="middle"))
    # 主卡片
    for idx, card in enumerate(CARDS, start=1):
        fill, accent = KIND[card["kind"]]
        shapes.append(dict(id=card["id"], x=card["x"], y=card["y"], w=card["w"], h=card["h"], rx=18,
                           fill=fill, stroke=accent, sw=1.8))
        # 步骤编号圆角徽章
        bx, by, bs = card["x"] + 15, card["y"] + 25, 38
        shapes.append(dict(id=card["id"] + "_badge", x=bx, y=by, w=bs, h=bs, rx=19,
                           fill=accent, stroke=accent, sw=0))
        texts.append(dict(id=card["id"] + "_num", x=bx + bs / 2.0, top=by + 5.0, text=str(idx),
                          fs=19.0, color=C["card"], bold=True, anchor="middle"))
        # 标题
        title_x = card["x"] + 64.0
        title_top = card["y"] + 30.0
        check(card["id"] + ".title", card["title"], card["w"] - 80.0, 25.0, bold=True)
        texts.append(dict(id=card["id"] + "_title", x=title_x, top=title_top, text=card["title"],
                          fs=25.0, color=C["ink"], bold=True, anchor="start", owner=card["id"]))
        # 分隔线（以细圆角矩形实现，纯 rect）
        div_y = card["y"] + 90.0
        shapes.append(dict(id=card["id"] + "_div", x=card["x"] + 18, y=div_y, w=card["w"] - 36, h=1.4, rx=0.7,
                           fill=blend(accent, fill, 0.40), stroke=blend(accent, fill, 0.40), sw=0))
        # 两项内容：正文行或函数名 chip
        for j, item in enumerate(card["items"]):
            if item["type"] == "func":
                fs = item.get("fs", 13.0)
                tw = check(card["id"] + ".func", item["text"], card["w"] - 32.0 - 24.0, fs, mono=True)
                cw = tw + 24.0
                chip = dict(id=card["id"] + "_func", x=card["x"] + 16.0, y=card["y"] + 194.0, w=cw, h=36.0, rx=10,
                            fill=C["card"], stroke=accent, sw=1.3)
                shapes.append(chip)
                texts.append(dict(id=card["id"] + "_func_txt", x=chip["x"] + 12.0, top=chip["y"] + 10.0,
                                  text=item["text"], fs=fs, color=accent, bold=False, anchor="start",
                                  mono=True, owner=card["id"] + "_func"))
            else:
                fs = item.get("fs", 16.0)
                top = card["y"] + (154.0 if j == 0 else 202.0)
                check(card["id"] + ".item%d" % (j + 1), item["text"], card["w"] - 32.0, fs,
                      mono=item.get("mono", False))
                texts.append(dict(id=card["id"] + "_item%d" % (j + 1), x=card["x"] + 16.0, top=top,
                                  text=item["text"], fs=fs, color=item.get("color", C["body"]),
                                  bold=False, anchor="start", mono=item.get("mono", False),
                                  owner=card["id"]))
    for t in EXTRA_TEXTS:
        texts.append(dict(t, owner="extra"))
    # 宽度/越界检查
    for t in texts:
        w = text_width(t["text"], t["fs"], t.get("mono", False), t.get("bold", False))
        t["width"] = w
        if t.get("anchor", "start") == "start" and t["x"] + w > 1537:
            WARNINGS.append("%s: right %.1f > 1536 :: %s" % (t["id"], t["x"] + w, t["text"]))
        if t.get("anchor") == "middle" and (t["x"] - w / 2 < 0 or t["x"] + w / 2 > 1600):
            WARNINGS.append("%s: centered text out of canvas" % t["id"])
        if t.get("anchor") == "end" and t["x"] - w < 0:
            WARNINGS.append("%s: left %.1f < 0" % (t["id"], t["x"] - w))
        if t.get("owner") in CARD_BY_ID:
            card = CARD_BY_ID[t["owner"]]
            if t["id"].endswith("_title"):
                if t["x"] + w > card["x"] + card["w"] - 14:
                    WARNINGS.append("%s: title overflows right padding" % t["id"])
            elif t["id"].endswith("_item1") or t["id"].endswith("_item2"):
                if t["top"] + t["fs"] * 1.2 > card["y"] + card["h"] - 8:
                    WARNINGS.append("%s: body bottom over card" % t["id"])
    return shapes, texts


def svg_escape(s: str) -> str:
    return html.escape(s, quote=True)


def svg_text(t: dict) -> str:
    attrs = ['x="%.1f"' % t["x"], 'y="%.1f"' % (t["top"] + t["fs"] * 0.86),
             'font-family="%s"' % (MONO if t.get("mono") else FONT),
             'font-size="%g"' % t["fs"], 'fill="%s"' % t["color"],
             'font-weight="%s"' % ("700" if t.get("bold") else "400")]
    anchor = t.get("anchor", "start")
    if anchor != "start":
        attrs.append('text-anchor="%s"' % anchor)
    if t.get("spacing"):
        attrs.append('letter-spacing="%g"' % t["spacing"])
    return '<text %s xml:space="preserve">%s</text>' % (" ".join(attrs), svg_escape(t["text"]))


def drawio_text_style(t: dict) -> str:
    align = {"start": "left", "middle": "center", "end": "right"}[t.get("anchor", "start")]
    return ("text;html=1;strokeColor=none;fillColor=none;align=%s;verticalAlign=top;whiteSpace=nowrap;"
            "rounded=0;spacing=0;spacingTop=0;spacingLeft=0;spacingRight=0;"
            "fontFamily=%s;fontSize=%g;fontColor=%s;fontStyle=%d;overflow=visible;connectable=0;"
            % (align, ("Consolas" if t.get("mono") else "Microsoft YaHei"), t["fs"], t["color"],
               1 if t.get("bold") else 0))


def build_svg(shapes, texts) -> str:
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900" role="img" aria-labelledby="svgTitle svgDesc">',
           '<title id="svgTitle">%s</title>' % svg_escape(HEAD["title"]),
           '<desc id="svgDesc">%s</desc>' % svg_escape(HEAD["desc"]),
           '<rect x="0" y="0" width="1600" height="900" fill="%s"/>' % C["bg"]]
    # footer rule
    out.append('<path d="M 64 854 L 1536 854" fill="none" stroke="%s" stroke-width="1.2"/>' % C["line"])
    # shapes in defined order
    for s in shapes:
        if s["sw"] == 0 and s["rx"] == 0:
            out.append('<rect id="%s" x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" stroke="none"/>'
                       % (s["id"], s["x"], s["y"], s["w"], s["h"], s["fill"]))
        elif s["sw"] == 0:
            out.append('<rect id="%s" x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%g" fill="%s" stroke="none"/>'
                       % (s["id"], s["x"], s["y"], s["w"], s["h"], s["rx"], s["fill"]))
        else:
            out.append('<rect id="%s" x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%g" fill="%s" stroke="%s" stroke-width="%g"/>'
                       % (s["id"], s["x"], s["y"], s["w"], s["h"], s["rx"], s["fill"], s["stroke"], s["sw"]))
    # arrows between cards
    for e in EDGES:
        dash = ' stroke-dasharray="6 4"' if e["dashed"] else ""
        out.append('<path id="%s" d="M %.1f %.1f L %.1f %.1f" fill="none" stroke="%s" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"%s/>'
                   % (e["id"], e["x1"], e["y1"], e["x2"], e["y2"], e["color"], dash))
        # 实心三角箭头
        tipx = e["x2"] + 1.0
        tipy = e["y2"]
        out.append('<path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f Z" fill="%s" stroke="none"/>'
                   % (tipx, tipy, e["x2"] - 8.0, tipy - 4.8, e["x2"] - 8.0, tipy + 4.8, e["color"]))
    for t in texts:
        out.append(svg_text(t))
    out.append("</svg>")
    return "\n".join(out) + "\n"


def build_drawio(shapes, texts) -> str:
    cells = []
    # shapes
    for s in shapes:
        rc = "rounded=1;arcSize=%d;" % int(round(s["rx"] / min(s["w"], s["h"]) * 100)) if s["rx"] > 0 else "rounded=0;"
        if s["sw"] == 0:
            style = "%swhiteSpace=wrap;html=1;fillColor=%s;strokeColor=none;connectable=0;" % (rc, s["fill"])
        else:
            style = ("%swhiteSpace=wrap;html=1;fillColor=%s;strokeColor=%s;strokeWidth=%g;connectable=0;"
                     % (rc, s["fill"], s["stroke"], s["sw"]))
        cells.append(dict(id=s["id"], value="", style=style, x=s["x"], y=s["y"], w=s["w"], h=s["h"]))
    # footer rule
    cells.append(dict(id="footer_rule", value="",
                      style="rounded=0;whiteSpace=wrap;html=1;fillColor=%s;strokeColor=none;connectable=0;" % C["line"],
                      x=64, y=853.4, w=1472, h=1.2))
    # edges
    for e in EDGES:
        dash = "dashed=1;dashPattern=6 4;" if e["dashed"] else ""
        style = ("edgeStyle=none;rounded=0;html=1;strokeColor=%s;strokeWidth=2;endArrow=block;endFill=1;endSize=7;"
                 "%sexitX=1;exitY=0.5;exitDx=0;exitDy=0;entryX=0;entryY=0.5;entryDx=0;entryDy=0;"
                 % (e["color"], dash))
        cells.append(dict(id=e["id"], edge="1", style=style, source=e["src"], target=e["dst"]))
    # texts
    for t in texts:
        anchor = t.get("anchor", "start")
        w = t["width"] + 20.0
        ax = t["x"]
        if anchor == "middle":
            ax = t["x"] - w / 2.0
        elif anchor == "end":
            ax = t["x"] - w
        cells.append(dict(id=t["id"], value=svg_escape(t["text"]), style=drawio_text_style(t),
                          x=ax, y=t["top"] - t["fs"] * 0.12, w=w, h=t["fs"] * 1.6))
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<mxfile host="app.diagrams.net" modified="2026-12-31T07:30:00.000Z" agent="GUANLAN simple flowchart generator" version="24.0.0" type="device" pages="1">',
           '  <diagram id="%s" name="%s">' % (PREFIX, svg_escape("03 AI 舆情简报 PPT 简版")),
           '    <mxGraphModel dx="1600" dy="900" grid="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="1600" pageHeight="900" math="0" shadow="0">',
           '      <root>',
           '        <mxCell id="0"/>',
           '        <mxCell id="1" parent="0"/>']
    for c in cells:
        if c.get("edge") == "1":
            out.append('        <mxCell id="%s" value="" style="%s" edge="1" parent="1" source="%s" target="%s">'
                       % (c["id"], svg_escape(c["style"]), c["source"], c["target"]))
            out.append('          <mxGeometry relative="1" as="geometry"/>')
            out.append('        </mxCell>')
        else:
            out.append('        <mxCell id="%s" value="%s" style="%s" vertex="1" parent="1">'
                       % (c["id"], svg_escape(c.get("value", "")), svg_escape(c["style"])))
            out.append('          <mxGeometry x="%.2f" y="%.2f" width="%.2f" height="%.2f" as="geometry"/>'
                       % (c["x"], c["y"], c["w"], c["h"]))
            out.append('        </mxCell>')
    out += ['      </root>', '    </mxGraphModel>', '  </diagram>', '</mxfile>']
    return "\n".join(out) + "\n"


def validate(svg_text: str, drawio_text: str) -> dict:
    s = ET.fromstring(svg_text)
    d = ET.fromstring(drawio_text)
    ns = "{http://www.w3.org/2000/svg}"
    assert s.tag == ns + "svg"
    assert s.attrib.get("viewBox") == "0 0 1600 900"
    assert s.attrib.get("width") == "1600" and s.attrib.get("height") == "900"
    tags = [el.tag.replace(ns, "") for el in s.iter()]
    for banned in ("image", "foreignObject", "script", "marker", "use", "style", "defs"):
        assert banned not in tags, banned
    allowed = {"svg", "title", "desc", "rect", "path", "text", "tspan"}
    assert not (set(tags) - allowed), sorted(set(tags) - allowed)
    res = {"svg_texts": tags.count("text"), "svg_rects": tags.count("rect"), "svg_paths": tags.count("path")}
    for el in s.iter():
        tag = el.tag.replace(ns, "")
        if tag in ("text", "tspan"):
            fam = el.attrib.get("font-family", "")
            if fam:
                assert fam in (FONT, MONO), fam
            if el.attrib.get("font-size"):
                assert float(el.attrib["font-size"]) >= 11.0, el.attrib["font-size"]
    try:
        from lxml import etree  # type: ignore
        etree.fromstring(svg_text.encode("utf-8"))
        etree.fromstring(drawio_text.encode("utf-8"))
        res["lxml"] = True
    except ImportError:
        res["lxml"] = False
    cells = [el for el in d.iter() if el.tag.endswith("mxCell")]
    ids = [el.attrib["id"] for el in cells]
    assert len(ids) == len(set(ids)), "duplicate ids"
    edge_cells = [el for el in cells if el.attrib.get("edge") == "1"]
    for el in edge_cells:
        assert el.attrib.get("source") in ids and el.attrib.get("target") in ids, el.attrib.get("id")
        assert el.find("mxGeometry") is not None
    for card in CARDS:
        assert card["id"] in ids
    res["drawio_cells"] = len(cells)
    res["drawio_edges"] = len(edge_cells)
    res["drawio_vertices"] = sum(1 for el in cells if el.attrib.get("vertex") == "1")
    return res


def render_png():
    if not Path(EDGE).exists():
        print("Edge not found:", EDGE)
        return False
    prof = tempfile.mkdtemp(prefix="gl_edge_profile_")
    preview = OUT / ("._" + PREFIX + "_preview.html")
    try:
        preview.write_text(
            "<!doctype html><html><head><meta charset='utf-8'><style>"
            "html,body{margin:0;padding:0;background:#F4F0E7;width:1600px;height:900px;overflow:hidden}"
            "img{display:block;width:1600px;height:900px}</style></head><body>"
            "<img src='%s.svg' width='1600' height='900' alt=''></body></html>" % PREFIX,
            encoding="utf-8")
        cmd = [
            EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
            "--no-default-browser-check", "--disable-extensions",
            "--user-data-dir=%s" % prof, "--force-device-scale-factor=1",
            "--run-all-compositor-stages-before-draw", "--virtual-time-budget=3000",
            "--window-size=1600,900", "--screenshot=%s" % PNG_PATH, preview.as_uri(),
        ]
        proc = subprocess.run(cmd, capture_output=True, timeout=120)
        print("Edge exit:", proc.returncode, proc.stderr.decode("utf-8", "replace")[-300:])
        if not PNG_PATH.exists():
            print("PNG not produced")
            return False
        try:
            from PIL import Image
            im = Image.open(PNG_PATH)
            print("PNG:", im.size, im.getpixel((10, 890)), "bytes", PNG_PATH.stat().st_size)
        except Exception as exc:
            print("PNG check skipped:", exc)
        return True
    finally:
        try:
            preview.unlink()
        except FileNotFoundError:
            pass
        shutil.rmtree(prof, ignore_errors=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    shapes, texts = layout()
    svg_text = build_svg(shapes, texts)
    drawio_text = build_drawio(shapes, texts)
    SVG_PATH.write_text(svg_text, encoding="utf-8", newline="\n")
    DRAWIO_PATH.write_text(drawio_text, encoding="utf-8", newline="\n")
    res = validate(svg_text, drawio_text)
    print("wrote", SVG_PATH, SVG_PATH.stat().st_size, "bytes")
    print("wrote", DRAWIO_PATH, DRAWIO_PATH.stat().st_size, "bytes")
    print("validation:", res)
    if WARNINGS:
        print("WIDTH WARNINGS (%d):" % len(WARNINGS))
        for w in WARNINGS:
            print("  -", w)
    else:
        print("width checks: OK")
    if "--png" in sys.argv:
        ok = render_png()
        if not ok:
            sys.exit(2)


if __name__ == "__main__":
    main()
