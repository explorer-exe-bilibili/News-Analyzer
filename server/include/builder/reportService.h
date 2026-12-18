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
 * 另加 createdAt、summary（一句话概述，可空）与 sections（可选，预留给前端展示）。
 * 内容由当前 overview / events / keywords / sources 的实时结果模板式拼成（模型不可用也能生成）；
 * 模型可用时可由 aiClient 生成 summary，失败就省略并以模板文本兜底。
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
