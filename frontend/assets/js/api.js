/* 观澜 GUANLAN · 数据访问层
 * 默认返回演示数据；配置真实 API 后自动请求后端，失败时回退到演示数据。
 */
(function () {
  "use strict";

  const CFG = window.GUANLAN_CONFIG || {};
  const MOCK = window.GuanlanMock;
  const listeners = new Set();
  let mode = CFG.USE_MOCK ? "mock" : "live";
  let warned = false;

  function setMode(next) {
    if (mode === next) return;
    mode = next;
    listeners.forEach((fn) => fn(next));
    window.dispatchEvent(new CustomEvent("guanlan:mode", { detail: { mode } }));
  }

  function onModeChange(fn) {
    listeners.add(fn);
    return () => listeners.delete(fn);
  }

  function baseUrl() {
    return String(CFG.API_BASE || "").replace(/\/+$/, "");
  }

  async function request(path) {
    if (CFG.USE_MOCK) throw new Error("MOCK_MODE");
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), CFG.TIMEOUT || 6000);
    try {
      const res = await fetch(baseUrl() + path, {
        headers: { Accept: "application/json" },
        signal: controller.signal,
      });
      if (!res.ok) throw new Error("HTTP_" + res.status);
      const data = await res.json();
      setMode("live");
      return data;
    } finally {
      clearTimeout(timer);
    }
  }

  function fallback(error) {
    if (error && error.message !== "MOCK_MODE" && !warned) {
      warned = true;
      console.warn("[观澜] 实时接口不可用，已回退到演示数据：", error.message);
    }
    setMode("mock");
  }

  async function withFallback(path, mockFactory) {
    if (CFG.USE_MOCK) return mockFactory();
    try {
      return await request(path);
    } catch (error) {
      fallback(error);
      return mockFactory();
    }
  }

  function eventTrend(event, range) {
    const ratio = (event.sentiment.negative || 18) / 100;
    const factor = range === "24h" ? 0.88 / 24 : range === "7d" ? 0.78 : 0.6;
    return MOCK.makeTrend(range, event.id, {
      base: (event.heat / 10000) * factor,
      negativeRatio: ratio,
      peakAt: range === "24h" ? 19 : range === "7d" ? 5 : 21,
    });
  }

  const api = {
    get mode() {
      return mode;
    },
    onModeChange,

    async overview(range = "24h") {
      return withFallback(`${CFG.ENDPOINTS.overview}?range=${range}`, () => ({
        ...MOCK.overview,
        trend: MOCK.overviewTrends[range] || MOCK.overviewTrends["24h"],
      }));
    },

    async events(params = {}) {
      return withFallback(CFG.ENDPOINTS.events, () => {
        let list = MOCK.events.slice();
        if (params.category && params.category !== "全部") {
          list = list.filter((e) => e.category === params.category);
        }
        if (params.q) {
          const q = params.q.toLowerCase();
          list = list.filter((e) =>
            [e.title, e.summary, e.category, ...(e.keywords || [])]
              .join(" ")
              .toLowerCase()
              .includes(q)
          );
        }
        if (params.sort === "latest") list.sort((a, b) => a.time.localeCompare(b.time));
        else if (params.sort === "risk") {
          const w = { 高: 3, 中: 2, 低: 1 };
          list.sort((a, b) => w[b.risk] - w[a.risk] || b.heat - a.heat);
        } else list.sort((a, b) => b.heat - a.heat);
        return list;
      });
    },

    async event(id) {
      return withFallback(CFG.ENDPOINTS.event(id), () => {
        const event = MOCK.getEvent(id);
        if (!event) throw new Error("EVENT_NOT_FOUND");
        return {
          ...event,
          comments: MOCK.commentsFor(event),
          trend: eventTrend(event, "24h"),
        };
      });
    },

    async eventTrend(id, range = "24h") {
      return withFallback(
        `${CFG.ENDPOINTS.event(id)}/trend?range=${range}`,
        () => eventTrend(MOCK.getEvent(id), range)
      );
    },

    async alerts() {
      return withFallback(CFG.ENDPOINTS.alerts, () => MOCK.alerts.map((a) => ({ ...a })));
    },

    async sources() {
      return withFallback(CFG.ENDPOINTS.sources, () => ({
        sources: MOCK.sources.map((s) => ({ ...s })),
        pipeline: MOCK.pipeline.map((p) => ({ ...p })),
        models: MOCK.models.map((m) => ({ ...m })),
      }));
    },

    async reports() {
      return withFallback(CFG.ENDPOINTS.reports, () => MOCK.reports.map((r) => ({ ...r })));
    },

    async generateReport(payload) {
      if (!CFG.USE_MOCK) {
        try {
          const controller = new AbortController();
          const timer = setTimeout(() => controller.abort(), (CFG.TIMEOUT || 6000) * 2);
          const res = await fetch(baseUrl() + CFG.ENDPOINTS.generateReport, {
            method: "POST",
            headers: { "Content-Type": "application/json", Accept: "application/json" },
            body: JSON.stringify(payload || {}),
            signal: controller.signal,
          });
          clearTimeout(timer);
          if (!res.ok) throw new Error("HTTP_" + res.status);
          return await res.json();
        } catch (error) {
          fallback(error);
        }
      }
      await new Promise((resolve) => setTimeout(resolve, 300));
      return { ok: true, report: MOCK.reports[0] };
    },

    /* ---------- 评论 CSV 上传与异步分析 ---------- */

    async uploadComments(eventId, file, rowCount, onProgress = () => {}) {
      if (CFG.USE_MOCK) return simulateUpload(eventId, file, rowCount, onProgress);
      try {
        return await xhrUpload(eventId, file, onProgress);
      } catch (error) {
        fallback(error);
        const job = await simulateUpload(eventId, file, rowCount, onProgress);
        return { ...job, fallback: true };
      }
    },

    async analysisJob(jobId, onProgress = () => {}, options = {}) {
      if (String(jobId).startsWith("mock-")) {
        return simulateAnalysis(jobId, onProgress);
      }
      return pollAnalysis(jobId, onProgress, options);
    },

    async demoAnalysis(rowCount, onProgress = () => {}) {
      const jobId = `mock-${Date.now()}`;
      mockJobs.set(jobId, { rowCount });
      return simulateAnalysis(jobId, onProgress);
    },
  };

  /* ---------- 上传 / 分析辅助 ---------- */

  const mockJobs = new Map();

  function simulateUpload(eventId, file, rowCount, onProgress) {
    return new Promise((resolve) => {
      let progress = 0;
      const timer = setInterval(() => {
        progress = Math.min(100, progress + 14 + Math.floor(Math.random() * 12));
        onProgress(progress, "上传文件");
        if (progress >= 100) {
          clearInterval(timer);
          const jobId = `mock-${Date.now()}`;
          mockJobs.set(jobId, { rowCount, eventId, fileName: file.name });
          setTimeout(() => resolve({ jobId, mode: "mock" }), 220);
        }
      }, 110);
    });
  }

  function simulateAnalysis(jobId, onProgress) {
    const meta = mockJobs.get(jobId) || { rowCount: 0 };
    const stages = [
      [12, "读取 CSV 字段"],
      [34, "清洗与去重"],
      [58, "情感识别"],
      [82, "立场与观点聚类"],
      [100, "生成评论洞察"],
    ];
    return new Promise((resolve) => {
      let index = 0;
      const timer = setInterval(() => {
        const [progress, stage] = stages[Math.min(index, stages.length - 1)];
        onProgress(progress, stage);
        index += 1;
        if (index >= stages.length) {
          clearInterval(timer);
          setTimeout(() => {
            resolve({
              status: "done",
              progress: 100,
              stage: "生成评论洞察",
              mode: "mock",
              sampleCount: meta.rowCount || 0,
            });
          }, 350);
        }
      }, 620);
    });
  }

  function xhrUpload(eventId, file, onProgress) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", baseUrl() + CFG.ENDPOINTS.uploadComments, true);
      xhr.timeout = 60000;
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable) {
          onProgress(Math.round((event.loaded / event.total) * 100), "上传文件");
        }
      };
      xhr.onload = () => {
        try {
          const data = JSON.parse(xhr.responseText || "{}");
          if (xhr.status >= 200 && xhr.status < 300 && data.jobId) {
            setMode("live");
            resolve({ jobId: data.jobId, mode: "live" });
          } else {
            reject(new Error(data.message || `HTTP_${xhr.status}`));
          }
        } catch (error) {
          reject(error);
        }
      };
      xhr.onerror = () => reject(new Error("UPLOAD_NETWORK_ERROR"));
      xhr.ontimeout = () => reject(new Error("UPLOAD_TIMEOUT"));
      const form = new FormData();
      form.append("eventId", eventId);
      form.append("file", file, file.name);
      xhr.send(form);
    });
  }

  async function pollAnalysis(jobId, onProgress, options) {
    const started = Date.now();
    for (let i = 0; i < 120; i++) {
      try {
        const data = await request(CFG.ENDPOINTS.analysisJob(jobId));
        onProgress(Number(data.progress) || 0, data.stage || "分析中");
        if (data.status === "done") {
          setMode("live");
          return { ...data, mode: "live" };
        }
        if (data.status === "failed") {
          throw new Error(data.message || "ANALYSIS_FAILED");
        }
      } catch (error) {
        if (Date.now() - started > 3000) {
          fallback(error);
          const demo = await simulateUpload("demo", { name: options.fileName || "comments.csv" }, options.rowCount || 0, () => {});
          return simulateAnalysis(demo.jobId, onProgress);
        }
      }
      await new Promise((resolve) => setTimeout(resolve, 700));
    }
    fallback(new Error("ANALYSIS_TIMEOUT"));
    const demo = await simulateUpload("demo", { name: options.fileName || "comments.csv" }, options.rowCount || 0, () => {});
    return simulateAnalysis(demo.jobId, onProgress);
  }

  window.GuanlanAPI = api;
})();
