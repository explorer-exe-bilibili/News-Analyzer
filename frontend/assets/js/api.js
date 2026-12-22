/* 观澜 GUANLAN · 数据访问层
 * 只读取后端接口；任何失败都会抛错，由页面显示空态或错误提示。
 * 前端不内置任何示例数据，也不会在接口失败时混入伪造内容。
 */
(function () {
  "use strict";

  const CFG = window.GUANLAN_CONFIG || {};
  const listeners = new Set();
  let mode = "unknown";
  let lastError = "";

  class ApiError extends Error {
    constructor(message, status, data) {
      super(message);
      this.name = "ApiError";
      this.status = status || 0;
      this.data = data || null;
    }
  }

  function setMode(next, error) {
    if (error) lastError = error;
    if (mode === next) return;
    mode = next;
    listeners.forEach((fn) => fn(next, lastError));
    window.dispatchEvent(new CustomEvent("guanlan:mode", { detail: { mode, error: lastError } }));
  }

  function onModeChange(fn) {
    listeners.add(fn);
    return () => listeners.delete(fn);
  }

  function baseUrl() {
    return String(CFG.API_BASE || "").replace(/\/+$/, "");
  }

  function timeoutMs() {
    return Number(CFG.TIMEOUT) > 0 ? Number(CFG.TIMEOUT) : 8000;
  }

  async function request(path, options = {}) {
    const controller = new AbortController();
    const limit = Number(options.timeoutMs) > 0 ? Number(options.timeoutMs) : timeoutMs();
    const timer = setTimeout(() => controller.abort(), limit);
    let res;
    try {
      res = await fetch(baseUrl() + path, {
        method: options.method || "GET",
        headers: {
          Accept: "application/json",
          ...(options.body ? { "Content-Type": "application/json" } : {}),
          ...(options.headers || {}),
        },
        body: options.body ? JSON.stringify(options.body) : undefined,
        signal: controller.signal,
      });
    } catch (error) {
      const message = error && error.name === "AbortError" ? "请求超时，请稍后重试" : "无法连接数据服务，请检查后端是否已启动";
      setMode("offline", message);
      throw new ApiError(message);
    } finally {
      clearTimeout(timer);
    }

    const text = await res.text();
    let body = null;
    if (text) {
      try {
        body = JSON.parse(text);
      } catch (error) {
        setMode("offline", "接口返回内容无法解析");
        throw new ApiError("接口返回的不是合法 JSON", res.status);
      }
    }

    if (!res.ok) {
      const message = body && body.message ? body.message : `接口请求失败（HTTP ${res.status}）`;
      if (res.status >= 500) setMode("offline", message);
      else setMode("live");
      throw new ApiError(message, res.status, body);
    }

    setMode("live");
    return body;
  }

  const api = {
    get mode() {
      return mode;
    },
    get error() {
      return lastError;
    },
    onModeChange,

    overview(range = "24h") {
      return request(`${CFG.ENDPOINTS.overview}?range=${encodeURIComponent(range)}`);
    },

    events(params = {}) {
      const query = [];
      if (params && params.scope) query.push(`scope=${encodeURIComponent(params.scope)}`);
      if (params && params.withinDays != null && params.withinDays !== "") query.push(`withinDays=${encodeURIComponent(params.withinDays)}`);
      const qs = query.join("&");
      // scope=all 约 2.7MB（5k+ 事件），直连约 7s / CF 9s；默认 8s 超时会打断，放宽到 30s。
      return request(`${CFG.ENDPOINTS.events}${qs ? `?${qs}` : ""}`, params && params.scope === "all" ? { timeoutMs: 30000 } : {});
    },

    event(id) {
      return request(CFG.ENDPOINTS.event(id));
    },

    eventTrend(id, range = "24h") {
      return request(`${CFG.ENDPOINTS.event(id)}/trend?range=${encodeURIComponent(range)}`);
    },

    keywords(range = "24h") {
      return request(`${CFG.ENDPOINTS.keywords}?range=${encodeURIComponent(range)}`);
    },

    alerts() {
      return request(CFG.ENDPOINTS.alerts);
    },

    sources() {
      return request(CFG.ENDPOINTS.sources);
    },

    reports() {
      return request(CFG.ENDPOINTS.reports);
    },

    reportJob(jobId) {
      return request(CFG.ENDPOINTS.reportJob(jobId), { timeoutMs: 15000 });
    },

    async generateReport(range = "24h", onProgress = () => {}) {
      // 异步 job：POST 立即返回 202 { jobId }，随后轮询 GET /api/reports/jobs/{jobId} 展示流式进度。
      // AIReportTimeoutSec 默认 300s、最多尝试 2 次（失败重试 1 次），总 deadline 覆盖两轮 + 退避。
      const deadline = Date.now() + 660000;
      const accepted = await request(CFG.ENDPOINTS.generateReport, { method: "POST", body: { range }, timeoutMs: 30000 });
      const jobId = accepted && accepted.jobId ? String(accepted.jobId) : "";
      if (!jobId) throw new ApiError("简报任务创建失败：未返回 jobId", 202, accepted);
      let last = null;
      while (Date.now() < deadline) {
        const data = await api.reportJob(jobId);
        last = data;
        try {
          onProgress(data || {});
        } catch (error) {
          /* 进度展示失败不应中断任务轮询 */
        }
        if (data && data.status === "done") {
          if (!data.report || typeof data.report !== "object") throw new ApiError("简报任务已完成但未返回报告", 200, data);
          return { ok: true, report: data.report, jobId: data.jobId || jobId, mode: "live" };
        }
        if (data && data.status === "failed") {
          throw new ApiError((data && data.message) || "简报生成失败，请稍后重试", 200, data);
        }
        await new Promise((resolve) => setTimeout(resolve, 600));
      }
      const suffix = last && last.progress != null ? `（最后进度 ${last.progress}%）` : "";
      throw new ApiError(`简报生成超时（超过 11 分钟），请稍后重试${suffix}`, 0, last);
    },

    aiStatus() {
      return request(CFG.ENDPOINTS.aiStatus);
    },

    refreshHotNews() {
      return request(CFG.ENDPOINTS.hotNewsRefresh, { method: "POST" });
    },

    hotNewsStatus() {
      return request(CFG.ENDPOINTS.hotNewsStatus);
    },

    /* ---------- 评论 CSV 上传与异步分析（第二阶段联调，当前不模拟） ---------- */

    uploadComments(eventId, file, onProgress = () => {}) {
      return xhrUpload(eventId, file, onProgress);
    },

    async analysisJob(jobId, onProgress = () => {}) {
      return pollAnalysis(jobId, onProgress);
    },
  };

  function xhrUpload(eventId, file, onProgress) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", baseUrl() + CFG.ENDPOINTS.uploadComments, true);
      xhr.timeout = 600000;
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable) {
          onProgress(Math.round((event.loaded / event.total) * 100), "上传文件");
        }
      };
      xhr.onload = () => {
        let data = {};
        try {
          data = JSON.parse(xhr.responseText || "{}");
        } catch (error) {
          reject(new ApiError("上传接口返回内容无法解析", xhr.status));
          return;
        }
        if (xhr.status >= 200 && xhr.status < 300 && data.jobId) {
          setMode("live");
          resolve({ jobId: data.jobId });
        } else {
          reject(new ApiError(data.message || `上传失败（HTTP ${xhr.status}）`, xhr.status));
        }
      };
      xhr.onerror = () => reject(new ApiError("上传失败，无法连接数据服务"));
      xhr.ontimeout = () => reject(new ApiError("上传超时，请稍后重试"));
      const form = new FormData();
      form.append("eventId", eventId);
      form.append("file", file, file.name);
      xhr.send(form);
    });
  }

  async function pollAnalysis(jobId, onProgress) {
    const deadline = Date.now() + 3600000;
    while (Date.now() < deadline) {
      const data = await request(CFG.ENDPOINTS.analysisJob(jobId));
      onProgress(Number(data.progress) || 0, data.stage || "分析中", data);
      if (data.status === "done") {
        setMode("live");
        return { ...data, mode: "live" };
      }
      if (data.status === "failed") {
        throw new ApiError(data.message || "分析失败，请稍后重试", 200, data);
      }
      await new Promise((resolve) => setTimeout(resolve, 700));
    }
    throw new ApiError("分析超时（超过 60 分钟），请稍后重试");
  }

  window.GuanlanAPI = api;
})();
