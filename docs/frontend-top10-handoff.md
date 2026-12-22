# 第17周前端配合清单：当前快照 Top10 过滤 + 活跃议题前后对比（2026-12-22）

后端已改好并会上线（`/api/events` 默认只返回「当前最新快照各平台前 10」的事件，**不再默认 3 天窗口**）。当前约 60 条（每小时快照变，**不能写死 60**）。

## 1. 总览「活跃议题」卡片（app.js 约 709-719 行）

- 主数字 `overview.activeTop10`（过滤后，例 60）放在现在 `743` 的位置。
- 过滤前数量 `overview.active`（原值，例 844/988）放到**该卡片右下角小字**，例如：`过滤前 844`。
  - `.kpi-foot` 现在是 `display:flex; justify-content:space-between`（app.js 716-718 行的 span + 可加 `style="margin-left:auto"` 的 span）；文案可写「过滤前 N」。
- 兜底：`overview.activeTop10` 缺省时用 `overview.active`。

## 2. 其它 `overview.active` / 活跃议题文案

- hero 副标题（约 737 行）：「识别 N 个活跃议题」→ 用 `overview.activeTop10`（可括注过滤前）。
- 简报 fallback 的三处活跃议题（约 2127 / 2189 / 2234 行）→ 用 `overview.activeTop10`（`?? overview.active` 兜底）。
- 另一处 4.x/旧文档文案「近 3 天活跃事件」→ 改成「当前快照各平台前 10」。

## 3. 事件列表：默认就是 60 条，不需要改调用

- `API.events()` 不传参数 → 后端默认 Top10。`state.eventsCache.length` 即过滤后数量，侧栏「热点事件 N」、计数、卡片、排行榜都会自动变 60。
- 每项卡片新增 `topRank`（快照排名 1~10，`rank` 也等于它），按 topRank 升序。
- 事件页结果行/空态文案（app.js 约 1214-1239）建议注明「当前快照各平台前 10」口径。
- `related` 已由后端限制在 top10 内，现有前端解析逻辑不用改。

## 4. 需要全量事件的入口（重要）

- `api.js` 的 `events()` 加 query 参数支持（如 `events(params)`），可调用 `API.events({scope:"all"})`；`scope=all` 返回全量事件库（约 5500），可再带 `withinDays=N`。
- **数据导入页**（约 2347 行 `API.events()` / 导入历史 / 事件选择器）：改用 `scope=all`，否则只剩 60 个事件可选，旧的 20 个带语料的 12/15 事件/本地 import 历史（`analysisCount()/events.length` 分子>分母、标题「未知事件」）都会异常。
- **全局搜索**：现在搜索池是 `state.eventsCache`（60 条）+ 关键词来自全部热榜 → 点关键词容易 0 结果。建议搜索单独用 `scope=all` 的数据池（或关键词跳转时提醒），不要只搜 top10。
- 其余：dashboard 首屏（约 655 行）、事件页（1060）、刷新按钮（1164）、简报页（1936）用默认即可。

## 5. 不需要改的

- AI 进度门禁：默认 `AIEventTopN=60`（不是 -1），原判断 `topN>0` 有效；`/api/ai/status.total` 会变 60（现在 20），`done/running/pending` 自动体现，页面无需改。
- `volume/scanned/positive/neutral/negative/health/trend/keywords/sources` 都不随过滤变化。

## 6. 验收

- 总览「活跃议题」主数字 = `/api/events` 返回条数 = `overview.activeTop10`；右下小字 = `overview.active`（过滤前）。
- 事件列表和侧栏「热点事件 N」为 60 左右；事件页搜索/导入页能看到全部事件（scope=all）。
