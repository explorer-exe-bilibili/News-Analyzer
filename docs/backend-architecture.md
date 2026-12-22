# 观澜 GUANLAN · 后端架构与数据流

> 本文说明 `server/` 的实际分层、线程模型、存储布局与关键设计取舍，便于课程报告引用与后续维护。接口字段、单位与错误码以 [`api-integration.md`](api-integration.md) 为准。

## 1. 总览

后端是一个**单进程 C++23 服务**（CMake + vcpkg manifest），没有数据库、没有外部中间件，数据以 JSON / JSONL 落盘：

- **HTTP 与静态托管同端口**：`cpp-httplib` 提供路由、multipart 上传、CORS 头与 `frontend/` 目录挂载；
- **数据来源只有两类**：公开热榜 API（6 个平台）与人工导入的评论 CSV；
- **计算全部是规则/统计**：标题分类与极性、事件归并、词频聚合、评论打分，均不调用模型；
- **运行数据集中在数据目录**：`config.json`、`hotnews.json`、`events.json`、`corpus/`、`uploads/`、`logs/`。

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
                                              corpus/ · uploads/ · logs/
```

## 2. 模块分层

| 目录 | 职责 | 关键文件 |
| --- | --- | --- |
| `src/main.cpp` | 进程装配：初始化数据目录/日志/配置，注册 API 与静态目录，启动后台线程，注册兜底 404 与 500 | `main.cpp` |
| `core/` | 基础设施：可执行文件目录、数据目录、JSON 配置（含默认值回落）、返回状态、日志 | `base.cpp`、`config.cpp`、`configItem.cpp`、`defaultConfig.cpp` |
| `api/` | 数据源：热榜采集与快照缓存、语料 JSONL 读写、数据源注册表 | `hot_news.cpp`、`file.cpp`、`manager.h`、`base.h` |
| `event/` | 事件身份：id 生成、标题别名、归并、`events.json` 持久化 | `event.cpp`、`eventManager.cpp` |
| `analysis/` | 上传任务：CSV 解析（编码/列别名）、任务状态机、单线程执行与进度 | `csvParser.cpp`、`analysisJob.cpp`、`analysisManager.cpp` |
| `builder/` | 读模型：把内存/文件数据组装成页面 JSON | `overviewBuilder.cpp`、`eventsBuilder.cpp`、`sourcesBuilder.cpp`、`keywordsBuilder.cpp` |
| `util/` | 文本算法：标题归一化、2-gram 相似度、分类与情绪词表 | `titleAnalyzer.cpp`、`titleMatcher.cpp` |

依赖方向：`main → builder → (event / api / analysis) → util / core`。`builder` 只读；写入集中在热榜后台线程（热榜缓存、事件库）、分析任务线程（语料）与退出时的统一落盘。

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
| `GET /api/overview` | `hotNewsApi` 6 平台缓存 + `history` + `eventManager` | `volume/scanned` 为缓存条目数；`active` 为近 1 天事件数；正/中/负为标题规则估计；`trend` 由 `history` 按小时/日分桶 |
| `GET /api/events` | `eventManager.list(withinDays)` + `fileApi.stats` | 默认 `withinDays=3`；卡片字段现算，按 `rank` 升序 |
| `GET /api/events/{id}` | 卡片 + `fileApi.loadComments` + `rankHistory` | 评论最多 200 条按点赞降序；内联 24h 趋势；`metrics.platforms` = 来源平台数 |
| `GET /api/events/{id}/trend` | 事件 `rankHistory` | 每个时间桶统计「在榜次数」，不是声量 |
| `GET /api/sources` | `hotNewsApi.status()` | 6 平台 `count/share/status/latency/tone`；`pipeline`/`models` 为静态文案 |
| `GET /api/keywords` | `hotNewsApi.history` | 窗口内词频累加，取前 30，`weight` 相对最高词 |
| `GET /api/alerts`、`/api/reports` | 无 | 暂无数据源，固定返回 `[]` |
| `GET /api/hotnews`、`POST /api/hotnews/refresh` | `hotNewsApi` 状态与手动刷新 | 运维接口，见契约 §7.3 |

### 3.3 评论 CSV → 语料 → 事件详情

```text
POST /api/analysis/comments (multipart)
  └─ analysisManager::createJob()
       ├─ 校验：eventId 非空且事件存在；文件非空且 ≤10MB
       ├─ 生成 jobId = job_YYYYMMDD_NNN、batchId = b_<jobId>
       ├─ 原始字节落盘 uploads/<jobId>.csv
       ├─ 入队并立即返回 202 {jobId}
       └─ 后台单线程 process():
            parsing(5)   → csvParser：BOM/UTF-8/GBK 识别、RFC4180 引号、列名别名
            analyzing(30) 清洗去重：归一化文本 + 平台，同批次去重
            analyzing(55) 规则标注：titleAnalyzer 极性 → score=极性/100、stance 阈值映射
            analyzing(90) 按平台码分组 → fileApi.append(corpus/<eventId>/<platform>.jsonl)
            done(100)     bindCorpus(eventId, batchId)，sampleCount = 实际写入条数
