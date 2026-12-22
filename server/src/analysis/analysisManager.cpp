#include "analysis/analysisManager.h"

#include <algorithm>
#include <chrono>
#include <climits>
#include <cstdio>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iterator>
#include <sstream>
#include <string>
#include <unordered_set>
#include <utility>
#include <vector>

#include <spdlog/spdlog.h>

#include "analysis/csvParser.h"
#include "ai/commentAnalyst.h"
#include "api/file.h"
#include "api/manager.h"
#include "core/base.h"
#include "core/config.h"
#include "event/eventManager.h"
#include "util/titleAnalyzer.h"
#include "util/titleMatcher.h"

namespace{

int configInt(const std::string& key,int fallback){
    const std::string text=core::Config::getInstance().get(key).toString();
    if(text.empty()){ return fallback; }
    try{ return std::stoi(text); }
    catch(...){ return fallback; }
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

std::string commentInsightsPath(){
    return (std::filesystem::path(core::dataPath)/"commentInsights.json").string();
}

std::string padded(int value,int width){
    std::ostringstream stream;
    stream<<std::setw(width)<<std::setfill('0')<<value;
    return stream.str();
}

/** @brief 平台展示名 -> 存储用的平台码；未知平台统一进 other。 */
std::string platformCode(const std::string& name){
    if(name=="微博"||name=="weibo"){ return "weibo"; }
    if(name=="知乎"||name=="zhihu"){ return "zhihu"; }
    if(name=="抖音"||name=="douyin"){ return "douyin"; }
    if(name=="B站"||name=="b站"||name=="bilibili"){ return "bilibili"; }
    if(name=="百度"||name=="百度热搜"||name=="baidu"){ return "baidu"; }
    if(name=="央视"||name=="央视新闻"||name=="cctv"){ return "cctv"; }
    if(name=="小红书"||name=="xhs"){ return "xhs"; }
    return "other";
}

nlohmann::json ruleInsight(const std::vector<nlohmann::json>& enriched){
    int positive=0,neutral=0,negative=0;
    for(const auto& item:enriched){
        const double score=item.value("score",0.0);
        if(score>=0.30){ ++positive; }
        else if(score<=-0.30){ ++negative; }
        else{ ++neutral; }
    }
    nlohmann::json out;
    out["summary"]="规则版分析：共 "+std::to_string(enriched.size())+" 条评论，正面 "+std::to_string(positive)+
                   " 条、中立 "+std::to_string(neutral)+" 条、负面 "+std::to_string(negative)+" 条。";
    out["keywords"]=nlohmann::json::array();
    out["keyFindings"]=nlohmann::json::array();
    const int total=positive+neutral+negative;
    int positivePct=0,neutralPct=0,negativePct=0;
    if(total>0){
        positivePct=static_cast<int>(100.0*positive/total+0.5);
        negativePct=static_cast<int>(100.0*negative/total+0.5);
        if(positivePct+negativePct>100){ positivePct=std::max(0,100-negativePct); }
        neutralPct=std::max(0,100-positivePct-negativePct);
    }
    out["positive"]=positivePct; out["neutral"]=neutralPct; out["negative"]=negativePct;
    out["source"]="rules";
    return out;
}

}  // namespace

analysisManager& analysisManager::getInstance(){
    static analysisManager instance;
    return instance;
}

std::string analysisManager::uploadPath(const std::string& jobId) const{
    return (std::filesystem::path(core::dataPath)/"uploads"/(jobId+".csv")).string();
}

ReturnStatus analysisManager::createJob(const std::string& eventId,const std::string& fileName,
                                         const std::string& bytes,std::string& jobId){
    if(eventId.empty() || bytes.empty()){ return ReturnStatus::error; }
    nlohmann::json existing;
    if(eventManager::getInstance().find(eventId,existing)!=ReturnStatus::ok){
        return ReturnStatus::notFound;
    }

    std::lock_guard<std::mutex> lock(mtx);
    const std::string today=todayKey();
    if(today!=jobDate){ jobDate=today; jobSequence=0; }
    ++jobSequence;
    jobId="job_"+today+"_"+padded(jobSequence,3);
    const std::string batchId="b_"+jobId;

    std::error_code ec;
    const auto path=uploadPath(jobId);
    std::filesystem::create_directories(std::filesystem::path(path).parent_path(),ec);
    {
        std::ofstream file(path,std::ios::binary|std::ios::trunc);
        if(!file.is_open()){ spdlog::warn("保存上传文件失败: {}",path); return ReturnStatus::error; }
        file.write(bytes.data(),static_cast<std::streamsize>(bytes.size()));
        if(!file){ spdlog::warn("上传文件写入中断: {}",path); return ReturnStatus::error; }
    }

    auto job=std::make_unique<analysisJob>();
    job->init(jobId,eventId,batchId,fileName);
    jobs[jobId]=std::move(job);
    queue.push_back(jobId);
    queueCv.notify_one();
    spdlog::info("分析任务已创建: {} -> 事件 {}（{} 字节）",jobId,eventId,bytes.size());
    return ReturnStatus::ok;
}

ReturnStatus analysisManager::getJob(const std::string& jobId,nlohmann::json& out) const{
    std::lock_guard<std::mutex> lock(mtx);
    const auto found=jobs.find(jobId);
    if(found==jobs.end()){ return ReturnStatus::notFound; }
    out=found->second->build();
    return ReturnStatus::ok;
}

void analysisManager::start(){
    if(running.exchange(true)){ return; }
    {
        std::lock_guard<std::mutex> lock(mtx);
        ensureCommentInsightsLoadedLocked();
    }
    worker=std::thread([this](){
        while(true){
            std::string jobId;
            {
                std::unique_lock<std::mutex> lock(queueMtx);
                queueCv.wait(lock,[this]{ return !running.load() || !queue.empty(); });
                if(!running.load()){ return; }
                if(queue.empty()){ continue; }
                jobId=queue.front();
                queue.pop_front();
            }
            process(jobId);
        }
    });
}

void analysisManager::stop(){
    if(!running.exchange(false)){ return; }
    queueCv.notify_all();
    if(worker.joinable()){ worker.join(); }
}

void analysisManager::process(const std::string& jobId){
    auto update=[this,jobId](jobStatus status,int progress,const std::string& stage){
        std::lock_guard<std::mutex> lock(mtx);
        const auto found=jobs.find(jobId);
        if(found!=jobs.end()){ found->second->advance(status,progress,stage); }
    };
    auto fail=[this,jobId](const std::string& message){
        std::lock_guard<std::mutex> lock(mtx);
        const auto found=jobs.find(jobId);
        if(found!=jobs.end()){ found->second->fail(message); }
        spdlog::warn("分析任务失败 {}: {}",jobId,message);
    };
    auto finish=[this,jobId](int samples){
        std::lock_guard<std::mutex> lock(mtx);
        const auto found=jobs.find(jobId);
        if(found!=jobs.end()){ found->second->finish(samples); }
    };
    auto setJobStream=[this,jobId](const std::string& text){
        std::lock_guard<std::mutex> lock(mtx);
        const auto found=jobs.find(jobId);
        if(found!=jobs.end()){ found->second->setStreamText(text); }
    };
    auto clearJobStream=[this,jobId](){
        std::lock_guard<std::mutex> lock(mtx);
        const auto found=jobs.find(jobId);
        if(found!=jobs.end()){ found->second->clearStreamText(); }
    };
    auto setJobInsight=[this,jobId](const nlohmann::json& value){
        std::lock_guard<std::mutex> lock(mtx);
        const auto found=jobs.find(jobId);
        if(found!=jobs.end()){ found->second->setInsight(value); }
    };

    std::string eventId;
    std::string batchId;
    {
        std::lock_guard<std::mutex> lock(mtx);
        const auto found=jobs.find(jobId);
        if(found==jobs.end()){ return; }
        eventId=found->second->getEventId();
        batchId=found->second->getBatchId();
    }

    update(jobStatus::parsing,5,"解析 CSV");
    std::ifstream input(uploadPath(jobId),std::ios::binary);
    if(!input.is_open()){ fail("上传文件丢失"); return; }
    const std::string bytes((std::istreambuf_iterator<char>(input)),std::istreambuf_iterator<char>());
    // 评论数量不设上限：传 INT_MAX（解析器内部按 int 计数，实际不可能达到，不会溢出）。
    const parser::csvResult parsed=parser::csvParser::parse(bytes,INT_MAX);
    if(parsed.rows.empty()){
        fail(parsed.errors.empty()?"CSV 中没有有效评论":parsed.errors.front());
        return;
    }
    {
        std::lock_guard<std::mutex> lock(mtx);
        const auto found=jobs.find(jobId);
        if(found!=jobs.end()){ found->second->setRowCount(static_cast<int>(parsed.rows.size())); }
    }

    update(jobStatus::analyzing,30,"清洗去重");
    auto* files=api::apiManager::getInstance().getApi<api::fileApi>(api::apiManager::apiNames::file);
    if(files==nullptr){ fail("本地语料模块未注册"); return; }

    // 跨次上传全局去重：key = normalize(评论正文) + "|" + canonical 平台码；
    // 该事件已有 corpus 的评论也先放进 seen：重复的旧评论不再追加、也不再送模型。
    std::unordered_set<std::string> seen;
    auto dedupeKey=[](const std::string& text,const std::string& platform){
        const std::string normalized=matcher::normalize(text);
        if(normalized.empty()){ return std::string(); }
        return normalized+"|"+platformCode(platform);
    };
    const nlohmann::json existingComments=files->loadComments(eventId);
    if(existingComments.is_array()){
        for(const auto& comment:existingComments){
            if(!comment.is_object()){ continue; }
            const std::string key=dedupeKey(comment.value("text",std::string()),
                comment.value("platformCode",comment.value("platform",std::string())));
            if(!key.empty()){ seen.insert(key); }
        }
    }
    std::vector<nlohmann::json> enriched;
    for(const auto& row:parsed.rows){
        const std::string key=dedupeKey(row.text,row.platform);
        if(key.empty() || !seen.insert(key).second){ continue; }
        const analysis::titleReport report=analysis::titleAnalyzer::analyze(row.text);
        nlohmann::json item;
        item["user"]=row.user;
        item["platform"]=row.platform.empty()?"未知平台":row.platform;
        item["time"]=row.time;
        item["text"]=row.text;
        item["likes"]=row.likes;
        item["score"]=static_cast<double>(report.polarity)/100.0;
        item["stance"]=report.polarity<=-30?"question":(report.polarity>=30?"support":"neutral");
        enriched.push_back(std::move(item));
    }
    if(enriched.empty()){ fail("本次上传没有新增评论（为空或与已有语料重复）"); return; }

    update(jobStatus::analyzing,55,"情感识别");

    // 评论模型分析（流式）：成功则覆盖规则版 score/stance，并把观点摘要写进 A9 的 streamText/insight；
    // 失败/超时/超预算保持规则版，并标注 source="rules"。
    // 进度 55→90 由「思考估算 + 正文已生成」共同决定：
    //   正文：expectedChars=500+参与分析的评论条数*70，只计 chatStream 的 delta.content 字符数；
    //   思考：subq 只返回加密 reasoning_details，拿不到实时思考文本，按「每条期望 tokens × 条数」与
    //         「已耗时秒数 × 每秒估算 tokens」估算；即使没有正文增量，ticker 每秒也推进进度。
    //   重试不重置耗时时钟；progress 用 max 保持单调（正文计数回退由 commentAnalyst 回调负责）。
    const long long expectedChars=500LL+static_cast<long long>(enriched.size())*70LL;
    int expectedThinkingPerItem=configInt("AICommentExpectedThinkingTokensPerItem",38);
    if(expectedThinkingPerItem<0){ expectedThinkingPerItem=38; }
    int thinkingTokensPerSecond=configInt("AICommentThinkingTokensPerSecond",120);
    if(thinkingTokensPerSecond<=0){ thinkingTokensPerSecond=120; }
    const long long expectedThinkTokens=static_cast<long long>(expectedThinkingPerItem)*static_cast<long long>(enriched.size());
    const double expectedContentTokens=static_cast<double>(expectedChars)/3.0;
    const double expectedTotalTokens=static_cast<double>(expectedThinkTokens)+expectedContentTokens;
    const auto aiStarted=std::chrono::steady_clock::now();
    // 调用方必须持有 mtx；按「已耗时估算思考 tokens + 已收正文 tokens」重算 55→90 的进度。
    auto applyAiProgress=[&](analysisJob& job){
        const long long elapsedSec=std::chrono::duration_cast<std::chrono::seconds>(
            std::chrono::steady_clock::now()-aiStarted).count();
        const long long elapsedNonNegative=std::max<long long>(0,elapsedSec);
        const long long estimatedThinkTokens=std::min<long long>(expectedThinkTokens,elapsedNonNegative*thinkingTokensPerSecond);
        const double contentTokens=static_cast<double>(job.getStreamChars())/3.0;
        const double ratio=expectedTotalTokens>0?
            std::min(1.0,(static_cast<double>(estimatedThinkTokens)+contentTokens)/expectedTotalTokens):1.0;
        const int computed=55+static_cast<int>(35.0*ratio);
        const int nextProgress=std::max(job.getProgress(),std::min(90,computed));
        const std::string nextStage=job.getStreamChars()>0?"AI 情感与立场分析（流式生成中）":"AI 情感与立场分析（思考中…）";
        job.advance(jobStatus::analyzing,nextProgress,nextStage);
        job.setStreamThinkingTokens(estimatedThinkTokens);
    };
    auto setJobContentProgress=[&](long long receivedChars){
        std::lock_guard<std::mutex> lock(mtx);
        const auto found=jobs.find(jobId);
        if(found==jobs.end()){ return; }
        analysisJob& job=*found->second;
        if(job.getStatus()==jobStatus::done || job.getStatus()==jobStatus::failed){ return; }
        job.setStreamChars(receivedChars);
        applyAiProgress(job);
    };
    nlohmann::json commentInsight;
    std::string insightModel;
    if(ai::commentAnalyst::getInstance().enabled()){
        update(jobStatus::analyzing,55,"AI 情感与立场分析（思考中…）");
        nlohmann::json inputs=nlohmann::json::array();
        for(const auto& item:enriched){ inputs.push_back(nlohmann::json{{"text",item.value("text",std::string())}}); }
        // 思考阶段定时推进：每 1 秒按已耗时估算思考 tokens；analyze() 返回（成功或异常）后必须停止并 join。
        std::mutex tickerMtx;
        std::condition_variable tickerCv;
        bool tickerStop=false;
        std::thread ticker([&](){
            std::unique_lock<std::mutex> tickLock(tickerMtx);
            while(!tickerStop){
                if(tickerCv.wait_for(tickLock,std::chrono::seconds(1),[&](){ return tickerStop; })){ break; }
                tickLock.unlock();
                bool stop=false;
                {
                    std::lock_guard<std::mutex> lock(mtx);
                    const auto found=jobs.find(jobId);
                    if(found==jobs.end()){ stop=true; }
                    else{
                        analysisJob& job=*found->second;
                        if(job.getStatus()==jobStatus::done || job.getStatus()==jobStatus::failed){ stop=true; }
                        else{ applyAiProgress(job); }
                    }
                }
                if(stop){ break; }
                tickLock.lock();
            }
        });
        auto stopTicker=[&](){
            {
                std::lock_guard<std::mutex> tickLock(tickerMtx);
                tickerStop=true;
            }
            tickerCv.notify_all();
            if(ticker.joinable()){ ticker.join(); }
        };
        ai::commentAnalysis result;
        try{
            result=ai::commentAnalyst::getInstance().analyze(inputs,
                [&](const std::string& text){ setJobStream(text); },
                [&](){ clearJobStream(); },
                [&](long long chars){ setJobContentProgress(chars); });
        }
        catch(...){
            stopTicker();
            throw;
        }
        stopTicker();
        if(result.ok){
            for(const auto& label:result.labels){
                const int index=label.value("index",-1);
                if(index<0 || index>=static_cast<int>(enriched.size())){ continue; }
                enriched[static_cast<std::size_t>(index)]["score"]=label.value("score",0.0);
                enriched[static_cast<std::size_t>(index)]["stance"]=label.value("stance",std::string("neutral"));
                enriched[static_cast<std::size_t>(index)]["labelSource"]="model";
            }
            setJobInsight(result.insight);
            commentInsight=result.insight;
            insightModel=result.model;
            const std::string finalSummary=result.insight.value("summary",std::string());
            if(!finalSummary.empty()){ setJobStream(finalSummary); }
            spdlog::info("评论 AI 分析成功: {}，{} 条标签",jobId,result.labels.size());
        }
        else{
            commentInsight=ruleInsight(enriched);
            setJobInsight(commentInsight);
            clearJobStream();
            spdlog::warn("评论 AI 分析失败，保留规则版结果: {}（{}）",jobId,result.error);
        }
    }
    else{
        commentInsight=ruleInsight(enriched);
        setJobInsight(commentInsight);
    }
    for(auto& item:enriched){
        if(!item.contains("labelSource")){ item["labelSource"]="rules"; }
    }

    std::vector<std::pair<std::string,std::vector<nlohmann::json>>> groups;
    for(auto& item:enriched){
        const std::string code=platformCode(item.value("platform",std::string()));
        auto found=std::find_if(groups.begin(),groups.end(),[&code](const auto& group){ return group.first==code; });
        if(found==groups.end()){ groups.emplace_back(code,std::vector<nlohmann::json>{}); found=groups.end()-1; }
        found->second.push_back(std::move(item));
    }

    int written=0;
    for(const auto& [code,rows]:groups){ written+=files->append(eventId,code,batchId,rows); }
    if(written==0){ fail("写入语料失败"); return; }
    eventManager::getInstance().bindCorpus(eventId,batchId);

    // 语料写成功后再持久化评论洞察（模型版或规则降级版），事件详情 API 据此返回 commentInsight。
    nlohmann::json stored;
    stored["eventId"]=eventId;
    stored["batchId"]=batchId;
    stored["jobId"]=jobId;
    stored["summary"]=commentInsight.value("summary",std::string());
    stored["keywords"]=commentInsight.value("keywords",nlohmann::json::array());
    stored["keyFindings"]=commentInsight.value("keyFindings",nlohmann::json::array());
    stored["positive"]=commentInsight.value("positive",0);
    stored["neutral"]=commentInsight.value("neutral",0);
    stored["negative"]=commentInsight.value("negative",0);
    const std::string insightSource=commentInsight.value("source",std::string("rules"));
    stored["source"]=insightSource;
    stored["model"]=insightSource=="model"?insightModel:std::string();
    stored["sampleCount"]=written;
    stored["generatedAt"]=nowString();
    persistCommentInsight(eventId,stored);

    update(jobStatus::analyzing,90,"生成评论洞察");
    finish(written);
    spdlog::info("分析任务完成: {}，写入 {} 条（{} 个平台）",jobId,written,groups.size());
}

nlohmann::json analysisManager::getCommentInsight(const std::string& eventId) const{
    std::lock_guard<std::mutex> lock(mtx);
    ensureCommentInsightsLoadedLocked();
    if(eventId.empty()){ return nlohmann::json::object(); }
    const auto items=commentInsights.find("items");
    if(items==commentInsights.end() || !items->is_object()){ return nlohmann::json::object(); }
    const auto found=items->find(eventId);
    if(found==items->end() || !found->is_object()){ return nlohmann::json::object(); }
    return *found;
}

void analysisManager::ensureCommentInsightsLoadedLocked() const{
    if(commentInsightsLoaded){ return; }
    commentInsightsLoaded=true;
    commentInsights=nlohmann::json{{"updatedAt",std::string()},{"items",nlohmann::json::object()}};
    const std::string path=commentInsightsPath();
    std::error_code ec;
    if(!std::filesystem::is_regular_file(path,ec)){ return; }
    std::ifstream input(path,std::ios::binary);
    if(!input.is_open()){
        spdlog::warn("评论洞察文件无法打开，忽略: {}",path);
        return;
    }
    const std::string text((std::istreambuf_iterator<char>(input)),std::istreambuf_iterator<char>());
    auto document=nlohmann::json::parse(text,nullptr,false);
    if(document.is_discarded() || !document.is_object() ||
       !document.contains("items") || !document["items"].is_object()){
        spdlog::warn("评论洞察文件格式异常，忽略: {}",path);
        return;
    }
    document["updatedAt"]=document.value("updatedAt",std::string());
    commentInsights=std::move(document);
    spdlog::info("评论洞察已载入：{} 个事件（{}）",commentInsights["items"].size(),path);
}

void analysisManager::persistCommentInsight(const std::string& eventId,const nlohmann::json& item){
    std::lock_guard<std::mutex> lock(mtx);
    ensureCommentInsightsLoadedLocked();
    commentInsights["items"][eventId]=item;
    commentInsights["updatedAt"]=nowString();
    const std::string path=commentInsightsPath();
    std::error_code ec;
    const auto parent=std::filesystem::path(path).parent_path();
    if(!parent.empty()){ std::filesystem::create_directories(parent,ec); }
    const std::string temporary=path+".tmp";
    {
        std::ofstream output(temporary,std::ios::binary|std::ios::trunc);
        if(!output.is_open()){ spdlog::warn("评论洞察写入失败: {}",temporary); return; }
        output<<commentInsights.dump();
        if(!output){ spdlog::warn("评论洞察写入中断: {}",temporary); return; }
    }
    std::filesystem::rename(temporary,path,ec);
    if(ec){ spdlog::warn("评论洞察替换失败: {} ({})",path,ec.message()); }
}

void analysisManager::prune(int keep){
    std::lock_guard<std::mutex> lock(mtx);
    std::vector<std::string> finished;
    for(const auto& [id,job]:jobs){
        if(job->getStatus()==jobStatus::done || job->getStatus()==jobStatus::failed){ finished.push_back(id); }
    }
    if(static_cast<int>(finished.size())<=keep){ return; }
    std::sort(finished.begin(),finished.end());
    const auto removable=static_cast<std::size_t>(static_cast<int>(finished.size())-keep);
    for(std::size_t i=0;i<removable;++i){ jobs.erase(finished[i]); }
}
