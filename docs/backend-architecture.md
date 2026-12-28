# 观澜 GUANLAN · 后端架构与数据流

> 本文说明 `server/` 的实际分层、线程模型、存储布局与关键设计取舍，便于课程报告引用与后续维护。接口字段、单位与错误码以 [`api-integration.md`](api-integration.md) 为准。

## 1. 总览

后端是一个**单进程 C++23 服务**（CMake + vcpkg manifest），没有数据库、没有外部中间件，数据以 JSON / JSONL 落盘：

- **HTTP 与静态托管同端口**：`cpp-httplib` 提供路由、multipart 上传、CORS 头与 `frontend/` 目录挂载；
- **数据来源只有两类**：公开热榜 API（6 个平台）与人工导入的评论 CSV；
- **规则/统计 + 模型**：标题分类与极性、事件归并、词频聚合、健康度等仍为规则/统计；事件 AI 研判、评论情感/立场与洞察、AI 舆情简报调用 OpenAI 兼容模型（默认 `deepseek-v4.1-flash`；评论默认 4M 上下文的 `subq-savant-1.4-free`），模型失败/未启用时回退规则/模板版（`source=rules` / `labelSource=rules`），AI 结论需人工复核；
- **运行数据集中在数据目录**：`config.json`、`hotnews.json`、`events.json`、`corpus/`、`uploads/`、`commentInsights.json`、`reports.json`、`ai/eventInsights.json`、`logs/`。

```text
┌────────────────────────────────────────────────────────────┐
│ main.cpp：装配与路由                                       │
│   ├─ builder/*     只读内存快照，组装页面 JSON             │
│   ├─ event/*       事件身份、别名、归并、rankHistory       │
│   ├─ api/*         热榜采集（后台线程）+ 语料 JSONL 存储   │
│   ├─ analysis/*    CSV 解析与标注（单线程任务）            │
│   └─ core/*        路径、配置、日志                        │
└──────────┬──────────────────────────────────┬──────────────┘
           │ HTTPS                            │ 文件系统
           ▼                                  ▼
           公开热榜 API                       dataPath/
           （news.orz.ai，6 平台）            config.json · hotnews.json · events.json
                                              corpus/ · uploads/ · logs/ ·
                                              commentInsights.json · reports.json · ai/
```

## 2. 模块分层

| 目录 | 职责 | 关键文件 |
| --- | --- | --- |
| `src/main.cpp` | 进程装配：初始化数据目录/日志/配置，注册 API 与静态目录，启动后台线程，注册兜底 404 与 500 | `main.cpp` |
| `core/` | 基础设施：可执行文件目录、数据目录、JSON 配置（含默认值回落）、返回状态、日志 | `base.cpp`、`config.cpp`、`configItem.cpp`、`defaultConfig.cpp` |
| `api/` | 数据源：热榜采集与快照缓存、语料 JSONL 读写、数据源注册表 | `hot_news.cpp`、`file.cpp`、`manager.h`、`base.h` |
| `event/` | 事件身份：id 生成、标题别名、归并、`events.json` 持久化 | `event.cpp`、`eventManager.cpp` |
| `analysis/` | 上传任务：CSV 解析（编码/列别名）、任务状态机、单线程执行、跨批去重、评论洞察持久化与流式进度 | `csvParser.cpp`、`analysisJob.cpp`、`analysisManager.cpp` |
| `ai/` | 模型接入：OpenAI 兼容客户端（流式/非流式）、事件 AI 研判后台服务、评论 AI 分析、AI 舆情简报分析 | `aiClient.cpp`、`eventAi.cpp`、`commentAnalyst.cpp`、`reportAnalyst.cpp` |
| `builder/` | 读模型与简报服务：把内存/文件数据组装成页面 JSON；简报异步 job 与归档 | `overviewBuilder.cpp`、`eventsBuilder.cpp`、`sourcesBuilder.cpp`、`keywordsBuilder.cpp`、`reportService.cpp` |
| `util/` | 文本算法：标题归一化、2-gram 相似度、分类与情绪词表 | `titleAnalyzer.cpp`、`titleMatcher.cpp` |

依赖方向：`main → builder / ai → (event / api / analysis) → util / core`。写入集中在热榜后台线程（热榜缓存、事件库）、分析任务线程（语料、`commentInsights.json`）、简报 job 线程（`reports.json`）、事件 AI worker（`ai/eventInsights.json`）与退出时的统一落盘。

## 3. 数据流

### 3.1 热榜采集 → 事件库

```text
hotNewsApi::startWorker()                  # 后台线程：启动 1 秒后首刷（缓存未过期跳过），之后每小时整点 +1 秒强制刷新
  └─ refresh(force)                       # 整点/手动 force=true 忽略 TTL；启动首刷 force=false 跳过仍新鲜的平台（TTL = cacheMinutes）

> 整点调度：`startWorker()` 启动 1 秒后首刷（缓存未过期跳过），之后每小时整点 +1 秒强制刷新；手动刷新随时插队。`history` 同一整点小时只保留最后一条（手动刷新会覆盖该小时点），所以 24h/7d 趋势每个时间桶最多 1 个快照。
       ├─ 逐平台 GET {hotNewsBaseUrl}{hotNewsPath}?platform=<code>
       │    ├─ 失败：meta[code].error 记录原因，保留旧数据
       │    └─ 成功：规范化条目 → cache[code]；统计 count / negative / keywords → meta[code]
       ├─ 汇总 history.push({time,total,negative,keywords})，按 hotNewsHistoryDays 裁剪
       ├─ saveCache()                       # 临时文件 + rename 写 hotnews.json
       └─ refreshHook()                     # main 注入：syncEventsFromHotNews()
            └─ 逐平台逐条 eventManager.ingest(title, code, rank, publish_time|now)
                 ├─ 归一化标题命中别名 → touch()（更新 lastSeen / 平台 / rankHistory）
                 ├─ 与近 3 天活跃事件做 2-gram 相似度：≥0.90 自动合并；0.60~0.90 写 duplicates.log
                 └─ 都不命中 → 新建事件 e-YYYYMMDD-NNN
            └─ 有新增/更新 → eventManager.save() # 临时文件 + rename 写 events.json
```

