# QA-factual · 流程图事实核验（独立 QA）

- 基线：仓库 `D:/src/repo/News-Analyzer`，HEAD=`394963c`，分支工作树仅有未跟踪的 `docs/flowcharts/`。
- 范围：6 份 `.drawio/.svg` 图面文案 + `_notes/*.md` 断言；逐项对照当前源码（不依赖旧 README/旧头注释）。只写本文件，未改图/notes/脚本，未 commit。
- 核验方式：全文抽取 6 张 SVG 的 text、逐个读 6 份 notes，并用 grep/sed 复核下列重点；随机抽样的所有常量、路由、文件路径均按源码确认。

## 结论摘要

- 00（代码结构）：目录、文件、依赖、dataPath 优先级与默认值、6 个提示词模板、服务器构建说明均与源码一致；无事实问题。
- 01（热榜归并）：主链全部成立（整点 +1s、首刷 1s 后 refresh(false)、202/409/429、6 平台、saveCache→hook→syncEvents→ingest、别名精确命中、2-gram Jaccard、0.90/0.60、灰区写日志后仍新建、kActiveDays=3、top10_pin、activeTop10）；仅边界/位置表述有小问题（F5/F7/F8）。
- 02（评论分析）：202/createJob/上传入队、单 worker、CSV 无条数/体积上限、全局去重 key、全重复 failed 文案、AICommentBatch=0、subq-savant-1.4-free、reasoning_effort=low、delta.content 计 streamChars、partialSummary→streamText、ticker 38/条+120/s、labels 唯一全覆盖→重试→耗尽降级、keywords≤6、keyFindings 代码≤8 vs 提示词 3–5、corpus JSONL、commentInsights.json、事件详情返回全部评论、unlocked 条件——均成立；仅一处超时文案不精确（F6）。
- 03（简报异步）：202+detached thread、buildData 字段、report_system/report_user、deepseek-v4.1-flash、AIReportMaxTokens=20000、AIReportTimeoutSec=300、retryOverride=1、ExpectedThinking=2600/ExpectedChars=3000、progress=8→95、streamTokens=(chars+1)/2、validateDocument 仅硬校验 sections≥4/title/text 非空（6 节与字数为提示词）、source=model/rules、reports.json≤200、取数异常 job failed、前端 600ms/deadline 660s、文案与徽标——均成立。
- 04（事件 AI）：Top10 候选、AIEventTopN=60、AIEventConcurrency=15、queue+inQueue+roundIds、find→titleAnalyzer→promptStore→aiClient::chat(stream=false)→validateInsight→source=model/generatedAt→eventInsights.json；失败 ruleFallback(source=rules、confidence=30、72/360 字节)；/api/ai/status；前端 3000ms 轮询与条件——均成立。
- 05（总体架构）：前端文件/路由、单进程静态托管+CORS+OPTIONS、后台线程与队列、模型与限额、Cloudflare（仅 README 有据）、无预警链路、无 202/12000 等旧数字——大体成立；但发现 2 个必须改的事实错误（F1/F2）和 2 个归组/路径问题（F3/F4）。

## 问题清单

### F1 · BLOCKER · 图05 B 列「POST 任务（202 + jobId）」以及 A 列「任务 202 + jobId」
- 位置：图05 B 列 POST 组标题及组内 `/api/hotnews/refresh`（`_src/system_architecture.py:281-285`）；A 列「任务 202 + jobId」（同文件 `:240`）。
- 证据：`server/src/main.cpp:274-283`：`POST /api/hotnews/refresh` 冷却返回 429、刷新中 409、成功返回 202 `{"status":"accepted","updatedAt":…}`，**不返回 jobId**。只有 `/api/reports/generate`（202 `{ok,jobId}`）与 `/api/analysis/comments`（202 `{jobId}`）返回 jobId。notes 05 §2.2/§2.3（`:20`）自己写的也是 `{status:"accepted",updatedAt}`。
- 建议改法：把 `/api/hotnews/refresh` 移出该组；组标题改「POST 任务（报告/评论返回 jobId；热榜返回 202 accepted）」；A 列改「报告/评论任务 202 + jobId」，热榜单独标「202 accepted / 409 / 429」。

