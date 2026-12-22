# 「当前快照 Top10」事件过滤影响面审计（task-2）

> 只读审计；2026-12-22 18:06 实测线上 orangepi5plus `/www/wwwroot/guanlan.1class.top/data`（hotnews.json `updatedAt=2026-12-22 18:00:11`、events.json `savedAt=18:00:12`），本地 main `ccf3415`。60 会随整点刷新变化，代码/文档不得写死 60。

## 1. 口径与线上实测

- **严格口径**：`hotnews.json` 的 `platforms[code].items` 中 `rank` 为整数且 1..10 的条目（6 平台 × 10 = 60 行），以 `item.title` 匹配 `events.json` 事件的 `title`/`aliases`，按 event id 去重。18:06：**60 行 → 60 个不同事件、60/60 精确命中 `event.title`、无重复**；60/60 在 `eventManager.list(1)` 中。
- 对比数字：全库 5289；`list(1)`=**844**（原 `overview.active`）；`list(3)`=**2560**（18:02 为 2520）；3 天窗内 `rankHistory.back().rank≤10`=**261**（18:02 约 257；全库 649），其中仅 60 在快照 top10，**201 个是旧排名**；不可用「最新 rank≤10」代替严格口径。
- `event.lastSeen` 取自上游 `publish_time`（`server/src/main.cpp:129-131,141`），当前 top10 全为 09:31–09:32（约 8.6h 前）。top10 应直接由快照派生，**不要先过 `list(withinDays)`**，否则在榜但发布时间旧的事件会漏。
- 连带现状：top10 的 60 个 **corpus=0、ai=7（全部 model）**；全站语料目录 20 个、无一在 active/top10；AI 缓存 159 条（156 model/3 rules），active 内 29 条（22 条非 top10）。`config.json` 无 `AIEvent*` 键 → 生效默认 `AIEventTopN=20`。
- 排名语义：`card.rank` 来自 `rankHistory.back().rank`（`server/src/builder/eventsBuilder.cpp:95-99,313-316`），是「最后被看到的平台排名」而非快照排名。今天 60/60 的 latestRank 恰等于快照 rank、每事件仅 1 平台，但不可依赖；建议 top 列表新增 `topRank`（快照内最小 rank）用于排序/展示，或明确保留 `rank` 并说明。

## 2. 推荐实现骨架（单一事实来源，避免 60 在两处不一致）

- `server/src/api/hot_news.cpp:418-428`：`getPlatformHotNews()` 解锁后返回 `cache` 引用（既有数据竞争）。新增 `hotNewsApi::snapshotTop(int perPlatform=10)`（声明 `server/include/api/hot_news.h:88-96`）：**持 `mtx` 拷贝** `cache[code]`，按 `Platforms::all` 取 `rank` 为整数且 `1<=rank<=perPlatform` 的条目、每平台按 rank 升序（当前各平台 rank 1..10 完整无缺），输出 `{title, platform, rank}` 行列表。
- 标题→事件 id：优先 `eventManager` 的 `aliasIndex`（`server/include/event/eventManager.h:31`、`server/src/event/event.cpp:54` 补 title 到 aliases；`eventManager.cpp:279-281` 载入时用 `matcher::normalize` 建索引）；建议加 `eventManager::resolveTitles(titles)`（持锁查索引，未命中再规范化兜底），避免每请求 `list(0)` 拷贝 5289 条。当前 60/60 精确命中；未命中行应跳过，`activeTop10` 取实际命中的 distinct id 数，保证与列表长度恒等。
- `server/src/builder/eventsBuilder.cpp:350-367` / `server/include/builder/eventsBuilder.h:23-28`：保留 `buildList(int)`，新增 `buildTopList()`（或 `buildList(int, scope)`）；从快照 top 行取 id 后用 `buildCard` 组装，**按快照 rank 排序**（当前 buildList 按 latestRank 稳定排序）。`card.sources` 仍是历史累计 `event.platforms`（`eventsBuilder.cpp:318-324`），不保证只含当前快照平台。
- 只过滤列表读路径：**不动** `eventManager::list`（`server/src/event/eventManager.cpp:217-229`，仍被详情候选、AI 等复用）、`eventManager::find`（231-237）、`buildDetail`/`buildTrend`（`eventsBuilder.cpp:369-469`）。旧事件仍可按 id 打开详情/趋势。

