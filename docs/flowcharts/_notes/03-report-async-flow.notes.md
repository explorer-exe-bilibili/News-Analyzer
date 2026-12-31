# 03 · AI 舆情简报：异步 job → 流式进度 → 归档 / 回退 — 事实与验证记录

- 图号：图 03 · 03 / 06；标题「AI 舆情简报：异步 job → 流式进度 → 归档 / 回退」。
- 对应文件：docs/flowcharts/03-report-async-flow.drawio、docs/flowcharts/03-report-async-flow.svg、docs/flowcharts/03-report-async-flow.png（1600×900 预览，与 SVG 画布一致）；生成脚本 docs/flowcharts/_src/report_async.py。
- 核对基线：仓库 D:/src/repo/News-Analyzer，HEAD 394963c（git rev-parse --short HEAD）；仅读源码与提示词文件，未改代码/数据/其他文档，未 commit/push。
- QA F4 修订：运行目录统一写 dataPath/ 并新增统一脚注（§2.10）；PNG 调整为 1600×900。

## 1. 图面结构

四段横向泳道 + 顶部标题/右上胶囊 + 底部页脚；共 19 个主节点（A1–A4、B1–B6、C1/C2/C3/C4/C6 + 菱形 D1、P1–P3）与 17 条连线。

1. **① 发起排队**（淡蓝）：A1 前端点击 → A2 POST /api/reports/generate → A3 reportService::startGenerate() 建 job 并 detach 后台线程 → A4 线程内 generate() 取数。A3→A4 为虚线（异步后台线程），A4→B1 为实线（线程内继续执行）。
2. **② 组装生成**（淡青）：B1 reportAnalyst::buildData() 组装全量数据包 → B2 analyze() 读外置提示词并调 aiClient::chatStream() → B3 SSE 正文/思考双回调 → B4 写 job 快照；B4 下方箭头指向 B5 进度公式卡；B6 为「chatStream 内重试与复位」注释卡（虚线边框）。
3. **③ 校验归档**（淡绿）：C1 parseAndValidate()/validateDocument() → 菱形 D1「校验通过？」分两路：是 → C3 source="model"；否 → C2 回退模板 source="rules"；两路汇合到 C4 归档并完成（done 100）。左下角红卡 C6 为「仅取数等异常 → job failed」独立异常分支，不经过校验，因此不画入边。
4. **④ 前端轮询**（淡蓝）：P1 每 600ms GET /api/reports/jobs/{id} → P2 流式展示文案 → P3 完成 toast / 归档页徽标。C4→P3 为绿色虚线，表示 job done 后前端取 report。

连线约定：实线 = 同步调用 / 流式回调；虚线 = 异步（A3→A4 后台线程、C4→P3 轮询取结果）或注释卡边框。

## 2. 关键步骤与源码依据

行号基于 HEAD 394963c 当前源码；旧头文件注释的过时值见 §3。

### 2.1 前端发起与 HTTP 入口

| 图面 | 核对事实 | 依据 |
| --- | --- | --- |
| A1 前端点击「生成舆情简报」 | 弹窗选择 24h / 7d / 30d；点「开始生成」调用 runGeneration(modal, close, range) | frontend/assets/js/app.js openGenerateModal() 2107-2136；runGeneration() 2138-2202（范围 2112-2114，点击 2130-2133） |
| A1 API.generateReport(range) | generateReport(range="24h", onProgress) 先 POST 再轮询；总 deadline = Date.now()+660000 | frontend/assets/js/api.js 135-162（deadline 138，POST 139） |
| A2 main.cpp:289 路由 | svr.Post("/api/reports/generate", ...)；空 body 或合法 JSON 对象可通过，非法 JSON/非对象直接 400 | server/src/main.cpp 289-295；调用 startGenerate 298-300 |
| A2 成功 202 {ok:true, jobId}；失败 400 | 返回 {ok:true, jobId} 且 HTTP 202；非 ok → 400 {message} | server/src/main.cpp 298-300；server/include/builder/reportService.h 18-23 契约注释 |
| A3 校验 range | parseRange()：缺省 24h，只接受 24h/7d/30d，否则 error | server/src/builder/reportService.cpp parseRange() 84-95；startGenerate() 333-336 |
| A3 建 job | jobId = "rjob_"+YYYYMMDD+"_"+3 位序号；status="queued"、progress=0、stage="排队中" | reportService.cpp 338-350（jobId 342，字段 343-349） |
| A3 detach 后立即返回 | 创建 std::thread(...).detach() 后返回 ok；status==ok 后 202 | reportService.cpp 351-435、451-452；main.cpp 300 |
| A3 线程启动失败 → 400 | 捕获 std::thread 异常：job 置 failed、stage「生成失败」、message，清空 jobId 并返回 error；main.cpp 对非 ok 一律 400 | reportService.cpp 437-449；main.cpp 299 |
| A4 后台线程 generate(...) | 线程内 generate(request, report, genError, notify, onContentProgress, onReasoningProgress) | reportService.cpp 392-401 |
| A4 取数三件套 | overviewBuilder::build(range)、eventsBuilder::buildTopList(10)、keywordsBuilder::build(range)；catch 后 error="取数失败: "+what 并返回 error | reportService.cpp 198-210（三调用 202-204，catch 206-208） |
| C6 取数异常 → job failed | 后台线程收到非 ok：status="failed"、stage="生成失败"、message=genError（缺省「简报生成失败」）；不归档 | reportService.cpp 395-401、422-426、432-434 |

