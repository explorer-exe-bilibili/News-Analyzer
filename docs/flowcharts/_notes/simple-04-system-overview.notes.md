# 简版 04 · 系统总体架构（PPT 简版一页）— 事实与验证记录

- 交付：`docs/flowcharts/simple/04-system-overview-simple.drawio`、`.svg`、`.png`（均 1600×900）；生成脚本 `docs/flowcharts/_src/system_architecture_simple.py`。
- 基线：仓库 `D:\src\repo\News-Analyzer`，`HEAD=394963c`（2026-12-31）。仅新增/修改本简版前缀、其脚本与本 notes；详细版 `docs/flowcharts/05-system-architecture.*`、详细版 notes、其它图/代码/数据均未改动，未 commit/push。
- 版式：PPT 一页总览。5 个大块（用户浏览器 → HTTP API → 后台任务与服务 → 数据文件 / 外部模型与热榜），其中「后台任务与服务」大卡含 4 条后台任务（热榜采集、评论分析、AI 舆情简报、事件 AI 研判）；4 个小 chip（整点 + 手动、单 worker、异步 job、评论模型 subq-savant-1.4-free（4M））；4 条实线流程箭头（HTTPS、调用、读写、调用）；底部深色「一页记忆点」条 + 统一页眉/胶囊/页脚。正文 16.5–17px、卡片标题 24–26px、行标题 19px、chip 12.5–13px、最小字号 12px。
- 编号说明：本简版的文件名前缀为 `04`（按 lead 指派的 simple 套件编号），内容对应详细版图 05（`05-system-architecture`）；页脚因此写「图 04 简版 · 04 / 06」，中间写「详细版见图 05」。

## 图面内容与依据

