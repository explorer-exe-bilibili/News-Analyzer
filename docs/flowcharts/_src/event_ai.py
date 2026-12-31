#!/usr/bin/env python3
"""Generate the Week 17 editable vector diagram 04-event-ai-flow.

Outputs (docs/flowcharts/):
  04-event-ai-flow.drawio  - editable mxfile (shapes / text / edges separate)
  04-event-ai-flow.svg     - equivalent pure-vector SVG (1600x900)
  04-event-ai-flow.png     - Edge headless preview (1600x900)

Usage:  python docs/flowcharts/_src/event_ai.py
Facts checked against HEAD 394963c on 2026-12-31:
  server/src/ai/eventAi.cpp, server/include/ai/eventAi.h, server/src/main.cpp,
  server/src/builder/eventsBuilder.cpp, server/src/ai/aiClient.cpp,
  server/src/core/defaultConfig.cpp, frontend/assets/js/app.js,
  server/src/core/base.cpp (dataPath), repo data/prompts/event_ai_*.md templates
  (runtime loads dataPath/prompts/ and caches dataPath/ai/eventInsights.json).
  See _notes/04-event-ai-flow.notes.md.
"""
from __future__ import annotations

import html
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / 'docs' / 'flowcharts'
PREFIX = '04-event-ai-flow'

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


def R(text: str, **kw) -> dict:
    d = {'text': text, 'mono': False, 'size': None, 'bold': False, 'color': None}
    d.update(kw)
    return d


def M(text: str, size: float | None = None, **kw) -> dict:
    d = {'text': text, 'mono': True, 'size': size, 'bold': False, 'color': None}
    d.update(kw)
    return d


def _run_size(r: dict, default_size: float) -> float:
    if r.get('size'):
        return float(r['size'])
    if r.get('mono'):
        return min(float(default_size), 12.0)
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


# ---------------------------------------------------------------- scene helpers
def add_shape(sid: str, x: float, y: float, w: float, h: float, fill: str, stroke: str,
              sw: float = 1.8, rx: float = 14, dash: bool = False, kind: str = 'card'):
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


def add_edge(eid: str, src: str, dst: str, pts: list[tuple[float, float]],
             exit: tuple[float, float] | None = None, entry: tuple[float, float] | None = None,
             color: str = INK, width: float = 2.0, dash: bool = False, arrow: bool = True):
    EDGES.append({'id': eid, 'src': src, 'dst': dst, 'pts': [(float(a), float(b)) for a, b in pts],
                  'exit': exit, 'entry': entry, 'color': color, 'width': width,
                  'dash': dash, 'arrow': arrow})


# ---------------------------------------------------------------- build the scene
add_rule('rule_header', 64, 124, 1472, 1)

# header
add_text('tx_eyebrow', 64, 42, [R('EVENT INTELLIGENCE · BACKGROUND QUEUE', color=TEAL, bold=True)],
         size=12, weight=700, fill=TEAL, ls=2.2)
add_text('tx_title', 64, 84, [R('事件 AI 研判后台队列')], size=38, weight=700, fill=INK,
         max_width=1150)
add_text('tx_subtitle', 64, 110, [R('热榜刷新或服务启动后，将当前各平台 Top10 事件截前 60 个入队；15 个 worker 并发调用 deepseek-v4.1-flash 生成研判并缓存，GET 只读，失败降级规则模板。')],
         size=15, fill=BODY, max_width=1250)
add_shape('pill_week', 1336, 32, 200, 34, CARD, LINE, sw=1.2, rx=17, kind='pill')
add_text('tx_week', 1436, 53.5, [R('第17周 · 系统分析')], size=13, weight=600, fill=INK,
         anchor='middle', max_width=184, cell_width=184)

# ---------------- band 1: trigger + schedule
add_shape('trigger', 64, 136, 282, 104, BLUE_L, BLUE, sw=1.8, rx=14)
add_text('tx_trigger_title', 82, 160, [R('① 触发：热榜刷新 / 启动')], size=17, weight=700, fill=INK, max_width=246)
add_text('tx_trigger_l1', 82, 182, [M('hot.setRefreshHook'), R('：热榜同步完成后')], max_width=246)
add_text('tx_trigger_l2', 82, 200, [R('main：'), M('hot.init()'), R(' 成功后 '), M('start()')], max_width=246)
add_text('tx_trigger_l3', 82, 218, [R('→ '), M('schedule()'), R('（启动时也会调用）')], max_width=246)

