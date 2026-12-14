#pragma once

#include<string>
#include<nlohmann/json.hpp>
#include<unordered_map>
#include<memory>

#include "base.h"

namespace api{
class apiManager{
    apiManager() = default;
    std::unordered_map<std::string, std::unique_ptr<api::apiBase>> apiMap;
public:
    ~apiManager() = default;
    static apiManager& getInstance(){
        static apiManager instance;
        return instance;
    }

    bool addApi(const std::string& name, api::apiBase* api){
        if(!api){
            return false;
        }
        if(apiMap.find(name) != apiMap.end()){
            return false;
        }
        apiMap[name] = std::unique_ptr<api::apiBase>(api);
        return true;
    }

    template<typename T>
    T* getApi(const std::string& name)const{
        auto it = apiMap.find(name);
        if(it != apiMap.end()){
            return dynamic_cast<T*>(it->second.get());
        }
        return nullptr;
    }
    struct apiNames{
        constexpr static const char* hotNews = "hotNews";
        constexpr static const char* file = "file";
    };
};
}