## 3. 后端调用点清单

| 位置 | 现状 | 过滤后/建议 |
| --- | --- | --- |
| `server/src/main.cpp:224-231` `/api/events` | 默认 `withinDays=3` → `buildList(3)`；`?withinDays=N>0` 覆盖 | 无参默认 → `buildTopList()`；保留显式 `withinDays=N` 走旧窗口；另加 `scope=top10\|all`（或 `scope=recent`）便于导入/搜索/兼容，非法值策略需明确（§7） |
| `server/src/main.cpp:219-222` `/api/overview` | range 传 overviewBuilder | 路由不变；响应加字段（§4） |
| `server/src/builder/overviewBuilder.cpp:75-77,214`、`overviewBuilder.h:26` | `getActive()`=`list(1).size()`=844；`result["active"]` | 新增 `getActiveTop10()`= top 集合 distinct id 数（复用 §2 helper）；`active` 保留旧值；其余统计不变（§4） |
| `server/src/builder/reportService.cpp:158-160` | `overview=build(range)`；`events=buildList(0)`（全库）；`keywords=build(range)` | `events=buildTopList()`，让「重点事件」/最高热度只来自 top10；`range` 对事件集合不起作用，保持 |
| `reportService.cpp:178-204` | `active=overview["active"]`；summary 写「活跃事件 N 个」；topTitle/joinTopEvents 取 events 前 3 | 使用 `activeTop10`，建议文案「当前快照 Top10 事件 60 个（过滤前活跃议题 844 个）」；`joinTopEvents` 仍取前 3；可加 `scope:"top10"` 供前端/文档识别 |
| `server/src/ai/eventAi.cpp:242-273`（244-255）、`:340`；`server/include/ai/eventAi.h:20,46`；`server/src/core/defaultConfig.cpp:16` | `topN=AIEventTopN` 默认 20；候选 `buildList(0)` 取前 topN | 候选改为 `buildTopList()`（top10 全集）；`AIEventTopN` 默认 20→**60**（或 -1=全部 top10，但需修前端门禁，§5）；`topN==0` 仍关闭；调度由 `main.cpp:180-186` 启动 + refreshHook 触发，不变。否则只覆盖 20/60，当前 22 条 active 非 top10 的旧 AI 缓存列表里也看不到 |
| `server/src/ai/eventAi.cpp:322-350` `/api/ai/status` | `total=roundIds.size()`、`topN` | 候选改 top10 后 `total` 变 60；`done/degraded/pending` 口径不变；old 非 top10 缓存不参与本轮进度 |
| `server/src/analysis/analysisManager.cpp:92-102,289` | 上传校验 `eventManager.find(eventId)`，绑定 corpus | 不改为列表过滤；旧事件仍可被 API 上传。前端下拉是否允许选旧事件另议（§6） |
| `server/src/builder/eventsBuilder.cpp:238-275` `buildRelated` | 候选池 `eventManager.list(0)`（全库），返回 id 数组、最多 2 | 保留全库候选则详情返回非 top10 related id，但前端用 `/api/events` 解析（`frontend/assets/js/app.js:1309-1312`）会静默丢掉；需配套改动。候选池改 top 集合则链接闭合但关联范围变窄（§7） |
| `keywordsBuilder.cpp:40-70`、`overviewBuilder.cpp:62-123,140-207`、`sourcesBuilder.cpp:40-66` | 关键词读 hotNews `history.keywords`；声量/情感/健康读快照全部条目；信源读 hot status | **不受事件列表过滤影响，不需改数**。注意：关键词来自全部快照，点词跳转搜索只搜 top10 时可能 0 命中（§5） |
| `server/src/main.cpp:233-242` `/api/events/{id}`、`/{id}/trend` | `buildDetail`/`buildTrend` 按 id find | 保持不变；旧事件详情/趋势仍 200；`/api/alerts` 无数据 |

## 4. overview 新字段建议（兼容 `active`）

