#include "ai/commentAnalyst.h"

#include<algorithm>
#include<chrono>
#include<cctype>
#include<cmath>
#include<string>
#include<thread>
#include<vector>

#include<spdlog/spdlog.h>

#include "ai/aiClient.h"
#include "ai/promptStore.h"
#include "core/config.h"

namespace ai{
namespace{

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

std::string configString(const std::string& key,const std::string& fallback){
    const std::string value=core::Config::getInstance().get(key).toString();
    return value.empty()?fallback:value;
}

std::string trimText(const std::string& text){
    std::size_t begin=0;
    std::size_t end=text.size();
    while(begin<end && (text[begin]==' '||text[begin]=='\t'||text[begin]=='\r'||text[begin]=='\n')){ ++begin; }
    while(end>begin && (text[end-1]==' '||text[end-1]=='\t'||text[end-1]=='\r'||text[end-1]=='\n')){ --end; }
    return text.substr(begin,end-begin);
}

std::string lowerText(std::string text){
    for(char& ch:text){ ch=static_cast<char>(std::tolower(static_cast<unsigned char>(ch))); }
    return text;
}

/** @brief UTF-8 码点计数（续字节 0b10xxxxxx 不计数，delta 切在多字节字符中间也正确）。 */
long long countUtf8Chars(const std::string& text){
    long long count=0;
    for(unsigned char ch:text){ if((ch&0xC0)!=0x80){ ++count; } }
    return count;
}

/** @brief 把 \uXXXX 的 4 位十六进制解成码点；失败返回 -1。 */
int hex4(const std::string& raw,std::size_t start){
    int value=0;
    for(std::size_t i=start;i<start+4 && i<raw.size();++i){
        char ch=raw[i];
        int digit=-1;
        if(ch>='0'&&ch<='9'){ digit=ch-'0'; }
        else if(ch>='a'&&ch<='f'){ digit=ch-'a'+10; }
        else if(ch>='A'&&ch<='F'){ digit=ch-'A'+10; }
        else{ return -1; }
        value=value*16+digit;
    }
    return value;
}

void appendUtf8(std::string& out,unsigned int codepoint){
    if(codepoint<=0x7F){ out.push_back(static_cast<char>(codepoint)); }
    else if(codepoint<=0x7FF){ out.push_back(static_cast<char>(0xC0|(codepoint>>6))); out.push_back(static_cast<char>(0x80|(codepoint&0x3F))); }
    else if(codepoint<=0xFFFF){ out.push_back(static_cast<char>(0xE0|(codepoint>>12))); out.push_back(static_cast<char>(0x80|((codepoint>>6)&0x3F))); out.push_back(static_cast<char>(0x80|(codepoint&0x3F))); }
    else{ out.push_back(static_cast<char>(0xF0|(codepoint>>18))); out.push_back(static_cast<char>(0x80|((codepoint>>12)&0x3F))); out.push_back(static_cast<char>(0x80|((codepoint>>6)&0x3F))); out.push_back(static_cast<char>(0x80|(codepoint&0x3F))); }
}

/**
 * @brief 从流式 JSON 原文里抠出 "summary" 字段已生成的文本（不完整也行）。
 * 要求模型把 summary 放在第一个字段；找不到或还没开始返回空串。
 */
std::string partialSummary(const std::string& raw){
    const std::string key="\"summary\"";
    const auto keyPos=raw.find(key);
    if(keyPos==std::string::npos){ return {}; }
    auto colon=raw.find(':',keyPos+key.size());
    if(colon==std::string::npos){ return {}; }
    std::size_t i=colon+1;
    while(i<raw.size() && (raw[i]==' '||raw[i]=='\n'||raw[i]=='\r'||raw[i]=='\t')){ ++i; }
    if(i>=raw.size() || raw[i]!='"'){ return {}; }
    ++i;
    std::string text;
    while(i<raw.size()){
        const char ch=raw[i];
        if(ch=='"'){ break; }
        if(ch!='\\'){ text.push_back(ch); ++i; continue; }
        if(i+1>=raw.size()){ break; }
        const char esc=raw[i+1];
        if(esc=='u'){
            if(i+5>=raw.size()){ break; }
            const int code=hex4(raw,i+2);
            if(code<0){ break; }
            appendUtf8(text,static_cast<unsigned int>(code));
            i+=6;
            continue;
        }
        switch(esc){
            case 'n': text.push_back('\n'); break;
            case 'r': text.push_back('\r'); break;
            case 't': text.push_back('\t'); break;
            case '"': text.push_back('"'); break;
            case '\\': text.push_back('\\'); break;
            case '/': text.push_back('/'); break;
            default: text.push_back(esc); break;
        }
        i+=2;
    }
    return text;
}

void sleepRetry(int attempt){
    const long long seconds=std::min<long long>(15,1LL<<std::min(attempt-1,3));
    std::this_thread::sleep_for(std::chrono::seconds(seconds));
}

std::string systemPrompt(){
    return prompts::load("comment_system.md",
        "你是中文舆情分析师。用户给出一批带编号的评论。"
        "只输出一个 JSON 对象（不要 markdown 围栏、不要解释文字），字段顺序必须是 summary 在最前，随后 keywords、keyFindings、labels。"
        "summary 是这批评论的整体观点摘要，150 到 250 字，必须写清整体态度、2 到 3 个主要观点或分歧、情绪基调；"
        "keywords 是 3 到 6 个关键词字符串数组；"
        "keyFindings 是 3 到 5 条关键发现字符串数组，每条一句话，概括主要观点、分歧或情绪特征；"
        "labels 是数组，每条含 index（对应评论编号的整数）、sentiment（positive/neutral/negative）、"
        "score（-1 到 1 的数字，负面为负）、stance（support/neutral/question）。"
        "labels 必须用唯一的 index 覆盖本批全部评论（0 到 N-1 每个恰好一次），不要遗漏或重复，也不要编造评论。");
}

}  // namespace

commentAnalyst& commentAnalyst::getInstance(){
    static commentAnalyst instance;
    return instance;
}

bool commentAnalyst::enabled() const{
    return configBool("AICommentEnabled",true) && aiClient::getInstance().enabled();
}

commentAnalysis commentAnalyst::analyze(const nlohmann::json& comments,const deltaCallback& onDelta,
                                        const std::function<void()>& onReset,
                                        const std::function<void(long long)>& onContentProgress)const{
    commentAnalysis out;
    out.source="rules";
    if(!comments.is_array() || comments.empty()){ out.error="没有评论可分析"; return out; }
    if(!enabled()){ out.error="评论 AI 分析未启用"; return out; }

    const int total=static_cast<int>(comments.size());
    const int configuredBatch=configInt("AICommentBatch",0);
    const int batchSize=configuredBatch>0?configuredBatch:std::max(1,total);
    const int budgetSec=std::max(1,configInt("AICommentBudgetSec",3600));
    const int timeoutSec=std::max(1,configInt("AICommentTimeoutSec",600));
    const int maxTokens=std::max(1,configInt("AICommentMaxTokens",120000));
    const int retry=std::max(0,configInt("AIRetry",8));
    const auto started=std::chrono::steady_clock::now();
    auto remainingSeconds=[&](){
        const long long used=std::chrono::duration_cast<std::chrono::seconds>(
            std::chrono::steady_clock::now()-started).count();
        return static_cast<long long>(budgetSec)-used;
    };

    const std::string configuredModel=trimText(configString("AICommentModel",std::string()));
    const std::string commentModel=configuredModel.empty()?aiClient::getInstance().model():configuredModel;
    chatOptions options;
    options.model=commentModel;
    // reasoning_effort 只有 subq 评论模型需要；换用其他模型时不带该字段，避免不兼容。
    // 直接读配置值（默认 low 由 defaultConfig 兜底），显式配置为空串时不带。
    if(commentModel.rfind("subq",0)==0){
        options.reasoningEffort=trimText(core::Config::getInstance().get("AICommentReasoningEffort").toString());
    }
    out.model=commentModel;

    nlohmann::json allLabels=nlohmann::json::array();
    nlohmann::json allKeywords=nlohmann::json::array();
    nlohmann::json allFindings=nlohmann::json::array();
    std::string summary;
    int positive=0,neutral=0,negative=0;
    // 仅统计 chatStream 的 delta.content（非思考正文）；跨批累加，重试时回到本次 attempt 前。
    long long contentChars=0;
    // usage 合计：仅用于校准日志（subq 的实时思考文本加密，实际 reasoning_tokens 只能从 usage 得到）。
    long long totalPromptTokens=0;
    long long totalCompletionTokens=0;
    long long totalReasoningTokens=0;

    for(int start=0;start<total;start+=batchSize){
        const int end=std::min(total,start+batchSize);
        std::string commentLines;
        for(int i=start;i<end;++i){
            const auto& comment=comments[static_cast<std::size_t>(i)];
            const std::string text=comment.is_object()?comment.value("text",std::string()):std::string();
            commentLines+="["+std::to_string(i-start)+"] "+text+"\n";
        }
        const std::string userTemplate=prompts::load("comment_user.md",
            "评论列表（共 {comment_count} 条，编号从 0 开始）：\n{comments}\n请逐条给出 labels，并给出 summary、keywords 和 keyFindings。只输出 JSON。");
        const std::string user=prompts::render(userTemplate,
            {{"comment_count",std::to_string(end-start)},{"comments",commentLines}});

        nlohmann::json messages=nlohmann::json::array();
        messages.push_back(nlohmann::json{{"role","system"},{"content",systemPrompt()}});
        messages.push_back(nlohmann::json{{"role","user"},{"content",user}});

        nlohmann::json document;
        bool chunkOk=false;
        std::string chunkError="模型分析失败";
        for(int attempt=1;attempt<=retry+1;++attempt){
            const long long remain=remainingSeconds();
            if(remain<=0){ chunkError="超出评论 AI 分析总预算"; break; }
            const int thisTimeout=static_cast<int>(std::min<long long>(timeoutSec,remain));
            const long long attemptStartChars=contentChars;
            std::string raw;
            std::string lastSent;
            const chatResult result=aiClient::getInstance().chatStream(
                messages,
                [&](const std::string& delta){
                    contentChars+=countUtf8Chars(delta);
                    if(onContentProgress){ onContentProgress(contentChars); }
                    raw+=delta;
                    std::string partial=partialSummary(raw);
                    if(!partial.empty() && partial!=lastSent && onDelta){ lastSent=partial; onDelta(partial); }
                },
                maxTokens,0.3,
                [&](){
                    contentChars=attemptStartChars;
                    if(onContentProgress){ onContentProgress(contentChars); }
                    if(onReset){ onReset(); }
                },thisTimeout,0,options);
            if(result.ok){
                totalPromptTokens+=result.promptTokens;
                totalCompletionTokens+=result.completionTokens;
                totalReasoningTokens+=result.reasoningTokens;
                spdlog::info("评论 AI 第 {} 批模型返回：模型 {}，耗时 {} ms，usage reasoning_tokens={} completion_tokens={} prompt_tokens={}，正文累计 {} 字",
                             start/batchSize+1,out.model,result.latencyMs,result.reasoningTokens,result.completionTokens,result.promptTokens,contentChars);
                nlohmann::json parsed;
                if(extractJson(result.content,parsed) && parsed.is_object() &&
                   parsed.contains("labels") && parsed["labels"].is_array()){
                    // 覆盖校验：labels 必须用唯一 index 覆盖本批全部评论，否则重试（不能静默接受部分结果）。
                    const int expected=end-start;
                    std::vector<bool> seen(static_cast<std::size_t>(expected),false);
                    int covered=0;
                    for(const auto& label:parsed["labels"]){
                        if(!label.is_object()){ continue; }
                        const int index=label.value("index",-1);
                        if(index<0 || index>=expected || seen[static_cast<std::size_t>(index)]){ continue; }
                        seen[static_cast<std::size_t>(index)]=true;
                        ++covered;
                    }
                    if(covered==expected){
                        document=std::move(parsed);
                        chunkOk=true;
                        break;
                    }
                    chunkError="模型返回的 labels 未覆盖全部评论（有效 "+std::to_string(covered)+"/"+std::to_string(expected)+"）";
                }
                else{
                    chunkError="模型返回的 JSON 缺少 labels 数组";
                }
            }
            else{
                chunkError=result.error;
            }
            spdlog::warn("评论 AI 第 {} 批第 {}/{} 次失败: {}（评论 {}~{}；usage reasoning_tokens={} completion_tokens={} prompt_tokens={}）",
                         start/batchSize+1,attempt,retry+1,chunkError,start,end-1,result.reasoningTokens,result.completionTokens,result.promptTokens);
            if(attempt<=retry){
                contentChars=attemptStartChars;
                if(onContentProgress){ onContentProgress(contentChars); }
                if(onReset){ onReset(); }
                if(remainingSeconds()<=0){ chunkError="超出评论 AI 分析总预算"; break; }
                sleepRetry(attempt);
            }
        }
        if(!chunkOk){
            out.ok=false; out.error=chunkError; out.source="rules";
            spdlog::warn("评论 AI 分析结束（失败）：模型 {}，已累计 usage reasoning_tokens={} completion_tokens={} prompt_tokens={}，正文 {} 字，耗时 {} ms",
                         out.model,totalReasoningTokens,totalCompletionTokens,totalPromptTokens,contentChars,
                         static_cast<long long>(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now()-started).count()));
            return out;
        }

        if(summary.empty()){
            const auto found=document.find("summary");
            if(found!=document.end() && found->is_string()){ summary=found->get<std::string>(); }
        }
        const auto keywords=document.find("keywords");
        if(keywords!=document.end() && keywords->is_array() && allKeywords.size()<6){
            for(const auto& word:*keywords){
                if(!word.is_string() || allKeywords.size()>=6){ continue; }
                const std::string text=trimText(word.get<std::string>());
                if(text.empty()){ continue; }
                bool exists=false;
                for(const auto& existing:allKeywords){ if(existing.is_string() && existing.get<std::string>()==text){ exists=true; break; } }
                if(!exists){ allKeywords.push_back(text); }
            }
        }
        const auto findings=document.find("keyFindings");
        if(findings!=document.end() && findings->is_array()){
            for(const auto& finding:*findings){
                if(!finding.is_string() || allFindings.size()>=8){ continue; }
                const std::string text=trimText(finding.get<std::string>());
                if(text.empty()){ continue; }
                bool exists=false;
                for(const auto& existing:allFindings){ if(existing.is_string() && existing.get<std::string>()==text){ exists=true; break; } }
                if(!exists){ allFindings.push_back(text); }
            }
        }

        std::vector<bool> used(static_cast<std::size_t>(end-start),false);
        for(const auto& label:document["labels"]){
            if(!label.is_object()){ continue; }
            int index=label.value("index",-1);
            if(index<0 || index>=end-start || used[static_cast<std::size_t>(index)]){ continue; }
            used[static_cast<std::size_t>(index)]=true;

            std::string sentiment=lowerText(label.value("sentiment",std::string()));
            double score=0.0;
            const auto scoreField=label.find("score");
            if(scoreField!=label.end()){
                if(scoreField->is_number()){ score=scoreField->get<double>(); }
                else if(scoreField->is_string()){
                    try{ score=std::stod(scoreField->get<std::string>()); }catch(...){ score=0.0; }
                }
            }
            score=std::max(-1.0,std::min(1.0,score));
            if(sentiment!="positive" && sentiment!="neutral" && sentiment!="negative"){
                sentiment=score>=0.30?"positive":(score<=-0.30?"negative":"neutral");
            }
            std::string stance=lowerText(label.value("stance",std::string()));
            if(stance!="support" && stance!="neutral" && stance!="question"){ stance="neutral"; }
            if(sentiment=="positive"){ ++positive; }
            else if(sentiment=="negative"){ ++negative; }
            else{ ++neutral; }

            allLabels.push_back(nlohmann::json{{"index",start+index},{"sentiment",sentiment},
                                              {"score",score},{"stance",stance}});
        }
    }

