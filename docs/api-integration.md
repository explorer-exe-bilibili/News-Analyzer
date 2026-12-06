# 观澜 GUANLAN · 前后端对接文档

| 项目 | 内容 |
| --- | --- |
| 文档版本 | v1.0 |
| 更新日期 | 2026-12-06 |
| 对应前端 | v1.2.3（`frontend/assets/js/config.js` 中的 `APP_VERSION`） |
| 对接方式 | HTTP + JSON（UTF-8），前端为纯静态站点 |
| 后端现状 | `server/` 为 C++（CMake + vcpkg）工程，目前仅打印版本信息，尚未提供 HTTP 服务与 `/api/*` 接口 |

> 本文档以**前端现有代码的实际依赖**为准，定义后端需要提供的接口、字段与行为。前端不包含任何服务端逻辑，后端按本文实现即可完成联调。
>
> 前端侧代码位置：数据访问层 [`frontend/assets/js/api.js`](../frontend/assets/js/api.js)，接口配置 [`frontend/assets/js/config.js`](../frontend/assets/js/config.js)，页面与字段消费 [`frontend/assets/js/app.js`](../frontend/assets/js/app.js)，演示数据 [`frontend/assets/js/data.js`](../frontend/assets/js/data.js)。

---

## 1. 概览

### 1.1 架构

```text
┌──────────────────────────┐          HTTP/JSON          ┌──────────────────────────┐
│  前端静态站点（本仓库）    │  GET  /api/overview ...     │  C++ 后端（server/）      │
│  index.html + assets/*    │ ──────────────────────────▶ │  ① 采集公开热搜           │
│  Hash 路由 / 手写 SVG     │ ◀────────────────────────── │  ② 事件聚类 / 情感 / 立场  │
│  localStorage 演示状态    │      JSON（UTF-8）           │  ③ 预警 / 简报 / CSV 分析  │
└──────────────────────────┘                             └──────────────────────────┘
```

- 前端无构建步骤、无 npm 依赖、无第三方 CDN，整个 `frontend/` 目录可直接静态托管。
- 前端通过 `window.GUANLAN_CONFIG.API_BASE` 决定请求发往哪里：留空即同域 `/api/...`。
- 后端未就绪时前端自动回退到内置演示数据，页面不会白屏（详见第 8 节）。

### 1.2 部署形态（二选一）

| 形态 | 说明 | 前端配置 |
| --- | --- | --- |
| **同域（推荐）** | C++ 服务同时托管静态文件与 `/api/*` | `API_BASE: ""` |
| 分离部署 | 前端放 Nginx / 对象存储，后端独立域名 | `API_BASE: "https://api.example.com"`（需配置 CORS，见第 7 节） |

### 1.3 联调前置

1. 打开 [`frontend/assets/js/config.js`](../frontend/assets/js/config.js)，将 `USE_MOCK` 改为 `false`（默认 `true` 时**不会发出任何网络请求**，所有页面走演示数据）。
2. 确认 `API_BASE` 与 `TIMEOUT`：

