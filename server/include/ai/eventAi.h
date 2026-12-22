#pragma once

#include<nlohmann/json.hpp>
#include<atomic>
#include<condition_variable>
#include<deque>
#include<mutex>
#include<string>
#include<vector>
#include<thread>
#include<unordered_map>
#include<unordered_set>

namespace ai{

/**
 * @brief 事件 AI 研判服务：后台给「排名靠前的事件」生成 ai 字段并持久化，GET 只读缓存。
 *
 * 配置项：
 *   AIEventTopN    候选=当前快照各平台前10事件（最多60），再取前 N 个生成研判；默认 60；-1 = 全部候选；0 = 关闭
 *
 * 存储：<dataPath>/ai/eventInsights.json
 *   { "model": "deepseek-v4.1-flash", "items": { "<eventId>": {
 *       "headline": "...", "summary": "...", "insights": ["..."], "suggestions": ["..."],
 *       "confidence": 86, "responseWindow": "24 小时",
 *       "source": "model", "generatedAt": "2026-12-19 10:00:00" } } }
 *   items 中对象即契约 §4.3.1 的 ai 对象；source/generatedAt 为扩展字段（source: model / rules）。
 *   有缓存就复用（不重复调用、不重复花钱）；失败的事件下一轮 schedule 再试。
 *
 * 调度：main 的 refreshHook（事件同步完成）之后调 schedule()；后台单线程串行调用 aiClient；
 *   HTTP 请求（eventsBuilder 拼装事件时）只读 get()，不触发模型调用，不阻塞。
 */
class eventAiService{
    eventAiService() = default;
public:
    ~eventAiService() = default;
    static eventAiService& getInstance();

    /** @brief 读配置、加载 eventInsights.json（文件不存在则空）；main 启动时调用。 */
    void init();

    /** @brief 启动 / 停止后台线程（进程退出前 stop）。 */
    void start();
    void stop();

    /** @brief 重新排队：按 rank 取前 N 个事件（AIEventTopN；-1=全部），把没有缓存且不在队列的入队。 */
    void schedule();

    /** @brief 事件详情 / 列表拼装时调用：有缓存返回 ai 对象，否则返回空 json。 */
    nlohmann::json get(const std::string& eventId)const;

    /** @brief 清空缓存并落盘（换模型 / 重新演示时用；目前不暴露 HTTP）。 */
    void clear();

    /**
     * @brief 供 GET /api/ai/status 的进度条用：
     *   {enabled, model, topN, total, done, failed, running, pending, updatedAt}
     * total = 本轮需要生成的（topN 里可入队的）事件数；done = 已有缓存/已完成；
     * pending = 还在队列等；running = 正在请求；failed = 本轮重试后仍失败。
     */
    nlohmann::json progress()const;
private:
    mutable std::mutex mtx;                             // 保护 items / queue
    std::mutex wakeMtx;
    std::condition_variable wakeCv;
    std::vector<std::thread> workers;                   // 数量 = AIEventConcurrency
    int concurrency = 15;
    std::atomic<bool> running{false};
    std::deque<std::string> queue;                      // 等待生成的事件 id
    std::unordered_set<std::string> inQueue;            // 去重
    std::unordered_map<std::string,nlohmann::json> items; // eventId -> ai 对象
    std::vector<std::string> roundIds;                   // 本轮 TopN 候选事件 id
    std::string lastUpdated;
    std::atomic<int> runningCount{0};                    // 正在请求的事件数
    std::string modelName;
    bool loaded = false;
    void process();
    void save();
    bool requestInsight(const std::string& eventId,nlohmann::json& out);
};

}
