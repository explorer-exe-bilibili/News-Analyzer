#pragma once

#include<nlohmann/json.hpp>
#include<atomic>
#include<condition_variable>
#include<deque>
#include<memory>
#include<mutex>
#include<string>
#include<thread>
#include<unordered_map>

#include "analysisJob.h"
#include "core/status.h"

/**
 * @brief 上传任务的创建、排队与进度查询。
 *
 * 流程：createJob() 立即返回 jobId -> 后台线程解析 CSV -> 清洗 -> 写 corpusStore
 *       -> 标注情感/立场 -> 更新进度。HTTP 层只调 createJob() / getJob()。
 * 评论 AI 分析耗时受 AICommentTimeoutSec / AICommentBudgetSec 约束（默认 600s / 3600s）；
 * 成功后把评论洞察持久化到 <dataPath>/commentInsights.json，详情接口可读。
 */
class analysisManager{
    analysisManager() = default;
    mutable std::mutex mtx;
    std::unordered_map<std::string, std::unique_ptr<analysisJob>> jobs;
    std::deque<std::string> queue;          // 待处理 jobId
    std::mutex queueMtx;
    std::condition_variable queueCv;
    std::thread worker;
    std::atomic<bool> running{false};
    std::string jobDate;
    int jobSequence = 0;
public:
    ~analysisManager() = default;
    static analysisManager& getInstance();

    /** @brief 接收上传字节，立即返回 jobId；解析与标注在后台进行。 */
    ReturnStatus createJob(const std::string& eventId, const std::string& fileName,
                           const std::string& bytes, std::string& jobId);

    /** @brief 契约 A9 的响应；不存在返回 notFound。 */
    ReturnStatus getJob(const std::string& jobId, nlohmann::json& out) const;

    /** @brief 某事件最近一次持久化的评论洞察（<dataPath>/commentInsights.json）；不存在返回空对象。 */
    nlohmann::json getCommentInsight(const std::string& eventId) const;

    /** @brief 启动/停止后台线程（进程退出前 stop）。 */
    void start();
    void stop();

    /** @brief 只保留最近 keep 个已结束任务。 */
    void prune(int keep);

private:
    analysisManager(const analysisManager&) = delete;
    analysisManager& operator=(const analysisManager&) = delete;
    void process(const std::string& jobId);
    std::string uploadPath(const std::string& jobId) const;
    /** @brief 更新某事件评论洞察并原子写回 commentInsights.json。 */
    void persistCommentInsight(const std::string& eventId,const nlohmann::json& item);
    /** @brief 首次访问时从 commentInsights.json 载入（调用方必须持 mtx）。 */
    void ensureCommentInsightsLoadedLocked() const;
    mutable nlohmann::json commentInsights=nlohmann::json::object();   // {updatedAt,items:{eventId:{...}}}
    mutable bool commentInsightsLoaded=false;
};
