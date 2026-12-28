#include "ai/reportAnalyst.h"

#include<algorithm>
#include<cctype>
#include<chrono>
#include<cmath>
#include<map>
#include<string>
#include<utility>
#include<vector>

#include<spdlog/spdlog.h>

#include<unordered_set>
#include "ai/aiClient.h"
#include "ai/promptStore.h"
#include "analysis/analysisManager.h"
#include "api/file.h"
#include "api/hot_news.h"
#include "api/manager.h"
#include "builder/overviewBuilder.h"
#include "core/config.h"
#include "event/eventManager.h"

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
    std::string lower;
    lower.reserve(value.size());
    for(char ch:value){ lower.push_back(static_cast<char>(std::tolower(static_cast<unsigned char>(ch)))); }
    return lower=="true"||lower=="1"||lower=="yes"||lower=="on";
}

std::string trimText(const std::string& text){
    std::size_t begin=0;
    std::size_t end=text.size();
    while(begin<end && (text[begin]==' '||text[begin]=='\t'||text[begin]=='\r'||text[begin]=='\n')){ ++begin; }
    while(end>begin && (text[end-1]==' '||text[end-1]=='\t'||text[end-1]=='\r'||text[end-1]=='\n')){ --end; }
    return text.substr(begin,end-begin);
}

std::string stringOf(const nlohmann::json& object,const char* key){
    if(!object.is_object()){ return std::string(); }
    const auto found=object.find(key);
    return (found!=object.end() && found->is_string())?found->get<std::string>():std::string();
}

int intOf(const nlohmann::json& object,const char* key,int fallback){
    if(!object.is_object()){ return fallback; }
    const auto found=object.find(key);
    if(found==object.end()){ return fallback; }
    if(found->is_number_integer()){ return found->get<int>(); }
    if(found->is_number_unsigned()){ return static_cast<int>(found->get<unsigned long long>()); }
    if(found->is_number_float()){ return static_cast<int>(found->get<double>()); }
    if(found->is_string()){ try{ return std::stoi(found->get<std::string>()); }catch(...){ return fallback; } }
    return fallback;
}

double doubleOf(const nlohmann::json& object,const char* key,double fallback){
    if(!object.is_object()){ return fallback; }
    const auto found=object.find(key);
    if(found==object.end()){ return fallback; }
    if(found->is_number()){ return found->get<double>(); }
    if(found->is_string()){ try{ return std::stod(found->get<std::string>()); }catch(...){ return fallback; } }
    return fallback;
}

long long likesOf(const nlohmann::json& object){
    if(!object.is_object()){ return 0; }
    const auto found=object.find("likes");
    if(found==object.end()){ return 0; }
    if(found->is_number_integer()){ return found->get<long long>(); }
    if(found->is_number_unsigned()){ return static_cast<long long>(found->get<unsigned long long>()); }
    if(found->is_number_float()){ return static_cast<long long>(std::llround(found->get<double>())); }
    if(found->is_string()){ try{ return std::stoll(found->get<std::string>()); }catch(...){ return 0; } }
    return 0;
}

std::size_t utf8Width(unsigned char lead){
    if((lead>>5)==0x6){ return 2; }
    if((lead>>4)==0xE){ return 3; }
    if((lead>>3)==0x1E){ return 4; }
    return 1;
}

/** @brief 按 UTF-8 字符数截断；超长时末尾加省略号。 */
std::string truncateChars(const std::string& text,std::size_t limit){
    std::size_t chars=0;
    std::size_t index=0;
    while(index<text.size() && chars<limit){
        std::size_t width=utf8Width(static_cast<unsigned char>(text[index]));
        if(index+width>text.size()){ width=text.size()-index; }
        index+=width;
        ++chars;
    }
    if(index>=text.size()){ return text; }
    return text.substr(0,index)+"…";
}

/** @brief UTF-8 码点计数（续字节 0b10xxxxxx 不计数）；只用于正文流式进度统计。 */
long long countUtf8Chars(const std::string& text){
    long long count=0;
    for(unsigned char ch:text){ if((ch&0xC0)!=0x80){ ++count; } }
    return count;
}

