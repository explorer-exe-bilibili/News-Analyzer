#pragma once

#include<nlohmann/json.hpp>
#include<string>

namespace builder{

/**
 * @brief 契约 A10：高频关键词。
 *
 * 从热榜快照历史的 keyword 词频聚合（按时间范围），不做全网统计；
 * weight 是相对权重（0-100），不是讨论量。
 */
class keywordsBuilder{
    keywordsBuilder() = default;
public:
    ~keywordsBuilder() = default;
    static keywordsBuilder& getInstance();
    nlohmann::json build(const std::string& rangeText)const;   // [{word, weight}]
};
}
