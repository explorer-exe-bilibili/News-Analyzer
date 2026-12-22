#pragma once

#include<functional>
#include<nlohmann/json.hpp>
#include<string>

namespace ai{

/** @brief 单次调用的可选覆盖项（空串 = 用配置默认 / 请求体不带该字段）。 */
struct chatOptions{
    std::string model;            // 覆盖 AIModel（如评论分析用 AICommentModel）；空 = 用 AIModel
    std::string reasoningEffort;  // 非空时请求体带 reasoning_effort（如 low）；空 = 不带
};

/** @brief 一次 chat 调用的结果（失败不抛异常，用 ok/error 表达）。 */
struct chatResult{
    bool ok = false;
    std::string content;          // 模型返回的 assistant 文本
    std::string error;            // 失败原因（不含 key）
    int status = 0;               // HTTP 状态码；0 = 本地错误 / 超时
    long long latencyMs = 0;
    bool truncated = false;       // finish_reason == "length"
    int promptTokens = 0;         // usage.prompt_tokens（成功尝试；无 usage 时为 0）
    int completionTokens = 0;     // usage.completion_tokens（非流式响应 / SSE 最后的 usage chunk）
    int reasoningTokens = 0;      // usage.completion_tokens_details.reasoning_tokens（思考 tokens，供校准）
};

/**
 * @brief OpenAI 兼容 Chat Completions 客户端（POST {AIBaseUrl}/chat/completions）。
 *
 * 配置项（data/config.json；服务启动时读取，改后重启生效）：
 *   AIBaseUrl      服务基地址，如 https://api.example.com/v1（客户端自己拼 /chat/completions）
 *   AIModel        模型名，默认 deepseek-v4.1-flash（事件 AI 用；评论分析可用 chatOptions.model 按调用覆盖）
 *   AIKeyEnv       环境变量名（不是 key 本身）；从该环境变量取 Bearer token；空/未设置 => enabled()=false
 *   AITimeoutSec   单次请求总超时秒数，默认 60（后台任务可等；首字慢也包含在内，不流式）
 *   AIRetry        失败后额外重试次数，默认 8（总共最多 9 次尝试）；指数退避：1s→2s→4s→…封顶 15s，加抖动；
 *                  超时也重试。评论分析各次尝试受 AICommentBudgetSec 总预算约束。
 *   AIMaxTokens    单次回复上限，默认 1024（chat 的 maxTokens 传 0 时用这个）
 *   AIVerifySSL    HTTPS 证书校验，默认 true（Windows 本机测试可分证书问题时可设 false）
 *
 * 只负责「发消息、取文本」，不写死任何提示词；线程安全，可并发调用。
 */
class aiClient{
    aiClient() = default;
public:
    using streamCallback=std::function<void(const std::string&)>;
    using resetCallback=std::function<void()>;
    ~aiClient() = default;
    static aiClient& getInstance();

    /** @brief 是否启用：AIBaseUrl / AIModel 非空，且 AIKeyEnv 指向的环境变量有值。 */
    bool enabled() const;

    /** @brief 当前模型名（未配置时为空串）。 */
    std::string model() const;

    /**
     * @brief 发一次 chat/completions 请求。
     * @param messages [{role:"system"|"user"|"assistant", content:"..."}]，至少 1 条。
     * @param maxTokens 0 = 用配置 AIMaxTokens。
     * @param temperature 默认 0.3。
     * @return 成功 ok=true 且 content 非空；失败 ok=false + error（超时 / HTTP 非 2xx / 响应不是合法 JSON / 没有 choices）。
     */
    chatResult chat(const nlohmann::json& messages,int maxTokens=0,double temperature=0.3,
                    const chatOptions& options=chatOptions())const;

    /** @brief 便捷封装：一条 system + 一条 user。 */
    chatResult complete(const std::string& system,const std::string& user,int maxTokens=0)const;

    /**
     * @brief 流式 chat（SSE，stream=true）：收到一段文本就回调 onDelta(delta)，content 为累计全文。
     * 超时/重试规则同 chat：AIRetry 次额外重试（指数退避）。若已经收到部分内容后流中断，
     * 先调 onReset()（调用方清空已显示文本），再从头发起一次，避免拼接两份半截文本；
     * 正常完成前不调 onReset。
     * @param onReasoning 可选：delta.reasoning_content（或字符串型 delta.reasoning）的思考文本增量；
     *                    只回调给调用方，不拼进 content、不触发 onDelta；不解析加密的 reasoning_details。
     *                    为 nullptr 时行为与旧版一致。收到过思考文本后流中断重试也会先调 onReset()。
     * @note onDelta / onReset / onReasoning 都在调用线程上同步执行，要快速返回（写入内存字段/追加文本即可）。
     */
    chatResult chatStream(const nlohmann::json& messages,const streamCallback& onDelta,
                          int maxTokens=0,double temperature=0.3,const resetCallback& onReset=nullptr,
                          int timeoutSecOverride=0,int retryOverride=-1,
                          const chatOptions& options=chatOptions(),
                          const streamCallback& onReasoning=nullptr)const;

    /** @brief 诊断用：当前生效配置摘要（不含任何 key 明文）。 */
    nlohmann::json describe()const;
};

/** @brief 从模型文本中提取 JSON（容忍 ```json 围栏和前后说明文字）；成功返回 true 并写 out。 */
bool extractJson(const std::string& text,nlohmann::json& out);

}
