#pragma once

#include<nlohmann/json.hpp>
#include<memory>
#include<mutex>
#include<string>
#include<unordered_map>
#include<vector>

#include "event.h"
#include "core/status.h"

/** @brief ingest() 的结果：这次是新建还是并入了已有事件。 */
enum class ingestResult{
    created,
    updated,
    error,
};

/**
 * @brief 事件身份与生命周期。
 *
 * 热榜每次刷新后把每条标题交给 ingest()，由它决定「新事件还是已有事件」，
 * 并维护别名表、平台集合、排名历史。相似度算法在 matcher:: 里，本类不负责。
 * 线程模型：写入来自后台刷新线程，读取来自请求线程，统一一把锁。
 */
class eventManager{
    eventManager() = default;
    mutable std::mutex mtx;
    std::unordered_map<std::string, std::unique_ptr<event>> eventMap;  // id -> 事件
    std::unordered_map<std::string, std::string> aliasIndex;           // 归一化标题 -> id
    std::string idDate;                                                // 生成 id 用：yyyymmdd
    std::string nextIdLocked();                                        // 调用方必须持锁
    int idSequence = 0;                                                // 当天序号
public:
    ~eventManager() = default;
    static eventManager& getInstance();

    /**
     * @brief 热榜出现一条标题：命中已有事件则更新（updated），否则新建（created）。
     * @param content 热榜正文（可空）；入库前折叠空白并按 UTF-8 字符截断为摘要。
     * @param url 原文链接（可空）；source 上游来源标记（可空）。摘要/链接/来源仅在事件里为空时补。
     * @param[out] eventId 命中的事件 id（新建时为新 id）。
     */
    ingestResult ingest(const std::string& rawTitle, const std::string& platform, int rank,
                        const std::string& time, const std::string& content, const std::string& url,
                        const std::string& source, std::string& eventId);

    /** @brief 事件数组（已 build）；withinDays <= 0 表示全部。排序交给调用方。 */
    nlohmann::json list(int withinDays) const;
    /** @brief 单个事件（已 build）。 */
    ReturnStatus find(const std::string& eventId, nlohmann::json& out) const;

    /** @brief 批量把热榜标题解析成事件 id（走归一化别名索引）；未命中返回空串，与 titles 等长。 */
    std::vector<std::string> resolveTitles(const std::vector<std::string>& titles) const;

    /** @brief 人工合并：别名、平台、排名历史并入 keepId，dropId 删除。 */
    ReturnStatus merge(const std::string& keepId, const std::string& dropId);
    /** @brief 语料批次绑定到事件（用于展示来源）。 */
    ReturnStatus bindCorpus(const std::string& eventId, const std::string& batchId);

    /** @brief 读写 <dataPath>/events.json；启动 load、变更后 save。 */
    bool load();
    bool save() const;
    size_t size() const;
    /** @brief 仅测试用：清空内存，不删文件。 */
    void clear();
};
