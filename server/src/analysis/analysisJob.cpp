#include "analysis/analysisJob.h"

#include <algorithm>
#include <string>

namespace{

constexpr int kMaxProgress=100;

}  // namespace

const char* analysisJob::statusText(jobStatus value){
    switch(value){
        case jobStatus::queued: return "queued";
        case jobStatus::parsing: return "parsing";
        case jobStatus::analyzing: return "analyzing";
        case jobStatus::done: return "done";
        case jobStatus::failed: return "failed";
    }
    return "queued";
}

nlohmann::json analysisJob::build() const{
    nlohmann::json result;
    result["jobId"]=id;
    result["eventId"]=eventId;
    result["status"]=statusText(status);
    result["progress"]=progress;
    if(!stage.empty()){ result["stage"]=stage; }
    if(rowCount>0){ result["rowCount"]=rowCount; }
    if(status==jobStatus::done){ result["sampleCount"]=sampleCount; }
    if(status==jobStatus::failed){ result["message"]=message.empty()?"分析失败":message; }
    if(!streamText.empty()){ result["streamText"]=streamText; }
    // A9 流式进度：始终输出（初始 0，done 后保留最后数值）；tokens 为字符数/3 的四舍五入估算。
    result["streamChars"]=streamChars;
    result["streamTokens"]=streamChars>0?(streamChars+1)/3:0;
    result["streamThinkingTokens"]=streamThinkingTokens;
    if(insight.is_object() && !insight.empty()){ result["insight"]=insight; }
    return result;
}

const std::string& analysisJob::getId() const{ return id; }
const std::string& analysisJob::getEventId() const{ return eventId; }
const std::string& analysisJob::getBatchId() const{ return batchId; }
jobStatus analysisJob::getStatus() const{ return status; }
int analysisJob::getProgress() const{ return progress; }
int analysisJob::getRowCount() const{ return rowCount; }
void analysisJob::setRowCount(int count){ rowCount=count; }

void analysisJob::init(const std::string& jobId,const std::string& targetEventId,
                       const std::string& corpusBatchId,const std::string& sourceFileName){
    id=jobId;
    eventId=targetEventId;
    batchId=corpusBatchId;
    fileName=sourceFileName;
    status=jobStatus::queued;
    progress=0;
    stage="排队中";
    message.clear();
    rowCount=0;
    sampleCount=0;
    streamText.clear();
    streamChars=0;
    streamThinkingTokens=0;
    insight=nlohmann::json();
}

void analysisJob::advance(jobStatus next,int nextProgress,const std::string& nextStage){
    status=next;
    progress=std::max(0,std::min(kMaxProgress,nextProgress));
    stage=nextStage;
}

void analysisJob::finish(int validSamples){
    status=jobStatus::done;
    progress=kMaxProgress;
    stage="生成评论洞察";
    sampleCount=validSamples;
    message.clear();
}

void analysisJob::setStreamText(const std::string& text){ streamText=text; }
void analysisJob::clearStreamText(){ streamText.clear(); }
void analysisJob::setStreamChars(long long chars){ streamChars=std::max<long long>(0,chars); }
long long analysisJob::getStreamChars() const{ return streamChars; }
void analysisJob::setStreamThinkingTokens(long long tokens){ streamThinkingTokens=std::max<long long>(0,tokens); }
long long analysisJob::getStreamThinkingTokens() const{ return streamThinkingTokens; }
void analysisJob::setInsight(const nlohmann::json& value){ insight=value; }

void analysisJob::fail(const std::string& reason){
    status=jobStatus::failed;
    message=reason.empty()?"分析失败":reason;
}
