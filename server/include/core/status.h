#pragma once

/**
 * @brief 通用返回状态：管理器、存储层共用，避免每层各定义一套。
 *
 * 不用异常：调用方按返回值分支，错误细节写日志。
 */
enum class ReturnStatus{
    ok,
    exist,
    notFound,
    error,
};
