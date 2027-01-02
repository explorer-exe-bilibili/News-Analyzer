# 冻结快照（pinned 2027-01-02）评论采集 Brief

## 背景
- 观澜线上 2027-01-02 17:00:12 的 Top10 快照已冻结：6 平台 × 10 = 60 行，去重后 59 个唯一 eventId（CCTV 的 rank 9 与 rank 10 是同一 eventId `e-20270102-453`，合并为一个事件）。
- 目标：为这些 pin 事件收集**真实公开评论**，用于后续 CSV 上传、4M 评论模型分析、舆情简报演示。
- 全局目标清单：`demo/comments/pinned-20270102/manifest.json`（每行包含 pinKey、platform、platformLabel、rank、title、url、eventId、resolvedTitle）。

## 硬性规则
1. 只写自己的平台子目录 `demo/comments/pinned-20270102/<group>/`。不要修改 manifest、brief、其它子目录、线上数据、`top10_pin.json`、代码；不要 commit/push；不要上传到 `/api/analysis/comments`（统一由 lead 质检后导入）。
2. **只采集真实公开评论/回答**，不得编造、改写、翻译、补写或把生成文本当评论。必须可追溯到公开 URL/页面/接口。不要用模型生成评论填充。
3. 不绕过登录墙/验证码/风控，不伪造签名；只读，不点赞/关注/发评论/收藏/私信。只使用公开可读内容；若已有授权只读浏览器会话可用，仅作只读采集，不导出 cookie/token。遇到访问限制就记录并尝试其它合法公开页面。
4. 不在 CSV 中收录用户 UID、主页链接、手机号、邮箱；只保留公开昵称与评论文本/时间/点赞数。评论文本中疑似手机号/邮箱等隐私信息请跳过或打码。
5. CSV 固定表头：`user,platform,time,text,likes`（UTF-8，RFC4180，字段含逗号/换行/引号要正确加引号；首行 BOM 可保留）。`platform` 是评论/回答的**真实来源平台**（如 `微博`、`知乎`、`B站`、`抖音`、`百度`、`央视新闻`，不是事件的热榜平台）。`likes` 为非负整数（无点赞数据写 0；知乎回答可写赞同数）。`time` 保留页面原文（相对/绝对均可）。`text` 去 HTML 标签、压缩空白，不改写原意；超长文本可截断到不超过 1000 字符。
6. 每个唯一 eventId 一个 CSV：`<group>/<group>_<eventId>.csv`（例如 `bilibili/bilibili_e-20270102-519.csv`）。若同一 eventId 对应多个 pinKey（CCTV 的 cctv-9 和 cctv-10），只产出一个 CSV，并在 sources.json 中记录两个 pinKeys。
7. 采集数量：每个事件尽可能收集 20–100 条有效评论/回答；如果公开可得少于 20 条，尽量全采；若完全拿不到，不创建空 CSV，在 sources.json/README 说明 blocker。不要为了凑数重复、拼凑不同事件或采集无关内容。
8. 对知乎沿用既有口径：回答可视为该事件的公开观点样本（取默认排序前 N 条回答，likes=赞同数，sources.json 注明 sourceType=`回答`）。其它平台优先一级评论/高赞评论；若只有相关公开帖子（非事件原文），必须确属同一事件且记录对应公开 URL 与理由。
9. 注意限速与礼貌：同平台请求间隔尽量 ≥1 秒；不要高频并发轰炸；大批量分页只取需要的前若干页。网络超时可重试 2–3 次。
10. 来源审计：`sources.json` 中每个事件至少记录：eventId、pinKeys、title、status（collected/partial/blocked/no_comments）、commentCount、csv、sourcePlatforms、sourceType、sourceUrls、method、limitations。可在平台目录写简短 `README.md`。

## 输出目录与交付
- 目录：`demo/comments/pinned-20270102/<group>/`（group ∈ baidu, weibo, zhihu, bilibili, douyin, cctv）。
- CSV：每事件一个；无数据不建空文件。
- `sources.json`：上述每事件状态与 URL/方法/限制，并加 totals。
- `README.md`：给 lead 的简短摘要（完成数、总评论数、主要来源、不可得原因）。
- 完成后 send_message 给 lead，说明：目录、CSV 数、总行数、覆盖事件数/blocked 数、关键限制。

## 既有工作可参考（必须自己核对当前可用性）
- `demo/comments/collect-20261223/README.md`：B站匿名公开评论接口。
- `demo/comments/collect-zhihu-bili/README.md`：B站 + 知乎（回答）公开采集经验。
- `demo/comments/collect-weibo/README.md`：微博搜索与评论接口（需检查当前是否需登录）。
- `demo/comments/collect-douyin/README.md`：抖音公开页面/接口（可能登录墙/验证码；勿绕过）。
- `demo/comments/collect-baidu-cctv/README.md`：百度热搜/央视无评论区时的贴吧/相关公开讨论替代经验。
- 现有 CSV 表头示例：`demo/comments/collect-20261223/bilibili_e-20261222-500_quanzidong-kaoshi.csv`。
