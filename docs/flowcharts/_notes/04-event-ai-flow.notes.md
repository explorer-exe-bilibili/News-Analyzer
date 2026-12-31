# 04-event-ai-flow · 事件 AI 研判后台队列

- 产出：[04-event-ai-flow.drawio](../04-event-ai-flow.drawio)、[04-event-ai-flow.svg](../04-event-ai-flow.svg)、[04-event-ai-flow.png](../04-event-ai-flow.png)
- 生成脚本：[event_ai.py](../_src/event_ai.py)（同一份场景数据同时输出 SVG 与可编辑 drawio；带 lxml 校验与 Edge 预览）
- 核对基准：仓库 `HEAD=394963c`（2026-12-31）。未改动代码、数据或其它文档。
- 图的标题：**事件 AI 研判后台队列**；右上角「第17周 · 系统分析」；页脚图号「图 04 · 事件 AI 研判后台队列 · 04 / 06」（QA 轮次按其它图格式补总页数）。

## 关键步骤与依据

| # | 图中内容 | 源码依据（文件:行号 / 函数名） |
| --- | --- | --- |
| 1 | 触发：`hot.setRefreshHook` 在 `syncEventsFromHotNews()` 完成后调 `schedule()`；服务启动且 `hot.init()` 成功后 `start()` 并调用一次 `schedule()` | `server/src/main.cpp:176-188`（`init` 176、`start` 180、`setRefreshHook` 181-184、`schedule` 187）；热榜刷新完成后调用回调：`server/src/api/hot_news.cpp:354-363`（`setRefreshHook` 506-509） |
| 2 | `schedule()`：`aiClient.enabled()` 为假或 `AIEventTopN==0` 直接返回；`buildTopList(10)` 取当前快照各平台前 10（最多 60 个事件），`resolveTitles` 解析为事件 id；`AIEventTopN` 默认 60（`-1`=全部候选） | `server/src/ai/eventAi.cpp:262-268`；默认值 `server/src/core/defaultConfig.cpp:16`（60）、`9`（`AIModel=deepseek-v4.1-flash`）、`17`（`AIEventConcurrency=15`）；候选 `server/src/builder/eventsBuilder.cpp:134-148`（`currentTopEntries`：`loadPinnedTopRows` / `snapshotTop(perPlatform)` → `resolveTitles`）、`402-432`（`buildTopList`）；`server/src/event/eventManager.cpp:231-242`（`resolveTitles` 归一化标题 → 别名索引 → 事件 id） |
| 3 | 去重入队：`items[id].source=="model"` 跳过、已在 `inQueue` 跳过，其余 `queue.push_back` + `inQueue.insert`，随后 `roundIds=round`、`wakeCv.notify_all()` | `server/src/ai/eventAi.cpp:276-292`（跳过条件 285-286、入队 287-288、唤醒 291）。注意只有 `source=="model"` 视为已缓存；`rules` 下一轮会重试 |
| 4 | 15 个 worker 并发消费：`AIEventConcurrency` clamp 到 1~32，默认 15；`wakeCv.wait` 等队列；队首 `pop_front`、`++runningCount`，再调 `requestInsight(eventId, insight)` | `server/src/ai/eventAi.cpp:214-249`（数量 216-217、等待/取件 222-233、计数 220；日志 248 的 TopN 默认 20 仅为日志参数，实际 60）；`server/include/ai/eventAi.h:33-78`；`defaultConfig.cpp:17` |
| 5 | `requestInsight`：`eventManager::find(eventId,item)`，失败或标题为空返回 `false`；`rank` 取 `rankHistory.back().rank`（缺省 0）；`titleAnalyzer::analyze(title)` 得 `category/keywords` | `server/src/ai/eventAi.cpp:303-314`；`server/src/event/eventManager.cpp:243-249`；`buildUserPrompt` 中 `report.category`/`report.keywords` 的使用 `eventAi.cpp:89-115` |
| 6 | 组装 system+user 两条消息：`systemPrompt()` 读 `dataPath/prompts/event_ai_system.md`；`buildUserPrompt(item, rank, report)` 读 `dataPath/prompts/event_ai_user.md` 并用 `{title}`、`{summary}`、`{category}`、`{keywords}`、`{platforms}`、`{rank}`、`{firstSeen}`、`{lastSeen}` 等占位符渲染；文件缺失/空白回退内置默认（system）或旧行式默认（user）。图中 3c 用通配 `← dataPath/prompts/event_ai_*.md` 概括这两份文件 | `server/src/ai/eventAi.cpp:80-124`、`316-319`；`server/src/ai/promptStore.cpp:26-62`（`load` 以 `core::dataPath` 拼 `prompts/<fileName>`）、`64-85`（`render`）；模板位于仓库 `data/prompts/event_ai_system.md`、`event_ai_user.md`（运行时读的是 `dataPath/prompts/`，不是仓库 `data/`） |
| 7 | 调模型：`aiClient::chat(messages, 900, 0.4)`；`AIModel` 默认 `deepseek-v4.1-flash`；OpenAI 兼容 `…/chat/completions`，`stream=false` 非流式；失败按 `AIRetry`（默认 8，即最多 9 次尝试）重试 | `server/src/ai/eventAi.cpp:320`；`server/src/ai/aiClient.cpp:173-295`（`chat`；`body["model"]=effectiveModel` 203、`body["stream"]=false` 207、重试 189-196）；`defaultConfig.cpp:9,13`；事件 AI 未使用流式接口（`chatStream` 是 `aiClient.cpp:304` 的另一入口） |
| 8 | 解析与校验：`extractJson(result.content, doc)`（trim → markdown 围栏 → 首个 `{…}`/`[…]`）；`validateInsight(doc)`：`headline`/`summary` 非空字符串、`insights`/`suggestions` 非空字符串数组、`confidence` 为数字并钳制到 0..100 取整、`responseWindow` 非空字符串（缺省补 `24 小时`）；通过后 `source="model"`、`generatedAt=nowString()`、`erase("model")` | `server/src/ai/aiClient.cpp:469-500`（`extractJson`）；`server/src/ai/eventAi.cpp:126-145`（`validateInsight`）、`322-331`（成功分支与字段） |
| 9 | 失败回退：chat 失败、JSON 提取失败或校验不通过 → `ruleFallback(item, rank, report)`：`headline=标题`（按 UTF-8 字节 ≤72）、`summary`（≤360 字节，空则标题）、`insights`（平台/排名、关键词、降级说明；关键词空时 2 条）、`suggestions` 2 条、`confidence=30`、`responseWindow="24 小时"`、`source="rules"`、`generatedAt`；返回 `true` 仍写入缓存 | `server/src/ai/eventAi.cpp:147-177`（`ruleFallback`）、`332-340`（降级分支） |
| 10 | 写回与落盘：worker 在 mtx 内 `--runningCount`、`ok → items[eventId]=insight`、`inQueue.erase(eventId)`、`lastUpdated=nowString()`；解锁后 `if(ok) save()`；`save()` 生成 `{model, updatedAt, items}`，写 `dataPath/ai/eventInsights.json.tmp` 后 `rename` 为 `dataPath/ai/eventInsights.json` | `server/src/ai/eventAi.cpp:236-244`（worker 写回）、`384-406`（`save`）、`73-77`（`eventPath`：`core::dataPath` + `ai/eventInsights.json`）；`init()` 启动时载入既有缓存 `184-211`；结构见 `server/include/ai/eventAi.h:17-27` |
| 11 | HTTP 输出：`eventsBuilder::buildCard` 中 `ai=eventAiService::get(id)`（只读 `items`），非空才 `card["ai"]=ai`；`GET /api/events`（默认 `buildTopList(10)`）与 `GET /api/events/:id`（`buildDetail`）都走 `buildCard`；前端显示「AI 态势研判」/规则版标签，无缓存显示「暂无 AI 研判」；HTTP 不触发模型调用 | `server/src/builder/eventsBuilder.cpp:354-400`（`buildCard`，`ai` 字段 396-398）、`402-432`（`buildTopList`）、`452-456`（`buildDetail`）；`server/src/main.cpp:227-246, 253-257`；`frontend/assets/js/app.js:740-753, 1214-1217, 1376, 1395-1408`；`server/src/ai/eventAi.cpp:296-301`（`get` 只读） |
| 12 | 进度：`GET /api/ai/status` → `eventAiService::progress()`，返回 `enabled / model / topN / total(=roundIds.size) / done(本轮 source=model) / degraded(本轮非 model 缓存) / running(runningCount) / pending(仍在 queue 的本轮候选) / failed=max(0,total-done-degraded-pending-running) / updatedAt` | `server/src/ai/eventAi.cpp:343-371`；路由 `server/src/main.cpp:285-287` |
| 13 | 前端总览 `dashboardPage`（`app.js:971`）与热点事件页 `eventsPage`（`app.js:1136`）调用 `initAiProgress`：`enabled && topN>0 && (pending>0 || running>0)` 才显示，否则停止；显示后每 3000ms 轮询 `/api/ai/status`，显示 `AI 研判生成中 done/total`、模型名、进度条（`(done+degraded+failed)/total`）及「进行中/排队/规则版/失败」 | `frontend/assets/js/app.js:262-271`（`aiProgressHTML`）、`273-333`（`initAiProgress`；条件 293-298、轮询 321-331）；`frontend/assets/js/api.js:164-166`；`frontend/assets/js/config.js:33` |

