#pragma once

#include<functional>
#include<nlohmann/json.hpp>
#include<string>

namespace ai{

/**
 * @brief 评论语料的模型批量分析（情感 / 立场 / 观点摘要 / 关键词）。
 *
 * 默认一次 analyze() 把全部评论一次送模型（不抽样、不按条数分批，不逐条调用）：评论按
 * "[编号] 文本" 的紧凑格式发送，要求流式返回 JSON（summary 必须是第一个字段，便于边收边抽）：
 *   {"summary":"整体观点摘要（150~250字）","keywords":["...","..."],
 *    "keyFindings":["...","..."],
 *    "labels":[{"index":0,"sentiment":"positive|neutral|negative","score":-1.0,
 *               "stance":"support|neutral|question"}]}
 * 调用方把 labels 的 score/stance 覆盖到每条评论，并记录 source="model"；
 * 未启用 AI / 超时 / JSON 非法时返回 ok=false，调用方保持规则版结果并把 source 标为 "rules"。
 *
 * 配置项：AICommentEnabled（默认 true，需 aiClient 已启用才生效）
 *         AICommentModel（默认 subq-savant-1.4-free；空 = 回退 AIModel）
 *         AICommentReasoningEffort（默认 low；仅 subq 系列评论模型携带，空 = 不带）
 *         AICommentBatch（默认 0 = 全部评论一次送；正数 = 按该条数分批，兼容旧配置）
 *         AICommentTimeoutSec（默认 600，单次请求超时秒数）
 *         AICommentBudgetSec（默认 3600，整次分析总预算秒数）
 *         AICommentMaxTokens（默认 120000，单次回复上限；4K 会截断 labels）
 * 每次模型返回后打印 usage（prompt/completion/reasoning_tokens）并在 analyze 结束时打印合计，供校准思考估算。
 */
struct commentAnalysis{
    bool ok = false;
    std::string error;          // 失败原因（仅日志，不展示给用户）
    std::string source;         // "model" / "rules"
    std::string model;          // 实际使用的评论模型名（调用方持久化用）
    nlohmann::json labels = nlohmann::json::array();    // 与输入等长：{index,sentiment,score,stance}
    // {summary,keywords[],keyFindings[],positive,neutral,negative,source}；
    // positive/neutral/negative 为按已标注评论统计的整数百分比（合计 100）。
    nlohmann::json insight = nlohmann::json::object();
};

class commentAnalyst{
    commentAnalyst() = default;
public:
    using deltaCallback=std::function<void(const std::string&)>;
    ~commentAnalyst() = default;
    static commentAnalyst& getInstance();

    /** @brief 是否走模型（AICommentEnabled && aiClient::enabled()）。 */
    bool enabled() const;

    /**
     * @brief 批量分析 comments（每条至少有 text，可带 index 字段）；不修改入参。
     * @param onDelta 可选：模型流式吐出「观点摘要」文本时，每次收到增量调用一次；
     *                调用方把它追加到 analysisJob 的 streamText，A9 轮询原样返回给前端显示。
     *                为 nullptr 时用普通非流式请求。
     * @param onReset 可选：流式中断要重试、需清空已显示文本时调用。
     * @param onContentProgress 可选：只统计 chatStream 的 delta.content（非思考正文）累计字符数（UTF-8 码点）；
     *                          每次正文增量、以及重试 onReset 回到本次 attempt 前计数时回调。
     */
    commentAnalysis analyze(const nlohmann::json& comments,const deltaCallback& onDelta=nullptr,
                            const std::function<void()>& onReset=nullptr,
                            const std::function<void(long long)>& onContentProgress=nullptr)const;
};

}