关键点：

- 每个平台一次请求，串行执行（`httpMtx` 保护 `httplib::Client`）；某一平台失败不影响其它平台，也不会清空旧数据。
- 只有至少一个平台成功时才写入 `updatedAt` 与新历史点；历史点是**按刷新轮次**记录的快照统计，不是逐条热榜。
- 事件归并只在「最近 3 天出现过」的事件里找候选，避免历史事件无限增长带来的比较开销。

### 3.2 查询链路（只读快照）

```text
HTTP handler（httplib 线程池）
  → builder::xxxBuilder::build()
      ├─ api::hotNewsApi      # cache / history / meta（内存，加锁读取）
      ├─ eventManager         # id → 事件（内存 map，加锁读取）
      └─ api::fileApi         # 语料索引与评论（内存索引 + 按需读 JSONL，带缓存）
  → nlohmann::json → HTTP 响应（application/json; charset=utf-8）
```

| 接口 | 主要数据来源 | 说明 |
| --- | --- | --- |
| `GET /api/overview` | `hotNewsApi` 6 平台缓存 + `history` + `eventManager` + `eventsBuilder.buildTopList(10)` | `volume/scanned` 为缓存条目数；`active` 为近 1 天事件数（过滤前）；`activeTop10` 为当前快照各平台 Top10 事件数（过滤后，= 默认事件列表长度）；正/中/负为标题规则估计；`trend` 由 `history` 按小时/日分桶 |
| `GET /api/events` | 默认 `buildTopList(10)`；`scope=all` / `withinDays` 走 `eventManager.list(withinDays)` + `fileApi.stats` | 默认/`scope=top10`：当前快照各平台前 10（存在 `top10_pin.json` 时用冻结列表），带 `topRank` 并按 `topRank` 升序；`scope=all` 全量（`withinDays=0`），按 `rank` 升序；列表仅卡片字段（`ai` 有缓存时附带） |
| `GET /api/events/{id}` | 卡片 + `fileApi.loadComments` + `rankHistory` + `eventAiService.get` + `analysisManager.getCommentInsight` | 评论返回该事件全部语料、按点赞降序（v1.6 起无 200 条上限）；内联 24h 趋势、`timeline`、`related`（候选池限当前 Top10）；有评论时聚合 `sentiment`/`stance`；有缓存时返回 `ai`；分析过则返回持久化 `commentInsight` |
| `GET /api/events/{id}/trend` | 事件 `rankHistory` | 每个时间桶统计「在榜次数」，不是声量 |
| `GET /api/sources` | `hotNewsApi.status()` | 6 平台 `count/share/status/latency/tone`；`pipeline`/`models` 为固定静态文案 |
| `GET /api/keywords` | `hotNewsApi.history` | 窗口内词频累加，取前 30，`weight` 相对最高词 |
| `GET /api/reports` | `reportService::list()`（`data/reports.json`） | 真实归档数组（新→旧，最多 200 条） |
| `POST /api/reports/generate`、`GET /api/reports/jobs/{jobId}` | `reportService::startGenerate` / `getJob` | 异步简报 job：`202 {ok,jobId}`，后台线程生成（AI 模型或模板回退）并归档；job 状态仅存内存 |
| `GET /api/ai/status` | `ai::eventAiService::progress()` | 事件 AI 研判进度（enabled/model/topN/total/done/degraded/running/pending/failed/updatedAt） |
| `POST /api/analysis/comments` / `GET /api/analysis/jobs/{jobId}` | `analysisManager::createJob` / `getJob` | 上传落盘 + 入队返回 `202 {jobId}`；任务单线程处理，含全局去重、规则/模型评论分析与流式进度 |
| `GET /api/hotnews`、`POST /api/hotnews/refresh` | `hotNewsApi` 状态与手动刷新 | 运维接口（前端也用于同步时间与刷新按钮），见契约 §7.3 |

### 3.3 评论 CSV → 语料 → 事件详情

```text
POST /api/analysis/comments (multipart)
  └─ analysisManager::createJob()
       ├─ 校验：eventId 非空且事件存在；文件非空（不限大小与行数）
       ├─ 生成 jobId = job_YYYYMMDD_NNN、batchId = b_<jobId>
       ├─ 原始字节落盘 uploads/<jobId>.csv
       ├─ 入队并立即返回 202 {jobId}
       └─ 后台单线程 process():
            parsing(5)   → csvParser：BOM/UTF-8/GBK 识别、RFC4180 引号、列名别名，解析上限 INT_MAX 行；rowCount=解析行数
            analyzing(30) 清洗去重：载入该事件已有语料 + 本次行，按 normalize(text)+"|"+平台码 全局去重；无新增则 failed
            analyzing(55) 规则标注：titleAnalyzer 极性 → score=极性/100、stance 阈值映射
                          └─ 若 AICommentEnabled：全量（AICommentBatch=0）流式送评论模型（默认 subq-savant-1.4-free），
                             流式回调更新 streamText / streamChars（ticker 估算 streamThinkingTokens），progress 55~90；
                             成功覆盖逐条 score/stance 并写 labelSource=model + insight{summary,keywords,keyFindings,positive,neutral,negative,source=model}；
                             失败/超预算保留规则值并写 insight.source=rules
            analyzing(90) 按平台码分组 → fileApi.append(corpus/<eventId>/<platform>.jsonl)
                          → 写 commentInsights.json（items[eventId]={eventId,batchId,jobId,summary,keywords,keyFindings,positive,neutral,negative,source,model,sampleCount,generatedAt}）
            done(100)     bindCorpus(eventId, batchId)，sampleCount = 实际写入条数
```

失败（编码无法识别、无有效行、全部与已有语料重复、写入失败等）会转 `failed` 并带 `message`；HTTP 层只对「参数/文件/事件不存在」报 4xx。`streamChars` / `streamTokens`（≈字符/3）/ `streamThinkingTokens` 见契约 §4.7、§5.9。

## 4. 线程模型与并发

