# 01 · 热榜采集 → 事件归并 → 事件列表 / Top10 — 事实核对与验证记录

- 对应交付：`docs/flowcharts/01-hotnews-event-flow.drawio`、`.svg`、`.png`；生成脚本 `docs/flowcharts/_src/hotnews_event_flow.py`。
- 核对基线：仓库 `D:\src\repo\News-Analyzer`，`HEAD=394963c`（2026-12-31）；仅阅读源码，未改动代码/数据/其它文档。
- 图面结构：三条泳道——① 采集 `hotNewsApi`、② 归并 `eventManager`、③ 查询 `eventsBuilder`/前端；15 个带圈步骤（①–⑮）、3 个判断菱形（别名命中 / ≥0.90 / ≥0.60）与命中、自动合并、灰区、新建四条结果分支；footer 图例「实线 = 同步调用，虚线 = 异步 / 后台请求」。
- 关键结论：**事件归并判定完全由确定性规则 + 字符串相似度完成，不调用 AI**；AI 只在钩子里由 `eventAiService.schedule()` 另行排入后台队列。

## 关键步骤与依据（文件:函数 / 行号）

### ①–② 触发：整点调度与手动刷新
- `hotNewsApi::startWorker()` — `server/src/api/hot_news.cpp:369-410`：后台线程先等 1s（376 行 `workerCv.wait_for(lock, seconds(1), …)`），`first` 分支调用 `refresh(false)`（385-388 行）；此后取 `secondsToNextHour()`（`hot_news.cpp:65-75`，`3600 - elapsed + 1`）等待到下一本地整点 +1s（390-400 行），到点 `refresh(true)`（403-406 行）；`forceRequested` 置位时立即 `refresh(true)` 并 `continue`（380-383、402 行）。
- `POST /api/hotnews/refresh` — `server/src/main.cpp:274-283`：`getCooldownRemaining() > 0` 返回 429 + `retryAfter`；`requestRefresh()` 返回 false（正在刷新/冷却）返回 409；否则 202 `{status:"accepted", updatedAt}`。
- `hotNewsApi::requestRefresh()` — `hot_news.cpp:511-517`：`refreshing` 或冷却中返回 false；否则 `forceRequested = true`、`workerCv.notify_all()`（即图上的虚线「异步」：HTTP 受理后由 worker 线程执行 `refresh(true)`）。冷却 `hotNewsManualCooldownSec` 默认 60s（`init` 172 行，`include/api/hot_news.h:46`）。
- 启动装配 — `main.cpp:174-188`：`eventManager::load()`（174）→ `reportService::init()`（175）→ `eventAiService::init()`（176）→ `hot.init()` 成功后 `eventAiService::start()`（180）、`setRefreshHook([…]{ syncEventsFromHotNews(); eventAiService.schedule(); })`（181-184）、事件库为空则先同步一次（185）、`hot.startWorker()`（186）、`schedule()`（187）。

