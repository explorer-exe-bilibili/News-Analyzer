/* 观澜 GUANLAN · 前端配置
 * 前端只消费后端提供的公开热榜与人工导入样本数据。
 * 部署时按实际后端地址修改 API_BASE（同域留空）。
 */
window.GUANLAN_CONFIG = {
  API_BASE: "",
  TIMEOUT: 8000,
  APP_VERSION: "1.4.0",

  /* 团队信息：在「关于观澜」中展示；留空的可选字段不会显示。 */
  TEAM: {
    name: "观澜",
    members: "2 人：夏永韬（后端）、张皓翔（前端）",
    school: "东华大学信息智能与科学学院",
    major: "人工智能专业",
    course: "专业导论",
    teacher: "宋晖",
    contactEmail: "guanlan@1class.top",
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