| 线程 | 数量 | 职责 | 同步方式 |
| --- | --- | --- | --- |
| 主线程 | 1 | 初始化、注册路由、`listen()`、退出时按序停止 | —— |
| HTTP 工作线程 | `max(8, CPU-1)`（cpp-httplib 默认） | 处理 `/api/*` 与静态文件；只读内存快照 | 各单例内部互斥量 |
| 热榜线程 | 1 | 定时/手动刷新上游，写缓存与历史，回调同步事件 | `hotNewsApi::mtx`（数据）、`httpMtx`（客户端）、条件变量 |
| 分析线程 | 1 | 串行处理上传任务：解析/去重/规则或模型分析，写 `corpus/`、`commentInsights.json`，并把批次写入事件的 `corpusIds`（随下次 `save()` 落盘） | `analysisManager::mtx`、队列锁、条件变量 |
| 事件 AI worker | `AIEventConcurrency`（默认 15，1~32） | 从队列取当前快照 Top10 候选（截前 `AIEventTopN` 默认 60）调模型生成研判，写 `ai/eventInsights.json`；失败写规则版 `source=rules`，下轮整点重试 | `eventAiService::mtx`、条件变量、`save()` 独立写临时文件 |
| 简报 job 线程 | 每个生成请求 1 个（detach） | `POST /api/reports/generate` 后台取数、构建数据包、流式调模型或回退模板，归档 `reports.json` | `reportService::mtx`（items）、`jobsMtx`（job 表）、`saveMtx`（落盘） |

要点：

- **接口路径不依赖上游网络**：上游拉取只发生在热榜线程，接口读的是内存快照；因此刷新期间页面照常响应（可能看到旧快照）。
- **写入方少且固定**：热榜缓存只由热榜线程写，语料只由分析线程写，事件库由两者分别加锁写；读方（HTTP）只加短锁取数据。
- **耗时操作不持锁**：`saveCache()` / `save()` 先在锁内构建 JSON，再在锁外用临时文件 + `rename` 落盘，避免阻塞请求。
- **退出顺序**：`listen()` 返回 → `analysisManager.stop()`（等当前任务）→ `hotNewsApi.stopWorker()` → `eventAiService.stop()`（等 worker 并保存）→ `eventManager.save()`，保证最后一次事件写入落盘。
- 任务与 job 状态只存在内存：进程重启后旧评论 `jobId` 与简报 `jobId` 查询返回 404；`events.json`、`corpus/`、`commentInsights.json`、`reports.json`、`ai/eventInsights.json` 不受影响。
- 模型调用均带超时与重试（`AIRetry` 默认 8 次指数退避 + 抖动，封顶 15 秒）；评论模型 `AICommentTimeoutSec=600` / 总预算 `AICommentBudgetSec=3600`；简报模型 `AIReportTimeoutSec=300` / 最多 2 次尝试；事件 AI `chat()` 非流式、`max_tokens=900`。评论模型的 `labels` 要求对本批评论唯一全覆盖，缺失/重复/越界按一次失败重试；模型失败不阻塞数据入库（回退规则/模板版）。

## 5. 存储布局

数据目录解析（`core::getDataPath()`，目录不存在时会自动创建）：

1. 环境变量 `NEWS_ANALYZER_DATA_DIR`（新名字，优先级最高）；
2. 环境变量 `PLUGFOUNDRY_DATA_DIR`（旧名字，兼容保留）；
3. 都未设置时：Windows `%LOCALAPPDATA%\PlugFoundry`，Linux `$HOME/.PlugFoundry`。

> 部署脚本（`启动.bat`、`guanlan.service`）目前仍写 `PLUGFOUNDRY_DATA_DIR`，兼容可用；新部署建议改用 `NEWS_ANALYZER_DATA_DIR`，两个变量同时存在时以新名字为准。

| 文件 / 目录 | 内容 | 写入方 | 一致性策略 |
| --- | --- | --- | --- |
| `config.json` | 版本 + 配置项数组 | 部署脚本 / 手工修改 | 缺失键在内存按默认值补齐，不自动写回 |
| `hotnews.json` | 各平台最新条目 + `history` 历史点 | 热榜线程 | 临时文件 + `rename` |
| `events.json` | 事件库（别名、平台、排名历史、语料批次，以及可选的摘要、原文链接、上游来源） | 热榜线程 / 退出时 | 临时文件 + `rename` |
| `duplicates.log` | 相似度 0.60~0.90 的待确认记录（TSV） | 热榜线程 | 追加写 |
| `corpus/<eventId>/<platform>.jsonl` | 评论，一行一条，只追加 | 分析线程 | `append` + `flush` |
| `uploads/<jobId>.csv` | 上传的原始文件 | 上传请求 | 直接写 |
| `commentInsights.json` | 评论洞察持久化 `{updatedAt, items:{eventId:{eventId,batchId,jobId,summary,keywords,keyFindings,positive,neutral,negative,source,model,sampleCount,generatedAt}}}` | 分析线程 | 临时文件 + `rename` |
| `reports.json` | 简报归档 `{updatedAt, items:[report...]}`（最多 200 条） | 简报 job 线程 | 临时文件 + `rename`（`saveMtx` 串行） |
| `ai/eventInsights.json` | 事件 AI 研判缓存 `{model, updatedAt, items:{eventId:ai对象}}` | 事件 AI worker | 临时文件 + `rename` |
| `logs/log.txt` | spdlog 文件日志（同时输出控制台） | 全进程 | 追加 |

### 5.1 `hotnews.json`

```json
{
  "updatedAt": "2026-12-14 16:30:00",
  "history": [
    { "time": "2026-12-14 16:30:00", "total": 386, "negative": 58, "keywords": { "事故": 4, "高校": 3 } }
  ],
  "platforms": {
    "weibo": { "fetchedAt": "2026-12-14 16:30:00", "count": 51, "latencyMs": 412,
               "negative": 9, "keywords": { "高校": 2 }, "items": [ { "title": "...", "rank": 1 } ] }
  }
}
```

`history` 是趋势与关键词的唯一数据源，最多保留 `hotNewsHistoryDays`（默认 30）天；`items` 是热榜原始条目（含 `title`、`rank` 等上游字段）。

