# 观澜 GUANLAN · 前后端对接文档



| 项目 | 内容 |

| --- | --- |

| 文档版本 | v1.6 |

| 更新日期 | 2026-12-28 |

| 对应前端 | v1.4.0（第17周收尾 + 删除预警同步：Top10 过滤、评论全量模型分析、AI 简报异步 job；前端已移除预警页/入口） |

| 对接方式 | HTTP + JSON（UTF-8），前端为纯静态站点 |

| 后端现状 | `server/` 为 C++23（CMake + vcpkg）工程，已实现本契约的 A1–A4、A6–A10、O1–O3、R1（异步生成 + 任务轮询）及事件/评论/简报的模型接入；**预警功能与 `/api/alerts`、`PATCH /api/alerts/{id}`（原 A5 / R2）已于 v1.6 删除**；仅 `/api/hot-topics`（R3）仍未实现（404） |



> 本文档以**前端现有代码的实际依赖**为准，定义后端需要提供的接口、字段与行为。前端不包含任何服务端逻辑，后端按本文实现即可完成联调。

>

> v1.4 起同步了后端已实现的口径（数值单位、字段取舍、运维接口与错误码）。v1.5（2026-12-23）同步第17周收尾与模型接入：Top10 过滤与 `scope=all`、评论取消大小/行数限制并全量送 4M 评论模型、评论洞察持久化、流式 token 估算字段、AI 舆情简报异步 job。v1.6（2026-12-28）同步第17周后续：**删除预警功能、`/api/alerts` 与 `pendingAlerts`，前端同步移除预警页/入口**；`GET /api/events/{id}` 的 `comments` 取消 200 条上限；评论模型 `labels` 增加唯一全覆盖校验与重试；`/api/sources` 静态文案同步为当前 AI 能力。其余第17周内容沿用 v1.5（见 §14、§15）；仍存在的真实差异集中记录在第 10 节。

>

> 前端侧代码位置：数据访问层 [`frontend/assets/js/api.js`](../frontend/assets/js/api.js)，接口配置 [`frontend/assets/js/config.js`](../frontend/assets/js/config.js)，页面与字段消费 [`frontend/assets/js/app.js`](../frontend/assets/js/app.js)。阶段一已删除内置演示数据文件。



---



## 1. 概览



### 1.1 架构



```text

┌────────────────────────┐        HTTP/JSON         ┌────────────────────────────┐

│  前端静态站点（本仓库）│  GET  /api/overview ...  │  C++ 后端（server/）       │

│  index.html + assets/* │ ───────────────────────▶ │  ① 定时采集公开热榜       │

│  Hash 路由 / 手写 SVG  │ ◀─────────────────────── │  ② 标题归一化 / 事件归并  │

│  localStorage 页面状态 │      JSON（UTF-8）       │  ③ CSV 语料分析 / 规则标注│

└────────────────────────┘                          └────────────────────────────┘

```



- 前端无构建步骤、无 npm 依赖、无第三方 CDN，整个 `frontend/` 目录可直接静态托管。

- 前端通过 `window.GUANLAN_CONFIG.API_BASE` 决定请求发往哪里：留空即同域 `/api/...`。

- 后端未就绪或接口失败时，前端对应区块显示空态 / 错误提示，页面不会白屏，也不会混入示例数据（详见第 8 节）。



### 1.2 部署形态（二选一）



| 形态 | 说明 | 前端配置 |

| --- | --- | --- |

| **同域（推荐）** | C++ 服务同时托管静态文件与 `/api/*` | `API_BASE: ""` |

| 分离部署 | 前端放 Nginx / 对象存储，后端独立域名 | `API_BASE: "https://api.yourdomain.test"`（需配置 CORS，见第 7 节） |



> 仓库内的两种部署说明见 [`deploy/README.md`](../deploy/README.md)：Windows 一键打包（[`deploy/windows/README.md`](../deploy/windows/README.md)）与 Ubuntu + 宝塔反向代理（[`deploy/baota/README.md`](../deploy/baota/README.md)）。



### 1.3 联调前置



1. 前端已移除内置演示数据与 `USE_MOCK` 开关：页面会直接请求后端接口，接口失败时显示空态或错误提示，不会出现示例数据。

2. 确认 `API_BASE` 与 `TIMEOUT`：



```js

window.GUANLAN_CONFIG = {

  API_BASE: "",      // 同域留空；跨域填完整地址，例如 "https://api.yourdomain.test"

  TIMEOUT: 8000,     // 常规接口超时（毫秒）

  // ...

};

```



3. 用 HTTP 方式打开前端（`file://` 下 `fetch` 的 Origin 为 `null`，接口与上传都会被拦截）。推荐：



```bash

cd frontend

python -m http.server 8080

# 浏览器访问 http://127.0.0.1:8080

```



---



## 2. 通用约定



### 2.1 请求



| 项 | 约定 |

| --- | --- |

| 协议 | HTTP/1.1（HTTP/2 亦可，前端无特殊要求） |

| 方法 | `GET` 读取、`POST` 上传 / 手动刷新 / 创建简报任务；`PATCH` 当前无业务接口（未匹配的 `/api/*` 返回 `404`） |

| 路径前缀 | `/api`（与 `config.js` 的 `ENDPOINTS` 完全一致，后端不要改动路径） |

| 请求头 | `Accept: application/json`；上传为 `multipart/form-data` |

| 字符编码 | 请求与响应均为 UTF-8（不带 BOM，中文不要转义成 `\uXXXX` 也可以，前端两种都支持） |

| 鉴权 | 课程演示阶段**无鉴权**；预留 `Authorization` 头扩展 |

| 分页 | 无。列表接口一次性返回全部（当前数据量足够） |



### 2.2 响应



| 项 | 约定 |

| --- | --- |

| `Content-Type` | `application/json; charset=utf-8` |

| 顶层结构 | **直接返回对象或数组**，不要包 `{ "code": 0, "data": ... }` |

| 字段命名 | `camelCase`（前后端字段名保持一致） |

| 数组 | 空列表必须返回 `[]`，**禁止返回 `null`**（前端会直接 `.map/.filter`） |

| 数字 | 必须是 JSON `number`，禁止返回字符串（前端会做 `toFixed`、除法、求和） |

| 百分比 | 取值 `0`–`100` 的数字，**不要带 `%` 号** |

| 空值 | 可选字段可省略，但必填字段必须存在；不要用 `-` 之类的占位符代替数字 |

| 额外字段 | 前端会忽略未使用的字段，可自由扩展 |

| 缓存 | 后端对所有响应设置 `Cache-Control: no-store`，联调不会读到旧数据 |



### 2.3 时间与展示字符串



前端把若干时间字段当作**可直接展示的中文文本**，同时部分排序逻辑会解析它们，因此格式必须统一：



| 字段 | 格式 | 示例 | 前端用途 |

| --- | --- | --- | --- |

| `event.time` | `刚刚` / `N 分钟前` / `N 小时前` / `N 天前`（≥7 天为 `M月D日`） | `3 小时前` | 事件卡片、热点榜展示；事件列表「按最新」排序会解析其中的数字与单位 |

| `event.firstSeen` | `今天 HH:mm` / `昨天 HH:mm` / `M月D日 HH:mm` | `昨天 21:10` | 详情页「首发」 |

| `timeline[].time` | `HH:mm` | `10:30` | 详情页议题演化 |

| `report.date` | `M月D日` | `12月6日` | 简报刊头、Markdown 导出 |

| `report.dateShort` | `MM/DD`（两位月份） | `12/06` | 归档日期块、下载文件名 |

| `report.weekday` | `星期X` | `星期六` | 简报刊头 |

| `analysis.*.completedAt` | `HH:mm` | `15:42` | 导入历史、解锁条 |



> `event.time` 若不符合上述格式，列表「按最新」会把该事件排到最后（解析失败返回固定大值），但不会报错。

>

> `event.firstSeen` 与 `event.time` 都由后端转成展示文本；`timeline[].time` 由 `rankHistory` 中的时间生成（`HH:mm`）；`report.*` 由异步简报 job 生成归档（见 4.6 / 5.11）。



### 2.4 单位



| 字段 | 单位 | 说明 |

| --- | --- | --- |

| `overview.volume`、`overview.scanned` | **条** | 本次抓取到的热榜条目总数（各平台当日快照条数之和），整数；不是全网声量；前端按千分位展示 |

| 总览 `trend.total[]`、`trend.negative[]`、`trend.peak`、`trend.sum` | **条** | 整数；该小时 / 该日窗口内抓取条目数之和 |

| 事件 `trend.total[]`、`trend.peak`、`trend.sum`（含详情内联 24h 趋势） | **次** | 整数；「在榜次数」，每次刷新出现在榜上计 1，不是声量 |

| `event.heat` | **条** | 前端格式化为 `128.6万`；后端当前不返回，缺失时展示排名 `#12` |

| `source.count` | **条** | 前端格式化为 `48.9万` |



> v1.4 起趋势数值统一为**整数**：总览 `trend` 的单位是「条」，事件趋势的单位是「次」。前端 v1.4.0 已同步「条 / 次」单位与千分位格式：总览图例与提示为「条」、事件详情趋势提示为「次」，不再出现「万条 / 万」。



---



## 3. 接口总览



| 编号 | 方法 | 路径 | 调用页面 / 时机 | 是否必需 |

| --- | --- | --- | --- | --- |

| A1 | `GET` | `/api/overview?range=24h\|7d\|30d` | 总览页首屏、切换时间范围；简报页也会调用 | **必需** |

| A2 | `GET` | `/api/events` | 总览页、事件列表、事件详情（关联事件）、简报页（默认 `scope=top10`）；数据导入页与全局搜索用 `scope=all` | **必需** |

| A3 | `GET` | `/api/events/{id}` | 事件详情页 | **必需** |

| A4 | `GET` | `/api/events/{id}/trend?range=24h\|7d\|30d` | 详情页切换时间范围 | **必需** |

| A6 | `GET` | `/api/sources` | 总览页信源分布、数据与模型页 | **必需** |

| A7 | `GET` | `/api/reports` | AI 简报页归档列表 | **必需** |

| A8 | `POST` | `/api/analysis/comments` | 上传评论 CSV（multipart） | **必需** |

| A9 | `GET` | `/api/analysis/jobs/{jobId}` | 上传后轮询分析进度（含流式 `streamText` / `streamChars` / `streamTokens` / `streamThinkingTokens` 与 `insight`，见 5.9） | **必需** |

| A10 | `GET` | `/api/keywords?range=24h\|7d\|30d` | 总览页「高频关键词」，按时间范围请求 | **必需** |

| R1a | `POST` | `/api/reports/generate` | 创建 AI 舆情简报任务（简报页「生成新简报」已调用，返回 202 + `jobId`） | **必需（已实现）** |

| R1b | `GET` | `/api/reports/jobs/{jobId}` | 轮询简报生成进度与流式 token 估算（每 600ms，最长约 11 分钟） | **必需（已实现）** |

| R3 | `GET` | `/api/hot-topics` | 公开热搜榜原始快照（未实现，返回 404；页面用 `/api/events` 与 `/api/hotnews` 代替） | 预留 |

| O1 | `GET` | `/api/hotnews` | 前端顶栏/侧栏同步时间、刷新状态与运维排查看板（见 7.3；前端会调用） | 可选 |

| O2 | `POST` | `/api/hotnews/refresh` | 前端事件页「刷新」按钮与运维手动触发一次热榜刷新（见 7.3） | 可选 |

| O3 | `GET` | `/api/ai/status` | 前端总览/事件页事件 AI 研判进度条（每 3s 轮询，见 5.10.1） | 可选 |



> 路径中的 `{id}` 由前端 `encodeURIComponent` 编码；`{jobId}` 同理。后端事件 id 形如 `e-20261214-001`（按天重置序号）；评论分析任务 `jobId` 形如 `job_20261214_001`；简报生成任务 `jobId` 形如 `rjob_20261223_001`。前端按字符串处理即可，不要依赖具体格式。



### 3.1 页面 → 接口映射



| 页面（Hash 路由） | 请求的接口 | 关键字段 |

| --- | --- | --- |

| `#/dashboard` | A1 / A2 / A6 / A10 / O1 / O3 | `overview.*`（KPI 用 `activeTop10`，右下角小字显示过滤前 `active`）、`trend`、Top10 事件与 `ai`、`sources`、`keywords`、同步时间、AI 研判进度 |

| `#/events` | A2 / O1 / O3 / A2(`scope=all`，关键词搜索时) | Top10 事件列表（前端本地筛选/排序）；输入搜索词后加载全量事件库 |

| `#/events/:id` | A2 / A3 / A4 / O3 | 事件完整对象、`comments`、`trend`、`timeline`、`related`、`corpus`、`ai`、`commentInsight` |

| `#/reports` | A1 / A2 / A7 / R1a / R1b | 指标 + 热点事件 + 归档 + 异步生成 job 进度与结果（不再本地模拟） |

| `#/import` | A2(`scope=all`) / A8 / A9 | 全量事件下拉框、评论 CSV 上传、分析任务进度、流式摘要与本地记录 |

| `#/sources` | A6 | `sources` / `pipeline` / `models` |



> **v1.6 编号说明**：预警功能已整体删除，原 `A5`（`GET /api/alerts`）与 `R2`（`PATCH /api/alerts/{id}`）不再存在于契约，编号不复用（避免与历史文档/交接中的引用错位）；`A6`–`A10` 与 `R3` 保持原编号。前端已同步移除 `#/alerts` 预警页、侧栏/顶栏预警入口与铃铛角标、`/api/alerts` 请求以及 `localStorage` 的预警状态；访问 `#/alerts` 会按未知路由回退到 `#/dashboard`。简报页与总览页不再展示或请求预警信息。原 §4.4（Alert 数据模型）与 §5.5（`GET /api/alerts`）已删除，其余小节编号保持不变以兼容既有引用。



---



## 4. 数据模型



### 4.1 Overview（总览指标）



`GET /api/overview` 返回：



| 字段 | 类型 | 必填 | 说明 |

| --- | --- | --- | --- |

| `volume` | number | 是 | 本次抓取到的热榜条目总数（各平台当日快照条数之和），整数；**不是全网声量** |

| `volumeDelta` | number | 否 | 较上一周期变化（百分比）；后端当前不返回 |

| `negative` | number | 是 | 负面占比（0–100 整数），基于标题用词估计 |

| `negativeDelta` | number | 否 | 负面占比变化（百分点）；后端当前不返回 |

| `active` | number | 是 | 活跃议题数（最近 1 天出现过的事件数，**过滤前**；前端右侧小字用） |

| `activeTop10` | number | 是 | **过滤后**活跃议题数：当前最新快照各平台前 10 名对应的事件数（按事件去重，等于 `GET /api/events` 默认返回的长度） |

| `activeDelta` | number | 否 | 活跃议题变化（个）；后端当前不返回 |

| `health` | number | 是 | 舆情健康度 0–100：`clamp(100 - 2 × negative, 0, 100)` |

| `healthLabel` | string | 是 | 健康度标签：≥80 `总体平稳`、≥60 `需要关注`、≥40 `情绪波动`，否则 `风险上升` |

| `positive` | number | 是 | 正面占比（0–100 整数），基于标题用词估计 |

| `neutral` | number | 是 | 中性占比（0–100 整数），基于标题用词估计 |

| `scanned` | number | 是 | 与 `volume` 相同（同一份快照），用于首屏「本次抓取」文案 |

| `trend` | Trend | 是 | 与请求的 `range` 对应；**无历史快照时返回空对象 `{}`**（前端显示空态） |



口径说明：



- `positive` / `neutral` / `negative` 是**基于标题用词的估计**，不是全量语料分析：标题极性 ≤ -30 记为负面、≥ 30 记为正面、其余为中立；三者分别取整（`neutral = 100 - positive - negative`），因此和为 100。

- `health` 只由 `negative` 推导，不引入传播速度、意见领袖等不可得指标。



### 4.2 Trend（趋势）



| 字段 | 类型 | 必填 | 说明 |

| --- | --- | --- | --- |

| `labels` | string[] | 是 | 横轴标签，按时间升序。`24h` 为 24 个 `HH:00` 小时桶；`7d` / `30d` 为 7 / 30 个 `MM/DD` 日桶 |

| `total` | number[] | 是 | 整数序列，长度与 `labels` 一致；总览为「条」，事件为「在榜次数」 |

| `negative` | number[] | 否 | 整数序列（负面条数，标题估计）；总览返回，事件趋势不返回；前端当前不绘制该曲线 |

| `peak` | number | 是 | `total` 的最大值（整数） |

| `peakIndex` | number | 是 | 峰值在数组中的下标（0 起）；全 0 时为 0 |

| `sum` | number | 是 | `total` 之和（整数） |



> `labels` 与 `total` 长度必须一致，否则图表会错位；若返回 `negative`，长度也必须一致。`peak` 不必由前端计算，但必须与 `total[peakIndex]` 一致。

