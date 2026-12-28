# 观澜 GUANLAN · 前端（v1.4.0）

观澜是面向**人文学院**新闻热点与舆情分析的 Web 平台。本目录是纯静态前端：原生 HTML / CSS / JavaScript，**无框架、无构建步骤、无 npm 依赖、无第三方 CDN**，默认由后端 C++ 服务在同一端口静态托管并代理 `/api/*`。

- 线上演示：<https://guanlan.1class.top>
- 本地地址：<http://127.0.0.1:8080>（后端单进程同时提供页面与接口）
- 版本：`APP_VERSION="1.4.0"`（`assets/js/config.js`；侧栏底部同步显示 v1.4.0）。契约版本 v1.6（2026-12-28）见 [`../docs/api-integration.md`](../docs/api-integration.md)，两者不是同一版本序列。本版前端已同步移除预警页、侧栏/顶栏预警入口、铃铛角标与 `/api/alerts` 调用。
- 数据来源：公开热榜 API（微博 / 知乎 / 抖音 / B 站 / 百度热搜 / 央视新闻）+ 人工导入的评论 CSV；接口失败时只显示空态或错误提示，不内置示例数据、不做本地模拟回退。

## 目录

```text
frontend/
├─ index.html             # 单页骨架、侧栏、顶栏、SVG 图标 sprite
├─ 404.html               # 静态 404 占位
├─ assets/js/config.js    # API_BASE、TIMEOUT、APP_VERSION、真实 TEAM、ENDPOINTS
├─ assets/js/api.js       # fetch/XHR 数据访问层：超时、错误、轮询、上传
├─ assets/js/app.js       # Hash 路由、页面渲染、交互、上传、简报生成
├─ assets/js/charts.js    # 手写 SVG 图表（折线、环形、sparkline 等）
├─ assets/css/style.css   # 主题、响应式、打印样式
└─ docs/                  # comments_sample.csv（模板样例）与旧版预览图（历史）
```

## 页面与路由

前端使用 Hash 路由（`#/...`），所有页面由 `app.js` 按路由渲染；无服务端模板。

