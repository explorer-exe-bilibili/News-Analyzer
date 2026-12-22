#pragma once

#include<nlohmann/json.hpp>
#include<functional>
#include<mutex>
#include<string>
#include<unordered_map>

#include "core/status.h"

namespace builder{

/**
 * @brief 简报生成与归档（契约 §4.6 Report、§5.11 R1）。
 *
 * 存储：<dataPath>/reports.json  { "items": [ report... ] }；进程重启后仍在。
 * GET  /api/reports                   直接返回 list()（Report 数组，新的在前）。
 * POST /api/reports/generate          请求体 { "range": "24h"|"7d"|"30d", "focus": ["..."], "style": "..." }
 *   （focus/style 可省略；range 缺省 24h）。成功 HTTP 202 { "ok": true, "jobId": "rjob_YYYYMMDD_NNN" }；
 *   参数非法 400 { "message": "..." }。生成在后台线程执行，立即返回。
 * GET  /api/reports/jobs/{jobId}      200 { jobId, range, status: queued|analyzing|done|failed, progress: 0..100,
 *   stage, streamChars, streamTokens, streamThinkingChars, streamThinkingTokens, report? (done), message? (failed) }；
 *   不存在 404 { "message": "任务不存在" }。
 *
 * 后台 job 进度：收到任务 0「排队中」→ 取数/构建输入约 8 → 调模型期间 stage「AI 正在生成简报」，
 * streamChars=已收 delta.content 字符数（UTF-8 码点，仅非思考正文），streamTokens=round(streamChars/3)，
 * streamThinkingChars=已收思考文本（delta.reasoning_content / reasoning）字符数，streamThinkingTokens=round(streamThinkingChars/3)；
 * progress=min(95, 8 + 87*min(1, (thinkingTokens + contentTokens)/(AIReportExpectedThinkingTokens + AIReportExpectedChars/3)))
 * （思考期望默认 3000 tokens，正文期望默认 3000 字符 = 1000 tokens；不用 max_tokens 当分母）。
 * 重试时计数归零重新累计，progress 用 max 保持单调。→ 校验/存档 → done 100。
 * AI 未启用、超时、解析/校验失败仍 done 并回退模板（source=rules）；仅取数失败等
 * 无法归档时 job 为 failed（message 给出原因）。
 *
 * Report 字段（契约 4.6）：id / title / period / status / date / dateShort / weekday / issue / range，
 * 另加 createdAt、summary、sections、source（"model" | "rules"）、generatedAt；
 * source=model 时还带 headline / keySignals / suggestions / citedEventIds / dataGaps / model。
 * AI 可用时由默认模型基于全量数据包（overview / 3 套趋势 / 平台 / 关键词 / 热榜 / Top10 事件 / 评论聚合）
 * 生成结构化解说（summary=executiveSummary，sections=模型返回的 6 节）；AI 未启用、被配置关闭、
 * 调用/解析/校验失败时回退模板式 summary 与 sections（source=rules），归档字段其余照旧。
 */
class reportService{
    reportService() = default;
public:
    ~reportService() = default;
    static reportService& getInstance();

    /** @brief 加载 reports.json（不存在则空）；main 启动时调用一次。 */
    void init();

    /** @brief 契约 A7：归档数组（新 -> 旧）。 */
    nlohmann::json list()const;

    /**
     * @brief 旧同步接口：生成一份简报、归档并落盘（内部/测试保留）。成功时 out 为完整 report 对象。
     * @param onProgress 可选：阶段进度回调 (progress 0..100, stage)；在调用线程同步执行。
     * @param onContentProgress 可选：AI 流式正文累计字符数回调（重试清空时回调 0）。
     * @param onReasoningProgress 可选：AI 流式思考文本累计字符数回调（重试清空时回调 0）。
     */
    ReturnStatus generate(const nlohmann::json& request,nlohmann::json& out,std::string& error,
                          const std::function<void(int,const std::string&)>& onProgress=nullptr,
                          const std::function<void(long long)>& onContentProgress=nullptr,
                          const std::function<void(long long)>& onReasoningProgress=nullptr);

    /** @brief 异步生成：校验 range 后建 job 并立即返回 jobId；后台线程负责生成/归档/回退。 */
    ReturnStatus startGenerate(const nlohmann::json& request,std::string& jobId,std::string& error);

    /** @brief 查询异步生成任务；不存在返回 notFound。 */
    ReturnStatus getJob(const std::string& jobId,nlohmann::json& out)const;

private:
    struct jobState{
        std::string jobId;
        std::string range;
        std::string status;          // queued / analyzing / done / failed
        int progress = 0;
        std::string stage;
        long long streamChars = 0;
        long long streamTokens = 0;
        long long streamThinkingChars = 0;
        long long streamThinkingTokens = 0;
        nlohmann::json report = nlohmann::json::object();
        std::string message;
    };
    mutable std::mutex mtx;
    nlohmann::json items = nlohmann::json::array();
    int sequence = 0;             // 当天期号计数
    bool loaded = false;
    void save();
    std::mutex saveMtx;           // 串行化 reports.json 快照+写入，避免并发 job 互相同步覆盖
    mutable std::mutex jobsMtx;
    std::unordered_map<std::string,jobState> jobs;
    std::string jobDate;
    int jobSequence = 0;
};

}