### ③–④ refresh(force) 与 6 平台拉取
- `hotNewsApi::refresh(bool force)` — `hot_news.cpp:285-367`：惰性 `init()`（286）；`refreshing.compare_exchange_strong(false,true)` 互斥，`guard` 析构复位（287-295）；写 `lastAttemptEpoch`（297-300）；非 force 跳过 `fetchedAt` 在 `cacheMinutes`（默认 30，`init` 171 行）内的平台（302-314）；`targets` 为空直接 `return true`（315）；逐平台 `refreshPlatform(p)`（318）；`ok==0` 返回 false（319）；聚合 `meta` 的 total/negative/keywords、更新 `history`（321-352）；`saveCache()`（353）；在锁内拷贝 `refreshHook` 后 try/catch 调用（355-363）。
- `hotNewsApi::refreshPlatform(p)` — `hot_news.cpp:212-283`：校验已知平台（213-214）；`requestPath = path + "?platform=" + p`（216-218）；持 `httpMtx` 调 `client->Get` 并计 `latencyMs`（223-232）；非 200 / 网络错误写 `meta[p].error` 并保留旧缓存（234-239）；解析 JSON，校验 `status` 与 `data` 数组（241-259）；`normalizeItems` 给每条补 `platform` 字段（261，定义 108-117）；`collectStats` 用 `titleAnalyzer` 统计负面（polarity ≤ -30）与词频并截前 30（265，定义 132-147）；更新 `meta[p]`（fetchedAt/epoch/count/latencyMs/negative/keywords）与 `cache[p]`（267-279）。
- 默认上游：`hotNewsBaseUrl=https://news.orz.ai`、`hotNewsPath=/api/v1/dailynews/`（`hot_news.cpp:166-167`）；默认平台列表 `weibo,zhihu,douyin,bilibili,baidu,cctv`（181-184）；静态集合 `Platforms::all = {baidu, weibo, zhihu, bilibili, douyin, cctv}`（`server/include/api/hot_news.h:111-119`）。

### ⑤ saveCache 与 ⑥ RefreshHook
- `hotNewsApi::saveCache()` — `hot_news.cpp:554-587`：在锁内组装 `updatedAt`、`history`、`platforms[code]{fetchedAt,count,latencyMs,negative,keywords,items}`（555-571）；`dataPath/hotnews.json` 先写 `.tmp` 再 `rename` 原子替换（573-586）；`cacheFile` 默认 `hotnews.json`（169 行）。`history` 同一本地整点小时只保留最后一条（340-343，辅助函数 `sameLocalHour` 52-63），超过 `historyDays`（默认 30，173 行）的条目丢弃（344-351）。
- `syncEventsFromHotNews()` — `main.cpp:117-149`：按 `Platforms::all` 遍历 6 平台、再遍历 `getPlatformHotNews(code)` 的条目（123-126）；跳过非对象与空 `title`（127-129）；`rank = item.value("rank",0)`（130）；`stamp = publish_time`，空则回退 `nowString()`（120、131-132）；`content/url/source` 仅在为字符串时取值（`stringField`，135-141）；`manager.ingest(title, code, rank, stamp, content, url, source, eventId)`（142）；累计 `created`/`updated`（143-144）；`created + updated > 0` 时 `manager.save()`（147）。 图上 ⑦ 只保留「遍历 6 平台快照条目 / 空 title 跳过 / 字符串字段交给 `ingest()`」；`content` 的摘要清洗不在 ⑦，而在 ⑧ 的 `ingest()` 中由 `summarizeContent(content)` 完成（`eventManager.cpp:164`，图示「≤160 字摘要」，`kSummaryMaxChars=160` 见 22 行、实现 40-86 行）。
- `eventAiService::schedule()` — `server/src/ai/eventAi.cpp:262-294`：AI 未启用直接返回（263）；`AIEventTopN` 默认 60（264）；候选来自 `eventsBuilder::buildTopList(10)`（268）；跳过已有 model 缓存或已在队列的事件（283-288）；入队并 `notify_all()`（290-291）。后台并发默认 15 个 worker（`eventAi.cpp:214-249`，`AIEventConcurrency` 默认 15，216-220 行）。**该调用只负责排队，不参与 ingest 的任何判定**。

### ⑦–⑧ 归并入口：syncEventsFromHotNews → eventManager::ingest
- `eventManager::ingest(...)` — `server/src/event/eventManager.cpp:157-215`：空 `rawTitle` → `ingestResult::error`（160）；`key = matcher::normalize(rawTitle)`（161），空 `key` → error（162）；`time` 为空回退 `nowString()`（163）；`summary = summarizeContent(content)`（164；折叠空白、按 UTF-8 字符截断到 `kSummaryMaxChars=160` 并追加省略号，见 22、40-86 行）；`lock_guard<std::mutex> lock(mtx)`（166）。
- 别名精确命中：`aliasIndex.find(key)` 且 `eventMap` 中存在（169-170）→ `event.touch(platform, rank, stamp)`、`addAlias(rawTitle)`、`fillMetadata(summary, url, source)`，`eventId` 回填已有 id，返回 `updated`（171-175）。

