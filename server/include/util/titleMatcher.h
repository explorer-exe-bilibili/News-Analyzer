#pragma once

#include<string>
#include<vector>

namespace matcher{

/**
 * @brief 合并阈值。
 *
 * >= autoMerge：直接并入已有事件（可回溯，见 mergeLog）；
 * [suspect, autoMerge)：只写 duplicates.log，等人工确认；
 * < suspect：新建事件。
 */
struct threshold{
    constexpr static double autoMerge = 0.90;
    constexpr static double suspect = 0.60;
};

/** @brief 归一化：去 #、标点、空白，全角转半角，数字统一；用于别名精确匹配。 */
std::string normalize(const std::string& title);

/** @brief 字符 n-gram（2-gram）Jaccard 相似度，0~1。 */
double similarity(const std::string& left, const std::string& right);

/** @brief 标题分词：按标点/空格切，去停用词与单字；供关键词与相似度使用。 */
std::vector<std::string> tokens(const std::string& title);

}
