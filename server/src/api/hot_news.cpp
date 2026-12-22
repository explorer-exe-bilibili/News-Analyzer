#include "api/hot_news.h"

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <string>
#include <utility>
#include <vector>

#include <httplib.h>
#include <spdlog/spdlog.h>

#include "core/base.h"
#include "core/config.h"
#include "util/titleAnalyzer.h"

namespace api{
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

std::time_t parseTime(const std::string& text){
    if(text.empty()){ return 0; }
    std::tm tm{};
    std::istringstream stream(text);
    stream>>std::get_time(&tm,"%Y-%m-%d %H:%M:%S");
    if(stream.fail()){ return 0; }
    tm.tm_isdst=-1;
    return std::mktime(&tm);
}

/**
 * @brief 距离下一个本地整点（hh:00:00）的秒数，含 +1 秒偏移。
 * 偏 1 秒是为了让整点快照的 updatedAt 落在 hh:00:0x，而不是 hh:59:59。
 */
/** @brief 两个时间戳是否落在同一个本地整点小时（用于同小时 history 只留最后一条）。 */
bool sameLocalHour(std::time_t left,std::time_t right){
    std::tm l{};
    std::tm r{};
#ifdef _WIN32
    localtime_s(&l,&left);
    localtime_s(&r,&right);
#else
    localtime_r(&left,&l);
    localtime_r(&right,&r);
#endif
    return l.tm_year==r.tm_year && l.tm_mon==r.tm_mon && l.tm_mday==r.tm_mday && l.tm_hour==r.tm_hour;
}

long long secondsToNextHour(){
    const std::time_t now=std::time(nullptr);
    std::tm tm{};
#ifdef _WIN32
    localtime_s(&tm,&now);
#else
    localtime_r(&now,&tm);
#endif
    const long long elapsed=static_cast<long long>(tm.tm_min)*60+tm.tm_sec;
    return 3600-elapsed+1;
}

std::string configValue(const std::string& key,const std::string& fallback){
    const std::string value=core::Config::getInstance().get(key).toString();
    return value.empty()?fallback:value;
}

int configInt(const std::string& key,int fallback){
    const int value=core::Config::getInstance().get(key).toInt();
    return value>0?value:fallback;
}

std::vector<std::string> splitCsv(const std::string& text){
    std::vector<std::string> result;
    std::string current;
    for(const char ch:text){
        if(ch==','||ch==';'||ch==' '||ch=='\t'){
            if(!current.empty()){ result.push_back(current); current.clear(); }
            continue;
        }
        current.push_back(ch);
    }
    if(!current.empty()){ result.push_back(current); }
    return result;
}

bool isKnownPlatform(const std::string& code){
    for(const char* known:hotNewsApi::Platforms::all){
        if(code==known){ return true; }
    }
    return false;
}

nlohmann::json normalizeItems(const nlohmann::json& items,const std::string& platform){
    nlohmann::json result=nlohmann::json::array();
    for(const auto& item:items){
        if(!item.is_object()){ continue; }
        nlohmann::json entry=item;
        entry["platform"]=platform;
        result.push_back(std::move(entry));
    }
    return result;
}

void trimCounts(nlohmann::json& counts,std::size_t limit){
    std::vector<std::pair<std::string,int>> items;
    for(const auto& entry:counts.items()){
        if(entry.value().is_number_integer()){ items.emplace_back(entry.key(),entry.value().get<int>()); }
    }
    std::sort(items.begin(),items.end(),[](const auto& left,const auto& right){
        return left.second>right.second;
    });
    nlohmann::json trimmed=nlohmann::json::object();
    for(std::size_t i=0;i<items.size() && i<limit;++i){ trimmed[items[i].first]=items[i].second; }
    counts=std::move(trimmed);
}

/** @brief 标题级统计：负面条数与词频，作为快照历史的一部分保存。 */
void collectStats(const nlohmann::json& items,int& negative,nlohmann::json& keywords){
    negative=0;
    keywords=nlohmann::json::object();
    for(const auto& item:items){
        if(!item.is_object()){ continue; }
        const std::string title=item.value("title",std::string());
        if(title.empty()){ continue; }
        const analysis::titleReport report=analysis::titleAnalyzer::analyze(title);
        if(report.polarity<=-30){ ++negative; }
        for(const auto& word:report.keywords){
            keywords[word]=keywords.value(word,0)+1;
        }
    }
    trimCounts(keywords,30);
}

}  // namespace

hotNewsApi& hotNewsApi::getInstance(){
    static hotNewsApi instance;
    return instance;
}