### F2 · BLOCKER · 图05 C4「buildData：overview·eventsBuilder·keywords·sources·评论聚合」
- 位置：图05 C4 第 2 行（`_src/system_architecture.py:335`）；notes 05 §2.3（`_notes/05-system-architecture.notes.md:51`）同样把 `sources` 写成 buildData 简写。
- 证据：`server/src/ai/reportAnalyst.cpp:232-235` 的 `buildData(range, reportTitle, period, generatedAt, overview, events, keywords)` 只收 overview/events/keywords；随后读 hotNews 快照（`267-285`）、评论与洞察（`331-338`）、`commentCoverage`（`343-347`）。简报生成侧只调用三个 builder（`server/src/builder/reportService.cpp:202-204`），`sourcesBuilder` 全仓仅在 `server/src/main.cpp:261-263` 的 `/api/sources` 使用；buildData 中唯一的 `sources` 是 `topEvents[].sources` 事件卡字段（`reportAnalyst.cpp:318-319`），不是 sourcesBuilder。
- 建议改法：改为「buildData：overview·eventsBuilder·keywords·hotNews 快照·评论聚合」；若要保留 sources，须注明「topEvents[].sources 字段，非 sourcesBuilder」。notes 05 `:51` 同步修改。

### F3 · SHOULD · 图05 B 列「GET 查询（builder 同步）」与 C5「查询拼装 · builder（同步）」
- 位置：图05 B 列 GET 组把 `/api/reports`、`/api/hotnews`、`/api/ai/status` 与 builder 查询混在一起（`_src/system_architecture.py:269-279`）；C5 卡列 `reportService.list()`（同文件 `:345`）；notes 05 §4.7（`:74`）又称 reports 列表由 builder 拼装。
- 证据：`/api/reports` 走 `reportService::list()`（`server/src/main.cpp:259`），不是 builder；`/api/hotnews` 走 `hotNewsApi::status()`（`main.cpp:270-272`）；`/api/ai/status` 走 `eventAiService::progress()`（`main.cpp:285-287`）。真正的 builder 路由是 overview/events/events{id}/keywords/sources（`main.cpp:222-268`）。
- 建议改法：组标题改「GET 查询（builder / 服务状态）」或拆出「状态/归档」小组；C5 标题改「查询/状态拼装」，或把 `reportService.list()`、`hotNewsApi::status()`、`eventAiService::progress()` 标为状态服务；notes 05 `:74` 更正。

### F4 · SHOULD · 图01/02/03/04/05 多处把运行数据目录写成 `data/`（图05 D3 标题「data/ · 运行数据目录（dataPath）」）
- 位置：图05 D3 标题（`_src/system_architecture.py:384`）；图01 ⑤/⑪（`_src/hotnews_event_flow.py:86,135`）；图02 ⑬（`_src/comment_analysis.py:160`）与 ⑩ 的 `data/prompts/comment_*.md`；图03 C4（`_src/report_async.py:196,220`）；图04 缓存卡（`_src/event_ai.py:286,388`）与 3c 的 `data/prompts/event_ai_*.md`。notes 05 §4.8（`:76`）已承认此简写。
- 证据：运行期默认目录不在仓库：`server/src/core/base.cpp:85-88,147-161`（优先 `NEWS_ANALYZER_DATA_DIR`→`PLUGFOUNDRY_DATA_DIR`→Windows `%LOCALAPPDATA%\PlugFoundry` / POSIX `$HOME/.PlugFoundry`）；`README.md:87` 同口径。实际运行路径均为 `dataPath/…`：`server/src/api/hot_news.cpp:160-163`、`server/src/builder/reportService.cpp:52-54`、`server/src/ai/eventAi.cpp:73-77`、`server/src/api/file.cpp:24-31`；提示词也读 `<dataPath>/prompts/`（`server/src/ai/promptStore.cpp:28`）。仓库 `data/` 只有默认模板 `data/prompts/`。图00 已正确标注。
- 建议改法：图面统一用 `dataPath/`，或在各图首次出现处加脚注「`data/` 为部署时的 dataPath；默认 `%LOCALAPPDATA%\PlugFoundry` / `$HOME/.PlugFoundry`，可用 `NEWS_ANALYZER_DATA_DIR` 重定向」；图05 D3 标题建议直接写 `dataPath/`。