std::string platformName(const std::string& code){
    if(code=="weibo"){ return "微博"; }
    if(code=="zhihu"){ return "知乎"; }
    if(code=="douyin"){ return "抖音"; }
    if(code=="bilibili"){ return "B 站"; }
    if(code=="baidu"){ return "百度热搜"; }
    if(code=="cctv"){ return "央视新闻"; }
    if(code=="xhs"){ return "小红书"; }
    if(code=="other"){ return "其他"; }
    if(code=="unknown"){ return "未知"; }
    return code;
}

/** @brief 评论里的平台展示名/码 -> 规范平台码。 */
std::string commentPlatformCode(const std::string& name){
    if(name=="微博"||name=="weibo"){ return "weibo"; }
    if(name=="知乎"||name=="zhihu"){ return "zhihu"; }
    if(name=="抖音"||name=="douyin"){ return "douyin"; }
    if(name=="B站"||name=="B 站"||name=="b站"||name=="bilibili"){ return "bilibili"; }
    if(name=="百度"||name=="百度热搜"||name=="baidu"){ return "baidu"; }
    if(name=="央视"||name=="央视新闻"||name=="cctv"){ return "cctv"; }
    if(name=="小红书"||name=="xhs"){ return "xhs"; }
    if(name.empty()){ return "unknown"; }
    return "other";
}

}  // namespace

reportAnalyst& reportAnalyst::getInstance(){
    static reportAnalyst instance;
    return instance;
}

bool reportAnalyst::enabled() const{
    return configBool("AIReportEnabled",true) && aiClient::getInstance().enabled();
}

nlohmann::json reportAnalyst::buildCommentData(const nlohmann::json& comments,const nlohmann::json& insight){
    nlohmann::json out=nlohmann::json::object();
    std::vector<nlohmann::json> rows;
    if(comments.is_array()){
        for(const auto& comment:comments){
            if(comment.is_object()){ rows.push_back(comment); }
        }
    }
    int positive=0,negative=0,neutral=0;
    int support=0,question=0,neutralStance=0;
    int modelLabels=0,rulesLabels=0;
    std::map<std::string,int> platformCounts;
    struct rankedComment{ long long likes; std::size_t index; };
    std::vector<rankedComment> ranked;
    for(std::size_t i=0;i<rows.size();++i){
        const auto& comment=rows[i];
        // 情感一律按全部评论的 score 规则口径统计，不受 labelSource 影响。
        const double score=doubleOf(comment,"score",0.0);
        if(score>=0.30){ ++positive; }
        else if(score<=-0.30){ ++negative; }
        else{ ++neutral; }
        const std::string stance=stringOf(comment,"stance");
        if(stance=="support"){ ++support; }
        else if(stance=="question"){ ++question; }
        else{ ++neutralStance; }
        if(stringOf(comment,"labelSource")=="model"){ ++modelLabels; }
        else{ ++rulesLabels; }
        ++platformCounts[commentPlatformCode(stringOf(comment,"platform"))];
        ranked.push_back({likesOf(comment),i});
    }
    const int total=static_cast<int>(rows.size());
    auto percent=[total](int part){
        return total>0?static_cast<int>(100.0*part/total+0.5):0;
    };
    int positivePct=percent(positive);
    int negativePct=percent(negative);
    if(positivePct+negativePct>100){ negativePct=std::max(0,100-positivePct); }
    const int neutralPct=std::max(0,100-positivePct-negativePct);
    int supportPct=percent(support);
    int questionPct=percent(question);
    if(supportPct+questionPct>100){ questionPct=std::max(0,100-supportPct); }
    const int neutralStancePct=std::max(0,100-supportPct-questionPct);

    out["sampleCount"]=total;
    std::vector<std::pair<std::string,int>> platformEntries(platformCounts.begin(),platformCounts.end());
    std::sort(platformEntries.begin(),platformEntries.end(),[](const auto& left,const auto& right){
        if(left.second!=right.second){ return left.second>right.second; }
        return left.first<right.first;
    });
    nlohmann::json platforms=nlohmann::json::array();
    for(const auto& [code,count]:platformEntries){
        platforms.push_back(nlohmann::json{{"platform",code},{"name",platformName(code)},{"count",count}});
    }
    out["platforms"]=std::move(platforms);
    out["sentiment"]=nlohmann::json{{"positive",positivePct},{"neutral",neutralPct},{"negative",negativePct}};
    out["stance"]=nlohmann::json{{"support",supportPct},{"neutral",neutralStancePct},{"question",questionPct}};
    out["labelCoverage"]=nlohmann::json{{"model",modelLabels},{"rules",rulesLabels}};
    out["insight"]=(insight.is_object()?insight:nlohmann::json::object());

    std::stable_sort(ranked.begin(),ranked.end(),[](const rankedComment& left,const rankedComment& right){
        return left.likes>right.likes;
    });
    nlohmann::json representatives=nlohmann::json::array();
    for(std::size_t i=0;i<ranked.size() && i<8;++i){
        const auto& comment=rows[ranked[i].index];
        std::string stance=stringOf(comment,"stance");
        if(stance.empty()){ stance="neutral"; }
        representatives.push_back(nlohmann::json{
            {"text",truncateChars(stringOf(comment,"text"),200)},
            {"likes",ranked[i].likes},
            {"stance",stance},
            {"score",doubleOf(comment,"score",0.0)}
        });
    }
    out["representativeComments"]=std::move(representatives);
    return out;
}

