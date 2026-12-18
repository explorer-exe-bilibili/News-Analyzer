#pragma once

#include<functional>
#include<nlohmann/json.hpp>
#include<string>

namespace ai{

/**
 * @brief 评论语料的模型批量分析（情感 / 立场 / 观点摘要 / 关键词）。
 *
 * 一次 analyze() 只发 1 次模型请求（批处理，不逐条调用）：把评论按 "[编号] 文本" 的紧凑格式发送，
 * 要求模型返回 JSON：
 *   {"labels":[{"index":0,"sentiment":"positive|neutral|negative","score":-1.0,
 *               "stance":"support|neutral|question"}],
 *    "summary":"整体观点摘要（<=120字）","keywords":["...","..."],
 *    "positive":33,"neutral":67,"negative":0}
 * 调用方把 labels 的 score/stance 覆盖到每条评论，并记录 source="model"；
 * 未启用 AI / 超时 / JSON 非法时返回 ok=false，调用方保持规则版结果并把 source 标为 "rules"。
 *
 * 配置项：AICommentEnabled（默认 true，需 aiClient 已启用才生效）
 *         AICommentBatch（默认 60，单次请求最多带多少条评论，超出按批拆分）
 */
struct commentAnalysis{
    bool ok = false;
    std::string error;          // 失败原因（仅日志，不展示给用户）
    std::string source;         // "model" / "rules"
    nlohmann::json labels = nlohmann::json::array();    // 与输入等长：{index,sentiment,score,stance}
    nlohmann::json insight = nlohmann::json::object();   // {summary,keywords[],positive,neutral,negative}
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
     */
    commentAnalysis analyze(const nlohmann::json& comments,const deltaCallback& onDelta=nullptr,
                            const std::function<void()>& onReset=nullptr)const;
};

}