>

> **无数据时整体返回 `{}`**（不是 `null`，也不是全 0 序列）：总览在 `hotnews.json` 没有 `history` 时如此；事件在 `rankHistory` 为空时如此。前端把 `{}` 当作「暂无趋势数据」。



### 4.3 Event（事件）



列表接口返回 Event 数组；详情接口返回单个 Event，并可附带 `comments`、`trend`。



| 字段 | 类型 | 必填 | 说明 |

| --- | --- | --- | --- |

| `id` | string | 是 | 事件唯一标识，形如 `e-20261214-001`（按天重置序号），URL 安全 |

| `title` | string | 是 | 事件标题（首次出现的那条原始标题） |

| `category` | string | 否 | 标题规则分类，固定枚举：`科技` / `娱乐` / `社会` / `财经` / `体育` / `教育` / `健康` / `国际`；未命中时不返回，前端不显示分类标签 |

| `risk` | string | 否 | 风险等级中文；**当前不返回**（无模型判定），前端不显示风险徽标 |

| `riskLevel` | string | 否 | 风险等级代码 `high` / `medium` / `low`；**当前不返回** |

| `heat` | number | 否 | 监测热度（条）；**当前不返回**，前端回退展示 `rank` |

| `rank` | number | 否 | 最新一次上榜排名（1 起），来自 `rankHistory` 末项；为 0 时不返回。默认 Top10 列表（含 `scope=top10`）中 `rank` 等于当前快照的 `topRank` |

| `topRank` | number | 否 | 仅在 `/api/events` 的 Top10 列表（无参默认或 `scope=top10`）返回：当前最新快照中该事件的排名（1~10）；此时 `rank` 也等于它、列表按 `topRank` 升序。`scope=all`、`withinDays` 窗口列表与详情不返回 |

| `heatDelta` | number | 否 | 热度变化百分比；后端当前不返回 |

| `sentiment` | object | 否 | `{ positive, neutral, negative }`（百分比整数）；**仅详情且该事件有评论语料时返回**，按落盘评论的 `score` 以 ±0.30 规则聚合（模型/规则标注均按 score 统计）；列表不返回，前端在其他情况隐藏情感条 |

| `stance` | object | 否 | `{ support, neutral, question }`（百分比整数）；**仅详情且该事件有评论语料时返回**，按落盘评论的 `stance` 聚合；列表不返回 |

| `sources` | string[] | 否 | 平台展示名数组（如 `微博` / `B 站` / `央视新闻`），按事件出现过的平台去重 |

| `time` | string | 否 | 相对时间，格式见 2.3，由 `lastSeen` 计算 |

| `firstSeen` | string | 否 | 首发时间展示文本：`今天 HH:mm` / `昨天 HH:mm`，更早为 `M月D日 HH:mm`（格式见 2.3） |

| `summary` | string | 否 | 事件摘要：取热榜正文清洗后的文本（换行/连续空白折叠为单个空格并去首尾空白，最多保留前 160 个字符，超出按 UTF-8 字符边界截断并追加 `…`）；来源无正文时（如百度）不返回。列表与详情均返回 |

| `url` | string | 否 | 原文链接，来自热榜条目 `url`；无值时不返回。列表与详情均返回 |

| `keywords` | string[] | 否 | 标题抽词（≤5 个） |

| `ai` | object | 否 | 事件 AI 研判（见 4.3.1），已接入：后台为当前快照 Top10 候选（`AIEventTopN` 默认 60 覆盖全部）生成并缓存，列表与详情在有缓存时返回；尚未缓存时省略，前端显示「暂无 AI 研判」 |

| `metrics` | object | 否 | 仅详情返回 `{ platforms }`，见 4.3.2；列表不返回 |

| `timeline` | array | 否 | 仅详情返回，议题演化节点（见 4.3.3），由 `rankHistory` 生成、按时间升序；列表不返回 |

| `comments` | array | 否 | 仅详情返回，该事件语料的**全部评论**（v1.6 起取消 200 条上限）、按 `likes` 降序；无语料时 `[]`。前端展示时对 `user` 打码（见 4.3.4） |

| `related` | string[] | 否 | 仅详情返回，最多 2 个其它事件 id，按关键词 Jaccard 相似度（0.65）与标题 2-gram Jaccard 相似度（0.35）加权从高到低排序（同分按 id 升序）；至少共享一个关键词或标题足够相似才入选；无关联时为 `[]`；列表不返回 |

| `corpus` | object | 否 | `{ count, platforms }`：该事件已导入的语料条数与各平台条数（`platforms` 为 `{平台码: 条数}`）；无语料时不返回 |

| `commentInsight` | object | 否 | 仅详情返回；该事件最近一次评论分析持久化的洞察（`data/commentInsights.json`），字段见 4.3.6；尚未分析过时不返回。前端详情页优先用它展示评论洞察，`localStorage` 旧记录只作兜底 |

| `trend` | Trend | 否 | 仅详情内联 24h 趋势；`rankHistory` 为空时 `{}` |



> 事件由热榜标题归并而来：同标题跨平台、轻微改写会并入同一事件；`id` 在首次出现时生成，之后标题改名也不变（详见 [`backend-architecture.md`](backend-architecture.md)）。

>

> Top10 列表按 `topRank` 升序返回；`scope=all` / `withinDays` 列表按最新排名（`rank`）升序返回，`rank` 缺失的事件排在最后。



#### 4.3.1 `ai` 对象



| 字段 | 类型 | 必填 | 说明 |

| --- | --- | --- | --- |

| `headline` | string | 是 | 一句话研判标题 |

| `summary` | string | 是 | 研判正文 |

| `insights` | string[] | 是 | 关键信号列表，**至少 1 条**（详情页与简报取 `insights[0]`） |

| `suggestions` | string[] | 是 | 建议动作，至少 1 条 |

| `confidence` | number | 是 | 置信度（0–100 整数），前端加 `%` |

| `responseWindow` | string | 是 | 建议响应窗口，如 `24 小时` |

| `source` | string | 是 | `model`（模型生成）或 `rules`（规则模板降级；前端显示「规则版」） |

| `generatedAt` | string | 是 | 生成时间 `YYYY-MM-DD HH:MM:SS` |



> 已实现（第16周接入，第17周调整候选与默认值）：`ai` 由事件 AI 后台服务生成并缓存（`data/ai/eventInsights.json`，结构 `{model, updatedAt, items}`）。候选固定为当前快照各平台前 10 对应的事件（与默认 `/api/events` 同集合，最多 60 个），再截前 `AIEventTopN` 个（默认 60，即覆盖全部候选；-1=全部候选；0=关闭），后台并发 `AIEventConcurrency`（默认 15）。模型失败/解析失败时写入 `source: "rules"` 的规则模板版，下一轮整点调度会重试；模型调用参数为 `chat()` 非流式、`max_tokens=900`、`temperature=0.4`。没有缓存的事件不返回 `ai`，前端显示「暂无 AI 研判」。总览页/事件页在 `enabled=true` 且 `pending>0 || running>0` 时每 3 秒轮询 `GET /api/ai/status` 显示进度条。



#### 4.3.2 `metrics` 对象



| 字段 | 类型 | 必填 | 说明 |

| --- | --- | --- | --- |

| `platforms` | number | 否 | 覆盖平台数（`sources` 的长度）；仅详情返回，`sources` 为空时不返回 |

| `mood` | string | 否 | 平均情绪值；**当前不返回**（标题级估计见总览 `negative`） |



> `speed`（传播速度）与 `kols`（意见领袖）已从前端移除：热榜数据不提供作者与传播速度，返回也会被忽略。



#### 4.3.3 `timeline[]` 元素



| 字段 | 类型 | 必填 | 说明 |

| --- | --- | --- | --- |

| `day` | number | 是 | 相对天数：`0` 今天、`-1` 昨天、`-2` 前天；更早的值会渲染为 `M/D` |

| `time` | string | 是 | `HH:mm` |

| `label` | string | 是 | 节点标签：`首发` / `峰值` / `扩散` / `最新` / `回落`（`峰值` 会高亮；`回应` / `转向` 为预留标签） |

| `desc` | string | 是 | 节点说明 |



数组顺序按「从早到晚」渲染。



> 后端由 `rankHistory` 生成 `timeline`，按时间升序：最早一条为 `首发`；`rank` 最小（名次最高）的一条为 `峰值`，若与首发是同一条则不重复；后续首次出现的新平台为 `扩散`；最后一条若未被前述节点占用，则名次较此前最佳名次下滑时标为 `回落`，否则标为 `最新`。每条历史记录最多生成一个节点（优先级 `首发` > `峰值` > `扩散` > `最新` / `回落`）；`rankHistory` 为空时回退用 `firstSeen` 生成 `首发`，单点事件至少 1 个节点。

>

> `day` 为节点时间相对**今天本地日期零点**的整数天数差（`0` 今天、`-1` 昨天、`-2` 前天，更早为更小的负整数）；`desc` 写平台展示名与排名，如 `微博 · 排名 #3`。



#### 4.3.4 `comments[]` 元素



| 字段 | 类型 | 必填 | 说明 |

| --- | --- | --- | --- |

| `user` | string | 否 | 用户名（CSV 原值，不加 `@`）；缺列时为空串。**前端展示时统一打码**：去掉开头 `@`/`＠` 后取首字符 + `***`；单字符昵称整体显示 `***`，空值显示 `匿名`（原始值仍随接口返回，前端不做持久化脱敏） |

| `platform` | string | 是 | 平台展示名（CSV 原值，如 `微博`）；缺列时为 `未知平台` |

| `platformCode` | string | 是 | 存储用平台码：`weibo` / `zhihu` / `douyin` / `bilibili` / `baidu` / `cctv` / `xhs` / `other` |

| `time` | string | 否 | 评论时间原文（CSV 原值，未做相对化） |

| `text` | string | 是 | 评论正文（前端已做 HTML 转义） |

| `likes` | number | 是 | 点赞数（整数，非数字按 0） |

| `stance` | string | 是 | 立场：`support` / `neutral` / `question`。默认由 `score` 规则映射；评论 AI 分析成功时被模型标签覆盖（见 `labelSource`） |

| `score` | number | 是 | 情感分 `-1`–`1`（前端保留 2 位小数并加正负号）。默认 `词表极性 / 100`；模型成功标注时写模型返回的 `score`（截断到 ±1） |

| `labelSource` | string | 是 | 该条评论标签来源：`model`（模型标注）或 `rules`（规则版）。模型成功时须唯一覆盖本批全部评论并标 `model`；AI 未启用/失败/超预算/重试后仍未全覆盖时，整批保留规则值并标 `rules` |

| `batchId` | string | 是 | 导入批次，形如 `b_job_20261214_001` |

| `tag` | string | 否 | 议题标签；**当前后端不返回**（契约保留字段，前端缺失时只渲染正文） |



> 标签口径：默认规则映射为 `score ≤ -0.30` → `question`（质疑）、`score ≥ 0.30` → `support`（支持）、其余 `neutral`（负面为负分）。当评论 AI 分析成功（默认 `AICommentEnabled=true` 且模型可用）时，服务端要求 `labels` 用唯一 `index` 覆盖本批全部评论（遗漏、重复或越界即判该次返回不合规并重试）；通过校验后逐条 `sentiment` / `score` / `stance` 覆盖规则值并写 `labelSource: "model"`。AI 未启用、失败、超时/超预算或重试耗尽仍未全覆盖时保留规则值并写 `labelSource: "rules"`。前端对 `labelSource === "rules"` 的评论标「规则版」，`insight.source === "rules"` 时观点摘要标「规则版观点摘要」，不要笼统宣称全部为模型识别。详情 `sentiment` / `stance` 聚合按落盘后的 `score` / `stance` 统计。



#### 4.3.5 事件对象示例



```json

{

  "id": "e-20261214-001",

  "title": "多所高校试点“无手机课堂”，必要之举还是形式主义？",

  "category": "教育",

  "keywords": ["无手机课堂", "形式主义", "成人自主权"],

  "rank": 3,

  "sources": ["微博", "知乎", "B 站"],

  "time": "2 小时前",

  "firstSeen": "昨天 21:10",

  "summary": "多所高校试点“无手机课堂”，……",

  "url": "https://news.yourdomain.test/news/123",

  "corpus": { "count": 1284, "platforms": { "weibo": 860, "zhihu": 424 } },

  "timeline": [

    { "day": -1, "time": "21:10", "label": "首发", "desc": "微博 · 排名 #8" },

    { "day": 0, "time": "09:15", "label": "峰值", "desc": "微博 · 排名 #3" },

    { "day": 0, "time": "11:30", "label": "扩散", "desc": "知乎 · 排名 #5" },

    { "day": 0, "time": "14:02", "label": "回落", "desc": "微博 · 排名 #6" }

  ],

  "related": ["e-20261214-007", "e-20261213-021"],

  "ai": { "headline": "……", "summary": "……", "insights": ["……"], "suggestions": ["……"], "confidence": 78, "responseWindow": "24 小时", "source": "model", "generatedAt": "2026-12-23 10:02:11" },

  "comments": [

    {

      "user": "青石巷口",

      "platform": "微博",

      "platformCode": "weibo",

      "time": "2026-12-14 14:02:00",

      "text": "不反对课堂管理，但把成年人当高中生管，真的合适吗？",

      "likes": 1286,

      "stance": "question",

      "score": -0.72,

      "labelSource": "model",

      "batchId": "b_job_20261214_001"

    }

  ],

  "commentInsight": {

    "eventId": "e-20261214-001",

    "batchId": "b_job_20261214_001",

    "jobId": "job_20261214_001",

    "summary": "……",

    "keywords": ["……"],

    "keyFindings": ["……"],

    "positive": 42,

    "neutral": 28,

    "negative": 30,

    "source": "model",

    "model": "subq-savant-1.4-free",

    "sampleCount": 1284,

    "generatedAt": "2026-12-14 15:42:10"

  },

  "trend": {

    "labels": ["15:00", "16:00", "17:00"],

    "total": [3, 5, 4],

    "peak": 5,

    "peakIndex": 1,

    "sum": 12

  },

  "metrics": { "platforms": 3 }

}

```



> 示例仅展示 3 个数据点；实际 `24h` 趋势为 24 个点，`labels` / `total` 等长。示例为详情对象（含 `ai` / `commentInsight` 等可选字段）；`topRank` 仅 Top10 列表返回，`timeline` / `related` / `comments` / `commentInsight` / `metrics` 仅详情返回，`ai` 列表与详情均可能返回。



#### 4.3.6 `commentInsight` 对象（详情，评论洞察持久化）



`GET /api/events/{id}` 在该事件至少完成过一次评论分析时返回（持久化于 `data/commentInsights.json` 的 `items[eventId]`，进程重启仍在）；按事件保存最近一次分析结果。字段：



| 字段 | 类型 | 必填 | 说明 |

| --- | --- | --- | --- |

| `eventId` | string | 是 | 事件 id |

| `batchId` | string | 是 | 该次分析写入的语料批次，形如 `b_job_20261223_001` |

| `jobId` | string | 是 | 评论分析任务 id |

| `summary` | string | 是 | 观点摘要。模型版 150~250 字；规则版为「规则版分析：共 N 条评论，正面 x 条、中立 y 条、负面 z 条。」 |

| `keywords` | string[] | 是 | 3~6 个关键词（模型版；规则版为 `[]`） |

| `keyFindings` | string[] | 是 | 3~5 条关键发现，每条一句话（模型版；规则版为 `[]`） |

| `positive` / `neutral` / `negative` | number | 是 | 百分比整数（合计 100）。模型版按模型标注的评论情感计数换算，规则版按规则 `score` 以 ±0.30 计数换算；两者都不只是条数 |

| `source` | string | 是 | `model` 或 `rules`（规则降级） |

| `model` | string | 是 | 模型版为评论模型名（默认 `subq-savant-1.4-free`）；规则版为空串 |

| `sampleCount` | number | 是 | 该次任务实际新增写入语料的评论条数（去重后） |

| `generatedAt` | string | 是 | 写入时间 `YYYY-MM-DD HH:MM:SS` |



> 前端详情页优先使用 `event.commentInsight` 展示评论洞察（`source: "rules"` 时标「规则版」）；`localStorage` 中的旧摘要记录仅作兜底。上传任务 `done` 时 job 的 `insight` 字段不含 `eventId` / `batchId` / `jobId` / `model` / `sampleCount` / `generatedAt`，其余字段一致（见 4.7）。



### 4.5 Source / Pipeline / Model（数据与模型）



`GET /api/sources` 返回：



