#!/usr/bin/env bash
# 在 Ubuntu 上构建 Release（需要 VCPKG_ROOT 指向已 bootstrap 的 vcpkg）
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
if [ -z "${VCPKG_ROOT:-}" ]; then
  echo "[ERROR] 请先设置 VCPKG_ROOT，例如："
  echo "  git clone https://github.com/microsoft/vcpkg.git ~/vcpkg"
  echo "  ~/vcpkg/bootstrap-vcpkg.sh"
  echo "  export VCPKG_ROOT=~/vcpkg"
  exit 1
fi

cd "$ROOT/server"
cmake --preset release
cmake --build build/Linux -j"$(nproc)"

echo "[OK] 产物: $ROOT/server/build/Linux/bin/News-Analyzer-server"

