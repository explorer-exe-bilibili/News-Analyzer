# 第16周前端改动清单（后端已实现，2026-12-19）

给前端队友：以下接口/字段已就绪，按需接入；旧接口行为不变。详见 docs/api-integration.md 第 12 节。

## 1. 时间戳：页面不再写死整点

- 后端调度已改为**每小时整点 +1 秒**刷新（启动首刷、手动刷新照旧），页面现有「每小时整点同步」文案可以保留。
- 仍建议把 `latestHour()` 换成后端真实 `updatedAt`：`GET /api/hotnews` 现在/已有返回 `updatedAt`（字符串 `YYYY-MM-DD HH:MM:SS`）。
- 位置：frontend/assets/js/app.js 的 hero「热榜同步于」、事件列表「数据更新于」、侧栏同步时间（约 766 / 1089 / 3130 行，`latestHour()` 定义在 258 行）。显示为 `HH:mm`（不是今天可显示 `M月D日 HH:mm`）。
- 实测：updatedAt 是该次快照完成时间，如 `2026-12-19 01:00:02`。

## 2. 事件 AI 研判进度条（新接口）

- `GET /api/ai/status` → `{enabled, model, topN, total, done, degraded, running, pending, failed, updatedAt}`
  - 总览/事件页在 `enabled=true` 且 (`pending>0 || running>0`) 时每 2~5 秒轮询，显示「AI 研判生成中 done/total」进度条；`pending=0 && running=0` 后停并隐藏。
  - `degraded` = 模型失败已写规则模板版（source=rules）的数量，下一次整点会重试。`enabled=false` 或 `topN=0` 就不显示进度条。
- 事件对象 `event.ai` 现在会有值（有缓存时）：`{headline, summary, insights[], suggestions[], confidence, responseWindow, source, generatedAt}`，列表与详情都带。`source` 为 `model` 或 `rules`，可以给 `rules` 加个小标签「规则版」。没有 ai 的事件照旧显示「AI 研判待接入」。

## 3. 评论分析流式输出（A9 响应新增字段）

- `GET /api/analysis/jobs/{jobId}` 在 `analyzing` 阶段可能带 `streamText`（观点摘要，逐步增长，**每次用最新值整体替换显示**，不要追加）。
- `status=done` 时带 `insight`：`{summary, keywords[], positive, neutral, negative, source:"model"|"rules"}`（positive/neutral/negative 是条数；source 为 rules 表示规则降级）。
- 评论对象新增可选 `labelSource`：`model` / `rules`（规则降级时也有）。`score`/`stance` 模型成功时已被模型值覆盖；详情里的 `sentiment`/`stance` 会在任务 done 后重新请求 `/api/events/{id}` 时更新。
- **轮询上限**：之前最多 120 次×700ms≈84 秒要放宽到约 **330 秒**（后端 `AICommentBudgetSec` 默认 300 秒 + 余量）；模型慢/重试时可能要一两分钟，期间显示 streamText + progress。
- 建议 UI：上传后的分析进度区里显示 `streamText`（小字「AI 观点摘要生成中…」）；done 后用 `insight.summary` + `insight.keywords` 展示；`source=rules` 时标注「规则版」。

## 4. 简报生成 / 归档：切掉本地四步模拟

- 生成：`POST /api/reports/generate`，JSON body `{ "range": "24h" | "7d" | "30d" }`（focus/style 可省，当前忽略）。
  - 成功 200：`{ "ok": true, "report": { ...完整 Report 对象... } }`
  - 失败 400：`{ "message": "..." }`（range 非法等）
- 归档：`GET /api/reports` 返回真实数组（新的在前）；生成成功后再调一次刷新列表即可。
- Report 已有字段：id,title,period,status,date,dateShort,weekday,issue,range，另新增可选 `createdAt`, `summary`（一句话总结）, `sections:[{title,text}]`（核心结论/重点事件/高频关键词/关注建议）。
- 前端当前报告预览 `reportHTML(report, events, overview, alerts)` 用的是实时 events/overview；可以直接改成展示 `report.sections`/`report.summary`，或保留原模板并把 `report.title/period/date...` 用后端返回值。
- 生成是同步模板式（很快），不需要轮询。

## 5. 其他

- `event.ai`、`streamText`、`insight`、`labelSource` 都是可选字段；缺省时保持旧 UI 的「待接入」/空态即可。
- `/api/reports` 现在是真实归档，不再是 `[]`；归档空时才显示「暂无简报」。
- `/api/alerts` 仍恒 `[]`（第17周再做）；`/api/hot-topics` 仍未实现。