### 5.2 `events.json`

```json
{
  "version": 1,
  "savedAt": "2026-12-14 16:31:02",
  "events": [
    {
      "id": "e-20261214-001",
      "title": "多所高校试点“无手机课堂”，必要之举还是形式主义？",
      "aliases": ["多所高校试点“无手机课堂”", "高校无手机课堂引争议"],
      "platforms": ["weibo", "zhihu", "bilibili"],
      "firstSeen": "2026-12-13 21:10:00",
      "lastSeen": "2026-12-14 16:30:00",
      "rankHistory": [ { "time": "2026-12-14 16:30:00", "platform": "weibo", "rank": 3 } ],
      "corpusIds": ["b_job_20261214_001"],
      "summary": "多所高校试点“无手机课堂”，……",
      "url": "https://news.yourdomain.test/news/123",
      "source": "weibo"
    }
  ]
}
```

`firstSeen` / `lastSeen` 在 `events.json` 中保存原始时间戳（`YYYY-MM-DD HH:MM:SS`）；接口输出时 `buildCard` 会把 `firstSeen` 转成展示文本（`今天 HH:mm` / `昨天 HH:mm` / `M月D日 HH:mm`），`lastSeen` 则用于计算相对时间 `time`。

`summary` / `url` / `source` 来自热榜条目的 `content` / `url` / `source`，均为可选字段：`content` 经折叠空白并按 UTF-8 字符边界截断为约 160 字后写入 `summary`；合并进已有事件时只在字段为空时补齐，不覆盖已有值。旧版 `events.json` 缺少这些字段时按空串加载，接口省略无值字段（`source` 仅落盘、不对外输出）。

### 5.3 语料 JSONL

`corpus/<eventId>/<platformCode>.jsonl` 每行是一条评论对象（下面为便于阅读拆成多行，实际写入时是一整行 JSON）：

```json
{"user":"青石巷口","platform":"微博","platformCode":"weibo","time":"2026-12-14 14:02:00",
 "text":"不反对课堂管理，但把成年人当高中生管，真的合适吗？","likes":1286,"score":-0.72,
 "stance":"question","batchId":"b_job_20261214_001"}
```

平台码：`weibo` / `zhihu` / `douyin` / `bilibili` / `baidu` / `cctv` / `xhs` / `other`；CSV 中无法识别的平台统一进 `other`。

## 6. 关键设计取舍

### 6.1 事件 id 与标题解耦

- id 形如 `e-20261214-001`，按天重置；启动载入 `events.json` 时按当天前缀续号，避免重复。
- 事件标题是「首次出现的那条原始标题」，之后标题改写只进 `aliases`，id 不变；语料、排名历史、别名都挂在 id 上。
- 这样处理的好处：跨平台同一事件天然收敛，前端链接（`/api/events/{id}`）稳定，不受上游标题改写影响。

### 6.2 归并阈值与人工确认

- 归一化：全角转半角、去标点/空白、英文小写，只保留中日韩字符与字母数字；归一化后的**精确命中**直接合并（最常见、最便宜）。
- 相似度：字符 2-gram 的 Jaccard 系数；与最近 3 天活跃事件的**全部别名**比较，取最高分。
- 阈值：`≥ 0.90` 自动合并；`0.60 ~ 0.90` 写入 `duplicates.log`（时间、分数、候选 id、标题），等人工确认；`< 0.60` 新建事件。
- 取舍：自动阈值偏高（0.90）以减少误合并；灰区不自动处理，先留痕，人工合并能力（`eventManager::merge`）暂未暴露成 HTTP 接口。

### 6.3 JSONL 追加存储

- 语料按「事件 / 平台」分片，一行一条，只追加；读取时整文件载入并在内存缓存，索引（事件 → 平台 → 条数）由启动扫描建立。
- 好处：写入简单、增量落盘、损坏隔离（单个坏行跳过并告警）；代价：跨批次去重与按批次撤销需要重写文件（`removeBatch` 已用临时文件实现）。
- 事件、热榜快照则用「整文件重写 + 临时文件 rename」，保证不会读到半截 JSON。

### 6.4 无数据库

- 数据规模是「数百条热榜标题 + 万级评论」，JSON 足够；课程演示可直接用文本编辑器查看、复制备份。
- `nlohmann/json` 负责解析，spdlog 记录运行日志；没有 ORM、没有迁移脚本，字段新增由 `fromJson` 的默认值兜底。

### 6.5 规则估计 + 模型研判（双轨，明确标注来源）

- 标题/总览：8 类关键词表命中最多者分类；正/负词表每命中一个词贡献 ±35 分（截断到 ±100），`≤ -30` 判负面、`≥ 30` 判正面（总览与热榜历史快照统计使用同一阈值）；`positive/neutral/negative` 是标题用词估计，不是全网民意。
- 评论规则版：同一套词表打分得到 `score`（-1~1），再映射 `stance`：`score ≤ -0.30` 质疑、`≥ 0.30` 支持、其余中立。
- 评论模型版：默认 `AICommentEnabled=true`，全部评论（`AICommentBatch=0`）送 `subq-savant-1.4-free`，流式输出 JSON（`summary` 150~250 字、`keywords` 3~6、`keyFindings` 3~5、`labels[]`）。服务端校验 `labels` 对当前批次必须用唯一 `index` 全覆盖（遗漏/重复/越界即该次尝试失败并重试，耗尽后整批回退），不静默接受部分标签；通过后逐条 `score/stance` 被模型覆盖并写 `labelSource=model`，`insight.source=model`；失败/超预算/重试耗尽保留规则值并标 `labelSource=rules`、`insight.source=rules`。
- 事件 AI 研判：`/api/ai/status` 后台 worker 对 Top10 候选调模型（`AIModel=deepseek-v4.1-flash`），校验 JSON 后缓存 `ai{headline,summary,insights,suggestions,confidence,responseWindow,source,generatedAt}`；失败写规则模板 `source=rules`。
- AI 舆情简报：`POST /api/reports/generate` 创建异步 job，模型输出 `headline/executiveSummary/sections(6)/keySignals/suggestions/citedEventIds/dataGaps`；`executiveSummary` 归档为 `summary`；失败/校验失败回退 `source=rules` 模板（不调用模型）。
- 页面与文档按来源标注「规则版 / 基于标题用词的估计 / AI 生成 · 需人工复核」等，不把规则版宣称为模型识别，也不把模型结论当作已核实事实。

