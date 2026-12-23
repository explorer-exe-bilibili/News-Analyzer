# 观澜 GUANLAN · 部署总览

后端是一个 C++ 可执行文件（`News-Analyzer-server`）：同一端口既提供 `/api/*` 接口，也托管 `frontend/` 静态站点；运行数据（配置、热榜快照、事件库、语料、日志）全部落在**数据目录**下，不依赖数据库。

仓库里已经准备好两条部署路径，按使用场景二选一即可。

## 1. 两种方式对比

| 方式 | 适用场景 | 构建 | 启动 | 数据目录 | 详细说明 |
| --- | --- | --- | --- | --- | --- |
| **Windows 一键部署** | 课程演示、本地演示机、答辩现场 | `deploy\windows\build.bat`（CMake preset `release`） | 双击打包生成的 `启动.bat` | `dist\data` | [`deploy/windows/README.md`](windows/README.md) |
| **Ubuntu + 宝塔面板** | 服务器 / 需要域名与 HTTPS | `deploy/linux/build.sh` | systemd（`guanlan.service`）或宝塔「进程守护」 | `/www/wwwroot/guanlan.1class.top/data` | [`deploy/baota/README.md`](baota/README.md) |

> 两种方式运行的是同一份后端代码、同一套 `/api` 契约；接口文档见 [`docs/api-integration.md`](../docs/api-integration.md)，模块与数据流见 [`docs/backend-architecture.md`](../docs/backend-architecture.md)。

## 2. 运行前提

- **CMake ≥ 3.21 + Ninja**（仓库使用 `CMakePresets.json` 的 `release` 预设，生成目录为 `server/build/<系统名>`，产物在 `bin/`）。
- **编译器**：Windows 用 Visual Studio 2022 的 MSVC（含 Windows SDK）；Ubuntu 用 `build-essential`（g++ ≥ 12）。
- **vcpkg**：设置 `VCPKG_ROOT` 指向已 bootstrap 的 vcpkg；工程以 manifest 模式（`server/vcpkg.json`）自动安装 `spdlog`、`nlohmann-json`、`cpp-httplib[openssl]`。
- **网络**：需要访问公开热榜上游（默认 `https://news.orz.ai`）；无外网时服务仍可启动，接口返回空数组，前端显示空态。
- **端口**：默认 `8080`（`serverPort`），被占用时改配置或换端口。

## 3. 部署产物结构

```text
dist/                       # Windows 打包目录；Linux 对应 /www/wwwroot/guanlan.1class.top/
├─ News-Analyzer-server.exe # Linux 下为无后缀的 News-Analyzer-server
├─ *.dll                    # Windows 动态链接时的运行库（随打包脚本复制）
├─ frontend/                # 静态前端（index.html 所在目录）
├─ data/                    # 数据目录（可用环境变量指向别处）
│  ├─ config.json           # 运行配置
│  ├─ hotnews.json          # 热榜快照 + 历史（趋势与关键词的数据源）
│  ├─ events.json           # 事件库（别名、平台、排名历史）
│  ├─ duplicates.log        # 相似度 0.60~0.90 的待人工确认记录
│  ├─ corpus/<eventId>/<platform>.jsonl  # 评论语料，一行一条，只追加
│  ├─ uploads/<jobId>.csv   # 上传的原始 CSV
│  └─ logs/log.txt          # 运行日志
└─ 启动.bat / 停止.bat      # 仅 Windows 打包时生成
```

## 4. 数据目录（重要）

数据目录按以下优先级确定（目录不存在时服务会自动创建）：

1. 环境变量 `NEWS_ANALYZER_DATA_DIR`（新名字，优先推荐）；
2. 环境变量 `PLUGFOUNDRY_DATA_DIR`（旧名字，兼容保留）；
3. 都未设置时：Windows 为 `%LOCALAPPDATA%\PlugFoundry`，Linux 为 `$HOME/.PlugFoundry`。

部署脚本目前仍写旧名字（兼容可用）：

- Windows 打包生成的 `启动.bat` 中固定有 `set "PLUGFOUNDRY_DATA_DIR=%~dp0data"`；
- 宝塔部署在守护进程 / `guanlan.service` 中设置 `PLUGFOUNDRY_DATA_DIR=/www/wwwroot/guanlan.1class.top/data`。

> 新部署建议改用 `NEWS_ANALYZER_DATA_DIR`：两个变量同时存在时以新名字为准；启动日志的 `Data path:` 行会打印最终生效目录。

数据目录可整体备份/迁移：换机器时复制 `data/` + 可执行文件 + `frontend/` 即可。

## 5. 配置文件

`data/config.json` 采用「版本 + 配置项数组」结构，缺失的键在内存中按内置默认值补齐：

```json
{
  "version": "0.1.0",
  "configItems": [
    { "name": "serverPort", "value": "8080" },
    { "name": "frontendPath", "value": "frontend" }
  ]
}
```

