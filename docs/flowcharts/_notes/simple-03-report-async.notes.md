# 简版 03 · AI 舆情简报异步流程（PPT 简版）— 事实与验证记录

- 文件：docs/flowcharts/simple/03-report-async-simple.drawio / .svg / .png；脚本 docs/flowcharts/_src/report_async_simple.py。详细版（docs/flowcharts/03-report-async-flow.* 及 _notes/03-report-async-flow.notes.md）保持不变。
- 基线：仓库 HEAD 394963c；本图只做 PPT 简版，未改详细版、其它图、代码或数据，未 commit。
- 版式：1600×900；单行 7 张大卡片 + 底部深色“异步 job + 流式进度”亮点条；卡片标题 25px、正文 16.2–17.0px、函数名 chip 13.0px、接口名 12.5px 等宽、亮点标题 26px；每卡最多 2 项内容（正文行或 1 个函数名），无公式/长参数/清单；配色、页眉、胶囊、页脚沿用 README。

## 7 步主链与依据

| 卡片 | 图面内容 | 依据（文件:函数/行号） |
| --- | --- | --- |
| 1 点击生成 | 选择时间范围；点击「开始生成」 | frontend/assets/js/app.js openGenerateModal() 2107-2136（24h/7d/30d 单选 2112-2114，开始生成 2130-2133）；runGeneration() 2138-2202 |
| 2 提交任务 | POST /api/reports/generate；202 + jobId，立即返回 | server/src/main.cpp 289-301（返回 {ok:true,jobId} 202）；server/src/builder/reportService.cpp startGenerate() 333-452（建 job：queued / 0% / 排队中，detach 后台线程后立即返回）；S2→S3 虚线表示后台线程继续 |
| 3 组装数据 | 热榜 + 事件 + 评论；buildData() | server/src/ai/reportAnalyst.cpp buildData() 232-349（meta/overview/trends/platforms/hotList/keywords/topEvents/commentData/commentCoverage） |
| 4 流式生成 | deepseek 逐字输出；chatStream() | reportAnalyst.cpp analyze() 478-541（chatStream 503-520；onDelta 只收 delta.content、onReasoning 收 reasoning_content/reasoning）；默认模型 AIModel=deepseek-v4.1-flash（server/src/core/defaultConfig.cpp:9）；AIReportMaxTokens=20000（:30） |
| 5 校验归档 | 归档 reports.json；失败 → 模板 rules | reportAnalyst.cpp parseAndValidate()/validateDocument() 391-458；reportService.cpp 262-327（成功 source=model；AI 禁用/超时/失败/校验失败回退预生成模板 source=rules；两者都归档并 done 100）；reportsPath() 52-54 实际返回 core::dataPath/"reports.json"（即 <dataPath>/reports.json）；超过 200 条移最旧 323-324。唯一分支仅以本卡第二行红字呈现，未另画菱形；取数异常 job failed 的独立异常分支在详细版，简版省略 |
| 6 轮询进度 | 每 600ms 轮询 job；思考中 / 已生成 N 字 | frontend/assets/js/api.js generateReport() 135-162（GET /api/reports/jobs/{jobId}，600ms 间隔 158，总 deadline 660s 138）；app.js updateProgress() 2160-2181（streamChars>0 →「已生成 N 字 · 约 M tokens」2173；否则 streamThinkingTokens>0 →「模型思考中 · 约 N tokens」2176；图中简写去掉 tokens 细节） |
| 7 报告页 | AI 生成 · 需人工复核；完成后查看简报 | app.js 2184-2189（done：关闭弹窗、toast「简报已生成并归档，请人工复核后使用」、router 刷新）；报告页徽标 app.js 1929/1941（source=model →「AI 生成 · 需人工复核」；source=rules →「自动汇总 · 需人工复核」，rules 徽标变体在图中省略） |

## 简版取舍

- 突出“异步 job + 流式进度”：深色亮点条（步骤 2 立即返回 / 步骤 6 每 600ms 轮询）；S2→S3 虚线表示后台线程；其余主链实线。步骤 6→7 为同一前端页面的后续展示，未画并发箭头。
- 仅保留 1 处判断：卡片 5 内红字「失败 → 模板 rules」；成功/失败都归档并 done 100，故不增加菱形。
- 路径口径（对应 QA F4）：运行期报告与提示词均在 dataPath/ 下（默认 Windows %LOCALAPPDATA%\PlugFoundry / Linux $HOME/.PlugFoundry，可用 NEWS_ANALYZER_DATA_DIR 覆盖）；仓库 data/ 仅有默认提示词模板。图面只写文件名 reports.json，不写 data/ 前缀；详见详细版 notes §2.10。
- 未写入细节：进度公式、字段清单、AI 禁用/超时/校验失败各自分支、取数异常 job failed、取消、子进度条 percent 计算等，均见详细版；事实与详细版一致。

## 验证

- 生成：python docs/flowcharts/_src/report_async_simple.py --png（Edge headless --window-size=1600,900；临时 HTML 背景 #F4F0E7，截图后删除）。
- 结构：SVG 通过 lxml 解析，viewBox="0 0 1600 900"，仅 svg/title/desc/rect/path/text/tspan，无 image/foreignObject/script/marker；43 text / 30 rect / 13 path；drawio 通过 lxml 解析（mxfile），81 mxCell / 6 edge / 73 vertex，id 唯一，6 条 edge 的 source/target 均存在。生成器宽度检查 0 warnings。
- PNG：Pillow 实测 1600×900 RGB，背景像素 (10,890)=#F4F0E7；Edge exit 0（stderr 的 named_mojo_ipc_server 管道报错为无头 Edge 环境噪声，不影响产物）。
- 目检（read_image）：中文显示正常；标题/说明/胶囊/7 张卡片/虚线箭头/亮点条与两个数字 tile/页脚均不重叠、无裁切或越界；卡片正文与函数 chip 清楚，S5 红字回退提示可见；一屏 1600×900 完整。