```json

{

  "lastSync": "16:30",

  "sources": [

    {

      "name": "微博",

      "count": 51,

      "share": 18,

      "status": "正常",

      "latency": "0.4s",

      "tone": "weibo"

    }

  ],

  "pipeline": [

    {

      "n": "01",

      "title": "热搜聚合",

      "tech": "公开热榜 API · 定时任务",

      "desc": "按配置间隔拉取公开热榜，保留快照、来源与抓取时间。"

    }

  ],

  "models": [

    {

      "icon": "target",

      "title": "事件抽取",

      "desc": "把多平台热榜标题归并为事件，并记录平台与排名轨迹。",

      "tag": "相似度 + 别名表",

      "value": "规则版"

    }

  ]

}

```



> 示例中 `sources` / `pipeline` / `models` 各只列 1 项；实际 `sources` 最多 6 个平台、`pipeline` 固定 5 条、`models` 固定 4 条。



字段约束：



| 对象 | 字段 | 类型 | 必填 | 说明 |

| --- | --- | --- | --- | --- |

| `sources[]` | `name` | string | 是 | 渠道名称 |

| | `count` | number | 是 | 当日条数（条） |

| | `share` | number | 是 | 占比（0–100 整数，四舍五入；合计可能不为 100），用于进度条宽度 |

| | `status` | string | 是 | 状态文本，如 `正常` |

| | `latency` | string | 是 | 延迟展示文本，如 `1.2s` |

| | `tone` | string | 是 | 配色键：`weibo` / `douyin` / `baidu` / `zhihu` / `cctv` / `bili`；未知值会显示为灰色 |

| `pipeline[]` | `n` | string | 是 | 序号，`01`、`02`… |

| | `title` | string | 是 | 步骤名 |

| | `tech` | string | 是 | 技术说明 |

| | `desc` | string | 是 | 补充说明 |

| `models[]` | `icon` | string | 是 | SVG 图标名，见下 |

| | `title` | string | 是 | 能力名 |

| | `desc` | string | 是 | 能力说明 |

| | `tag` | string | 是 | 技术路线标签 |

| | `value` | string | 是 | 展示文本；由 `sourcesBuilder.cpp` 固定返回，当前有 `规则版` / `模型版` / `需人工复核`，**不要填准确率百分比**（没有标注测试集） |



`icon` 可用值（来自 `index.html` 的图标 sprite）：`target`、`heart`、`sparkles`、`shield`、`globe`、`zap`、`users`（内部映射为 `user`）、`trend-up`、`message`、`layers`、`flame`、`clock`。使用不存在的名字将渲染为空图标。



> `lastSync` 为最近一次成功快照的 `HH:MM`；无快照时为空串（前端显示 `—`）。

>

> `sources` 来自实时热榜状态，最多 6 个平台（百度热搜 / 微博 / 知乎 / B 站 / 抖音 / 央视新闻），`status` 为 `正常` / `异常`；`pipeline` 固定 5 条、`models` 固定 4 条，缺失时前端显示空态（不回退演示数据）。

>

> `models` 依次为：事件抽取（`规则版`）、情感估计（`模型版`，标题规则词表 + AI 评论模型）、立场识别（`模型版`，AI 评论模型）、简报生成（`需人工复核`，AI 模型 + 模板兜底）；没有标注测试集，**不要写准确率百分比**。以上 `pipeline` / `models` 是 `sourcesBuilder.cpp` 中的固定展示文案，已按当前 AI 能力更新，但不随 AI 能力开关实时变化；实际 AI 研判 / 评论模型 / 简报能力与降级口径以第 5、14 节为准。`pipeline` 固定步骤为：热搜聚合、标题归一化、事件归并、标题研判、语料分析。



### 4.6 Report（简报归档）

`GET /api/reports` 返回归档数组（新→旧）；`POST /api/reports/generate` 异步生成完成后写入 `data/reports.json`（文件结构 `{updatedAt, items}`，最多保留 200 条）。每条 Report 的基础字段：

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `id` | string | 是 | 唯一标识，形如 `r-20261223-01-1`（`r-` + 日期 + 两位序号 + 完整期号） |
| `title` | string | 是 | 简报标题：`24h` 为 `今日舆情日报`；`7d` / `30d` 为 `舆情态势专题简报` |
| `period` | string | 是 | 覆盖周期展示文本：`近 24 小时` / `近 7 天` / `近 30 天` |
| `status` | string | 是 | 状态展示文本，固定 `已生成` |
| `date` | string | 是 | `M月D日` |
| `dateShort` | string | 是 | `MM/DD`（下载文件名的日期来源） |
| `weekday` | string | 是 | `星期X` |
| `issue` | string \| number | 是 | 期号，展示为「第 N 期」 |
| `range` | string | 是 | `24h` / `7d` / `30d` |
| `createdAt` | string | 是 | 归档创建时间 `YYYY-MM-DD HH:MM:SS` |
| `summary` | string | 是 | 摘要正文。模型版为模型输出 `executiveSummary` 的映射（250~350 字）；规则版为模板汇总句 |
| `sections` | array | 是 | `[{title, text}]`。模型版 6 节（总体态势 / 重点事件解析 / 平台与关键词 / 情绪与立场 / 风险提示 / 关注建议）；规则版为模板节（核心结论 / 重点事件 / 高频关键词 / 关注建议，部分可省略） |
| `source` | string | 是 | `model`（模型生成）或 `rules`（模板回退 / AI 未启用）；旧归档可能没有该字段，前端按非模型版显示 |
| `generatedAt` | string | 是 | 生成时间 `YYYY-MM-DD HH:MM:SS` |

模型版（`source === "model"`）额外字段：

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `headline` | string | 是 | 一句话核心结论（提示词要求 ≤30 字） |
| `keySignals` | string[] | 是 | 关键信号字符串数组（提示词要求 3~5 条；服务端校验只保证元素为非空字符串） |
| `suggestions` | string[] | 是 | 行动建议字符串数组（提示词要求 3~5 条） |
| `citedEventIds` | string[] | 是 | 正文引用的事件 id；服务端只保留 `topEvents[].id` 中真实存在的 id 并去重，可为 `[]` |
| `dataGaps` | string[] | 是 | 数据缺口说明，可为 `[]` |
| `model` | string | 是 | 生成所用模型名（默认 `deepseek-v4.1-flash`） |

> **字段映射提醒**：模型输出 JSON 的字段名是 `headline` / `executiveSummary` / `sections` / `keySignals` / `suggestions` / `citedEventIds` / `dataGaps`；归档为 Report 时 `executiveSummary` 被映射为 `summary`，Report 顶层**没有** `executiveSummary` 字段。前端简报页读取并展示 `summary`、`headline`、`sections`、`keySignals`、`suggestions`、`dataGaps`（`citedEventIds` 与 `model` 只保存在归档 JSON 中，页面不单独渲染）。规则版（`source: "rules"`）不包含 `headline` / `keySignals` / `suggestions` / `citedEventIds` / `dataGaps` / `model`。

示例（模型版，节选）：

```json
{
  "id": "r-20261223-01-1",
  "title": "今日舆情日报",
  "period": "近 24 小时",
  "status": "已生成",
  "date": "12月23日",
  "dateShort": "12/23",
  "weekday": "星期三",
  "issue": "1",
  "range": "24h",
  "createdAt": "2026-12-23 10:30:05",
  "summary": "……（模型 executiveSummary，250~350 字）",
  "sections": [
    { "title": "总体态势", "text": "……" },
    { "title": "重点事件解析", "text": "……" },
    { "title": "平台与关键词", "text": "……" },
    { "title": "情绪与立场", "text": "……" },
    { "title": "风险提示", "text": "……" },
    { "title": "关注建议", "text": "……" }
  ],
  "headline": "……",
  "keySignals": ["……"],
  "suggestions": ["……"],
  "citedEventIds": ["e-20261222-500"],
  "dataGaps": [],
  "source": "model",
  "model": "deepseek-v4.1-flash",
  "generatedAt": "2026-12-23 10:30:05"
}
```

> 数据来源与降级：模型输入包包含 `meta`（generatedAt / range / period / reportTitle / snapshotAt）、最新快照 `overview`、`trends` 三套历史窗口（24h / 7d / 30d）、六个平台 `platforms` 与最新快照 `hotList`、当前 `range` 的 `keywords`（前 30）、当前快照 Top10 去重后的全部 `topEvents`（含 `ai` 与有语料事件的 `commentData` / 已归档 `insight`）以及 `commentCoverage`。AI 未启用（`AIReportEnabled=false` 或未配置模型）、调用/解析/校验失败、超时均回退到 `source: "rules"` 的模板归档，不影响归档列表；仅取数失败导致无法归档时 job 才 `failed`。`/api/reports` 为空数组时前端显示「暂无简报」空态。


### 4.7 Analysis Job（分析任务）

`GET /api/analysis/jobs/{jobId}` 返回评论分析任务状态；任务只保存在内存，进程重启后旧 `jobId` 返回 `404`。

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `jobId` | string | 是 | 任务 id，形如 `job_20261223_001` |
| `eventId` | string | 是 | 目标事件 id |
| `status` | string | 是 | `queued` / `parsing` / `analyzing` / `done` / `failed` |
| `progress` | number | 是 | 0–100 整数：排队 0 → 解析 CSV 5 → 清洗去重 30 → 情感识别 55 → AI 情感与立场分析 55~90（仅启用 AI 且调用期间）→ 生成评论洞察 90 → done 100 |
| `stage` | string | 否 | 当前阶段展示文本：`排队中` / `解析 CSV` / `清洗去重` / `情感识别` / `AI 情感与立场分析（思考中…）` / `AI 情感与立场分析（流式生成中）` / `生成评论洞察` 等 |
| `rowCount` | number | 否 | CSV 解析出的有效数据行数；为 0 时不返回 |
| `sampleCount` | number | `done` 时返回 | 本次实际新增写入语料的评论条数（去重后），用于「已分析 N 条」；`done` 前不返回 |
| `message` | string | `failed` 时返回 | 失败原因，前端展示在上传区并保留重试 |
| `streamText` | string | 否 | 流式观点摘要：评论模型流式返回时边收边抽取的 `summary` 片段（每次为最新累计值，前端整体替换）；非空时返回；模型成功 `done` 时为最终 `summary`，规则版/未启用时不返回 |
| `streamChars` | number | 是 | 始终返回（初始 0）；模型流式正文 `delta.content` 的累计 UTF-8 字符数（不含思考），重试时归零重计 |
| `streamTokens` | number | 是 | 始终返回；`ceil(streamChars / 3)` 的正文 token 估算值（不是模型实际 usage） |
| `streamThinkingTokens` | number | 是 | 始终返回；思考阶段 token 估算值：`min(本轮参与分析条数 × 38, 已耗时整秒 × 120)`，由后台每秒 ticker 推进；subq 只返回加密 reasoning，拿不到实时思考文本，因此是估算值；重试不重置耗时时钟；规则版/未启用为 0 |
| `insight` | object | 否 | 分析完成时写入，见下表；规则降级时同样有值（`source: "rules"`） |

`insight`（任务内嵌版，规则版/模型版共有字段）：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `summary` | string | 观点摘要。模型版 150~250 字；规则版为「规则版分析：共 N 条评论，正面 x 条、中立 y 条、负面 z 条。」 |
| `keywords` | string[] | 3~6 个关键词（模型版；跨批去重，最多 6 个）；规则版 `[]` |
| `keyFindings` | string[] | 3~5 条关键发现，每条一句话（模型版；跨批去重，最多 8 个）；规则版 `[]` |
| `positive` / `neutral` / `negative` | number | 百分比整数（合计 100）。模型版按模型给出的逐条情感标签计数换算（模型成功时已要求 `labels` 唯一全覆盖，故分母为本批全部评论）；规则版按规则 polarity 以 ±30 分界计数换算。**不是条数** |
| `source` | string | `model` 或 `rules` |

> `insight` 是任务内嵌对象，不含 `eventId` / `batchId` / `jobId` / `model` / `sampleCount` / `generatedAt`；这些字段由服务端在写语料成功后持久化到 `data/commentInsights.json`，并通过 `GET /api/events/{id}` 的 `commentInsight` 返回（见 4.3.6）。模型名为 `AICommentModel`（默认 `subq-savant-1.4-free`）。

#### 4.7.1 评论分析口径（第17周收尾）

- **不限制文件大小 / 行数**：前端不再拦截文件大小或行数；后端 HTTP 请求体上限设为最大值，CSV 解析按 `INT_MAX` 计行（实际受内存/磁盘约束）。前端读取整个文件做字段校验与前 3 条预览，大文件会提示「读取与上传可能需要等待」，上传 XHR 超时 `600000ms`，随后任务轮询总时限约 60 分钟（每 700ms 一次，轮询请求沿用默认 8s 超时）。
- **跨次上传全局去重**：每次任务先载入该事件已有语料，按 `normalize(text) + "|" + 规范平台码` 建立 `seen`；同批次内也去重。重复旧评论不再追加、也不再送模型。若本次上传没有任何新增评论，任务 `failed`，`message` 为「本次上传没有新增评论（为空或与已有语料重复）」，前端直接展示该 message。去重按事件隔离；同一段文本出现在不同平台（或不同事件）仍分别计数。
- **全量送模型**：默认 `AICommentEnabled=true`、`AICommentModel=subq-savant-1.4-free`（4M 上下文免费模型）、`AICommentBatch=0`（全部评论一次送；正数为分批兼容）、`AICommentReasoningEffort=low`（仅 `subq*` 模型请求携带 `reasoning_effort`，换用其他模型不带）、`AICommentTimeoutSec=600`（单次请求）、`AICommentBudgetSec=3600`（任务总预算）、`AICommentMaxTokens=120000`、`AIRetry=8`（最多尝试 9 次，退避 1/2/4/8/15 秒封顶）；`AICommentExpectedThinkingTokensPerItem=38`、`AICommentThinkingTokensPerSecond=120` 仅用于思考进度估算。以上默认值以 `defaultConfig.cpp` 为准（汇总见 §14.5）。
- **模型输出**：要求只输出 JSON，字段顺序 `summary` 最前，随后 `keywords`（3~6 个）、`keyFindings`（3~5 条）、`labels`（与评论一一对应的 `{index, sentiment, score, stance}`）。`summary` 在第一个字段便于服务端流式抽取 `streamText`。服务端校验 `labels`：对本批全部评论必须用唯一 `index`（0≤index<本批条数）全覆盖，遗漏、重复或越界即判该次返回不合规（`模型返回的 labels 未覆盖全部评论（有效 x/y）` 等），按 `AIRetry` 重试；重试耗尽后整批回退规则版，不会静默接受部分结果。校验通过后逐条覆盖 `score` / `stance` 并写 `labelSource: "model"`；失败/超时/超预算/重试耗尽保留规则值并写 `labelSource: "rules"`，任务仍可为 `done`（只是 `insight.source = "rules"`）。
- **进度估算**：评论阶段 `expectedChars = 500 + 条数 × 70`，正文期望 token = `expectedChars / 3`，思考期望 = `条数 × 38`；`ratio = min(1, (估计思考 tokens + streamChars/3) / (思考期望 + 正文期望 token))`，`progress = max(已有进度, min(90, 55 + int(35 × ratio)))`。AI 未启用时直接从 55 进入写语料/90。
- **失败语义**：CSV 无有效行、无有效评论（全部重复）、语料写入失败等使任务 `failed` 并带 `message`；AI 模型失败本身不会使任务失败，只会降级为规则版。任务终态后写入 `commentInsight` 持久化文件。

---



## 5. 接口详细定义



| O3 | `GET` | `/api/ai/status` | 事件 AI 研判进度（进度条轮询，第16周新增） | 可选 |



### 5.1 `GET /api/overview`



总览页首屏、切换 24 小时 / 7 天 / 30 天时调用；简报页也会请求当前范围。



**Query**



| 参数 | 类型 | 必填 | 取值 | 说明 |

| --- | --- | --- | --- | --- |

| `range` | string | 是 | `24h` / `7d` / `30d` | 时间范围，缺省按 `24h` 处理 |



**响应**：Overview 对象（见 4.1），`trend` 必须与 `range` 对应。



```json

{

  "volume": 386,

  "scanned": 386,

  "active": 27,

  "activeTop10": 18,

  "positive": 12,

  "neutral": 74,

  "negative": 14,

  "health": 72,

  "healthLabel": "需要关注",

  "trend": {

    "labels": ["15:00", "16:00", "17:00"],

    "total": [386, 401, 412],

    "negative": [51, 55, 58],

    "peak": 412,

    "peakIndex": 2,

    "sum": 1199

  }

}

```



> 示例仅展示 3 个数据点。实际 `24h` 返回 24 个点、`7d` 返回 7 个、`30d` 返回 30 个，`labels` / `total` / `negative` 等长且都是整数；无历史快照时 `trend` 为 `{}`。



**前端行为**



- 若请求失败或超时（8s），该接口对应的区块显示空态/错误提示（页面其他接口不受影响）。

- 若响应缺少 `trend`，趋势卡显示「暂无趋势数据」空态。