**推荐（加法兼容，A）**：`active` 保持原义=844；新增 `activeTop10`=60（当前快照 top10 distinct 事件数，与默认 `/api/events` 数组长度恒等）；可再加 `activeBeforeFilter`=844 作为旧口径别名/小字字段（与 `active` 同值，便于语义化，二选一即可）。

| 字段 | 值（18:06） | 口径 |
| --- | --- | --- |
| `active`（不变） | 844 | 旧：`eventManager.list(1)` 近 1 天出现过（按 lastSeen） |
| `activeTop10`（新增） | 60 | 新：当前快照各平台 rank 1..10 匹配到的 distinct event id 数；必须与列表同一 helper |
| `activeBeforeFilter`（可选） | 844 | = `active`，给右下角小字用；若不加则前端用 `active` |

- **不变**：`volume`/`scanned`=233（快照全部条目）、`positive`/`neutral`/`negative`/`health`/`healthLabel`、`trend`、`pendingAlerts`、`activeDelta`（仍未返回）。不要因 top10 改情感/声量（除非另定「Top10 情感」，不在本次需求内）。
- **备选 B（不推荐）**：把 `active` 重定义为 60、另加 `activeBeforeFilter`=844。旧前端/旧文档示例/旧调用方会把 60 当旧口径，且 `reportService`、前端多处引用、docs 示例都须同步；只有希望 `active` 名副其实时才选，并写版本说明。
- 前端兼容写法：主数字 `isNum(overview.activeTop10) ? overview.activeTop10 : (isNum(overview.active) ? overview.active : null)`；小字仅在 `isNum(overview.activeTop10)` 时显示 `过滤前 ${fmtNum(overview.active)}`，旧后端不显示避免重复。

## 5. 前端消费点与改法（`frontend/assets/js/app.js`，除注明外）

- **API 层**：`frontend/assets/js/api.js:101-103` `events()` 固定无参 GET；`frontend/assets/js/config.js:21` 端点。若用 `scope`/旧窗口查询，扩展 `events(params)` 并按调用场景传参；否则不改。
- **总览** `652-738, 748-765, 799-816, 865-891`：`655` `API.events()`、`671-676` 写 `state.eventsCache`/`setEventCount(events.length)`/排序、`709-719` KPI 卡片、`737` hero 文案、`748-765` 热点前 5、`799-816` AI 卡片取 `primary.ai`。
  - `709-719` 主数字改 `overview.activeTop10`（`data-count` 同步）；`kpi-foot` 左侧文案改「当前快照各平台 Top10」类，右侧加小字 `过滤前 ${fmtNum(overview.active)}`；`.kpi-foot` 已是 `display:flex; justify-content:space-between; align-items:flex-end`（`frontend/assets/css/style.css:1556-1562`），加带 `margin-left:auto` 的 `<span>` 即可靠右下，小字沿用 `font-size:9.5px`/`muted-2`。`737` hero 的「识别 N 个活跃议题」改 `overview.activeTop10`（可附「过滤前 844」）。
  - `setEventCount`（`160-165`）驱动 `frontend/index.html:35` 侧栏数字 → 变 60（与列表一致，可接受）。
  - AI 卡片：`primary` 是排序后第一条；top10 中仅 7/60 有 `ai`，rank 1 的 6 个事件中 5 个有 AI、1 个无（本次按 id 排序首条即无 AI）→ 卡片可能退化为「待接入」。可让 `primary` 优先选有 `ai` 的事件，或把 TopN 调到 60 让 60/60 全覆盖。