| 配置项 | 默认值 | 说明 |
| --- | --- | --- |
| `serverPort` | `8080` | HTTP 监听端口；非法值回退 8080 |
| `frontendPath` | `frontend` | 前端目录，相对 exe 或工作目录解析，也可写绝对路径 |
| `hotNewsBaseUrl` | `https://news.orz.ai` | 热榜上游地址 |
| `hotNewsPath` | `/api/v1/dailynews/` | 热榜接口路径，请求时追加 `?platform=<平台码>` |
| `hotNewsPlatforms` | `weibo,zhihu,douyin,bilibili,baidu,cctv` | 逗号分隔的平台码；未知码会被忽略 |
| `hotNewsTimeoutSec` | `15` | 上游读超时（连接超时固定 5 秒） |
| `hotNewsCacheMinutes` | `30` | 后台自动刷新间隔（分钟），同时也是快照 TTL |
| `hotNewsManualCooldownSec` | `60` | 手动刷新的冷却秒数 |
| `hotNewsHistoryDays` | `30` | 快照历史保留天数（趋势 / 关键词按它聚合） |
| `hotNewsCacheFile` | `hotnews.json` | 快照文件名（位于数据目录） |
| `hotNewsVerifySSL` | `false` | 是否校验上游 TLS 证书；Windows 本地默认关闭，Ubuntu 建议改为 `true` |
| `hotNewsUserAgent` | `News-Analyzer/0.1` | 请求上游时的 User-Agent |

> `config.json` 里还可出现 AI 相关键（`AIBaseUrl` / `AIModel` / `AIKeyEnv` / `AIComment*` / `AIReport*` 等），当前版本已用于事件 AI 研判、评论全量模型分析与 AI 舆情简报；默认值见 [`docs/api-integration.md`](../docs/api-integration.md) §14.5。`AIKeyEnv` 只是环境变量名，真实 key 只放运行环境变量（如 systemd `Environment=` / `EnvironmentFile=`）。

修改配置后需重启进程生效；`config.json` 缺失时服务按内置默认值运行（当前**不会**自动写回该文件，可参考 `deploy/windows/deploy.ps1` 的生成方式手工创建）。

## 6. 启动与验证

**Windows**：双击 `dist\启动.bat`（会自动打开浏览器）；停止用 `dist\停止.bat`。

**Linux**：`cd /www/wwwroot/guanlan.1class.top && ./News-Analyzer-server`，或用 `deploy/baota/guanlan.service`。

启动日志会打印版本号、数据目录、前端目录与监听地址，例如：

```text
Server version: ...
Data path: ...
前端目录: ...
Listening on http://0.0.0.0:8080
```

验证接口（同域部署时前端直接访问 `http://127.0.0.1:8080`）：

```bash
curl -s "http://127.0.0.1:8080/api/overview?range=24h"
curl -s "http://127.0.0.1:8080/api/events"
curl -s "http://127.0.0.1:8080/api/hotnews"
```

## 7. 运维

- **手动刷新热榜**：`curl -X POST http://127.0.0.1:8080/api/hotnews/refresh`；返回 `202` 表示已受理，`409` 表示已有刷新在进行，`429` 表示冷却中（响应带 `retryAfter` 秒）。
- **查看刷新状态**：`GET /api/hotnews` 返回 `updatedAt` / `refreshing` / `cooldown` 与各平台 `count`、`fetchedAt`、`latencyMs`、`error`。
- **日志**：`data/logs/log.txt`（同时输出到控制台）。
- **备份**：停进程后复制整个 `data/`；`events.json`、`hotnews.json` 与 `corpus/` 是核心数据。
- **更新**：替换可执行文件（Windows 还需同步 DLL）后重启，`data/` 保留不动。

## 8. 常见排查

| 现象 | 可能原因 | 处理 |
| --- | --- | --- |
| 启动即退出 / 日志报「监听失败」 | 端口被占用 | 换 `serverPort` 或结束占用进程 |
| 页面打开但接口全空 | 上游不可达或 TLS 校验失败 | 查日志 `hotNews[...] 拉取失败`；必要时设 `hotNewsVerifySSL=false` |
| 数据不在 `data/` | 启动脚本里的环境变量未生效，或被另一个变量覆盖 | 检查 `NEWS_ANALYZER_DATA_DIR` / `PLUGFOUNDRY_DATA_DIR`，并以日志 `Data path:` 为准 |
| GBK CSV 分析为空 | 系统缺少 iconv | Ubuntu 自带 glibc 的 iconv，无需额外安装；Alpine（musl）需装 `libiconv` |
| 上传返回 400 | 文件为空 / 缺 `eventId` 或为空白 / 落盘失败 | 按接口文档检查表单字段；评论上传已无大小与行数上限 |
| 前端显示「接口异常」 | `/api` 请求失败或返回非 JSON | 用 `curl -i` 检查状态码与 `Content-Type` |

