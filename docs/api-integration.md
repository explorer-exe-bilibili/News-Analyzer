# 观澜 GUANLAN · 前后端对接文档

| 项目 | 内容 |
| --- | --- |
| 文档版本 | v1.4 |
| 更新日期 | 2026-12-14 |
| 对应前端 | v1.3.0（阶段一：移除演示数据与不可得指标） |
| 对接方式 | HTTP + JSON（UTF-8），前端为纯静态站点 |
| 后端现状 | `server/` 为 C++23（CMake + vcpkg）工程，已实现本契约的 A1–A10 与运维接口；预警、简报暂无数据源，返回 `[]` |

> 本文档以**前端现有代码的实际依赖**为准，定义后端需要提供的接口、字段与行为。前端不包含任何服务端逻辑，后端按本文实现即可完成联调。
>
> v1.4 起同步了后端已实现的口径（数值单位、字段取舍、运维接口与错误码）；前端尚未同步的部分集中记录在第 10 节「当前前端与契约的已知差异」。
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
| 分离部署 | 前端放 Nginx / 对象存储，后端独立域名 | `API_BASE: "https://api.example.com"`（需配置 CORS，见第 7 节） |

> 仓库内的两种部署说明见 [`deploy/README.md`](../deploy/README.md)：Windows 一键打包（[`deploy/windows/README.md`](../deploy/windows/README.md)）与 Ubuntu + 宝塔反向代理（[`deploy/baota/README.md`](../deploy/baota/README.md)）。

### 1.3 联调前置

1. 前端已移除内置演示数据与 `USE_MOCK` 开关：页面会直接请求后端接口，接口失败时显示空态或错误提示，不会出现示例数据。
2. 确认 `API_BASE` 与 `TIMEOUT`：

```js
window.GUANLAN_CONFIG = {
  API_BASE: "",      // 同域留空；跨域填完整地址，例如 "https://api.example.com"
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
| 方法 | `GET` 读取、`POST` 上传 / 手动刷新；`PATCH`（R2）预留，当前未实现（返回 `404`） |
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
| `alert.time` | `今天 HH:mm` / `昨天 HH:mm` | `今天 15:42` | 预警卡片 |
| `timeline[].time` | `HH:mm` | `10:30` | 详情页议题演化 |
| `report.date` | `M月D日` | `12月6日` | 简报刊头、Markdown 导出 |
| `report.dateShort` | `MM/DD`（两位月份） | `12/06` | 归档日期块、下载文件名 |
| `report.weekday` | `星期X` | `星期六` | 简报刊头 |
| `analysis.*.completedAt` | `HH:mm` | `15:42` | 导入历史、解锁条 |

> `event.time` 若不符合上述格式，列表「按最新」会把该事件排到最后（解析失败返回固定大值），但不会报错。
>
> `event.firstSeen` 与 `event.time` 都由后端转成展示文本；`timeline[].time` 由 `rankHistory` 中的时间生成（`HH:mm`）；`alert.time`、`report.*` 当前无数据源（见 5.5 / 5.7），先保持约定即可。

### 2.4 单位

| 字段 | 单位 | 说明 |
| --- | --- | --- |
| `overview.volume`、`overview.scanned` | **条** | 本次抓取到的热榜条目总数（各平台当日快照条数之和），整数；不是全网声量；前端按千分位展示 |
| 总览 `trend.total[]`、`trend.negative[]`、`trend.peak`、`trend.sum` | **条** | 整数；该小时 / 该日窗口内抓取条目数之和 |
| 事件 `trend.total[]`、`trend.peak`、`trend.sum`（含详情内联 24h 趋势） | **次** | 整数；「在榜次数」，每次刷新出现在榜上计 1，不是声量 |
| `event.heat` | **条** | 前端格式化为 `128.6万`；后端当前不返回，缺失时展示排名 `#12` |
| `source.count` | **条** | 前端格式化为 `48.9万` |

> v1.4 起趋势数值统一为**整数**：总览 `trend` 的单位是「条」，事件趋势的单位是「次」。前端图表与提示框里的「万条 / 万」文案尚未同步（见第 10 节第 1 条），联调时以本表为准。

---

## 3. 接口总览

| 编号 | 方法 | 路径 | 调用页面 / 时机 | 是否必需 |
| --- | --- | --- | --- | --- |
| A1 | `GET` | `/api/overview?range=24h\|7d\|30d` | 总览页首屏、切换时间范围；简报页也会调用 | **必需** |
| A2 | `GET` | `/api/events` | 总览页、事件列表、事件详情（关联事件）、数据导入页、简报页 | **必需** |
| A3 | `GET` | `/api/events/{id}` | 事件详情页 | **必需** |
| A4 | `GET` | `/api/events/{id}/trend?range=24h\|7d\|30d` | 详情页切换时间范围 | **必需** |
| A5 | `GET` | `/api/alerts` | 预警中心、简报页 | **必需** |
| A6 | `GET` | `/api/sources` | 总览页信源分布、数据与模型页 | **必需** |
| A7 | `GET` | `/api/reports` | AI 简报页归档列表 | **必需** |
| A8 | `POST` | `/api/analysis/comments` | 上传评论 CSV（multipart） | **必需** |
| A9 | `GET` | `/api/analysis/jobs/{jobId}` | 上传后轮询分析进度（第16周新增可选字段 `streamText` / `insight`） | **必需** |
| A10 | `GET` | `/api/keywords?range=24h\|7d\|30d` | 总览页「高频关键词」，按时间范围请求 | **必需** |
| R1 | `POST` | `/api/reports/generate` | 生成简报（前端当前未调用，简报页本地汇总） | 可选 |
| R2 | `PATCH` | `/api/alerts/{id}` | 预警状态流转（前端目前存 `localStorage`） | 可选 |
| R3 | `GET` | `/api/hot-topics` | 公开热搜榜快照（前端目前用事件列表代替） | 可选 |
| O1 | `GET` | `/api/hotnews` | 运维：查看热榜刷新状态（页面不调用，见 7.3） | 可选 |
| O2 | `POST` | `/api/hotnews/refresh` | 运维：手动触发一次热榜刷新（页面不调用，见 7.3） | 可选 |

