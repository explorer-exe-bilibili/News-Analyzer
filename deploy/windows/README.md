# Windows 一键部署（观澜后端）

本目录下的脚本把「构建 → 打包 → 生成配置与启停脚本 → 启动」串成一条命令，适合课程演示与答辩现场使用。

| 文件 | 作用 |
| --- | --- |
| `一键部署.bat` | 双击入口，转调 `deploy.ps1` |
| `deploy.ps1` | 一键部署主脚本（参数解析、打包、生成配置与启停脚本） |
| `build.bat` | 仅构建：定位 VS 环境后执行 `cmake --preset release` 与 Release 编译 |

## 1. 前置要求

- Windows 10 / 11 x64；
- **Visual Studio 2022**：安装「使用 C++ 的桌面开发」工作负载（MSVC、Windows SDK、CMake 工具可选）；
- **CMake ≥ 3.21** 与 **Ninja**（`CMakePresets.json` 使用 Ninja 生成器）；
- **vcpkg** 已 bootstrap，且设置了环境变量 `VCPKG_ROOT`（例如 `D:\tools\vcpkg`）；
- 端口 `8080` 空闲（可用 `-Port` 换端口）；
- 能访问热榜上游 `https://news.orz.ai`（离线时页面显示空态，不影响启动）。

第一次构建会由 vcpkg 拉取并编译 `spdlog`、`nlohmann-json`、`cpp-httplib[openssl]`（含 OpenSSL / brotli），耗时较长属于正常。

## 2. 一键部署

在资源管理器中双击：

```text
deploy\windows\一键部署.bat
```

或在 PowerShell / cmd 中执行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File deploy\windows\deploy.ps1
```

### 参数

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `-Port` | `8080` | 监听端口，写入 `data\config.json` 的 `serverPort` |
| `-Target` | 仓库根目录 `dist\` | 输出目录；脚本会先清空再重建 |
| `-NoBuild` | 关闭 | 跳过构建，直接用 `server\build\Windows\bin` 里已有的产物打包 |
| `-NoStart` | 关闭 | 打包完成后不自动启动 |

示例：换端口、输出到桌面、打包后不启动：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File deploy\windows\deploy.ps1 -Port 9090 -Target "$env:USERPROFILE\Desktop\guanlan-dist" -NoStart
```

> `一键部署.bat` 会把所有参数原样透传给 `deploy.ps1`，所以也可以 `一键部署.bat -Port 9090 -NoStart`。

## 3. 脚本做了什么

`deploy.ps1` 固定四步：

1. **构建**：调用 `build.bat`。后者用 `vswhere` 定位最新的 VS 安装目录，`vcvars64.bat` 初始化编译环境，然后执行 `cmake --preset release` 与 `cmake --build build\Windows --config Release`；产物在 `server\build\Windows\bin\News-Analyzer-server.exe`。`-NoBuild` 时跳过。
2. **打包**：清空输出目录，创建 `data\`，复制 exe、`bin` 下的 DLL（忽略 `.pdb`）与整个 `frontend\`。
3. **生成配置与启停脚本**：写 `data\config.json`（端口、前端目录、热榜上游、平台集合、缓存与冷却、TLS 校验共 7 项），并生成 `启动.bat` / `停止.bat`。
4. **启动**：`Start-Process` 运行 `启动.bat`（`-NoStart` 时跳过，只提示路径）。

## 4. 打包产物

```text
dist\
├─ News-Analyzer-server.exe
├─ *.dll                 # vcpkg 运行库（OpenSSL、spdlog、fmt、brotli 等）
├─ frontend\             # 静态站点
├─ data\
│  └─ config.json        # 脚本生成的配置
├─ 启动.bat
└─ 停止.bat
```

`dist/` 已在 `.gitignore` 中忽略，不会误提交。

## 5. 启动与停止

- **启动**：双击 `dist\启动.bat`。它会 `cd /d "%~dp0"`、设置 `PLUGFOUNDRY_DATA_DIR=%~dp0data`、打开浏览器 `http://127.0.0.1:<Port>`，再前台运行 exe（关掉窗口即停止）。
- **停止**：双击 `dist\停止.bat`，等价于 `taskkill /IM News-Analyzer-server.exe /F`。
- 也可以手动启动（省去批处理）：

