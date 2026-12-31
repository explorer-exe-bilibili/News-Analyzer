#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""观澜 GUANLAN 第17周 · PPT 简版 00 · 代码结构（一页看懂）。

输出：docs/flowcharts/simple/00-code-structure-simple.{drawio,svg,png}（1600×900）
5 个大区：frontend/ · server/ · data/prompts/ · docs/deploy/demo/tools · dataPath/
详细版仍保留在 docs/flowcharts/00-code-structure.*，本脚本不读写详细版。

用法：python docs/flowcharts/_src/code_structure_simple.py [--no-render]
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / 'docs' / 'flowcharts' / 'simple'
PREFIX = '00-code-structure-simple'
W, H = 1600, 900

BG = '#F4F0E7'
CARD = '#FFFDF8'
INK = '#101C2C'
BODY = '#1D2836'
MUTED = '#756E61'
RULE = '#D5CBB8'
TEAL = '#1F6F6B'
TEAL_BG = '#E3EFEB'
GOLD = '#B1873F'
GOLD_BG = '#F6ECD8'
BLUE = '#436B8E'
BLUE_BG = '#E7EDF5'
NEUTRAL = '#756E61'
NEUTRAL_BG = '#EFEADD'

SANS = "Microsoft YaHei, Segoe UI, sans-serif"
MONO = "Consolas, 'Cascadia Code', 'Microsoft YaHei', monospace"
SANS_DRAWIO = 'Microsoft YaHei'
MONO_DRAWIO = 'Consolas'
SVG_NS = 'http://www.w3.org/2000/svg'
XML_NS = 'http://www.w3.org/XML/1998/namespace'


def fmt(value: float) -> str:
    text = f'{float(value):.2f}'.rstrip('0').rstrip('.')
    return text if text not in ('-0', '') else '0'


def is_wide(ch: str) -> bool:
    code = ord(ch)
    return (
        0x2E80 <= code <= 0x9FFF or 0xF900 <= code <= 0xFAFF
        or 0xFF00 <= code <= 0xFFEF or 0x3000 <= code <= 0x303F
        or code in (0x2190, 0x2192, 0x2194, 0x21C4, 0x21C6, 0x2713, 0x2714)
    )


def est_width(text: str, size: float, bold: bool = False, family: str = 'sans') -> float:
    total = 0.0
    for ch in text:
        if is_wide(ch):
            total += 1.0
        elif family == 'mono':
            total += 0.55
        elif ch == ' ':
            total += 0.30
        elif ch in "ilI.,:;'|![]()":
            total += 0.34
        elif ch in 'mwMW@#%&':
            total += 0.86
        elif ch.isupper():
            total += 0.68
        elif ch.isdigit():
            total += 0.57
        elif ch in '-+_=/<>~·':
            total += 0.50
        else:
            total += 0.55
    return total * size * (1.04 if bold else 1.0)


class Scene:
    def __init__(self) -> None:
        self.shapes: list[dict] = []
        self.texts: list[dict] = []
        self.edges: list[dict] = []
        self._shape_seq = 0
        self._text_seq = 0

    def rect(self, x, y, w, h, fill, stroke='none', sw=0.0, rx=0.0, dash=None, id=None, tag=None):
        self._shape_seq += 1
        cell = {
            'id': id or f'sh-{self._shape_seq:03d}',
            'x': float(x), 'y': float(y), 'w': float(w), 'h': float(h),
            'fill': fill, 'stroke': stroke, 'sw': float(sw), 'rx': float(rx),
            'dash': dash, 'tag': tag,
        }
        self.shapes.append(cell)
        return cell

    def text(self, x, y, w, h, text, size=16.0, color=BODY, bold=False,
             family='sans', align='left', id=None):
        self._text_seq += 1
        cell = {
            'id': id or f'tx-{self._text_seq:03d}',
            'x': float(x), 'y': float(y), 'w': float(w), 'h': float(h),
            'text': str(text), 'size': float(size), 'color': color,
            'bold': bool(bold), 'family': family, 'align': align,
        }
        self.texts.append(cell)
        return cell

    def edge(self, id, source, target, x1, y1, x2, y2, color, sw=2.0,
             dash=None, end_arrow=True, start_arrow=False, tag=None):
        cell = {
            'id': id, 'source': source, 'target': target,
            'x1': float(x1), 'y1': float(y1), 'x2': float(x2), 'y2': float(y2),
            'color': color, 'sw': float(sw), 'dash': dash,
            'end_arrow': bool(end_arrow), 'start_arrow': bool(start_arrow), 'tag': tag,
        }
        self.edges.append(cell)
        return cell


