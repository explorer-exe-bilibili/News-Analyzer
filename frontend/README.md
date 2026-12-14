# 观澜 GUANLAN · 网络热点舆情智能洞察平台

> 让每一次舆论潮汐，都有迹可循。

观澜是一个面向**人文社科**场景的「AI + 专业工具」前端。它把网络上分散的热点讨论，整理成可追踪的事件、可比较的情绪与立场、可解释的舆情态势，并最终生成一份可供人工复核的研判简报。

本项目是《专业导论实践》2 人小组作业的**前端部分**。后端由搭档使用服务器与域名部署，接口就绪后只需修改一个配置文件即可切换为实时数据。

![态势总览](docs/preview-dashboard.png)

> 更多界面截图见 [`docs/`](docs/)：事件列表、数据导入、评论锁定态 / 解锁态详情。

![数据导入](docs/preview-import.png)

---

## 一、为什么做这个选题

课程要求从「校园学习生活助手」或「AI + 专业工具」中二选一。小组在讨论时发现，人文学院的同学经常需要观察网络舆论：热点从哪来、情绪往哪走、不同群体的立场如何分化。但这些工作往往停留在“凭感觉”和“手工截图”的阶段。

于是我们把「专业 + AI」落在具体问题上：

- **专业问题**：网络热点事件的情感倾向、立场结构与舆情态势，如何被系统地观察和解释？
- **AI 能做什么**：事件聚类、摘要、细粒度情感识别、立场识别、态势研判、简报起草。
- **最终产出**：一个能演示、能讲故事、也能继续接真实后端的 Web 平台。

对应评分点：选题背景与意义、功能设计、AI 工具使用、问题发现与解决、环境部署、功能实现、PPT 展示。

---

## 二、快速开始

项目为**纯静态前端**，没有构建步骤，也没有 npm 依赖和外部 CDN 请求。

### 方式 1：直接打开

双击 `index.html` 即可打开界面。数据需要后端接口；后端未启动时页面只显示空态或错误提示，不会混入示例数据。

### 方式 2：本地服务器（推荐）

在本目录执行：

```bash
python -m http.server 8080
```

然后访问：

```text
http://127.0.0.1:8080
```

> 建议使用 Chrome / Edge 100+、Safari 16+。项目使用了原生 ES2020、CSS Grid、`backdrop-filter` 与 SVG，不支持 IE。

---

## 三、页面与功能

| 页面 | 路由 | 能演示什么 |
| --- | --- | --- |
| 态势总览 | `#/dashboard` | 监测声量、24h/7d/30d 声量走势、**真实公开案例**、标题情感估计、热点榜、信源分布、关键词 |
| 热点事件 | `#/events` | 8 类分类筛选、按排名/最新/风险排序、关键词搜索、**高风险醒目标识**、事件卡片、触发热榜刷新 |
| 事件详情 | `#/events/phone-class` | 在榜走势与关键节点、AI 研判（接入后）、议题演化；评论洞察需导入评论样本后解锁 |
| 预警中心 | `#/alerts` | 红/橙/黄三级预警、状态流转（待处置 → 观察中 → 已关闭）、预警规则配置弹窗 |
| 舆情简报 | `#/reports` | 简报归档、简报预览、生成流程、复制 / 下载 Markdown / 打印 |
| 数据导入 | `#/import` | 选择事件、拖拽上传评论 CSV、字段校验与预览、上传/分析进度条、已导入数据管理（第二阶段联调） |
| 数据与信源 | `#/sources` | 热搜 API、信源状态、数据处理链路、分析能力矩阵 |
| 关于观澜 | 顶栏「公开热榜」/ 侧栏底部 | 项目定位、团队信息、数据来源说明 |

### v1.3 阶段一：只做减法

根据第一次反馈，先删除拿不到或无法证实的指标：

