#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""观澜 GUANLAN 第17周 · 01 热榜采集 → 事件归并 → 事件列表 / Top10

生成 docs/flowcharts/01-hotnews-event-flow.svg 与 .drawio（同源布局），
可选 --png 调用 Edge headless 截图。事实与行号核对见
docs/flowcharts/_notes/01-hotnews-event-flow.notes.md。

用法：python hotnews_event_flow.py [--png]
"""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs" / "flowcharts"
SVG_PATH = OUT / "01-hotnews-event-flow.svg"
DRAWIO_PATH = OUT / "01-hotnews-event-flow.drawio"
PNG_PATH = OUT / "01-hotnews-event-flow.png"

FONT = "Microsoft YaHei, Segoe UI, sans-serif"
MONO = "Consolas, 'Cascadia Code', monospace"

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

KIND = {
    "teal": (C["teal_bg"], C["teal"], False),
    "blue": (C["blue_bg"], C["blue"], False),
    "violet": (C["violet_bg"], C["violet"], False),
    "store": (C["store_bg"], C["store"], True),
    "created": (C["green_bg"], C["green"], False),
    "warn": (C["red_bg"], C["red"], False),
    "note": (C["card"], C["muted"], True),
    "rule": (C["card"], C["teal"], False),
}

# ---------------------------------------------------------------- layout --

LANES = [
    dict(id="lane1", y=128, h=156, tint=C["blue_bg"], accent=C["blue"], label="① 采集",
         mono="hotNewsApi",
         lines=["整点 +1s", "首刷 → 整点", "POST 手动", "6 平台热榜"]),
    dict(id="lane2", y=294, h=410, tint=C["teal_bg"], accent=C["teal"], label="② 归并",
         mono="eventManager",
         lines=["规则 + 相似度", "非 AI 决策", "normalize", "2-gram 相似度",
                "0.90 / 0.60", "aliasIndex", "eventMap"]),
    dict(id="lane3", y=712, h=123, tint=C["blue_bg"], accent=C["blue"], label="③ 查询",
         mono="eventsBuilder",
         lines=["Top10 / 全量", "前端事件页", "overview"]),
]
LANE_X, LANE_W, LANE_STRIP_W = 64, 1472, 104

BOXES = [
    # ---- lane 1: 采集 ----
    dict(id="T1", x=180, y=140, w=380, h=62, kind="teal",
         title="① 触发 · 整点调度 `startWorker()`",
         lines=["启动 +1s 首刷 `refresh(false)`（缓存新鲜则跳过）",
                "此后每小时整点 +1s 强制 `refresh(true)`"], lh=15.6),
    dict(id="T2", x=180, y=210, w=380, h=62, kind="blue",
         title="② 触发 · `POST /api/hotnews/refresh`",
         lines=["冷却 60s 内 → 429；刷新中 → 409；受理 → 202",
                "`requestRefresh()` 置 `forceRequested`，worker 插队"], lh=15.6),
    dict(id="T3", x=600, y=140, w=380, h=62, kind="teal",
         title="③ `hotNewsApi::refresh(force)`",
         lines=["`refreshing` CAS 互斥；`force` 忽略 30 分钟缓存 TTL",
                "逐平台 `refreshPlatform(p)`；全失败 → false"], lh=15.6),
    dict(id="T4", x=600, y=210, w=380, h=62, kind="violet",
         title="④ `refreshPlatform(p)` × 6 平台",
         lines=["`GET news.orz.ai/api/v1/dailynews/?platform=p`",
                "`weibo · zhihu · douyin · bilibili · baidu · cctv`"], lh=15.6),
    dict(id="T5", x=1020, y=140, w=500, h=62, kind="store",
         title="⑤ `saveCache()` → `dataPath/hotnews.json`",
         lines=["`updatedAt` + `history` + `platforms[code].{items, fetchedAt, count…}`",
                "同一本地整点小时只留最后一条 `history`；历史保留 30 天"], lh=15.6),
    dict(id="T6", x=1020, y=210, w=500, h=62, kind="teal",
         title="⑥ `RefreshHook()`（`main.cpp:181` 注入）",
         lines=["`syncEventsFromHotNews()` → `eventAiService.schedule()`",
                "先规则归并；AI 只排后台队列（15 worker），不参与归并"], lh=15.6),
    # ---- lane 2: 归并 ----
    dict(id="S1", x=180, y=316, w=320, h=68, kind="teal",
         title="⑦ `syncEventsFromHotNews()`",
         lines=["遍历 6 平台快照条目（`main.cpp:117`）",
                "空 title 跳过；字符串字段交给 `ingest()`"]),
    dict(id="S2", x=528, y=316, w=340, h=68, kind="teal",
         title="⑧ `eventManager::ingest()`",
         lines=["`normalize(rawTitle)` → key；空 title / key → error",
                "`summarizeContent(content)` → ≤160 字摘要"]),
    dict(id="D1", x=878, y=314, w=180, h=72, diamond=True,
         dtitle="别名精确命中?", dsub="`aliasIndex[key]`"),
    dict(id="U1", x=1078, y=316, w=452, h=68, kind="teal",
         title="命中 → updated（已有事件）",
         lines=["`event.touch(platform, rank, stamp)`；`addAlias(rawTitle)`",
                "`fillMetadata(summary, url, source)`；eventId = 已有 id"]),
    dict(id="S3", x=528, y=398, w=340, h=68, kind="teal",
         title="⑨ 相似度扫描（`kActiveDays=3`）",
         lines=["lastSeen 可解析且 >3 天 → 跳过；其余参与",
                "逐 alias 跑 `similarity()`，取最高分 best"]),
    dict(id="D2", x=878, y=396, w=180, h=72, diamond=True,
         dtitle="best ≥ 0.90 ?", dsub="阈值 autoMerge"),
    dict(id="U2", x=1078, y=398, w=452, h=68, kind="teal",
         title="≥ 0.90 → 自动合并到 bestId → updated",
         lines=["`touch` / `addAlias(rawTitle)` / `fillMetadata(summary, url, source)`",
                "`aliasIndex[key] = bestId`；debug 日志「事件合并 {score}」"]),
    dict(id="D3", x=878, y=482, w=180, h=70, diamond=True,
         dtitle="best ≥ 0.60 ?", dsub="suspect 灰区"),
    dict(id="L1", x=1078, y=480, w=452, h=70, kind="warn",
         title="0.60–0.90 灰区：`appendDuplicateLog()`",
         lines=["写 `duplicates.log`：时间 / 分数 / 候选 id / 标题",
                "写日志后不 return：仍继续新建事件，留待人工合并"]),
    dict(id="N1", x=1078, y=568, w=452, h=68, kind="created",
         title="⑩ 新建事件 → created",
         lines=["`id = nextIdLocked()`：「`e-YYYYMMDD-NNN`」当天自增序号",
                "`setTitle` / `touch` / `fillMetadata`；写 `aliasIndex`、`eventMap`"]),
    dict(id="Note2", x=528, y=564, w=340, h=72, kind="note",
         title="`matcher::similarity()` 细节",
         lines=["比较前先 normalize；相同 1.0，仅一方为空 0.0",
                "相邻 2-gram bigram 集合 Jaccard：|A∩B| / |A∪B|"]),
    dict(id="RuleCard", x=180, y=396, w=320, h=240, kind="rule",
         title="规则判定 · 不调用 AI", lines=[], custom="rule"),
    dict(id="Rail", x=180, y=650, w=1350, h=44, kind="store",
         title="⑪ 循环收尾：`if (created + updated > 0)` → `eventManager::save()` → 写 `dataPath/events.json`（`tmp` → rename 原子替换，`version=1`）",
         lines=[], tb=28, ts=17),
    # ---- lane 3: 查询 ----
    dict(id="Q1", x=180, y=742, w=320, h=86, kind="blue",
         title="⑫ `GET /api/events`（默认无参）",
         lines=["默认 → `buildTopList(10)`（`main.cpp:241`）",
                "`scope=all` → `buildList(0)` 全量（导入 / 搜索）",
                "显式 `withinDays=N` → `buildList(N)` 旧窗口语义"], lh=16.0),
    dict(id="Q2", x=520, y=742, w=350, h=86, kind="teal",
         title="⑬ `buildTopList(10)`",
         lines=["`currentTopEntries(10)` 先读 `dataPath/top10_pin.json`",
                "否则 `snapshotTop(10)`：6 平台前 10 = ≤60 行",
                "`resolveTitles()` 走 `aliasIndex` 解析，未命中丢弃"], lh=16.0),
    dict(id="Q3", x=890, y=742, w=310, h=86, kind="teal",
         title="⑭ 去重 → 补 topRank → 排序",
         lines=["多平台合并：取较小 `rank` 写 `topRank`/`rank`",
                "`buildCard()` 组装：分类 / 来源 / 摘要 / AI 等",
                "`stable_sort(rank)` 升序 → JSON 数组返回"], lh=16.0),
    dict(id="Q4", x=1220, y=742, w=310, h=86, kind="blue",
         title="⑮ 前端渲染 · 总览计数",
         lines=["`eventsPage()` 调 `API.events()`（默认 Top10）",
                "排名优先显示 `topRank`（`app.js:1201`）",
                "总览 `overview.activeTop10` = Top10 条数"], lh=16.0),
]

RULE_LINES = [
    "· 别名：`normalize` 清洗标题（去标点空白、",
    "　全角转半角、小写）→ `aliasIndex` 精确匹配。",
    "· 相似度：`normalize` 后相邻 2 字符 bigram 集合，",
    "　`Jaccard`=|A∩B|/|A∪B|；跳过条件见 ⑨。",
    "· 阈值：`autoMerge = 0.90`、`suspect = 0.60`；",
    "　灰区只写 `duplicates.log`，不阻断后续新建。",
    "· AI 不参与：归并判定全在 `eventManager`；",
    "　`eventAiService.schedule()` 只排后台队列。",
    "· 并发：`ingest` 全程持 `mtx`；刷新线程写，读请求",
    "　读同一 `eventMap` / `aliasIndex`（内存）。",
]
RULE_FOOT = [
    "依据：`titleMatcher.cpp` · `eventManager.cpp`",
    "　　`eventAi.cpp` · `titleMatcher.h`",
]

# edges: pts = full polyline in SVG coords; kind = solid | dashed
EDGES = [
    dict(id="e1", src="T1", dst="T3", pts=[(560, 171), (600, 171)]),
    dict(id="e2", src="T2", dst="T3", pts=[(560, 241), (580, 241), (580, 184), (600, 184)], kind="dashed", label="异步"),
    dict(id="e3", src="T3", dst="T4", pts=[(790, 202), (790, 210)]),
    dict(id="e4", src="T4", dst="T5", pts=[(980, 241), (1000, 241), (1000, 171), (1020, 171)]),
    dict(id="e5", src="T5", dst="T6", pts=[(1270, 202), (1270, 210)]),
    dict(id="e6", src="T6", dst="S1", pts=[(1270, 272), (1270, 288), (340, 288), (340, 316)]),
    dict(id="e7", src="S1", dst="S2", pts=[(500, 350), (528, 350)]),
    dict(id="e8", src="S2", dst="D1", pts=[(868, 350), (878, 350)]),
    dict(id="e9", src="D1", dst="U1", pts=[(1058, 350), (1078, 350)], label="是", label_pos=(1069.5, 343), label_anchor="middle", label_halo=0, label_child=True, drawio_label_offset=(1.5, -11)),
    dict(id="e10", src="D1", dst="S3", pts=[(968, 386), (968, 391), (698, 391), (698, 398)], label="否"),
    dict(id="e11", src="S3", dst="D2", pts=[(868, 432), (878, 432)]),
    dict(id="e12", src="D2", dst="U2", pts=[(1058, 432), (1078, 432)], label="是", label_pos=(1069.5, 425), label_anchor="middle", label_halo=0, label_child=True, drawio_label_offset=(1.5, -11)),
    dict(id="e13", src="D2", dst="D3", pts=[(968, 468), (968, 482)], label="否", label_pos=(982, 478), label_anchor="start", label_halo=0, label_child=True, drawio_label_offset=(20, -1)),
    dict(id="e14", src="D3", dst="L1", pts=[(1058, 517), (1078, 517)], label="是", label_pos=(1069.5, 510), label_anchor="middle", label_halo=0, label_child=True, drawio_label_offset=(1.5, -11)),
    dict(id="e15", src="L1", dst="N1", pts=[(1304, 550), (1304, 568)], label="记录后仍新建", label_pos=(1310, 563), label_anchor="start", label_halo=0, label_child=True, drawio_label_offset=(46, 0)),
    dict(id="e16", src="D3", dst="N1", pts=[(968, 552), (968, 602), (1078, 602)], label="否 · 低于 0.60"),
    dict(id="e17", src="N1", dst="Rail", pts=[(1304, 636), (1304, 650)]),
    dict(id="e18", src="Q1", dst="Q2", pts=[(500, 785), (520, 785)]),
    dict(id="e19", src="Q2", dst="Q3", pts=[(870, 785), (890, 785)]),
    dict(id="e20", src="Q3", dst="Q4", pts=[(1200, 785), (1220, 785)]),
]

HEAD = dict(
    eyebrow="GUANLAN · CORE FLOW 01 / HOTNEWS → EVENT → TOP10",
    title="热榜采集 → 事件归并 → 事件列表 / Top10",
    desc="整点拉取 6 平台热榜 → RefreshHook 同步 → 别名精确命中，否则 2-gram Jaccard 相似度（≥0.90 合并 / 0.60–0.90 记日志仍新建）→ 内存事件库 → Top10 / 全量。",
    week="第17周 · 系统分析",
    rule_pill="规则 / 相似度 · 非 AI",
)
FOOT = dict(
    left="观澜 GUANLAN · 2026-12 · 可编辑矢量图（draw.io / SVG）",
    center="实线 = 同步调用　·　虚线 = 异步 / 后台请求",
    right="图 01 · 01 / 06",
)
QUERY_NOTE = "查询读内存 `eventMap` / `aliasIndex`：启动时 `eventManager::load()` 自 `dataPath/events.json` 载入；created / updated 变更后 `save()` 落盘。"
QUERY_NOTE2 = "`scope=all` 时 `withinDays` 仍生效；`scope=top10` 忽略 `withinDays`（`main.cpp:237-244`）"

# -------------------------------------------------------------- helpers --

def parse_runs(s):
    parts = s.split("`")
    if len(parts) % 2 == 0:
        raise ValueError("unbalanced backticks: " + s)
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


def svg_rich(x, y, s, fs, fill, weight="normal", anchor="start", code_fs=None,
             halo=False, halo_w=4.0, opacity=None, ls=None, mono_all=False):
    runs = parse_runs(s)
    a = [f'x="{x}"', f'y="{y}"', f'font-family="{FONT}"', f'font-size="{fs}"',
         f'fill="{fill}"', f'font-weight="{weight}"']
    if anchor != "start":
        a.append(f'text-anchor="{anchor}"')
    if halo and halo_w > 0:
        a.append(f'paint-order="stroke" stroke="#FFFDF8" stroke-width="{halo_w}" stroke-linejoin="round"')
    if opacity is not None:
        a.append(f'opacity="{opacity}"')
    if ls is not None:
        a.append(f'letter-spacing="{ls}"')
    if len(runs) == 1 and not runs[0][1] and not mono_all:
        return f'<text {" ".join(a)}>{esc(runs[0][0])}</text>'
    inner = []
    for frag, code in runs:
        if code or mono_all:
            cf = code_fs or fs
            inner.append(f'<tspan font-family="{MONO}" font-size="{cf}">{esc(frag)}</tspan>')
        else:
            inner.append(esc(frag))
    return f'<text {" ".join(a)}>{"".join(inner)}</text>'


def html_value(s, fs, code_fs, bold=True):
    out = []
    for frag, code in parse_runs(s):
        t = html.escape(frag, quote=False).replace("　", "&nbsp;&nbsp;")
        if code:
            w = "700" if bold else "400"
            out.append(f'<span style="font-family:Consolas,monospace;font-size:{code_fs}px;font-weight:{w};">{t}</span>')
        else:
            out.append(t)
    return "".join(out)


def box_offsets(n):
    h = n["h"]
    if n.get("diamond"):
        return None
    if n.get("custom") == "rule":
        return 27, 50
    if not n["lines"]:
        return n.get("tb", 28), None
    tb = n.get("tb")
    if tb is None:
        tb = 21 if h <= 63 else (22 if h <= 74 else 23)
    bb = n.get("bb")
    if bb is None:
        bb = tb + (17 if h <= 63 else 18)
    return tb, bb


def left_round_path(x, y, w, h, r):
    return (f"M {x+r} {y} H {x+w} V {y+h} H {x+r} "
            f"A {r} {r} 0 0 1 {x} {y+h-r} V {y+r} A {r} {r} 0 0 1 {x+r} {y} Z")


def edge_midpoint(pts):
    segs = []
    total = 0.0
    for a, b in zip(pts, pts[1:]):
        d = ((b[0]-a[0])**2 + (b[1]-a[1])**2) ** 0.5
        segs.append((a, b, d))
        total += d
    half = total / 2.0
    acc = 0.0
    for a, b, d in segs:
        if acc + d >= half:
            t = 0.0 if d == 0 else (half - acc) / d
            return (a[0] + (b[0]-a[0]) * t, a[1] + (b[1]-a[1]) * t)
        acc += d
    return pts[-1]

# ------------------------------------------------------------- validation --

def collect_warnings():
    warns = []
    for n in BOXES:
        w, h = n["w"], n["h"]
        if n.get("diamond"):
            w1 = est_width(n["dtitle"], 13.5)
            w2 = est_width(n["dsub"], 11.5, 11.5)
            if w1 > w * 0.62:
                warns.append(f'{n["id"]} diamond title {w1:.0f} > {w*0.62:.0f}')
            if w2 > w * 0.56:
                warns.append(f'{n["id"]} diamond sub {w2:.0f} > {w*0.56:.0f}')
            continue
        if n.get("custom"):
            usable = w - 28
            for i, line in enumerate(RULE_LINES + RULE_FOOT):
                fsz = 12.5 if i < len(RULE_LINES) else 11.0
                ew = est_width(line, fsz, 11.5)
                if ew > usable:
                    warns.append(f'{n["id"]} rule line {i} {ew:.0f} > {usable}')
            continue
        usable = w - 2 * (n.get("pad", 14))
        ts = n.get("ts", 16.5)
        cts = 12.5 if ts > 14 else ts
        ew = est_width(n["title"], ts, cts)
        if ew > usable:
            warns.append(f'{n["id"]} title {ew:.0f} > {usable}')
        for i, line in enumerate(n["lines"]):
            lw = est_width(line, 12.5, 11.5)
            if lw > usable:
                warns.append(f'{n["id"]} line {i} {lw:.0f} > {usable}')
        tb, bb = box_offsets(n)
        if bb is not None and n["lines"]:
            last = bb + (len(n["lines"]) - 1) * n.get("lh", 16.0)
            if last > h - 4:
                warns.append(f'{n["id"]} vertical overflow: last baseline {last} > {h-4}')
    ew = est_width(HEAD["desc"], 14.5)
    if 64 + ew > 1286:
        warns.append(f'header desc {ew:.0f} ends at {64+ew:.0f} > 1286')
    ew = est_width(HEAD["title"], 36)
    if 64 + ew > 1536:
        warns.append(f'header title {ew:.0f} too wide')
    for name, note in (("query note", QUERY_NOTE), ("query note2", QUERY_NOTE2)):
        ew = est_width(note, 11.5, 11.5)
        if 180 + ew > 1536:
            warns.append(f'{name} too wide: {ew:.0f}')
        
    for e in EDGES:
        pts = e["pts"]
        if len(pts) > 2:
            for a, b in zip(pts, pts[1:]):
                if abs(a[0]-b[0]) > 0.01 and abs(a[1]-b[1]) > 0.01:
                    warns.append(f'{e["id"]} diagonal segment {a}->{b}')
    # node bounding boxes stay inside the canvas body
    for n in BOXES:
        if n["x"] < 64 or n["x"] + n["w"] > 1536 or n["y"] < 128 or n["y"] + n["h"] > 835:
            warns.append(f'{n["id"]} outside body bounds')
    return warns

# ------------------------------------------------------------------- svg --

def build_svg():
    P = []
    add = P.append
    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900">')
    add("<defs>")
    add('<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#101C2C"/></marker>')
    add("</defs>")
    add(f'<rect x="0" y="0" width="1600" height="900" fill="{C["bg"]}"/>')

    # header
    add(svg_rich(64, 44, HEAD["eyebrow"], 12.5, C["teal"], weight="700", ls=2))
    add(svg_rich(64, 86, HEAD["title"], 36, C["ink"], weight="700"))
    add(svg_rich(64, 112, HEAD["desc"], 14.5, C["body"]))
    add(f'<rect x="1290" y="40" width="246" height="34" rx="17" fill="{C["ink"]}"/>')
    add(svg_rich(1413, 62.5, HEAD["week"], 13.5, C["card"], weight="700", anchor="middle"))
    add(f'<rect x="1346" y="86" width="190" height="30" rx="15" fill="{C["teal_bg"]}" stroke="{C["teal"]}" stroke-width="1.3"/>')
    add(svg_rich(1441, 105.5, HEAD["rule_pill"], 12.5, C["teal"], weight="700", anchor="middle"))

    # swimlanes
    for lane in LANES:
        y, h = lane["y"], lane["h"]
        add(f'<rect x="{LANE_X}" y="{y}" width="{LANE_W}" height="{h}" rx="18" fill="{C["card"]}"/>')
        add(f'<path d="{left_round_path(LANE_X, y, LANE_STRIP_W, h, 18)}" fill="{lane["tint"]}"/>')
        add(f'<path d="{left_round_path(LANE_X, y, LANE_STRIP_W, h, 18)}" fill="none" stroke="{C["line"]}" stroke-width="1"/>')
        add(f'<rect x="{LANE_X}" y="{y}" width="{LANE_W}" height="{h}" rx="18" fill="none" stroke="{C["line"]}" stroke-width="1.6"/>')
        tx = LANE_X + 16
        add(svg_rich(tx, y + 34, lane["label"], 19, C["ink"], weight="700"))
        add(svg_rich(tx, y + 58, lane["mono"], 11, lane["accent"], weight="700", code_fs=11, mono_all=True))
        for i, line in enumerate(lane["lines"]):
            add(svg_rich(tx, y + 80 + i * 18, line, 11, C["body"]))

    # nodes
    for n in BOXES:
        x, y, w, h = n["x"], n["y"], n["w"], n["h"]
        fill, stroke, dashed = KIND[n.get("kind", "teal")]
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        if n.get("diamond"):
            cx, cy = x + w / 2, y + h / 2
            add(f'<path d="M {cx} {y} L {x+w} {cy} L {cx} {y+h} L {x} {cy} Z" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>')
            add(svg_rich(cx, cy - 3, n["dtitle"], 13.5, C["ink"], weight="700", anchor="middle"))
            add(svg_rich(cx, cy + 14, n["dsub"], 11.5, C["body"], anchor="middle", code_fs=11.5))
            continue
        add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="1.6"{dash}/>')
        if n.get("custom") == "rule":
            add(f'<text x="{x+14}" y="{y+27}" font-family="{FONT}" font-size="17" font-weight="700" fill="{C["ink"]}">{esc(n["title"])}</text>')
            for i, line in enumerate(RULE_LINES):
                add(svg_rich(x + 14, y + 50 + i * 15.4, line, 12.5, C["body"], code_fs=11.5))
            add(f'<rect x="{x+14}" y="{y+202}" width="{w-28}" height="1" fill="{C["line"]}"/>')
            for i, line in enumerate(RULE_FOOT):
                add(svg_rich(x + 14, y + 216 + i * 13, line, 11, C["muted"], code_fs=11))
            continue
        ts = n.get("ts", 16.5)
        cts = 12.5 if ts > 14 else ts
        tb, bb = box_offsets(n)
        add(svg_rich(x + 14, y + tb, n["title"], ts, C["ink"], weight="700", code_fs=cts))
        for i, line in enumerate(n["lines"]):
            add(svg_rich(x + 14, y + bb + i * n.get("lh", 16.0), line, 12.5, C["body"], code_fs=11.5))

    # query datastore note + route-scope footnote (lane 3)
    add(svg_rich(180, 723.5, QUERY_NOTE, 11.5, C["muted"], code_fs=11.5))
    add(svg_rich(180, 736.5, QUERY_NOTE2, 11.5, C["muted"], code_fs=11.5))

    # edges
    for e in EDGES:
        d = "M " + " L ".join(f"{px} {py}" for px, py in e["pts"])
        dash = ' stroke-dasharray="6 5"' if e.get("kind") == "dashed" else ""
        add(f'<path d="{d}" fill="none" stroke="{C["ink"]}" stroke-width="2" stroke-linejoin="round" marker-end="url(#arrow)"{dash}/>')
    for e in EDGES:
        if e.get("label"):
            if e.get("label_pos"):
                lx, ly = e["label_pos"]
                anchor = e.get("label_anchor", "middle")
            else:
                lx, ly = edge_midpoint(e["pts"])
                ly += 4
                anchor = "middle"
            halo_w = e.get("label_halo", 4)
            add(svg_rich(lx, ly, e["label"], 11.5, C["ink"], weight="700",
                         anchor=anchor, halo=halo_w > 0, halo_w=halo_w))

    # footer
    add(f'<rect x="64" y="850" width="1472" height="1.2" fill="{C["line"]}"/>')
    add(svg_rich(64, 868, FOOT["left"], 12, C["muted"]))
    add(svg_rich(800, 868, FOOT["center"], 11.5, C["muted"], anchor="middle"))
    add(svg_rich(1536, 868, FOOT["right"], 12, C["muted"], anchor="end"))
    add("</svg>")
    return "\n".join(P)

# ---------------------------------------------------------------- drawio --

DRAWIO_BASE = ("whiteSpace=wrap;html=1;fontFamily=Microsoft YaHei;fontColor=#101C2C;")


def d_text_cell(cid, x, y, w, h, value, style):
    return (f'<mxCell id="{cid}" value="{attr(value)}" style="{style}" vertex="1" parent="1">'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')


def build_drawio():
    cells = []
    add = cells.append
    add('<mxCell id="0"/><mxCell id="1" parent="0"/>')

    # background (locked=false so still editable)
    add(d_text_cell("bg", 0, 0, 1600, 900, "",
                    f"rounded=0;whiteSpace=wrap;html=1;fillColor={C['bg']};strokeColor=none;"))
    # lanes
    for lane in LANES:
        y, h = lane["y"], lane["h"]
        add(d_text_cell(lane["id"], LANE_X, y, LANE_W, h, "",
                        f"rounded=1;absoluteArcSize=1;arcSize=36;whiteSpace=wrap;html=1;fillColor={C['card']};strokeColor={C['line']};strokeWidth=1.6;"))
        label_html = (f'<div style="line-height:1.22;"><div style="font-size:19px;font-weight:700;color:{C["ink"]};">{esc(lane["label"])}</div>'
                      f'<div style="font-family:Consolas, monospace;font-size:11px;font-weight:700;color:{lane["accent"]};margin-top:7px;">{esc(lane["mono"])}</div>'
                      f'<div style="font-size:11px;color:{C["body"]};margin-top:8px;line-height:1.6;">' + "<br>".join(esc(s) for s in lane["lines"]) + "</div></div>")
        add(d_text_cell(lane["id"] + "_strip", LANE_X, y, LANE_STRIP_W, h, label_html,
                        f"rounded=1;absoluteArcSize=1;arcSize=36;whiteSpace=wrap;html=1;fillColor={lane['tint']};strokeColor={C['line']};strokeWidth=1;align=left;verticalAlign=top;spacingLeft=14;spacingTop=12;"))

    # header / footer as text cells
    add(d_text_cell("hdr_eyebrow", 64, 30, 900, 20, HEAD["eyebrow"],
                    f"text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=12.5;fontStyle=1;fontColor={C['teal']};"))
    add(d_text_cell("hdr_title", 64, 52, 1200, 48, esc(HEAD["title"]),
                    f"text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=36;fontStyle=1;fontColor={C['ink']};"))
    add(d_text_cell("hdr_desc", 64, 98, 1260, 26, esc(HEAD["desc"]),
                    f"text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=14.5;fontColor={C['body']};"))
    add(d_text_cell("hdr_week", 1290, 40, 246, 34, esc(HEAD["week"]),
                    f"rounded=1;absoluteArcSize=1;arcSize=34;whiteSpace=wrap;html=1;fillColor={C['ink']};strokeColor=none;align=center;verticalAlign=middle;fontFamily=Microsoft YaHei;fontSize=13.5;fontStyle=1;fontColor={C['card']};"))
    add(d_text_cell("hdr_rule_pill", 1346, 86, 190, 30, esc(HEAD["rule_pill"]),
                    f"rounded=1;absoluteArcSize=1;arcSize=30;whiteSpace=wrap;html=1;fillColor={C['teal_bg']};strokeColor={C['teal']};strokeWidth=1.3;align=center;verticalAlign=middle;fontFamily=Microsoft YaHei;fontSize=12.5;fontStyle=1;fontColor={C['teal']};"))
    add(d_text_cell("ft_line", 64, 850, 1472, 1.2, "", f"rounded=0;whiteSpace=wrap;html=1;fillColor={C['line']};strokeColor=none;"))
    add(d_text_cell("ft_left", 64, 856, 600, 24, esc(FOOT["left"]),
                    f"text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=12;fontColor={C['muted']};"))
    add(d_text_cell("ft_center", 500, 856, 600, 24, esc(FOOT["center"]),
                    f"text;html=1;strokeColor=none;fillColor=none;align=center;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=11.5;fontColor={C['muted']};"))
    add(d_text_cell("ft_right", 1136, 856, 400, 24, esc(FOOT["right"]),
                    f"text;html=1;strokeColor=none;fillColor=none;align=right;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=12;fontColor={C['muted']};"))
    note_style = f"text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;whiteSpace=nowrap;rounded=0;fontFamily=Microsoft YaHei;fontSize=11.5;fontColor={C['muted']};"
    add(d_text_cell("n_query_note", 180, 714, 1300, 18, html_value(QUERY_NOTE, 11.5, 11.5, bold=False), note_style))
    add(d_text_cell("n_query_note2", 180, 727, 1300, 18, html_value(QUERY_NOTE2, 11.5, 11.5, bold=False), note_style))

    # nodes
    for n in BOXES:
        x, y, w, h = n["x"], n["y"], n["w"], n["h"]
        fill, stroke, dashed = KIND[n.get("kind", "teal")]
        dash = "dashed=1;dashPattern=5 4;" if dashed else ""
        if n.get("diamond"):
            val = (f'<div style="text-align:center;line-height:1.3;"><div style="font-size:13.5px;font-weight:700;color:{C["ink"]};">{html_value(n["dtitle"], 13.5, 13.5)}</div>'
                   f'<div style="font-size:11.5px;color:{C["body"]};margin-top:3px;">{html_value(n["dsub"], 11.5, 11.5, bold=False)}</div></div>')
            add(d_text_cell(n["id"], x, y, w, h, val,
                            f"rhombus;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};strokeWidth=1.6;align=center;verticalAlign=middle;fontFamily=Microsoft YaHei;fontSize=12.5;fontColor={C['ink']};"))
            continue
        if n.get("custom") == "rule":
            body = "".join(f'<div style="font-size:12.5px;color:{C["body"]};line-height:15.4px;">{html_value(line, 12.5, 11.5, bold=False)}</div>' for line in RULE_LINES)
            foot = "".join(f'<div style="font-size:11px;color:{C["muted"]};line-height:13px;">{html_value(line, 11, 11, bold=False)}</div>' for line in RULE_FOOT)
            val = (f'<div style="line-height:1.2;text-align:left;"><div style="font-size:17px;font-weight:700;color:{C["ink"]};margin-bottom:7px;">{esc(n["title"])}</div>'
                   f'{body}<div style="border-top:1px solid {C["line"]};margin:9px 0 5px 0;height:1px;"></div>{foot}</div>')
            add(d_text_cell(n["id"], x, y, w, h, val,
                            f"rounded=1;absoluteArcSize=1;arcSize=24;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};strokeWidth=1.6;align=left;verticalAlign=top;spacingLeft=14;spacingRight=14;spacingTop=9;fontFamily=Microsoft YaHei;fontSize=12.5;fontColor={C['body']};"))
            continue
        ts = n.get("ts", 16.5)
        cts = 12.5 if ts > 14 else ts
        parts = [f'<div style="font-size:{ts}px;font-weight:700;color:{C["ink"]};line-height:1.18;margin-bottom:2px;">{html_value(n["title"], ts, cts)}</div>']
        for line in n["lines"]:
            parts.append(f'<div style="font-size:12.5px;color:{C["body"]};line-height:{n.get("lh", 16.0)}px;">{html_value(line, 12.5, 11.5, bold=False)}</div>')
        val = f'<div style="text-align:left;line-height:1.18;">{"".join(parts)}</div>'
        pad_top = 5 if h <= 63 else (7 if h <= 74 else 9)
        pad_left = 14
        add(d_text_cell(n["id"], x, y, w, h, val,
                        f"rounded=1;absoluteArcSize=1;arcSize=24;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};strokeWidth=1.6;{dash}align=left;verticalAlign=top;spacingLeft={pad_left};spacingRight=10;spacingTop={pad_top};fontFamily=Microsoft YaHei;fontSize=12.5;fontColor={C['ink']};"))

    # edges
    node_by_id = {n["id"]: n for n in BOXES}
    for e in EDGES:
        s, t = node_by_id[e["src"]], node_by_id[e["dst"]]
        p0, p1 = e["pts"][0], e["pts"][-1]
        ex = (p0[0] - s["x"]) / s["w"]
        ey = (p0[1] - s["y"]) / s["h"]
        nx = (p1[0] - t["x"]) / t["w"]
        ny = (p1[1] - t["y"]) / t["h"]
        style = ("edgeStyle=none;rounded=0;html=1;endArrow=block;endFill=1;endSize=7;strokeWidth=2;"
                 f"strokeColor={C['ink']};fontFamily=Microsoft YaHei;fontSize=11.5;fontStyle=1;fontColor={C['ink']};labelBackgroundColor={C['card']};"
                 f"exitX={ex:.4f};exitY={ey:.4f};exitDx=0;exitDy=0;entryX={nx:.4f};entryY={ny:.4f};entryDx=0;entryDy=0;")
        if e.get("kind") == "dashed":
            style += "dashed=1;dashPattern=6 5;"
        label = "" if e.get("label_child") else attr(e.get("label", ""))
        inner = '<mxGeometry relative="1" as="geometry">'
        if len(e["pts"]) > 2:
            inner += '<Array as="points">' + "".join(f'<mxPoint x="{p[0]}" y="{p[1]}"/>' for p in e["pts"][1:-1]) + "</Array>"
        inner += "</mxGeometry>"
        add(f'<mxCell id="{e["id"]}" value="{label}" style="{style}" edge="1" parent="1" source="{e["src"]}" target="{e["dst"]}">{inner}</mxCell>')
        if e.get("label_child"):
            off = e.get("drawio_label_offset", (0, 0))
            add(f'<mxCell id="{e["id"]}_label" value="{attr(e["label"])}" style="edgeLabel;html=1;align=center;verticalAlign=middle;resizable=0;points=[];fontFamily=Microsoft YaHei;fontSize=11.5;fontStyle=1;fontColor={C["ink"]};labelBackgroundColor=none;" vertex="1" connectable="0" parent="{e["id"]}"><mxGeometry x="0" relative="1" as="geometry"><mxPoint x="{off[0]}" y="{off[1]}" as="offset"/></mxGeometry></mxCell>')

    body = "\n".join(cells)
    return ("<mxfile host=\"app.diagrams.net\" agent=\"GUANLAN flowcharts generator (hotnews_event_flow.py)\" version=\"24.7.17\" type=\"device\">\n"
            '  <diagram id="hotnews-event-flow" name="01 热榜采集→事件归并→Top10">\n'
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
    # The Edge window is 1600x1000; crop to the 1600x900 canvas (keep the top 900 rows).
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
