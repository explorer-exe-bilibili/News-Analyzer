#include "event/eventManager.h"

#include <algorithm>
#include <cerrno>
#include <cstdio>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <sstream>
#include <string>
#include <utility>

#include <spdlog/spdlog.h>

#include "core/base.h"
#include "util/titleMatcher.h"

namespace{

constexpr int kActiveDays=3;   // 相似度只和最近 3 天出现过的事件比较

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

std::string todayKey(){
    const std::time_t now=std::time(nullptr);
    std::tm tm{};
#ifdef _WIN32
    localtime_s(&tm,&now);
#else
    localtime_r(&now,&tm);
#endif
    char buffer[48]={};
    std::snprintf(buffer,sizeof(buffer),"%04d%02d%02d",tm.tm_year+1900,tm.tm_mon+1,tm.tm_mday);
    return std::string(buffer);
}

std::time_t parseTime(const std::string& text){
    if(text.empty()){ return 0; }
    std::tm tm{};
    std::istringstream stream(text);
    stream>>std::get_time(&tm,"%Y-%m-%d %H:%M:%S");
    if(stream.fail()){ return 0; }
    tm.tm_isdst=-1;
    return std::mktime(&tm);
}

std::string padded(int value,int width){
    std::ostringstream stream;
    stream<<std::setw(width)<<std::setfill('0')<<value;
    return stream.str();
}

std::string eventsFilePath(){
    return (std::filesystem::path(core::dataPath)/"events.json").string();
}

void appendDuplicateLog(const std::string& title,const std::string& candidateId,double score){
    if(core::dataPath.empty()){ return; }
    const std::string path=(std::filesystem::path(core::dataPath)/"duplicates.log").string();
    std::ofstream file(path,std::ios::app);
    if(!file.is_open()){ return; }
    file<<nowString()<<"\t"<<score<<"\t"<<candidateId<<"\t"<<title<<"\n";
}

}  // namespace

eventManager& eventManager::getInstance(){
    static eventManager instance;
    return instance;
}

std::string eventManager::nextIdLocked(){
    const std::string date=todayKey();
    if(date!=idDate){ idDate=date; idSequence=0; }
    ++idSequence;
    return "e-"+date+"-"+padded(idSequence,3);
}

ingestResult eventManager::ingest(const std::string& rawTitle,const std::string& platform,int rank,
                                   const std::string& time,std::string& eventId){
    if(rawTitle.empty()){ return ingestResult::error; }
    const std::string key=matcher::normalize(rawTitle);
    if(key.empty()){ return ingestResult::error; }
    const std::string stamp=time.empty()?nowString():time;

    std::lock_guard<std::mutex> lock(mtx);

    // 1. 归一化别名精确命中（同一标题跨平台最省）
    if(const auto alias=aliasIndex.find(key); alias!=aliasIndex.end()){
        if(const auto found=eventMap.find(alias->second); found!=eventMap.end()){
            found->second->touch(platform,rank,stamp);
            found->second->addAlias(rawTitle);
            eventId=found->first;
            return ingestResult::updated;
        }
    }

    // 2. 相似度：只和活跃事件比，0.90 以上直接合并，0.60~0.90 记日志等人工
    double best=0.0;
    std::string bestId;
    const std::time_t now=std::time(nullptr);
    for(const auto& [id,item]:eventMap){
        const std::time_t last=parseTime(item->getLastSeen());
        if(last>0 && std::difftime(now,last)>kActiveDays*86400.0){ continue; }
        for(const auto& known:item->getAliases()){
            const double score=matcher::similarity(rawTitle,known);
            if(score>best){ best=score; bestId=id; }
        }
    }
    if(!bestId.empty() && best>=matcher::threshold::autoMerge){
        auto& target=eventMap[bestId];
        target->touch(platform,rank,stamp);
        target->addAlias(rawTitle);
        aliasIndex[key]=bestId;
        eventId=bestId;
        spdlog::debug("事件合并 {:.2f}: {} -> {}",best,rawTitle,bestId);
        return ingestResult::updated;
    }
    if(!bestId.empty() && best>=matcher::threshold::suspect){
        appendDuplicateLog(rawTitle,bestId,best);
    }

    // 3. 新建
    eventId=nextIdLocked();
    auto created=std::make_unique<event>();
    created->setId(eventId);
    created->setTitle(rawTitle);
    created->touch(platform,rank,stamp);
    aliasIndex[key]=eventId;
    eventMap[eventId]=std::move(created);
    return ingestResult::created;
}