### F5 · SHOULD · 图01 ⑨「只比 lastSeen 3 天内事件：kActiveDays = 3」/规则卡「仅比 3 天内活跃事件」
- 位置：图01 ⑨（`_src/hotnews_event_flow.py:109-110`）与右下规则卡。notes 01 §2.5 第 3 条（`_notes/01-hotnews-event-flow.notes.md:58`）已正确写明边界。
- 证据：`server/src/event/eventManager.cpp:183-186` 的跳过条件为 `last>0 && difftime(now,last)>kActiveDays*86400`，即 **lastSeen 为空/不可解析（last<=0）的事件不会被跳过，仍参与相似度比较**；不是严格的「只比 3 天内事件」。
- 建议改法：节点⑨改「lastSeen 可解析且超过 3 天才跳过；空/不可解析仍参与比较」；规则卡同步加半句。

### F6 · SHOULD · 图02 ⑫「≤8 次重试；超 3600s 或单次 600s → 耗尽降级」
- 位置：图02 ⑫（`_src/comment_analysis.py:141`）。notes 02 §2.5（`_notes/02-comment-analysis-flow.notes.md:39`）明确写了单次 timeout 与重试循环，图面把两者压成了「单次 600s → 耗尽降级」。
- 证据：`server/src/ai/commentAnalyst.cpp:216-220` 每次尝试超时取 `min(600, remaining)`；`272-279` 在 `attempt<=retry` 且预算未耗尽时回滚并 `sleepRetry` 重试。一次 600s 超时并不会直接降级，只有重试/3600s 预算耗尽且仍无有效 labels 时才 `out.ok=false; source=rules`（`:282-288`）。
- 建议改法：改为「单次 600s、总预算 3600s；失败重试 ≤8 次（AIRetry=8），重试或预算耗尽后才降级规则版」。

### F7 · COSMETIC · 图01 ⑫ 路由语义简化「scope=all → buildList(0) 全量 / 显式 withinDays=N → buildList(N)」
- 位置：图01 ⑫（`_src/hotnews_event_flow.py:141`）。notes 01 §2（`:47`）已正确写出条件优先级。
- 证据：`server/src/main.cpp:239-244`：`scope=all` 时传 `buildList(hasWithin ? withinDays : 0)`（all+withinDays 仍按窗口）；`scope=top10` 任何时候都 `buildTopList(10)`（即使带 withinDays）。
- 建议改法：加脚注「scope=all 时 withinDays 仍生效；scope=top10 忽略 withinDays」。

### F8 · COSMETIC · 图01 ⑦「content 压成 ≤160 字摘要」挂在 syncEventsFromHotNews 节点
- 位置：图01 ⑦（`_src/hotnews_event_flow.py:97`）。notes 01 §2.5（`:27`）已把 `summarizeContent` 归到 ingest。
- 证据：`server/src/main.cpp:142` 把 `content` 原样传给 `manager.ingest(...)`；折叠空白并按 UTF-8 字符截断 160 的是 `eventManager.cpp:164`（`summarizeContent`，`kSummaryMaxChars` 见 `:22`、实现 `:40-86`）。
- 建议改法：把该短语移到 ⑧ `eventManager::ingest()` 节点（或加脚注），⑦ 只保留「空 title 跳过 / 字符串字段取值 / 调用 ingest」。

## 未发现问题的抽查点（供 lead 复核）