| 路由 | 页面 | 主要能力与接口 |
| --- | --- | --- |
| `#/dashboard`（默认） | 态势总览 | `GET /api/overview?range=24h\|7d\|30d`、`GET /api/events`（默认 Top10）、`/api/sources`、`/api/keywords`、`/api/hotnews`，轮询 `/api/ai/status`。KPI：监测声量（条）、负面占比（基于标题情绪估计）、活跃议题（主数字 `activeTop10`，右下角小字 `过滤前 {active}`）、舆情健康度； 24h/7d/30d 走势（单位「条」）、情感分布、高频关键词、信源分布、热点 Top5 与第一名事件的 AI 研判卡片（无缓存显示「暂无 AI 研判」）。 |
| `#/events` | 热点事件 | `GET /api/events` 默认只取当前快照各平台前 10 事件（通常约 60 条，带 `topRank`，按 `topRank` 升序）；8 类筛选（科技/娱乐/社会/财经/体育/教育/健康/国际）、按排名/最新/风险排序、事件内筛选；输入搜索词或点击关键词时切换到全量事件库（`scope=all`）检索；顶部轮询 AI 研判进度条。 |
| `#/events/:id` | 事件详情 | `GET /api/events/{id}`（另请求默认事件列表解析 `related`）；展示标题、分类、排名、平台来源、**平台摘要**（非全文，带「平台摘要」标签）与「查看原文」（有 `url` 时）；在榜走势（今日/近 7 日/近 30 日，单位「次」，`/api/events/{id}/trend`）、议题演化时间线、关联事件、AI 态势研判（`source=rules` 标「规则版」）、评论洞察（优先服务端 `event.commentInsight`，`localStorage` 旧记录兜底）、情感/立场聚合与评论列表（返回该事件全部语料评论，无 200 条上限、按点赞降序；昵称打码）、「生成事件简报」（本地 Markdown 汇总，可复制/下载，**非后端模型生成**）、加入/移出本机重点监测、复制链接。未解锁时显示上传入口。 |
| `#/reports` | 舆情简报 | `GET /api/reports` 归档（新→旧）；「生成新简报」弹窗选 24h/7d/30d → `POST /api/reports/generate`（`202 {ok:true,jobId}`）→ 每 600ms 轮询 `GET /api/reports/jobs/{jobId}`（总时限约 11 分钟），实时显示进度、阶段、`已生成 N 字 · 约 M tokens` / `模型思考中 · 约 N tokens`；`done` 后刷新归档并选中新报告。报告预览支持 `headline`、`summary`、6 节 `sections`、`keySignals`、`suggestions`、`dataGaps`；`source=model` 标「AI 生成 · 需人工复核」，`rules` 或无 `source` 标「自动汇总 · 需人工复核」；支持复制、下载 Markdown、浏览器打印。失败时弹窗内展示后端 `message` 并保留重试。 |
| `#/import` | 数据导入 | `GET /api/events?scope=all`（超时 30s）填充事件下拉框与导入历史的事件名；选择事件、拖入/选择 `.csv`（仅做扩展名、非空、`text` 列校验与 UTF-8/GBK 预览前 3 条；**不再限制文件大小或行数**，大文件提示可能需要等待）；`POST /api/analysis/comments` 上传（multipart，XHR 超时 600s）→ 轮询 `GET /api/analysis/jobs/{jobId}`（每 700ms、最长 60 分钟）：进度条、阶段、`streamText` 流式摘要、`streamChars/streamTokens/streamThinkingTokens` 估算；完成后展示 `insight` 的摘要/关键发现/关键词并写入本机记录。「本机上传记录」仅保存在 `localStorage`（`guanlan-analysis`），可查看洞察、重新上传、清除本机记录；清除本机记录不删除服务端语料/洞察。 |
| `#/sources` | 数据与信源 | `GET /api/sources`：六平台条数/占比/状态/延迟、`pipeline` 处理链路、`models` 能力矩阵（后端静态文案）；「刷新信源状态」。 |
| 关于观澜（弹窗） | 侧栏「关于观澜」/顶栏「公开热榜」chips/页脚「项目说明」 | 从 `window.GUANLAN_CONFIG.TEAM` 与 `APP_VERSION` 读取并展示真实团队信息（观澜；成员 夏永韬（后端）、张皓翔（前端）；东华大学信息智能与科学学院；人工智能专业；专业导论；指导教师 宋晖；联系邮箱 guanlan@1class.top）、版本 v1.4.0、数据说明与联系方式。 |

顶栏另有：全局搜索（`Ctrl K` 聚焦；先搜当前缓存并异步加载 `scope=all` 全量池，回车无命中则跳转事件页全量检索）、「公开热榜 / 接口异常」状态 chip、「导入评论」入口。

## 配置（`assets/js/config.js`）

```js
window.GUANLAN_CONFIG = {
  API_BASE: "",            // 同域留空；分离部署填后端地址（如 https://api.yourdomain.test）
  TIMEOUT: 8000,           // 常规接口超时（毫秒）；scope=all 事件请求在 api.js 中单独放宽到 30000
  APP_VERSION: "1.4.0",
  TEAM: {
    name: "观澜",
    members: "2 人：夏永韬（后端）、张皓翔（前端）",
    school: "东华大学信息智能与科学学院",
    major: "人工智能专业",
    course: "专业导论",
    teacher: "宋晖",
    contactEmail: "guanlan@1class.top",
  },
  ENDPOINTS: {
    overview: "/api/overview", events: "/api/events",
    event: (id) => `/api/events/${encodeURIComponent(id)}`,
    keywords: "/api/keywords",
    reports: "/api/reports", generateReport: "/api/reports/generate",
    reportJob: (id) => `/api/reports/jobs/${encodeURIComponent(id)}`,
    sources: "/api/sources", hotTopics: "/api/hot-topics",
    hotNewsStatus: "/api/hotnews", hotNewsRefresh: "/api/hotnews/refresh",
    aiStatus: "/api/ai/status", uploadComments: "/api/analysis/comments",
    analysisJob: (id) => `/api/analysis/jobs/${encodeURIComponent(id)}`,
  },
};
```

