#pragma once

#include<nlohmann/json.hpp>

namespace builder{

/**
 * @brief 契约 A6：信源分布 + 处理链路 + 能力矩阵。
 *
 * sources 由 hotNewsApi 的实时状态生成（条数、延迟、成功/失败），
 * pipeline / models 是静态说明文本（技术路线展示，不是运行数据）。
 */
class sourcesBuilder{
    sourcesBuilder() = default;
    nlohmann::json buildSources()const;   // 实时：name/count/share/status/latency/tone
    nlohmann::json buildPipeline()const;  // 静态：n/title/tech/desc
    nlohmann::json buildModels()const;    // 静态：icon/title/desc/tag/value
public:
    ~sourcesBuilder() = default;
    static sourcesBuilder& getInstance();
    nlohmann::json build()const;          // {lastSync, sources[], pipeline[], models[]}
};
}
