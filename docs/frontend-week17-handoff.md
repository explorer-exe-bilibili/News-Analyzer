# 第17周前端配合清单（2026-12-23）

> 后端 top10 过滤已上线；评论分析升级 / AI 舆情简报是本轮后端改动（随本轮构建部署）。本文档按 **必须改 / 我们正在改 / 后面再说** 分类。

## A. Top10 过滤（后端已上线，前端还没跟上，优先改）

参考旧文档 `docs/frontend-top10-handoff.md`，实际后端当前行为：

- `GET /api/events` **无参默认**只返回最新快照各平台前 10（约 60 条，会随整点变，**不要写死 60**）；每项新增 `topRank`（1~10），`rank` 也等于它，按 topRank 升序。
- `GET /api/events?scope=all` → 全量事件库（约 5500，可再带 `withinDays=N`）；`?withinDays=N`（不带 scope）仍是旧「近 N 天窗口」。
- `GET /api/overview` 新增 `activeTop10`（过滤后活跃数，= 默认事件列表长度），`active` 保留旧义（过滤前）。
- `related` 已由后端限制在 top10 内，前端的 `all.find` 逻辑不用动。

### A1. `frontend/assets/js/app.js` 总览指标

1. **活跃议题 KPI 卡片**（约 709-719 行）：主数字改用 `overview.activeTop10`（现在 `overview.active` 会显示过滤前的旧数，现在是 976 左右）。
   - 该卡片 `.kpi-foot` 右下角小字显示 `过滤前 {overview.active}`（一句完整文案也可：`过滤前 976`），样式沿用 `.kpi-foot` 的 space-between，加一个 `margin-left:auto` 的 span 即可。
   - 兜底：`overview.activeTop10 ?? overview.active`。
2. **hero 副标题**（约 737 行）：「识别 N 个活跃议题」→ `overview.activeTop10`。
3. **报告 fallback 里的活跃议题**（约 2129 行以及 2189/2234 附近的 `activeText`）→ `overview.activeTop10`（`?? overview.active`）。
4. 事件页/空态文案（约 1214-1239 行）可补一句「当前快照各平台前 10」。

### A2. `api.js` + 全量列表入口

- `api.js` 的 `events()` 目前不带参数；加上 query 支持，如 `events({scope:'all'})` → `/api/events?scope=all`。
- **数据导入页**（约 2349 行 `await API.events()`）：改用 `scope:"all"`。否则事件下拉只剩 60 个，旧的 `state.analysis`（12/15 的评论事件）会找不到、`analysisCount()/events.length` 分子会大于分母。
- **全局搜索**：搜索池现在用 `state.eventsCache`（60 条），而关键词来自全部热榜 → 点关键词会大量 0 命中。搜索要单独拉 `scope:"all"` 的池（或至少让搜索有全量入口）。
- 其余调用保持默认 top10：dashboard 首屏（约 655）、事件页（1060）、刷新按钮（1164）、简报页（1938）。
- `eventDetailPage` 里约 1298 的 `API.events()`（related 查找）默认 top10 即可。

## B. 评论分析升级（本轮后端已改；部署后生效，前端要配合）

### B1. 去掉前端的 10MB / 10 万行拦截

- `app.js` 约 **2645** 行：`if (file.size > 10 * 1024 * 1024) ... 文件超过 10 MB` —— 后端已取消 10MB 上限，前端这个硬拦截要删掉/改成提示不拦。
- 约 **2684** 行：`if (dataRows.length > 100000) ... 单次最多分析 100,000 条评论` —— 同样删掉。
- `lockedInsightHTML` 约 **1669** 行文案「文件最大 10 MB」也要改。
- 大文件上传/解析在前端可能较慢（`file.arrayBuffer()` 全量读入）；如担心浏览器卡，可提示「大文件请稍候」，不要硬拦。
- `api.js` 的超时我们已经改好（`xhr.timeout=600000`、poll deadline=3600000、超时文案 60 分钟）——保留，不要回退。

### B2. 新字段：`insight.keyFindings` 和持久化的 `event.commentInsight`

- `/api/analysis/jobs/{id}` 的 `done.insight` 新增 `keyFindings: string[3~5]`；`positive/neutral/negative` 现在是**百分比整数**（不是条数）。上传成功结果块（`upload` 约 2784 行附近）要加 `keyFindings` 列表展示。
- `GET /api/events/{id}` 现在会带 `commentInsight`（该事件最近一次持久化的评论洞察）：
  ```json
  { "eventId":"...", "batchId":"...", "jobId":"...", "summary":"150~250字", "keywords":["..."], "keyFindings":["..."], "positive":55, "neutral":25, "negative":20, "source":"model|rules", "model":"subq-savant-1.4-free", "sampleCount":197, "generatedAt":"2026-12-22 ..." }
  ```
- 详情页目前只从 `localStorage`（`analysisFor(event.id)`）读 `insightSummary/insightKeywords`，换浏览器/清缓存就丢。要改成：**优先用 `event.commentInsight`**（有就显示 summary/keywords/keyFindings；`source==="rules"` 标「规则版」），localStorage 的旧记录只作兜底；`#comment-insight` 区块（约 1475 行）也用它。
- 重复上传全部是旧评论时，job 会 `failed`，message =「本次上传没有新增评论（为空或与已有语料重复）」，前端直接展示该 message 即可。

## C. AI 舆情简报（**我们这边正在改，队友先别动 report 相关 app.js/api.js**）

- 后端报告将新增 `headline`、`summary`（executiveSummary 250~350 字）、`sections`（6 节：总体态势/重点事件解析/平台与关键词/情绪与立场/风险提示/关注建议）、`keySignals[]`、`suggestions[]`、`citedEventIds[]`、`dataGaps[]`、`source:"model"|"rules"`、`model`、`generatedAt`。
- 报告页展示新字段；`source==="model"` 时徽标改「AI 生成 · 需人工复核」，旧报告无 source 仍显示「自动汇总」。
- `generateReport` 需要的更长超时（request 的 options.timeoutMs）也在我们这里改，**等我们合完再通知**。

## D. 后面才做的（现在别动）

- 流式进度（评论 `streamChars/streamTokens`、报告/事件简报 job 轮询）——用户已批准，尚未实现。
- AI 事件简报、提示词外置配置——尚未实现。
