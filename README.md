# 观澜 GUANLAN

> 面向人文学院新闻热点与舆情分析的课程项目：**公开热榜聚合 + 评论语料分析 + AI 研判与简报**。

观澜把微博、知乎、抖音、B 站、百度热搜、央视新闻六个平台的公开热榜整理成可追踪的事件，提供 Top10 态势总览、事件 AI 研判、评论 CSV 导入与 4M 全量评论洞察、AI 舆情简报（异步流式进度）。系统只呈现拿得到的数据：拿不到的内容显示空态，不混入示例或虚构内容；AI 结论与规则估计均标注来源，发布前需人工复核。

- **线上演示**：<https://guanlan.1class.top>（Cloudflare Tunnel 接入，可用）
- **本地地址**：<http://127.0.0.1:8080>（后端单进程同时托管前端与 `/api/*`）
- **当前版本**：前端 `v1.4.0`；接口契约 [`docs/api-integration.md`](docs/api-integration.md) `v1.6`（2026-12-28）

## 核心功能

| 模块 | 说明 |
| --- | --- |
| 态势总览 | 监测声量（条）、负面占比（标题情绪估计）、活跃议题、舆情健康度；24h / 7d / 30d 监测声量走势；Top10 热点、高频关键词、信源分布。活跃议题主数字用过滤后的 `activeTop10`，右下角小字显示过滤前 `active`。 |
| 热点事件 | 默认只展示**当前最新快照各平台前 10** 对应的事件（通常约 60 个，带 `topRank`）；支持 8 类筛选、按排名 / 最新 / 风险排序；输入关键词或点击关键词时自动检索全量事件库（`GET /api/events?scope=all`）。 |
| 事件详情 | 标题、分类、排名、平台来源、**平台摘要**（热榜正文清洗，最多约 160 字，非全文）与「查看原文」链接；在榜走势（24h/7d/30d，单位「次」）、议题演化时间线、关联事件（当前 Top10 内最多 2 个）；**AI 态势研判**（后台生成缓存，失败写规则模板并标「规则版」，未缓存显示「暂无 AI 研判」）。 |
| 评论导入与洞察 | 选择事件上传评论 CSV（**不限文件大小与行数**，支持 UTF-8/GBK，至少含 `text` 列）；前后端均不再限制文件大小或行数；按事件跨次**全局去重**（全部重复时任务失败并提示「本次上传没有新增评论（为空或与已有语料重复）」）；规则标注 + 评论模型全量分析（默认 `subq-savant-1.4-free`，4M 上下文，单次超时 600s、总预算 3600s，失败降级规则版）；模型 `labels` 须用唯一 `index` 覆盖本批全部评论，遗漏/重复/越界按失败重试，耗尽后整批回退规则版。详情页返回该事件全部语料评论（无 200 条上限，按点赞降序）。 |
| 评论流式进度 | 任务 `GET /api/analysis/jobs/{jobId}` 返回 `progress`、`stage`、`streamText`、`streamChars`、`streamTokens`（字符/3 估算）、`streamThinkingTokens`（按 38 tokens/条 与 120 tokens/s 估算）及 `insight`。 |
| 评论洞察持久化 | 完成后写 `data/commentInsights.json`，事件详情 `commentInsight` 返回 `summary`（150~250 字）、`keywords`（3~6）、`keyFindings`（3~5）、`positive/neutral/negative`（百分比整数）、`source`（`model`/`rules`）、`model`、`sampleCount`、`generatedAt`；详情页优先展示服务端洞察，本机旧记录仅兜底。评论昵称前端打码（首字符 + `***`，单字符显示 `***`）。 |
| AI 舆情简报 | 异步任务：`POST /api/reports/generate` 返回 `202 {ok:true, jobId}`（不再同步返回 report）；前端每 600ms 轮询 `GET /api/reports/jobs/{jobId}`，展示进度（0/8 → 流式至 95 → 96 → 100）与思考/正文 token 估算（字符/2）。模型输出 `headline`、`executiveSummary`（归档映射为 Report 的 `summary`）、6 节 `sections`、`keySignals`、`suggestions`、`citedEventIds`、`dataGaps`；`source: "model"`，失败/校验失败自动回退 `source: "rules"` 模板并照常归档。归档 `GET /api/reports` 新的在前，最多 200 条。 |
| 事件简报 | 详情页「生成事件简报」为**前端本地 Markdown 汇总**（读取事件字段与 AI 研判拼接，支持复制/下载），不是后端模型生成的独立接口。 |
| 数据与信源 | 六平台条数/占比/状态/延迟、处理链路与能力矩阵；`pipeline` / `models` 为后端固定静态文案。 |

