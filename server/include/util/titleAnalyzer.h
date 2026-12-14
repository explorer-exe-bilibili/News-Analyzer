#pragma once

#include<string>
#include<vector>

namespace analysis{

/** @brief 单条标题的分析结果。 */
struct titleReport{
    std::string category;              // 8 类之一；空 = 未分类
    int polarity = 0;                  // -100（负面）~ 0（中性）~ +100（正面）
    std::vector<std::string> keywords; // 标题里的主题词
};

/**
 * @brief 标题级分析：关键词表 + 情绪词表，纯规则、不调模型。
 *
 * 只用于「基于热榜标题的估计」，页面必须标注；不能当作民意或全量语料分析。
 * 语料的细粒度情感/立场属于 analysisManager 的分析任务，不在本类。
 */
class titleAnalyzer{
public:
    static titleReport analyze(const std::string& title);

    /** @brief 事件分类（与前端筛选一致）。 */
    struct Categories{
        constexpr static const char* tech = "科技";
        constexpr static const char* entertainment = "娱乐";
        constexpr static const char* society = "社会";
        constexpr static const char* finance = "财经";
        constexpr static const char* sports = "体育";
        constexpr static const char* education = "教育";
        constexpr static const char* health = "健康";
        constexpr static const char* international = "国际";
        constexpr static const char* all[] = {tech, entertainment, society, finance,
                                              sports, education, health, international};
    };
};
}