1. **移除内置演示数据与全部 mock 回退**：接口失败只显示空态或错误提示，页面不混入示例内容。
2. **移除不可得指标**：全网声量、扫描量、意见领袖、传播速度、健康度基线、24h 负面曲线、日均采集量、平均延迟、解析成功率。
3. **改口径**：总览展示「监测声量 / 本次抓取条数」；情感分布标注「基于热榜标题的情绪估计」。
4. **分类与信源对齐上游**：8 类（科技 / 娱乐 / 社会 / 财经 / 体育 / 教育 / 健康 / 国际）；信源改为百度热搜、央视新闻。
5. **数据走接口**：预警角标读取 `/api/alerts`，高频关键词读取新增的 `/api/keywords`。
6. **留待第二阶段**：评论 CSV 导入、AI 研判、任务轮询、实时热榜栏目。

### v1.2 反馈修订

后端无法稳定获取各平台实时评论，因此改为「**热搜自动同步 + 评论 CSV 按需上传**」：

1. **新增「数据导入」页**：拖拽/选择 CSV，自动识别 UTF-8 / GBK，校验 `text` 必填列，预览前 3 条数据。
2. **评论洞察按上传解锁**：事件详情页在未上传该事件 CSV 时显示锁定卡片，上传并分析完成后才展示情感分布、立场光谱与代表性观点。
3. **上传 → 分析进度条**：上传文件后展示 0–100% 进度、当前阶段（上传 / 解析 / 情感 / 立场 / 洞察），真实后端通过 job 轮询推进。
4. **数据流转清晰**：首页/导入页明确标注「热搜 API 自动同步」「评论明细需上传」，避免把演示数据误认为实时评论。
5. **上传状态可管理**：导入历史支持查看洞察、重新上传、移除（移除后详情页重新锁定）；解锁状态保存于 `localStorage`。

### v1.1 反馈修订

根据第一次评审意见做了四项调整：

1. **整体字号上调**：正文、表格、卡片摘要、评论、简报、弹窗统一提高 1.5—2px，最小辅助文字不低于 9.5px。
2. **真实数据与链接**：首页新增「真实公开案例」栏目，选取哈尔滨、天水、淄博三组可核验的公开数据，卡片可跳转新华社 / 央视网 / 光明网原文。
3. **风险标识强化**：高风险改为**红底白字实心徽标**，并给高风险事件卡片加红色顶线和红色描边；热点榜、事件详情同步展示。
4. **抓取时间改为整点**：抓取与同步时间统一显示为 `HH:00 整点`，并标注「每小时整点同步」，避免每次刷新都显示“刚刚”。

### 交互细节

- 总览页切换 **24 小时 / 7 天 / 30 天** 会重新请求数据并重绘图表。
- 事件详情页可按 **质疑 / 中立 / 支持** 筛选代表性观点（仅在上传评论 CSV 后可见）。
- **数据导入**支持拖拽、UTF-8/GBK 识别、CSV 字段映射、前 3 条预览、10 MB / 100,000 行上限。
- 上传后展示 **0–100% 分析进度**；进度由后端 job 接口返回，失败时展示错误。
- 每个事件单独解锁；导入历史可重新上传或移除，移除后详情页重新锁定。
- 「生成简报」有完整的四步生成动画，生成后会插入归档列表。
- 预警状态、重点监测事件、评论解锁状态会写入 `localStorage`，刷新不丢失（正式环境应改由后端持久化）。
- 全局搜索支持 `⌘ K` / `Ctrl K` 聚焦，回车进入第一个匹配事件。
- 所有图表为手写 SVG，支持悬停 tooltip，不依赖 ECharts / Chart.js。
- 已适配桌面、平板与手机；侧边栏在窄屏变为抽屉。
- 简报页支持浏览器打印 / 导出 PDF（打印样式会隐藏导航与工具栏）。

---

## 四、目录结构

```text
guanlan/
├─ index.html                 # 应用外壳、SVG 图标库
├─ README.md
└─ assets/
   ├─ css/
   │  └─ style.css            # 设计系统、布局、响应式、打印样式
   └─ js/
      ├─ config.js           # ★ 后端地址、超时、团队信息
      ├─ api.js              # 数据访问层（只读接口，失败即抛错）
      ├─ charts.js           # 手写 SVG 折线图、环形图、迷你走势
      └─ app.js              # Hash 路由、页面渲染、交互
```