### 6.6 单线程评论任务与异步简报/研判

- 上传只做校验 + 落盘 + 入队，立即返回 `202`；解析、去重、分析、写语料与 `commentInsights.json` 在单独线程串行执行，避免并发写同一 JSONL 文件。
- 评论任务进度：固定阶段 5 / 30 / 55 / 90 / 100；启用评论模型时 55→90 由 `streamChars` 与思考估算（每条 38 tokens、120 tokens/s 上限）平滑推进，前端每 700ms 轮询并展示 `streamText`、`streamChars/streamTokens/streamThinkingTokens`；无大小/行数上限，跨次上传按事件全局去重，全部重复则 `failed` 并带 message。
- 简报生成：`POST /api/reports/generate` 立即返回 `202 {ok,jobId}`，每请求一个后台线程执行；`GET /api/reports/jobs/{jobId}` 返回 `progress`（8→95→96→100）、`stage`、`streamChars/streamTokens/streamThinkingChars/streamThinkingTokens`（均按字符数/2 估算 token，分母 `AIReportExpectedThinkingTokens=2600 + AIReportExpectedChars/2=1500`）；模型失败/校验失败回退 `source=rules` 归档且 job 仍 `done`，仅取数等无法归档时 `failed`；归档 `reports.json` 最多 200 条。
- 事件研判：`eventAiService` 后台 worker 在启动/整点刷新后调度当前快照 Top10 候选，`AIEventTopN=60` 覆盖全部；结果缓存 `ai/eventInsights.json`，进度经 `GET /api/ai/status` 暴露。

### 6.7 同端口托管与统一错误

- `frontend/` 挂到 `/`，`/api/*` 单独注册；未匹配的 `/api/*` 统一返回 `404 {"message":"接口不存在"}`，不会回落 `index.html`。
- 所有响应统一加 CORS（`*`）与 `Cache-Control: no-store`；`OPTIONS /api/*` 返回 `204`。
- 未捕获异常由全局 handler 转成 `500 {"message":"服务内部错误"}`，不把堆栈返回给前端。

## 7. 接口与模块映射

| 接口 | 组装 / 处理 | 数据来源 | 状态 |
| --- | --- | --- | --- |
| A1 `GET /api/overview` | `overviewBuilder::build` | 热榜缓存 + `history` + 事件库 + Top10 | 已实现（含 `activeTop10`） |
| A2 `GET /api/events` | `eventsBuilder::buildTopList(10)` / `buildList(withinDays)` | 快照 Top10 标题→别名 / 事件库 + 语料索引 | 已实现（默认 Top10；`scope=all` 全量） |
| A3 `GET /api/events/{id}` | `eventsBuilder::buildDetail` | 事件库 + `fileApi.loadComments` + `rankHistory` + AI 缓存 + 评论洞察 | 已实现（含 `ai` / `sentiment` / `stance` / `commentInsight`；`comments` 返回全部评论，无 200 条上限） |
| A4 `GET /api/events/{id}/trend` | `eventsBuilder::buildTrend` | `rankHistory` | 已实现 |
| A6 `GET /api/sources` | `sourcesBuilder` | `hotNewsApi.status()` + 静态文案 | 已实现 |
| A7 `GET /api/reports` | `reportService::list` | `data/reports.json` | 已实现（异步生成归档） |
| A8 `POST /api/analysis/comments` | `analysisManager::createJob` | 上传字节（无大小/行数限制） | 已实现 |
| A9 `GET /api/analysis/jobs/{jobId}` | `analysisManager::getJob` | 内存任务表 + 流式字段/`insight` | 已实现 |
| A10 `GET /api/keywords` | `keywordsBuilder` | `history` 词频 | 已实现 |
| O1 `GET /api/hotnews` | `hotNewsApi::status` | 刷新状态 | 已实现 |
| O2 `POST /api/hotnews/refresh` | `hotNewsApi::requestRefresh` | 后台线程 | 已实现 |
| O3 `GET /api/ai/status` | `eventAiService::progress` | 事件 AI worker 状态 | 已实现 |
| R1a `POST /api/reports/generate` | `reportService::startGenerate` | 后台简报 job（模型/模板） | 已实现（异步 `202 {ok,jobId}`） |
| R1b `GET /api/reports/jobs/{jobId}` | `reportService::getJob` | 内存 job 表 | 已实现 |
| R3 `GET /api/hot-topics` | —— | —— | 未实现（404）；原 R2（预警状态 PATCH）随预警功能在 v1.6 删除，A5 同样删除且编号不复用 |

## 8. 已知限制与 TODO