## 边界与取舍（图上「边界 / 路径」两行条）

- 事件 AI 是**后台缓存任务**：`schedule()` 只负责入队并唤醒，HTTP 的 `event.ai` 只读 `items`；模型调用是非流式 `chat()`（`stream=false`），不是逐 token 流式，也不向前端推送生成增量。
- 只有 `source=="model"` 才在下一轮 `schedule()` 中跳过；规则版（`source=rules`）虽写入缓存并展示，但下一次 `schedule()` 会重新入队重试（`eventAi.cpp:285`）。
- `AIEventTopN=0` 关闭事件 AI 排队；`-1` 取全部候选（候选上限仍是当前各平台前 10，即最多 60）；默认 60 即覆盖全部候选。
- 图把 `ruleFallback` 的 `source=rules` 与成功 `source=model` 都画成「写入 items + save()」的两条汇合路径，因为 `requestInsight` 在两种情况下都返回 `true`。
- **路径口径（QA F4 修订）**：图中的运行时路径统一以 `dataPath/` 为根：`dataPath/prompts/event_ai_*.md`（实际为 `event_ai_system.md`、`event_ai_user.md`）与 `dataPath/ai/eventInsights.json`。`core::getDataPath()` 优先取环境变量 `NEWS_ANALYZER_DATA_DIR`（兼容旧名 `PLUGFOUNDRY_DATA_DIR`），否则 `defaultDataPath()`：Windows 为 `%LOCALAPPDATA%/PlugFoundry`，POSIX 为 `$HOME/.PlugFoundry`（`server/src/core/base.cpp:22-28, 85-88, 147-162`、`server/include/core/base.h:11-19`）；`main()` 启动时创建该目录（`main.cpp:157`）。仓库内 `data/` 目前只有 `prompts/` 子目录（README + 6 个提示词模板，含 `event_ai_system.md`、`event_ai_user.md`），不存运行时 AI 缓存；仓库 `data/prompts/` 是模板，运行时读取的是 `dataPath/prompts/`。图底新增第二行「路径」脚注明确写出「dataPath 默认在仓库外；仓库 data/ 只保留 prompts 模板」。

