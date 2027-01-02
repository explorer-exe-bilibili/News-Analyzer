# 2027-01-02 Top10 演示快照 Pin

线上已启用 `/www/wwwroot/guanlan.1class.top/data/top10_pin.json`，冻结 **2027-01-02 17:00:12** 的 6 平台 Top10。

- 快照：`top10_pin.json`（60 行 = 6 平台 × 10；SHA-256 `23e63c3968f58fcee69c9dbd5239cac5289ad3b4b9a01a0dd06b7d77ebb01b63`，8567 字节，www:www 644）。
- 解析后：**59 个唯一事件**（CCTV rank 9/10 的标题相同，均解析到 `e-20270102-453`）。
- 生效验证：写入后 `GET /api/events` 与写入前快照均为 59 条，id / topRank / title 完全一致；`/api/overview` activeTop10=59。
- 来源：生产 `data/hotnews.json`（updatedAt `2027-01-02 17:00:12`），已留档 `source_hotnews_snapshot.json`。

## 文件

| 文件 | 说明 |
| --- | --- |
| `top10_pin.json` | 上传到线上的 pin 文件（`{updatedAt,pinnedAt,source,rows:[{platform,rank,title}]}`） |
| `pinned_rows.csv` / `pinned_rows.json` | 原始 60 行清单：pinKey、平台、排名、标题、原热榜 URL |
| `pinned_rows_matched.json` | 60 行到 eventId / resolvedTitle / resolvedTopRank 的映射（`_build_pin.py` 之后由匹配脚本补全） |
| `pinned_events_from_api_before_pin.json` / `pinned_events_from_api_after_pin.json` | pin 前后 `/api/events` 响应留档 |
| `source_hotnews_snapshot.json` | 生产 hotnews 快照原始副本（262,449 字节） |
| `_build_pin.py` | 从 `%TEMP%/guanlan_hotnews_current.json` 生成 pin 与清单的构建脚本 |

## 线上行为

- `server/src/builder/eventsBuilder.cpp::currentTopEntries()` 每次请求读取 `dataPath/top10_pin.json`；无需重启服务。
- 仅冻结 Top10 列表（以及 activeTop10 / AI 候选 / related 同源列表）；监测声量、趋势、活跃议题总数等仍按实时数据计算。
- 线上事件按小时刷新仍会更新 `events.json`；pin 行通过 `resolveTitles()` 解析到事件 id，因此冻结的是榜单与事件映射。
- 回滚：`sudo rm /www/wwwroot/guanlan.1class.top/data/top10_pin.json`，下个请求即恢复实时 Top10。

## 后续

- 评论采集清单：`demo/comments/pinned-20270102/manifest.json`（60 行、59 个唯一 eventId）。
- 子代理按平台写入 `demo/comments/pinned-20270102/<group>/`，采集完成后由 lead 统一做格式/去重 QA。
