#include "builder/reportService.h"

#include<algorithm>
#include<chrono>
#include<ctime>
#include<filesystem>
#include<fstream>
#include<string>
#include<vector>

#include<spdlog/spdlog.h>

#include "ai/aiClient.h"
#include "ai/reportAnalyst.h"
#include "builder/eventsBuilder.h"
#include "builder/keywordsBuilder.h"
#include "builder/overviewBuilder.h"
#include "core/base.h"

namespace builder{
namespace{

std::string nowString(){
    const std::time_t now=std::time(nullptr);
    std::tm tm{};
#ifdef _WIN32
    localtime_s(&tm,&now);
#else
    localtime_r(&now,&tm);
#endif
    char buffer[96]={};
    std::snprintf(buffer,sizeof(buffer),"%04d-%02d-%02d %02d:%02d:%02d",tm.tm_year+1900,tm.tm_mon+1,
                  tm.tm_mday,tm.tm_hour,tm.tm_min,tm.tm_sec);
    return std::string(buffer);
}

std::string twoDigit(int value){
    char buffer[8]={};
    std::snprintf(buffer,sizeof(buffer),"%02d",value);
    return std::string(buffer);
}

std::string weekdayName(int weekday){
    static const char* names[]={"星期日","星期一","星期二","星期三","星期四","星期五","星期六"};
    if(weekday<0 || weekday>6){ return {}; }
    return names[weekday];
}

std::string reportsPath(){
    return (std::filesystem::path(core::dataPath)/"reports.json").string();
}

std::string titleFor(const std::string& range){
    return range=="24h"?"今日舆情日报":"舆情态势专题简报";
}

std::string periodFor(const std::string& range){
    if(range=="7d"){ return "近 7 天"; }
    if(range=="30d"){ return "近 30 天"; }
    return "近 24 小时";
}

std::string joinTopEvents(const nlohmann::json& events){
    std::string text;
    int count=0;
    if(events.is_array()){
        for(const auto& event:events){
            if(!event.is_object() || count>=3){ continue; }
            const std::string title=event.value("title",std::string());
            if(title.empty()){ continue; }
            ++count;
            if(!text.empty()){ text+="\n"; }
            text+=" "+std::to_string(count)+". "+title;
            const int rank=event.value("rank",0);
            if(rank>0){ text+="（#"+std::to_string(rank)+"）"; }
            if(event.contains("sources") && event["sources"].is_array()){
                text+=" ";
                for(const auto& source:event["sources"]){
                    if(source.is_string()){ text+=source.get<std::string>()+" "; }
                }
            }
        }
    }
    return text;
}

std::string joinKeywords(const nlohmann::json& keywords){
    std::string text;
    int count=0;
    if(keywords.is_array()){
        for(const auto& keyword:keywords){
            if(!keyword.is_object() || count>=8){ continue; }
            const std::string word=keyword.value("word",std::string());
            if(word.empty()){ continue; }
            ++count;
            if(!text.empty()){ text+="、"; }
            text+=word;
        }
    }
    return text;
}

}  // namespace

reportService& reportService::getInstance(){
    static reportService instance;
    return instance;
}

void reportService::init(){
    {
        std::lock_guard<std::mutex> lock(mtx);
        items=nlohmann::json::array();
        sequence=0;
    }
    const std::string path=reportsPath();
    std::ifstream input(path,std::ios::binary);
    if(input.is_open()){
        std::string text((std::istreambuf_iterator<char>(input)),std::istreambuf_iterator<char>());
        auto doc=nlohmann::json::parse(text,nullptr,false);
        if(!doc.is_discarded() && doc.is_object() && doc.contains("items") && doc["items"].is_array()){
            std::lock_guard<std::mutex> lock(mtx);
            items=doc["items"];
            sequence=static_cast<int>(items.size());
            spdlog::info("简报归档已载入：{} 条（{}）",items.size(),path);
        }
        else if(!doc.is_discarded() && doc.is_array()){
            std::lock_guard<std::mutex> lock(mtx);
            items=doc;
            sequence=static_cast<int>(items.size());
            spdlog::info("简报归档已载入：{} 条（旧格式数组）",items.size());
        }
        else{
            spdlog::warn("简报归档文件格式异常，将忽略：{}",path);
        }
    }
    loaded=true;
}

nlohmann::json reportService::list() const{
    std::lock_guard<std::mutex> lock(mtx);
    return items;
}

ReturnStatus reportService::generate(const nlohmann::json& request,nlohmann::json& out,std::string& error){
    std::string range="24h";
    if(request.is_object() && request.contains("range")){
        if(!request["range"].is_string()){ error="range 必须是字符串（24h / 7d / 30d）"; return ReturnStatus::error; }
        range=request["range"].get<std::string>();
    }
    if(range!="24h" && range!="7d" && range!="30d"){
        error="range 只支持 24h / 7d / 30d";
        return ReturnStatus::error;
    }

    nlohmann::json overview;
    nlohmann::json events;
    nlohmann::json keywords;
    try{
        overview=overviewBuilder::getInstance().build(range);
        events=eventsBuilder::getInstance().buildTopList(10);
        keywords=keywordsBuilder::getInstance().build(range);
    }
    catch(const std::exception& exception){
        error=std::string("取数失败: ")+exception.what();
        return ReturnStatus::error;
    }

    const std::time_t now=std::time(nullptr);
    std::tm tm{};
#ifdef _WIN32
    localtime_s(&tm,&now);
#else
    localtime_r(&now,&tm);
#endif
    const std::string date=std::to_string(tm.tm_mon+1)+"月"+std::to_string(tm.tm_mday)+"日";
    const std::string dateShort=twoDigit(tm.tm_mon+1)+"/"+twoDigit(tm.tm_mday);
    const std::string day=std::to_string(tm.tm_year+1900)+twoDigit(tm.tm_mon+1)+twoDigit(tm.tm_mday);
    const std::string generatedAt=nowString();

    const int volume=overview.value("volume",0);
    const int active=overview.value("active",0);
    const int activeTop10=overview.value("activeTop10",active);
    const int positive=overview.value("positive",0);
    const int neutral=overview.value("neutral",0);
    const int negative=overview.value("negative",0);
    const int health=overview.value("health",0);

    std::string topTitle;
    if(events.is_array()){
        for(const auto& event:events){
            if(event.is_object()){
                topTitle=event.value("title",std::string());
                if(!topTitle.empty()){ break; }
            }
        }
    }

    std::string summary="本期监测到热榜话题 "+std::to_string(volume)+" 条，当前快照 Top10 事件 "+std::to_string(activeTop10)+" 个（过滤前活跃议题 "+std::to_string(active)+" 个）；"
                       "标题情感倾向为正面 "+std::to_string(positive)+"%、中立 "+std::to_string(neutral)+"%、负面 "+std::to_string(negative)+"%；"
                       "综合健康度 "+std::to_string(health)+"（"+overview.value("healthLabel",std::string())+"）。";
    if(!topTitle.empty()){ summary+="当前热度最高的事件为《"+topTitle+"》。"; }

    nlohmann::json sections=nlohmann::json::array();
    sections.push_back(nlohmann::json{{"title","核心结论"},{"text",summary}});
    const std::string topEventsText=joinTopEvents(events);
    if(!topEventsText.empty()){
        sections.push_back(nlohmann::json{{"title","重点事件"},{"text",topEventsText}});
    }
    const std::string keywordsText=joinKeywords(keywords);
    if(!keywordsText.empty()){
        sections.push_back(nlohmann::json{{"title","高频关键词"},{"text",keywordsText}});
    }
    sections.push_back(nlohmann::json{{"title","关注建议"},{"text","建议持续关注排名靠前事件的排名变化与平台扩散，并结合评论语料核实情绪与立场；模型研判结论需经人工复核。"}});

    // ---- AI 舆情简报：全量数据包 -> 严格 JSON -> 校验；任何失败都回退上面的模板 ----
    nlohmann::json aiFields=nlohmann::json::object();
    bool aiGenerated=false;
    if(ai::reportAnalyst::getInstance().enabled()){
        try{
            const nlohmann::json data=ai::reportAnalyst::getInstance().buildData(range,titleFor(range),periodFor(range),
                generatedAt,overview,events,keywords);
            nlohmann::json document;
            std::string aiError;
            long long aiLatencyMs=0;
            if(ai::reportAnalyst::getInstance().analyze(data,document,aiError,&aiLatencyMs)){
                aiFields=ai::reportAnalyst::reportFields(document,ai::aiClient::getInstance().model());
                aiGenerated=true;
                spdlog::info("AI 舆情简报生成成功：来源 model，模型 {}，耗时 {} ms，TopEvents {} 个，评论事件 {} 个",
                              aiFields.value("model",std::string()),aiLatencyMs,data["topEvents"].size(),
                              data["commentCoverage"].value("eventsWithComments",0));
            }
            else{
                spdlog::warn("AI 舆情简报生成失败，回退模板：{}",aiError);
            }
        }
        catch(const std::exception& exception){
            spdlog::warn("AI 舆情简报数据组装异常，回退模板：{}",exception.what());
        }
    }
    else{
        spdlog::info("AI 舆情简报未启用（AIReportEnabled=false 或 AI 未配置），使用模板汇总");
    }

    nlohmann::json report;
    {
        std::lock_guard<std::mutex> lock(mtx);
        ++sequence;
        report["id"]="r-"+day+"-"+twoDigit(sequence%100)+"-"+std::to_string(sequence);
        report["title"]=titleFor(range);
        report["period"]=periodFor(range);
        report["status"]="已生成";
        report["date"]=date;
        report["dateShort"]=dateShort;
        report["weekday"]=weekdayName(tm.tm_wday);
        report["issue"]=std::to_string(sequence);
        report["range"]=range;
        report["createdAt"]=nowString();
        if(aiGenerated){
            report["summary"]=aiFields.value("summary",summary);
            report["sections"]=aiFields.value("sections",sections);
            report["headline"]=aiFields.value("headline",std::string());
            report["keySignals"]=aiFields.value("keySignals",nlohmann::json::array());
            report["suggestions"]=aiFields.value("suggestions",nlohmann::json::array());
            report["citedEventIds"]=aiFields.value("citedEventIds",nlohmann::json::array());
            report["dataGaps"]=aiFields.value("dataGaps",nlohmann::json::array());
            report["source"]="model";
            report["model"]=aiFields.value("model",std::string());
        }
        else{
            report["summary"]=summary;
            report["sections"]=sections;
            report["source"]="rules";
        }
        report["generatedAt"]=generatedAt;
        items.insert(items.begin(),report);
        if(items.size()>200){ items.erase(items.size()-1); }
        out=report;
    }
    save();
    spdlog::info("简报已生成并归档：{} {}（{}，来源 {}）",report.value("id",std::string()),titleFor(range),range,report.value("source",std::string()));
    return ReturnStatus::ok;
}

void reportService::save(){
    nlohmann::json document;
    {
        std::lock_guard<std::mutex> lock(mtx);
        document["updatedAt"]=nowString();
        document["items"]=items;
    }
    const std::string path=reportsPath();
    std::error_code ec;
    const auto parent=std::filesystem::path(path).parent_path();
    if(!parent.empty()){ std::filesystem::create_directories(parent,ec); }
    const std::string temporary=path+".tmp";
    {
        std::ofstream file(temporary,std::ios::binary|std::ios::trunc);
        if(!file.is_open()){ spdlog::warn("简报归档写入失败: {}",temporary); return; }
        file<<document.dump();
        if(!file){ spdlog::warn("简报归档写入中断: {}",temporary); return; }
    }
    std::filesystem::rename(temporary,path,ec);
    if(ec){ spdlog::warn("简报归档替换失败: {} ({})",path,ec.message()); }
}

}  // namespace builder
