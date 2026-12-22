# 课前就绪度审计（第17周：距离能在课上报告还差什么）

> 只读审计，2026-12-23 00:47–01:00（Asia/Shanghai）。方式：bsk 真实浏览器走查线上站点 `http://orangepi.1class.top:8080` + 生产 SSH 只读核对 + 本地 git/源码/文档；未改代码/数据、未 commit、未部署、未生成报告、未上传评论。
> 线上基线：生产二进制 mtime 2026-12-22 22:28:14（a1b6278），线上 `app.js` hash `9d08af37…`、`api.js` `698b5f67…`（均≠本地）；工作区 **14 个已跟踪文件改动（+588/−122）+ 6 项未跟踪文件/目录**（AGENT_NOTES.md、docs/frontend-week17-handoff.md、docs/merge-threshold-audit.md、reportAnalyst.h/.cpp、demo/comments/collect-20261223/；另有本审计文档），本地 Windows Release 已于 00:42:38 编出，但未提交、无新 ARM64 包、未部署。


> **审计补漏（2026-12-23 01:12 用户反馈，重要）**
>
> - **时间判断错误**：用户确认还有 **9 天**，不是 1 小时倒计时；下面「时间预算」只能当优先级参考，不能当截止。请按 9 天重新排期，不要把所有事堆在现在。
> - **原审计漏了可见占位身份/文案（应列 P0 清理）**：
>   1. `frontend/index.html:107-113` 右上角 `.user-chip`：头像「林」、**林知遥**、**人工智能专业 · 只读**。全仓库除该 HTML 外无此人的任何引用，没有登录/账号体系/后端数据源 → 是早期前端静态原型，不是真实用户；应删除，或改成中性的「只读演示」标注。
>   2. `frontend/assets/js/config.js:11-16` TEAM 全部是占位：`college:"人工智能专业"`、`members:"2 人小组 · 前端 / 后端"`、`course:"AI+专业大作业"`、`teacher:"任课教师"`、`contactEmail:"guanlan.project@example.com"`。`app.js:3250-3280` 的「关于观澜」弹窗会显示 members/college/course，以及 `<code>guanlan.project@example.com</code>`（「如需删除或纠错，请联系…」）；`app.js:3280` 还显示「…团队信息与接口地址可在配置文件中修改」这种开发说明。`teacher` 目前未显示。必须换成真实小组/课程/学院/联系信息（向用户要），或删掉对应行（如邮箱未定就不显示联系行）。
>   3. `frontend/index.html:76` 与 `config.js` 的「AI+专业大作业」也要确认真实课程名；`frontend/README.md:150-153` 同一组占位值也过时（非页面但影响交付文档）。
>   4. `app.js:3108` CSV 模板的「@示例用户 / 这是一条示例评论」是有意给用户看格式的模板示例，不是冒用身份，可保留；但不要当作真实数据。
> - 建议修复顺序：拿到真实信息后 10–20 分钟改 `index.html`、`config.js`、`app.js` 的 fallback 文案；验证总览右上角不再出现「林知遥」、关于弹窗不再有 example.com/任课教师/可在配置文件中修改。

**结论：现在只能按“旧版已跑通 + 第17周在收尾”报告，不能按最终版完整演示；距离可报告还差 5 项 P0（约 1.5–2 小时，需并行）。P0 清零前不要再加功能、不要改算法。**

## P0 — 必须课前完成