- 00：`frontend/` 实际文件、`server/src` 24 个源文件/`server/include` 27 个头文件、`data/prompts/` README+6 模板、`deploy/`（windows/linux/baota）、`demo/comments/` 5 个采集目录、`tools/` 2 个脚本、根 `README.md/LICENSE/.github/workflows/build.yml`、`server/build_number.txt` 均存在；CMake GLOB_RECURSE + 单可执行目标（`server/CMakeLists.txt:396-410`）、`configure_file` 到 `generated/version.h`（`:325-329`）、vcpkg 三依赖一致。
- 01：`hot_news.cpp:65-75` `3600-elapsed+1`；`:369-410` 首刷 1s 后 `refresh(false)`，后整点 +1s `refresh(true)`；`main.cpp:274-283` 429/409/202；`hot_news.cpp:181-184` + `hot_news.h:111-119` 6 平台；`main.cpp:181-184` hook 顺序；`titleMatcher.cpp:76-101` normalize/bigram Jaccard；`titleMatcher.h:16-17` 0.90/0.60；`eventManager.cpp:201-214` 灰区无 return；`eventManager.cpp:21,183-185` 3 天；`eventsBuilder.cpp:134-147` top10_pin 优先；`overviewBuilder.cpp:214` activeTop10。
- 02：`main.cpp:308-319` 202；`analysisManager.cpp:125-157` 上传/入队；`:238-243` `parse(bytes,INT_MAX)`；`:260-290` dedupe key/全重复文案；`defaultConfig.cpp:18-26` 与 `commentAnalyst.cpp:159-182` 模型/批量/reasoning_effort；`aiClient.cpp:394-400` delta.content；`commentAnalyst.cpp:216-281` 流式/回滚/重试；`:244-267` labels 覆盖校验；`:294-315` keywords/keyFindings 上限；`data/prompts/comment_system.md` 3–6/3–5；`file.cpp:93-138` corpus；`analysisManager.cpp:427-443,485-503` commentInsights；`eventsBuilder.cpp:336-352` 全部评论；`app.js:1308-1310` unlocked。
- 03：`reportService.cpp:333-451` startGenerate/detach；`:198-210` 取数三调用；`reportAnalyst.cpp:232-349` buildData；`:478-541` analyze/chatStream；`:391-458` validateDocument；`defaultConfig.cpp:28-32`；`reportService.cpp:363-389` 进度公式；`:323-324` ≤200；`api.js:135-162` 600ms/660000ms；`app.js:2160-2189` 文案/toast；`app.js:1941` 徽标。
- 04：`eventAi.cpp:262-294` schedule；`:214-249` 并发；`:303-340` requestInsight/chat/validate/fallback；`:343-371` progress；`:384-406` save；`main.cpp:285-287` status 路由；`app.js:286-333` 3000ms 与条件；`defaultConfig.cpp:9,12-17`；`main.cpp:180-187` 启动/hook 触发。
- 05：模型默认值 `AIModel=deepseek-v4.1-flash`、`AICommentModel=subq-savant-1.4-free`、`AIReportMaxTokens=20000`、`AICommentMaxTokens=120000`、`AIRetry=8`、`AITimeoutSec=60`、`AIReportTimeoutSec=300`、`AIReportExpectedChars=3000`、`AIReportExpectedThinkingTokens=2600` 全部与 `defaultConfig.cpp:8-32` 一致；检索 `server/src server/include frontend/assets/js` 无预警/alert 链路；6 张 SVG 未见 12000/旧 200 条上限等旧数字（03 notes 中 12000 仅作为「旧注释过时值」说明）。

## Overall verdict（初检，已被下方复验取代）

**初检需修（FAIL on facts，需修正 2 个 BLOCKER + 4 个 SHOULD 后复验）**。6 张图中 00/01/02/03/04 主流程事实可信；图 05 的 API 分组、buildData 数据来源存在明确与源码相反之处，另有 data/ 路径与 01/02 边界的表述建议同步修订。修正上述 F1–F6 后（F7/F8 可选），其余 notes 与图面可判 PASS。

## 复验（第二轮，2026-12-31）

