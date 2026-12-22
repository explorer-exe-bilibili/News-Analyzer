#pragma once

#include<nlohmann/json.hpp>
#include<string>

namespace builder{

/**
 * @brief 事件列表 / 详情 / 趋势的 JSON 组装。
 *
 * 数据来源：eventManager（身份、别名、排名历史）+ hotNewsApi（平台与榜单）
 *           + fileApi（语料统计与评论）。只负责拼装与排序，不做聚类。
 * 字段口径见 docs/api-integration.md §4.3；没有的字段不返回，由前端显示空态。
 */
class eventsBuilder{
    eventsBuilder() = default;
    nlohmann::json buildCard(const nlohmann::json& item)const;          // 列表卡片
    nlohmann::json buildComments(const std::string& eventId)const;      // 语料 -> comments[]
public:
    ~eventsBuilder() = default;
    static eventsBuilder& getInstance();

    /** @brief 契约 A2：事件数组；withinDays<=0 表示全部，按热度/排名排序。 */
    nlohmann::json buildList(int withinDays)const;
    /** @brief 当前快照各平台前 perPlatform 名对应的事件（严格当前在榜前 N），按快照 rank 排序。 */
    nlohmann::json buildTopList(int perPlatform=10)const;
    /** @brief 契约 A3：事件详情，附带 comments 与内联 24h 趋势。 */
    nlohmann::json buildDetail(const std::string& eventId)const;
    /** @brief 契约 A4：用 rankHistory 聚合出的趋势。 */
    nlohmann::json buildTrend(const std::string& eventId, const std::string& rangeText)const;
};
}
