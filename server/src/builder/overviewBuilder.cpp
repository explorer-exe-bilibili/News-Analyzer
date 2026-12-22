#include "builder/overviewBuilder.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <ctime>
#include <iomanip>
#include <sstream>
#include <string>
#include <vector>

#include "api/hot_news.h"
#include "builder/eventsBuilder.h"
#include "event/eventManager.h"
#include "util/titleAnalyzer.h"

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

std::string hourLabel(int hour){
    char buffer[8]={};
    std::snprintf(buffer,sizeof(buffer),"%02d:00",hour);
    return std::string(buffer);
}

std::string dateLabel(const std::tm& tm){
    char buffer[8]={};
    std::snprintf(buffer,sizeof(buffer),"%02d/%02d",tm.tm_mon+1,tm.tm_mday);
    return std::string(buffer);
}

int clampPercent(int value){ return std::max(0,std::min(100,value)); }

struct bucket{
    std::string label;
    int total=0;
    int negative=0;
};

}  // namespace

range overviewBuilder::parseRange(const std::string& rangeText){
    if(rangeText=="7d"){ return range::d7; }
    if(rangeText=="30d"){ return range::d30; }
    return range::d24h;
}

overviewBuilder& overviewBuilder::getInstance(){
    static overviewBuilder instance;
    return instance;
}

int overviewBuilder::getVolume() const{
    int volume=0;
    auto& hot=api::hotNewsApi::getInstance();
    for(const char* code:api::hotNewsApi::Platforms::all){
        const auto& data=hot.getData(code);
        if(!data.is_array()){ continue; }
        for(const auto& item:data){ if(item.is_object() && item.contains("title")){ ++volume; } }
    }
    return volume;
}

int overviewBuilder::getScanned() const{ return getVolume(); }

int overviewBuilder::getActive() const{
    return static_cast<int>(eventManager::getInstance().list(1).size());
}

namespace{

void countSentiment(int& positive,int& neutral,int& negative){
    positive=0; neutral=0; negative=0;
    auto& hot=api::hotNewsApi::getInstance();
    for(const char* code:api::hotNewsApi::Platforms::all){
        const auto& data=hot.getData(code);
        if(!data.is_array()){ continue; }
        for(const auto& item:data){
            if(!item.is_object()){ continue; }
            const std::string title=item.value("title",std::string());
            if(title.empty()){ continue; }
            const int polarity=analysis::titleAnalyzer::analyze(title).polarity;
            if(polarity<=-30){ ++negative; }
            else if(polarity>=30){ ++positive; }
            else{ ++neutral; }
        }
    }
}

}  // namespace

int overviewBuilder::getPositive() const{
    int positive=0,neutral=0,negative=0;
    countSentiment(positive,neutral,negative);
    const int total=positive+neutral+negative;
    if(total==0){ return 0; }
    return static_cast<int>(std::lround(100.0*positive/total));
}

int overviewBuilder::getNeutral() const{
    int positive=0,neutral=0,negative=0;
    countSentiment(positive,neutral,negative);
    const int total=positive+neutral+negative;
    if(total==0){ return 0; }
    return std::max(0,100-getPositive()-getNegative());
}

int overviewBuilder::getNegative() const{
    int positive=0,neutral=0,negative=0;
    countSentiment(positive,neutral,negative);
    const int total=positive+neutral+negative;
    if(total==0){ return 0; }
    return static_cast<int>(std::lround(100.0*negative/total));
}

int overviewBuilder::getHealth() const{
    const int negative=getNegative();
    return clampPercent(100-negative*2);
}

std::string overviewBuilder::getHealthLabel() const{
    const int health=getHealth();
    if(health>=80){ return "总体平稳"; }
    if(health>=60){ return "需要关注"; }
    if(health>=40){ return "情绪波动"; }
    return "风险上升";
}

int overviewBuilder::getPendingAlerts() const{ return 0; }

nlohmann::json overviewBuilder::buildTrend(range r)const{
    const nlohmann::json history=api::hotNewsApi::getInstance().getHistory();
    if(!history.is_array() || history.empty()){ return nlohmann::json::object(); }

    const std::time_t now=std::time(nullptr);
    std::vector<bucket> buckets;
    if(r==range::d24h){
        for(int i=23;i>=0;--i){
            std::tm tm{};
            const std::time_t stamp=now-i*3600;
#ifdef _WIN32
            localtime_s(&tm,&stamp);
#else
            localtime_r(&stamp,&tm);
#endif
            buckets.push_back({hourLabel(tm.tm_hour),0,0});
        }
    }
    else{
        const int days=(r==range::d7)?7:30;
        for(int i=days-1;i>=0;--i){
            std::tm tm{};
            const std::time_t stamp=now-i*86400;
#ifdef _WIN32
            localtime_s(&tm,&stamp);
#else
            localtime_r(&stamp,&tm);
#endif
            buckets.push_back({dateLabel(tm),0,0});
        }
    }

    for(const auto& entry:history){
        if(!entry.is_object()){ continue; }
        const std::time_t stamp=parseTime(entry.value("time",std::string()));
        if(stamp<=0 || stamp>now){ continue; }
        const double diff=std::difftime(now,stamp);
        int index=-1;
        if(r==range::d24h){
            if(diff>24*3600.0){ continue; }
            index=23-static_cast<int>(diff/3600.0);
        }
        else{
            const int days=(r==range::d7)?7:30;
            if(diff>days*86400.0){ continue; }
            index=days-1-static_cast<int>(diff/86400.0);
        }
        if(index<0 || index>=static_cast<int>(buckets.size())){ continue; }
        buckets[static_cast<std::size_t>(index)].total+=entry.value("total",0);
        buckets[static_cast<std::size_t>(index)].negative+=entry.value("negative",0);
    }

    nlohmann::json labels=nlohmann::json::array();
    nlohmann::json total=nlohmann::json::array();
    nlohmann::json negative=nlohmann::json::array();
    int peak=0;
    int peakIndex=0;
    int sum=0;
    for(std::size_t i=0;i<buckets.size();++i){
        labels.push_back(buckets[i].label);
        total.push_back(buckets[i].total);
        negative.push_back(buckets[i].negative);
        sum+=buckets[i].total;
        if(buckets[i].total>peak){ peak=buckets[i].total; peakIndex=static_cast<int>(i); }
    }
    return nlohmann::json{{"labels",labels},{"total",total},{"negative",negative},
                          {"peak",peak},{"peakIndex",peakIndex},{"sum",sum}};
}

nlohmann::json overviewBuilder::build(const std::string& rangeText){
    const range r=parseRange(rangeText);
    nlohmann::json result;
    result["volume"]=getVolume();
    result["scanned"]=getScanned();
    result["active"]=getActive();
    result["activeTop10"]=static_cast<int>(eventsBuilder::getInstance().buildTopList(10).size());
    result["positive"]=getPositive();
    result["neutral"]=getNeutral();
    result["negative"]=getNegative();
    result["health"]=getHealth();
    result["healthLabel"]=getHealthLabel();
    result["pendingAlerts"]=getPendingAlerts();
    result["trend"]=buildTrend(r);
    return result;
}

}  // namespace builder