### ⑨–⑩ 相似度判定、灰区日志与新建
- 相似度扫描 — `eventManager.cpp:179-200`：只跳过「`lastSeen` 可解析且距现在超过 `kActiveDays=3` 天（`kActiveDays*86400`）」的事件（21、183-185 行）；对每个活跃事件的**每个别名** `known` 调 `matcher::similarity(rawTitle, known)`（186-187），记录最高分 `best` 与 `bestId`（188）。
- `bestId` 非空且 `best >= matcher::threshold::autoMerge`（0.90）→ 并入 `bestId`：`touch` / `addAlias` / `fillMetadata`，`aliasIndex[key] = bestId`，回填 `eventId`，返回 `updated`；`spdlog::debug` 记「事件合并 {score}: title -> id」（191-200 行）。
- 灰区（`suspect` 0.60 ≤ best < 0.90）：`appendDuplicateLog(rawTitle, bestId, best)`（201-203 行；定义 135-141 行，向 `dataPath/duplicates.log` 追加 `now\tscore\tcandidateId\ttitle`）；**该分支没有 return，随后仍继续走新建事件（205-214 行）**。图上 L1 明确写「写日志后不 return：仍继续新建事件，留待人工合并」，并在 D3→N1 的边上标注「否 · 低于 0.60」；灰区→新建的边标注「记录后仍新建」。人工合并能力另见 `eventManager::merge(keepId, dropId)`（251-262 行），未画成自动流程。
- 新建：`eventId = nextIdLocked()`（206 行；定义 150-155 行，`"e-" + yyyyMMdd + "-" + 3 位序号`，按天重置）；`unique_ptr<event>` 上 `setId`、`setTitle`、`touch`、`fillMetadata`；`aliasIndex[key] = eventId`、`eventMap[eventId] = move(created)`；返回 `created`（207-214 行）。
- `event` 方法 — `server/src/event/event.cpp:63-78` `touch`（`firstSeen` 仅首次写；更新 `lastSeen`；平台去重追加；`rankHistory` 同 time+platform 时覆盖 rank，否则追加）、80-84 `addAlias`（原始字符串去重）、90-94 `fillMetadata`（summary/url/source 仅在为空时补）。

### 相似度算法与阈值（`server/src/util/titleMatcher.*`）
- 阈值常量 — `server/include/util/titleMatcher.h:15-18`：`threshold::autoMerge = 0.90`、`threshold::suspect = 0.60`。
- `matcher::normalize` — `server/src/util/titleMatcher.cpp:76-84`：UTF-8 解码 → 全角转半角（59-63）→ 大写转小写 → 仅保留 CJK（U+4E00–U+9FFF）与 ASCII 字母/数字 → 重新编码。故 `#`、标点、空白均被去除。
- `matcher::similarity` — `titleMatcher.cpp:86-101`：先各自 `normalize`；两者都空 → 1.0；其一为空 → 0.0；相同 → 1.0；否则取**相邻 2 码点 bigram 集合**（65-72 行）做 Jaccard：`common / (|A| + |B| - common)`；任一集合为空 → 0.0。`tokens()`（103-146 行）不在本流程使用。

### ⑪ 落盘与启动载入
- `eventManager::load()` — `main.cpp:174` 启动调用；`eventManager.cpp:273-304` 读取 `dataPath/events.json`，逐条 `event::fromJson`，把每个 `alias` 经 `normalize` 重建 `aliasIndex`（288-301 行）。
- `eventManager::save()` — `eventManager.cpp:306-332`：`{version:1, savedAt: nowString(), events:[event::build()]}`，写 `events.json.tmp` 后 `rename` 原子替换。除 ⑦ 的 `created+updated>0` 调用（`main.cpp:147`）外，仅在进程退出时再保存一次（`main.cpp:349`）。

