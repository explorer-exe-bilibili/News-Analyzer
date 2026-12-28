#include "ai/eventAi.h"

#include<algorithm>
#include<atomic>
#include<chrono>
#include<ctime>
#include<filesystem>
#include<map>
#include<fstream>
#include<sstream>
#include<string>
#include<utility>
#include<vector>

#include<spdlog/spdlog.h>

#include "ai/aiClient.h"
#include "ai/promptStore.h"
#include "builder/eventsBuilder.h"
#include "core/base.h"
#include "core/config.h"
#include "event/eventManager.h"
#include "util/titleAnalyzer.h"

namespace ai{
namespace{

int configInt(const std::string& key,int fallback){
    const std::string text=core::Config::getInstance().get(key).toString();
    if(text.empty()){ return fallback; }
    try{ return std::stoi(text); }
    catch(...){ return fallback; }
}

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

/** @brief 按 UTF-8 字节边界截断，避免把中文切坏；limit 按字节算。 */
std::string cutText(const std::string& text,std::size_t limit){
    if(text.size()<=limit){ return text; }
    std::size_t end=limit;
    while(end>0 && (static_cast<unsigned char>(text[end])&0xC0)==0x80){ --end; }
    return text.substr(0,end);
}

std::string fieldText(const nlohmann::json& object,const char* key){
    const auto value=object.find(key);
    return (value!=object.end() && value->is_string())?value->get<std::string>():std::string();
}

std::string joinStrings(const nlohmann::json& array,const std::string& separator){
    std::string text;
    if(!array.is_array()){ return text; }
    for(const auto& item:array){
        if(!item.is_string()){ continue; }
        if(!text.empty()){ text+=separator; }
        text+=item.get<std::string>();
    }
    return text;
}

std::string eventPath(){
    std::error_code ec;
    const auto directory=std::filesystem::path(core::dataPath)/"ai";
    std::filesystem::create_directories(directory,ec);
    return (directory/"eventInsights.json").string();
}

std::string systemPrompt(){
    return prompts::load("event_ai_system.md",
        "你是中文舆情分析助手。根据给定的事件信息，输出严格的 JSON 对象，不要 markdown、不要解释文字。"
        "字段：headline（一句话标题，24 字以内）、summary（事件概述，120 字以内）、"
        "insights（字符串数组，3 条研判）、suggestions（字符串数组，3 条应对建议）、"
        "confidence（0 到 100 的整数，表示你对研判的把握）、responseWindow（字符串，如 24 小时）。"
        "信息不足时 confidence 要给低分，并说明是基于现有标题信息的判断。只输出这个 JSON。");
}

std::string buildUserPrompt(const nlohmann::json& item,int rank,const analysis::titleReport& report){
    const std::string title=fieldText(item,"title");
    const std::string summary=fieldText(item,"summary");
    const std::string category=report.category;
    std::string keywords;
    for(std::size_t i=0;i<report.keywords.size();++i){ if(i){ keywords+="、"; } keywords+=report.keywords[i]; }
    const bool hasPlatforms=item.contains("platforms") && item["platforms"].is_array();
    const std::string platforms=hasPlatforms?joinStrings(item["platforms"],"、"):std::string();
    const std::string firstSeen=fieldText(item,"firstSeen");
    const std::string lastSeen=fieldText(item,"lastSeen");

    std::map<std::string,std::string> values;
    values["title"]=title;
    values["summary"]=summary;
    values["category"]=category;
    values["keywords"]=keywords;
    values["platforms"]=platforms;
    values["rank"]=rank>0?std::to_string(rank):std::string();
    values["firstSeen"]=firstSeen;
    values["lastSeen"]=lastSeen;
    values["summary_line"]=summary.empty()?std::string():"摘要："+summary+"\n";
    values["category_line"]=category.empty()?std::string():"分类："+category+"\n";
    values["keywords_line"]=keywords.empty()?std::string():"关键词："+keywords+"\n";
    values["platforms_line"]=!hasPlatforms?std::string():"平台："+platforms+"\n";
    values["rank_line"]=rank>0?"最新排名：#"+std::to_string(rank)+"\n":std::string();
    values["first_seen_line"]=firstSeen.empty()?std::string():"首次出现："+firstSeen+"\n";
    values["last_seen_line"]=lastSeen.empty()?std::string():"最近出现："+lastSeen+"\n";

    // 文件缺失/为空时回退到与旧版完全一致的行式默认提示（不依赖模板变量）。
    const std::string legacy="事件信息：\n标题："+title+"\n"+
        values["summary_line"]+values["category_line"]+values["keywords_line"]+values["platforms_line"]+
        values["rank_line"]+values["first_seen_line"]+values["last_seen_line"];
    const std::string loaded=prompts::load("event_ai_user.md","");
    if(loaded.empty()){ return legacy; }
    return prompts::render(loaded,values);
}

bool validateInsight(nlohmann::json& doc){
    if(!doc.is_object()){ return false; }
    if(!doc.contains("headline") || !doc["headline"].is_string()){ return false; }
    if(doc["headline"].get<std::string>().empty()){ return false; }
    if(!doc.contains("summary") || !doc["summary"].is_string()){ return false; }
    if(doc["summary"].get<std::string>().empty()){ return false; }
    for(const char* key:{"insights","suggestions"}){
        if(!doc.contains(key) || !doc[key].is_array() || doc[key].empty()){ return false; }
        for(const auto& entry:doc[key]){ if(!entry.is_string() || entry.get<std::string>().empty()){ return false; } }
    }
    if(!doc.contains("confidence") || !doc["confidence"].is_number()){ return false; }
    double confidence=doc["confidence"].get<double>();
    confidence=std::max(0.0,std::min(100.0,confidence));
    doc["confidence"]=static_cast<int>(confidence+0.5);
    if(!doc.contains("responseWindow") || !doc["responseWindow"].is_string() ||
       doc["responseWindow"].get<std::string>().empty()){
        doc["responseWindow"]="24 小时";
    }
    return true;
}

nlohmann::json ruleFallback(const nlohmann::json& item,int rank,const analysis::titleReport& report){
    const std::string title=fieldText(item,"title");
    nlohmann::json out;
    out["headline"]=cutText(title,72);
    const std::string summary=fieldText(item,"summary");
    out["summary"]=summary.empty()?cutText(title,360):cutText(summary,360);
    nlohmann::json insights=nlohmann::json::array();
    std::string platformText="热榜";
    if(item.contains("platforms") && item["platforms"].is_array()){ platformText=joinStrings(item["platforms"],"、"); }
    {
        std::string line=platformText+" 出现该事件";
        if(rank>0){ line+="，最新排名 #"+std::to_string(rank); }
        line+="。";
        insights.push_back(std::move(line));
    }
    if(!report.keywords.empty()){
        std::string keywords;
        for(std::size_t i=0;i<report.keywords.size();++i){ if(i){ keywords+="、"; } keywords+=report.keywords[i]; }
        insights.push_back("标题关键词："+keywords+"。");
    }
    insights.push_back("本条为规则模板降级结果，AI 研判暂不可用。");
    out["insights"]=std::move(insights);
    out["suggestions"]=nlohmann::json::array({"持续关注该事件的排名变化与平台扩散。","结合评论语料核实情绪与立场，重要结论需人工复核。"});
    out["confidence"]=30;
    out["responseWindow"]="24 小时";
    out["source"]="rules";
    out["generatedAt"]=nowString();
    return out;
}

}  // namespace

eventAiService& eventAiService::getInstance(){
    static eventAiService instance;
    return instance;
}

void eventAiService::init(){
    {
        std::lock_guard<std::mutex> lock(mtx);
        items.clear();
        queue.clear();
        inQueue.clear();
    }
    const std::string path=eventPath();
    std::ifstream input(path,std::ios::binary);
    if(input.is_open()){
        std::string text((std::istreambuf_iterator<char>(input)),std::istreambuf_iterator<char>());
        auto doc=nlohmann::json::parse(text,nullptr,false);
        if(!doc.is_discarded() && doc.is_object() && doc.contains("items") && doc["items"].is_object()){
            std::lock_guard<std::mutex> lock(mtx);
            for(auto it=doc["items"].begin();it!=doc["items"].end();++it){
                if(it.value().is_object()){ items[it.key()]=it.value(); }
            }
            spdlog::info("事件 AI 缓存已载入：{} 条（{}）",items.size(),path);
        }
        else{
            spdlog::warn("事件 AI 缓存文件格式异常，将忽略：{}",path);
        }
    }
    modelName=aiClient::getInstance().model();
    loaded=true;
    if(!aiClient::getInstance().enabled()){
        spdlog::warn("事件 AI 未启用（aiClient::enabled()=false）：检查 AIBaseUrl 与 AIKeyEnv 指向的环境变量");
    }
}

void eventAiService::start(){
    if(running.exchange(true)){ return; }
    const int configured=configInt("AIEventConcurrency",15);
    concurrency=std::max(1,std::min(32,configured));
    workers.clear();
    workers.reserve(static_cast<std::size_t>(concurrency));
    for(int i=0;i<concurrency;++i){
        workers.emplace_back([this](){
            while(true){
                std::string eventId;
                {
                    std::unique_lock<std::mutex> lock(mtx);
                    wakeCv.wait(lock,[this]{ return !running.load() || !queue.empty(); });
                    if(!running.load()){ return; }
                    if(queue.empty()){ continue; }
                    eventId=queue.front();
                    queue.pop_front();
                    ++runningCount;
                }
                nlohmann::json insight;
                bool ok=false;
                try{ ok=requestInsight(eventId,insight); }
                catch(const std::exception& error){ spdlog::error("事件 AI 生成异常 {}: {}",eventId,error.what()); }
                {
                    std::lock_guard<std::mutex> lock(mtx);
                    --runningCount;
                    if(ok){ items[eventId]=insight; }
                    inQueue.erase(eventId);
                    lastUpdated=nowString();
                }
                if(ok){ save(); }
            }
        });
    }
    spdlog::info("事件 AI 后台线程已启动：并发 {}，TopN {}",concurrency,configInt("AIEventTopN",20));
}

void eventAiService::stop(){
    if(!running.exchange(false)){ return; }
    {
        std::lock_guard<std::mutex> lock(mtx);
    }
    wakeCv.notify_all();
    for(auto& thread:workers){ if(thread.joinable()){ thread.join(); } }
    workers.clear();
    save();
}

void eventAiService::schedule(){
    if(!aiClient::getInstance().enabled()){ return; }
    const int topN=configInt("AIEventTopN",60);
    if(topN==0){ return; }

    // 候选固定为当前快照各平台前 10（也就是 /api/events 的严格过滤集合），AIEventTopN 再截前 N。
    const nlohmann::json cards=builder::eventsBuilder::getInstance().buildTopList(10);
    std::vector<std::string> round;
    if(cards.is_array()){
        for(const auto& card:cards){
            if(!card.is_object()){ continue; }
            const std::string id=card.value("id",std::string());
            if(id.empty()){ continue; }
            round.push_back(id);
            if(topN>0 && static_cast<int>(round.size())>=topN){ break; }
        }
    }

    {
        std::lock_guard<std::mutex> lock(mtx);
        roundIds=round;
        for(const auto& id:roundIds){
            const auto cached=items.find(id);
            if(cached!=items.end() && cached->second.value("source",std::string())=="model"){ continue; }
            if(inQueue.find(id)!=inQueue.end()){ continue; }
            queue.push_back(id);
            inQueue.insert(id);
        }
        const int queuedNow=static_cast<int>(queue.size());
        wakeCv.notify_all();
        spdlog::info("事件 AI 排队：本轮 {} 个候选（TopN {}），当前队列 {} 个",roundIds.size(),topN,queuedNow);
    }
}

nlohmann::json eventAiService::get(const std::string& eventId) const{
    std::lock_guard<std::mutex> lock(mtx);
    const auto found=items.find(eventId);
    if(found==items.end()){ return nlohmann::json(); }
    return found->second;
}

bool eventAiService::requestInsight(const std::string& eventId,nlohmann::json& out){
    nlohmann::json item;
    if(eventManager::getInstance().find(eventId,item)!=ReturnStatus::ok){ return false; }
    const std::string title=fieldText(item,"title");
    if(title.empty()){ return false; }
    int rank=0;
    const auto history=item.find("rankHistory");
    if(history!=item.end() && history->is_array() && !history->empty()){
        const auto& last=history->back();
        if(last.is_object()){ rank=last.value("rank",0); }
    }
    const analysis::titleReport report=analysis::titleAnalyzer::analyze(title);

    nlohmann::json messages=nlohmann::json::array();
    messages.push_back(nlohmann::json{{"role","system"},{"content",systemPrompt()}});
    messages.push_back(nlohmann::json{{"role","user"},{"content",buildUserPrompt(item,rank,report)}});

    const chatResult result=aiClient::getInstance().chat(messages,900,0.4);
    if(result.ok){
        nlohmann::json doc;
        if(extractJson(result.content,doc) && validateInsight(doc)){
            doc["source"]="model";
            doc["generatedAt"]=nowString();
            doc.erase("model");
            out=std::move(doc);
            spdlog::info("事件 AI 生成成功：{}（{} ms）",eventId,result.latencyMs);
            return true;
        }
        spdlog::warn("事件 AI 返回内容不是合法研判 JSON：{}",eventId);
    }
    else{
        spdlog::warn("事件 AI 调用失败（{}）：{}",eventId,result.error);
    }

    // 模型不可用/解析失败：写规则模板版（source=rules），下次 schedule 还会自动重试。
    out=ruleFallback(item,rank,report);
    spdlog::warn("事件 AI 降级为规则模板：{}",eventId);
    return true;
}

nlohmann::json eventAiService::progress() const{
    nlohmann::json out;
    {
        std::lock_guard<std::mutex> lock(mtx);
        int done=0;
        int degraded=0;
        for(const auto& id:roundIds){
            const auto found=items.find(id);
            if(found==items.end()){ continue; }
            if(found->second.value("source",std::string())=="model"){ ++done; }
            else{ ++degraded; }
        }
        int waiting=0;
        for(const auto& id:queue){
            if(std::find(roundIds.begin(),roundIds.end(),id)!=roundIds.end()){ ++waiting; }
        }
        out["enabled"]=aiClient::getInstance().enabled();
        out["model"]=aiClient::getInstance().model();
        out["topN"]=configInt("AIEventTopN",60);
        out["total"]=static_cast<int>(roundIds.size());
        out["done"]=done;
        out["degraded"]=degraded;
        out["running"]=runningCount.load();
        out["pending"]=waiting;
        out["failed"]=std::max(0,static_cast<int>(roundIds.size())-done-degraded-waiting-runningCount.load());
        out["updatedAt"]=lastUpdated;
    }
    return out;
}

void eventAiService::clear(){
    {
        std::lock_guard<std::mutex> lock(mtx);
        items.clear();
        queue.clear();
        inQueue.clear();
        roundIds.clear();
    }
    save();
}

void eventAiService::save(){
    std::string documentText;
    {
        std::lock_guard<std::mutex> lock(mtx);
        nlohmann::json document;
        document["model"]=modelName;
        document["updatedAt"]=nowString();
        document["items"]=items;
        documentText=document.dump();
    }
    const std::string path=eventPath();
    const std::string temporary=path+".tmp";
    {
        std::ofstream file(temporary,std::ios::binary|std::ios::trunc);
        if(!file.is_open()){ spdlog::warn("事件 AI 缓存写入失败: {}",temporary); return; }
        file<<documentText;
        if(!file){ spdlog::warn("事件 AI 缓存写入中断: {}",temporary); return; }
    }
    std::error_code ec;
    std::filesystem::rename(temporary,path,ec);
    if(ec){ spdlog::warn("事件 AI 缓存替换失败: {} ({})",path,ec.message()); }
}

}  // namespace ai
