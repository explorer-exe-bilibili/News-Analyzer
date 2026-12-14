#include "core/base.h"

#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <string>
#include <system_error>

#ifdef _WIN32
#include <windows.h>
#include <ShlObj_core.h>
#elif defined(__APPLE__)
#include <mach-o/dyld.h>

#include <climits>
#else
#include <unistd.h>
#endif

namespace {

#ifdef _WIN32
/** @brief 用户数据目录名：新品牌（%LOCALAPPDATA%\\PlugFoundry）。 */
constexpr char kDataDirName[] = "PlugFoundry";
#else
/** @brief 用户数据目录名：POSIX 下是隐藏目录（$HOME/.PlugFoundry）。 */
constexpr char kDataDirName[] = ".PlugFoundry";
#endif

/**
 * @brief 读环境变量。
 * @param[in] name 变量名。
 * @return 变量值；未设置或为空串时返回 nullptr（空串视为未设置，与旧行为一致）。
 */
const char* readEnv(const char* name) {
    const char* value = std::getenv(name);
    return (value != nullptr && value[0] != '\0') ? value : nullptr;
}

/**
 * @brief 去掉末尾的路径分隔符；Windows 盘根（"C:\\"）保留分隔符。
 * @param[in] text 路径文本。
 * @return 去掉末尾分隔符后的文本（原地修改的副本）。
 */
std::string stripTrailingSeparators(std::string text) {
    while (text.size() > 1) {
        const char last = text.back();
        if (last != '\\' && last != '/') {
            break;
        }
        if (text.size() == 3 && text[1] == ':') {
            break;  // "C:\\" 这类盘根不再删
        }
        text.pop_back();
    }
    return text;
}

/**
 * @brief 用户目录的父路径：Windows 为 %LOCALAPPDATA%，POSIX 为 $HOME。
 * @return 路径（末尾无分隔符）；取不到时返回空串。
 */
std::string userBaseDirectory() {
#ifdef _WIN32
    char buffer[MAX_PATH] = {};
    // KnownFolder API 失败在精简容器/服务账号里会出现：退回环境变量，至少不丢用户配置。
    if (SUCCEEDED(SHGetFolderPathA(nullptr, CSIDL_LOCAL_APPDATA, nullptr, SHGFP_TYPE_CURRENT,
                                   buffer)) &&
        buffer[0] != '\0') {
        return stripTrailingSeparators(std::string(buffer));
    }
    if (const char* localAppData = readEnv("LOCALAPPDATA")) {
        return stripTrailingSeparators(localAppData);
    }
    return {};
#else
    if (const char* home = readEnv("HOME")) {
        return stripTrailingSeparators(home);
    }
    return {};
#endif
}

/** @brief 默认（新品牌）数据目录；父路径取不到时退回当前目录下的相对路径。 */
std::string defaultDataPath() {
    const std::string base = userBaseDirectory();
    return (base.empty() ? std::string(".") : base) + "/" + kDataDirName;
}

/**
 * @brief 判断路径是否为已存在的目录（不抛异常）。
 * @param[in] path 路径文本。
 * @return true = 是目录。
 */
bool isExistingDirectory(const std::string& path) {
    std::error_code ec;
    return std::filesystem::is_directory(path, ec) && !ec;
}

}  // namespace

namespace core{
    std::string appPath;
    std::string dataPath;

    void getAppPath(){
#ifdef _WIN32
        //用Windows API获取当前程序的路径
        char buffer[MAX_PATH];
        GetModuleFileNameA(NULL, buffer, MAX_PATH);
        std::string path(buffer);
        path = path.substr(0, path.find_last_of("\\/"));
        appPath = path;
#else
        // POSIX 没有统一的"当前可执行文件" API：macOS 走 dyld，Linux 读 /proc/self/exe。
        // 两者都可能失败（无 /proc 的容器、被删除的 exe），失败时 appPath 保持空串，
        // 下面的 .back() 必须先判空 —— 否则空串 back() 是未定义行为（实测 macOS 直接崩）。
        std::string path;
#if defined(__APPLE__)
        // _NSGetExecutablePath 不保证返回绝对路径（可能含 "." / ".." / 符号链接），
        // 用 realpath 归一化；归一化失败就退回 dyld 给的原串，至少不是空。
        char rawPath[PATH_MAX] = {};
        std::uint32_t rawSize = sizeof(rawPath);
        if (_NSGetExecutablePath(rawPath, &rawSize) == 0) {
            char resolvedPath[PATH_MAX] = {};
            if (realpath(rawPath, resolvedPath) != nullptr) {
                path = resolvedPath;
            } else {
                path = rawPath;
            }
        }
#else
        char buffer[1024];
        const ssize_t len = readlink("/proc/self/exe", buffer, sizeof(buffer) - 1);
        if (len != -1) {
            buffer[len] = '\0';  // readlink 不补 NUL 结尾
            path = buffer;
        }
#endif
        if (!path.empty()) {
            appPath = path.substr(0, path.find_last_of("\\/"));
        }
#endif
        if(!appPath.empty() && (appPath.back()=='\\'||appPath.back()=='/')) appPath.pop_back();
    }

    void getDataPath(){
        // 部署脚本/容器用它把数据目录指到可写位置；未设置时才退回默认目录。
        // 新变量优先，PLUGFOUNDRY_DATA_DIR 作为旧名字继续兼容。
        if(const char* overridePath=readEnv("NEWS_ANALYZER_DATA_DIR")){
            dataPath=overridePath;
        }
        else if(const char* legacyPath=readEnv("PLUGFOUNDRY_DATA_DIR")){
            dataPath=legacyPath;
        }
        else{
            dataPath=defaultDataPath();
        }
        std::error_code ec;
        if(!dataPath.empty()){ std::filesystem::create_directories(dataPath,ec); }
        dataPath = stripTrailingSeparators(dataPath);
    }
}
