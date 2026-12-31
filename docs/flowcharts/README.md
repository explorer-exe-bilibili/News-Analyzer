# 观澜 GUANLAN · 第17周矢量图（系统分析 / 可编辑）

> 为《专业导论实践大作业》评分细则「代码结构 + 2~3 个核心功能函数调用流程图（可编辑矢量图）」准备。
>
> **PPT 上课用 → 直接用 [simple/ 简版](simple/README.md)（5 张一屏图，大字号）**；本目录顶层 00–05 是详细版，作为报告附录/答辩备查。
> 所有图均为 **1600×900（16:9）纯矢量**：`.drawio`（mxfile，可编辑） + `.svg`（可缩放矢量） + `.png`（1600×900 预览）。

## 文件清单

| 文件前缀 | 内容 |
| --- | --- |
| `00-code-structure` | 代码目录结构图 |
| `01-hotnews-event-flow` | 核心功能流程 1：热榜采集 → 事件归并 → Top10 |
| `02-comment-analysis-flow` | 核心功能流程 2：评论 CSV → 4M 评论模型 → 洞察持久化 |
| `03-report-async-flow` | 核心功能流程 3：AI 舆情简报异步 job + 流式进度 + 归档/回退 |
| `04-event-ai-flow` | 补充：事件 AI 研判 15 worker 后台队列 |
| `05-system-architecture` | 系统总体架构 / 部署拓扑 |

每个前缀都有 `.drawio` / `.svg` / `.png`（18 个图形文件齐全），事实依据与验收记录在 `_notes/<前缀>.notes.md`，可复现生成脚本在 `_src/<前缀>.py`。

**建议取用**：PPT / 文档正文优先用 `01`、`02`、`03` 三张核心功能流程图 + `00` 代码目录结构；`05` 总体架构用于项目技术介绍，`04` 事件 AI 研判可作为补充或附录。`docs/flowcharts/_notes/contact-sheet.png` 是六图缩略总览。

## 统一视觉规范（观澜设计系统）

- 画布 1600×900，外背景 `#F4F0E7`；主卡片 `#FFFDF8`；墨色 `#101C2C`；正文 `#1D2836`；辅助 `#756E61`；分隔线 `#D5CBB8`。
- 语义色：teal `#1F6F6B`/`#E3EFEB`（核心处理）；gold `#B1873F`/`#F6ECD8`（AI 模型）；blue `#436B8E`/`#E7EDF5`（前端/输入）；violet `#76658D`/`#EEE9F4`（外部源）；red `#B4452F`/`#F8E7DF`（异常/回退）；green `#2F7D5D`/`#E4F0E9`（完成）；中性深灰/灰虚线（存储）。
- 顶部：小 eyebrow + 34~38px 粗标题 + 一行 15~16px 说明；右上小胶囊「第17周 · 系统分析」。底部细线 + 页脚「观澜 GUANLAN · 2026-12 · 可编辑矢量图（draw.io / SVG）」+ 页码/图号。
- 正文区约 x=64..1536、y=130..835；卡片圆角 14–18、描边 1.5–2；节点标题 17–22px；正文 12.5–15px；函数名 11.5–13px 等宽（Consolas / Cascadia Code）。中文字体 `Microsoft YaHei`, fallback `Segoe UI, sans-serif`。字号不小于 11px。
- 同步实线、异步/后台线程/可选虚线；箭头 2px + 实心三角箭头；可加带圈步骤编号。不要光栅图片、不要水印/emoji、不要外部 logo。不要文字压线或溢出。
- `.drawio` 必须是合法 mxfile（mxCell 形状/文字/连线均可独立编辑，连线有 source/target）；`.svg` 用原生 rect/path/text/tspan，禁止 `<image>` / `foreignObject`。

## 事实来源

- 源码：`server/src/{main.cpp, ai/, analysis/, api/, builder/, event/, util/}`、`server/include/`、`frontend/assets/js/{app.js,api.js,config.js}`。
- 数据布局 / 契约：`docs/backend-architecture.md`、`docs/api-integration.md`（v1.6）与 `README.md`。
- 当前关键事实：预警已删除；评论详情返回全部（无 200 上限）；`labels` 唯一全覆盖校验后重试；提示词外置 `data/prompts/*.md`；`AIReportMaxTokens=20000`；评论模型 `subq-savant-1.4-free`；事件研判/舆情简报模型 `deepseek-v4.1-flash`；热搜 6 平台、事件合并阈值 0.90 / 灰区 0.60。

## 验证 / QA 状态

- 2026-12-31 独立 QA：**事实复验 PASS**（首轮 2 个 BLOCKER + 4 个 SHOULD + 2 个 COSMETIC 已修并复验；F1–F8 全关闭，仅剩 1 条脚注省略子目录的 COSMETIC，不影响使用）；**视觉/结构复验 PASS**（首轮 3 项已关闭，0 未闭项）。
- 6/6 SVG：viewBox 1600×900、`<image>` / `foreignObject` = 0、最小字号 11.0–11.5px；6/6 drawio：合法 mxfile/mxGraphModel，mxCell id 唯一、edge source/target 全部有效；6/6 PNG：1600×900 RGB。
- 详细记录：[QA-factual.md](_notes/QA-factual.md)、[QA-visual.md](_notes/QA-visual.md)、六份 `_notes/<前缀>.notes.md`、缩略总览 `_notes/contact-sheet.png`。

## PPT 使用提示

- 在 PowerPoint（2019/365）用「插入 → 图片 → 此设备」选 `.svg`（比 PNG 清晰）；部分旧版 Office 可用同名 `.png`。
- 要改文字/节点/箭头：用 draw.io（diagrams.net）打开 `.drawio`，或改 `_src/<前缀>.py` 顶部的文本/坐标后重跑生成脚本（自动生成 SVG/drawio + 自检，`--png` 可重新截图）。
- 图内所有文字已按当前源码核对（HEAD `394963c`）；如后续代码再变，请同步更新图与 `_notes`。