```powershell
$env:PLUGFOUNDRY_DATA_DIR = "D:\src\repo\News-Analyzer\dist\data"
.\dist\News-Analyzer-server.exe
```

> `启动.bat` 写的是旧名字 `PLUGFOUNDRY_DATA_DIR`（兼容保留）；新部署也可以改用 `NEWS_ANALYZER_DATA_DIR`，它优先于旧名字。

> 程序运行期间再次构建会遇到 `LNK1104`（exe 被占用），先执行 `停止.bat` 再构建。

## 6. 配置

`deploy.ps1` 生成的 `data\config.json` 包含以下键（未列出的键启动时按默认值补齐）：

| 键 | 生成值 | 说明 |
| --- | --- | --- |
| `serverPort` | `-Port` 的值（默认 8080） | 监听端口 |
| `frontendPath` | `frontend` | 相对 exe 目录解析 |
| `hotNewsBaseUrl` | `https://news.orz.ai` | 热榜上游 |
| `hotNewsPlatforms` | `weibo,zhihu,douyin,bilibili,baidu,cctv` | 6 个平台 |
| `hotNewsCacheMinutes` | `30` | 自动刷新间隔 |
| `hotNewsManualCooldownSec` | `60` | 手动刷新冷却 |
| `hotNewsVerifySSL` | `false` | Windows 本地默认关闭证书校验 |

改端口有两种方式：重新执行 `deploy.ps1 -Port 9090`，或直接编辑 `data\config.json` 后重启。

## 7. 验证

启动后（首次启动约 1 秒会拉一次热榜）：

```powershell
curl.exe -i "http://127.0.0.1:8080/api/overview?range=24h"
curl.exe -i "http://127.0.0.1:8080/api/events"
curl.exe -i "http://127.0.0.1:8080/api/hotnews"
```

浏览器打开 `http://127.0.0.1:8080`，总览页应显示「公开热榜」而非「接口异常」；上传示例评论 `frontend\docs\comments_sample.csv` 可验证完整分析流程。

## 8. 常见问题

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| `[ERROR] VCPKG_ROOT is not set` | 未设置 vcpkg 环境变量 | 设置 `VCPKG_ROOT` 后重开终端 |
| `vswhere.exe not found` / `Visual Studio C++ toolchain not found` | 未安装 VS C++ 工具 | 安装 VS 2022「使用 C++ 的桌面开发」 |
| `找不到可执行文件 ...` | 使用了 `-NoBuild` 但还没构建过 | 去掉 `-NoBuild`，或先跑 `build.bat` |
| `构建失败（exit 1）` | CMake / vcpkg 依赖问题 | 看 `build.bat` 输出；确认 `cmake --version` 与 `VCPKG_ROOT` |
| `LNK1104` 无法打开 exe | 上次实例仍在运行 | 运行 `停止.bat` 或任务管理器结束进程 |
| 启动日志「监听失败」 | 端口被占用 | 换端口（`-Port`）或释放 8080 |
| 接口全空、日志有 `TLS` / `拉取失败` | 证书或网络问题 | 保持 `hotNewsVerifySSL=false`，或安装 CA 后设为 `true` |
| 页面 404 | `frontend\` 未打进 `dist` | 重新执行部署脚本，确认 `dist\frontend\index.html` 存在 |
| 数据不在 `dist\data` | 启动.bat 的环境变量未生效，或被其他变量覆盖 | 检查 `启动.bat` 是否设置了 `NEWS_ANALYZER_DATA_DIR` / `PLUGFOUNDRY_DATA_DIR`；日志 `Data path:` 会显示实际路径 |

## 9. 与其他部署方式的关系

- 需要域名 / HTTPS / 7×24 运行时，改用 Ubuntu + 宝塔，见 [`deploy/baota/README.md`](../baota/README.md)；
- 两种方式的公共说明（配置项、数据目录、运维接口）见 [`deploy/README.md`](../README.md)；
- 接口契约与字段口径见 [`docs/api-integration.md`](../../docs/api-integration.md)。
