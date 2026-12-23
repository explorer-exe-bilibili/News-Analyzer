# 宝塔面板部署（Ubuntu 26.04）

后端是单个 C++ 可执行文件，前端是静态文件。推荐结构：

```text
/www/wwwroot/guanlan.1class.top/
├─ News-Analyzer-server        # 后端二进制
├─ frontend/                   # 前端静态文件（index.html 所在目录）
└─ data/                       # 运行数据（配置、缓存、语料、日志）
   ├─ config.json
   ├─ hotnews.json
   ├─ events.json
   ├─ corpus/
   ├─ uploads/
   └─ logs/log.txt
```

## 1. 构建

```bash
sudo apt update
sudo apt install -y build-essential cmake ninja-build git curl zip unzip tar pkg-config

git clone https://github.com/microsoft/vcpkg.git ~/vcpkg
~/vcpkg/bootstrap-vcpkg.sh
export VCPKG_ROOT=~/vcpkg

cd /path/to/News-Analyzer
bash deploy/linux/build.sh
```

产物：`server/build/Linux/bin/News-Analyzer-server`（首次构建要编译 OpenSSL 等依赖，约 10~30 分钟）。

## 2. 上传

```bash
mkdir -p /www/wwwroot/guanlan.1class.top/data
cp server/build/Linux/bin/News-Analyzer-server /www/wwwroot/guanlan.1class.top/
cp -r frontend /www/wwwroot/guanlan.1class.top/
chmod +x /www/wwwroot/guanlan.1class.top/News-Analyzer-server
chown -R www:www /www/wwwroot/guanlan.1class.top
```

## 3. 配置

写入 `/www/wwwroot/guanlan.1class.top/data/config.json`（端口、前端目录、热榜参数）：

```json
{
  "version": "0.1.0",
  "configItems": [
    { "name": "serverPort", "value": "8080" },
    { "name": "frontendPath", "value": "frontend" },
    { "name": "hotNewsPlatforms", "value": "weibo,zhihu,douyin,bilibili,baidu,cctv" },
    { "name": "hotNewsCacheMinutes", "value": "30" },
    { "name": "hotNewsManualCooldownSec", "value": "60" },
    { "name": "hotNewsVerifySSL", "value": "true" }
  ]
}
```

> Ubuntu 的系统 CA 完整，建议保持 `hotNewsVerifySSL: true`；Windows 本地测试时可设 `false`。

## 4. 宝塔操作

1. **软件商店** 安装 Nginx。
2. **网站 → 添加站点**：域名填你的域名，根目录填 `/www/wwwroot/guanlan.1class.top/frontend`，PHP 选「纯静态」。
3. **网站设置 → 反向代理 → 添加反向代理**：
   - 代理名称：`api`
   - 目标 URL：`http://127.0.0.1:8080`
   - 发送域名：`$host`
   也可以直接用 `nginx-api.conf` 里的片段替换反向代理配置。
4. **软件商店 → 进程守护管理器**（Supervisor）添加守护进程：
   - 名称：`guanlan`
   - 启动用户：`www`
   - 运行目录：`/www/wwwroot/guanlan.1class.top`
   - 启动命令：`/www/wwwroot/guanlan.1class.top/News-Analyzer-server`
   - 环境变量：`PLUGFOUNDRY_DATA_DIR=/www/wwwroot/guanlan.1class.top/data`
   或使用 `guanlan.service`（systemd）替代。
5. **网站设置 → SSL**：Let's Encrypt 一键申请，开启强制 HTTPS。
6. **安全**：只放行 80/443；8080 仅本机访问，不要对公网开放。

## 5. 验证

```bash
curl -s http://127.0.0.1:8080/api/overview?range=24h | head -c 300
curl -s http://127.0.0.1:8080/api/events | head -c 300
curl -sI https://你的域名/ | head -3
curl -s -F "eventId=请替换为事件id" -F "file=@comments.csv" https://你的域名/api/analysis/comments
```

## 6. 更新与排查

- 更新：替换二进制 → 守护进程重启；`data/` 目录保留。
- 日志：`/www/wwwroot/guanlan.1class.top/data/logs/log.txt`。
- 首次启动会自动拉取热榜并写入 `data/hotnews.json`；无外网时接口返回空数组，前端显示空态。
- 时间戳按服务器本地时区生成，建议 `sudo timedatectl set-timezone Asia/Shanghai`。
- GBK 编码的 CSV 依赖 glibc iconv，Ubuntu 自带；若换 Alpine（musl）需额外装 libiconv。

