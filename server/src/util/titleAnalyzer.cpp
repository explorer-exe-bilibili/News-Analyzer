#include "util/titleAnalyzer.h"

#include "util/titleMatcher.h"

#include <algorithm>
#include <string>
#include <vector>

namespace analysis{
namespace{

struct categoryRule{
    const char* category;
    std::vector<std::string> words;
};

/** @brief 8 类关键词表：命中数最多的类别胜出，一个都不中则留空（前端不显示分类）。 */
const std::vector<categoryRule>& categoryRules(){
    static const std::vector<categoryRule> table={
        {"科技", {"ai","人工智能","大模型","芯片","半导体","算力","机器人","航天","卫星","量子","操作系统","鸿蒙","5g","6g","手机","算法","数据"}},
        {"娱乐", {"明星","演员","歌手","综艺","电影","电视剧","演唱会","粉丝","红毯","票房","偶像","选秀","剧集"}},
        {"体育", {"足球","篮球","奥运","世界杯","联赛","夺冠","球员","球队","比赛","马拉松","亚运"}},
        {"财经", {"股价","市值","融资","基金","股市","经济","gdp","央行","利率","汇率","楼市","房地产","消费","外贸","上市","税"}},
        {"教育", {"高校","大学","学生","课堂","考试","高考","招生","教师","学费","校园","考研","作业"}},
        {"健康", {"医院","医生","疾病","病毒","疫苗","药品","医保","健康","感染","癌症","中毒","药品"}},
        {"国际", {"美国","日本","欧盟","俄罗斯","乌克兰","联合国","外交","总统","首相","国际","中东","以色列"}},
        {"社会", {"交通","事故","火灾","警方","法院","社区","天气","灾害","民生","物业","养老","食品安全","救援"}},
    };
    return table;
}

const std::vector<std::string>& negativeWords(){
    static const std::vector<std::string> words={
        "事故","死亡","遇难","受伤","失联","坠","起火","爆炸","坍塌","中毒","泄露","污染",
        "争议","质疑","道歉","处罚","罚款","违规","违法","立案","调查","投诉","维权","抵制",
        "冲突","暴力","诈骗","造假","腐败","停职","免职","辞退","裁员","欠薪","破产","暴雷",
        "下跌","暴跌","危机","风险","隐患","侵权","抄袭","歧视","霸凌","网暴","谣言","恐慌",
        "短缺","断供","涨价","烂尾","失控","骗局","翻车","塌房","事故"};
    return words;
}

const std::vector<std::string>& positiveWords(){
    static const std::vector<std::string> words={
        "增长","突破","创新","获奖","成功","上线","发布","合作","签约","回暖","复苏","减税",
        "惠民","改善","提升","首创","夺冠","冠军","上市","融资","就业","帮扶","救助","表彰",
        "落地","投产","开工","晋级","赢","利好","减负","新政"};
    return words;
}

bool contains(const std::string& text,const std::string& word){
    return !word.empty() && text.find(word)!=std::string::npos;
}

int countHits(const std::string& text,const std::vector<std::string>& words){
    int hits=0;
    for(const auto& word:words){ if(contains(text,word)){ ++hits; } }
    return hits;
}

}  // namespace

titleReport titleAnalyzer::analyze(const std::string& title){
    titleReport report;
    if(title.empty()){ return report; }

    std::string lower;
    lower.reserve(title.size());
    for(const char ch:title){ lower.push_back(ch>='A'&&ch<='Z'?static_cast<char>(ch-'A'+'a'):ch); }

    int bestHits=0;
    for(const auto& rule:categoryRules()){
        const int hits=countHits(lower,rule.words);
        if(hits>bestHits){ bestHits=hits; report.category=rule.category; }
    }

    const int negativeHits=countHits(lower,negativeWords());
    const int positiveHits=countHits(lower,positiveWords());
    int polarity=(positiveHits-negativeHits)*35;
    report.polarity=std::max(-100,std::min(100,polarity));

    auto tokens=matcher::tokens(title);
    std::stable_sort(tokens.begin(),tokens.end(),[](const std::string& left,const std::string& right){
        return left.size()>right.size();
    });
    for(const auto& token:tokens){
        if(report.keywords.size()>=5){ break; }
        if(std::find(report.keywords.begin(),report.keywords.end(),token)==report.keywords.end()){
            report.keywords.push_back(token);
        }
    }
    return report;
}

}  // namespace analysis