hotNewsApi::~hotNewsApi(){
    stopWorker();
}

std::string hotNewsApi::cachePath() const{
    if(core::dataPath.empty()){ return cacheFile; }
    return (std::filesystem::path(core::dataPath)/cacheFile).string();
}

bool hotNewsApi::init(){
    baseUrl=configValue("hotNewsBaseUrl","https://news.orz.ai");
    path=configValue("hotNewsPath","/api/v1/dailynews/");
    userAgent=configValue("hotNewsUserAgent","News-Analyzer/0.1");
    cacheFile=configValue("hotNewsCacheFile","hotnews.json");
    timeoutSec=configInt("hotNewsTimeoutSec",15);
    cacheMinutes=configInt("hotNewsCacheMinutes",30);
    cooldownSec=configInt("hotNewsManualCooldownSec",60);
    historyDays=configInt("hotNewsHistoryDays",30);
    verifySSL=core::Config::getInstance().get("hotNewsVerifySSL").toBool();

    if(baseUrl.empty()){ spdlog::error("hotNewsBaseUrl 为空，热榜不可用"); return false; }
    if(path.empty()){ path="/"; }
    if(path.front()!='/'){ path.insert(path.begin(),'/'); }

    enabled.clear();
    for(const auto& code:splitCsv(configValue("hotNewsPlatforms","weibo,zhihu,douyin,bilibili,baidu,cctv"))){
        if(isKnownPlatform(code)){ enabled.push_back(code); }
        else{ spdlog::warn("hotNewsPlatforms 里有不支持的平台: {}",code); }
    }
    if(enabled.empty()){
        spdlog::warn("没有有效平台配置，回退到默认集合");
        for(const char* known:Platforms::all){ enabled.emplace_back(known); }
    }

    try{
        std::lock_guard<std::mutex> lock(httpMtx);
        client=std::make_unique<httplib::Client>(baseUrl);
        client->set_connection_timeout(5,0);
        client->set_read_timeout(timeoutSec,0);
        client->set_write_timeout(timeoutSec,0);
        client->set_follow_location(true);
        client->set_default_headers({{"User-Agent",userAgent},{"Accept","application/json"}});
        client->enable_server_certificate_verification(verifySSL);
    }
    catch(const std::exception& error){
        client.reset();
        spdlog::error("创建热榜客户端失败（{}）: {}",baseUrl,error.what());
        return false;
    }

    if(!verifySSL){ spdlog::warn("hotNews TLS 证书校验已关闭（hotNewsVerifySSL=false）"); }
    loadCache();
    spdlog::info("hotNews 就绪: {}{} 平台 {} 个，TTL {} 分钟",baseUrl,path,enabled.size(),cacheMinutes);
    return true;
}

bool hotNewsApi::refreshPlatform(const std::string& platform){
    if(!client){ spdlog::error("hotNews 未初始化"); return false; }
    if(!isKnownPlatform(platform)){ spdlog::warn("hotNews 未知平台: {}",platform); return false; }

    std::string requestPath=path;
    requestPath+=(requestPath.find('?')==std::string::npos)?'?':'&';
    requestPath+="platform="+platform;

    std::string body;
    std::string failure;
    int latencyMs=0;
    {
        std::lock_guard<std::mutex> lock(httpMtx);
        const auto start=std::chrono::steady_clock::now();
        auto result=client->Get(requestPath);
        latencyMs=static_cast<int>(std::chrono::duration_cast<std::chrono::milliseconds>(
            std::chrono::steady_clock::now()-start).count());
        if(!result){ failure=std::string("请求失败: ")+httplib::to_string(result.error()); }
        else if(result->status!=200){ failure="HTTP "+std::to_string(result->status); }
        else{ body=result->body; }
    }

    if(!failure.empty()){
        spdlog::warn("hotNews[{}] 拉取失败: {}",platform,failure);
        std::lock_guard<std::mutex> lock(mtx);
        meta[platform].error=failure;
        return false;
    }

    const nlohmann::json document=nlohmann::json::parse(body,nullptr,false);
    if(document.is_discarded() || !document.is_object()){
        std::lock_guard<std::mutex> lock(mtx);
        meta[platform].error="响应不是合法 JSON";
        spdlog::warn("hotNews[{}] 响应不是合法 JSON",platform);
        return false;
    }
    std::string status;
    if(const auto it=document.find("status"); it!=document.end()){
        if(it->is_string()){ status=it->get<std::string>(); }
        else if(it->is_number_integer()){ status=std::to_string(it->get<long long>()); }
    }
    const auto data=document.find("data");
    if((!status.empty() && status!="200" && status!="0") || data==document.end() || !data->is_array()){
        std::lock_guard<std::mutex> lock(mtx);
        meta[platform].error="接口返回状态异常: "+status;
        spdlog::warn("hotNews[{}] 状态异常: status={}",platform,status);
        return false;
    }

    nlohmann::json items=normalizeItems(*data,platform);
    int count=0;
    int negative=0;
    nlohmann::json keywords=nlohmann::json::object();
    collectStats(items,negative,keywords);

    {
        std::lock_guard<std::mutex> lock(mtx);
        auto& item=meta[platform];
        item.fetchedAt=nowString();
        item.epoch=std::time(nullptr);
        item.error.clear();
        item.count=static_cast<int>(items.size());
        count=item.count;
        item.latencyMs=latencyMs;
        item.negative=negative;
        item.keywords=keywords;
        cache[platform]=std::move(items);
    }
    spdlog::info("hotNews[{}] 更新 {} 条，负面 {}，耗时 {}ms",platform,
                 count,negative,latencyMs);
    return true;
}