- 切换范围会重新请求一次，并用返回值刷新峰值、累计值与图表；无数据时显示「数据积累中」。

- 指标卡口径：活跃议题主数字用 `activeTop10`（过滤后），卡片右下角小字显示 `过滤前 {active}`；hero 副标题也用 `activeTop10`。趋势单位显示「条」。



---



### 5.2 `GET /api/events`



事件列表。总览页、事件列表、详情页关联事件、导入页、简报页都会调用。



**Query**



| 参数 | 类型 | 必填 | 取值 | 说明 |

| --- | --- | --- | --- | --- |

| `scope` | string | 否 | `top10`（默认）、`all` | `top10` = 当前最新快照各平台前 10（严格过滤，通常约 60 条，随整点刷新变化）；`all` = 全量事件库（当前约 5~6 千条，可叠加 `withinDays`；不传 `withinDays` 返回全部） |

| `withinDays` | number | 否 | 正整数 | 只返回最近 N 天出现过的事件（旧窗口语义）。`scope=all` 时可叠加；无 `scope` 且显式传入时按它过滤；非法/非正数按默认 `3`。`scope=top10` 时忽略 |



**第17周变更（2026-12-22，v1.5 同步）**：

- 无参默认：**严格「当前最新快照各平台前 10」事件**（6 平台 × 10 = 最多 60 个，随整点刷新变化；若数据目录存在演示冻结文件 `top10_pin.json` 则改用该冻结列表，删除文件恢复实时）。`?scope=top10` 同。每项带 `topRank`（快照排名 1~10），`rank` 也等于它，按 `topRank` 升序。
- `?scope=all`：返回全量事件库（默认不按时间过滤；可配 `withinDays=N`），用于数据导入页事件下拉与全局搜索；列表项不带 `topRank`，按 `rank` 升序。前端对 `scope=all` 的请求超时放宽到 30s（常规 8s）。
- 显式 `?withinDays=N`（无 `scope=top10`）保留旧「近 N 天」窗口语义；`scope=all&withinDays=N` 也按窗口过滤。
- 分类/关键词筛选与排序仍在浏览器端。事件详情 `/api/events/{id}`、`/trend`、评论上传 API 仍可用（事件仍在库），只是默认列表/搜索若不带 `scope=all` 看不到 Top10 之外的事件。



**响应**：Event 数组（见 4.3）。默认/`scope=top10` 按 `topRank` 升序；`scope=all` / `withinDays` 按最新排名（`rank`）升序，`rank` 缺失的排最后。列表卡片字段：`id` / `title` / `category` / `keywords` / `rank` / `sources` / `time` / `firstSeen` / `summary` / `url` / `corpus` / `ai`（有缓存时），Top10 列表另有 `topRank`；不含 `comments` / `trend` / `metrics` / `timeline` / `related` / `commentInsight` / `sentiment` / `stance`（详情接口才返回）。



> 数组可以为空：总览页会自动隐藏热点榜与 AI 卡片并显示空态；事件列表页显示「暂无事件数据」。



```json

[

  {

    "id": "e-20261214-001",

    "title": "多所高校试点“无手机课堂”，必要之举还是形式主义？",

    "category": "教育",

    "keywords": ["无手机课堂", "形式主义", "成人自主权"],

    "rank": 3,

    "topRank": 3,

    "sources": ["微博", "知乎", "B 站"],

    "time": "2 小时前",

    "firstSeen": "昨天 21:10",

    "summary": "多所高校试点“无手机课堂”，……",

    "url": "https://news.yourdomain.test/news/123",

    "corpus": { "count": 1284, "platforms": { "weibo": 860, "zhihu": 424 } }

  }

]

```



**前端行为**



- 首屏热点榜取事件集合按 `eventScore`（有 `heat` 用 `heat`，否则按 `rank`）降序的前 5 条；总览 AI 卡片取第一名事件的 `ai`，有则展示研判标题/摘要/置信度/建议窗口，没有缓存时显示「暂无 AI 研判」。

- 分类筛选使用固定枚举 `科技 / 娱乐 / 社会 / 财经 / 体育 / 教育 / 健康 / 国际`；事件页「高风险」角标统计 `risk === "高"` 的事件数（`risk` 当前后端不返回，因此恒为 0，属已知限制）。

- 排序控件：按排名（`heat` 降序，缺失时按 `rank` 升序）、按最新（解析 `time`）、按风险（`高 > 中 > 低`，`risk` 不返回时退化为原顺序）。

- 顶部搜索：输入时先搜当前 Top10 缓存，同时后台加载 `scope=all` 的全量事件库；回车无命中则跳事件页按关键词检索全量池。事件页有关键词搜索时会把事件池切换为全量事件库。

- 列表/总览会轮询 `GET /api/ai/status`（每 3s）；`enabled && topN>0 && (pending>0 || running>0)` 时显示「AI 研判生成中 done/total」进度条。



---



### 5.3 `GET /api/events/{id}`



事件详情。`{id}` 为事件标识，例如 `e-20261214-001`。



**路径参数**



| 参数 | 类型 | 说明 |

| --- | --- | --- |

| `id` | string | 事件 id，前端已 URL 编码 |



**响应**：单个 Event（见 4.3），额外包含 `comments`（该事件全部评论、按 `likes` 降序，v1.6 起不再有 200 条上限；无语料时 `[]`）、内联 24h `trend`、`timeline`（议题演化）与 `related`（最多 2 个关联事件 id，候选池限当前 Top10）；`sources` 非空时附带 `metrics{platforms}`；`ai` 有缓存时返回；有评论语料时返回 `sentiment` / `stance` 聚合；该事件完成过评论分析时返回 `commentInsight`。不返回 `topRank` / `risk` / `riskLevel` / `heat` / `heatDelta` / `mood` / 评论 `tag`。



```json

{

  "id": "e-20261214-001",

  "title": "多所高校试点“无手机课堂”，必要之举还是形式主义？",

  "category": "教育",

  "keywords": ["无手机课堂", "形式主义", "成人自主权"],

  "rank": 3,

  "sources": ["微博", "知乎", "B 站"],

  "time": "2 小时前",

  "firstSeen": "昨天 21:10",

  "summary": "多所高校试点“无手机课堂”，……",

  "url": "https://news.yourdomain.test/news/123",

  "corpus": { "count": 1284, "platforms": { "weibo": 860, "zhihu": 424 } },

  "timeline": [

    { "day": -1, "time": "21:10", "label": "首发", "desc": "微博 · 排名 #8" },

    { "day": 0, "time": "09:15", "label": "峰值", "desc": "微博 · 排名 #3" },

    { "day": 0, "time": "11:30", "label": "扩散", "desc": "知乎 · 排名 #5" },

    { "day": 0, "time": "14:02", "label": "回落", "desc": "微博 · 排名 #6" }

  ],

  "related": ["e-20261214-007", "e-20261213-021"],

  "ai": { "headline": "……", "summary": "……", "insights": ["……"], "suggestions": ["……"], "confidence": 78, "responseWindow": "24 小时", "source": "model", "generatedAt": "2026-12-23 10:02:11" },

  "comments": [

    {

      "user": "青石巷口",

      "platform": "微博",

      "platformCode": "weibo",

      "time": "2026-12-14 14:02:00",

      "text": "不反对课堂管理，但把成年人当高中生管，真的合适吗？",

      "likes": 1286,

      "stance": "question",

      "score": -0.72,

      "labelSource": "model",

      "batchId": "b_job_20261214_001"

    },

    {

      "user": "半页笔记",

      "platform": "知乎",

      "platformCode": "zhihu",

      "time": "2026-12-14 13:20:00",

      "text": "作为老师，我理解这个尝试。",

      "likes": 864,

      "stance": "support",

      "score": 0.61,

      "labelSource": "model",

      "batchId": "b_job_20261214_001"

    }

  ],

  "commentInsight": {

    "eventId": "e-20261214-001",

    "batchId": "b_job_20261214_001",

    "jobId": "job_20261214_001",

    "summary": "……",

    "keywords": ["……"],

    "keyFindings": ["……"],

    "positive": 42,

    "neutral": 28,

    "negative": 30,

    "source": "model",

    "model": "subq-savant-1.4-free",

    "sampleCount": 1284,

    "generatedAt": "2026-12-14 15:42:10"

  },

  "trend": {

    "labels": ["15:00", "16:00", "17:00"],

    "total": [3, 5, 4],

    "peak": 5,

    "peakIndex": 1,

    "sum": 12

  },

  "metrics": { "platforms": 3 }

}

```



> 示例中的 `trend` 仅展示 3 个数据点；实际 `24h` 为 24 个点，且事件趋势的 `total` 是「在榜次数」而不是声量。



**评论与「解锁」的关系（重要）**

v1.5 起解锁与展示口径（前端 v1.4.0）：

- **解锁条件**：`unlocked = 本机有该事件的已完成分析记录（localStorage 键 `guanlan-analysis`）|| event.commentInsight 存在 || event.corpus.count > 0 || event.comments.length > 0`。即服务端已有语料/洞察或本机旧记录均可解锁；清理本机上传记录不会删除服务端语料与 `commentInsight`，换设备也能凭服务端数据查看洞察。
- **评论正文**始终来自本次 `GET /api/events/{id}` 的 `comments` 字段（返回该事件全部语料评论、按点赞降序，v1.6 起无 200 条上限）；分析任务接口只返回状态、数量与洞察，不返回评论正文。
- **评论洞察**优先使用 `event.commentInsight`（`source` 为 `rules` 时标「规则版」），`localStorage` 中保存的旧摘要/关键词/关键发现只作兜底；评论列表按 `stance` 提供 Tab 过滤（全部 / 支持 / 中立 / 质疑），昵称展示经前端 `maskUser` 打码。
- **情感/立场聚合**：详情仅在 `comments` 非空时返回 `sentiment` / `stance`（按落盘评论的 `score` 以 ±0.30 分界、`stance` 计数换算为百分比整数），前端据此渲染「舆论场结构」；没有评论时显示空态。
- `related` 由详情接口返回（最多 2 个其它事件 id，无关联时为 `[]`）；前端据此渲染关联事件（候选池限当前 Top10，找不到的事件忽略）。
- `POST /api/analysis/comments` 成功只返回 `202 {jobId}`（不返回 `commentInsight`）；前端在分析任务 `done` 后写入本机记录并在进入详情页时重新请求 `GET /api/events/{id}` 读取最新 `comments`、`sentiment`、`stance`、`commentInsight`。



**错误处理**



- 事件不存在：返回 `404` + `{"message":"事件不存在"}`，前端显示「页面暂时无法加载」。

- 后端 5xx / 超时：前端显示错误提示，不回退任何示例数据。



---



### 5.4 `GET /api/events/{id}/trend`



详情页切换 24 小时 / 7 天 / 30 天时调用。



**Query**



| 参数 | 类型 | 必填 | 取值 |

| --- | --- | --- | --- |

| `range` | string | 是 | `24h` / `7d` / `30d` |



**响应**：Trend 对象（见 4.2）。注意口径与总览不同：`total` 表示「在榜次数」（每次刷新出现在榜上记 1），**不是声量**，单位是「次」；`negative` 不返回。`rankHistory` 为空时返回 `{}`。



```json

{

  "labels": ["15:00", "16:00", "17:00"],

  "total": [3, 5, 4],

  "peak": 5,

  "peakIndex": 1,

  "sum": 12

}

```



> `range` 缺省或非法时按 `24h` 处理；前端用 `labels[peakIndex]` 展示峰值时间，`peakIndex` 越界会导致展示异常。



---



### 5.6 `GET /api/sources`



数据与模型页、总览页信源分布。



**响应**：`{ lastSync, sources, pipeline, models }`（见 4.5）；`sources` 最多 6 个平台，`pipeline` 固定 5 条、`models` 固定 4 条，均由后端固定返回。`pipeline`/`models` 是静态展示文案（已按当前 AI 能力更新：语料分析、情感估计、立场识别、简报生成均注明模型 + 规则或模板兜底），不代表 AI 能力的实时开关；实际 AI 能力见第 14 节。



**前端行为**



- `sources[].share` 直接作为进度条宽度；`count` 用于格式化展示。

- `pipeline`、`models` 由后端固定返回；若缺失（如旧版本）前端显示空态，不回退演示数据。



---



### 5.7 `GET /api/reports`



简报页归档列表。返回 Report 数组（见 4.6，新的在前），由 `POST /api/reports/generate` 触发的异步 job 生成并持久化到 `data/reports.json`（最多保留 200 条，进程重启仍在）。



**前端行为**



- 第 1 条默认选中；列表可点击切换。

- 「生成新简报」已改为真实流程：前端弹窗选范围 → `POST /api/reports/generate` 返回 `202 {ok:true, jobId}` → 每 600ms 轮询 `GET /api/reports/jobs/{jobId}` 显示进度、阶段与 token 估算 → `done` 后刷新归档并自动选中新报告；不再有本地模拟或本地插入记录。生成失败（job 失败/超时）在弹窗内显示错误并保留重试。

- 归档为空时显示「暂无简报」；复制 / 下载 Markdown / 打印均由前端按 Report 字段（`headline`、`summary`、`sections`、`keySignals`、`suggestions`、`dataGaps`、`title`、`date` 等）即时渲染，不额外请求后端。



---



### 5.8 `POST /api/analysis/comments`



上传评论 CSV，创建分析任务。



**请求**



- `Content-Type: multipart/form-data`

- 表单字段：



| 字段 | 类型 | 必填 | 说明 |

| --- | --- | --- | --- |

| `eventId` | string | 是 | 目标事件 id |

| `file` | file | 是 | CSV 文件，原始文件名保留 |



```http

POST /api/analysis/comments

Content-Type: multipart/form-data; boundary=----WebKitFormBoundary...



------WebKitFormBoundary...

Content-Disposition: form-data; name="eventId"



e-20261214-001

------WebKitFormBoundary...

Content-Disposition: form-data; name="file"; filename="comments.csv"

Content-Type: text/csv



user,platform,time,text,likes

@示例用户,微博,2026-12-23 14:00,这是一条示例评论,12

------WebKitFormBoundary...--

```



**成功响应**（HTTP `202 Accepted`）：



```json

{ "jobId": "job_20261214_001" }

```



- `jobId` 为字符串，形如 `job_YYYYMMDD_NNN`；前端按字符串原样用于轮询，不依赖具体格式（前端已无本地模拟分支，任何返回的 `jobId` 都会真实轮询）。

- 原始上传文件保存在 `dataPath/uploads/<jobId>.csv`；响应只返回 `jobId`，其他字段会被忽略。



**失败响应**：



| 场景 | 状态码 | 响应体 |

| --- | --- | --- |

| 非 multipart / 缺少 `file` 字段 | `400` | `{"message":"请使用 multipart/form-data 上传"}` / `{"message":"缺少 file 字段"}` |

| 事件不存在 | `404` | `{"message":"目标事件不存在"}` |

| 文件为空 / 缺少 `eventId` 或 `eventId` 为空白 / 落盘失败等服务未就绪 | `400` | `{"message":"上传失败：文件为空或服务未就绪"}` |



> CSV 内容问题（缺 `text` 列、无有效评论、全部与已有语料重复、编码无法识别等）不在 HTTP 层报错：任务进入 `failed`，原因通过 `GET /api/analysis/jobs/{jobId}` 的 `message` 返回（全部重复时为「本次上传没有新增评论（为空或与已有语料重复）」）。



**限制**



| 项 | 限制 | 前端是否校验 |

| --- | --- | --- |

| 文件大小 | **无上限**（后端不再限制文件大小；HTTP 请求体上限为 `size_t` 最大值，实际受内存/磁盘约束；大文件解析可能较慢） | 否（仅非空校验；大文件提示可能需要等待） |

| 数据行数 | **无业务上限**（解析器按 `INT_MAX` 接收，实际受内存/磁盘约束） | 否 |

| 去重 | 该事件已有语料 + 本次上传按 `归一化文本 + 规范平台码` 全局去重；全部重复则任务 `failed` | 否（后端任务内完成） |

| 编码 | UTF-8 / UTF-8 BOM / GBK（前端预览解码；后端自动识别） | 前端仅用于预览；上传的是原始字节 |

| 必需列 | 至少一列可映射到 `text` | 是 |

| 扩展名 | `.csv` | 是（仅接受 `.csv`） |



**超时**：前端上传 `xhr.timeout = 600000`（10 分钟，覆盖大文件上传）；上传成功后轮询任务最长 60 分钟（每 700ms 一次，单次请求走默认 8s 超时）。后端收到上传后只做落盘 + 入队，立即返回 `202`，解析、去重、规则/模型分析与写语料在后台单线程任务中完成。



**CSV 列别名**（前端预览用，后端已兼容同一套）：



| 语义 | 可接受的列名（不区分大小写、忽略空格/下划线/连字符） |

| --- | --- |