add_shape('schedule', 384, 136, 1152, 104, CARD, TEAL, sw=1.8, rx=14)
add_text('tx_schedule_title', 402, 160, [R('② 事件 AI 排队 '), M('eventAiService::schedule()', 13)],
         size=17, weight=700, fill=INK, max_width=1116)
add_shape('step_build', 404, 174, 380, 56, TEAL_L, TEAL, sw=1.2, rx=10)
add_shape('step_topn', 800, 174, 320, 56, TEAL_L, TEAL, sw=1.2, rx=10)
add_shape('step_enq', 1136, 174, 380, 56, TEAL_L, TEAL, sw=1.2, rx=10)
add_text('tx_step_build_1', 418, 193, [M('buildTopList(10)'), R(' → '), M('resolveTitles')],
         size=12.5, weight=600, fill=INK, max_width=352)
add_text('tx_step_build_2', 418, 213, [R('当前快照各平台前 10（最多 60）→ 事件 id')],
         size=12.5, fill=BODY, max_width=352)
add_text('tx_step_topn_1', 814, 193, [R('截前 '), M('AIEventTopN'), R('（默认 60）')],
         size=12.5, weight=600, fill=INK, max_width=292)
add_text('tx_step_topn_2', 814, 213, [R('0=关闭；-1=全部候选（仍 ≤60）')],
         size=12.5, fill=BODY, max_width=292)
add_text('tx_step_enq_1', 1150, 193, [R('过滤后入队 '), M('queue.push_back')],
         size=12.5, weight=600, fill=INK, max_width=352)
add_text('tx_step_enq_2', 1150, 213, [R('已有 '), M('source=model'), R(' 或 '), M('inQueue'),
                                          R(' 跳过；'), M('notify_all()'), R(' 唤醒')],
         size=12.5, fill=BODY, max_width=352)

# ---------------- band 2: queue + 15 workers
add_text('tx_workers_heading', 1536, 266,
         [R('③ 15 个 worker 并发消费 · '), M('AIEventConcurrency', 12.5), R(' 默认 15（clamp 1~32）')],
         size=15, weight=700, fill=INK, anchor='end', max_width=1000)
add_shape('queue_pill', 88, 276, 256, 36, TEAL, TEAL, sw=1.4, rx=18, kind='pill')
add_text('tx_queue_pill', 216, 298.5, [M('queue · inQueue · roundIds · mtx', 12, bold=True, color='#FFFFFF')],
         size=12, weight=700, fill='#FFFFFF', anchor='middle', max_width=232, cell_width=232)
add_text('tx_queue_note1', 360, 292, [R('schedule() 加锁入队后立即返回；worker 在 '), M('wakeCv'), R(' 上等待')],
         size=12.5, fill=MUTED, max_width=1000)
add_text('tx_queue_note2', 360, 310, [R('AI 未启用或 '), M('AIEventTopN=0'), R(' 时 '), M('schedule()'), R(' 直接 return')],
         size=12.5, fill=MUTED, max_width=1000)

NODE_Y, NODE_W, NODE_H = 332, 256, 156
NODE_X = [88, 380, 672, 964, 1256]
for i, x in enumerate(NODE_X, start=1):
    fill, stroke = (GOLD_L, GOLD) if i == 4 else (TEAL_L, TEAL)
    add_shape(f'm{i}', x, NODE_Y, NODE_W, NODE_H, fill, stroke, sw=1.8, rx=14)

def node_texts(i: int, title_runs: list[dict], lines: list[list[dict]]):
    x = NODE_X[i - 1] + 12
    add_text(f'tx_m{i}_title', x, NODE_Y + 25, title_runs, size=17, weight=700, fill=INK, max_width=NODE_W - 24)
    for j, runs in enumerate(lines, start=1):
        add_text(f'tx_m{i}_l{j}', x, NODE_Y + 46 + 18 * (j - 1), runs, max_width=NODE_W - 24)