## 验证记录

- 生成命令：`PYTHONIOENCODING=utf-8 <bundled python> docs/flowcharts/_src/event_ai.py`（bundled Python 含 lxml / Pillow，系统默认 Python 未装 lxml）。
- lxml 解析（脚本内 + 独立复核）：
  - `.svg`：`viewBox="0 0 1600 900"`、`width=1600 height=900`；`<image>` = 0、`<foreignObject>` = 0；纯 vector `rect/path/text/tspan`；rect 21（含背景与分隔线）、path 19（14 条边 + 5 个 marker 内箭头路径）、text 84、tspan 178；marker 引用均存在；实际使用字体族仅 `'Microsoft YaHei', 'Segoe UI', sans-serif` 与 `'Consolas', 'Cascadia Code', monospace`；最小字号 11.5px（代码 11.5–12px、正文 12.5–15px、标题 17/38px）。
  - `.drawio`：`mxfile` → `diagram` → `mxGraphModel` 合法；mxCell 120 个（图形 20、独立文字 84、连线 14、根 2）；id 无重复；14 条边 `source/target` 均指向存在的 mxCell，无悬空；所有图形/文字带 `mxGeometry`；文字标签内嵌 HTML 用 span 区分微软雅黑/Consolas，XML 可解析。
  - 宽度检查：以微软雅黑/Consolas 实测所有受约束行，最终 0 条超宽（脚本 `width_overflows=[]`）。
- PNG 预览：Edge headless `--headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 --window-size=1600,1000 --screenshot=… file:///D:/src/repo/News-Analyzer/docs/flowcharts/04-event-ai-flow.svg`，得到 1600×1000 截图后由脚本用 Pillow 裁为 1600×900（SVG 本体 1600×900 位于左上）。
- 目检（read_image，2026-12-31；QA 修订后重新生成并再次查看全图）：中文（Microsoft YaHei）与代码字体正常；标题/正文/代码层级清晰；无文字重叠、无裁切、无越界；触发 → schedule → queue → 15 workers → 5 节点流水线的箭头方向正确；红色回退线从 3d/3e 汇入 4a，绿色成功线从 3e 落至 4b，`通过 → source=model` 标签清晰；缓存虚线卡片与 5→6 只读路径可辨；3c 的 `← dataPath/prompts/event_ai_*.md`、缓存标题 `dataPath/ai/eventInsights.json`、底部两行「边界 / 路径」以及页脚右侧「图 04 · 事件 AI 研判后台队列 · 04 / 06」均清晰可见，缓存→HTTP 输出箭头仍可见。
- 过程中发现并修复：① SVG 若 `pretty_print`，缩进空白在 `xml:space="preserve"` 下会变成 tspan 间可见空格导致行内间距变大、文字越界；已改为紧凑序列化 SVG 并重新目检。② 5 条代码行改用 11.5px 并把节点左右内边距调到 12px 后全部落在卡片内。③ QA 修订：补页脚总页数 `· 04 / 06`；把 3c 与缓存标题、SVG desc 的 `data/...` 改为 `dataPath/...`，底部条由 1 行扩为 2 行并新增路径脚注；为此把 HTTP 输出/进度两张卡片上移 4px（y=662..776）、底条改为 y=786..832，正文区最下沿 832（≤835），页脚分隔线仍在 y=846。`width_overflows=[]`、字号最小仍为 11.5px。