### ⑫–⑮ 查询：GET /api/events → Top10 / 全量 → 前端与总览
- 路由 — `main.cpp:227-246`：`scope` 默认空串（229）、`hasWithin = has_param("withinDays")`、`withinDays` 默认 3 且仅在参数 >0 时覆盖（230-235）。`scope == "all"` → `buildList(hasWithin ? withinDays : 0)`（237-240）；`scope == "top10"` 或 `scope.empty() && !hasWithin` → `buildTopList(10)`（241-244）；否则 `buildList(withinDays)`（245）。**无参默认即 Top10**。
- `eventsBuilder::currentTopEntries(int perPlatform)` — `server/src/builder/eventsBuilder.cpp:134-147`：先 `loadPinnedTopRows(rows)`（136-137；定义 109-133，读 `dataPath/top10_pin.json`，支持 `{rows:[…]}` 或裸数组，仅保留 title 非空且 rank>0 的行，文件缺失/非法/清洗后为空则返回 false）；否则 `hotNewsApi::snapshotTop(perPlatform)`（137；定义 `hot_news.cpp:430-462`，按 `Platforms::all` 取各平台 rank 1..N、title 非空的行，按 rank 稳定排序并去重同 rank，返回 `{platform, rank, title}`；6 平台 × 前 10 = 最多 60 行）；把 titles 交给 `eventManager::resolveTitles()`（140；定义 `eventManager.cpp:231-242`，normalize 后查 `aliasIndex`，未命中返回空串）；跳过解析为空的事件 id，保留 `(eventId, rank)`（141-145）。
- `eventsBuilder::buildTopList(int perPlatform)` — `eventsBuilder.cpp:402-432`：取 entries（406）；用 `seen` 按事件 id 去重，同一事件多平台上榜时若新 rank 更小则覆盖卡片的 `topRank` 与 `rank`（407-416）；`eventManager::find(id)` 取事件后 `buildCard(item)`（417-420）；`card["topRank"] = rank`、`card["rank"] = rank`（421-422，当前快照排名而非「最后见到排名」）；`stable_sort` 按 rank 升序（426-428）；返回 JSON 数组（≤ 解析到的唯一事件数，通常少于 60）。
- `eventsBuilder::buildCard()` — `eventsBuilder.cpp:354-400`：`titleAnalyzer::analyze(title)` 取 category/keywords；`latestRank(rankHistory)`；`platformDisplay` 转平台名（40-49 行）；`relativeText(lastSeen)`、`firstSeenText(firstSeen)`；摘要、原文链接；`fileApi::stats` 聚合语料；`eventAiService::get(id)` 附带已缓存的 AI 研判（397-398 行，仅读取缓存，不触发模型）。
- `buildList(withinDays)` — `eventsBuilder.cpp:433-450`：`eventManager::list(withinDays)`（`eventManager.cpp:217-229`，`withinDays>0` 时过滤 `lastSeen` 超窗事件；`0` 表示全部）→ `buildCard` → 按 rank 升序（无 rank 排末尾）。`scope=all` 全量主要用于导入页/搜索（`main.cpp:236` 注释、`app.js:2242/3170`）。
- 前端 — `frontend/assets/js/api.js:102-108`：`events(params)` 拼 `scope`/`withinDays`，默认请求 `/api/events`；`app.js:993-1000` `eventsPage()` 用 `Promise.all([API.events(), API.hotNewsStatus()])` 拉默认 Top10 与热榜状态；`app.js:1105-1133` 刷新按钮先 `API.refreshHotNews()`（POST `/api/hotnews/refresh`），再最多 30 次 ×2s 轮询 `hotNewsStatus()`，随后重新 `API.events()`（1110-1119）；`app.js:1201` 排名显示 `isNum(event.topRank) ? event.topRank : event.rank`。
- 总览计数 — `server/src/builder/overviewBuilder.cpp:214`：`result["activeTop10"] = eventsBuilder::buildTopList(10).size()`；前端 `app.js:86-90` 的 `overviewActive()` 优先读 `overview.activeTop10`。

