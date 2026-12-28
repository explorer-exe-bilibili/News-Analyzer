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
    setifno("AICommentModel", ConfigItem("subq-savant-1.4-free"));  // 4M 上下文免费模型；空 = 回退 AIModel
    setifno("AICommentReasoningEffort", ConfigItem("low"));           // 仅 subq 系列评论模型携带；空 = 不带
    setifno("AICommentBatch", ConfigItem("0"));                      // 0 = 全量评论一次送；正数 = 按该条数分批（兼容）
    setifno("AICommentTimeoutSec", ConfigItem("600"));               // 单次评论模型请求超时（秒）
    setifno("AICommentBudgetSec", ConfigItem("3600"));               // 评论模型分析总预算（秒）
    setifno("AICommentMaxTokens", ConfigItem("120000"));             // 单次回复上限（4K 会截断 labels）
    setifno("AICommentExpectedThinkingTokensPerItem", ConfigItem("38"));  // 思考阶段估算：期望每条评论思考 tokens（实测 7392/197≈37.5）
    setifno("AICommentThinkingTokensPerSecond", ConfigItem("120"));     // 思考阶段估算：每秒推进的思考 tokens（subq 不返回明文思考，用耗时估算）
    // ---- AI 舆情简报（异步 job 生成，默认 AIModel；失败回退模板，不影响归档） ----
    setifno("AIReportEnabled", ConfigItem("true"));                    // false = 不调用模型，直接用模板
    setifno("AIReportTimeoutSec", ConfigItem("300"));                  // 单次请求超时（秒）；最多尝试 2 次
    setifno("AIReportMaxTokens", ConfigItem("20000"));                 // 单次回复上限；deepseek 思考长，12000 实测会截断 JSON
    setifno("AIReportExpectedChars", ConfigItem("3000"));             // 流式进度分母：期望正文总字符数（不是 max_tokens）
    setifno("AIReportExpectedThinkingTokens", ConfigItem("2600"));    // 实测 deepseek 24h 报告 reasoning_tokens=2561（5181 思考字符≈2 字符/token）；默认 2600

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