def add_tag(scene, x, y, label, fg, bg, size=13.0, height=26.0):
    width = round(est_width(label, size, True, 'sans') + 28, 1)
    scene.rect(x, y, width, height, bg, rx=height / 2)
    scene.text(x, y, width, height, label, size=size, color=fg, bold=True, align='center')
    return width


def add_card_header(scene, x, y, w, accent, accent_bg, tag_label, title, subtitle, compact=False):
    if compact:
        tag_y, title_y, sub_y, div_y, item_top = y + 16, y + 48, y + 84, y + 118, y + 136
    else:
        tag_y, title_y, sub_y, div_y, item_top = y + 20, y + 54, y + 92, y + 128, y + 146
    add_tag(scene, x + 22, tag_y, tag_label, accent, accent_bg, size=13.0, height=26.0)
    scene.text(x + 22, title_y, w - 44, 34, title, size=24, color=INK, bold=True, family='mono')
    scene.text(x + 22, sub_y, w - 44, 24, subtitle, size=15.5, color=MUTED)
    scene.rect(x + 22, div_y, w - 44, 1, RULE)
    return item_top


def add_item(scene, text_x, row_top, row_h, main, code, accent, bullet_x=None,
             main_size=16.0, code_size=14.0):
    if bullet_x is not None:
        scene.rect(bullet_x, row_top + (row_h - 18) / 2, 5, 18, accent, rx=2.5)
    main_w = est_width(main, main_size) + 2
    scene.text(text_x, row_top, main_w, row_h, main, size=main_size, color=BODY)
    if code:
        code_x = text_x + est_width(main, main_size) + 10
        code_w = est_width(code, code_size, False, 'mono') + 2
        code_top = row_top
        scene.text(code_x, code_top, code_w, row_h, code, size=code_size, color=MUTED,
                   family='mono')
        return code_x + code_w
    return text_x + main_w


