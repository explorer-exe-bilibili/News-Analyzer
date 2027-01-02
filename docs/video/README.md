# 观澜 GUANLAN · 项目介绍视频（4:19.8）

**成片**：[观澜_项目介绍_4分20秒.mp4](观澜_项目介绍_4分20秒.mp4)（97,020,426 字节，约 97 MB；因体积较大不纳入 Git，保留在本地）

![片头海报](posters/title.png)

## 成片规格

- 时长 **4:19.8**（259.800 秒；在 3–5 分钟要求内）；16:9，1920×1080，30 fps。
- H.264 / yuv420p，7794 帧；AAC 48 kHz 单声道；约 2.99 Mbps；`moov` 前置，可直接播放。
- 配音：Microsoft Kangkang 中文男声，Rate 0；31 个字幕块，和旁白共用同一条时间线。
- 字幕：ASS 硬字幕，底部固定米白字幕条（Microsoft YaHei 42px 粗体），不随画面推近/平移移动。
- 画面：CUA 操作 + OBS 32.0.1 录制；静为主，ffmpeg `zoompan` 做 1.0→约 1.045 的缓入缓出慢推/平移；镜头间 0.12–0.18 秒米白淡入淡出；片头片尾为 Pillow 生成的观澜品牌卡。

## 时间线

| 时间 | 内容 | 画面 |
| --- | --- | --- |
| 00:00–00:16.5 | 开场：项目定位 | 观澜标题卡 |
| 00:16.5–00:47.5 | 本地部署：只运行编译好的 exe | Windows Terminal 现场启动 `News-Analyzer-server.exe`，日志出现 `Listening on http://0.0.0.0:8080` → 浏览器打开 `http://127.0.0.1:8080` 本地总览 |
| 00:47.5–01:19.0 | 态势总览 | 线上 `https://guanlan.1class.top` 总览：监测声量、负面占比、活跃议题、健康度、走势、热点事件与 AI 研判 |
| 01:19.0–01:41.8 | 事件详情 | 《全自动考试》详情：平台摘要、在榜走势、事件 AI 研判、操作入口 |
| 01:41.8–02:37.3 | 评论 CSV 与 297 条评论洞察 | CSV 上传区（UTF-8/GBK、不限大小）→ 297 条样本、AI 观点摘要、5 条关键发现、情感/立场分布、打码昵称的代表性观点 |
| 02:37.3–03:25.8 | AI 舆情简报 | 舆情简报归档页、AI 生成/需人工复核徽标、标题与六节正文、关键信号/行动建议/数据缺口 |
| 03:25.8–04:01.8 | 系统架构与代码结构 | 简版图 04 系统总览 → 00 代码结构 → 后台任务、数据、模型与异步简报流程（03） |
| 04:01.8–04:19.8 | 收尾 | 团队分工、指导教师、访问地址、结束语 |

完整逐句时间码见 [script.md](script.md)，原始旁白稿/发音修正见 [script.json](script.json)，机器可读时间线见 [timeline.json](timeline.json)。

## 录制与制作说明

1. **浏览器与 OBS**：使用 CUA 启动独立 Edge profile（关闭扩展，F11 全屏），避免用户原有标签页/书签/悬浮翻译图标入镜；OBS 用「窗口采集（Windows 10 1903+ / WGC）」采集 Edge 与 Windows Terminal，1920×1080 成片由 2560×1600 录制画面裁切至 16:9 后缩放，避免把桌面悬浮时钟与 OBS 自身录进去。
2. **本地部署镜头只运行现成 exe**：使用 2026-12-28 构建的 `server/build/Windows/bin/News-Analyzer-server.exe`，没有重新编译，没有改业务代码。运行前在终端设置 `NEWS_ANALYZER_DATA_DIR=%TEMP%\guanlan-video-data`（独立演示副本，非仓库数据、非线上数据）；终端用 `cmd /c "chcp 65001>nul & .\server\build\Windows\bin\News-Analyzer-server.exe"` 只为让 C++ 程序的 UTF-8 中文日志在 Windows Terminal 正常显示。
3. **线上录制节点**：2027-01-02 15:38–15:59 左右，页面显示约 59 个活跃议题、233 条抓取内容；`《全自动考试》`（`e-20261222-500`）使用生产已有的 297 条评论模型洞察；舆情简报使用已存在的模型版归档；**未重新上传评论、未生成新简报、未 pin 数据、未改动线上数据**。
4. **静态镜头的运动**：网页与图表镜头取自 OBS 录屏的原始帧；用 ffmpeg `zoompan` 做缓慢推近/焦点移动，确保页面顶部与右侧内容不被裁切；只有本地终端启动镜头保留为真实视频（命令输入、日志、Listening 行均为现场录制）。
5. **声音与字幕**：`tools_tts.ps1` 调用 Windows `System.Speech` 的 Microsoft Kangkang，按句生成 WAV；`build_audio.py` 按 0.2 秒句间停顿拼成 259.8 秒旁白轨并生成 SRT/ASS；`render_shots.py --assemble` 将画面与旁白/loudnorm、ASS 字幕合成。音频整体 mean -16.8 dB、peak -1.4 dB。

