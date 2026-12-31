#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""观澜 GUANLAN 第17周矢量图 00 · 代码目录结构。

输出（均可由本脚本重建）：
  docs/flowcharts/00-code-structure.drawio  （合法 mxfile；形状/文字/连线独立 mxCell）
  docs/flowcharts/00-code-structure.svg     （viewBox 0 0 1600 900；纯矢量）
  docs/flowcharts/00-code-structure.png     （Edge headless 渲染，默认 1600x900）

用法：python docs/flowcharts/_src/code_structure.py [--no-render]
事实来源：仓库当前 HEAD 的真实目录与源码，核对记录见
docs/flowcharts/_notes/00-code-structure.notes.md。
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
OUT_DIR = ROOT / 'docs' / 'flowcharts'
PREFIX = '00-code-structure'

W, H = 1600, 900

# ---- 观澜设计系统（见 docs/flowcharts/README.md）----
BG = '#F4F0E7'
CARD = '#FFFDF8'
INK = '#101C2C'
BODY = '#1D2836'
MUTED = '#756E61'
RULE = '#D5CBB8'
ALT = '#F8F4EB'
TEAL = '#1F6F6B'
TEAL_BG = '#E3EFEB'
GOLD = '#B1873F'
GOLD_BG = '#F6ECD8'
BLUE = '#436B8E'
BLUE_BG = '#E7EDF5'
VIOLET = '#76658D'
VIOLET_BG = '#EEE9F4'
RED = '#B4452F'
RED_BG = '#F8E7DF'
GREEN = '#2F7D5D'
GREEN_BG = '#E4F0E9'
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
        0x2E80 <= code <= 0x9FFF
        or 0xF900 <= code <= 0xFAFF
        or 0xFF00 <= code <= 0xFFEF
        or 0x3000 <= code <= 0x303F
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

    def text(self, x, y, w, h, text, size=12.5, color=BODY, bold=False,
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
            'end_arrow': bool(end_arrow), 'start_arrow': bool(start_arrow),
            'tag': tag,
        }
        self.edges.append(cell)
        return cell


def tag_width(label: str, size=11.5) -> float:
    return round(est_width(label, size, True, 'sans') + 26, 1)


def add_tag(scene, x, y, label, fg, bg, size=11.5, height=22):
    width = tag_width(label, size)
    scene.rect(x, y, width, height, bg, rx=height / 2)
    scene.text(x, y, width, height, label, size=size, color=fg, bold=True, align='center')
    return width


def add_card(scene, cid, x, y, w, h, accent, accent_bg, tag_label, title, subtitle,
             title_size=22, compact=False):
    scene.rect(x, y, w, h, CARD, RULE, 1.5, rx=16, id=cid)
    if compact:
        tag_y, tag_h = y + 14, 20
        title_y, title_h = y + 36, 26
        sub_y, sub_h, sub_size = y + 65, 17, 12.5
        div_y, rows_y = y + 88, y + 96
    else:
        tag_y, tag_h = y + 16, 22
        title_y, title_h = y + 42, 28
        sub_y, sub_h, sub_size = y + 72, 18, 12.5
        div_y, rows_y = y + 98, y + 106
    add_tag(scene, x + 20, tag_y, tag_label, accent, accent_bg, height=tag_h)
    scene.text(x + 20, title_y, w - 40, title_h, title, size=title_size, color=INK,
               bold=True, family='mono')
    scene.text(x + 20, sub_y, w - 40, sub_h, subtitle, size=sub_size, color=MUTED)
    scene.rect(x + 20, div_y, w - 40, 1, RULE)
    return rows_y


def add_rows(scene, card_x, card_w, start_y, path_w, rows, row_h=27,
             path_size=12.5, desc_size=12.5, desc_gap=10, stripe=True):
    y = start_y
    desc_x = card_x + 20 + path_w + desc_gap
    desc_w = card_x + card_w - 20 - desc_x
    for idx, (path, desc, color, indent, bold) in enumerate(rows):
        if stripe:
            scene.rect(card_x + 14, y + 1, card_w - 28, row_h - 2, ALT, rx=6)
        scene.text(card_x + 20 + indent, y, path_w - indent, row_h, path,
                   size=path_size, color=color, bold=bold, family='mono')
        scene.text(desc_x, y, desc_w, row_h, desc, size=desc_size, color=MUTED)
        y += row_h
    return y


def add_note(scene, x, y, w, h, fill, lines, line_h=16, gap=1, size=11.5,
             x_pad=14, y_pad=9, first_color=BODY, rest_color=MUTED):
    scene.rect(x, y, w, h, fill, rx=10)
    ty = y + y_pad
    for idx, line in enumerate(lines):
        scene.text(x + x_pad, ty, w - 2 * x_pad, line_h, line, size=size,
                   color=first_color if idx == 0 else rest_color)
        ty += line_h + gap


