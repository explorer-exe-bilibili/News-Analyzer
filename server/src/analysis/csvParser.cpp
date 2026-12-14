#include "analysis/csvParser.h"

#include <algorithm>
#include <cctype>
#include <fstream>
#include <iterator>
#include <string>
#include <unordered_map>
#include <vector>

#ifdef _WIN32
#include <windows.h>
#else
#include <cerrno>
#include <iconv.h>
#endif

namespace parser{
namespace{

constexpr int kGbkCodePage=936;

std::string trim(const std::string& text){
    std::size_t begin=0;
    std::size_t end=text.size();
    while(begin<end && (text[begin]==' '||text[begin]=='\t'||text[begin]=='\r'||text[begin]=='\n')){ ++begin; }
    while(end>begin && (text[end-1]==' '||text[end-1]=='\t'||text[end-1]=='\r'||text[end-1]=='\n')){ --end; }
    return text.substr(begin,end-begin);
}

bool isUtf8(const std::string& bytes){
    std::size_t i=0;
    while(i<bytes.size()){
        const unsigned char lead=static_cast<unsigned char>(bytes[i]);
        int width=0;
        if(lead<0x80){ width=1; }
        else if((lead>>5)==0x6){ width=2; }
        else if((lead>>4)==0xE){ width=3; }
        else if((lead>>3)==0x1E){ width=4; }
        else{ return false; }
        if(i+static_cast<std::size_t>(width)>bytes.size()){ return false; }
        for(int k=1;k<width;++k){
            if((static_cast<unsigned char>(bytes[i+static_cast<std::size_t>(k)])>>6)!=0x2){ return false; }
        }
        i+=static_cast<std::size_t>(width);
    }
    return true;
}

#ifdef _WIN32
std::string gbkToUtf8(const std::string& bytes){
    if(bytes.empty()){ return bytes; }
    const int wideLength=MultiByteToWideChar(kGbkCodePage,0,bytes.data(),static_cast<int>(bytes.size()),nullptr,0);
    if(wideLength<=0){ return bytes; }
    std::wstring wide(static_cast<std::size_t>(wideLength),L'\0');
    MultiByteToWideChar(kGbkCodePage,0,bytes.data(),static_cast<int>(bytes.size()),wide.data(),wideLength);
    const int utf8Length=WideCharToMultiByte(CP_UTF8,0,wide.data(),wideLength,nullptr,0,nullptr,nullptr);
    if(utf8Length<=0){ return bytes; }
    std::string utf8(static_cast<std::size_t>(utf8Length),'\0');
    WideCharToMultiByte(CP_UTF8,0,wide.data(),wideLength,utf8.data(),utf8Length,nullptr,nullptr);
    return utf8;
}
#else
/** @brief POSIX：用 iconv 把 GB18030（GBK 超集）转成 UTF-8；失败返回空串。 */
std::string gbkToUtf8(const std::string& bytes){
    if(bytes.empty()){ return bytes; }
    iconv_t converter=iconv_open("UTF-8","GB18030");
    if(converter==reinterpret_cast<iconv_t>(-1)){ return std::string(); }

    std::string input=bytes;
    std::string output(bytes.size()*4+16,'\0');
    char* inputCursor=input.data();
    std::size_t inputLeft=input.size();
    char* outputCursor=output.data();
    std::size_t outputLeft=output.size();
    const std::size_t result=iconv(converter,&inputCursor,&inputLeft,&outputCursor,&outputLeft);
    iconv_close(converter);
    if(result==static_cast<std::size_t>(-1) && inputLeft>0){ return std::string(); }
    output.resize(output.size()-outputLeft);
    return output;
}
#endif

/** @brief RFC4180 风格：支持引号转义、引号内换行、CRLF/LF。 */
std::vector<std::vector<std::string>> splitRecords(const std::string& text){
    std::vector<std::vector<std::string>> records;
    std::vector<std::string> fields;
    std::string field;
    bool quoted=false;
    for(std::size_t i=0;i<text.size();++i){
        const char ch=text[i];
        if(quoted){
            if(ch=='"'){
                if(i+1<text.size() && text[i+1]=='"'){ field.push_back('"'); ++i; }
                else{ quoted=false; }
            }
            else{ field.push_back(ch); }
            continue;
        }
        if(ch=='"' && field.empty()){ quoted=true; continue; }
        if(ch==','){ fields.push_back(field); field.clear(); continue; }
        if(ch=='\n'||ch=='\r'){
            if(ch=='\r' && i+1<text.size() && text[i+1]=='\n'){ ++i; }
            fields.push_back(field);
            field.clear();
            records.push_back(fields);
            fields.clear();
            continue;
        }
        field.push_back(ch);
    }
    if(!field.empty() || !fields.empty()){
        fields.push_back(field);
        records.push_back(fields);
    }
    return records;
}

std::string normalizeName(const std::string& text){
    std::string result;
    for(const char ch:text){
        if(ch==' '||ch=='_'||ch=='-'||ch=='\t'){ continue; }
        result.push_back(ch>='A'&&ch<='Z'?static_cast<char>(ch-'A'+'a'):ch);
    }
    return result;
}

bool matches(const std::string& normalized,std::initializer_list<const char*> aliases){
    for(const char* alias:aliases){
        if(normalized==alias){ return true; }
    }
    return false;
}

int parseLikes(const std::string& text){
    std::string digits;
    for(const char ch:text){
        if(ch>='0'&&ch<='9'){ digits.push_back(ch); }
    }
    if(digits.empty()){ return 0; }
    try{ return std::stoi(digits); }catch(...){ return 0; }
}

}  // namespace

csvResult csvParser::parse(const std::string& rawBytes,int maxRows){
    csvResult result;
    std::string text=rawBytes;

    if(text.size()>=3 && static_cast<unsigned char>(text[0])==0xEF &&
       static_cast<unsigned char>(text[1])==0xBB && static_cast<unsigned char>(text[2])==0xBF){
        text.erase(0,3);
        result.encoding="utf-8";
    }
    else if(isUtf8(text)){
        result.encoding="utf-8";
    }
    else{
        const std::string converted=gbkToUtf8(text);
        if(converted.empty()){
            result.errors.push_back("无法识别文件编码（既不是 UTF-8，也无法按 GBK 解码）");
            return result;
        }
        text=converted;
        result.encoding="gbk";
    }

    const auto records=splitRecords(text);
    if(records.empty()){ result.errors.push_back("文件为空"); return result; }

    const auto& header=records.front();
    int textIndex=-1;
    int userIndex=-1;
    int platformIndex=-1;
    int timeIndex=-1;
    int likesIndex=-1;
    for(std::size_t i=0;i<header.size();++i){
        const std::string name=normalizeName(trim(header[i]));
        if(textIndex<0 && matches(name,{"text","content","comment","评论","评论内容","内容","正文"})){ textIndex=static_cast<int>(i); }
        else if(userIndex<0 && matches(name,{"user","username","nickname","用户","昵称","作者"})){ userIndex=static_cast<int>(i); }
        else if(platformIndex<0 && matches(name,{"platform","source","平台","来源"})){ platformIndex=static_cast<int>(i); }
        else if(timeIndex<0 && matches(name,{"time","date","created_at","createdat","时间","发布时间"})){ timeIndex=static_cast<int>(i); }
        else if(likesIndex<0 && matches(name,{"likes","like_count","likecount","点赞","点赞数"})){ likesIndex=static_cast<int>(i); }
    }
    if(textIndex<0){ result.errors.push_back("CSV 缺少 text 列"); return result; }

    const int dataRows=static_cast<int>(records.size())-1;
    if(dataRows>maxRows){
        result.errors.push_back("数据行数超过上限 "+std::to_string(maxRows));
        return result;
    }
    result.total=dataRows<0?0:dataRows;

    auto cell=[&](const std::vector<std::string>& fields,int index)->std::string{
        if(index<0 || static_cast<std::size_t>(index)>=fields.size()){ return std::string(); }
        return trim(fields[static_cast<std::size_t>(index)]);
    };

    for(std::size_t r=1;r<records.size();++r){
        const auto& fields=records[r];
        if(fields.size()==1 && trim(fields[0]).empty()){ continue; }
        csvRow row;
        row.text=cell(fields,textIndex);
        if(row.text.empty()){ ++result.skipped; continue; }
        row.user=cell(fields,userIndex);
        row.platform=cell(fields,platformIndex);
        row.time=cell(fields,timeIndex);
        row.likes=parseLikes(cell(fields,likesIndex));
        result.rows.push_back(std::move(row));
    }
    return result;
}

csvResult csvParser::parseFile(const std::string& path,int maxRows){
    std::ifstream file(path,std::ios::binary);
    if(!file.is_open()){
        csvResult result;
        result.errors.push_back("无法打开文件: "+path);
        return result;
    }
    const std::string bytes((std::istreambuf_iterator<char>(file)),std::istreambuf_iterator<char>());
    return parse(bytes,maxRows);
}

}  // namespace parser
