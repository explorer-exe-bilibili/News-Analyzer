#include "event/event.h"

#include <algorithm>
#include <string>
#include <vector>

namespace{

void appendUnique(std::vector<std::string>& target,const std::vector<std::string>& source){
    for(const auto& item:source){
        if(std::find(target.begin(),target.end(),item)==target.end()){ target.push_back(item); }
    }
}

}  // namespace

nlohmann::json event::build() const{
    nlohmann::json result;
    result["id"]=id;
    result["title"]=title;
    result["aliases"]=aliases;
    result["platforms"]=platforms;
    result["firstSeen"]=firstSeen;
    result["lastSeen"]=lastSeen;
    result["rankHistory"]=rankHistory.is_array()?rankHistory:nlohmann::json::array();
    result["corpusIds"]=corpusIds;
    if(!summary.empty()){ result["summary"]=summary; }
    if(!url.empty()){ result["url"]=url; }
    if(!source.empty()){ result["source"]=source; }
    return result;
}

event event::fromJson(const nlohmann::json& item){
    event result;
    if(!item.is_object()){ return result; }
    result.id=item.value("id",std::string());
    result.title=item.value("title",std::string());
    result.firstSeen=item.value("firstSeen",std::string());
    result.lastSeen=item.value("lastSeen",std::string());
    if(const auto it=item.find("aliases"); it!=item.end() && it->is_array()){
        for(const auto& alias:*it){ if(alias.is_string()){ result.aliases.push_back(alias.get<std::string>()); } }
    }
    if(const auto it=item.find("platforms"); it!=item.end() && it->is_array()){
        for(const auto& platform:*it){ if(platform.is_string()){ result.platforms.push_back(platform.get<std::string>()); } }
    }
    if(const auto it=item.find("corpusIds"); it!=item.end() && it->is_array()){
        for(const auto& batch:*it){ if(batch.is_string()){ result.corpusIds.push_back(batch.get<std::string>()); } }
    }
    const auto history=item.find("rankHistory");
    result.rankHistory=(history!=item.end() && history->is_array())?*history:nlohmann::json::array();
    if(const auto value=item.find("summary"); value!=item.end() && value->is_string()){ result.summary=value->get<std::string>(); }
    if(const auto value=item.find("url"); value!=item.end() && value->is_string()){ result.url=value->get<std::string>(); }
    if(const auto value=item.find("source"); value!=item.end() && value->is_string()){ result.source=value->get<std::string>(); }
    if(result.aliases.empty() && !result.title.empty()){ result.aliases.push_back(result.title); }
    return result;
}

void event::setTitle(const std::string& value){
    title=value;
    if(!value.empty()){ addAlias(value); }
}

void event::touch(const std::string& platform,int rank,const std::string& time){
    if(firstSeen.empty()){ firstSeen=time; }
    lastSeen=time;
    if(!platform.empty() && std::find(platforms.begin(),platforms.end(),platform)==platforms.end()){
        platforms.push_back(platform);
    }
    if(!rankHistory.is_array()){ rankHistory=nlohmann::json::array(); }
    if(!rankHistory.empty()){
        auto& last=rankHistory.back();
        if(last.value("time",std::string())==time && last.value("platform",std::string())==platform){
            last["rank"]=rank;
            return;
        }
    }
    rankHistory.push_back(nlohmann::json{{"time",time},{"platform",platform},{"rank",rank}});
}

bool event::addAlias(const std::string& rawTitle){
    if(rawTitle.empty() || hasAlias(rawTitle)){ return false; }
    aliases.push_back(rawTitle);
    return true;
}

bool event::hasAlias(const std::string& rawTitle) const{
    return std::find(aliases.begin(),aliases.end(),rawTitle)!=aliases.end();
}

void event::fillMetadata(const std::string& valueSummary,const std::string& valueUrl,const std::string& valueSource){
    if(summary.empty() && !valueSummary.empty()){ summary=valueSummary; }
    if(url.empty() && !valueUrl.empty()){ url=valueUrl; }
    if(source.empty() && !valueSource.empty()){ source=valueSource; }
}

void event::addCorpusId(const std::string& batchId){
    if(batchId.empty() || std::find(corpusIds.begin(),corpusIds.end(),batchId)!=corpusIds.end()){ return; }
    corpusIds.push_back(batchId);
}

void event::mergeFrom(const event& other){
    fillMetadata(other.summary,other.url,other.source);
    appendUnique(aliases,other.aliases);
    appendUnique(platforms,other.platforms);
    appendUnique(corpusIds,other.corpusIds);
    if(!other.firstSeen.empty() && (firstSeen.empty() || other.firstSeen<firstSeen)){ firstSeen=other.firstSeen; }
    if(other.lastSeen>lastSeen){ lastSeen=other.lastSeen; }
    if(!other.rankHistory.is_array()){ return; }
    if(!rankHistory.is_array()){ rankHistory=nlohmann::json::array(); }
    for(const auto& entry:other.rankHistory){ rankHistory.push_back(entry); }
}