## 与任务简报的差异 / 取舍（重要）
1. **0.60–0.90 灰区仍会新建事件**：简报写「0.60–0.90 写 duplicates.log（人工）；<0.60 新建 id」，但源码 `eventManager.cpp:201-203` 写日志后没有 `return`，继续执行 205-214 行新建事件。图中按源码如实画为「记录后仍新建」。
2. **「约 60 个带 topRank」是上界**：`snapshotTop(10)` 最多 6×10=60 行；再经 `resolveTitles` 丢弃别名未命中的行、`buildTopList` 按事件 id 去重后，唯一事件数 ≤60。`topRank` 只给这些唯一事件设置；`activeTop10` 是这个结果数组的长度（`overviewBuilder.cpp:214`）。
3. **活跃窗口条件有边界**：跳过条件为 `last > 0 && difftime(now,last) > 3*86400`（`eventManager.cpp:184-185`）；`lastSeen` 为空或无法解析（`last <= 0`）的事件不会被跳过，仍参与相似度比较。图 ⑨ 已写为「lastSeen 可解析且 >3 天 → 跳过；其余参与」（标题注明 `kActiveDays=3`），规则卡写「跳过条件见 ⑨」。
4. **全失败才不落盘/不回调**：`refresh(force)` 中只要有一个平台成功（`ok>0`）就更新 `updatedAt/history`、`saveCache()` 并调用 `RefreshHook`（`hot_news.cpp:317-363`）；失败平台保留旧缓存。若 `targets` 为空（非 force 且缓存均新鲜）则 315 行提前 `return true`，不 `saveCache`、不触发 hook。启动时若 `events.json` 为空事件库，另有 `main.cpp:185` 的兜底同步（在 worker 首刷之前）。
5. **虚线仅用于手动刷新到 worker 的异步投递**（e2，标注「异步」）：POST 立即 202，`requestRefresh()` 只置位 `forceRequested` 并唤醒 worker；worker 执行 `refresh(true)` 以及其中同步调用 `syncEventsFromHotNews()`、`eventAiService.schedule()`。整点调度本身就是 worker 线程的主循环，画为实线。
6. **`eventAiService.schedule()` 在 hook 内紧跟规则归并之后调用**，只把 `buildTopList(10)` 的候选 id 送入后台队列（默认 15 worker，跳过已有 model 缓存/在队事件）；不改变 `ingest` 的任何判定。本图不展开事件 AI 研判流程（见 `04-event-ai-flow`）。
7. 本图与预警、评论分析、简报生成、提示词外置、`AIReportMaxTokens` 等无关，未在图中出现；也未画 `eventManager::merge` 人工合并入口、`buildRelated`（详情页关联事件，`eventsBuilder.cpp:286-327`）等非本链路内容。
8. **运行数据目录统一写 `dataPath/`**（QA F4）：图 ⑤ `saveCache()` 写 `dataPath/hotnews.json`，⑪ 写 `dataPath/events.json`，⑬ 读 `dataPath/top10_pin.json`，查询脚注读 `dataPath/events.json`。运行期 `dataPath` 由 `core::getDataPath()` 决定（`server/src/core/base.cpp:147-161`：`NEWS_ANALYZER_DATA_DIR` → `PLUGFOUNDRY_DATA_DIR` → 默认 `defaultDataPath()`，85-88 行；`README.md` 记为 Windows `%LOCALAPPDATA%` 下的 `PlugFoundry`、Linux `$HOME/.PlugFoundry`），并非仓库 `data/`；本仓库 `data/` 下只有 `prompts/` 模板，本次核对时也无 `config.json`/`top10_pin.json`。图中默认值均取自源码（`hotNewsBaseUrl/path/cacheMinutes=30/cooldown=60/historyDays=30/AIEventConcurrency=15/AIEventTopN=60`）。`top10_pin.json` 优先路径仅做源码核对，未实际运行触发。
9. **路由 `scope`/`withinDays` 语义**（QA F7）：`main.cpp:237-244` 中 `scope=all` 传 `buildList(hasWithin ? withinDays : 0)`，即带 `withinDays` 时仍按窗口；`scope=top10` 无论是否带 `withinDays` 都走 `buildTopList(10)`（忽略 `withinDays`）；`scope` 空且带 `withinDays` 时走 `buildList(withinDays)`（245 行）。图 ⑫ 下方已加脚注：「`scope=all` 时 `withinDays` 仍生效；`scope=top10` 忽略 `withinDays`（`main.cpp:237-244`）」。