def build_scene() -> Scene:
    s = Scene()
    s.rect(0, 0, W, H, BG, id='bg', tag='background')

    # ---------- 顶部 ----------
    s.text(64, 30, 900, 18, 'GUANLAN · CODE MAP / 代码组织简版', size=12,
           color=TEAL, bold=True)
    s.text(64, 54, 1150, 52, '观澜代码结构 · 一页看懂', size=36, color=INK, bold=True)
    s.text(64, 108, 1250, 24,
           '前端负责页面与交互，后端单进程管接口、事件与 AI；提示词外置，运行数据独立于源码。',
           size=16, color=MUTED)
    s.rect(1296, 44, 240, 34, CARD, RULE, 1.5, rx=17)
    s.text(1296, 44, 240, 34, '第17周 · 系统分析', size=13, color=INK, bold=True,
           align='center')

    ROW1_Y, ROW1_H = 152, 340
    ROW2_Y, ROW2_H = 528, 294

    # ===== 1. frontend/ ===== (x=64..384)
    fx, fw = 64, 320
    s.rect(fx, ROW1_Y, fw, ROW1_H, CARD, RULE, 1.5, rx=20, id='card-frontend')
    fy = add_card_header(s, fx, ROW1_Y, fw, BLUE, BLUE_BG, '前端 · 纯静态', 'frontend/',
                         '原生 JS · 无框架 · 无构建')
    frontend_items = [
        ('页面骨架', 'index.html'),
        ('路由与渲染', 'app.js'),
        ('请求、轮询与上传', 'api.js'),
        ('手写 SVG 图表', 'charts.js'),
    ]
    for idx, (main, code) in enumerate(frontend_items):
        add_item(s, fx + 40, fy + idx * 35, 35, main, code, BLUE, bullet_x=fx + 24)
    # 前端底部提示：同域调用
    s.rect(fx + 22, 448, fw - 44, 32, BLUE_BG, rx=9)
    s.text(fx + 30, 448, fw - 60, 32, '同域 /api/* · API_BASE 可留空', size=15,
           color=BODY, align='center')

    # ===== 2. server/ ===== (x=444..1064)
    sx, sw = 444, 620
    s.rect(sx, ROW1_Y, sw, ROW1_H, CARD, RULE, 1.5, rx=20, id='card-server')
    sy = add_card_header(s, sx, ROW1_Y, sw, TEAL, TEAL_BG, '后端 · C++23 单进程', 'server/',
                         'C++23 · CMake + vcpkg · 同端口托管前端与 /api/*')
    server_items = [
        ('启动与接口装配', 'main.cpp'),
        ('接口与事件归并', 'api/ · event/'),
        ('页面数据聚合', 'builder/ · reportService'),
        ('评论分析与 AI', 'analysis/ · ai/'),
        ('配置、工具与构建', 'core/ · util/ · CMake + vcpkg'),
    ]
    for idx, (main, code) in enumerate(server_items):
        add_item(s, sx + 40, sy + idx * 35, 35, main, code, TEAL, bullet_x=sx + 24)

    # ===== 3. data/prompts/ ===== (x=1090..1536)
    px, pw = 1090, 446
    s.rect(px, ROW1_Y, pw, ROW1_H, CARD, RULE, 1.5, rx=20, id='card-prompts')
    py = add_card_header(s, px, ROW1_Y, pw, GOLD, GOLD_BG, 'AI · 提示词外置',
                         'data/prompts/', '仓库里的默认可编辑模板')
    prompt_items = [
        ('评论分析', 'comment_*.md'),
        ('事件研判', 'event_ai_*.md'),
        ('舆情简报', 'report_*.md'),
        ('部署到运行目录，改完即生效', ''),
    ]
    for idx, (main, code) in enumerate(prompt_items):
        add_item(s, px + 40, py + idx * 35, 35, main, code, GOLD, bullet_x=px + 24)
    s.text(px + 22, 450, pw - 44, 22, '缺失或读坏 → 回退内置默认', size=15, color=MUTED)

    # ===== 4. docs/ · deploy/ · demo/ · tools/ ===== (x=64..584)
    dx, dw = 64, 520
    s.rect(dx, ROW2_Y, dw, ROW2_H, CARD, RULE, 1.5, rx=20, id='card-docs')
    dy = add_card_header(s, dx, ROW2_Y, dw, INK, NEUTRAL_BG, '文档 · 部署 · 样本 · 工具',
                         'docs/ · deploy/ · demo/ · tools/', '开发、部署与交付的配套资源',
                         compact=True)
    docs_items = [
        ('接口契约与架构文档', 'docs/'),
        ('Windows / Linux / 宝塔部署', 'deploy/'),
        ('真实评论 CSV 样本', 'demo/comments/'),
        ('报告构建辅助脚本', 'tools/'),
    ]
    for idx, (main, code) in enumerate(docs_items):
        add_item(s, dx + 40, dy + idx * 35, 35, main, code, INK, bullet_x=dx + 24)

    # ===== 5. dataPath/（运行时数据，仓库外）===== (x=608..1536)
    rx, rw = 608, 928
    s.rect(rx, ROW2_Y, rw, ROW2_H, CARD, NEUTRAL, 1.5, rx=20, dash='7 5', id='card-runtime')
    add_tag(s, rx + 22, ROW2_Y + 16, '运行数据 · 不在源码内', NEUTRAL, NEUTRAL_BG,
            size=13.0, height=26.0)
    s.text(rx + 22, ROW2_Y + 48, est_width('dataPath/', 24, True, 'mono') + 2, 34,
           'dataPath/', size=24, color=INK, bold=True, family='mono')
    s.text(rx + rw - 22 - 520, ROW2_Y + 50, 520, 28,
           '启动时自动创建 · 部署后与 frontend/ 同级', size=15.5, color=MUTED,
           align='right')
    s.rect(rx + 22, ROW2_Y + 118, rw - 44, 1, RULE)

    chips = [
        ('热榜与事件', 'hotnews.json · events.json', NEUTRAL, NEUTRAL_BG),
        ('评论数据', 'corpus/ · commentInsights.json', BLUE, BLUE_BG),
        ('简报与研判', 'reports.json · ai/eventInsights.json', GOLD, GOLD_BG),
        ('提示词与配置', 'prompts/ · config.json · logs/', TEAL, TEAL_BG),
    ]
    chip_w, chip_h, gap_x, gap_y = 436, 62, 16, 14
    chip_y0 = ROW2_Y + 136
    for idx, (main, code, accent, tint) in enumerate(chips):
        col, row = idx % 2, idx // 2
        cx = rx + 22 + col * (chip_w + gap_x)
        cy = chip_y0 + row * (chip_h + gap_y)
        s.rect(cx, cy, chip_w, chip_h, tint, RULE, 0.8, rx=11)
        s.rect(cx + 14, cy + (chip_h - 24) / 2, 5, 24, accent, rx=2.5)
        add_item(s, cx + 30, cy, chip_h, main, code, accent, main_size=16.0, code_size=14.0)

    # ---------- 关系连线 ----------
    # 前端 -> 后端：同域 /api/*
    s.edge('edge-api', 'card-frontend', 'card-server', 386, 306, 442, 306,
           BLUE, sw=2.0, tag='frontend -> server /api/*')
    s.text(384, 278, 60, 20, '/api/*', size=14, color=BLUE, bold=True, family='mono',
           align='center')
    # 后端 -> dataPath：启动加载 / 运行期读写
    s.edge('edge-data', 'card-server', 'card-runtime', 754, 494, 754, 526,
           NEUTRAL, sw=2.0, tag='server -> dataPath')
    s.text(770, 500, est_width('读写运行数据', 14) + 2, 20, '读写运行数据', size=14,
           color=MUTED)
    # 仓库提示词模板 -> dataPath/prompts：部署时复制（虚线）
    s.edge('edge-prompts', 'card-prompts', 'card-runtime', 1313, 494, 1313, 526,
           GOLD, sw=2.0, dash='6 4', tag='prompts templates -> runtime prompts')
    s.text(1329, 500, est_width('部署时复制', 14) + 2, 20, '部署时复制', size=14,
           color=MUTED)

    # ---------- 页脚 ----------
    s.rect(64, 846, 1472, 1, RULE)
    s.text(64, 858, 760, 18,
           '观澜 GUANLAN · 2026-12 · 可编辑矢量图（draw.io / SVG）', size=12, color=MUTED)
    s.text(1036, 858, 500, 18, '图 00 简版 · 代码目录结构 · 00 / 06', size=12, color=MUTED,
           align='right')
    return s