没有 `node_modules`，没有打包产物。把整个目录上传到服务器即可。

---

## 五、接入后端

### 1. 修改配置

编辑 `assets/js/config.js`：

```js
window.GUANLAN_CONFIG = {
  // 同域部署（前端与后端在同一个域名）留空即可
  API_BASE: "",
  TIMEOUT: 8000,

  TEAM: {
    college: "人文学院",
    members: "2 人小组 · 前端 / 后端",
    course: "专业导论实践",
    teacher: "任课教师",
    contactEmail: "guanlan.project@example.com",
  },
};
```

- 前端与后端**同域**：`API_BASE` 留空，请求会发到 `/api/...`。
- 前端静态站、后端独立域名：填写完整地址，例如 `https://api.example.com`。
- 接口不可用时，页面显示空态或错误提示，顶栏切换为「接口异常」，不会混入示例数据。

### 2. 接口约定

前端按以下接口请求数据，返回 JSON。字段定义以 [`../docs/api-integration.md`](../docs/api-integration.md) 为准。

> 完整的字段定义、状态码、错误处理与联调验收清单见 [`../docs/api-integration.md`](../docs/api-integration.md)（对接的权威说明，本表为速览）。

| 方法 | 路径 | 返回 |
| --- | --- | --- |
| GET | `/api/hot-topics` | 公开热搜榜快照（预留，前端暂未调用） |
| GET | `/api/overview?range=24h` | 总览指标 + 趋势 |
| GET | `/api/events` | 事件数组 |
| GET | `/api/events/:id` | 单个事件（可含 `comments`、`trend`、`related`） |
| GET | `/api/events/:id/trend?range=7d` | 单个事件的趋势（在榜次数） |
| POST | `/api/hotnews/refresh` | 触发热榜刷新，返回 `{ status: "accepted" }` |
| GET | `/api/hotnews` | 刷新状态 `{ updatedAt, refreshing, cooldown, platforms }` |
| GET | `/api/keywords?range=24h` | 高频关键词数组 |
| GET | `/api/alerts` | 预警数组 |
| GET | `/api/sources` | `{ sources, pipeline, models, lastSync? }` |
| GET | `/api/reports` | 简报数组 |
| POST | `/api/reports/generate` | `{ ok: true, report: {...} }`（预留，前端暂未调用） |
| POST | `/api/analysis/comments` | 上传评论 CSV，返回 `{ jobId }` |
| GET | `/api/analysis/jobs/:jobId` | 分析任务状态与进度 |

### 3. 评论 CSV 上传与分析

#### 上传

```http
POST /api/analysis/comments
Content-Type: multipart/form-data

eventId: phone-class
file: comments.csv
```

返回：

```json
{ "jobId": "job_20261206_001" }
```

#### 轮询分析进度

```http
GET /api/analysis/jobs/job_20261206_001
```

```json
{
  "status": "analyzing",
  "progress": 62,
  "stage": "情感识别",
  "sampleCount": 1284
}
```

- `status`：`queued` / `parsing` / `analyzing` / `done` / `failed`
- `progress`：0–100，前端直接驱动进度条
- `done` 时返回 `sampleCount`，前端用于展示“已分析条数”
- 失败时返回 `{ "status": "failed", "message": "..." }`
- 前端最多轮询约 120 次（约 84 秒）；请求异常或任务失败时展示错误并保留重试，不会自动转模拟

#### CSV 格式

至少一列 `text`（也兼容 `comment` / `content` / `评论` / `评论内容` / `内容` / `正文`），可选列：

| 列名 | 别名 | 说明 |
| --- | --- | --- |
| `user` | `username` / `nickname` / `用户` / `昵称` / `作者` | 评论用户 |
| `platform` | `source` / `平台` / `来源` | 来源平台 |
| `time` | `date` / `时间` / `发布时间` | 评论时间 |
| `likes` | `like_count` / `点赞` / `点赞数` | 点赞数 |

