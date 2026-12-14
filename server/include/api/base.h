#pragma once

#include<nlohmann/json.hpp>

namespace api{
using json = nlohmann::json;

enum class apiStatus{
    ok,
    error
};
class apiBase{
    public:
        virtual ~apiBase() = default;
        virtual const json& getData(const std::string& input)=0;
        virtual apiStatus getStatus ()=0;
    };
}