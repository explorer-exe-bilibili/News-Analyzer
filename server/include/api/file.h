#pragma once

#include<nlohmann/json.hpp>
#include<map>
#include<mutex>
#include<string>
#include<vector>

#include "base.h"

namespace api{
/**
 * @brief 本地导入数据源：评论语料与数据集清单。
 *
 * 存储布局：<dataPath>/corpus/<eventId>/<platform>.jsonl，一行一条评论，只追加不重写。
 * 读：getData() 只返回轻量索引，正文用 loadComments() 按事件加载并缓存；
 * 写：append / removeBatch / clear，所有写入串行化。
 * 标题不在这里（归 eventManager），本类只回答“有哪些数据集、各多少条”。
 */
class fileApi : public apiBase{
    std::string root;                                        // <dataPath>/corpus
    bool rebuildIndexLocked();                               // 调用方必须持锁
    bool ready = false;
    mutable std::mutex mtx;
    nlohmann::json datasetIndex = nlohmann::json::object();  // eventId -> {batches[], count, platforms[]}
    nlohmann::json commentIndex = nlohmann::json::object();  // eventId -> {platform: count}
    mutable std::map<std::string, nlohmann::json> cache;     // eventId -> 已加载的评论
public:
    ~fileApi() = default;

    /** @brief 设置根目录（<dataPath>/corpus），扫描并重建索引；启动时调用。 */
    bool init(const std::string& dataPath);

    const nlohmann::json& getData(const std::string& item)override;
    apiStatus getStatus()override;

    /** @brief 追加一批评论到 eventId/platform；每条自动补 batchId，返回写入条数。 */
    int append(const std::string& eventId, const std::string& platform,
               const std::string& batchId, const std::vector<nlohmann::json>& rows);

    /** @brief 读取评论正文：platform 为空 = 合并该事件全部平台。 */
    nlohmann::json loadComments(const std::string& eventId,
                                const std::string& platform = std::string());

    /** @brief 该事件各平台条数：{weibo:32, zhihu:18}。 */
    nlohmann::json stats(const std::string& eventId) const;

    /** @brief 批次统计：{batchId:{count, platforms:{...}}}，供“撤销某次上传”。 */
    nlohmann::json batchStats(const std::string& eventId) const;

    /** @brief 删除某个批次写入的评论，返回删除条数。 */
    int removeBatch(const std::string& eventId, const std::string& batchId);

    /** @brief 该事件出现过的平台。 */
    std::vector<std::string> platforms(const std::string& eventId) const;

    /** @brief 清空某事件全部语料。 */
    bool clear(const std::string& eventId);

    /** @brief getData() 的合法 key。 */
    struct Items{
        constexpr static const char* datasets = "datasets";
        constexpr static const char* comments = "comments";
    };
};
}
