#include "util/titleMatcher.h"

#include <algorithm>
#include <cstdint>
#include <string>
#include <unordered_set>
#include <vector>

namespace matcher{
namespace{

/** @brief UTF-8 -> 码点；遇到非法字节直接跳过。 */
std::vector<char32_t> decode(const std::string& text){
    std::vector<char32_t> out;
    out.reserve(text.size());
    for(std::size_t i=0;i<text.size();){
        const unsigned char lead=static_cast<unsigned char>(text[i]);
        char32_t code=0;
        std::size_t width=1;
        if(lead<0x80){ code=lead; }
        else if((lead>>5)==0x6 && i+1<text.size()){ code=((lead&0x1F)<<6)|(static_cast<unsigned char>(text[i+1])&0x3F); width=2; }
        else if((lead>>4)==0xE && i+2<text.size()){ code=((lead&0x0F)<<12)|((static_cast<unsigned char>(text[i+1])&0x3F)<<6)|(static_cast<unsigned char>(text[i+2])&0x3F); width=3; }
        else if((lead>>3)==0x1E && i+3<text.size()){ code=((lead&0x07)<<18)|((static_cast<unsigned char>(text[i+1])&0x3F)<<12)|((static_cast<unsigned char>(text[i+2])&0x3F)<<6)|(static_cast<unsigned char>(text[i+3])&0x3F); width=4; }
        else{ ++i; continue; }
        out.push_back(code);
        i+=width;
    }
    return out;
}

std::string encode(const std::vector<char32_t>& chars){
    std::string out;
    out.reserve(chars.size()*3);
    for(const char32_t code:chars){
        if(code<0x80){ out.push_back(static_cast<char>(code)); }
        else if(code<0x800){
            out.push_back(static_cast<char>(0xC0|(code>>6)));
            out.push_back(static_cast<char>(0x80|(code&0x3F)));
        }
        else if(code<0x10000){
            out.push_back(static_cast<char>(0xE0|(code>>12)));
            out.push_back(static_cast<char>(0x80|((code>>6)&0x3F)));
            out.push_back(static_cast<char>(0x80|(code&0x3F)));
        }
        else{
            out.push_back(static_cast<char>(0xF0|(code>>18)));
            out.push_back(static_cast<char>(0x80|((code>>12)&0x3F)));
            out.push_back(static_cast<char>(0x80|((code>>6)&0x3F)));
            out.push_back(static_cast<char>(0x80|(code&0x3F)));
        }
    }
    return out;
}

bool isCjk(char32_t c){ return c>=0x4E00 && c<=0x9FFF; }
bool isAsciiAlnum(char32_t c){ return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9'); }

/** @brief 全角转半角，其它原样。 */
char32_t toHalfWidth(char32_t c){
    if(c==0x3000){ return ' '; }
    if(c>=0xFF01 && c<=0xFF5E){ return c-0xFEE0; }
    return c;
}

std::vector<std::uint64_t> bigrams(const std::string& normalized){
    const std::vector<char32_t> chars=decode(normalized);
    std::vector<std::uint64_t> grams;
    for(std::size_t i=0;i+1<chars.size();++i){
        grams.push_back((static_cast<std::uint64_t>(chars[i])<<32)|chars[i+1]);
    }
    return grams;
}

}  // namespace

std::string normalize(const std::string& title){
    std::vector<char32_t> kept;
    for(char32_t code:decode(title)){
        code=toHalfWidth(code);
        if(code>='A'&&code<='Z'){ code=code-'A'+'a'; }
        if(isCjk(code) || isAsciiAlnum(code)){ kept.push_back(code); }
    }
    return encode(kept);
}

double similarity(const std::string& left, const std::string& right){
    const std::string a=normalize(left);
    const std::string b=normalize(right);
    if(a.empty() && b.empty()){ return 1.0; }
    if(a.empty() || b.empty()){ return 0.0; }
    if(a==b){ return 1.0; }
    const std::vector<std::uint64_t> gramsA=bigrams(a);
    const std::vector<std::uint64_t> gramsB=bigrams(b);
    const std::unordered_set<std::uint64_t> ga(gramsA.begin(),gramsA.end());
    const std::unordered_set<std::uint64_t> gb(gramsB.begin(),gramsB.end());
    if(ga.empty() || gb.empty()){ return 0.0; }
    std::size_t common=0;
    for(const auto& gram:ga){ if(gb.count(gram)>0){ ++common; } }
    const std::size_t total=ga.size()+gb.size()-common;
    return total==0?0.0:static_cast<double>(common)/static_cast<double>(total);
}

std::vector<std::string> tokens(const std::string& title){
    std::vector<std::string> result;
    std::vector<char32_t> run;
    enum class kind{ none, cjk, ascii } current=kind::none;

    auto flush=[&](){
        if(run.empty()){ return; }
        if(current==kind::ascii){
            std::string word;
            for(char32_t c:run){ word.push_back(static_cast<char>(c)); }
            if(word.size()>=2){ result.push_back(word); }
        }
        else{
            if(run.size()<=8){
                if(run.size()>=2){ result.push_back(encode(run)); }
            }
            else{
                for(std::size_t i=0;i+1<run.size();++i){ result.push_back(encode({run[i],run[i+1]})); }
            }
        }
        run.clear();
        current=kind::none;
    };

    for(char32_t code:decode(title)){
        code=toHalfWidth(code);
        if(isCjk(code)){
            if(current!=kind::cjk){ flush(); current=kind::cjk; }
            run.push_back(code);
        }
        else if(isAsciiAlnum(code)){
            if(current!=kind::ascii){ flush(); current=kind::ascii; }
            run.push_back(code>='A'&&code<='Z'?code-'A'+'a':code);
        }
        else{ flush(); }
    }
    flush();

    std::vector<std::string> unique;
    for(const auto& token:result){
        if(std::find(unique.begin(),unique.end(),token)==unique.end()){ unique.push_back(token); }
    }
    return unique;
}

}  // namespace matcher