## 当前状态

- 已完成：公开热榜定时采集与事件归并（每小时整点刷新）；Top10 过滤与全量事件库；事件 AI 研判；评论 CSV 上传、跨批去重、规则/模型分析、流式进度与洞察持久化；AI 舆情简报异步生成与归档；前端 v1.4.0（含真实团队信息、昵称打码与占位文案清理）。
- v1.6（2026-12-28）后续：**删除预警功能** —— 后端移除 `GET /api/alerts` 与 `overview.pendingAlerts`（原路径返回 404，`PATCH /api/alerts/{id}` 一并取消），简报数据包/提示词不再含预警；前端同步移除预警页、导航/顶栏入口、铃铛角标与相关本地存储。评论模型新增 `labels` 唯一全覆盖校验重试（不静默接受部分标签）；`/api/sources` 静态文案同步为当前 AI 能力。
- 尚未实现（如实列出）：登录/账号/权限；`GET /api/hot-topics`（R3）；独立的模型版「事件简报」；监测清单导出、服务端自动删除/纠错接口；`risk` / `heat` / `mood` / 评论 `tag` 等字段。
- 存储与资源：评论 CSV 无大小/行数上限，实际受内存/磁盘约束，超大语料一次送 4M 模型有耗时与失败风险（可调 `AICommentBatch` 或关闭 `AICommentEnabled` 降级）；详情一次返回全部评论（无 200 条上限），语料极大时响应体与前端渲染量随之增大；评论/简报任务状态只在内存（重启后旧 `jobId` 404），`uploads/` 不自动清理。
- 演示冻结快照：数据目录存在 `top10_pin.json`（`{"updatedAt":"...","rows":[{platform,rank,title}]}`）时，Top10 列表、`activeTop10`、事件 AI 候选与 `related` 使用该冻结列表，避免整点换榜；删除文件恢复实时快照。

## 界面截图

当前界面请直接访问 <https://guanlan.1class.top> 或本地启动后的页面。仓库内 `docs/screenshots/dashboard.png`、`frontend/docs/preview-*.png` 为早期版本截图，含已清理的占位文案、旧版案例栏目与演示数据，**仅作历史归档**；`docs/screenshots/week15/` 为第15周设计评审过程截图（见其 [README](docs/screenshots/week15/README.md)）。

## 仓库结构

```text
News-Analyzer/
├─ frontend/                 # 纯静态前端（原生 HTML/CSS/JS，无构建步骤、无 npm 依赖）
│  ├─ index.html             # 单页骨架、SVG 图标库
│  ├─ assets/js/             # config.js / api.js / app.js / charts.js
│  ├─ assets/css/            # 样式与打印样式
│  └─ docs/                  # comments_sample.csv 与旧版预览图（历史）
├─ server/                   # C++23 后端（CMake + vcpkg：nlohmann-json / spdlog / cpp-httplib[openssl]）
│  ├─ src/ include/          # main.cpp、core/、api/、event/、builder/、analysis/、ai/、util/
│  ├─ CMakeLists.txt / CMakePresets.json / vcpkg.json
├─ deploy/                   # Windows 一键部署、Linux + 宝塔部署、GitHub Actions 说明
├─ demo/comments/            # 真实公开评论 CSV 样本与采集说明
├─ docs/                     # 接口契约、后端架构、审计/交接/进展等文档与截图
├─ dist/                     # 本地 Windows 打包产物（gitignore）
└─ README.md
```

## 快速开始

