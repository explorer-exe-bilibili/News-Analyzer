#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""观澜 GUANLAN 第17周 · 03 AI 舆情简报：异步 job + 流式进度 + 归档 / 回退

生成 docs/flowcharts/03-report-async-flow.svg 与 .drawio（同源布局），
加 --png 时调用 Edge headless 截图到 03-report-async-flow.png。
事实与行号核对见 docs/flowcharts/_notes/03-report-async-flow.notes.md。

用法：python docs/flowcharts/_src/report_async.py [--png]
依赖：Python 3.10+；lxml（仅验证用，若安装）；Pillow（检查 PNG）；Edge（--png）。
"""

from __future__ import annotations

import html
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs" / "flowcharts"
PREFIX = "03-report-async-flow"
SVG_PATH = OUT / (PREFIX + ".svg")
DRAWIO_PATH = OUT / (PREFIX + ".drawio")
PNG_PATH = OUT / (PREFIX + ".png")

FONT = "Microsoft YaHei, Segoe UI, sans-serif"
MONO = "Consolas, 'Cascadia Code', monospace"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

C = {
    "bg": "#F4F0E7", "card": "#FFFDF8", "ink": "#101C2C", "body": "#1D2836",
    "muted": "#756E61", "line": "#D5CBB8",
    "teal": "#1F6F6B", "teal_bg": "#E3EFEB",
    "gold": "#B1873F", "gold_bg": "#F6ECD8",
    "blue": "#436B8E", "blue_bg": "#E7EDF5",
    "violet": "#76658D", "violet_bg": "#EEE9F4",
    "red": "#B4452F", "red_bg": "#F8E7DF",
    "green": "#2F7D5D", "green_bg": "#E4F0E9",
    "store": "#756E61", "store_bg": "#F1EDE4",
}

# kind -> (fill, stroke, dashed)
KIND = {
    "blue": (C["blue_bg"], C["blue"], False),
    "teal": (C["teal_bg"], C["teal"], False),
    "gold": (C["gold_bg"], C["gold"], False),
    "violet": (C["violet_bg"], C["violet"], False),
    "red": (C["red_bg"], C["red"], False),
    "green": (C["green_bg"], C["green"], False),
    "store": (C["store_bg"], C["store"], True),
    "note": (C["card"], C["muted"], True),
    "formula": (C["card"], C["teal"], False),
    "decision": (C["card"], C["teal"], False),
}


def blend(hex_a: str, hex_b: str, ratio: float) -> str:
    a = [int(hex_a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(hex_b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x * ratio + y * (1 - ratio)):02X}" for x, y in zip(a, b))


# ------------------------------------------------------------------ header --

HEAD = dict(
    eyebrow="GUANLAN · CORE FLOW 03 / AI REPORT ASYNC JOB",
    title="AI 舆情简报：异步 job → 流式进度 → 归档 / 回退",
    desc="前端 POST 立即 202 → 后台线程组装数据包并流式调用 deepseek-v4.1-flash；校验成功归档 model，AI 禁用 / 超时 / 校验失败回退模板 rules，均 done 100。",
    week="第17周 · 系统分析",
    pill2="异步 job · 流式 · 回退",
)
FOOT = dict(
    left="观澜 GUANLAN · 2026-12 · 可编辑矢量图（draw.io / SVG）",
    center="实线 = 同步 / 流式回调　·　虚线 = 异步 / 后台线程 / 轮询",
    right="图 03 · 03 / 06",
)

# ------------------------------------------------------------------- lanes --

LANES = [
    dict(id="lane1", x=64, y=128, w=1472, h=96, tint=C["blue_bg"], accent=C["blue"],
         num="①", title="发起排队", mono="前端 → main.cpp",
         bullets=["queued · 0%"]),
    dict(id="lane2", x=64, y=236, w=1472, h=290, tint=C["teal_bg"], accent=C["teal"],
         num="②", title="组装生成", mono="reportAnalyst",
         bullets=["· 全量数据包", "· 外置提示词", "· 流式 SSE", "· 进度 ≤95%", "· 重试 1 次"]),
    dict(id="lane3", x=64, y=536, w=1472, h=198, tint=C["green_bg"], accent=C["green"],
         num="③", title="校验归档", mono="reportService",
         bullets=["· model / rules", "· 归档 ≤200", "· reports.json", "· done 100"]),
    dict(id="lane4", x=64, y=744, w=1472, h=91, tint=C["blue_bg"], accent=C["blue"],
         num="④", title="前端轮询", mono="api.js",
         bullets=["600ms · done"]),
]

# ------------------------------------------------------------------- boxes --
# 所有坐标均为 1600x900 SVG 坐标；箭头端点由卡片边界计算。

BOXES = [
    # ---------------- lane 1 ----------------
    dict(id="A1", x=180, y=136, w=280, h=84, kind="blue",
         title="① 前端点击「生成舆情简报」", lh=15.0, body_top=33.0,
         lines=["`openGenerateModal()` 选 24h/7d/30d",
                "→ `API.generateReport(range)`",
                "`runGeneration()`：弹窗显示进度 / 文案"]),
    dict(id="A2", x=496, y=136, w=302, h=84, kind="blue",
         title="② POST /api/reports/generate", lh=15.0, body_top=33.0,
         lines=["`main.cpp:289` 路由；JSON 非法 → 400",
                "`startGenerate()` 校验 `range` 默认 24h",
                "成功 → 202 `{ok:true, jobId}`；失败 → 400"]),
    dict(id="A3", x=814, y=136, w=362, h=84, kind="teal",
         title="③ `reportService::startGenerate()`", lh=15.0, body_top=33.0,
         lines=["建 job：`rjob_YYYYMMDD_NNN` / `queued` 0%",
                "`stage=\"排队中\"`；`detach()` 后台线程后立即返回",
                "后台线程执行 `generate(...)`；线程启动失败 → 400"]),
    dict(id="A4", x=1192, y=136, w=332, h=84, kind="teal",
         title="④ 后台线程 `generate()` 取数", lh=15.0, body_top=33.0,
         lines=["`overviewBuilder::build(range)`",
                "`eventsBuilder::buildTopList(10)`",
                "`keywordsBuilder::build(range)`；异常 → failed"]),
    # ---------------- lane 2 top ----------------
    dict(id="B1", x=180, y=246, w=326, h=124, kind="teal",
         title="`reportAnalyst::buildData(...)`", lh=14.8, body_top=34.0,
         lines=["键：`meta`/`overview`/`trends`（24h·7d·30d）",
                "`platforms`/`hotList`；`keywords` top30",
                "`topEvents[].commentData`（有语料时）",
                "顶层 `commentCoverage`（事件数 / 评论总数）",
                "`buildCommentData()`：情感 / 立场 / 代表评论"]),
    dict(id="B2", x=538, y=246, w=372, h=124, kind="gold",
         title="`analyze()` → `aiClient::chatStream()`", lh=14.8, body_top=34.0,
         lines=["读 `dataPath/prompts/report_*.md`（外置提示词）",
                "系统 + 用户消息；`{data_json}` ← `data.dump()`",
                "模型 `AIModel`=`deepseek-v4.1-flash`（默认）",
                "`AIReportMaxTokens=20000` · T=0.3 · 超时 300s",
                "`retryOverride=1`（最多 2 次尝试）；失败返回 false"]),
    dict(id="B3", x=942, y=246, w=280, h=124, kind="teal",
         title="SSE 增量回调", lh=14.8, body_top=34.0,
         lines=["`onDelta`：只收 `delta.content`",
                "→ `contentChars += 码点数`",
                "`onReasoning`：收 `reasoning_content`",
                "或字符串 `reasoning` → 思考字符数",
                "正文 / 思考分流；subq 不用于简报"]),
    dict(id="B4", x=1254, y=246, w=270, h=124, kind="teal",
         title="写入 job 快照", lh=14.8, body_top=34.0,
         lines=["正文 → `streamChars`",
                "思考 → `streamThinkingChars`",
                "`streamTokens=(chars+1)/2`",
                "`streamThinkingTokens=(思考+1)/2`",
                "`status=analyzing`；进度见下方公式"]),
    # ---------------- lane 2 bottom ----------------
    dict(id="B6", x=180, y=384, w=656, h=128, kind="note",
         title="重试与复位（`chatStream` 内，最多 2 次尝试）", lh=14.4, body_top=33.5,
         lines=["失败且 `attempt < attempts`：已收正文 / 思考则先 `onReset()`，从头发起",
                "`analyze` 的 reset 回调：`contentChars` / `reasoningChars` 清零并上报 0",
                "每次尝试重置 `usage`；单次尝试超时 300s（`AIReportTimeoutSec`）",
                "`retryOverride=1`；`parseAndValidate` 校验失败不在 `analyze` 内重试",
                "最终失败 → `analyze=false` → `reportService` 走模板回退（rules）"]),
    dict(id="B5", x=864, y=384, w=660, h=128, kind="formula",
         title="进度公式（`updateStreamProgress()`，8% → 95% 封顶）", lh=14.3, body_top=33.5, fs=12.2,
         lines=["分母 = `AIReportExpectedThinkingTokens`（2600）+ `AIReportExpectedChars`（3000）÷ 2 = 4100",
                "`thinkingTokens=(streamThinkingChars+1)/2`；`contentTokens=streamChars/2`",
                "`ratio=min(1,(thinkingTokens+contentTokens)/4100)`",
                "`progress=max(progress,min(95,8+int(87*ratio)))`；封顶 95",
                "重试计数清零重累计但 `progress` 取 max；回调只改对应计数",
                "AI / 回退完成 → `notify(96,\"校验与归档\")` → 归档 → `notify(100)`"]),
    # ---------------- lane 3 ----------------
    dict(id="C1", x=180, y=544, w=350, h=88, kind="teal",
         title="`parseAndValidate()` 校验文档", lh=15.0, body_top=33.5,
         lines=["`extractJson` → 对象；`executiveSummary` 非空",
                "`sections` ≥4、title/text 非空；6 节/字数仅提示词",
                "清洗数组；`citedEventIds` 仅取 `topEvents[].id` 去重"]),
    dict(id="D1", x=552, y=544, w=108, h=88, kind="decision", diamond=True,
         dtitle="校验通过？"),
    dict(id="C3", x=688, y=544, w=386, h=88, kind="gold",
         title="校验通过 → `source=\"model\"`", lh=15.0, body_top=33.5,
         lines=["`reportFields()`：`summary` ← `executiveSummary`",
                "`headline` / `sections` / `keySignals` / `suggestions`",
                "`citedEventIds` / `dataGaps`；归档补 `generatedAt`"]),
    dict(id="C2", x=688, y=642, w=386, h=88, kind="red",
         title="AI 禁用 / 超时 / 校验失败 → 回退模板", lh=15.0, body_top=33.5,
         lines=["AI 禁用跳过模型；超时 / 调用失败 / 校验失败均回退",
                "`source=\"rules\"`；`summary`/`sections` 使用预生成模板",
                "仍归档并 `done` 100；无 `headline` 等模型字段"]),
    dict(id="C6", x=180, y=642, w=350, h=88, kind="red",
         title="异常分支：取数等失败 → job `failed`", lh=15.0, body_top=33.5,
         lines=["`generate` 取数抛异常 → `取数失败: …`",
                "`status=\"failed\"`、`message` 写原因；无 `report`",
                "线程启动失败 → `startGenerate` 返回 error（400）"]),
    dict(id="C4", x=1102, y=544, w=422, h=186, kind="green",
         title="归档并完成（两条路径汇合）", lh=15.8, body_top=35.0, fs=12.3,
         lines=["`items.insert(begin, report)`；超过 200 条移除最旧",
                "`save()`：`dataPath/reports.json`（`tmp` → `rename`）",
                "job：`done` / `progress=100` / `stage=\"生成完成\"` / `report`",
                "`source=model` 与 `source=rules` 都会归档并 done 100",
                "`getJob()` 在 `done` 时返回 `report`；前端取 `data.report`"]),
    # ---------------- lane 4 ----------------
    dict(id="P1", x=180, y=752, w=352, h=74, kind="blue",
         title="每 600ms 轮询 job 状态", lh=16.0, body_top=32.5,
         lines=["`GET /api/reports/jobs/{id}`（单次超时 15s）",
                "deadline 660s；`done` 取 `report`，`failed` 抛 `message`"]),
    dict(id="P2", x=560, y=752, w=408, h=74, kind="blue",
         title="流式展示文案（`app.js`）", lh=16.0, body_top=32.5,
         lines=["`streamChars>0` → 「已生成 N 字 · 约 M tokens」",
                "否则 `streamThinkingTokens>0` → 「模型思考中 · 约 N tokens」"]),
    dict(id="P3", x=996, y=752, w=528, h=74, kind="green",
         title="完成：toast、刷新与归档页徽标", lh=16.0, body_top=32.5,
         lines=["`done` → 关弹窗、toast「简报已生成并归档，请人工复核后使用」",
                "徽标：`model` →「AI 生成 · 需人工复核」；`rules` →「自动汇总 · 需人工复核」"]),
]

# 卡内小面板（归档卡底部）
SUB_PANELS = [
    dict(id="C4sub", owner="C4", x=1118, y=668, w=390, h=44, rx=10,
         fill=C["card"], stroke=C["green"], stroke_width=1.2,
         text_x=1130, lines=[
             ("重启后 `init()` 从 `dataPath/reports.json` 载入历史", 11.8, 15.0),
             ("归档新 → 旧；超过 200 条自动移除最旧", 11.8, 15.0),
         ]),
]

# 卡片/形状之外的文字。anchor: start | middle | end；top 文本顶部坐标。
EXTRA_TEXTS = [
    dict(id="tx_eyebrow", x=64, y=24, runs=HEAD["eyebrow"], fs=12.5, color=C["teal"], bold=True, spacing=1.6, anchor="start"),
    dict(id="tx_title", x=64, y=44, runs=HEAD["title"], fs=36, color=C["ink"], bold=True, anchor="start"),
    dict(id="tx_desc", x=64, y=94, runs=HEAD["desc"], fs=15.0, color=C["body"], anchor="start"),
    dict(id="tx_pill1", x=1416, y=36.5, runs="第17周 · 系统分析", fs=14, color="#FFFDF8", bold=True, anchor="middle"),
    dict(id="tx_pill2", x=1416, y=75.0, runs=HEAD["pill2"], fs=13, color=C["green"], bold=True, anchor="middle"),
    dict(id="tx_foot_left", x=64, y=869.0, runs=FOOT["left"], fs=13, color=C["muted"], anchor="start"),
    dict(id="tx_foot_center", x=800, y=869.0, runs=FOOT["center"], fs=12.5, color=C["muted"], anchor="middle"),
    dict(id="tx_foot_right", x=1536, y=869.0, runs=FOOT["right"], fs=13, color=C["muted"], anchor="end"),
    dict(id="tx_footnote", x=64, y=839.0,
         runs="`dataPath/` 为运行目录（归档 / 提示词）：默认 Windows `%LOCALAPPDATA%\\PlugFoundry` / Linux `$HOME/.PlugFoundry`（仓库外），`NEWS_ANALYZER_DATA_DIR` 可覆盖；仓库 `data/` 仅默认提示词模板。",
         fs=11.4, color=C["muted"], anchor="start"),
    dict(id="tx_yes", x=674, y=570.0, runs="是", fs=11.6, color=C["teal"], bold=True, anchor="middle"),
    dict(id="tx_no", x=616, y=642.0, runs="否", fs=11.6, color=C["red"], bold=True, anchor="start"),
]

# 顶部胶囊
PILLS = [
    dict(id="pill1", x=1296, y=28, w=240, h=32, rx=16, fill=C["ink"], stroke=C["ink"]),
    dict(id="pill2", x=1296, y=68, w=240, h=28, rx=14, fill=C["green_bg"], stroke=C["green"]),
]


def node_center(b):
    return b["x"] + b["w"] / 2.0, b["y"] + b["h"] / 2.0


# 端口点以分数坐标给出；points 可含中间拐点（SVG 坐标）。drawio 只用内部拐点。
EDGES = [
    dict(id="e01", src="A1", dst="A2", exit=(1, .5), entry=(0, .5), pts=[(460, 178), (496, 178)]),
    dict(id="e02", src="A2", dst="A3", exit=(1, .5), entry=(0, .5), pts=[(798, 178), (814, 178)]),
    dict(id="e03", src="A3", dst="A4", exit=(1, .5), entry=(0, .5), pts=[(1176, 178), (1192, 178)], kind="dashed"),
    dict(id="e04", src="A4", dst="B1", exit=(.5, 1), entry=(.5, 0),
         pts=[(1358, 220), (1358, 230), (341, 230), (341, 246)]),
    dict(id="e05", src="B1", dst="B2", exit=(1, .5), entry=(0, .5), pts=[(506, 308), (538, 308)]),
    dict(id="e06", src="B2", dst="B3", exit=(1, .5), entry=(0, .5), pts=[(910, 308), (942, 308)]),
    dict(id="e07", src="B3", dst="B4", exit=(1, .5), entry=(0, .5), pts=[(1222, 308), (1254, 308)]),
    dict(id="e08", src="B4", dst="B5", exit=(.5, 1), entry=((1389 - 864) / 660.0, 0),
         pts=[(1389, 370), (1389, 384)]),
    dict(id="e09", src="B2", dst="C1", exit=((850 - 538) / 372.0, 1), entry=(.5, 0),
         pts=[(850, 370), (850, 531), (355, 531), (355, 544)]),
    dict(id="e10", src="C1", dst="D1", exit=(1, .5), entry=(0, .5), pts=[(530, 588), (552, 588)]),
    dict(id="e11", src="D1", dst="C3", exit=(1, .5), entry=(0, .5), pts=[(660, 588), (688, 588)], color=C["teal"]),
    dict(id="e12", src="D1", dst="C2", exit=(.5, 1), entry=(0, .5),
         pts=[(606, 632), (606, 686), (688, 686)], color=C["red"]),
    dict(id="e13", src="C3", dst="C4", exit=(1, .5), entry=(0, (588 - 544) / 186.0),
         pts=[(1074, 588), (1102, 588)]),
    dict(id="e14", src="C2", dst="C4", exit=(1, .5), entry=(0, (686 - 544) / 186.0),
         pts=[(1074, 686), (1102, 686)]),
    dict(id="e15", src="C4", dst="P3", exit=(.5, 1), entry=((1313 - 996) / 528.0, 0),
         pts=[(1313, 730), (1313, 752)], kind="dashed", color=C["green"]),
    dict(id="e16", src="P1", dst="P2", exit=(1, .5), entry=(0, .5), pts=[(532, 789), (560, 789)]),
    dict(id="e17", src="P2", dst="P3", exit=(1, .5), entry=(0, .5), pts=[(968, 789), (996, 789)]),
]


# ---------------------------------------------------------------- text utils --

def parse_runs(s: str):
    parts = s.split("`")
    if len(parts) % 2 == 0:
        raise ValueError("unbalanced backticks: " + s)
    return [(p, i % 2 == 1) for i, p in enumerate(parts) if p != ""]


def _char_width(ch: str, fs: float, mono: bool, bold: bool) -> float:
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
    return w


def text_width(s: str, fs: float, mono_fs: float | None = None, bold: bool = False) -> float:
    total = 0.0
    for frag, mono in parse_runs(s):
        f = (mono_fs if (mono and mono_fs) else fs)
        for ch in frag:
            total += _char_width(ch, f, mono, bold)
    return total


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def drawio_html(s: str) -> str:
    out = []
    for frag, mono in parse_runs(s):
        t = html.escape(frag, quote=False)
        if mono:
            out.append('<font face="Consolas, Cascadia Code, monospace">' + t + "</font>")
        else:
            out.append(t)
    return "".join(out)


# --------------------------------------------------------------- validation --

WARNINGS: list[str] = []
CARD_BY_ID = {b["id"]: b for b in BOXES}


def check_width(label: str, s: str, limit: float, fs: float, bold: bool = False, mono_fs: float | None = None):
    w = text_width(s, fs, mono_fs, bold)
    if w > limit:
        WARNINGS.append(f"{label}: width {w:.1f} > {limit:.1f} :: {s}")
    return w


def layout_card_texts():
    """返回 [(id, owner, runs, x_top_left, y_top, fs, lh, bold, color, anchor, max_width)]"""
    items = []
    for b in BOXES:
        if b.get("diamond"):
            continue
        inner = b["w"] - 28
        fs_title = b.get("tfs", 17.2)
        check_width(b["id"] + ".title", b["title"], inner, fs_title, bold=True, mono_fs=fs_title * 1.02)
        items.append(dict(id=b["id"] + "_title", owner=b["id"], runs=b["title"], x=b["x"] + 14,
                          top=b["y"] + (b.get("title_top", 9.5)), fs=fs_title, bold=True,
                          color=b.get("title_color", C["ink"]), anchor="start", maxw=inner,
                          width=text_width(b["title"], fs_title, fs_title * 1.02, True)))
        fs = b.get("fs", 12.5)
        body_top = b["y"] + b.get("body_top", 34.0)
        lh = b.get("lh", 14.8)
        for i, line in enumerate(b.get("lines", [])):
            w = check_width(f"{b['id']}.l{i + 1}", line, inner, fs, mono_fs=fs - 0.2)
            items.append(dict(id=f"{b['id']}_l{i + 1}", owner=b["id"], runs=line, x=b["x"] + 14,
                              top=body_top + i * lh, fs=fs, bold=False,
                              color=b.get("body_color", C["body"]), anchor="start", maxw=inner, width=w))
        if b.get("lines"):
            last_baseline = body_top + (len(b["lines"]) - 1) * lh + fs * 0.86
            bottom = b["y"] + b["h"]
            if last_baseline > bottom - 4:
                WARNINGS.append(f"{b['id']}: text bottom {last_baseline:.1f} > card bottom {bottom:.1f} (h={b['h']})")
    for sp in SUB_PANELS:
        y = sp["y"] + 6.5
        for i, (line, fs, lh) in enumerate(sp["lines"]):
            wline = check_width(f"{sp['id']}.l{i + 1}", line, sp["w"] - 24, fs, mono_fs=fs - 0.2)
            items.append(dict(id=f"{sp['id']}_l{i + 1}", owner=sp["id"], runs=line, x=sp["x"] + 12,
                              top=y + i * lh, fs=fs, bold=False, color=C["body"], anchor="start",
                              maxw=sp["w"] - 24, width=wline))
        last = y + (len(sp["lines"]) - 1) * sp["lines"][0][2] + sp["lines"][0][1] * 0.86
        if last > sp["y"] + sp["h"] - 3:
            WARNINGS.append(f"{sp['id']}: text bottom {last:.1f} > panel bottom {sp['y'] + sp['h']}")
    for t in EXTRA_TEXTS:
        # 仅检查是否越过右边界/左边界
        w = text_width(t["runs"], t["fs"], t["fs"] - (0.2 if "tx_" in t["id"] else 0), t.get("bold", False))
        t["width"] = w
        t["h"] = t["fs"] * 1.5
        t["geometry_x"] = t["x"]
        t["geometry_y"] = t["top_geom"] if "top_geom" in t else None
        if t["anchor"] == "start" and t["x"] + w > 1537:
            WARNINGS.append(f"{t['id']}: right {t['x'] + w:.1f} > 1536 :: {t['runs']}")
        if t["anchor"] == "middle" and (t["x"] - w / 2 < 0 or t["x"] + w / 2 > 1600):
            WARNINGS.append(f"{t['id']}: centered text out of canvas")
        if t["anchor"] == "end" and t["x"] - w < 0:
            WARNINGS.append(f"{t['id']}: left {t['x'] - w:.1f} < 0")
    # lane strip text widths
    for ln in LANES:
        check_width(ln["id"] + ".title", ln["title"], 86, 18.2, bold=True)
        check_width(ln["id"] + ".mono", ln["mono"], 86, 11.2, mono_fs=11.2)
        for i, bullet in enumerate(ln["bullets"]):
            check_width(f"{ln['id']}.b{i + 1}", bullet, 86, 11.5, mono_fs=11.2)
    return items


# SVG -------------------------------------------------------------------------

def svg_text(x: float, baseline: float, runs: str, fs: float, color: str, bold: bool = False,
             anchor: str = "start", spacing: float | None = None, extra: str = "") -> str:
    weight = "700" if bold else "400"
    attrs = [
        f'x="{x:.1f}"', f'y="{baseline:.1f}"', f'font-family="{FONT}"',
        f'font-size="{fs:g}"', f'fill="{color}"', f'font-weight="{weight}"',
    ]
    if anchor != "start":
        attrs.append(f'text-anchor="{anchor}"')
    if spacing:
        attrs.append(f'letter-spacing="{spacing}"')
    inner = []
    for frag, mono in parse_runs(runs):
        t = esc(frag)
        if mono:
            inner.append(f'<tspan font-family="{MONO}" font-size="{fs - 0.2:g}" font-weight="{weight}">{t}</tspan>')
        else:
            inner.append(f'<tspan>{t}</tspan>')
    if extra:
        attrs.append(extra)
    return f'<text {" ".join(attrs)} xml:space="preserve">' + "".join(inner) + "</text>"


def build_svg(card_texts) -> str:
    out = []
    out.append('<?xml version="1.0" encoding="UTF-8"?>')
    out.append('<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900" role="img" aria-labelledby="svgTitle svgDesc">')
    out.append('<title id="svgTitle">' + esc(HEAD["title"]) + "</title>")
    out.append('<desc id="svgDesc">' + esc(HEAD["desc"]) + "</desc>")
    out.append(f'<rect x="0" y="0" width="1600" height="900" fill="{C["bg"]}"/>')
    # header pills
    for p in PILLS:
        out.append(f'<rect x="{p["x"]}" y="{p["y"]}" width="{p["w"]}" height="{p["h"]}" rx="{p["rx"]}" fill="{p["fill"]}" stroke="{p["stroke"]}" stroke-width="1.4"/>')
    # footer rule
    out.append(f'<path d="M 64 854 L 1536 854" fill="none" stroke="{C["line"]}" stroke-width="1.2"/>')
    # lanes
    for ln in LANES:
        fill = blend(ln["tint"], C["bg"], 0.45)
        out.append(f'<rect id="{ln["id"]}" x="{ln["x"]}" y="{ln["y"]}" width="{ln["w"]}" height="{ln["h"]}" rx="18" fill="{fill}" stroke="#DDD3C2" stroke-width="1.3"/>')
        sx, sy, sw, sh = ln["x"] + 5, ln["y"] + 5, 94, ln["h"] - 10
        out.append(f'<rect x="{sx}" y="{sy}" width="{sw}" height="{sh}" rx="13" fill="{ln["tint"]}" stroke="none"/>')
        tx = 76
        out.append(svg_text(tx, ln["y"] + (31.0 if ln["h"] >= 120 else 27.5), ln["num"], 24.5, ln["accent"], bold=True))
        title_top = ln["y"] + (42.0 if ln["h"] >= 120 else 37.0)
        out.append(svg_text(tx, title_top + 18.2 * 0.86, ln["title"], 18.2, C["ink"], bold=True))
        mono_top = ln["y"] + (65.0 if ln["h"] >= 120 else 56.0)
        out.append(svg_text(tx, mono_top + 11.2 * 0.86, ln["mono"], 11.2, ln["accent"], bold=False))
        b_top = ln["y"] + (82.0 if ln["h"] >= 120 else 73.5)
        for i, bullet in enumerate(ln["bullets"]):
            out.append(svg_text(tx, b_top + i * 16.3 + 11.5 * 0.86, bullet, 11.5, C["body"], bold=False))
    # sub panels (behind cards text)
    for sp in SUB_PANELS:
        out.append(f'<rect id="{sp["id"]}" x="{sp["x"]}" y="{sp["y"]}" width="{sp["w"]}" height="{sp["h"]}" rx="{sp["rx"]}" fill="{sp["fill"]}" stroke="{sp["stroke"]}" stroke-width="{sp["stroke_width"]}"/>')
    # cards / diamond
    for b in BOXES:
        fill, stroke, dashed = KIND[b["kind"]]
        dash = ' stroke-dasharray="6 4"' if dashed else ""
        if b.get("diamond"):
            cx, cy = node_center(b)
            d = (f"M {cx:.1f} {b['y']} L {b['x'] + b['w']} {cy:.1f} "
                 f"L {cx:.1f} {b['y'] + b['h']} L {b['x']} {cy:.1f} Z")
            out.append(f'<path id="{b["id"]}" d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="1.8"{dash}/>')
        else:
            out.append(f'<rect id="{b["id"]}" x="{b["x"]}" y="{b["y"]}" width="{b["w"]}" height="{b["h"]}" rx="14" fill="{fill}" stroke="{stroke}" stroke-width="1.7"{dash}/>')
    # edges
    for e in EDGES:
        pts = e["pts"]
        color = e.get("color", "#314355")
        dashed = e.get("kind") == "dashed"
        d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
        dash = ' stroke-dasharray="7 5"' if dashed else ""
        out.append(f'<path id="{e["id"]}" d="{d}" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"{dash}/>')
        (x1, y1), (x2, y2) = pts[-2], pts[-1]
        dx, dy = x2 - x1, y2 - y1
        length = (dx * dx + dy * dy) ** 0.5 or 1.0
        ux, uy = dx / length, dy / length
        tip = (x2, y2)
        back = 9.0
        half = 4.3
        base = (x2 - ux * back, y2 - uy * back)
        left = (base[0] - uy * half, base[1] + ux * half)
        right = (base[0] + uy * half, base[1] - ux * half)
        out.append(f'<path d="M {tip[0]:.2f} {tip[1]:.2f} L {left[0]:.2f} {left[1]:.2f} L {right[0]:.2f} {right[1]:.2f} Z" fill="{color}" stroke="none"/>')
    # card text
    for t in card_texts:
        out.append(svg_text(t["x"], t["top"] + t["fs"] * 0.86, t["runs"], t["fs"], t["color"], bold=t["bold"], anchor=t["anchor"]))
    # diamonds text
    for b in BOXES:
        if b.get("diamond"):
            cx, cy = node_center(b)
            fs = 15.5
            out.append(svg_text(cx, cy + fs * 0.30, b["dtitle"], fs, C["teal"], bold=True, anchor="middle"))
    # extra texts
    for t in EXTRA_TEXTS:
        out.append(svg_text(t["x"], t["y"] + t["fs"] * 0.86, t["runs"], t["fs"], t["color"],
                            bold=t.get("bold", False), anchor=t.get("anchor", "start"), spacing=t.get("spacing")))
    out.append("</svg>")
    return "\n".join(out) + "\n"


# drawio ----------------------------------------------------------------------

MU = "Microsoft YaHei"


def d_style(extra: str) -> str:
    return extra.rstrip(";")


def build_drawio(card_texts) -> str:
    cells = []

    def vertex(cid, value, style, x, y, w, h):
        cells.append(dict(id=cid, value=value, style=style, vertex="1", x=x, y=y, w=w, h=h))

    def edge(cid, style, source, target, exit_pt, entry_pt, waypoints):
        cells.append(dict(id=cid, edge="1", style=style, source=source, target=target,
                          exit_pt=exit_pt, entry_pt=entry_pt, waypoints=waypoints))

    # lanes (non-connectable background)
    for ln in LANES:
        fill = blend(ln["tint"], C["bg"], 0.45)
        vertex(ln["id"], "", f"rounded=1;whiteSpace=wrap;html=1;arcSize=18;fillColor={fill};strokeColor=#DDD3C2;strokeWidth=1.3;connectable=0;", ln["x"], ln["y"], ln["w"], ln["h"])
        vertex(ln["id"] + "_strip", "", f"rounded=1;whiteSpace=wrap;html=1;arcSize=13;fillColor={ln['tint']};strokeColor=none;connectable=0;", ln["x"] + 5, ln["y"] + 5, 94, ln["h"] - 10)
    # pills
    for p in PILLS:
        vertex(p["id"], "", f"rounded=1;whiteSpace=wrap;html=1;arcSize={int(p['rx'] / p['h'] * 100)};fillColor={p['fill']};strokeColor={p['stroke']};strokeWidth=1.4;connectable=0;", p["x"], p["y"], p["w"], p["h"])
    # sub panels
    for sp in SUB_PANELS:
        vertex(sp["id"], "", f"rounded=1;whiteSpace=wrap;html=1;arcSize={int(sp['rx'] / sp['h'] * 100)};fillColor={sp['fill']};strokeColor={sp['stroke']};strokeWidth={sp['stroke_width']};connectable=0;", sp["x"], sp["y"], sp["w"], sp["h"])
    # cards
    for b in BOXES:
        fill, stroke, dashed = KIND[b["kind"]]
        dash = "dashed=1;" if dashed else ""
        if b.get("diamond"):
            style = (f"rhombus;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};strokeWidth=1.8;"
                     f"{dash}connectable=0;")
        else:
            style = (f"rounded=1;whiteSpace=wrap;html=1;arcSize=14;fillColor={fill};strokeColor={stroke};"
                     f"strokeWidth=1.7;{dash}connectable=0;")
        vertex(b["id"], "", style, b["x"], b["y"], b["w"], b["h"])
    # edges
    for e in EDGES:
        color = e.get("color", "#314355")
        dashed = "dashed=1;dashPattern=7 5;" if e.get("kind") == "dashed" else ""
        style = (f"edgeStyle=none;rounded=0;html=1;strokeColor={color};strokeWidth=2;endArrow=block;endFill=1;"
                 f"endSize=7;{dashed}exitX={e['exit'][0]:.5f};exitY={e['exit'][1]:.5f};exitDx=0;exitDy=0;"
                 f"entryX={e['entry'][0]:.5f};entryY={e['entry'][1]:.5f};entryDx=0;entryDy=0;")
        waypoints = e["pts"][1:-1]
        edge(e["id"], style, e["src"], e["dst"], e["exit"], e["entry"], waypoints)
    # footer rule as a path-ish shape: use a thin line shape
    vertex("footer_rule", "", f"rounded=0;whiteSpace=wrap;html=1;fillColor={C['line']};strokeColor=none;connectable=0;", 64, 855.2, 1472, 1.2)

    def text_style(fs, color, bold, anchor):
        return (f"text;html=1;strokeColor=none;fillColor=none;align={'center' if anchor == 'middle' else ('right' if anchor == 'end' else 'left')};"
                f"verticalAlign=top;whiteSpace=nowrap;rounded=0;spacing=0;spacingTop=0;spacingLeft=0;spacingRight=0;"
                f"fontFamily={MU};fontSize={fs:g};fontColor={color};fontStyle={1 if bold else 0};overflow=visible;connectable=0;")

    def add_text(tid, runs, x, top, fs, color, bold=False, anchor="start", spacing=None, width=None):
        w = width if width is not None else text_width(runs, fs, None, bold) + 18
        if spacing:
            # drawio style does not expose letter-spacing reliably; keep text as-is
            pass
        ax = x
        if anchor == "middle":
            ax = x - w / 2.0
        elif anchor == "end":
            ax = x - w
        vertex(tid, drawio_html(runs), text_style(fs, color, bold, anchor), ax, top - fs * 0.12, w, fs * 1.55)

    # card text cells
    for t in card_texts:
        add_text(t["id"], t["runs"], t["x"], t["top"], t["fs"], t["color"], t["bold"], t["anchor"],
                 width=t["width"] + 22)
    # diamonds text
    for b in BOXES:
        if b.get("diamond"):
            cx, cy = node_center(b)
            fs = 15.5
            w = text_width(b["dtitle"], fs, None, True) + 22
            vertex(b["id"] + "_txt", drawio_html(b["dtitle"]), text_style(fs, C["teal"], True, "middle"),
                   cx - w / 2.0, cy - fs * 0.66, w, fs * 1.55)
    # extra texts
    for t in EXTRA_TEXTS:
        add_text(t["id"], t["runs"], t["x"], t["y"], t["fs"], t["color"], t.get("bold", False),
                 t.get("anchor", "start"), t.get("spacing"), width=t.get("width", 0) + 22)

    # assemble mxfile
    lines = []
    lines.append('<?xml version="1.0" encoding="UTF-8"?>')
    lines.append('<mxfile host="app.diagrams.net" modified="2026-12-31T06:00:00.000Z" agent="GUANLAN flowchart generator" version="24.0.0" type="device" pages="1">')
    lines.append('  <diagram id="' + PREFIX + '" name="' + esc("03 AI 舆情简报异步流程") + '">')
    lines.append('    <mxGraphModel dx="1600" dy="900" grid="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="1600" pageHeight="900" math="0" shadow="0">')
    lines.append('      <root>')
    lines.append('        <mxCell id="0"/>')
    lines.append('        <mxCell id="1" parent="0"/>')
    for c in cells:
        val = esc(c.get("value", ""))
        if c.get("edge") == "1":
            lines.append(f'        <mxCell id="{c["id"]}" value="" style="{esc(c["style"])}" edge="1" parent="1" source="{c["source"]}" target="{c["target"]}">')
            lines.append('          <mxGeometry relative="1" as="geometry">')
            if c["waypoints"]:
                lines.append('            <Array as="points">')
                for (px, py) in c["waypoints"]:
                    lines.append(f'              <mxPoint x="{px:g}" y="{py:g}"/>')
                lines.append('            </Array>')
            lines.append('          </mxGeometry>')
            lines.append('        </mxCell>')
        else:
            lines.append(f'        <mxCell id="{c["id"]}" value="{val}" style="{esc(c["style"])}" vertex="1" parent="1">')
            lines.append(f'          <mxGeometry x="{c["x"]:.2f}" y="{c["y"]:.2f}" width="{c["w"]:.2f}" height="{c["h"]:.2f}" as="geometry"/>')
            lines.append('        </mxCell>')
    lines.append('      </root>')
    lines.append('    </mxGraphModel>')
    lines.append('  </diagram>')
    lines.append('</mxfile>')
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- validate --

def validate(svg_text: str, drawio_text: str) -> dict:
    res = {}
    # stdlib XML parse first
    ET.fromstring(svg_text)
    ET.fromstring(drawio_text)
    # SVG checks
    sroot = ET.fromstring(svg_text)
    ns = "{http://www.w3.org/2000/svg}"
    assert sroot.tag == ns + "svg"
    assert sroot.attrib.get("viewBox") == "0 0 1600 900"
    assert sroot.attrib.get("width") == "1600" and sroot.attrib.get("height") == "900"
    tags = [el.tag.replace(ns, "") for el in sroot.iter()]
    for banned in ("image", "foreignObject", "script", "use", "marker"):
        assert banned not in tags, banned
    allowed = {"svg", "title", "desc", "rect", "path", "text", "tspan"}
    unexpected = sorted(set(tags) - allowed)
    assert not unexpected, unexpected
    res["svg_texts"] = tags.count("text")
    res["svg_rects"] = tags.count("rect")
    res["svg_paths"] = tags.count("path")
    # fonts and font-size floor
    for el in sroot.iter():
        tag = el.tag.replace(ns, "")
        if tag in ("text", "tspan"):
            family = el.attrib.get("font-family", "")
            fs = el.attrib.get("font-size")
            if fs is not None:
                assert float(fs) >= 11.0, (fs, "".join(el.itertext()))
            if family:
                assert ("Microsoft YaHei" in family) or ("Consolas" in family) or ("Segoe UI" not in family and family == ""), family
    # lxml if available
    try:
        from lxml import etree  # type: ignore
        etree.fromstring(svg_text.encode("utf-8"))
        droot = etree.fromstring(drawio_text.encode("utf-8"))
        res["lxml"] = True
    except ImportError:
        droot = ET.fromstring(drawio_text)
        res["lxml"] = False
    # drawio checks
    cells = [el for el in droot.iter() if el.tag.endswith("mxCell")]
    ids = [el.attrib["id"] for el in cells]
    assert len(ids) == len(set(ids)), "duplicate ids"
    edge_cells = [el for el in cells if el.attrib.get("edge") == "1"]
    for el in edge_cells:
        assert el.attrib.get("source") in ids and el.attrib.get("target") in ids, el.attrib.get("id")
        assert el.find("mxGeometry") is not None
    for b in BOXES:
        assert b["id"] in ids, b["id"]
    res["drawio_cells"] = len(cells)
    res["drawio_edges"] = len(edge_cells)
    res["drawio_vertices"] = sum(1 for el in cells if el.attrib.get("vertex") == "1")
    res["drawio_text_cells"] = sum(1 for el in cells if "text;" in el.attrib.get("style", ""))
    # edges in model all present
    assert len(edge_cells) == len(EDGES)
    return res


# --------------------------------------------------------------------- png --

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
            f"<img src='{PREFIX}.svg' width='1600' height='900' alt=''></body></html>", encoding="utf-8")
        cmd = [
            EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
            "--no-default-browser-check", "--disable-extensions",
            f"--user-data-dir={prof}", "--force-device-scale-factor=1",
            "--run-all-compositor-stages-before-draw", "--virtual-time-budget=3000",
            f"--window-size=1600,900", f"--screenshot={PNG_PATH}", preview.as_uri(),
        ]
        proc = subprocess.run(cmd, capture_output=True, timeout=120)
        print("Edge exit:", proc.returncode, proc.stderr.decode("utf-8", "replace")[-400:])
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
    card_texts = layout_card_texts()
    svg_text = build_svg(card_texts)
    drawio_text = build_drawio(card_texts)
    SVG_PATH.write_text(svg_text, encoding="utf-8", newline="\n")
    DRAWIO_PATH.write_text(drawio_text, encoding="utf-8", newline="\n")
    res = validate(svg_text, drawio_text)
    print("wrote", SVG_PATH.name, SVG_PATH.stat().st_size, "bytes")
    print("wrote", DRAWIO_PATH.name, DRAWIO_PATH.stat().st_size, "bytes")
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