| 评论正文（必需） | `text`、`content`、`comment`、`评论`、`评论内容`、`内容`、`正文` |

| 用户 | `user`、`username`、`nickname`、`用户`、`昵称`、`作者` |

| 平台 | `platform`、`source`、`平台`、`来源` |

| 时间 | `time`、`date`、`created_at`、`createdat`、`时间`、`发布时间` |

| 点赞 | `likes`、`like_count`、`likecount`、`点赞`、`点赞数` |



示例文件：[`frontend/docs/comments_sample.csv`](../frontend/docs/comments_sample.csv)。



---



### 5.9 `GET /api/analysis/jobs/{jobId}`

轮询分析进度。前端在上传成功（`202 {jobId}`）后立即开始轮询，**间隔 700ms**，总时限 60 分钟（`Date.now()+3600000`）；单次轮询请求沿用默认超时 8s。任务不存在或已过期返回 `404 {"message":"任务不存在"}`。

**响应**：Analysis Job 对象（字段见 4.7），始终包含 `jobId` / `eventId` / `status` / `progress` / `streamChars` / `streamTokens` / `streamThinkingTokens`；`stage` 通常有值，`rowCount` 解析后返回，`sampleCount` 仅 `done` 时返回，`message` 仅 `failed` 时返回，`streamText` 仅非空时返回，`insight` 写入后返回。

进行中（评论模型流式阶段）：

```json
{
  "jobId": "job_20261223_001",
  "eventId": "e-20261222-500",
  "status": "analyzing",
  "progress": 72,
  "stage": "AI 情感与立场分析（流式生成中）",
  "rowCount": 300,
  "streamText": "多数评论围绕……",
  "streamChars": 960,
  "streamTokens": 320,
  "streamThinkingTokens": 2280
}
```

完成（模型版）：

```json
{
  "jobId": "job_20261223_001",
  "eventId": "e-20261222-500",
  "status": "done",
  "progress": 100,
  "stage": "生成评论洞察",
  "rowCount": 300,
  "sampleCount": 300,
  "streamText": "……最终 summary……",
  "streamChars": 1860,
  "streamTokens": 620,
  "streamThinkingTokens": 5100,
  "insight": {
    "summary": "……150~250 字……",
    "keywords": ["……", "……"],
    "keyFindings": ["……", "……", "……"],
    "positive": 42,
    "neutral": 31,
    "negative": 27,
    "source": "model"
  }
}
```

完成（规则降级版：AI 未启用/失败/超时/超预算，或模型输出无效）——`streamText` 不返回（除非已有正文，失败时会被清空），`streamChars=0`、`streamThinkingTokens` 可能保留已估算值；`insight.source="rules"`：

```json
{
  "jobId": "job_20261223_001",
  "eventId": "e-20261222-500",
  "status": "done",
  "progress": 100,
  "stage": "生成评论洞察",
  "rowCount": 300,
  "sampleCount": 300,
  "streamChars": 0,
  "streamTokens": 0,
  "streamThinkingTokens": 0,
  "insight": {
    "summary": "规则版分析：共 300 条评论，正面 120 条、中立 96 条、负面 84 条。",
    "keywords": [],
    "keyFindings": [],
    "positive": 40,
    "neutral": 32,
    "negative": 28,
    "source": "rules"
  }
}
```

失败（示例：全部重复）：

```json
{
  "jobId": "job_20261223_001",
  "eventId": "e-20261222-500",
  "status": "failed",
  "progress": 30,
  "stage": "清洗去重",
  "rowCount": 300,
  "streamChars": 0,
  "streamTokens": 0,
  "streamThinkingTokens": 0,
  "message": "本次上传没有新增评论（为空或与已有语料重复）"
}
```

**进度阶段**

| 阶段 | `status` | `progress` | `stage` |
| --- | --- | --- | --- |
| 排队 | `queued` | 0 | `排队中` |
| 解析 CSV | `parsing` | 5 | `解析 CSV` |
| 清洗去重（含跨批全局去重） | `analyzing` | 30 | `清洗去重` |
| 情感识别（进入 AI 前） | `analyzing` | 55 | `情感识别` |
| AI 情感与立场分析（仅启用 AI 时） | `analyzing` | 55~90（按思考估算 + 正文估算平滑推进） | `AI 情感与立场分析（思考中…）` / `AI 情感与立场分析（流式生成中）` |
| 生成评论洞察（写语料后） | `analyzing` | 90 | `生成评论洞察` |
| 完成 | `done` | 100 | `生成评论洞察` |
| 失败 | `failed` | 保留失败前进度 | 保留失败前阶段 |

**状态机**

```text
queued → parsing → analyzing → done
                     ↘ failed
```

> 任务由单线程串行处理（同一时刻只跑一个任务）；`queued` / `parsing` / `analyzing` 都继续轮询。不存在或已过期的任务返回 `404 {"message":"任务不存在"}`。任务状态仅存内存，进程重启后旧 `jobId` 变 404；`uploads/` 与任务表不自动清理（已知限制）。

**前端行为**

- 只把 `done` 与 `failed` 当作终态，其余状态继续轮询；轮询期间请求异常（非 2xx / 超时 / JSON 解析失败）立即抛错并在上传区展示错误、保留重试按钮，不转为本地模拟，也不预设解锁。
- `progress` 驱动进度条，`stage` 显示为当前阶段文本；`streamText` 用最新值整体替换显示在「AI 观点摘要生成中…」区域；token 估算展示：`streamChars>0` 时显示「已生成 N 字 · 约 M tokens」（`streamTokens` 缺失时按 `streamChars/3` 四舍五入），否则 `streamThinkingTokens>0` 时显示「模型思考中 · 约 N tokens」。
- 若 `status === "failed"`：前端抛出并展示后端 `message`（如全部重复、CSV 无有效评论），不写入完成记录。
- `done` 后：把 `{eventId, fileName, rowCount, sampleCount, jobId, mode, completedAt, status, source, insightModel, insightSummary, insightKeywords, insightKeyFindings}` 写入本机 `localStorage`（键 `guanlan-analysis`），并在结果块展示 `insight.summary` / `keyFindings` / `keywords`（`source==="rules"` 标「规则版观点摘要」，否则「AI 观点摘要」）；详情页的评论洞察优先读服务端 `event.commentInsight`，本机记录只作兜底。
- 轮询超过 60 分钟仍未完成时抛错「分析超时（超过 60 分钟），请稍后重试」。

> 失败判定只针对解析/去重/写语料等任务本身：CSV 无有效行、无 `text` 可映射列、全部与已有语料重复、语料写入失败等 → `failed`；评论模型失败不使任务失败，降级为规则的 `done`（`insight.source="rules"`、评论 `labelSource="rules"`）。详细模型参数与口径见 4.7.1 与 §14。


### 5.10 `GET /api/keywords`



总览页「高频关键词」。前端在总览页加载与切换时间范围时调用。



**Query**



| 参数 | 类型 | 必填 | 取值 |

| --- | --- | --- | --- |

| `range` | string | 是 | `24h` / `7d` / `30d` |



**响应**：关键词数组，按权重降序：



```json

[

  { "word": "公共空间", "weight": 100 },

  { "word": "新专业", "weight": 86 }

]

```



| 字段 | 类型 | 必填 | 说明 |

| --- | --- | --- | --- |

| `word` | string | 是 | 关键词文本 |

| `weight` | number | 是 | 相对权重（0–100），用于字号；不代表全网讨论量 |



> 数组为空时前端显示「暂无关键词数据」空态。数据来源是热榜快照历史的词频聚合（不是全网语料）：按 `range` 窗口累加后取前 30，`weight` 是相对最高词的 0–100 权重。



---



### 5.10.1 `GET /api/ai/status`（已实现）

事件 AI 研判进度。前端总览页与事件页在 `enabled=true` 且 `topN>0` 时每 3 秒轮询；`pending` 与 `running` 都为 0 时进度条隐藏并停止轮询；接口失败也隐藏。

```json
{ "enabled": true, "model": "deepseek-v4.1-flash", "topN": 60, "total": 60, "done": 52, "degraded": 1, "running": 3, "pending": 4, "failed": 0, "updatedAt": "2026-12-23 10:03:20" }
```

| 字段 | 说明 |
| --- | --- |
| `enabled` | AI 是否启用（`AIBaseUrl` 与 `AIKeyEnv` 指向的环境变量是否就绪） |
| `model` | 当前事件研判/简报所用模型名（`AIModel`，默认 `deepseek-v4.1-flash`） |
| `topN` | `AIEventTopN` 配置原值（默认 60；-1=全部候选；0=关闭） |
| `total` | 本轮候选事件数：候选 = 当前快照各平台前 10 对应事件，`topN>0` 时再截前 `topN` 个（默认 60 即覆盖全部候选） |
| `done` | 本轮候选中已得到模型版研判（缓存 `source=model`）的数量 |
| `degraded` | 本轮候选中模型失败、已写规则模板版（缓存 `source=rules`）的数量（下一轮整点会重试） |
| `running` / `pending` | 正在请求 / 队列等待的事件数 |
| `failed` | 本轮剩余未成功数（= `max(0, total - done - degraded - running - pending)`） |
| `updatedAt` | 最近一次 worker 完成事件的时间 |




### 5.11 简报生成接口（R1a / R1b，已实现）与预留接口

`R1a POST /api/reports/generate`（创建任务）与 `R1b GET /api/reports/jobs/{jobId}`（轮询任务）均已实现，前端简报页已接入；原 `R2` 已随预警功能在 v1.6 删除，仅 `R3 GET /api/hot-topics` 仍未实现（404）。

#### R1a `POST /api/reports/generate`（异步生成，已实现）

创建一份 AI 舆情简报的异步生成任务，立即返回 `202 {ok:true, jobId}`，生成、校验与归档在后台线程执行；完成后写入 `data/reports.json`（最多保留 200 条）。

**请求**：`Content-Type: application/json`，请求体可为空或 JSON 对象：

```json
{ "range": "24h" }
```

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `range` | string | 否 | `24h`（缺省）/ `7d` / `30d`；其他值报 400。`focus` / `style` 可传但当前被忽略（不参与生成，不校验） |

**成功响应**（HTTP `202 Accepted`）：

```json
{ "ok": true, "jobId": "rjob_20261223_001" }
```

**失败响应**：`400 {"message":"..."}`，例如：请求体不是合法 JSON → `请求体不是合法 JSON`；不是对象 → `请求体必须是 JSON 对象`；`range` 非字符串 → `range 必须是字符串（24h / 7d / 30d）`；非法 range → `range 只支持 24h / 7d / 30d`。`jobId` 形如 `rjob_YYYYMMDD_NNN`。

**生成与降级**：

- 取数：`overview(range)`、当前快照 Top10 事件（`buildTopList(10)`）、`keywords(range)`；随后构建全量数据包（`overview` + 三套趋势 + 平台/热榜 + 关键词 + Top10 事件 + 评论聚合/洞察 + `commentCoverage`）送模型。
- 默认启用条件：`AIReportEnabled=true` 且 `aiClient` 已配置（`OPENCODE_API_KEY` 等）；默认模型 `AIModel=deepseek-v4.1-flash`。单次请求超时 `AIReportTimeoutSec=300`，最多尝试 2 次（首轮 + 1 次重试）；`AIReportMaxTokens=20000`；流式调用，正文/思考增量分别计数。
- 提示词要求模型只输出一个 JSON 对象（无 markdown 围栏）：`headline`（≤30 字）、`executiveSummary`（250~350 字）、`sections`（固定 6 节：总体态势 / 重点事件解析 / 平台与关键词 / 情绪与立场 / 风险提示 / 关注建议，每节 120~250 字）、`keySignals`（3~5 条）、`suggestions`（3~5 条）、`citedEventIds`（只能来自 `topEvents[].id`）、`dataGaps`（可为空数组）。
- 服务端校验（`validateDocument`）：`executiveSummary` 必须非空；`sections` 必须是长度 ≥4 的数组且每项 `title`/`text` 非空；`keySignals`/`suggestions`/`dataGaps` 只保留非空字符串（不强制条数）；`citedEventIds` 只保留 `topEvents` 中真实存在且去重后的 id；`headline` 可为空串。校验失败、模型调用失败/超时/返回非法 JSON、AI 未启用 → **不是任务失败**，归档一条 `source: "rules"` 的模板报告（`summary` + 模板 `sections`），job 仍为 `done`。
- 成功归档：`executiveSummary` 映射为 Report 的 `summary`，`sections` 等字段原样落盘，并写 `source: "model"`、`model`、`generatedAt`、`createdAt`；仅取数异常等无法归档时 job 为 `failed`（`message` 给原因），不产生归档。
- 并发与持久化：每次请求创建一个后台线程，`reports.json` 写入由 `saveMtx` 串行化（临时文件 + rename）；归档新→旧，超过 200 条丢弃最旧。

#### R1b `GET /api/reports/jobs/{jobId}`（轮询任务，已实现）

前端创建任务成功后每 **600ms** 轮询一次（单次请求超时 15s），总轮询上限 11 分钟（`660000ms`，覆盖 2 次 × 300s 模型超时 + 退避）；弹窗实时显示 `progress`、`stage` 与 token 估算，`done` 后关闭弹窗、刷新 `/api/reports` 并选中新简报。任务不存在返回 `404 {"message":"任务不存在"}`。

**响应字段**：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `jobId` | string | 任务 id（`rjob_YYYYMMDD_NNN`） |
| `range` | string | `24h` / `7d` / `30d` |
| `status` | string | `queued` / `analyzing` / `done` / `failed` |
| `progress` | number | 0–100 整数，见下方进度口径 |
| `stage` | string | `排队中` / `准备数据` / `构建输入` / `AI 正在生成简报` / `生成模板汇总` / `校验与归档` / `生成完成` / `生成失败` 等 |
| `streamChars` | number | 模型流式正文 `delta.content` 的累计 UTF-8 字符数（不含思考）；重试时归零重计 |
| `streamTokens` | number | `ceil(streamChars / 2)`，正文 token 估算（deepseek 实测约 2 字符/token；不是实际 usage） |
| `streamThinkingChars` | number | 模型流式思考文本（`reasoning_content` / `reasoning`）的累计 UTF-8 字符数；重试归零 |
| `streamThinkingTokens` | number | `ceil(streamThinkingChars / 2)`，思考 token 估算 |
| `report` | object | 仅 `status === "done"` 时返回：完整 Report 对象（见 4.6） |
| `message` | string | 仅 `status === "failed"` 时返回失败原因 |

**进度口径**：

- 起点 `queued` 为 `0 / 排队中`；后台线程取数开始后短暂 `3 / 准备数据`、约 `8 / 准备数据`；构建输入后 `8 / AI 正在生成简报`。
- 流式期间（`AIReportExpectedThinkingTokens=2600`、`AIReportExpectedChars=3000`）：`expectedTotalTokens = 2600 + 3000 / 2 = 4100`；`ratio = min(1, (streamThinkingTokens + streamChars / 2) / expectedTotalTokens)`；`progress = max(已有进度, min(95, 8 + int(87 × ratio)))`，随思考与正文增量单调平滑推进，最多到 95；失败重试时字符计数归零重计，但进度不回退。
- 生成/降级完成后 `96 / 校验与归档` → 写入归档后 `100 / 生成完成`（`done`）。AI 未启用时在 8 处显示 `生成模板汇总` 并快速到 96、100。无法取数等导致失败时 `status=failed`、`stage=生成失败`、`message` 给原因。
- 注意：`AIReportExpectedChars` / `AIReportExpectedThinkingTokens` 只作流式进度分母，与 `AIReportMaxTokens`（回复上限）无关；前端进度条直接使用后端 `progress`，token 文字显示「已生成 N 字 · 约 M tokens」或「模型思考中 · 约 N tokens」。

**响应示例（done）**：

```json
{
  "jobId": "rjob_20261223_001",
  "range": "24h",
  "status": "done",
  "progress": 100,
  "stage": "生成完成",
  "streamChars": 3180,
  "streamTokens": 1590,
  "streamThinkingChars": 5400,
  "streamThinkingTokens": 2700,
  "report": { "id": "r-20261223-01-1", "title": "今日舆情日报", "source": "model", "summary": "……", "headline": "……", "sections": [], "keySignals": [], "suggestions": [], "citedEventIds": [], "dataGaps": [], "model": "deepseek-v4.1-flash", "generatedAt": "2026-12-23 10:30:05" }
}
```

> 任务状态仅在内存中（进程重启后旧 `jobId` 返回 404）；归档报告持久化在 `data/reports.json`，重启仍在。`source === "rules"` 的 done 任务返回的 `report` 没有 `headline` / `keySignals` / `suggestions` / `citedEventIds` / `dataGaps` / `model`。

#### R3 `GET /api/hot-topics`（未实现，预留）

公开热搜榜快照。当前前端用 `/api/events` 代替；原始热榜状态已通过 `/api/hotnews`（运维接口，见 7.3）暴露，`/api/hot-topics` 仍未实现。若实现，建议返回：