```

失败（编码无法识别、无有效行、写入失败等）会转 `failed` 并带 `message`，任务接口如实返回；HTTP 层只对「参数/文件/事件不存在」报 4xx。

## 4. 线程模型与并发

| 线程 | 数量 | 职责 | 同步方式 |
| --- | --- | --- | --- |
| 主线程 | 1 | 初始化、注册路由、`listen()`、退出时按序停止 | —— |
| HTTP 工作线程 | `max(8, CPU-1)`（cpp-httplib 默认） | 处理 `/api/*` 与静态文件；只读内存快照 | 各单例内部互斥量 |
| 热榜线程 | 1 | 定时/手动刷新上游，写缓存与历史，回调同步事件 | `hotNewsApi::mtx`（数据）、`httpMtx`（客户端）、条件变量 |
| 分析线程 | 1 | 串行处理上传任务，写 `corpus/`，并把批次写入事件的 `corpusIds`（随下次 `save()` 落盘） | `analysisManager::mtx`、队列锁、条件变量 |

要点：

- **接口路径不依赖上游网络**：上游拉取只发生在热榜线程，接口读的是内存快照；因此刷新期间页面照常响应（可能看到旧快照）。
- **写入方少且固定**：热榜缓存只由热榜线程写，语料只由分析线程写，事件库由两者分别加锁写；读方（HTTP）只加短锁取数据。
- **耗时操作不持锁**：`saveCache()` / `save()` 先在锁内构建 JSON，再在锁外用临时文件 + `rename` 落盘，避免阻塞请求。
- **退出顺序**：`listen()` 返回 → `analysisManager.stop()`（等当前任务）→ `hotNewsApi.stopWorker()` → `eventManager.save()`，保证最后一次事件写入落盘。
- 任务与 job 状态只存在内存：进程重启后旧 `jobId` 查询返回 404，`events.json` / `corpus/` 不受影响。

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
      "url": "https://example.com/news/123",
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

### 6.5 规则估计而非模型

- 标题：8 类关键词表命中最多者分类；正/负词表每命中一个词贡献 ±35 分（截断到 ±100），`≤ -30` 判负面、`≥ 30` 判正面（总览与热榜历史快照统计使用同一阈值）。
- 评论：同一套词表打分得到 `score`（-1~1），再映射 `stance`：`score ≤ -0.30` 质疑、`≥ 0.30` 支持、其余中立。
- 因此文档与页面统一标注「规则版 / 基于标题用词的估计」，不宣称模型识别或全网民意。

### 6.6 单线程任务

- 上传只做校验 + 落盘 + 入队，立即返回 `202`；解析与标注在单独线程串行执行，避免并发写同一 JSONL 文件。
- 任务进度用固定阶段（5 / 30 / 55 / 90 / 100）上报，前端按 700ms 轮询；规则标注通常 1~2 秒完成。

### 6.7 同端口托管与统一错误

- `frontend/` 挂到 `/`，`/api/*` 单独注册；未匹配的 `/api/*` 统一返回 `404 {"message":"接口不存在"}`，不会回落 `index.html`。
- 所有响应统一加 CORS（`*`）与 `Cache-Control: no-store`；`OPTIONS /api/*` 返回 `204`。
- 未捕获异常由全局 handler 转成 `500 {"message":"服务内部错误"}`，不把堆栈返回给前端。

## 7. 接口与模块映射

| 接口 | 组装 / 处理 | 数据来源 | 状态 |
| --- | --- | --- | --- |
| A1 `GET /api/overview` | `overviewBuilder` | 热榜缓存 + `history` + 事件库 | 已实现 |
| A2 `GET /api/events` | `eventsBuilder::buildList` | 事件库 + 语料索引 | 已实现 |
| A3 `GET /api/events/{id}` | `eventsBuilder::buildDetail` | 事件库 + `fileApi.loadComments` + `rankHistory` | 已实现 |
| A4 `GET /api/events/{id}/trend` | `eventsBuilder::buildTrend` | `rankHistory` | 已实现 |
| A5 `GET /api/alerts` | 无 | 无数据源 | 固定 `[]` |
| A6 `GET /api/sources` | `sourcesBuilder` | `hotNewsApi.status()` + 静态文案 | 已实现 |
| A7 `GET /api/reports` | 无 | 无数据源 | 固定 `[]` |
| A8 `POST /api/analysis/comments` | `analysisManager::createJob` | 上传字节 | 已实现 |
| A9 `GET /api/analysis/jobs/{jobId}` | `analysisManager::getJob` | 内存任务表 | 已实现 |
| A10 `GET /api/keywords` | `keywordsBuilder` | `history` 词频 | 已实现 |
| O1 `GET /api/hotnews` | `hotNewsApi::status` | 刷新状态 | 已实现 |
| O2 `POST /api/hotnews/refresh` | `hotNewsApi::requestRefresh` | 后台线程 | 已实现 |
| R1 / R2 / R3 | —— | —— | 未实现（404） |

## 8. 已知限制与 TODO

1. **评论缺 `tag` 字段**：契约保留该字段但后端不产出，前端缺失时只渲染正文。
2. **无预警 / 简报 / AI 数据源**：`/api/alerts`、`/api/reports` 恒为 `[]`，`pendingAlerts` 恒为 0，事件不返回 `ai` / `risk` / `heat` / `timeline` / `related`。
3. **情感与立场为规则估计**：词典命中，非模型识别；页面按「规则版」标注。
4. **跨批次去重缺失**：只在同一次上传内按「归一化文本 + 平台」去重，跨批次重复评论会重复计入；`duplicates.log` 只记录不处理。
5. **事件合并无 HTTP 入口**：`eventManager::merge` 已实现但未暴露，灰区记录需要人工改 `events.json`。
6. **任务状态仅内存**：`jobs` 不持久化，进程重启后旧 `jobId` 变 404；`analysisManager::prune` 已实现但未调用，长期运行会累积任务对象。
7. **上传文件不清理**：`uploads/` 只增不减，需要定期人工清理。
8. **无鉴权、单进程**：课程演示定位；公网部署需在反向代理层加访问控制。
9. **时间均为服务器本地时区**：`time` / `firstSeen` / 日志都按本机时区生成，跨时区部署需先设 `TZ` / `timedatectl`。
10. **TLS 校验默认关闭**：`hotNewsVerifySSL` 默认 `false`（Windows 无 CA 时的便利），Ubuntu 建议改为 `true`。
11. **词表有重复项**：`titleAnalyzer` 的负面词表里「事故」出现两次，会重复计分（±35 的倍数），属待清理的小问题。
12. **请求体上限 11 MB**：与前端 10 MB 文件限制之间存在 multipart 开销余量，但边界情况下仍需同时检查两处。

## 9. 附：两个典型请求的路径

**`GET /api/overview?range=7d`**

```text
main.cpp handler → overviewBuilder::build("7d")
  ├─ getVolume()     遍历 6 平台 cache，统计带 title 的条目数
  ├─ getActive()     eventManager.list(1) 的数量（近 1 天）
  ├─ countSentiment() 标题逐条 titleAnalyzer::analyze → positive/neutral/negative 取整
  ├─ getHealth()     clamp(100 - 2*negative)
  └─ buildTrend(7d)  history 按日分桶 → labels/total/negative/peak/peakIndex/sum
```

**`POST /api/analysis/comments`**

```text
main.cpp handler → 校验 multipart 与 file 字段
  → analysisManager::createJob(eventId, filename, bytes)
      ├─ 事件不存在 → 404；字节为空/超限 → 400
      ├─ 写 uploads/job_YYYYMMDD_NNN.csv → 入队 → 202 {jobId}
      └─ 分析线程 process()（见 3.3）→ 写 corpus/ → 更新 job 状态
```

## 10. 相关文档

- 接口契约与字段口径：[`docs/api-integration.md`](api-integration.md)
- 部署总览：[`deploy/README.md`](../deploy/README.md)
- Windows 一键部署：[`deploy/windows/README.md`](../deploy/windows/README.md)
- Ubuntu + 宝塔：[`deploy/baota/README.md`](../deploy/baota/README.md)


## 第16周新增模块（2026-12-19）

- `server/include/ai/aiClient.h` / `src/ai/aiClient.cpp`：OpenAI 兼容 chat 客户端（`AIBaseUrl` 自动补 `/chat/completions`，默认 opencode go 的 OpenAI 入口）；`chat()` 非流式，`chatStream()` 走 SSE 增量；带超时、`AIRetry`（默认 8）指数退避 + 抖动、JSON 提取 `extractJson()`；`enabled()` 由 `AIKeyEnv` 指向的环境变量是否有值决定（系统里 `OPENCODE_API_KEY`）。opencode.ai 主机自动带 `x-opencode-session` 头与自报 UA。
- `server/include/ai/eventAi.h` / `src/ai/eventAi.cpp`：`eventAiService`，15 个 worker（`AIEventConcurrency`，默认 15）从同一队列取事件，按 rank 取前 `AIEventTopN`（默认 20；-1=全部；0=关）；缓存 `data/ai/eventInsights.json`（`{model,updatedAt,items}`，ai 对象外加 source/generatedAt）；模型失败写 `source=rules` 规则模板，下一轮整点 schedule 重试；`progress()` 供 `GET /api/ai/status`。
- `server/include/ai/commentAnalyst.h` / `src/ai/commentAnalyst.cpp`：评论批量流式分析（`AICommentBatch` 60/批，`AICommentTimeoutSec` 60/次，`AICommentBudgetSec` 300 总预算，重试沿用 AIRetry 8）。流式响应是 JSON，要求 summary 在第一个字段，服务端 `partialSummary()` 边收边抽 `summary` 文本回调；成功返回 labels（逐条 sentiment/score/stance）与 insight（summary/keywords/positive/neutral/negative/source=model）。失败/超预算返回 ok=false，调用方保留规则版并标 source=rules。
- `analysisJob` 新增 `streamText`（A9 可选字段）与 `insight`；`analysisManager::process()` 在写语料前调用模型（成功覆盖规则 score/stance 并写 labelSource=model；失败或不启用写 labelSource=rules + 规则模板 insight）。
- `server/include/builder/reportService.h` / `src/builder/reportService.cpp`：简报生成与归档。`data/reports.json` = `{updatedAt,items:[report...]}`；`POST /api/reports/generate` 模板式生成（overview+events+keywords，不调模型）→ 插入 items 头部、保存、返回 `{ok:true,report}`；`GET /api/reports` 返回 items 数组；report 额外 createdAt/summary/sections。
- `main.cpp`：startup 顺序新增 reportService.init / eventAiService.init；hot 成功时 eventAi.start → setRefreshHook(整点刷新回调里先 syncEventsFromHotNews 再 eventAiService.schedule) → hot.startWorker → 立刻 schedule；新增路由 `GET /api/ai/status`、`POST /api/reports/generate`；`GET /api/reports` 改真实；退出 stop eventAi。`eventsBuilder::buildCard` 末尾并入 eventAiService.get(id)（有则 card.ai）。
- `defaultConfig.cpp` 新默认值：AIBaseUrl=https://opencode.ai/inference/go/openai/v1、AIModel=deepseek-v4.1-flash、AIKeyEnv=OPENCODE_API_KEY、AITimeoutSec=60、AIRetry=8、AIMaxTokens=1024、AIVerifySSL=true、AIEventTopN=20、AIEventConcurrency=15、AICommentEnabled=true、AICommentBatch=60、AICommentTimeoutSec=60、AICommentBudgetSec=300。
- 调度：`hotNewsApi::startWorker` 改为启动 1 秒后首刷（缓存未过期跳过），之后每整点 +1 秒强制刷新；手动请求随时插队；`history` 同一本地小时只留一条。


## 第17周变更（2026-12-22）：当前快照 Top10 事件过滤

- `hotNewsApi::snapshotTop(perPlatform=10)`：持锁拷贝 `cache`，每平台取 rank 1..perPlatform 的行 `{platform,rank,title}`。
- `eventManager::resolveTitles(titles)`：按 `aliasIndex` 把快照标题解析成事件 id（与 ingest 同归一化）。
- `eventsBuilder::buildTopList(10)`：快照 Top10 → 事件 id → buildCard，按快照 rank 排序，写入 `topRank` 并把 `rank` 设为快照排名；`buildList(withinDays)` 旧语义保持不变。`buildRelated` 的候选池限制在 Top10 内。
- `overviewBuilder::build` 新增 `activeTop10 = buildTopList(10).size()`；`active` 仍为 `eventManager.list(1).size()`（过滤前）。
- `main.cpp /api/events`：无参/`scope=top10` → buildTopList；`scope=all` → 全量（可带 withinDays）；显式 `withinDays=N` 走旧窗口。
- `eventAiService::schedule` 候选改为 `buildTopList(10)`，`AIEventTopN` 默认 60。`reportService` 重点事件改 Top10，summary 用 activeTop10 + 过滤前 active。
