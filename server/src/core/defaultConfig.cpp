#include<core/config.h>

void core::Config::setDefaultConfig() {
    setifno("serverPort", ConfigItem("8080"));
    // 前端目录：相对 exe / 工作目录解析，也可写绝对路径
    setifno("frontendPath", ConfigItem("frontend"));
    // ---- AI（OpenAI 兼容 /chat/completions；opencode go 的 OpenAI 兼容入口） ----
    setifno("AIBaseUrl", ConfigItem("https://opencode.ai/inference/go/openai/v1"));
    setifno("AIModel", ConfigItem("deepseek-v4.1-flash"));
    // 环境变量名（不是 key 本身）；systemd 里给这个变量赋值。默认用 opencode go 的个人 key 变量名。
    setifno("AIKeyEnv", ConfigItem("OPENCODE_API_KEY"));
    setifno("AITimeoutSec", ConfigItem("60"));
    setifno("AIRetry", ConfigItem("8"));
    setifno("AIMaxTokens", ConfigItem("1024"));
    setifno("AIVerifySSL", ConfigItem("true"));
    setifno("AIEventTopN", ConfigItem("60"));          // 候选=当前快照 top10 事件（最多60）；再截前 N；-1=全部候选；0=关闭
    setifno("AIEventConcurrency", ConfigItem("15"));   // 事件 AI 后台并发数（1~32）
    setifno("AICommentEnabled", ConfigItem("true"));
    setifno("AICommentBatch", ConfigItem("60"));
    setifno("AICommentTimeoutSec", ConfigItem("60"));
    setifno("AICommentBudgetSec", ConfigItem("300"));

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