def build_scene() -> Scene:
    s = Scene()

    # ---------- 背景 ----------
    s.rect(0, 0, W, H, BG, id='bg', tag='background')

    # ---------- 顶部标题区 ----------
    s.text(64, 30, 900, 18, 'GUANLAN · REPOSITORY MAP / 仓库代码结构', size=12,
           color=TEAL, bold=True)
    s.text(64, 54, 1150, 52, '观澜仓库 · 代码目录结构', size=36, color=INK, bold=True)
    s.text(64, 106, 1200, 22,
           '前端纯静态 · 后端 C++23 单进程 · 提示词外置 data/prompts/ · 运行数据落在源码之外的 dataPath/',
           size=15, color=MUTED)
    s.rect(1296, 44, 240, 34, CARD, RULE, 1.5, rx=17)
    s.text(1296, 44, 240, 34, '第17周 · 系统分析', size=13, color=INK, bold=True,
           align='center')

    # ---------- 顶排：三列主区域 ----------
    CARD_Y, CARD_BOTTOM = 132, 610
    CARD_H = CARD_BOTTOM - CARD_Y

    # ===== frontend/ ===== (x=64..440, 48px 间隙)
    fx, fw = 64, 376
    f_rows_y = add_card(
        s, 'card-frontend', fx, CARD_Y, fw, CARD_H, BLUE, BLUE_BG,
        '前端 · FRONTEND', 'frontend/',
        '原生 HTML / CSS / JS · 无框架 · 无构建 · 无 npm 依赖',
    )
    frontend_rows = [
        ('index.html', '单页骨架 · 图标 sprite', BODY, 0, False),
        ('404.html', '静态 404 占位', BODY, 0, False),
        ('assets/js/', '数据层 · 路由 · 渲染', BLUE, 0, True),
        ('config.js', '接口地址 · 版本', BODY, 14, False),
        ('api.js', 'fetch/XHR · 超时 · 轮询', BODY, 14, False),
        ('app.js', 'Hash 路由 · 页面交互', BODY, 14, False),
        ('charts.js', '手写 SVG 图表', BODY, 14, False),
        ('assets/css/style.css', '主题 / 响应式 / 打印', BODY, 0, False),
        ('docs/', '样例 CSV · 旧预览图', BLUE, 0, True),
        ('README.md', '路由与交互口径', BODY, 0, False),
    ]
    add_rows(s, fx, fw, f_rows_y, path_w=146, rows=frontend_rows, row_h=27, desc_size=12.5)
    add_note(
        s, fx + 20, 524, fw - 40, 64, BLUE_BG,
        ['后端同端口静态托管（frontendPath=frontend）',
         '页面经同域 /api/* 访问数据，API_BASE 可留空'],
        line_h=16, gap=1, size=12.0, y_pad=9,
    )

    # ===== server/ ===== (x=488..1084)
    sx, sw = 488, 596
    s_rows_y = add_card(
        s, 'card-server', sx, CARD_Y, sw, CARD_H, TEAL, TEAL_BG,
        '后端 · C++23', 'server/',
        'CMake + vcpkg · nlohmann-json / spdlog / cpp-httplib[openssl]',
    )
    server_rows = [
        ('main.cpp', '入口：配置/数据加载，注册 API 与后台任务', BODY, 0, False),
        ('core/', 'dataPath、配置、状态等基础类型', TEAL, 0, True),
        ('api/', '接口层：api.h 聚合入口、manager、hot_news、file', TEAL, 0, True),
        ('event/', 'event 模型与 eventManager：事件归并 / events.json', TEAL, 0, True),
        ('builder/', 'overview/events/keywords/sources 聚合与 reportService', TEAL, 0, True),
        ('analysis/', '评论 CSV 解析、分析任务管理与洞察持久化', TEAL, 0, True),
        ('ai/', 'AI 客户端、评论/事件/简报分析器与 promptStore', TEAL, 0, True),
        ('util/', 'titleAnalyzer 规则分析 · titleMatcher 相似度（0.90 / 0.60）', TEAL, 0, True),
        ('include/', '与 src/ 同构的头文件；version.h.in → version.h', TEAL, 0, True),
        ('构建', 'CMakeLists.txt · CMakePresets.json · vcpkg.json', BODY, 0, True),
    ]
    add_rows(s, sx, sw, s_rows_y, path_w=122, rows=server_rows, row_h=27, desc_size=12.5)
    add_note(
        s, sx + 20, 524, sw - 40, 64, TEAL_BG,
        ['CMake GLOB_RECURSE 收集 src/*.cpp 与 include/*.h → 单一可执行目标',
         'include/ 与 src/ 同构；build_number.txt 写入构建号；少量头文件为 header-only'],
        line_h=16, gap=1, size=12.0, y_pad=9,
    )

    # ===== 右上：data/prompts/ ===== (x=1112..1536)
    rx, rw = 1112, 424
    p_rows_y = add_card(
        s, 'card-prompts', rx, 132, rw, 228, GOLD, GOLD_BG,
        '提示词 · AI', 'data/prompts/',
        '外置 AI 提示词 · 3 对 system/user + README.md', title_size=20, compact=True,
    )
    prompt_rows = [
        ('comment_system.md', 'comment_user.md', '评论分析'),
        ('event_ai_system.md', 'event_ai_user.md', '事件研判'),
        ('report_system.md', 'report_user.md', '舆情简报'),
    ]
    py = p_rows_y
    for idx, (sys_name, user_name, role) in enumerate(prompt_rows):
        s.rect(rx + 14, py + 1, rw - 28, 25, ALT, rx=6)
        s.text(rx + 20, py, 120, 27, sys_name, size=11.5, color=INK, family='mono')
        s.text(rx + 140, py, 112, 27, user_name, size=11.5, color=INK, family='mono')
        s.text(rx + 252, py, rw - 272, 27, role, size=12.5, color=MUTED)
        py += 27
    add_note(
        s, rx + 20, 314, rw - 40, 36, GOLD_BG,
        ['读取 <dataPath>/prompts/<fileName>，每次调用前重读',
         '缺失/为空/读坏 → 回退内置默认；改完无需重启'],
        line_h=16, gap=0, size=12.0, y_pad=4, x_pad=10,
    )

    # ===== 右下：docs/ · deploy/ · demo/ · tools/ ===== (y=372..610)
    d_rows_y = add_card(
        s, 'card-docs', rx, 372, rw, 238, INK, NEUTRAL_BG,
        '文档 · 运维', 'docs/ · deploy/ · demo/ · tools/',
        '接口/架构文档 · 部署脚本 · 评论样本 · 报告工具', title_size=20, compact=True,
    )
    docs_rows = [
        ('docs/', '接口契约 · 架构 · 审计/交接 · flowcharts/', INK, 0, True),
        ('deploy/', 'Windows 一键部署 · Linux / 宝塔 systemd', INK, 0, True),
        ('demo/comments/', '公开评论 CSV 样本与采集脚本/说明', INK, 0, True),
        ('tools/', '报告构建辅助脚本（Python ×2）', INK, 0, True),
    ]
    docs_end = add_rows(s, rx, rw, d_rows_y, path_w=110, rows=docs_rows, row_h=27,
                        path_size=12.5, desc_size=12.5)
    assert docs_end == 576, docs_end
    s.text(rx + 20, 584, rw - 40, 16,
           '根目录：README.md · LICENSE · .github/workflows/build.yml', size=12.0, color=MUTED)

    # ---------- 底部：运行时数据目录（仓库外）----------
    RY, RH = 638, 194
    s.rect(64, RY, 1472, RH, CARD, NEUTRAL, 1.5, rx=16, dash='7 5', id='card-runtime')
    tag_w = tag_width('RUNTIME DATA · 运行数据')
    add_tag(s, 84, RY + 14, 'RUNTIME DATA · 运行数据', INK, NEUTRAL_BG, height=22)
    s.text(84 + tag_w + 12, RY + 14, 460, 26, 'dataPath/ · 运行时数据目录', size=19,
           color=INK, bold=True, family='mono')
    s.text(836, RY + 16, 680, 20,
           '不在源码内（仓库外）· 启动时自动创建 · 部署后与 frontend/ 同级',
           size=12.5, color=MUTED, align='right')

    chips = [
        ('hotnews.json', '热榜快照与历史趋势数据源', NEUTRAL, NEUTRAL_BG),
        ('events.json', '事件库：别名、平台、排名历史', NEUTRAL, NEUTRAL_BG),
        ('corpus/<eventId>/<platform>.jsonl', '评论语料：一行一条、只追加', BLUE, BLUE_BG),
        ('uploads/<jobId>.csv', '上传的原始评论 CSV', BLUE, BLUE_BG),
        ('commentInsights.json', '每个事件最近一次评论洞察', BLUE, BLUE_BG),
        ('reports.json', 'AI 舆情简报归档（items）', GOLD, GOLD_BG),
        ('ai/eventInsights.json', '事件 AI 研判缓存', GOLD, GOLD_BG),
        ('prompts/*.md', '6 个外置提示词模板（每次重读）', GOLD, GOLD_BG),
        ('config.json', '运行配置：端口、模型、开关', TEAL, TEAL_BG),
        ('logs/log.txt', '运行日志（spdlog）', NEUTRAL, NEUTRAL_BG),
    ]
    chip_w, chip_h, gap_x, gap_y, cols = 270, 40, 14, 8, 5
    grid_w = cols * chip_w + (cols - 1) * gap_x
    grid_x = 64 + (1472 - grid_w) / 2
    grid_top = RY + 46
    for idx, (path, desc, accent, tint) in enumerate(chips):
        col, row = idx % cols, idx // cols
        cx = grid_x + col * (chip_w + gap_x)
        cy = grid_top + row * (chip_h + gap_y)
        s.rect(cx, cy, chip_w, chip_h, tint, RULE, 0.8, rx=9)
        s.rect(cx, cy + 8, 3.5, 24, accent, rx=1.7)
        s.text(cx + 12, cy + 3, chip_w - 22, 17, path, size=12, color=INK, bold=True,
               family='mono')
        s.text(cx + 12, cy + 21, chip_w - 22, 16, desc, size=12.0, color=MUTED)

    s.text(84, 780, 1432, 16,
           '定位优先级：NEWS_ANALYZER_DATA_DIR → PLUGFOUNDRY_DATA_DIR → %LOCALAPPDATA%\\PlugFoundry（Windows）/ $HOME/.PlugFoundry（Linux）',
           size=12.0, color=MUTED)
    s.text(84, 798, 1432, 16,
           '仓库 data/prompts/ 为默认可编辑模板，部署时复制到 dataPath/prompts/ 生效；可选 top10_pin.json 冻结 Top10 演示快照。',
           size=12.0, color=MUTED)

    # ---------- 关系连线（同步实线；源/目标存在）----------
    # 前端 -> 后端：同域 /api/* 请求
    s.edge('edge-api', 'card-frontend', 'card-server', 440, 276, 488, 276,
           BLUE, sw=2.0, tag='frontend -> server /api/*')
    s.text(440, 250, 48, 18, '/api/*', size=11.5, color=BLUE, bold=True, family='mono',
           align='center')
    # 后端 -> 运行数据：启动加载 / 变更写回
    s.edge('edge-data', 'card-server', 'card-runtime', 786, 610, 786, 638,
           NEUTRAL, sw=2.0, tag='server -> runtime dataPath')
    s.text(798, 616, 430, 18, '启动加载 / 运行期读写 dataPath（core/base.cpp · main.cpp）',
           size=12.0, color=MUTED)

    # ---------- 页脚 ----------
    s.rect(64, 850, 1472, 1, RULE)
    s.text(64, 860, 760, 18,
           '观澜 GUANLAN · 2026-12 · 可编辑矢量图（draw.io / SVG）', size=12, color=MUTED)
    s.text(1036, 860, 500, 18, '图 00 · 代码目录结构 · 00 / 06', size=12, color=MUTED,
           align='right')

    return s