# ---------------------------------------------------------------------------
# SVG
# ---------------------------------------------------------------------------

def svg_rect(parent, shape):
    attrs = {
        'id': shape['id'], 'x': fmt(shape['x']), 'y': fmt(shape['y']),
        'width': fmt(shape['w']), 'height': fmt(shape['h']), 'fill': shape['fill'],
    }
    if shape['rx'] > 0:
        attrs['rx'] = fmt(shape['rx'])
        attrs['ry'] = fmt(shape['rx'])
    if shape['stroke'] and shape['stroke'] != 'none':
        attrs['stroke'] = shape['stroke']
        attrs['stroke-width'] = fmt(shape['sw'])
    else:
        attrs['stroke'] = 'none'
    if shape['dash']:
        attrs['stroke-dasharray'] = shape['dash']
    ET.SubElement(parent, f'{{{SVG_NS}}}rect', attrs)


def svg_edge(parent, edge):
    x1, y1, x2, y2 = edge['x1'], edge['y1'], edge['x2'], edge['y2']
    dx, dy = x2 - x1, y2 - y1
    length = (dx * dx + dy * dy) ** 0.5
    ux, uy = dx / length, dy / length
    arrow_len, arrow_half = 10.0, 4.6
    line_start = (x1 + ux * arrow_len, y1 + uy * arrow_len) if edge['start_arrow'] else (x1, y1)
    line_end = (x2 - ux * arrow_len, y2 - uy * arrow_len) if edge['end_arrow'] else (x2, y2)
    line_attrs = {
        'd': f'M {fmt(line_start[0])} {fmt(line_start[1])} L {fmt(line_end[0])} {fmt(line_end[1])}',
        'fill': 'none', 'stroke': edge['color'], 'stroke-width': fmt(edge['sw']),
        'stroke-linecap': 'butt',
    }
    if edge['dash']:
        line_attrs['stroke-dasharray'] = edge['dash']
    ET.SubElement(parent, f'{{{SVG_NS}}}path', line_attrs)
    if edge['end_arrow']:
        bx, by = x2 - ux * arrow_len, y2 - uy * arrow_len
        px, py = -uy * arrow_half, ux * arrow_half
        ET.SubElement(parent, f'{{{SVG_NS}}}path', {
            'd': (f'M {fmt(x2)} {fmt(y2)} L {fmt(bx + px)} {fmt(by + py)} '
                  f'L {fmt(bx - px)} {fmt(by - py)} Z'),
            'fill': edge['color'], 'stroke': 'none',
        })
    if edge['start_arrow']:
        bx, by = x1 + ux * arrow_len, y1 + uy * arrow_len
        px, py = -uy * arrow_half, ux * arrow_half
        ET.SubElement(parent, f'{{{SVG_NS}}}path', {
            'd': (f'M {fmt(x1)} {fmt(y1)} L {fmt(bx + px)} {fmt(by + py)} '
                  f'L {fmt(bx - px)} {fmt(by - py)} Z'),
            'fill': edge['color'], 'stroke': 'none',
        })