- **事件列表** `1058-1068, 1114-1117, 1164-1168`：刷新后 toast「共 N 个」变 60；`1077` 高风险数基于 60。`filterEvents`（`1183-1203`）、`eventResultsHTML`（`1214-1239`，`list.length`/`total`）、`eventCardHTML`（`1241-1276`）、清除筛选（`1279-1289`）逻辑不用改；建议在结果行/空态加口径文案「当前快照各平台前 10」并说明搜索/筛选只覆盖这 N 个。
- **事件详情** `1296-1302, 1309-1312, 1318-1320`：先 `API.event(id)` 再 `API.events()`；旧事件详情仍可打开，但 `related` 映射 `all.find(...).filter(Boolean)`，非 top10 的 related 会静默消失（现通常「暂无关联事件」）。`1320` 的 `unlocked` 依赖 corpus/comments；top10 的 60 个 corpus=0，默认详情锁定/空态属预期。修法见 §3 related 与 §7。
- **简报页** `1933-1951, 1988, 2002`：`events` 变 60、`setEventCount(60)`。新报告走 `report.sections`（`2048-2084`，后端生成，前端不重算）；**旧格式/无 sections fallback** `2111-2127, 2182-2189` 的 `activeText` 仍读 `overview.active` → 改 `activeTop10`（可展示过滤前）；`reportMarkdown` `2222-2234` 同步。历史归档原样展示。
- **数据导入** `2346-2351, 2380, 2429, 2442-2448, 2473-2475, 2485-2514, 2517-2523, 2729, 2851-2859`：`events=API.events()` 只剩 60 → 上传下拉（`uploaderHTML` 2521-2523）和 `openUploadModal` 只能选 60 个；`analysisCount() / events.length`（2380、2446 等）分母变 60，而本地 `state.analysis` 可能含旧事件 → 分子可 > 分母；`importHistoryHTML` 用 `events.find` 找不到旧事件时回退显示 `item.eventId`/「未知事件」（2498-2502）→ 需按 id 查详情或单独拉全量；「重新上传/查看洞察」对旧事件仍可走 `API.event`/上传 API（`analysisManager` 只 find），但 UI 无入口。建议导入页/弹窗单独 `?scope=all` 取全量（或服务端返回已导入事件清单），别用 top10 列表当选择器。
- **全局搜索** `3228-3241`：池子= `state.eventsCache` → 只搜 top10（各页加载后都会覆盖 cache：655/1060/1298/1936/2347）。关键词按钮 `1020-1025` 设 `state.eventQuery` 后跳列表，`1183-1203` 只在 60 个里过滤，而关键词统计来自全部快照（`server/src/builder/keywordsBuilder.cpp:41-56`）→ 0 命中的空态会变多，需改提示语或让搜索走全量/服务端。
- **AI 进度条** `298-371`（`329`）：`enabled = status.enabled && Number(status.topN) > 0`；若选 `AIEventTopN=-1`（全部）必须改成 `Number(status.topN) !== 0`，否则后端在调度而前端永不显示进度。`total/done` 用 `/api/ai/status`（`337-346`），TopN=60 后自动显示 60。

## 6. 连带影响与文档

- **AI 研判**：TopN=20 时只覆盖 20 个且候选是全库按 latestRank 排序（可能挑中旧事件），top10 60 个只有 7 个有缓存。建议候选固定为 top10 全集，`AIEventTopN` 默认改 60（或 -1，需修 `app.js:329`）；代价是每轮最多 60 次模型调用（当前首轮新增 53 个），旧的非 top10 缓存仍在文件但不可见；`progress().total` 从 20 变 60，docs 示例同步。
- **评论语料/上传**：20 个历史语料事件全部不在 active/top10，top10 60 个 corpus=0；过滤后列表/详情默认看不到评论洞察，数据导入下拉仅 60 项，旧语料需直接访问旧详情 URL 才可见 → 建议至少让导入页和搜索保留「全部事件」入口（或接受此限制）。旧 localStorage `state.analysis` 条目的标题/分母问题见 §5。
- **旧事件与链接**：`/api/events/{id}`、`/{id}/trend` 不变，旧详情/收藏链接/导入历史「查看洞察」可打开；`related` 若保留全库候选但前端只解析 top10 缓存会消失（需后端返回 related 卡片/titles、或前端按 id 拉详情、或候选限 top10）。历史简报 `reports.json` 现有 1 条（`r-20261219-01-1`，写「活跃事件 718 个」/最高《QQ音乐2026年度单曲播放量TOP50》）不会被回溯修改。
- **withinDays 兼容**：`server/src/main.cpp:225-229` 现在 `withinDays>0` 可放大窗口。建议保留为显式 opt-in 旧行为（`?withinDays=7` 仍返回近 7 天事件），默认无参走 top10；不要静默让 `withinDays=7` 也只返回 top10 或忽略参数。若加 `scope`，定义 `scope=top10`（默认）/`all` 优先于 withinDays，并更新 README/deploy 示例的 curl 说明。
- **并发/快照一致性**：hot_news `getPlatformHotNews` 返回解锁后的引用；新 helper 必须锁内拷贝。`refreshPlatform` 逐平台更新，刷新中可能短时只取到部分平台（<60），`activeTop10` 与 `/api/events` 若跨刷新分别计算也会短暂不一致（可接受或加 snapshot 版本）。
- **文档要改**：`docs/api-integration.md`：134（A2 口径）、156-157、177-178（`active` 定义+新增字段）、252（TopN 默认）、497（示例加字段）、525-537（§5.2 默认规则/响应排序）、559-563（前端行为）、905/912（ai status 示例与 topN 定义）、957、1168、1241（`withinDays=7` curl 语义）、1272（验收改 top10）、1348/1353（TopN 默认 20→新值）；顺带修已过时的 561-563（ai/risk 现状）、1302-1303（AI/简报已实装）。`docs/backend-architecture.md`：85-86、255、290、317、322。`frontend/README.md:172-174`、`deploy/README.md:111`、`deploy/baota/README.md:87` 的示例仅确认不要承诺 3 天/全量。