```js
window.GUANLAN_CONFIG = {
  API_BASE: "",      // 同域留空；跨域填完整地址，例如 "https://api.example.com"
  USE_MOCK: false,   // 联调时必须为 false
  TIMEOUT: 6000,     // 常规接口超时（毫秒）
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
| 方法 | `GET` 读取、`POST` 上传 / 生成、`PATCH` 预留 |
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
| 字段命名 | `camelCase`（与 `data.js` 一致） |
| 数组 | 空列表必须返回 `[]`，**禁止返回 `null`**（前端会直接 `.map/.filter`） |
| 数字 | 必须是 JSON `number`，禁止返回字符串（前端会做 `toFixed`、除法、求和） |
| 百分比 | 取值 `0`–`100` 的数字，**不要带 `%` 号** |
| 空值 | 可选字段可省略，但必填字段必须存在；不要用 `-` 之类的占位符代替数字 |
| 额外字段 | 前端会忽略未使用的字段，可自由扩展 |
| 缓存 | 建议 `/api/*` 返回 `Cache-Control: no-store`，避免联调时读到旧数据 |

### 2.3 时间与展示字符串

前端把若干时间字段当作**可直接展示的中文文本**，同时部分排序逻辑会解析它们，因此格式必须统一：

| 字段 | 格式 | 示例 | 前端用途 |
| --- | --- | --- | --- |
| `event.time` | `N 分钟前` / `N 小时前` / `N 天前` | `3 小时前` | 事件卡片、热点榜展示；事件列表「按最新」排序会解析其中的数字与单位 |
| `event.firstSeen` | `今天 HH:mm` / `昨天 HH:mm` / `MM月DD日 HH:mm` | `昨天 21:10` | 详情页「首发」 |
| `alert.time` | `今天 HH:mm` / `昨天 HH:mm` | `今天 15:42` | 预警卡片 |
| `timeline[].time` | `HH:mm` | `10:30` | 详情页议题演化 |
| `report.date` | `M月D日` | `12月6日` | 简报刊头、Markdown 导出 |
| `report.dateShort` | `MM/DD`（两位月份） | `12/06` | 归档日期块、下载文件名 |
| `report.weekday` | `星期X` | `星期六` | 简报刊头 |
| `analysis.*.completedAt` | `HH:mm` | `15:42` | 导入历史、解锁条 |

> `event.time` 若不符合上述格式，列表「按最新」会把该事件排到最后（解析失败返回固定大值），但不会报错。

### 2.4 单位

| 字段 | 单位 | 说明 |
| --- | --- | --- |
| `overview.volume`、`overview.scanned` | **条** | 前端按「万条」格式化（`1286420` → `128.6 万条`） |
| `event.heat` | **条** | 前端格式化为 `128.6万` |
| `source.count` | **条** | 前端格式化为 `48.9万` |
| `trend.total[]`、`trend.negative[]`、`trend.peak`、`trend.sum` | **万条** | 图表与提示框直接标「万」 |

> 注意 `event.heat` 是「条」而 `trend.*` 是「万条」，两者口径不同，不要混用。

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
| A9 | `GET` | `/api/analysis/jobs/{jobId}` | 上传后轮询分析进度 | **必需** |
| R1 | `POST` | `/api/reports/generate` | 生成简报（前端目前已预留，当前为本地模拟） | 可选 |
| R2 | `PATCH` | `/api/alerts/{id}` | 预警状态流转（前端目前存 `localStorage`） | 可选 |
| R3 | `GET` | `/api/hot-topics` | 公开热搜榜快照（前端目前用事件列表代替） | 可选 |

> 路径中的 `{id}` 由前端 `encodeURIComponent` 编码；`{jobId}` 同理。`id` 建议使用英文 slug（如 `phone-class`），避免 `/`、`?`、`#`。

### 3.1 页面 → 接口映射

| 页面（Hash 路由） | 请求的接口 | 关键字段 |
| --- | --- | --- |
| `#/dashboard` | A1 / A2 / A6 | `overview.*`、`trend`、事件热度排序、`sources` |
| `#/events` | A2 | 事件列表（前端本地筛选/排序） |
| `#/events/:id` | A2 / A3 / A4 | 事件完整对象、`comments`、`trend`、`related` |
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
| `volume` | number | 是 | 监测窗口内全网声量（条） |
| `volumeDelta` | number | 是 | 较昨日变化（百分比，可带负号），前端自动加 `%` |
| `negative` | number | 是 | 负面占比（0–100，可含 1 位小数） |
| `negativeDelta` | number | 是 | 负面占比较昨日变化（百分点，可带负号），前端取绝对值并加 `pp` |
| `active` | number | 是 | 活跃议题数 |
| `activeDelta` | number | 是 | 活跃议题较昨日变化（个） |
| `health` | number | 是 | 舆情健康度（0–100 的整数） |
| `healthLabel` | string | 是 | 健康度标签，如 `总体平稳` |
| `positive` | number | 是 | 正面占比（0–100） |
| `neutral` | number | 是 | 中性占比（0–100） |
| `scanned` | number | 是 | 解析内容总条数（条） |
| `pendingAlerts` | number | 是 | 待处置预警数（用于顶栏与首屏文案） |
| `trend` | Trend | 是 | **必须与请求的 `range` 对应** |

`positive + neutral + negative` 建议等于 100，前端不会校验，但环形图会按实际值归一化。

### 4.2 Trend（趋势）

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `labels` | string[] | 是 | 横轴标签，按时间升序。`24h` 为 24 个 `HH:00`；`7d` 为 7 个 `MM/DD`；`30d` 为 30 个 `MM/DD` |
| `total` | number[] | 是 | 全网声量（万条），长度与 `labels` 一致 |
| `negative` | number[] | 是 | 负面声量（万条），长度与 `labels` 一致 |
| `peak` | number | 是 | `total` 的最大值（万条） |
| `peakIndex` | number | 是 | 峰值在数组中的下标（0 起） |
| `sum` | number | 是 | `total` 之和（万条） |

> 三个数组长度必须一致，否则图表会错位。`peak` 不必由前端计算，但必须与 `total[peakIndex]` 一致。

### 4.3 Event（事件）

列表接口返回 Event 数组；详情接口返回单个 Event，并可附带 `comments`、`trend`。

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `id` | string | 是 | 事件唯一标识，URL 安全（建议英文 slug，如 `phone-class`） |
| `title` | string | 是 | 事件标题 |
| `category` | string | 是 | 分类。建议使用固定枚举：`教育` / `文化` / `科技` / `社会`（分类筛选按钮只包含这四项，其他值可展示但无法筛选） |
| `risk` | string | 是 | 风险等级中文：`高` / `中` / `低`（前端展示为「高风险」等） |
| `riskLevel` | string | 是 | 风险等级代码：`high` / `medium` / `low`（用于 CSS 与红色描边） |
| `heat` | number | 是 | 全网声量（条） |
| `heatDelta` | number | 是 | 热度变化百分比（可带负号），前端自动加 `%` |
| `sentiment` | object | 是 | `{ positive, neutral, negative }`，三者均为 0–100 的数字 |
| `stance` | object | 是 | `{ support, neutral, question }`，三者均为 0–100 的数字 |
| `sources` | string[] | 是 | 平台名称数组，至少 1 项；首项用于热点榜展示 |
| `time` | string | 是 | 相对时间，格式见 2.3 |
| `firstSeen` | string | 是 | 首发时间展示文本 |
| `summary` | string | 是 | 事件摘要（列表与详情都会展示） |
| `keywords` | string[] | 是 | 关键词，建议 3–6 个；详情页做标签，简报取第 2 个作为叙事框架 |
| `ai` | object | 是 | 见 4.3.1 |
| `metrics` | object | 是 | 见 4.3.2 |
| `timeline` | array | 是 | 见 4.3.3 |
| `comments` | array | 详情必填 | 代表性评论，见 4.3.4。列表接口可省略以减小体积 |
| `related` | string[] | 否 | 关联事件 id 数组；前端会用 `/api/events` 过滤，建议 1–3 个且确实存在 |
| `trend` | Trend | 否 | 详情接口可内联 24h 趋势；不返回时前端会用演示数据生成器伪造，**真实联调请务必返回** |

#### 4.3.1 `ai` 对象

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `headline` | string | 是 | 一句话研判标题 |
| `summary` | string | 是 | 研判正文 |
| `insights` | string[] | 是 | 关键信号列表，**至少 1 条**（详情页与简报取 `insights[0]`） |
| `suggestions` | string[] | 是 | 建议动作，至少 1 条 |
| `confidence` | number | 是 | 置信度（0–100 整数），前端加 `%` |
| `responseWindow` | string | 是 | 建议响应窗口，如 `24 小时` |

#### 4.3.2 `metrics` 对象

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `speed` | string | 是 | 传播速度，如 `3.2×`（前端原样展示，不再加单位） |
| `platforms` | number | 是 | 覆盖平台数 |
| `kols` | number | 是 | 参与意见领袖数 |
| `mood` | string | 是 | 平均情绪值，如 `-0.21`（原样展示） |

#### 4.3.3 `timeline[]` 元素

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `day` | number | 是 | 相对天数：`0` 今天、`-1` 昨天、`-2` 前天；更早的值会渲染为 `M/D` |
| `time` | string | 是 | `HH:mm` |
| `label` | string | 是 | 节点标签，如 `首发` / `扩散` / `峰值` / `回应` / `转向`；`峰值` 会高亮 |
| `desc` | string | 是 | 节点说明 |

数组顺序按「从早到晚」渲染。

#### 4.3.4 `comments[]` 元素

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `user` | string | 是 | 用户名，建议带 `@` 前缀（前端头像取去掉 `@` 后的首字） |
| `platform` | string | 是 | 来源平台 |
| `time` | string | 是 | 相对时间，展示用 |
| `stance` | string | 是 | 立场：`support` / `neutral` / `question` |
| `text` | string | 是 | 评论正文（前端已做 HTML 转义） |
| `tag` | string | 是 | 议题标签，如 `执行方式` |
| `likes` | number | 是 | 点赞数（前端格式化为 `1.3k` / `1.2w`） |
| `score` | number | 是 | 情感分，建议 `-1`–`1`，前端保留 2 位小数并加正负号 |

#### 4.3.5 事件对象示例

```json
{
  "id": "phone-class",
  "title": "多所高校试点“无手机课堂”，必要之举还是形式主义？",
  "category": "教育",
  "risk": "中",
  "riskLevel": "medium",
  "heat": 1286000,
  "heatDelta": 42.8,
  "sentiment": { "positive": 22, "neutral": 45, "negative": 33 },
  "stance": { "support": 34, "neutral": 28, "question": 38 },
  "sources": ["微博", "知乎", "抖音", "新闻"],
  "time": "2 小时前",
  "firstSeen": "昨天 21:10",
  "summary": "本周起，江州大学等 3 所高校在部分课堂试行“手机入袋”，引发师生与网友热议。",
  "keywords": ["无手机课堂", "形式主义", "成人自主权", "课堂秩序", "大学治理"],
  "ai": {
    "headline": "情绪回落，但立场分歧仍在。",
    "summary": "议题已由“课堂管理”扩散至“大学自治与成人教育边界”，属于可控的价值观争论。",
    "insights": [
      "负面峰值与一段“教师强制收手机”的短视频高度相关，传播集中在 18—24 岁用户。"
    ],
    "suggestions": [
      "24 小时内发布执行细则说明，明确适用范围、例外情形与申诉渠道。"
    ],
    "confidence": 91,
    "responseWindow": "24 小时"
  },
  "metrics": { "speed": "3.2×", "platforms": 4, "kols": 18, "mood": "-0.21" },
  "timeline": [
    { "day": -1, "time": "21:10", "label": "首发", "desc": "学生匿名投稿，称课堂开始统一收手机。" },
    { "day": 0, "time": "10:30", "label": "峰值", "desc": "一段教师回应视频流出，声量达到峰值。" }
  ],
  "comments": [
    {
      "user": "@青石巷口",
      "platform": "微博",
      "time": "1 小时前",
      "stance": "question",
      "text": "不反对课堂管理，但把成年人当高中生管，真的合适吗？",
      "tag": "执行方式",
      "likes": 1286,
      "score": -0.72
    }
  ],
  "related": ["micro-major", "digital-elders"]
}
```

### 4.4 Alert（预警）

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
  "sources": [
    {
      "name": "微博",
      "count": 488840,
      "share": 38,
      "status": "正常",
      "latency": "1.2s",
      "tone": "weibo"
    }
  ],
  "pipeline": [
    {
      "n": "01",
      "title": "热搜聚合",
      "tech": "公开热搜 API · 定时任务",
      "desc": "每小时拉取公开热搜榜，保留榜单快照、来源与抓取时间。"
    }
  ],
  "models": [
    {
      "icon": "target",
      "title": "事件抽取",
      "desc": "从多平台碎片文本中聚类事件、抽取要素并生成一句话摘要。",
      "tag": "LLM + 向量聚类",
      "value": "92%"
    }
  ]
}
```

字段约束：

| 对象 | 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- | --- |
| `sources[]` | `name` | string | 是 | 渠道名称 |
| | `count` | number | 是 | 当日条数（条） |
| | `share` | number | 是 | 占比（0–100），用于进度条宽度 |
| | `status` | string | 是 | 状态文本，如 `正常` |
| | `latency` | string | 是 | 延迟展示文本，如 `1.2s` |
| | `tone` | string | 是 | 配色键：`weibo` / `douyin` / `xhs` / `zhihu` / `news` / `bili`；未知值会显示为灰色 |
| `pipeline[]` | `n` | string | 是 | 序号，`01`、`02`… |
| | `title` | string | 是 | 步骤名 |
| | `tech` | string | 是 | 技术说明 |
| | `desc` | string | 是 | 补充说明 |
| `models[]` | `icon` | string | 是 | SVG 图标名，见下 |
| | `title` | string | 是 | 能力名 |
| | `desc` | string | 是 | 能力说明 |
| | `tag` | string | 是 | 技术路线标签 |
| | `value` | string | 是 | 效果指标展示文本，如 `92%` |

`icon` 可用值（来自 `index.html` 的图标 sprite）：`target`、`heart`、`sparkles`、`shield`、`globe`、`zap`、`users`（内部映射为 `user`）、`trend-up`、`message`、`layers`、`flame`、`clock`。使用不存在的名字将渲染为空图标。

> `sources` 数组为空时总览页信源区为空；`pipeline` / `models` 缺失时前端会回退到演示数据，因此建议都返回。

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

> 数组**至少返回 1 条**：简报页默认选中第 1 条，空数组会导致页面渲染异常。建议按日期倒序排列。

### 4.7 Analysis Job（分析任务）

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `status` | string | 是 | `queued` / `parsing` / `analyzing` / `done` / `failed` |
| `progress` | number | 是 | 0–100，驱动进度条 |
| `stage` | string | 否 | 当前阶段展示文本，如 `情感识别`；缺省显示「分析中」 |
| `sampleCount` | number | `done` 时必填 | 有效评论条数，用于「已分析 N 条」与评论展示数量 |
| `message` | string | `failed` 时必填 | 失败原因（当前前端会降级为演示分析、不会展示，保留供日志与后续前端改造） |

---

## 5. 接口详细定义

### 5.1 `GET /api/overview`

总览页首屏、切换 24 小时 / 7 天 / 30 天时调用；简报页也会请求当前范围。

**Query**

| 参数 | 类型 | 必填 | 取值 | 说明 |
| --- | --- | --- | --- | --- |
| `range` | string | 是 | `24h` / `7d` / `30d` | 时间范围，缺省按 `24h` 处理 |

**响应**：Overview 对象（见 4.1），`trend` 必须与 `range` 对应。

```json
{
  "volume": 1286420,
  "volumeDelta": 12.4,
  "negative": 18.6,
  "negativeDelta": -2.1,
  "active": 24,
  "activeDelta": 3,
  "health": 82,
  "healthLabel": "总体平稳",
  "positive": 24,
  "neutral": 57.4,
  "scanned": 1286420,
  "pendingAlerts": 2,
  "trend": {
    "labels": ["17:00", "18:00", "19:00", "20:00", "21:00", "22:00"],
    "total": [4.6, 5.1, 5.8, 6.9, 6.2, 5.4],
    "negative": [0.9, 1.0, 1.1, 1.4, 1.2, 1.0],
    "peak": 6.9,
    "peakIndex": 3,
    "sum": 34.0
  }
}
```

> 示例仅展示 6 个数据点。实际 `24h` 必须返回 24 个点、`7d` 返回 7 个、`30d` 返回 30 个，且 `labels` / `total` / `negative` 等长。

**前端行为**

- 若请求失败或超时（6s），该接口的数据回退为演示数据（页面其他接口不受影响）。
- 若响应缺少 `trend`，前端会用演示趋势补位（数据不一致，联调时请避免）。
- 切换范围会重新请求一次，并用返回值刷新峰值、累计值与图表。

---

### 5.2 `GET /api/events`

事件列表。总览页、事件列表、详情页关联事件、导入页、简报页都会调用。

**Query**：前端当前**不发送任何参数**（事件列表的分类/关键词筛选与排序都在浏览器端完成）。后端可忽略查询参数；若未来需要服务端筛选，再扩展（前端需同步改动）。

**响应**：Event 数组（见 4.3）。列表项可以省略 `comments` / `trend` / `timeline`，但建议返回完整对象，减少详情页二次请求的差异。

> 数组**至少返回 1 个事件**：总览页会用热度最高的第 1 条生成 AI 研判卡片，空数组会导致该页渲染异常。

```json
[
  {
    "id": "phone-class",
    "title": "多所高校试点“无手机课堂”，必要之举还是形式主义？",
    "category": "教育",
    "risk": "中",
    "riskLevel": "medium",
    "heat": 1286000,
    "heatDelta": 42.8,
    "sentiment": { "positive": 22, "neutral": 45, "negative": 33 },
    "stance": { "support": 34, "neutral": 28, "question": 38 },
    "sources": ["微博", "知乎", "抖音", "新闻"],
    "time": "2 小时前",
    "firstSeen": "昨天 21:10",
    "summary": "本周起，江州大学等 3 所高校在部分课堂试行“手机入袋”。",
    "keywords": ["无手机课堂", "形式主义", "成人自主权"],
    "ai": {
      "headline": "情绪回落，但立场分歧仍在。",
      "summary": "议题已扩散至大学自治与成人教育边界。",
      "insights": ["负面峰值与一段短视频高度相关。"],
      "suggestions": ["24 小时内发布执行细则说明。"],
      "confidence": 91,
      "responseWindow": "24 小时"
    },
    "metrics": { "speed": "3.2×", "platforms": 4, "kols": 18, "mood": "-0.21" },
    "timeline": [
      { "day": 0, "time": "10:30", "label": "峰值", "desc": "一段教师回应视频流出。" }
    ],
    "related": ["micro-major"]
  }
]
```

**前端行为**

- 首屏按 `heat` 降序取前 5 条做热点榜、第 1 条做 AI 研判卡片。
- 分类筛选使用固定枚举 `教育 / 文化 / 科技 / 社会`；「高风险」统计基于 `risk === "高"`。
- 排序：热度（`heat` 降序）、最新（解析 `time`）、风险（`高 > 中 > 低`，同级按 `heat`）。

---

### 5.3 `GET /api/events/{id}`

事件详情。`{id}` 为事件标识，例如 `phone-class`。

**路径参数**

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `id` | string | 事件 id，前端已 URL 编码 |

**响应**：单个 Event（见 4.3），详情场景下：`comments`、`timeline`、`stance`、`keywords`、`related` 必填；`trend` 建议返回 24h 数据。

```json
{
  "id": "phone-class",
  "title": "多所高校试点“无手机课堂”，必要之举还是形式主义？",
  "category": "教育",
  "risk": "中",
  "riskLevel": "medium",
  "heat": 1286000,
  "heatDelta": 42.8,
  "sentiment": { "positive": 22, "neutral": 45, "negative": 33 },
  "stance": { "support": 34, "neutral": 28, "question": 38 },
  "sources": ["微博", "知乎", "抖音", "新闻"],
  "time": "2 小时前",
  "firstSeen": "昨天 21:10",
  "summary": "本周起，江州大学等 3 所高校在部分课堂试行“手机入袋”。",
  "keywords": ["无手机课堂", "形式主义", "成人自主权"],
  "ai": {
    "headline": "情绪回落，但立场分歧仍在。",
    "summary": "议题已扩散至大学自治与成人教育边界。",
    "insights": ["负面峰值与一段短视频高度相关。"],
    "suggestions": ["24 小时内发布执行细则说明。"],
    "confidence": 91,
    "responseWindow": "24 小时"
  },
  "metrics": { "speed": "3.2×", "platforms": 4, "kols": 18, "mood": "-0.21" },
  "timeline": [
    { "day": -1, "time": "21:10", "label": "首发", "desc": "学生匿名投稿。" },
    { "day": 0, "time": "10:30", "label": "峰值", "desc": "一段教师回应视频流出。" }
  ],
  "comments": [
    {
      "user": "@青石巷口",
      "platform": "微博",
      "time": "1 小时前",
      "stance": "question",
      "text": "不反对课堂管理，但把成年人当高中生管，真的合适吗？",
      "tag": "执行方式",
      "likes": 1286,
      "score": -0.72
    },
    {
      "user": "@半页笔记",
      "platform": "知乎",
      "time": "2 小时前",
      "stance": "support",
      "text": "作为老师，我理解这个尝试。",
      "tag": "课堂秩序",
      "likes": 864,
      "score": 0.61
    }
  ],
  "trend": {
    "labels": ["17:00", "18:00", "19:00", "20:00", "21:00", "22:00"],
    "total": [3.1, 3.6, 4.2, 5.1, 4.7, 4.0],
    "negative": [0.7, 0.8, 0.9, 1.2, 1.1, 0.9],
    "peak": 5.1,
    "peakIndex": 3,
    "sum": 24.7
  },
  "related": ["micro-major", "digital-elders"]
}
```

> 示例中的 `trend` 仅展示 6 个数据点，实际 `24h` 应为 24 个点（`labels` / `total` / `negative` 等长）。

**评论与「解锁」的关系（重要）**

前端把「评论洞察是否解锁」保存在浏览器 `localStorage`（键 `guanlan-analysis`），解锁后才会渲染情感分布、立场光谱与代表性观点。但在解锁状态下，**评论正文始终来自本次 `GET /api/events/{id}` 的 `comments` 字段**——分析任务接口只返回数量，不返回评论内容。

因此后端需要保证：

1. 分析完成前：`comments` 可以返回空数组 `[]`，前端会显示锁定卡片，不展示评论。
2. 分析完成后：该事件的详情响应必须包含真实 `comments`（建议按点赞数取前 10–20 条），否则前端会回退到演示评论，出现「数据是假的」观感。
3. `related` 中的 id 必须存在于 `/api/events`，否则会被忽略。

**错误处理**

- 事件不存在：返回 `404`。前端会先尝试用同名演示事件兜底；若演示数据中也没有该 id，则显示「页面暂时无法加载」。
- 后端 5xx：前端回退演示数据中的同名事件（如有）并提示模式切换，不会白屏。

---

### 5.4 `GET /api/events/{id}/trend`

详情页切换 24 小时 / 7 天 / 30 天时调用。

**Query**

| 参数 | 类型 | 必填 | 取值 |
| --- | --- | --- | --- |
| `range` | string | 是 | `24h` / `7d` / `30d` |

**响应**：Trend 对象（见 4.2），结构与总览的 `trend` 完全一致。

```json
{
  "labels": ["17:00", "18:00", "19:00", "20:00", "21:00", "22:00"],
  "total": [3.1, 3.6, 4.2, 5.1, 4.7, 4.0],
  "negative": [0.7, 0.8, 0.9, 1.2, 1.1, 0.9],
  "peak": 5.1,
  "peakIndex": 3,
  "sum": 24.7
}
```

> 前端会用 `labels[peakIndex]` 展示峰值时间；`peakIndex` 越界会导致展示异常。

---

### 5.5 `GET /api/alerts`

预警中心列表。返回 Alert 数组（见 4.4），按触发时间倒序即可。

```json
[
  {
    "id": "alert-1",
    "level": "red",
    "levelLabel": "红色预警",
    "priority": "P1",
    "eventId": "scenic-booking",
    "title": "景区预约制调整引发负面情绪激增",
    "trigger": "负面声量 30 分钟内上升 42%，超过红色阈值 30%",
    "time": "今天 15:42",
    "status": "pending",
    "owner": "林知遥",
    "metrics": [
      { "label": "负面增幅", "value": "+42%" },
      { "label": "传播速度", "value": "4.6×" }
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

**响应**：`{ sources, pipeline, models }`（见 4.5）。

**前端行为**

- `sources[].share` 直接作为进度条宽度；`count` 用于格式化展示。
- `pipeline`、`models` 缺失时回退演示数据。

---

### 5.7 `GET /api/reports`

简报页归档列表。返回 Report 数组（见 4.6），建议按日期倒序。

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

phone-class
------WebKitFormBoundary...
Content-Disposition: form-data; name="file"; filename="comments.csv"
Content-Type: text/csv

user,platform,time,text,likes
@示例用户,微博,2026-12-06 14:00,这是一条示例评论,12
------WebKitFormBoundary...--
```

**成功响应**（HTTP 2xx）：

```json
{ "jobId": "job_20261206_001" }
```

- `jobId` 必须是字符串，且**不要以 `mock-` 开头**（该前缀会被前端当作本地模拟任务，直接跳过轮询）。
- 其他字段会被忽略，可附带 `fileName`、`rowCount` 等调试信息。

**失败响应**（HTTP 4xx/5xx）：

```json
{ "message": "CSV 缺少 text 列" }
```

> 当前前端版本在 `api.uploadComments` 中会捕获上传异常并**静默回退为演示分析**，不会把 `message` 展示给用户。保留该字段便于后端日志与后续前端改造；联调时请以控制台警告和上传完成后的「演示分析」标签判断后端是否真正生效（见第 10 节）。

**限制**

| 项 | 限制 | 前端是否校验 |
| --- | --- | --- |
| 文件大小 | ≤ 10 MB | 是（上传前拦截） |
| 数据行数 | ≤ 100,000 行 | 是（解析后拦截） |
| 编码 | UTF-8 / GBK | 前端仅用于预览；**上传的是原始字节，后端需自行识别两种编码** |
| 必需列 | 至少一列可映射到 `text` | 是 |
| 扩展名 | `.csv` | 是 |

**超时**：前端 `xhr.timeout = 60000`（60 秒）。大文件或慢分析请尽快返回 `jobId`，把耗时放到异步任务里。

**CSV 列别名**（前端预览用，后端建议兼容同一套）：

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

轮询分析进度。前端在上传成功后立即开始轮询，**间隔 700ms，最多 120 次（约 84 秒）**。

**响应**

进行中：

```json
{ "status": "analyzing", "progress": 62, "stage": "情感识别" }
```

完成：

```json
{ "status": "done", "progress": 100, "stage": "生成评论洞察", "sampleCount": 1284 }
```

失败：

```json
{ "status": "failed", "progress": 37, "stage": "情感识别", "message": "CSV 缺少 text 列" }
```

**状态机**（建议）

```text
queued → parsing → analyzing → done
                     ↘ failed
```

**前端行为**

- 只识别 `done` 与 `failed`，其余状态继续轮询。
- `progress` 直接驱动进度条；`stage` 显示为当前阶段。
- `done` 后把 `{ eventId, fileName, rowCount, sampleCount, jobId, mode, completedAt, status }` 写入 `localStorage`，解锁该事件详情页。
- 轮询期间若请求异常且已超过 3 秒，或轮询 120 次仍未完成，前端会**自动切换为演示分析**并标记成功（`mode: "mock"`）。联调时如果看到「演示分析」标签，说明后端任务接口没有正常返回。
- 若 `status === "failed"`，前端当前会把它当作请求异常处理，并在约 3 秒后**静默转为演示分析**（显示「演示分析」并解锁），`message` 不会展示给用户。联调时请以控制台警告与「演示分析」标签识别（见第 10 节）。

**建议**：任务应在 60 秒内完成（前端最多轮询约 84 秒，超时会转为演示分析）。若分析耗时更长，请与前端约定延长轮询上限，或改为「任务列表 / 手动刷新」模式，避免前端误判为后端不可用。

---

### 5.10 预留接口

以下接口前端配置中已预留，但当前页面逻辑没有调用，后端可按优先级延后实现。

#### R1 `POST /api/reports/generate`（可选）

前端 `api.js` 已实现调用逻辑（`API.generateReport`），但简报页当前用本地模拟生成。若后端实现，建议：

**请求**

```json
{ "range": "24h", "focus": ["教育", "文化"], "style": "研判型 · 面向决策者" }
```

**响应**

```json
{ "ok": true, "report": { "id": "r-20261206", "title": "今日舆情日报" } }
```

超时：前端对该请求使用 `TIMEOUT * 2`（默认 12 秒）。若 12 秒内无法生成，建议改成异步任务 + 轮询，再与前端约定新接口。

#### R2 `PATCH /api/alerts/{id}`（可选）

当前预警状态只存在浏览器 `localStorage`。正式化时建议：

```http
PATCH /api/alerts/alert-1
Content-Type: application/json

{ "status": "watching" }
```

响应返回更新后的 Alert 对象。前端需要同步改造（目前未调用）。

#### R3 `GET /api/hot-topics`（可选）

公开热搜榜快照。当前前端用 `/api/events` 代替。若实现，建议返回：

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
    Note over F,B: 任一请求失败或超时（6s）→ 该数据回退演示数据
```

### 6.2 事件详情与评论解锁

```mermaid
sequenceDiagram
    participant U as 用户
    participant F as 前端
    participant B as 后端 /api
    participant L as localStorage
    U->>F: 打开 #/events/phone-class
    F->>B: GET /api/events/phone-class
    B-->>F: Event（含 comments / trend / related）
    F->>L: 读取 guanlan-analysis
    alt 该事件未解锁
        F-->>U: 显示「评论洞察尚未解锁」+ 上传入口
    else 已解锁
        F-->>U: 展示情感分布 / 立场光谱 / 代表性观点
    end
    U->>F: 切换 7 天
    F->>B: GET /api/events/phone-class/trend?range=7d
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
    Note over F,B: 后端实现 R1 后可改为调用 POST /api/reports/generate
```

---

## 7. 跨域、部署与静态资源

### 7.1 同域部署（推荐）

C++ 服务同时托管 `frontend/` 与 `/api/*`，无需 CORS。

路由优先级建议：

```text
/api/*        → 后端处理；未匹配的 /api 路径返回 404 JSON（不要回 index.html）
/             → frontend/index.html
/assets/*     → 静态文件（CSS / JS / 图片）
/404.html     → 可选
其他路径      → 前端使用 Hash 路由，正常不会命中；可回 404 或 index.html
```

静态资源注意：

- `index.html` 中的资源带 `?v=1.2.3` 查询串，**必须忽略查询参数**再定位文件。
- `Accept-Ranges`、`ETag`、`gzip` 可选；`index.html` 建议 `Cache-Control: no-cache`，带版本串的资源可长缓存。

MIME 类型：

| 扩展名 | Content-Type |
| --- | --- |
| `.html` | `text/html; charset=utf-8` |
| `.css` | `text/css; charset=utf-8` |
| `.js` | `text/javascript; charset=utf-8` |
| `.png` | `image/png` |
| `.csv` | `text/csv; charset=utf-8` |

上传大小：评论 CSV 上限 10 MB，multipart 会有额外开销，服务端请求体上限建议 ≥ 12 MB。

### 7.2 分离部署（跨域）

后端需返回 CORS 头：

```http
Access-Control-Allow-Origin: https://your-frontend.example
Access-Control-Allow-Methods: GET, POST, PATCH, OPTIONS
Access-Control-Allow-Headers: Content-Type, Accept
Access-Control-Max-Age: 86400
```

要求：

- 对 `OPTIONS` 预检请求返回 `204` 或 `200`（无 body）。
- 前端不使用 Cookie / `credentials`，无需 `Access-Control-Allow-Credentials`。
- `POST /api/reports/generate`（JSON）会触发预检；multipart 上传通常不触发，但服务端仍需支持 `OPTIONS`。
- 若允许任意来源，可用 `*`；课程演示可接受。
- 开发期前端可能运行在 `http://127.0.0.1:8080` 或 `http://localhost:5173` 等端口，建议按需放行。

Nginx 反向代理示例（前端静态站 + 同域 `/api`）：

```nginx
server {
    listen 80;
    server_name your-domain.com;
    client_max_body_size 12m;

    root /var/www/guanlan;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 120s;
    }
}
```

---

## 8. 错误处理与降级

### 8.1 前端降级策略

`api.js` 对每个请求都做了保底：

```text
请求成功（2xx + 合法 JSON） → 使用后端数据，顶栏切换为「实时数据」
请求失败（网络错误 / 超时 / 非 2xx / JSON 解析失败）
    → 使用内置演示数据，顶栏显示「演示数据」，控制台输出一次警告
```

含义：

- **任何接口失败都不会白屏**，演示仍可继续。
- 缺点：后端故障会被「演示数据」掩盖。联调时请打开控制台查看 `[观澜] 实时接口不可用` 警告，或观察顶栏右侧的数据来源徽标。
- `USE_MOCK: true` 时完全不发请求，属于纯演示模式。
- 上传与分析任务例外：失败时不会展示错误，而是回退为本地模拟分析并标记 `mode: "mock"`（见 5.8、5.9 与第 10 节）。

### 8.2 推荐状态码

| 场景 | 状态码 | 响应体 |
| --- | --- | --- |
| 正常 | `200` | 对象 / 数组 |
| 参数非法（如 `range` 不支持） | `400` | `{ "message": "..." }` |
| 资源不存在（事件 / 任务） | `404` | `{ "message": "..." }` |
| 文件过大 | `413` | `{ "message": "..." }` |
| 文件内容无法解析 | `422` | `{ "message": "..." }` |
| 服务内部错误 | `500` | `{ "message": "..." }` |

注意：

- 不要用 `200` 返回 `{ "error": ... }`——前端会把它当正常数据，导致字段缺失报错。
- 不要返回 `204`（空响应）：`res.json()` 会抛错并触发回退。
- 错误响应体里的 `message` 前端当前**不会展示**：上传失败与任务失败都会静默回退演示分析（见第 10 节）。保留该字段便于后端日志与后续前端改造。

### 8.3 内容与合规

- 接口只返回公开信息，不返回用户隐私字段。
- 评论内容前端已做 HTML 转义，但后端仍应避免返回脚本标签。
- 演示阶段无鉴权，请勿部署到公网收集真实个人信息。

---

## 9. 联调步骤与验收清单

### 9.1 建议实现顺序

```text
1. 静态托管 frontend/（确认页面能打开）
2. GET /api/events + /api/events/{id}（最先可见的页面）
3. GET /api/overview（总览图表）
4. GET /api/sources、/api/alerts、/api/reports
5. GET /api/events/{id}/trend
6. POST /api/analysis/comments + 任务轮询
7. （可选）R1 / R2 / R3
```

### 9.2 联调命令

```powershell
# 总览
curl.exe -i "http://127.0.0.1:8080/api/overview?range=24h"

# 事件列表
curl.exe -i "http://127.0.0.1:8080/api/events"

# 事件详情
curl.exe -i "http://127.0.0.1:8080/api/events/phone-class"

# 事件趋势
curl.exe -i "http://127.0.0.1:8080/api/events/phone-class/trend?range=7d"

# 预警 / 信源 / 简报
curl.exe -i "http://127.0.0.1:8080/api/alerts"
curl.exe -i "http://127.0.0.1:8080/api/sources"
curl.exe -i "http://127.0.0.1:8080/api/reports"

# 上传评论 CSV
curl.exe -i -F "eventId=phone-class" -F "file=@frontend/docs/comments_sample.csv" "http://127.0.0.1:8080/api/analysis/comments"

# 查询任务（把 jobId 换成上一步返回值）
curl.exe -i "http://127.0.0.1:8080/api/analysis/jobs/job_20261206_001"

# 跨域预检（分离部署时）
curl.exe -i -X OPTIONS "http://127.0.0.1:8080/api/analysis/comments" -H "Origin: http://127.0.0.1:8080" -H "Access-Control-Request-Method: POST"
```

### 9.3 验收清单

- [ ] `config.js` 中 `USE_MOCK: false`，页面顶栏显示「实时数据」
- [ ] 控制台没有 `[观澜] 实时接口不可用` 警告
- [ ] 总览：指标数字与后端一致；切换 24h / 7d / 30d，图表与峰值、累计值同步变化
- [ ] 事件列表：分类筛选、按热度/最新/风险排序、关键词搜索正常
- [ ] 事件详情：标题、摘要、指标、AI 研判、时间线正常；未上传评论时显示锁定卡片
- [ ] 上传示例 CSV：进度条推进；完成后显示「评论洞察已解锁」，刷新页面仍解锁（`localStorage`）
- [ ] 解锁后详情页展示的是**后端真实评论**，不是演示评论
- [ ] 预警：三种等级、三种状态、指标展示正常；「去处置」能跳到对应事件
- [ ] 数据与模型页：信源卡片、处理链路、能力矩阵正常
- [ ] 简报页：归档列表可切换，复制 / 下载 Markdown 正常
- [ ] 所有接口 JSON 解析无误（数字不是字符串、数组不是 `null`）
- [ ] 中文无乱码；上传 GBK 编码 CSV 也能分析
- [ ] 移动端（宽度 < 768px）侧栏抽屉、卡片布局正常

---

## 10. 当前前端与契约的已知差异

以下问题属于前端侧待办，**后端无需为此调整接口**，但联调时可能造成误解，先在此记录：

| # | 现象 | 原因 / 位置 | 计划 |
| --- | --- | --- | --- |
| 1 | 顶栏预警角标始终按演示数据计算 | [`app.js` 的 `updateAlertBadges`](../frontend/assets/js/app.js) 读取 `MOCK.alerts` | 改为使用 `/api/alerts` 返回数据 |
| 2 | 总览「高频关键词」不随接口变化 | [`app.js` 的 `dashboardPage`](../frontend/assets/js/app.js) 读 `MOCK.keywords` | 后续把关键词加入 overview 或单独接口 |
| 3 | 总览情感图例使用固定比例 | [`app.js`](../frontend/assets/js/app.js) 中 `palette` 写死 | 改为 `overview` 的 `positive/neutral/negative` |
| 4 | 简报「生成新简报」不会请求后端 | `runGeneration` 为纯前端模拟；`API.generateReport` 未被调用 | 待 R1 确定后接入 |
| 5 | 解锁后不重新拉取事件 | 分析完成只写 `localStorage`，评论仍用进入页面时的响应 | 可接受；后端按 5.3 保证解锁后 `comments` 有数据 |
| 6 | 上传失败与分析任务失败会静默降级为演示分析 | `api.uploadComments` 捕获上传异常后转 `simulateUpload`；`pollAnalysis` 在异常 / `failed` 超过 3 秒后转 `simulateAnalysis` | 当前会把后端 4xx/5xx 显示成「演示分析 + 成功」，联调时请观察控制台警告；前端待改为直接展示错误并保留重试 |
| 7 | 预警状态不持久化到后端 | 只写 `localStorage`（`guanlan-alerts`） | 待 R2 |

> 这些差异不影响后端按本文档实现；前端会在联调前逐项修正并同步更新文档。

---

## 11. 附录

### 11.1 演示数据参考

- 事件、评论、预警、信源、简报的完整结构见 [`frontend/assets/js/data.js`](../frontend/assets/js/data.js)。
- 评论 CSV 示例见 [`frontend/docs/comments_sample.csv`](../frontend/docs/comments_sample.csv)。
- 界面截图见 `frontend/docs/*.png`。

### 11.2 前端常量速查

| 项 | 值 | 位置 |
| --- | --- | --- |
| 请求超时 | 6000 ms（报告生成 12000 ms，上传 60000 ms） | `config.js` / `api.js` |
| 轮询间隔 / 次数 | 700 ms × 120 次 | `api.js` |
| 上传限制 | 10 MB / 100,000 行 | `app.js` |
| `localStorage` 键 | `guanlan-alerts`（预警状态）、`guanlan-watch`（重点监测）、`guanlan-analysis`（评论解锁） | `app.js` |
| 分类枚举 | 教育 / 文化 / 科技 / 社会 | `app.js` |
| 风险枚举 | 高 / 中 / 低 ↔ high / medium / low | `data.js` |
| 立场枚举 | support / neutral / question | `data.js` |
| 预警等级 | red / orange / yellow | `CSS` / `data.js` |

### 11.3 变更记录

| 版本 | 日期 | 说明 |
| --- | --- | --- |
| v1.0 | 2026-12-06 | 首版：基于前端 v1.2.3 的实际依赖整理接口契约 |

---

**维护约定**：接口路径、字段或状态枚举变更时，先更新本文档，再同步前后端实现；`frontend/README.md` 中「接口约定」为速览版，以本文档为准。