def svg_text(parent, item):
    align = item['align']
    x = item['x']
    if align == 'center':
        x += item['w'] / 2
    elif align == 'right':
        x += item['w']
    baseline = item['y'] + item['h'] / 2 + item['size'] * 0.36
    attrs = {
        'id': item['id'], 'x': fmt(x), 'y': fmt(baseline),
        'font-family': SANS if item['family'] == 'sans' else MONO,
        'font-size': fmt(item['size']),
        'font-weight': '700' if item['bold'] else '400',
        'fill': item['color'],
        'text-anchor': {'left': 'start', 'center': 'middle', 'right': 'end'}[align],
        f'{{{XML_NS}}}space': 'preserve',
    }
    node = ET.SubElement(parent, f'{{{SVG_NS}}}text', attrs)
    node.text = item['text']


def render_svg(scene: Scene, path: Path) -> None:
    ET.register_namespace('', SVG_NS)
    root = ET.Element(f'{{{SVG_NS}}}svg', {
        'width': str(W), 'height': str(H), 'viewBox': f'0 0 {W} {H}',
        'role': 'img', 'aria-labelledby': 'guanlan-simple-title guanlan-simple-desc',
    })
    title = ET.SubElement(root, f'{{{SVG_NS}}}title', {'id': 'guanlan-simple-title'})
    title.text = '观澜代码结构 · 一页看懂（PPT 简版）'
    desc = ET.SubElement(root, f'{{{SVG_NS}}}desc', {'id': 'guanlan-simple-desc'})
    desc.text = '观澜 GUANLAN 第17周 PPT 简版代码结构图：frontend、server、data/prompts、docs/deploy/demo/tools 与仓库外的 dataPath。'
    shapes = ET.SubElement(root, f'{{{SVG_NS}}}g', {'id': 'shapes'})
    for shape in scene.shapes:
        svg_rect(shapes, shape)
    edges = ET.SubElement(root, f'{{{SVG_NS}}}g', {'id': 'edges'})
    for edge in scene.edges:
        svg_edge(edges, edge)
    texts = ET.SubElement(root, f'{{{SVG_NS}}}g', {'id': 'texts'})
    for item in scene.texts:
        svg_text(texts, item)
    ET.indent(root, space='  ')
    ET.ElementTree(root).write(path, encoding='utf-8', xml_declaration=True)


