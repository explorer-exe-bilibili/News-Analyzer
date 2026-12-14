#include "builder/keywordsBuilder.h"

#include <algorithm>
#include <ctime>
#include <iomanip>
#include <sstream>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

#include "api/hot_news.h"

namespace builder{
namespace{

std::time_t parseTime(const std::string& text){
    if(text.empty()){ return 0; }
    std::tm tm{};
    std::istringstream stream(text);
    stream>>std::get_time(&tm,"%Y-%m-%d %H:%M:%S");
    if(stream.fail()){ return 0; }
    tm.tm_isdst=-1;
    return std::mktime(&tm);
}

double windowSeconds(const std::string& rangeText){
    if(rangeText=="7d"){ return 7*86400.0; }
    if(rangeText=="30d"){ return 30*86400.0; }
    return 86400.0;
}

}  // namespace

keywordsBuilder& keywordsBuilder::getInstance(){
    static keywordsBuilder instance;
    return instance;
}

nlohmann::json keywordsBuilder::build(const std::string& rangeText) const{
    const nlohmann::json history=api::hotNewsApi::getInstance().getHistory();
    if(!history.is_array() || history.empty()){ return nlohmann::json::array(); }

    const double window=windowSeconds(rangeText);
    const std::time_t now=std::time(nullptr);
    std::unordered_map<std::string,int> counts;
    for(const auto& entry:history){
        if(!entry.is_object()){ continue; }
        const std::time_t stamp=parseTime(entry.value("time",std::string()));
        if(stamp<=0 || stamp>now || std::difftime(now,stamp)>window){ continue; }
        const auto keywords=entry.find("keywords");
        if(keywords==entry.end() || !keywords->is_object()){ continue; }
        for(const auto& word:keywords->items()){
            if(word.value().is_number_integer()){ counts[word.key()]+=word.value().get<int>(); }
        }
    }
    if(counts.empty()){ return nlohmann::json::array(); }

    std::vector<std::pair<std::string,int>> ranked(counts.begin(),counts.end());
    std::sort(ranked.begin(),ranked.end(),[](const auto& left,const auto& right){
        return left.second!=right.second?left.second>right.second:left.first<right.first;
    });
    const int top=ranked.front().second;
    nlohmann::json result=nlohmann::json::array();
    for(std::size_t i=0;i<ranked.size() && i<30;++i){
        const int weight=top>0?static_cast<int>(100.0*ranked[i].second/top+0.5):0;
        result.push_back(nlohmann::json{{"word",ranked[i].first},{"weight",weight}});
    }
    return result;
}

}  // namespace builder