**环境要求**：CMake ≥ 3.21 + Ninja；Windows 需 Visual Studio（MSVC C++ 工具链 + Windows SDK），Linux 需 g++ ≥ 12；vcpkg 已 bootstrap 并设置 `VCPKG_ROOT`（依赖见 `server/vcpkg.json`：`nlohmann-json`、`spdlog`、`cpp-httplib[openssl]`）；可访问热榜上游 `https://news.orz.ai`（离线可启动，页面显示空态）；默认端口 `8080`。

### 构建

```powershell
# Windows Release 构建（脚本内部：cmake --preset release --fresh + cmake --build build\Windows --config Release）
deploy\windows\build.bat
# 或一键构建 + 打包到 dist\ + 启动（生成 启动.bat / 停止.bat）
deploy\windows\一键部署.bat

# Windows Debug（在已初始化 VS 环境的终端里，于 server/ 目录执行）
cd server
cmake --preset debug --fresh
cmake --build build\Windows --config Debug
```

> 工作区里的 `server/build/build_debug.bat` 是未纳入版本库的本机调试脚本（硬编码本机 VS 路径与仓库绝对路径），不可移植，不要照抄；仓库内可移植的构建入口是 `deploy\windows\build.bat` 与 `CMakePresets.json` 的 `debug` / `release` 预设。

```bash
# Ubuntu / Linux Release（需 VCPKG_ROOT；等价于在 server/ 执行 cmake --preset release && cmake --build build/Linux -j$(nproc)）
bash deploy/linux/build.sh
```

构建产物：Windows `server/build/Windows/bin/News-Analyzer-server.exe`（打包后位于 `dist/`）；Linux `server/build/Linux/bin/News-Analyzer-server`。

### 配置与运行

- **前端由后端单进程静态托管**：默认 `frontendPath=frontend`（相对 exe 或工作目录解析，也可写绝对路径），访问 `http://127.0.0.1:8080` 即可同时使用页面与 `/api/*`。
- **端口**：`serverPort` 默认 `8080`，可在 `<数据目录>/config.json` 修改（缺失键按 `defaultConfig.cpp` 默认值补齐；修改后重启生效）。
- **数据目录**：优先环境变量 `NEWS_ANALYZER_DATA_DIR`，其次兼容旧名 `PLUGFOUNDRY_DATA_DIR`，都未设置时 Windows 为 `%LOCALAPPDATA%\PlugFoundry`、Linux 为 `$HOME/.PlugFoundry`；启动日志 `Data path:` 会打印实际目录。
- **AI 模型 key**：只通过环境变量提供。默认 `AIKeyEnv=OPENCODE_API_KEY`，值即 key（**不要把真实 key 写入仓库、文档或 `config.json`**）；缺失时服务仍可运行，事件 AI 研判/评论模型/简报自动降级为规则或模板版。默认 `AIBaseUrl=https://opencode.ai/inference/go/openai/v1`、`AIModel=deepseek-v4.1-flash`、评论模型 `subq-savant-1.4-free`。
- **Windows 本地启动**：运行 `deploy\windows\一键部署.bat` 生成的 `dist\启动.bat`（设置数据目录并打开浏览器）；或直接运行编译出的 `News-Analyzer-server.exe`（工作目录含 `frontend/` 即可）。
- **Linux 启动**：按 [`deploy/baota/README.md`](deploy/baota/README.md) 的 `/www/wwwroot/guanlan.1class.top/` 目录、systemd/宝塔守护方式运行；先在本地或服务器验证：

```bash
curl -s "http://127.0.0.1:8080/api/overview?range=24h"
curl -s "http://127.0.0.1:8080/api/events" | head -c 400
```

更多部署细节（Windows 打包、宝塔/Nginx、GitHub Actions）见 [`deploy/README.md`](deploy/README.md)（其中部分章节仍为第16周口径，最新接口与默认值以 [`docs/api-integration.md`](docs/api-integration.md) 为准）。

## 测试与演示数据

