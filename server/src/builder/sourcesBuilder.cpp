#include "builder/sourcesBuilder.h"

#include <cstdio>
#include <string>
#include <vector>

#include "api/hot_news.h"

namespace builder{
namespace{

std::string platformName(const std::string& code){
    if(code=="weibo"){ return "微博"; }
    if(code=="zhihu"){ return "知乎"; }
    if(code=="douyin"){ return "抖音"; }
    if(code=="bilibili"){ return "B 站"; }
    if(code=="baidu"){ return "百度热搜"; }
    if(code=="cctv"){ return "央视新闻"; }
    return code;
}

std::string platformTone(const std::string& code){
    if(code=="bilibili"){ return "bili"; }
    return code;
}

std::string latencyText(int milliseconds){
    char buffer[16]={};
    std::snprintf(buffer,sizeof(buffer),"%.1fs",milliseconds/1000.0);
    return std::string(buffer);
}

}  // namespace

sourcesBuilder& sourcesBuilder::getInstance(){
    static sourcesBuilder instance;
    return instance;
}

nlohmann::json sourcesBuilder::buildSources() const{
    auto& hot=api::hotNewsApi::getInstance();
    const nlohmann::json status=hot.status();
    const nlohmann::json platforms=status.value("platforms",nlohmann::json::object());

    int total=0;
    for(const char* code:api::hotNewsApi::Platforms::all){
        const auto found=platforms.find(code);
        if(found==platforms.end() || !found->is_object()){ continue; }
        total+=found->value("count",0);
    }

    nlohmann::json sources=nlohmann::json::array();
    for(const char* code:api::hotNewsApi::Platforms::all){
        const auto found=platforms.find(code);
        if(found==platforms.end() || !found->is_object()){ continue; }
        const int count=found->value("count",0);
        const std::string error=found->value("error",std::string());
        const int share=total>0?static_cast<int>((100.0*count/total)+0.5):0;
        sources.push_back(nlohmann::json{{"name",platformName(code)},{"count",count},
                                          {"share",share},
                                          {"status",error.empty()?"正常":"异常"},
                                          {"latency",latencyText(found->value("latencyMs",0))},
                                          {"tone",platformTone(code)}});
    }
    return sources;
}

nlohmann::json sourcesBuilder::buildPipeline() const{
    return nlohmann::json::array({
        nlohmann::json{{"n","01"},{"title","热搜聚合"},{"tech","公开热榜 API · 定时任务"},
                       {"desc","按配置间隔拉取公开热榜，保留快照、来源与抓取时间。"}},
        nlohmann::json{{"n","02"},{"title","标题归一化"},{"tech","全角转半角 · 去标点"},
                       {"desc","统一标题写法，供跨平台别名匹配与相似度比较。"}},
        nlohmann::json{{"n","03"},{"title","事件归并"},{"tech","2-gram 相似度"},
                       {"desc","相似度达到阈值的标题并入同一事件，未达标的进入待确认日志。"}},
        nlohmann::json{{"n","04"},{"title","标题研判"},{"tech","规则词表"},
                       {"desc","基于标题用词估计情绪极性与事件分类，仅作参考。"}},
        nlohmann::json{{"n","05"},{"title","语料分析"},{"tech","CSV 导入 · AI 评论模型 + 规则兜底"},
                       {"desc","导入公开评论样本后，由评论模型逐条标注情感与立场并生成观点摘要；失败时回退规则版，样本量随页面展示。"}},
    });
}

nlohmann::json sourcesBuilder::buildModels() const{
    return nlohmann::json::array({
        nlohmann::json{{"icon","target"},{"title","事件抽取"},
                       {"desc","把多平台热榜标题归并为事件，并记录平台与排名轨迹。"},
                       {"tag","相似度 + 别名表"},{"value","规则版"}},
        nlohmann::json{{"icon","heart"},{"title","情感估计"},
                       {"desc","标题情绪由规则词表估计；上传评论后由 AI 评论模型给出正 / 中 / 负占比（失败回退规则版）。"},
                       {"tag","规则词表 + AI 评论模型"},{"value","模型版"}},
        nlohmann::json{{"icon","users"},{"title","立场识别"},
                       {"desc","对已上传评论逐条给出支持 / 中立 / 质疑标签，并聚合为立场占比（失败回退规则版）。"},
                       {"tag","AI 评论模型"},{"value","模型版"}},
        nlohmann::json{{"icon","sparkles"},{"title","简报生成"},
                       {"desc","汇总监测指标、Top10 事件、趋势与评论洞察，生成六节 AI 舆情简报；模型失败时回退本地模板。"},
                       {"tag","AI 模型 + 模板兜底"},{"value","需人工复核"}},
    });
}

nlohmann::json sourcesBuilder::build() const{
    auto& hot=api::hotNewsApi::getInstance();
    const std::string updatedAt=hot.getUpdatedAt();
    nlohmann::json result;
    result["lastSync"]=updatedAt.size()>=16?updatedAt.substr(11,5):std::string();
    result["sources"]=buildSources();
    result["pipeline"]=buildPipeline();
    result["models"]=buildModels();
    return result;
}

}  // namespace builder