nlohmann::json reportAnalyst::buildData(const std::string& range,const std::string& reportTitle,const std::string& period,
                                         const std::string& generatedAt,const nlohmann::json& overview,
                                         const nlohmann::json& events,const nlohmann::json& keywords) const{
    nlohmann::json data=nlohmann::json::object();
    api::hotNewsApi& hot=api::hotNewsApi::getInstance();
    data["meta"]=nlohmann::json{
        {"generatedAt",generatedAt},{"range",range},{"period",period},
        {"reportTitle",reportTitle},{"snapshotAt",hot.getUpdatedAt()}
    };

    // overview 只取快照指标；趋势统一放到 trends 的三套历史窗口里，避免口径混淆。
    nlohmann::json overviewFields=nlohmann::json::object();
    if(overview.is_object()){
        for(const char* key:{"volume","active","activeTop10","positive","neutral","negative","health","healthLabel"}){
            const auto found=overview.find(key);
            if(found!=overview.end()){ overviewFields[key]=*found; }
        }
    }
    data["overview"]=std::move(overviewFields);

    nlohmann::json trends=nlohmann::json::object();
    for(const char* trendRange:{"24h","7d","30d"}){
        nlohmann::json trend=nlohmann::json::object();
        try{
            const nlohmann::json built=builder::overviewBuilder::getInstance().build(trendRange);
            const auto found=built.find("trend");
            if(found!=built.end() && found->is_object()){ trend=*found; }
        }
        catch(const std::exception& exception){
            spdlog::warn("AI 简报趋势数据组装失败（{}）：{}",trendRange,exception.what());
        }
        trends[trendRange]=std::move(trend);
    }
    data["trends"]=std::move(trends);

    // 六平台最新快照：count 与 hotList 同源（getData(code) 的条目数组）。
    nlohmann::json platforms=nlohmann::json::array();
    nlohmann::json hotList=nlohmann::json::array();
    for(const char* code:api::hotNewsApi::Platforms::all){
        const nlohmann::json rows=hot.getData(code);
        int count=0;
        if(rows.is_array()){
            for(const auto& row:rows){
                if(!row.is_object()){ continue; }
                const std::string title=stringOf(row,"title");
                if(title.empty()){ continue; }
                hotList.push_back(nlohmann::json{{"platform",code},{"rank",intOf(row,"rank",0)},{"title",title}});
                ++count;
            }
        }
        platforms.push_back(nlohmann::json{{"platform",code},{"name",platformName(code)},{"count",count}});
    }
    data["platforms"]=std::move(platforms);
    data["hotList"]=std::move(hotList);

    nlohmann::json keywordList=nlohmann::json::array();
    if(keywords.is_array()){
        for(const auto& keyword:keywords){
            if(keywordList.size()>=30){ break; }
            if(!keyword.is_object()){ continue; }
            keywordList.push_back(nlohmann::json{{"word",stringOf(keyword,"word")},{"weight",intOf(keyword,"weight",0)}});
        }
    }
    data["keywords"]=std::move(keywordList);

    nlohmann::json topEvents=nlohmann::json::array();
    int eventsWithComments=0;
    int totalComments=0;
    api::fileApi* files=api::apiManager::getInstance().getApi<api::fileApi>(api::apiManager::apiNames::file);
    if(events.is_array()){
        for(const auto& card:events){
            if(!card.is_object()){ continue; }
            const std::string eventId=stringOf(card,"id");
            if(eventId.empty()){ continue; }
            nlohmann::json raw=nlohmann::json::object();
            if(eventManager::getInstance().find(eventId,raw)!=ReturnStatus::ok || !raw.is_object()){
                raw=nlohmann::json::object();
            }
            nlohmann::json item=nlohmann::json::object();
            item["id"]=eventId;
            item["topRank"]=intOf(card,"topRank",0);
            item["rank"]=intOf(card,"rank",0);
            item["title"]=stringOf(card,"title");
            item["category"]=stringOf(card,"category");
            const auto cardKeywords=card.find("keywords");
            item["keywords"]=(cardKeywords!=card.end() && cardKeywords->is_array())?*cardKeywords:nlohmann::json::array();
            const auto cardSources=card.find("sources");
            item["sources"]=(cardSources!=card.end() && cardSources->is_array())?*cardSources:nlohmann::json::array();
            // 原始时间与完整排名历史只在 eventManager 的 raw 里；不放 url。
            item["firstSeen"]=stringOf(raw,"firstSeen");
            item["lastSeen"]=stringOf(raw,"lastSeen");
            std::string summary=stringOf(raw,"summary");
            if(summary.empty()){ summary=stringOf(card,"summary"); }
            item["summary"]=summary;
            const auto history=raw.find("rankHistory");
            item["rankHistory"]=(history!=raw.end() && history->is_array())?*history:nlohmann::json::array();
            const auto eventAi=card.find("ai");
            item["ai"]=(eventAi!=card.end() && eventAi->is_object())?*eventAi:nlohmann::json::object();

            if(files!=nullptr){
                const nlohmann::json comments=files->loadComments(eventId);
                if(comments.is_array() && !comments.empty()){
                    item["commentData"]=buildCommentData(comments,analysisManager::getInstance().getCommentInsight(eventId));
                    ++eventsWithComments;
                    totalComments+=static_cast<int>(comments.size());
                }
            }
            topEvents.push_back(std::move(item));
        }
    }
    data["topEvents"]=std::move(topEvents);
    data["commentCoverage"]=nlohmann::json{
        {"eventsWithComments",eventsWithComments},
        {"totalComments",totalComments},
        {"eventsTotal",static_cast<int>(data["topEvents"].size())}
    };
    return data;
}

