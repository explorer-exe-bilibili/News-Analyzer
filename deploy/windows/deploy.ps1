<#
  观澜后端 · Windows 一键部署
  用法：双击“一键部署.bat”，或：
        powershell -ExecutionPolicy Bypass -File deploy\windows\deploy.ps1
  参数：
        -Port 8080        监听端口
        -Target .\dist    输出目录
        -NoBuild          跳过构建，直接打包现有产物
        -NoStart          打包后不启动
#>
param(
    [int]$Port = 8080,
    [string]$Target = "",
    [switch]$NoBuild,
    [switch]$NoStart
)

$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Resolve-Path (Join-Path $scriptDir "..\..")
$serverDir = Join-Path $root "server"
$buildBin = Join-Path $serverDir "build\Windows\bin"
$exe = Join-Path $buildBin "News-Analyzer-server.exe"
$frontend = Join-Path $root "frontend"
if (-not $Target) { $Target = Join-Path $root "dist" }
$target = [System.IO.Path]::GetFullPath($Target)

Write-Host "== 观澜 Windows 部署 ==" -ForegroundColor Cyan
Write-Host "仓库: $root"
Write-Host "输出: $target"

if (-not $NoBuild) {
    Write-Host ""
    Write-Host "[1/4] 构建 Release ..." -ForegroundColor Yellow
    & (Join-Path $scriptDir "build.bat")
    if ($LASTEXITCODE -ne 0) { throw "构建失败（exit $LASTEXITCODE）" }
} else {
    Write-Host ""
    Write-Host "[1/4] 跳过构建" -ForegroundColor DarkGray
}

if (-not (Test-Path $exe)) { throw "找不到可执行文件：$exe，请先构建或去掉 -NoBuild" }
if (-not (Test-Path (Join-Path $frontend "index.html"))) { throw "找不到前端目录：$frontend" }

Write-Host ""
Write-Host "[2/4] 打包到 $target ..." -ForegroundColor Yellow
if (Test-Path $target) { Remove-Item $target -Recurse -Force }
New-Item -ItemType Directory -Path $target | Out-Null
New-Item -ItemType Directory -Path (Join-Path $target "data") | Out-Null

Copy-Item $exe $target
Get-ChildItem $buildBin -Filter *.dll | ForEach-Object {
    if ($_.Name -notlike "*.pdb") { Copy-Item $_.FullName $target }
}
Copy-Item $frontend (Join-Path $target "frontend") -Recurse
Write-Host "  已复制 exe / DLL / frontend"

Write-Host ""
Write-Host "[3/4] 生成配置与启动脚本 ..." -ForegroundColor Yellow
$config = [ordered]@{
    version     = "0.1.0"
    fullVersion = "0.1.0"
    appName     = "News-Analyzer"
    configItems = @(
        @{ name = "serverPort";               value = "$Port" },
        @{ name = "frontendPath";             value = "frontend" },
        @{ name = "hotNewsBaseUrl";           value = "https://news.orz.ai" },
        @{ name = "hotNewsPlatforms";         value = "weibo,zhihu,douyin,bilibili,baidu,cctv" },
        @{ name = "hotNewsCacheMinutes";      value = "30" },
        @{ name = "hotNewsManualCooldownSec"; value = "60" },
        @{ name = "hotNewsVerifySSL";         value = "false" }
    )
}
$configJson = $config | ConvertTo-Json -Depth 5
$configPath = Join-Path $target "data\config.json"
[System.IO.File]::WriteAllText($configPath, $configJson, (New-Object System.Text.UTF8Encoding($false)))
Write-Host "  已写入 data\config.json"

$startBat = @"
@echo off
cd /d "%~dp0"
set "PLUGFOUNDRY_DATA_DIR=%~dp0data"
start "" "http://127.0.0.1:$Port"
"%~dp0News-Analyzer-server.exe"
"@
[System.IO.File]::WriteAllText((Join-Path $target "启动.bat"), $startBat, [System.Text.Encoding]::Default)

$stopBat = @"
@echo off
taskkill /IM News-Analyzer-server.exe /F >nul 2>&1
echo Server stopped.
"@
[System.IO.File]::WriteAllText((Join-Path $target "停止.bat"), $stopBat, [System.Text.Encoding]::Default)
Write-Host "  已生成 启动.bat / 停止.bat"

Write-Host ""
Write-Host "[4/4] 启动 ..." -ForegroundColor Yellow
if ($NoStart) {
    Write-Host "  已跳过启动（-NoStart），双击 $target\启动.bat 即可运行" -ForegroundColor DarkGray
} else {
    Start-Process -FilePath (Join-Path $target "启动.bat") -WorkingDirectory $target
    Start-Sleep -Seconds 2
    Write-Host "  已在 http://127.0.0.1:$Port 启动" -ForegroundColor Green
}

Write-Host ""
Write-Host "完成：$target" -ForegroundColor Cyan