> 路径中的 `{id}` 由前端 `encodeURIComponent` 编码；`{jobId}` 同理。后端事件 id 形如 `e-20261214-001`（按天重置序号），`{jobId}` 形如 `job_20261214_001`，前端按字符串处理即可，不要依赖具体格式。

### 3.1 页面 → 接口映射

| 页面（Hash 路由） | 请求的接口 | 关键字段 |
| --- | --- | --- |
| `#/dashboard` | A1 / A2 / A6 / A10 | `overview.*`、`trend`、事件排名排序、`sources`、`keywords` |
| `#/events` | A2 | 事件列表（前端本地筛选/排序） |
| `#/events/:id` | A2 / A3 / A4 | 事件完整对象、`comments`、`trend`、`corpus` |
| `#/alerts` | A5 | 预警等级、状态、指标 |
| `#/reports` | A1 / A2 / A5 / A7 | 指标 + 热点事件 + 待处置预警 + 归档 |
| `#/import` | A2 / A8 / A9 | 事件下拉框、上传任务 |
| `#/sources` | A6 | `sources` / `pipeline` / `models` |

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
| `pendingAlerts` | number | 是 | 待处置预警数；**当前恒为 `0`**（预警模块未接入） |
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
| `rank` | number | 否 | 最新一次上榜排名（1 起），来自 `rankHistory` 末项；为 0 时不返回 |
| `topRank` | number | 否 | 仅在 `/api/events` 的 Top10 默认列表返回：当前快照中该事件的排名（1~10）；此时 `rank` 也等于它、列表按 `topRank` 升序 |
| `heatDelta` | number | 否 | 热度变化百分比；后端当前不返回 |
| `sentiment` | object | 否 | `{ positive, neutral, negative }`；**当前不返回**（情感估计在总览与评论级），前端隐藏情感条 |
| `stance` | object | 否 | `{ support, neutral, question }`；**当前不返回**，立场数据在评论级 |
| `sources` | string[] | 否 | 平台展示名数组（如 `微博` / `B 站` / `央视新闻`），按事件出现过的平台去重 |
| `time` | string | 否 | 相对时间，格式见 2.3，由 `lastSeen` 计算 |
| `firstSeen` | string | 否 | 首发时间展示文本：`今天 HH:mm` / `昨天 HH:mm`，更早为 `M月D日 HH:mm`（格式见 2.3） |
| `summary` | string | 否 | 事件摘要：取热榜正文清洗后的文本（换行/连续空白折叠为单个空格并去首尾空白，最多保留前 160 个字符，超出按 UTF-8 字符边界截断并追加 `…`）；来源无正文时（如百度）不返回。列表与详情均返回 |
| `url` | string | 否 | 原文链接，来自热榜条目 `url`；无值时不返回。列表与详情均返回 |
| `keywords` | string[] | 否 | 标题抽词（≤5 个） |
| `ai` | object | 否 | AI 研判（见 4.3.1）；**当前不返回**，前端展示「AI 研判待接入」 |
| `metrics` | object | 否 | 仅详情返回 `{ platforms }`，见 4.3.2；列表不返回 |
| `timeline` | array | 否 | 仅详情返回，议题演化节点（见 4.3.3），由 `rankHistory` 生成、按时间升序；列表不返回 |
| `comments` | array | 否 | 仅详情返回，代表性评论（见 4.3.4），最多 200 条、按 `likes` 降序；无语料时 `[]` |
| `related` | string[] | 否 | 仅详情返回，最多 2 个其它事件 id，按关键词 Jaccard 相似度（0.65）与标题 2-gram Jaccard 相似度（0.35）加权从高到低排序（同分按 id 升序）；至少共享一个关键词或标题足够相似才入选；无关联时为 `[]`；列表不返回 |
| `corpus` | object | 否 | `{ count, platforms }`：该事件已导入的语料条数与各平台条数（`platforms` 为 `{平台码: 条数}`）；无语料时不返回 |
| `trend` | Trend | 否 | 仅详情内联 24h 趋势；`rankHistory` 为空时 `{}` |

> 事件由热榜标题归并而来：同标题跨平台、轻微改写会并入同一事件；`id` 在首次出现时生成，之后标题改名也不变（详见 [`backend-architecture.md`](backend-architecture.md)）。
>
> 列表按最新排名（`rank`）升序返回，`rank` 缺失的事件排在最后。

#### 4.3.1 `ai` 对象

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `headline` | string | 是 | 一句话研判标题 |
| `summary` | string | 是 | 研判正文 |
| `insights` | string[] | 是 | 关键信号列表，**至少 1 条**（详情页与简报取 `insights[0]`） |
| `suggestions` | string[] | 是 | 建议动作，至少 1 条 |
| `confidence` | number | 是 | 置信度（0–100 整数），前端加 `%` |
| `responseWindow` | string | 是 | 建议响应窗口，如 `24 小时` |

> 第16周已实现：`ai` 由事件 AI 后台服务生成并缓存（data/ai/eventInsights.json），按 TopN 配置（默认 20，-1=全部，0=关闭）覆盖排名靠前事件；另附扩展字段 `source`（`model` / `rules`）与 `generatedAt`。没有缓存的事件仍不返回 `ai`，前端显示「AI 研判待接入」。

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
| `user` | string | 否 | 用户名（CSV 原值，不加 `@`）；缺列时为空串 |
| `platform` | string | 是 | 平台展示名（CSV 原值，如 `微博`）；缺列时为 `未知平台` |
| `platformCode` | string | 是 | 存储用平台码：`weibo` / `zhihu` / `douyin` / `bilibili` / `baidu` / `cctv` / `xhs` / `other` |
| `time` | string | 否 | 评论时间原文（CSV 原值，未做相对化） |
| `text` | string | 是 | 评论正文（前端已做 HTML 转义） |
| `likes` | number | 是 | 点赞数（整数，非数字按 0） |
| `stance` | string | 是 | 立场：`support` / `neutral` / `question`，由 `score` 规则映射 |
| `score` | number | 是 | 情感分 `-1`–`1`（词表极性 / 100，前端保留 2 位小数并加正负号） |
| `batchId` | string | 是 | 导入批次，形如 `b_job_20261214_001` |
| `tag` | string | 否 | 议题标签；**当前后端不返回**（契约保留字段，前端缺失时只渲染正文） |

