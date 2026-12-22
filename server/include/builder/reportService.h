#pragma once

#include<nlohmann/json.hpp>
#include<mutex>
#include<string>

#include "core/status.h"

namespace builder{

/**
 * @brief 简报生成与归档（契约 §4.6 Report、§5.11 R1）。
 *
 * 存储：<dataPath>/reports.json  { "items": [ report... ] }；进程重启后仍在。
 * GET  /api/reports            直接返回 list()（Report 数组，新的在前）。
 * POST /api/reports/generate   请求体 { "range": "24h"|"7d"|"30d", "focus": ["..."], "style": "..." }
 *   （focus/style 可省略；range 缺省 24h）。成功 HTTP 200 { "ok": true, "report": { ...完整对象... } }；
 *   参数非法 400 { "message": "..." }。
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

    /** @brief 契约 R1：生成一份简报、归档并落盘。成功时 out 为完整 report 对象。 */
    ReturnStatus generate(const nlohmann::json& request,nlohmann::json& out,std::string& error);
private:
    mutable std::mutex mtx;
    nlohmann::json items = nlohmann::json::array();
    int sequence = 0;             // 当天期号计数
    bool loaded = false;
    void save();
};

}