    // positive/neutral/negative 统一输出百分比（按已标注评论计数换算，合计 100）。
    const int labelled=positive+neutral+negative;
    int positivePct=0,neutralPct=0,negativePct=0;
    if(labelled>0){
        positivePct=static_cast<int>(100.0*positive/labelled+0.5);
        negativePct=static_cast<int>(100.0*negative/labelled+0.5);
        if(positivePct+negativePct>100){ positivePct=std::max(0,100-negativePct); }
        neutralPct=std::max(0,100-positivePct-negativePct);
    }
    out.ok=true;
    out.error.clear();
    out.source="model";
    out.labels=std::move(allLabels);
    out.insight=nlohmann::json{{"summary",summary},{"keywords",allKeywords},{"keyFindings",allFindings},
                               {"positive",positivePct},{"neutral",neutralPct},{"negative",negativePct},
                               {"source","model"}};
    spdlog::info("评论 AI 分析完成：模型 {}，{} 条评论，耗时 {} ms，usage reasoning_tokens={} completion_tokens={} prompt_tokens={}，正文 {} 字",
                 out.model,total,static_cast<long long>(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now()-started).count()),
                 totalReasoningTokens,totalCompletionTokens,totalPromptTokens,contentChars);
    return out;
}

}  // namespace ai