### 2.2 buildData 全量数据包（B1）

reportAnalyst::buildData(range, reportTitle, period, generatedAt, overview, events, keywords) 位于 server/src/ai/reportAnalyst.cpp 232-349：

- meta：generatedAt / range / period / reportTitle / snapshotAt=hot.getUpdatedAt()（237-240）。
- overview：只取快照指标 volume / active / activeTop10 / positive / neutral / negative / health / healthLabel（242-250）。
- trends：分别对 24h / 7d / 30d 调 overviewBuilder::build(trendRange)，只取返回中的 trend 对象；单窗口异常只 warn、不中断（252-265）。
- platforms / hotList：遍历 api::hotNewsApi::Platforms::all（六平台）的 hot.getData(code)；hotList 只收 title 非空行 {platform,rank,title}；platforms 为每平台有效条数（267-285）。
- keywords：当前 range 关键词前 30，仅 {word,weight}（287-295）。
- topEvents：当前 Top10 事件卡逐条组装 id/topRank/rank/title/category/keywords/sources/firstSeen/lastSeen/summary/rankHistory/ai（297-342）；eventManager::find(eventId,raw) 命中则用 raw 补 firstSeen/lastSeen/summary/rankHistory，否则空对象兜底（306-329）。
- commentData：仅当 files->loadComments(eventId) 返回非空数组时附在事件项上，值为 buildCommentData(comments, analysisManager::getCommentInsight(eventId))，并累计 eventsWithComments/totalComments（331-338）。
- 顶层 commentCoverage：{eventsWithComments,totalComments,eventsTotal}（343-347）。
- buildCommentData()（154-230）产出 sampleCount/platforms/sentiment/stance/labelCoverage/insight/representativeComments；情绪按全部评论 score ±0.30 的规则口径统计，代表评论按 likes 降序最多 8 条、text 截断 200 字符（197-228）。图中 B1 概括为「情感 / 立场 / 代表评论」，未展开全部子字段。

图中 B1 的「trends（24h·7d·30d）」对应三套趋势窗口；「keywords top30」仅指关键词；「commentCoverage（事件数 / 评论总数）」对应 eventsWithComments/totalComments/eventsTotal。

### 2.3 analyze：提示词、模型与流式调用（B2）

reportAnalyst::analyze() 位于 reportAnalyst.cpp 478-541：

