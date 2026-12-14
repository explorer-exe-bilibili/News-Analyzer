#include<core/config.h>

void core::Config::setDefaultConfig() {
    setifno("serverPort", ConfigItem("8080"));
    // 前端目录：相对 exe / 工作目录解析，也可写绝对路径
    setifno("frontendPath", ConfigItem("frontend"));
    setifno("AIBaseUrl", ConfigItem("http://localhost:8000"));
    setifno("AIModel", ConfigItem("gpt-3.5-turbo"));
    setifno("AIKeyEnv", ConfigItem(""));

    // ---- 热点榜单（hot_news 公开 API）----
    setifno("hotNewsBaseUrl", ConfigItem("https://news.orz.ai"));
    setifno("hotNewsPath", ConfigItem("/api/v1/dailynews/"));
    // 逗号分隔，仅支持 Platform 枚举内的平台码
    setifno("hotNewsPlatforms", ConfigItem("weibo,zhihu,douyin,bilibili,baidu,cctv"));
    setifno("hotNewsTimeoutSec", ConfigItem("15"));
    setifno("hotNewsCacheMinutes", ConfigItem("30"));
    setifno("hotNewsCacheFile", ConfigItem("hotnews.json"));
    // 演示环境可关掉 TLS 证书校验（Windows 上 OpenSSL 默认不带 CA 包时会验证失败）
    setifno("hotNewsManualCooldownSec", ConfigItem("60"));
    // 快照历史保留天数：趋势与关键词按它聚合
    setifno("hotNewsHistoryDays", ConfigItem("30"));
    setifno("hotNewsVerifySSL", ConfigItem("false"));
    setifno("hotNewsUserAgent", ConfigItem("News-Analyzer/0.1"));
}
