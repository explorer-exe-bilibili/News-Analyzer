# 02 评论分析 · PPT 简版说明

- 产物：docs/flowcharts/simple/02-comment-analysis-simple.svg / .drawio / .png（均 1600×900）；脚本 docs/flowcharts/_src/comment_analysis_simple.py（`python docs/flowcharts/_src/comment_analysis_simple.py --png`）。详细版 docs/flowcharts/02-comment-analysis-flow.* 保留且未改动。
- 视觉：沿用 README 观澜配色、眉题/标题/说明、右上「第17周 · 系统分析」与页脚；2 条泳道（前端 / 服务端）+ 7 张大卡片，主链实线、进度虚线；标题 24px、正文 16.5px、函数/接口 13px，每卡 2 行正文 + 1 个关键函数名（仅 ④ 用 1 个红色「耗尽 → 规则版」标签）。
- ① 上传评论 CSV：`API.uploadComments()`（api.js:178-180,187-219）POST /api/analysis/comments（main.cpp:308-319），202 {jobId}。
- ② 后台 Job：解析去重：`analysisManager::process()`（analysisManager.cpp:195-290）；`csvParser::parse(bytes, INT_MAX)` 自动识别 UTF-8/GBK，无 10MB/10 万行限制（csvParser.cpp:146-212）；按 normalize(text)+"|"+platformCode 跨次去重，全部重复则 failed。
- ③ 评论模型全量分析：`commentAnalyst::analyze()`（commentAnalyst.cpp:151-368）；默认模型 subq-savant-1.4-free（4M 上下文免费模型，defaultConfig.cpp:19），AICommentBatch=0 全量一次送（:159-161），`aiClient::chatStream()` 流式（aiClient.cpp:304-467）。
- ④ labels 校验与洞察：labels 唯一 index 覆盖每条评论；缺失/重复/调用失败自动重试（AIRetry=8；单次超时取 min(600, remaining)，总预算 3600s），耗尽才降级 `ruleInsight`（source=rules）（commentAnalyst.cpp:244-288；analysisManager.cpp:399-412,88-112）；生成 summary/keywords/keyFindings/情绪占比。
- ⑤ 写入语料与洞察：按平台 `fileApi::append` 写 dataPath/corpus/<eventId>/<code>.jsonl 并 bindCorpus（analysisManager.cpp:414-425；file.cpp:93-138）；`persistCommentInsight()` 写 dataPath/commentInsights.json（analysisManager.cpp:427-443,485-503）。
- ⑥ 轮询任务进度：前端每 700ms GET /api/analysis/jobs/{jobId}（≤60 分钟，api.js:221-236），展示 progress/stage/streamText/streamThinkingTokens 等（analysisJob.cpp:23-40）。
- ⑦ 详情解锁评论洞察：GET /api/events/{id} → `eventsBuilder::buildDetail()`（main.cpp:253-257；eventsBuilder.cpp:452-496）；buildComments 返回全部评论并按 likes 降序（无 200 上限），聚合 sentiment/stance 并附带 commentInsight；前端 unlocked 条件满足后解锁（app.js:1276-1310,1464-1467）。
- 简化取舍：详细版中的重试循环、进度公式、退避、字段清单与失败分支细节不进入简版；只保留 ④ 的规则版降级标签；路径只写 dataPath/corpus，不出现仓库 data/（默认运行数据在仓库外）。
- 验证：生成脚本输出 `[layout] no width/overflow warnings`；drawio mxCells=82、vertices=74、edges=6，所有 edge 的 source/target 有效；SVG viewBox 0 0 1600 900、50 个 text、最小字号 11.5px，仅 circle/defs/marker/path/rect/svg/text，无 image/foreignObject；Edge headless 生成 PNG (1600, 900)，read_image 目检中文正常、无重叠/裁切/越界，箭头与标签正确。SHA256：svg `DBEFA6AEA66C3D088EDE1614C89E7BA1E1FC15839A2E0611255DCCD7B6FD33A1`；drawio `82006A51685927C8618BE650905B8570A02EC04BB6E27E4F7A796E0F5E62E25D`；png `2320772CC9752E298911CDBED96E2293285064CC01A6AACEB3610974BF7E61EF`。