> `stance` 是**规则映射**：`score ≤ -0.30` 记 `question`（质疑）、`score ≥ 0.30` 记 `support`（支持）、其余 `neutral`。情感分与立场都是**规则估计（词典命中），不是模型识别**，页面必须照此标注。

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
  "url": "https://example.com/news/123",
  "corpus": { "count": 1284, "platforms": { "weibo": 860, "zhihu": 424 } },
  "timeline": [
    { "day": -1, "time": "21:10", "label": "首发", "desc": "微博 · 排名 #8" },
    { "day": 0, "time": "09:15", "label": "峰值", "desc": "微博 · 排名 #3" },
    { "day": 0, "time": "11:30", "label": "扩散", "desc": "知乎 · 排名 #5" },
    { "day": 0, "time": "14:02", "label": "回落", "desc": "微博 · 排名 #6" }
  ],
  "related": ["e-20261214-007", "e-20261213-021"],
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
      "batchId": "b_job_20261214_001"
    }
  ],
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

> 示例仅展示 3 个数据点；实际 `24h` 趋势为 24 个点，`labels` / `total` 等长。

### 4.4 Alert（预警）

> 当前实现：暂无预警数据源，`GET /api/alerts` 恒返回空数组 `[]`（HTTP 200），前端显示空态。下表为第二阶段接入后的字段约定。

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `id` | string | 是 | 唯一标识 |
| `level` | string | 是 | `red` / `orange` / `yellow`，对应红/橙/黄三级（CSS 类名） |
| `levelLabel` | string | 是 | 展示用等级名，如 `红色预警` |
| `priority` | string | 是 | 优先级，如 `P1` / `P2` / `P3` |
| `eventId` | string | 是 | 关联事件 id，必须能在 `/api/events` 中找到（用于「去处置」跳转） |
| `title` | string | 是 | 预警标题 |
| `trigger` | string | 是 | 触发原因说明 |
| `time` | string | 是 | 触发时间展示文本 |
| `status` | string | 是 | `pending`（待处置）/ `watching`（观察中）/ `closed`（已关闭） |
| `owner` | string | 是 | 负责人姓名 |
| `metrics` | array | 是 | `[{ "label": "负面增幅", "value": "+42%" }]`，前端按 `label value` 展示，值建议为字符串 |

> 前端会把用户在页面上的状态变更写入浏览器 `localStorage`（`guanlan-alerts`），并覆盖接口返回值；后端当前无需感知（见 R2）。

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

> 示例中 `sources` / `pipeline` / `models` 各只列 1 项；实际分别最多 6 / 5 / 4 项。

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
| | `value` | string | 是 | 展示文本；后端固定为 `规则版` / `抽样` / `需人工复核` 之一，**不要填准确率百分比**（没有标注测试集） |

`icon` 可用值（来自 `index.html` 的图标 sprite）：`target`、`heart`、`sparkles`、`shield`、`globe`、`zap`、`users`（内部映射为 `user`）、`trend-up`、`message`、`layers`、`flame`、`clock`。使用不存在的名字将渲染为空图标。

> `lastSync` 为最近一次成功快照的 `HH:MM`；无快照时为空串（前端显示 `—`）。
>
> `sources` 来自实时热榜状态，最多 6 个平台（百度热搜 / 微博 / 知乎 / B 站 / 抖音 / 央视新闻），`status` 为 `正常` / `异常`；`pipeline` 固定 5 条、`models` 固定 4 条，缺失时前端显示空态（不回退演示数据）。
>
> `models` 依次为：事件抽取（`规则版`）、情感估计（`规则版`）、立场识别（`抽样`）、简报生成（`需人工复核`）；没有标注测试集，**不要写准确率百分比**。

### 4.6 Report（简报归档）

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `id` | string | 是 | 唯一标识 |
| `title` | string | 是 | 简报标题，如 `今日舆情日报` |
| `period` | string | 是 | 覆盖周期展示文本，如 `近 24 小时` / `12 月 2 日` |
| `status` | string | 是 | 状态展示文本，如 `已生成` |
| `date` | string | 是 | `M月D日` |
| `dateShort` | string | 是 | `MM/DD`（下载文件名的日期来源） |
| `weekday` | string | 是 | `星期X` |
| `issue` | string \| number | 是 | 期号，展示为「第 N 期」 |
| `range` | string | 否 | `24h` / `7d` / `30d`；非 `24h` 时标题显示为「舆情态势专题简报」 |

```json
[
  {
    "id": "r-20261206",
    "title": "今日舆情日报",
    "period": "近 24 小时",
    "status": "已生成",
    "date": "12月6日",
    "dateShort": "12/06",
    "weekday": "星期六",
    "issue": "128",
    "range": "24h"
  }
]
```

> 第16周已实现：`POST /api/reports/generate` 生成并归档到 `data/reports.json`；`GET /api/reports` 返回真实归档数组（新→旧）。每条 Report 在 §4.6 字段之外可带 `createdAt`、`summary`、`sections:[{title,text}]`。数组为空时仍是「暂无简报」空态。

### 4.7 Analysis Job（分析任务）

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `jobId` | string | 是 | 任务 id，形如 `job_20261214_001` |
| `eventId` | string | 是 | 目标事件 id |
| `status` | string | 是 | `queued` / `parsing` / `analyzing` / `done` / `failed` |
| `progress` | number | 是 | 0–100 整数，驱动进度条：解析 CSV 5 → 清洗去重 30 → 情感识别 55 → 生成评论洞察 90 → done 100 |
| `stage` | string | 是 | 当前阶段展示文本（`queued` 时为 `排队中`） |
| `rowCount` | number | 否 | 解析出的有效数据行数；为 0 时不返回 |
| `sampleCount` | number | `done` 时返回 | 写入语料的评论条数，用于「已分析 N 条」 |
| `message` | string | `failed` 时返回 | 失败原因，前端会展示在上传区 |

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
  "positive": 12,
  "neutral": 74,
  "negative": 14,
  "health": 72,
  "healthLabel": "需要关注",
  "pendingAlerts": 0,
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

---

### 5.2 `GET /api/events`

事件列表。总览页、事件列表、详情页关联事件、导入页、简报页都会调用。

