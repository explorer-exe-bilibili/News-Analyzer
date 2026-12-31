# 00-code-structure · 代码目录结构图 — 事实核对与验证记录

- 核对基准：`D:\src\repo\News-Analyzer`，`HEAD=394963c`（2026-12-31）；按当前真实目录与源码核对，不依赖旧文档中的目录描述。
- 交付文件：`docs/flowcharts/00-code-structure.drawio`、`docs/flowcharts/00-code-structure.svg`、`docs/flowcharts/00-code-structure.png`。
- 生成脚本：`docs/flowcharts/_src/code_structure.py`（只用 Python 标准库生成 SVG / drawio；PNG 由 Edge headless 渲染）。
- 复现：`python docs/flowcharts/_src/code_structure.py`；只重建矢量文件时加 `--no-render`。
- 画布：1600×900；正文区 x64..1536、y130..835；主色 #F4F0E7 / #FFFDF8，语义色按 `docs/flowcharts/README.md`（前端蓝、后端 teal、AI gold、存储中性灰+虚线）。

## 1. 图面结构与关系

- 顶排三列：左 `frontend/`（蓝，纯静态前端）；中 `server/`（teal，C++23 后端）；右上 `data/prompts/`（gold，外置提示词）+ 右下 `docs/ · deploy/ · demo/ · tools/`（中性）。
- 底部通栏虚线卡片：`dataPath/` 运行时数据目录，明确标注「不在源码内（仓库外）」；10 个 chip 覆盖要求列出的 8 个条目，并补 `uploads/` 与 `logs/`。
- 两条同步实线箭头（均为 `mxCell edge=1`，`source`/`target` 指向存在的卡片 mxCell）：
  - `frontend/ → server/`，标签 `/api/*`：浏览器同域调用后端接口（请求方向）。
  - `server/ → dataPath/`，标签「启动加载 / 运行期读写 dataPath（core/base.cpp · main.cpp）」：后端启动时加载、运行期读写运行数据。

## 2. 逐区域事实依据

### frontend/（图中 10 行目录项 + 底部同域说明）

