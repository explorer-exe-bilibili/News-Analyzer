#pragma once

/**
 * @brief 聚合入口：HTTP 层只包含这一个头，就能拿到全部服务。
 *
 * 分层：api（数据源）-> event（身份）-> analysis（解析与标注）-> builder（页面 JSON）。
 */
#include "api/base.h"
#include "api/hot_news.h"
#include "api/file.h"
#include "api/manager.h"
#include "event/eventManager.h"
#include "util/titleMatcher.h"
#include "analysis/csvParser.h"
#include "analysis/analysisJob.h"
#include "analysis/analysisManager.h"
#include "util/titleAnalyzer.h"
#include "builder/overviewBuilder.h"
#include "builder/eventsBuilder.h"
#include "builder/sourcesBuilder.h"
#include "builder/keywordsBuilder.h"
