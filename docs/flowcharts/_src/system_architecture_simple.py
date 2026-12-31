#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""观澜 GUANLAN 第17周 · 系统总体架构 / 部署拓扑（PPT 简版一页）

生成 docs/flowcharts/simple/04-system-overview-simple.{svg,drawio}；
默认再用 Edge headless 截图并裁为 1600x900 PNG（--no-png 可跳过）。
详细版与完整事实：docs/flowcharts/05-system-architecture.* 与
docs/flowcharts/_notes/05-system-architecture.notes.md。

用法：python docs/flowcharts/_src/system_architecture_simple.py
"""
from __future__ import annotations

import html
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / 'docs' / 'flowcharts' / 'simple'
PREFIX = '04-system-overview-simple'

W, H = 1600, 900
BG = '#F4F0E7'
CARD = '#FFFDF8'
INK = '#101C2C'
BODY = '#1D2836'
MUTED = '#756E61'
LINE = '#D5CBB8'
TEAL = '#1F6F6B'
TEAL_L = '#E3EFEB'
GOLD = '#B1873F'
GOLD_L = '#F6ECD8'
BLUE = '#436B8E'
BLUE_L = '#E7EDF5'
VIOLET = '#76658D'
VIOLET_L = '#EEE9F4'
STORAGE_FILL = '#F1ECE1'
STORAGE_STROKE = '#8C8372'

SVG_CJK = "'Microsoft YaHei', 'Segoe UI', sans-serif"
SVG_MONO = "'Consolas', 'Cascadia Code', monospace"
DRAWIO_CJK = 'Microsoft YaHei'
DRAWIO_MONO = 'Consolas,monospace'

SHAPES: list[dict] = []
TEXTS: list[dict] = []
EDGES: list[dict] = []
OVERFLOWS: list[str] = []
_text_seq = 0
_font_cache: dict = {}


# ---------------------------------------------------------------- fonts / runs
def _font(mono: bool, bold: bool, size: float):
    key = (mono, bold, round(float(size), 2))
    if key in _font_cache:
        return _font_cache[key]
    try:
        from PIL import ImageFont
        if mono:
            path = 'C:/Windows/Fonts/consolab.ttf' if bold else 'C:/Windows/Fonts/consola.ttf'
        else:
            path = 'C:/Windows/Fonts/msyhbd.ttc' if bold else 'C:/Windows/Fonts/msyh.ttc'
        font = ImageFont.truetype(path, size)
    except Exception:
        font = None
    _font_cache[key] = font
    return font


def R(text: str, size: float | None = None, **kw) -> dict:
    d = {'text': text, 'mono': False, 'size': size, 'bold': False, 'color': None}
    d.update(kw)
    return d


def M(text: str, size: float | None = None, **kw) -> dict:
    d = {'text': text, 'mono': True, 'size': size, 'bold': False, 'color': None}
    d.update(kw)
    return d


def _run_size(r: dict, default_size: float) -> float:
    return float(r['size']) if r.get('size') else float(default_size)


def _run_weight(r: dict, default_weight: int) -> int:
    return 700 if (r.get('bold') or default_weight >= 600) else 400


def measure_runs(runs: list[dict], default_size: float, default_weight: int = 400) -> float:
    total = 0.0
    for r in runs:
        size = _run_size(r, default_size)
        bold = _run_weight(r, default_weight) == 700
        font = _font(r.get('mono', False), bold, size)
        if font is not None:
            total += font.getlength(r['text'])
        else:
            total += len(r['text']) * size * (0.6 if r.get('mono') else 0.95)
    return total


def add_shape(sid: str, x: float, y: float, w: float, h: float, fill: str, stroke: str,
              sw: float = 2.0, rx: float = 18, dash: bool = False, kind: str = 'card'):
    SHAPES.append({'id': sid, 'x': x, 'y': y, 'w': w, 'h': h, 'fill': fill,
                   'stroke': stroke, 'sw': sw, 'rx': rx, 'dash': dash, 'kind': kind})


def add_rule(sid: str, x: float, y: float, w: float, h: float = 1.0, fill: str = LINE):
    SHAPES.append({'id': sid, 'x': x, 'y': y, 'w': w, 'h': h, 'fill': fill,
                   'stroke': 'none', 'sw': 0, 'rx': 0, 'dash': False, 'kind': 'rule'})


def add_text(tid: str, x: float, y: float, runs: list[dict], size: float = 14,
             weight: int = 400, fill: str = BODY, anchor: str = 'start',
             max_width: float | None = None, ls: float = 0.0, cell_width: float | None = None):
    global _text_seq
    _text_seq += 1
    width = measure_runs(runs, size, weight) + (ls * max(0, len(''.join(r['text'] for r in runs)) - 1) if ls else 0.0)
    if max_width is not None and width > max_width + 0.75:
        OVERFLOWS.append(f'{tid}: width {width:.1f} > {max_width:.1f} :: ' + ''.join(r['text'] for r in runs))
    TEXTS.append({'id': tid, 'x': x, 'y': y, 'runs': runs, 'size': size, 'weight': weight,
                  'fill': fill, 'anchor': anchor, 'width': width, 'ls': ls,
                  'cell_width': cell_width, 'seq': _text_seq})


def rel(point: tuple[float, float], box: tuple[float, float, float, float]) -> tuple[float, float]:
    x, y, w, h = box
    return ((point[0] - x) / w, (point[1] - y) / h)


def add_edge(eid: str, src: str, dst: str, pts: list[tuple[float, float]],
             exit: tuple[float, float], entry: tuple[float, float],
             color: str = INK, width: float = 2.6, dash: bool = False):
    EDGES.append({'id': eid, 'src': src, 'dst': dst, 'pts': [(float(a), float(b)) for a, b in pts],
                  'exit': exit, 'entry': entry, 'color': color, 'width': width, 'dash': dash})


def edge_box(eid: str, src: str, sbox: tuple[float, float, float, float],
             dst: str, dbox: tuple[float, float, float, float], pts: list[tuple[float, float]],
             color: str = INK, width: float = 2.6):
    add_edge(eid, src, dst, pts, rel(pts[0], sbox), rel(pts[-1], dbox), color=color, width=width)


# ---------------------------------------------------------------- scene
BROWSER = (64, 290, 224, 330)
API = (336, 290, 300, 330)
SERVICES = (686, 180, 454, 552)
DATA = (1180, 180, 356, 265)
EXTERNAL = (1180, 463, 356, 269)

# header
add_text('tx_eyebrow', 64, 42, [R('GUANLAN · SYSTEM OVERVIEW · PPT SIMPLE', bold=True)],
         size=12.5, weight=700, fill=TEAL, ls=1.8, max_width=900)
add_text('tx_title', 64, 88, [R('系统总体架构：一页看懂')], size=38, weight=700,
         fill=INK, max_width=1180)
add_text('tx_desc', 64, 114, [
    R('浏览器经 HTTP API 访问单进程服务：查询同步返回，四类后台任务异步执行；数据在 '),
    M('dataPath/'), R('，模型与热榜在外部。'),
], size=15.5, fill=BODY, max_width=1220)
add_shape('pill_week', 1300, 32, 236, 38, INK, INK, sw=0.5, rx=19, kind='pill')
add_text('tx_pill_week', 1418, 56.5, [R('第17周 · 系统分析')], size=13.5, weight=700,
         fill=CARD, anchor='middle', max_width=212, cell_width=212)
add_shape('pill_simple', 1300, 80, 236, 34, TEAL_L, TEAL, sw=1.3, rx=17, kind='pill')
add_text('tx_pill_simple', 1418, 101.5, [R('PPT 简版 · 一页看懂')], size=12.5, weight=700,
         fill=TEAL, anchor='middle', max_width=212, cell_width=212)

# 1. browser
add_shape('card_browser', *BROWSER, BLUE_L, BLUE, sw=2.2, rx=20)
add_text('tx_browser_label', 90, 362, [R('FRONTEND', bold=True)], size=12.5, weight=700,
         fill=BLUE, ls=1.6, max_width=172)
add_text('tx_browser_title', 90, 402, [R('用户浏览器')], size=26, weight=700, fill=INK, max_width=172)
add_text('tx_browser_sub', 90, 427, [M('frontend/'), R(' 静态资源')], size=14.5, fill=MUTED, max_width=172)
add_rule('rule_browser', 90, 445, 172, 1, '#B7C6D6')
add_text('tx_browser_l1', 90, 492, [R('查看总览、事件与简报')], size=17, fill=BODY, max_width=172)
add_text('tx_browser_l2', 90, 538, [R('上传评论、触发生成')], size=17, fill=BODY, max_width=172)

# 2. HTTP API
add_shape('card_api', *API, TEAL_L, TEAL, sw=2.2, rx=20)
add_text('tx_api_label', 362, 362, [R('API · JSON', bold=True)], size=12.5, weight=700,
         fill=TEAL, ls=1.6, max_width=248)
add_text('tx_api_title', 362, 402, [R('HTTP API')], size=26, weight=700, fill=INK, max_width=248)
add_text('tx_api_sub', 362, 427, [M('httplib'), R(' · '), M(':8080'), R(' · 单进程')],
         size=14.5, fill=MUTED, max_width=248)
add_rule('rule_api', 362, 445, 248, 1, '#B7D2CE')
add_text('tx_api_l1', 362, 492, [R('同域托管前端与 '), M('/api/*')], size=17, fill=BODY, max_width=248)
add_text('tx_api_l2', 362, 538, [R('查询同步 · 后台任务异步')], size=17, fill=BODY, max_width=248)

# 3. background services
add_shape('card_services', *SERVICES, CARD, TEAL, sw=2.2, rx=20)
add_text('tx_services_label', 714, 216, [R('BACKGROUND', bold=True)], size=12.5, weight=700,
         fill=TEAL, ls=1.6, max_width=398)
add_text('tx_services_title', 714, 254, [R('后台任务与服务')], size=25, weight=700, fill=INK, max_width=398)
add_text('tx_services_sub', 714, 278, [R('单进程内 · 后台线程 / 队列')], size=14.5, fill=MUTED, max_width=398)
add_rule('rule_services', 714, 294, 398, 1, LINE)

ROW_X, ROW_W, ROW_H = 710, 406, 92
ROW_DEFS = [
    ('row_news', 312, TEAL_L, TEAL, '热榜采集', [R('刷新 6 平台热榜，归并成事件')],
     [R('整点 + 手动', bold=True)]),
    ('row_comments', 412, TEAL_L, TEAL, '评论分析', [M('4M'), R(' 全量评论 → 洞察')],
     [R('单 ', bold=True), M('worker', 12.5, bold=True)]),
    ('row_report', 512, GOLD_L, GOLD, 'AI 舆情简报', [R('异步生成，失败回退模板')],
     [R('异步 ', bold=True), M('job', 12.5, bold=True)]),
    ('row_eventai', 612, GOLD_L, GOLD, '事件 AI 研判',
     [M('15'), R(' 个 '), M('worker'), R(' 并发研判')], None),
]
for rid, ry, fill, stroke, title, body_runs, chip_runs in ROW_DEFS:
    add_shape(rid, ROW_X, ry, ROW_W, ROW_H, fill, stroke, sw=1.5, rx=14)
    add_text(f'tx_{rid}_title', ROW_X + 22, ry + 31, [R(title)], size=19, weight=700,
             fill=INK, max_width=ROW_W - 44)
    if chip_runs:
        chip_w = measure_runs(chip_runs, 13, 700) + 26
        chip_x = ROW_X + ROW_W - 18 - chip_w
        chip_y = ry + 32
        add_shape(f'chip_{rid}', chip_x, chip_y, chip_w, 28, CARD, stroke, sw=1.2, rx=14, kind='pill')
        add_text(f'tx_chip_{rid}', chip_x + chip_w / 2, chip_y + 18.5, chip_runs, size=13,
                 weight=700, fill=stroke, anchor='middle', max_width=chip_w - 14, cell_width=chip_w - 14)
        body_max = chip_x - 12 - (ROW_X + 22)
    else:
        body_max = ROW_W - 44
    add_text(f'tx_{rid}_body', ROW_X + 22, ry + 63, body_runs, size=16.5, fill=BODY, max_width=body_max)

# 4. data files (dataPath/)
add_shape('card_data', *DATA, STORAGE_FILL, STORAGE_STROKE, sw=2.0, rx=20, dash=True)
add_text('tx_data_label', 1206, 216, [R('STORAGE', bold=True)], size=12.5, weight=700,
         fill=STORAGE_STROKE, ls=1.6, max_width=304)
add_text('tx_data_title', 1206, 254, [R('数据文件 · dataPath/')], size=24, weight=700,
         fill=INK, max_width=304)
add_text('tx_data_sub', 1206, 278, [R('运行数据目录（仓库外，可重定向）')], size=14.5,
         fill=MUTED, max_width=304)
add_rule('rule_data', 1206, 294, 304, 1, LINE)
add_text('tx_data_l1', 1206, 336, [R('热榜快照 · 事件库 · 评论语料')], size=17, fill=BODY, max_width=304)
add_text('tx_data_l2', 1206, 376, [R('洞察 · 简报归档 · AI 研判缓存')], size=17, fill=BODY, max_width=304)

# 5. external models + hot list
add_shape('card_external', *EXTERNAL, VIOLET_L, VIOLET, sw=2.0, rx=20)
add_text('tx_external_label', 1206, 499, [R('EXTERNAL', bold=True)], size=12.5, weight=700,
         fill=VIOLET, ls=1.6, max_width=304)
add_text('tx_external_title', 1206, 537, [R('外部模型 / 热榜')], size=24, weight=700,
         fill=INK, max_width=304)
add_text('tx_external_sub', 1206, 561, [M('OpenCode'), R(' 推理 · '), M('news.orz.ai')],
         size=14.5, fill=MUTED, max_width=304)
add_rule('rule_external', 1206, 577, 304, 1, '#C9BFD9')
add_text('tx_external_l1', 1206, 617, [R('热榜：'), M('news.orz.ai'), R('（6 平台）')],
         size=17, fill=BODY, max_width=304)
add_text('tx_external_l2', 1206, 655, [R('模型：'), M('deepseek-v4.1-flash')],
         size=17, fill=BODY, max_width=304)
CHIP_RUNS = [R('评论模型 ', bold=True), M('subq-savant-1.4-free', 12.5, bold=True), R('（4M）', bold=True)]
CHIP_W = measure_runs(CHIP_RUNS, 13, 700) + 28
if CHIP_W > 304:
    OVERFLOWS.append(f'chip_comment_model: width {CHIP_W:.1f} > 304')
add_shape('chip_comment_model', 1206, 676, CHIP_W, 30, CARD, VIOLET, sw=1.2, rx=15, kind='pill')
add_text('tx_chip_comment_model', 1220, 696, CHIP_RUNS, size=13, weight=700, fill=VIOLET,
         max_width=CHIP_W - 24)

# arrows
edge_box('e_browser_api', 'card_browser', BROWSER, 'card_api', API,
         [(288, 455), (336, 455)], color=INK)
add_text('tx_lbl_https', 312, 444, [R('HTTPS', bold=True)], size=12.5, weight=700, fill=INK,
         anchor='middle', max_width=46, cell_width=46)
edge_box('e_api_services', 'card_api', API, 'card_services', SERVICES,
         [(636, 455), (686, 455)], color=INK)
add_text('tx_lbl_call_api', 661, 444, [R('调用', bold=True)], size=13.5, weight=700, fill=INK,
         anchor='middle', max_width=44, cell_width=44)
edge_box('e_services_data', 'card_services', SERVICES, 'card_data', DATA,
         [(1140, 312), (1180, 312)], color=STORAGE_STROKE, width=2.4)
add_text('tx_lbl_rw', 1160, 301, [R('读写', bold=True)], size=13.5, weight=700, fill=STORAGE_STROKE,
         anchor='middle', max_width=38, cell_width=38)
edge_box('e_services_external', 'card_services', SERVICES, 'card_external', EXTERNAL,
         [(1140, 598), (1180, 598)], color=VIOLET, width=2.4)
add_text('tx_lbl_call_ext', 1160, 587, [R('调用', bold=True)], size=13.5, weight=700, fill=VIOLET,
         anchor='middle', max_width=38, cell_width=38)

# bottom takeaway bar
add_shape('bar_summary', 64, 752, 1472, 66, INK, INK, sw=1.0, rx=16)
add_shape('bar_accent', 88, 769, 4, 32, GOLD, GOLD, sw=0.5, rx=2, kind='pill')
add_text('tx_bar_head', 108, 780, [R('查询同步 · 任务异步 · 失败可降级')], size=19, weight=700,
         fill=CARD, max_width=900)
add_text('tx_bar_sub', 108, 803, [R('同域单进程；模型不可用时，研判与简报回退规则或模板。')],
         size=14.5, fill='#D9D2C3', max_width=900)
add_text('tx_bar_right', 1512, 790, [R('浏览器 → API → 后台任务 → 数据 / 外部')],
         size=14.5, fill='#D9D2C3', anchor='end', max_width=520)

# footer
add_rule('rule_footer', 64, 844, 1472, 1, LINE)
add_text('tx_footer_left', 64, 865, [R('观澜 GUANLAN · 2026-12 · 可编辑矢量图（draw.io / SVG）')],
         size=12, fill=MUTED, max_width=900)
add_text('tx_footer_center', 800, 865, [R('系统总体架构 · 简版一页（详细版见图 05）')],
         size=12, fill=MUTED, anchor='middle', max_width=700, cell_width=700)
add_text('tx_footer_right', 1536, 865, [R('图 04 简版 · 04 / 06')], size=12, fill=MUTED,
         anchor='end', max_width=400)


# ---------------------------------------------------------------- SVG output
def build_svg() -> etree._Element:
    ns = 'http://www.w3.org/2000/svg'
    svg = etree.Element('svg', nsmap={None: ns}, width=str(W), height=str(H), viewBox=f'0 0 {W} {H}')
    svg.set('role', 'img')
    svg.set('aria-label', '观澜 GUANLAN 系统总体架构（PPT 简版一页）')
    title = etree.SubElement(svg, 'title')
    title.text = '系统总体架构：一页看懂'
    desc = etree.SubElement(svg, 'desc')
    desc.text = ('用户浏览器经 HTTP API（httplib :8080 单进程）访问后台服务：热榜采集、评论分析、AI 舆情简报、'
                 '事件 AI 研判四类后台任务，读写 dataPath/ 运行数据并调用 OpenCode 模型与 news.orz.ai 热榜。')
    defs = etree.SubElement(svg, 'defs')
    marker_colors = {'ink': INK, 'storage': STORAGE_STROKE, 'violet': VIOLET}
    for name, color in marker_colors.items():
        marker = etree.SubElement(defs, 'marker', id=f'arrow-{name}', viewBox='0 0 10 10',
                                  refX='9', refY='5', markerWidth='5.2', markerHeight='5.2',
                                  orient='auto-start-reverse', markerUnits='strokeWidth')
        etree.SubElement(marker, 'path', d='M0,0 L10,5 L0,10 Z', fill=color)
    etree.SubElement(svg, 'rect', x='0', y='0', width=str(W), height=str(H), fill=BG)
    g_shapes = etree.SubElement(svg, 'g', id='shapes')
    for s in SHAPES:
        attrs = {'x': f"{s['x']:g}", 'y': f"{s['y']:g}", 'width': f"{s['w']:g}", 'height': f"{s['h']:g}"}
        if s['kind'] == 'rule':
            attrs['fill'] = s['fill']
            etree.SubElement(g_shapes, 'rect', **attrs)
            continue
        attrs['rx'] = f"{s['rx']:g}"
        attrs['fill'] = s['fill']
        attrs['stroke'] = s['stroke']
        attrs['stroke-width'] = f"{s['sw']:g}"
        if s['dash']:
            attrs['stroke-dasharray'] = '7 5'
        etree.SubElement(g_shapes, 'rect', **attrs)
    g_edges = etree.SubElement(svg, 'g', id='edges', fill='none', stroke_linejoin='round', stroke_linecap='round')
    marker_names = {INK: 'ink', STORAGE_STROKE: 'storage', VIOLET: 'violet'}
    for e in EDGES:
        d = 'M ' + ' L '.join(f'{x:g},{y:g}' for x, y in e['pts'])
        attrs = {'d': d, 'stroke': e['color'], 'stroke-width': f"{e['width']:g}",
                 'data-edge': e['id'], 'marker-end': f"url(#arrow-{marker_names.get(e['color'], 'ink')})"}
        etree.SubElement(g_edges, 'path', **attrs)
    g_text = etree.SubElement(svg, 'g', id='labels')
    for t in TEXTS:
        attrs = {'x': f"{t['x']:g}", 'y': f"{t['y']:g}", 'font-family': SVG_CJK,
                 'font-size': f"{t['size']:g}", 'font-weight': str(t['weight']), 'fill': t['fill'],
                 'data-text': t['id']}
        if t['anchor'] != 'start':
            attrs['text-anchor'] = t['anchor']
        if t['ls']:
            attrs['letter-spacing'] = f"{t['ls']:g}"
        attrs['{http://www.w3.org/XML/1998/namespace}space'] = 'preserve'
        el = etree.SubElement(g_text, 'text', **attrs)
        for r in t['runs']:
            size = _run_size(r, t['size'])
            weight = _run_weight(r, t['weight'])
            color = r.get('color') or t['fill']
            sp = etree.SubElement(el, 'tspan',
                                  **{'font-family': SVG_MONO if r.get('mono') else SVG_CJK,
                                     'font-size': f'{size:g}', 'font-weight': str(weight), 'fill': color})
            sp.text = r['text']
    return svg


# ---------------------------------------------------------------- drawio output
def drawio_html(runs: list[dict], default_size: float, default_weight: int, default_fill: str) -> str:
    parts = []
    for r in runs:
        txt = html.escape(r['text'], quote=False)
        lead = len(txt) - len(txt.lstrip(' '))
        if lead:
            txt = '&nbsp;' * lead + txt[lead:]
        size = _run_size(r, default_size)
        weight = _run_weight(r, default_weight)
        color = r.get('color') or default_fill
        fam = DRAWIO_MONO if r.get('mono') else DRAWIO_CJK
        style = f'font-family:{fam};font-size:{size:g}px;color:{color};font-weight:{weight};'
        parts.append(f'<span style="{style}">{txt}</span>')
    return ''.join(parts)


def build_drawio() -> etree._Element:
    mxfile = etree.Element('mxfile', host='app.diagrams.net', modified='2026-12-31T00:00:00.000Z',
                           agent='GUANLAN 17w system_architecture_simple.py', version='24.7.17', type='device')
    diagram = etree.SubElement(mxfile, 'diagram', id=PREFIX, name='04 系统总体架构（PPT 简版一页）')
    model = etree.SubElement(diagram, 'mxGraphModel', dx='1600', dy='900', grid='0', gridSize='10',
                             guides='1', tooltips='1', connect='1', arrows='1', fold='1', page='1',
                             pageScale='1', pageWidth='1600', pageHeight='900', math='0', shadow='0')
    root = etree.SubElement(model, 'root')
    etree.SubElement(root, 'mxCell', id='0')
    etree.SubElement(root, 'mxCell', id='1', parent='0')
    for s in SHAPES:
        if s['kind'] == 'rule':
            style = f"rounded=0;html=1;fillColor={s['fill']};strokeColor=none;"
        else:
            style = (f"rounded=1;absoluteArcSize=1;arcSize={s['rx'] * 2:g};whiteSpace=wrap;html=1;"
                     f"fillColor={s['fill']};strokeColor={s['stroke']};strokeWidth={s['sw']:g};")
            if s['dash']:
                style += 'dashed=1;dashPattern=7 5;'
        cell = etree.SubElement(root, 'mxCell', id=s['id'], value='', style=style, vertex='1', parent='1')
        etree.SubElement(cell, 'mxGeometry', x=f"{s['x']:g}", y=f"{s['y']:g}",
                         width=f"{s['w']:g}", height=f"{s['h']:g}", **{'as': 'geometry'})
    for t in TEXTS:
        value = drawio_html(t['runs'], t['size'], t['weight'], t['fill'])
        cell_w = t['cell_width'] if t['cell_width'] else (t['width'] + 18)
        align = 'left'
        if t['anchor'] == 'start':
            gx = t['x']
        elif t['anchor'] == 'middle':
            gx = t['x'] - cell_w / 2
            align = 'center'
        else:
            gx = t['x'] - cell_w
            align = 'right'
        gy = t['y'] - t['size'] * 0.86
        cell_h = t['size'] * 1.45
        style = ('text;html=1;strokeColor=none;fillColor=none;align=' + align + ';verticalAlign=top;'
                 'whiteSpace=wrap;rounded=0;spacing=0;spacingTop=0;spacingBottom=0;spacingLeft=0;spacingRight=0;'
                 f'fontFamily={DRAWIO_CJK};fontSize={t["size"]:g};fontColor={t["fill"]};')
        cell = etree.SubElement(root, 'mxCell', id=t['id'], value=value, style=style, vertex='1', parent='1')
        etree.SubElement(cell, 'mxGeometry', x=f'{gx:.2f}', y=f'{gy:.2f}',
                         width=f'{cell_w:.2f}', height=f'{cell_h:.2f}', **{'as': 'geometry'})
    for e in EDGES:
        style = ('edgeStyle=none;rounded=0;html=1;'
                 f"strokeColor={e['color']};strokeWidth={e['width']:g};startArrow=none;"
                 'endArrow=block;endFill=1;endSize=7;')
        if e['dash']:
            style += 'dashed=1;dashPattern=7 5;'
        style += f'exitX={e["exit"][0]:.5f};exitY={e["exit"][1]:.5f};exitDx=0;exitDy=0;'
        style += f'entryX={e["entry"][0]:.5f};entryY={e["entry"][1]:.5f};entryDx=0;entryDy=0;'
        cell = etree.SubElement(root, 'mxCell', id=e['id'], value='', style=style, edge='1',
                                parent='1', source=e['src'], target=e['dst'])
        etree.SubElement(cell, 'mxGeometry', relative='1', **{'as': 'geometry'})
    return mxfile


# ---------------------------------------------------------------- validation
def validate(svg_path: Path, drawio_path: Path) -> dict:
    report: dict = {}
    svg_root = etree.parse(str(svg_path)).getroot()
    ns = {'s': 'http://www.w3.org/2000/svg'}
    report['svg_viewBox'] = svg_root.get('viewBox')
    report['svg_width'] = svg_root.get('width')
    report['svg_height'] = svg_root.get('height')
    report['svg_images'] = len(svg_root.findall('.//s:image', ns))
    report['svg_foreignObjects'] = len(svg_root.findall('.//s:foreignObject', ns))
    report['svg_scripts'] = len(svg_root.findall('.//s:script', ns))
    report['svg_rects'] = len(svg_root.findall('.//s:rect', ns))
    report['svg_paths'] = len(svg_root.findall('.//s:path', ns))
    report['svg_texts'] = len(svg_root.findall('.//s:text', ns))
    report['svg_tspans'] = len(svg_root.findall('.//s:tspan', ns))
    sizes = [float(el.get('font-size')) for el in svg_root.iter() if el.get('font-size')]
    report['svg_min_font_px'] = min(sizes) if sizes else None
    report['svg_markers'] = len(svg_root.findall('.//s:marker', ns))
    ids = {el.get('id') for el in svg_root.iter() if el.get('id')}
    report['svg_missing_markers'] = [me for el in svg_root.iter()
                                     if (me := el.get('marker-end')) and me.startswith('url(#') and me[5:-1] not in ids]
    raw = svg_path.read_bytes()
    report['svg_has_bitmap_ref'] = (b'data:image' in raw or b'base64' in raw or b'href=' in raw)
    out_of_canvas = []
    for t in TEXTS:
        if t['anchor'] == 'start':
            left, right = t['x'], t['x'] + t['width']
        elif t['anchor'] == 'middle':
            left, right = t['x'] - t['width'] / 2, t['x'] + t['width'] / 2
        else:
            left, right = t['x'] - t['width'], t['x']
        if left < 0 or right > W or t['y'] - t['size'] < 0 or t['y'] > H:
            out_of_canvas.append(f"{t['id']}: x={left:.1f}..{right:.1f}, y={t['y']:.1f}")
    report['text_out_of_canvas'] = out_of_canvas
    report['edge_out_of_canvas'] = [e['id'] for e in EDGES
                                    if any(x < 0 or x > W or y < 0 or y > H for x, y in e['pts'])]
    report['width_overflows'] = OVERFLOWS
    # shapes / texts inside the 1600x900 canvas and main cards within body bounds
    report['shape_out_of_canvas'] = [s['id'] for s in SHAPES
                                     if s['x'] < 0 or s['y'] < 0 or s['x'] + s['w'] > W or s['y'] + s['h'] > H]
    drawio_root = etree.parse(str(drawio_path)).getroot()
    report['drawio_root'] = drawio_root.tag
    cells = drawio_root.findall('.//mxCell')
    report['drawio_cells'] = len(cells)
    cell_ids = [c.get('id') for c in cells]
    report['drawio_duplicate_ids'] = sorted({i for i in cell_ids if cell_ids.count(i) > 1})
    id_set = set(cell_ids)
    shapes = [c for c in cells if c.get('vertex') == '1' and 'text;' not in (c.get('style') or '')]
    texts = [c for c in cells if c.get('vertex') == '1' and 'text;' in (c.get('style') or '')]
    edges = [c for c in cells if c.get('edge') == '1']
    report['drawio_shapes'] = len(shapes)
    report['drawio_texts'] = len(texts)
    report['drawio_edges'] = len(edges)
    dangling = []
    for e in edges:
        for end in ('source', 'target'):
            if not e.get(end) or e.get(end) not in id_set:
                dangling.append(f"{e.get('id')}.{end}={e.get(end)}")
    report['drawio_dangling_edges'] = dangling
    report['drawio_missing_geometry'] = [c.get('id') for c in cells
                                         if c.get('vertex') == '1' and c.find('mxGeometry') is None]
    return report


# ---------------------------------------------------------------- preview png
EDGE_CANDIDATES = [
    r'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    r'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
]


def render_png(svg_path: Path, png_path: Path) -> str:
    edge = next((p for p in EDGE_CANDIDATES if Path(p).exists()), None)
    if not edge:
        return 'Edge not found; skipped PNG'
    profile = tempfile.mkdtemp(prefix='guanlan-edge-simple-')
    uri = 'file:///' + str(svg_path.resolve()).replace('\\', '/')
    cmd = [edge, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--no-first-run',
           '--disable-extensions', '--disable-features=msEdgeFirstRunExperience',
           '--force-device-scale-factor=1', f'--user-data-dir={profile}',
           '--window-size=1600,1000', f'--screenshot={png_path}', uri]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=120)
        detail = f'edge rc={proc.returncode}'
    except Exception as exc:  # pragma: no cover
        return f'Edge failed: {exc}'
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    if not png_path.exists():
        return detail + '; no png produced; stderr=' + proc.stderr.decode('utf-8', 'ignore')[-400:]
    try:
        from PIL import Image
        with Image.open(png_path) as im:
            rgb = im.convert('RGB')
            if rgb.size != (W, H):
                rgb = rgb.crop((0, 0, W, H))
                detail += f'; cropped {im.size} -> {rgb.size}'
            else:
                detail += '; size 1600x900'
            rgb.save(png_path)
    except Exception as exc:
        detail += f'; PIL check failed: {exc}'
    return detail


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    svg_path = OUT_DIR / f'{PREFIX}.svg'
    drawio_path = OUT_DIR / f'{PREFIX}.drawio'
    png_path = OUT_DIR / f'{PREFIX}.png'
    svg_path.write_bytes(etree.tostring(build_svg(), xml_declaration=True, encoding='UTF-8'))
    drawio_path.write_bytes(etree.tostring(build_drawio(), xml_declaration=True, encoding='UTF-8', pretty_print=True))
    png_detail = 'skipped (--no-png)' if '--no-png' in sys.argv else render_png(svg_path, png_path)
    report = validate(svg_path, drawio_path)
    report['png'] = png_detail
    report['overflow_count'] = len(OVERFLOWS)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if OVERFLOWS:
        print('OVERFLOW WARNINGS:', file=sys.stderr)
        for item in OVERFLOWS:
            print('  ' + item, file=sys.stderr)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