**Query**

| 参数 | 类型 | 必填 | 取值 | 说明 |
| --- | --- | --- | --- | --- |
| `scope` | string | 否 | `top10`（默认）、`all` | `top10` = 当前最新快照各平台前 10（严格过滤，最多 60 条）；`all` = 全量事件库（可叠加 `withinDays`） |
| `withinDays` | number | 否 | 正整数 | 只返回最近 N 天出现过的事件（旧窗口语义）；显式传入时（且无 `scope=top10`）按它过滤；非法值按默认 `3` |

**第17周变更（2026-12-22）**：无参默认改为**严格「当前最新快照各平台前 10」事件**（目前 6 平台 ×10 = 60 个，随整点刷新变化）；`?scope=top10` 同；`?scope=all` 返回全量（数据导入页/全局搜索用，可配 `withinDays`）；显式 `?withinDays=N` 保留旧「近 N 天」窗口语义。`rank`/`topRank` 此时都是当前快照排名。分类/关键词筛选与排序仍在浏览器端。

**响应**：Event 数组（见 4.3），按最新排名（`rank`）升序，`rank` 缺失的排最后。列表项只含卡片字段（`id` / `title` / `category` / `keywords` / `rank` / `sources` / `time` / `firstSeen` / `summary` / `url` / `corpus`），不含 `comments` / `trend` / `metrics` / `timeline` / `related`（详情接口才返回）。

> 数组可以为空：总览页会自动隐藏热点榜与 AI 卡片并显示空态；事件列表页显示「暂无事件数据」。

```json
[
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
    "url": "https://example.com/news/123",
    "corpus": { "count": 1284, "platforms": { "weibo": 860, "zhihu": 424 } }
  }
]
```

**前端行为**

- 首屏热点榜按 `heat` 降序（`heat` 不返回时按 `rank` 升序）取前 5 条；AI 研判卡片因 `ai` 不返回而显示占位。
- 分类筛选使用固定枚举 `科技 / 娱乐 / 社会 / 财经 / 体育 / 教育 / 健康 / 国际`；「高风险」统计基于 `risk === "高"`。
- 排序控件：热度（`heat` 降序，缺失时按 `rank` 升序）、最新（解析 `time`）、风险（`高 > 中 > 低`）；`risk` 当前不返回，风险排序会退化为原顺序。

---

### 5.3 `GET /api/events/{id}`

事件详情。`{id}` 为事件标识，例如 `e-20261214-001`。

**路径参数**

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `id` | string | 事件 id，前端已 URL 编码 |

**响应**：单个 Event（见 4.3），额外包含 `comments`（最多 200 条，按 `likes` 降序）、内联 24h `trend`、`timeline`（议题演化）与 `related`（最多 2 个关联事件 id）；`sources` 非空时附带 `metrics{platforms}`。`stance`、`ai` 当前不返回，对应区块显示空态。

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
  "url": "https://example.com/news/123",
  "corpus": { "count": 1284, "platforms": { "weibo": 860, "zhihu": 424 } },
  "timeline": [
    { "day": -1, "time": "21:10", "label": "首发", "desc": "微博 · 排名 #8" },
    { "day": 0, "time": "09:15", "label": "峰值", "desc": "微博 · 排名 #3" },
    { "day": 0, "time": "11:30", "label": "扩散", "desc": "知乎 · 排名 #5" },
    { "day": 0, "time": "14:02", "label": "回落", "desc": "微博 · 排名 #6" }
  ],
  "related": ["e-20261214-007", "e-20261213-021"],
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
      "batchId": "b_job_20261214_001"
    }
  ],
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

前端把「评论洞察是否解锁」保存在浏览器 `localStorage`（键 `guanlan-analysis`），解锁后才会渲染情感分布、立场光谱与代表性观点。但在解锁状态下，**评论正文始终来自本次 `GET /api/events/{id}` 的 `comments` 字段**——分析任务接口只返回数量，不返回评论内容。

因此后端需要保证：

1. 分析完成前：`comments` 返回空数组 `[]`，前端显示锁定卡片，不展示评论。
2. 分析完成后：详情响应从语料库读取真实 `comments`（最多 200 条、按点赞降序），否则代表观点区显示「暂无评论样本」。
3. `related` 由详情接口返回（最多 2 个其它事件 id，无关联时为 `[]`）；前端据此渲染关联事件。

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

### 5.5 `GET /api/alerts`

预警中心列表。当前暂无数据源，恒返回空数组 `[]`（HTTP 200），前端显示空态；下面的字段为第二阶段接入后的约定。返回 Alert 数组（见 4.4），按触发时间倒序。

```json
[
  {
    "id": "alert-1",
    "level": "red",
    "levelLabel": "红色预警",
    "priority": "P1",
    "eventId": "e-20261214-001",
    "title": "景区预约制调整引发负面情绪激增",
    "trigger": "负面声量 30 分钟内上升 42%，超过红色阈值 30%",
    "time": "今天 15:42",
    "status": "pending",
    "owner": "林知遥",
    "metrics": [
      { "label": "负面增幅", "value": "+42%" },
      { "label": "排名跃升", "value": "+18" }
    ]
  }
]
```

**前端行为**

- 顶部统计（待处置 / 观察中 / 已关闭）由 `status` 计数得出。
- 用户在页面上的「转入观察 / 关闭 / 重新打开」只写 `localStorage`，不回传后端（R2 预留）。
- 空数组时显示「当前没有该状态的预警」。

---

### 5.6 `GET /api/sources`

数据与模型页、总览页信源分布。

**响应**：`{ lastSync, sources, pipeline, models }`（见 4.5）；`sources` 最多 6 个平台，`pipeline` 5 条、`models` 4 条，均由后端固定返回。

**前端行为**

- `sources[].share` 直接作为进度条宽度；`count` 用于格式化展示。
- `pipeline`、`models` 由后端固定返回；若缺失（如旧版本）前端显示空态，不回退演示数据。

---

### 5.7 `GET /api/reports`

简报页归档列表。第16周已实现：返回 Report 数组（见 4.6，新的在前），由 `POST /api/reports/generate` 生成并持久化。

**前端行为**