- 复验方法：重抽 05/01/02/03/04 SVG 与 drawio 文案；用脚本扫描所有 SVG/drawio 的旧措辞（`buildData…sources`、`只比 lastSeen 3 天内`、`超 3600s 或单次 600s`、`data/hotnews.json`、`data/events.json`、`data/reports.json`、`data/corpus/`、`data/ai/eventInsights.json`、`data/prompts/...`、`data/ · 运行数据目录`、`任务 202 + jobId`），均未命中（唯一的 `POST 任务（202 + jobId）` 是修正后组标题，组内已仅含 reports/generate 与 analysis/comments）。各产物 SVG/drawio/PNG mtime 已更新；notes 05 §2.2–§4 等新增 QA 修订记录并同步纠正。
- F1 ✅ 已修复：05 B 列 POST 组仅 `/api/reports/generate`、`/api/analysis/comments`；热榜刷新独立为「POST 热榜刷新 202 accepted」；A 列拆成「报告/评论 → 202 jobId」「热榜刷新 → 202 accepted」（`_src/system_architecture.py:240,285-297,640-659`；`main.cpp:274-283` 支持）。
- F2 ✅ 已修复：05 C4 现为「buildData：overview·eventsBuilder·keywords·热榜快照·评论聚合」，C5 改为「查询与状态输出（同步读缓存）」并将 builder 与 `reportService.list()`/`hotNewsApi.status()`/`eventAiService.progress()` 分列（`_src/system_architecture.py:339,346-352`）；notes 05 §2.3/§4.7 同步改为「sourcesBuilder 不在简报链路」，与 `reportAnalyst.cpp:232-235`、`reportService.cpp:202-204` 一致。
- F3 ✅ 已修复：05 B 列拆为「GET 查询（builder 同步）」（只含 overview/events/events{id}/sources/keywords）与「GET 归档 / 服务状态」（reports/hotnews/ai/status）；C5 标题与三行分别对应 builder、状态/归档、进度；notes 05 §3.6/§4.7 已更新。新增文案逐项对 `main.cpp:222-268,259,270-272,285-287` 无新的归组错误。
- F4 ✅ 已修复：05 D3 标题「dataPath/ · 运行数据目录」且脚注写默认仓库外路径与 `NEWS_ANALYZER_DATA_DIR`/`PLUGFOUNDRY_DATA_DIR`；01⑤/⑪/⑬/查询脚注、02 A3/C1/W1/W2/W3/D2x、03 B2/C4/归档小面板、04 3c/缓存卡均改为 `dataPath/`；02/03/04/05 新增默认目录脚注。00 的 dataPath/ 与默认值说明保持正确。
- F5 ✅ 已修复：01 ⑨ 现写「lastSeen 可解析且 >3 天 → 跳过；其余参与」，规则卡改为「跳过条件见 ⑨」（`_src/hotnews_event_flow.py:110`；`eventManager.cpp:183-186` 支持）。
- F6 ✅ 已修复：02 ⑫ 现为「单次 600s、总预算 3600s；失败重试 ≤8 次」+「重试 / 预算耗尽仍无有效 labels → 降级规则版」；C3→RuleBox 边标签「重试/预算耗尽才降级」（`_src/comment_analysis.py:140-142,228`；`commentAnalyst.cpp:216-220,272-288` 支持）。
- F7 ✅ 已修复：01 ⑫ 下方加脚注「scope=all 时 withinDays 仍生效；scope=top10 忽略 withinDays（main.cpp:237-244）」（`_src/hotnews_event_flow.py:214`）；图中仍保留原两行简写，脚注已消除歧义，可接受。
- F8 ✅ 已修复：01 ⑦ 改为「空 title 跳过；字符串字段交给 ingest()」；⑧ 新增「summarizeContent(content) → ≤160 字摘要」（`_src/hotnews_event_flow.py:97-101`），与 `main.cpp:142`、`eventManager.cpp:164` 一致。
- F9（新发现，COSMETIC，不影响 PASS）· 图 04 页脚路径脚注：「默认在仓库外：Windows 为 %LOCALAPPDATA%，Linux 为 ~」省略了应用子目录；实际默认是 `%LOCALAPPDATA%\PlugFoundry` / `$HOME/.PlugFoundry`（`base.cpp:22-28,85-88`；00/02/03/05 图与 04 notes 均写全）。建议改为「Windows 为 %LOCALAPPDATA%/PlugFoundry，Linux 为 ~/.PlugFoundry」。
- 新错误抽查：05 新增「GET 归档 / 服务状态」「POST 热榜刷新 202 accepted」与「查询与状态输出」均与 `main.cpp` 路由及 `reportService.list`/`hotNewsApi.status`/`eventAiService.progress` 实现一致；01/02/03/04 修改节点未引入新常量、路径或行为断言；旧数字/预警链路仍不存在。未发现新的 BLOCKER/SHOULD。

## Overall verdict（最终）

**PASS（复验通过）**。F1–F8 全部关闭；仅余 F9 一条 COSMETIC（图 04 脚注默认目录省略子目录），不影响事实正确性。00–05 图面与 notes 在 HEAD 394963c 下可判 PASS。
