# 观澜占位/假信息/过期文案审计（只读）

> 2026-12-23 01:10–01:40（Asia/Shanghai）· placeholder-auditor · task-8
> 方式：bsk 真实浏览器走查线上 `http://orangepi.1class.top:8080`（旧部署）+ 本地最新源码/文档静态扫描 + 对 REAL_CASES 三个链接 web_fetch 复核；未改代码、未上传/删除/生成报告、未 commit。
> 行号均为本地工作区最新（未部署改动以本地为准）；线上实测只用于确认“确实可见”。**分级**：P0=老师/用户可见且一眼尴尬；P1=过期/误导/不统一；P2=可选。状态：✅确认占位或不实 / ◐疑似或部分失准 / ⚠需用户提供真实信息。

## 1. 假身份 / 账号（最高优先）
- **P0 ✅** `frontend/index.html:107-113` `.user-chip`：头像「林」/「林知遥」/「人工智能专业 · 只读」。线上宽屏显示姓名，480px 窄屏仍露头像「林」；全仓库无登录/账号/后端来源。建议删除整个 `.user-chip`；若保留占位，用「访客 · 只读」不带人名/专业。
- **P0 ✅** `frontend/index.html:76` + `frontend/assets/js/app.js:3264,3280` + `frontend/assets/js/config.js:8,14`：侧栏底部/关于弹窗的「v1.3 · AI+专业大作业」与 `course:"AI+专业大作业"`。需真实课程全称，暂用中性「课程项目」。
- **P0 ✅** `frontend/assets/js/config.js:11-16` + `frontend/assets/js/app.js:3262-3264`：`college:"人工智能专业"`、`members:"2 人小组 · 前端 / 后端"`、`teacher:"任课教师"`、`contactEmail:"guanlan.project@example.com"`。关于弹窗实测显示 members / college / course 与邮箱；`teacher` 当前未被渲染（仅配置/README 占位），仍应清掉。
- **P1 ✅** `frontend/assets/js/app.js:3263`：字段名「所属学院」但值是专业「人工智能专业」；改「专业/方向」或补真实学院。`frontend/README.md:7,149-153,475` 又写「人文学院/专业导论实践」，与 config 冲突。
- **P1 ✅** `docs/api-integration.md:1395` 告警示例 `"owner": "林知遥"` → 改「值班员」等中性角色。线上 `/api/alerts` 恒为 `[]`，该示例不代表现有功能。

## 2. 联系 / 团队 / 关于弹窗（占位+开发文案）
- **P0 ✅** `frontend/assets/js/app.js:3251,3273` + `config.js:16`：关于弹窗「如需删除或纠错，请联系 guanlan.project@example.com」——example.com 无真实收件人。建议删除邮箱行或换用户确认的真实邮箱。
- **P1 ✅** `frontend/assets/js/app.js:3273`：「数据导出与删除：可导出当前监测清单」——全站无监测清单导出，后端无删除/纠错接口（`server/src/main.cpp:222-331` 仅 GET/POST 业务路由）。删“可导出/可删除”承诺，或如实写“仅支持简报/事件简报 Markdown 下载”。
- **P1 ✅** `frontend/assets/js/app.js:3271`：「评论、立场与观点分析需人工上传评论样本后接入」——已实现（上传+AI/规则分析+详情解锁），“后接入”过时。改「上传评论样本后生成」。
- **P1 ✅** `frontend/assets/js/app.js:3280`：「平台名称、团队信息与接口地址可在配置文件中修改。」+ `:3258`「面向新闻热点分析的前端平台」——开发/配置说明进入用户弹窗。删 3280；3258 改「面向新闻热点分析的平台」。
- **P1 ✅** `frontend/assets/js/app.js:3272`：关于弹窗仍写「首页『真实公开案例』…」；若从首页移除（见第 4 节）须同步删此句。
- **P2 ✅** `frontend/assets/js/app.js:3278` 技术栈 chips（HTML5/CSS3/Vanilla JS/…/CSV Upload）偏开发展示；保留可，答辩前可精简。
- **⚠ 需用户确认**：真实小组人数/成员分工、学院/专业、课程名、是否展示指导教师、联系邮箱、版本号。