bool hotNewsApi::refresh(bool force){
    if(!client && !init()){ return false; }
    bool expected=false;
    if(!refreshing.compare_exchange_strong(expected,true)){
        spdlog::debug("hotNews 已有刷新任务，跳过");
        return false;
    }
    struct guard{
        std::atomic<bool>& flag;
        ~guard(){ flag=false; }
    } reset{refreshing};

    {
        std::lock_guard<std::mutex> lock(mtx);
        lastAttemptEpoch=std::time(nullptr);
    }

    std::vector<std::string> targets;
    const std::time_t now=std::time(nullptr);
    for(const auto& platform:enabled){
        if(!force){
            std::lock_guard<std::mutex> lock(mtx);
            const auto found=meta.find(platform);
            if(found!=meta.end() && found->second.epoch>0 &&
               std::difftime(now,found->second.epoch)/60.0<static_cast<double>(cacheMinutes)){
                continue;
            }
        }
        targets.push_back(platform);
    }
    if(targets.empty()){ spdlog::debug("hotNews 缓存仍新鲜，跳过"); return true; }

    int ok=0;
    for(const auto& platform:targets){ if(refreshPlatform(platform)){ ++ok; } }
    if(ok==0){ spdlog::warn("hotNews 本轮全部失败（{} 个平台）",targets.size()); return false; }

    {
        std::lock_guard<std::mutex> lock(mtx);
        updatedAt=nowString();
        updatedEpoch=std::time(nullptr);
        int total=0;
        int negative=0;
        nlohmann::json keywords=nlohmann::json::object();
        for(const auto& [code,item]:meta){
            total+=item.count;
            negative+=item.negative;
            for(const auto& word:item.keywords.items()){
                if(word.value().is_number_integer()){
                    keywords[word.key()]=keywords.value(word.key(),0)+word.value().get<int>();
                }
            }
        }
        trimCounts(keywords,30);
        nlohmann::json entry=nlohmann::json{{"time",updatedAt},{"total",total},
                                              {"negative",negative},{"keywords",keywords}};
        // 整点调度 + 手动刷新可能落在同一小时：同一整点小时只留最后一条历史快照，避免趋势翻倍。
        const std::time_t previous=history.empty()?0:parseTime(history.back().value("time",std::string()));
        if(previous>0 && sameLocalHour(previous,updatedEpoch)){ history.back()=entry; }
        else{ history.push_back(entry); }
        const std::time_t newest=std::time(nullptr);
        nlohmann::json kept=nlohmann::json::array();
        for(const auto& entry:history){
            const std::time_t stamp=parseTime(entry.value("time",std::string()));
            if(stamp>0 && std::difftime(newest,stamp)>historyDays*86400.0){ continue; }
            kept.push_back(entry);
        }
        history=std::move(kept);
    }
    saveCache();

    RefreshHook hook;
    {
        std::lock_guard<std::mutex> lock(mtx);
        hook=refreshHook;
    }
    if(hook){
        try{ hook(); }
        catch(const std::exception& error){ spdlog::error("热榜刷新回调异常: {}",error.what()); }
    }

    spdlog::info("hotNews 刷新完成: {} 个平台成功",ok);
    return true;
}

