# 观澜 GUANLAN · 第17周矢量图（PPT 简版）

> 给课堂 PPT 用的一屏版流程图：5 张，全部 1600×900、`.drawio` + `.svg` + `.png`；每张 5–8 个大卡片、标题 24–26px、正文 15–17px，一屏能讲清一条主链。
> 详细版（15–22 节点，带函数/边界/公式）仍在 `docs/flowcharts/` 顶层，作为附录或答辩备查。

## 文件

| 前缀 | 内容 | 一屏看什么 |
| --- | --- | --- |
| `00-code-structure-simple` | 代码结构（简） | frontend / server / data prompts / docs/deploy/demo；运行时 dataPath 一栏 |
| `01-hotnews-event-simple` | 热榜采集 → 事件归并 → Top10 | 6 平台刷新 → 归一化/相似度 → events.json → Top10 → 前端 |
| `02-comment-analysis-simple` | 评论上传 → 评论洞察 | 上传 → 后台 job 解析去重 → 4M 评论模型 → labels 校验 → 落盘 → 轮询 → 解锁 |
| `03-report-async-simple` | AI 舆情简报异步生成 | 点击 → 202 job → 组装数据 → 流式生成 → 归档/回退 → 600ms 轮询 → 报告页 |
| `04-system-overview-simple` | 系统总体架构一页总览 | 浏览器 → HTTP API → 四类后台任务 → dataPath + 外部模型/热榜 |

每个前缀均有 `.drawio`、`.svg`、`.png`；生成脚本在 `docs/flowcharts/_src/*_simple.py`，取舍/事实依据在 `docs/flowcharts/_notes/simple-*.notes.md`。

## 怎么用

- **PPT 正文**：优先插 `.svg`（PowerPoint 2019/365：插入 → 图片 → 此设备）；旧版 Office 用 `.png`。
- **要改字/节点/箭头**：draw.io 打开 `.drawio`；或改 `_src/*_simple.py` 后重跑脚本（会自动出 `.svg`/`.drawio` + `--png` 截图）。
- 需要追根溯源、看函数行号/边界条件时，再看 `docs/flowcharts/00..05-...` 详细版和 `_notes/QA-factual.md` / `QA-visual.md`。

## 取舍

- 简版只保留主线；省略异常细分/参数/行号等，事实依据见各自 notes。
- 主要口径：无预警；评论区全量返回（无200上限）；labels 唯一全覆盖校验；提示词在 dataPath/prompts；AIReportMaxTokens=20000；评论模型 subq-savant-1.4-free；简报/事件研判 deepseek-v4.1-flash。
