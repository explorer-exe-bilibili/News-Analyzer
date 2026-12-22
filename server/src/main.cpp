#include <cstdio>
#include <cstdlib>
#include <exception>
#include <filesystem>
#include <limits>
#include <string>
#include <system_error>
#include <vector>

#include "version.h"
#include <spdlog/spdlog.h>
#include <spdlog/sinks/stdout_color_sinks.h>
#include <spdlog/sinks/basic_file_sink.h>

#include <httplib.h>
#include <nlohmann/json.hpp>

#include "api.h"
#include "core/base.h"
#include "core/config.h"
#include "ai/aiClient.h"
#include "ai/eventAi.h"
#include "builder/reportService.h"

using json=nlohmann::json;

namespace{

constexpr const char* kJsonMime="application/json; charset=utf-8";

std::string nowString(){
    const std::time_t now=std::time(nullptr);
    std::tm tm{};
#ifdef _WIN32
    localtime_s(&tm,&now);
#else
    localtime_r(&now,&tm);
#endif
    char buffer[96]={};
    std::snprintf(buffer,sizeof(buffer),"%04d-%02d-%02d %02d:%02d:%02d",tm.tm_year+1900,tm.tm_mon+1,
                  tm.tm_mday,tm.tm_hour,tm.tm_min,tm.tm_sec);
    return std::string(buffer);
}

std::string trim(const std::string& text){
    std::size_t begin=0;
    std::size_t end=text.size();
    while(begin<end && (text[begin]==' '||text[begin]=='\t'||text[begin]=='\r'||text[begin]=='\n')){ ++begin; }
    while(end>begin && (text[end-1]==' '||text[end-1]=='\t'||text[end-1]=='\r'||text[end-1]=='\n')){ --end; }
    return text.substr(begin,end-begin);
}

void sendJson(httplib::Response& res,const json& body,int status=200){
    res.status=status;
    res.set_content(body.dump(),kJsonMime);
}

json message(const std::string& text){ return json{{"message",text}}; }

std::filesystem::path exeDirectory(){
    if(core::appPath.empty()){ return std::filesystem::current_path(); }
    return std::filesystem::path(core::appPath);
}

/** @brief 找前端目录：配置项 -> exe 目录 -> 工作目录 -> 向上 6 层。 */
std::string resolveFrontend(const std::string& configured){
    std::vector<std::filesystem::path> candidates;
    if(!configured.empty()){
        const std::filesystem::path path(configured);
        if(path.is_absolute()){ candidates.push_back(path); }
        else{
            candidates.push_back(exeDirectory()/path);
            candidates.push_back(std::filesystem::current_path()/path);
        }
    }
    std::error_code ec;
    std::filesystem::path up=std::filesystem::current_path(ec);
    for(int depth=0;depth<6 && !ec && !up.empty();++depth){
        candidates.push_back(up/"frontend");
        const auto parent=up.parent_path();
        if(parent==up){ break; }
        up=parent;
    }
    candidates.push_back(exeDirectory()/"frontend");
    for(const auto& candidate:candidates){
        std::error_code check;
        if(std::filesystem::is_regular_file(candidate/"index.html",check)){
            return std::filesystem::absolute(candidate,check).string();
        }
    }
    return {};
}

void initLogging(){
    auto console=std::make_shared<spdlog::sinks::stdout_color_sink_mt>();
    console->set_level(spdlog::level::trace);
    std::error_code ec;
    std::filesystem::create_directories(core::dataPath+"/logs",ec);
    try{
        auto file=std::make_shared<spdlog::sinks::basic_file_sink_mt>(core::dataPath+"/logs/log.txt",true);
        file->set_level(spdlog::level::trace);
        auto logger=std::make_shared<spdlog::logger>("console",spdlog::sinks_init_list{console,file});
        logger->set_level(spdlog::level::trace);
        // 部署排查看 data/logs/log.txt：info 及以上立即落盘，避免进程被杀时丢失缓冲日志。
        logger->flush_on(spdlog::level::info);
        spdlog::set_default_logger(logger);
    }
    catch(const std::exception& error){
        auto logger=std::make_shared<spdlog::logger>("console",console);
        logger->set_level(spdlog::level::trace);
        spdlog::set_default_logger(logger);
        spdlog::warn("文件日志不可用，仅输出控制台: {}",error.what());
    }
}

/** @brief 把热榜快照灌进事件库；刷新成功后由 hotNewsApi 回调。 */
void syncEventsFromHotNews(){
    auto& hot=api::hotNewsApi::getInstance();
    auto& manager=eventManager::getInstance();
    const std::string fallbackStamp=nowString();
    int created=0;
    int updated=0;
    for(const char* code:api::hotNewsApi::Platforms::all){
        const auto& items=hot.getPlatformHotNews(code);
        if(!items.is_array()){ continue; }
        for(const auto& item:items){
            if(!item.is_object()){ continue; }
            const std::string title=item.value("title",std::string());
            if(title.empty()){ continue; }
            const int rank=item.value("rank",0);
            std::string stamp=item.value("publish_time",std::string());
            if(stamp.empty()){ stamp=fallbackStamp; }
            std::string eventId;
            // content/url 在上游可能缺失或为 null，按字符串安全取值。
            auto stringField=[&item](const char* key){
                const auto value=item.find(key);
                return (value!=item.end() && value->is_string())?value->get<std::string>():std::string();
            };
            const std::string content=stringField("content");
            const std::string url=stringField("url");
            const std::string source=stringField("source");
            const auto result=manager.ingest(title,code,rank,stamp,content,url,source,eventId);
            if(result==ingestResult::created){ ++created; }
            else if(result==ingestResult::updated){ ++updated; }
        }
    }
    if(created+updated>0){ manager.save(); }
    spdlog::info("事件同步完成：新增 {}，更新 {}",created,updated);
}

}  // namespace