# ---------------------------------------------------------------------------
# draw.io
# ---------------------------------------------------------------------------

def shape_style(shape):
    parts = ['rounded=1' if shape['rx'] > 0 else 'rounded=0']
    if shape['rx'] > 0:
        parts += ['absoluteArcSize=1', f"arcSize={fmt(shape['rx'])}"]
    parts += ['whiteSpace=wrap', 'html=0', f"fillColor={shape['fill']}",
              f"strokeColor={shape['stroke']}"]
    if shape['stroke'] and shape['stroke'] != 'none':
        parts.append(f"strokeWidth={fmt(shape['sw'])}")
    if shape['dash']:
        parts += ['dashed=1', f"dashPattern={shape['dash']}", 'fixDash=1']
    return ';'.join(parts) + ';'


def text_style(item):
    family = SANS_DRAWIO if item['family'] == 'sans' else MONO_DRAWIO
    parts = [
        'text', 'html=0', 'strokeColor=none', 'fillColor=none',
        f"align={item['align']}", 'verticalAlign=middle', 'whiteSpace=nowrap',
        'rounded=0', f'fontFamily={family}', f"fontSize={fmt(item['size'])}",
        f"fontColor={item['color']}", f"fontStyle={1 if item['bold'] else 0}",
        'spacing=0',
    ]
    return ';'.join(parts) + ';'


def rounded_anchor(value):
    return round(max(0.0, min(1.0, value)), 6)


def render_drawio(scene: Scene, path: Path) -> None:
    scene_by_id = {shape['id']: shape for shape in scene.shapes}
    mxfile = ET.Element('mxfile', {
        'host': 'app.diagrams.net', 'type': 'device',
        'modified': time.strftime('%Y-%m-%dT%H:%M:%S.000Z', time.gmtime()),
        'agent': 'guanlan-code-structure-simple-generator', 'version': '24.0.0',
    })
    diagram = ET.SubElement(mxfile, 'diagram', {
        'id': 'guanlan-simple-00-code-structure', 'name': PREFIX,
    })
    model = ET.SubElement(diagram, 'mxGraphModel', {
        'dx': '1600', 'dy': '900', 'grid': '0', 'gridSize': '10', 'guides': '1',
        'tooltips': '1', 'connect': '1', 'arrows': '1', 'fold': '1', 'page': '1',
        'pageScale': '1', 'pageWidth': '1600', 'pageHeight': '900', 'math': '0',
        'shadow': '0', 'background': BG,
    })
    root = ET.SubElement(model, 'root')
    ET.SubElement(root, 'mxCell', {'id': '0'})
    ET.SubElement(root, 'mxCell', {'id': '1', 'parent': '0'})
    for shape in scene.shapes:
        cell = ET.SubElement(root, 'mxCell', {
            'id': shape['id'], 'value': '', 'style': shape_style(shape),
            'vertex': '1', 'parent': '1',
        })
        ET.SubElement(cell, 'mxGeometry', {
            'x': fmt(shape['x']), 'y': fmt(shape['y']),
            'width': fmt(shape['w']), 'height': fmt(shape['h']), 'as': 'geometry',
        })
    for edge in scene.edges:
        source = scene_by_id[edge['source']]
        target = scene_by_id[edge['target']]
        exit_x = rounded_anchor((edge['x1'] - source['x']) / source['w'])
        exit_y = rounded_anchor((edge['y1'] - source['y']) / source['h'])
        entry_x = rounded_anchor((edge['x2'] - target['x']) / target['w'])
        entry_y = rounded_anchor((edge['y2'] - target['y']) / target['h'])
        style = ';'.join([
            'edgeStyle=none', 'rounded=0', 'html=0', f"strokeColor={edge['color']}",
            f"strokeWidth={fmt(edge['sw'])}",
            f"endArrow={'block' if edge['end_arrow'] else 'none'}", 'endFill=1',
            f"startArrow={'block' if edge['start_arrow'] else 'none'}", 'endSize=10',
            f'exitX={exit_x}', f'exitY={exit_y}', f'entryX={entry_x}', f'entryY={entry_y}',
        ])
        if edge['dash']:
            style += f";dashed=1;dashPattern={edge['dash']};";
        else:
            style += ';'
        cell = ET.SubElement(root, 'mxCell', {
            'id': edge['id'], 'value': '', 'style': style, 'edge': '1',
            'parent': '1', 'source': edge['source'], 'target': edge['target'],
        })
        ET.SubElement(cell, 'mxGeometry', {'relative': '1', 'as': 'geometry'})
    for item in scene.texts:
        cell = ET.SubElement(root, 'mxCell', {
            'id': item['id'], 'value': item['text'], 'style': text_style(item),
            'vertex': '1', 'parent': '1',
        })
        ET.SubElement(cell, 'mxGeometry', {
            'x': fmt(item['x']), 'y': fmt(item['y']),
            'width': fmt(item['w']), 'height': fmt(item['h']), 'as': 'geometry',
        })
    ET.indent(mxfile, space='  ')
    ET.ElementTree(mxfile).write(path, encoding='utf-8', xml_declaration=True)


