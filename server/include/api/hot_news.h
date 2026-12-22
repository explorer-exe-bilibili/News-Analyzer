#pragma once

#include<atomic>
#include<condition_variable>
#include<ctime>
#include<functional>
#include<memory>
#include<mutex>
#include<string>
#include<thread>
#include<unordered_map>
#include<vector>

#include "base.h"

namespace httplib{ class Client; }

namespace api{
/**
 * @brief 公开热榜数据源（news.orz.ai）：拉取、缓存、历史快照、后台刷新。
 *
 * 线程模型：后台线程每小时整点强制刷新一次（启动 1 秒后首刷，缓存未过期则跳过）；HTTP 请求只读内存快照，永不阻塞网络。
 * 手动刷新由 POST /api/hotnews/refresh 触发，冷却 hotNewsManualCooldownSec 秒，
 * 冷却期内返回 429 + 剩余秒数，不重复打上游。
 */
class hotNewsApi : public apiBase{
public:
    using RefreshHook=std::function<void()>;
private:
    struct platformMeta{
        std::string fetchedAt;
        std::string error;
        int count = 0;
        int latencyMs = 0;
        int negative = 0;                 // 本轮负面标题数（标题估计）
        json keywords = json::object();   // 本轮词频，供关键词聚合
        std::time_t epoch = 0;
    };

    std::string baseUrl;
    std::string path;
    std::string userAgent;
    std::string cacheFile;
    int timeoutSec = 15;
    int cacheMinutes = 30;
    int cooldownSec = 60;
    int historyDays = 30;
    bool verifySSL = false;
    std::vector<std::string> enabled;             // 配置里启用的平台码

    bool loadCache();
    bool saveCache();
    std::string cachePath() const;

    mutable std::mutex mtx;        // 保护 cache / meta / history / updatedAt
    mutable std::mutex httpMtx;    // httplib::Client 调用串行化
    std::unique_ptr<httplib::Client> client;
    json cache = json::object();                 // 平台码 -> 条目数组
    json history = json::array();                // [{time, total, negative, keywords}]，最多保留 hotNewsHistoryDays 天
    std::unordered_map<std::string, platformMeta> meta;
    std::string updatedAt;
    std::time_t updatedEpoch = 0;
    std::time_t lastAttemptEpoch = 0;            // 手动刷新冷却用

    std::thread worker;
    std::mutex workerMtx;
    std::condition_variable workerCv;
    std::atomic<bool> running{false};
    std::atomic<bool> refreshing{false};
    std::atomic<bool> forceRequested{false};   // 手动刷新请求
    RefreshHook refreshHook;                   // 刷新成功后回调（事件同步）
public:
    ~hotNewsApi();   // 必须定义在 .cpp：unique_ptr<httplib::Client> 需要完整类型
    static hotNewsApi& getInstance();

    /** @brief 读配置、建 HTTPS 客户端、载入磁盘缓存；失败只记日志，服务照常启动。 */
    bool init();

    /** @brief 拉取全部已配置平台；force=true 忽略 TTL。返回至少一个平台成功。 */
    bool refresh(bool force);
    /** @brief 拉取单个平台；失败保留上一次数据。 */
    bool refreshPlatform(const std::string& platform);

    /** @brief 后台刷新线程：启动 1 秒后首刷（缓存未过期跳过），之后每小时整点（+1 秒）强制刷新；手动请求随时插队。 */
    void startWorker();
    void stopWorker();

    /** @brief 平台码 -> 条目数组；未知平台返回空数组。 */
    const json& getData(const std::string& platform)override;
    apiStatus getStatus()override;
    const json& getPlatformHotNews(const std::string& platform)const;
    /** @brief 当前快照各平台前 perPlatform 名的行 [{platform,rank,title}]（持锁拷贝，按平台再按 rank 升序）。 */
    nlohmann::json snapshotTop(int perPlatform=10)const;

    /** @brief 刷新状态：{updatedAt, refreshing, cooldown, platforms:{...}}。 */
    json status()const;
    /** @brief 快照历史 [{time, total, negative, keywords}]，供趋势与关键词聚合。 */
    json getHistory()const;
    std::string getUpdatedAt()const;
    /** @brief 手动刷新剩余冷却秒数；0 = 可以刷新。 */
    int getCooldownRemaining()const;
    bool isRefreshing()const;

    /** @brief 刷新成功后的回调，由 main 注入事件同步逻辑。 */
    void setRefreshHook(RefreshHook hook);

    /** @brief 请求后台尽快刷新一次；冷却中或已在刷新返回 false。 */
    bool requestRefresh();

    /** @brief 支持的平台码。all[] 是默认抓取集合。 */
    struct Platforms{
        constexpr static const char* baidu = "baidu";
        constexpr static const char* weibo = "weibo";
        constexpr static const char* zhihu = "zhihu";
        constexpr static const char* bilibili = "bilibili";
        constexpr static const char* douyin = "douyin";
        constexpr static const char* cctv = "cctv";
        constexpr static const char* all[] = {baidu, weibo, zhihu, bilibili, douyin, cctv};
    };
};
}