node_texts(1, [R('3a', color=TEAL, bold=True), R(' · worker 取件')], [
    [M('wakeCv.wait(lock, running')],
    [M('  || !queue.empty())')],
    [R('队首 '), M('pop_front'), R('，'), M('++runningCount')],
    [M('requestInsight(eventId, insight)', 11.5)],
    [R('catch 仅记日志；'), M('ok'), R(' 才写回并 '), M('save()')],
])
node_texts(2, [R('3b', color=TEAL, bold=True), R(' · 读事件 + 标题分析')], [
    [M('eventManager::find(eventId, item)', 11.5)],
    [R('失败或 '), M('title.empty()'), R(' → return false')],
    [M('rank = rankHistory.back().rank')],
    [M('titleAnalyzer::analyze(title)')],
    [R('→ report.category / report.keywords')],
])
node_texts(3, [R('3c', color=TEAL, bold=True), R(' · 组装提示词')], [
    [M('systemPrompt()')],
    [M('← dataPath/prompts/event_ai_*.md', 11.5)],
    [M('buildUserPrompt(item,rank,report)', 11.5)],
    [R('占位符：标题/摘要/分类/关键词/')],
    [R('平台/排名/首次/最近')],
    [R('文件缺失/空白 → 内置 / 旧行式默认')],
])
node_texts(4, [R('3d', color=TEAL, bold=True), R(' · 调用模型（非流式）')], [
    [M('aiClient::chat(messages,900,0.4)', 11.5)],
    [R('模型 '), M('AIModel=deepseek-v4.1-flash', 11.5)],
    [M('…/chat/completions stream=false', 11.5)],
    [M('system + user'), R(' 一次返回完整回复')],
    [R('失败按 '), M('AIRetry'), R('（默认 8）重试')],
])
node_texts(5, [R('3e', color=TEAL, bold=True), R(' · 解析 + 校验')], [
    [M('extractJson(result.content, doc)', 11.5)],
    [M('validateInsight(doc)', 11.5)],
    [R('headline/summary 非空；insights/')],
    [R('suggestions 须为非空字符串数组；')],
    [M('confidence'), R(' 取 0..100 整数；')],
    [M('responseWindow', 11.5), R(' 缺省补「24 小时」')],
])

# ---------------- row 3: fallback / write-back / cache
add_shape('fallback', 64, 524, 496, 126, RED_L, RED, sw=1.8, rx=14)
add_text('tx_fallback_title', 82, 549, [R('4a', color=RED, bold=True), R(' 失败回退 '), M('ruleFallback(item, rank, report)', 12.5)],
         size=17, weight=700, fill=INK, max_width=460)
for j, runs in enumerate([
    [R('触发：chat 失败、extractJson 失败或校验不通过')],
    [R('headline=标题（≤72 B）、summary（≤360 B）；')],
    [R('insights=平台·排名/关键词/降级说明；suggestions 2 条')],
    [R('confidence=30、responseWindow=24 小时、source=rules')],
    [R('规则版也写入 items；source≠model → 下轮 schedule 重试')],
], start=1):
    add_text(f'tx_fallback_l{j}', 82, 569 + 17.5 * (j - 1), runs, max_width=460)

add_shape('writeback', 1046, 524, 490, 126, TEAL_L, TEAL, sw=1.8, rx=14)
add_text('tx_writeback_title', 1064, 549,
         [R('4b', color=TEAL, bold=True), R(' 写回 '), M('items'), R(' + '), M('save()'), R('（两路 ok 都写）')],
         size=17, weight=700, fill=INK, max_width=454)
for j, runs in enumerate([
    [R('成功：'), M('source=model'), R('、'), M('generatedAt'), R('、'), M('erase("model")')],
    [R('mtx 内：'), M('--runningCount'), R('、'), M('inQueue.erase(id)'), R('、'), M('lastUpdated')],
    [R('ok → '), M('items[id]=insight'), R('；解锁后 '), M('if (ok) save()')],
    [R('save()：mtx 内序列化 → 写 '), M('.tmp'), R(' → '), M('rename'), R(' 替换')],
    [R('requestInsight=false 时不写回，仅清 inQueue')],
], start=1):
    add_text(f'tx_writeback_l{j}', 1064, 569 + 17.5 * (j - 1), runs, max_width=454)

add_shape('cache', 596, 524, 414, 126, STORAGE_FILL, STORAGE_STROKE, sw=1.6, rx=14, dash=True)
add_text('tx_cache_title', 614, 549, [R('缓存 '), M('dataPath/ai/eventInsights.json', 12.5)],
         size=17, weight=700, fill=INK, max_width=378)
add_text('tx_cache_l1', 614, 569, [M('{ model, updatedAt, items: { eventId → ai } }', 11.5)], max_width=378)
add_text('tx_cache_l2', 614, 586.5, [R('init() 启动时载入既有缓存；模型版不重复调用')], max_width=378)
add_text('tx_cache_l3', 614, 604, [R('items[id] 即事件 ai 字段，附 source / generatedAt')], max_width=378)