std::string reportAnalyst::systemPrompt(){
    return prompts::load("report_system.md", R"REPORT_PROMPT(你是「观澜」舆情简报的中文分析师。用户消息是一条 JSON 数据包（全部可用数据都在 user 的 JSON 里），请只基于它撰写结构化的舆情简报。

【输出格式】只输出一个 JSON 对象本身：不要 markdown 围栏、不要解释、不要任何前后缀文字。对象必须包含以下键（键名完全一致）：
{
  "headline": "一句话核心结论，不超过 30 字",
  "executiveSummary": "总体摘要，250~350 字",
  "sections": [
    {"title": "总体态势", "text": "120~250 字"},
    {"title": "重点事件解析", "text": "120~250 字"},
    {"title": "平台与关键词", "text": "120~250 字"},
    {"title": "情绪与立场", "text": "120~250 字"},
    {"title": "风险提示", "text": "120~250 字"},
    {"title": "关注建议", "text": "120~250 字"}
  ],
  "keySignals": ["3~5 条关键信号，每条一句话"],
  "suggestions": ["3~5 条可执行的关注或应对建议，每条一句话"],
  "citedEventIds": ["正文引用的事件 id，必须来自 topEvents[].id"],
  "dataGaps": ["数据不足之处，可为空数组"]
}

【数据怎么读】
- meta：generatedAt / range / period / reportTitle / snapshotAt。
- overview：最新快照的汇总指标（volume 当前热榜条目数、active 活跃议题数、activeTop10 当前 Top10 事件数、positive/neutral/negative 标题情感估计百分比、health/healthLabel 健康度）。它是最新快照，不是 24h 窗口统计。
- trends：24h / 7d / 30d 三套历史窗口趋势，各含 labels、total、negative、peak、peakIndex、sum；只能用来描述对应时间窗口的走势，不要拿 trends.sum 当 overview.volume。
- platforms：六个平台最新快照的条数与中文名；hotList：最新快照的全部热榜条目（platform/rank/title）；keywords：当前 range 的高频关键词 top30（word/weight，weight 是相对权重，不是讨论量）。
- topEvents：当前各平台 Top10 去重后的全部事件（约 60 个），字段有 id、topRank、rank、title、category、keywords、sources、firstSeen、lastSeen、summary、rankHistory（完整排名历史）、ai（事件 AI 研判，可能为空）、commentData（仅有评论语料的事件才有）。
- commentData：sampleCount、platforms、sentiment（positive/neutral/negative 百分比，按全部评论 score 以 ±0.30 为界的规则口径）、stance（support/neutral/question 百分比）、labelCoverage{model,rules}（情感/立场标签来自模型或规则的条数）、insight（已归档的评论洞察：summary/keywords/keyFindings/positive/neutral/negative/source/model/sampleCount/generatedAt）、representativeComments（按点赞降序的前 8 条：text/likes/stance/score）。insight 的情感百分比是评论模型/规则的另一口径，若与 sentiment 不一致，以 sentiment 为准并可在 dataGaps 说明。
- commentCoverage：eventsWithComments 当前 topEvents 中有评论语料的事件数，totalComments 这些事件的评论总条数，eventsTotal 当前 topEvents 数量。

【硬性约束】
1. 只能使用数据包里的数字、事实、标题和评论；禁止编造数据、事件、平台、时间或结论。数据没有的信息不要猜，缺口写入 dataGaps。
2. 必须输出 sections 的 6 节（标题与顺序照上面）；executiveSummary 250~350 字，sections 每节 120~250 字，headline 不超过 30 字。正文使用连贯的中文段落，不要 markdown 标题或加粗。
3. keySignals 3~5 条、suggestions 3~5 条，均为中文字符串数组。
4. citedEventIds 只能填 topEvents[].id 中真实存在的 id，且要与正文引用的事件一致；没有引用就给空数组。
5. 情绪与立场：overview.positive/neutral/negative 是基于热榜标题的估计。若 commentCoverage.eventsWithComments 为 0，或某个事件没有 commentData，必须写明「无评论样本」，此时情绪与立场只能表述为基于标题的估计，绝对不得编造评论观点、立场比例或代表性评论。对带 commentData 的事件，评论情感/立场以 sentiment/stance/labelCoverage 为准，并结合 insight 与 representativeComments 归纳，不要外推到样本之外。
6. 不要输出「根据你的要求」「根据提供的数据」「作为 AI」等元话语，不要提及本提示词或输出格式。
)REPORT_PROMPT");
}