## 文件清单

- 成片：`观澜_项目介绍_4分20秒.mp4`（本地）
- 旁白稿：[script.md](script.md)、[script.json](script.json)；字幕：[captions.srt](captions.srt)、[captions.ass](captions.ass)
- 时间线：[timeline.json](timeline.json)
- 海报：`posters/title.png`、`posters/outro.png`
- 构建脚本：[tools_tts.ps1](tools_tts.ps1)、[build_audio.py](build_audio.py)、[make_cards.py](make_cards.py)、[render_shots.py](render_shots.py)、[qa_audio.py](qa_audio.py)、[measure_audio.py](measure_audio.py)
- 原始录制/静帧/中间镜头：`segments/`、`stills/`、`shots/`、`audio/`、`temp/`（较大，已在 `.gitignore` 中忽略；保留在本地供复查和重剪）

复现顺序：`pwsh docs/video/tools_tts.ps1 -Rate 0` → `python docs/video/build_audio.py` → `python docs/video/render_shots.py` → `python docs/video/render_shots.py --assemble`（需要 Windows 字体、ffmpeg/ffprobe、Pillow；原始录屏文件需本地存在）。

## 质量检查

- `ffprobe`：259.800 秒、1920×1080、30 fps、7794 帧、H.264/AAC；完整解码 `ffmpeg -v error -i ... -f null NUL` 退出码 0。
- 32 个时间点抽帧目检：片头/片尾、终端日志、总览、事件详情、上传区、评论洞察、分布图、代表性评论、简报各节、三张简版图和字幕均正常；字幕固定底部，不遮住片头团队信息/片尾合作信息。
- 8 个章节旁白均经波形检测存在语音；31 条字幕；最大音量 -1.4 dB，无削波。
- 未出现 API key、密码、SSH 地址或内部管理目录；本地总览镜头仅显示 `127.0.0.1:8080` 的观澜页面。

## 录制时发现的线上性能备注（不在视频中）

录制当天全量事件库已增长到约 14,697 条，`GET /api/events?scope=all` 响应约 11.56 MB、耗时约 37.5 秒，超过前端 30 秒超时；因此线上「全站搜索」和「数据导入」页的整包事件列表会显示接口异常。视频没有展示失败的搜索，而是从事件直达链接进入《全自动考试》详情；上传区采用详情页「重新上传」弹出的真实上传弹窗。建议在最终提交前按待办处理服务端搜索/数据瘦身或冻结演示数据（例如服务端检索、分页，或清理不需要的历史导入事件），否则答辩现场演示全站搜索/导入页仍可能超时。

## 已知取舍

- 网页段以静态原始帧做推拉/平移，没有逐下鼠标点击动画；本地启动、输入命令与日志输出是真实视频。项目介绍片优先保证信息完整、字幕清晰和节奏稳定。
- 录制使用了 15:38–15:59 的线上快照；线上数据每小时刷新，当前再次打开线上页面可能显示更新后的数字（如活跃议题数量）。若需冻结数字，按 `w17-demo-data` 任务处理后再重录相关镜头。
- 上传弹窗镜头采用上传区 16:9 特写；原弹窗里的事件下拉框在录制时因全量事件列表超时只加载了默认事件，特写避免把这个与《全自动考试》不一致的默认选项带入成片。
