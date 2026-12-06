/* 观澜 GUANLAN · 前端配置
 * 部署到服务器后，将 API_BASE 改为后端地址，并把 USE_MOCK 设为 false。
 * 例：API_BASE: "https://api.example.com"
 */
window.GUANLAN_CONFIG = {
  API_BASE: "",
  USE_MOCK: true,
  TIMEOUT: 6000,
  APP_VERSION: "1.2.3",

  /* 请替换为你们小组的真实信息，会显示在「关于观澜」中 */
  TEAM: {
    college: "人文学院",
    members: "2 人小组 · 前端 / 后端",
    course: "专业导论实践",
    teacher: "任课教师",
  },

  ENDPOINTS: {
    overview: "/api/overview",
    events: "/api/events",
    event: (id) => `/api/events/${encodeURIComponent(id)}`,
    alerts: "/api/alerts",
    alert: (id) => `/api/alerts/${encodeURIComponent(id)}`,
    reports: "/api/reports",
    generateReport: "/api/reports/generate",
    sources: "/api/sources",
    hotTopics: "/api/hot-topics",
    uploadComments: "/api/analysis/comments",
    analysisJob: (id) => `/api/analysis/jobs/${encodeURIComponent(id)}`,
  },
};
