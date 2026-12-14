#pragma once

#include<string>
#include<vector>

namespace parser{

/** @brief 一行解析结果：只保留契约里定义的语义列。 */
struct csvRow{
    std::string text;      // 必需
    std::string user;
    std::string platform;
    std::string time;
    int likes = 0;
};

/** @brief 解析结果：rows 交给 corpusStore，errors 回传前端。 */
struct csvResult{
    std::vector<csvRow> rows;
    std::vector<std::string> errors;   // 最多保留前 20 条行级错误
    int total = 0;                     // 数据行总数
    int skipped = 0;                   // 缺正文等原因被跳过的行
    std::string encoding;              // "utf-8" / "gbk"
};

/**
 * @brief CSV 解析器：只负责「字节 -> 行」，不碰文件系统、不碰 apiBase。
 *
 * 兼容 UTF-8 BOM / GBK / 引号转义 / CRLF / 列名别名（text、content、评论…）。
 * 超过 maxRows 直接返回 error，不静默截断。
 */
class csvParser{
public:
    static csvResult parse(const std::string& bytes, int maxRows = 100000);
    static csvResult parseFile(const std::string& path, int maxRows = 100000);
};

}