```json
{
  "syncedAt": "2026-12-23T10:00:00+08:00",
  "items": [
    { "rank": 1, "title": "话题名称", "heat": 1286000, "url": "https://news.yourdomain.test/topic" }
  ]
}
```



---



## 6. 关键业务流程



### 6.1 总览页首屏



```mermaid

sequenceDiagram

    participant U as 用户

    participant F as 前端

    participant B as 后端 /api

    U->>F: 打开 #/dashboard

    par 并发请求

        F->>B: GET /api/overview?range=24h

        F->>B: GET /api/events

        F->>B: GET /api/sources

    end

    B-->>F: 200 JSON

    F-->>U: 渲染指标 / 走势图 / 热点榜 / 信源

    Note over F,B: 任一请求失败或超时（8s）→ 该区块显示空态 / 错误提示，不回退示例数据

```



### 6.2 事件详情与评论解锁

```mermaid
sequenceDiagram
    participant U as 用户
    participant F as 前端
    participant B as 后端 /api
    participant L as localStorage
    U->>F: 打开 #/events/{id}
    F->>B: GET /api/events/{id}
    B-->>F: Event（含 comments / trend / timeline / related / ai? / commentInsight? / corpus）
    F->>L: 读取 guanlan-analysis（旧摘要兜底）
    alt 服务端已解锁（commentInsight 或 corpus/comments 非空）或本机有完成记录
        F-->>U: 展示评论洞察（优先 event.commentInsight）+ 舆论场结构 + 代表性观点（昵称打码）
    else 未解锁
        F-->>U: 显示锁定卡片 + 上传评论 CSV 入口
    end
    U->>F: 切换近 7 日
    F->>B: GET /api/events/{id}/trend?range=7d
    B-->>F: Trend（在榜次数）
    F-->>U: 重绘趋势曲线
```

### 6.3 上传评论 CSV → 分析 → 解锁

```mermaid
sequenceDiagram
    participant U as 用户
    participant F as 前端
    participant B as 后端 /api
    participant L as localStorage
    U->>F: 选择事件 + 拖入 CSV
    F->>F: 本地校验（.csv / 非空 / text 列 / UTF-8 或 GBK / 前 3 条预览；不限大小与行数）
    U->>F: 点击「上传并开始分析」
    F->>B: POST /api/analysis/comments (multipart)
    B-->>F: 202 { jobId }
    loop 每 700ms，最长 60 分钟
        F->>B: GET /api/analysis/jobs/{jobId}
        B-->>F: { status, progress, stage, streamText?, streamChars, streamTokens, streamThinkingTokens }
        Note over F: 更新进度条、流式摘要与 token 估算
    end
    B-->>F: done { sampleCount, streamText?, insight{summary, keywords, keyFindings, positive, neutral, negative, source} }
    F->>L: 写入 guanlan-analysis[eventId]（本机记录）
    F-->>U: 显示「评论分析完成，事件已解锁」与洞察摘要
    Note over F,B: 服务端已持久化 comments 与 commentInsight；详情页从 GET /api/events/{id} 读取并优先使用 commentInsight
```

### 6.4 简报生成（异步 job）

```mermaid
sequenceDiagram
    participant U as 用户
    participant F as 前端
    participant B as 后端 /api
    U->>F: 点击「生成新简报」→ 选择 24h / 7d / 30d → 开始生成
    F->>B: POST /api/reports/generate { range }
    B-->>F: 202 { ok: true, jobId }
    loop 每 600ms，最长约 11 分钟
        F->>B: GET /api/reports/jobs/{jobId}
        B-->>F: { status, progress, stage, streamChars, streamTokens, streamThinkingChars, streamThinkingTokens }
        Note over F: 更新进度条、已生成字数与思考 token 估算
    end
    alt done
        B-->>F: { status: "done", progress: 100, report: { source: "model" | "rules", ... } }
        F->>B: GET /api/reports
        B-->>F: Report 归档（新→旧）
        F-->>U: 关闭弹窗、刷新归档并选中新简报（可复制 / 下载 Markdown / 打印）
    else failed
        B-->>F: { status: "failed", message }
        F-->>U: 弹窗显示错误并保留重试
    end
    Note over F,B: 模型失败或校验失败时 job 仍为 done，report.source=rules（模板回退）
```



---



## 7. 跨域、部署与静态资源



### 7.1 同域部署（推荐）



C++ 服务同时托管 `frontend/` 与 `/api/*`，无需 CORS。



路由（后端实现：`/api/*` 由后端处理，`frontend/` 目录由同一端口挂到 `/`；未匹配的 `/api` 路径返回 JSON 404，不回落 `index.html`）：



```text

/api/*        → 后端处理；未匹配的 /api 路径返回 404 JSON（不要回 index.html）

/             → frontend/index.html

/assets/*     → 静态文件（CSS / JS / 图片）

/404.html     → 可选

其他路径      → 前端使用 Hash 路由，正常不会命中；可回 404 或 index.html

```



静态资源注意：



- `index.html` 中的资源带 `?v=1.4.0` 查询串，**必须忽略查询参数**再定位文件。

- 后端对所有响应（含静态文件）统一加 `Cache-Control: no-store`；如需长缓存，建议在反向代理层按扩展名覆盖。



MIME 类型：



| 扩展名 | Content-Type |

| --- | --- |

| `.html` | `text/html; charset=utf-8` |

| `.css` | `text/css; charset=utf-8` |

| `.js` | `text/javascript; charset=utf-8` |

| `.png` | `image/png` |

| `.csv` | `text/csv; charset=utf-8` |



上传大小：评论 CSV 不再有应用层大小或行数上限；后端 `set_payload_max_length` 设为 `size_t` 最大值（实际受内存/磁盘约束），前端上传 XHR 超时 `600000ms`。Nginx 等反向代理的 `client_max_body_size` 默认值仍可能拦截大文件，如经代理上传大文件需按需放宽（例如 `client_max_body_size 0;` 或足够大的上限）。



### 7.2 分离部署（跨域）



后端需返回 CORS 头：



```http

Access-Control-Allow-Origin: *

Access-Control-Allow-Methods: GET, POST, PUT, PATCH, DELETE, OPTIONS

Access-Control-Allow-Headers: Content-Type, Accept

Cache-Control: no-store

```



> 以上为后端当前实际下发的响应头（对所有响应生效）；不使用 Cookie，因此没有 `Access-Control-Allow-Credentials`。



要求：



- 后端对 `/api/*` 的所有 `OPTIONS` 请求返回 `204`（无 body，已带上述 CORS 头）。

- 前端不使用 Cookie / `credentials`，无需 `Access-Control-Allow-Credentials`。

- R1（`POST /api/reports/generate`，JSON）与 R1b 的跨域调用会触发预检；multipart 上传通常不触发。服务端已对 `/api/*` 的 `OPTIONS` 返回 `204`。

- 当前允许任意来源（`*`），课程演示可接受；生产环境可在 Nginx 层按域名收紧。

- 开发期前端可能运行在 `http://127.0.0.1:8080` 或 `http://localhost:5173` 等端口，建议按需放行。



Nginx 反向代理示例（前端静态站 + 同域 `/api`）：



```nginx

server {

    listen 80;

    server_name your-domain.com;

    client_max_body_size 0;   # 评论上传无应用层大小限制；也可按需设置上限



    root /www/wwwroot/guanlan.1class.top/frontend;

    index index.html;



    location / {

        try_files $uri $uri/ /index.html;

    }



    location /api/ {

        proxy_pass http://127.0.0.1:8080;

        proxy_http_version 1.1;

        proxy_set_header Host $host;

        proxy_set_header X-Real-IP $remote_addr;

        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 10s;

        proxy_send_timeout 120s;

        proxy_read_timeout 120s;

    }

}

```



### 7.3 运维接口（非页面契约）



以下接口用于运维与联调，前端页面不调用，不属于第 3 节主契约。



#### O1 `GET /api/hotnews`



```json

{

  "updatedAt": "2026-12-14 16:30:00",

  "refreshing": false,

  "cooldown": 0,

  "platforms": {

    "weibo": { "count": 51, "fetchedAt": "2026-12-14 16:30:00", "latencyMs": 412, "error": "" }

  }

}

```



| 字段 | 类型 | 说明 |

| --- | --- | --- |

| `updatedAt` | string | 最近一次成功快照时间 `YYYY-MM-DD HH:MM:SS`；无快照时为空串 |

| `refreshing` | boolean | 是否有刷新正在进行 |

| `cooldown` | number | 手动刷新剩余冷却秒数（默认 60，`0` = 可刷新） |

| `platforms` | object | 平台码 → `{count, fetchedAt, latencyMs, error}`；`error` 非空表示该平台最近一次拉取失败 |



#### O2 `POST /api/hotnews/refresh`



手动触发一次刷新（后台线程执行，接口立即返回）：



| 场景 | 状态码 | 响应体 |

| --- | --- | --- |

| 已受理 | `202` | `{"status":"accepted","updatedAt":"2026-12-14 16:30:00"}` |

| 已有刷新在进行 | `409` | `{"message":"已有刷新任务进行中"}` |

| 冷却中 | `429` | `{"message":"刷新过于频繁，请稍后重试","retryAfter":42}` |



> 刷新在后台线程执行，接口始终读内存快照；刷新成功后最新快照会灌入事件库（新增 / 更新事件并落盘 `events.json`），随后 `/api/events` 可见。



---



## 8. 错误处理与降级



### 8.1 前端错误策略



前端不内置演示数据，也没有 mock 回退：



```text

请求成功（2xx + 合法 JSON） → 使用后端数据，顶栏显示「公开热榜」

请求失败（网络错误 / 超时 / 非 2xx / JSON 解析失败）

    → 对应区块显示空态或错误提示，顶栏切换为「接口异常」

```



含义：



- 页面不会白屏，拿不到的区块显示空态，不会混入示例内容。

- 上传与分析失败会展示后端的 `message`，并保留重试按钮。

- 顶栏右侧徽标可快速判断当前数据源状态。



### 8.2 推荐状态码



| 场景 | 状态码 | 响应体 |

| --- | --- | --- |

| 正常读取 | `200` | 对象 / 数组 |

| 已受理（上传评论、手动刷新、创建简报任务） | `202` | `{ "jobId": "job_…" }` / `{ "status": "accepted", "updatedAt": … }` / `{ "ok": true, "jobId": "rjob_…" }` |

| 预检（`OPTIONS /api/*`） | `204` | 空 |

| 请求非法（非 multipart、缺 `file`、文件为空、缺 `eventId`；简报请求体非法或 `range` 非法） | `400` | `{ "message": "..." }` |

| 资源不存在（事件 / 评论任务 / 简报任务 / 未实现的 `/api/hot-topics` / 其他未知 `/api` 路径） | `404` | `{ "message": "..." }` |

| 冲突（已有刷新任务） | `409` | `{ "message": "..." }` |

| 限流（刷新冷却） | `429` | `{ "message": "...", "retryAfter": 秒 }` |

| 服务内部错误 | `500` | `{ "message": "服务内部错误" }` |



注意：



- `413`（文件过大）与 `422`（内容无法解析）当前**未使用**：上传已无大小限制；空文件/参数问题回 `400`；CSV 内容问题发生在异步任务里，通过任务 `failed` + `message` 返回。

- 不要用 `200` 返回 `{ "error": ... }`——前端会把它当正常数据，导致字段缺失报错。

- 不要返回 `204` 作为业务响应（`OPTIONS` 预检除外）：前端 `res.json()` 会抛错。

- 上传与分析任务失败时前端会展示 `message`；其余接口的 `message` 主要用于调试，不作为页面文案。



### 8.3 内容与合规



- 接口只返回公开信息，不返回用户隐私字段。

- 评论内容前端已做 HTML 转义，但后端仍应避免返回脚本标签。

- 演示阶段无鉴权，请勿部署到公网收集真实个人信息。



---



## 9. 联调步骤与验收清单



### 9.1 联调顺序

```text
1. 启动后端（同域托管 frontend/，默认 http://127.0.0.1:8080），打开前端确认「公开热榜」
2. GET /api/hotnews 确认热榜快照就绪；GET /api/overview?range=24h 确认 activeTop10 / active 等指标
3. GET /api/events（默认 Top10，带 topRank，通常约 60 条）；GET /api/events?scope=all（全量）；GET /api/events/{id}
4. GET /api/events/{id}/trend?range=7d
5. GET /api/sources、GET /api/keywords?range=24h、GET /api/ai/status
6. GET /api/reports；POST /api/reports/generate + 轮询 GET /api/reports/jobs/{jobId}；再 GET /api/reports 确认归档
7. POST /api/analysis/comments（选有评论语料的事件）+ 轮询 GET /api/analysis/jobs/{jobId}；GET /api/events/{id} 确认 comments / commentInsight
8. （可选）运维接口 O1 / O2
```

### 9.2 联调命令

```powershell
# 总览
curl.exe -i "http://127.0.0.1:8080/api/overview?range=24h"

# 事件列表：默认 Top10；全量；旧窗口（取一个 id 用于下面的详情 / 趋势）
curl.exe -i "http://127.0.0.1:8080/api/events"
curl.exe -i "http://127.0.0.1:8080/api/events?scope=all"
curl.exe -i "http://127.0.0.1:8080/api/events?withinDays=7"

# 事件详情 / 趋势（把 e-20261222-500 换成实际返回的 id）
curl.exe -i "http://127.0.0.1:8080/api/events/e-20261222-500"
curl.exe -i "http://127.0.0.1:8080/api/events/e-20261222-500/trend?range=7d"

# 信源 / 简报 / 关键词 / AI 研判进度
curl.exe -i "http://127.0.0.1:8080/api/sources"
curl.exe -i "http://127.0.0.1:8080/api/reports"
curl.exe -i "http://127.0.0.1:8080/api/keywords?range=24h"
curl.exe -i "http://127.0.0.1:8080/api/ai/status"

# 上传评论 CSV（成功返回 202 + jobId）
curl.exe -i -F "eventId=e-20261222-500" -F "file=@demo/comments/collect-20261223/bilibili_e-20261222-500_quanzidong-kaoshi.csv" "http://127.0.0.1:8080/api/analysis/comments"

# 查询评论任务（把 jobId 换成上一步返回值）
curl.exe -i "http://127.0.0.1:8080/api/analysis/jobs/job_20261223_001"

# 简报异步生成（成功返回 202 + jobId，再轮询任务）
curl.exe -i -X POST -H "Content-Type: application/json" -d "{\"range\":\"24h\"}" "http://127.0.0.1:8080/api/reports/generate"
curl.exe -i "http://127.0.0.1:8080/api/reports/jobs/rjob_20261223_001"

# 运维：热榜状态 / 手动刷新
curl.exe -i "http://127.0.0.1:8080/api/hotnews"
curl.exe -i -X POST "http://127.0.0.1:8080/api/hotnews/refresh"

# 跨域预检（分离部署时，返回 204）
curl.exe -i -X OPTIONS "http://127.0.0.1:8080/api/reports/generate" -H "Origin: http://127.0.0.1:8080" -H "Access-Control-Request-Method: POST"
```

### 9.3 验收清单