1. **评论缺 `tag` 字段**：契约保留该字段但后端不产出，前端缺失时只渲染正文。
2. **`/api/hot-topics`（R3）未实现**：返回 `404`；前端用 `/api/events`（Top10 / `scope=all`）与 `/api/hotnews` 代替。预警功能（原 `/api/alerts`、`PATCH /api/alerts/{id}`、`pendingAlerts` 与前端预警页/入口）已于 v1.6 整体删除，不属于未实现项。
3. **未返回字段**：`risk` / `riskLevel` / `heat` / `heatDelta` / `mood` / `volumeDelta` / `negativeDelta` / `activeDelta` 仍不返回；事件页高风险计数恒 0、按风险排序退化。
4. **来源口径混合**：评论默认规则标注，AI 成功时（`labels` 唯一全覆盖校验通过）逐条覆盖并标 `labelSource=model`，失败/未唯一全覆盖（重试耗尽）保留规则值并标 `rules`；`/api/sources` 的 `pipeline`/`models` 为静态展示文案（不随 AI 开关实时变化），已按当前 AI 能力与规则/模板兜底口径更新。
5. **事件简报无后端接口**：详情页「生成事件简报」是前端本地 Markdown 汇总（非模型生成）。各 AI 提示词已外置到 `<dataPath>/prompts/*.md`（`comment_system/comment_user/event_ai_system/event_ai_user/report_system/report_user`），每次模型调用前重新读取；缺失时静默回退内置默认，空/读坏时打 warning 回退；详见 [data/prompts/README.md](../data/prompts/README.md)。
6. **事件合并无 HTTP 入口**：`eventManager::merge` 已实现但未暴露，`duplicates.log` 只记录不处理，灰区记录需要人工改 `events.json`。
7. **任务状态仅内存**：评论 `jobs` 与简报 `jobs` 不持久化，进程重启后旧 `jobId` 变 404；`analysisManager::prune` 已实现但未调用，长期运行会累积任务对象。
8. **上传文件与任务不自动清理**：`uploads/` 只增不减，需要定期人工清理；`corpus/`、`commentInsights.json`、`reports.json`（最多 200 条）、`ai/eventInsights.json` 持久化。
9. **无鉴权、单进程、无账号**：课程演示定位；无监测清单导出、无自动删除/纠错接口；公网部署需在反向代理层加访问控制。
10. **时间均为服务器本地时区**：`time` / `firstSeen` / 日志都按本机时区生成，跨时区部署需先设 `TZ` / `timedatectl`。
11. **TLS 校验默认关闭**：`hotNewsVerifySSL` 默认 `false`（Windows 无 CA 时的便利），Ubuntu 建议改为 `true`。
12. **词表有重复项**：`titleAnalyzer` 的负面词表里「事故」出现两次，会重复计分（±35 的倍数），属待清理的小问题。
13. **评论全量模型的资源风险**：`AICommentBatch=0` 让全部评论一次送 4M 上下文评论模型；语料很大时单次请求耗时/内存/失败风险高，可按部署情况调 `AICommentBatch`/关闭 `AICommentEnabled`（降级规则版）。评论思考 token 与简报/评论流式 token 均为估算，非实际 usage（实际 usage 仅记日志）。
14. **无大小/行数限制依赖资源**：`set_payload_max_length` 设为 `size_t` 最大值，评论 CSV 解析按 `INT_MAX` 行走；大文件/大语料实际受内存与磁盘约束，反向代理仍需按需配置 `client_max_body_size`。
15. **模型 key 仅环境变量**：`AIKeyEnv=OPENCODE_API_KEY` 指向的环境变量需在运行环境中提供，不写入 config.json 或仓库；缺失时 AI 能力自动降级为规则/模板。
16. **详情评论不截断**：v1.6 起 `GET /api/events/{id}` 的 `comments` 返回该事件全部语料（按点赞降序，无 200 条上限），语料规模大时详情响应体与前端渲染量显著增大，需关注浏览器性能。

## 9. 附：两个典型请求的路径

**`GET /api/overview?range=7d`**

```text
main.cpp handler → overviewBuilder::build("7d")
  ├─ getVolume()     遍历 6 平台 cache，统计带 title 的条目数
  ├─ getActive()     eventManager.list(1) 的数量（近 1 天，过滤前）
  ├─ activeTop10     eventsBuilder.buildTopList(10).size()（过滤后，当前快照各平台前 10）
  ├─ countSentiment() 标题逐条 titleAnalyzer::analyze → positive/neutral/negative 取整
  ├─ getHealth()     clamp(100 - 2*negative)
  └─ buildTrend(7d)  history 按日分桶 → labels/total/negative/peak/peakIndex/sum
```

**`POST /api/analysis/comments`**

```text
main.cpp handler → 校验 multipart 与 file 字段
  → analysisManager::createJob(eventId, filename, bytes)
      ├─ 事件不存在 → 404；eventId 为空/文件为空/落盘失败 → 400（无大小或行数上限）
      ├─ 写 uploads/job_YYYYMMDD_NNN.csv → 入队 → 202 {jobId}
      └─ 分析线程 process()（见 3.3）→ 解析/去重/规则或模型分析 → 写 corpus/ 与 commentInsights.json → 更新 job 状态
```

## 10. 相关文档

- 接口契约与字段口径：[`docs/api-integration.md`](api-integration.md)
- 部署总览：[`deploy/README.md`](../deploy/README.md)
- Windows 一键部署：[`deploy/windows/README.md`](../deploy/windows/README.md)
- Ubuntu + 宝塔：[`deploy/baota/README.md`](../deploy/baota/README.md)


## 第16周新增模块（2026-12-19）