## 3. 假配置 / 假处置 / 未实现承诺
- **P0 ✅** `frontend/assets/js/app.js:2001-2040`（预警中心→「规则配置」弹窗）：6 条规则/阈值全部前端硬编码，勾选只改本地 tag，「保存规则」仅关闭+toast「规则已在本地展示，实际生效以后端配置为准」。后端 `GET /api/alerts` 恒 `[]`（`server/src/main.cpp:260`），`pendingAlerts` 恒 0（`server/src/builder/overviewBuilder.cpp:139`），无规则引擎/PATCH。演示版应隐藏「规则配置」与「保存规则」，不要演示保存。
- **P1 ✅** `frontend/assets/js/app.js:1877,1929,1958-1960`：预警页文案「请…记录反馈」「处置记录已归档」「已关闭 · 已完成闭环记录」「建议 12 小时内响应」——无反馈/归档/后端状态；ack/close/reopen 只写 localStorage（`:1916-1931`），换设备丢失。改「本机标记」；删“归档/闭环/反馈/12 小时”承诺。
- **P0 ✅** `frontend/assets/js/app.js:1359-1392,2617-2627,2632-2662`：导入历史只读 localStorage 的 `state.analysis`；服务端 `event.commentInsight` 已持久化且详情页优先用它解锁，故换设备/清缓存会出现「已导入 0 条」但详情已解锁。且「移除」只删本机记录却 toast「详情页将重新锁定」，服务端有归档时不会锁。建议历史由服务端数据生成或明确标「本机上传记录」；「移除」改「清除本机记录」并删重新锁定承诺。
- **P1 ✅** `frontend/assets/js/app.js:3180,3226-3240`：数据与信源「同步数据」按钮只 `await API.sources()`（GET），却 toast「已重新同步 N 个信源」，并未触发采集。改调 `API.refreshHotNews()`，或按钮改「刷新信源状态」并改 toast。
- **P1 ✅** `frontend/assets/js/app.js:1703`：重点监测 toast「已加入重点监测，更新将在站内角标提示」——`state.watch` 只控制按钮显示（`:1357,1694-1705`），无角标/提醒逻辑，也只存 localStorage。改「已加入本机重点监测」并删“角标提示”，或实现。
- **P1 ✅** `frontend/assets/js/app.js:830-833,1488-1491`：AI 缺省卡片「AI 研判待接入 / 接入模型后展示…」——模型已接入（线上 `/api/ai/status` enabled=true、60/60 有 AI），仅 TopN 之外事件会走到。改「暂无 AI 研判」+「等待生成或未纳入本批 TopN」。
- **P1 ✅** `frontend/assets/js/app.js:1462`：「评论样本导入与立场分析将在后续阶段开放」——已上线。改「暂无评论样本」。
- **P1 ✅** `frontend/assets/js/app.js:3170,3215`：信源页「分析能力将在评论样本接入后提供」「评论样本分析接入后生效」过时，改「当前能力与口径」；后端 `server/src/builder/sourcesBuilder.cpp:85-92` 的「简报生成…本地模板」也与 AI 简报矛盾。
- **P1 ✅** `frontend/assets/js/app.js:1456-1459,2931`：详情页/导入完成页对 `source:"rules"` 仍标「AI 观点摘要」；应与 `:1787` 一致，按 source 显示「规则版观点摘要」。
- **P0 ✅** `frontend/assets/js/app.js:1580`：「已脱敏 · 按互动量排序」——`:1845` 直接显示 `c.user` 原昵称，后端无脱敏/打码；线上解锁事件实测显示「anruomingqi / Eisenbahn / 飞跃本屯」等真实昵称。要么后端脱敏，要么删「已脱敏」。排序是否严格按互动量需复核。
- **P1 ✅** `frontend/assets/js/app.js:1805-1809`：详情趋势图的「首发/回落」标记是硬编码位置（8%/86%），不是真实时间线节点；「回落」可能并不存在。只用真实 `peakIndex` 标「峰值」，其余以 timeline 为准或删除。
- **P1 ✅** `frontend/assets/js/app.js:1437`：解锁后「情感分布」注仍写「基于热榜标题的情绪估计，未经评论样本复核」，但有评论时后端 sentiment 来自评论聚合（`server/src/builder/eventsBuilder.cpp:462-486`），且标题写「30 条样本」，口径冲突。按 `unlocked` 切换。
- **P2 ✅** `server/src/builder/reportService.cpp:214`：模板兜底报告仍写「模型研判结论需经人工复核」，未调模型时不应提模型。
- **P2 ✅** `frontend/index.html:93`：快捷键提示「⌘ K」在 Windows 上应为「Ctrl K」（`app.js:3519` 同时支持 ctrl/meta）。
- **P2 ✅** `frontend/assets/js/app.js:2215,2358`：报告页脚平台列表写死 6 平台（目前一致，平台配置变更会漂）；建议从 sources 动态生成。