> v1.6 同步：`ENDPOINTS` 不再包含 `alerts`，`API.alerts()` 与预警相关状态/角标/页面代码已删除；`hotTopics` 端点仍保留但未实现、页面不调用。

超时与轮询（`api.js`）：常规请求 8000ms；`events({scope:"all"})` 30000ms；简报创建 30000ms、简报任务轮询 15000ms / 每 600ms、总时限 660000ms（约 11 分钟）；评论上传 XHR 600000ms、任务轮询每 700ms / 总时限 3600000ms（60 分钟，单次请求默认 8s）。`API_BASE` 留空即同域请求（`/api/...`）；跨域部署需后端返回 CORS 头（见契约 §7）。

## 关键交互口径

- **Top10 与全量**：`API.events()` 不带参数 → 后端默认 `scope=top10`（当前快照各平台前 10，随整点变化，前端不写死 60）；`API.events({scope:"all"})` 用于数据导入页与全局搜索/关键词搜索的检索池（约 5~6 千条，超时 30s）。
- **活跃议题**：总览 KPI 与 hero 用 `overview.activeTop10`（过滤后）；卡片右下角显示 `overview.active`（过滤前）。旧字段缺失时回退 `overview.active`。
- **AI 事件研判**：事件 `ai` 有缓存则展示（`source=rules` 标「规则版」，否则为模型版）；总览/事件页轮询 `/api/ai/status`（3s），`enabled && topN>0 && (pending>0 || running>0)` 时显示 `done/total` 进度条，否则隐藏并停止轮询。
- **评论上传与流式进度**：设备侧只做 `.csv` 扩展名、非空、表头 `text` 映射、UTF-8/GBK 识别与前 3 条预览；不限制大小/行数；上传后轮询任务并实时更新进度条、阶段、`streamText`（整体替换最新值）以及 token 估算提示（有 `streamChars>0` 显示已生成字数与约 tokens，否则有 `streamThinkingTokens>0` 显示思考中约 tokens）。
- **评论洞察与解锁**：`unlocked = 本机有完成记录 || event.commentInsight 存在 || event.corpus.count > 0 || event.comments.length > 0`；详情优先展示服务端 `event.commentInsight`（`source=rules` 标「规则版」），`localStorage` 旧摘要仅兜底；评论正文与洞察来自 `GET /api/events/{id}`，`comments` 返回该事件全部语料评论（按点赞降序，**无 200 条上限**）。
- **评论模型标签校验**：后端要求模型返回的 `labels` 用唯一 `index` 覆盖本批全部评论，遗漏/重复/越界即重试；重试耗尽整批回退规则版（评论标 `labelSource=rules`，洞察 `source=rules`），不会出现部分模型标签夹杂成功的情况。前端按 `source` / `labelSource` 展示标签。
- **昵称打码**：`maskUser()` 去掉开头 `@`/`＠` 后取首字符 + `***`；单字符昵称显示 `***`，空值显示 `匿名`；上传预览、导入历史与评论列表均使用。原始 `user` 仍由接口返回，仅在展示层打码。
- **AI 舆情简报**：`API.generateReport(range, onProgress)` 先 POST 创建任务（202，校验 `jobId`），再轮询任务；`done` 时要求返回 `report` 对象并返回 `{ok:true, report, jobId, mode:"live"}`；`failed` 抛出后端 `message`；超过 11 分钟提示超时。报告页不再有本地四步模拟或本地插入归档。
- **事件简报**：`eventBriefMarkdown(event)` 读取事件字段与 `event.ai` 拼接 Markdown，弹窗提供「复制正文」「下载简报」，不请求后端生成接口。