int main(){
    core::getAppPath();
    core::getDataPath();
    std::error_code ec;
    std::filesystem::create_directories(core::dataPath,ec);
    initLogging();
    spdlog::info("Server version: {}",VERSION_FULL_STRING);
    spdlog::info("Data path: {}",core::dataPath);

    core::Config& config=core::Config::getInstance();
    config.init(core::dataPath+"/config.json");

    auto* files=new api::fileApi();
    if(!api::apiManager::getInstance().addApi(api::apiManager::apiNames::file,files)){
        delete files;
        spdlog::error("fileApi 注册失败");
    }
    else{
        files->init(core::dataPath);
    }

    eventManager::getInstance().load();
    builder::reportService::getInstance().init();
    ai::eventAiService::getInstance().init();

    auto& hot=api::hotNewsApi::getInstance();
    if(hot.init()){
        ai::eventAiService::getInstance().start();
        hot.setRefreshHook([](){
            syncEventsFromHotNews();
            ai::eventAiService::getInstance().schedule();
        });
        if(eventManager::getInstance().size()==0){ syncEventsFromHotNews(); }
        hot.startWorker();
        ai::eventAiService::getInstance().schedule();
    }
    else{
        spdlog::warn("热榜不可用，接口将返回空数据");
    }

    analysisManager::getInstance().start();

    httplib::Server svr;
    // 评论上传不再限制数量/体积：httplib 中 0 在部分读取路径会被当成「最多 0 字节」，
    // 因此显式设为最大值表示不限制（实际仍受内存/磁盘约束）。
    svr.set_payload_max_length((std::numeric_limits<std::size_t>::max)());
    svr.set_exception_handler([](const httplib::Request& req,httplib::Response& res,std::exception_ptr ep){
        try{ if(ep){ std::rethrow_exception(ep); } }
        catch(const std::exception& error){ spdlog::error("请求异常 {}: {}",req.path,error.what()); }
        sendJson(res,message("服务内部错误"),500);
    });

    svr.set_post_routing_handler([](const httplib::Request&,httplib::Response& res){
        res.set_header("Access-Control-Allow-Origin","*");
        res.set_header("Access-Control-Allow-Headers","Content-Type, Accept");
        res.set_header("Access-Control-Allow-Methods","GET,POST,PUT,PATCH,DELETE,OPTIONS");
        res.set_header("Cache-Control","no-store");
    });
    svr.Options(R"(/api/.*)",[](const httplib::Request&,httplib::Response& res){ res.status=204; });

    const std::string frontend=resolveFrontend(config.get("frontendPath").toString());
    if(!frontend.empty()){
        if(svr.set_mount_point("/",frontend)){ spdlog::info("前端目录: {}",frontend); }
        else{ spdlog::warn("前端目录挂载失败: {}",frontend); }
    }
    else{
        spdlog::warn("未找到前端目录，只提供 /api/*（可配置 frontendPath）");
    }

    svr.Get("/api/overview",[](const httplib::Request& req,httplib::Response& res){
        const std::string range=req.has_param("range")?req.get_param_value("range"):std::string("24h");
        sendJson(res,builder::overviewBuilder::getInstance().build(range));
    });

    svr.Get("/api/events",[](const httplib::Request& req,httplib::Response& res){
        auto& eventBuilder=builder::eventsBuilder::getInstance();
        const std::string scope=req.has_param("scope")?req.get_param_value("scope"):std::string();
        const bool hasWithin=req.has_param("withinDays");
        int withinDays=3;
        if(hasWithin){
            const int value=std::atoi(req.get_param_value("withinDays").c_str());
            if(value>0){ withinDays=value; }
        }
        // 默认：严格「当前快照各平台前10」；显式 withinDays=N 保留旧窗口语义；scope=all 取全量（导入页/搜索用）。
        if(scope=="all"){
            sendJson(res,eventBuilder.buildList(hasWithin?withinDays:0));
            return;
        }
        if(scope=="top10" || (scope.empty() && !hasWithin)){
            sendJson(res,eventBuilder.buildTopList(10));
            return;
        }
        sendJson(res,eventBuilder.buildList(withinDays));
    });

    svr.Get(R"(/api/events/([A-Za-z0-9_\-]+)/trend)",[](const httplib::Request& req,httplib::Response& res){
        const std::string range=req.has_param("range")?req.get_param_value("range"):std::string("24h");
        sendJson(res,builder::eventsBuilder::getInstance().buildTrend(req.matches[1].str(),range));
    });

    svr.Get(R"(/api/events/([A-Za-z0-9_\-]+))",[](const httplib::Request& req,httplib::Response& res){
        const json detail=builder::eventsBuilder::getInstance().buildDetail(req.matches[1].str());
        if(detail.is_null()){ sendJson(res,message("事件不存在"),404); return; }
        sendJson(res,detail);
    });

    // 暂无数据源：返回空数组，前端已有空态
    svr.Get("/api/alerts",[](const httplib::Request&,httplib::Response& res){ sendJson(res,json::array()); });
    svr.Get("/api/reports",[](const httplib::Request&,httplib::Response& res){ sendJson(res,builder::reportService::getInstance().list()); });

    svr.Get("/api/sources",[](const httplib::Request&,httplib::Response& res){
        sendJson(res,builder::sourcesBuilder::getInstance().build());
    });

    svr.Get("/api/keywords",[](const httplib::Request& req,httplib::Response& res){
        const std::string range=req.has_param("range")?req.get_param_value("range"):std::string("24h");
        sendJson(res,builder::keywordsBuilder::getInstance().build(range));
    });

    svr.Get("/api/hotnews",[](const httplib::Request&,httplib::Response& res){
        sendJson(res,api::hotNewsApi::getInstance().status());
    });

    svr.Post("/api/hotnews/refresh",[](const httplib::Request&,httplib::Response& res){
        auto& hot=api::hotNewsApi::getInstance();
        const int cooldown=hot.getCooldownRemaining();
        if(cooldown>0){
            sendJson(res,json{{"message","刷新过于频繁，请稍后重试"},{"retryAfter",cooldown}},429);
            return;
        }
        if(!hot.requestRefresh()){ sendJson(res,message("已有刷新任务进行中"),409); return; }
        sendJson(res,json{{"status","accepted"},{"updatedAt",hot.getUpdatedAt()}},202);
    });

    svr.Get("/api/ai/status",[](const httplib::Request&,httplib::Response& res){
        sendJson(res,ai::eventAiService::getInstance().progress());
    });

    svr.Post("/api/reports/generate",[](const httplib::Request& req,httplib::Response& res){
        nlohmann::json request=nlohmann::json::object();
        if(!req.body.empty()){
            request=nlohmann::json::parse(req.body,nullptr,false);
            if(request.is_discarded()){ sendJson(res,message("请求体不是合法 JSON"),400); return; }
            if(!request.is_object()){ sendJson(res,message("请求体必须是 JSON 对象"),400); return; }
        }
        std::string jobId;
        std::string error;
        const auto status=builder::reportService::getInstance().startGenerate(request,jobId,error);
        if(status!=ReturnStatus::ok){ sendJson(res,message(error.empty()?"简报生成失败":error),400); return; }
        sendJson(res,nlohmann::json{{"ok",true},{"jobId",jobId}},202);
    });
    svr.Get(R"(/api/reports/jobs/([A-Za-z0-9_\-]+))",[](const httplib::Request& req,httplib::Response& res){
        nlohmann::json out;
        const auto status=builder::reportService::getInstance().getJob(req.matches[1].str(),out);
        if(status!=ReturnStatus::ok){ sendJson(res,message("任务不存在"),404); return; }
        sendJson(res,out);
    });
    svr.Post("/api/analysis/comments",[](const httplib::Request& req,httplib::Response& res){
        if(!req.is_multipart_form_data()){ sendJson(res,message("请使用 multipart/form-data 上传"),400); return; }
        if(!req.form.has_file("file")){ sendJson(res,message("缺少 file 字段"),400); return; }
        const auto file=req.form.get_file("file");
        std::string eventId;
        if(req.form.has_field("eventId")){ eventId=trim(req.form.get_field("eventId")); }
        std::string jobId;
        const auto status=analysisManager::getInstance().createJob(eventId,file.filename,file.content,jobId);
        if(status==ReturnStatus::ok){ sendJson(res,json{{"jobId",jobId}},202); return; }
        if(status==ReturnStatus::notFound){ sendJson(res,message("目标事件不存在"),404); return; }
        sendJson(res,message("上传失败：文件为空或服务未就绪"),400);
    });

    svr.Get(R"(/api/analysis/jobs/([A-Za-z0-9_\-]+))",[](const httplib::Request& req,httplib::Response& res){
        json out;
        const auto status=analysisManager::getInstance().getJob(req.matches[1].str(),out);
        if(status!=ReturnStatus::ok){ sendJson(res,message("任务不存在"),404); return; }
        sendJson(res,out);
    });

    const auto notFound=[](const httplib::Request&,httplib::Response& res){
        sendJson(res,message("接口不存在"),404);
    };
    svr.Get(R"(/api/.*)",notFound);
    svr.Post(R"(/api/.*)",notFound);
    svr.Put(R"(/api/.*)",notFound);
    svr.Patch(R"(/api/.*)",notFound);
    svr.Delete(R"(/api/.*)",notFound);

    int port=config.get("serverPort").toInt();
    if(port<=0 || port>65535){
        spdlog::warn("serverPort 配置非法（{}），改用 8080",port);
        port=8080;
    }
    spdlog::info("Listening on http://0.0.0.0:{}",port);
    const bool served=svr.listen("0.0.0.0",port);
    if(!served){ spdlog::error("监听失败：端口 {} 可能已被占用",port); }

    analysisManager::getInstance().stop();
    api::hotNewsApi::getInstance().stopWorker();
    ai::eventAiService::getInstance().stop();
    eventManager::getInstance().save();
    return served?0:1;
}