nlohmann::json eventManager::list(int withinDays) const{
    std::lock_guard<std::mutex> lock(mtx);
    nlohmann::json result=nlohmann::json::array();
    const std::time_t now=std::time(nullptr);
    for(const auto& [id,item]:eventMap){
        if(withinDays>0){
            const std::time_t last=parseTime(item->getLastSeen());
            if(last>0 && std::difftime(now,last)>withinDays*86400.0){ continue; }
        }
        result.push_back(item->build());
    }
    return result;
}

ReturnStatus eventManager::find(const std::string& eventId,nlohmann::json& out) const{
    std::lock_guard<std::mutex> lock(mtx);
    const auto found=eventMap.find(eventId);
    if(found==eventMap.end()){ return ReturnStatus::notFound; }
    out=found->second->build();
    return ReturnStatus::ok;
}

ReturnStatus eventManager::merge(const std::string& keepId,const std::string& dropId){
    if(keepId.empty() || dropId.empty() || keepId==dropId){ return ReturnStatus::error; }
    std::lock_guard<std::mutex> lock(mtx);
    const auto keep=eventMap.find(keepId);
    const auto drop=eventMap.find(dropId);
    if(keep==eventMap.end() || drop==eventMap.end()){ return ReturnStatus::notFound; }
    keep->second->mergeFrom(*drop->second);
    for(auto& [alias,id]:aliasIndex){ if(id==dropId){ id=keepId; } }
    eventMap.erase(drop);
    spdlog::info("事件合并: {} + {} -> {}",keepId,dropId,keepId);
    return ReturnStatus::ok;
}

ReturnStatus eventManager::bindCorpus(const std::string& eventId,const std::string& batchId){
    if(eventId.empty() || batchId.empty()){ return ReturnStatus::error; }
    std::lock_guard<std::mutex> lock(mtx);
    const auto found=eventMap.find(eventId);
    if(found==eventMap.end()){ return ReturnStatus::notFound; }
    found->second->addCorpusId(batchId);
    return ReturnStatus::ok;
}

bool eventManager::load(){
    std::lock_guard<std::mutex> lock(mtx);
    const std::string path=eventsFilePath();
    std::ifstream file(path,std::ios::binary);
    if(!file.is_open()){ spdlog::info("events.json 不存在，从空事件库开始: {}",path); return false; }
    nlohmann::json document=nlohmann::json::parse(file,nullptr,false);
    if(document.is_discarded() || !document.is_object()){ spdlog::warn("events.json 解析失败: {}",path); return false; }
    const auto events=document.find("events");
    if(events==document.end() || !events->is_array()){ return false; }

    eventMap.clear();
    aliasIndex.clear();
    const std::string today=todayKey();
    idDate=today;
    idSequence=0;
    for(const auto& item:*events){
        event loaded=event::fromJson(item);
        if(loaded.getId().empty()){ continue; }
        for(const auto& alias:loaded.getAliases()){
            const std::string key=matcher::normalize(alias);
            if(!key.empty()){ aliasIndex[key]=loaded.getId(); }
        }
        const std::string prefix="e-"+today+"-";
        if(loaded.getId().rfind(prefix,0)==0){
            try{ idSequence=std::max(idSequence,std::stoi(loaded.getId().substr(prefix.size()))); }
            catch(...){ }
        }
        eventMap[loaded.getId()]=std::make_unique<event>(std::move(loaded));
    }
    spdlog::info("事件库已载入: {} 个事件",eventMap.size());
    return true;
}

bool eventManager::save() const{
    nlohmann::json document;
    {
        std::lock_guard<std::mutex> lock(mtx);
        document["version"]=1;
        document["savedAt"]=nowString();
        nlohmann::json events=nlohmann::json::array();
        for(const auto& [id,item]:eventMap){ events.push_back(item->build()); }
        document["events"]=events;
    }

    const std::string path=eventsFilePath();
    std::error_code ec;
    const auto parent=std::filesystem::path(path).parent_path();
    if(!parent.empty()){ std::filesystem::create_directories(parent,ec); }

    const std::string temporary=path+".tmp";
    {
        std::ofstream file(temporary,std::ios::binary|std::ios::trunc);
        if(!file.is_open()){ spdlog::warn("events.json 写入失败: {}",temporary); return false; }
        file<<document.dump();
        if(!file){ spdlog::warn("events.json 写入中断: {}",temporary); return false; }
    }
    std::filesystem::rename(temporary,path,ec);
    if(ec){ spdlog::warn("events.json 替换失败: {} ({})",path,ec.message()); return false; }
    return true;
}

size_t eventManager::size() const{
    std::lock_guard<std::mutex> lock(mtx);
    return eventMap.size();
}

void eventManager::clear(){
    std::lock_guard<std::mutex> lock(mtx);
    eventMap.clear();
    aliasIndex.clear();
    idSequence=0;
}