| 图面块 | 简版文案 | 依据（文件:函数/行号） |
| --- | --- | --- |
| 浏览器（blue） | 用户浏览器 / frontend/ 静态资源；查看总览、事件与简报；上传评论、触发生成 | 静态资源与加载：`frontend/index.html:160-163`（config→api→charts→app）；hash 路由与页面：`app.js:494-505`（dashboard/events/event/reports/sources/import）、`app.js:568-582`；同域请求：`config.js:6-7` `API_BASE:""`；上传评论：`app.js:2661-2666`；生成简报：`app.js:2184`；手动刷新：`app.js:1110`；页面不持有 AI key：`server/src/ai/aiClient.cpp:47,151-159`、`README.md:88` |
| 接入与 API（teal） | HTTP API / httplib · :8080 · 单进程；同域托管前端与 /api/*；查询同步 · 后台任务异步 | `server/src/main.cpp:195-220`（httplib::Server、CORS、OPTIONS、`set_mount_point("/", frontend)`）；`main.cpp:337-343`（`listen("0.0.0.0", port)`）；`defaultConfig.cpp:4` `serverPort=8080`；`README.md:8,85-86`；查询路由同步调 builder `main.cpp:222-268`；异步受理：`POST /api/reports/generate` 202+jobId `main.cpp:289-301`，`POST /api/analysis/comments` 202+jobId `main.cpp:308-319`，`POST /api/hotnews/refresh` 202 accepted（无 jobId）`main.cpp:274-283`；job 轮询路由 `main.cpp:302-307,321-326`。**图中为简版不列任何具体路由、状态码与字段**。 |
| 后台任务 1 · 热榜采集（teal 行） | 刷新 6 平台热榜，归并成事件；chip「整点 + 手动」 | `hot_news.h:22-24,84-85`（后台线程：启动 1s 首刷、之后每小时整点强制刷新；HTTP 只读内存快照）；`hot_news.cpp:369-410` `startWorker()`；`:285-367` `refresh()`；手动刷新 `main.cpp:274-283`（冷却 `hotNewsManualCooldownSec=60`，`defaultConfig.cpp:43`；`hot_news.cpp:511-517` `requestRefresh()` 只置异步标志）；6 平台默认 `defaultConfig.cpp:35-38`；`RefreshHook` 注入 `main.cpp:181-184` → `syncEventsFromHotNews()` `main.cpp:116-149` → `eventManager::ingest()` `eventManager.cpp:157-215`（阈值 0.90/0.60 与灰区细节已省略，见详细版 notes 与图 01） |
| 后台任务 2 · 评论分析（teal 行） | 4M 全量评论 → 洞察；chip「单 worker」 | 单 worker 队列：`analysisManager.h:16-22,28-32`、`analysisManager.cpp:173-185`；上传/建 job：`analysisManager.cpp:125-157`（先写 `uploads/<jobId>.csv` 再入队）；CSV 全量解析无 200 条上限：`:239-243`（`csvParser::parse(bytes, INT_MAX)`）；`AICommentBatch=0` 全量一次送与 `AICommentModel=subq-savant-1.4-free`（4M 上下文）：`defaultConfig.cpp:19-26`；`commentAnalyst.cpp:160-161`（batchSize=total）；labels 唯一全覆盖校验否则重试：`commentAnalyst.cpp:246-266`（默认 `AIRetry=8`）；失败规则洞察：`analysisManager.cpp:400-408`；语料与洞察写入：`:422-443`。图面只留「4M 全量评论 → 洞察」与「单 worker」chip。 |
| 后台任务 3 · AI 舆情简报（gold 行） | 异步生成，失败回退模板；chip「异步 job」 | `reportService.cpp:333-451` `startGenerate()` 建 job 后 `std::thread(...).detach()` 在后台生成、HTTP 立即 202；取数 `reportService.cpp:202-204`（overview/eventsBuilder/keywords）+ `reportAnalyst.cpp:232-235` `buildData` 内读热榜/评论；流式模型 `deepseek-v4.1-flash`（`defaultConfig.cpp:9`）、`AIReportMaxTokens=20000`（`:30`、`reportAnalyst.cpp:484`）、最多 2 次尝试（`reportAnalyst.cpp:499`）；AI 失败/禁用/校验失败回退模板 `source=rules` 并归档 `reports.json`：`reportService.h:31-32`、`reportService.cpp:409-433`；前端 600ms 轮询：`api.js:158` |
| 后台任务 4 · 事件 AI 研判（gold 行） | 15 个 worker 并发研判 | `eventAi.cpp:216-249` 按 `AIEventConcurrency` 创建 workers（默认 15，`defaultConfig.cpp:17`，clamp 1~32）；`schedule()` `eventAi.cpp:262-294`（hook/启动触发，`main.cpp:180-187`）；模型 `AIModel=deepseek-v4.1-flash`（`defaultConfig.cpp:9`）；失败写规则版 `source=rules` 并在下轮重试：`eventAi.cpp:337`；存储 `dataPath/ai/eventInsights.json`：`eventAi.h:22-28`、`eventAi.cpp:75-77` |
| 数据文件（storage 灰虚线） | 数据文件 · dataPath/；运行数据目录（仓库外，可重定向）；热榜快照 · 事件库 · 评论语料；洞察 · 简报归档 · AI 研判缓存 | `dataPath` 解析：`server/src/core/base.cpp:147-158`（优先 `NEWS_ANALYZER_DATA_DIR`，其次 `PLUGFOUNDRY_DATA_DIR`，否则 Windows `%LOCALAPPDATA%\PlugFoundry` / POSIX `$HOME/.PlugFoundry`，`base.cpp:85-88`）；`README.md:87`；文件对应：`hotnews.json`（`hot_news.cpp:160-163`）、`events.json`（`eventManager.cpp:132`）、`corpus/<eventId>/<platform>.jsonl`（`file.h:15-16`、`file.cpp:28`）、`uploads/<jobId>.csv`（`analysisManager.cpp:122`）、`commentInsights.json`（`analysisManager.cpp:66-67`）、`reports.json`（`reportService.cpp:53`）、`ai/eventInsights.json`（`eventAi.cpp:75-77`）、`prompts/*.md`（`promptStore.cpp:28`）、`config.json`（`main.cpp:163`）、`logs/log.txt`（`main.cpp:94-100`）。**简版只保留三类聚合文案，不列文件名/环境变量长名**。 |
| 外部模型 / 热榜（violet） | 热榜：news.orz.ai（6 平台）；模型：deepseek-v4.1-flash；chip「评论模型 subq-savant-1.4-free（4M）」 | 热榜默认 `hotNewsBaseUrl=https://news.orz.ai`、`hotNewsPath=/api/v1/dailynews/`、6 平台码：`defaultConfig.cpp:35-38`；OpenCode OpenAI 兼容默认 `AIBaseUrl=https://opencode.ai/inference/go/openai/v1`（`:8`）、`AIModel=deepseek-v4.1-flash`（`:9`）、`AIKeyEnv=OPENCODE_API_KEY`（`:11`，key 只读环境变量，`aiClient.cpp:47,151-159`）；`AICommentModel=subq-savant-1.4-free`（`:19`）与 4M/全量一次送（`:21`、`commentAnalyst.cpp:160-161`）；`/chat/completions` 拼接与 Bearer 头：`aiClient.cpp:51-67,185-211`（非流式）、`:304-346`（流式 SSE） |

### 底部深色条（一页记忆点）
- 标题「查询同步 · 任务异步 · 失败可降级」：查询路由同步调 builder（`main.cpp:222-268`）；热榜 worker、评论单 worker、简报 detached job、事件 AI 15 worker 均在后台线程/队列（依据见上表）；降级路径：事件规则版（`eventAi.cpp:337`）、评论 `ruleInsight()`（`analysisManager.cpp:400-408`）、简报模板 `source=rules`（`reportService.h:31-32`）；`README.md:88` 亦说明 key 缺失时自动降级。
- 副文案「同域单进程；模型不可用时，研判与简报回退规则或模板。」：单进程同域 `README.md:8,85`、`main.cpp:213-220`；回退同上。右侧面包屑「浏览器 → API → 后台任务 → 数据 / 外部」对应四列阅读顺序。

## 简版取舍（相对详细版 05）
1. **只留 5 个大块 + 4 条后台任务行**：浏览器、HTTP API、后台任务与服务、数据文件、外部模型/热榜。浏览器/API/数据/外部四块各 2 行正文；后台任务 4 行各 1 行正文；无清单、无长函数名、无长配置、无公式。
2. **只保留 4 个小 chip**：「整点 + 手动」（热榜）、「单 worker」（评论）、「异步 job」（简报）、「评论模型 subq-savant-1.4-free（4M）」（外部卡）。4 条后台任务全部以行卡片呈现在同一张大卡内。
3. **省略内容（详细版 05 保留）**：Cloudflare Tunnel / 线上域名（仅 README.md:7 有据，简版不写）、全部具体 API 路由与 HTTP 状态码（202/409/429、jobId 等）、合并阈值 0.90/0.60、builder 路由与服务状态的细分、所有文件名的逐项清单、AI 参数（超时/重试/token 上限）与 labels 校验、评论 200 上限、预警说明（无预警本身未变，仅底注未重复）、dataPath 环境变量名。
4. **文字口径**：浏览器「查看总览、事件与简报」对应 hash 路由的 dashboard/events/reports 页面；「上传评论、触发生成」对应上传评论 CSV、生成简报与刷新热榜入口，均为功能概括而非路由名。API「同域托管前端与 /api/*」只写通配前缀，不列路由。评论任务「4M 全量评论 → 洞察」中 4M 指评论模型 4M 上下文与 `AICommentBatch=0` 全量一次送；事件 AI 行「15 个 worker 并发研判」即 `AIEventConcurrency=15`。数据文件仅用「热榜快照 · 事件库 · 评论语料」「洞察 · 简报归档 · AI 研判缓存」三类聚合，不写 data/（见详细版 QA F4 的 dataPath 口径）。
5. **箭头为阅读流，不是严格调用图**：浏览器→API「HTTPS」、API→后台任务「调用」、后台任务→数据文件「读写」、后台任务→外部「调用」；均为实线（PPT 简版不引入虚线语义），数据卡用灰虚线边框表示存储。图中不表达同步/异步箭头的精确分工，而由 API 卡正文「查询同步 · 后台任务异步」与底部条表达。
6. **页脚编号**：文件前缀 04 是 simple 套件编号，详细版对应图 05；页脚写「图 04 简版 · 04 / 06」，页脚中间写「系统总体架构 · 简版一页（详细版见图 05）」，避免与详细版图号混淆。
7. **字体**：页眉 eyebrow 12.5、标题 38、说明 15.5；卡片小标签 12.5、卡片标题 24–26、卡片副标题 14.5；行标题 19、行正文 16.5、chip 12.5–13；箭头标签 12.5（HTTPS）与 13.5（调用/读写）；底条标题 19、底条次行 14.5；页脚 12。全部 ≥ 12px（规范 ≥ 11px）。

## 验证记录（2026-12-31）

- 生成命令（仓库根目录，使用带 lxml/Pillow 的解释器）：`C:/Users/explorer/.dsh/dsh-runtimes/dsh-primary-runtime/dependencies/python/python.exe -X utf8 docs/flowcharts/_src/system_architecture_simple.py`；脚本默认生成 SVG/drawio 后调用 Edge headless 截图并裁剪为 1600×900 PNG（`--no-png` 可跳过）。最终运行退出码 0，`width_overflows=[]`、`overflow_count=0`。
- 文件：SVG 23,333 bytes；drawio 38,787 bytes；PNG 145,818 bytes；脚本 28,489 bytes。
- SVG（lxml 独立复核）：`width=1600 height=900 viewBox="0 0 1600 900"`；元素 `rect 24 / path 7 / text 50 / tspan 70 / marker 3`；`<image>`=0、`foreignObject`=0、`<script>`=0；无 `data:image`/`base64`/`href=` 位图引用；3 个 marker 引用全部可解析（missing=[]）；字号最小 12.0px、最大 38.0px；所有文本/边/形状在画布内（`text_out_of_canvas=[]`、`edge_out_of_canvas=[]`、`shape_out_of_canvas=[]`）；中文字体 `Microsoft YaHei, Segoe UI, sans-serif`，等宽 `Consolas, 'Cascadia Code', monospace`。
- drawio（lxml 独立复核）：根 `mxfile`，1 个 `diagram`/`mxGraphModel`（1600×900）；`mxCell` 79 = 根 0/1 2 个 + shape 23 个 + text 50 个 + edge 4 个；`drawio_duplicate_ids=[]`；4 条 edge 的 source/target 均存在（`drawio_dangling_edges=[]`）；所有 vertex 有 `mxGeometry`（`drawio_missing_geometry=[]`）。形状（卡片/行/规则线/chip/胶囊/底条）、文字（标题/正文/标签/页脚）与连线各自独立 mxCell，可编辑。
- PNG：Edge headless（`--headless=new --disable-gpu --hide-scrollbars --no-first-run --disable-extensions --force-device-scale-factor=1 --window-size=1600,1000 --screenshot=... file:///...svg`）`rc=0`；1600×1000 截图由脚本裁剪为 1600×900；Pillow 复核 `(1600, 900) RGB`，145,818 bytes。
- `read_image` 目检：中文渲染正常（无豆腐块/乱码）；标题、说明、右上胶囊、5 个大卡片、4 条任务行、4 个 chip、4 条箭头（HTTPS / 调用 / 读写 / 调用）、底部深色条与页脚均完整可读；无重叠、无裁切、无越界；正文 16.5–17px 可读性符合 PPT 一页；箭头方向为浏览器→API→后台任务→数据/外部；未出现路由清单、长函数名、长配置或旧 `data/` 运行目录字样。
- 独立文本核对：SVG 文本包含「系统总体架构：一页看懂」「用户浏览器」「HTTP API」「后台任务与服务」「热榜采集」「评论分析」「AI 舆情简报」「事件 AI 研判」「数据文件 · dataPath/」「外部模型 / 热榜」「评论模型」「subq-savant-1.4-free」「整点 + 手动」「单 worker」「异步 job」「deepseek-v4.1-flash」「news.orz.ai」；详细版 05 及其 notes 未改动（git status 仅显示新增未跟踪文件）。
- 迭代记录：首版仅 1 条告警（箭头标签 HTTPS 47.0px > 46.0px），把该标签字号从 13.5 调为 12.5px 后归零；未出现其它宽度/越界告警。

## 已知不足
- `.drawio` 未在 diagrams.net/桌面端实际打开目检，仅做 lxml 结构/引用/几何校验；其内联 HTML 字体（Microsoft YaHei / Consolas）在缺字体机器上可能与 PNG 略有差异，SVG/PNG 为视觉基准。
- 简版有意省略大量事实细节（见上「取舍」3），完整链路/参数/边界条件以 `05-system-architecture` 详细版与其 notes 为准；简版不应用作接口契约或调用图。
- 未启动真实服务做运行验证；本次为源码静态核对（基线 HEAD 394963c）+ 矢量图渲染/结构验证。
