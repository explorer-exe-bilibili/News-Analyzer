#include "builder/eventsBuilder.h"

#include <algorithm>
#include <climits>
#include <cmath>
#include <cstdio>
#include <ctime>
#include <fstream>
#include <iomanip>
#include <unordered_map>
#include <unordered_set>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#include "analysis/analysisManager.h"
#include "api/file.h"
#include "api/hot_news.h"
#include "ai/eventAi.h"
#include "core/base.h"
#include "api/manager.h"
#include "event/eventManager.h"
#include "util/titleAnalyzer.h"
#include "util/titleMatcher.h"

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

// 演示快照：<data>/top10_pin.json（{"updatedAt":...,"rows":[{platform,rank,title}]}）存在时替代实时快照。
// 备份旧快照并写入该文件即可冻结列表（便于提前采评论样本）；删除则恢复实时。
bool loadPinnedTopRows(nlohmann::json& rows){
    if(core::dataPath.empty()){ return false; }
    std::ifstream input(core::dataPath+"/top10_pin.json");
    if(!input){ return false; }
    nlohmann::json document;
    try{ input>>document; }catch(...){ return false; }
    const nlohmann::json* source=&document;
    if(document.is_object()){
        const auto found=document.find("rows");
        if(found==document.end() || !found->is_array()){ return false; }
        source=&(*found);
    }
    if(!source->is_array() || source->empty()){ return false; }
    nlohmann::json cleaned=nlohmann::json::array();
    for(const auto& item:*source){
        if(!item.is_object()){ continue; }
        const std::string title=item.value("title",std::string());
        const int rank=item.value("rank",0);
        if(title.empty() || rank<=0){ continue; }
        cleaned.push_back(nlohmann::json{{"platform",item.value("platform",std::string())},{"rank",rank},{"title",title}});
    }
    if(cleaned.empty()){ return false; }
    rows=std::move(cleaned);
    return true;
}
std::vector<std::pair<std::string,int>> currentTopEntries(int perPlatform){
    // 严格「当前快照各平台前 N」：直接来自 hotNews 最新快照，再按归一化别名解析成事件 id。
    nlohmann::json rows;
    if(!loadPinnedTopRows(rows)){ rows=api::hotNewsApi::getInstance().snapshotTop(perPlatform); }
    std::vector<std::string> titles;
    if(rows.is_array()){ for(const auto& row:rows){ if(row.is_object()){ titles.push_back(row.value("title",std::string())); } } }
    const std::vector<std::string> ids=eventManager::getInstance().resolveTitles(titles);
    std::vector<std::pair<std::string,int>> entries;
    for(std::size_t i=0;i<titles.size() && i<ids.size();++i){
        if(ids[i].empty()){ continue; }
        entries.emplace_back(ids[i],rows[static_cast<std::size_t>(i)].value("rank",0));
    }
    return entries;
}

api::fileApi* fileStore(){
    return api::apiManager::getInstance().getApi<api::fileApi>(api::apiManager::apiNames::file);
}

struct rankEntry{ int rank; nlohmann::json value; };

/** @brief 关联事件权重与阈值：关键词 Jaccard 相似度 0.65 + 标题 2-gram Jaccard 相似度 0.35。 */
constexpr double kRelatedKeywordWeight=0.65;
constexpr double kRelatedTitleWeight=0.35;
constexpr double kRelatedMinScore=0.12;       // 综合分低于此值不认为是关联事件
constexpr double kRelatedTitleOnly=0.34;      // 无共享关键词时，标题相似度需达到此值
constexpr std::size_t kRelatedLimit=2;        // 详情最多返回 2 个关联事件 id

std::string textField(const nlohmann::json& object,const char* key){
    const auto value=object.find(key);
    return (value!=object.end() && value->is_string())?value->get<std::string>():std::string();
}

/** @brief 时间戳相对今天本地日期零点的整数天数差：0 今天、-1 昨天、-2 前天。 */
int dayOffsetFromToday(std::time_t stamp){
    const std::time_t now=std::time(nullptr);
    std::tm stampDay{};
    std::tm nowDay{};
#ifdef _WIN32
    localtime_s(&stampDay,&stamp);
    localtime_s(&nowDay,&now);
#else
    localtime_r(&stamp,&stampDay);
    localtime_r(&now,&nowDay);
#endif
    stampDay.tm_hour=stampDay.tm_min=stampDay.tm_sec=0;
    nowDay.tm_hour=nowDay.tm_min=nowDay.tm_sec=0;
    stampDay.tm_isdst=-1;
    nowDay.tm_isdst=-1;
    const double seconds=std::difftime(std::mktime(&stampDay),std::mktime(&nowDay));
    return static_cast<int>(std::llround(seconds/86400.0));
}

