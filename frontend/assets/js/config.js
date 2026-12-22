/* 观澜 GUANLAN · 前端配置
 * 前端只消费后端提供的公开热榜与人工导入样本数据。
 * 部署时按实际后端地址修改 API_BASE（同域留空）。
 */
window.GUANLAN_CONFIG = {
  API_BASE: "",
  TIMEOUT: 8000,
  APP_VERSION: "1.3.0",

  /* 请替换为你们小组的真实信息，会显示在「关于观澜」中 */
  TEAM: {
    college: "人工智能专业",
    members: "2 人小组 · 前端 / 后端",
    course: "AI+专业大作业",
    teacher: "任课教师",
    contactEmail: "guanlan.project@example.com",
  },

  ENDPOINTS: {
    overview: "/api/overview",
    events: "/api/events",
    event: (id) => `/api/events/${encodeURIComponent(id)}`,
    keywords: "/api/keywords",
    alerts: "/api/alerts",
    alert: (id) => `/api/alerts/${encodeURIComponent(id)}`,
    reports: "/api/reports",
    generateReport: "/api/reports/generate",
    reportJob: (id) => `/api/reports/jobs/${encodeURIComponent(id)}`,
    sources: "/api/sources",
    hotTopics: "/api/hot-topics",
    hotNewsStatus: "/api/hotnews",
    hotNewsRefresh: "/api/hotnews/refresh",
    aiStatus: "/api/ai/status",
    uploadComments: "/api/analysis/comments",
    analysisJob: (id) => `/api/analysis/jobs/${encodeURIComponent(id)}`,
  },
};