- [ ] 页面顶栏显示「公开热榜」，未出现「接口异常」；停止后端后刷新页面只出现空态/错误提示，不出现任何示例内容。
- [ ] 总览：`volume` / `scanned` 为整数「条」；活跃议题主数字 = `activeTop10` = 默认 `/api/events` 长度，卡片右下角小字显示过滤前 `active`；切换今日 / 近 7 日 / 近 30 日图表与峰值、累计值同步变化（单位「条」）；无数据时显示「数据积累中」。
- [ ] 事件列表：默认只显示当前快照各平台 Top10 事件（通常约 60 条，带 `topRank`，按 `topRank` 升序）；分类筛选（8 类）、按排名 / 最新排序正常；高风险计数与按风险排序因 `risk` 当前不返回而退化（已知限制）。
- [ ] 全量入口：数据导入页事件下拉框来自 `scope=all`（可选到 Top10 之外的旧事件）；顶部搜索 / 事件页关键词搜索会加载全量事件库并命中历史事件。
- [ ] 事件详情：标题、分类、排名、平台来源、`summary` / `url`（有值时）、`timeline`、`related` 正常；有 `ai` 缓存时显示 AI 研判（`source=rules` 标规则版），否则「暂无 AI 研判」。
- [ ] 评论详情：有评论语料时展示 `sentiment` / `stance` 与评论列表（昵称首字符+`***`、单字符 `***`）；已分析事件优先展示服务端 `commentInsight`（`source=rules` 标规则版）；无评论时显示空态。
- [ ] 上传评论 CSV：前端只做 `.csv` / 非空 / `text` 列校验与前 3 条预览（不限大小、行数）；上传后进度条推进，流式阶段显示摘要与「已生成 N 字 · 约 M tokens」/「模型思考中 · 约 N tokens」。
- [ ] 上传完成后：本机导入记录写入 `guanlan-analysis`；重复上传同一批评论时任务 `failed` 并展示「本次上传没有新增评论（为空或与已有语料重复）」；清理本机记录后服务端评论/洞察仍可从详情页看到。
- [ ] 评论详情返回该事件全部语料评论（不再限于 200 条，按 `likes` 降序，昵称打码）；模型 `labels` 必须唯一全覆盖，否则触发重试，重试耗尽整批回退规则版（`labelSource=rules`、`insight.source=rules`）。
- [ ] 数据与信源页：信源卡片、处理链路、分析能力矩阵正常（`pipeline`/`models` 为后端静态文案）。
- [ ] 简报页：`/api/reports` 为空时显示「暂无简报」；「生成新简报」走 `202 → 轮询 job`（每 600ms），显示进度/阶段/token 估算；done 后归档刷新并选中新简报；AI 不可用/校验失败时仍归档 `source=rules` 模板报告（页面标「自动汇总 · 需人工复核」）；复制 / 下载 Markdown / 打印正常。
- [ ] 所有接口 JSON 解析无误（数字不是字符串、数组不是 `null`）；中文无乱码，GBK 编码 CSV 也能分析。
- [ ] 错误码：未知 `/api/xxx` 返回 `404 {"message":"接口不存在"}`；未实现的 `GET /api/hot-topics` 返回 `404`；不存在的 `eventId` 上传返回 `404`；简报非法 `range` 返回 `400`。
- [ ] 运维：`GET /api/hotnews` 有 `updatedAt` 与 6 个平台状态；`POST /api/hotnews/refresh` 返回 `202`，重复调用命中 `409` / `429`。
- [ ] 移动端（宽度 < 768px）侧栏抽屉、卡片布局正常。




---



## 10. 当前前端与契约的已知差异（v1.6，真实未实现项）

v1.4.0 / v1.5 已解决的历史差异：AI 事件研判已接入（`ai` + `/api/ai/status`，默认 60 覆盖当前 Top10 候选）；趋势单位前端已同步为「条 / 次」；简报生成已改为异步 job（`202` + 轮询 `GET /api/reports/jobs/{jobId}`），`/api/reports` 为真实归档；评论上传已取消文件大小与行数限制并接入全量模型分析与 `commentInsight` 持久化；昵称统一打码。v1.6 已删除预警功能/接口/`pendingAlerts` 及前端预警页与入口；详情评论取消 200 条上限；评论模型 `labels` 要求唯一全覆盖（否则重试，耗尽后整批回退规则版）；`/api/sources` 的 `pipeline`/`models` 静态文案已同步为当前 AI 能力（模型 + 规则/模板兜底）。以下只列**当前仍存在**的真实差异与未实现项：

| # | 项 | 当前真实状态 | 说明 / 后续 |
| --- | --- | --- | --- |
| 1 | 事件简报 | 详情页「生成事件简报」是**前端本地 Markdown 汇总**（取事件标题/摘要/分类/排名/AI 研判与建议等字段拼接，支持复制/下载），**不是后端模型生成的独立简报接口** | 无对应后端接口 |
| 2 | `/api/hot-topics`（R3） | 未实现（404）；前端用 `/api/events`（Top10 / `scope=all`）与 `/api/hotnews` 代替（`hotTopics` 保留在 `config.js` ENDPOINTS 但页面不调用） | 预留 |
| 3 | 未返回字段 | `risk` / `riskLevel` / `heat` / `heatDelta` / `mood` / 评论 `tag` / `volumeDelta` / `negativeDelta` / `activeDelta` 当前后端不返回 | 因此事件页「高风险」计数恒 0、按风险排序退化；前端不显示风险徽标与热度值，排名回退展示 `#rank` |
| 4 | 无登录 / 权限 / 账号 | 无鉴权、无用户体系 | 课程演示定位；`Authorization` 仅为未来扩展约定 |
| 5 | 数据导出 / 删除 | 仅支持舆情简报、事件简报的 Markdown 复制/下载与浏览器打印；**无监测清单导出、无自动删除/纠错接口** | 导入页「清除本机记录」只删 `localStorage`，不删服务端 `corpus/` 与 `commentInsights.json` |
| 6 | 任务 / 文件生命周期 | 评论任务与简报任务状态仅存内存（重启后旧 `jobId` 404）；`uploads/` 不自动清理；`analysisManager::prune` 未调用；简报归档仅保留最近 200 条 | `corpus/`、`events.json`、`hotnews.json`、`reports.json`、`commentInsights.json`、`ai/eventInsights.json` 持久化 |
| 7 | 模型降级与估算 | 评论/简报/事件模型失败均降级规则版（`source=rules`、`labelSource=rules`）且不视为任务失败；评论模型 `labels` 必须唯一覆盖本批全部评论，遗漏/重复/越界会重试，耗尽后整批回退规则版（不静默接受部分结果）；评论 `streamThinkingTokens` 为 `38/条 + 120t/s` 估算，简报/评论正文 token 为 `字符/2` 或 `字符/3` 估算，均非实际 usage | 实际 usage 仅在日志用于校准 |
| 8 | 评论全量分析的资源消耗 | 默认 `AICommentBatch=0` 全量一次送 `subq-savant-1.4-free`（4M 上下文），大语料请求耗时/内存/失败风险高；`AICommentBudgetSec=3600`、单次超时 600s；详情一次返回全部评论，极大语料会增大详情响应体与前端渲染量 | 可按部署情况调 `AICommentBatch` 分批或关闭 `AICommentEnabled`（降级规则版） |
| 9 | 简报归档旧记录 | 旧版模板报告没有 `source` 字段，前端按非模型版显示「自动汇总」 | 不影响接口读取 |
| 10 | 评分/标签局限 | 情感、立场、健康度、关键词等仍含规则/统计口径；总览 `positive/neutral/negative` 是标题用词估计，不是全网民意；评论洞察的情感百分比来自模型标签（唯一覆盖全部评论），与详情 `sentiment`（全部落盘评论按 `score` 以 ±0.30 规则分界）口径不同 | 页面已分别标注「基于热榜标题的情绪估计」「规则版」等；AI 结论均需人工复核 |
## 11. 附录



### 11.1 数据参考



- 字段完整定义见本文第 4 节；阶段一已移除内置演示数据（原 `data.js`），页面只使用后端返回值。

- 评论 CSV 示例：[`frontend/docs/comments_sample.csv`](../frontend/docs/comments_sample.csv)（模板样例）；真实公开评论演示数据见 [`demo/comments/README.md`](../demo/comments/README.md)（19 个 CSV / 1099 条）与 [`demo/comments/collect-20261223/README.md`](../demo/comments/collect-20261223/README.md)（当前 Top10 事件 `e-20261222-500` 的 300 条 B 站评论，路径 `demo/comments/collect-20261223/bilibili_e-20261222-500_quanzidong-kaoshi.csv`）。

- 历史截图：`docs/screenshots/`（`dashboard.png` 与 `week15/` 评审图）和 `frontend/docs/preview-*.png` 是早期版本截图/过程记录，其中含已清理的占位文案、旧版案例栏目与演示数据，仅作历史归档，不代表当前界面；当前界面以线上 `https://guanlan.1class.top` 或本地启动后的页面为准。

- 部署与运维：见 [`deploy/README.md`](../deploy/README.md)；Windows 一键部署见 [`deploy/windows/README.md`](../deploy/windows/README.md)。

- 后端模块分层、线程模型与数据流：见 [`backend-architecture.md`](backend-architecture.md)。



### 11.2 前端常量速查



| 项 | 值 | 位置 |

| --- | --- | --- |

| 请求超时 | 常规 8000 ms；`scope=all` 事件 30000 ms；简报创建 POST 30000 ms；简报任务轮询 15000 ms；评论上传 XHR 600000 ms | `config.js` / `api.js` |

| 轮询间隔 / 总时限 | 评论任务 700 ms、最长 60 分钟（`pollAnalysis`）；简报任务 600 ms、最长 11 分钟（`generateReport`）；事件 AI 进度 3000 ms | `api.js` / `app.js` |

| 上传限制 | 无大小/行数上限（仅 `.csv` 扩展名、非空、`text` 列；前端仅预览前 3 条，大文件提示等待） | `app.js` / `api.js` |

| `localStorage` 键 | `guanlan-watch`（重点监测本机标记）、`guanlan-analysis`（本机上传记录与旧洞察兜底；解锁优先服务端 `commentInsight`/`corpus`/`comments`） | `app.js` |

| 分类枚举 | 科技 / 娱乐 / 社会 / 财经 / 体育 / 教育 / 健康 / 国际 | `app.js` |

| 风险枚举 | 高 / 中 / 低 ↔ high / medium / low | `app.js` / `style.css` |

| 立场枚举 | support / neutral / question | `app.js` |

| 信源配色 | weibo / douyin / baidu / zhihu / cctv / bili | `app.js` / `style.css` |



### 11.3 变更记录



| 版本 | 日期 | 说明 |

| --- | --- | --- |

| v1.6 | 2026-12-28 | 第17周后续（对应前端 v1.4.0 删除预警同步）：**删除预警功能** —— 移除 `GET /api/alerts`、`PATCH /api/alerts/{id}`（原 A5/R2）、`overview.pendingAlerts` 与 §4.4/§5.5 契约，前端同步移除预警页/导航与顶栏入口/铃铛角标/`localStorage` 预警状态；`GET /api/events/{id}` 的 `comments` 取消 200 条上限，返回该事件全部语料评论（按 `likes` 降序）；评论模型 `labels` 增加唯一全覆盖校验与重试（遗漏/重复/越界即重试，耗尽后整批回退规则版）；`/api/sources` 静态文案同步为当前 AI 能力；补充第17周后续说明（§15）。其余第17周内容（Top10、评论全量模型、AI 简报异步 job 等）不变 |

| v1.5 | 2026-12-23 | 第17周收尾与模型接入（对应前端 v1.4.0）：Top10 默认过滤 / `scope=all` / `topRank` / `activeTop10`；评论取消文件大小与行数限制、跨批全局去重、4M 评论模型全量分析（`subq-savant-1.4-free`）、`keyFindings`、`commentInsight` 持久化与流式估算字段；AI 舆情简报改为异步 job（`POST /api/reports/generate` 返回 `202 {ok,jobId}` + `GET /api/reports/jobs/{jobId}`）及 Report 新字段（`executiveSummary` → `summary` 映射等）；AI 事件研判默认 TopN 60 并已接入；更新默认配置表、已知差异与验收清单 |

| v1.4 | 2026-12-14 | 后端实现完成：趋势单位由「万条」改为「条」（事件趋势为「在榜次数」）；补充事件 `corpus`、评论 `platformCode` / `batchId` 与规则标注说明；新增运维接口 `/api/hotnews`、`/api/hotnews/refresh`；按实现更新状态码、配置与已知差异 |

| v1.1 | 2026-12-06 | 阶段一：移除演示回退与不可得指标，新增 `/api/keywords`，更新字段必填性、信源配色与验收清单 |

| v1.0 | 2026-12-06 | 首版：基于前端 v1.2.3 的实际依赖整理接口契约 |



---



**维护约定**：接口路径、字段或状态枚举变更时，先更新本文档，再同步前后端实现；`frontend/README.md` 中「接口约定」为速览版，以本文档为准。





## 12. 第16周增量（2026-12-19，历史记录）



> **历史记录**：以下为第16周当时的实现与默认值；其中默认值（如 `AIEventTopN` 20、`AICommentBatch` 60、`AICommentTimeoutSec` 60、`AICommentBudgetSec` 300、同步生成的简报）已在第17周收尾更新，最新口径以 §14 与 §4–§6 为准。



- **事件 AI 研判**：Event 可选 `ai` 字段已实装（见 4.3.1）；另带 `source` (model/rules) 与 `generatedAt`。后台候选=当前快照 top10 事件，再按 TopN（`AIEventTopN`，默认 60，-1=全部，0=关）生成，`AIEventConcurrency` 默认 15；GET 只读缓存。

- **`GET /api/ai/status`**（新增 O3）：事件 AI 进度，字段见 5.10.1。

- **评论 AI 流式分析**：A9 响应 `analyzing` 期带 `streamText`（观点摘要流式文本），`done` 时带 `insight` `{summary, keywords[], positive, neutral, negative, source}`；评论对象带 `labelSource`（`model` / `rules`）。轮询上限放宽到约 330 秒。

- **R1 `POST /api/reports/generate`** 与 **`GET /api/reports`** 已实现（见 5.11 R1 / 5.7）；归档在 `data/reports.json`。

- **整点调度**：hotNews 改为每小时整点 +1 秒强制刷新（启动首刷；手动刷新 60 秒冷却照旧）；`history` 同一整点小时只保留最后一条（手动刷新覆盖该小时点）。

- **新增可选配置**：`AIBaseUrl`（默认 https://opencode.ai/inference/go/openai/v1）、`AIModel`（默认 deepseek-v4.1-flash）、`AIKeyEnv`（默认 OPENCODE_API_KEY）、`AITimeoutSec` 60、`AIRetry` 8、`AIMaxTokens` 1024、`AIVerifySSL` true、`AIEventTopN` 60、`AIEventConcurrency` 15、`AICommentEnabled` true、`AICommentBatch` 60、`AICommentTimeoutSec` 60、`AICommentBudgetSec` 300。





## 13. 第17周增量（2026-12-22）：当前快照 Top10 过滤（历史记录）



> **历史记录**：以下为第17周 12-22 的 Top10 过滤变更记录；12-23 收尾的模型接入、评论/简报异步与配置默认值见 §14。



- **`GET /api/events` 默认**：只返回最新热榜快照里各平台 `rank` 1~10 的事件（直接来自最新 `hotnews` 快照的标题→事件别名匹配，**不是**按 `rankHistory` 最后的排名，也不先过 `withinDays`）。每项新增 `topRank`（快照排名，1~10），`rank` 同值；按 `topRank` 升序。

- `GET /api/events?scope=all`：全量事件库（可叠加 `withinDays=N`）；`?scope=top10` 同默认；`?withinDays=N`（无 scope）仍是旧「近 N 天」窗口。

- **`GET /api/overview`** 新增 `activeTop10`（过滤后的活跃议题数，等于默认事件列表长度）；原 `active` 保留旧口径（过滤前 1 天活跃数，前端右下角小字用）。`volume/scanned/positive/neutral/negative/health/trend` 不变（当时还含 `pendingAlerts`；该字段已在 v1.6 随预警功能删除）。

- **相关事件 `related`**：候选池缩为当前快照 Top10 内的事件 id（避免指向已被过滤掉的事件）。

- **`AIEventTopN` 默认 60**：AI 研判候选改为当前快照 Top10 事件，再截前 N（默认 60 覆盖全部 60 个）；未缓存且未在队列中的逐步生成。`/api/ai/status.total` 随之变成 60。

- **`POST /api/reports/generate`**：「重点事件」改取 Top10 事件；summary 改为「当前快照 Top10 事件 N 个（过滤前活跃议题 M 个）」。旧归档不变。

- 旧事件详情 `/api/events/{id}`、`/trend`、评论上传 API 仍可用（事件仍在库），只是默认列表/搜索若用默认 scope 看不到它们。


- **演示快照冻结**：若数据目录存在 `top10_pin.json`（`{"updatedAt":"...","rows":[{platform,rank,title}]}`，来自某次 `hotnews.json` 快照的各平台前 10），`buildTopList()`/`activeTop10`/AI 候选/related 都改用这份冻结列表；删除文件恢复实时快照。用于演示前提前采评论样本，避免整点换榜后语料失效。


---

## 14. 第17周收尾与模型接入（v1.5，2026-12-23）

本节汇总本轮契约增量；字段级定义以 §4–§6 为准，历史 §12/§13 中与本轮不一致的默认值已被本节取代。

### 14.1 前言与前端 v1.4.0 同步

- 前端 `config.js` 的 `APP_VERSION` 与侧栏版本文案为 **v1.4.0**；契约文档版本为 **v1.5**（两者不是同一版本序列，前端 v1.4.0 消费本契约）。
- 前端已同步：总览「活跃议题」主数字改用 `overview.activeTop10`、右下角小字显示过滤前 `active`；事件列表默认消费 Top10；数据导入页与全局搜索改用 `GET /api/events?scope=all`（导入页/搜索请求超时 30s）；评论上传取消文件大小与行数拦截，展示流式 `streamText` 与 `streamChars/streamTokens/streamThinkingTokens`、`insight.keyFindings`；详情页优先消费服务端 `event.commentInsight`；舆情简报页改走异步 job 并展示进度与 token 估算；评论文本/昵称按 `maskUser` 打码（首字符 + `***`，单字符 `***`）；「关于观澜」展示真实团队信息（观澜：2 位成员 夏永韬（后端）、张皓翔（前端）；东华大学信息智能与科学学院；人工智能专业；专业导论；指导教师 宋晖；联系邮箱 guanlan@1class.top），已删假用户 chip、旧版案例栏目、硬编码规则配置、假归档/「已脱敏」等占位或过期文案。
- 前端无登录/账号体系；`localStorage` 只保存重点监测的本机标记与评论分析本机记录（原预警本机标记已随 v1.6 删除预警而移除）。