# ---------------- row 4: HTTP output + progress
add_shape('output', 64, 662, 836, 114, GREEN_L, GREEN, sw=1.8, rx=14)
add_text('tx_output_title', 82, 687, [R('⑤ HTTP 输出：'), M('event.ai'), R('（只读缓存）')],
         size=17, weight=700, fill=INK, max_width=800)
for j, runs in enumerate([
    [M('eventsBuilder::buildCard：ai = eventAiService::get(id)', 11.5)],
    [R('非空才 '), M('card["ai"]=ai'), R('；'), M('GET /api/events'), R('（默认 Top10）与 '), M('/api/events/:id')],
    [R('前端：「AI 态势研判」、规则版标签；无缓存显示「暂无 AI 研判」')],
    [R('HTTP 请求只读 items，不触发模型调用、不阻塞后台队列')],
], start=1):
    add_text(f'tx_output_l{j}', 82, 707 + 18 * (j - 1), runs, max_width=800)

add_shape('progress', 936, 662, 600, 114, BLUE_L, BLUE, sw=1.8, rx=14)
add_text('tx_progress_title', 954, 687,
         [R('⑥ 进度 '), M('GET /api/ai/status'), R(' → '), M('progress()')],
         size=17, weight=700, fill=INK, max_width=564)
for j, runs in enumerate([
    [R('total=roundIds.size；done=source=model；degraded=非 model 缓存')],
    [R('running=runningCount；pending=仍在 queue 的本轮候选')],
    [R('failed=max(0, total−done−degraded−pending−running)')],
    [R('总览/事件页：enabled && topN>0 && (pending>0||running>0) 每 3 秒轮询')],
], start=1):
    add_text(f'tx_progress_l{j}', 954, 707 + 18 * (j - 1), runs, max_width=564)

# ---------------- boundary note + footer
add_shape('note_bar', 64, 786, 1472, 46, CARD, LINE, sw=1.2, rx=12)
add_text('tx_note', 88, 802, [
    R('边界：', bold=True, color=INK),
    R('事件 AI 是后台缓存任务（非逐 token 流式）；仅 '), M('source=model'),
    R(' 视为已缓存，规则版下轮自动重试；'), M('AIEventTopN=0'), R(' 关闭、'), M('-1'),
    R(' 取全部候选（≤60）；HTTP 只读缓存。'),
], size=12.5, fill=BODY, max_width=1432)
add_text('tx_note_path', 88, 820, [
    R('路径：', bold=True, color=INK),
    R('运行时提示词与 ai 缓存都在 '), M('dataPath/'),
    R(' 下（默认在仓库外：Windows 为 %LOCALAPPDATA%，Linux 为 ~，可由 '),
    M('NEWS_ANALYZER_DATA_DIR'), R(' 覆盖）；仓库 '), M('data/'), R(' 只保留 prompts 模板。'),
], size=12.5, fill=BODY, max_width=1432)
add_rule('rule_footer', 64, 846, 1472, 1)
add_text('tx_footer_left', 64, 866, [R('观澜 GUANLAN · 2026-12 · 可编辑矢量图（draw.io / SVG）')],
         size=12.5, fill=MUTED, max_width=900)
add_text('tx_footer_right', 1536, 866, [R('图 04 · 事件 AI 研判后台队列 · 04 / 06')],
         size=12.5, fill=MUTED, anchor='end', max_width=400)

# ---------------- edges
add_edge('e_trigger_schedule', 'trigger', 'schedule', [(346, 188), (384, 188)],
         exit=(1, 0.5), entry=(0, 0.5), color=INK)
add_edge('e_build_topn', 'step_build', 'step_topn', [(784, 202), (800, 202)],
         exit=(1, 0.5), entry=(0, 0.5), color=TEAL)
add_edge('e_topn_enqueue', 'step_topn', 'step_enq', [(1120, 202), (1136, 202)],
         exit=(1, 0.5), entry=(0, 0.5), color=TEAL)
add_edge('e_schedule_queue', 'schedule', 'queue_pill',
         [(430, 240), (430, 262), (216, 262), (216, 276)],
         exit=((430 - 384) / 1152, 1.0), entry=(0.5, 0.0), color=TEAL, dash=True)
add_edge('e_queue_m1', 'queue_pill', 'm1', [(216, 312), (216, 332)],
         exit=(0.5, 1.0), entry=(0.5, 0.0), color=TEAL, dash=True)