- `server/include/ai/aiClient.h` / `src/ai/aiClient.cpp`：OpenAI 兼容 chat 客户端（`AIBaseUrl` 自动补 `/chat/completions`，默认 opencode go 的 OpenAI 入口）；`chat()` 非流式，`chatStream()` 走 SSE 增量；带超时、`AIRetry`（默认 8）指数退避 + 抖动、JSON 提取 `extractJson()`；`enabled()` 由 `AIKeyEnv` 指向的环境变量是否有值决定（系统里 `OPENCODE_API_KEY`）。opencode.ai 主机自动带 `x-opencode-session` 头与自报 UA。
- `server/include/ai/eventAi.h` / `src/ai/eventAi.cpp`：`eventAiService`，15 个 worker（`AIEventConcurrency`，默认 15）从同一队列取事件；候选为当前快照 Top10（`buildTopList(10)`），再截前 `AIEventTopN`（默认 60；-1=全部候选；0=关，第17周更新）；缓存 `data/ai/eventInsights.json`（`{model,updatedAt,items}`，ai 对象外加 source/generatedAt）；模型失败写 `source=rules` 规则模板，下一轮整点 schedule 重试；`progress()` 供 `GET /api/ai/status`。
- `server/include/ai/commentAnalyst.h` / `src/ai/commentAnalyst.cpp`：评论全量流式分析（第17周更新：`AICommentModel=subq-savant-1.4-free`，`AICommentBatch=0` 全部一次送，`AICommentReasoningEffort=low` 仅 subq* 携带，`AICommentTimeoutSec=600`，`AICommentBudgetSec=3600`，`AICommentMaxTokens=120000`，重试 `AIRetry=8`）。流式响应是 JSON，要求 summary 在第一个字段，服务端 `partialSummary()` 边收边抽 `summary` 文本回调；成功返回 labels（逐条 sentiment/score/stance）与 insight（summary/keywords（3~6）/keyFindings（3~5）/positive/neutral/negative 百分比/source=model）。失败/超预算返回 ok=false，调用方保留规则版并标 source=rules。思考进度估算参数 `AICommentExpectedThinkingTokensPerItem=38`、`AICommentThinkingTokensPerSecond=120`。
- `analysisJob` 新增 `streamText`、`streamChars`、`streamTokens`（`ceil(chars/3)`）、`streamThinkingTokens`、`insight`；`analysisManager::process()` 做跨批全局去重（`normalize(text)|平台码`，全部重复 → failed「本次上传没有新增评论（为空或与已有语料重复）」），在写语料前调用模型（成功覆盖规则 score/stance 并写 labelSource=model；失败或不启用写 labelSource=rules + 规则模板 insight），写语料成功后持久化 `data/commentInsights.json`（`{updatedAt, items:{eventId:{eventId,batchId,jobId,summary,keywords,keyFindings,positive,neutral,negative,source,model,sampleCount,generatedAt}}}`），详情接口以 `commentInsight` 返回。
- `server/include/builder/reportService.h` / `src/builder/reportService.cpp`：简报生成与归档。`data/reports.json` = `{updatedAt,items:[report...]}`（最多 200 条）；`POST /api/reports/generate` 创建异步 job 返回 `202 {ok:true,jobId:"rjob_YYYYMMDD_NNN"}`，后台线程取 overview(60 个内 Top10 事件)/keywords/全量数据包（含三套趋势、平台热榜、Top10 事件、评论聚合与 `commentCoverage`）调 `reportAnalyst`（默认 `deepseek-v4.1-flash`，`AIReportTimeoutSec=300` 最多 2 次尝试，`AIReportMaxTokens=12000`）；成功报告 `source=model`，含 `headline`/`summary`（模型 `executiveSummary` 映射，250~350 字）/`sections`（6 节）/`keySignals`/`suggestions`/`citedEventIds`（校验为 topEvents 内 id）/`dataGaps`/`model`；AI 未启用/失败/校验失败回退模板 `source=rules`（summary+模板 sections），job 仍 done；仅取数等无法归档时 failed。`GET /api/reports` 返回 items 数组；`GET /api/reports/jobs/{jobId}` 返回流式进度字段（`progress` 8→95→96→100、`streamChars/streamTokens/streamThinkingChars/streamThinkingTokens`，token=ceil(字符/2)，分母 `AIReportExpectedThinkingTokens=2600 + AIReportExpectedChars/2=1500`）与 `report`/`message`。
- `main.cpp`：startup 顺序新增 reportService.init / eventAiService.init；hot 成功时 eventAi.start → setRefreshHook(整点刷新回调里先 syncEventsFromHotNews 再 eventAiService.schedule) → hot.startWorker → 立刻 schedule；新增路由 `GET /api/ai/status`、`POST /api/reports/generate`；`GET /api/reports` 改真实；退出 stop eventAi。`eventsBuilder::buildCard` 末尾并入 eventAiService.get(id)（有则 card.ai）。
- `defaultConfig.cpp` 当前默认值（以源码为准）：AIBaseUrl=https://opencode.ai/inference/go/openai/v1、AIModel=deepseek-v4.1-flash、AIKeyEnv=OPENCODE_API_KEY、AITimeoutSec=60、AIRetry=8、AIMaxTokens=1024、AIVerifySSL=true、AIEventTopN=60、AIEventConcurrency=15、AICommentEnabled=true、AICommentModel=subq-savant-1.4-free、AICommentReasoningEffort=low、AICommentBatch=0、AICommentTimeoutSec=600、AICommentBudgetSec=3600、AICommentMaxTokens=120000、AICommentExpectedThinkingTokensPerItem=38、AICommentThinkingTokensPerSecond=120、AIReportEnabled=true、AIReportTimeoutSec=300、AIReportMaxTokens=12000、AIReportExpectedChars=3000、AIReportExpectedThinkingTokens=2600；热榜默认 hotNewsBaseUrl=https://news.orz.ai、hotNewsPath=/api/v1/dailynews/、hotNewsPlatforms=weibo,zhihu,douyin,bilibili,baidu,cctv、hotNewsTimeoutSec=15、hotNewsCacheMinutes=30、hotNewsManualCooldownSec=60、hotNewsHistoryDays=30、hotNewsVerifySSL=false。完整表格见 `docs/api-integration.md` §14.5。
- 调度：`hotNewsApi::startWorker` 改为启动 1 秒后首刷（缓存未过期跳过），之后每整点 +1 秒强制刷新；手动请求随时插队；`history` 同一本地小时只留一条。


## 第17周变更（2026-12-22）：当前快照 Top10 事件过滤

- `hotNewsApi::snapshotTop(perPlatform=10)`：持锁拷贝 `cache`，每平台取 rank 1..perPlatform 的行 `{platform,rank,title}`。
- `eventManager::resolveTitles(titles)`：按 `aliasIndex` 把快照标题解析成事件 id（与 ingest 同归一化）。
- `eventsBuilder::buildTopList(10)`：快照 Top10 → 事件 id → buildCard，按快照 rank 排序，写入 `topRank` 并把 `rank` 设为快照排名；`buildList(withinDays)` 旧语义保持不变。`buildRelated` 的候选池限制在 Top10 内。
- `overviewBuilder::build` 新增 `activeTop10 = buildTopList(10).size()`；`active` 仍为 `eventManager.list(1).size()`（过滤前）。
- `main.cpp /api/events`：无参/`scope=top10` → buildTopList；`scope=all` → 全量（可带 withinDays）；显式 `withinDays=N` 走旧窗口。
- `eventAiService::schedule` 候选改为 `buildTopList(10)`，`AIEventTopN` 默认 60。`reportService` 重点事件改 Top10，summary 用 activeTop10 + 过滤前 active。


## 第17周收尾与模型接入（2026-12-23）