| # | 是什么 / 现状证据 | 为什么课前必须做 | 在哪 / 谁 / 估时 |
| --- | --- | --- | --- |
| P0-1 | **本轮改动落地部署**：评论 4M 升级（全量一次送、150–250 字 summary + keyFindings、commentInsights.json 持久化、跨批去重、取消 10MB/10 万行限制）；AI 简报（reportAnalyst + 模板回退）；前端 Top10 收尾（activeTop10 主数字+“过滤前”小字、导入/搜索走全量、commentInsight/keyFindings、超时放宽）。本地 task-3/5/6 已完成、`node --check` 通过、CMake GLOB 会编入新文件 | 不部署，线上仍是旧行为：KPI 主数字显示 959（应为 60）、评论区无新摘要、简报页仍是旧模板、全局搜索仍会 0 命中 | lead：commit+push → CI arm64 包（近期 run 2–4 分钟）→备份 data→原子替换 exe 与 frontend→重启/冒烟，**约 20–30 分钟**（含冒烟）。不要用 `dist/`（12/15 旧产物） |
| P0-2 | **新前端 `scope=all` 会被 8 秒默认超时打断（部署前必须一起修）**：`app.js:2492` 数据导入页 `await API.events({scope:"all"})`、`app.js:3385` 搜索池同样没有传 `timeoutMs`；默认 `TIMEOUT:8000`（`config.js:7`、`api.js:40`）。实测 `scope=all` 2,782,085 字节 / 5,583 事件：直连 **7.32s**、https 域名 **8.94s** | 部署后点“数据导入”可能直接显示“页面暂时无法加载 / 请求超时”；全局搜索超时后静默退回 60 条缓存，关键词又变 0 命中（线上旧版点“饺子”已复现 0 条） | `frontend/assets/js/app.js:2492,3385`：两处传 `timeoutMs: 30000`（或在 `api.js` 对 `scope=all` 单独放宽）；约 **5–10 分钟**，lead/frontend；修后必须用直连与域名各验一次“数据导入”和关键词“饺子” |
| P0-3 | **演示评论数据（pin 或上传，二选一，不能都不做）**：当前 `/api/events` 60 条 `comments=0`、`commentInsight=0`；20 个有语料事件全部是 12/15 旧事件，与当前 top60 **交集 0**；生产 `data/top10_pin.json` 不存在（本地 `server/build/Windows/top10_test_data/` 里也没有现成 pin）。新采 300 条样本 `demo/comments/collect-20261223/bilibili_e-20261222-500_quanzidong-kaoshi.csv` 未上传；`e-20261222-500` 当前 topRank=2、comments=0 | 不处理则点任何热榜事件都是“评论洞察尚未解锁”，评论分析/洞察展示无法演示；整点换榜还会把事件 500 换走 | **A（推荐，展示新 4M 全链路）**：部署后上传 300 条 CSV 到 `e-20261222-500`，等分析完成（300 条预计 1–3 分钟，留 5 分钟余量）；同时 pin 包含它的快照防换榜。**B（最快，展示已有评论库）**：pin 12/15 22:41:42 快照（源数据 `server/build/Windows/p0_test_data/hotnews.json`，本地已验证 60 行命中全部 20 个 corpus 事件），评论/情绪/立场/代表评论可见，但旧洞见未入库，fresh 浏览器没有摘要/keyFindings，需预置 `commentInsights.json` 或补分析（旧事件直接重传会被“没有新增评论”拒绝）。pin 每次请求实时读（`eventsBuilder.cpp:107-145`），加/删文件不需重启。lead+comment 负责人：pin+验证 5–10 分钟，上传分析 3–5 分钟 |
| P0-4 | **预生成并归档一篇 AI 简报**：线上 `reports.json` 只有 2 份旧模板报告（r-20261222-02-2 @12/22 23:28、r-20261219-01-1 @12/19；均 source=null、4 sections，无 headline/keySignals/suggestions/dataGaps）。新前端只给 `source=model` 的报告显示“AI 生成”；只部署不会回填旧报告 | 不预生成，简报页默认仍展示“自动汇总”旧报告，本轮最大亮点“AI 简报”等于没演示；课上现场等模型不可控（同步等待最长 300s×2，前端等到 660s；失败会回退模板） | 部署且 AI env 就绪后立刻 `POST /api/reports/generate {"range":"24h"}`（或页面点生成一次），核对返回与归档 `source=model`、headline/summary/sections/keySignals/suggestions/dataGaps 齐全、页面徽标“AI 生成 · 需人工复核”；失败重试或如实讲模板回退。lead/report-impl **约 10–15 分钟** |
| P0-5 | **课程交付物整体缺失（最大非工程缺口）**：仓库（排除 build/vcpkg）**没有** PPT/PPTX、答辩稿、演示脚本、小组分工、测试报告、需求→实现对照表；根目录也没有 README.md。只有 `docs/第14周进展报告_1.docx`、`第15周进展报告.docx` 和已过期的 `docs/progress-report.md`（还写“后端只有骨架/接口未实现”） | 老师要看的“需求→实现→证据”与课堂演示流程目前不在 repo；不补则代码再好也交不出完整作业 | lead+全员并行：PPT（选题痛点→架构/数据流→现场演示→AI 落地：事件研判/4M 评论/简报→真实数据与测试→局限与分工→下一步）；演示脚本（点击顺序+两个备用数据方案+失败话术）；1 页需求对照表；测试记录（本审计证据可直接用）；分工表。**约 1–1.5 小时**，与部署/数据准备并行 |

