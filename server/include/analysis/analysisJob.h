#pragma once

#include<nlohmann/json.hpp>
#include<string>

/** @brief 状态机：queued -> parsing -> analyzing -> done，任一阶段失败转 failed。 */
enum class jobStatus{
    queued,
    parsing,
    analyzing,
    done,
    failed,
};

/**
 * @brief 一次「上传 CSV -> 分析」任务。
 *
 * 只存状态与统计，不存评论正文（正文在 corpusStore）。
 * build() 输出契约 A9 的字段：status/progress/stage/sampleCount/message，
 * 以及流式进度统计 streamChars（已收非思考正文字符数）/ streamTokens（约 round(streamChars/3)）
 * / streamThinkingTokens（思考阶段按已耗时估算的 tokens，初始 0，由 analysisManager 的 ticker 更新）。
 */
class analysisJob{
    std::string id;          // job_20261214_001
    std::string eventId;
    std::string batchId;     // 写入每条评论的 batchId
    std::string fileName;
    std::string stage;       // 展示文本：解析 CSV / 情感识别 / 生成评论洞察
    std::string message;     // failed 时的原因
    jobStatus status = jobStatus::queued;
    int progress = 0;
    int rowCount = 0;
    int sampleCount = 0;     // done 时的有效条数
    std::string createdAt;
    std::string finishedAt;
    std::string streamText;                              // 评论 AI：流式「观点摘要」当前文本（A9 的 streamText）
    long long streamChars = 0;                           // 评论 AI：已收非思考正文字符数（仅 delta.content，跨批累加）
    long long streamThinkingTokens = 0;                  // 评论 AI：思考阶段估算 tokens（随耗时增长，实际值见 usage 日志）
    nlohmann::json insight;                              // 评论洞察：{summary,keywords[],keyFindings[],positive,neutral,negative,source}
public:
    analysisJob() = default;
    ~analysisJob() = default;

    nlohmann::json build() const;
    static const char* statusText(jobStatus value);

    const std::string& getId() const;
    const std::string& getEventId() const;
    const std::string& getBatchId() const;
    /** @brief 流式观点摘要：AI 回调里全量替换当前文本；空串表示清空。 */
    void setStreamText(const std::string& text);
    void clearStreamText();
    /** @brief 更新流式正文字符数（streamTokens 在 build() 中按 round(streamChars/3) 估算）。 */
    void setStreamChars(long long chars);
    long long getStreamChars() const;
    /** @brief 更新思考阶段的估算 tokens（streamThinkingTokens 原样输出到 A9）。 */
    void setStreamThinkingTokens(long long tokens);
    long long getStreamThinkingTokens() const;
    /** @brief 写入评论洞察结果（模型版或规则降级版）。 */
    void setInsight(const nlohmann::json& value);
    jobStatus getStatus() const;
    int getProgress() const;
    int getRowCount() const;
    void setRowCount(int count);

    void init(const std::string& jobId, const std::string& targetEventId,
              const std::string& corpusBatchId, const std::string& sourceFileName);
    void advance(jobStatus next, int nextProgress, const std::string& nextStage);
    void finish(int validSamples);
    void fail(const std::string& reason);
};