# ---------------------------------------------------------------------------
# 校验
# ---------------------------------------------------------------------------

def validate_scene(scene: Scene) -> list[str]:
    errors: list[str] = []
    ids = [shape['id'] for shape in scene.shapes] + [item['id'] for item in scene.texts] + [edge['id'] for edge in scene.edges]
    if len(ids) != len(set(ids)):
        errors.append('duplicate ids in scene')
    shape_ids = {shape['id'] for shape in scene.shapes}
    for edge in scene.edges:
        if edge['source'] not in shape_ids or edge['target'] not in shape_ids:
            errors.append(f"edge {edge['id']} has missing source/target")
    for item in scene.texts:
        if item['size'] < 11:
            errors.append(f"{item['id']} font-size {item['size']} < 11")
        width = est_width(item['text'], item['size'], item['bold'], item['family'])
        if width > item['w'] + 0.5:
            errors.append(f"{item['id']} overflow: need {width:.1f}px > {item['w']:.1f}px: {item['text']!r}")
        if item['x'] < 0 or item['y'] < 0 or item['x'] + item['w'] > W + 0.01 or item['y'] + item['h'] > H + 0.01:
            errors.append(f"{item['id']} outside canvas")
        if 130 <= item['y'] < 840:
            if item['x'] < 64 - 0.01 or item['x'] + item['w'] > 1536 + 0.01 or item['y'] + item['h'] > 835 + 0.01:
                errors.append(f"{item['id']} outside body bounds: {item['text']!r}")
    for i, a in enumerate(scene.texts):
        for b in scene.texts[i + 1:]:
            ix = min(a['x'] + a['w'], b['x'] + b['w']) - max(a['x'], b['x'])
            iy = min(a['y'] + a['h'], b['y'] + b['h']) - max(a['y'], b['y'])
            if ix > 0.5 and iy > 0.5:
                errors.append(f"text overlap: {a['id']} {a['text']!r} vs {b['id']} {b['text']!r}")
    for shape in scene.shapes:
        if shape['x'] < 0 or shape['y'] < 0 or shape['x'] + shape['w'] > W + 0.01 or shape['y'] + shape['h'] > H + 0.01:
            errors.append(f"{shape['id']} shape outside canvas")
    return errors


