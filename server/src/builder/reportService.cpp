#include "builder/reportService.h"

#include<algorithm>
#include<chrono>
#include<ctime>
#include<filesystem>
#include<fstream>
#include<string>
#include<thread>
#include<utility>
#include<vector>

#include<spdlog/spdlog.h>

#include "ai/aiClient.h"
#include "ai/reportAnalyst.h"
#include "builder/eventsBuilder.h"
#include "builder/keywordsBuilder.h"
#include "builder/overviewBuilder.h"
#include "core/base.h"
#include "core/config.h"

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

int configInt(const std::string& key,int fallback){
    const std::string text=core::Config::getInstance().get(key).toString();
    if(text.empty()){ return fallback; }
    try{ return std::stoi(text); }
    catch(...){ return fallback; }
}

std::string paddedNumber(int value,int width){
    char buffer[24]={};
    std::snprintf(buffer,sizeof(buffer),"%0*d",width,value);
    return std::string(buffer);
}

/** @brief 当前本地日期 YYYYMMDD（用于异步任务号 rjob_YYYYMMDD_NNN）。 */
std::string compactDay(){
    const std::time_t now=std::time(nullptr);
    std::tm tm{};
#ifdef _WIN32
    localtime_s(&tm,&now);
#else
    localtime_r(&now,&tm);
#endif
    char buffer[24]={};
    std::snprintf(buffer,sizeof(buffer),"%04d%02d%02d",tm.tm_year+1900,tm.tm_mon+1,tm.tm_mday);
    return std::string(buffer);
}

