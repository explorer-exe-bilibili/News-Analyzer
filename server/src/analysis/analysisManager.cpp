#include "analysis/analysisManager.h"

#include <algorithm>
#include <chrono>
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
#include "event/eventManager.h"
#include "util/titleAnalyzer.h"
#include "util/titleMatcher.h"

namespace{

constexpr std::size_t kMaxUploadBytes=10u*1024u*1024u;
constexpr int kMaxRows=100000;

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
    out["positive"]=positive; out["neutral"]=neutral; out["negative"]=negative;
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
    if(bytes.size()>kMaxUploadBytes){
        spdlog::warn("上传文件过大: {} 字节",bytes.size());
        return ReturnStatus::error;
    }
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
    const parser::csvResult parsed=parser::csvParser::parse(bytes,kMaxRows);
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
    std::unordered_set<std::string> seen;
    std::vector<nlohmann::json> enriched;
    for(const auto& row:parsed.rows){
        const std::string key=matcher::normalize(row.text)+"|"+row.platform;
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
    if(enriched.empty()){ fail("清洗后没有有效评论"); return; }

    update(jobStatus::analyzing,55,"情感识别");
    auto* files=api::apiManager::getInstance().getApi<api::fileApi>(api::apiManager::apiNames::file);
    if(files==nullptr){ fail("本地语料模块未注册"); return; }

    // 评论模型分析（流式）：成功则覆盖规则版 score/stance，并把观点摘要写进 A9 的 streamText/insight；
    // 失败/超时/超预算保持规则版，并标注 source="rules"。
    if(ai::commentAnalyst::getInstance().enabled()){
        update(jobStatus::analyzing,55,"AI 情感与立场分析（流式生成中）");
        nlohmann::json inputs=nlohmann::json::array();
        for(const auto& item:enriched){ inputs.push_back(nlohmann::json{{"text",item.value("text",std::string())}}); }
        const ai::commentAnalysis result=ai::commentAnalyst::getInstance().analyze(inputs,
            [&](const std::string& text){ setJobStream(text); },
            [&](){ clearJobStream(); });
        if(result.ok){
            for(const auto& label:result.labels){
                const int index=label.value("index",-1);
                if(index<0 || index>=static_cast<int>(enriched.size())){ continue; }
                enriched[static_cast<std::size_t>(index)]["score"]=label.value("score",0.0);
                enriched[static_cast<std::size_t>(index)]["stance"]=label.value("stance",std::string("neutral"));
                enriched[static_cast<std::size_t>(index)]["labelSource"]="model";
            }
            setJobInsight(result.insight);
            const std::string finalSummary=result.insight.value("summary",std::string());
            if(!finalSummary.empty()){ setJobStream(finalSummary); }
            spdlog::info("评论 AI 分析成功: {}，{} 条标签",jobId,result.labels.size());
        }
        else{
            setJobInsight(ruleInsight(enriched));
            clearJobStream();
            spdlog::warn("评论 AI 分析失败，保留规则版结果: {}（{}）",jobId,result.error);
        }
    }
    else{
        setJobInsight(ruleInsight(enriched));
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

    update(jobStatus::analyzing,90,"生成评论洞察");
    finish(written);
    spdlog::info("分析任务完成: {}，写入 {} 条（{} 个平台）",jobId,written,groups.size());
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