## 4. 示例 / 硬编码数据（含首页「真实公开案例」评估）
- **P1 ◐** `frontend/assets/js/app.js:32-69`（REAL_CASES）+ `:388-409` + `:910`：首页「真实公开案例」3 条 2023–2024 文旅案例，与当前热榜/AI/事件无连接，却占核心指标正下方整屏；`:395` 宣称「点击卡片可查看原始来源」。核验：
  - 尔滨 304.79 万/59.14 亿 ✅ 新华社 2024-01-07；链接 news.cnr.cn 是央广网**转载**。
  - 天水 464 万/27 亿/64.8%/67.2% ✅ 央视网 2024-04-17；链接 m.gmw.cn 是光明网**转载**。
  - 淄博 48.1 万 ✅；「+2000% 旅游订单同比」另有公开报道（美团/大众点评），但**所链文章没有该数字**；该文原始来源为「哈尔滨新闻综合频道」，卡片却标「光明网」——来源与链接均不严谨。
- **建议**：默认**从首页删除整个 real-band**（`:388-409` 与 `:910` 调用）；若留作“数据可信度”说明，移到「关于观澜」或 docs，标题改「历史公开案例（2023–2024）」，逐条换原始/可核链接并标“转载”，删“原始来源”措辞。`README.md:61,96,452-455`、`app.js:3272` 同步改。
- **P2 ✅** `frontend/assets/js/app.js:3105-3113`：CSV 模板 `@示例用户 / @另一位用户 / 2026-12-06 14:00 / 这是一条示例评论，导入前请删除`。作为格式模板可保留，但日期改中性占位（YYYY-MM-DD HH:mm），用户名改「示例用户A/B」。
- **P2 ✅** `frontend/docs/comments_sample.csv:1-4`：测试样例含「课堂管理应该先和学生商量，而不是突然收手机」「支持提升课堂专注度…」——早期“校园/课堂手机管理”选题残留，与当前热榜事件无关；若被当演示语料上传会尴尬。建议换当前事件的公开评论样本，或明确标 TEST ONLY。
- **P1 ✅** `frontend/assets/js/app.js:742`：健康度旁固定写「基线建立中」，而线上已有分数 86/标签“总体平稳”，与 `:741` 动态 healthLabel 矛盾。删该固定词或由后端返回基线状态。
- **P2 ◐** 线上关键词出现「为什/何看/如何评价」等 n-gram 碎词（算法质量，非占位）；答辩前需准备口径或过滤停用词。