for i in range(1, 5):
    add_edge(f'e_m{i}_m{i+1}', f'm{i}', f'm{i+1}',
             [(NODE_X[i - 1] + NODE_W, NODE_Y + NODE_H / 2), (NODE_X[i], NODE_Y + NODE_H / 2)],
             exit=(1.0, 0.5), entry=(0.0, 0.5), color=INK)
add_edge('e_m4_fallback', 'm4', 'fallback',
         [(1092, 488), (1092, 506), (330, 506), (330, 524)],
         exit=(0.5, 1.0), entry=((330 - 64) / 496, 0.0), color=RED)
add_edge('e_m5_fallback', 'm5', 'fallback',
         [(1300, 488), (1300, 511), (450, 511), (450, 524)],
         exit=((1300 - 1256) / 256, 1.0), entry=((450 - 64) / 496, 0.0), color=RED)
add_edge('e_m5_writeback', 'm5', 'writeback', [(1450, 488), (1450, 524)],
         exit=((1450 - 1256) / 256, 1.0), entry=((1450 - 1046) / 490, 0.0), color=GREEN)
add_edge('e_writeback_cache', 'writeback', 'cache', [(1046, 588), (1010, 588)],
         exit=(0.0, (588 - 524) / 126), entry=(1.0, (588 - 524) / 126), color=INK)
add_edge('e_cache_output', 'cache', 'output', [(803, 650), (803, 662)],
         exit=(0.5, 1.0), entry=((803 - 64) / 836, 0.0), color=STORAGE_STROKE)

# edge labels (independent text cells, placed clear of the lines)
add_text('tx_lbl_enqueue', 330, 255, [R('入队（异步）')], size=11.5, weight=600, fill=TEAL,
         anchor='middle', max_width=120, cell_width=120)
add_text('tx_lbl_write', 1028, 581, [R('写入')], size=11.5, weight=600, fill=MUTED,
         anchor='middle', max_width=36, cell_width=36)
add_text('tx_lbl_pass', 1442, 511, [R('通过 → source=model')], size=11.5, weight=700, fill=GREEN,
         anchor='end', max_width=200)


# ---------------------------------------------------------------- SVG output
def svg_tag(tag: str, **attrs):
    el = etree.Element(tag)
    for k, v in attrs.items():
        if v is None:
            continue
        el.set(k.replace('_', '-'), str(v))
    return el


def build_svg() -> etree._Element:
    ns = 'http://www.w3.org/2000/svg'
    svg = etree.Element('svg', nsmap={None: ns}, width=str(W), height=str(H), viewBox=f'0 0 {W} {H}')
    svg.set('role', 'img')
    svg.set('aria-label', '04 事件 AI 研判后台队列流程图')
    title = etree.SubElement(svg, 'title')
    title.text = '事件 AI 研判后台队列'
    desc = etree.SubElement(svg, 'desc')
    desc.text = ('热榜刷新或启动触发 eventAiService::schedule()，截前 AIEventTopN（默认 60）个事件入队；'
                 '15 个 worker 并发调用 aiClient::chat(deepseek-v4.1-flash, 900, 0.4) 生成研判，'
                 '成功写 source=model，失败回退 source=rules，缓存 dataPath/ai/eventInsights.json，'
                 'HTTP 只读 event.ai，GET /api/ai/status 提供进度。')
    defs = etree.SubElement(svg, 'defs')
    marker_colors = {'ink': INK, 'teal': TEAL, 'red': RED, 'green': GREEN, 'muted': STORAGE_STROKE}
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
    marker_names = {INK: 'ink', TEAL: 'teal', RED: 'red', GREEN: 'green', STORAGE_STROKE: 'muted'}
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
                           agent='GUANLAN 17w event_ai.py', version='24.7.17', type='device')
    diagram = etree.SubElement(mxfile, 'diagram', id=PREFIX, name='04 事件 AI 研判后台队列')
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
                 f'strokeColor={e["color"]};strokeWidth={e["width"]:g};startArrow=none;'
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
    # every visible marker must resolve to a defined marker id
    ids = {el.get('id') for el in svg_root.iter() if el.get('id')}
    missing_markers = []
    for el in svg_root.iter():
        me = el.get('marker-end')
        if me and me.startswith('url(#') and me[5:-1] not in ids:
            missing_markers.append(me)
    report['svg_missing_markers'] = missing_markers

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
    report['drawio_missing_geometry'] = [c.get('id') for c in cells if c.get('vertex') == '1' and c.find('mxGeometry') is None]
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
    # NOTE: no pretty_print here - indentation whitespace between <tspan>s would be
    # preserved by xml:space='preserve' and rendered as extra spaces.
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