- 入口 enabled()：configBool("AIReportEnabled",true) && aiClient::getInstance().enabled()（150-152）；未启用返回 false、error「AI 简报未启用」（483）。
- 最大输出：AIReportMaxTokens 默认 20000，≤0 时回退 20000（484-485）；超时：AIReportTimeoutSec 默认 300，≤0 回退 300（486-487）；默认配置见 server/src/core/defaultConfig.cpp 30、29。
- 模型：aiClient::getInstance().model() 取 AIModel 配置（server/src/ai/aiClient.cpp 147），默认 deepseek-v4.1-flash（defaultConfig.cpp 9）。评论模型 AICommentModel=subq-savant-1.4-free（defaultConfig.cpp 19）只用于评论分析；本路径 chatOptions() 为空、未传 model 覆盖，所以简报走默认 AIModel，图中标「subq 不用于简报」。
- 消息（489-496）：messages=[{role:"system",content:systemPrompt()}, {role:"user",content:userContent}]。systemPrompt() 通过 prompts::load("report_system.md", 内置默认) 读 <dataPath>/prompts/report_system.md（351-389）；user 模板通过 prompts::load("report_user.md", "{data_json}") 读取（同样来自 <dataPath>/prompts/），必须含 {data_json} 占位符，否则回退 data.dump() 并 warn（491-496）。提示词加载器 server/src/ai/promptStore.cpp load() 26-62（路径 core::dataPath/"prompts"/fileName，28），render() 64-84；缺失/不可读/空时回退内置默认（31-33、51-60）。仓库 data/prompts/report_user.md 是默认模板，内容为 {data_json}；report_system.md 要求严格 JSON、6 节、executiveSummary 250~350 字、每节 120~250 字、headline ≤30 字、keySignals/suggestions 3~5 条等（文件正文；代码内置默认文本 352-388 同）。
- 调用（503-520）：chatStream(messages, onDelta, maxTokens, 0.3, onReset, timeoutSec, 1, chatOptions(), onReasoning)：temperature=0.3、retryOverride=1 → attempts=retry+1=2（aiClient.cpp 323、326）、timeoutSecOverride=300、模型取 options.model.empty()? model():options.model（327）。
- 返回：result.ok=false → analyze 返回 false（524-529），不解析；parseAndValidate 失败时若 result.truncated=true（finish_reason=="length"）则在 error 后追加「（模型输出被截断）」（530-535）；parseAndValidate 成功才 out=document 并返回 true（537-540）。

### 2.4 SSE 回调与 job 快照（B3/B4）

- aiClient::chatStream 解析 SSE 的 data: 行（aiClient.cpp 363-402）；先读 delta.reasoning_content，为空再读字符串型 delta.reasoning，只回调 onReasoning、不拼进 content、不触发 onDelta（382-393）；再读 delta.content，追加到累计 content 并回调 onDelta(piece)（394-400）。
- analyze 的 onDelta：contentChars += countUtf8Chars(delta)，再回调 onContentProgress(contentChars)（505-508）；onReasoning：reasoningChars += countUtf8Chars(delta)，再回调 onReasoningProgress(reasoningChars)（517-520）。countUtf8Chars 只数非续字节（UTF-8 码点，111-115）。
- 后台线程 updateStreamProgress(bool thinking, value)（reportService.cpp 370-389）：
  - 写入 job.streamThinkingChars=value 或 job.streamChars=value（377-378）；负值归 0（371）。
  - job.streamTokens=(job.streamChars+1)/2；job.streamThinkingTokens=(job.streamThinkingChars+1)/2（379-380）。
  - thinkingTokens=static_cast<double>(job.streamThinkingTokens)；contentTokens=static_cast<double>(job.streamChars)/2.0（381-382）。
  - 分母 expectedTotalTokens = AIReportExpectedThinkingTokens + AIReportExpectedChars/2.0（363-368）；两配置默认 2600、3000（defaultConfig.cpp 31-32），默认 2600+1500=4100。
  - ratio = expectedTotalTokens>0 ? min(1.0,(thinkingTokens+contentTokens)/expectedTotalTokens) : 1.0（383）；computed=8+static_cast<int>(87.0*ratio)（384）；job.progress=max(job.progress,min(95,computed))（386）；job.status="analyzing"、stage="AI 正在生成简报"（387-388）。
- getJob()（455-474）返回 jobId/range/status/progress/stage/streamChars/streamTokens/streamThinkingChars/streamThinkingTokens；done 时附 report（470），failed 时附 message（471）；不存在返回 notFound（458），路由返回 404「任务不存在」（main.cpp 302-307）。

### 2.5 重试、复位与进度单调（B6 + B5 后两行）