## 5. 过期文档 / 构建产物 / 404（非页面）
- **P1 ✅** `frontend/README.md:7,149-153,475`：仍写「2 人小组/人文学院/专业导论实践/任课教师/example.com」——与 config.js 当前值都不同，应统一为真实信息或中性。
- **P1 ✅** `frontend/README.md:63-66,79,242,246-248,457,464-469`：仍写「AI 研判（接入后）」「第二阶段联调」「单文件≤10MB、≤10 万行」「移除后重新锁定（localStorage）」「可导出监测清单」「AI 研判/CSV 导入/简报后端生成属于第二阶段」——与本地最新实现不符；`:96,452-455` 的 REAL_CASES 宣传也要按第 4 节改。
- **P1 ✅** `docs/backend-architecture.md:91,258,260,271-272`：「/api/alerts、/api/reports 恒 []，事件不返回 ai/timeline/related」过时；`:281` 仍写 11MB 上限；`:317-322` 默认值写 AIEventTopN=20、AICommentBatch=60、超时 60s/300s，实际 `server/src/core/defaultConfig.cpp:16,21-23` 为 60、0、600s/3600s（同文 `:333` 又写 60，自相矛盾）。
- **P1 ✅** `docs/progress-report.md:3,73-78,80-86,90`：「后端接口尚未实现/只有工程骨架」「AI 分析尚未接入」「第三阶段接入大模型」「小组共 2 人」等过期；`:3` 还是「人工智能专业 · AI+专业大作业」。
- **P1 ✅** `docs/api-integration.md:461,507,1127,2607-2613`：仍写「ai 当前不返回/前端显示 AI 研判待接入」「简报 POST 未实现」；`:507` 默认 TopN 20 与实际 60 不符；`:1553` 的 `mock-` 前缀逻辑在当前 api.js 已不存在。
- **P1 ✅** `dist/frontend/` 仍是 12/14 旧构建（含林知遥、任课教师 fallback、旧 REAL_CASES），`dist/data/config.json` 还是 0.1.0 旧配置；部署前必须重建或不要部署 dist。
- **P2 ✅** `frontend/404.html` 为 0 字节；线上 `/404.html` 200 空页、`/nonexistent-page` 404 空体；SPA 未知 hash 直接回退 dashboard（`app.js:568-580`）。放一个带返回首页链接的 404 页。
- **P2 ✅** 无根 README；前端版本仍 v1.3（`config.js:8`/`index.html:76`），而功能已到第17周、API 契约 v1.4——统一版本号。
- **P2 ✅** `frontend/index.html:6` meta description 写「…前端」；非用户可见，可改「观澜 GUANLAN —— 新闻热点分析平台：公开热榜聚合、标题情感估计与态势提示」。
- **P2 ✅** `docs/frontend-week16-handoff.md:17,39`、`docs/frontend-week17-handoff.md:59-60` 仍有「待接入/尚未实现」；内部交接可留，但别进答辩材料/对外文档。

## 6. 可以立刻改的 batch（不依赖真实信息）
1. `index.html:107-113` 删 `.user-chip`（宽窄屏都干净）；必须留则改「访客 · 只读」。
2. `index.html:76`、`app.js:3264,3280` 去「AI+专业大作业」→ 暂改中性「课程项目」；`config.js:14` 同改，等用户给真实课程名。
3. `config.js:11-16`：`members` 改「小组成员」/空、`college`/`teacher`/`contactEmail` 置空；`app.js` fallback 改「未提供」；关于弹窗只在有值时才渲染对应行。
4. `app.js:3251,3273` 删 example.com 与“可导出/可删除”整句；`:3271` 改“上传评论样本后生成”；`:3280` 整句删。
5. `app.js:2001-2040` 隐藏「规则配置」入口；`:1877` 删“并记录反馈”；`:1929,1958-1960` 改“本机标记/不归档”，删“建议 12 小时内响应”。
6. `app.js:3180,3226-3240` 改「刷新信源状态」+ toast「信源状态已刷新」（或调 refreshHotNews）。
7. `app.js:1703` 改「已加入本机重点监测」；`:1359-1392,2617-2627,2632-2662` 的“移除/重新锁定”改“清除本机记录”，历史标“本机”。
8. `app.js:830-833,1488-1491` 改「暂无 AI 研判」；`:1462` 改「暂无评论样本」；`:3170,3215` 改「当前分析能力」。
9. `app.js:742` 删「基线建立中」；`:1437` 按 unlocked 切口径；`:1580` 删「已脱敏」或后端脱敏；`:1805-1809` 只保留真实峰值标记。
10. `app.js:32-69` 暂从首页移除（或移入 About 改「历史案例」），同步 `:3272` 与 README；CSV 模板日期改「YYYY-MM-DD HH:mm」。
11. `frontend/404.html` 加返回首页的静态 404；重建 dist；修 README/docs 的过期数字与占位。

## 7. 需用户确认真实信息（不要猜）
- 小组真实人数、成员姓名/分工；学校/学院/专业全称；课程全称；是否展示指导教师及姓名；对外联系邮箱；版本号；「真实公开案例」保留还是删除；是否允许展示评论原昵称（涉及“已脱敏”口径）。