def validate_files(scene: Scene, svg_path: Path, drawio_path: Path) -> list[str]:
    errors: list[str] = []
    svg_root = ET.parse(svg_path).getroot()
    if svg_root.get('viewBox') != f'0 0 {W} {H}':
        errors.append(f"SVG viewBox is {svg_root.get('viewBox')!r}")
    for node in svg_root.iter():
        local = node.tag.split('}')[-1]
        if local in ('image', 'foreignObject'):
            errors.append(f'SVG contains disallowed element <{local}>')
    svg_texts = [node for node in svg_root.iter() if node.tag.split('}')[-1] == 'text']
    if len(svg_texts) != len(scene.texts):
        errors.append(f'SVG text count {len(svg_texts)} != scene {len(scene.texts)}')
    for node in svg_texts:
        if float(node.get('font-size')) < 11:
            errors.append(f"SVG text {node.get('id')} font-size < 11")
    mxfile = ET.parse(drawio_path).getroot()
    if mxfile.tag != 'mxfile':
        errors.append('drawio root is not mxfile')
    cells = [node for node in mxfile.iter('mxCell')]
    cell_by_id = {node.get('id'): node for node in cells}
    vertex_count = sum(1 for node in cells if node.get('vertex') == '1')
    edge_cells = [node for node in cells if node.get('edge') == '1']
    if vertex_count != len(scene.shapes) + len(scene.texts):
        errors.append(f'drawio vertex count {vertex_count} != scene {len(scene.shapes) + len(scene.texts)}')
    if len(edge_cells) != len(scene.edges):
        errors.append(f'drawio edge count {len(edge_cells)} != scene {len(scene.edges)}')
    for cell in edge_cells:
        for attr in ('source', 'target'):
            ref = cell.get(attr)
            if not ref or ref not in cell_by_id or cell_by_id[ref].get('vertex') != '1':
                errors.append(f"drawio edge {cell.get('id')} invalid {attr}={ref!r}")
    for node in cells:
        style = node.get('style') or ''
        if node.get('vertex') == '1' and 'text;' in style:
            marker = 'fontSize='
            if marker in style:
                raw = style.split(marker, 1)[1].split(';', 1)[0]
                if float(raw) < 11:
                    errors.append(f"drawio text {node.get('id')} font-size {raw} < 11")
    return errors


def png_size(path: Path):
    data = path.read_bytes()[:24]
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        return None
    return int.from_bytes(data[16:20], 'big'), int.from_bytes(data[20:24], 'big')


def render_png(svg_path: Path, png_path: Path) -> bool:
    edge = Path(r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')
    if not edge.exists():
        print('[png] Edge executable not found; PNG skipped')
        return False
    with tempfile.TemporaryDirectory(prefix='guanlan-edge-') as profile:
        cmd = [
            str(edge), '--headless=new', '--disable-gpu', '--hide-scrollbars',
            '--no-first-run', '--no-default-browser-check', '--disable-extensions',
            f'--user-data-dir={profile}', '--force-device-scale-factor=1',
            f'--window-size={W},{H}', f'--screenshot={png_path}',
            svg_path.resolve().as_uri(),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                              errors='replace', timeout=180)
    if not png_path.exists():
        print('[png] screenshot not created')
        print(proc.stdout[-2000:])
        print(proc.stderr[-2000:])
        return False
    size = png_size(png_path)
    print(f'[png] {png_path.name}: {size[0]}x{size[1]} (Edge exit {proc.returncode})')
    return size == (W, H)


def main() -> int:
    parser = argparse.ArgumentParser(description='生成观澜第17周 PPT 简版 00-code-structure-simple')
    parser.add_argument('--no-render', action='store_true', help='只生成 SVG / drawio，不调用 Edge 截图')
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    scene = build_scene()
    svg_path = OUT_DIR / f'{PREFIX}.svg'
    drawio_path = OUT_DIR / f'{PREFIX}.drawio'
    png_path = OUT_DIR / f'{PREFIX}.png'
    render_svg(scene, svg_path)
    render_drawio(scene, drawio_path)

    errors = validate_scene(scene) + validate_files(scene, svg_path, drawio_path)
    print(f'[build] shapes={len(scene.shapes)} texts={len(scene.texts)} edges={len(scene.edges)}')
    if errors:
        print('[validation] FAILED:')
        for err in errors:
            print('  -', err)
        return 1
    print('[validation] scene + SVG + drawio checks: PASS')

    ok_png = True
    if args.no_render:
        print('[png] skipped by --no-render')
    else:
        ok_png = render_png(svg_path, png_path)
    print(f'[done] {svg_path}')
    print(f'[done] {drawio_path}')
    return 0 if ok_png else 2


if __name__ == '__main__':
    sys.exit(main())