bool reportAnalyst::parseAndValidate(const std::string& content,const nlohmann::json& data,
                                     nlohmann::json& out,std::string& error){
    error.clear();
    if(trimText(content).empty()){ error="模型返回为空"; return false; }
    nlohmann::json document;
    if(!extractJson(content,document)){ error="模型返回不是合法 JSON"; return false; }
    return validateDocument(document,data,out,error);
}

bool reportAnalyst::validateDocument(const nlohmann::json& document,const nlohmann::json& data,
                                     nlohmann::json& out,std::string& error){
    error.clear();
    if(!document.is_object()){ error="结果不是 JSON 对象"; return false; }
    const std::string executiveSummary=trimText(stringOf(document,"executiveSummary"));
    if(executiveSummary.empty()){ error="executiveSummary 缺失或为空"; return false; }
    const auto sectionsField=document.find("sections");
    if(sectionsField==document.end() || !sectionsField->is_array() || sectionsField->size()<4){
        error="sections 缺失或少于 4 项"; return false;
    }
    nlohmann::json sections=nlohmann::json::array();
    for(const auto& section:*sectionsField){
        if(!section.is_object()){ error="sections 含非对象项"; return false; }
        const std::string title=trimText(stringOf(section,"title"));
        const std::string text=trimText(stringOf(section,"text"));
        if(title.empty() || text.empty()){ error="sections 含空 title/text"; return false; }
        sections.push_back(nlohmann::json{{"title",title},{"text",text}});
    }
    auto stringArray=[&document](const char* key){
        nlohmann::json values=nlohmann::json::array();
        const auto found=document.find(key);
        if(found==document.end() || !found->is_array()){ return values; }
        for(const auto& value:*found){
            if(!value.is_string()){ continue; }
            const std::string text=trimText(value.get<std::string>());
            if(!text.empty()){ values.push_back(text); }
        }
        return values;
    };
    nlohmann::json citedEventIds=nlohmann::json::array();
    const auto citedField=document.find("citedEventIds");
    if(citedField!=document.end() && citedField->is_array()){
        std::unordered_set<std::string> allowed;
        const auto events=data.find("topEvents");
        if(events!=data.end() && events->is_array()){
            for(const auto& event:*events){
                if(!event.is_object()){ continue; }
                const std::string id=stringOf(event,"id");
                if(!id.empty()){ allowed.insert(id); }
            }
        }
        std::unordered_set<std::string> seen;
        for(const auto& value:*citedField){
            if(!value.is_string()){ continue; }
            const std::string id=trimText(value.get<std::string>());
            if(id.empty() || allowed.find(id)==allowed.end() || !seen.insert(id).second){ continue; }
            citedEventIds.push_back(id);
        }
    }
    out=nlohmann::json::object();
    out["headline"]=trimText(stringOf(document,"headline"));
    out["executiveSummary"]=executiveSummary;
    out["sections"]=std::move(sections);
    out["keySignals"]=stringArray("keySignals");
    out["suggestions"]=stringArray("suggestions");
    out["citedEventIds"]=std::move(citedEventIds);
    out["dataGaps"]=stringArray("dataGaps");
    return true;
}

