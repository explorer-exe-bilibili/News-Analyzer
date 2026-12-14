#include "builder/eventsBuilder.h"

#include <algorithm>
#include <climits>
#include <cstdio>
#include <ctime>
#include <iomanip>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#include "api/file.h"
#include "api/manager.h"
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

std::string platformDisplay(const std::string& code){
    if(code=="weibo"){ return "微博"; }
    if(code=="zhihu"){ return "知乎"; }
    if(code=="douyin"){ return "抖音"; }
    if(code=="bilibili"){ return "B 站"; }
    if(code=="baidu"){ return "百度热搜"; }
    if(code=="cctv"){ return "央视新闻"; }
    if(code=="xhs"){ return "小红书"; }
    return code;
}

std::string relativeText(const std::string& timeText){
    const std::time_t stamp=parseTime(timeText);
    if(stamp<=0){ return timeText; }
    const std::time_t now=std::time(nullptr);
    const double diff=std::difftime(now,stamp);
    if(diff<60){ return "刚刚"; }
    if(diff<3600){ return std::to_string(static_cast<int>(diff/60))+" 分钟前"; }
    if(diff<86400){ return std::to_string(static_cast<int>(diff/3600))+" 小时前"; }
    if(diff<7*86400.0){ return std::to_string(static_cast<int>(diff/86400))+" 天前"; }
    std::tm tm{};
#ifdef _WIN32
    localtime_s(&tm,&stamp);
#else
    localtime_r(&stamp,&tm);
#endif
    char buffer[16]={};
    std::snprintf(buffer,sizeof(buffer),"%d月%d日",tm.tm_mon+1,tm.tm_mday);
    return std::string(buffer);
}

/** @brief 首发时间转展示文本：今天 HH:mm / 昨天 HH:mm / M月D日 HH:mm。 */
std::string firstSeenText(const std::string& timeText){
    const std::time_t stamp=parseTime(timeText);
    if(stamp<=0){ return timeText; }
    const std::time_t now=std::time(nullptr);
    std::tm stampTm{};
    std::tm nowTm{};
#ifdef _WIN32
    localtime_s(&stampTm,&stamp);
    localtime_s(&nowTm,&now);
#else
    localtime_r(&stamp,&stampTm);
    localtime_r(&now,&nowTm);
#endif
    std::tm stampDay=stampTm;
    std::tm nowDay=nowTm;
    stampDay.tm_hour=stampDay.tm_min=stampDay.tm_sec=0;
    nowDay.tm_hour=nowDay.tm_min=nowDay.tm_sec=0;
    stampDay.tm_isdst=-1;
    nowDay.tm_isdst=-1;
    const double days=std::difftime(std::mktime(&nowDay),std::mktime(&stampDay))/86400.0;
    char hhmm[8]={};
    std::snprintf(hhmm,sizeof(hhmm),"%02d:%02d",stampTm.tm_hour,stampTm.tm_min);
    if(days>=0.0 && days<0.5){ return std::string("今天 ")+hhmm; }
    if(days>=0.5 && days<1.5){ return std::string("昨天 ")+hhmm; }
    char buffer[32]={};
    std::snprintf(buffer,sizeof(buffer),"%d月%d日 %s",stampTm.tm_mon+1,stampTm.tm_mday,hhmm);
    return std::string(buffer);
}

int latestRank(const nlohmann::json& rankHistory){
    if(!rankHistory.is_array() || rankHistory.empty()){ return 0; }
    const auto& last=rankHistory.back();
    return last.is_object()?last.value("rank",0):0;
}

api::fileApi* fileStore(){
    return api::apiManager::getInstance().getApi<api::fileApi>(api::apiManager::apiNames::file);
}

struct rankEntry{ int rank; nlohmann::json value; };

}  // namespace

eventsBuilder& eventsBuilder::getInstance(){
    static eventsBuilder instance;
    return instance;
}