void hotNewsApi::startWorker(){
    if(running.exchange(true)){ return; }
    worker=std::thread([this](){
        // 调度：启动首刷 → 之后每小时整点（+1 秒）强制刷新；手动请求随时插队，不改变整点节奏。
        // 首刷用 refresh(false)：新部署无缓存会立即抓取；重启时缓存未过期（< cacheMinutes）则跳过。
        {
            std::unique_lock<std::mutex> lock(workerMtx);
            workerCv.wait_for(lock,std::chrono::seconds(1),[this]{ return !running.load() || forceRequested.load(); });
        }
        bool first=true;
        while(running.load()){
            if(forceRequested.exchange(false)){
                first=false;
                refresh(true);
                continue;
            }
            if(first){
                first=false;
                refresh(false);
                continue;
            }
            bool boundary=false;
            {
                std::unique_lock<std::mutex> lock(workerMtx);
                const long long waitSec=secondsToNextHour();
                spdlog::info("hotNews 等待下一个整点刷新：{} 秒后",waitSec);
                const auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(waitSec);
                while(running.load() && !forceRequested.load()){
                    if(std::chrono::steady_clock::now()>=deadline){ boundary=true; break; }
                    workerCv.wait_until(lock,deadline,[this]{ return !running.load() || forceRequested.load(); });
                }
            }
            if(!running.load()){ break; }
            if(forceRequested.exchange(false)){ refresh(true); continue; }
            if(boundary){
                spdlog::info("hotNews 整点刷新开始");
                refresh(true);
            }
        }
        spdlog::info("hotNews 后台线程退出");
    });
}

void hotNewsApi::stopWorker(){
    if(!running.exchange(false)){ return; }
    workerCv.notify_all();
    if(worker.joinable()){ worker.join(); }
}

const nlohmann::json& hotNewsApi::getData(const std::string& platform){
    return getPlatformHotNews(platform);
}

const nlohmann::json& hotNewsApi::getPlatformHotNews(const std::string& platform) const{
    static const nlohmann::json empty=nlohmann::json::array();
    std::lock_guard<std::mutex> lock(mtx);
    const auto found=cache.find(platform);
    if(found==cache.end() || !found->is_array()){ return empty; }
    return *found;
}

nlohmann::json hotNewsApi::snapshotTop(int perPlatform) const{
    nlohmann::json rows=nlohmann::json::array();
    if(perPlatform<=0){ return rows; }
    std::lock_guard<std::mutex> lock(mtx);
    for(const char* code:Platforms::all){
        const auto found=cache.find(code);
        if(found==cache.end() || !found->is_array()){ continue; }
        std::vector<std::pair<int,nlohmann::json>> selected;
        for(const auto& item:*found){
            if(!item.is_object()){ continue; }
            int rank=0;
            const auto rankField=item.find("rank");
            if(rankField!=item.end()){
                if(rankField->is_number_integer()){ rank=rankField->get<int>(); }
                else if(rankField->is_number_float()){ rank=static_cast<int>(rankField->get<double>()); }
            }
            if(rank<1 || rank>perPlatform){ continue; }
            const std::string title=item.value("title",std::string());
            if(title.empty()){ continue; }
            selected.emplace_back(rank,item);
        }
        std::stable_sort(selected.begin(),selected.end(),[](const auto& left,const auto& right){
            return left.first<right.first;
        });
        int lastRank=-1;
        for(const auto& [rank,item]:selected){
            if(rank==lastRank){ continue; }
            lastRank=rank;
            rows.push_back(nlohmann::json{{"platform",code},{"rank",rank},{"title",item.value("title",std::string())}});
        }
    }
    return rows;
}
apiStatus hotNewsApi::getStatus(){
    std::lock_guard<std::mutex> lock(mtx);
    return cache.empty()?apiStatus::error:apiStatus::ok;
}

nlohmann::json hotNewsApi::status() const{
    std::lock_guard<std::mutex> lock(mtx);
    int cooldown=0;
    if(lastAttemptEpoch>0 && cooldownSec>0){
        const double remaining=static_cast<double>(cooldownSec)-std::difftime(std::time(nullptr),lastAttemptEpoch);
        cooldown=remaining>0?static_cast<int>(remaining):0;
    }
    nlohmann::json platforms=nlohmann::json::object();
    for(const auto& [code,item]:meta){
        platforms[code]=nlohmann::json{{"count",item.count},{"fetchedAt",item.fetchedAt},
                                       {"latencyMs",item.latencyMs},{"error",item.error}};
    }
    return nlohmann::json{{"updatedAt",updatedAt},{"refreshing",refreshing.load()},
                          {"cooldown",cooldown},{"platforms",platforms}};
}