/** @brief 解析并校验 range（缺省 24h）；行为与旧同步 generate 入口一致。 */
bool parseRange(const nlohmann::json& request,std::string& range,std::string& error){
    range="24h";
    if(request.is_object() && request.contains("range")){
        if(!request["range"].is_string()){ error="range 必须是字符串（24h / 7d / 30d）"; return false; }
        range=request["range"].get<std::string>();
    }
    if(range!="24h" && range!="7d" && range!="30d"){
        error="range 只支持 24h / 7d / 30d";
        return false;
    }
    return true;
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

ReturnStatus reportService::generate(const nlohmann::json& request,nlohmann::json& out,std::string& error,
                                      const std::function<void(int,const std::string&)>& onProgress,
                                      const std::function<void(long long)>& onContentProgress,
                                      const std::function<void(long long)>& onReasoningProgress){
    std::string range;
    if(!parseRange(request,range,error)){ return ReturnStatus::error; }
    auto notify=[&](int value,const std::string& label){ if(onProgress){ onProgress(value,label); } };
    notify(3,"准备数据");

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
    notify(8,"准备数据");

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
            notify(8,"构建输入");
            const nlohmann::json data=ai::reportAnalyst::getInstance().buildData(range,titleFor(range),periodFor(range),
                generatedAt,overview,events,keywords);
            notify(8,"AI 正在生成简报");
            nlohmann::json document;
            std::string aiError;
            long long aiLatencyMs=0;
            if(ai::reportAnalyst::getInstance().analyze(data,document,aiError,&aiLatencyMs,onContentProgress,onReasoningProgress)){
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
        notify(8,"生成模板汇总");
        spdlog::info("AI 舆情简报未启用（AIReportEnabled=false 或 AI 未配置），使用模板汇总");
    }
    notify(96,"校验与归档");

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
    notify(100,"生成完成");
    spdlog::info("简报已生成并归档：{} {}（{}，来源 {}）",report.value("id",std::string()),titleFor(range),range,report.value("source",std::string()));
    return ReturnStatus::ok;
}

ReturnStatus reportService::startGenerate(const nlohmann::json& request,std::string& jobId,std::string& error){
    std::string range;
    if(!parseRange(request,range,error)){ return ReturnStatus::error; }
    jobId.clear();
    {
        std::lock_guard<std::mutex> lock(jobsMtx);
        const std::string day=compactDay();
        if(day!=jobDate){ jobDate=day; jobSequence=0; }
        ++jobSequence;
        jobId="rjob_"+day+"_"+paddedNumber(jobSequence,3);
        jobState job;
        job.jobId=jobId;
        job.range=range;
        job.status="queued";
        job.progress=0;
        job.stage="排队中";
        jobs[jobId]=std::move(job);
    }
    try{
        std::thread([this,jobId,request](){
            auto notify=[this,jobId](int progress,const std::string& stage){
                std::lock_guard<std::mutex> lock(jobsMtx);
                const auto found=jobs.find(jobId);
                if(found==jobs.end()){ return; }
                jobState& job=found->second;
                if(job.status=="done" || job.status=="failed"){ return; }
                job.status="analyzing";
                job.progress=std::max(0,std::min(100,progress));
                job.stage=stage;
            };
            int expectedChars=configInt("AIReportExpectedChars",3000);
            if(expectedChars<=0){ expectedChars=3000; }
            int expectedThinkingTokens=configInt("AIReportExpectedThinkingTokens",2600);
            if(expectedThinkingTokens<=0){ expectedThinkingTokens=2600; }
            // 进度分母 = 期望思考 tokens + 期望正文 tokens（AIReportExpectedChars/2；deepseek 实测约 1.8-2 字符/token）；与 max_tokens 无关。
            const double expectedTotalTokens=static_cast<double>(expectedThinkingTokens)+static_cast<double>(expectedChars)/2.0;
            // 正文 / 思考回调共用：只更新对应计数，再按「思考 + 正文」合计重算进度。
            auto updateStreamProgress=[this,jobId,expectedTotalTokens](bool thinking,long long value){
                if(value<0){ value=0; }
                std::lock_guard<std::mutex> lock(jobsMtx);
                const auto found=jobs.find(jobId);
                if(found==jobs.end()){ return; }
                jobState& job=found->second;
                if(job.status=="done" || job.status=="failed"){ return; }
                if(thinking){ job.streamThinkingChars=value; }
                else{ job.streamChars=value; }
                job.streamTokens=(job.streamChars+1)/2;
                job.streamThinkingTokens=(job.streamThinkingChars+1)/2;
                const double thinkingTokens=static_cast<double>(job.streamThinkingTokens);
                const double contentTokens=static_cast<double>(job.streamChars)/2.0;
                const double ratio=expectedTotalTokens>0?std::min(1.0,(thinkingTokens+contentTokens)/expectedTotalTokens):1.0;
                const int computed=8+static_cast<int>(87.0*ratio);
                // 流中断重试时计数归零再累计；进度不回退，仍随公式平滑增长直到 95。
                job.progress=std::max(job.progress,std::min(95,computed));
                job.status="analyzing";
                job.stage="AI 正在生成简报";
            };
            auto onContentProgress=[&](long long chars){ updateStreamProgress(false,chars); };
            auto onReasoningProgress=[&](long long chars){ updateStreamProgress(true,chars); };
            nlohmann::json report;
            std::string genError;
            ReturnStatus status=ReturnStatus::error;
            try{
                status=generate(request,report,genError,notify,onContentProgress,onReasoningProgress);
            }
            catch(const std::exception& exception){
                status=ReturnStatus::error;
                genError=std::string("简报生成异常: ")+exception.what();
            }
            catch(...){
                status=ReturnStatus::error;
                genError="简报生成异常";
            }
            long long finalChars=0;
            long long finalThinkingTokens=0;
            {
                std::lock_guard<std::mutex> lock(jobsMtx);
                const auto found=jobs.find(jobId);
                if(found==jobs.end()){ return; }
                jobState& job=found->second;
                if(status==ReturnStatus::ok){
                    job.status="done";
                    job.progress=100;
                    job.stage="生成完成";
                    job.report=std::move(report);
                    job.message.clear();
                    finalChars=job.streamChars;
                    finalThinkingTokens=job.streamThinkingTokens;
                }
                else{
                    job.status="failed";
                    job.stage="生成失败";
                    job.message=genError.empty()?"简报生成失败":genError;
                }
            }
            if(status==ReturnStatus::ok){
                // 流式估算值与 reportAnalyst 日志里的真实 usage 一起用于后续校准。
                spdlog::info("简报异步任务完成: {}（streamChars={}，streamThinkingTokens={}）",jobId,finalChars,finalThinkingTokens);
            }
            else{
                spdlog::warn("简报异步任务失败: {}（{}）",jobId,genError);
            }
        }).detach();
    }
    catch(const std::exception& exception){
        {
            std::lock_guard<std::mutex> lock(jobsMtx);
            const auto found=jobs.find(jobId);
            if(found!=jobs.end()){
                found->second.status="failed";
                found->second.stage="生成失败";
                found->second.message="无法启动后台生成线程";
            }
        }
        error=std::string("无法启动简报生成任务: ")+exception.what();
        jobId.clear();
        return ReturnStatus::error;
    }
    spdlog::info("简报异步任务已创建: {}（range={}）",jobId,range);
    return ReturnStatus::ok;
}

ReturnStatus reportService::getJob(const std::string& jobId,nlohmann::json& out) const{
    std::lock_guard<std::mutex> lock(jobsMtx);
    const auto found=jobs.find(jobId);
    if(found==jobs.end()){ return ReturnStatus::notFound; }
    const jobState& job=found->second;
    nlohmann::json result;
    result["jobId"]=job.jobId;
    result["range"]=job.range;
    result["status"]=job.status;
    result["progress"]=job.progress;
    result["stage"]=job.stage;
    result["streamChars"]=job.streamChars;
    result["streamTokens"]=job.streamTokens;
    result["streamThinkingChars"]=job.streamThinkingChars;
    result["streamThinkingTokens"]=job.streamThinkingTokens;
    if(job.status=="done"){ result["report"]=job.report; }
    if(job.status=="failed"){ result["message"]=job.message.empty()?"简报生成失败":job.message; }
    out=std::move(result);
    return ReturnStatus::ok;
}

void reportService::save(){
    std::lock_guard<std::mutex> saveLock(saveMtx);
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