## QA 修订记录（2026-12-31，对应 QA-factual F4/F5/F7/F8 与 QA-visual §6-3）

- **F4（data/ → dataPath/）**：图 ⑤ 标题、⑪ 标题、⑬ 正文、查询脚注全部改为 `dataPath/…`；`_src/hotnews_event_flow.py` 对应字符串同步（`T5` / `Rail` / `Q2.lines` / `QUERY_NOTE`）。本文件第 8 条补充运行期目录依据。
- **F5（lastSeen 窗口表述）**：⑨ 标题加 `kActiveDays=3`，正文改为「lastSeen 可解析且 >3 天 → 跳过；其余参与」；规则卡改为「跳过条件见 ⑨」；本文件第 3 条同步。
- **F7（scope 语义脚注）**：⑫ 下方新增脚注行「`scope=all` 时 `withinDays` 仍生效；`scope=top10` 忽略 `withinDays`（`main.cpp:237-244`）」；③ 查询泳道加高脚注区、Q1–Q4 由 y=732..826 调为 y=742..828（h=86），连线改为 y=785；本文件新增第 9 条。
- **F8（摘要归位）**：⑦ 第二行改为「空 title 跳过；字符串字段交给 `ingest()`」；⑧ 第二行改为「`summarizeContent(content)` → ≤160 字摘要」；本文件 `syncEventsFromHotNews()` 段落补充说明。
- **视觉 §6-3（菱形标签压边）**：`是`（e9/e12/e14）由边中点（箭头线上、贴菱形顶点）移到箭头上方 7px（x=1069.5、基线 y=343/425/510，无 halo）；`否`（e13）从两菱形之间移到竖向箭头右侧（x=982、基线 y=478，无 halo）；`记录后仍新建`（e15）移到箭头右侧（基线 y=563）并将 N1 从 y=564/h=72 调为 y=568/h=68；drawio 同步为 5 个带偏移的 `edgeLabel` 子单元。重生成后 1600×900 PNG 已重新目检通过。

## 验证记录