- 实际 `find frontend -maxdepth 3` 得到：`index.html`、`404.html`、`assets/js/{config.js,api.js,app.js,charts.js}`、`assets/css/style.css`、`docs/{comments_sample.csv,preview-*.png}`、`README.md`；与 `frontend/README.md:10-22` 一致。图中只列这些重点，未列 `preview-detail-locked.png` 等旧预览图。
- 目录性质「纯静态：原生 HTML / CSS / JS；无框架、无构建、无 npm 依赖」：`frontend/README.md:3`。
- `config.js` 含 `API_BASE`、`TIMEOUT`、`APP_VERSION`、`ENDPOINTS`：`frontend/assets/js/config.js:5-8,21`；`APP_VERSION="1.4.0"`。
- `api.js` 的 fetch/XHR、超时、轮询、上传：`frontend/README.md:17`；`app.js` 的 Hash 路由、渲染、交互、上传、简报：`frontend/README.md:18`；`charts.js` 手写 SVG 图表：`frontend/README.md:19`；`style.css` 主题/响应式/打印：`frontend/README.md:20`。
- 「后端同端口静态托管（frontendPath=frontend）」与「页面经同域 /api/* 访问数据，API_BASE 可留空」：`README.md:85`、`frontend/README.md:3`、`frontend/assets/js/config.js:3-6`。

### server/（图中 10 行目录项 + 底部构建说明）

- 实际 `find server -maxdepth 3`：`src/` 24 个源文件（含 `main.cpp`）、`include/` 27 个头文件/模板；模块目录为 `ai/ analysis/ api/ builder/ core/ event/ util/`；根有 `CMakeLists.txt`、`CMakePresets.json`、`vcpkg.json`、`build_number.txt`（另有 `.vscode/`、`cmake/`、`files/`、`build/` 等未画）。
- 图中 `main.cpp` 描述依据：`server/src/main.cpp:153-180`：`core::getAppPath()`/`getDataPath()`（154-155）、`config.init(core::dataPath+"/config.json")`（163）、注册并初始化 fileApi（166-171）、`eventManager::load()`（174）、`reportService::init()`（175）、`eventAiService::init()/start()`（176、180）、`hot.init()`（178-179）。
- 模块说明对应的真实文件：
  - `core/`：`base.h base.cpp`、`config.h config.cpp`、`configItem.h configItem.cpp`、`status.h`、`defaultConfig.cpp`；`core::dataPath` 声明见 `server/include/core/base.h:19`，解析见 `server/src/core/base.cpp:147-161`。
  - `api/`：`server/include/api.h` 注释自称「聚合入口：HTTP 层只包含这一个头」（`server/include/api.h:3-7`），另有 `manager.h`、`base.h`、`hot_news.h/.cpp`、`file.h/.cpp`。
  - `event/`：`event.h/.cpp`、`eventManager.h/.cpp`；`events.json` 路径见 `server/src/event/eventManager.cpp:131-133`；归并阈值与写入见 `eventManager.cpp:179-203`。
  - `builder/`：`eventsBuilder`、`overviewBuilder`、`keywordsBuilder`、`sourcesBuilder`、`reportService`；`reports.json` 路径见 `server/src/builder/reportService.cpp:52-54`。
  - `analysis/`：`csvParser`、`analysisJob`、`analysisManager`；评论洞察持久化 `commentInsights.json` 路径见 `server/src/analysis/analysisManager.cpp:66-68`，上传 CSV 路径见 `analysisManager.cpp:121-122`。
  - `ai/`：`aiClient`、`commentAnalyst`、`eventAi`、`promptStore`、`reportAnalyst`；事件研判缓存 `ai/eventInsights.json` 见 `server/src/ai/eventAi.cpp:73-78`；提示词读取见 `server/src/ai/promptStore.cpp:26-33`。
  - `util/`：`titleAnalyzer` 为规则式标题分析（`server/include/util/titleAnalyzer.h:15-23`）；`titleMatcher` 定义归一化、相似度与合并阈值（`server/include/util/titleMatcher.h:15-18`，`autoMerge=0.90`、`suspect=0.60`），因此图中把「0.90 / 0.60」标在 util 行；使用时见 `server/src/event/eventManager.cpp:179,191,201`（0.90 直接合并，0.60~0.90 写 `duplicates.log`）。
  - `include/`：与 `src/` 目录同构的头文件，另有模板 `version.h.in`；CMake 用 `configure_file` 生成 `${CMAKE_BINARY_DIR}/generated/version.h`（`server/CMakeLists.txt:39,325-329`）。
- include/src 的对应边界（图中以「同构 + 少量 header-only」概括）：`ai/ analysis/ builder/ event/ util/` 的头/源同名成对；`include/api.h`、`include/api/base.h`、`include/api/manager.h`、`include/core/status.h` 仅头文件；`src/core/defaultConfig.cpp` 无同名头；`src/api/` 只有 `file.cpp`、`hot_news.cpp`。
- 构建依据：CMake 以 `GLOB_RECURSE` 收集 `src/*.cpp|*.c` 与 `include/*.h|*.hpp`（`server/CMakeLists.txt:396-397`），并创建单一可执行目标（`CMakeLists.txt:408-410`）；`build_number.txt` 存在，CMake 在配置阶段自动递增构建号（`CMakeLists.txt:305` 起）。
- 依赖：`nlohmann-json` / `spdlog` / `cpp-httplib[openssl]` 来自 `server/vcpkg.json` 与 `README.md:58`。

### data/prompts/（仓库内提示词模板）

- 实际目录只有 `README.md` + 6 个模板：`comment_system.md`、`comment_user.md`、`event_ai_system.md`、`event_ai_user.md`、`report_system.md`、`report_user.md`；角色对应「评论分析 / 事件研判 / 舆情简报」，见 `data/prompts/README.md:6-13`。
- 运行期从 `<dataPath>/prompts/<fileName>` 读取（`server/src/ai/promptStore.cpp:28`），不存在/不是普通文件/打开失败/为空/读取异常时回退内置默认（`promptStore.cpp:30-75`）；README 说明「每次调用前重新读取，改完不用重启」及「缺失时内置默认」（`data/prompts/README.md:3-4,17-18`）。
- 仓库 `data/` 下目前只有 `prompts/`（真实 `find data -maxdepth 3`），所以图中把 `data/prompts/` 作为仓库内模板单独列出，而运行期数据放在底部 `dataPath/`。

### docs/ · deploy/ · demo/comments/ · tools/ 与根目录

- `docs/` 当前有 `api-integration.md`、`backend-architecture.md`、交接/审计/进展文档、`flowcharts/`（本套图）、`screenshots/` 与第14~16周 docx/pdf；图中概括为「接口契约 · 架构 · 审计/交接 · flowcharts/」，未逐一点名。
- `deploy/` 当前文件：`README.md`、`windows/{build.bat,一键部署.bat,deploy.ps1,README.md}`、`linux/build.sh`、`baota/{guanlan.service,nginx-api.conf,README.md}`；对应图中「Windows 一键部署 · Linux / 宝塔 systemd」。
- `demo/comments/` 当前 5 个子目录：`collect-20261223/`、`collect-baidu-cctv/`、`collect-douyin/`、`collect-weibo/`、`collect-zhihu-bili/`，含真实评论 CSV、README 与部分 `.cjs` 采集/校验脚本；图中概括为「公开评论 CSV 样本与采集脚本/说明」。未采用旧 README 的「19 个 CSV / 1099 条」数字（目录已变化），图中也不写数量。
- `tools/` 当前只有 `build_frontend_report.py`、`docx_report_helpers.py` 两个辅助脚本，对应图中「报告构建辅助脚本（Python ×2）」。
- 根目录按实际存在绘制：`README.md`、`LICENSE`、`.github/workflows/build.yml`（另有 `AGENT_NOTES.md`、`.gitignore`、`.vscode/` 未画）；`dist/` 是 gitignore 的本地打包产物，不画。

### dataPath/（运行时数据目录，源码之外）

- 路径解析 `server/src/core/base.cpp:147-161`：优先 `NEWS_ANALYZER_DATA_DIR`，其次 `PLUGFOUNDRY_DATA_DIR`，否则 `defaultDataPath()`；Windows 为 `%LOCALAPPDATA%/PlugFoundry`，POSIX 为 `$HOME/.PlugFoundry`（`base.cpp:24,27,85-87`）；启动会创建目录（`base.cpp:160`；`main.cpp:157`）。图中沿用 `deploy/README.md:42-48` 与 `README.md:87` 的说明。
- 各运行时条目与源码位置：

  | 图中 chip | 源码依据 |
  | --- | --- |
  | `hotnews.json` | `server/src/api/hot_news.cpp:160-162,169`（`cachePath()` 与默认 `hotNewsCacheFile=hotnews.json`）；`server/src/core/defaultConfig.cpp:41` |
  | `events.json` | `server/src/event/eventManager.cpp:131-133`（`eventsFilePath()`） |
  | `corpus/<eventId>/<platform>.jsonl` | `server/src/api/file.cpp:24-28`（`fileApi::init` 将 root 设为 `<dataPath>/corpus`）；`server/include/api/file.h:15` 说明一行一条、只追加 |
  | `uploads/<jobId>.csv` | `server/src/analysis/analysisManager.cpp:121-122`（`uploadPath`） |
  | `commentInsights.json` | `server/src/analysis/analysisManager.cpp:66-68` |
  | `reports.json` | `server/src/builder/reportService.cpp:52-54` |
  | `ai/eventInsights.json` | `server/src/ai/eventAi.cpp:73-78` |
  | `prompts/*.md` | `server/src/ai/promptStore.cpp:28` |
  | `config.json` | `server/src/main.cpp:163`（`config.init(core::dataPath+"/config.json")`） |
  | `logs/log.txt` | `server/src/main.cpp:98-100`（`create_directories(core::dataPath+"/logs")` 与 `basic_file_sink_mt(".../logs/log.txt")`） |
  | `top10_pin.json`（备注，不占 chip） | `server/src/builder/eventsBuilder.cpp:107-111`：存在时替代实时 Top10 快照（演示冻结），删除恢复实时 |
  | `duplicates.log`（实际存在，图中未列） | `server/src/event/eventManager.cpp:135-140`：相似度 0.60~0.90 的待人工确认记录 |

- 部署后数据目录通常是 `dist/data`（Windows）或 `/www/wwwroot/guanlan.1class.top/data`（宝塔），见 `deploy/README.md:27-38,50-53`；图中只写「部署后与 frontend/ 同级」与仓库模板复制说明，未在 chip 中写死绝对路径。
- `data/prompts/*.md` 是随仓库分发的默认可编辑版本，部署时复制到实际运行数据目录的 `prompts/` 即启用（`data/prompts/README.md:19` 及 `README.md:120`）；图中底部备注按此表述。

## 3. 取舍与未展开项

- 按「不要罗列所有文件」的要求，只展开 3~5 个区域与关键子目录/文件；`server/include` 与 `server/src` 不逐文件连线，`include/api/*` 等少量 header-only 已在 server 脚注说明。
- 图中没有画运行行为/接口字段，因此 `docs/flowcharts/README.md` 列出的当前事实里，预警删除、评论无 200 条上限、`labels` 唯一全覆盖校验、`AIReportMaxTokens=20000`、模型名等不会出现在本图；本图没有使用任何旧接口/旧模型名/旧评论上限的表述，唯一涉及的阈值 0.90/0.60 已按 `titleMatcher.h:15-18` 与 `eventManager.cpp:179-203` 当前源码核对。
- `docs/`、`demo/comments/` 的子项只做文字概括，未逐文件展开（例如 `docs/` 的 docx/pdf、`demo/comments` 的每个 CSV）。`dist/`（本地打包产物、gitignore）未画；`duplicates.log`、`uploads/`、`logs/` 属于运行数据，图中只选了 `uploads/` 与 `logs/` 作为代表 chip，`duplicates.log` 仅在备注与本记录说明。
- 首次调用时若 `dataPath/prompts/` 下还没有模板，源码会回退内置默认（不是自动从仓库 `data/prompts/` 复制）；因此图中写「仓库模板 → 部署时复制到 dataPath/prompts/ 生效」，不暗示自动复制。

## 4. 验证记录（2026-12-31）

- 生成命令：`PYTHONIOENCODING=utf-8 <bundled-python> docs/flowcharts/_src/code_structure.py`（Python 3.14.6）。
  - 自检输出：`[build] shapes=67 texts=109 edges=2`；`[validation] scene + SVG + drawio checks: PASS`；`[png] 00-code-structure.png: 1600x900 (Edge exit 0)`。
  - 脚本自检项：所有文字估计宽度 ≤ 文本框宽度；文字框两两不重叠；正文文字位于 x64..1536、y130..835；所有字号 ≥ 11px。
- **lxml 复核**（lxml 6.1.3，`etree.parse`）：
  - SVG：根 `{http://www.w3.org/2000/svg}svg`，`viewBox="0 0 1600 900"`，`width=1600`、`height=900`；元素计数 `rect=67, path=4, text=109, image=0, foreignObject=0`（纯矢量，无位图/外链资源）；字号集合 `[11.5, 12, 12.5, 13, 15, 19, 20, 22, 36]`，最小 11.5px。
  - drawio：根 `mxfile`，diagram `('00-code-structure', 'guanlan-00-code-structure')`；`mxCell` 共 180（含 2 个 root 占位 + 176 个 vertex + 2 个 edge）；vertex = 67 个形状 + 109 个独立文字；id 全部唯一；两条 edge 的 `source`/`target` 均为存在的 vertex：`edge-api: card-frontend → card-server`、`edge-data: card-server → card-runtime`。
  - XML 解析无错误；形状 cell 的 `value` 为空、文字 cell 独立 `text;` 样式，便于在 draw.io 中分别拖动/编辑；连线使用绝对锚点 `exitX/exitY/entryX/entryY`。
- **PNG**：Edge headless（`C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 --window-size=1600,900 --screenshot=... --user-data-dir=<临时目录> file:///.../00-code-structure.svg`）退出码 0；Pillow 12.3.0 读取为 `1600×900 RGB`。用 `read_image` 人工查看最终 PNG：中文显示正常（Microsoft YaHei，无缺字/乱码），无文字重叠、无裁切/越界；前端→后端箭头标签 `/api/*` 居中且方向指向 server；后端→dataPath 箭头指向运行时卡片且标签可读；三列卡片的标题/正文/脚注与 chip 均完整。
- **QA 修订（2026-12-31，视觉 QA §6-1）**：页脚图号总数由 `00 / 05` 更正为 `00 / 06`（全套共 6 张图）。已修改 `_src/code_structure.py` 并重新生成 `.drawio` / `.svg` / `.png`；生成脚本自检仍为 `shapes=67 texts=109 edges=2` 且 PASS，Edge 退出码 0，Pillow 复核 PNG 仍为 `1600×900 RGB`。lxml 复核：SVG 与 drawio 中均存在页脚文本「图 00 · 代码目录结构 · 00 / 06」且不再含「00 / 05」；SVG `viewBox="0 0 1600 900"`、`image=0/foreignObject=0`，drawio 两条 edge 的 source/target 不变。`read_image` 目检最终 PNG，页脚右下清晰显示 `00 / 06`，其余版面正常。
- 已知不足：环境无 draw.io 桌面/网页编辑器，未对 `.drawio` 做实际渲染截图；已用 lxml 验证 mxfile 结构、顶点/边数量、边 source/target、文本 cell 与字号，`.svg` 与 `.png` 则为实际渲染目检。若后续模块目录或文件改名，修改 `_src/code_structure.py` 中的 `frontend_rows` / `server_rows` / `docs_rows` / `chips` 后重新运行即可同步三份产物。