nlohmann::json eventsBuilder::buildComments(const std::string& eventId)const{
    nlohmann::json comments=nlohmann::json::array();
    api::fileApi* files=fileStore();
    if(files==nullptr){ return comments; }
    const nlohmann::json rows=files->loadComments(eventId);
    if(!rows.is_array()){ return comments; }
    std::vector<std::pair<long long,nlohmann::json>> ranked;
    for(const auto& row:rows){
        if(!row.is_object()){ continue; }
        ranked.emplace_back(row.value("likes",0),row);
    }
    std::stable_sort(ranked.begin(),ranked.end(),[](const auto& left,const auto& right){
        return left.first>right.first;
    });
    for(std::size_t i=0;i<ranked.size() && i<200;++i){ comments.push_back(ranked[i].second); }
    return comments;
}

nlohmann::json eventsBuilder::buildCard(const nlohmann::json& item)const{
    nlohmann::json card;
    card["id"]=item.value("id",std::string());
    const std::string title=item.value("title",std::string());
    card["title"]=title;
    if(title.empty()){ return card; }

    const analysis::titleReport report=analysis::titleAnalyzer::analyze(title);
    if(!report.category.empty()){ card["category"]=report.category; }
    if(!report.keywords.empty()){ card["keywords"]=report.keywords; }

    const auto history=item.find("rankHistory");
    const nlohmann::json rankHistory=(history!=item.end() && history->is_array())?*history:nlohmann::json::array();
    const int rank=latestRank(rankHistory);
    if(rank>0){ card["rank"]=rank; }

    nlohmann::json sources=nlohmann::json::array();
    if(const auto platforms=item.find("platforms"); platforms!=item.end() && platforms->is_array()){
        for(const auto& code:*platforms){
            if(code.is_string()){ sources.push_back(platformDisplay(code.get<std::string>())); }
        }
    }
    if(!sources.empty()){ card["sources"]=sources; }

    const std::string lastSeen=item.value("lastSeen",std::string());
    const std::string firstSeen=item.value("firstSeen",std::string());
    if(!lastSeen.empty()){ card["time"]=relativeText(lastSeen); }
    if(!firstSeen.empty()){ card["firstSeen"]=firstSeenText(firstSeen); }

    if(api::fileApi* files=fileStore()){
        const nlohmann::json stats=files->stats(card.value("id",std::string()));
        if(stats.is_object() && !stats.empty()){
            int total=0;
            for(const auto& entry:stats.items()){ if(entry.value().is_number_integer()){ total+=entry.value().get<int>(); } }
            card["corpus"]=nlohmann::json{{"count",total},{"platforms",stats}};
        }
    }
    return card;
}

nlohmann::json eventsBuilder::buildList(int withinDays)const{
    const nlohmann::json items=eventManager::getInstance().list(withinDays);
    std::vector<std::pair<int,nlohmann::json>> cards;
    if(items.is_array()){
        for(const auto& item:items){
            if(!item.is_object()){ continue; }
            nlohmann::json card=buildCard(item);
            const int rank=card.value("rank",0);
            cards.emplace_back(rank>0?rank:INT_MAX,std::move(card));
        }
    }
    std::stable_sort(cards.begin(),cards.end(),[](const auto& left,const auto& right){
        return left.first<right.first;
    });
    nlohmann::json result=nlohmann::json::array();
    for(auto& entry:cards){ result.push_back(std::move(entry.second)); }
    return result;
}