- 第 1 条默认选中；列表可点击切换。
- 「生成新简报」当前是纯前端模拟（四步动画 + 本地插入一条记录），没有调用 R1。
- 复制 / 下载使用前端的 Markdown 模板，不请求后端。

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
@示例用户,微博,2026-12-06 14:00,这是一条示例评论,12
------WebKitFormBoundary...--
```

**成功响应**（HTTP `202 Accepted`）：

```json
{ "jobId": "job_20261214_001" }
```

- `jobId` 必须是字符串，且**不要以 `mock-` 开头**（该前缀会被前端当作本地模拟任务，直接跳过轮询）。
- 原始上传文件保存在 `dataPath/uploads/<jobId>.csv`；响应只返回 `jobId`，其他字段会被忽略。

**失败响应**：

| 场景 | 状态码 | 响应体 |
| --- | --- | --- |
| 非 multipart / 缺少 `file` 字段 | `400` | `{"message":"请使用 multipart/form-data 上传"}` / `{"message":"缺少 file 字段"}` |
| 事件不存在 | `404` | `{"message":"目标事件不存在"}` |
| 文件为空 / 超过 10 MB / 缺少 `eventId` / 服务未就绪 | `400` | `{"message":"上传失败：文件为空、超过 10MB 或服务未就绪"}` |

> CSV 内容问题（缺 `text` 列、行数超限、编码无法识别）不在 HTTP 层报错：任务进入 `failed`，原因通过 `GET /api/analysis/jobs/{jobId}` 的 `message` 返回。

**限制**

| 项 | 限制 | 前端是否校验 |
| --- | --- | --- |
| 文件大小 | ≤ 10 MB | 是（上传前拦截） |
| 数据行数 | ≤ 100,000 行 | 是（解析后拦截） |
| 编码 | UTF-8 / UTF-8 BOM / GBK（后端自动识别） | 前端仅用于预览；上传的是原始字节 |
| 必需列 | 至少一列可映射到 `text` | 是 |
| 扩展名 | `.csv` | 是 |

**超时**：前端 `xhr.timeout = 60000`（60 秒）。后端收到上传后只做落盘 + 入队，立即返回 `202`，解析与标注在后台任务中完成。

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

轮询分析进度。前端在上传成功后立即开始轮询，**间隔 700ms**。

> 第16周起：评论 AI 流式分析的最长时间为 `AICommentBudgetSec`（默认 300 秒），前端轮询上限需放宽到约 330 秒（不再是 84 秒）。轮询期间 `analyzing` 响应会带可选的 `streamText`（流式「观点摘要」，逐步增长）；`done` 响应会带 `insight`：`{summary, keywords[], positive, neutral, negative, source:"model"|"rules"}`。评论对象新增可选 `labelSource`（`model` / `rules`）。

**响应**

进行中：

```json
{ "jobId": "job_20261214_001", "eventId": "e-20261214-001", "status": "analyzing", "progress": 55, "stage": "情感识别" }
```

完成：

```json
{ "jobId": "job_20261214_001", "eventId": "e-20261214-001", "status": "done", "progress": 100, "stage": "生成评论洞察", "rowCount": 1284, "sampleCount": 1284 }
```

失败：

```json
{ "jobId": "job_20261214_001", "eventId": "e-20261214-001", "status": "failed", "progress": 30, "stage": "清洗去重", "message": "CSV 缺少 text 列" }
```

**进度阶段**

| 阶段 | `status` | `progress` | `stage` |
| --- | --- | --- | --- |
| 排队 | `queued` | 0 | `排队中` |
| 解析 CSV | `parsing` | 5 | `解析 CSV` |
| 清洗去重 | `analyzing` | 30 | `清洗去重` |
| 情感识别 | `analyzing` | 55 | `情感识别` |
| 生成评论洞察 | `analyzing` | 90 | `生成评论洞察` |
| 完成 | `done` | 100 | `生成评论洞察` |

**状态机**

```text
queued → parsing → analyzing → done
                     ↘ failed
