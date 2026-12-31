#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""观澜 GUANLAN 第17周 · 02 评论 CSV 上传 → 规则 / 模型分析 → 洞察持久化与解锁

生成 docs/flowcharts/02-comment-analysis-flow.svg 与 .drawio（同源布局），
可选 --png 调用 Edge headless 截图。图中以 ~ 包裹的片段按等宽代码样式渲染。
事实与行号核对见 docs/flowcharts/_notes/02-comment-analysis-flow.notes.md。

用法：python comment_analysis.py [--png]
"""

from __future__ import annotations

import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'docs' / 'flowcharts'
SVG_PATH = OUT / '02-comment-analysis-flow.svg'
DRAWIO_PATH = OUT / '02-comment-analysis-flow.drawio'
PNG_PATH = OUT / '02-comment-analysis-flow.png'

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
    'teal': (C['teal_bg'], C['teal'], False),
    'blue': (C['blue_bg'], C['blue'], False),
    'gold': (C['gold_bg'], C['gold'], False),
    'violet': (C['violet_bg'], C['violet'], False),
    'red': (C['red_bg'], C['red'], False),
    'created': (C['green_bg'], C['green'], False),
    'store': (C['store_bg'], C['store'], True),
    'note': (C['card'], C['muted'], True),
}

# ---------------------------------------------------------------- layout --

LANES = [
    dict(id='lane1', y=130, h=160, tint=C['blue_bg'], accent=C['blue'], label='① 上传',
         mono='analysisJob',
         lines=['POST CSV', '202 jobId', 'queue 队列', '700ms 轮询']),
    dict(id='lane2', y=296, h=412, tint=C['teal_bg'], accent=C['teal'], label='② 分析',
         mono='process()',
         lines=['CSV 解析', '清洗 + 去重', '规则标注', 'AI 评论模型', '语料 + 洞察']),
    dict(id='lane3', y=716, h=118, tint=C['green_bg'], accent=C['green'], label='③ 解锁',
         mono='eventsBuilder', first=78, step=17,
         lines=['GET event', 'buildDetail', '洞察字段']),
]
LANE_X, LANE_W, LANE_STRIP_W = 64, 1472, 104

BOXES = [
    # ---- lane 1: 上传 / 轮询 / worker ----
    dict(id='A1', x=180, y=140, w=330, h=62, kind='blue',
         title='① 前端导入页 · 选择评论 CSV',
         lines=['本地校验 UTF-8/GBK、text 列、前 3 条预览',
                '~API.uploadComments(eventId, file)~ → FormData'],
         tb=20, bb=38, lh=16),
    dict(id='A2', x=540, y=140, w=360, h=62, kind='blue',
         title='② ~POST /api/analysis/comments~',
         lines=['~multipart/form-data~：~eventId~ + ~file~ 字段',
                '~main.cpp:308~；校验失败 400 / 404，转发 ~createJob()~'],
         tb=20, bb=38, lh=16),
    dict(id='A3', x=930, y=140, w=570, h=62, kind='teal',
         title='③ ~analysisManager::createJob()~：上传落盘 → 入队 → 202',
         lines=['校验通过写 ~dataPath/uploads/<jobId>.csv~；~jobId=job_YYYYMMDD_NNN~',
                '~job.init()~ → ~jobs[jobId]=job~ → ~queue.push_back~ → 202 ~{jobId}~'],
         tb=20, bb=38, lh=16),
    dict(id='A4', x=180, y=220, w=330, h=60, kind='blue',
         title='④ 前端轮询 ~API.analysisJob(jobId)~',
         lines=['每 700ms 轮询 ~GET /api/analysis/jobs/{jobId}~',
                '展示 ~progress~ / ~stage~ / ~streamText~ / 估算 tokens'],
         tb=20, bb=38, lh=16),
    dict(id='A5', x=540, y=220, w=410, h=60, kind='blue',
         title='⑤ ~GET /api/analysis/jobs/{jobId}~',
         lines=['字段：~status/progress/stage/streamText~',
                '~streamChars/streamTokens/streamThinkingTokens/insight~'],
         tb=20, bb=38, lh=16),
    dict(id='A6', x=980, y=220, w=520, h=60, kind='teal',
         title='⑥ 后台 worker 线程 ~analysisManager::start()~',
         lines=['~queueCv.wait~ → ~queue.pop_front()~ → ~process(jobId)~',
                '~batchId=b_<jobId>~；单 worker 串行消费，与 HTTP 轮询并发'],
         tb=20, bb=38, lh=16),
    # ---- lane 2 row 1: parse / clean / empty check / fail ----
    dict(id='B1', x=180, y=308, w=385, h=86, kind='teal',
         title='⑦ 解析 CSV · progress 5',
         lines=['~csvParser::parse(bytes, INT_MAX)~：无 10MB / 10 万行限制',
                'UTF-8（含 BOM）/ GBK 自动识别；RFC4180 引号、换行',
                '表头别名 text/user/platform/time/likes；空 text 跳过',
                '无有效行 → failed「CSV 中没有有效评论」/ 首条 errors'],
         tb=20, bb=36, lh=14.7),
    dict(id='B2', x=591, y=308, w=405, h=86, kind='teal',
         title='⑧ 清洗 + 跨次全局去重 → 规则标注',
         lines=['progress 30「清洗去重」；seen 预载 ~loadComments~ 旧语料',
                'key = ~normalize(text)+"|"+platformCode(platform)~',
                '空 key / 重复跳过；新评论跑规则标注 ~titleAnalyzer::analyze~',
                '规则标注：~score=polarity/100~；~stance~ 按 ±30 三档映射'],
         tb=20, bb=36, lh=14.7),
    dict(id='D1', x=1022, y=308, w=180, h=86, diamond=True,
         dtitle='enriched 为空?', dsub='无新增评论'),
    dict(id='Fail1', x=1228, y=308, w=272, h=86, kind='red',
         title='failed · 本次无新增',
         lines=['「本次上传没有新增评论',
                '（为空或与已有语料重复）」',
                '~job.fail()~ → status=failed',
                '前端抛 ~message~；job 进度留 30'],
         tb=20, bb=36, lh=14.7),
    # ---- lane 2 row 2: AI gate + AI chain ----
    dict(id='D2', x=180, y=420, w=180, h=84, diamond=True,
         dtitle='启用评论 AI?', dsub='enabled()'),
    dict(id='C1', x=388, y=420, w=366, h=84, kind='gold',
         title='⑩ 组装提示词 · 全量一次送',
         lines=['~AICommentBatch=0~ → 全量一次送；~[i] 文本~ 编号',
                '模板 ~dataPath/prompts/comment_*.md~（缺/空用内置）',
                '~subq-savant-1.4-free~；带 ~reasoning_effort=low~'],
         tb=22, bb=42, lh=15.5),
    dict(id='C2', x=782, y=420, w=350, h=84, kind='gold',
         title='⑪ ~aiClient::chatStream()~ 流式输出',
         lines=['SSE：~delta.content~ → ~streamChars~ → 进度 55→90',
                '~partialSummary(raw)~ 前缀 → ~streamText~ 增量',
                '思考加密：ticker 38 tok/条 + 120 tok/s 估算'],
         tb=22, bb=42, lh=15.5),
    dict(id='C3', x=1160, y=420, w=340, h=84, kind='gold',
         title='⑫ labels 唯一全覆盖校验',
         lines=['~extractJson~ 须为对象且含 ~labels~ 数组',
                'index 0..N-1 每个恰好一次；缺失 / 重复 → 重试',
                '单次 600s、总预算 3600s；失败重试 ≤8 次',
                '重试 / 预算耗尽仍无有效 labels → 降级规则版'],
         tb=20, bb=38, lh=14.0),
    # ---- lane 2 row 3: outcome ----
    dict(id='RuleBox', x=180, y=524, w=410, h=74, kind='red',
         title='降级 / 未启用 → 规则版洞察（source=rules）',
         lines=['~ruleInsight(enriched)~：summary「规则版分析：共 N 条…」',
                'keywords / keyFindings = []；情绪按 score ±0.30 分档 → %',
                'source="rules"；清空 streamText；保留规则 score / stance'],
         tb=20, bb=38, lh=15.0),
    dict(id='AiOk', x=620, y=524, w=880, h=74, kind='gold',
         title='AI 成功 → 模型版洞察（source="model"），labels 写回 enriched',
         lines=['labels 按 index 写回 enriched 的 score / stance，labelSource="model"；setJobInsight(result.insight)',
                '洞察：summary（提示词 150–250 字）· keywords（3–6，累计 ≤6）· keyFindings（3–5，累计 ≤8）',
                'positive / neutral / negative 按已标注计数换算百分比；最终 summary 写回 streamText'],
         tb=20, bb=38, lh=15.0),
    # ---- lane 2 row 4: persist + done ----
    dict(id='W1', x=180, y=616, w=430, h=84, kind='store',
         title='⑬ 写语料 + 绑定 batch',
         lines=['按 ~platformCode~ 分组；~fileApi::append()~ 逐平台追加语料',
                '路径 ~dataPath/corpus/<eventId>/<code>.jsonl~',
                '补 ~batchId~ / ~platformCode~；~written==0~ → failed「写入语料失败」',
                '成功 → ~eventManager::bindCorpus(eventId, batchId)~'],
         tb=19, bb=36, lh=14.3),
    dict(id='W2', x=640, y=616, w=460, h=84, kind='store',
         title='⑭ 持久化评论洞察 ~dataPath/commentInsights.json~',
         lines=['~stored~：eventId/batchId/jobId/summary/keywords/keyFindings',
                'positive/neutral/negative/source/model/sampleCount/generatedAt',
                '~sampleCount=written~；~model~ 仅模型版写入，规则版为空串',
                '~persistCommentInsight()~：写入 ~.tmp~ → rename 原子替换'],
         tb=20, bb=37, lh=14.3),
    dict(id='W3', x=1130, y=616, w=370, h=84, kind='created',
         title='⑮ 任务完成 done（progress 100）',
         lines=['~update(analyzing, 90, "生成评论洞察")~',
                '~finish(written)~：~done~、~progress=100~、message 清空',
                '~stage~ 保持「生成评论洞察」；返回 ~sampleCount=written~'],
         tb=20, bb=37, lh=14.8),
    # ---- lane 3: localStorage / detail API / unlock ----
    dict(id='D1x', x=180, y=728, w=360, h=94, kind='blue',
         title='⑯ 前端收到 done · 写 localStorage',
         lines=['~analysisJob()~ 返回 done → 取 ~result.insight~',
                '~saveAnalysis()~ → ~localStorage~（旧记录仅兜底）',
                '展示「评论分析完成，事件已解锁」+ 摘要 / 关键词',
                'failed → 显示 ~message~；进度归 0「分析失败」'],
         tb=21, bb=40, lh=15.5),
    dict(id='D2x', x=570, y=728, w=560, h=94, kind='teal',
         title='⑰ ~GET /api/events/{id}~ → ~buildDetail(eventId)~',
         lines=['~buildComments(eventId)~：~loadComments~ 读全部语料，按 ~likes~ 降序',
                '无 200 条上限；按 ~score~ ±0.30 / ~stance~ 聚合 ~sentiment~ 与立场 %',
                '~getCommentInsight()~ 读 ~dataPath/commentInsights.json~ → ~card.commentInsight~',
                '评论含 ~score~ / ~stance~ / ~labelSource~；前端据此渲染情感与立场'],
         tb=21, bb=40, lh=15.5),
    dict(id='D3x', x=1160, y=728, w=340, h=94, kind='created',
         title='⑱ 前端详情页：解锁评论洞察',
         lines=['解锁：~analysis~ ‖ ~commentInsight~ ‖ 语料 ‖ 评论',
                '~commentInsightHTML~ 渲染摘要 / 关键词 / 关键发现',
                '情感 / 立场图 + 全部评论；~source=rules~ 标规则版',
                '未解锁 → ~lockedInsightHTML~ 引导上传 CSV'],
         tb=21, bb=40, lh=15.5),
]

# edges: pts = full polyline in SVG coords; kind = solid | dashed; lp/la = label point/anchor
EDGES = [
    dict(id='e1', src='A1', dst='A2', pts=[(510, 171), (540, 171)]),
    dict(id='e2', src='A2', dst='A3', pts=[(900, 171), (930, 171)]),
    dict(id='e3', src='A3', dst='A4', pts=[(1000, 202), (1000, 211), (345, 211), (345, 220)],
         label='202 {jobId}', lp=(680, 215), la='middle'),
    dict(id='e4', src='A3', dst='A6', pts=[(1350, 202), (1350, 220)], kind='dashed',
         label='入队通知', lp=(1358, 215), la='start'),
    dict(id='e5', src='A4', dst='A5', pts=[(510, 250), (540, 250)]),
    dict(id='e6', src='A6', dst='A5', pts=[(980, 250), (950, 250)], kind='dashed'),
    dict(id='e7', src='A6', dst='B1', pts=[(1240, 280), (1240, 302), (365, 302), (365, 308)], kind='dashed'),
    dict(id='e8', src='B1', dst='B2', pts=[(565, 351), (591, 351)]),
    dict(id='e9', src='B2', dst='D1', pts=[(996, 351), (1022, 351)]),
    dict(id='e10', src='D1', dst='Fail1', pts=[(1202, 351), (1228, 351)],
         label='是', lp=(1215, 346), la='middle'),
    dict(id='e11', src='D1', dst='D2', pts=[(1112, 394), (1112, 409), (270, 409), (270, 420)],
         label='否 · 有新增评论', lp=(700, 413), la='middle'),
    dict(id='e12', src='D2', dst='C1', pts=[(360, 462), (388, 462)],
         label='是', lp=(374, 457), la='middle'),
    dict(id='e13', src='C1', dst='C2', pts=[(754, 462), (782, 462)]),
    dict(id='e14', src='C2', dst='C3', pts=[(1132, 462), (1160, 462)]),
    dict(id='e15', src='D2', dst='RuleBox', pts=[(270, 504), (270, 524)],
         label='否', lp=(278, 516), la='start'),
    dict(id='e16', src='C3', dst='AiOk', pts=[(1380, 504), (1380, 524)],
         label='通过', lp=(1388, 516), la='start'),
    dict(id='e17', src='C3', dst='RuleBox', pts=[(1240, 504), (1240, 514), (460, 514), (460, 524)],
         label='重试/预算耗尽才降级', lp=(900, 518), la='middle'),
    dict(id='e18', src='RuleBox', dst='W1', pts=[(385, 598), (385, 616)]),
    dict(id='e19', src='AiOk', dst='W1', pts=[(1010, 598), (1010, 607), (520, 607), (520, 616)]),
    dict(id='e20', src='W1', dst='W2', pts=[(610, 658), (640, 658)]),
    dict(id='e21', src='W2', dst='W3', pts=[(1100, 658), (1130, 658)]),
    dict(id='e22', src='W3', dst='D1x', pts=[(1315, 700), (1315, 712), (360, 712), (360, 728)]),
    dict(id='e23', src='D1x', dst='D2x', pts=[(540, 775), (570, 775)]),
    dict(id='e24', src='D2x', dst='D3x', pts=[(1130, 775), (1160, 775)]),
]

HEAD = dict(
    eyebrow='GUANLAN · CORE FLOW 02 / COMMENT CSV → ANALYSIS → INSIGHT → UNLOCK',
    title='评论 CSV 上传 → 规则 / 模型分析 → 洞察持久化与解锁',
    desc='数据导入页上传 CSV → 202 异步入队 → 解析去重 → 规则标注 + subq 评论模型流式分析（失败降级规则版）→ 语料 / commentInsights.json → 详情页解锁洞察。',
    week='第17周 · 系统分析',
    pill='规则 + 评论模型 · 异步 Job',
)
FOOT = dict(
    left='观澜 GUANLAN · 2026-12 · 可编辑矢量图（draw.io / SVG）',
    center='实线 = 同步调用　·　虚线 = 异步 / 后台线程 / 状态共享',
    right='图 02 · 02 / 06',
    note='注：dataPath 默认在仓库外（Windows %LOCALAPPDATA% 下的 PlugFoundry / POSIX $HOME/.PlugFoundry，可用 NEWS_ANALYZER_DATA_DIR 重定向）；仓库 data/ 仅存放 prompts 模板。',
)

# -------------------------------------------------------------- helpers --

def parse_runs(s):
    parts = s.split('~')
    if len(parts) % 2 == 0:
        raise ValueError('unbalanced code delimiters: ' + s)
    return [(p, i % 2 == 1) for i, p in enumerate(parts) if p != '']


def est_width(s, fs, code_fs=None):
    total = 0.0
    for frag, code in parse_runs(s):
        f = (code_fs or fs) if code else fs
        for ch in frag:
            o = ord(ch)
            if code:
                total += f * (0.57 if o < 0x2E80 else 1.0)
            elif o >= 0x2E80 or ch in '　“”‘’':
                total += f
            elif ch == ' ':
                total += f * 0.32
            elif o >= 0x2000:
                total += f * 0.82
            elif ch in 'ilI.,:;|!':
                total += f * 0.32
            elif ch in 'mwMW@':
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


def svg_rich(x, y, s, fs, fill, weight='normal', anchor='start', code_fs=None,
             halo=False, opacity=None, ls=None, mono_all=False):
    runs = parse_runs(s)
    a = ['x="' + str(x) + '"', 'y="' + str(y) + '"', 'font-family="' + FONT + '"',
         'font-size="' + str(fs) + '"', 'fill="' + fill + '"', 'font-weight="' + weight + '"']
    if anchor != 'start':
        a.append('text-anchor="' + anchor + '"')
    if halo:
        a.append('paint-order="stroke" stroke="#FFFDF8" stroke-width="4" stroke-linejoin="round"')
    if opacity is not None:
        a.append('opacity="' + str(opacity) + '"')
    if ls is not None:
        a.append('letter-spacing="' + str(ls) + '"')
    if len(runs) == 1 and not runs[0][1] and not mono_all:
        return '<text ' + ' '.join(a) + '>' + esc(runs[0][0]) + '</text>'
    inner = []
    for frag, code in runs:
        if code or mono_all:
            cf = code_fs or fs
            inner.append('<tspan font-family="' + MONO + '" font-size="' + str(cf) + '">' + esc(frag) + '</tspan>')
        else:
            inner.append(esc(frag))
    return '<text ' + ' '.join(a) + '>' + ''.join(inner) + '</text>'


def html_value(s, fs, code_fs, bold=True):
    out = []
    for frag, code in parse_runs(s):
        t = html.escape(frag, quote=False).replace('　', '&nbsp;&nbsp;')
        if code:
            w = '700' if bold else '400'
            out.append('<span style="font-family:Consolas,monospace;font-size:' + str(code_fs) + 'px;font-weight:' + w + ';">' + t + '</span>')
        else:
            out.append(t)
    return ''.join(out)


def box_offsets(n):
    if n.get('diamond') or n.get('custom'):
        return None, None
    if not n['lines']:
        return n.get('tb', 28), None
    return n.get('tb', 20), n.get('bb', 36)


def left_round_path(x, y, w, h, r):
    return ('M ' + str(x + r) + ' ' + str(y) + ' H ' + str(x + w) + ' V ' + str(y + h) +
            ' H ' + str(x + r) + ' A ' + str(r) + ' ' + str(r) + ' 0 0 1 ' + str(x) + ' ' + str(y + h - r) +
            ' V ' + str(y + r) + ' A ' + str(r) + ' ' + str(r) + ' 0 0 1 ' + str(x + r) + ' ' + str(y) + ' Z')


# ------------------------------------------------------------- validation --

def collect_warnings():
    warns = []
    node_by_id = {n['id']: n for n in BOXES}
    if len(node_by_id) != len(BOXES):
        warns.append('duplicate box ids')
    for n in BOXES:
        w, h = n['w'], n['h']
        if n.get('kind') not in KIND and not n.get('diamond'):
            warns.append(n['id'] + ' unknown kind ' + str(n['kind']))
        if n.get('diamond'):
            w1 = est_width(n['dtitle'], 13.5)
            w2 = est_width(n['dsub'], 11.5, 11.5)
            if w1 > w * 0.62:
                warns.append(n['id'] + ' diamond title ' + str(round(w1)) + ' > ' + str(round(w * 0.62)))
            if w2 > w * 0.56:
                warns.append(n['id'] + ' diamond sub ' + str(round(w2)) + ' > ' + str(round(w * 0.56)))
            continue
        usable = w - 2 * n.get('pad', 14)
        ts = n.get('ts', 16)
        cts = 12.5 if ts > 14 else ts
        ew = est_width(n['title'], ts, cts)
        if ew > usable:
            warns.append(n['id'] + ' title ' + str(round(ew)) + ' > ' + str(usable))
        for i, line in enumerate(n['lines']):
            lw = est_width(line, 12.5, 11.5)
            if lw > usable:
                warns.append(n['id'] + ' line ' + str(i) + ' ' + str(round(lw)) + ' > ' + str(usable) + ' :: ' + line)
        tb, bb = box_offsets(n)
        if n['lines']:
            last = bb + (len(n['lines']) - 1) * n.get('lh', 15.0)
            if last > h - 4:
                warns.append(n['id'] + ' vertical overflow: last baseline ' + str(last) + ' > ' + str(h - 4))
            if tb + 14 > bb:
                warns.append(n['id'] + ' title/body overlap')
        if n['x'] < 64 or n['x'] + w > 1536 or n['y'] < 128 or n['y'] + h > 835:
            warns.append(n['id'] + ' outside body bounds')
    for lane in LANES:
        if est_width(lane['label'], 19) > LANE_STRIP_W - 28:
            warns.append(lane['id'] + ' label too wide')
        if est_width(lane['mono'], 11, 11) > LANE_STRIP_W - 22:
            warns.append(lane['id'] + ' mono too wide')
        for i, line in enumerate(lane['lines']):
            if est_width(line, 11) > LANE_STRIP_W - 28:
                warns.append(lane['id'] + ' line ' + str(i) + ' too wide: ' + line)
        last = lane['y'] + lane.get('first', 80) + (len(lane['lines']) - 1) * lane.get('step', 18)
        if last > lane['y'] + lane['h'] - 4:
            warns.append(lane['id'] + ' lane lines overflow')
    ew = est_width(HEAD['desc'], 14.5)
    if 64 + ew > 1290:
        warns.append('header desc ' + str(round(ew)) + ' ends at ' + str(round(64 + ew)) + ' > 1290')
    ew = est_width(HEAD['title'], 36)
    if 64 + ew > 1280:
        warns.append('header title ends at ' + str(round(64 + ew)) + ' > 1280')
    ew = est_width(HEAD['eyebrow'], 12.5)
    if 64 + ew > 1280:
        warns.append('header eyebrow ends at ' + str(round(64 + ew)) + ' > 1280')
    if est_width(HEAD['pill'], 12.5) > 184:
        warns.append('header pill too wide')
    if 64 + est_width(FOOT['note'], 11) > 1536:
        warns.append('footer note ends at ' + str(round(64 + est_width(FOOT['note'], 11))) + ' > 1536')
    for e in EDGES:
        pts = e['pts']
        if e['src'] not in node_by_id or e['dst'] not in node_by_id:
            warns.append(e['id'] + ' missing endpoint node')
            continue
        s, t = node_by_id[e['src']], node_by_id[e['dst']]
        for name, n, pt in (('src', s, pts[0]), ('dst', t, pts[-1])):
            on_x = (n['x'] - 0.01 <= pt[0] <= n['x'] + n['w'] + 0.01) and (abs(pt[1] - n['y']) < 0.01 or abs(pt[1] - n['y'] - n['h']) < 0.01)
            on_y = (n['y'] - 0.01 <= pt[1] <= n['y'] + n['h'] + 0.01) and (abs(pt[0] - n['x']) < 0.01 or abs(pt[0] - n['x'] - n['w']) < 0.01)
            if not (on_x or on_y):
                warns.append(e['id'] + ' ' + name + ' endpoint not on ' + n['id'] + ' boundary: ' + str(pt))
        for a, b in zip(pts, pts[1:]):
            if abs(a[0] - b[0]) > 0.01 and abs(a[1] - b[1]) > 0.01:
                warns.append(e['id'] + ' diagonal segment ' + str(a) + '->' + str(b))
        if e.get('label'):
            if 'lp' not in e:
                warns.append(e['id'] + ' label without lp')
    ids = [e['id'] for e in EDGES]
    if len(set(ids)) != len(ids):
        warns.append('duplicate edge ids')
    return warns

# ------------------------------------------------------------------- svg --

def build_svg():
    P = []
    add = P.append
    add('<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900">')
    add('<defs>')
    add('<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#101C2C"/></marker>')
    add('</defs>')
    add('<rect x="0" y="0" width="1600" height="900" fill="' + C['bg'] + '"/>')

    # header
    add(svg_rich(64, 44, HEAD['eyebrow'], 12.5, C['teal'], weight='700', ls=2))
    add(svg_rich(64, 86, HEAD['title'], 36, C['ink'], weight='700'))
    add(svg_rich(64, 112, HEAD['desc'], 14.5, C['body']))
    add('<rect x="1290" y="40" width="246" height="34" rx="17" fill="' + C['ink'] + '"/>')
    add(svg_rich(1413, 62.5, HEAD['week'], 13.5, C['card'], weight='700', anchor='middle'))
    add('<rect x="1336" y="86" width="200" height="30" rx="15" fill="' + C['gold_bg'] + '" stroke="' + C['gold'] + '" stroke-width="1.3"/>')
    add(svg_rich(1436, 105.5, HEAD['pill'], 12.5, C['gold'], weight='700', anchor='middle'))

    # swimlanes
    for lane in LANES:
        y, h = lane['y'], lane['h']
        add('<rect x="' + str(LANE_X) + '" y="' + str(y) + '" width="' + str(LANE_W) + '" height="' + str(h) + '" rx="18" fill="' + C['card'] + '"/>')
        add('<path d="' + left_round_path(LANE_X, y, LANE_STRIP_W, h, 18) + '" fill="' + lane['tint'] + '"/>')
        add('<path d="' + left_round_path(LANE_X, y, LANE_STRIP_W, h, 18) + '" fill="none" stroke="' + C['line'] + '" stroke-width="1"/>')
        add('<rect x="' + str(LANE_X) + '" y="' + str(y) + '" width="' + str(LANE_W) + '" height="' + str(h) + '" rx="18" fill="none" stroke="' + C['line'] + '" stroke-width="1.6"/>')
        tx = LANE_X + 16
        add(svg_rich(tx, y + 34, lane['label'], 19, C['ink'], weight='700'))
        add(svg_rich(tx, y + 58, lane['mono'], 11, lane['accent'], weight='700', code_fs=11, mono_all=True))
        for i, line in enumerate(lane['lines']):
            add(svg_rich(tx, y + lane.get('first', 80) + i * lane.get('step', 18), line, 11, C['body']))

    # nodes
    for n in BOXES:
        x, y, w, h = n['x'], n['y'], n['w'], n['h']
        fill, stroke, dashed = KIND[n.get('kind', 'teal')]
        dash = ' stroke-dasharray="5 4"' if dashed else ''
        if n.get('diamond'):
            cx, cy = x + w / 2.0, y + h / 2.0
            add('<path d="M ' + str(cx) + ' ' + str(y) + ' L ' + str(x + w) + ' ' + str(cy) + ' L ' + str(cx) + ' ' + str(y + h) + ' L ' + str(x) + ' ' + str(cy) + ' Z" fill="' + fill + '" stroke="' + stroke + '" stroke-width="1.6"/>')
            add(svg_rich(cx, cy - 3, n['dtitle'], 13.5, C['ink'], weight='700', anchor='middle'))
            add(svg_rich(cx, cy + 14, n['dsub'], 11.5, C['body'], anchor='middle', code_fs=11.5))
            continue
        add('<rect x="' + str(x) + '" y="' + str(y) + '" width="' + str(w) + '" height="' + str(h) + '" rx="12" fill="' + fill + '" stroke="' + stroke + '" stroke-width="1.6"' + dash + '/>')
        ts = n.get('ts', 16)
        cts = 12.5 if ts > 14 else ts
        tb, bb = box_offsets(n)
        add(svg_rich(x + 14, y + tb, n['title'], ts, C['ink'], weight='700', code_fs=cts))
        for i, line in enumerate(n['lines']):
            add(svg_rich(x + 14, y + bb + i * n.get('lh', 15.0), line, 12.5, C['body'], code_fs=11.5))

    # edges
    for e in EDGES:
        d = 'M ' + ' L '.join(str(px) + ' ' + str(py) for px, py in e['pts'])
        dash = ' stroke-dasharray="6 5"' if e.get('kind') == 'dashed' else ''
        add('<path d="' + d + '" fill="none" stroke="' + C['ink'] + '" stroke-width="2" stroke-linejoin="round" marker-end="url(#arrow)"' + dash + '/>')
    for e in EDGES:
        if e.get('label'):
            lx, ly = e.get('lp', (e['pts'][-1][0], e['pts'][-1][1]))
            add(svg_rich(lx, ly, e['label'], 11.5, C['ink'], weight='700', anchor=e.get('la', 'middle'), halo=True))

    # footer
    add('<rect x="64" y="850" width="1472" height="1.2" fill="' + C['line'] + '"/>')
    add(svg_rich(64, 868, FOOT['left'], 12, C['muted']))
    add(svg_rich(800, 868, FOOT['center'], 11.5, C['muted'], anchor='middle'))
    add(svg_rich(1536, 868, FOOT['right'], 12, C['muted'], anchor='end'))
    add(svg_rich(64, 884, FOOT['note'], 11, C['muted']))
    add('</svg>')
    return NL.join(P)

# ---------------------------------------------------------------- drawio --

def d_text_cell(cid, x, y, w, h, value, style):
    return ('<mxCell id="' + cid + '" value="' + attr(value) + '" style="' + attr(style) + '" vertex="1" parent="1">'
            '<mxGeometry x="' + str(x) + '" y="' + str(y) + '" width="' + str(w) + '" height="' + str(h) + '" as="geometry"/></mxCell>')


def build_drawio():
    cells = []
    add = cells.append
    add('<mxCell id="0"/><mxCell id="1" parent="0"/>')

    add(d_text_cell('bg', 0, 0, 1600, 900, '',
                    'rounded=0;whiteSpace=wrap;html=1;fillColor=' + C['bg'] + ';strokeColor=none;'))

    for lane in LANES:
        y, h = lane['y'], lane['h']
        add(d_text_cell(lane['id'], LANE_X, y, LANE_W, h, '',
                        'rounded=1;absoluteArcSize=1;arcSize=36;whiteSpace=wrap;html=1;fillColor=' + C['card'] +
                        ';strokeColor=' + C['line'] + ';strokeWidth=1.6;'))
        label_html = ('<div style="line-height:1.22;"><div style="font-size:19px;font-weight:700;color:' + C['ink'] + ';">' + esc(lane['label']) + '</div>'
                      '<div style="font-family:Consolas, monospace;font-size:11px;font-weight:700;color:' + lane['accent'] + ';margin-top:7px;">' + esc(lane['mono']) + '</div>'
                      '<div style="font-size:11px;color:' + C['body'] + ';margin-top:8px;line-height:1.6;">' + '<br>'.join(esc(s) for s in lane['lines']) + '</div></div>')
        add(d_text_cell(lane['id'] + '_strip', LANE_X, y, LANE_STRIP_W, h, label_html,
                        'rounded=1;absoluteArcSize=1;arcSize=36;whiteSpace=wrap;html=1;fillColor=' + lane['tint'] +
                        ';strokeColor=' + C['line'] + ';strokeWidth=1;align=left;verticalAlign=top;spacingLeft=14;spacingTop=12;'))

    add(d_text_cell('hdr_eyebrow', 64, 30, 1100, 20, HEAD['eyebrow'],
                    'text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=12.5;fontStyle=1;fontColor=' + C['teal'] + ';'))
    add(d_text_cell('hdr_title', 64, 52, 1210, 48, esc(HEAD['title']),
                    'text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=36;fontStyle=1;fontColor=' + C['ink'] + ';'))
    add(d_text_cell('hdr_desc', 64, 98, 1220, 26, esc(HEAD['desc']),
                    'text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=14.5;fontColor=' + C['body'] + ';'))
    add(d_text_cell('hdr_week', 1290, 40, 246, 34, esc(HEAD['week']),
                    'rounded=1;absoluteArcSize=1;arcSize=34;whiteSpace=wrap;html=1;fillColor=' + C['ink'] +
                    ';strokeColor=none;align=center;verticalAlign=middle;fontFamily=Microsoft YaHei;fontSize=13.5;fontStyle=1;fontColor=' + C['card'] + ';'))
    add(d_text_cell('hdr_pill', 1336, 86, 200, 30, esc(HEAD['pill']),
                    'rounded=1;absoluteArcSize=1;arcSize=30;whiteSpace=wrap;html=1;fillColor=' + C['gold_bg'] +
                    ';strokeColor=' + C['gold'] + ';strokeWidth=1.3;align=center;verticalAlign=middle;fontFamily=Microsoft YaHei;fontSize=12.5;fontStyle=1;fontColor=' + C['gold'] + ';'))
    add(d_text_cell('ft_line', 64, 850, 1472, 1.2, '', 'rounded=0;whiteSpace=wrap;html=1;fillColor=' + C['line'] + ';strokeColor=none;'))
    add(d_text_cell('ft_left', 64, 856, 600, 24, esc(FOOT['left']),
                    'text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=12;fontColor=' + C['muted'] + ';'))
    add(d_text_cell('ft_center', 500, 856, 600, 24, esc(FOOT['center']),
                    'text;html=1;strokeColor=none;fillColor=none;align=center;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=11.5;fontColor=' + C['muted'] + ';'))
    add(d_text_cell('ft_right', 1136, 856, 400, 24, esc(FOOT['right']),
                    'text;html=1;strokeColor=none;fillColor=none;align=right;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=12;fontColor=' + C['muted'] + ';'))
    add(d_text_cell('ft_note', 64, 874, 1472, 18, esc(FOOT['note']),
                    'text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=11;fontColor=' + C['muted'] + ';'))

    for n in BOXES:
        x, y, w, h = n['x'], n['y'], n['w'], n['h']
        fill, stroke, dashed = KIND[n.get('kind', 'teal')]
        dash = 'dashed=1;dashPattern=5 4;' if dashed else ''
        if n.get('diamond'):
            val = ('<div style="text-align:center;line-height:1.3;"><div style="font-size:13.5px;font-weight:700;color:' + C['ink'] + ';">' + html_value(n['dtitle'], 13.5, 13.5) + '</div>'
                   '<div style="font-size:11.5px;color:' + C['body'] + ';margin-top:3px;">' + html_value(n['dsub'], 11.5, 11.5, bold=False) + '</div></div>')
            add(d_text_cell(n['id'], x, y, w, h, val,
                            'rhombus;whiteSpace=wrap;html=1;fillColor=' + fill + ';strokeColor=' + stroke + ';strokeWidth=1.6;align=center;verticalAlign=middle;fontFamily=Microsoft YaHei;fontSize=12.5;fontColor=' + C['ink'] + ';'))
            continue
        ts = n.get('ts', 16)
        cts = 12.5 if ts > 14 else ts
        tb, bb = box_offsets(n)
        lh = n.get('lh', 15.0)
        parts = ['<div style="font-size:' + str(ts) + 'px;font-weight:700;color:' + C['ink'] + ';line-height:1.2;margin-bottom:2px;">' + html_value(n['title'], ts, cts) + '</div>']
        for line in n['lines']:
            parts.append('<div style="font-size:12.5px;color:' + C['body'] + ';line-height:' + str(lh) + 'px;">' + html_value(line, 12.5, 11.5, bold=False) + '</div>')
        val = '<div style="text-align:left;line-height:1.2;">' + ''.join(parts) + '</div>'
        content_h = ts * 1.2 + 2 + len(n['lines']) * lh
        pad_top = max(2, min(8, int((h - content_h) / 2.0) - 1))
        add(d_text_cell(n['id'], x, y, w, h, val,
                        'rounded=1;absoluteArcSize=1;arcSize=24;whiteSpace=wrap;html=1;fillColor=' + fill + ';strokeColor=' + stroke +
                        ';strokeWidth=1.6;' + dash + 'align=left;verticalAlign=top;spacingLeft=14;spacingRight=10;spacingTop=' + str(pad_top) +
                        ';fontFamily=Microsoft YaHei;fontSize=12.5;fontColor=' + C['ink'] + ';'))

    node_by_id = {n['id']: n for n in BOXES}
    for e in EDGES:
        s, t = node_by_id[e['src']], node_by_id[e['dst']]
        p0, p1 = e['pts'][0], e['pts'][-1]
        ex = (p0[0] - s['x']) / float(s['w'])
        ey = (p0[1] - s['y']) / float(s['h'])
        nx = (p1[0] - t['x']) / float(t['w'])
        ny = (p1[1] - t['y']) / float(t['h'])
        style = ('edgeStyle=none;rounded=0;html=1;endArrow=block;endFill=1;endSize=7;strokeWidth=2;'
                 'strokeColor=' + C['ink'] + ';fontFamily=Microsoft YaHei;fontSize=11.5;fontStyle=1;fontColor=' + C['ink'] +
                 ';labelBackgroundColor=' + C['card'] + ';'
                 'exitX=' + format(ex, '.4f') + ';exitY=' + format(ey, '.4f') + ';exitDx=0;exitDy=0;'
                 'entryX=' + format(nx, '.4f') + ';entryY=' + format(ny, '.4f') + ';entryDx=0;entryDy=0;')
        if e.get('kind') == 'dashed':
            style += 'dashed=1;dashPattern=6 5;'
        label = attr(e.get('label', ''))
        inner = '<mxGeometry relative="1" as="geometry">'
        if len(e['pts']) > 2:
            inner += '<Array as="points">' + ''.join('<mxPoint x="' + str(p[0]) + '" y="' + str(p[1]) + '"/>' for p in e['pts'][1:-1]) + '</Array>'
        inner += '</mxGeometry>'
        add('<mxCell id="' + e['id'] + '" value="' + label + '" style="' + style + '" edge="1" parent="1" source="' + e['src'] + '" target="' + e['dst'] + '">' + inner + '</mxCell>')

    body = NL.join(cells)
    return ('<mxfile host="app.diagrams.net" agent="GUANLAN flowcharts generator (comment_analysis.py)" version="24.7.17" type="device">' + NL +
            '  <diagram id="comment-analysis-flow" name="02 评论 CSV→分析→洞察与解锁">' + NL +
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
    if sroot.get('viewBox') != '0 0 1600 900':
        raise SystemExit('svg viewBox wrong')
    if sroot.get('width') != '1600' or sroot.get('height') != '900':
        raise SystemExit('svg width/height wrong')
    if sroot.findall('.//' + ns + 'image') or sroot.findall('.//' + ns + 'foreignObject'):
        raise SystemExit('svg contains image/foreignObject')
    sizes = []
    for t in sroot.iter(ns + 'text'):
        if t.get('font-size'):
            sizes.append(float(t.get('font-size')))
        for sp in t.iter(ns + 'tspan'):
            if sp.get('font-size'):
                sizes.append(float(sp.get('font-size')))
    if sizes and min(sizes) < 11:
        raise SystemExit('svg font-size below 11: ' + str(min(sizes)))
    tags = sorted({etree.QName(el).localname for el in sroot.iter()})
    allowed = {'svg', 'defs', 'marker', 'path', 'rect', 'text', 'tspan', 'g'}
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
    print('[write] docs/flowcharts/' + SVG_PATH.name + ' docs/flowcharts/' + DRAWIO_PATH.name)
    if '--png' in sys.argv:
        ok = render_png(svg_text)
        print('[png] docs/flowcharts/' + PNG_PATH.name + ' ' + ('ok' if ok else 'FAILED'))


if __name__ == '__main__':
    main()