- 生成与渲染命令（仓库根目录）：`<bundled python> docs/flowcharts/_src/hotnews_event_flow.py --png`（Python 3，lxml 6.1.3，Pillow；Edge headless）。脚本输出：`[layout] no width/overflow warnings`、`[ok] drawio mxCells=68, edges=20, all edges have valid source/target`、`[ok] svg texts=116, min font-size=11.0, no image/foreignObject`、`[png] docs/flowcharts/01-hotnews-event-flow.png ok 1600x900`。
- `.drawio`（52,263 bytes，sha256 前 16 位 `4c21bc8e1052444c`）：lxml 解析成功，根元素 `mxfile`、1 个 `diagram`、68 个 `mxCell`；其中 `vertex=1` 46 个、`edge=1` 20 个、根 cell `0/1` 2 个。46 个顶点中 41 个带文字（含 5 个 `edgeLabel` 子单元 `e9_label` / `e12_label` / `e13_label` / `e14_label` / `e15_label`，`parent` 分别为 `e9` / `e12` / `e13` / `e14` / `e15`、`connectable=0`）、5 个纯形状（背景、3 个泳道卡片、页脚细线）；另有脚注文本单元 `n_query_note2`。所有 20 条边的 `source/target` 均能在 id 集合中找到；无重复 id；所有顶点 parent 均存在。`是`/`否`/`记录后仍新建` 的 5 个标签已改为独立 `edgeLabel` 子单元并带偏移（`e9`/`e12`/`e14`: (1.5, -11)、`e13`: (20, -1)、`e15`: (46, 0)），避开菱形顶点；`e2`（异步）、`e10`（否）、`e16`（否 · 低于 0.60）仍为边 value 标签。文件为 UTF-8 无 BOM。
- `.svg`（37,118 bytes，sha256 前 16 位 `5ee81ec5acdd50b3`）：`viewBox="0 0 1600 900"`、`width=1600 height=900`；元素统计 `svg 1 / defs 1 / marker 1 / path 30 / rect 31 / text 116 / tspan 107`（无 `line`、`image`、`foreignObject`）；`<image>`=0、`foreignObject`=0，无 `data:image`/`base64`/`href`；`text` 字号最小 11.0、最大 36.0；中文字体 `Microsoft YaHei, Segoe UI, sans-serif`，107 个 `tspan` 均使用 Consolas 等宽字体。查询脚注现为两行（内存事件库来源 + scope 语义）；图中运行期路径均为 `dataPath/`，不再出现裸 `data/events.json`、`data/hotnews.json`。
- `.png`（291,841 bytes，sha256 前 16 位 `0cae5a6148e5efb6`）：Edge headless `--headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 --screenshot=… --window-size=1600,1000` 先生成 1600×1000 RGB；脚本随后用 Pillow 裁取左上 1600×900 并覆盖保存，最终 PNG 为 1600×900 RGB（与 QA 裁切后的尺寸一致，不再带底部 100px 背景）。
- 目视检查（read_image 全图 + 局部 2 倍裁剪，裁剪件在系统临时目录并已删除）：中文全部正常渲染；节点文字均在框内、无重叠/裁切/越界（标题、正文、代码名、泳道标签条、规则卡 5 条要点与脚注均完整）；箭头方向正确（D1 是→U1，否→S3；D2 是→U2，否→D3；D3 是→L1，否→N1；L1→N1；N1→Rail；Q1→Q2→Q3→Q4；T1/T2→T3→T4→T5→T6→S1）；QA §6-3 复验：D1/D2/D3 的「是」移到箭头上方（基线在箭头线上方 7px、无 halo），D2→D3 的「否」移到竖向箭头右侧，不再紧贴菱形顶点或压描边；「记录后仍新建」移到箭头右侧，N1 顶边下移至 y=568 留出 18px 间隙；保留在连线上的「异步」「否」（e10）「否 · 低于 0.60」仍带 `#FFFDF8` 描边光晕；⑫ 下方两行脚注清楚可读；右上药丸与页脚图号「图 01 · 01 / 06」正常。
- 已知不足：`drawio` 未在 diagrams.net/桌面端实际打开目检，仅通过 lxml 结构校验（含新增 `edgeLabel` 子单元与顶点 parent 关系）；其 HTML 标签使用本机 `Microsoft YaHei`/`Consolas`，在缺少字体的机器上换行/宽度可能与 SVG 略有差异，SVG/PNG 为视觉基准。SVG 文本为手工换行（无 foreignObject），后续若改文案需同步检查行长，可运行脚本查看 `collect_warnings()` 的溢出告警。`top10_pin.json` 路径未实际执行（仓库无该文件），仅核对代码。
- 复现：`python docs/flowcharts/_src/hotnews_event_flow.py`（只写 SVG + drawio）；加 `--png` 重新截图。脚本只写 `docs/flowcharts/01-hotnews-event-flow.{svg,drawio,png}`，不触碰源码/数据。