nlohmann::json eventsBuilder::buildDetail(const std::string& eventId)const{
    nlohmann::json item;
    if(eventManager::getInstance().find(eventId,item)!=ReturnStatus::ok){ return nlohmann::json(); }
    nlohmann::json card=buildCard(item);
    card["comments"]=buildComments(eventId);

    // 有语料时按评论聚合情感与立场，前端沿用现有渲染（缺字段显示空态）。
    if(card["comments"].is_array() && !card["comments"].empty()){
        int positive=0,negative=0,neutralCount=0;
        int support=0,question=0,neutralStance=0;
        for(const auto& comment:card["comments"]){
            const double score=comment.value("score",0.0);
            if(score>=0.30){ ++positive; }
            else if(score<=-0.30){ ++negative; }
            else{ ++neutralCount; }
            const std::string stance=comment.value("stance",std::string());
            if(stance=="support"){ ++support; }
            else if(stance=="question"){ ++question; }
            else{ ++neutralStance; }
        }
        const int total=positive+negative+neutralCount;
        const int stanceTotal=support+question+neutralStance;
        if(total>0){
            const int posPct=static_cast<int>(100.0*positive/total+0.5);
            const int negPct=static_cast<int>(100.0*negative/total+0.5);
            card["sentiment"]=nlohmann::json{{"positive",posPct},{"negative",negPct},{"neutral",std::max(0,100-posPct-negPct)}};
        }
        if(stanceTotal>0){
            const int supPct=static_cast<int>(100.0*support/stanceTotal+0.5);
            const int quePct=static_cast<int>(100.0*question/stanceTotal+0.5);
            card["stance"]=nlohmann::json{{"support",supPct},{"question",quePct},{"neutral",std::max(0,100-supPct-quePct)}};
        }
    }
    card["trend"]=buildTrend(eventId,"24h");
    if(const auto sources=card.find("sources"); sources!=card.end() && sources->is_array()){
        card["metrics"]=nlohmann::json{{"platforms",sources->size()}};
    }
    return card;
}

nlohmann::json eventsBuilder::buildTrend(const std::string& eventId,const std::string& rangeText)const{
    nlohmann::json item;
    if(eventManager::getInstance().find(eventId,item)!=ReturnStatus::ok){ return nlohmann::json::object(); }
    const auto history=item.find("rankHistory");
    if(history==item.end() || !history->is_array() || history->empty()){ return nlohmann::json::object(); }

    const bool daily=(rangeText=="7d" || rangeText=="30d");
    const int days=(rangeText=="7d")?7:30;
    const int size=daily?days:24;
    std::vector<int> total(static_cast<std::size_t>(size),0);
    std::vector<std::string> labels(static_cast<std::size_t>(size));
    const std::time_t now=std::time(nullptr);
    for(int i=0;i<size;++i){
        const std::time_t stamp=daily?(now-(size-1-i)*86400):(now-(size-1-i)*3600);
        std::tm tm{};
#ifdef _WIN32
        localtime_s(&tm,&stamp);
#else
        localtime_r(&stamp,&tm);
#endif
        char buffer[16]={};
        if(daily){ std::snprintf(buffer,sizeof(buffer),"%02d/%02d",tm.tm_mon+1,tm.tm_mday); }
        else{ std::snprintf(buffer,sizeof(buffer),"%02d:00",tm.tm_hour); }
        labels[static_cast<std::size_t>(i)]=buffer;
    }

    for(const auto& entry:*history){
        if(!entry.is_object()){ continue; }
        const std::time_t stamp=parseTime(entry.value("time",std::string()));
        if(stamp<=0 || stamp>now){ continue; }
        const double diff=std::difftime(now,stamp);
        int index=-1;
        if(daily){
            if(diff>days*86400.0){ continue; }
            index=size-1-static_cast<int>(diff/86400.0);
        }
        else{
            if(diff>24*3600.0){ continue; }
            index=size-1-static_cast<int>(diff/3600.0);
        }
        if(index<0 || index>=size){ continue; }
        total[static_cast<std::size_t>(index)]+=1;
    }

    int peak=0;
    int peakIndex=0;
    int sum=0;
    nlohmann::json totalJson=nlohmann::json::array();
    nlohmann::json labelJson=nlohmann::json::array();
    for(int i=0;i<size;++i){
        labelJson.push_back(labels[static_cast<std::size_t>(i)]);
        totalJson.push_back(total[static_cast<std::size_t>(i)]);
        sum+=total[static_cast<std::size_t>(i)];
        if(total[static_cast<std::size_t>(i)]>peak){ peak=total[static_cast<std::size_t>(i)]; peakIndex=i; }
    }
    return nlohmann::json{{"labels",labelJson},{"total",totalJson},
                          {"peak",peak},{"peakIndex",peakIndex},{"sum",sum}};
}

}  // namespace builder
