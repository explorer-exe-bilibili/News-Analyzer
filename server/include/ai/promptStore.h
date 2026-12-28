#pragma once

#include <map>
#include <string>

namespace ai::prompts{

/**
 * @brief 每次调用都从 <dataPath>/prompts/<fileName> 重新读取提示词。
 *        文件缺失时静默使用 fallback；文件为空或读取出错时打 warning 并回退 fallback。
 */
std::string load(const std::string& fileName,const std::string& fallback);

/**
 * @brief 将 pattern 中的 {key} 占位符一次性替换为 values[key]；未知占位符原样保留。
 *        替换进来的值不会再次被扫描（避免评论正文/JSON 里的花括号被误替换）。
 */
std::string render(const std::string& pattern,const std::map<std::string,std::string>& values);

}  // namespace ai::prompts