示例：

```csv
user,platform,time,text,likes
@示例用户,微博,2026-12-06 14:00,"一条包含逗号和""引号""的评论",12
```

前端支持 UTF-8 / GBK 自动识别，单文件 ≤ 10 MB、≤ 100,000 行；数据导入页可下载模板，也可直接用仓库内的 [`docs/comments_sample.csv`](docs/comments_sample.csv) 测试完整流程。

#### 解锁状态

分析成功后，前端将 `{ eventId, fileName, rowCount, sampleCount, completedAt, mode }` 写入 `localStorage` 的 `guanlan-analysis`，并解锁该事件详情页的评论洞察。移除记录后重新锁定。

> 真实环境建议把 CSV 与解锁状态保存在后端，前端仅缓存展示结果；`localStorage` 方案是为了课程演示和离线可用。

#### 总览返回示例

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
    "labels": ["22:00", "23:00", "00:00"],
    "total": [4.6, 4.2, 3.9],
    "negative": [0.8, 0.7, 0.6],
    "peak": 6.9,
    "peakIndex": 20,
    "sum": 128.7
  }
}
```

#### 事件对象（关键字段）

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
  "summary": "……",
  "keywords": ["无手机课堂", "形式主义"],
  "ai": {
    "headline": "情绪回落，但立场分歧仍在。",
    "summary": "……",
    "insights": ["……", "……"],
    "suggestions": ["……", "……"],
    "confidence": 91,
    "responseWindow": "24 小时"
  },
  "metrics": { "speed": "3.2×", "platforms": 4, "kols": 18, "mood": "-0.21" },
  "timeline": [
    { "day": -1, "time": "21:10", "label": "首发", "desc": "……" }
  ],
  "comments": [
    {
      "user": "@青石巷口",
      "platform": "微博",
      "time": "1 小时前",
      "stance": "question",
      "text": "……",
      "tag": "执行方式",
      "likes": 1286,
      "score": -0.72
    }
  ],
  "related": ["micro-major"]
}
```

> `timeline[].day` 使用相对天数：`0` 今天、`-1` 昨天，前端会自动渲染成“今天 / 昨天 / 前天”。如果不使用该字段，也可以直接返回 `time` 字符串。

### 4. 跨域

如果前后端不同域，后端需要允许前端域名：