- chatStream 外层 for attempt=1..attempts（aiClient.cpp 329），attempt>1 先 sleepBackoff(attempt-1)（330）；每次尝试开始重置 usage（333-335）；请求体 stream=true（341）。
- 失败判定（438-442）：超时 / 请求失败 / HTTP 非 2xx / content 为空。若 attempt<attempts 且此前收到过正文或思考（receivedAny || receivedReasoning），先调 onReset()（458-460）；若从未收到任何内容，不调 onReset，但同样重开一次。retryOverride=1 → 最多 2 次尝试。
- analyze 的 onReset 回调把 contentChars=0、reasoningChars=0，并上报 onContentProgress(0)、onReasoningProgress(0)（510-515）。于是 job 的两个字符计数归零重累计，但 updateStreamProgress 用 max(job.progress, min(95,computed))（reportService.cpp 386）保证进度不回退。
- 单次尝试超时由 timeoutSecOverride=300 控制（aiClient.cpp 322；connect/read/write timeout 421-423；接收回调按 elapsed>=timeoutSec 中止 404-407）；因此 AIReportTimeoutSec=300 是单次请求上限，最多两轮尝试（前端总 deadline 660s，api.js 138）。
- **校验失败不触发重试**：parseAndValidate 在 chatStream 已成功返回后才执行（reportAnalyst.cpp 503-531），失败直接 return false，不会再次调用模型。图中 B6 明确标出；任务的「重试 1」对应 chatStream 内的传输/空回复等失败。
- onReset/onDelta/onReasoning 是同步回调（aiClient.h 注释 70-84），回调只更新计数并快速返回（reportService.cpp 370-389）。

### 2.6 校验 parseAndValidate / validateDocument（C1）

parseAndValidate() 391-398：trimText(content).empty() →「模型返回为空」；extractJson(content, document)（容忍 markdown 围栏和前后说明，aiClient.cpp 469+）；提取失败 →「模型返回不是合法 JSON」；通过后调 validateDocument()。

validateDocument() 400-458 的实际硬校验：

1. document.is_object()，否则「结果不是 JSON 对象」（403）。
2. executiveSummary trim 后非空（404-405）。
3. sections 存在、为数组且 size()>=4（406-409，错误「sections 缺失或少于 4 项」）；每个元素为对象，且 title、text trim 后均非空（411-417）。
4. 数组字段 keySignals/suggestions/dataGaps 仅保留非空字符串（418-428、453-456）。
5. citedEventIds：仅保留字符串、在 data.topEvents[].id 允许集合内、去重后的 id（429-448）；非数组按空数组。
6. 输出归一化对象 headline/executiveSummary/sections/keySignals/suggestions/citedEventIds/dataGaps（449-456）；headline 可空，不校验长度。

**重要差异**：提示词 report_system.md 要求「必须 6 节、executiveSummary 250~350 字、每节 120~250 字、headline ≤30 字、keySignals/suggestions 3~5 条」，但 validateDocument **没有**强制恰好 6 节、没有字数统计、没有 headline 非空、没有 keySignals/suggestions 条数检查；硬性只要求 sections>=4 且各节 title/text 非空。图中 C1 按代码事实写作「sections ≥4、title/text 非空；6 节/字数仅提示词」，避免把提示词误写成硬校验。

reportFields()（460-476）把规范化文档映射为 summary=executiveSummary、sections、headline、keySignals、suggestions、citedEventIds、dataGaps、source="model"、model=传入的 aiClient.model()。

### 2.7 model / rules 分支与归档完成（C3/C2/C4）

- AI 可用（enabled()）且 analyze 返回 true → aiFields=reportFields(document, model)、aiGenerated=true（reportService.cpp 262、271-273）。generate 写 report 时 model 分支放 summary/sections/headline/keySignals/suggestions/citedEventIds/dataGaps/source="model"/model（306-316），统一放 generatedAt（322）；基础字段 id/title/period/status/date/dateShort/weekday/issue/range/createdAt 在 296-305；generatedAt 在开头取当前时间（212-222），save() 另写 updatedAt。
- AI 未启用/关闭（enabled()==false）→ 不调模型，notify(8,"生成模板汇总") 并记日志（286-289）；analyze 超时/调用失败/返回空/非法 JSON/校验失败 → warn（278-280）；buildData 抛异常 → catch 后 warn（282-284）。以上全部回退到函数开头生成的模板 summary/sections（242-257），report 写 source="rules"（317-321）。
- 模板内容（242-257）：summary 拼 volume/activeTop10/active/positive/neutral/negative/health/healthLabel 与最高热度事件标题；sections 至少含「核心结论」「关注建议」，非空时加「重点事件」「高频关键词」。rules 报告只放 summary/sections/source（以及基础字段、generatedAt），不含 headline/keySignals/suggestions/citedEventIds/dataGaps/model。
- 归档：在 mtx 锁内 items.insert(items.begin(), report)，若 items.size()>200 删除末尾最旧一条（323-324）；save() 在 saveMtx 内复制快照，写 <dataPath>/reports.json 的 .tmp 后 std::filesystem::rename 原子替换，文档为 {updatedAt, items}（476-497）；init() 启动时读取 items（154-182）；list() 返回 items（新 → 旧，184-187）。
- 进度尾段：AI 块/回退之后 notify(96,"校验与归档")（290）→ 构建 report/归档（292-327）→ notify(100,"生成完成")（328）。后台线程在 status==ok 时再把 job 置 status="done"、progress=100、stage="生成完成"、report=report、清空 message（413-421）；否则 status="failed"、stage="生成失败"、message=genError（422-426）。notify 自身也会把 job.status 改成 analyzing，并跳过已 done/failed 的 job（353-361）；线程最后的 done/failed 覆盖在生成完成后（409-427）。

