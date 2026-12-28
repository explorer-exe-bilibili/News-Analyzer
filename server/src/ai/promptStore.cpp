#include "ai/promptStore.h"

#include <filesystem>
#include <fstream>
#include <sstream>

#include <spdlog/spdlog.h>

#include "core/base.h"

namespace ai::prompts{
namespace{

std::string stripUtf8Bom(std::string text){
    if(text.size()>=3 &&
       static_cast<unsigned char>(text[0])==0xEF &&
       static_cast<unsigned char>(text[1])==0xBB &&
       static_cast<unsigned char>(text[2])==0xBF){
        text.erase(0,3);
    }
    return text;
}

}  // namespace

std::string load(const std::string& fileName,const std::string& fallback){
    try{
        const std::filesystem::path path=std::filesystem::path(core::dataPath)/"prompts"/fileName;
        std::error_code ec;
        const bool exists=std::filesystem::exists(path,ec);
        if(ec || !exists){
            spdlog::debug("提示词文件不存在，使用内置默认: {}",path.string());
            return fallback;
        }
        if(!std::filesystem::is_regular_file(path,ec) || ec){
            spdlog::warn("提示词路径不是普通文件，使用内置默认: {}",path.string());
            return fallback;
        }
        std::ifstream input(path,std::ios::binary);
        if(!input.is_open()){
            spdlog::warn("提示词文件无法打开，使用内置默认: {}",path.string());
            return fallback;
        }
        std::ostringstream buffer;
        buffer<<input.rdbuf();
        if(input.bad()){
            spdlog::warn("提示词文件读取失败，使用内置默认: {}",path.string());
            return fallback;
        }
        std::string text=stripUtf8Bom(buffer.str());
        if(text.find_first_not_of(" \t\r\n")==std::string::npos){
            spdlog::warn("提示词文件为空，使用内置默认: {}",path.string());
            return fallback;
        }
        spdlog::debug("已加载外置提示词文件: {}",path.string());
        return text;
    }
    catch(const std::exception& exception){
        spdlog::warn("加载提示词文件异常（{}），使用内置默认: {}",fileName,exception.what());
        return fallback;
    }
}

std::string render(const std::string& pattern,const std::map<std::string,std::string>& values){
    std::string out;
    out.reserve(pattern.size());
    for(std::size_t i=0;i<pattern.size();){
        if(pattern[i]=='{'){
            const std::size_t close=pattern.find('}',i+1);
            if(close!=std::string::npos){
                const std::string key=pattern.substr(i+1,close-i-1);
                const auto found=values.find(key);
                if(found!=values.end()){
                    out+=found->second;
                    i=close+1;
                    continue;
                }
            }
        }
        out.push_back(pattern[i]);
        ++i;
    }
    return out;
}

}  // namespace ai::prompts
