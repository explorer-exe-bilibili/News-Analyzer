#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""观澜 GUANLAN 第17周 · 02 评论分析 PPT 简版流程图

生成 docs/flowcharts/simple/02-comment-analysis-simple.svg / .drawio / .png。
同源布局：两泳道（前端 / 服务端）+ 7 张大卡片，适配 PPT 投影。
事实依据见 docs/flowcharts/_notes/simple-02-comment-analysis.notes.md。

用法：python docs/flowcharts/_src/comment_analysis_simple.py [--png]
"""

from __future__ import annotations

import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'docs' / 'flowcharts' / 'simple'
SVG_PATH = OUT / '02-comment-analysis-simple.svg'
DRAWIO_PATH = OUT / '02-comment-analysis-simple.drawio'
PNG_PATH = OUT / '02-comment-analysis-simple.png'

FONT = 'Microsoft YaHei, Segoe UI, sans-serif'
MONO = "Consolas, 'Cascadia Code', monospace"
NL = chr(10)

C = {
    'bg': '#F4F0E7', 'card': '#FFFDF8', 'ink': '#101C2C', 'body': '#1D2836',
    'muted': '#756E61', 'line': '#D5CBB8',
    'teal': '#1F6F6B', 'teal_bg': '#E3EFEB',
    'gold': '#B1873F', 'gold_bg': '#F6ECD8',
    'blue': '#436B8E', 'blue_bg': '#E7EDF5',
    'violet': '#76658D', 'violet_bg': '#EEE9F4',
    'red': '#B4452F', 'red_bg': '#F8E7DF',
    'green': '#2F7D5D', 'green_bg': '#E4F0E9',
    'store': '#756E61', 'store_bg': '#F1EDE4',
}

KIND = {
    'blue': (C['blue_bg'], C['blue'], False),
    'teal': (C['teal_bg'], C['teal'], False),
    'gold': (C['gold_bg'], C['gold'], False),
    'store': (C['store_bg'], C['store'], True),
    'green': (C['green_bg'], C['green'], False),
}

LANE_X, LANE_W, STRIP_W = 64, 1472, 104
LANES = [
    dict(id='lane_front', y=146, h=238, tint=C['blue_bg'], accent=C['blue'],
         label='前端', sub='浏览器'),
    dict(id='lane_server', y=468, h=286, tint=C['teal_bg'], accent=C['teal'],
         label='服务端', sub='分析 Job'),
]

# 卡片：标题 24px；正文 16.5px 最多两行；代码 / 标签 13px 最多一条
CARDS = [
    dict(id='s1', num=1, x=180, y=176, w=400, h=184, kind='blue',
         title='上传评论 CSV',
         lines=['选择事件与评论文件', '上传后立即返回任务号'],
         code='API.uploadComments()'),
    dict(id='s2', num=2, x=180, y=500, w=305, h=224, kind='teal',
         title='后台 Job：解析去重',
         lines=['解析 CSV（UTF-8 / GBK）', '清洗并按正文与平台去重'],
         code='analysisManager::process()'),
    dict(id='s3', num=3, x=522, y=500, w=305, h=224, kind='gold',
         title='评论模型全量分析',
         lines=['subq 4M 上下文，全量一次送', '流式生成观点摘要与进度'],
         code='commentAnalyst::analyze()'),
    dict(id='s4', num=4, x=863, y=500, w=305, h=224, kind='gold',
         title='labels 校验与洞察',
         lines=['labels 必须唯一覆盖每条评论', '校验失败自动重试，耗尽降级'],
         tag='耗尽 → 规则版'),
    dict(id='s5', num=5, x=1205, y=500, w=305, h=224, kind='store',
         title='写入语料与洞察',
         lines=['语料写入 dataPath/corpus', '持久化评论洞察供详情读取'],
         code='persistCommentInsight()'),
    dict(id='s6', num=6, x=645, y=176, w=400, h=184, kind='blue',
         title='轮询任务进度',
         lines=['每 700ms 查看进度与阶段', '实时展示流式摘要与进度'],
         code='GET /api/analysis/jobs/{jobId}'),
    dict(id='s7', num=7, x=1110, y=176, w=400, h=184, kind='green',
         title='详情解锁评论洞察',
         lines=['全部评论按点赞数降序返回', '解锁评论洞察、情感与立场'],
         code='eventsBuilder::buildDetail()'),
]

EDGES = [
    dict(id='es1', src='s1', dst='s2', pts=[(332.5, 360), (332.5, 500)],
         label='上传并创建任务', lp=(346, 434), la='start'),
    dict(id='es2', src='s2', dst='s3', pts=[(485, 612), (522, 612)]),
    dict(id='es3', src='s3', dst='s4', pts=[(827, 612), (863, 612)]),
    dict(id='es4', src='s4', dst='s5', pts=[(1168, 612), (1205, 612)]),
    dict(id='es5', src='s5', dst='s6', pts=[(1300, 500), (1300, 424), (845, 424), (845, 360)],
         kind='dashed', label='进度 / 流式摘要', lp=(1060, 430), la='middle'),
    dict(id='es6', src='s6', dst='s7', pts=[(1045, 268), (1110, 268)],
         label='完成', lp=(1077, 258), la='middle'),
]

HEAD = dict(
    eyebrow='GUANLAN · SIMPLE FLOW 02 / 评论分析',
    title='上传评论 CSV → 解锁评论洞察',
    desc='7 步主链一屏看懂：前端上传、后台任务、评论模型全量分析，写入语料与洞察后回传进度，详情页自动解锁。',
    week='第17周 · 系统分析',
    pill='主链 7 步 · PPT 简版',
)
FOOT = dict(
    left='观澜 GUANLAN · 2026-12 · 可编辑矢量图（draw.io / SVG）',
    center='实线 = 主流程　·　虚线 = 进度 / 状态同步',
    right='图 02 · 简版',
)

# -------------------------------------------------------------- helpers --

def esc(s):
    return html.escape(s, quote=False)


def attr(s):
    return html.escape(s, quote=True)


def est_width(s, fs, mono=False):
    total = 0.0
    for ch in s:
        o = ord(ch)
        if mono:
            total += fs * (1.0 if o >= 0x2E80 else 0.57)
        elif o >= 0x2E80 or ch in '　“”‘’':
            total += fs
        elif ch == ' ':
            total += fs * 0.32
        elif o >= 0x2000:
            total += fs * 0.82
        elif ch in 'ilI.,:;|!':
            total += fs * 0.32
        elif ch in 'mwMW@':
            total += fs * 0.82
        elif ch.isupper():
            total += fs * 0.66
        else:
            total += fs * 0.56
    return total


def left_round_path(x, y, w, h, r):
    return ('M ' + str(x + r) + ' ' + str(y) + ' H ' + str(x + w) + ' V ' + str(y + h) +
            ' H ' + str(x + r) + ' A ' + str(r) + ' ' + str(r) + ' 0 0 1 ' + str(x) + ' ' + str(y + h - r) +
            ' V ' + str(y + r) + ' A ' + str(r) + ' ' + str(r) + ' 0 0 1 ' + str(x + r) + ' ' + str(y) + ' Z')


def card_metrics(n):
    if n['h'] >= 200:
        return [n['y'] + 112, n['y'] + 142], n['y'] + 180
    return [n['y'] + 104, n['y'] + 132], n['y'] + 146


def pill_text(n):
    return n.get('code') or n.get('tag') or ''


def pill_width(n):
    if n.get('code'):
        return est_width(n['code'], 13, mono=True) + 22
    if n.get('tag'):
        return est_width(n['tag'], 13) + 26
    return 0


def svg_text(x, y, s, fs, fill, weight='normal', anchor='start', mono=False, halo=False, ls=None):
    a = ['x="' + str(x) + '"', 'y="' + str(y) + '"',
         'font-family="' + (MONO if mono else FONT) + '"',
         'font-size="' + str(fs) + '"', 'fill="' + fill + '"', 'font-weight="' + weight + '"']
    if anchor != 'start':
        a.append('text-anchor="' + anchor + '"')
    if halo:
        a.append('paint-order="stroke" stroke="#FFFDF8" stroke-width="4" stroke-linejoin="round"')
    if ls is not None:
        a.append('letter-spacing="' + str(ls) + '"')
    return '<text ' + ' '.join(a) + '>' + esc(s) + '</text>'


# ------------------------------------------------------------- validation --

def collect_warnings():
    warns = []
    ids = [n['id'] for n in CARDS]
    if len(ids) != len(set(ids)):
        warns.append('duplicate card ids')
    by_id = {n['id']: n for n in CARDS}
    for n in CARDS:
        if n['kind'] not in KIND:
            warns.append(n['id'] + ' unknown kind')
            continue
        x, y, w, h = n['x'], n['y'], n['w'], n['h']
        if x < 64 or x + w > 1536 or y < 128 or y + h > 835:
            warns.append(n['id'] + ' outside body bounds')
        tw = est_width(n['title'], 24)
        if 66 + tw > w - 16:
            warns.append(n['id'] + ' title ' + str(round(tw)) + ' > ' + str(w - 82))
        if len(n['lines']) > 2:
            warns.append(n['id'] + ' more than 2 body lines')
        for i, line in enumerate(n['lines']):
            lw = est_width(line, 16.5)
            if lw > w - 60:
                warns.append(n['id'] + ' line ' + str(i) + ' ' + str(round(lw)) + ' > ' + str(w - 60) + ' :: ' + line)
        if pill_width(n) > w - 28 - 16:
            warns.append(n['id'] + ' pill ' + str(round(pill_width(n))) + ' > ' + str(w - 44))
        if n.get('code') and n.get('tag'):
            warns.append(n['id'] + ' both code and tag')
        if not n.get('code') and not n.get('tag'):
            warns.append(n['id'] + ' has no code/tag (ok but check rhythm)')
        bases, pill_y = card_metrics(n)
        if bases[-1] + 12 > pill_y:
            warns.append(n['id'] + ' body/pill overlap')
        if pill_y + 28 > y + h - 8:
            warns.append(n['id'] + ' pill vertical overflow')
    for lane in LANES:
        if est_width(lane['label'], 24) > STRIP_W - 30:
            warns.append(lane['id'] + ' label too wide')
        if est_width(lane['sub'], 13) > STRIP_W - 30:
            warns.append(lane['id'] + ' sub too wide')
        if lane['y'] < 128 or lane['y'] + lane['h'] > 835:
            warns.append(lane['id'] + ' outside body bounds')
    if 64 + est_width(HEAD['desc'], 14.5) > 1290:
        warns.append('header desc ends at ' + str(round(64 + est_width(HEAD['desc'], 14.5))) + ' > 1290')
    if 64 + est_width(HEAD['title'], 36) > 1280:
        warns.append('header title too wide')
    if 64 + est_width(HEAD['eyebrow'], 12.5) > 1280:
        warns.append('header eyebrow too wide')
    if est_width(HEAD['pill'], 12.5) > 184:
        warns.append('header pill too wide')
    for e in EDGES:
        pts = e['pts']
        s, t = by_id[e['src']], by_id[e['dst']]
        for name, n, pt in (('src', s, pts[0]), ('dst', t, pts[-1])):
            on_x = (n['x'] - 0.01 <= pt[0] <= n['x'] + n['w'] + 0.01) and (
                abs(pt[1] - n['y']) < 0.01 or abs(pt[1] - n['y'] - n['h']) < 0.01)
            on_y = (n['y'] - 0.01 <= pt[1] <= n['y'] + n['h'] + 0.01) and (
                abs(pt[0] - n['x']) < 0.01 or abs(pt[0] - n['x'] - n['w']) < 0.01)
            if not (on_x or on_y):
                warns.append(e['id'] + ' ' + name + ' endpoint not on ' + n['id'] + ' boundary')
        for a, b in zip(pts, pts[1:]):
            if abs(a[0] - b[0]) > 0.01 and abs(a[1] - b[1]) > 0.01:
                warns.append(e['id'] + ' diagonal segment')
    return warns


# ------------------------------------------------------------------- svg --

def build_svg():
    P = []
    add = P.append
    add('<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900">')
    add('<defs>')
    add('<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7.5" markerHeight="7.5" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#101C2C"/></marker>')
    add('</defs>')
    add('<rect x="0" y="0" width="1600" height="900" fill="' + C['bg'] + '"/>')

    # header
    add(svg_text(64, 44, HEAD['eyebrow'], 12.5, C['teal'], weight='700', ls=2))
    add(svg_text(64, 86, HEAD['title'], 36, C['ink'], weight='700'))
    add(svg_text(64, 112, HEAD['desc'], 14.5, C['body']))
    add('<rect x="1290" y="40" width="246" height="34" rx="17" fill="' + C['ink'] + '"/>')
    add(svg_text(1413, 62.5, HEAD['week'], 13.5, C['card'], weight='700', anchor='middle'))
    add('<rect x="1336" y="86" width="200" height="30" rx="15" fill="' + C['teal_bg'] + '" stroke="' + C['teal'] + '" stroke-width="1.3"/>')
    add(svg_text(1436, 105.5, HEAD['pill'], 12.5, C['teal'], weight='700', anchor='middle'))

    # lanes
    for lane in LANES:
        y, h = lane['y'], lane['h']
        add('<rect x="' + str(LANE_X) + '" y="' + str(y) + '" width="' + str(LANE_W) + '" height="' + str(h) + '" rx="22" fill="' + C['card'] + '"/>')
        add('<path d="' + left_round_path(LANE_X, y, STRIP_W, h, 22) + '" fill="' + lane['tint'] + '"/>')
        add('<path d="' + left_round_path(LANE_X, y, STRIP_W, h, 22) + '" fill="none" stroke="' + C['line'] + '" stroke-width="1"/>')
        add('<rect x="' + str(LANE_X) + '" y="' + str(y) + '" width="' + str(LANE_W) + '" height="' + str(h) + '" rx="22" fill="none" stroke="' + C['line'] + '" stroke-width="1.6"/>')
        tx = LANE_X + 18
        label_y = y + h / 2.0 - 6
        add(svg_text(tx, label_y, lane['label'], 24, C['ink'], weight='700'))
        add(svg_text(tx, label_y + 28, lane['sub'], 13, lane['accent'], weight='700'))

    # cards
    for n in CARDS:
        x, y, w, h = n['x'], n['y'], n['w'], n['h']
        fill, stroke, dashed = KIND[n['kind']]
        dash = ' stroke-dasharray="7 5"' if dashed else ''
        add('<rect x="' + str(x) + '" y="' + str(y) + '" width="' + str(w) + '" height="' + str(h) + '" rx="18" fill="' + fill + '" stroke="' + stroke + '" stroke-width="2.2"' + dash + '/>')
        # number badge
        cx, cy = x + 38, y + 38
        add('<circle cx="' + str(cx) + '" cy="' + str(cy) + '" r="19" fill="' + C['ink'] + '"/>')
        add(svg_text(cx, cy + 6.5, str(n['num']), 18, C['card'], weight='700', anchor='middle'))
        # title
        add(svg_text(x + 66, y + 48, n['title'], 24, C['ink'], weight='700'))
        # body lines
        bases, pill_y = card_metrics(n)
        for i, line in enumerate(n['lines']):
            add(svg_text(x + 30, bases[i], line, 16.5, C['body']))
        # code or tag pill
        text = pill_text(n)
        if text:
            pw = pill_width(n)
            px = x + 28
            if n.get('code'):
                add('<rect x="' + str(px) + '" y="' + str(pill_y) + '" width="' + str(pw) + '" height="28" rx="10" fill="' + C['card'] + '" fill-opacity="0.82"/>')
                add(svg_text(px + 11, pill_y + 19, text, 13, C['ink'], weight='700', mono=True))
            else:
                add('<rect x="' + str(px) + '" y="' + str(pill_y) + '" width="' + str(pw) + '" height="28" rx="10" fill="' + C['red_bg'] + '" stroke="' + C['red'] + '" stroke-width="1.2"/>')
                add(svg_text(px + 13, pill_y + 19, text, 13, C['red'], weight='700'))

    # edges
    for e in EDGES:
        d = 'M ' + ' L '.join(str(px) + ' ' + str(py) for px, py in e['pts'])
        dash = ' stroke-dasharray="7 6"' if e.get('kind') == 'dashed' else ''
        add('<path d="' + d + '" fill="none" stroke="' + C['ink'] + '" stroke-width="2.4" stroke-linejoin="round" marker-end="url(#arrow)"' + dash + '/>')
    for e in EDGES:
        if e.get('label'):
            lx, ly = e.get('lp', (e['pts'][-1][0], e['pts'][-1][1]))
            add(svg_text(lx, ly, e['label'], 14, C['ink'], weight='700', anchor=e.get('la', 'middle'), halo=True))

    # footer
    add('<rect x="64" y="850" width="1472" height="1.2" fill="' + C['line'] + '"/>')
    add(svg_text(64, 868, FOOT['left'], 12, C['muted']))
    add(svg_text(800, 868, FOOT['center'], 11.5, C['muted'], anchor='middle'))
    add(svg_text(1536, 868, FOOT['right'], 12, C['muted'], anchor='end'))
    add('</svg>')
    return NL.join(P)


# ---------------------------------------------------------------- drawio --

def d_cell(cid, x, y, w, h, value, style):
    return ('<mxCell id="' + cid + '" value="' + attr(value) + '" style="' + attr(style) + '" vertex="1" parent="1">'
            '<mxGeometry x="' + str(x) + '" y="' + str(y) + '" width="' + str(w) + '" height="' + str(h) + '" as="geometry"/></mxCell>')


def d_text(cid, x, y, w, h, value, fs, color, bold=False, align='left', mono=False, anchor_mid=True):
    valign = 'middle' if anchor_mid else 'top'
    style = ('text;html=1;strokeColor=none;fillColor=none;align=' + align + ';verticalAlign=' + valign +
             ';whiteSpace=nowrap;rounded=0;fontFamily=' + ('Consolas' if mono else 'Microsoft YaHei') +
             ';fontSize=' + str(fs) + ';' + ('fontStyle=1;' if bold else '') + 'fontColor=' + color + ';')
    return d_cell(cid, x, y, w, h, value, style)


def build_drawio():
    cells = []
    add = cells.append
    add('<mxCell id="0"/><mxCell id="1" parent="0"/>')
    add(d_cell('bg', 0, 0, 1600, 900, '', 'rounded=0;whiteSpace=wrap;html=1;fillColor=' + C['bg'] + ';strokeColor=none;'))

    # header
    add(d_text('hdr_eyebrow', 64, 30, 1000, 20, HEAD['eyebrow'], 12.5, C['teal'], bold=True))
    add(d_text('hdr_title', 64, 52, 1180, 48, HEAD['title'], 36, C['ink'], bold=True))
    add(d_text('hdr_desc', 64, 98, 1226, 26, HEAD['desc'], 14.5, C['body']))
    add(d_cell('hdr_week', 1290, 40, 246, 34, HEAD['week'],
               'rounded=1;absoluteArcSize=1;arcSize=34;whiteSpace=wrap;html=1;fillColor=' + C['ink'] +
               ';strokeColor=none;align=center;verticalAlign=middle;fontFamily=Microsoft YaHei;fontSize=13.5;fontStyle=1;fontColor=' + C['card'] + ';'))
    add(d_cell('hdr_pill', 1336, 86, 200, 30, HEAD['pill'],
               'rounded=1;absoluteArcSize=1;arcSize=30;whiteSpace=wrap;html=1;fillColor=' + C['teal_bg'] +
               ';strokeColor=' + C['teal'] + ';strokeWidth=1.3;align=center;verticalAlign=middle;fontFamily=Microsoft YaHei;fontSize=12.5;fontStyle=1;fontColor=' + C['teal'] + ';'))

    # lanes
    for lane in LANES:
        y, h = lane['y'], lane['h']
        add(d_cell(lane['id'] + '_bg', LANE_X, y, LANE_W, h, '',
                   'rounded=1;absoluteArcSize=1;arcSize=44;whiteSpace=wrap;html=1;fillColor=' + C['card'] +
                   ';strokeColor=' + C['line'] + ';strokeWidth=1.6;'))
        add(d_cell(lane['id'] + '_strip', LANE_X, y, STRIP_W, h, '',
                   'rounded=1;absoluteArcSize=1;arcSize=44;whiteSpace=wrap;html=1;fillColor=' + lane['tint'] +
                   ';strokeColor=' + C['line'] + ';strokeWidth=1;'))
        label_y = y + h / 2.0 - 6
        add(d_text(lane['id'] + '_label', LANE_X + 16, label_y - 22, STRIP_W - 24, 34, lane['label'], 24, C['ink'], bold=True))
        add(d_text(lane['id'] + '_sub', LANE_X + 16, label_y + 12, STRIP_W - 24, 22, lane['sub'], 13, lane['accent'], bold=True))

    # cards (background, badge, text, pill each independent mxCell)
    for n in CARDS:
        x, y, w, h = n['x'], n['y'], n['w'], n['h']
        fill, stroke, dashed = KIND[n['kind']]
        dash = 'dashed=1;dashPattern=7 5;' if dashed else ''
        add(d_cell(n['id'], x, y, w, h, '',
                   'rounded=1;absoluteArcSize=1;arcSize=36;whiteSpace=wrap;html=1;fillColor=' + fill +
                   ';strokeColor=' + stroke + ';strokeWidth=2.2;' + dash))
        cx, cy = x + 38, y + 38
        add(d_cell(n['id'] + '_badge', cx - 19, cy - 19, 38, 38, '',
                   'ellipse;whiteSpace=wrap;html=1;aspect=fixed;fillColor=' + C['ink'] + ';strokeColor=none;'))
        add(d_text(n['id'] + '_num', cx - 19, cy - 19, 38, 38, str(n['num']), 18, C['card'], bold=True, align='center'))
        add(d_text(n['id'] + '_title', x + 64, y + 24, w - 80, 34, n['title'], 24, C['ink'], bold=True))
        bases, pill_y = card_metrics(n)
        for i, line in enumerate(n['lines']):
            add(d_text(n['id'] + '_line' + str(i + 1), x + 28, bases[i] - 18, w - 52, 26, line, 16.5, C['body']))
        text = pill_text(n)
        if text:
            pw = pill_width(n) + 4
            px = x + 28
            if n.get('code'):
                add(d_cell(n['id'] + '_pill', px, pill_y, pw, 28, '',
                           'rounded=1;absoluteArcSize=1;arcSize=20;whiteSpace=wrap;html=1;fillColor=' + C['card'] + ';strokeColor=none;opacity=85;'))
                add(d_text(n['id'] + '_code', px + 9, pill_y + 2, pw - 12, 24, text, 13, C['ink'], bold=True, mono=True))
            else:
                add(d_cell(n['id'] + '_pill', px, pill_y, pw, 28, '',
                           'rounded=1;absoluteArcSize=1;arcSize=20;whiteSpace=wrap;html=1;fillColor=' + C['red_bg'] +
                           ';strokeColor=' + C['red'] + ';strokeWidth=1.2;'))
                add(d_text(n['id'] + '_tag', px + 9, pill_y + 2, pw - 14, 24, text, 13, C['red'], bold=True))

    # edges
    by_id = {n['id']: n for n in CARDS}
    for e in EDGES:
        s, t = by_id[e['src']], by_id[e['dst']]
        p0, p1 = e['pts'][0], e['pts'][-1]
        ex = (p0[0] - s['x']) / float(s['w'])
        ey = (p0[1] - s['y']) / float(s['h'])
        nx = (p1[0] - t['x']) / float(t['w'])
        ny = (p1[1] - t['y']) / float(t['h'])
        style = ('edgeStyle=none;rounded=0;html=1;endArrow=block;endFill=1;endSize=8;strokeWidth=2.4;'
                 'strokeColor=' + C['ink'] + ';fontFamily=Microsoft YaHei;fontSize=14;fontStyle=1;fontColor=' + C['ink'] +
                 ';labelBackgroundColor=' + C['card'] + ';'
                 'exitX=' + format(ex, '.4f') + ';exitY=' + format(ey, '.4f') + ';exitDx=0;exitDy=0;'
                 'entryX=' + format(nx, '.4f') + ';entryY=' + format(ny, '.4f') + ';entryDx=0;entryDy=0;')
        if e.get('kind') == 'dashed':
            style += 'dashed=1;dashPattern=7 6;'
        inner = '<mxGeometry relative="1" as="geometry">'
        if len(e['pts']) > 2:
            inner += '<Array as="points">' + ''.join('<mxPoint x="' + str(p[0]) + '" y="' + str(p[1]) + '"/>' for p in e['pts'][1:-1]) + '</Array>'
        inner += '</mxGeometry>'
        add('<mxCell id="' + e['id'] + '" value="' + attr(e.get('label', '')) + '" style="' + attr(style) + '" edge="1" parent="1" source="' + e['src'] + '" target="' + e['dst'] + '">' + inner + '</mxCell>')

    # footer
    add(d_cell('ft_line', 64, 850, 1472, 1.2, '', 'rounded=0;whiteSpace=wrap;html=1;fillColor=' + C['line'] + ';strokeColor=none;'))
    add(d_text('ft_left', 64, 856, 600, 24, FOOT['left'], 12, C['muted']))
    add(d_text('ft_center', 500, 856, 600, 24, FOOT['center'], 11.5, C['muted'], align='center'))
    add(d_text('ft_right', 1136, 856, 400, 24, FOOT['right'], 12, C['muted'], align='right'))

    body = NL.join(cells)
    return ('<mxfile host="app.diagrams.net" agent="GUANLAN flowcharts generator (comment_analysis_simple.py)" version="24.7.17" type="device">' + NL +
            '  <diagram id="comment-analysis-simple" name="02 评论分析 PPT 简版">' + NL +
            '    <mxGraphModel dx="1600" dy="900" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="1600" pageHeight="900" math="0" shadow="0">' + NL +
            '      <root>' + NL + body + NL + '      </root>' + NL + '    </mxGraphModel>' + NL + '  </diagram>' + NL + '</mxfile>' + NL)


# ------------------------------------------------------------------ png --

def render_png(svg_text):
    import subprocess
    import tempfile
    edge = Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')
    if not edge.exists():
        print('[png] Edge not found, skipped')
        return False
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        preview = td_path / 'preview.html'
        preview.write_text('<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;background:#F4F0E7}</style></head><body>' + svg_text + '</body></html>', encoding='utf-8')
        cmd = [str(edge), '--headless=new', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1',
               '--screenshot=' + str(PNG_PATH), '--window-size=1600,900',
               '--user-data-dir=' + str(td_path / 'profile'), preview.as_uri()]
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180)
        if proc.returncode != 0:
            print('[png] edge exit', proc.returncode, proc.stderr[-400:])
        if PNG_PATH.exists():
            try:
                from PIL import Image
                with Image.open(PNG_PATH) as image:
                    if image.size != (1600, 900):
                        image.crop((0, 0, 1600, 900)).save(PNG_PATH)
                print('[png] size 1600x900')
            except ImportError:
                print('[png] Pillow not available; relying on Edge window size')
        return PNG_PATH.exists()


def validate_outputs(svg_text, drawio_text):
    from lxml import etree
    root = etree.fromstring(drawio_text.encode('utf-8'))
    cells = list(root.iter('mxCell'))
    ids = [c.get('id') for c in cells]
    if len(ids) != len(set(ids)):
        raise SystemExit('drawio duplicate mxCell ids')
    known = set(ids)
    edges = [c for c in cells if c.get('edge') == '1']
    bad = [c.get('id') for c in edges if c.get('source') not in known or c.get('target') not in known]
    if bad:
        raise SystemExit('drawio edges missing source/target: ' + ', '.join(bad))
    vertices = [c for c in cells if c.get('vertex') == '1']
    for c in vertices:
        if c.find('mxGeometry') is None:
            raise SystemExit('drawio vertex without geometry: ' + c.get('id'))
    sroot = etree.fromstring(svg_text.encode('utf-8'))
    ns = '{http://www.w3.org/2000/svg}'
    if sroot.get('viewBox') != '0 0 1600 900' or sroot.get('width') != '1600' or sroot.get('height') != '900':
        raise SystemExit('svg viewBox/size wrong')
    if sroot.findall('.//' + ns + 'image') or sroot.findall('.//' + ns + 'foreignObject'):
        raise SystemExit('svg contains image/foreignObject')
    sizes = [float(t.get('font-size')) for t in sroot.iter(ns + 'text') if t.get('font-size')]
    if sizes and min(sizes) < 11:
        raise SystemExit('svg font-size below 11: ' + str(min(sizes)))
    tags = sorted({etree.QName(el).localname for el in sroot.iter()})
    allowed = {'svg', 'defs', 'marker', 'path', 'rect', 'circle', 'text', 'tspan', 'g'}
    extra = [t for t in tags if t not in allowed]
    if extra:
        raise SystemExit('svg unexpected tags: ' + ', '.join(extra))
    print('[ok] drawio mxCells=' + str(len(cells)) + ', vertices=' + str(len(vertices)) + ', edges=' + str(len(edges)) + ', all edges have valid source/target')
    print('[ok] svg texts=' + str(len(list(sroot.iter(ns + 'text')))) + ', min font-size=' + str(min(sizes) if sizes else None) + ', tags=' + ','.join(tags) + ', no image/foreignObject')


def main():
    warns = collect_warnings()
    if warns:
        print('[layout warnings]')
        for w in warns:
            print('  -', w)
    else:
        print('[layout] no width/overflow warnings')
    svg_text = build_svg()
    drawio_text = build_drawio()
    OUT.mkdir(parents=True, exist_ok=True)
    SVG_PATH.write_text(svg_text + NL, encoding='utf-8')
    DRAWIO_PATH.write_text(drawio_text, encoding='utf-8')
    validate_outputs(svg_text, drawio_text)
    print('[write] docs/flowcharts/simple/' + SVG_PATH.name + ' docs/flowcharts/simple/' + DRAWIO_PATH.name)
    if '--png' in sys.argv:
        ok = render_png(svg_text)
        print('[png] docs/flowcharts/simple/' + PNG_PATH.name + ' ' + ('ok' if ok else 'FAILED'))


if __name__ == '__main__':
    main()