## P1 — 应该做（有时间就做）

- **部署后回归清单（10–15 分钟）**：KPI 主数字=60 且右下“过滤前 959”；hero 写 60；默认事件 60 且首卡 topRank=1；数据导入页事件下拉是全库（约 5,583，不是 60）且能看到历史 20 个事件、解锁进度合理；点关键词“饺子”有结果；`e-20261222-500` 评论区/新摘要按 P0-3 生效；AI 报告徽标与字段正确；删除 pin 后能恢复实时榜；浏览器 console 无新异常、network 无 4xx/5xx。截图留作 PPT 证据。
- **修过期文档（30–45 分钟，可与彩排并行）**：`docs/backend-architecture.md` §8 已知限制仍写 `/api/reports`、`/api/alerts` 恒空、11MB 请求上限、§16 旧默认（AIEventTopN=20、AICommentBatch=60、60s/300s）；`docs/api-integration.md` 未记录新字段（commentInsight、keyFindings、AICommentModel、AIReport*），且示例仍见 topN=20、budget 300s、默认 3 天窗口、reports“未实现”等历史段落；`deploy/README.md`、`deploy/baota/README.md` 路径仍写 `/www/wwwroot/guanlan`（实际 `/www/wwwroot/guanlan.1class.top`）；`docs/progress-report.md` 是 12/10 旧稿，不能当最终交付。建议补根 README/使用说明（启动、访问地址、演示模式只读说明、数据目录与 key 位置）。
- **部署前备份与回滚**：备份线上 `data/`（events/hotnews/reports/config/uploads/corpus）、旧 exe 与 `frontend/assets/js/{app,api}.js`；异常时先回滚再排查。部署动作由 lead 统一做，其他人不要同时碰 8080/生产数据。
- **演示入口/网络备选**：用直连 `http://orangepi.1class.top:8080`（overview 277ms、events 408ms）；`https://guanlan.1class.top` 可达但更慢（首页 758ms、overview 1.15s、`scope=all` 8.94s 会触发 P0-2 超时）；不要用本地 `dist/` 旧版。

## P2 / 可以不做（明确取舍，别在课上承诺）

- **预警规则引擎 / R2 / 预警状态流转**：`GET /api/alerts` 恒为 `[]`（`server/src/main.cpp:260`），`PATCH /api/alerts/{id}` 未实现；页面空态正常。口径：“已预留页面，规则引擎与状态回写后续做”，不要现场演示“规则配置/处置闭环”。
- **流式进度 `w17-ai-stream-progress`（未实现）**：源码没有 `streamChars/streamTokens`、报告/事件简报 job 进度；现有只是评论分析 `streamText`+阶段进度，报告是同步等待。不要承诺“边生成边出字/百分比进度”。
- **AI 事件简报 `w17-event-brief-ai`（未实现）**：详情页“生成事件简报”目前只是前端本地 Markdown 汇总/下载弹窗（`app.js:3318 openEventBrief`，有 event.ai 就引用），不是模型新链路。口径：“本地简报导出”，不要说成 AI 实时生成事件简报。
- **提示词外置 `w17-prompt-config`（未实现）**：提示词仍硬编码在各 analyst 源码，没有 `data/prompts/*.md` 读取逻辑；不要列为已完成/可配置。
- **其它已知限制照实说**：关键词是标题 2-gram，会出现“为什/何看/习近/至饺”等碎词；情感/立场为规则估计（“基线建立中”，仅 20 个旧事件有评论样本）；前端“林知遥/任课教师/2 人小组”等是 `config.js` 占位信息（TEAM/无鉴权只读演示），老师若在意可改成真实小组信息；“9 小时前/首发昨天 13:31”来自上游 `publish_time`；合并阈值 0.90 的审计（`docs/merge-threshold-audit.md`）属后续优化，课前不动算法。

## 已验证 OK（别重复焦虑）