- **评论全量模型分析**：取消文件大小与行数限制；`AICommentModel=subq-savant-1.4-free`、`AICommentBatch=0`、`AICommentTimeoutSec=600`、`AICommentBudgetSec=3600`、`AICommentMaxTokens=120000`、`AICommentReasoningEffort=low`（仅 subq*）；成功输出 `insight{summary,keywords,keyFindings,positive,neutral,negative,source=model}` 并逐条覆盖 `score/stance/labelSource`；失败/超预算回退规则版；`analysisManager::process()` 跨批全局去重（含已有语料），全部重复返回 failed；写语料成功后持久化 `data/commentInsights.json`；A9 响应含 `streamText/streamChars/streamTokens/streamThinkingTokens`。
- **AI 舆情简报**：`reportService::startGenerate` 异步 job（`202 {ok,jobId}`，`rjob_YYYYMMDD_NNN`）+ `getJob`（`progress/stage/streamChars/streamTokens/streamThinkingChars/streamThinkingTokens/report?/message?`）；`reportAnalyst` 组装全量数据包（overview、三套趋势、平台/热榜、关键词、Top10 事件及评论聚合/洞察、commentCoverage）流式调 `AIModel`；成功 `source=model`（`headline/summary(executiveSummary 映射)/sections(6)/keySignals/suggestions/citedEventIds/dataGaps/model/generatedAt`），失败/校验失败回退 `source=rules` 模板；归档 `data/reports.json`（最多 200 条，`saveMtx` 串行原子写）。进度分母 `AIReportExpectedThinkingTokens=2600 + AIReportExpectedChars/2=1500`，token 估算为 `ceil(字符/2)`，progress `8 + int(87×ratio)` 封顶 95 → 96 → 100。
- **事件 AI 研判**：`AIEventTopN` 默认 60（覆盖当前 Top10 全部候选），工作线程 15；`/api/ai/status` 供前端总览/事件页每 3s 轮询；`event.ai` 有缓存即返回。
- **前端 v1.4.0**：`activeTop10` KPI、`scope=all` 导入/搜索、评论上传去掉文件大小/行数拦截并展示流式估算与 `keyFindings`、详情优先 `event.commentInsight`、简报页接入异步 job、昵称打码 `maskUser`、真实团队信息与占位清理；`/api/hot-topics` 仍未实现（`/api/alerts` 与 `PATCH /api/alerts/{id}` 已于 v1.6 随预警功能删除，见下节）；`/api/sources` 的 `models` 静态文案已同步为 AI 评论模型/简报（失败回退模板）。


## 第17周后续（2026-12-28）：删除预警、评论返回与标签校验

- **删除预警（后端 + 前端同步）**：`main.cpp` 移除 `GET /api/alerts` 路由（现命中 `/api/*` 兜底返回 `404 {"message":"接口不存在"}`）；`overviewBuilder` 删除 `getPendingAlerts()` 与 `pendingAlerts` 字段；`reportAnalyst::buildData()` 的 overview 字段集合与 system prompt 去掉 `pendingAlerts`/待处置预警说明。契约删除原 §4.4、§5.5、A5 与 R2（编号不复用）；前端同步移除预警页、侧栏/顶栏入口与铃铛角标、`API.alerts()`、`ENDPOINTS.alerts` 与 `localStorage` 的 `guanlan-alerts`，总览/简报页不再展示或请求预警信息，访问 `#/alerts` 回退 `#/dashboard`。
- **详情评论取消 200 条上限**：`eventsBuilder::buildComments()` 不再只取前 200 条，返回该事件全部语料评论，仍按 `likes` 降序（`stable_sort`）；无语料返回 `[]`。语料规模大时详情响应体与前端渲染量随之增大。
- **评论模型 `labels` 唯一全覆盖校验**：`commentAnalyst::analyze()` 在解析出含 `labels` 数组的 JSON 后，以本批评论数 `expected` 为范围检查 `labels`：仅 `index` 在 `[0, expected)` 且未重复的条目计入 `covered`；只有 `covered == expected` 才接受并结束该批重试，否则记 `chunkError =「模型返回的 labels 未覆盖全部评论（有效 x/y）」`（缺 `labels` 数组为「模型返回的 JSON 缺少 labels 数组」），按 `AIRetry` 重试；重试耗尽/超时/超预算时返回 `ok=false`，调用方整批保留规则版（`labelSource="rules"`、`insight.source="rules"`、任务仍 `done`），不静默接受部分标签。模型成功时逐条覆盖 `score/stance` 并写 `labelSource="model"`。
- **`/api/sources` 静态文案**：`pipeline` 语料分析更新为「CSV 导入 · AI 评论模型 + 规则兜底」；`models` 更新为事件抽取（规则版，相似度 + 别名表）、情感估计（模型版，标题规则词表 + AI 评论模型）、立场识别（模型版，AI 评论模型）、简报生成（需人工复核，AI 模型 + 模板兜底）。仍为固定展示文案，不随 AI 开关实时变化。
- **提示词外置**：新增 `server/include/ai/promptStore.h` / `server/src/ai/promptStore.cpp`（`ai::prompts::load/render`）；`commentAnalyst`、`eventAi`、`reportAnalyst` 的 system 与 user 提示词改为读取 `<dataPath>/prompts/` 下 6 个 `.md` 模板（仓库 `data/prompts/` 为默认版本，线上同步到运行数据目录）。每次调用前重新读取，改文件不用重启；文件缺失回退内置默认，空/读坏/非普通文件打 warning 并回退；UTF-8 BOM 会剥离。user 模板占位符：`comment_user.md` 用 `{comment_count}`/`{comments}`，`event_ai_user.md` 用 `{title}` 等字段与 `{summary_line}` 等可选整行，`report_user.md` 用 `{data_json}`（缺占位符告警并回退原 data JSON）；替换值不会被二次扫描。`comment_system.md` 默认文案同步要求 labels 的 index 唯一覆盖全批。
- **未变化**：默认配置、Top10、评论全量模型参数、简报异步 job 与归档、流式字段与估算口径均沿用第17周收尾（见上节与契约 §14/§15）；`GET /api/hot-topics` 仍未实现（404）。
