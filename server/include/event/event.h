#pragma once

#include<nlohmann/json.hpp>
#include<string>
#include<vector>

/**
 * @brief 一条事件：热榜里「同一件事」的所有标题变体收敛到这一个对象。
 *
 * 身份与标题解耦：id 在首次出现时生成，之后无论标题怎么改名都不变，
 * 语料、排名历史、别名都挂在 id 上。
 * 评论不放进事件对象（由 corpusStore 按 eventId 管理），避免事件随语料膨胀。
 */
class event{
    std::string id;                      // e-20261205-001
    std::string title;                   // 展示标题：首次出现的那条
    std::vector<std::string> aliases;    // 见过的全部原始标题（含展示标题）
    std::vector<std::string> platforms;  // 出现过的平台码
    std::string firstSeen;               // "YYYY-MM-DD HH:MM:SS"
    std::string lastSeen;
    nlohmann::json rankHistory;          // [{time, platform, rank}]
    std::vector<std::string> corpusIds;  // 绑定过的语料批次，用于展示来源
    std::string summary;                 // 热榜正文清洗后的摘要（可空）
    std::string url;                     // 热榜原文链接（可空）
    std::string source;                  // 上游来源标记（可空）
public:
    event() = default;
    ~event() = default;

    /** @brief 序列化为 events.json 的一条记录。 */
    nlohmann::json build() const;
    /** @brief 反序列化；旧记录缺字段时按默认值补。 */
    static event fromJson(const nlohmann::json& item);

    const std::string& getId() const{ return id; }
    const std::string& getTitle() const{ return title; }
    const std::vector<std::string>& getAliases() const{ return aliases; }
    const std::vector<std::string>& getPlatforms() const{ return platforms; }
    const std::string& getFirstSeen() const{ return firstSeen; }
    const std::string& getLastSeen() const{ return lastSeen; }
    const nlohmann::json& getRankHistory() const{ return rankHistory; }
    const std::vector<std::string>& getCorpusIds() const{ return corpusIds; }
    const std::string& getSummary() const{ return summary; }
    const std::string& getUrl() const{ return url; }
    const std::string& getSource() const{ return source; }

    void setId(const std::string& value){ id=value; }
    void setTitle(const std::string& value);

    /** @brief 再次上榜：首次调用写 firstSeen，之后只更新 lastSeen、平台集合与排名历史。 */
    void touch(const std::string& platform, int rank, const std::string& time);
    /** @brief 追加一个标题变体；已存在返回 false。 */
    bool addAlias(const std::string& rawTitle);
    /** @brief 是否已有这个标题变体（原始字符串比较）。 */
    bool hasAlias(const std::string& rawTitle) const;
    /** @brief 摘要/原文链接/来源为空时才补，已有内容不覆盖。 */
    void fillMetadata(const std::string& valueSummary,const std::string& valueUrl,const std::string& valueSource);
    /** @brief 记录一次语料绑定；重复批次忽略。 */
    void addCorpusId(const std::string& batchId);
    /** @brief 人工合并：把 other 的别名/平台/历史并入本事件（firstSeen 取早、lastSeen 取晚，元数据为空才补）。 */
    void mergeFrom(const event& other);
};