- **生产进程/端口/数据**：pid 563759（www）自 22:28 运行；80/443/8080 监听；`/api/hotnews` updatedAt=2026-12-23 00:00:15；6 平台 51/52/30/20/51/30=234 条、0 失败；`events.json` 5,583 条；overview：volume 234、active 959、activeTop10 60、正/中/负 4/89/7、health 86；`/api/events` 默认 60 条且 60/60 有 topRank、60/60 `ai.source=model`；`/api/ai/status`：enabled=true、model=deepseek-v4.1-flash、topN=60、done=60、failed=0、degraded=0；`data/ai/eventInsights.json` 252 条；`log.txt` 0 错误（仅 22:28 两条事件 AI JSON 降级 warning，后续重试已恢复），无 5xx。
- **浏览器走查（bsk，视口 794×847）**：`#/dashboard`、`#/events`、`#/events/e-20261222-835`、`#/import`、`#/reports`、`#/sources`、`#/alerts` 全部渲染正常、无重叠/溢出；事件分类“科技”正常（4 条）、“冬至”关键词跳转正常（1 条）；总览/列表/详情/导入/简报/信源/预警所有 API 均 200；console 仅浏览器扩展（沉浸式翻译/安全扩展）两行，不是站点错误。详情页 AI 卡片（置信度 58%、3 条洞察、3 条建议）、外链“查看原文”可见且指向 `www.baidu.com`（未点开）；旧语料事件评论详情可读（如 e-20261215-155=197 条、e-20261215-001=30 条、e-20261215-103=30 条，带 sentiment/stance/comments）。
- **数据与域名**：`https://guanlan.1class.top/` 与直连均 200；直连 `/api/scope=all`、各页面在浏览器走查时无失败；新采集 CSV 体积 39,714 字节、300 条、单事件 e-20261222-500（README 记录 300 条真实公开评论）。

## 证据索引（可复现）

- **浏览器**：真实 Chrome/bsk 访问上述 7 条路由及 top 详情；线上 `app.js`/`api.js` 与本地 diff 实测不同（本地 `node --check` 通过）；旧版页面仍显示“活跃议题 959”“文件最大 10 MB”“最多等待约 5 分钟”，导入页“0 / 60、还没有导入评论数据”，列表点“饺子”后“共 0 个事件 · 搜索‘饺子’”。
- **源码/文档**：`git status/diff --stat`（见顶部基线）；`docs/frontend-week17-handoff.md` §A/B/C（本轮范围）与 §D“流式进度、AI 事件简报、提示词外置尚未实现”；`AGENT_NOTES.md:236-245`（三个 w17 新待办）；`server/src/main.cpp:260`（alerts 恒 []）；`server/src/ai/commentAnalyst.cpp` 新提示词与 4M 模型配置；`server/src/analysis/analysisManager.cpp` 跨批去重/commentInsights；`server/src/builder/reportService.cpp` + `reportAnalyst.cpp`（source=model 或回退 rules）；pin 实现 `eventsBuilder.cpp:107-145`；本审计实测数字见上。
- **本地构建/资产**：`server/build/Windows/bin/News-Analyzer-server.exe` 00:42:38（5.11MB）；`dist/` 为 12/15–12/18 旧产物不可用；工作区 `docs/pre-demo-readiness-audit.md` 即本文件。

## 时间预算建议（从现在起约 1 小时 55 分到“可报告”）

| 时段 | 做什么 | 谁 |
| --- | --- | --- |
| 0:00–0:10 | 冻结新功能；只修 P0-2（两处 `scope=all` 超时）；commit/push（含本轮实现，审计文档可一并） | lead + frontend-impl |
| 0:10–0:35 | 等/取 CI arm64 包 → 备份 → 部署 exe+frontend → 重启 → 跑回归清单 | lead（如需后端支援叫 report/comment-impl） |
| 0:35–0:55 | P0-3 选 A 或 B 准备演示数据；P0-4 生成并验证 AI 简报（与上一步重叠可提前起） | lead + comment/report owner |
| 0:55–1:40 | **立刻做 PPT**：1 人主讲稿/演示脚本、1 人 PPT、1 人需求对照表+测试证据；只引用已部署验证过的真实截图 | 全员并行（lead 汇总） |
| 1:40–1:55 | 彩排 2 遍（直连优先、备用 pin/截图）；只修阻断项；剩余缺口写入“已知限制与后续计划” | 全员 |

> 取舍一句话：**先部署+修超时+冒烟，再处理演示评论与预生成 AI 简报，然后立刻全力做 PPT；预警引擎、流式进度、AI 事件简报、提示词外置都不要在课前碰。**