std::string hourMinute(std::time_t stamp){
    std::tm tm{};
#ifdef _WIN32
    localtime_s(&tm,&stamp);
#else
    localtime_r(&stamp,&tm);
#endif
    char buffer[8]={};
    std::snprintf(buffer,sizeof(buffer),"%02d:%02d",tm.tm_hour,tm.tm_min);
    return std::string(buffer);
}

/**
 * @brief 由 rankHistory（及事件 platforms 兜底）生成议题演化节点，按时间升序。
 * 规则：最早一条=首发；rank 最小（名次最高）的一条=峰值（与首发同条不重复）；
 *      后续首次出现的新平台=扩散；最后一条若未被前面节点占用则标为回落（名次较此前最佳下滑）或最新。
 *       同一条历史记录只生成一个节点，优先级 首发 > 峰值 > 扩散 > 最新/回落。
 */
nlohmann::json buildTimeline(const nlohmann::json& item){
    struct point{ std::time_t stamp; std::string platform; int rank; };
    std::vector<point> points;
    if(const auto history=item.find("rankHistory"); history!=item.end() && history->is_array()){
        for(const auto& entry:*history){
            if(!entry.is_object()){ continue; }
            const std::time_t stamp=parseTime(entry.value("time",std::string()));
            if(stamp<=0){ continue; }
            points.push_back({stamp,entry.value("platform",std::string()),entry.value("rank",0)});
        }
    }
    std::stable_sort(points.begin(),points.end(),[](const point& left,const point& right){
        return left.stamp<right.stamp;
    });

    std::string fallbackPlatform;
    if(const auto platforms=item.find("platforms"); platforms!=item.end() && platforms->is_array() && !platforms->empty() &&
       platforms->front().is_string()){
        fallbackPlatform=platforms->front().get<std::string>();
    }
    // 旧事件可能没有 rankHistory：用 firstSeen + platforms 兜底出至少一个首发节点。
    if(points.empty()){
        const std::time_t first=parseTime(textField(item,"firstSeen"));
        if(first>0){ points.push_back({first,fallbackPlatform,0}); }
    }
    if(points.empty()){ return nlohmann::json::array(); }
    for(auto& entry:points){ if(entry.platform.empty()){ entry.platform=fallbackPlatform; } }

    const std::size_t count=points.size();
    std::vector<std::string> labels(count);
    labels[0]="首发";

    // 峰值：rank 最小（数字越小名次越高）的第一条有效记录
    std::size_t peakIndex=count;
    int bestRank=0;
    for(std::size_t i=0;i<count;++i){
        if(points[i].rank<=0){ continue; }
        if(peakIndex==count || points[i].rank<bestRank){ peakIndex=i; bestRank=points[i].rank; }
    }
    if(peakIndex<count && peakIndex!=0){ labels[peakIndex]="峰值"; }

    // 扩散：从第二条起，首次出现的新平台
    std::vector<std::string> seenPlatforms;
    if(!points[0].platform.empty()){ seenPlatforms.push_back(points[0].platform); }
    for(std::size_t i=1;i<count;++i){
        const std::string& platform=points[i].platform;
        if(platform.empty()){ continue; }
        if(std::find(seenPlatforms.begin(),seenPlatforms.end(),platform)==seenPlatforms.end()){
            if(labels[i].empty()){ labels[i]="扩散"; }
            seenPlatforms.push_back(platform);
        }
    }

    // 最新 / 回落：最后一条若已被首发/峰值/扩散占用，则不重复生成
    if(count>1 && labels[count-1].empty()){
        int priorBest=0;
        for(std::size_t i=0;i+1<count;++i){
            if(points[i].rank>0 && (priorBest==0 || points[i].rank<priorBest)){ priorBest=points[i].rank; }
        }
        labels[count-1]=(points[count-1].rank>0 && priorBest>0 && points[count-1].rank>priorBest)?"回落":"最新";
    }

    nlohmann::json timeline=nlohmann::json::array();
    for(std::size_t i=0;i<count;++i){
        if(labels[i].empty()){ continue; }
        std::string platform=platformDisplay(points[i].platform);
        if(platform.empty()){ platform="热榜"; }
        std::string desc=platform;
        if(points[i].rank>0){ desc+=" · 排名 #"+std::to_string(points[i].rank); }
        timeline.push_back(nlohmann::json{{ "day",dayOffsetFromToday(points[i].stamp) },
                                          { "time",hourMinute(points[i].stamp) },
                                          { "label",labels[i] },
                                          { "desc",desc }});
    }
    return timeline;
}

/**
 * @brief 关联事件：与其它事件比较关键词集合 Jaccard 相似度（共享词数 / 并集大小）与标题 2-gram 相似度，
 *        加权得分降序取前 2 个；同分按 id 升序保证稳定。至少共享一个关键词，或标题足够相似才入选。
 */
