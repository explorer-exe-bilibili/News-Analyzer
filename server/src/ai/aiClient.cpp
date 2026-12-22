#include "ai/aiClient.h"

#include<algorithm>
#include<chrono>
#include<cstdlib>
#include<random>
#include<string>
#include<thread>
#include<vector>

#include<httplib.h>
#include<spdlog/spdlog.h>

#include "core/config.h"

namespace ai{
namespace{

std::string configString(const std::string& key,const std::string& fallback){
    const std::string value=core::Config::getInstance().get(key).toString();
    return value.empty()?fallback:value;
}

int configInt(const std::string& key,int fallback){
    const std::string text=core::Config::getInstance().get(key).toString();
    if(text.empty()){ return fallback; }
    try{ return std::stoi(text); }
    catch(...){ return fallback; }
}

bool configBool(const std::string& key,bool fallback){
    const std::string value=core::Config::getInstance().get(key).toString();
    if(value.empty()){ return fallback; }
    return value=="true"||value=="1"||value=="TRUE"||value=="True";
}

std::string trimText(const std::string& text){
    std::size_t begin=0;
    std::size_t end=text.size();
    while(begin<end && (text[begin]==' '||text[begin]=='\t'||text[begin]=='\r'||text[begin]=='\n')){ ++begin; }
    while(end>begin && (text[end-1]==' '||text[end-1]=='\t'||text[end-1]=='\r'||text[end-1]=='\n')){ --end; }
    return text.substr(begin,end-begin);
}

std::string envValue(const std::string& name){
    if(name.empty()){ return {}; }
    const char* value=std::getenv(name.c_str());
    return value?std::string(value):std::string();
}

/** @brief 从 AIBaseUrl 拆出 scheme://host[:port] 与 path；path 未带 /chat/completions 时自动补上。 */
struct endpointInfo{
    std::string schemeHost;
    std::string path;
};

endpointInfo splitEndpoint(const std::string& baseUrl){
    std::string url=trimText(baseUrl);
    while(!url.empty() && url.back()=='/'){ url.pop_back(); }
    const auto schemePos=url.find("://");
    const std::size_t hostStart=(schemePos==std::string::npos)?0:schemePos+3;
    const auto pathStart=url.find('/',hostStart);
    endpointInfo info;
    if(schemePos==std::string::npos){ info.schemeHost="http://"+url.substr(0,pathStart); }
    else{ info.schemeHost=url.substr(0,pathStart); }
    if(pathStart!=std::string::npos){ info.path=url.substr(pathStart); }
    const std::string suffix="/chat/completions";
    if(info.path.size()<suffix.size() ||
       info.path.compare(info.path.size()-suffix.size(),suffix.size(),suffix)!=0){
        info.path+=suffix;
    }
    return info;
}

/** @brief 把 provider 的 error.message 或一段响应体压成一行，最多 240 字，避免日志刷屏。 */
std::string shortText(std::string text,std::size_t limit=240){
    for(char& ch:text){ if(ch=='\r'||ch=='\n'||ch=='\t'){ ch=' '; } }
    if(text.size()>limit){ text.resize(limit); text+="…"; }
    return text;
}

std::string errorFromBody(const std::string& body,int status){
    auto doc=nlohmann::json::parse(body,nullptr,false);
    std::string message;
    if(!doc.is_discarded() && doc.is_object()){
        const auto error=doc.find("error");
        if(error!=doc.end()){
            if(error->is_string()){ message=error->get<std::string>(); }
            else if(error->is_object()){
                if(error->contains("message") && (*error)["message"].is_string()){
                    message=(*error)["message"].get<std::string>();
                }
            }
        }
        if(message.empty() && doc.contains("message") && doc["message"].is_string()){
            message=doc["message"].get<std::string>();
        }
    }
    if(message.empty()){ message=shortText(body); }
    return "HTTP "+std::to_string(status)+": "+shortText(message);
}

int jsonInt(const nlohmann::json& object,const char* key){
    if(!object.is_object()){ return 0; }
    const auto found=object.find(key);
    if(found==object.end()){ return 0; }
    if(found->is_number_unsigned()){ return static_cast<int>(found->get<unsigned long long>()); }
    if(found->is_number_integer()){ return static_cast<int>(found->get<long long>()); }
    if(found->is_number_float()){ return static_cast<int>(found->get<double>()); }
    return 0;
}

/** @brief 把响应 / SSE chunk 里的 usage 写入 result（只覆盖实际收到的非零字段）。 */
void applyUsage(const nlohmann::json& document,chatResult& result){
    const auto usage=document.find("usage");
    if(usage==document.end() || !usage->is_object()){ return; }
    const int promptTokens=jsonInt(*usage,"prompt_tokens");
    const int completionTokens=jsonInt(*usage,"completion_tokens");
    if(promptTokens>0){ result.promptTokens=promptTokens; }
    if(completionTokens>0){ result.completionTokens=completionTokens; }
    int reasoningTokens=0;
    const auto details=usage->find("completion_tokens_details");
    if(details!=usage->end() && details->is_object()){ reasoningTokens=jsonInt(*details,"reasoning_tokens"); }
    if(reasoningTokens<=0){ reasoningTokens=jsonInt(*usage,"reasoning_tokens"); }
    if(reasoningTokens>0){ result.reasoningTokens=reasoningTokens; }
}

/** @brief 指数退避 + 抖动：第 n 次重试（n 从 1 开始）约 1s,2s,4s,8s，封顶 15s。 */
void sleepBackoff(int retryIndex){
    int delay=1000;
    for(int i=1;i<retryIndex && delay<15000;++i){ delay*=2; }
    if(delay>15000){ delay=15000; }
    static thread_local std::mt19937 rng(std::random_device{}());
    std::uniform_int_distribution<int> jitter(0,std::max(1,delay/4));
    delay+=jitter(rng);
    std::this_thread::sleep_for(std::chrono::milliseconds(delay));
}

}  // namespace

aiClient& aiClient::getInstance(){
    static aiClient instance;
    return instance;
}

std::string aiClient::model() const{
    return configString("AIModel",std::string());
}

bool aiClient::enabled() const{
    if(configString("AIBaseUrl",std::string()).empty()){ return false; }
    if(model().empty()){ return false; }
    const std::string keyEnv=configString("AIKeyEnv",std::string());
    if(keyEnv.empty()){ return false; }
    return !envValue(keyEnv).empty();
}

nlohmann::json aiClient::describe() const{
    const std::string keyEnv=configString("AIKeyEnv",std::string());
    nlohmann::json out;
    out["enabled"]=enabled();
    out["baseUrl"]=configString("AIBaseUrl",std::string());
    out["model"]=model();
    out["keyEnv"]=keyEnv;
    out["keySet"]=!keyEnv.empty() && !envValue(keyEnv).empty();
    out["timeoutSec"]=configInt("AITimeoutSec",60);
    out["retry"]=std::max(0,configInt("AIRetry",8));
    out["maxTokens"]=configInt("AIMaxTokens",1024);
    out["verifySSL"]=configBool("AIVerifySSL",true);
    return out;
}

chatResult aiClient::chat(const nlohmann::json& messages,int maxTokens,double temperature,
                          const chatOptions& options)const{
    chatResult result;
    if(!enabled()){
        result.error="AI 未启用（检查 AIBaseUrl / AIKeyEnv 指向的环境变量）";
        return result;
    }
    if(!messages.is_array() || messages.empty()){
        result.error="messages 不能为空";
        return result;
    }

    const std::string keyEnv=configString("AIKeyEnv",std::string());
    const std::string key=envValue(keyEnv);
    const endpointInfo endpoint=splitEndpoint(configString("AIBaseUrl",std::string()));
    const int timeoutSec=std::max(1,configInt("AITimeoutSec",60));
    const int retry=std::max(0,configInt("AIRetry",8));
    const int tokenLimit=maxTokens>0?maxTokens:configInt("AIMaxTokens",1024);
    const bool verifySSL=configBool("AIVerifySSL",true);
    const int attempts=retry+1;
    const std::string effectiveModel=options.model.empty()?model():options.model;

    for(int attempt=1;attempt<=attempts;++attempt){
        if(attempt>1){ sleepBackoff(attempt-1); }

        // 每次尝试重新开始：usage 只保留本次响应的值。
        result.promptTokens=0;
        result.completionTokens=0;
        result.reasoningTokens=0;
        nlohmann::json body;
        body["model"]=effectiveModel;
        body["messages"]=messages;
        body["max_tokens"]=tokenLimit;
        body["temperature"]=temperature;
        body["stream"]=false;
        if(!options.reasoningEffort.empty()){ body["reasoning_effort"]=options.reasoningEffort; }

        httplib::Headers headers={
            {"Authorization","Bearer "+key},
            {"Accept","application/json"},
            {"User-Agent","News-Analyzer-AI/0.1"},
        };
        if(endpoint.schemeHost.find("opencode.ai")!=std::string::npos){
            headers.emplace("x-opencode-session","guanlan-news-analyzer-ai");
        }

        const auto started=std::chrono::steady_clock::now();
        httplib::Result response;
        try{
            httplib::Client client(endpoint.schemeHost);
            client.set_connection_timeout(timeoutSec,0);
            client.set_read_timeout(timeoutSec,0);
            client.set_write_timeout(timeoutSec,0);
            client.set_follow_location(true);
            client.enable_server_certificate_verification(verifySSL);
            response=client.Post(endpoint.path,headers,body.dump(),"application/json");
        }
        catch(const std::exception& error){
            result.error=std::string("请求异常: ")+error.what();
            result.ok=false;
        }
        if(response){
            if(response->status<200 || response->status>=300){
                result.error=errorFromBody(response->body,response->status);
                result.status=response->status;
                result.ok=false;
            }
            else{
                auto document=nlohmann::json::parse(response->body,nullptr,false);
                if(document.is_discarded() || !document.is_object()){
                    result.error="响应不是合法 JSON";
                    result.ok=false;
                }
                else if(document.contains("error")){
                    result.error=errorFromBody(response->body,response->status);
                    result.ok=false;
                }
                else{
                    applyUsage(document,result);
                    std::string content;
                    std::string finish;
                    const auto choices=document.find("choices");
                    if(choices!=document.end() && choices->is_array() && !choices->empty()){
                        const auto& first=(*choices)[0];
                        if(first.is_object()){
                            finish=first.value("finish_reason",std::string());
                            const auto message=first.find("message");
                            if(message!=first.end() && message->is_object()){
                                const auto text=message->find("content");
                                if(text!=message->end() && text->is_string()){ content=text->get<std::string>(); }
                            }
                        }
                    }
                    if(content.empty()){
                        result.error="模型未返回文本";
                        result.ok=false;
                    }
                    else{
                        result.ok=true;
                        result.content=content;
                        result.error.clear();
                        result.status=response->status;
                        result.truncated=(finish=="length");
                    }
                }
            }
        }
        else if(result.error.empty()){
            result.error=std::string("请求失败: ")+httplib::to_string(response.error());
            result.ok=false;
        }
        result.latencyMs=static_cast<long long>(std::chrono::duration_cast<std::chrono::milliseconds>(
            std::chrono::steady_clock::now()-started).count());
        if(result.ok){ return result; }
        if(attempt<attempts){
            spdlog::warn("AI chat 失败（第 {}/{} 次）: {}",attempt,attempts,result.error);
        }
        else{
            spdlog::error("AI chat 失败（已重试 {} 次）: {}",retry,result.error);
        }
    }
    return result;
}

chatResult aiClient::complete(const std::string& system,const std::string& user,int maxTokens)const{
    nlohmann::json messages=nlohmann::json::array();
    if(!system.empty()){ messages.push_back(nlohmann::json{{"role","system"},{"content",system}}); }
    messages.push_back(nlohmann::json{{"role","user"},{"content",user}});
    return chat(messages,maxTokens,0.3);
}

chatResult aiClient::chatStream(const nlohmann::json& messages,const streamCallback& onDelta,
                                int maxTokens,double temperature,const resetCallback& onReset,
                                int timeoutSecOverride,int retryOverride,
                                const chatOptions& options,
                                const streamCallback& onReasoning)const{
    chatResult result;
    if(!enabled()){
        result.error="AI 未启用（检查 AIBaseUrl / AIKeyEnv 指向的环境变量）";
        return result;
    }
    if(!messages.is_array() || messages.empty()){
        result.error="messages 不能为空";
        return result;
    }

    const std::string keyEnv=configString("AIKeyEnv",std::string());
    const std::string key=envValue(keyEnv);
    const endpointInfo endpoint=splitEndpoint(configString("AIBaseUrl",std::string()));
    const int timeoutSec=timeoutSecOverride>0?timeoutSecOverride:std::max(1,configInt("AITimeoutSec",60));
    const int retry=retryOverride>=0?retryOverride:std::max(0,configInt("AIRetry",8));
    const int tokenLimit=maxTokens>0?maxTokens:configInt("AIMaxTokens",1024);
    const bool verifySSL=configBool("AIVerifySSL",true);
    const int attempts=retry+1;
    const std::string effectiveModel=options.model.empty()?model():options.model;

    for(int attempt=1;attempt<=attempts;++attempt){
        if(attempt>1){ sleepBackoff(attempt-1); }

        // 每次尝试重新开始：usage 只保留当次尝试的值；重试重开时不会带上一次的数据。
        result.promptTokens=0;
        result.completionTokens=0;
        result.reasoningTokens=0;
        nlohmann::json body;
        body["model"]=effectiveModel;
        body["messages"]=messages;
        body["max_tokens"]=tokenLimit;
        body["temperature"]=temperature;
        body["stream"]=true;
        if(!options.reasoningEffort.empty()){ body["reasoning_effort"]=options.reasoningEffort; }

        httplib::Headers headers={
            {"Authorization","Bearer "+key},
            {"Accept","text/event-stream"},
            {"User-Agent","News-Analyzer-AI/0.1"},
            {"Content-Type","application/json"},
        };
        if(endpoint.schemeHost.find("opencode.ai")!=std::string::npos){
            headers.emplace("x-opencode-session","guanlan-news-analyzer-ai");
        }

        const auto started=std::chrono::steady_clock::now();
        std::string content;
        std::string pendingLine;
        std::string failure;
        bool truncated=false;
        bool receivedAny=false;
        bool receivedReasoning=false;
        int status=0;

        auto handleLine=[&](std::string line){
            if(!line.empty() && line.back()=='\r'){ line.pop_back(); }
            if(line.rfind("data:",0)!=0){ return; }
            std::string payload=trimText(line.substr(5));
            if(payload.empty()){ return; }
            if(payload=="[DONE]"){ return; }
            const auto document=nlohmann::json::parse(payload,nullptr,false);
            if(document.is_discarded() || !document.is_object()){ return; }
            if(document.contains("error")){ failure=errorFromBody(payload,status); return; }
            // usage 常在 choices=[] 的最后一个 chunk，必须先于 choices 检查解析。
            applyUsage(document,result);
            const auto choices=document.find("choices");
            if(choices==document.end() || !choices->is_array()){ return; }
            for(const auto& choice:*choices){
                if(!choice.is_object()){ continue; }
                const auto finish=choice.find("finish_reason");
                if(finish!=choice.end() && finish->is_string() && finish->get<std::string>()=="length"){ truncated=true; }
                const auto delta=choice.find("delta");
                if(delta==choice.end() || !delta->is_object()){ continue; }
                // 思考文本：deepseek 的 reasoning_content（或字符串型 reasoning）；不拼进 content，不触发 onDelta。
                std::string reasoning;
                const auto reasoningContent=delta->find("reasoning_content");
                if(reasoningContent!=delta->end() && reasoningContent->is_string()){ reasoning=reasoningContent->get<std::string>(); }
                if(reasoning.empty()){
                    const auto reasoningField=delta->find("reasoning");
                    if(reasoningField!=delta->end() && reasoningField->is_string()){ reasoning=reasoningField->get<std::string>(); }
                }
                if(!reasoning.empty() && onReasoning){
                    receivedReasoning=true;
                    onReasoning(reasoning);
                }
                const auto text=delta->find("content");
                if(text==delta->end() || !text->is_string()){ continue; }
                const std::string piece=text->get<std::string>();
                if(piece.empty()){ continue; }
                content+=piece;
                receivedAny=true;
                if(onDelta){ onDelta(piece); }
            }
        };

        auto receiver=[&](const char* data,std::size_t length)->bool{
            const auto elapsed=std::chrono::duration_cast<std::chrono::seconds>(
                std::chrono::steady_clock::now()-started).count();
            if(elapsed>=timeoutSec){ failure="超时"; return false; }
            pendingLine.append(data,length);
            std::size_t position=0;
            while((position=pendingLine.find('\n'))!=std::string::npos){
                std::string line=pendingLine.substr(0,position);
                pendingLine.erase(0,position+1);
                handleLine(std::move(line));
            }
            return true;
        };

        httplib::Result response;
        try{
            httplib::Client client(endpoint.schemeHost);
            client.set_connection_timeout(timeoutSec,0);
            client.set_read_timeout(timeoutSec,0);
            client.set_write_timeout(timeoutSec,0);
            client.set_follow_location(true);
            client.enable_server_certificate_verification(verifySSL);
            response=client.Post(endpoint.path,headers,body.dump(),"application/json",receiver);
            if(response){ status=response->status; }
        }
        catch(const std::exception& error){
            failure=std::string("请求异常: ")+error.what();
        }
        // 最后一行可能没有带换行符（例如紧跟在 usage chunk 后结束），补处理一次。
        if(!pendingLine.empty()){
            handleLine(std::move(pendingLine));
            pendingLine.clear();
        }

        if(failure.empty() && !response){
            failure=std::string("请求失败: ")+httplib::to_string(response.error());
        }
        if(failure.empty() && (status<200 || status>=300)){ failure="HTTP "+std::to_string(status); }
        if(failure.empty() && content.empty()){ failure="模型未返回文本"; }

        result.status=status;
        result.latencyMs=static_cast<long long>(std::chrono::duration_cast<std::chrono::milliseconds>(
            std::chrono::steady_clock::now()-started).count());
        result.truncated=truncated;
        result.content=content;

        if(failure.empty()){
            result.ok=true;
            result.error.clear();
            return result;
        }

        result.ok=false;
        result.error=failure;
        if(attempt<attempts){
            spdlog::warn("AI 流式 chat 失败（第 {}/{} 次）: {}",attempt,attempts,failure);
            if((receivedAny || receivedReasoning) && onReset){ onReset(); }
        }
        else{
            spdlog::error("AI 流式 chat 失败（已重试 {} 次）: {}",retry,failure);
        }
    }
    return result;
}

bool extractJson(const std::string& text,nlohmann::json& out){
    auto tryParse=[&out](const std::string& candidate)->bool{
        auto doc=nlohmann::json::parse(candidate,nullptr,false);
        if(doc.is_discarded()){ return false; }
        out=std::move(doc);
        return true;
    };
    if(tryParse(trimText(text))){ return true; }

    // 去掉 markdown 围栏：取第一对三个反引号之间的内容
    const auto firstFence=text.find("\x60\x60\x60");
    if(firstFence!=std::string::npos){
        auto innerStart=text.find('\n',firstFence);
        const auto secondFence=text.find("\x60\x60\x60",firstFence+3);
        if(innerStart!=std::string::npos && secondFence!=std::string::npos && innerStart<secondFence){
            if(tryParse(trimText(text.substr(innerStart+1,secondFence-innerStart-1)))){ return true; }
        }
    }

    const auto objectStart=text.find('{');
    const auto objectEnd=text.rfind('}');
    if(objectStart!=std::string::npos && objectEnd!=std::string::npos && objectEnd>objectStart){
        if(tryParse(text.substr(objectStart,objectEnd-objectStart+1))){ return true; }
    }
    const auto arrayStart=text.find('[');
    const auto arrayEnd=text.rfind(']');
    if(arrayStart!=std::string::npos && arrayEnd!=std::string::npos && arrayEnd>arrayStart){
        if(tryParse(text.substr(arrayStart,arrayEnd-arrayStart+1))){ return true; }
    }
    return false;
}

}  // namespace ai