# ---------------------------------------------------------------------------
# SVG 渲染
# ---------------------------------------------------------------------------

def svg_rect(parent, shape):
    attrs = {
        'id': shape['id'], 'x': fmt(shape['x']), 'y': fmt(shape['y']),
        'width': fmt(shape['w']), 'height': fmt(shape['h']),
        'fill': shape['fill'],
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
        'role': 'img', 'aria-labelledby': 'guanlan-title guanlan-desc',
    })
    title = ET.SubElement(root, f'{{{SVG_NS}}}title', {'id': 'guanlan-title'})
    title.text = '观澜仓库 · 代码目录结构'
    desc = ET.SubElement(root, f'{{{SVG_NS}}}desc', {'id': 'guanlan-desc'})
    desc.text = '观澜 GUANLAN 第17周：frontend/、server/、data/prompts/、docs/ 等目录结构与源码外的 dataPath/ 运行时数据目录。'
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
# draw.io 渲染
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
        'agent': 'guanlan-code-structure-generator', 'version': '24.0.0',
    })
    diagram = ET.SubElement(mxfile, 'diagram', {
        'id': 'guanlan-00-code-structure', 'name': PREFIX,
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
            f"startArrow={'block' if edge['start_arrow'] else 'none'}", 'endSize=8',
            f'exitX={exit_x}', f'exitY={exit_y}', f'entryX={entry_x}', f'entryY={entry_y}',
        ])
        if edge['dash']:
            style += f";dashed=1;dashPattern={edge['dash']};"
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
# 校验（生成脚本内自检；lxml 复核见 notes）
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
    # SVG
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
        size = float(node.get('font-size'))
        if size < 11:
            errors.append(f"SVG text {node.get('id')} font-size {size} < 11")
    # drawio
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
    width = int.from_bytes(data[16:20], 'big')
    height = int.from_bytes(data[20:24], 'big')
    return width, height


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
    parser = argparse.ArgumentParser(description='生成观澜第17周 00-code-structure 矢量图')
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