## 9. GitHub Actions 自动构建

[.github/workflows/build.yml](../.github/workflows/build.yml) 在 push 到 `main`、PR、tag `v*` 或手动 `workflow_dispatch` 时并行构建三个平台（Windows x64、Linux x64、Linux arm64；路径过滤：`server/`、`frontend/`、`deploy/`、workflow 文件）：

| 平台 | Runner | 工件（Actions → 该 run → Artifacts） | 内容 |
| --- | --- | --- | --- |
| Windows x64 | `windows-latest` + MSVC + Ninja | `News-Analyzer-windows-x64` | 同 `dist/`：`News-Analyzer-server.exe` + 全部 DLL + `frontend/` + `data/config.json` + `启动.bat` / `停止.bat` |
| Linux x64 | `ubuntu-24.04` + GCC + Ninja | `News-Analyzer-linux-x64`（内含 `News-Analyzer-linux-x64.tar.gz`） | `News-Analyzer-server` + `frontend/` + `deploy/` + `LICENSE` |
| Linux arm64 | `ubuntu-24.04-arm` + GCC + Ninja（`arm64-linux`） | `News-Analyzer-linux-arm64`（内含 `News-Analyzer-linux-arm64.tar.gz`） | `News-Analyzer-server`（aarch64）+ `frontend/` + `deploy/` + `LICENSE` |

- 依赖按 `server/vcpkg.json` manifest 安装，`server/vcpkg-configuration.json` 的 baseline 固定版本；`actions/cache` 缓存 vcpkg 仓库与二进制缓存，首次约 10–30 分钟，之后较快；
- 工件保留 14 天，可在该次 run 的 Artifacts 区下载；
- Windows 包解压后双击 `启动.bat`；Linux 包解压后 `chmod +x News-Analyzer-server`，按 §4 设置数据目录，按 `deploy/baota/README.md` 的 systemd / 宝塔方式运行；
- Linux x64 / arm64 版均在 Ubuntu 24.04（glibc 2.39）上构建，目标机需同版本或更新（arm64 需 aarch64 设备）；分别用 `x64-linux` / `arm64-linux` triplet 静态链接，不依赖 vcpkg 的 .so；
- 手动触发：仓库 **Actions → Build Server → Run workflow**。

## 10. 相关文档

- 接口契约：[`docs/api-integration.md`](../docs/api-integration.md)
- 后端架构与数据流：[`docs/backend-architecture.md`](../docs/backend-architecture.md)
- Windows 一键部署：[`deploy/windows/README.md`](windows/README.md)
- Ubuntu + 宝塔：[`deploy/baota/README.md`](baota/README.md)


## 第16周新增：AI 配置与部署注意事项

1. **AI key 只放 systemd 环境变量**：默认 `AIKeyEnv=OPENCODE_API_KEY`，值从该环境变量读取（不写 config.json、不进仓库）。推荐 `systemctl edit guanlan` 写 `[Service]` `Environment=OPENCODE_API_KEY=你的key`，然后 `systemctl daemon-reload && systemctl restart guanlan`；或用 `EnvironmentFile=` 指向仅 root 可读的 env 文件。
2. 默认模型：`AIBaseUrl=https://opencode.ai/inference/go/openai/v1`，`AIModel=deepseek-v4.1-flash`。opencode go 的控制台 Settings › Privacy 里需要给 DeepSeek V4.1 Flash 开 **Global** 区域（否则可能被隐私设置拦住）。
3. 服务器需能访问 `https://opencode.ai`；`AIVerifySSL` 默认 true，Ubuntu 请保证装有 `ca-certificates`（若本机测试证书失败可临时在 config.json 设 false 排查）。
4. 新数据文件：`data/ai/eventInsights.json`（事件 AI 缓存）、`data/reports.json`（简报归档）。升级代码时保留它们；手动删掉 eventInsights.json 会重新生成（要花模型调用）。
5. 新接口：`GET /api/ai/status`（事件 AI 进度，前端进度条）、`POST /api/reports/generate`、`GET /api/reports` 现在返回真实归档。启动后先 `curl http://127.0.0.1:8080/api/ai/status` 确认 `enabled=true`。
6. 调度：热榜现在每小时整点 +1 秒刷新一次（启动时缓存过期/为空会立即首刷），手动刷新冷却 60 秒不变；history 同小时只留一条（手动刷新覆盖当小时点）。
7. 评论分析默认走 4M 评论模型全量分析（`AICommentBatch=0`、单次超时 600 秒、总预算 3600 秒），可能等数分钟；前端轮询上限已放宽到 60 分钟并展示流式估算。以上为第16周历史说明的当前更正，最新口径见 [`docs/api-integration.md`](../docs/api-integration.md) §14。