## 已知不足 / 需要读者知道的细节

1. `server/include/ai/eventAi.h` 顶部注释仍写「后台单线程串行调用 aiClient」，进度说明也未列 `degraded`；这与现行 `eventAi.cpp`（15 worker 并发、progress 含 degraded）不一致。图以 `.cpp` 实现为准。
2. `eventAi.cpp:248` 启动日志里的 `TopN` 默认值写成 20，仅是日志参数；`schedule()`（264 行）、`progress()`（361 行）与 `defaultConfig.cpp:16` 都是 60。图按 60。
3. `validateInsight` 并不要求 `insights`/`suggestions` 恰好 3 条，只要求「非空字符串数组」；「3 条」来自 `dataPath/prompts/event_ai_system.md`（仓库模板 `data/prompts/event_ai_system.md`）的提示词要求。图按代码写「非空字符串数组」。
4. `failed` 是推导值：`max(0, total - done - degraded - pending - runningCount)`，并非持久化的错误计数；`runningCount` 为全局运行中计数，跨轮次时可能让该推导值偏向 0。图直接展示该公式。
5. `requestInsight` 返回 `false`（`find` 失败或标题为空）时 worker 只清理 `inQueue`/`runningCount`、不写缓存；这类事件可能经上述公式落入 `failed`。图在 4b 标注「requestInsight=false 时不写回，仅清 inQueue」。
6. 前端进度条条件还要求 `Number(status.topN) > 0`（`app.js:293`）；当配置 `AIEventTopN=-1`（全部候选）或 0 时不显示进度条。图只标注 `enabled && topN>0 && (pending>0||running>0)` 的轮询条件与 `-1` 的候选含义。
7. 事件详情页 `eventDetailPage`（`app.js:1255` 起）会渲染 `event.ai`（含规则版标签），但 `initAiProgress` 只在总览页与热点事件页调用；图写「总览/事件页」，不包含详情页轮询。
8. `AIModel` 可在 `dataPath/config.json` 覆盖（`main.cpp:163` `config.init(core::dataPath+"/config.json")`）；图展示默认模型 `deepseek-v4.1-flash`。`progress().enabled` 依赖 `aiClient::enabled()`（`AIBaseUrl`、`AIModel`、`AIKeyEnv` 指向的环境变量都有值，`aiClient.cpp:150-156`）。
9. 多个 worker 在解锁后都可调用 `save()`；`save()` 只在组装 JSON 时持有 `mtx`，随后共用 `.tmp` 路径写文件再 rename。图未声称落盘是单线程串行，也未展开该并发细节。
10. `.drawio` 在本环境未安装 draw.io 桌面版，未做 diagrams.net 打开后的像素级比对；已做 lxml 结构/ID/端点/几何校验，SVG/PNG 为同一场景数据的实际目检对象。drawio 的文字相对基线位置由 HTML 标签框近似，打开后可能有 1–2px 的排印差异。
11. `rankHistory` 缺失/为空时 rank=0：user 提示词省略排名行，规则回退也只写平台不写排名；图未展开该缺省。`prompts::load` 每次调用都重新读盘（`promptStore.cpp:26-62`），改 `dataPath/prompts/` 下的提示词文件无需重启；图写「外置 md」。仓库 `data/prompts/` 只是模板，不是运行时读取位置。

## 复核用文件哈希（SHA-256）

```
8cd0b951772a242b68aecdd2925a5889f6080a02eab63f7f7222d535c228484f  docs/flowcharts/04-event-ai-flow.drawio
fb26997b6379a65ca788fed33f1e545b41312988c2fd4760683f80c4d5e3e84f  docs/flowcharts/04-event-ai-flow.svg
8e7e3d5caa488af5fd1d4208e877199bf7bcc7edff82b595de93e46989e53965  docs/flowcharts/04-event-ai-flow.png
2722000ac4b3f1222383b204f581d0a5f1c20253a22e616d08199ea8a74a3ff1  docs/flowcharts/_src/event_ai.py
```