### 2.8 前端轮询与展示（P1/P2/P3）

- api.js generateReport() 135-162：reportJob(jobId) 调用 GET /api/reports/jobs/{jobId}，单次请求 timeoutMs=15000（131-133）。POST 后从 202 取 jobId，无 jobId 抛「简报任务创建失败：未返回 jobId」（140-141）；while(Date.now()<deadline) 中轮询：
  - data = await api.reportJob(jobId)（144），调用 onProgress(data)（146-150）。
  - data.status==="done"：要求 data.report 为对象，否则抛「简报任务已完成但未返回报告」；返回 {ok:true, report:data.report, jobId:data.jobId||jobId, mode:"live"}（151-154）。
  - data.status==="failed"：抛出 data.message || "简报生成失败，请稍后重试"（155-157）。
  - 未结束则等待 setTimeout(resolve,600)（158）；超过 deadline 抛「简报生成超时（超过 11 分钟），请稍后重试（最后进度 N%）」（160-161）。
  - 严格说是「POST 后立即首轮 GET，之后每 600ms 一次」；图中按统一口径写「每 600ms 轮询」。deadline=Date.now()+660000 即 11 分钟（138），与错误文案一致；弹窗注释「最长约 10 分钟」只是提示文案，以代码 11 分钟为准。
- app.js runGeneration() 2138-2202 构造进度弹窗（2145-2154），updateProgress(data) 2160-2181：
  - 百分比 Math.round(Number(data.progress)||0) 限制 0..100；stage 取 data.stage || (queued ? "排队中" : "AI 正在生成简报")（2162-2165）。
  - chars=Math.max(0,Math.round(Number(data.streamChars)||0))；tokens 优先 data.streamTokens，缺失时用 Math.round(chars/3) 兼容旧后端；thinkingTokens 取 data.streamThinkingTokens（2167-2171）。
  - chars>0 → 「已生成 N 字 · 约 M tokens」（2173）；否则 thinkingTokens>0 → 「模型思考中 · 约 N tokens」（2176）；两者都无 → 「正在准备数据…」（2178）。图中 P2 画了任务要求的前两条文案。
- 完成：await API.generateReport(range, updateProgress)；成功后 state.reportIndex=0、关闭弹窗、toast("简报已生成并归档，请人工复核后使用",{title:"生成完成"})、await router() 刷新当前页（2184-2189）；异常则弹窗改「生成失败」并提供关闭/重试（2190-2201）。图中 P3 line1 概括为「done → 关弹窗、toast「简报已生成并归档，请人工复核后使用」」。
- 归档页徽标：report.source === "model" 时 pageReport() 徽标为「AI 生成 · 需人工复核」，否则「自动汇总 · 需人工复核」；页脚签名写「AI 生成 · 待人工复核 / 自动汇总 · 待人工复核」（app.js 1929、1941、1946）。图中 P3 用主徽标文案「AI 生成 · 需人工复核」/「自动汇总 · 需人工复核」；另有 app.js 1968 的导出脚注与 2048 的另一处固定「自动汇总 · 需人工复核」徽标（不同视图的固定模板），本图只表达主报告徽标。

### 2.9 已核对但未画入图中的相关事实

- 预警已删除：本图完全不涉及预警模块/字段。
- 旧同步接口：图只画异步 POST /api/reports/generate + GET /api/reports/jobs/{jobId}；后台线程调用的是内部 reportService::generate()（不是对外同步路由），没有画旧同步 HTTP 接口。
- 评论详情 200 上限已去、labels 唯一全覆盖校验否则重试、autoMerge 0.90 / suspect 0.60 属于评论分析/事件归并流程图，与本简报图无直接关系；本图没有出现已删除的旧限制。
- AIReportEnabled 默认 true（defaultConfig.cpp 28）；AIReportExpectedThinkingTokens 默认 2600（32）、AIReportExpectedChars 默认 3000（31）、AIReportTimeoutSec 默认 300（29）、AIReportMaxTokens 默认 20000（30）。

