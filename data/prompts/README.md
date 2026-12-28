# 观澜 AI 提示词（外置）

这些文件放在运行数据目录的 `prompts/` 下：默认 `<dataPath>/prompts/`（线上为 `/www/wwwroot/guanlan.1class.top/data/prompts/`）。
服务每次调用模型前都会重新读取对应文件，**改完保存即可，不需要重启**。

| 文件 | 用途 | 可用占位符 |
| --- | --- | --- |
| `comment_system.md` | 评论分析 system prompt | 无 |
| `comment_user.md` | 评论分析 user 模板 | `{comment_count}`、`{comments}`（每行形如 `[0] 评论正文`） |
| `event_ai_system.md` | 事件 AI 研判 system prompt | 无 |
| `event_ai_user.md` | 事件 AI 研判 user 模板 | `{title}`、`{summary}`、`{category}`、`{keywords}`、`{platforms}`、`{rank}`、`{firstSeen}`、`{lastSeen}`；以及可选整行占位符 `{summary_line}`、`{category_line}`、`{keywords_line}`、`{platforms_line}`、`{rank_line}`、`{first_seen_line}`、`{last_seen_line}`（值为空时整行消失，含末尾换行） |
| `report_system.md` | AI 舆情简报 system prompt | 无 |
| `report_user.md` | AI 舆情简报 user 模板 | `{data_json}`（完整数据包 JSON） |

注意：
- 请保留上述占位符，否则对应动态内容不会进入模型。
- 文件**缺失**时使用代码内置默认提示词；文件存在但为**空/读取出错**时会在日志打 warning 并使用内置默认提示词。
- `report_user.md` 默认只有 `{data_json}`，不要随意加入无关内容；数据包字段含义见 `docs/api-integration.md`。
- 每个 `data/prompts/*.md` 是随仓库分发的默认可编辑版本；部署时把它们复制到实际运行数据目录的 `prompts/` 即可启用。