nlohmann::json reportAnalyst::reportFields(const nlohmann::json& document,const std::string& model){
    nlohmann::json fields=nlohmann::json::object();
    auto arrayField=[&document](const char* key){
        const auto found=document.find(key);
        return (found!=document.end() && found->is_array())?*found:nlohmann::json::array();
    };
    fields["summary"]=stringOf(document,"executiveSummary");
    fields["sections"]=arrayField("sections");
    fields["headline"]=stringOf(document,"headline");
    fields["keySignals"]=arrayField("keySignals");
    fields["suggestions"]=arrayField("suggestions");
    fields["citedEventIds"]=arrayField("citedEventIds");
    fields["dataGaps"]=arrayField("dataGaps");
    fields["source"]="model";
    fields["model"]=model;
    return fields;
}

bool reportAnalyst::analyze(const nlohmann::json& data,nlohmann::json& out,std::string& error,long long* latencyMs,
                             const std::function<void(long long)>& onContentProgress,
                             const std::function<void(long long)>& onReasoningProgress) const{
    error.clear();
    if(latencyMs!=nullptr){ *latencyMs=0; }
    if(!enabled()){ error="AI 简报未启用"; return false; }
    int maxTokens=configInt("AIReportMaxTokens",12000);
    if(maxTokens<=0){ maxTokens=12000; }
    int timeoutSec=configInt("AIReportTimeoutSec",300);
    if(timeoutSec<=0){ timeoutSec=300; }
    const std::string model=aiClient::getInstance().model();
    nlohmann::json messages=nlohmann::json::array();
    messages.push_back(nlohmann::json{{"role","system"},{"content",systemPrompt()}});
    const std::string defaultUserTemplate="{data_json}";
    const std::string userTemplate=prompts::load("report_user.md",defaultUserTemplate);
    const bool userTemplateValid=userTemplate.find("{data_json}")!=std::string::npos;
    if(!userTemplateValid){ spdlog::warn("report_user.md 缺少 {data_json} 占位符，回退默认 user 模板"); }
    const std::string userContent=userTemplateValid?prompts::render(userTemplate,{{"data_json",data.dump()}}):data.dump();
    messages.push_back(nlohmann::json{{"role","user"},{"content",userContent}});
    const auto started=std::chrono::steady_clock::now();
    // 流式等待完整回复：onDelta 只计 delta.content 字符数，onReasoning 只计思考文本字符数；
    // retryOverride=1（失败最多再试一次）；默认 AIModel。
    // 已收到部分正文/思考后流中断重试时，aiClient 先调 reset，本函数把两个计数归零后重新累计。
    long long contentChars=0;
    long long reasoningChars=0;
    const chatResult result=aiClient::getInstance().chatStream(
        messages,
        [&](const std::string& delta){
            contentChars+=countUtf8Chars(delta);
            if(onContentProgress){ onContentProgress(contentChars); }
        },
        maxTokens,0.3,
        [&](){
            contentChars=0;
            reasoningChars=0;
            if(onContentProgress){ onContentProgress(0); }
            if(onReasoningProgress){ onReasoningProgress(0); }
        },
        timeoutSec,1,chatOptions(),
        [&](const std::string& delta){
            reasoningChars+=countUtf8Chars(delta);
            if(onReasoningProgress){ onReasoningProgress(reasoningChars); }
        });
    const long long elapsedMs=static_cast<long long>(std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::steady_clock::now()-started).count());
    if(latencyMs!=nullptr){ *latencyMs=elapsedMs; }
    if(!result.ok){
        error=result.error.empty()?"模型调用失败":result.error;
        spdlog::warn("AI 简报模型调用失败（模型 {}，耗时 {} ms，usage reasoning_tokens={} completion_tokens={} prompt_tokens={}，正文 {} 字，思考 {} 字）：{}",
                     model,elapsedMs,result.reasoningTokens,result.completionTokens,result.promptTokens,contentChars,reasoningChars,error);
        return false;
    }
    nlohmann::json document;
    if(!parseAndValidate(result.content,data,document,error)){
        if(result.truncated){ error+="（模型输出被截断）"; }
        spdlog::warn("AI 简报模型输出校验失败（模型 {}，耗时 {} ms，usage reasoning_tokens={} completion_tokens={} prompt_tokens={}，正文 {} 字，思考 {} 字）：{}",
                     model,elapsedMs,result.reasoningTokens,result.completionTokens,result.promptTokens,contentChars,reasoningChars,error);
        return false;
    }
    out=std::move(document);
    spdlog::info("AI 简报模型调用成功：模型 {}，耗时 {} ms，sections {} 节，usage reasoning_tokens={} completion_tokens={} prompt_tokens={}，正文 {} 字，思考 {} 字",
                 model,elapsedMs,out["sections"].size(),result.reasoningTokens,result.completionTokens,result.promptTokens,contentChars,reasoningChars);
    return true;
}

}  // namespace ai