nlohmann::json buildRelated(const nlohmann::json& current){
    struct candidate{ double score; std::string id; };
    nlohmann::json related=nlohmann::json::array();
    const std::string selfId=textField(current,"id");
    const std::string title=textField(current,"title");
    if(selfId.empty() || title.empty()){ return related; }

    std::unordered_set<std::string> allowed;
    for(const auto& entry:currentTopEntries(10)){ allowed.insert(entry.first); }

    const std::vector<std::string> ownKeywords=analysis::titleAnalyzer::analyze(title).keywords;
    const nlohmann::json all=eventManager::getInstance().list(0);
    if(!all.is_array()){ return related; }

    std::vector<candidate> candidates;
    for(const auto& other:all){
        if(!other.is_object()){ continue; }
        const std::string otherId=textField(other,"id");
        if(otherId.empty() || otherId==selfId){ continue; }
        if(allowed.find(otherId)==allowed.end()){ continue; }   // 相关事件只在当前 Top10 里找，链接闭合
        const std::string otherTitle=textField(other,"title");
        if(otherTitle.empty()){ continue; }
        const std::vector<std::string> otherKeywords=analysis::titleAnalyzer::analyze(otherTitle).keywords;
        int common=0;
        for(const auto& word:ownKeywords){
            if(std::find(otherKeywords.begin(),otherKeywords.end(),word)!=otherKeywords.end()){ ++common; }
        }
        const std::size_t unionSize=ownKeywords.size()+otherKeywords.size()-static_cast<std::size_t>(common);
        const double keywordScore=(common>0 && unionSize>0)?static_cast<double>(common)/static_cast<double>(unionSize):0.0;
        const double titleScore=matcher::similarity(title,otherTitle);
        if(common==0 && titleScore<kRelatedTitleOnly){ continue; }
        const double score=kRelatedKeywordWeight*keywordScore+kRelatedTitleWeight*titleScore;
        if(score<kRelatedMinScore){ continue; }
        candidates.push_back({score,otherId});
    }
    std::sort(candidates.begin(),candidates.end(),[](const candidate& left,const candidate& right){
        if(left.score!=right.score){ return left.score>right.score; }
        return left.id<right.id;
    });
    for(std::size_t i=0;i<candidates.size() && i<kRelatedLimit;++i){ related.push_back(candidates[i].id); }
    return related;
}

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

    // 摘要与原文链接来自热榜条目；没有来源正文/链接的事件不带这两个字段。
    const std::string summary=textField(item,"summary");
    if(!summary.empty()){ card["summary"]=summary; }
    const std::string url=textField(item,"url");
    if(!url.empty()){ card["url"]=url; }

    if(api::fileApi* files=fileStore()){
        const nlohmann::json stats=files->stats(card.value("id",std::string()));
        if(stats.is_object() && !stats.empty()){
            int total=0;
            for(const auto& entry:stats.items()){ if(entry.value().is_number_integer()){ total+=entry.value().get<int>(); } }
            card["corpus"]=nlohmann::json{{"count",total},{"platforms",stats}};
        }
    }
    const nlohmann::json ai=ai::eventAiService::getInstance().get(card.value("id",std::string()));
    if(ai.is_object() && !ai.empty()){ card["ai"]=ai; }
    return card;
}

nlohmann::json eventsBuilder::buildTopList(int perPlatform)const{
    struct rankedCard{ int rank; nlohmann::json card; };
    std::vector<rankedCard> cards;
    std::unordered_map<std::string,std::size_t> seen;
    const std::vector<std::pair<std::string,int>> entries=currentTopEntries(perPlatform);
    for(const auto& [id,rank]:entries){
        const auto found=seen.find(id);
        if(found!=seen.end()){
            if(rank<cards[found->second].rank){
                cards[found->second].rank=rank;
                cards[found->second].card["topRank"]=rank;
                cards[found->second].card["rank"]=rank;
            }
            continue;
        }
        nlohmann::json item;
        if(eventManager::getInstance().find(id,item)!=ReturnStatus::ok){ continue; }
        nlohmann::json card=buildCard(item);
        if(!card.is_object() || card.value("title",std::string()).empty()){ continue; }
        card["topRank"]=rank;
        card["rank"]=rank;   // 当前快照排名（不是「最后一次见到的排名」）
        seen[id]=cards.size();
        cards.push_back({rank,std::move(card)});
    }
    std::stable_sort(cards.begin(),cards.end(),[](const rankedCard& left,const rankedCard& right){
        return left.rank<right.rank;
    });
    nlohmann::json result=nlohmann::json::array();
    for(auto& entry:cards){ result.push_back(std::move(entry.card)); }
    return result;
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
    // 议题演化与关联事件只进详情，不进列表。
    card["timeline"]=buildTimeline(item);
    card["related"]=buildRelated(item);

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
    // 评论分析持久化的洞察（模型版或规则降级版）；该事件尚未分析过时不返回该字段。
    const nlohmann::json commentInsight=analysisManager::getInstance().getCommentInsight(eventId);
    if(commentInsight.is_object() && !commentInsight.empty()){ card["commentInsight"]=commentInsight; }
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