### 2.10 运行目录口径（QA F4 修订）

- 运行期数据目录不是仓库 data/：server/src/core/base.cpp 中 kDataDirName 为 PlugFoundry（Windows，22-24）/.PlugFoundry（POSIX，26-27）；defaultDataPath() 85-88 返回 <%LOCALAPPDATA%>/PlugFoundry 或 $HOME/.PlugFoundry（父路径取不到时退回当前目录相对路径）；getDataPath() 147-162 的优先级为 NEWS_ANALYZER_DATA_DIR → PLUGFOUNDRY_DATA_DIR → 默认，读取后创建目录并去尾部分隔符。
- 简报归档 reportsPath()（server/src/builder/reportService.cpp 52-54）返回 std::filesystem::path(core::dataPath)/"reports.json"，即 <dataPath>/reports.json；提示词 promptStore.cpp:28 读取 core::dataPath/"prompts"/fileName，即 <dataPath>/prompts/*.md。
- 仓库 data/ 仅含默认提示词模板（README.md 与 6 个 *.md：comment_system.md、comment_user.md、event_ai_system.md、event_ai_user.md、report_system.md、report_user.md），不含运行期 reports.json/config.json，也不是默认运行目录。README.md:87 写明数据目录优先级与默认值；README.md:112、120 写明提示词默认位于 <dataPath>/prompts/、仓库 data/prompts 为默认模板、缺失/空/读坏回退内置默认。
- 图面修订：B2 写 dataPath/prompts/report_*.md（外置提示词）；C4 与归档小面板写 dataPath/reports.json；页脚上方新增统一脚注：「dataPath/ 为运行目录（归档 / 提示词）：默认 Windows %LOCALAPPDATA%\PlugFoundry / Linux $HOME/.PlugFoundry（仓库外），NEWS_ANALYZER_DATA_DIR 可覆盖；仓库 data/ 仅默认提示词模板。」旧版的仓库内相对路径写法已从图面移除。

## 3. 差异、过时注释与不确定性

1. **旧注释与实现不一致（重要）**：
   - server/include/builder/reportService.h 类注释第 28 行仍写 .../(AIReportExpectedThinkingTokens + AIReportExpectedChars/3)，第 29 行写「思考期望默认 3000 tokens，正文期望默认 3000 字符 = 1000 tokens」；但 reportService.cpp 实现第 368 行是 .../2.0，defaultConfig.cpp 默认值为 2600 与 3000（分母 = 2600 + 1500 = 4100）。图中按实现代码 + 默认配置绘制 /2 和 2600/3000。
   - server/include/ai/reportAnalyst.h 第 14 行注释仍写 AIReportMaxTokens（默认 12000），而 reportAnalyst.cpp 484-485 与 defaultConfig.cpp 30 都是 20000；图中写 20000。
   - reportService.h 第 25-27 行旧注释写 streamTokens=round(streamChars/3) 等，实际实现第 379-380 行是 (streamChars+1)/2、(streamThinkingChars+1)/2，且 updateStreamProgress 的 contentTokens 用 streamChars/2.0（382）。图中按实现。
2. **校验 vs 提示词**：见 §2.6。任务概述中的「合法 JSON、6 节、字数等」是提示词要求 + 实际校验的混合表述；实现中 6 节与字数不是硬校验（只有 sections>=4、title/text 非空、executiveSummary 非空等）。图中 C1 已显式标注「6 节/字数仅提示词」。
3. **模型配置**：运行期配置位于 dataPath/config.json（默认数据目录在仓库外；仓库 data/ 仅有 prompts/ 默认提示词模板，不含 config.json）；因此图中模型名与各数值按 server/src/core/defaultConfig.cpp 默认值核对（AIModel=deepseek-v4.1-flash；AICommentModel=subq-savant-1.4-free 仅评论）。若实际部署的 dataPath/config.json 覆盖这些项，运行期取值随配置变化（代码支持 AIReportExpectedChars/AIReportExpectedThinkingTokens 改分母、AIReportEnabled 关闭 AI 等）；图示取默认配置。
4. **AI 禁用分支**：图中 C2 概括 AI 禁用/超时/校验失败都回退 rules；实际代码里 AI 禁用在 if(reportAnalyst.enabled()) 直接跳过，不会进入 parseAndValidate，但最终同样走 source="rules" 模板并正常归档 done。C2 文案已写「AI 禁用跳过模型」。
5. **模型调用重试范围**：chatStream 对每次尝试的失败（超时/HTTP/请求异常/空回复）最多再试 1 次；analyze 层不会因 parseAndValidate 失败而重试。若口头描述「重试 1」被理解为任何失败（含校验失败）都会重试，以代码为准：校验失败直接回退。
6. **作业线程启动失败**：图中 C6/A3 标出线程启动失败 → startGenerate 返回 error、HTTP 400；代码内部先把 job 置为 failed 并清空 jobId、返回 error（437-449）。这个分支与取数失败（job failed + 202 已发出后轮询看到 failed）路径不同，图中用 C6 第三行区分。
7. **未验证真实网络调用**：本次只画图与静态核对源码，未启动服务器或调用真实模型；deepseek-v4.1-flash 的名称/默认值来自源码默认配置，未额外发请求验证外部服务可用性。

## 4. 视觉与可编辑性约定

- 画布：SVG width="1600" height="900" viewBox="0 0 1600 900"；背景 #F4F0E7；主卡 #FFFDF8；ink #101C2C；正文 #1D2836；分隔线 #D5CBB8；语义色使用 README 规定色值（teal/gold/blue/violet/red/green 及浅底）。背景、泳道、胶囊、小面板、卡片、文字、连线全部为独立元素。
- 字体：中文 Microsoft YaHei, Segoe UI, sans-serif；代码段 Consolas, 'Cascadia Code', monospace（SVG 通过 tspan 切换，drawio 通过内联 font face 切换）。最小字号 11.2px（泳道辅助 mono，≥11px）；正文 12.5px；公式卡 12.2px（代码密集块，在代码名 11.5–13px 区间内）；卡片标题 17.2px；大标题 36px；说明 15px。
- SVG 仅由 rect/path/text/tspan（及 title/desc 元数据）构成，无 image、foreignObject、script、外部字体或位图；连线为 path，箭头为显式三角 path，不依赖 marker/外部资源。
- drawio：合法 mxfile > diagram > mxGraphModel > root；背景泳道、胶囊、卡片、菱形、小面板、标题/正文/标签文本、每条边均为独立 mxCell（形状 vertex=1；文字 vertex=1 + text style；连线 edge=1 且 source/target 指向卡片）；17 条边均带显式端口与拐点，便于继续编辑。
- 层级：标题/胶囊/泳道（底）→ 卡片 → 连线/箭头 → 文本；页脚横线与三段页脚文字位于正文区下方。正文区 y≈130–826，页脚横线 y=854、页脚文字基线 y≈880，不越过 900。

## 5. 验证记录

### 5.1 自动检查（lxml + 生成脚本内置断言）

在仓库根目录运行（使用带 lxml/Pillow 的 bundled Python）：

    "C:/Users/explorer/.dsh/dsh-runtimes/dsh-primary-runtime/dependencies/python/python.exe" docs/flowcharts/_src/report_async.py --png

生成器输出：

    wrote 03-report-async-flow.svg 48545 bytes
    wrote 03-report-async-flow.drawio 73733 bytes
    validation: {'svg_texts': 121, 'svg_rects': 30, 'svg_paths': 36, 'lxml': True,
                 'drawio_cells': 148, 'drawio_edges': 17, 'drawio_vertices': 129,
                 'drawio_text_cells': 98}
    width checks: OK

核对点：

- **XML**：SVG 与 drawio 均通过标准库 xml.etree.ElementTree 和 lxml.etree.fromstring 解析（lxml: True）；drawio 根为 mxfile，内含 diagram/mxGraphModel/root。
- **SVG 结构**：viewBox="0 0 1600 900"，width=1600、height=900；元素类型仅 svg/title/desc/rect/path/text/tspan；image=0、foreignObject=0、script=0、marker=0；121 个 text、30 个 rect、36 个 path；所有 font-size ≥11px；字体族只为规定的 YaHei/Segoe UI/sans-serif（中文）与 Consolas 等宽（代码 tspan）。
- **drawio**：共 148 个 mxCell（含 root 的 2 个基础 cell）：17 条 edge、129 个 vertex；其中 98 个 text 单元、主节点 19 个（A1–A4、B1–B6、C1/C2/C3/C4/C6 + 菱形 D1、P1–P3）；id 唯一；所有 17 条 edge 的 source/target 均存在且指向主节点，均含 mxGeometry（含可选 waypoint Array）。主节点形状为独立 vertex，文字为独立 text cell，连线为独立 edge cell。
- **宽度**：脚本对每条卡片标题/正文按字符估计宽度并与卡内宽比较，最终 width checks OK（0 warnings）；同时检查每行文本基线底部与卡片底部，均在卡内。

### 5.2 PNG 截图与目检

- 生成器在 --png 时写入临时 HTML（位于 docs/flowcharts，截图后删除），用 Edge headless 渲染同目录 SVG：C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe，参数包括 --headless=new --disable-gpu --hide-scrollbars --no-first-run --no-default-browser-check --disable-extensions --user-data-dir=<tmp> --force-device-scale-factor=1 --run-all-compositor-stages-before-draw --virtual-time-budget=3000 --window-size=1600,900 --screenshot=<PNG> <临时 HTML 的 file:// URL>。HTML 背景设为 #F4F0E7、SVG 与窗口均为 1600×900，因此 PNG 为 1600×900，无额外留白。
- 运行输出：Edge exit 0；PNG: (1600, 900) (244, 240, 231) bytes 328330（像素 (10,890) 为 #F4F0E7）。Edge stderr 中 named_mojo_ipc_server... Failed to claim pipe name plugin_browser_pipe_Default_ 是无头 Edge 共用命名管道的环境噪声，不影响截图，exit 0 且 PNG 正常产生。
- 使用 read_image 对最终 docs/flowcharts/03-report-async-flow.png 目检：中文显示正常（无缺字/方块）；标题、说明与右上胶囊未互压；四段泳道、19 个主节点与 17 条箭头均可见；分支「是 / 否」方向与文字匹配；A3→A4 为虚线后台线程、C4→P3 为绿色虚线 job done 回传；B2→C1 的长折线经 B6/B5 间通道与泳道间隙进入 C1，不穿卡；归档卡内小面板文字两行完整、不溢出；页脚上方新增的运行目录脚注与页脚/页码均完整、未被裁切；整图无文字重叠、遮挡或越界。
- 颜色/对比目检：正文深墨、辅助文字灰、代码深色、分支红/绿/青区分明显；卡片与背景对比足够。

### 5.3 已知不足 / 说明

- PNG 与 SVG 同为 1600×900（Edge --window-size=1600,900），无额外留白，符合 README 画布口径。
- 图为了版面紧凑，将少量细节折叠到注释卡/notes：B1 的 buildCommentData 子字段未逐一列出；C4 未列出全部基础字段名（id/title/period/… 见 §2.7）；前端 streamTokens 缺失时的 chars/3 兼容分支仅在 §2.8 说明；getJob 404 未画入（见 §2.4）。这些省略不改变主链路与公式。
- drawio 的文字单元使用 html=1 内联 font 标签混合中英文/等宽；不同版本 draw.io 的字体渲染可能有轻微字距差异，但内容、单元格与连线可编辑。SVG 是固定排版的精确呈现。
- 仓库 data/ 仅有默认提示词模板、无 config.json（运行期配置位于 <dataPath>/config.json，默认数据目录在仓库外；见 §3.3），部署若覆盖默认值则运行时模型名/token/超时/开关会变化；本图为默认配置口径。
- 未对 drawio 进行 GUI 打开后的像素级比对（本环境只做 XML 结构校验 + SVG/PNG 目检）；drawio 与 SVG 使用同一套坐标和文案，生成器保证两端文本、形状、边一致。

## 6. 复现

    # 仅生成 SVG + drawio（校验内置；系统 Python 无 lxml 时仍可用 ElementTree 运行）
    python docs/flowcharts/_src/report_async.py

    # 生成三件套（Edge headless 截图；需 Pillow 检查 PNG 尺寸，可选）
    python docs/flowcharts/_src/report_async.py --png

如果修改图中某个卡片的文案或坐标，只需改 docs/flowcharts/_src/report_async.py 里的 BOXES / EDGES / EXTRA_TEXTS / LANES，重新运行脚本即可同时刷新 SVG 与 drawio；脚本会再次执行 XML、边、字体下限与宽度断言。