### 14.2 Top10 过滤与全量入口

- `GET /api/events` 无参 / `scope=top10`：当前最新快照各平台前 10 对应事件（去重，通常约 60 个，随整点刷新变化；存在 `top10_pin.json` 时用冻结列表）；每项带 `topRank`（1~10），`rank` 同值，按 `topRank` 升序；候选解析基于快照标题→事件别名（不是 `rankHistory` 末项），不先过 `withinDays`。
- `GET /api/events?scope=all`：全量事件库（约 5~6 千条，默认不按时间过滤，可叠加 `withinDays`）；列表无 `topRank`，按 `rank` 升序。
- `GET /api/events?withinDays=N`（无 `scope=top10`）：旧「近 N 天」窗口语义，非法/非正数按 3。
- `GET /api/overview`：新增 `activeTop10`（= 默认 Top10 事件数，过滤后）；`active` 保持过滤前近 1 天事件数；其余指标不变。
- `related` 候选池限定在当前 Top10 事件内；`GET /api/events/{id}`、`/trend`、评论上传接口对全库事件仍可用。

### 14.3 评论全量模型分析与评论洞察持久化

- 取消前后端文件大小与行数限制；`POST /api/analysis/comments` 接收任意大小 CSV（受内存/磁盘约束），返回 `202 {jobId}`；前端上传 XHR 超时 600000ms，轮询每 700ms、最长 60 分钟。
- 跨次上传全局去重（同一事件内 `归一化文本 + 规范平台码`；先载入已有语料），全部重复时任务 `failed`，`message` =「本次上传没有新增评论（为空或与已有语料重复）」。
- 默认 `AICommentEnabled=true`、`AICommentModel=subq-savant-1.4-free`（4M 上下文；空则回退 `AIModel`）、`AICommentBatch=0`（全部评论一次送；正数为兼容分批）、`AICommentReasoningEffort=low`（仅 `subq*` 模型带）、`AICommentTimeoutSec=600`、`AICommentBudgetSec=3600`、`AICommentMaxTokens=120000`、`AICommentExpectedThinkingTokensPerItem=38`、`AICommentThinkingTokensPerSecond=120`、`AIRetry=8`。
- 模型输出 JSON：`summary`（150~250 字，放第一字段用于流式抽取）、`keywords`（3~6）、`keyFindings`（3~5）、`labels[{index, sentiment, score, stance}]`。服务端校验 `labels` 必须用唯一 `index` 覆盖本批全部评论（遗漏/重复/越界即重试，重试耗尽整批回退），不接受部分覆盖；成功时逐条覆盖评论 `score` / `stance` 并标 `labelSource="model"`；失败/未启用/超出预算回退规则版（`labelSource="rules"`，`insight.source="rules"`，任务仍 `done`）。
- 流式字段：`streamText`（观点摘要片段，最新累计值）；`streamChars`（正文 delta 字符数）；`streamTokens=ceil(streamChars/3)`；`streamThinkingTokens=min(条数×38, 已耗时秒×120)`（subq 思考加密，仅为估算，每秒 ticker 推进）。进度 55→90 按 `(估算思考 + streamChars/3)/(条数×38 + (500+条数×70)/3)` 的 `55 + int(35×ratio)` 计算并保持单调；随后 90→100。
- `done.insight`：`summary` / `keywords[]` / `keyFindings[]` / `positive` / `neutral` / `negative`（百分比整数，不是条数）/ `source`。写语料成功后持久化到 `data/commentInsights.json`，`GET /api/events/{id}` 以 `commentInsight` 返回（额外含 `eventId` / `batchId` / `jobId` / `model` / `sampleCount` / `generatedAt`），详情页优先使用。

### 14.4 AI 舆情简报异步 job 与 Report 新字段

- `POST /api/reports/generate` 改为异步：成功 `202 {"ok":true,"jobId":"rjob_YYYYMMDD_NNN"}`（不再同步返回 `report`）；非法请求/`range` 返回 `400 {"message":"..."}`；请求体可为空或 `{"range":"24h"|"7d"|"30d"}`（`focus`/`style` 被忽略）。
- `GET /api/reports/jobs/{jobId}`：返回 `jobId` / `range` / `status`（`queued`/`analyzing`/`done`/`failed`）/ `progress` / `stage` / `streamChars` / `streamTokens` / `streamThinkingChars` / `streamThinkingTokens`；`done` 时带 `report`，`failed` 时带 `message`；不存在返回 404。前端每 600ms 轮询、总时限约 11 分钟。
- 进度：`queued 0` → 取数/构建约 `8` → 流式期间 `max(已有, min(95, 8 + int(87 × ratio)))`，其中 `ratio = min(1, (streamThinkingTokens + streamChars/2) / (AIReportExpectedThinkingTokens + AIReportExpectedChars/2))`，两个 token 估算均为 `ceil(字符数/2)`；`AIReportExpectedThinkingTokens=2600`、`AIReportExpectedChars=3000`（分母 4100，与 `AIReportMaxTokens` 无关）→ `96 校验与归档` → `100 生成完成`。重试时计数归零、进度不回退；AI 未启用/失败回退模板时仍 `done`（`report.source="rules"`）。
- 模型调用：`AIReportTimeoutSec=300`、最多 2 次尝试（`AIRetry` 重试覆盖为 1 次）、`AIReportMaxTokens=20000`、默认模型 `deepseek-v4.1-flash`。模型输出 JSON 字段 `headline` / `executiveSummary`（250~350 字）/ `sections`（要求 6 节：总体态势、重点事件解析、平台与关键词、情绪与立场、风险提示、关注建议，每节 120~250 字）/ `keySignals`（3~5）/ `suggestions`（3~5）/ `citedEventIds` / `dataGaps`；服务端校验要求 `executiveSummary` 非空、`sections` 为 ≥4 项且每项 `title`/`text` 非空，`citedEventIds` 仅保留 `topEvents[].id` 中存在的 id。
- Report 字段（见 4.6）：基础 `id/title/period/status/date/dateShort/weekday/issue/range/createdAt/summary/sections/source/generatedAt`；`source="model"` 时额外 `headline/keySignals/suggestions/citedEventIds/dataGaps/model`。**模型 JSON 的 `executiveSummary` 写入 Report 后字段名为 `summary`，Report 顶层没有 `executiveSummary`**。`source="rules"` 回退模板不含模型扩展字段。归档写入 `data/reports.json`（新→旧，最多 200 条）；任务状态仅存内存。

### 14.5 默认配置（`server/src/core/defaultConfig.cpp`）

| 配置项 | 默认值 | 说明 |
| --- | --- | --- |
| `serverPort` / `frontendPath` | `8080` / `frontend` | 监听端口 / 前端目录（相对 exe 或工作目录解析） |
| `AIBaseUrl` | `https://opencode.ai/inference/go/openai/v1` | OpenAI 兼容入口 |
| `AIModel` | `deepseek-v4.1-flash` | 事件研判与舆情简报默认模型 |
| `AIKeyEnv` | `OPENCODE_API_KEY` | 存放 key 的**环境变量名**；key 不进仓库/config |
| `AITimeoutSec` / `AIRetry` / `AIMaxTokens` / `AIVerifySSL` | `60` / `8` / `1024` / `true` | 通用 AI 客户端参数 |
| `AIEventTopN` | `60` | 事件研判候选=当前快照 Top10 事件，再截前 N；`-1`=全部候选，`0`=关闭 |
| `AIEventConcurrency` | `15` | 事件研判后台并发（1~32） |
| `AICommentEnabled` | `true` | 评论模型分析开关；关闭则直接规则版 |
| `AICommentModel` | `subq-savant-1.4-free` | 4M 上下文评论模型；空=回退 `AIModel` |
| `AICommentBatch` | `0` | 0=全量一次送；正数=按该条数分批 |
| `AICommentReasoningEffort` | `low` | 仅 `subq*` 模型带；空=不带 |
| `AICommentTimeoutSec` / `AICommentBudgetSec` / `AICommentMaxTokens` | `600` / `3600` / `120000` | 单次请求超时 / 任务总预算 / 回复上限 |
| `AICommentExpectedThinkingTokensPerItem` / `AICommentThinkingTokensPerSecond` | `38` / `120` | 评论思考进度估算参数（每条期望思考 tokens、每秒估算 tokens） |
| `AIReportEnabled` | `true` | 简报模型开关；false 直接用模板 |
| `AIReportTimeoutSec` / `AIReportMaxTokens` | `300` / `20000` | 简报单次模型超时（最多 2 次尝试）/ 回复上限 |
| `AIReportExpectedChars` / `AIReportExpectedThinkingTokens` | `3000` / `2600` | 简报流式进度分母（正文期望字符数、思考期望 tokens；不是 max_tokens） |
| `hotNewsBaseUrl` / `hotNewsPath` | `https://news.orz.ai` / `/api/v1/dailynews/` | 公开热榜上游 |
| `hotNewsPlatforms` | `weibo,zhihu,douyin,bilibili,baidu,cctv` | 六个平台码 |
| `hotNewsTimeoutSec` / `hotNewsCacheMinutes` / `hotNewsManualCooldownSec` | `15` / `30` / `60` | 上游超时 / 快照 TTL / 手动刷新冷却 |
| `hotNewsHistoryDays` | `30` | 快照历史保留天数（趋势与关键词） |
| `hotNewsCacheFile` / `hotNewsVerifySSL` / `hotNewsUserAgent` | `hotnews.json` / `false` / `News-Analyzer/0.1` | 快照文件 / 上游 TLS 校验 / UA（Ubuntu 建议设为 `true`） |

> `data/config.json` 中缺失键在内存按上表默认值补齐；模型 key 通过 `AIKeyEnv` 指定的环境变量提供（systemd `Environment=`/`EnvironmentFile=`），**不要把真实 key 写入仓库或文档**。

### 14.6 仍保留的真实未实现项

- 预警功能已于 v1.6 整体删除（接口、`pendingAlerts`、前端页面/入口），不再作为未实现项保留。
- 事件简报仍为前端本地 Markdown 汇总，不是后端模型接口。AI 提示词已外置到 `<dataPath>/prompts/*.md`（见 §15.5；仓库默认为 `data/prompts/`）。
- `/api/hot-topics`（R3）未实现。
- 无登录/账号/权限；无监测清单导出；无自动删除或纠错接口（仅可清除浏览器本机记录）；任务表/上传文件不自动清理；风险/热度等字段仍不返回（见 §10）。


---

## 15. 第17周后续：删除预警、评论返回与标签校验（v1.6，2026-12-28）

本节记录 v1.6 契约增量；未提及的字段与行为沿用 v1.5（§14）。后端改动已在工作区完成，前端队友同步移除预警页面/入口；本次文档同步不含新部署步骤。

### 15.1 删除预警功能（后端 + 前端同步）

- **后端接口删除**：`GET /api/alerts` 路由已从 `server/src/main.cpp` 移除，命中 `/api/*` 兜底返回 `404 {"message":"接口不存在"}`；`PATCH /api/alerts/{id}` 从未实现，原 R2 契约一并删除，不再保留。原 A5（`GET /api/alerts`）与 R2 编号不复用，其他编号保持稳定。
- **总览字段删除**：`overviewBuilder` 删除 `getPendingAlerts()` 与 `pendingAlerts` 字段；`GET /api/overview` 返回不再包含 `pendingAlerts`。
- **简报数据包删除**：`reportAnalyst::buildData()` 的 overview 字段集合与 system prompt 已去掉 `pendingAlerts`/待处置预警说明；模型输入与提示词不再包含任何预警数据。
- **契约删除**：原 §4.4 Alert 数据模型、§5.5 `GET /api/alerts`、R2 PATCH 全部删除；§2.3 的 `alert.time`、§3/§3.1 的 A5/R2 条目、§8.2 的预警 404 示例、§9 的预警联调/验收、§10 的预警限制、§11.2 的 `guanlan-alerts`/预警等级均同步清理。
- **前端同步删除**：前端队友移除 `#/alerts` 预警页与路由分支、侧栏「预警中心」与角标、顶栏预警铃铛/提示点、`API.alerts()` 与 `ENDPOINTS.alerts`、`localStorage` 键 `guanlan-alerts` 及预警状态/统计/筛选代码；总览页与简报页不再展示或请求预警信息。访问 `#/alerts` 按未知路由回退 `#/dashboard`。
- **未改变**：`/api/hot-topics`（R3）仍未实现（404）；无登录/权限、无监测清单导出、无服务端删除/纠错接口等限制不变。

### 15.2 详情评论取消 200 条上限

- `eventsBuilder::buildComments()` 不再截断前 200 条：`GET /api/events/{id}` 的 `comments` 返回该事件语料的**全部评论**，仍按 `likes` 降序（`stable_sort`）。无语料时仍为 `[]`。
- 影响：前端详情页/评论 Tab 渲染评论数等于服务端语料全部条数，响应体随语料规模增长；`sampleCount`/`corpus.count` 口径不变。分析任务接口不返回评论正文。

### 15.3 评论模型 `labels` 唯一全覆盖校验与重试

- 对模型每次返回的 JSON：在 `labels` 为数组的基础上，服务端按本批评论数 `expected`（单批条数；`AICommentBatch=0` 时即全部评论数）校验 `labels`：用 `index` 是否命中 `[0, expected)`、是否重复、是否覆盖全部 `expected` 条统计有效唯一覆盖数 `covered`。
- `covered == expected` 才接受该次返回；否则该次尝试判失败并重试（沿用 `AIRetry`，默认 8 → 最多 9 次尝试），错误信息形如「模型返回的 labels 未覆盖全部评论（有效 x/y）」；缺少 `labels` 数组为「模型返回的 JSON 缺少 labels 数组」。
- 重试耗尽（或超时/超预算/调用失败）时 `commentAnalyst` 返回 `ok=false`，调用方整批保留规则版 `score`/`stance`，评论 `labelSource="rules"`，`insight.source="rules"`；任务仍可为 `done`。不会出现「部分评论用模型标签、其余漏标却当成功」的情况。
- 通过校验后逐条覆盖 `score`/`stance` 并写 `labelSource="model"`；模型成功时 `insight.positive/neutral/negative` 的分母为全部已覆盖评论。若显式配置 `AICommentBatch>0`，每个批次都需各自完成唯一全覆盖校验。

### 15.4 `/api/sources` 静态文案同步

- `pipeline` 第 5 步语料分析文案更新为「CSV 导入 · AI 评论模型 + 规则兜底」；`models` 更新为：事件抽取（规则版，相似度 + 别名表）、情感估计（模型版，标题规则词表 + AI 评论模型）、立场识别（模型版，AI 评论模型）、简报生成（需人工复核，AI 模型 + 模板兜底）。仍为 `sourcesBuilder.cpp` 中的固定展示文案，不随 AI 开关实时变化。

### 15.5 提示词外置（2026-12-28）

- 新增 `server/include/ai/promptStore.h` / `server/src/ai/promptStore.cpp`（`ai::prompts::load/render`）：每次模型调用前从 `<dataPath>/prompts/` 重新读取模板（不用重启）。
- 六个模板与占位符：
  - `comment_system.md`（无占位符）、`comment_user.md`（`{comment_count}`、`{comments}`）
  - `event_ai_system.md`（无）、`event_ai_user.md`（`{title}`、`{summary}`、`{category}`、`{keywords}`、`{platforms}`、`{rank}`、`{firstSeen}`、`{lastSeen}`，以及可选整行占位符 `{summary_line}`、`{category_line}`、`{keywords_line}`、`{platforms_line}`、`{rank_line}`、`{first_seen_line}`、`{last_seen_line}`）
  - `report_system.md`（无）、`report_user.md`（`{data_json}`）
- 仓库 `data/prompts/` 为默认模板与说明（`data/prompts/README.md`）；线上需同步到运行数据目录的 `prompts/`（生产为 `/www/wwwroot/guanlan.1class.top/data/prompts/`）。
- 回退：文件缺失时用内置默认（debug 日志）；文件为空、非普通文件或读取出错的打 warning 并回退内置默认；UTF-8 BOM 会剥离；替换值不会再次扫描占位符。`report_user.md` 缺 `{data_json}` 占位符时告警并回退直接发送数据 JSON 的原行为。
- `comment_system.md` 默认文案同步写明 `labels` 必须用唯一 index 覆盖本批全部评论（0 到 N-1），与 §15.3 的服务端校验一致。
- 除上述模板内容外，接口、字段与校验规则不变。