- **评论 CSV 格式**：至少含 `text` 列，可选 `user` / `platform` / `time` / `likes`；支持 UTF-8 / UTF-8 BOM / GBK；示例模板 [`frontend/docs/comments_sample.csv`](frontend/docs/comments_sample.csv)。
- **真实公开评论样本**：[`demo/comments/`](demo/comments/README.md) 收录 19 个 CSV、1099 条评论（覆盖 19 个事件），每个子目录附来源与采集/清洗说明。
- **300 条当前事件样本**：[`demo/comments/collect-20261223/bilibili_e-20261222-500_quanzidong-kaoshi.csv`](demo/comments/collect-20261223/bilibili_e-20261222-500_quanzidong-kaoshi.csv)，事件 `e-20261222-500`（B 站《全自动考试》，采集时 `topRank=2`），300 条一级评论；采集细节见 [`demo/comments/collect-20261223/README.md`](demo/comments/collect-20261223/README.md)。样例为该时刻快照，实际入库事件以 `events.json` / 导入页 `scope=all` 下拉为准；若整点换榜可用 `top10_pin.json` 冻结演示快照。
- **上传演示**：打开「数据导入」→ 选择事件 → 拖入 CSV → 等待进度与流式摘要 → 完成后在事件详情页查看评论、情感/立场、`commentInsight`；重复上传同一批评论会被去重并提示无新增。
- **联调命令与验收清单**：见 [`docs/api-integration.md`](docs/api-integration.md) 第 9 节。

## 文档索引

- [接口契约 v1.6（前后端对接文档）](docs/api-integration.md)：接口、字段、默认配置、错误码、已知差异与 v1.5 / v1.6 变更。
- [后端架构与数据流](docs/backend-architecture.md)：模块分层、线程模型、存储布局、规则/模型口径与限制。
- [前端说明](frontend/README.md)：页面/路由、交互口径、配置与本地运行。
- [AI 提示词说明](data/prompts/README.md)：六个可编辑提示词模板、占位符与回退规则（默认 `<dataPath>/prompts/`，改完不用重启）。
- [部署总览](deploy/README.md) · [Windows 一键部署](deploy/windows/README.md) · [Ubuntu + 宝塔](deploy/baota/README.md)。
- 过程材料：`docs/placeholder-audit.md`（占位/过期文案审计）、`docs/frontend-week16-handoff.md`、`docs/frontend-week17-handoff.md`、`docs/frontend-top10-handoff.md`、`docs/progress-report.md`（历史归档）等；历史文档中与当前实现不一致之处，以接口契约 v1.6 与源码为准。

## 已知限制

- 无登录/账号/权限，属课程演示定位；仅支持本机 `localStorage` 保存重点监测标记与评论上传记录，清除本机记录不影响服务端语料与洞察。
- `risk` / `riskLevel` / `heat` / `heatDelta` / `mood` / 评论 `tag` 不返回，因此事件页高风险计数恒 0、按风险排序退化。
- 事件简报是前端本地 Markdown 汇总；AI 提示词已外置到运行数据目录 `<dataPath>/prompts/*.md`（仓库默认见 [data/prompts/README.md](data/prompts/README.md)，缺失/空/读坏时回退内置默认）；`/api/sources` 的 `pipeline`/`models` 为静态展示文案（已按当前 AI 能力更新，不随 AI 开关实时变化）。
- 无监测清单导出、无服务端自动删除/纠错接口；`uploads/` 与任务表不自动清理；任务状态仅存内存（重启后旧 `jobId` 返回 404）。
- 模型 key 仅环境变量；模型失败降级规则/模板版，思考/token 进度为估算值而非实际 usage；AI 生成内容需人工复核。
- 评论模型 `labels` 未唯一全覆盖本批评论时会重试，重试耗尽整批回退规则版；`/api/hot-topics` 仍未实现（404）。

## 团队与课程信息

- **小组名称**：观澜
- **成员**：夏永韬（后端）、张皓翔（前端）
- **学校 / 学院**：东华大学信息智能与科学学院
- **专业**：人工智能专业　·　**课程**：专业导论
- **指导教师**：宋晖
- **联系邮箱**：guanlan@1class.top