nlohmann::json hotNewsApi::getHistory() const{
    std::lock_guard<std::mutex> lock(mtx);
    return history;
}

std::string hotNewsApi::getUpdatedAt() const{
    std::lock_guard<std::mutex> lock(mtx);
    return updatedAt;
}

int hotNewsApi::getCooldownRemaining() const{
    std::lock_guard<std::mutex> lock(mtx);
    if(lastAttemptEpoch<=0 || cooldownSec<=0){ return 0; }
    const double elapsed=std::difftime(std::time(nullptr),lastAttemptEpoch);
    const double remaining=static_cast<double>(cooldownSec)-elapsed;
    return remaining>0?static_cast<int>(remaining):0;
}

bool hotNewsApi::isRefreshing() const{
    return refreshing.load();
}

void hotNewsApi::setRefreshHook(RefreshHook hook){
    std::lock_guard<std::mutex> lock(mtx);
    refreshHook=std::move(hook);
}

bool hotNewsApi::requestRefresh(){
    if(refreshing.load()){ return false; }
    if(getCooldownRemaining()>0){ return false; }
    forceRequested=true;
    workerCv.notify_all();
    return true;
}


bool hotNewsApi::loadCache(){
    std::ifstream file(cachePath(),std::ios::binary);
    if(!file.is_open()){ spdlog::info("hotNews 暂无本地缓存: {}",cachePath()); return false; }
    nlohmann::json document=nlohmann::json::parse(file,nullptr,false);
    if(document.is_discarded() || !document.is_object()){
        spdlog::warn("hotNews 缓存不是合法 JSON: {}",cachePath());
        return false;
    }
    std::lock_guard<std::mutex> lock(mtx);
    cache=nlohmann::json::object();
    meta.clear();
    updatedAt=document.value("updatedAt",std::string());
    updatedEpoch=parseTime(updatedAt);
    if(const auto platforms=document.find("platforms"); platforms!=document.end() && platforms->is_object()){
        for(const auto& entry:platforms->items()){
            const std::string code=entry.key();
            const nlohmann::json& value=entry.value();
            if(!value.is_object()){ continue; }
            platformMeta item;
            item.fetchedAt=value.value("fetchedAt",std::string());
            item.epoch=parseTime(item.fetchedAt);
            item.count=value.value("count",0);
            item.latencyMs=value.value("latencyMs",0);
            item.negative=value.value("negative",0);
            if(const auto words=value.find("keywords"); words!=value.end() && words->is_object()){ item.keywords=*words; }
            if(const auto items=value.find("items"); items!=value.end() && items->is_array()){ cache[code]=*items; }
            meta[code]=std::move(item);
        }
    }
    if(const auto stored=document.find("history"); stored!=document.end() && stored->is_array()){ history=*stored; }
    spdlog::info("hotNews 缓存已载入: {} 个平台，更新于 {}",cache.size(),updatedAt.empty()?std::string("未知"):updatedAt);
    return !cache.empty();
}

bool hotNewsApi::saveCache(){
    nlohmann::json document;
    {
        std::lock_guard<std::mutex> lock(mtx);
        document["updatedAt"]=updatedAt;
        document["history"]=history;
        document["platforms"]=nlohmann::json::object();
        for(const auto& [code,items]:cache.items()){
            const auto found=meta.find(code);
            document["platforms"][code]=nlohmann::json{
                {"fetchedAt",found!=meta.end()?found->second.fetchedAt:std::string()},
                {"count",found!=meta.end()?found->second.count:0},
                {"latencyMs",found!=meta.end()?found->second.latencyMs:0},
                {"negative",found!=meta.end()?found->second.negative:0},
                {"keywords",found!=meta.end()?found->second.keywords:nlohmann::json::object()},
                {"items",items}};
        }
    }

    const std::string path=cachePath();
    std::error_code ec;
    const auto parent=std::filesystem::path(path).parent_path();
    if(!parent.empty()){ std::filesystem::create_directories(parent,ec); }
    const std::string temporary=path+".tmp";
    {
        std::ofstream file(temporary,std::ios::binary|std::ios::trunc);
        if(!file.is_open()){ spdlog::warn("hotNews 缓存写入失败: {}",temporary); return false; }
        file<<document.dump();
        if(!file){ spdlog::warn("hotNews 缓存写入中断: {}",temporary); return false; }
    }
    std::filesystem::rename(temporary,path,ec);
    if(ec){ spdlog::warn("hotNews 缓存替换失败: {} ({})",path,ec.message()); return false; }
    return true;
}

}  // namespace api
