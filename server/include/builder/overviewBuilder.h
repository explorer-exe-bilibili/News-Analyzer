#pragma once

#include<nlohmann/json.hpp>
#include<string>

namespace builder{

/** @brief 总览时间范围；其它输入一律按 24h。 */
enum class range{
    d24h,
    d7,
    d30,
};

/**
 * @brief 总览指标。
 *
 * 全部现算、不缓存：数据量只有几百条，缓存反而要回答「什么时候失效」。
 * 指标口径见 docs/api-integration.md §4.1，缺失的字段不返回，由前端显示空态。
 */
class overviewBuilder{
    overviewBuilder() = default;

    int getVolume()const;        // 本次抓取到的热榜条目数
    int getScanned()const;       // 同上，契约里的 scanned
    int getActive()const;        // 活跃事件数
    int getPositive()const;      // 标题估计的正面占比 0-100
    int getNeutral()const;
    int getNegative()const;
    int getHealth()const;        // 0-100
    std::string getHealthLabel()const;
    int getPendingAlerts()const; // 暂无预警模块，返回 0
    nlohmann::json buildTrend(range r)const;   // labels/total/negative/peak/peakIndex/sum
public:
    ~overviewBuilder() = default;
    static overviewBuilder& getInstance();

    /** @brief 契约 A1 的响应；range 非法时按 24h。 */
    nlohmann::json build(const std::string& rangeText);
    static range parseRange(const std::string& rangeText);
};
}