```python
# FastAPI 示例
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://your-frontend-domain.com"],
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### 5. 正式环境的状态

演示版把预警状态、重点监测保存在浏览器 `localStorage`。正式环境建议：

- 预警处置状态由后端维护，前端 `PATCH /api/alerts/:id`；
- 重点监测由用户账号体系保存；
- 简报生成接口异步化，前端轮询任务状态。

前端目前只做了最小闭环，方便课程演示，不宣称具备真实的生产级权限与审计能力。

---

## 六、部署到服务器 + 域名

### 1. 上传静态文件

把整个 `guanlan/` 目录上传到服务器，例如 `/var/www/guanlan`。

### 2. Nginx 配置

```nginx
server {
    listen 80;
    server_name your-domain.com www.your-domain.com;

    root /var/www/guanlan;
    index index.html;
    client_max_body_size 12m;  # 评论 CSV 最大 10 MB，留出 multipart 余量

    # 前端是 Hash 路由，正常静态托管即可
    location / {
        try_files $uri $uri/ /index.html;
    }

    # 后端同域部署时反向代理（按实际端口修改）
    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

检查并重载：

```bash
sudo nginx -t
sudo systemctl reload nginx
```

### 3. HTTPS

```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.com -d www.your-domain.com
```

### 4. 联调顺序

1. 先启动后端并确认 `/api/overview`、`/api/events` 有返回。
2. 打开浏览器控制台确认没有 CORS 报错，页头右上角显示「公开热榜」。
3. 再逐步补齐详情、关键词、预警、简报、信源接口；缺失的区块会显示空态。
4. 最后断开后端刷新页面，确认只出现空态/错误提示，没有示例内容。

---

## 七、PPT / 录屏建议

可以直接截取以下画面：

1. **总览页首屏**：说明“我们关注什么指标、数据从哪来”。
2. **事件详情走势**：说明“热榜事件如何被记录成可追踪的时间线”。
3. **情感与立场**：说明“标题情感估计的口径与局限”。
4. **简报汇总**：说明“自动汇总只做初稿，判断仍由人完成”。
5. **数据与信源页**：说明技术路线、信源、处理链路。
6. **手机端截图**：说明响应式与可部署性。

录屏时可以按这个顺序讲：

> 选题背景（人文学院需要观察网络舆论）→ 问题定义（热点、情感、立场、态势）→ 功能演示 → 技术路线（前端 / 后端 / 模型）→ 遇到的困难与解决 → 总结。

---

## 八、可自定义的位置

| 内容 | 文件 |
| --- | --- |
| 平台名、Logo 字样、品牌色 | `index.html` + `assets/css/style.css` 顶部变量 |
| 团队 / 学院 / 课程 / 联系邮箱 | `assets/js/config.js` 的 `TEAM` |
| 接口地址与超时 | `assets/js/config.js` |
| 页面文案与结构 | `assets/js/app.js` |
| 信源配色 | `assets/js/app.js` 的 `sourceColor()` + `style.css` 的 `.source-mark.*` |

配色变量集中在 `style.css` 的 `:root`：

```css
--ink: #101c2c;      /* 墨蓝 */
--paper: #f4f0e7;    /* 纸白 */
--red: #b4452f;      /* 朱砂 */
--teal: #1f6f6b;     /* 青绿 */
--gold: #b1873f;     /* 赭金 */
```

---

## 九、数据与合规说明

- 页面只展示后端返回的公开热榜数据与人工导入的评论样本；阶段一已移除内置演示数据。
- 评论 CSV 由用户主动上传，前端只做字段校验与预览，分析在后端完成；请勿上传含敏感个人信息的评论数据。
- 首页「真实公开案例」为公开报道中的真实数字，卡片内附原始来源链接：
  - 哈尔滨元旦假期游客 304.79 万人次、旅游总收入 59.14 亿元（新华社，2024-01-07）；
  - 天水 2024 年 3 月接待游客 464 万人次、旅游综合收入 27 亿元（央视网，2024-04-17）；
  - 淄博 2023 年五一假期火车站到发旅客 48.1 万人次、旅游订单同比增长 2000%（光明网，2023-05-06）。
- 真实接入时应遵守平台协议与个人信息保护要求，只采集公开信息，保留来源与时间戳。
- 数据导出与删除：可导出当前监测清单；如需删除或纠错，请联系 `assets/js/config.js` 中 `TEAM.contactEmail`。
- AI 研判接入后，摘要、情感标签与结论均可能出错，界面会持续标注“需人工复核”。

---

## 十、已知边界

- 前端目前不包含登录、权限、真实爬虫与模型推理，这些属于后端职责。
- 热搜由后端对接公开 API；前端预留 `/api/hot-topics`，当前未调用。
- 抓取与同步时间按整点批次展示；真实接口应返回绝对时间并由前端格式化。
- 评论分析进度由后端 job 接口驱动，前端不再模拟；失败时展示后端错误。
- 阶段一移除了无法获取的指标；`近 7 日 / 近 30 日` 冷启动时显示「数据积累中」。
- AI 研判、评论 CSV 导入与简报后端生成属于第二阶段。
- 图表为轻量自绘，适合课程演示规模；若后续需要复杂交互（缩放、刷选、十万级数据），可替换为 ECharts。
- 打印样式针对简报页优化；其他页面直接打印会隐藏导航，但排版不保证。

---

**观澜 GUANLAN** · 人文学院《专业导论实践》小组作业 · 前端 v1.3
