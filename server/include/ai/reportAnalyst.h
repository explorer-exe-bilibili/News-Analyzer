#pragma once

#include<functional>
#include<nlohmann/json.hpp>
#include<string>

namespace ai{

/**
 * @brief AI 舆情简报：把全量数据包装进 user 消息，要求默认模型返回严格 JSON，并做校验。
 *
 * 口径：
 *   - 流式调用 aiClient::chatStream 并等完整返回；超时/模型上限分别读
 *     AIReportTimeoutSec（默认 300）/ AIReportMaxTokens（默认 12000）；retryOverride=1（最多 2 次尝试）。
 *     通过 onContentProgress 只上报 delta.content（非思考正文）的累计字符数，通过 onReasoningProgress
 *     上报 delta.reasoning_content（或字符串型 reasoning）的累计字符数，供异步 job 展示进度；
 *     流中断重试时两个回调都先收到 0（计数归零重新累计）。
 *   - 仅当 AIReportEnabled=true 且 aiClient 可用时调用模型；任何失败由 reportService 回退模板。
 *   - overview/platforms/hotList 是最新快照；trends 的 24h/7d/30d 才是历史窗口。
 *   - 成功时 source="model"，模板回退时 source="rules"，两者都带 generatedAt。
 */
class reportAnalyst{
    reportAnalyst() = default;
public:
    ~reportAnalyst() = default;
    static reportAnalyst& getInstance();

    /** @brief AIReportEnabled（默认 true）且默认聊天模型可用。 */
    bool enabled() const;

    /**
     * @brief 组装模型输入数据包：meta、overview 指标、三套趋势、六平台分布、keywords top30、
     *        全部当前热榜条目、Top10 全字段事件（含 rankHistory 与 ai）、有语料事件的评论聚合与洞察，
     *        以及顶层 commentCoverage。
     * @param overview overviewBuilder::build(range) 的结果
     * @param events   eventsBuilder::buildTopList(10) 的结果
     * @param keywords keywordsBuilder::build(range) 的结果
     * @note 只读内存快照与本地语料，不访问网络；不持有 reportService 的锁。
     */
    nlohmann::json buildData(const std::string& range,const std::string& reportTitle,const std::string& period,
                             const std::string& generatedAt,const nlohmann::json& overview,
                             const nlohmann::json& events,const nlohmann::json& keywords) const;

    /**
     * @brief 单事件评论聚合（纯函数，便于单测）：sampleCount、平台分布、情感/立场百分比、
     *        labelCoverage{model,rules}、insight、按 likes 降序的前 8 条 representativeComments。
     */
    static nlohmann::json buildCommentData(const nlohmann::json& comments,const nlohmann::json& insight);

    /**
     * @brief 同步调用默认模型生成简报文档。
     * @param data  buildData() 的结果
     * @param[out] out 成功时为规范化后的文档（headline/executiveSummary/sections/keySignals/suggestions/citedEventIds/dataGaps）
     * @param[out] error 失败原因（不含 key、不含模型原文）
     * @param[out] latencyMs 可选：本次模型调用耗时
     * @param onContentProgress 可选：流式正文累计字符数（UTF-8 码点）；重试清空时回调 0。
     * @param onReasoningProgress 可选：流式思考文本累计字符数（UTF-8 码点）；重试清空时回调 0。
     *                            思考文本不混入正文；模型只返回加密 reasoning_details 时不会增长。
     */
    bool analyze(const nlohmann::json& data,nlohmann::json& out,std::string& error,long long* latencyMs=nullptr,
                 const std::function<void(long long)>& onContentProgress=nullptr,
                 const std::function<void(long long)>& onReasoningProgress=nullptr) const;

    /** @brief 系统提示词（严格 JSON schema 与硬约束；纯函数便于单测）。 */
    static std::string systemPrompt();

    /** @brief 从模型文本提取 JSON 并校验/规范化；失败时 error 为安全的原因。纯函数便于单测。 */
    static bool parseAndValidate(const std::string& content,const nlohmann::json& data,
                                 nlohmann::json& out,std::string& error);

    /** @brief 校验已解析的文档对象并规范化（数组字段置空/filter citedEventIds）。纯函数便于单测。 */
    static bool validateDocument(const nlohmann::json& document,const nlohmann::json& data,
                                 nlohmann::json& out,std::string& error);

    /** @brief 成功文档 -> report 新增字段：summary/sections/headline/keySignals/suggestions/citedEventIds/dataGaps/source/model。 */
    static nlohmann::json reportFields(const nlohmann::json& document,const std::string& model);
};

}