```

> 任务由单线程串行处理（同一时刻只跑一个任务）；不存在或已过期的任务返回 `404 {"message":"任务不存在"}`。

**前端行为**

- 只识别 `done` 与 `failed`，其余状态继续轮询。
- `progress` 直接驱动进度条；`stage` 显示为当前阶段。
- `done` 后把 `{ eventId, fileName, rowCount, sampleCount, jobId, mode, completedAt, status }` 写入 `localStorage`，解锁该事件详情页。
- 轮询期间请求异常（非 2xx / 超时 / JSON 解析失败）会立即抛错，在上传区展示错误并保留重试按钮，不会转为本地模拟。
- 若 `status === "failed"`，前端展示 `message` 并保持未解锁。
- 轮询 120 次仍未完成时显示「分析超时，请稍后重试」。

**建议**：任务需在前端轮询窗口（约 84 秒）内完成；规则标注通常 1~2 秒。任务只保存在内存，进程重启后旧 `jobId` 会变成 `404`（见架构文档「已知限制」）。

---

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

### 5.10.1 `GET /api/ai/status`（第16周新增）

事件 AI 研判进度，供前端进度条。建议在事件列表/总览页每 2~5 秒轮询（`pending` 与 `running` 都为 0 时停止）。

```json
{ "enabled": true, "model": "deepseek-v4.1-flash", "topN": 20, "total": 20, "done": 7, "degraded": 1, "running": 8, "pending": 4, "failed": 0, "updatedAt": "2026-12-19 10:03:20" }
```

| 字段 | 说明 |
| --- | --- |
| `enabled` | AI 是否启用（AIBaseUrl 与 AIKeyEnv 指向的环境变量是否就绪） |
| `model` | 当前模型名 |
| `topN` | AIEventTopN 配置（-1=全部，0=关闭） |
| `total` | 本轮候选事件数 |
| `done` | 已得到模型版研判的候选数 |
| `degraded` | 模型失败、已写规则模板版（`source=rules`）的候选数（下次整点会重试） |
| `running` / `pending` | 正在请求 / 队列等待的事件数 |
| `failed` | 本轮剩余未成功数（= total - done - degraded - running - pending） |
| `updatedAt` | 最近一次 worker 完成时间 |

### 5.11 预留接口

以下接口前端配置中已预留，但当前页面逻辑没有调用，后端可按优先级延后实现。

#### R1 `POST /api/reports/generate`（可选）

**已实现（2026-12-19）**：同步生成、模板式（不调模型，很快返回）；请求体字段 `focus`/`style` 可省略且当前忽略。成功 200 `{ "ok": true, "report": { ...完整 Report 对象... } }`；非法 range → 400 `{"message":"range 只支持 24h / 7d / 30d"}`。前端需要把本地四步模拟改为调用本接口，生成后重新 GET /api/reports 取归档。

**请求**

```json
{ "range": "24h", "focus": ["教育", "文化"], "style": "研判型 · 面向决策者" }
```

**响应**

```json
{ "ok": true, "report": { "id": "r-20261206", "title": "今日舆情日报" } }
```

超时：若后端 12 秒内无法生成，建议改成异步任务 + 轮询，再与前端约定新接口。

#### R2 `PATCH /api/alerts/{id}`（可选）

当前预警状态只存在浏览器 `localStorage`，`PATCH /api/alerts/{id}` 未实现（命中 `/api/*` 兜底，返回 `404 {"message":"接口不存在"}`）。正式化时建议：

```http
PATCH /api/alerts/alert-1
Content-Type: application/json

{ "status": "watching" }
```

响应返回更新后的 Alert 对象。前端需要同步改造（目前未调用）。

#### R3 `GET /api/hot-topics`（可选）

公开热搜榜快照。当前前端用 `/api/events` 代替；原始热榜状态已通过 `/api/hotnews`（运维接口，见 7.3）暴露，`/api/hot-topics` 仍未实现。若实现，建议返回：

```json
{
  "syncedAt": "2026-12-06T14:00:00+08:00",
  "items": [
    { "rank": 1, "title": "话题名称", "heat": 1286000, "url": "https://example.com/topic" }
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
    U->>F: 打开 #/events/e-20261214-001
    F->>B: GET /api/events/e-20261214-001
    B-->>F: Event（含 comments / trend / corpus）
    F->>L: 读取 guanlan-analysis
    alt 该事件未解锁
        F-->>U: 显示「评论洞察尚未解锁」+ 上传入口
    else 已解锁
        F-->>U: 展示情感分布 / 立场光谱 / 代表性观点
    end
    U->>F: 切换 7 天
    F->>B: GET /api/events/e-20261214-001/trend?range=7d
    B-->>F: Trend
    F-->>U: 重绘传播曲线
```

### 6.3 上传评论 CSV → 分析 → 解锁

```mermaid
sequenceDiagram
    participant U as 用户
    participant F as 前端
    participant B as 后端 /api
    participant L as localStorage
    U->>F: 选择事件 + 拖入 CSV
    F->>F: 本地解析（编码 / 字段 / 行数 / 预览）
    U->>F: 点击「上传并开始分析」
    F->>B: POST /api/analysis/comments (multipart)
    B-->>F: { jobId }
    loop 每 700ms，最多 120 次
        F->>B: GET /api/analysis/jobs/{jobId}
        B-->>F: { status, progress, stage }
    end
    B-->>F: { status: "done", sampleCount }
    F->>L: 写入 guanlan-analysis[eventId]
    F-->>U: 显示「评论分析完成，事件已解锁」
    Note over F,B: 完成后再次进入详情页，需从 GET /api/events/{id} 拿到真实 comments
```

### 6.4 简报生成

```mermaid
sequenceDiagram
    participant U as 用户
    participant F as 前端
    participant B as 后端 /api
    U->>F: 点击「生成新简报」
    F-->>U: 四步生成动画（当前为本地模拟）
    F->>F: 在归档列表插入一条本地记录
    Note over F,B: 后端未实现 R1（当前 404）；接入后可改为调用 POST /api/reports/generate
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

- `index.html` 中的资源带 `?v=1.3.0` 查询串，**必须忽略查询参数**再定位文件。
- 后端对所有响应（含静态文件）统一加 `Cache-Control: no-store`；如需长缓存，建议在反向代理层按扩展名覆盖。

MIME 类型：

| 扩展名 | Content-Type |
| --- | --- |
| `.html` | `text/html; charset=utf-8` |
| `.css` | `text/css; charset=utf-8` |
| `.js` | `text/javascript; charset=utf-8` |
| `.png` | `image/png` |
| `.csv` | `text/csv; charset=utf-8` |

上传大小：评论 CSV 上限 10 MB；后端 multipart 请求体上限为 11 MB（`set_payload_max_length`），反向代理建议 `client_max_body_size 12m` 留出余量。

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
- 若接入 R1（`POST /api/reports/generate`，JSON）会触发预检；multipart 上传通常不触发，但服务端已支持 `OPTIONS`。
- 当前允许任意来源（`*`），课程演示可接受；生产环境可在 Nginx 层按域名收紧。
- 开发期前端可能运行在 `http://127.0.0.1:8080` 或 `http://localhost:5173` 等端口，建议按需放行。

Nginx 反向代理示例（前端静态站 + 同域 `/api`）：

```nginx
server {
    listen 80;
    server_name your-domain.com;
    client_max_body_size 12m;

    root /www/wwwroot/guanlan/frontend;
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
| 已受理（上传、手动刷新） | `202` | `{ "jobId": ... }` / `{ "status": "accepted" }` |
| 预检（`OPTIONS /api/*`） | `204` | 空 |
| 请求非法（非 multipart、缺 `file`、文件为空 / 超 10 MB） | `400` | `{ "message": "..." }` |
| 资源不存在（事件 / 任务 / 未知 `/api` 路径） | `404` | `{ "message": "..." }` |
| 冲突（已有刷新任务） | `409` | `{ "message": "..." }` |
| 限流（刷新冷却） | `429` | `{ "message": "...", "retryAfter": 秒 }` |
| 服务内部错误 | `500` | `{ "message": "服务内部错误" }` |

注意：

- `413`（文件过大）与 `422`（内容无法解析）当前**未使用**：上传超限统一回 `400`；CSV 内容问题发生在异步任务里，通过任务 `failed` + `message` 返回。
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
1. 启动服务，确认前端能打开（同域时 / 由后端直接托管）
2. GET /api/hotnews 确认热榜快照已就绪（首次启动约 1 秒后自动刷新）
3. GET /api/events + /api/events/{id}（事件列表与详情）
4. GET /api/overview（总览指标与趋势）
5. GET /api/sources、/api/alerts、/api/reports、/api/keywords
6. GET /api/events/{id}/trend
7. POST /api/analysis/comments + 轮询 /api/analysis/jobs/{jobId}
8. （可选）运维接口 O1 / O2
```

### 9.2 联调命令

```powershell
# 总览
curl.exe -i "http://127.0.0.1:8080/api/overview?range=24h"

# 事件列表（取一个 id 用于下面的详情 / 趋势）
curl.exe -i "http://127.0.0.1:8080/api/events"
curl.exe -i "http://127.0.0.1:8080/api/events?withinDays=7"

# 事件详情 / 趋势（把 e-20261214-001 换成实际返回的 id）
curl.exe -i "http://127.0.0.1:8080/api/events/e-20261214-001"
curl.exe -i "http://127.0.0.1:8080/api/events/e-20261214-001/trend?range=7d"

# 预警 / 信源 / 简报 / 关键词
curl.exe -i "http://127.0.0.1:8080/api/alerts"
curl.exe -i "http://127.0.0.1:8080/api/sources"
curl.exe -i "http://127.0.0.1:8080/api/reports"
curl.exe -i "http://127.0.0.1:8080/api/keywords?range=24h"

# 上传评论 CSV（成功返回 202 + jobId）
curl.exe -i -F "eventId=e-20261214-001" -F "file=@frontend/docs/comments_sample.csv" "http://127.0.0.1:8080/api/analysis/comments"

# 查询任务（把 jobId 换成上一步返回值）
curl.exe -i "http://127.0.0.1:8080/api/analysis/jobs/job_20261214_001"

# 运维：热榜状态 / 手动刷新
curl.exe -i "http://127.0.0.1:8080/api/hotnews"
curl.exe -i -X POST "http://127.0.0.1:8080/api/hotnews/refresh"

# 跨域预检（分离部署时，返回 204）
curl.exe -i -X OPTIONS "http://127.0.0.1:8080/api/analysis/comments" -H "Origin: http://127.0.0.1:8080" -H "Access-Control-Request-Method: POST"
```

### 9.3 验收清单

- [ ] 页面顶栏显示「公开热榜」，未出现「接口异常」
- [ ] 停止后端后刷新页面：只出现空态/错误提示，不出现任何示例内容
- [ ] 总览：指标数字与后端一致（`volume` / `scanned` 为整数「条」）；切换今日 / 近 7 日 / 近 30 日，图表与峰值、累计值同步变化；无数据时显示「数据积累中」
- [ ] 事件列表：分类筛选（8 类）、按排名 / 最新排序、关键词搜索正常；默认只返回近 3 天事件（`withinDays`）
- [ ] 事件详情：标题、分类、排名、平台来源、`summary` / `url`（有值时）、`timeline`、`related` 正常；无评论时显示「暂无评论样本」
- [ ] 上传示例 CSV：进度条推进；失败时展示后端 `message` 并保留重试按钮
- [ ] 解锁后详情页展示的是**后端真实评论**，不是示例评论
- [ ] 预警：`/api/alerts` 返回 `[]` 时页面显示空态，不报错；接入数据源后再验收等级 / 状态 / 指标
- [ ] 数据与信源页：信源卡片、处理链路、分析能力矩阵正常
- [ ] 简报页：`/api/reports` 返回 `[]` 时显示「暂无简报」空态；复制 / 下载 Markdown 正常
- [ ] 所有接口 JSON 解析无误（数字不是字符串、数组不是 `null`）
- [ ] 中文无乱码；上传 GBK 编码 CSV 也能分析
- [ ] 错误码：未知 `/api/xxx` 返回 `404 {"message":"接口不存在"}`；不存在的 `eventId` 上传返回 `404`
- [ ] 运维：`GET /api/hotnews` 有 `updatedAt` 与 6 个平台状态；`POST /api/hotnews/refresh` 返回 `202`，重复调用命中 `409` / `429`
- [ ] 移动端（宽度 < 768px）侧栏抽屉、卡片布局正常

---

## 10. 当前前端与契约的已知差异

阶段一（v1.3.0）已完成的减法：

- 移除内置演示数据与全部 mock 回退：接口失败只显示空态或错误提示，页面不再混入示例内容。
- 移除不可得指标：全网声量、扫描量、意见领袖、传播速度、健康度基线、24h 负面曲线、日均采集量、平均延迟、解析成功率；总览改为「监测声量 / 本次抓取条数」。
- 事件分类对齐上游 8 类：科技 / 娱乐 / 社会 / 财经 / 体育 / 教育 / 健康 / 国际。
- 信源配色改为「百度热搜 / 央视新闻」，移除小红书与新闻客户端。
- 预警角标改为读取 `/api/alerts`；高频关键词改为 `/api/keywords`；情感分布统一标注「基于热榜标题的情绪估计」。

仍属第二阶段 / 尚未同步：

| # | 项 | 当前状态 | 计划 |
| --- | --- | --- | --- |
| 1 | 趋势单位文案 | 前端图表与提示框仍写「万条 / 万」，后端已改为整数「条」（事件趋势为「次」） | 前端 v1.4 同步文案与千分位格式 |
| 2 | AI 研判 | 后端不返回 `ai`，前端显示「AI 研判待接入」 | 接入模型后填充 |
| 3 | 简报生成 | 前端本地汇总，`POST /api/reports/generate` 未实现（404） | 第二阶段接入 R1 |
| 4 | 预警状态 | 只写 `localStorage`；`/api/alerts` 返回 `[]`，`PATCH /api/alerts/{id}` 未实现 | 接入预警数据源与 R2 |
| 5 | 评论标注 | 情感分与立场为规则估计（词典命中），非模型识别；页面按「规则版」标注 | 保持标注；后续再评估模型 |

> 以上差异不影响后端接口的使用；前端会在下一版逐项接入并同步更新本文档。

## 11. 附录

### 11.1 数据参考

- 字段完整定义见本文第 4 节；阶段一已移除内置演示数据（原 `data.js`），页面只使用后端返回值。
- 评论 CSV 示例见 [`frontend/docs/comments_sample.csv`](../frontend/docs/comments_sample.csv)。
- 界面截图见 `frontend/docs/*.png`。
- 部署与运维：见 [`deploy/README.md`](../deploy/README.md)；Windows 一键部署见 [`deploy/windows/README.md`](../deploy/windows/README.md)。
- 后端模块分层、线程模型与数据流：见 [`backend-architecture.md`](backend-architecture.md)。

### 11.2 前端常量速查

| 项 | 值 | 位置 |
| --- | --- | --- |
| 请求超时 | 8000 ms（上传 60000 ms） | `config.js` / `api.js` |
| 轮询间隔 / 次数 | 700 ms × 120 次 | `api.js` |
| 上传限制 | 10 MB / 100,000 行 | `app.js` |
| `localStorage` 键 | `guanlan-alerts`（预警状态）、`guanlan-watch`（重点监测）、`guanlan-analysis`（评论解锁） | `app.js` |
| 分类枚举 | 科技 / 娱乐 / 社会 / 财经 / 体育 / 教育 / 健康 / 国际 | `app.js` |
| 风险枚举 | 高 / 中 / 低 ↔ high / medium / low | `app.js` / `style.css` |
| 立场枚举 | support / neutral / question | `app.js` |
| 预警等级 | red / orange / yellow | `CSS` / `app.js` |
| 信源配色 | weibo / douyin / baidu / zhihu / cctv / bili | `app.js` / `style.css` |

### 11.3 变更记录

| 版本 | 日期 | 说明 |
| --- | --- | --- |
| v1.4 | 2026-12-14 | 后端实现完成：趋势单位由「万条」改为「条」（事件趋势为「在榜次数」）；补充事件 `corpus`、评论 `platformCode` / `batchId` 与规则标注说明；新增运维接口 `/api/hotnews`、`/api/hotnews/refresh`；按实现更新状态码、配置与已知差异 |
| v1.1 | 2026-12-06 | 阶段一：移除演示回退与不可得指标，新增 `/api/keywords`，更新字段必填性、信源配色与验收清单 |
| v1.0 | 2026-12-06 | 首版：基于前端 v1.2.3 的实际依赖整理接口契约 |

---

**维护约定**：接口路径、字段或状态枚举变更时，先更新本文档，再同步前后端实现；`frontend/README.md` 中「接口约定」为速览版，以本文档为准。


## 12. 第16周增量（2026-12-19）

- **事件 AI 研判**：Event 可选 `ai` 字段已实装（见 4.3.1）；另带 `source` (model/rules) 与 `generatedAt`。后台候选=当前快照 top10 事件，再按 TopN（`AIEventTopN`，默认 60，-1=全部，0=关）生成，`AIEventConcurrency` 默认 15；GET 只读缓存。
- **`GET /api/ai/status`**（新增 O3）：事件 AI 进度，字段见 5.10.1。
- **评论 AI 流式分析**：A9 响应 `analyzing` 期带 `streamText`（观点摘要流式文本），`done` 时带 `insight` `{summary, keywords[], positive, neutral, negative, source}`；评论对象带 `labelSource`（`model` / `rules`）。轮询上限放宽到约 330 秒。
- **R1 `POST /api/reports/generate`** 与 **`GET /api/reports`** 已实现（见 5.11 R1 / 5.7）；归档在 `data/reports.json`。
- **整点调度**：hotNews 改为每小时整点 +1 秒强制刷新（启动首刷；手动刷新 60 秒冷却照旧）；`history` 同一整点小时只保留最后一条（手动刷新覆盖该小时点）。
- **新增可选配置**：`AIBaseUrl`（默认 https://opencode.ai/inference/go/openai/v1）、`AIModel`（默认 deepseek-v4.1-flash）、`AIKeyEnv`（默认 OPENCODE_API_KEY）、`AITimeoutSec` 60、`AIRetry` 8、`AIMaxTokens` 1024、`AIVerifySSL` true、`AIEventTopN` 60、`AIEventConcurrency` 15、`AICommentEnabled` true、`AICommentBatch` 60、`AICommentTimeoutSec` 60、`AICommentBudgetSec` 300。


## 13. 第17周增量（2026-12-22）：当前快照 Top10 过滤

- **`GET /api/events` 默认**：只返回最新热榜快照里各平台 `rank` 1~10 的事件（直接来自最新 `hotnews` 快照的标题→事件别名匹配，**不是**按 `rankHistory` 最后的排名，也不先过 `withinDays`）。每项新增 `topRank`（快照排名，1~10），`rank` 同值；按 `topRank` 升序。
- `GET /api/events?scope=all`：全量事件库（可叠加 `withinDays=N`）；`?scope=top10` 同默认；`?withinDays=N`（无 scope）仍是旧「近 N 天」窗口。
- **`GET /api/overview`** 新增 `activeTop10`（过滤后的活跃议题数，等于默认事件列表长度）；原 `active` 保留旧口径（过滤前 1 天活跃数，前端右下角小字用）。`volume/scanned/positive/neutral/negative/health/trend/pendingAlerts` 不变。
- **相关事件 `related`**：候选池缩为当前快照 Top10 内的事件 id（避免指向已被过滤掉的事件）。
- **`AIEventTopN` 默认 60**：AI 研判候选改为当前快照 Top10 事件，再截前 N（默认 60 覆盖全部 60 个）；未缓存且未在队列中的逐步生成。`/api/ai/status.total` 随之变成 60。
- **`POST /api/reports/generate`**：「重点事件」改取 Top10 事件；summary 改为「当前快照 Top10 事件 N 个（过滤前活跃议题 M 个）」。旧归档不变。
- 旧事件详情 `/api/events/{id}`、`/trend`、评论上传 API 仍可用（事件仍在库），只是默认列表/搜索若用默认 scope 看不到它们。

- **演示快照冻结**：若数据目录存在 `top10_pin.json`（`{"updatedAt":"...","rows":[{platform,rank,title}]}`，来自某次 `hotnews.json` 快照的各平台前 10），`buildTopList()`/`activeTop10`/AI 候选/related 都改用这份冻结列表；删除文件恢复实时快照。用于演示前提前采评论样本，避免整点换榜后语料失效。
