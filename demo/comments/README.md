# 演示评论 CSV 总览（真实公开评论采集）

> 采集日期：2026-12-15 夜（Asia/Shanghai）。全部来自各平台真实公开页面 / 公开接口，**未编造、未改写**；只做展示口径的清洗（去 HTML、折叠空白、截断超长文本）与脱敏（仅公开昵称，不含 UID/主页链接/手机号等）。

共 **19 个 CSV、1099 条**，覆盖 19 个事件。每个子目录有自己的 `README.md`，写明来源 URL/帖子 tid、方法、字段处理、脱敏、风控与限制。

## 文件与事件对照

| 平台 | eventId | 事件 | CSV | 条数 |
| --- | --- | --- | --- | ---: |
| B站 | e-20261215-133 | 《卫青传》实机首曝宣传片 | `collect-zhihu-bili/bilibili_e-20261215-133_weiqingzhuan.csv` | 60 |
| B站 | e-20261215-134 | 荒废游乐场里的动物园 | `collect-zhihu-bili/bilibili_e-20261215-134_youleyuan-dongwuyuan.csv` | 54 |
| B站 | e-20261215-135 | 年度套娃2026 | `collect-zhihu-bili/bilibili_e-20261215-135_niandu-taowa-2026.csv` | 57 |
| B站 | e-20261215-136 | 改画哪有不疯的！（第36期） | `collect-zhihu-bili/bilibili_e-20261215-136_gaihua-36.csv` | 59 |
| 知乎（回答） | e-20261215-103 | G20 峰会…看点有哪些？ | `collect-zhihu-bili/zhihu_e-20261215-103_g20-miami.csv` | 30 |
| 知乎（回答） | e-20261215-104 | 贤合庄关联公司被列为失信被执行人… | `collect-zhihu-bili/zhihu_e-20261215-104_xianhezhuang.csv` | 30 |
| 知乎（回答） | e-20261215-105 | 大众在印度…被追税 80 亿… | `collect-zhihu-bili/zhihu_e-20261215-105_dazhong-india-tax.csv` | 30 |
| 知乎（回答） | e-20261215-106 | 律师沉迷 AI 短剧… | `collect-zhihu-bili/zhihu_e-20261215-106_ai-duanju.csv` | 30 |
| 微博 | e-20261215-052 | 天霸刺激杯排名 | `collect-weibo/weibo_e-20261215-052_tianba.csv` | 35 |
| 微博 | e-20261215-053 | 穿羽绒服两层比穿多层更暖 | `collect-weibo/weibo_e-20261215-053_down.csv` | 28 |
| 微博 | e-20261215-054 | 开局之年民生举措落地见效 | `collect-weibo/weibo_e-20261215-054_minsheng.csv` | 32 |
| 微博 | e-20261215-055 | AI 或让癌症 3 年内迎来突破 | `collect-weibo/weibo_e-20261215-055_aicancer.csv` | 59 |
| 抖音 | e-20261215-153 | 让发展成果更多更公平惠及各国人民 | `collect-douyin/douyin_e-20261215-153_fazhan_chengguo.csv` | 77 |
| 抖音 | e-20261215-154 | 一条视频带你回顾2026 | `collect-douyin/douyin_e-20261215-154_huigu2026.csv` | 134 |
| 抖音 | e-20261215-155 | 我的年度总结是吃好玩好 | `collect-douyin/douyin_e-20261215-155_chihao_wanhao.csv` | 199 |
| 抖音 | e-20261215-156 | G20 经贸合作应因时而生与时俱进 | `collect-douyin/douyin_e-20261215-156_g20_jingmao.csv` | 59 |
| 百度（贴吧） | e-20261215-004 | 消费税新政落地带来哪些变化 | `collect-baidu-cctv/baidu_e-20261215-004_xiaofei.csv` | 34 |
| 百度（贴吧，对应央视热榜事件） | e-20261215-204 | 甘肃向全社会发起抗震救灾支援倡议 | `collect-baidu-cctv/baidu_e-20261215-204_dizhen.csv` | 32 |
| 百度（贴吧，对应央视热榜事件） | e-20261215-205 | 多家车企宣布智驾收费 是否相当于“一辆车卖两遍”？ | `collect-baidu-cctv/baidu_e-20261215-205_zhijia.csv` | 60 |

合计：**1099 条**（B站 230 / 知乎 120 / 微博 154 / 抖音 469 / 百度贴吧 126）。

## 上传方法

1. 打开 `http://127.0.0.1:8080` → 数据导入页；
2. 选择上表对应事件（按 eventId / 标题）→ 上传对应 CSV → 等任务 `done` → 详情页评论/情感/立场/语料解锁。
3. 或直接用接口：

```powershell
curl.exe -F "eventId=e-20261215-133" -F "file=@demo/comments/collect-zhihu-bili/bilibili_e-20261215-133_weiqingzhuan.csv" http://127.0.0.1:8080/api/analysis/comments
```

CSV 表头固定 `user,platform,time,text,likes`（UTF-8、RFC4180，字段可含换行/引号/逗号）。

## 必读的口径与限制

- **platform 列是评论的真实来源平台，不是事件的热榜平台**：e-204 / e-205 是央视热榜事件，评论采自**百度贴吧**，所以 platform 写 `百度`，请不要改成 `央视`。
- **知乎是回答，不是评论**：每个问题取默认排序前 30 条回答，`likes` 是赞同数；超 500 字的回答截为前 500 字（未加省略号，不改写）。
- **微博 `/time` 是相对时间原文**（刚刚 / 3 分钟前 / 1 小时前），因为平台只给相对时间。
- **抖音**：第一轮未登录时只能采到公开可见的 1–3 页（24–34 条/事件），登录弹窗/登录墙/搜索验证码；后经**用户登录授权**用已登录 bsk 会话补采，4 个事件变为 77 / 134 / 199 / 59 条（+352）。其中 155 主动停在 199 条（`has_more=1`，仍可继续加载）；153/154/156 页面已到底（has_more=0）但接口 total 与可加载数有差异；仍非全量。
- **B站**：`api.bilibili.com/x/v2/reply/main` 匿名公开接口，每个视频前 3 页热门一级评论。
- **百度贴吧**：百度热搜无评论区、央视网评论区模块停用；贴吧匿名字售 HTTP 403，后经 bsk Agent Window 公开页 + 公开搜索 API 采集；e-204 只选与救灾/捐助/祈福相关的内容并按 user+text 去重。
- **知乎**：匿名访问 403；经用户授权后用 bsk 已登录会话**只读**采集（不点赞、不关注、不评论、不修改账号；未读取 cookie/token/私信/通知）。
- **无评论可采的事件**：e-20261215-001/002/003/203/206 等未获得相关真实评论（无评论入口/未找到切题帖），不生成空 CSV，详见 `collect-baidu-cctv/README.md`。
- 同一份 CSV 在**同一任务内**按「文本+平台」去重（如 B 站 e-133 从 60 行变为 58 条）；**跨任务不去重**，不要重复上传同一文件。
- `collect-baidu-cctv/evidence/` 保留原始证据（含用户属地等），已加入 `.gitignore`，只在本地留存，不提交。
