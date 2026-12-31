#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""观澜 GUANLAN 第17周 · 01 热榜采集 → 事件归并 → Top10（PPT 简版）

生成 docs/flowcharts/simple/01-hotnews-event-simple.{svg,drawio}；
加 --png 用 Edge headless 截图并裁为 1600x900。详细版与事实核对见
docs/flowcharts/01-hotnews-event-flow.* 与 _notes/01-hotnews-event-flow.notes.md。

用法：python hotnews_event_simple.py [--png]
"""

from __future__ import annotations

import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs" / "flowcharts" / "simple"
SVG_PATH = OUT / "01-hotnews-event-simple.svg"
DRAWIO_PATH = OUT / "01-hotnews-event-simple.drawio"
PNG_PATH = OUT / "01-hotnews-event-simple.png"

FONT = "Microsoft YaHei, Segoe UI, sans-serif"
MONO = "Consolas, 'Cascadia Code', monospace"

C = {
    "bg": "#F4F0E7", "card": "#FFFDF8", "ink": "#101C2C", "body": "#1D2836",
    "muted": "#756E61", "line": "#D5CBB8",
    "teal": "#1F6F6B", "teal_bg": "#E3EFEB",
    "blue": "#436B8E", "blue_bg": "#E7EDF5",
    "violet": "#76658D", "violet_bg": "#EEE9F4",
    "store": "#756E61", "store_bg": "#F1EDE4",
}

KIND = {
    "blue": (C["blue_bg"], C["blue"], False),
    "violet": (C["violet_bg"], C["violet"], False),
    "teal": (C["teal_bg"], C["teal"], False),
    "store": (C["store_bg"], C["store"], True),
}

# ---------------------------------------------------------------- layout --
# 6 张大卡片（两行、蛇形：上行左→右 ①②③，下行右→左 ④⑤⑥），
# 卡片间只保留 1 个判断：相似度 ≥ 0.90 并入已有事件，否则新建事件。

CARDS = [
    dict(id="S1", x=110, y=186, w=420, h=180, kind="blue",
         title="① 刷新热榜",
         body=["每小时整点自动刷新", "也可手动触发刷新"], fn=None),
    dict(id="S2", x=590, y=186, w=420, h=180, kind="violet",
         title="② 拉取 6 平台热榜",
         body=["微博、知乎、抖音、B 站等 6 个平台", "来源：news.orz.ai"], fn=None),
    dict(id="S3", x=1070, y=186, w=420, h=180, kind="teal",
         title="③ 归一化 · 相似度归并",
         body=["标题归一化，按相似度归并"], fn="~ingest()~"),
    dict(id="S4", x=1070, y=600, w=420, h=180, kind="store",
         title="④ 事件库 events.json",
         body=["变更后写盘，启动时载回"], fn="~eventManager::save()~"),
    dict(id="S5", x=590, y=600, w=420, h=180, kind="teal",
         title="⑤ 当前快照 Top10",
         body=["各平台前 10 名解析为事件"], fn="~buildTopList(10)~"),
    dict(id="S6", x=110, y=600, w=420, h=180, kind="blue",
         title="⑥ 前端事件页",
         body=["展示当前快照事件卡片"], fn="~eventsPage()~"),
]

D1 = dict(id="D1", x=1160, y=404, w=240, h=72, text="相似度 ≥ 0.90？")
P1 = dict(id="P1", x=1040, y=506, w=210, h=42, text="是：并入已有事件")
P2 = dict(id="P2", x=1310, y=506, w=190, h=42, text="否：新建事件")
ALL_NODES = {n["id"]: n for n in CARDS + [D1, P1, P2]}

HEAD = dict(
    eyebrow="GUANLAN · SIMPLE FLOW 01 / HOTNEWS → EVENT → TOP10",
    title="热榜采集 → 事件归并 → Top10",
    desc="整点自动 + 手动刷新：6 平台热榜按标题规则归并成事件，默认接口返回当前快照 Top10。",
    week="第17周 · 系统分析",
    rule_pill="规则 / 相似度 · 非 AI",
)
FOOT = dict(
    left="观澜 GUANLAN · 2026-12 · 可编辑矢量图（draw.io / SVG）",
    center="简明版　·　详细流程见《01 热榜采集 → 事件归并 → Top10》详细版",
    right="图 01 简版 · 01 / 06",
)

EDGES = [
    dict(id="e1", src="S1", dst="S2", pts=[(530, 276), (590, 276)]),
    dict(id="e2", src="S2", dst="S3", pts=[(1010, 276), (1070, 276)]),
    dict(id="e3", src="S3", dst="D1", pts=[(1280, 366), (1280, 404)]),
    dict(id="e4", src="D1", dst="P1", pts=[(1280, 476), (1280, 491), (1145, 491), (1145, 506)]),
    dict(id="e5", src="D1", dst="P2", pts=[(1280, 476), (1280, 491), (1405, 491), (1405, 506)]),
    dict(id="e6", src="P1", dst="S4", pts=[(1145, 548), (1145, 600)]),
    dict(id="e7", src="P2", dst="S4", pts=[(1405, 548), (1405, 600)]),
    dict(id="e8", src="S4", dst="S5", pts=[(1070, 690), (1010, 690)]),
    dict(id="e9", src="S5", dst="S6", pts=[(590, 690), (530, 690)]),
]

# -------------------------------------------------------------- helpers --

def parse_runs(s):
    parts = s.split("~")
    if len(parts) % 2 == 0:
        raise ValueError("unbalanced ~ in: " + s)
    return [(p, i % 2 == 1) for i, p in enumerate(parts) if p != ""]


def est_width(s, fs, code_fs=None):
    total = 0.0
    for frag, code in parse_runs(s):
        f = (code_fs or fs) if code else fs
        for ch in frag:
            o = ord(ch)
            if code:
                total += f * (0.57 if o < 0x2E80 else 1.0)
            elif o >= 0x2E80 or ch in "　“”‘’":
                total += f
            elif ch == " ":
                total += f * 0.32
            elif o >= 0x2000:
                total += f * 0.82
            elif ch in "ilI.,:;|!'":
                total += f * 0.32
            elif ch in "mwMW@":
                total += f * 0.82
            elif ch.isupper():
                total += f * 0.66
            else:
                total += f * 0.56
    return total


def esc(s):
    return html.escape(s, quote=False)


def attr(s):
    return html.escape(s, quote=True)


def svg_rich(x, y, s, fs, fill, weight="normal", anchor="start", code_fs=None):
    runs = parse_runs(s)
    a = [f'x="{x}"', f'y="{y}"', f'font-family="{FONT}"', f'font-size="{fs}"',
         f'fill="{fill}"', f'font-weight="{weight}"']
    if anchor != "start":
        a.append(f'text-anchor="{anchor}"')
    if len(runs) == 1 and not runs[0][1]:
        return f'<text {" ".join(a)}>{esc(runs[0][0])}</text>'
    inner = []
    for frag, code in runs:
        if code:
            cf = code_fs or fs
            inner.append(f'<tspan font-family="{MONO}" font-size="{cf}">{esc(frag)}</tspan>')
        else:
            inner.append(esc(frag))
    return f'<text {" ".join(a)}>{"".join(inner)}</text>'


def html_value(s, fs, code_fs, bold=False):
    out = []
    for frag, code in parse_runs(s):
        t = html.escape(frag, quote=False).replace("　", "&nbsp;&nbsp;")
        if code:
            w = "700" if bold else "400"
            out.append(f'<span style="font-family:Consolas,monospace;font-size:{code_fs}px;font-weight:{w};">{t}</span>')
        else:
            out.append(t)
    return "".join(out)

# ------------------------------------------------------------ validation --

def collect_warnings():
    warns = []
    for n in CARDS:
        usable = n["w"] - 60
        if est_width(n["title"], 25) > usable:
            warns.append(f'{n["id"]} title {est_width(n["title"], 25):.0f} > {usable}')
        for i, line in enumerate(n["body"]):
            if est_width(line, 16.5) > usable:
                warns.append(f'{n["id"]} body {i} {est_width(line, 16.5):.0f} > {usable}')
        if n["fn"] and est_width(n["fn"], 13, 13) > usable:
            warns.append(f'{n["id"]} fn {est_width(n["fn"], 13, 13):.0f} > {usable}')
        content_lines = len(n["body"]) + (1 if n["fn"] else 0)
        if content_lines > 2:
            warns.append(f'{n["id"]} has {content_lines} content lines (>2)')
        last_baseline = 104 + 32 * (content_lines - 1)
        if last_baseline > n["h"] - 8:
            warns.append(f'{n["id"]} vertical overflow baseline {last_baseline}')
    if est_width(D1["text"], 18) > D1["w"] * 0.66:
        warns.append(f'D1 text {est_width(D1["text"], 18):.0f} > {D1["w"] * 0.66:.0f}')
    for p in (P1, P2):
        if est_width(p["text"], 16.5) > p["w"] - 24:
            warns.append(f'{p["id"]} text {est_width(p["text"], 16.5):.0f} > {p["w"] - 24}')
    if 64 + est_width(HEAD["desc"], 15.5) > 1286:
        warns.append(f'header desc ends at {64 + est_width(HEAD["desc"], 15.5):.0f} > 1286')
    if 64 + est_width(HEAD["title"], 36) > 1536:
        warns.append("header title too wide")
    if est_width(FOOT["center"], 12) > 700:
        warns.append("footer center too wide")
    for n in CARDS + [D1, P1, P2]:
        if n["x"] < 64 or n["x"] + n["w"] > 1536 or n["y"] < 128 or n["y"] + n["h"] > 835:
            warns.append(f'{n["id"]} outside body bounds')
    for e in EDGES:
        for a, b in zip(e["pts"], e["pts"][1:]):
            if abs(a[0] - b[0]) > 0.01 and abs(a[1] - b[1]) > 0.01:
                warns.append(f'{e["id"]} diagonal segment {a}->{b}')
    return warns

# ------------------------------------------------------------------- svg --

def build_svg():
    P = []
    add = P.append
    add('<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900">')
    add("<defs>")
    add('<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#101C2C"/></marker>')
    add("</defs>")
    add(f'<rect x="0" y="0" width="1600" height="900" fill="{C["bg"]}"/>')

    # header
    add(svg_rich(64, 44, HEAD["eyebrow"], 12.5, C["teal"], weight="700"))
    add(svg_rich(64, 86, HEAD["title"], 36, C["ink"], weight="700"))
    add(svg_rich(64, 112, HEAD["desc"], 15.5, C["body"]))
    add(f'<rect x="1290" y="40" width="246" height="34" rx="17" fill="{C["ink"]}"/>')
    add(svg_rich(1413, 62.5, HEAD["week"], 13.5, C["card"], weight="700", anchor="middle"))
    add(f'<rect x="1346" y="86" width="190" height="30" rx="15" fill="{C["teal_bg"]}" stroke="{C["teal"]}" stroke-width="1.3"/>')
    add(svg_rich(1441, 105.5, HEAD["rule_pill"], 12.5, C["teal"], weight="700", anchor="middle"))

    # cards
    for n in CARDS:
        x, y, w, h = n["x"], n["y"], n["w"], n["h"]
        fill, stroke, dashed = KIND[n["kind"]]
        dash = ' stroke-dasharray="8 5"' if dashed else ""
        add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="22" fill="{fill}" stroke="{stroke}" stroke-width="2"{dash}/>')
        add(svg_rich(x + 30, y + 62, n["title"], 25, C["ink"], weight="700"))
        for i, line in enumerate(n["body"]):
            add(svg_rich(x + 30, y + 104 + i * 32, line, 16.5, C["body"]))
        if n["fn"]:
            add(svg_rich(x + 30, y + 104 + len(n["body"]) * 32, n["fn"], 13, stroke, code_fs=13))

    # decision diamond
    cx = D1["x"] + D1["w"] / 2
    cy = D1["y"] + D1["h"] / 2
    add(f'<path d="M {cx} {D1["y"]} L {D1["x"] + D1["w"]} {cy} L {cx} {D1["y"] + D1["h"]} L {D1["x"]} {cy} Z" fill="{C["teal_bg"]}" stroke="{C["teal"]}" stroke-width="2"/>')
    add(svg_rich(cx, cy + 6.5, D1["text"], 18, C["ink"], weight="700", anchor="middle"))

    # branch pills
    for p in (P1, P2):
        add(f'<rect x="{p["x"]}" y="{p["y"]}" width="{p["w"]}" height="{p["h"]}" rx="21" fill="{C["teal_bg"]}" stroke="{C["teal"]}" stroke-width="1.8"/>')
        add(svg_rich(p["x"] + p["w"] / 2, p["y"] + p["h"] / 2 + 5.8, p["text"], 16.5, C["ink"], weight="700", anchor="middle"))

    # edges
    for e in EDGES:
        d = "M " + " L ".join(f"{px} {py}" for px, py in e["pts"])
        add(f'<path d="{d}" fill="none" stroke="{C["ink"]}" stroke-width="2.5" stroke-linejoin="round" marker-end="url(#arrow)"/>')

    # footer
    add(f'<rect x="64" y="850" width="1472" height="1.2" fill="{C["line"]}"/>')
    add(svg_rich(64, 868, FOOT["left"], 12, C["muted"]))
    add(svg_rich(800, 868, FOOT["center"], 12, C["muted"], anchor="middle"))
    add(svg_rich(1536, 868, FOOT["right"], 12, C["muted"], anchor="end"))
    add("</svg>")
    return "\n".join(P)

# ---------------------------------------------------------------- drawio --

def d_text_cell(cid, x, y, w, h, value, style):
    return (f'<mxCell id="{cid}" value="{attr(value)}" style="{style}" vertex="1" parent="1">'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')


def build_drawio():
    cells = []
    add = cells.append
    add('<mxCell id="0"/><mxCell id="1" parent="0"/>')
    add(d_text_cell("bg", 0, 0, 1600, 900, "",
                    f"rounded=0;whiteSpace=wrap;html=1;fillColor={C['bg']};strokeColor=none;"))
    # header
    add(d_text_cell("hdr_eyebrow", 64, 30, 900, 20, esc(HEAD["eyebrow"]),
                    f"text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=12.5;fontStyle=1;fontColor={C['teal']};"))
    add(d_text_cell("hdr_title", 64, 52, 1200, 48, esc(HEAD["title"]),
                    f"text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=36;fontStyle=1;fontColor={C['ink']};"))
    add(d_text_cell("hdr_desc", 64, 98, 1260, 26, esc(HEAD["desc"]),
                    f"text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=15.5;fontColor={C['body']};"))
    add(d_text_cell("hdr_week", 1290, 40, 246, 34, esc(HEAD["week"]),
                    f"rounded=1;absoluteArcSize=1;arcSize=34;whiteSpace=wrap;html=1;fillColor={C['ink']};strokeColor=none;align=center;verticalAlign=middle;fontFamily=Microsoft YaHei;fontSize=13.5;fontStyle=1;fontColor={C['card']};"))
    add(d_text_cell("hdr_rule_pill", 1346, 86, 190, 30, esc(HEAD["rule_pill"]),
                    f"rounded=1;absoluteArcSize=1;arcSize=30;whiteSpace=wrap;html=1;fillColor={C['teal_bg']};strokeColor={C['teal']};strokeWidth=1.3;align=center;verticalAlign=middle;fontFamily=Microsoft YaHei;fontSize=12.5;fontStyle=1;fontColor={C['teal']};"))
    # footer
    add(d_text_cell("ft_line", 64, 850, 1472, 1.2, "", f"rounded=0;whiteSpace=wrap;html=1;fillColor={C['line']};strokeColor=none;"))
    add(d_text_cell("ft_left", 64, 856, 600, 24, esc(FOOT["left"]),
                    f"text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=12;fontColor={C['muted']};"))
    add(d_text_cell("ft_center", 400, 856, 800, 24, esc(FOOT["center"]),
                    f"text;html=1;strokeColor=none;fillColor=none;align=center;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=12;fontColor={C['muted']};"))
    add(d_text_cell("ft_right", 1136, 856, 400, 24, esc(FOOT["right"]),
                    f"text;html=1;strokeColor=none;fillColor=none;align=right;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=12;fontColor={C['muted']};"))
    # cards
    for n in CARDS:
        x, y, w, h = n["x"], n["y"], n["w"], n["h"]
        fill, stroke, dashed = KIND[n["kind"]]
        dash = "dashed=1;dashPattern=8 5;" if dashed else ""
        parts = [f'<div style="font-size:25px;font-weight:700;color:{C["ink"]};line-height:1.22;margin-bottom:6px;">{esc(n["title"])}</div>']
        for line in n["body"]:
            parts.append(f'<div style="font-size:16.5px;color:{C["body"]};line-height:30px;">{html_value(line, 16.5, 16.5)}</div>')
        if n["fn"]:
            parts.append(f'<div style="font-size:13px;color:{stroke};line-height:30px;">{html_value(n["fn"], 13, 13)}</div>')
        val = f'<div style="text-align:left;line-height:1.2;">{"".join(parts)}</div>'
        add(d_text_cell(n["id"], x, y, w, h, val,
                        f"rounded=1;absoluteArcSize=1;arcSize=44;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};strokeWidth=2;{dash}align=left;verticalAlign=top;spacingLeft=30;spacingRight=24;spacingTop=24;fontFamily=Microsoft YaHei;fontSize=16.5;fontColor={C['body']};"))
    # diamond
    add(d_text_cell(D1["id"], D1["x"], D1["y"], D1["w"], D1["h"], esc(D1["text"]),
                    f"rhombus;whiteSpace=wrap;html=1;fillColor={C['teal_bg']};strokeColor={C['teal']};strokeWidth=2;align=center;verticalAlign=middle;fontFamily=Microsoft YaHei;fontSize=18;fontStyle=1;fontColor={C['ink']};"))
    # pills
    for p in (P1, P2):
        add(d_text_cell(p["id"], p["x"], p["y"], p["w"], p["h"], esc(p["text"]),
                        f"rounded=1;absoluteArcSize=1;arcSize=42;whiteSpace=wrap;html=1;fillColor={C['teal_bg']};strokeColor={C['teal']};strokeWidth=1.8;align=center;verticalAlign=middle;fontFamily=Microsoft YaHei;fontSize=16.5;fontStyle=1;fontColor={C['ink']};"))
    # edges
    for e in EDGES:
        s, t = ALL_NODES[e["src"]], ALL_NODES[e["dst"]]
        p0, p1 = e["pts"][0], e["pts"][-1]
        ex = (p0[0] - s["x"]) / s["w"]
        ey = (p0[1] - s["y"]) / s["h"]
        nx = (p1[0] - t["x"]) / t["w"]
        ny = (p1[1] - t["y"]) / t["h"]
        style = ("edgeStyle=none;rounded=0;html=1;endArrow=block;endFill=1;endSize=7;strokeWidth=2.5;"
                 f"strokeColor={C['ink']};exitX={ex:.4f};exitY={ey:.4f};exitDx=0;exitDy=0;entryX={nx:.4f};entryY={ny:.4f};entryDx=0;entryDy=0;")
        inner = '<mxGeometry relative="1" as="geometry">'
        if len(e["pts"]) > 2:
            inner += '<Array as="points">' + "".join(f'<mxPoint x="{p[0]}" y="{p[1]}"/>' for p in e["pts"][1:-1]) + "</Array>"
        inner += "</mxGeometry>"
        add(f'<mxCell id="{e["id"]}" value="" style="{style}" edge="1" parent="1" source="{e["src"]}" target="{e["dst"]}">{inner}</mxCell>')

    body = "\n".join(cells)
    return ("<mxfile host=\"app.diagrams.net\" agent=\"GUANLAN flowcharts generator (hotnews_event_simple.py)\" version=\"24.7.17\" type=\"device\">\n"
            '  <diagram id="hotnews-event-simple" name="01 简版 热榜采集→事件归并→Top10">\n'
            '    <mxGraphModel dx="1600" dy="900" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="1600" pageHeight="900" math="0" shadow="0">\n'
            '      <root>\n' + body + "\n      </root>\n    </mxGraphModel>\n  </diagram>\n</mxfile>\n")

# ------------------------------------------------------------------ png ---

def render_png(svg_text):
    import subprocess
    import tempfile
    edge = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
    if not edge.exists():
        print("[png] Edge not found, skipped")
        return False
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        preview = td / "preview.html"
        preview.write_text("<!doctype html><html><head><meta charset=\"utf-8\"><style>html,body{margin:0;background:#F4F0E7}</style></head><body>" + svg_text + "</body></html>", encoding="utf-8")
        cmd = [str(edge), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
               f"--screenshot={PNG_PATH}", "--window-size=1600,1000", f"--user-data-dir={td / 'profile'}", preview.as_uri()]
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
        if proc.returncode != 0:
            print("[png] edge exit", proc.returncode, proc.stderr[-400:])
    if not PNG_PATH.exists():
        return False
    from PIL import Image
    with Image.open(PNG_PATH) as shot:
        cropped = shot.convert("RGB").crop((0, 0, 1600, 900))
    cropped.save(PNG_PATH)
    return True


def validate_outputs(svg_text, drawio_text):
    from lxml import etree
    root = etree.fromstring(drawio_text.encode("utf-8"))
    ids = {c.get("id") for c in root.iter("mxCell")}
    edges = [c for c in root.iter("mxCell") if c.get("edge") == "1"]
    bad = [c.get("id") for c in edges if c.get("source") not in ids or c.get("target") not in ids]
    if bad:
        raise SystemExit("drawio edges missing source/target: " + ", ".join(bad))
    sroot = etree.fromstring(svg_text.encode("utf-8"))
    ns = "{http://www.w3.org/2000/svg}"
    if sroot.get("viewBox") != "0 0 1600 900":
        raise SystemExit("svg viewBox wrong")
    if sroot.findall(".//" + ns + "image") or sroot.findall(".//" + ns + "foreignObject"):
        raise SystemExit("svg contains image/foreignObject")
    sizes = [float(t.get("font-size")) for t in sroot.iter(ns + "text") if t.get("font-size")]
    if sizes and min(sizes) < 11:
        raise SystemExit("svg font-size below 11: " + str(min(sizes)))
    print(f"[ok] drawio mxCells={len(list(root.iter('mxCell')))}, edges={len(edges)}, all edges have valid source/target")
    print(f"[ok] svg texts={len(list(sroot.iter(ns + 'text')))}, min font-size={min(sizes) if sizes else None}, no image/foreignObject")


def main():
    warns = collect_warnings()
    if warns:
        print("[layout warnings]")
        for w in warns:
            print("  -", w)
    else:
        print("[layout] no width/overflow warnings")
    svg_text = build_svg()
    drawio_text = build_drawio()
    OUT.mkdir(parents=True, exist_ok=True)
    SVG_PATH.write_text(svg_text + "\n", encoding="utf-8")
    DRAWIO_PATH.write_text(drawio_text, encoding="utf-8")
    validate_outputs(svg_text, drawio_text)
    print("[write]", SVG_PATH.relative_to(ROOT), DRAWIO_PATH.relative_to(ROOT))
    if "--png" in sys.argv:
        ok = render_png(svg_text)
        if ok:
            from PIL import Image
            with Image.open(PNG_PATH) as im:
                print("[png]", PNG_PATH.relative_to(ROOT), "ok", f"{im.size[0]}x{im.size[1]}")
        else:
            print("[png]", PNG_PATH.relative_to(ROOT), "FAILED")


if __name__ == "__main__":
    main()