## 7. 需要用户拍板

1. **overview 字段**：A 保留 `active`=844、新增 `activeTop10`=60（推荐，兼容旧前端/旧文档）；还是 B 重定义 `active`=60、加 `activeBeforeFilter`=844。
2. **`/api/events` 兼容策略**：默认 top10 + 显式 `withinDays=N` 仍走旧窗口（推荐，最小破坏） + 可选 `scope=all`；还是无参以外全部忽略/废弃 `withinDays`。`scope` 命名与非法值返回（400 或回默认）确定。
3. **AI 调度**：top10 全集 + `AIEventTopN` 默认 60（覆盖 60，成本约 3×）；还是 -1=top10 全部（需改 `app.js:329` 门禁）；还是维持 20（仅 20/60 覆盖，且当前仅 7/60 有缓存）。
4. **相关事件**：候选池限定当前 top10（链接一定可点，但旧事件详情相关变少）；还是保留全库候选 + 返回标题/对象或前端按 id 拉详情。
5. **搜索/导入/旧语料**：是否接受所有入口只见 60 个（旧语料需旧 URL）；还是导入页/搜索保留全量 opt-in；旧 localStorage 导入记录如何显示（按 id 拉详情 vs ID 兜底）。
6. **排名显示**：top 列表按 `topRank`（快照最小 rank）排序/展示并新增字段；或继续用 `latestRank` 的 `rank`（今天 60/60 一致，未来多平台/快照变化时不保证）。旧归档简报保留旧文案是否可接受。

## 8. 推荐改动顺序（实施清单）

1. `hot_news`：加 `snapshotTop()` 锁内拷贝；`eventManager`：加 `resolveTitles()`（title/aliases，规范化兜底）。
2. `eventsBuilder`：加 `buildTopList()`（按快照 rank 排序、可选 `topRank`）；`overviewBuilder`：加 `getActiveTop10()` + `activeTop10`（可选 `activeBeforeFilter`）；`main.cpp` `/api/events` 默认 top10 + 参数兼容。
3. `reportService.cpp`（events→top、summary/sections 口径）、`eventAi.cpp`（候选→top、TopN 默认 60）、`defaultConfig.cpp`、`eventAi.h` 注释同步。
4. `app.js`：KPI 主数/右下小字（709-719）、hero（737）、reports fallback（2127/2189/2234）、AI 进度门禁（329）、结果/空态提示（1214-1239）、导入与相关事件解析（1309-1312、2485-2523、2851-2859）；若需要则扩展 `api.js:101-103`。
5. 文档（§6 列表）+ 验收：`/api/events` 返回 N==`overview.activeTop10`（今日 60，≤60 且 distinct）；`/api/events?withinDays=7` 旧行为；旧 `/api/events/{id}` 仍 200；`/api/ai/status.total==60`；简报 summary/TopN 文案；前端各页数字一致。
