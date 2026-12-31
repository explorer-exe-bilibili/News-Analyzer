#!/usr/bin/env python3
"""Generate the Week 17 editable vector diagram 05-system-architecture.

Outputs (docs/flowcharts/):
  05-system-architecture.drawio  - editable mxfile (shapes / text / edges separate)
  05-system-architecture.svg     - equivalent pure-vector SVG (1600x900)
  05-system-architecture.png     - Edge headless preview (1600x900)

Usage:  python docs/flowcharts/_src/system_architecture.py
Facts checked against HEAD 394963c on 2026-12-31:
  server/src/main.cpp, api/hot_news.cpp, ai/eventAi.cpp, ai/analysis/*, ai/commentAnalyst.cpp,
  builder/reportService.cpp, ai/reportAnalyst.cpp, ai/promptStore.cpp, core/base.cpp,
  core/defaultConfig.cpp, event/eventManager.cpp, api/file.cpp, frontend assets,
  data/prompts/, README.md, deploy/.  See _notes/05-system-architecture.notes.md.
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
OUT_DIR = ROOT / 'docs' / 'flowcharts'
PREFIX = '05-system-architecture'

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
RED = '#B4452F'
RED_L = '#F8E7DF'
GREEN = '#2F7D5D'
GREEN_L = '#E4F0E9'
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
    if r.get('size'):
        return float(r['size'])
    return float(default_size)


def _run_weight(r: dict, default_weight: int) -> int:
    if r.get('bold') or default_weight >= 600:
        return 700
    return 400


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
              sw: float = 1.8, rx: float = 12, dash: bool = False, kind: str = 'card'):
    SHAPES.append({'id': sid, 'x': x, 'y': y, 'w': w, 'h': h, 'fill': fill,
                   'stroke': stroke, 'sw': sw, 'rx': rx, 'dash': dash, 'kind': kind})


def add_rule(sid: str, x: float, y: float, w: float, h: float = 1.0, fill: str = LINE):
    SHAPES.append({'id': sid, 'x': x, 'y': y, 'w': w, 'h': h, 'fill': fill,
                   'stroke': 'none', 'sw': 0, 'rx': 0, 'dash': False, 'kind': 'rule'})


def add_text(tid: str, x: float, y: float, runs: list[dict], size: float = 12.5,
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


def add_lines(prefix: str, x: float, start: float, step: float, max_width: float,
              rows: list[list[dict]], size: float = 12.5, fill: str = BODY):
    for i, runs in enumerate(rows):
        add_text(f'{prefix}_{i + 1}', x, start + step * i, runs, size=size, fill=fill,
                 max_width=max_width)


def rel(point: tuple[float, float], box: tuple[float, float, float, float]) -> tuple[float, float]:
    x, y, w, h = box
    return ((point[0] - x) / w, (point[1] - y) / h)


def add_edge(eid: str, src: str, dst: str, pts: list[tuple[float, float]],
             exit: tuple[float, float] | None = None, entry: tuple[float, float] | None = None,
             color: str = INK, width: float = 2.0, dash: bool = False, arrow: bool = True):
    EDGES.append({'id': eid, 'src': src, 'dst': dst, 'pts': [(float(a), float(b)) for a, b in pts],
                  'exit': exit, 'entry': entry, 'color': color, 'width': width,
                  'dash': dash, 'arrow': arrow})


def edge_box(eid: str, src: str, sbox: tuple[float, float, float, float],
             dst: str, dbox: tuple[float, float, float, float], pts: list[tuple[float, float]],
             color: str = INK, width: float = 2.0, dash: bool = False):
    add_edge(eid, src, dst, pts, exit=rel(pts[0], sbox), entry=rel(pts[-1], dbox),
             color=color, width=width, dash=dash)


# ---------------------------------------------------------------- scene
add_rule('rule_header', 64, 124, 1472, 1)

add_text('tx_eyebrow', 64, 42, [R('SYSTEM ARCHITECTURE · DEPLOYMENT TOPOLOGY', bold=True)],
         size=12, weight=700, fill=TEAL, ls=2.2, max_width=900)
add_text('tx_title', 64, 84, [R('观澜 GUANLAN 系统总体架构与部署拓扑')], size=38, weight=700,
         fill=INK, max_width=1240)
add_text('tx_subtitle', 64, 110, [R('单进程 C++ 服务同时托管前端与 /api/*：浏览器经 Cloudflare Tunnel 访问 :8080；查询与状态接口同步读缓存，采集、事件研判、评论与简报由后台线程 / 队列异步执行。')],
         size=15, fill=BODY, max_width=1268)
add_shape('pill_week', 1336, 32, 200, 34, CARD, LINE, sw=1.2, rx=17, kind='pill')
add_text('tx_week', 1436, 53.5, [R('第17周 · 系统分析')], size=13, weight=600, fill=INK,
         anchor='middle', max_width=184, cell_width=184)

# ---------------- columns
COL_A = (64, 136, 198, 636)
COL_B = (290, 136, 234, 636)
COL_C = (562, 136, 456, 636)
COL_D = (1076, 136, 460, 636)
add_shape('col_a', *COL_A, CARD, LINE, sw=1.4, rx=16)
add_shape('col_b', *COL_B, CARD, LINE, sw=1.4, rx=16)
add_shape('col_c', *COL_C, CARD, LINE, sw=1.4, rx=16)
add_shape('col_d', *COL_D, CARD, LINE, sw=1.4, rx=16)

def column_header(prefix: str, x: float, title: str, subtitle: str):
    add_shape(f'hdr_{prefix}', x, 146, 174 if prefix == 'a' else (210 if prefix == 'b' else (432 if prefix == 'c' else 436)), 50,
              INK, INK, sw=1.4, rx=10)
    add_text(f'tx_hdr_{prefix}_title', x + 14, 168, [R(title)], size=19, weight=700,
             fill='#FFFFFF', max_width=(174 if prefix == 'a' else (210 if prefix == 'b' else (432 if prefix == 'c' else 436))) - 24)
    add_text(f'tx_hdr_{prefix}_sub', x + 14, 186, [R(subtitle)], size=11.5, fill='#D9D2C3',
             max_width=(174 if prefix == 'a' else (210 if prefix == 'b' else (432 if prefix == 'c' else 436))) - 24)

column_header('a', 76, '① 用户浏览器', 'frontend/ · 静态资源')
column_header('b', 302, '② 接入与 API', 'Cloudflare Tunnel → httplib')
column_header('c', 574, '③ C++ 服务层与后台线程', '单进程 C++ · 查询同步 / 任务异步')
column_header('d', 1088, '④ 外部依赖与本地存储', 'OpenCode · 热榜上游 · dataPath/')

# ---------------- column A: browser
add_shape('a_front', 76, 206, 174, 120, BLUE_L, BLUE, sw=1.6, rx=12)
add_text('tx_a_front_title', 90, 230, [R('前端静态资源')], size=17, weight=700, fill=INK, max_width=146)
add_lines('tx_a_front', 90, 246, 14.5, 150, [
    [M('index.html', 11.5)],
    [M('assets/css/style.css', 11.5)],
    [M('app.js · api.js', 11.5)],
    [M('config.js · charts.js', 11.5)],
    [M('API_BASE=""', 11.5), R(' 同域请求', 11.5)],
], size=11.5)

add_shape('a_route', 76, 331, 174, 158, BLUE_L, BLUE, sw=1.6, rx=12)
add_text('tx_a_route_title', 90, 355, [R('Hash 路由')], size=17, weight=700, fill=INK,
         max_width=146)
add_lines('tx_a_route', 90, 377, 16, 146, [
    [M('#/dashboard', 11.5), R(' 态势总览', 11.5)],
    [M('#/events', 11.5), R(' 热点事件', 11.5)],
    [M('#/events/{id}', 11.5), R(' 事件详情', 11.5)],
    [M('#/reports', 11.5), R(' 舆情简报', 11.5)],
    [M('#/sources', 11.5), R(' 数据与信源', 11.5)],
    [M('#/import', 11.5), R(' 数据导入', 11.5)],
], size=11.5)

add_shape('a_role', 76, 494, 174, 158, BLUE_L, BLUE, sw=1.6, rx=12)
add_text('tx_a_role_title', 90, 518, [R('展示与写操作')], size=17, weight=700, fill=INK, max_width=146)
add_lines('tx_a_role', 90, 535, 15, 150, [
    [R('GET 总览 / 事件 / 简报', 11.5)],
    [R('GET 信源（只读展示）', 11.5)],
    [R('POST 上传评论 CSV', 11.5)],
    [R('POST 生成简报 → 轮询', 11.5)],
    [R('POST 手动刷新热榜', 11.5)],
    [R('报告/评论 → 202 jobId', 11.5)],
    [R('热榜刷新 → 202 accepted', 11.5)],
], size=11.5)

add_shape('a_bound', 76, 657, 174, 103, CARD, LINE, sw=1.5, rx=12, dash=True)
add_text('tx_a_bound_title', 90, 680, [R('职责边界')], size=17, weight=700, fill=INK, max_width=146)
add_lines('tx_a_bound', 90, 699, 15.5, 146, [
    [R('只展示、上传与触发任务', 11.5)],
    [R('不直连模型 / 不读数据文件', 11.5)],
    [R('key 仅在服务端环境变量', 11.5)],
    [R('浏览器不直连后台线程', 11.5)],
], size=11.5)

# ---------------- column B: ingress + API
add_shape('b_cf', 302, 206, 210, 74, VIOLET_L, VIOLET, sw=1.6, rx=12)
add_text('tx_b_cf_title', 314, 227, [R('Cloudflare Tunnel')], size=16, weight=700, fill=INK, max_width=186)
add_text('tx_b_cf_l1', 314, 244, [M('https://guanlan.1class.top', 11.5)], max_width=186)
add_text('tx_b_cf_l2', 314, 260, [R('隧道 → 127.0.0.1:8080', 11.5)], max_width=186)

add_shape('b_api', 302, 290, 210, 470, CARD, BLUE, sw=2.0, rx=12)
add_text('tx_b_api_title', 314, 314, [R('httplib::Server · :8080', 16)], size=16, weight=700,
         fill=INK, max_width=186)
add_lines('tx_b_api_base', 314, 332, 16, 186, [
    [M('main.cpp · 0.0.0.0:8080', 11.5)],
    [R('serverPort 默认 ', 11.5), M('8080', 11.5)],
    [R('本地 ', 11.5), M('http://127.0.0.1:8080', 11.5)],
    [R('静态托管 ', 11.5), M('/ → frontend/', 11.5)],
    [M('CORS *', 11.5), R('；异常 → ', 11.5), M('JSON 500', 11.5)],
], size=11.5, fill=BODY)
add_text('tx_b_api_get_h', 314, 415, [R('GET 查询（builder 同步）', 12)], size=12, weight=700,
         fill=TEAL, max_width=186)
add_lines('tx_b_api_get', 314, 432, 15.5, 186, [
    [M('/api/overview', 11.5)],
    [M('/api/events', 11.5)],
    [M('/api/events/{id}', 11.5)],
    [M('/api/sources', 11.5)],
    [M('/api/keywords', 11.5)],
], size=11.5)
add_text('tx_b_api_state_h', 314, 516, [R('GET 归档 / 服务状态', 12)], size=12, weight=700,
         fill=TEAL, max_width=186)
add_lines('tx_b_api_state', 314, 533, 15.5, 186, [
    [M('/api/reports', 11.5)],
    [M('/api/hotnews', 11.5)],
    [M('/api/ai/status', 11.5)],
], size=11.5)
add_text('tx_b_api_post_h', 314, 586, [R('POST 任务（202 + jobId）', 12)], size=12, weight=700,
         fill=TEAL, max_width=186)
add_lines('tx_b_api_post', 314, 603, 15.5, 186, [
    [M('/api/reports/generate', 11.5)],
    [M('/api/analysis/comments', 11.5)],
], size=11.5)
add_text('tx_b_api_refresh_h', 314, 640, [R('POST 热榜刷新 202 accepted', 12)], size=12, weight=700,
         fill=TEAL, max_width=186)
add_lines('tx_b_api_refresh', 314, 657, 15.5, 186, [
    [M('/api/hotnews/refresh', 11.5)],
], size=11.5)
add_text('tx_b_api_job_h', 314, 679, [R('GET 任务进度（轮询）', 12)], size=12, weight=700,
         fill=TEAL, max_width=186)
add_lines('tx_b_api_job', 314, 696, 15.5, 186, [
    [M('/api/reports/jobs/{jobId}', 11.5)],
    [M('/api/analysis/jobs/{jobId}', 11.5)],
], size=11.5)

# ---------------- column C: C++ services
add_shape('c1', 574, 206, 432, 124, CARD, TEAL, sw=1.8, rx=12)
add_text('tx_c1_title', 588, 229, [R('热榜采集线程 → 事件库')], size=17, weight=700, fill=INK, max_width=404)
add_lines('tx_c1', 588, 248, 16.5, 404, [
    [M('hotNewsApi'), R(' 后台线程：启动 1s 首刷；此后每整点 +1s 强制刷新')],
    [R('手动刷新：'), M('POST /api/hotnews/refresh'), R(' → '), M('requestRefresh()')],
    [M('refresh'), R(' 成功 → '), M('hotnews.json'), R(' → '), M('syncEventsFromHotNews()')],
    [R('→ '), M('eventManager.ingest'), R('：≥0.90 合并、0.60–0.90 记日志后仍新建')],
    [R('→ '), M('events.json'), R('；hook 末尾 '), M('eventAiService.schedule()'), R(' 入队')],
])

add_shape('c2', 574, 335, 432, 110, CARD, GOLD, sw=1.8, rx=12)
add_text('tx_c2_title', 588, 358, [R('事件 AI 研判 · eventAiService（15 worker）')], size=17, weight=700,
         fill=INK, max_width=404)
add_lines('tx_c2', 588, 377, 16.5, 404, [
    [M('schedule()'), R('：hook / 启动触发；候选 Top10 截前 '), M('AIEventTopN'), R('=60')],
    [R('队列 '), M('deque'), R(' + '), M('inQueue'), R('；'), M('AIEventConcurrency=15'), R(' 个 worker')],
    [M('eventManager.find'), R(' → '), M('titleAnalyzer'), R(' → '), M('prompts/event_ai_*.md')],
    [M('deepseek-v4.1-flash'), R(' → 校验 → '), M('ai/eventInsights.json')],
])

add_shape('c3', 574, 450, 432, 110, CARD, GOLD, sw=1.8, rx=12)
add_text('tx_c3_title', 588, 473, [R('评论分析 · analysisManager（单 worker）')], size=17, weight=700,
         fill=INK, max_width=404)
add_lines('tx_c3', 588, 492, 16.5, 404, [
    [M('POST /api/analysis/comments'), R(' → '), M('createJob()'), R(' → 202 jobId')],
    [R('先存 '), M('uploads/<jobId>.csv'), R('；全量解析（无 200 上限）→ '), M('corpus/')],
    [M('commentAnalyst'), R('：'), M('subq-savant-1.4-free'), R('（4M·全量一次送）')],
    [M('labels'), R(' 唯一全覆盖校验，否则重试 → '), M('commentInsights.json')],
])

add_shape('c4', 574, 565, 432, 110, CARD, GOLD, sw=1.8, rx=12)
add_text('tx_c4_title', 588, 588, [R('AI 舆情简报 · reportService 异步 job')], size=17, weight=700,
         fill=INK, max_width=404)
add_lines('tx_c4', 588, 607, 16.5, 404, [
    [M('POST /api/reports/generate'), R(' → 202 jobId；'), M('detach()'), R(' 后台生成')],
    [M('buildData'), R('：'), M('overview'), R('·'), M('eventsBuilder'), R('·'), M('keywords'), R('·'), M('热榜快照'), R('·评论聚合')],
    [R('流式'), M('deepseek-v4.1-flash'), R('；'), M('AIReportMaxTokens=20000'), R('，最多 2 次')],
    [R('校验/归档 '), M('reports.json'), R(' → done；失败模板回退 '), M('source=rules')],
])

add_shape('c5', 574, 680, 432, 80, CARD, TEAL, sw=1.8, rx=12)
add_text('tx_c5_title', 588, 702, [R('查询与状态输出（同步读缓存）')], size=17, weight=700, fill=INK,
         max_width=404)
add_lines('tx_c5', 588, 721, 15, 404, [
    [R('builder', 11.5), R('：', 11.5), M('overview·events·keywords·sources', 11.5), R('（同步）', 11.5)],
    [R('状态/归档：', 11.5), M('reportService.list()', 11.5), R(' · ', 11.5), M('hotNewsApi.status()', 11.5)],
    [M('eventAiService.progress()', 11.5), R('；均只读内存/缓存，不触发模型', 11.5)],
], size=11.5)

# ---------------- column D: external + storage
add_shape('d1', 1088, 206, 436, 124, VIOLET_L, VIOLET, sw=1.6, rx=12)
add_text('tx_d1_title', 1102, 230, [R('news.orz.ai · 热榜上游')], size=17, weight=700, fill=INK, max_width=408)
add_lines('tx_d1', 1102, 249, 17, 408, [
    [M('https://news.orz.ai/api/v1/dailynews/?platform=…')],
    [R('平台：'), M('weibo · zhihu · douyin · bilibili · baidu · cctv')],
    [R('超时 15s；失败保留旧缓存；冷却 60s 内手动刷新返回 429')],
    [R('刷新成功（≥1 平台）→ '), M('saveCache()'), R(' → '), M('RefreshHook')],
])

add_shape('d2', 1088, 335, 436, 210, VIOLET_L, VIOLET, sw=1.6, rx=12)
add_text('tx_d2_title', 1102, 358, [R('OpenCode 推理服务 · OpenAI 兼容 API')], size=17, weight=700,
         fill=INK, max_width=408)
add_text('tx_d2_l1', 1102, 378, [M('{AIBaseUrl}/chat/completions · Bearer $OPENCODE_API_KEY')],
         size=12.5, max_width=408)
add_text('tx_d2_l2', 1102, 395, [M('POST AIBaseUrl=https://opencode.ai/inference/go/openai/v1')],
         size=12.5, max_width=408)
add_rule('rule_d2_a', 1104, 404, 404, 1, LINE)
add_text('tx_d2_l3', 1102, 420, [M('AIModel = deepseek-v4.1-flash', bold=True, color=GOLD),
                                  R('  ← 事件研判 / 舆情简报')], size=12.5, max_width=408)
add_text('tx_d2_l4', 1102, 437, [R('事件研判：非流式 '), M('chat'), R('；'), M('AIRetry=8'),
                                  R('、'), M('AITimeoutSec=60')], size=12.5, max_width=408)
add_text('tx_d2_l5', 1102, 454, [R('简报：流式 '), M('chatStream'), R('；'),
                                  M('AIReportMaxTokens=20000'), R('（≤2 次尝试）')], size=12.5, max_width=408)
add_rule('rule_d2_b', 1104, 463.5, 404, 1, LINE)
add_text('tx_d2_l6', 1102, 479, [M('AICommentModel = subq-savant-1.4-free', bold=True, color=GOLD),
                                  R('（4M 上下文）')], size=12.5, max_width=408)
add_text('tx_d2_l7', 1102, 496, [R('评论：'), M('AICommentBatch=0'), R(' 全量送；'),
                                  M('AICommentMaxTokens=120000')], size=12.5, max_width=408)
add_text('tx_d2_l8', 1102, 513, [R('超时 600s / 总预算 3600s；'), M('labels'),
                                  R(' 唯一全覆盖校验，否则重试')], size=12.5, max_width=408)
add_text('tx_d2_l9', 1102, 530, [R('提示词 '), M('<dataPath>/prompts/*.md'),
                                  R('（缺则内置）；失败 → rules/模板')], size=12.5, max_width=408)

add_shape('d3', 1088, 550, 436, 210, STORAGE_FILL, STORAGE_STROKE, sw=1.6, rx=12, dash=True)
add_text('tx_d3_title', 1102, 573, [R('dataPath/ · 运行数据目录')], size=17, weight=700,
         fill=INK, max_width=408)
add_lines('tx_d3', 1102, 590, 15, 408, [
    [M('hotnews.json', 11.5), R(' — 热榜快照 + history（30 天）', 11.5)],
    [M('events.json', 11.5), R(' — 事件库（别名 / 排名历史 / 语料批次）', 11.5)],
    [M('corpus/<eventId>/<platform>.jsonl', 11.5), R(' — 评论语料（只追加）', 11.5)],
    [M('uploads/<jobId>.csv', 11.5), R(' — 上传 CSV 原始文件', 11.5)],
    [M('commentInsights.json', 11.5), R(' — 评论洞察（模型版 / 规则版）', 11.5)],
    [M('reports.json', 11.5), R(' — 舆情简报归档（新 → 旧）', 11.5)],
    [M('ai/eventInsights.json', 11.5), R(' — 事件 AI 研判缓存（eventId → ai）', 11.5)],
    [M('prompts/*.md', 11.5), R(' — 6 个外置提示词（system + user）', 11.5)],
    [M('config.json', 11.5), R(' — 端口 / 模型 / 超时；', 11.5), M('logs/log.txt', 11.5), R(' 运行日志', 11.5)],
], size=11.5)
add_text('tx_d3_note1', 1102, 730, [R('默认在仓库外：'), M('%LOCALAPPDATA%/PlugFoundry'), R(' 或 '), M('~/.PlugFoundry')],
         size=11.5, fill=MUTED, max_width=408)
add_text('tx_d3_note2', 1102, 746, [M('NEWS_ANALYZER_DATA_DIR'), R('（或 '), M('PLUGFOUNDRY_DATA_DIR'), R('）可重定向')],
         size=11.5, fill=MUTED, max_width=408)

# ---------------- edges
A_FRONT = (76, 206, 174, 120)
B_CF = (302, 206, 210, 74)
B_API = (302, 290, 210, 470)
A_ROLE = (76, 494, 174, 158)
C1 = (574, 206, 432, 124)
C2 = (574, 335, 432, 110)
C3 = (574, 450, 432, 110)
C4 = (574, 565, 432, 110)
C5 = (574, 680, 432, 80)
D1 = (1088, 206, 436, 124)
D2 = (1088, 335, 436, 210)
D3 = (1088, 550, 436, 210)

edge_box('e_browser_cf', 'a_front', A_FRONT, 'b_cf', B_CF, [(250, 236), (302, 236)], color=INK)
add_text('tx_lbl_https', 276, 228, [R('HTTPS', 11.5, weight=600)], size=11.5, weight=600, fill=INK,
         anchor='middle', max_width=44, cell_width=48)
edge_box('e_cf_api', 'b_cf', B_CF, 'b_api', B_API, [(407, 280), (407, 290)], color=VIOLET)
edge_box('e_api_browser', 'b_api', B_API, 'a_role', A_ROLE, [(302, 520), (250, 520)], color=INK)
add_text('tx_lbl_json', 276, 512, [R('JSON', 11.5, weight=600)], size=11.5, weight=600, fill=INK,
         anchor='middle', max_width=44, cell_width=48)
edge_box('e_api_collect', 'b_api', B_API, 'c1', C1, [(512, 300), (574, 300)], color=TEAL, dash=True)
add_text('tx_lbl_post_refresh', 543, 291, [R('POST 异步', 11.5, weight=600)], size=11.5, weight=600,
         fill=TEAL, anchor='middle', max_width=64, cell_width=68)
edge_box('e_api_comments', 'b_api', B_API, 'c3', C3, [(512, 505), (574, 505)], color=GOLD, dash=True)
add_text('tx_lbl_post_upload', 543, 496, [R('POST 入队', 11.5, weight=600)], size=11.5, weight=600,
         fill=GOLD, anchor='middle', max_width=64, cell_width=68)
edge_box('e_api_report', 'b_api', B_API, 'c4', C4, [(512, 608), (574, 608)], color=GOLD, dash=True)
add_text('tx_lbl_post_report', 543, 599, [R('POST 入队', 11.5, weight=600)], size=11.5, weight=600,
         fill=GOLD, anchor='middle', max_width=64, cell_width=68)
edge_box('e_api_query', 'b_api', B_API, 'c5', C5, [(512, 704), (574, 704)], color=TEAL)
add_text('tx_lbl_get', 543, 695, [R('GET 查询', 11.5, weight=600)], size=11.5, weight=600, fill=TEAL,
         anchor='middle', max_width=60, cell_width=64)
edge_box('e_query_api', 'c5', C5, 'b_api', B_API, [(574, 742), (512, 742)], color=INK)
add_text('tx_lbl_json_out', 543, 734, [R('JSON', 11.5, weight=600)], size=11.5, weight=600, fill=INK,
         anchor='middle', max_width=44, cell_width=48)
edge_box('e_collect_news', 'c1', C1, 'd1', D1, [(1006, 268), (1088, 268)], color=VIOLET)
add_text('tx_lbl_news', 1047, 259, [R('热榜 HTTPS', 11.5, weight=600)], size=11.5, weight=600, fill=VIOLET,
         anchor='middle', max_width=78, cell_width=82)
edge_box('e_eventai_model', 'c2', C2, 'd2', D2, [(1006, 390), (1088, 390)], color=GOLD)
add_text('tx_lbl_model1', 1047, 381, [R('模型调用', 11.5, weight=600)], size=11.5, weight=600, fill=GOLD,
         anchor='middle', max_width=78, cell_width=82)
edge_box('e_comment_model', 'c3', C3, 'd2', D2, [(1006, 505), (1088, 505)], color=GOLD)
add_text('tx_lbl_model2', 1047, 496, [R('模型调用', 11.5, weight=600)], size=11.5, weight=600, fill=GOLD,
         anchor='middle', max_width=78, cell_width=82)
edge_box('e_report_model', 'c4', C4, 'd2', D2,
         [(1006, 590), (1056, 590), (1056, 528), (1088, 528)], color=GOLD)
add_text('tx_lbl_model3', 1030, 545, [R('流式模型', 11.5, weight=600)], size=11.5, weight=600, fill=GOLD,
         anchor='middle', max_width=70, cell_width=74)
edge_box('e_report_store', 'c4', C4, 'd3', D3, [(1006, 640), (1088, 640)], color=STORAGE_STROKE)
add_text('tx_lbl_archive', 1047, 631, [R('归档', 11.5, weight=600)], size=11.5, weight=600,
         fill=STORAGE_STROKE, anchor='middle', max_width=44, cell_width=48)
edge_box('e_store_query', 'd3', D3, 'c5', C5, [(1088, 724), (1006, 724)], color=STORAGE_STROKE)
add_text('tx_lbl_read', 1047, 715, [R('读取', 11.5, weight=600)], size=11.5, weight=600,
         fill=STORAGE_STROKE, anchor='middle', max_width=44, cell_width=48)

# ---------------- bottom note bar + footer
add_shape('note_bar', 64, 784, 1472, 36, CARD, LINE, sw=1.2, rx=18, kind='pill')
add_text('tx_note', 88, 807, [
    R('读图：', bold=True, color=INK),
    R('实线 = 请求 / 同步调用 / 读取；虚线 = 异步任务入队（202）或后台派发；灰虚线 = dataPath/ 存储。'),
    R('单进程托管全部服务，无预警链路；AI key 只在服务端环境变量。'),
], size=12.5, fill=BODY, max_width=1432)
add_rule('rule_footer', 64, 844, 1472, 1)
add_text('tx_footer_left', 64, 865, [R('观澜 GUANLAN · 2026-12 · 可编辑矢量图（draw.io / SVG）')],
         size=12.5, fill=MUTED, max_width=900)
add_text('tx_footer_right', 1536, 865, [R('图 05 · 系统总体架构与部署拓扑 · 05 / 06')],
         size=12.5, fill=MUTED, anchor='end', max_width=520)


# ---------------------------------------------------------------- SVG output
def build_svg() -> etree._Element:
    ns = 'http://www.w3.org/2000/svg'
    svg = etree.Element('svg', nsmap={None: ns}, width=str(W), height=str(H), viewBox=f'0 0 {W} {H}')
    svg.set('role', 'img')
    svg.set('aria-label', '05 观澜 GUANLAN 系统总体架构与部署拓扑')
    title = etree.SubElement(svg, 'title')
    title.text = '观澜 GUANLAN 系统总体架构与部署拓扑'
    desc = etree.SubElement(svg, 'desc')
    desc.text = ('四列架构：用户浏览器（frontend 静态资源、hash 路由、只读展示与上传）→ HTTP/JSON API'
                 '（Cloudflare Tunnel → main.cpp httplib:8080）→ C++ 服务层与后台线程（hotNewsApi 采集、'
                 'eventAiService 15 worker、analysisManager 单 worker 评论队列、reportService 异步简报 job、'
                 'builder 查询拼装）→ 外部依赖与本地存储（news.orz.ai、OpenCode 推理 deepseek-v4.1-flash / '
                 'subq-savant-1.4-free、dataPath/ 运行数据目录（默认在仓库外，可用 NEWS_ANALYZER_DATA_DIR 重定向））。')
    defs = etree.SubElement(svg, 'defs')
    marker_colors = {'ink': INK, 'teal': TEAL, 'gold': GOLD, 'violet': VIOLET,
                     'green': GREEN, 'muted': STORAGE_STROKE}
    for name, color in marker_colors.items():
        marker = etree.SubElement(defs, 'marker', id=f'arrow-{name}', viewBox='0 0 10 10',
                                  refX='9', refY='5', markerWidth='4.4', markerHeight='4.4',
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
            attrs['stroke-dasharray'] = '6 4'
        etree.SubElement(g_shapes, 'rect', **attrs)
    g_edges = etree.SubElement(svg, 'g', id='edges', fill='none', stroke_linejoin='round', stroke_linecap='round')
    marker_names = {INK: 'ink', TEAL: 'teal', GOLD: 'gold', VIOLET: 'violet',
                    GREEN: 'green', STORAGE_STROKE: 'muted'}
    for e in EDGES:
        d = 'M ' + ' L '.join(f'{x:g},{y:g}' for x, y in e['pts'])
        attrs = {'d': d, 'stroke': e['color'], 'stroke-width': f"{e['width']:g}", 'data-edge': e['id']}
        if e['dash']:
            attrs['stroke-dasharray'] = '6 5'
        if e['arrow']:
            attrs['marker-end'] = f"url(#arrow-{marker_names.get(e['color'], 'ink')})"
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
                           agent='GUANLAN 17w system_architecture.py', version='24.7.17', type='device')
    diagram = etree.SubElement(mxfile, 'diagram', id=PREFIX, name='05 系统总体架构与部署拓扑')
    model = etree.SubElement(diagram, 'mxGraphModel', dx='1600', dy='900', grid='0', gridSize='10',
                             guides='1', tooltips='1', connect='1', arrows='1', fold='1', page='1',
                             pageScale='1', pageWidth='1600', pageHeight='900', math='0', shadow='0')
    root = etree.SubElement(model, 'root')
    etree.SubElement(root, 'mxCell', id='0')
    etree.SubElement(root, 'mxCell', id='1', parent='0')
    for s in SHAPES:
        if s['kind'] == 'rule':
            style = f"rounded=0;html=1;fillColor={s['fill']};strokeColor=none;"
        elif s['kind'] == 'pill':
            style = (f"rounded=1;whiteSpace=wrap;html=1;arcSize=50;fillColor={s['fill']};"
                     f"strokeColor={s['stroke']};strokeWidth={s['sw']:g};")
        else:
            style = (f"rounded=1;whiteSpace=wrap;html=1;arcSize=12;fillColor={s['fill']};"
                     f"strokeColor={s['stroke']};strokeWidth={s['sw']:g};")
        if s['dash']:
            style += 'dashed=1;dashPattern=6 4;'
        cell = etree.SubElement(root, 'mxCell', id=s['id'], value='', style=style, vertex='1', parent='1')
        etree.SubElement(cell, 'mxGeometry', x=f"{s['x']:g}", y=f"{s['y']:g}",
                         width=f"{s['w']:g}", height=f"{s['h']:g}", **{'as': 'geometry'})
    for t in TEXTS:
        value = drawio_html(t['runs'], t['size'], t['weight'], t['fill'])
        cell_w = t['cell_width'] if t['cell_width'] else (t['width'] + 16)
        if t['anchor'] == 'start':
            gx = t['x']
        elif t['anchor'] == 'middle':
            gx = t['x'] - cell_w / 2
        else:
            gx = t['x'] - cell_w
        gy = t['y'] - t['size'] * 0.86
        cell_h = t['size'] * 1.45
        style = ('text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=top;'
                 'whiteSpace=wrap;rounded=0;spacing=0;spacingTop=0;spacingBottom=0;spacingLeft=0;spacingRight=0;'
                 f'fontFamily={DRAWIO_CJK};fontSize={t["size"]:g};fontColor={t["fill"]};')
        cell = etree.SubElement(root, 'mxCell', id=t['id'], value=value, style=style, vertex='1', parent='1')
        etree.SubElement(cell, 'mxGeometry', x=f'{gx:.2f}', y=f'{gy:.2f}',
                         width=f'{cell_w:.2f}', height=f'{cell_h:.2f}', **{'as': 'geometry'})
    for e in EDGES:
        style = ('edgeStyle=orthogonalEdgeStyle;rounded=1;orthogonalLoop=1;jettySize=auto;html=1;'
                 f"strokeColor={e['color']};strokeWidth={e['width']:g};startArrow=none;"
                 'endArrow=block;endFill=1;endSize=7;')
        if e['dash']:
            style += 'dashed=1;dashPattern=6 5;'
        if e['exit'] is not None:
            style += f'exitX={e["exit"][0]:.5f};exitY={e["exit"][1]:.5f};exitDx=0;exitDy=0;'
        if e['entry'] is not None:
            style += f'entryX={e["entry"][0]:.5f};entryY={e["entry"][1]:.5f};entryDx=0;entryDy=0;'
        cell = etree.SubElement(root, 'mxCell', id=e['id'], value='', style=style, edge='1',
                                parent='1', source=e['src'], target=e['dst'])
        geom = etree.SubElement(cell, 'mxGeometry', relative='1', **{'as': 'geometry'})
        inner = [(x, y) for x, y in e['pts'][1:-1]]
        if inner:
            arr = etree.SubElement(geom, 'Array', **{'as': 'points'})
            for x, y in inner:
                etree.SubElement(arr, 'mxPoint', x=f'{x:g}', y=f'{y:g}')
    return mxfile


# ---------------------------------------------------------------- validation
def validate(svg_path: Path, drawio_path: Path) -> dict:
    report: dict = {}
    svg_doc = etree.parse(str(svg_path))
    svg_root = svg_doc.getroot()
    ns = {'s': 'http://www.w3.org/2000/svg'}
    report['svg_viewBox'] = svg_root.get('viewBox')
    report['svg_width'] = svg_root.get('width')
    report['svg_height'] = svg_root.get('height')
    report['svg_images'] = len(svg_root.findall('.//s:image', ns))
    report['svg_foreignObjects'] = len(svg_root.findall('.//s:foreignObject', ns))
    report['svg_rects'] = len(svg_root.findall('.//s:rect', ns))
    report['svg_paths'] = len(svg_root.findall('.//s:path', ns))
    report['svg_texts'] = len(svg_root.findall('.//s:text', ns))
    report['svg_tspans'] = len(svg_root.findall('.//s:tspan', ns))
    sizes = []
    for el in svg_root.iter():
        fs = el.get('font-size')
        if fs:
            sizes.append(float(fs))
    report['svg_min_font_px'] = min(sizes) if sizes else None
    report['svg_markers'] = len(svg_root.findall('.//s:marker', ns))
    ids = {el.get('id') for el in svg_root.iter() if el.get('id')}
    missing_markers = []
    for el in svg_root.iter():
        me = el.get('marker-end')
        if me and me.startswith('url(#') and me[5:-1] not in ids:
            missing_markers.append(me)
    report['svg_missing_markers'] = missing_markers
    raw = svg_path.read_bytes()
    report['svg_has_bitmap_ref'] = (b'data:image' in raw or b'base64' in raw or b'href=' in raw)
    # text extents (estimated with PIL) must stay inside the canvas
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
    # edge endpoints inside canvas
    report['edge_out_of_canvas'] = [e['id'] for e in EDGES
                                    if any(x < 0 or x > W or y < 0 or y > H for x, y in e['pts'])]

    drawio_doc = etree.parse(str(drawio_path))
    droot = drawio_doc.getroot()
    report['drawio_root'] = droot.tag
    cells = droot.findall('.//mxCell')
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
    report['width_overflows'] = OVERFLOWS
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
    profile = tempfile.mkdtemp(prefix='guanlan-edge-')
    uri = 'file:///' + str(svg_path.resolve()).replace('\\', '/')
    cmd = [edge, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--no-first-run',
           '--disable-extensions', '--disable-features=msEdgeFirstRunExperience',
           '--force-device-scale-factor=1', f'--user-data-dir={profile}',
           '--window-size=1600,1000', f'--screenshot={png_path}', uri]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=90)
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
            if im.size != (W, H):
                cropped = im.crop((0, 0, W, H))
                cropped.save(png_path)
                detail += f'; cropped {im.size} -> {cropped.size}'
            else:
                detail += '; size 1600x900'
    except Exception as exc:
        detail += f'; PIL check failed: {exc}'
    return detail


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    svg = build_svg()
    drawio = build_drawio()
    svg_path = OUT_DIR / f'{PREFIX}.svg'
    drawio_path = OUT_DIR / f'{PREFIX}.drawio'
    png_path = OUT_DIR / f'{PREFIX}.png'
    # NOTE: no pretty_print for SVG - whitespace between <tspan>s would be preserved.
    svg_path.write_bytes(etree.tostring(svg, xml_declaration=True, encoding='UTF-8'))
    drawio_path.write_bytes(etree.tostring(drawio, xml_declaration=True, encoding='UTF-8', pretty_print=True))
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