## 本地运行

推荐直接使用后端单进程（页面与 API 同域，无跨域问题）：

```bash
# 在仓库根目录按根 README「快速开始」构建并运行后端（默认监听 0.0.0.0:8080，同时挂载 frontend/）
# 然后浏览器访问：
http://127.0.0.1:8080
```

- 后端默认 `frontendPath=frontend`，会相对 exe 或工作目录查找；若前端目录在别处，可在数据目录 `config.json` 配 `frontendPath` 为绝对路径。
- 仅静态预览（无接口，所有区块显示空态/接口异常，不能演示上传与生成）：可在 `frontend/` 下执行 `python -m http.server 8080`，访问 `http://127.0.0.1:8080`；不要用 `file://` 直接打开（`fetch`/XHR 会被拦截）。
- 分离部署：修改 `config.js` 的 `API_BASE` 指向后端地址（后端已下发 CORS 头与 `OPTIONS` 204，见契约 §7.2），并重新部署 `frontend/`。
- 无构建步骤：改完 `frontend/` 下文件后刷新即可；`index.html` 中脚本/样式带 `?v=1.4.0` 版本查询串，更新前端时可按需同步修改以避开浏览器缓存。

## 账号、数据与隐私

- **无登录、无账号、无权限体系**：页面为公开只读演示，真实团队信息只在「关于观澜」展示；已移除假用户 chip。
- `localStorage` 仅保存本机状态：`guanlan-watch`（重点监测本机标记）、`guanlan-analysis`（评论分析本机记录与旧洞察兜底）；换设备/清缓存会丢失这些本机状态，但服务端已保存的 `corpus/` 与 `commentInsights.json` 仍在。
- 评论文本在前端做 HTML 转义；昵称仅在展示层打码；上传的 CSV 发送到后端分析服务，前端不向第三方上报。
- 无监测清单导出、无服务端删除/纠错入口；如需纠错可联系 `guanlan@1class.top`。

## 截图说明

`frontend/docs/preview-*.png` 与 `docs/screenshots/dashboard.png` 是早期版本截图，含已清理的占位文案、旧版案例栏目与演示数据，仅作历史归档，不代表当前界面；当前界面请访问线上演示地址或本地启动后的页面。`docs/screenshots/week15/` 为第15周设计评审过程截图。

## 已知限制

- 评论详情一次返回全部语料评论（无 200 条上限），语料很大时响应体与页面渲染量随之增大；模型 `labels` 未唯一全覆盖会重试，耗尽后整批回退规则版。
- 后端不返回 `risk` / `riskLevel` / `heat` / `heatDelta` / `mood`：风险徽标与热度值不显示，「高风险」计数恒 0、按风险排序退化为原顺序；排名展示回退 `#rank`。
- 事件简报为前端本地 Markdown 汇总，不是模型生成；`/api/sources` 的 `pipeline`/`models` 为静态展示文案（已按当前 AI 能力更新，不随 AI 开关实时变化）。
- `GET /api/hot-topics` 仍未实现（保留在配置的 `ENDPOINTS` 中但页面不调用，调用会返回 404）。
- AI 模型不可用时自动降级为规则版评论洞察 / 规则版事件研判 / 模板简报（页面按 `source` 标注），不会伪造模型结果；所有 AI 内容需人工复核。
- 超大评论文件在前端需整体读入内存做预览与校验，可能较慢；超大语料一次送 4M 评论模型可能耗时较长或失败（后端按规则版降级或失败并返回 message）。

## 团队与课程信息

- **小组名称**：观澜　·　**成员**：夏永韬（后端）、张皓翔（前端）
- **学校 / 学院**：东华大学信息智能与科学学院　·　**专业**：人工智能专业
- **课程**：专业导论　·　**指导教师**：宋晖
- **联系邮箱**：guanlan@1class.top
