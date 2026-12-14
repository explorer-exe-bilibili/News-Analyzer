#include "api/file.h"

#include <algorithm>
#include <filesystem>
#include <fstream>
#include <set>
#include <string>
#include <system_error>
#include <vector>

#include <spdlog/spdlog.h>

namespace api{
namespace{

bool isSafeId(const std::string& value){
    if(value.empty() || value.size()>128){ return false; }
    return value.find('/')==std::string::npos && value.find('\\')==std::string::npos &&
           value.find("..")==std::string::npos;
}

}  // namespace

bool fileApi::init(const std::string& dataPath){
    std::lock_guard<std::mutex> lock(mtx);
    if(dataPath.empty()){ spdlog::warn("fileApi: dataPath 为空，本地语料不可用"); return false; }

    root=(std::filesystem::path(dataPath)/"corpus").string();
    std::error_code ec;
    std::filesystem::create_directories(root,ec);
    if(ec){ spdlog::warn("fileApi: 创建语料目录失败 {} ({})",root,ec.message()); return false; }

    return rebuildIndexLocked();
}

bool fileApi::rebuildIndexLocked(){
    std::error_code ec;
    cache.clear();
    datasetIndex=nlohmann::json::object();
    commentIndex=nlohmann::json::object();
    ready=false;
    for(const auto& entry:std::filesystem::directory_iterator(root,ec)){
        if(ec || !entry.is_directory()){ continue; }
        const std::string eventId=entry.path().filename().string();
        if(!isSafeId(eventId)){ continue; }
        std::set<std::string> batches;
        nlohmann::json platforms=nlohmann::json::object();
        int total=0;
        for(const auto& file:std::filesystem::directory_iterator(entry.path(),ec)){
            if(ec || !file.is_regular_file() || file.path().extension()!=".jsonl"){ continue; }
            const std::string platform=file.path().stem().string();
            int count=0;
            std::ifstream input(file.path(),std::ios::binary);
            std::string line;
            while(std::getline(input,line)){
                if(line.empty() || line=="\r"){ continue; }
                ++count;
                const auto row=nlohmann::json::parse(line,nullptr,false);
                if(!row.is_discarded() && row.is_object()){
                    const std::string batchId=row.value("batchId",std::string());
                    if(!batchId.empty()){ batches.insert(batchId); }
                }
            }
            platforms[platform]=count;
            total+=count;
        }
        if(total==0){ continue; }
        commentIndex[eventId]=platforms;
        nlohmann::json batchesJson=nlohmann::json::array();
        for(const auto& batch:batches){ batchesJson.push_back(batch); }
        nlohmann::json platformList=nlohmann::json::array();
        for(const auto& entry:platforms.items()){ platformList.push_back(entry.key()); }
        datasetIndex[eventId]=nlohmann::json{{"batches",batchesJson},{"count",total},{"platforms",platformList}};
    }
    ready=true;
    spdlog::info("fileApi: 语料目录 {}，已索引 {} 个事件",root,datasetIndex.size());
    return true;
}

const nlohmann::json& fileApi::getData(const std::string& item){
    static const nlohmann::json empty=nlohmann::json::object();
    std::lock_guard<std::mutex> lock(mtx);
    if(item==Items::datasets){ return datasetIndex; }
    if(item==Items::comments){ return commentIndex; }
    return empty;
}

apiStatus fileApi::getStatus(){
    std::lock_guard<std::mutex> lock(mtx);
    return ready?apiStatus::ok:apiStatus::error;
}

int fileApi::append(const std::string& eventId,const std::string& platform,
                    const std::string& batchId,const std::vector<nlohmann::json>& rows){
    if(rows.empty() || !isSafeId(eventId) || !isSafeId(platform)){ return 0; }
    std::lock_guard<std::mutex> lock(mtx);
    if(!ready){ spdlog::warn("fileApi: 未初始化，忽略写入"); return 0; }

    const auto directory=std::filesystem::path(root)/eventId;
    std::error_code ec;
    std::filesystem::create_directories(directory,ec);
    if(ec){ spdlog::warn("fileApi: 创建事件目录失败 {} ({})",directory.string(),ec.message()); return 0; }

    const auto path=directory/(platform+".jsonl");
    std::ofstream output(path,std::ios::binary|std::ios::app);
    if(!output.is_open()){ spdlog::warn("fileApi: 打开语料文件失败 {}",path.string()); return 0; }

    int written=0;
    for(const auto& row:rows){
        if(!row.is_object()){ continue; }
        nlohmann::json item=row;
        item["batchId"]=batchId;
        item["platformCode"]=platform;
        if(!item.contains("platform")){ item["platform"]=platform; }
        output<<item.dump()<<"\n";
        ++written;
    }
    if(!output){ spdlog::warn("fileApi: 写入中断 {}",path.string()); return 0; }
    output.flush();

    if(written>0){
        cache.clear();
        const int previous=commentIndex.contains(eventId) && commentIndex[eventId].contains(platform)
                               ? commentIndex[eventId][platform].get<int>() : 0;
        commentIndex[eventId][platform]=previous+written;
        auto& dataset=datasetIndex[eventId];
        if(!dataset.is_object()){ dataset=nlohmann::json{{"batches",nlohmann::json::array()},{"count",0},{"platforms",nlohmann::json::array()}}; }
        dataset["count"]=dataset.value("count",0)+written;
        bool batchSeen=false;
        for(const auto& batch:dataset["batches"]){ if(batch.is_string() && batch.get<std::string>()==batchId){ batchSeen=true; } }
        if(!batchSeen){ dataset["batches"].push_back(batchId); }
        bool platformSeen=false;
        for(const auto& name:dataset["platforms"]){ if(name.is_string() && name.get<std::string>()==platform){ platformSeen=true; } }
        if(!platformSeen){ dataset["platforms"].push_back(platform); }
    }
    spdlog::info("fileApi: {} / {} 追加 {} 条（批次 {}）",eventId,platform,written,batchId);
    return written;
}

nlohmann::json fileApi::loadComments(const std::string& eventId,const std::string& platform){
    std::lock_guard<std::mutex> lock(mtx);
    if(!isSafeId(eventId)){ return nlohmann::json::array(); }
    const std::string key=eventId+"|"+platform;
    if(const auto cached=cache.find(key); cached!=cache.end()){ return cached->second; }

    nlohmann::json result=nlohmann::json::array();
    const auto directory=std::filesystem::path(root)/eventId;
    std::error_code ec;
    if(!std::filesystem::is_directory(directory,ec)){ return result; }

    std::vector<std::filesystem::path> files;
    if(platform.empty()){
        for(const auto& file:std::filesystem::directory_iterator(directory,ec)){
            if(!ec && file.is_regular_file() && file.path().extension()==".jsonl"){ files.push_back(file.path()); }
        }
    }
    else if(isSafeId(platform)){
        files.push_back(directory/(platform+".jsonl"));
    }

    int skipped=0;
    for(const auto& file:files){
        std::ifstream input(file,std::ios::binary);
        if(!input.is_open()){ continue; }
        std::string line;
        while(std::getline(input,line)){
            if(line.empty() || line=="\r"){ continue; }
            auto row=nlohmann::json::parse(line,nullptr,false);
            if(row.is_discarded() || !row.is_object()){ ++skipped; continue; }
            result.push_back(std::move(row));
        }
    }
    if(skipped>0){ spdlog::warn("fileApi: {} 有 {} 行无法解析，已跳过",eventId,skipped); }
    cache[key]=result;
    return result;
}

nlohmann::json fileApi::stats(const std::string& eventId) const{
    std::lock_guard<std::mutex> lock(mtx);
    if(const auto found=commentIndex.find(eventId); found!=commentIndex.end()){ return *found; }
    return nlohmann::json::object();
}

nlohmann::json fileApi::batchStats(const std::string& eventId) const{
    std::lock_guard<std::mutex> lock(mtx);
    nlohmann::json result=nlohmann::json::object();
    const auto directory=std::filesystem::path(root)/eventId;
    std::error_code ec;
    if(!isSafeId(eventId) || !std::filesystem::is_directory(directory,ec)){ return result; }
    for(const auto& file:std::filesystem::directory_iterator(directory,ec)){
        if(ec || !file.is_regular_file() || file.path().extension()!=".jsonl"){ continue; }
        const std::string platform=file.path().stem().string();
        std::ifstream input(file.path(),std::ios::binary);
        std::string line;
        while(std::getline(input,line)){
            if(line.empty() || line=="\r"){ continue; }
            const auto row=nlohmann::json::parse(line,nullptr,false);
            if(row.is_discarded() || !row.is_object()){ continue; }
            const std::string batchId=row.value("batchId",std::string());
            if(batchId.empty()){ continue; }
            auto& item=result[batchId];
            if(!item.is_object()){ item=nlohmann::json{{"count",0},{"platforms",nlohmann::json::object()}}; }
            item["count"]=item.value("count",0)+1;
            item["platforms"][platform]=item["platforms"].value(platform,0)+1;
        }
    }
    return result;
}

int fileApi::removeBatch(const std::string& eventId,const std::string& batchId){
    if(!isSafeId(eventId) || batchId.empty()){ return 0; }
    std::lock_guard<std::mutex> lock(mtx);
    const auto directory=std::filesystem::path(root)/eventId;
    std::error_code ec;
    if(!std::filesystem::is_directory(directory,ec)){ return 0; }

    int removed=0;
    for(const auto& file:std::filesystem::directory_iterator(directory,ec)){
        if(ec || !file.is_regular_file() || file.path().extension()!=".jsonl"){ continue; }
        std::ifstream input(file.path(),std::ios::binary);
        if(!input.is_open()){ continue; }
        std::vector<std::string> kept;
        std::string line;
        while(std::getline(input,line)){
            if(line.empty() || line=="\r"){ continue; }
            const auto row=nlohmann::json::parse(line,nullptr,false);
            const std::string rowBatch=(row.is_discarded() || !row.is_object())?std::string():row.value("batchId",std::string());
            if(rowBatch==batchId){ ++removed; continue; }
            kept.push_back(line);
        }
        input.close();

        const std::string temporary=file.path().string()+".tmp";
        {
            std::ofstream output(temporary,std::ios::binary|std::ios::trunc);
            if(!output.is_open()){ spdlog::warn("fileApi: 重写失败 {}",temporary); continue; }
            for(const auto& item:kept){ output<<item<<"\n"; }
        }
        std::filesystem::rename(temporary,file.path(),ec);
        if(ec){ spdlog::warn("fileApi: 替换失败 {} ({})",file.path().string(),ec.message()); ec.clear(); }
    }
    if(removed>0){
        rebuildIndexLocked();
    }
    return removed;
}

std::vector<std::string> fileApi::platforms(const std::string& eventId) const{
    std::lock_guard<std::mutex> lock(mtx);
    std::vector<std::string> result;
    const auto directory=std::filesystem::path(root)/eventId;
    std::error_code ec;
    if(!isSafeId(eventId) || !std::filesystem::is_directory(directory,ec)){ return result; }
    for(const auto& file:std::filesystem::directory_iterator(directory,ec)){
        if(ec || !file.is_regular_file() || file.path().extension()!=".jsonl"){ continue; }
        result.push_back(file.path().stem().string());
    }
    return result;
}

bool fileApi::clear(const std::string& eventId){
    if(!isSafeId(eventId)){ return false; }
    std::lock_guard<std::mutex> lock(mtx);
    const auto directory=std::filesystem::path(root)/eventId;
    std::error_code ec;
    std::filesystem::remove_all(directory,ec);
    if(ec){ spdlog::warn("fileApi: 删除语料失败 {} ({})",directory.string(),ec.message()); return false; }
    cache.clear();
    commentIndex.erase(eventId);
    datasetIndex.erase(eventId);
    return true;
}

}  // namespace api
