/* =========================================================
   观澜 GUANLAN · 应用逻辑
   原生 JavaScript · Hash 路由 · 无构建依赖
   ========================================================= */
(function () {
  "use strict";

  const CFG = window.GUANLAN_CONFIG || {};
  const API = window.GuanlanAPI;
  const Charts = window.GuanlanCharts;

  const view = document.getElementById("view");
  const crumbEl = document.getElementById("crumb");
  const searchInput = document.getElementById("search-input");
  const searchPop = document.getElementById("search-pop");
  const sidebar = document.getElementById("sidebar");
  const scrim = document.getElementById("mobile-scrim");
  const menuBtn = document.getElementById("mobile-menu");
  const toastRoot = document.getElementById("toast-root");
  const modalRoot = document.getElementById("modal-root");

  const WEEKDAYS = "日一二三四五六";
  const DAY_MS = 86400000;
  const STANCE_LABEL = { support: "支持", neutral: "中立", question: "质疑" };
  const ALERT_STATUS = {
    pending: "待处置",
    watching: "观察中",
    closed: "已关闭",
  };

  /* 真实公开案例：数据来自公开报道，卡片链接可跳转原始来源。 */
  const REAL_CASES = [
    {
      title: "“尔滨”出圈",
      tag: "文旅 · 2024",
      stats: [
        ["304.79万", "元旦假期游客"],
        ["59.14亿", "旅游总收入"],
      ],
      desc: "冰雪旅游与“尔滨”叙事持续出圈，游客接待量与旅游总收入均达到历史峰值。",
      source: "新华社",
      date: "2024-01-07",
      url: "https://news.cnr.cn/native/gd/20240107/t20240107_526550166.shtml",
    },
    {
      title: "天水麻辣烫",
      tag: "文旅 · 2024",
      stats: [
        ["464万", "3 月接待游客"],
        ["27亿", "旅游综合收入"],
      ],
      desc: "一碗麻辣烫带火一座城，3 月游客接待量与旅游收入同比分别增长 64.8% 和 67.2%。",
      source: "央视网",
      date: "2024-04-17",
      url: "https://m.gmw.cn/2024-04/17/content_1303715304.htm",
    },
    {
      title: "淄博烧烤",
      tag: "文旅 · 2023",
      stats: [
        ["48.1万", "五一到发旅客"],
        ["+2000%", "旅游订单同比"],
      ],
      desc: "“赴淄赶烤”成为现象级文旅传播，五一假期火车站到发旅客合计创历史新高。",
      source: "光明网",
      date: "2023-05-06",
      url: "https://m.gmw.cn/2023-05/06/content_1303364839.htm",
    },
  ];

  const state = {
    range: "24h",
    detailRange: "24h",
    eventCategory: "全部",
    eventSort: "heat",
    eventQuery: "",
    alertFilter: "all",
    reportIndex: 0,
    reportsCache: [],
    eventsCache: [],
    searchPool: null,
    alertsCache: [],
    sourcesCache: null,
    commentTab: "all",
    alertMap: readJSON("guanlan-alerts", {}),
    watch: readJSON("guanlan-watch", []),
    analysis: readJSON("guanlan-analysis", {}),
    hotNewsUpdatedAt: "",
  };

  let routeSeq = 0;
  let aiProgressStop = null;
  let searchPoolPromise = null;
  let searchPoolFailed = false;

  /* ---------------------------------------------------------
     Utilities
     --------------------------------------------------------- */

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  function icon(name, cls = "") {
    return `<svg class="icon ${cls}" aria-hidden="true"><use href="#i-${name}"></use></svg>`;
  }

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, (m) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[m]));
  }

  function pad(n) {
    return String(n).padStart(2, "0");
  }

  function isNum(value) {
    return typeof value === "number" && Number.isFinite(value);
  }

  function overviewActive(overview) {
    if (!overview) return null;
    if (isNum(overview.activeTop10)) return overview.activeTop10;
    return isNum(overview.active) ? overview.active : null;
  }

  function stringList(value) {
    return (Array.isArray(value) ? value : [])
      .map((item) => (typeof item === "string" ? item.trim() : ""))
      .filter(Boolean);
  }

  function fmtHeat(n) {
    if (!isNum(n)) return "—";
    if (n >= 10000) {
      const v = n / 10000;
      return `${v >= 1000 ? Math.round(v) : v.toFixed(1).replace(/\.0$/, "")}万`;
    }
    return String(Math.round(n));
  }

  function emptyBlock(title, desc, iconName = "info") {
    return `<div class="empty-state compact">${icon(iconName)}<strong>${esc(title)}</strong>${
      desc ? `<p>${esc(desc)}</p>` : ""
    }</div>`;
  }

  function errorBlock(title, error) {
    const message = error && error.message ? error.message : "数据服务暂不可用，请稍后重试。";
    return emptyBlock(title, message, "alert");
  }

  function eventScore(event) {
    if (isNum(event.heat)) return event.heat;
    if (isNum(event.rank)) return 10000 - event.rank * 10;
    return -1;
  }

  function heatText(event) {
    if (isNum(event.heat)) return fmtHeat(event.heat);
    if (isNum(event.rank)) return `#${event.rank}`;
    return "—";
  }

  function heatLabel(event) {
    if (isNum(event.heat)) return fmtHeat(event.heat);
    if (isNum(event.rank)) return `排名 #${event.rank}`;
    return "—";
  }

  function setEventCount(count) {
    const el = document.getElementById("nav-event-count");
    if (!el) return;
    el.textContent = String(count || 0);
    el.hidden = !count;
  }

  function setAlertBadges(alerts) {
    const list = Array.isArray(alerts) ? alerts : [];
    const pending = list.filter((a) => (state.alertMap[a.id] || a.status) === "pending").length;
    const navBadge = document.getElementById("nav-alert-count");
    const dot = document.getElementById("top-alert-dot");
    if (navBadge) {
      navBadge.textContent = String(pending);
      navBadge.hidden = !pending;
    }
    if (dot) dot.hidden = !pending;
  }

  function fmtNum(n) {
    return Number(n).toLocaleString("zh-CN");
  }

  function fmtCompact(n) {
    if (n >= 10000) return (n / 10000).toFixed(1) + "万";
    return fmtNum(n);
  }

  function fmtLike(n) {
    if (n >= 10000) return (n / 10000).toFixed(1) + "w";
    if (n >= 1000) return (n / 1000).toFixed(1) + "k";
    return String(n);
  }

  function pct(n) {
    if (!isNum(n)) return "—";
    return `${Number(n).toFixed(n % 1 === 0 ? 0 : 1)}%`;
  }

  function readJSON(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (error) {
      return fallback;
    }
  }

  function writeJSON(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch (error) {
      /* ignore quota / privacy mode */
    }
  }

  function analysisFor(eventId) {
    const item = state.analysis && state.analysis[eventId];
    return item && item.status === "done" ? item : null;
  }

  function saveAnalysis(eventId, meta) {
    state.analysis[eventId] = meta;
    writeJSON("guanlan-analysis", state.analysis);
    updateImportBadge();
  }

  function removeAnalysis(eventId) {
    delete state.analysis[eventId];
    writeJSON("guanlan-analysis", state.analysis);
    updateImportBadge();
  }

  function analysisCount() {
    return Object.values(state.analysis || {}).filter((item) => item && item.status === "done").length;
  }

  function updateImportBadge() {
    const el = document.getElementById("nav-import-count");
    if (!el) return;
    const count = analysisCount();
    el.textContent = String(count);
    el.style.display = count ? "inline" : "none";
  }

  function relativeDay(offset) {
    if (offset === 0) return "今天";
    if (offset === -1) return "昨天";
    if (offset === -2) return "前天";
    const d = new Date(Date.now() + offset * DAY_MS);
    return `${d.getMonth() + 1}/${d.getDate()}`;
  }

  function nowHM() {
    const d = new Date();
    return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }

  function parseServerTime(text) {
    const match = String(text || "").match(/^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?/);
    if (!match) return null;
    const date = new Date(
      Number(match[1]),
      Number(match[2]) - 1,
      Number(match[3]),
      Number(match[4]),
      Number(match[5]),
      Number(match[6] || 0)
    );
    return Number.isNaN(date.getTime()) ? null : date;
  }

  function formatSyncTime(text) {
    const date = parseServerTime(text);
    if (!date) return "—";
    const now = new Date();
    const hm = `${pad(date.getHours())}:${pad(date.getMinutes())}`;
    const sameDay =
      date.getFullYear() === now.getFullYear() &&
      date.getMonth() === now.getMonth() &&
      date.getDate() === now.getDate();
    return sameDay ? hm : `${date.getMonth() + 1}月${date.getDate()}日 ${hm}`;
  }

  function updateSyncTimeEl() {
    const el = document.getElementById("sync-time");
    if (el) el.textContent = formatSyncTime(state.hotNewsUpdatedAt);
  }

  function applyHotNewsStatus(status) {
    if (status && typeof status.updatedAt === "string") state.hotNewsUpdatedAt = status.updatedAt;
    updateSyncTimeEl();
  }

  function aiRuleTag(ai) {
    return ai && ai.source === "rules" ? '<span class="ai-rule-tag">规则版</span>' : "";
  }

  function aiProgressHTML() {
    return `<section class="ai-progress" data-ai-progress hidden aria-live="polite" aria-label="AI 研判生成进度">
      <div class="ai-progress-head">
        <span class="ai-progress-title"><span class="pulse-dot"></span>AI 研判生成中 <b data-ai-count>—</b></span>
        <span class="ai-progress-note" data-ai-note></span>
      </div>
      <div class="ai-progress-track"><i data-ai-bar></i></div>
      <div class="ai-progress-meta" data-ai-meta></div>
    </section>`;
  }

  function initAiProgress(root) {
    const box = $("[data-ai-progress]", root);
    if (!box) return;
    if (aiProgressStop) aiProgressStop();
    let stopped = false;
    let timer = null;
    const stop = () => {
      stopped = true;
      if (timer) {
        clearTimeout(timer);
        timer = null;
      }
    };
    aiProgressStop = stop;
    const countEl = $("[data-ai-count]", box);
    const noteEl = $("[data-ai-note]", box);
    const barEl = $("[data-ai-bar]", box);
    const metaEl = $("[data-ai-meta]", box);

    const paint = (status) => {
      const enabled = Boolean(status && status.enabled && Number(status.topN) > 0);
      const pending = Number(status && status.pending) || 0;
      const running = Number(status && status.running) || 0;
      if (!enabled || (!pending && !running)) {
        box.hidden = true;
        stop();
        return;
      }
      const total = Number(status.total) || 0;
      const done = Number(status.done) || 0;
      const degraded = Number(status.degraded) || 0;
      const failed = Number(status.failed) || 0;
      box.hidden = false;
      if (countEl) countEl.textContent = `${done}/${total}`;
      if (noteEl) noteEl.textContent = status.model ? `模型 ${status.model}` : "";
      if (barEl) {
        const finished = done + degraded + failed;
        barEl.style.width = `${total ? Math.min(100, Math.round((finished / total) * 100)) : 0}%`;
      }
      if (metaEl) {
        const parts = [];
        if (running) parts.push(`进行中 ${running}`);
        if (pending) parts.push(`排队 ${pending}`);
        if (degraded) parts.push(`规则版 ${degraded}`);
        if (failed) parts.push(`失败 ${failed}`);
        metaEl.textContent = parts.join(" · ");
      }
    };

    const poll = async () => {
      if (stopped) return;
      try {
        const status = await API.aiStatus();
        if (stopped) return;
        paint(status);
        if (!box.hidden) timer = setTimeout(poll, 3000);
      } catch (error) {
        box.hidden = true;
        stop();
      }
    };
    poll();
  }

  function realCasesHTML() {
    return `<section class="real-band" aria-label="真实公开案例">
      <div class="real-band-head">
        <div>
          <div class="eyebrow">Verified Public Cases</div>
          <h2>真实公开案例</h2>
        </div>
        <p>以下数字来自公开报道，点击卡片可查看原始来源。用于对照真实舆论场，不作为实时监测数据。</p>
      </div>
      <div class="real-grid">
        ${REAL_CASES.map((c) => `<a class="real-case" href="${c.url}" target="_blank" rel="noopener noreferrer">
          <div class="real-case-top"><span class="real-tag">${c.tag}</span><span class="real-link">${icon("external")}${c.source}</span></div>
          <h3>${c.title}</h3>
          <div class="real-stats">
            ${c.stats.map(([value, label]) => `<div><b>${value}</b><span>${label}</span></div>`).join("")}
          </div>
          <p>${c.desc}</p>
          <span class="real-source">来源：${c.source} · ${c.date} · 查看原文 ${icon("arrow-up-right")}</span>
        </a>`).join("")}
      </div>
    </section>`;
  }

  function dateMeta() {
    const d = new Date();
    return {
      day: pad(d.getDate()),
      month: d.getMonth() + 1,
      year: d.getFullYear(),
      weekday: `星期${WEEKDAYS[d.getDay()]}`,
    };
  }

  function dominantTag(event) {
    const s = event.sentiment;
    if (!s || !isNum(s.positive) || !isNum(s.neutral) || !isNum(s.negative)) return null;
    if (s.positive >= s.neutral && s.positive >= s.negative) {
      return { cls: "tag-positive", label: `正面 ${pct(s.positive)}` };
    }
    if (s.negative >= s.neutral) {
      return { cls: "tag-negative", label: `负面 ${pct(s.negative)}` };
    }
    return { cls: "tag-neutral", label: `中性 ${pct(s.neutral)}` };
  }

  function riskLabel(risk) {
    return risk ? `${risk}风险` : "风险待评估";
  }

  function validSentiment(sentiment) {
    return Boolean(
      sentiment &&
        isNum(sentiment.positive) &&
        isNum(sentiment.neutral) &&
        isNum(sentiment.negative)
    );
  }

  function sentimentSegments(sentiment) {
    if (!validSentiment(sentiment)) return [];
    return [
      { label: "正面", value: sentiment.positive, color: "#2f7d5d" },
      { label: "中性", value: sentiment.neutral, color: "#cfc5b2" },
      { label: "负面", value: sentiment.negative, color: "#b4452f" },
    ];
  }

  function sentimentBar(sentiment) {
    if (!validSentiment(sentiment)) return "";
    return `<div class="sentiment-bar" role="img" aria-label="正面 ${sentiment.positive}%，中性 ${sentiment.neutral}%，负面 ${sentiment.negative}%">
      <i style="width:${sentiment.positive}%"></i><i style="width:${sentiment.neutral}%"></i><i style="width:${sentiment.negative}%"></i>
    </div>`;
  }

  function sentimentLabels(sentiment) {
    if (!validSentiment(sentiment)) return "";
    return `<div class="sentiment-labels">
      <span><i style="background:#2f7d5d"></i>正面 ${sentiment.positive}%</span>
      <span><i style="background:#cfc5b2"></i>中性 ${sentiment.neutral}%</span>
      <span><i style="background:#b4452f"></i>负面 ${sentiment.negative}%</span>
    </div>`;
  }

  function toast(message, opts = {}) {
    const el = document.createElement("div");
    el.className = `toast ${opts.type || ""}`;
    el.innerHTML = `${icon(opts.type === "error" ? "alert" : "check")}
      <div>${opts.title ? `<strong>${esc(opts.title)}</strong>` : ""}<span>${esc(message)}</span></div>`;
    toastRoot.appendChild(el);
    setTimeout(() => {
      el.classList.add("out");
      setTimeout(() => el.remove(), 260);
    }, opts.duration || 3200);
  }

  function animateCounts(root = view) {
    const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    $$("[data-count]", root).forEach((el) => {
      const target = Number(el.dataset.count || 0);
      const format = el.dataset.format || "int";
      const render = (v) => {
        if (format === "wan") return (v / 10000).toFixed(1);
        if (format === "percent") return v.toFixed(1);
        return Math.round(v).toLocaleString("zh-CN");
      };
      if (reduce) {
        el.textContent = render(target);
        return;
      }
      const start = performance.now();
      const duration = 820;
      function tick(t) {
        const p = Math.min(1, (t - start) / duration);
        const eased = 1 - Math.pow(1 - p, 3);
        el.textContent = render(target * eased);
        if (p < 1) requestAnimationFrame(tick);
        else el.textContent = render(target);
      }
      requestAnimationFrame(tick);
    });
  }

  /* ---------------------------------------------------------
     Modal
     --------------------------------------------------------- */

  function openModal(opts = {}) {
    const overlay = document.createElement("div");
    overlay.className = "modal-overlay";
    const modal = document.createElement("div");
    modal.className = `modal ${opts.size === "lg" ? "modal-lg" : ""}`;
    modal.setAttribute("role", "dialog");
    modal.setAttribute("aria-modal", "true");
    modal.setAttribute("aria-label", opts.ariaLabel || opts.title || "对话框");
    modal.innerHTML = `
      ${opts.hideHead ? "" : `<div class="modal-head">
        <div><h2>${esc(opts.title || "")}</h2>${opts.subtitle ? `<p>${esc(opts.subtitle)}</p>` : ""}</div>
        <button class="modal-close" type="button" aria-label="关闭">${icon("close")}</button>
      </div>`}
      ${opts.hideHead ? `<button class="modal-close modal-close-floating" type="button" aria-label="关闭">${icon("close")}</button>` : ""}
      <div class="modal-body">${opts.body || ""}</div>`;

    overlay.appendChild(modal);
    modalRoot.appendChild(overlay);
    document.body.classList.add("modal-open");

    const previousFocus = document.activeElement;
    const close = () => {
      if (!overlay.isConnected) return;
      overlay.remove();
      if (!modalRoot.children.length) document.body.classList.remove("modal-open");
      if (previousFocus && previousFocus.focus) previousFocus.focus();
      if (opts.onClose) opts.onClose();
    };

    modal.querySelector(".modal-close").addEventListener("click", close);
    overlay.addEventListener("mousedown", (e) => {
      if (e.target === overlay) close();
    });
    const onKey = (e) => {
      if (e.key === "Escape") {
        document.removeEventListener("keydown", onKey);
        close();
      }
    };
    document.addEventListener("keydown", onKey);

    if (opts.onMount) opts.onMount(modal, close);
    requestAnimationFrame(() => {
      const focusable = modal.querySelector("button, input, select, textarea, [href]");
      if (focusable && !opts.noAutoFocus) focusable.focus();
    });

    return { overlay, modal, close };
  }

  /* ---------------------------------------------------------
     Router
     --------------------------------------------------------- */

  function parseRoute() {
    const raw = location.hash.replace(/^#\/?/, "") || "dashboard";
    const path = raw.split("?")[0];
    const parts = path.split("/").filter(Boolean);
    if (!parts.length) return { name: "dashboard" };
    if (parts[0] === "events" && parts[1]) {
      return { name: "event", id: decodeURIComponent(parts[1]) };
    }
    if (["dashboard", "events", "alerts", "reports", "sources", "import"].includes(parts[0])) {
      return { name: parts[0] };
    }
    return { name: "dashboard" };
  }

  function setActiveNav(name) {
    const key = name === "event" ? "events" : name;
    $$(".nav-item").forEach((item) => {
      const active = item.dataset.route === key;
      item.classList.toggle("active", active);
      if (active) item.setAttribute("aria-current", "page");
      else item.removeAttribute("aria-current");
    });
  }

  function setCrumb(name, eventTitle) {
    const map = {
      dashboard: ["工作台", "态势总览"],
      events: ["工作台", "热点事件"],
      event: ["热点事件", eventTitle || "事件详情"],
      alerts: ["工作台", "预警中心"],
      reports: ["工作台", "舆情简报"],
      import: ["数据", "数据导入"],
      sources: ["数据", "数据与信源"],
    };
    const [parent, current] = map[name] || map.dashboard;
    crumbEl.innerHTML = `<span>${parent}</span>${icon("chevron-right", "icon-xs")}<strong>${esc(current)}</strong>`;
  }

  async function router() {
    if (aiProgressStop) {
      aiProgressStop();
      aiProgressStop = null;
    }
    const seq = ++routeSeq;
    const route = parseRoute();
    setActiveNav(route.name);
    setCrumb(route.name);
    closeMobileNav();

    let page;
    try {
      page = await buildPage(route);
    } catch (error) {
      console.error("[观澜] 页面渲染失败：", error);
      page = {
        title: "页面加载失败 · 观澜",
        html: `<section class="empty-state" style="margin-top:40px">
          <svg class="icon">${""}</svg>
          <strong>页面暂时无法加载</strong>
          <p>${esc(error.message || "未知错误")}</p>
          <a class="btn btn-ghost" href="#/dashboard" style="margin-top:10px">返回态势总览</a>
        </section>`,
      };
    }

    if (seq !== routeSeq) return;
    view.innerHTML = page.html;
    view.classList.remove("page-enter");
    void view.offsetWidth;
    view.classList.add("page-enter");
    document.title = page.title || "观澜 GUANLAN · 新闻热点分析";
    if (page.mount) page.mount();
    window.scrollTo({ top: 0, left: 0, behavior: "instant" });
    setAlertBadges(state.alertsCache);
  }

  async function buildPage(route) {
    switch (route.name) {
      case "events":
        return eventsPage();
      case "event":
        return eventDetailPage(route.id);
      case "alerts":
        return alertsPage();
      case "reports":
        return reportsPage();
      case "import":
        return importPage();
      case "sources":
        return sourcesPage();
      default:
        return dashboardPage();
    }
  }

  /* ---------------------------------------------------------
     Dashboard
     --------------------------------------------------------- */

  async function dashboardPage() {
    const [overviewRes, eventsRes, sourcesRes, keywordsRes, hotNewsRes] = await Promise.allSettled([
      API.overview(state.range),
      API.events(),
      API.sources(),
      API.keywords(state.range),
      API.hotNewsStatus(),
    ]);

    const overview = overviewRes.status === "fulfilled" ? overviewRes.value : null;
    const overviewError = overviewRes.status === "rejected" ? overviewRes.reason : null;
    const events = eventsRes.status === "fulfilled" && Array.isArray(eventsRes.value) ? eventsRes.value : [];
    const eventsError = eventsRes.status === "rejected" ? eventsRes.reason : null;
    const sourceData = sourcesRes.status === "fulfilled" ? sourcesRes.value : null;
    const sources = sourceData && Array.isArray(sourceData.sources) ? sourceData.sources : [];
    const keywords = keywordsRes.status === "fulfilled" && Array.isArray(keywordsRes.value) ? keywordsRes.value : [];
    const keywordsError = keywordsRes.status === "rejected" ? keywordsRes.reason : null;
    applyHotNewsStatus(hotNewsRes.status === "fulfilled" ? hotNewsRes.value : null);

    state.eventsCache = events;
    state.sourcesCache = sourceData;
    setEventCount(events.length);

    const trend = overview && overview.trend && Array.isArray(overview.trend.labels) ? overview.trend : null;
    const sorted = events.slice().sort((a, b) => eventScore(b) - eventScore(a));
    const primary = sorted[0] || null;
    const date = dateMeta();
    const sourceCount = sources.length || (overview && isNum(overview.sourceCount) ? overview.sourceCount : null);
    const hasSentiment =
      overview && validSentiment({ positive: overview.positive, neutral: overview.neutral, negative: overview.negative });
    const scanned = overview && isNum(overview.scanned) ? overview.scanned : overview && isNum(overview.volume) ? overview.volume : null;
    const activeCount = overviewActive(overview);

    const kpis = overview
      ? `
      <article class="kpi-card">
        <div class="kpi-top"><span class="kpi-label">监测声量</span>${icon("globe")}</div>
        <div class="kpi-value-row">${
          isNum(overview.volume)
            ? `<span class="kpi-value" data-count="${overview.volume}" data-format="int">0</span>`
            : `<span class="kpi-value">—</span>`
        }<span class="kpi-unit">条</span></div>
        <div class="kpi-foot">
          <span style="color:var(--muted-2);font-size:9.5px">24h 累计 · 整点同步</span>
          ${trend && Array.isArray(trend.total) ? `<span class="kpi-spark">${Charts.sparkline(trend.total.slice(-12), "#1f6f6b")}</span>` : ""}
        </div>
      </article>
      <article class="kpi-card">
        <div class="kpi-top"><span class="kpi-label">负面占比</span>${icon("trend-down")}</div>
        <div class="kpi-value-row">${
          isNum(overview.negative)
            ? `<span class="kpi-value" data-count="${overview.negative}" data-format="percent">0</span>`
            : `<span class="kpi-value">—</span>`
        }<span class="kpi-unit">%</span></div>
        <div class="kpi-foot">
          <span style="color:var(--muted-2);font-size:9.5px">基于热榜标题的情绪估计</span>
        </div>
      </article>
      <article class="kpi-card">
        <div class="kpi-top"><span class="kpi-label">活跃议题</span>${icon("flame")}</div>
        <div class="kpi-value-row">${
          isNum(activeCount)
            ? `<span class="kpi-value" data-count="${activeCount}" data-format="int">0</span>`
            : `<span class="kpi-value">—</span>`
        }<span class="kpi-unit">个</span></div>
        <div class="kpi-foot">
          <span style="color:var(--muted-2);font-size:9.5px">当前监测中的话题</span>
          ${isNum(overview.active) ? `<span style="margin-left:auto;color:var(--muted-2);font-size:9.5px;white-space:nowrap">过滤前 ${fmtNum(overview.active)}</span>` : ""}
        </div>
      </article>
      <article class="kpi-card">
        <div class="kpi-top"><span class="kpi-label">舆情健康度</span>${icon("shield")}</div>
        <div class="kpi-foot" style="margin-top:11px">
          <span class="kpi-delta">
            <span class="delta delta-good" style="font-size:11px">${esc(overview.healthLabel || "待评估")}</span>
            <span>基线建立中</span>
          </span>
          ${
            isNum(overview.health)
              ? `<div class="health-ring" style="--v:${overview.health}" role="img" aria-label="舆情健康度 ${overview.health} 分"><span>${overview.health}</span></div>`
              : ""
          }
        </div>
      </article>`
      : errorBlock("总览指标暂不可用", overviewError);

    const heroSub = overview
      ? `本次抓取 <strong>${fmtNum(scanned || 0)}</strong> 条热榜内容，覆盖 <strong>${sourceCount == null ? "—" : sourceCount}</strong> 个信源，识别 <strong>${isNum(activeCount) ? activeCount : "—"}</strong> 个活跃议题，触发 <strong>${isNum(overview.pendingAlerts) ? overview.pendingAlerts : "—"}</strong> 条风险提示。`
      : "数据服务暂不可用，以下指标与图表将显示空态。";

    const scores = sorted.map(eventScore);
    const scoreMax = scores.length ? Math.max(...scores) : 0;
    const scoreMin = scores.length ? Math.min(...scores) : 0;
    const widthFor = (event) => {
      if (scoreMax === scoreMin) return 100;
      const ratio = (eventScore(event) - scoreMin) / (scoreMax - scoreMin);
      return Math.max(10, Math.round(ratio * 88 + 12));
    };
    const hotRows = sorted.slice(0, 5).map((event, i) => {
      const tag = dominantTag(event);
      const width = widthFor(event);
      return `<div class="hot-row">
        <span class="rank ${i < 3 ? "top" : ""}">${String(i + 1).padStart(2, "0")}</span>
        <div class="hot-main">
          <a class="hot-title" href="#/events/${event.id}">${esc(event.title)}</a>
          <div class="hot-meta">
            ${event.category ? `<span>${esc(event.category)}</span>` : ""}
            ${event.risk ? `<span class="risk-badge sm ${esc(event.riskLevel || "")}"><i></i>${esc(riskLabel(event.risk))}</span>` : ""}
            ${Array.isArray(event.sources) && event.sources[0] ? `<span class="dot-sep"></span><span>${esc(event.sources[0])}</span>` : ""}
            ${event.time ? `<span class="dot-sep"></span><span>${esc(event.time)}</span>` : ""}
          </div>
        </div>
        <div class="hot-heat"><b>${heatText(event)}</b><span class="heat-track"><i style="width:${width}%"></i></span></div>
        ${tag ? `<span class="tag ${tag.cls}">${tag.label}</span>` : `<span class="tag tag-neutral">情感待估计</span>`}
      </div>`;
    }).join("");

    const sourceRows = sources.map((s) => `
      <div class="source-row">
        <span class="source-name"><i style="background:${sourceColor(s.tone)}"></i><span>${esc(s.name)}</span></span>
        <span class="source-bar"><i style="width:${Number(s.share) || 0}%;background:${sourceColor(s.tone)}"></i></span>
        <span class="source-count">${fmtHeat(s.count)}</span>
      </div>`).join("");

    const keywordHtml = keywords.slice(0, 14).map((k) => `
      <button type="button" data-keyword="${esc(k.word)}" style="--w:${Number(k.weight) || 20}">${esc(k.word)}</button>`).join("");

    const trendPeak = trend ? (isNum(trend.peak) ? trend.peak : Math.max(...trend.total)) : null;
    const peakIndex = trend
      ? isNum(trend.peakIndex) && trend.labels[trend.peakIndex] != null
        ? trend.peakIndex
        : trend.total.indexOf(Math.max(...trend.total))
      : 0;
    const trendSum = trend ? (isNum(trend.sum) ? trend.sum : trend.total.reduce((a, b) => a + b, 0)) : null;

    const trendBody = trend
      ? `
      <div class="trend-meta">
        <span>峰值 <b id="trend-peak">${Math.round(trendPeak)} 条</b> · <span id="trend-peak-time">${esc(trend.labels[peakIndex] || "—")}</span></span>
        <span>累计 <b id="trend-sum">${Math.round(trendSum)} 条</b></span>
        <span class="peak-note"><i></i>仅展示监测声量</span>
      </div>
      <div id="trend-chart" class="trend-chart"></div>
      <div class="chart-legend">
        <span><i style="background:#1f6f6b"></i>监测声量</span>
        <span style="margin-left:auto">单位：条</span>
      </div>`
      : emptyBlock("暂无趋势数据", overviewError ? overviewError.message : "后端尚未返回该时间范围的趋势数据");

    const aiCard =
      primary && primary.ai
        ? `<aside class="ai-card" aria-label="AI 态势研判">
            <div class="ai-card-head">${icon("sparkles")}AI 态势研判<span class="ai-confidence">${isNum(primary.ai.confidence) ? `置信度 ${primary.ai.confidence}%` : "置信度待评估"}${primary.ai.source === "rules" ? " · 规则版" : ""}</span></div>
            <div class="ai-risk-row">${primary.risk ? `<span class="ai-risk ${esc(primary.riskLevel || "")}">${esc(riskLabel(primary.risk))}</span>` : ""}<span>${esc(primary.category || "")}</span></div>
            <h3>${esc(primary.ai.headline || "暂无研判标题")}</h3>
            <p class="ai-card-copy">${esc(primary.ai.summary || "")}</p>
            <div class="ai-metrics">
              <div class="ai-metric"><span>负面占比</span><b>${validSentiment(primary.sentiment) ? `${primary.sentiment.negative}%` : "—"}</b></div>
              <div class="ai-metric"><span>建议窗口</span><b>${esc(primary.ai.responseWindow || "—")}</b></div>
            </div>
            <a class="ai-link" href="#/events/${primary.id}">查看事件详情${icon("arrow-right")}</a>
            <p class="ai-footnote">研判内容由后端生成 · 需人工复核</p>
          </aside>`
        : `<aside class="ai-card" aria-label="AI 研判待接入">
            <div class="ai-card-head">${icon("sparkles")}AI 态势研判<span class="ai-confidence">待接入</span></div>
            ${emptyBlock("AI 研判待接入", "接入模型后展示研判结论、风险提示与建议动作。", "sparkles")}
          </aside>`;

    const hotBody = sorted.length
      ? `<div class="hot-list">${hotRows}</div>`
      : emptyBlock("暂无事件数据", eventsError ? eventsError.message : "后端尚未返回事件列表");

    const sentimentCard = hasSentiment
      ? `<section class="card sentiment-card">
          <div class="card-head" style="margin-bottom:2px">
            <div>
              <div class="eyebrow">Emotion Structure</div>
              <h2>情感分布</h2>
            </div>
            <span class="head-note">基于热榜标题的情绪估计</span>
          </div>
          <div class="sentiment-main">
            <div id="dash-donut" class="donut-wrap"></div>
            <div class="sentiment-legend">
              ${sentimentSegments({ positive: overview.positive, neutral: overview.neutral, negative: overview.negative })
                .map((s) => `<div class="sentiment-legend-row"><i style="background:${s.color}"></i><span>${s.label}</span><b>${s.value}%</b></div>`)
                .join("")}
            </div>
          </div>
          <p class="sentiment-note">情感比例由后端基于热榜标题估计，仅反映标题层面的倾向，未经评论样本复核。</p>
        </section>`
      : `<section class="card sentiment-card">
          <div class="card-head">
            <div>
              <div class="eyebrow">Emotion Structure</div>
              <h2>情感分布</h2>
            </div>
            <span class="head-note">暂无数据</span>
          </div>
          ${emptyBlock("暂无情感数据", "后端未返回基于标题的情感估计")}
        </section>`;

    const sourcesCard = sources.length
      ? `<div class="source-list">${sourceRows}</div>`
      : emptyBlock("暂无信源数据", "后端尚未返回信源列表");

    const keywordsCard = keywords.length
      ? `<div class="keyword-cloud">${keywordHtml}</div>
        <div class="keyword-insight">
          <span>数据说明</span>
          <p>关键词由后端从热榜标题中抽取，字号代表相对权重，不代表整体讨论热度。</p>
        </div>
        <div class="keyword-foot"><span>字号代表相对权重</span><span>点击关键词筛选事件 →</span></div>`
      : emptyBlock("暂无关键词数据", keywordsError ? keywordsError.message : "后端尚未返回关键词列表");

    const html = `
      <section class="hero">
        <div class="hero-main">
          <div class="hero-kicker"><span class="pulse-dot"></span> SITUATION OVERVIEW · 公开热榜监测</div>
          <h1>今日舆情态势</h1>
          <p class="hero-sub">${heroSub}</p>
          <div class="hero-actions">
            <button class="btn btn-primary" type="button" data-action="generate-brief">${icon("sparkles")}生成今日简报</button>
            <a class="btn btn-ghost" href="#/alerts">${icon("bell")}查看预警<span class="tag tag-negative" style="margin-left:2px">${isNum(overview && overview.pendingAlerts) ? overview.pendingAlerts : "—"}</span></a>
          </div>
        </div>
        <aside class="hero-aside" aria-label="今日概况">
          <div class="hero-date">
            <span class="date-num">${date.day}</span>
            <span class="date-meta">${date.month} 月 · ${date.weekday}<br>${date.year}</span>
          </div>
          <div class="hero-rule"></div>
          <div class="hero-ai"><span class="pulse-dot"></span> 热榜同步于 <b>${esc(formatSyncTime(state.hotNewsUpdatedAt))}</b></div>
          <div class="hero-keywords">
            ${(keywords.length ? keywords.slice(0, 3) : []).map((k) => `<button type="button" data-keyword="${esc(k.word)}"># ${esc(k.word)}</button>`).join("")}
          </div>
        </aside>
      </section>

      ${aiProgressHTML()}

      <section class="kpi-grid" aria-label="核心指标">${kpis}</section>

      ${realCasesHTML()}

      <div class="dash-grid">
        <section class="card trend-card">
          <div class="card-head">
            <div>
              <div class="eyebrow">Monitored Volume</div>
              <h2>监测声量走势</h2>
            </div>
            ${
              trend
                ? `<div class="segmented" role="group" aria-label="时间范围">
                    <button type="button" data-range="24h" class="${state.range === "24h" ? "active" : ""}">今日</button>
                    <button type="button" data-range="7d" class="${state.range === "7d" ? "active" : ""}">近 7 日</button>
                    <button type="button" data-range="30d" class="${state.range === "30d" ? "active" : ""}">近 30 日</button>
                  </div>`
                : ""
            }
          </div>
          ${trendBody}
        </section>

        ${aiCard}
      </div>

      <div class="dash-grid">
        <section class="card hot-card">
          <div class="card-head">
            <div>
              <div class="eyebrow">Hot Events</div>
              <h2>热点事件</h2>
            </div>
            <a class="card-link" href="#/events">全部事件${icon("arrow-right")}</a>
          </div>
          ${hotBody}
        </section>

        ${sentimentCard}
      </div>

      <div class="dash-grid dash-bottom">
        <section class="card keywords-card">
          <div class="card-head">
            <div>
              <div class="eyebrow">Keywords</div>
              <h2>高频关键词</h2>
            </div>
            <span class="head-note">后端抽取 · 近 ${state.range === "24h" ? "24 小时" : state.range === "7d" ? "7 日" : "30 日"}</span>
          </div>
          ${keywordsCard}
        </section>

        <section class="card sources-card">
          <div class="card-head">
            <div>
              <div class="eyebrow">Sources</div>
              <h2>信源分布</h2>
            </div>
            <span class="head-note">${sources.length ? `${sources.length} 个信源` : "暂无"}</span>
          </div>
          ${sourcesCard}
        </section>
      </div>`;

    return {
      title: "态势总览 · 观澜 GUANLAN",
      html,
      mount() {
        if (trend) {
          Charts.lineChart($("#trend-chart"), trend, {
            height: 306,
            totalName: "监测声量",
            unit: "条",
            ariaLabel: "监测声量走势图",
          });
        }
        if (hasSentiment) {
          Charts.donut($("#dash-donut"), sentimentSegments({ positive: overview.positive, neutral: overview.neutral, negative: overview.negative }), {
            centerValue: `${overview.negative}%`,
            centerLabel: "负面占比",
            ariaLabel: "正面、中性、负面情感占比",
          });
        }
        animateCounts();

        $$("[data-range]", view).forEach((btn) => {
          btn.addEventListener("click", async () => {
            const range = btn.dataset.range;
            if (range === state.range) return;
            const previous = state.range;
            state.range = range;
            $$("[data-range]", view).forEach((b) => b.classList.toggle("active", b === btn));
            try {
              const data = await API.overview(range);
              const nextTrend = data && data.trend && Array.isArray(data.trend.labels) ? data.trend : null;
              const chart = $("#trend-chart");
              if (!nextTrend) {
                if (chart) chart.innerHTML = emptyBlock("数据积累中", "该时间范围尚未积累足够数据，稍后再试。");
                const peakEl = $("#trend-peak");
                const sumEl = $("#trend-sum");
                if (peakEl) peakEl.textContent = "—";
                if (sumEl) sumEl.textContent = "—";
                return;
              }
              if (!chart) return;
              Charts.lineChart(chart, nextTrend, {
                height: 306,
                totalName: "监测声量",
                unit: "条",
                ariaLabel: "监测声量走势图",
              });
              const peakIndexNext = isNum(nextTrend.peakIndex) && nextTrend.labels[nextTrend.peakIndex] != null
                ? nextTrend.peakIndex
                : nextTrend.total.indexOf(Math.max(...nextTrend.total));
              const peak = isNum(nextTrend.peak) ? nextTrend.peak : Math.max(...nextTrend.total);
              const sum = isNum(nextTrend.sum) ? nextTrend.sum : nextTrend.total.reduce((a, b) => a + b, 0);
              if ($("#trend-peak")) $("#trend-peak").textContent = `${Math.round(peak)} 条`;
              if ($("#trend-peak-time")) $("#trend-peak-time").textContent = nextTrend.labels[peakIndexNext] || "—";
              if ($("#trend-sum")) $("#trend-sum").textContent = `${Math.round(sum)} 条`;
            } catch (error) {
              state.range = previous;
              $$("[data-range]", view).forEach((b) => b.classList.toggle("active", b.dataset.range === previous));
              toast(error.message || "趋势数据加载失败", { type: "error", title: "加载失败" });
            }
          });
        });

        $$("[data-keyword]", view).forEach((btn) => {
          btn.addEventListener("click", () => {
            state.eventQuery = btn.dataset.keyword;
            state.eventCategory = "全部";
            location.hash = "#/events";
          });
        });

        const briefBtn = $('[data-action="generate-brief"]', view);
        if (briefBtn) {
          briefBtn.addEventListener("click", () => {
            state.autoOpenGenerate = true;
            location.hash = "#/reports";
          });
        }
        state.autoOpenGenerate = false;
        initAiProgress(view);
      },
    };
  }

  function sourceColor(tone) {
    return {
      weibo: "#b4492f",
      douyin: "#28303a",
      baidu: "#2f6fb2",
      zhihu: "#3e6595",
      cctv: "#a33228",
      bili: "#2c7777",
    }[tone] || "#8c8577";
  }

  /* ---------------------------------------------------------
     Events list
     --------------------------------------------------------- */

  const EVENT_CATEGORIES = ["全部", "科技", "娱乐", "社会", "财经", "体育", "教育", "健康", "国际"];

  async function eventsPage() {
    const [events, hotNews] = await Promise.all([
      API.events(),
      API.hotNewsStatus().catch(() => null),
    ]);
    applyHotNewsStatus(hotNews);
    state.eventsCache = Array.isArray(events) ? events : [];
    setEventCount(state.eventsCache.length);
    if (!state.eventQuery) state.eventQuery = "";
    const highRisk = state.eventsCache.filter((e) => e.risk === "高").length;

    const html = `
      <section class="page-head">
        <div>
          <div class="eyebrow">Event Observatory</div>
          <h1>热点事件</h1>
          <p>事件来自公开热榜 API，按上游分类聚合；默认展示当前快照各平台前 10 的热点事件，搜索时可检索全量历史事件库。情感为基于标题的估计，评论与立场分析在评论样本导入后开放。</p>
        </div>
        <div class="page-head-actions">
          <span class="risk-summary" title="当前监测到的高风险事件">${icon("alert")}高风险 <b>${highRisk}</b></span>
          <button class="btn btn-ghost" type="button" data-action="refresh-events">${icon("refresh")}刷新</button>
          <button class="btn btn-primary" type="button" data-action="generate-brief">${icon("sparkles")}生成简报</button>
        </div>
      </section>

      ${aiProgressHTML()}

      <div class="events-toolbar">
        <div class="filter-chips" role="group" aria-label="事件分类">
          ${EVENT_CATEGORIES.map((c) => `<button class="filter-chip ${state.eventCategory === c ? "active" : ""}" type="button" data-cat="${c}">${c}</button>`).join("")}
        </div>
        <div class="events-tools">
          <span class="select-wrap">
            <select id="event-sort" aria-label="排序方式">
              <option value="heat" ${state.eventSort === "heat" ? "selected" : ""}>按排名</option>
              <option value="latest" ${state.eventSort === "latest" ? "selected" : ""}>按最新</option>
              <option value="risk" ${state.eventSort === "risk" ? "selected" : ""}>按风险</option>
            </select>
            ${icon("chevron-down")}
          </span>
          <label class="inline-search">
            ${icon("search")}
            <input type="search" id="event-search" placeholder="筛选事件…" value="${esc(state.eventQuery)}" aria-label="筛选事件">
          </label>
        </div>
      </div>

      <div id="events-content"></div>`;

    return {
      title: "热点事件 · 观澜 GUANLAN",
      html,
      mount() {
        const content = $("#events-content");
        let timer = null;

        const paint = () => {
          const searching = Boolean(state.eventQuery);
          if (searching && !searchPoolReady()) {
            const rough = filterEvents(state.eventsCache);
            if (!rough.length) {
              content.innerHTML = `<div class="result-line"><span>正在全量事件库中搜索“${esc(state.eventQuery)}”…</span></div>
                ${emptyBlock("正在检索历史事件", "正在加载全量事件库，请稍候…", "search")}`;
              loadSearchPool();
              return;
            }
            content.innerHTML = eventResultsHTML(rough, state.eventsCache.length);
            loadSearchPool();
            return;
          }
          const pool = searching && Array.isArray(state.searchPool) ? state.searchPool : state.eventsCache;
          content.innerHTML = eventResultsHTML(filterEvents(pool), pool.length);
        };

        const loadSearchPool = () => {
          if (searchPoolReady()) return;
          ensureSearchPool().then(() => {
            if (content.isConnected) paint();
          });
        };

        paint();

        $$("[data-cat]", view).forEach((btn) => {
          btn.addEventListener("click", () => {
            state.eventCategory = btn.dataset.cat;
            $$("[data-cat]", view).forEach((b) => b.classList.toggle("active", b === btn));
            paint();
          });
        });

        const sort = $("#event-sort");
        sort.addEventListener("change", () => {
          state.eventSort = sort.value;
          paint();
        });

        const search = $("#event-search");
        search.addEventListener("input", () => {
          clearTimeout(timer);
          timer = setTimeout(() => {
            state.eventQuery = search.value.trim();
            paint();
          }, 140);
        });

        const briefBtn = $('[data-action="generate-brief"]', view);
        briefBtn.addEventListener("click", () => {
          state.autoOpenGenerate = true;
          location.hash = "#/reports";
        });

        const refreshBtn = $('[data-action="refresh-events"]', view);
        refreshBtn.addEventListener("click", async () => {
          refreshBtn.disabled = true;
          refreshBtn.innerHTML = `${icon("refresh")}刷新中…`;
          try {
            await API.refreshHotNews();
            let latestStatus = null;
            for (let i = 0; i < 30; i++) {
              await new Promise((resolve) => setTimeout(resolve, 2000));
              const st = await API.hotNewsStatus();
              latestStatus = st;
              if (!st.refreshing) break;
            }
            applyHotNewsStatus(latestStatus);
            const next = await API.events();
            state.eventsCache = Array.isArray(next) ? next : [];
            state.searchPool = null;
            searchPoolPromise = null;
            searchPoolFailed = false;
            setEventCount(state.eventsCache.length);
            paint();
            toast(`已刷新，共 ${state.eventsCache.length} 个事件`, { title: "同步完成" });
          } catch (error) {
            if (error.status === 409) toast("已有刷新任务进行中，请稍候");
            else if (error.status === 429) toast(`刷新过于频繁，请 ${error.data?.retryAfter || 60} 秒后重试`);
            else toast(error.message || "事件列表刷新失败", { type: "error", title: "刷新失败" });
          } finally {
            refreshBtn.disabled = false;
            refreshBtn.innerHTML = `${icon("refresh")}刷新`;
          }
        });
        initAiProgress(view);
      },
    };
  }

  function filterEvents(events) {
    let list = events.slice();
    if (state.eventCategory !== "全部") {
      list = list.filter((e) => e.category === state.eventCategory);
    }
    if (state.eventQuery) {
      const q = state.eventQuery.toLowerCase();
      list = list.filter((e) =>
        [e.title, e.summary, e.category, ...(e.keywords || [])].join(" ").toLowerCase().includes(q)
      );
    }
    if (state.eventSort === "risk") {
      const weight = { 高: 3, 中: 2, 低: 1 };
      list.sort((a, b) => (weight[b.risk] || 0) - (weight[a.risk] || 0) || eventScore(b) - eventScore(a));
    } else if (state.eventSort === "heat") {
      list.sort((a, b) => eventScore(b) - eventScore(a));
    } else {
      list.sort((a, b) => relativeMinutes(a.time) - relativeMinutes(b.time));
    }
    return list;
  }

  function relativeMinutes(text) {
    const value = parseFloat(text);
    if (Number.isNaN(value)) return 9999;
    if (text.includes("分钟")) return value;
    if (text.includes("小时")) return value * 60;
    if (text.includes("天")) return value * 1440;
    return 9999;
  }

  function eventResultsHTML(list, total) {
    const sortLabel = { heat: "按排名", latest: "按最新", risk: "按风险" }[state.eventSort];
    const syncText = formatSyncTime(state.hotNewsUpdatedAt);
    const line = `<div class="result-line">
      <span>共 <b>${list.length}</b> 个事件${state.eventQuery ? " · 检索全量事件库" : " · 当前快照各平台前 10"}${state.eventCategory !== "全部" ? ` · ${state.eventCategory}` : ""}${state.eventQuery ? ` · 搜索“${esc(state.eventQuery)}”` : ""}</span>
      <span>${sortLabel} · 数据更新于 ${esc(syncText)}${syncText === "—" ? "" : " · 每小时整点同步"}</span>
    </div>`;
    if (!list.length) {
      if (!total) {
        return `${line}<div class="empty-state">
          ${icon("alert")}
          <strong>暂无事件数据</strong>
          <p>后端尚未返回事件列表，请确认公开热榜接口是否可用。</p>
        </div>`;
      }
      return `${line}<div class="empty-state">
        ${icon("search")}
        <strong>没有找到匹配的事件</strong>
        <p>试试更换分类，或搜索标题中的关键词。</p>
        <button class="btn btn-ghost btn-sm" type="button" data-action="clear-event-filter">清除筛选</button>
      </div>`;
    }
    const featured = list.length >= 5 && state.eventSort === "heat";
    const cards = list.map((e, i) => eventCardHTML(e, featured && i === 0)).join("");
    return `${line}<div class="event-grid">${cards}</div>`;
  }

  function eventCardHTML(event, featured) {
    const quick = [];
    const rankValue = isNum(event.topRank) ? event.topRank : event.rank;
    if (isNum(rankValue)) quick.push(`<span>排名 <b>#${rankValue}</b></span>`);
    if (event.metrics && isNum(event.metrics.platforms)) quick.push(`<span>平台 <b>${event.metrics.platforms}</b></span>`);
    const sources = Array.isArray(event.sources) ? event.sources.filter(Boolean) : [];
    return `<article class="event-card ${featured ? "featured" : ""} ${event.riskLevel ? `risk-${esc(event.riskLevel)}` : ""}">
      <a class="event-card-link" href="#/events/${event.id}">
        <div class="event-top">
          ${event.category ? `<span class="pill pill-cat">${esc(event.category)}</span>` : ""}
          ${event.risk ? `<span class="risk-badge ${esc(event.riskLevel || "")}"><i></i>${esc(riskLabel(event.risk))}</span>` : ""}
        </div>
        <h3>${esc(event.title)}</h3>
        ${event.summary ? `<p class="event-card-summary">${esc(event.summary)}</p>` : ""}
        ${
          event.ai && event.ai.headline
            ? featured
              ? `<div class="featured-insight"><b>AI 研判</b>${aiRuleTag(event.ai)} · ${esc(event.ai.headline)}</div>`
              : `<p class="event-ai-line">${icon("sparkles")}<span>${esc(event.ai.headline)}${aiRuleTag(event.ai)}</span></p>`
            : ""
        }
        ${quick.length ? `<div class="event-quick">${quick.join("")}</div>` : ""}
        ${
          validSentiment(event.sentiment)
            ? `<div class="event-sentiment">
                ${sentimentBar(event.sentiment)}
                ${sentimentLabels(event.sentiment)}
              </div>`
            : ""
        }
        <div class="event-foot">
          <span class="heat">${heatLabel(event)}</span>
          ${sources.length ? `<span>·</span><span class="sources">${sources.map(esc).join(" / ")}</span>` : ""}
          <span class="event-arrow">${icon("arrow-up-right")}</span>
        </div>
      </a>
    </article>`;
  }

  document.addEventListener("click", (e) => {
    const clear = e.target.closest('[data-action="clear-event-filter"]');
    if (clear) {
      state.eventQuery = "";
      state.eventCategory = "全部";
      const input = $("#event-search");
      if (input) input.value = "";
      $$("[data-cat]", view).forEach((b) => b.classList.toggle("active", b.dataset.cat === "全部"));
      const content = $("#events-content");
      if (content) content.innerHTML = eventResultsHTML(filterEvents(state.eventsCache), state.eventsCache.length);
    }
  });

  /* ---------------------------------------------------------
     Event detail
     --------------------------------------------------------- */

  async function eventDetailPage(id) {
    const event = await API.event(id);
    const allRaw = await API.events().catch(() => []);
    const all = Array.isArray(allRaw) ? allRaw : [];
    state.eventsCache = all;
    setEventCount(all.length);
    state.commentTab = "all";

    const comments = Array.isArray(event.comments) ? event.comments : [];
    const trend = event.trend && Array.isArray(event.trend.labels) && Array.isArray(event.trend.total) ? event.trend : null;
    const timeline = Array.isArray(event.timeline) ? event.timeline : [];
    const keywords = Array.isArray(event.keywords) ? event.keywords : [];
    const sources = Array.isArray(event.sources) ? event.sources.filter(Boolean) : [];
    const related = (Array.isArray(event.related) ? event.related : [])
      .map((rid) => all.find((e) => e.id === rid))
      .filter(Boolean)
      .slice(0, 2);
    const hasSentiment = validSentiment(event.sentiment);
    const stance = event.stance;
    const hasStance = Boolean(stance && isNum(stance.support) && isNum(stance.neutral) && isNum(stance.question));
    const watched = state.watch.includes(event.id);
    const analysis = analysisFor(event.id);
    const persistedInsight = event.commentInsight && typeof event.commentInsight === "object" ? event.commentInsight : null;
    const localSummary = analysis && typeof analysis.insightSummary === "string" ? analysis.insightSummary.trim() : "";
    const localKeywords = stringList(analysis && analysis.insightKeywords);
    const localFindings = stringList(analysis && analysis.insightKeyFindings);
    const persistedSummary = persistedInsight && typeof persistedInsight.summary === "string" ? persistedInsight.summary.trim() : "";
    const persistedKeywords = stringList(persistedInsight && persistedInsight.keywords);
    const persistedFindings = stringList(persistedInsight && persistedInsight.keyFindings);
    // 详情页洞察优先使用服务端持久化的 event.commentInsight；localStorage 旧记录只作兜底。
    const insight = persistedInsight
      ? {
          persisted: true,
          summary: persistedSummary || localSummary,
          keywords: persistedKeywords.length ? persistedKeywords : localKeywords,
          keyFindings: persistedFindings.length ? persistedFindings : localFindings,
          source: persistedInsight.source || (analysis && analysis.source) || "",
          model: typeof persistedInsight.model === "string" ? persistedInsight.model : "",
          sampleCount: isNum(persistedInsight.sampleCount) ? persistedInsight.sampleCount : analysis && isNum(analysis.sampleCount) ? analysis.sampleCount : null,
          generatedAt: persistedInsight.generatedAt || (analysis && analysis.completedAt) || "",
        }
      : analysis
        ? {
            persisted: false,
            summary: localSummary,
            keywords: localKeywords,
            keyFindings: localFindings,
            source: analysis.source || "",
            model: typeof analysis.insightModel === "string" ? analysis.insightModel : "",
            sampleCount: isNum(analysis.sampleCount) ? analysis.sampleCount : null,
            generatedAt: analysis.completedAt || "",
          }
        : null;
    const serverCorpus = event.corpus && isNum(event.corpus.count) ? event.corpus.count : 0;
    const serverComments = Array.isArray(event.comments) ? event.comments.length : 0;
    const unlocked = Boolean(analysis) || Boolean(persistedInsight) || serverCorpus > 0 || serverComments > 0;
    const ai = event.ai || null;
    const aiInsights = ai && Array.isArray(ai.insights) ? ai.insights : [];
    const aiSuggestions = ai && Array.isArray(ai.suggestions) ? ai.suggestions : [];
    const displayComments = comments;
    const sourceUrl = typeof event.url === "string" && /^https?:\/\//i.test(event.url) ? event.url : "";

    const peak = trend ? (isNum(trend.peak) ? trend.peak : Math.max(...trend.total)) : null;
    const peakIndex = trend
      ? isNum(trend.peakIndex) && trend.labels[trend.peakIndex] != null
        ? trend.peakIndex
        : trend.total.indexOf(Math.max(...trend.total))
      : 0;
    const sum = trend ? (isNum(trend.sum) ? trend.sum : trend.total.reduce((a, b) => a + b, 0)) : null;

    const metaItems = [];
    if (event.firstSeen) metaItems.push(`<span>${icon("clock")}首发 ${esc(event.firstSeen)}</span>`);
    if (isNum(event.heat)) metaItems.push(`<span>${icon("flame")}监测声量 ${fmtHeat(event.heat)}</span>`);
    else if (isNum(event.rank)) metaItems.push(`<span>${icon("flame")}热榜排名 #${event.rank}</span>`);
    if (sources.length) metaItems.push(`<span>${icon("globe")}覆盖 ${sources.length} 个平台</span>`);
    if (event.category) metaItems.push(`<span>${icon("target")}${esc(event.category)}议题</span>`);

    const sampleCount = analysis && isNum(analysis.sampleCount) ? analysis.sampleCount : serverCorpus || (insight && isNum(insight.sampleCount) ? insight.sampleCount : 0);
    const sampleNote = sampleCount ? `${fmtNum(sampleCount)} 条样本` : "样本量：暂无";

    const trendBody = trend
      ? `<div class="trend-meta">
          <span>峰值 <b id="detail-peak">${Math.round(peak)} 次</b> · <span id="detail-peak-time">${esc(trend.labels[peakIndex] || "—")}</span></span>
          <span>累计 <b id="detail-sum">${Math.round(sum)} 次</b></span>
          <span class="peak-note"><i></i>仅统计在榜次数</span>
        </div>
        <div id="detail-trend"></div>
        <div class="chart-legend">
          <span><i style="background:#1f6f6b"></i>在榜次数</span>
          <span style="margin-left:auto">单位：次</span>
        </div>`
      : emptyBlock("暂无趋势数据", "后端尚未返回该事件的趋势数据。");

    const sentimentCol = hasSentiment
      ? `<div class="structure-donut">
          <div id="detail-donut"></div>
          <div class="structure-legend">
            ${sentimentSegments(event.sentiment).map((s) => `<span><i style="background:${s.color}"></i>${s.label}<b>${s.value}%</b></span>`).join("")}
          </div>
        </div>
        <p class="stance-note">基于热榜标题的情绪估计，未经评论样本复核。</p>`
      : `<p class="stance-note">暂无情感数据（需后端提供基于标题的情感估计）。</p>`;

    const stanceCol = hasStance
      ? `<div class="stance-list">
          ${stanceRow("支持", stance.support, "#2f7d5d", "认可议题方向")}
          ${stanceRow("中立", stance.neutral, "#b9b0a0", "等待更多事实")}
          ${stanceRow("质疑", stance.question, "#b4452f", "担忧执行方式")}
        </div>
        <p class="stance-note">立场识别基于评论文本与互动结构，可能与真实民意存在偏差。</p>`
      : `<p class="stance-note">暂无立场数据（需评论样本分析）。</p>`;

    const keywordCol = keywords.length
      ? `<div class="structure-keywords">
          ${keywords.map((k) => `<button type="button" data-keyword="${esc(k)}">${esc(k)}</button>`).join("")}
        </div>
        <p class="stance-note">关键词由后端从热榜标题中抽取，不代表整体讨论热度。</p>`
      : `<p class="stance-note">暂无关键词数据。</p>`;

    const opinionSummary =
      aiInsights.length > 0
        ? `<div class="opinion-summary">${icon("sparkles")}<span><b>AI 观点摘要：</b>${esc(aiInsights[0])}</span></div>`
        : "";
    const commentList = displayComments.length
      ? commentListHTML(displayComments, "all")
      : emptyBlock("暂无评论样本", "评论样本导入与立场分析将在后续阶段开放。");

    const timelineBody = timeline.length
      ? `<ol class="timeline">
          ${timeline.map((t) => `<li class="timeline-item ${t.label === "峰值" ? "peak" : ""}">
            <span class="timeline-dot"></span>
            <time class="timeline-time">${relativeDay(t.day)} ${esc(t.time || "")}</time>
            <span class="timeline-label">${esc(t.label || "")}</span>
            <p class="timeline-desc">${esc(t.desc || "")}</p>
          </li>`).join("")}
        </ol>`
      : emptyBlock("暂无演化数据", "后端尚未返回事件时间线。");

    const aiAside = ai
      ? `<div class="ai-card" aria-label="AI 态势研判">
          <div class="ai-card-head">${icon("sparkles")}AI 态势研判<span class="ai-confidence">${isNum(ai.confidence) ? `置信度 ${ai.confidence}%` : "置信度待评估"}${ai.source === "rules" ? " · 规则版" : ""}</span></div>
          <div class="ai-risk-row">${event.risk ? `<span class="ai-risk ${esc(event.riskLevel || "")}">${esc(riskLabel(event.risk))}</span>` : ""}<span>${ai.responseWindow ? `建议 ${esc(ai.responseWindow)} 内处置` : "响应窗口待评估"}</span></div>
          <h3>${esc(ai.headline || "暂无研判标题")}</h3>
          <p class="ai-card-copy">${esc(ai.summary || "")}</p>
          ${aiSuggestions.length ? `<div class="ai-suggestions">
            <span class="ai-suggest-title">建议动作</span>
            ${aiSuggestions.map((s, i) => `<div class="ai-suggest"><span class="num">${String(i + 1).padStart(2, "0")}</span><p>${esc(s)}</p></div>`).join("")}
          </div>` : ""}
          <button class="btn btn-sm btn-accent" type="button" data-action="event-brief" style="width:100%;margin-top:14px">${icon("doc")}生成事件简报</button>
          <p class="ai-footnote">${ai.source === "rules" ? "规则模板版" : "研判内容由后端生成"} · 需人工复核</p>
        </div>`
      : `<div class="ai-card" aria-label="AI 研判待接入">
          <div class="ai-card-head">${icon("sparkles")}AI 态势研判<span class="ai-confidence">待接入</span></div>
          ${emptyBlock("AI 研判待接入", "接入模型后展示研判结论、风险提示与建议动作。", "sparkles")}
        </div>`;

    const metricItems = [];
    if (isNum(event.rank)) metricItems.push(["热榜排名", `#${event.rank}`]);
    if (event.metrics && isNum(event.metrics.platforms)) metricItems.push(["覆盖平台", event.metrics.platforms]);
    if (event.metrics && event.metrics.mood) metricItems.push(["平均情绪值（估计）", event.metrics.mood]);
    const metricsCard = metricItems.length
      ? `<section class="card metrics-card">
          <div class="eyebrow">Key Metrics</div>
          <div class="metric-grid">
            ${metricItems.map(([label, value]) => `<div class="metric-item"><span>${esc(label)}</span><b>${esc(value)}</b></div>`).join("")}
          </div>
        </section>`
      : "";

    const html = `
      <section class="detail-head">
        <a class="back-link" href="#/events">${icon("chevron-left")}返回热点事件</a>
        <div class="detail-tags">
          ${event.category ? `<span class="pill pill-cat">${esc(event.category)}</span>` : ""}
          ${event.risk ? `<span class="risk-badge ${esc(event.riskLevel || "")}"><i></i>${esc(riskLabel(event.risk))}</span>` : ""}
          <span class="verified">${icon("info")}${unlocked ? `已导入评论样本${sampleCount ? ` · ${fmtNum(sampleCount)} 条` : ""}` : "公开热榜事件 · 评论样本待导入"}</span>
        </div>
        <h1>${esc(event.title)}</h1>
        ${event.summary ? `<p class="detail-lede"><span class="detail-summary-label" title="平台热榜摘要，非全文">平台摘要</span>${esc(event.summary)}</p>` : ""}
        <div class="detail-meta">${metaItems.join("")}</div>
        <div class="detail-actions">
          <button class="btn btn-primary" type="button" data-action="event-brief">${icon("sparkles")}生成事件简报</button>
          <button class="btn btn-ghost" type="button" data-action="watch" data-id="${event.id}" aria-pressed="${watched}">${icon(watched ? "check" : "plus")}${watched ? "已加入重点监测" : "加入重点监测"}</button>
          <button class="btn btn-ghost" type="button" data-action="copy-event-link">${icon("share")}复制链接</button>
          ${sourceUrl ? `<a class="btn btn-ghost" href="${esc(sourceUrl)}" target="_blank" rel="noopener noreferrer">${icon("arrow-up-right")}查看原文</a>` : ""}
        </div>
      </section>

      <div class="detail-grid">
        <div class="detail-main">
          <section class="card detail-chart-card">
            <div class="card-head">
              <div>
                <div class="eyebrow">Appearance Count</div>
                <h2>在榜走势与关键节点</h2>
              </div>
              ${
                trend
                  ? `<div class="segmented" role="group" aria-label="时间范围">
                      <button type="button" data-detail-range="24h" class="${state.detailRange === "24h" ? "active" : ""}">今日</button>
                      <button type="button" data-detail-range="7d" class="${state.detailRange === "7d" ? "active" : ""}">近 7 日</button>
                      <button type="button" data-detail-range="30d" class="${state.detailRange === "30d" ? "active" : ""}">近 30 日</button>
                    </div>`
                  : ""
              }
            </div>
            ${trendBody}
          </section>

          ${unlocked ? "" : lockedInsightHTML(event)}
          <div id="comment-insight" class="${unlocked ? "" : "is-hidden"}">
          ${unlocked ? analysisStatusHTML(analysis || {}, insight, event.id) : ""}
          ${unlocked && insight ? commentInsightHTML(insight) : ""}
          <section class="card structure-card">
            <div class="card-head">
              <div>
                <div class="eyebrow">Discourse Structure</div>
                <h2>舆论场结构</h2>
              </div>
              <span class="head-note">${sampleNote}</span>
            </div>
            <div class="structure-grid">
              <div class="structure-col">
                <div class="structure-title">情感分布</div>
                ${sentimentCol}
              </div>
              <div class="structure-col">
                <div class="structure-title">立场光谱</div>
                ${stanceCol}
              </div>
              <div class="structure-col">
                <div class="structure-title">核心议题词</div>
                ${keywordCol}
              </div>
            </div>
          </section>

          <section class="card opinions-card">
            <div class="card-head" style="margin-bottom:0">
              <div>
                <div class="eyebrow">Representative Voices</div>
                <h2>代表性观点</h2>
              </div>
              <span class="head-note">已脱敏 · 按互动量排序</span>
            </div>
            <div class="opinion-tabs" role="tablist" aria-label="观点立场筛选">
              ${opinionTab("all", "全部", displayComments.length)}
              ${opinionTab("question", "质疑", displayComments.filter((c) => c.stance === "question").length)}
              ${opinionTab("neutral", "中立", displayComments.filter((c) => c.stance === "neutral").length)}
              ${opinionTab("support", "支持", displayComments.filter((c) => c.stance === "support").length)}
            </div>
            ${opinionSummary}
            <div class="comment-list" id="comment-list">${commentList}</div>
          </section>
          </div>

          <section class="card timeline-card">
            <div class="card-head">
              <div>
                <div class="eyebrow">Narrative Timeline</div>
                <h2>议题演化</h2>
              </div>
              <span class="head-note">从首发到回落</span>
            </div>
            ${timelineBody}
          </section>
        </div>

        <aside class="detail-aside">
          ${aiAside}
          ${metricsCard}
          <section class="card related-card">
            <div class="eyebrow">Related Events</div>
            <div class="related-list">
              ${related.length ? related.map((r, i) => `<a class="related-item" href="#/events/${r.id}">
                <span class="related-rank">${String(i + 1).padStart(2, "0")}</span>
                <span class="related-body"><b>${esc(r.title)}</b><span>${heatText(r)} · ${esc(r.category || "未分类")}</span></span>
              </a>`).join("") : `<p style="padding:10px 0;color:var(--muted-2);font-size:9px">暂无关联事件</p>`}
            </div>
          </section>
        </aside>
      </div>`;

    return {
      title: `${event.title} · 观澜`,
      html,
      mount() {
        if (trend) renderDetailChart(trend);
        if (unlocked && hasSentiment) {
          Charts.donut($("#detail-donut"), sentimentSegments(event.sentiment), {
            size: 112,
            stroke: 11,
            centerValue: `${event.sentiment.negative}%`,
            centerLabel: "负面",
          });
        }
        animateCounts();

        $$("[data-detail-range]", view).forEach((btn) => {
          btn.addEventListener("click", async () => {
            const range = btn.dataset.detailRange;
            if (range === state.detailRange) return;
            state.detailRange = range;
            $$("[data-detail-range]", view).forEach((b) => b.classList.toggle("active", b === btn));
            try {
              const next = await API.eventTrend(event.id, range);
              if (!next || !Array.isArray(next.labels) || !Array.isArray(next.total)) {
                const chart = $("#detail-trend");
                if (chart) chart.innerHTML = emptyBlock("数据积累中", "该时间范围尚未积累足够数据，稍后再试。");
                if ($("#detail-peak")) $("#detail-peak").textContent = "—";
                if ($("#detail-sum")) $("#detail-sum").textContent = "—";
                return;
              }
              renderDetailChart(next);
              const nextPeakIndex = isNum(next.peakIndex) && next.labels[next.peakIndex] != null
                ? next.peakIndex
                : next.total.indexOf(Math.max(...next.total));
              const nextPeak = isNum(next.peak) ? next.peak : Math.max(...next.total);
              const nextSum = isNum(next.sum) ? next.sum : next.total.reduce((a, b) => a + b, 0);
              if ($("#detail-peak")) $("#detail-peak").textContent = `${Math.round(nextPeak)} 次`;
              if ($("#detail-peak-time")) $("#detail-peak-time").textContent = next.labels[nextPeakIndex] || "—";
              if ($("#detail-sum")) $("#detail-sum").textContent = `${Math.round(nextSum)} 次`;
            } catch (error) {
              toast(error.message || "趋势数据加载失败", { type: "error", title: "加载失败" });
            }
          });
        });

        if (unlocked && displayComments.length) {
          $$(".opinion-tabs button", view).forEach((btn) => {
            btn.addEventListener("click", () => {
              state.commentTab = btn.dataset.stance;
              $$(".opinion-tabs button", view).forEach((b) => {
                b.classList.toggle("active", b === btn);
                b.setAttribute("aria-selected", b === btn ? "true" : "false");
              });
              $("#comment-list").innerHTML = commentListHTML(displayComments, state.commentTab);
            });
          });
        }

        $$("[data-keyword]", view).forEach((btn) => {
          btn.addEventListener("click", () => {
            state.eventQuery = btn.dataset.keyword;
            state.eventCategory = "全部";
            location.hash = "#/events";
          });
        });

        $$('[data-action="event-brief"]', view).forEach((btn) => {
          btn.addEventListener("click", () => openEventBrief(event));
        });

        $$('[data-action="upload-comments"]', view).forEach((btn) => {
          btn.addEventListener("click", () => openUploadModal(event.id));
        });

        const watchBtn = $('[data-action="watch"]', view);
        if (watchBtn) {
          watchBtn.addEventListener("click", () => {
            const on = state.watch.includes(event.id);
            if (on) state.watch = state.watch.filter((id) => id !== event.id);
            else state.watch.push(event.id);
            writeJSON("guanlan-watch", state.watch);
            watchBtn.innerHTML = `${icon(on ? "plus" : "check")}${on ? "加入重点监测" : "已加入重点监测"}`;
            watchBtn.setAttribute("aria-pressed", String(!on));
            toast(on ? "已从重点监测中移除" : "已加入重点监测，更新将在站内角标提示", { title: on ? "已移除" : "监测已添加" });
          });
        }

        const copyBtn = $('[data-action="copy-event-link"]', view);
        if (copyBtn) {
          copyBtn.addEventListener("click", async () => {
            await copyText(location.href);
            toast("事件链接已复制到剪贴板", { title: "复制成功" });
          });
        }

        if (state.autoOpenGenerate) {
          state.autoOpenGenerate = false;
          setTimeout(() => openGenerateModal(), 450);
        }
      },
    };
  }

  function lockedInsightHTML(event) {
    return `<section class="card locked-insight" aria-label="评论洞察待解锁">
      <div class="locked-visual">
        <span class="locked-icon">${icon("lock")}</span>
        <span class="locked-orbit"></span>
      </div>
      <div class="locked-body">
        <div class="eyebrow">Comment Analysis · Locked</div>
        <h2>评论洞察尚未解锁</h2>
        <p>热榜事件已同步。情感分布、立场光谱和代表性观点依赖评论明细，请上传「${esc(event.title)}」对应的 CSV 评论文件，后端分析完成后自动解锁。</p>
        <div class="locked-steps">
          <span><b>01</b>上传 CSV</span>
          <span><b>02</b>后端分析</span>
          <span><b>03</b>解锁洞察</span>
        </div>
        <div class="locked-actions">
          <button class="btn btn-primary" type="button" data-action="upload-comments" data-id="${event.id}">${icon("upload")}上传评论 CSV</button>
          <a class="btn btn-ghost" href="#/import">${icon("info")}查看导入说明</a>
        </div>
        <p class="locked-hint">支持 UTF-8 / GBK 编码，至少包含 <code>text</code> 列；不限文件大小，大文件读取与解析可能需要等待。前端只做校验与预览，不上传其他个人信息。</p>
      </div>
    </section>`;
  }

  function analysisStatusHTML(analysis, insight, eventId) {
    const record = analysis || {};
    const source = (insight && insight.source) || record.source || "";
    const sampleCount = insight && isNum(insight.sampleCount) ? insight.sampleCount : isNum(record.sampleCount) ? record.sampleCount : null;
    const generated = insight && insight.generatedAt ? formatSyncTime(insight.generatedAt) : "";
    const completedAt = insight && insight.persisted ? (generated && generated !== "—" ? generated : record.completedAt || "") : record.completedAt || (generated && generated !== "—" ? generated : "");
    const fileName = record.fileName || (insight ? (source === "rules" ? "规则版评论洞察（服务端归档）" : "评论洞察（服务端归档）") : "评论样本");
    const targetId = record.eventId || eventId || "";
    return `<div class="analysis-unlocked-bar">
      <span class="analysis-check">${icon("check")}</span>
      <div class="analysis-file">
        <b>评论洞察已解锁</b>
        <span>${esc(fileName)} · ${isNum(sampleCount) ? `${fmtNum(sampleCount)} 条评论` : "样本量暂无"}${completedAt ? ` · 分析完成于 ${esc(completedAt)}` : ""}</span>
      </div>
      <span class="analysis-mode">评论样本分析${source === "rules" ? " · 规则版" : ""}</span>
      <button class="btn btn-sm btn-ghost" type="button" data-action="upload-comments" data-id="${esc(targetId)}">${icon("upload")}重新上传</button>
    </div>`;
  }

  function commentInsightHTML(insight) {
    if (!insight) return "";
    const summary = typeof insight.summary === "string" ? insight.summary.trim() : "";
    const keywords = Array.isArray(insight.keywords) ? insight.keywords : [];
    const findings = Array.isArray(insight.keyFindings) ? insight.keyFindings : [];
    if (!summary && !keywords.length && !findings.length) return "";
    const isRules = insight.source === "rules";
    const generated = insight.generatedAt ? formatSyncTime(insight.generatedAt) : "";
    const meta = [];
    if (!isRules && insight.source === "model") meta.push(insight.model ? `模型版 · ${insight.model}` : "模型版");
    if (insight.persisted) meta.push(generated && generated !== "—" ? `服务端归档 · ${generated}` : "服务端归档");
    else meta.push("本机缓存记录");
    return `<section class="card" style="margin-bottom:14px">
      <div class="card-head" style="margin-bottom:0">
        <div>
          <div class="eyebrow">Comment Insight</div>
          <h2>评论洞察</h2>
        </div>
        <span class="head-note">${isRules ? `<span class="tag tag-neutral">规则版</span> ` : ""}${esc(meta.join(" · "))}</span>
      </div>
      <div class="up-insight" style="margin-top:10px;background:transparent">
        <div class="up-insight-head"><span>${icon("sparkles")}${isRules ? "规则版观点摘要" : "AI 观点摘要"}</span>${insight.persisted ? "" : `<span class="tag tag-neutral">旧记录</span>`}</div>
        ${summary ? `<p>${esc(summary)}</p>` : ""}
        ${findings.length ? `<div style="margin-top:9px">
          <b style="display:block;color:var(--ink);font-size:9.5px">关键发现</b>
          <ol style="margin:4px 0 0;padding-left:18px;color:var(--muted);font-size:9.5px;line-height:1.85">${findings.map((item) => `<li>${esc(item)}</li>`).join("")}</ol>
        </div>` : ""}
        ${keywords.length ? `<div class="up-insight-keywords">${keywords.map((k) => `<span class="tag tag-neutral">#${esc(k)}</span>`).join("")}</div>` : ""}
      </div>
    </section>`;
  }

  function renderDetailChart(trend) {
    if (!trend || !Array.isArray(trend.labels) || !Array.isArray(trend.total)) return;
    const n = trend.labels.length;
    const compact = window.innerWidth < 620;
    const peakIndex = isNum(trend.peakIndex) && trend.labels[trend.peakIndex] != null
      ? trend.peakIndex
      : trend.total.indexOf(Math.max(...trend.total));
    const markers = [
      { index: Math.max(0, Math.floor(n * 0.08)), label: "首发", color: "#8c8577" },
      { index: peakIndex, label: "峰值", color: "#b4452f" },
      { index: Math.min(n - 1, Math.floor(n * 0.86)), label: "回落", color: "#1f6f6b" },
    ].filter((m) => !compact || m.label !== "回落");
    Charts.lineChart($("#detail-trend"), trend, {
      height: 300,
      totalName: "在榜次数",
      unit: "次",
      markers,
      ariaLabel: "事件在榜走势图",
    });
  }

  function stanceRow(label, value, color, note) {
    return `<div class="stance-row">
      <span class="stance-label"><span>${label} · ${note}</span><b>${value}%</b></span>
      <span class="stance-track"><i style="width:${value}%;background:${color}"></i></span>
    </div>`;
  }

  function opinionTab(key, label, count) {
    return `<button type="button" role="tab" data-stance="${key}" class="${state.commentTab === key ? "active" : ""}" aria-selected="${state.commentTab === key}">${label}<small>${count}</small></button>`;
  }

  function commentListHTML(comments, tab) {
    const list = tab === "all" ? comments : comments.filter((c) => c.stance === tab);
    if (!list.length) {
      return `<div class="empty-state" style="min-height:140px;border:0">${icon("message")}<p>该立场下暂无代表性观点</p></div>`;
    }
    return list.map((c, i) => {
      const stanceTag = c.stance === "support" ? "tag-positive" : c.stance === "question" ? "tag-negative" : "tag-neutral";
      const initial = (c.user || "?").replace(/^@/, "").slice(0, 1);
      const stanceText = STANCE_LABEL[c.stance] || "未知";
      const likeText = isNum(c.likes) ? fmtLike(c.likes) : "—";
      const scoreText = isNum(c.score) ? `${c.score > 0 ? "+" : ""}${c.score.toFixed(2)}` : "—";
      return `<article class="comment">
        <span class="comment-avatar c${(i % 4) + 1}">${esc(initial)}</span>
        <div class="comment-body">
          <div class="comment-head">
            <span class="comment-user">${esc(c.user || "匿名")}</span>
            <span class="comment-platform">${esc(c.platform || "")}</span>
            <span class="comment-time">${esc(c.time || "")}</span>
          </div>
          <p class="comment-text">${esc(c.text)}</p>
          <div class="comment-tags">
            <span class="tag ${stanceTag}">${stanceText}</span>
            ${c.labelSource === "rules" ? `<span class="tag tag-neutral">规则版</span>` : ""}
            ${c.tag ? `<span class="tag tag-neutral">#${esc(c.tag)}</span>` : ""}
            <span class="comment-like">${icon("heart")}${likeText}</span>
            <span class="comment-score">情感 ${scoreText}</span>
          </div>
        </div>
      </article>`;
    }).join("");
  }

  /* ---------------------------------------------------------
     Alerts
     --------------------------------------------------------- */

  async function alertsPage() {
    const alerts = await API.alerts();
    const list = Array.isArray(alerts) ? alerts : [];
    state.alertsCache = list.map((a) => ({ ...a, status: state.alertMap[a.id] || a.status }));
    setAlertBadges(state.alertsCache);

    const html = `
      <section class="page-head">
        <div>
          <div class="eyebrow">Early Warning</div>
          <h1>预警中心</h1>
          <p>基于热榜排名跃升、跨平台扩散与重复出现等可观测信号触发分级提示。请在建议窗口内完成研判与处置，并记录反馈。</p>
        </div>
        <div class="page-head-actions">
          <button class="btn btn-ghost" type="button" data-action="alert-rules">${icon("settings")}规则配置</button>
          <button class="btn btn-primary" type="button" data-action="generate-brief">${icon("sparkles")}生成简报</button>
        </div>
      </section>

      <div id="alert-stats" class="alert-stats"></div>

      <div class="alert-toolbar">
        <div class="filter-chips" role="group" aria-label="预警状态筛选">
          ${alertFilterBtn("all", "全部")}
          ${alertFilterBtn("pending", "待处置")}
          ${alertFilterBtn("watching", "观察中")}
          ${alertFilterBtn("closed", "已关闭")}
        </div>
        <span class="result-line" style="margin:0" id="alert-result-line"></span>
      </div>

      <div id="alert-list" class="alert-list"></div>

      <div class="alert-rule-note">${icon("info")}预警规则面向公开热榜信号（排名、跨平台扩散、重复出现）；阈值可在后端配置，前端只展示触发结果。</div>`;

    return {
      title: "预警中心 · 观澜 GUANLAN",
      html,
      mount() {
        paintAlerts();

        $$("[data-alert-filter]", view).forEach((btn) => {
          btn.addEventListener("click", () => {
            state.alertFilter = btn.dataset.alertFilter;
            $$("[data-alert-filter]", view).forEach((b) => b.classList.toggle("active", b === btn));
            paintAlerts();
          });
        });

        const list = $("#alert-list");
        list.addEventListener("click", (e) => {
          const btn = e.target.closest("[data-alert-action]");
          if (!btn) return;
          const id = btn.dataset.id;
          const action = btn.dataset.alertAction;
          const alert = state.alertsCache.find((a) => a.id === id);
          if (!alert) return;
          const next = action === "ack" ? "watching" : action === "close" ? "closed" : "pending";
          state.alertMap[id] = next;
          writeJSON("guanlan-alerts", state.alertMap);
          alert.status = next;
          paintAlerts();
          setAlertBadges(state.alertsCache);
          const text = { ack: "已转入观察，持续跟踪中", close: "预警已关闭，处置记录已归档", reopen: "预警已重新打开" }[action] || "状态已更新";
          toast(text, { title: "操作成功" });
        });

        const ruleBtn = $('[data-action="alert-rules"]', view);
        if (ruleBtn) ruleBtn.addEventListener("click", openAlertRules);
        const briefBtn = $('[data-action="generate-brief"]', view);
        if (briefBtn) {
          briefBtn.addEventListener("click", () => {
            state.autoOpenGenerate = true;
            location.hash = "#/reports";
          });
        }
      },
    };
  }

  function alertFilterBtn(key, label) {
    return `<button class="filter-chip ${state.alertFilter === key ? "active" : ""}" type="button" data-alert-filter="${key}">${label}</button>`;
  }

  function paintAlerts() {
    const alerts = state.alertsCache || [];
    const pending = alerts.filter((a) => a.status === "pending").length;
    const watching = alerts.filter((a) => a.status === "watching").length;
    const closed = alerts.filter((a) => a.status === "closed").length;
    const stats = $("#alert-stats");
    if (stats) {
      stats.innerHTML = `
        <div class="alert-stat"><span class="alert-stat-icon red">${icon("alert")}</span><div><b>${pending}</b><span>待处置 · 建议 12 小时内响应</span></div></div>
        <div class="alert-stat"><span class="alert-stat-icon gold">${icon("eye")}</span><div><b>${watching}</b><span>观察中 · 持续跟踪情绪变化</span></div></div>
        <div class="alert-stat"><span class="alert-stat-icon green">${icon("check")}</span><div><b>${closed}</b><span>已关闭 · 已完成闭环记录</span></div></div>`;
    }
    const filtered = state.alertFilter === "all" ? alerts : alerts.filter((a) => a.status === state.alertFilter);
    const line = $("#alert-result-line");
    if (line) line.innerHTML = `共 <b>${filtered.length}</b> 条 · 按触发时间排序`;
    const list = $("#alert-list");
    if (list) list.innerHTML = filtered.length ? filtered.map(alertCardHTML).join("") : `<div class="empty-state">${icon("shield")}<strong>当前没有该状态的预警</strong><p>系统仍在持续监测，新的异常会第一时间出现在这里。</p></div>`;
  }

  function alertCardHTML(alert) {
    const statusText = ALERT_STATUS[alert.status] || "未知状态";
    const metrics = Array.isArray(alert.metrics) ? alert.metrics : [];
    const actions = alert.status === "pending"
      ? `<button class="btn btn-ghost btn-sm" type="button" data-alert-action="ack" data-id="${alert.id}">${icon("eye")}转入观察</button>
         <button class="btn btn-ghost btn-sm" type="button" data-alert-action="close" data-id="${alert.id}">${icon("check")}关闭预警</button>`
      : alert.status === "watching"
        ? `<button class="btn btn-ghost btn-sm" type="button" data-alert-action="close" data-id="${alert.id}">${icon("check")}关闭预警</button>`
        : `<button class="btn btn-ghost btn-sm" type="button" data-alert-action="reopen" data-id="${alert.id}">${icon("refresh")}重新打开</button>`;
    return `<article class="alert-item ${esc(alert.level || "")} ${alert.status === "closed" ? "closed" : ""}">
      <span class="alert-stripe"></span>
      <div class="alert-content">
        <div class="alert-head">
          <span class="alert-level"><i></i>${esc(alert.levelLabel || "预警")}</span>
          ${alert.priority ? `<span class="alert-priority">${esc(alert.priority)}</span>` : ""}
          <span class="alert-status ${esc(alert.status || "")}"><i></i>${statusText}</span>
        </div>
        <h3 class="alert-title"><a href="#/events/${alert.eventId}">${esc(alert.title || "未命名预警")}</a></h3>
        ${alert.trigger ? `<p class="alert-trigger">${esc(alert.trigger)}</p>` : ""}
        <div class="alert-meta-row">
          ${metrics.map((m) => `<span class="alert-metric">${esc(m.label)} <b>${esc(m.value)}</b></span>`).join("")}
          ${alert.time ? `<span class="alert-time">${esc(alert.time)}</span>` : ""}
        </div>
        <div class="alert-actions">
          ${alert.owner ? `<span class="alert-owner"><span class="avatar">${esc(String(alert.owner).slice(0, 1))}</span>${esc(alert.owner)} · 负责人</span>` : ""}
          <a class="btn btn-sm btn-ghost" href="#/events/${alert.eventId}">${icon("external")}去处置</a>
          ${actions}
        </div>
      </div>
    </article>`;
  }

  function openAlertRules() {
    const rules = [
      ["排名跃升", "同一话题 24 小时内热榜排名上升 ≥ 10 位", true],
      ["跨平台扩散", "24 小时内出现在 ≥ 3 个平台热榜，且均进入前 20", true],
      ["首次进入前十", "话题首次进入任一平台热榜前 10 名", true],
      ["标题重复出现", "相同标题跨信源重复出现 ≥ 5 次", false],
      ["跨榜同步", "同一话题同时进入 ≥ 2 个平台热榜前 20", true],
      ["排名持续下降", "连续 3 个整点排名下降 ≥ 15 位后再次回升", false],
    ];
    openModal({
      title: "预警规则配置",
      subtitle: "规则面向公开热榜信号；实际触发由后端规则引擎执行，前端只展示结果。",
      size: "lg",
      body: `<div class="form-row" style="margin-top:0">
        ${rules.map(([name, desc, on], i) => `<label style="display:flex;align-items:flex-start;gap:10px;padding:11px 12px;border:1px solid var(--line);border-radius:9px;background:var(--card);margin-bottom:8px;cursor:pointer">
          <input type="checkbox" ${on ? "checked" : ""} style="accent-color:var(--red);margin-top:2px" data-rule="${i}">
          <span style="flex:1"><b style="display:block;font-size:10.5px;font-weight:600">${name}</b><span style="display:block;margin-top:2px;color:var(--muted-2);font-size:8.5px;line-height:1.7">${desc}</span></span>
          <span class="tag ${on ? "tag-positive" : "tag-neutral"}">${on ? "启用" : "停用"}</span>
        </label>`).join("")}
      </div>
      <div class="modal-note">${icon("info")}规则阈值可在后端配置文件中调整；前端通过 /api/alerts 获取触发结果。</div>`,
      onMount(modal, close) {
        $$("[data-rule]", modal).forEach((input) => {
          input.addEventListener("change", () => {
            const tagEl = input.closest("label").querySelector(".tag");
            tagEl.textContent = input.checked ? "启用" : "停用";
            tagEl.className = `tag ${input.checked ? "tag-positive" : "tag-neutral"}`;
          });
        });
        const footer = document.createElement("div");
        footer.className = "modal-actions";
        footer.innerHTML = `<button class="btn btn-ghost" type="button" data-close>取消</button><button class="btn btn-primary" type="button" data-save>保存规则</button>`;
        modal.querySelector(".modal-body").appendChild(footer);
        footer.querySelector("[data-close]").addEventListener("click", close);
        footer.querySelector("[data-save]").addEventListener("click", () => {
          close();
          toast("规则已在本地展示，实际生效以后端配置为准", { title: "已保存" });
        });
      },
    });
  }

  /* ---------------------------------------------------------
     Reports
     --------------------------------------------------------- */

  async function reportsPage() {
    const [reportsRes, eventsRes, overviewRes, alertsRes] = await Promise.allSettled([
      API.reports(),
      API.events(),
      API.overview(state.range),
      API.alerts(),
    ]);
    const reports = reportsRes.status === "fulfilled" && Array.isArray(reportsRes.value) ? reportsRes.value : [];
    const events = eventsRes.status === "fulfilled" && Array.isArray(eventsRes.value) ? eventsRes.value : [];
    const overview = overviewRes.status === "fulfilled" ? overviewRes.value : null;
    const alerts = alertsRes.status === "fulfilled" && Array.isArray(alertsRes.value) ? alertsRes.value : [];

    state.eventsCache = events;
    state.alertsCache = alerts;
    setEventCount(events.length);
    setAlertBadges(alerts);

    const allReports = reports;
    state.reportsCache = allReports;
    if (state.reportIndex >= allReports.length) state.reportIndex = 0;
    const selected = allReports[state.reportIndex] || null;
    const hasReport = Boolean(selected);

    const html = `
      <section class="page-head">
        <div>
          <div class="eyebrow">Situation Briefing</div>
          <h1>舆情简报</h1>
          <p>汇总公开热榜、标题情感估计与预警信号，形成可复核的简报初稿；发布前需人工核对。</p>
        </div>
        <div class="page-head-actions">
          <button class="btn btn-primary" type="button" data-action="new-report">${icon("sparkles")}生成新简报</button>
        </div>
      </section>

      <div class="reports-layout">
        <aside class="report-history" aria-label="简报历史">
          <div class="report-history-head"><strong>简报归档</strong><span>${String(allReports.length).padStart(2, "0")} ISSUES</span></div>
          <div class="report-list">
            ${allReports.length ? allReports.map((r, i) => reportHistoryItem(r, i, state.reportIndex === i)).join("") : emptyBlock("暂无简报", "后端尚未返回简报归档。")}
          </div>
          <div class="report-history-foot">
            <button class="btn btn-ghost btn-sm" type="button" data-action="new-report">${icon("plus")}新建简报</button>
          </div>
        </aside>

        <div class="report-paper-wrap">
          <div class="report-toolbar">
            <span class="report-toolbar-note">${icon("shield")}自动汇总内容 · 发布前需人工复核</span>
            <div class="report-toolbar-actions">
              <button class="btn btn-ghost btn-sm" type="button" data-report-action="copy" ${hasReport ? "" : "disabled"}>${icon("copy")}<span>复制</span></button>
              <button class="btn btn-ghost btn-sm" type="button" data-report-action="download" ${hasReport ? "" : "disabled"}>${icon("download")}<span>下载</span></button>
              <button class="btn btn-ghost btn-sm" type="button" data-report-action="print" ${hasReport ? "" : "disabled"}>${icon("print")}<span>打印</span></button>
            </div>
          </div>
          <div id="report-preview">${reportHTML(selected, events, overview, alerts)}</div>
        </div>
      </div>`;

    return {
      title: "舆情简报 · 观澜 GUANLAN",
      html,
      mount() {
        $$(".report-list-item", view).forEach((btn) => {
          btn.addEventListener("click", () => {
            state.reportIndex = Number(btn.dataset.reportIndex);
            const report = state.reportsCache[state.reportIndex];
            $$(".report-list-item", view).forEach((b) => b.classList.toggle("active", b === btn));
            const preview = $("#report-preview");
            if (preview) preview.innerHTML = reportHTML(report, events, overview, alerts);
            window.scrollTo({ top: 0, behavior: "smooth" });
          });
        });

        $$('[data-action="new-report"]', view).forEach((btn) => {
          btn.addEventListener("click", () => openGenerateModal());
        });

        $$("[data-report-action]", view).forEach((btn) => {
          btn.addEventListener("click", async () => {
            const report = state.reportsCache[state.reportIndex];
            if (!report) return;
            if (btn.dataset.reportAction === "print") {
              window.print();
            } else if (btn.dataset.reportAction === "copy") {
              await copyText(reportMarkdown(report, events, overview, alerts));
              toast("简报正文已复制为 Markdown", { title: "复制成功" });
            } else if (btn.dataset.reportAction === "download") {
              const stamp = String(report.dateShort || "").replace("/", "-");
              downloadText(`观澜舆情简报-${stamp}.md`, reportMarkdown(report, events, overview, alerts));
              toast("Markdown 文件已开始下载", { title: "下载中" });
            }
          });
        });

        if (state.autoOpenGenerate) {
          state.autoOpenGenerate = false;
          setTimeout(() => openGenerateModal(), 450);
        }
      },
    };
  }

  function reportHistoryItem(report, index, active) {
    const [m, d] = String(report.dateShort || "").split("/");
    return `<button class="report-list-item ${active ? "active" : ""}" type="button" data-report-index="${index}">
      <span class="report-date"><b>${esc(d || "—")}</b><span>${esc(m || "—")}月</span></span>
      <span class="report-info"><b>${esc(report.title || "未命名简报")}</b><span>${esc(report.period || "")} · ${esc(report.status || "")}</span></span>
    </button>`;
  }

  function reportTextHTML(text) {
    return esc(String(text == null ? "" : text)).replace(/\r?\n/g, "<br>");
  }

  function reportStringList(value) {
    return (Array.isArray(value) ? value : [])
      .map((item) => (typeof item === "string" ? item.trim() : ""))
      .filter(Boolean);
  }

  function reportSectionsHTML(report) {
    const sections = (Array.isArray(report.sections) ? report.sections : []).filter(
      (section) => section && (section.title || section.text)
    );
    if (!sections.length) return "";
    const summary = typeof report.summary === "string" ? report.summary.trim() : "";
    const summaryIsFirst = Boolean(summary && sections[0] && String(sections[0].text || "").trim() === summary);
    const headline = typeof report.headline === "string" ? report.headline.trim() : "";
    const keySignals = reportStringList(report.keySignals);
    const suggestions = reportStringList(report.suggestions);
    const dataGaps = reportStringList(report.dataGaps);
    return `${headline ? `<div class="report-highlight"><b>核心结论：</b>${reportTextHTML(headline)}</div>` : ""}
      ${summary && !summaryIsFirst ? `<div class="report-highlight"><b>摘要：</b>${reportTextHTML(summary)}</div>` : ""}
      ${sections.map((section, index) => `<section class="report-section">
        <h3><span>${String(index + 1).padStart(2, "0")}</span>${esc(section.title || "")}</h3>
        <p>${reportTextHTML(section.text)}</p>
      </section>`).join("")}
      ${keySignals.length ? `<section class="report-section">
        <h3><span>附</span>关键信号</h3>
        <ul class="report-list-numbered">${keySignals.map((item) => `<li>${reportTextHTML(item)}</li>`).join("")}</ul>
      </section>` : ""}
      ${suggestions.length ? `<section class="report-section">
        <h3><span>附</span>行动建议</h3>
        <ul class="report-list-numbered">${suggestions.map((item) => `<li>${reportTextHTML(item)}</li>`).join("")}</ul>
      </section>` : ""}
      ${dataGaps.length ? `<div class="report-highlight"><b>数据缺口：</b><ul class="report-list-numbered">${dataGaps.map((item) => `<li>${reportTextHTML(item)}</li>`).join("")}</ul></div>` : ""}`;
  }

  function reportWithSectionsHTML(report) {
    const date = dateMeta();
    const generated = report.createdAt ? formatSyncTime(report.createdAt) : "";
    const modelReport = report.source === "model";
    return `<article class="report-paper" aria-label="舆情简报预览">
      <header class="report-masthead">
        <div class="report-brand">
          <span class="brand-seal">观</span>
          <div><strong>观澜 · 舆情简报</strong><span>GUANLAN SITUATION BRIEF</span></div>
        </div>
        <div class="report-issue"><b>INTERNAL · 内部研判</b>第 ${esc(String(report.issue || "—"))} 期<br>${esc(report.date || `${date.month}月${Number(date.day)}日`)} · ${esc(report.weekday || date.weekday)}</div>
      </header>
      <div class="report-title-block">
        <h1>${esc(report.title || "今日舆情日报")}</h1>
        <p class="report-subtitle">${esc(report.period || "今日")} · 公开热榜数据${generated && generated !== "—" ? ` · 生成于 ${esc(generated)}` : ""}</p>
        <span class="report-ai-badge">${icon("shield")}${modelReport ? "AI 生成 · 需人工复核" : "自动汇总 · 需人工复核"}</span>
      </div>
      <div class="report-body">${reportSectionsHTML(report)}</div>
      <footer class="report-sign">
        <div><b>数据来源：</b>公开热榜（微博 / 抖音 / 百度热搜 / 知乎 / 央视新闻 / B 站）+ 人工导入评论样本<br><b>分析方法：</b>热榜聚合 · 排名变化 · 标题情感估计</div>
        <div style="text-align:right"><span class="sign-mark">观澜</span><br>${modelReport ? "AI 生成 · 待人工复核" : "自动汇总 · 待人工复核"}</div>
      </footer>
    </article>`;
  }

  function reportSectionsMarkdown(report) {
    const sections = (Array.isArray(report.sections) ? report.sections : []).filter(
      (section) => section && (section.title || section.text)
    );
    if (!sections.length) return "";
    const summary = typeof report.summary === "string" ? report.summary.trim() : "";
    const summaryIsFirst = Boolean(summary && sections[0] && String(sections[0].text || "").trim() === summary);
    const modelReport = report.source === "model";
    const headline = typeof report.headline === "string" ? report.headline.trim() : "";
    const keySignals = reportStringList(report.keySignals);
    const suggestions = reportStringList(report.suggestions);
    const dataGaps = reportStringList(report.dataGaps);
    const lines = [
      `# ${report.title || "观澜 · 舆情简报"}`,
      "",
      `**${report.date || ""} ${report.weekday || ""} · ${report.period || ""}**`,
      "",
      modelReport ? "> AI 生成内容，发布前需人工复核。" : "> 自动汇总内容，发布前需人工复核。",
    ];
    if (headline) lines.push("", `> **核心结论：** ${headline}`);
    if (summary && !summaryIsFirst) lines.push("", summary);
    sections.forEach((section) => {
      lines.push("", `## ${section.title || ""}`, "", String(section.text || ""));
    });
    if (keySignals.length) lines.push("", "## 关键信号", "", ...keySignals.map((item) => `- ${item}`));
    if (suggestions.length) lines.push("", "## 行动建议", "", ...suggestions.map((item) => `- ${item}`));
    if (dataGaps.length) lines.push("", "## 数据缺口", "", ...dataGaps.map((item) => `- ${item}`));
    lines.push("", "---", "", "观澜 GUANLAN · 数据来源：公开热榜 + 人工导入样本");
    return lines.join("\n");
  }

  function reportHTML(report, events, overview, alerts) {
    if (!report) return emptyBlock("暂无简报", "后端尚未返回简报归档，生成后将展示在这里。");
    if (Array.isArray(report.sections) && report.sections.length) return reportWithSectionsHTML(report);
    const top = (Array.isArray(events) ? events : [])
      .slice()
      .sort((a, b) => eventScore(b) - eventScore(a))
      .slice(0, 3);
    const pending = (Array.isArray(alerts) ? alerts : []).filter((a) => (state.alertMap[a.id] || a.status) === "pending");
    const date = dateMeta();
    const primary = top[0] || null;
    const sentiment =
      overview && validSentiment({ positive: overview.positive, neutral: overview.neutral, negative: overview.negative })
        ? { positive: overview.positive, neutral: overview.neutral, negative: overview.negative }
        : null;
    const stance =
      primary && primary.stance && isNum(primary.stance.support) && isNum(primary.stance.neutral) && isNum(primary.stance.question)
        ? primary.stance
        : null;
    const volumeText = overview && isNum(overview.volume) ? `${fmtNum(overview.volume)} 条` : "—";
    const activeCount = overviewActive(overview);
    const activeText = activeCount == null ? "—" : `${activeCount} 个`;
    const negativeText = sentiment ? `${sentiment.negative}%` : "—";
    const aiHeadline = primary && primary.ai && primary.ai.headline ? primary.ai.headline : "";
    const aiSuggestions = primary && primary.ai && Array.isArray(primary.ai.suggestions) ? primary.ai.suggestions : [];

    const eventRows = top.length
      ? top.map((e, i) => {
          const tag = dominantTag(e);
          const stats = [];
          if (isNum(e.heat)) stats.push(`声量 ${fmtHeat(e.heat)}`);
          else if (isNum(e.rank)) stats.push(`排名 #${e.rank}`);
          if (validSentiment(e.sentiment)) stats.push(`负面 ${e.sentiment.negative}%`);
          return `<div class="report-event">
            <span class="n">${String(i + 1).padStart(2, "0")}</span>
            <span><b>${esc(e.title)}</b><span>${esc(e.category || "未分类")}${stats.length ? ` · ${stats.map(esc).join(" · ")}` : ""}</span></span>
            ${tag ? `<span class="tag ${tag.cls}">${tag.label}</span>` : ""}
          </div>`;
        }).join("")
      : `<p>暂无事件数据。</p>`;

    const sentimentBlock = sentiment
      ? `<p>整体情感估计：正面 ${sentiment.positive}%、中性 ${sentiment.neutral}%、负面 ${sentiment.negative}%。${
          stance && primary
            ? `热度最高事件「${esc(primary.title)}」的立场估计为支持 ${stance.support}%、中立 ${stance.neutral}%、质疑 ${stance.question}%。`
            : "立场数据需评论样本分析后提供。"
        }</p>
        <div class="report-highlight"><b>口径说明：</b>情感比例基于热榜标题估计，仅反映标题层面的倾向；未经评论样本复核，不应作为最终结论。</div>`
      : `<p>暂无情感与立场数据（需后端提供标题情感估计或评论样本分析）。</p>`;

    const riskList = pending.length
      ? pending.slice(0, 3).map((a) => `<li><b>${esc(a.levelLabel || "预警")}：</b>${esc(a.title || "")}${a.trigger ? `。${esc(a.trigger)}` : ""}</li>`).join("")
      : `<li>暂无待处置预警。</li>`;

    const suggestionSection = aiSuggestions.length
      ? `<section class="report-section">
          <h3><span>05</span>建议动作</h3>
          <ul class="report-list-numbered">${aiSuggestions.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>
        </section>`
      : "";

    return `<article class="report-paper" aria-label="舆情简报预览">
      <header class="report-masthead">
        <div class="report-brand">
          <span class="brand-seal">观</span>
          <div><strong>观澜 · 舆情简报</strong><span>GUANLAN SITUATION BRIEF</span></div>
        </div>
        <div class="report-issue"><b>INTERNAL · 内部研判</b>第 ${esc(String(report.issue || "—"))} 期<br>${esc(report.date || `${date.month}月${Number(date.day)}日`)} · ${esc(report.weekday || date.weekday)}</div>
      </header>
      <div class="report-title-block">
        <h1>${report.range && report.range !== "24h" ? "舆情态势专题简报" : "今日舆情态势简报"}</h1>
        <p class="report-subtitle">${esc(report.period || "今日")} · 公开热榜数据 · 汇总于 ${nowHM()}</p>
        <span class="report-ai-badge">${icon("shield")}自动汇总 · 需人工复核</span>
      </div>
      <div class="report-body">
        <div class="report-metrics">
          <div class="report-metric"><span>监测声量</span><b>${volumeText}</b></div>
          <div class="report-metric"><span>负面占比（标题估计）</span><b>${negativeText}</b></div>
          <div class="report-metric"><span>活跃议题</span><b>${activeText}</b></div>
        </div>

        <section class="report-section">
          <h3><span>01</span>总体态势</h3>
          <p>本期监测窗口内，监测声量为 ${volumeText}，识别 ${activeText}活跃议题，当前待处置预警 ${pending.length} 条。数据来自公开热榜接口，按整点批次同步。</p>
          <div class="report-highlight"><b>数据说明：</b>本简报只汇总可获取的公开热榜与预警信号；情感为基于标题的估计，未经评论样本复核。</div>
        </section>

        <section class="report-section">
          <h3><span>02</span>重点事件</h3>
          <div class="report-event-list">${eventRows}</div>
          ${aiHeadline && primary ? `<p style="margin-top:8px">其中，「${esc(primary.title)}」热度最高。后端研判：${esc(aiHeadline)}</p>` : ""}
        </section>

        <section class="report-section">
          <h3><span>03</span>情绪与立场</h3>
          ${sentimentBlock}
        </section>

        <section class="report-section">
          <h3><span>04</span>风险提示</h3>
          <ul class="report-list-numbered">${riskList}</ul>
        </section>

        ${suggestionSection}
      </div>

      <footer class="report-sign">
        <div><b>数据来源：</b>公开热榜（微博 / 抖音 / 百度热搜 / 知乎 / 央视新闻 / B 站）+ 人工导入评论样本<br><b>分析方法：</b>热榜聚合 · 排名变化 · 标题情感估计</div>
        <div style="text-align:right"><span class="sign-mark">观澜</span><br>自动汇总 · 待人工复核</div>
      </footer>
    </article>`;
  }

  function reportMarkdown(report, events, overview, alerts) {
    if (!report) return "";
    if (Array.isArray(report.sections) && report.sections.length) return reportSectionsMarkdown(report);
    const top = (Array.isArray(events) ? events : [])
      .slice()
      .sort((a, b) => eventScore(b) - eventScore(a))
      .slice(0, 3);
    const pending = (Array.isArray(alerts) ? alerts : []).filter((a) => (state.alertMap[a.id] || a.status) === "pending");
    const primary = top[0] || null;
    const sentiment =
      overview && validSentiment({ positive: overview.positive, neutral: overview.neutral, negative: overview.negative })
        ? { positive: overview.positive, neutral: overview.neutral, negative: overview.negative }
        : null;
    const aiSuggestions = primary && primary.ai && Array.isArray(primary.ai.suggestions) ? primary.ai.suggestions : [];

    return `# 观澜 · 舆情简报\n\n**${report.date || ""} ${report.weekday || ""} · ${report.period || ""}**\n\n> 自动汇总内容，发布前需人工复核。情感为基于标题的估计。\n\n## 01 总体态势\n\n监测声量 ${overview && isNum(overview.volume) ? `${fmtNum(overview.volume)} 条` : "—"}，活跃议题 ${overviewActive(overview) == null ? "—" : overviewActive(overview)} 个，待处置预警 ${pending.length} 条。\n\n## 02 重点事件\n\n${top.length ? top.map((e, i) => {
      const stats = [];
      if (isNum(e.heat)) stats.push(`声量 ${fmtHeat(e.heat)}`);
      else if (isNum(e.rank)) stats.push(`排名 #${e.rank}`);
      if (validSentiment(e.sentiment)) stats.push(`负面 ${e.sentiment.negative}%`);
      return `${i + 1}. **${e.title}**（${e.category || "未分类"}${stats.length ? `，${stats.join("，")}` : ""}）`;
    }).join("\n") : "暂无事件数据。"}\n\n## 03 情绪与立场\n\n${sentiment ? `正面 ${sentiment.positive}% / 中性 ${sentiment.neutral}% / 负面 ${sentiment.negative}%（基于热榜标题估计）` : "暂无情感数据。"}\n\n## 04 风险提示\n\n${pending.map((a) => `- **${a.levelLabel || "预警"}**：${a.title || ""}${a.trigger ? `。${a.trigger}` : ""}`).join("\n") || "- 暂无待处置预警。"}${aiSuggestions.length ? `\n\n## 05 建议动作\n\n${aiSuggestions.map((s) => `- ${s}`).join("\n")}` : ""}\n\n---\n\n观澜 GUANLAN · 数据来源：公开热榜 + 人工导入样本\n`;
  }

  function openGenerateModal() {
    const body = `
      <div class="form-row" style="margin-top:0">
        <span class="form-label">简报时间范围</span>
        <div class="radio-row">
          <label class="radio-card"><input type="radio" name="gen-range" value="24h" checked><span>今日</span></label>
          <label class="radio-card"><input type="radio" name="gen-range" value="7d"><span>近 7 日</span></label>
          <label class="radio-card"><input type="radio" name="gen-range" value="30d"><span>近 30 日</span></label>
        </div>
      </div>
      <div class="modal-note">${icon("info")}系统将调用 AI 结合公开热榜与评论样本生成并归档简报；AI 不可用或失败时自动回退模板汇总，结果需人工复核。</div>
      <div class="modal-actions">
        <button class="btn btn-ghost" type="button" data-cancel>取消</button>
        <button class="btn btn-primary" type="button" data-start>${icon("doc")}开始生成</button>
      </div>`;

    openModal({
      title: "生成舆情简报",
      subtitle: "选择时间范围，由 AI 结合热榜与评论样本生成并归档简报初稿。",
      size: "lg",
      body,
      onMount(modal, close) {
        $("[data-cancel]", modal).addEventListener("click", close);
        $("[data-start]", modal).addEventListener("click", () => {
          const range = modal.querySelector('input[name="gen-range"]:checked').value;
          runGeneration(modal, close, range);
        });
      },
    });
  }

  async function runGeneration(modal, close, range) {
    const rangeLabel = range === "24h" ? "今日" : range === "7d" ? "近 7 日" : "近 30 日";
    const headTitle = $(".modal-head h2", modal);
    const headSub = $(".modal-head p", modal);
    if (headTitle) headTitle.textContent = "正在生成简报";
    if (headSub) headSub.textContent = `AI 正在生成${rangeLabel}简报并写入归档，请稍候。`;
    const body = modal.querySelector(".modal-body");
    body.innerHTML = `<div class="gen-steps">
      <div class="gen-step running">
        <span class="step-dot">${icon("doc")}</span>
        <span><b style="display:block;font-size:10.5px;font-weight:600">AI 正在生成简报，请稍候…</b><span data-gen-stage style="display:block;font-size:8.5px;color:var(--muted-2);margin-top:1px">正在创建生成任务…</span></span>
        <span class="gen-time" data-gen-percent>0%</span>
      </div>
    </div>
    <div class="up-track"><i data-gen-bar style="width:0%"></i></div>
    <div class="up-progress-head" style="margin-top:8px"><span>流式进度</span><b data-gen-count>已生成 0 字 · 约 0 tokens</b></div>
    <div class="modal-note">${icon("info")}任务在后台生成并写入归档；若模型不可用或校验失败，会自动回退为模板汇总。最长约 10 分钟，请勿关闭页面。结果需人工复核。</div>`;

    const stageEl = $("[data-gen-stage]", modal);
    const percentEl = $("[data-gen-percent]", modal);
    const barEl = $("[data-gen-bar]", modal);
    const countEl = $("[data-gen-count]", modal);
    const updateProgress = (data) => {
      if (!data || !document.body.contains(modal)) return;
      const value = Math.max(0, Math.min(100, Math.round(Number(data.progress) || 0)));
      if (percentEl) percentEl.textContent = `${value}%`;
      if (barEl) barEl.style.width = `${value}%`;
      if (stageEl) stageEl.textContent = data.stage || (data.status === "queued" ? "排队中" : "AI 正在生成简报");
      if (countEl) {
        const hasChars = data.streamChars != null && data.streamChars !== "" && Number.isFinite(Number(data.streamChars));
        const hasTokens = data.streamTokens != null && data.streamTokens !== "" && Number.isFinite(Number(data.streamTokens));
        if (hasChars || hasTokens) {
          const chars = Math.max(0, Math.round(Number(data.streamChars) || 0));
          const tokens = hasTokens ? Math.max(0, Math.round(Number(data.streamTokens) || 0)) : Math.round(chars / 3);
          countEl.textContent = `已生成 ${chars} 字 · 约 ${tokens} tokens`;
        } else {
          countEl.textContent = "正在准备数据…";
        }
      }
    };

    try {
      const result = await API.generateReport(range, updateProgress);
      if (!result || result.ok !== true) throw new Error((result && result.message) || "简报生成失败");
      state.reportIndex = 0;
      if (document.body.contains(modal)) close();
      toast("简报已生成并归档，请人工复核后使用", { title: "生成完成" });
      await router();
    } catch (error) {
      if (!document.body.contains(modal)) return;
      if (headTitle) headTitle.textContent = "生成失败";
      if (headSub) headSub.textContent = "未能生成简报，请稍后重试。";
      body.innerHTML = `<div class="up-error">${icon("alert")}<span>${esc(error.message || "简报生成失败，请稍后重试")}</span></div>
        <div class="modal-actions">
          <button class="btn btn-ghost" type="button" data-close>关闭</button>
          <button class="btn btn-primary" type="button" data-retry>${icon("refresh")}重试</button>
        </div>`;
      $("[data-close]", modal).addEventListener("click", close);
      $("[data-retry]", modal).addEventListener("click", () => runGeneration(modal, close, range));
    }
  }

  function downloadText(filename, text, mime = "text/markdown;charset=utf-8") {
    const blob = new Blob([text], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
    } catch (error) {
      const area = document.createElement("textarea");
      area.value = text;
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      try {
        document.execCommand("copy");
      } catch (e) {
        /* ignore */
      }
      area.remove();
    }
  }

  /* ---------------------------------------------------------
     Data import: hot topics are automatic, comments need CSV
     --------------------------------------------------------- */

  async function importPage() {
    const events = await API.events({ scope: "all" });
    state.eventsCache = Array.isArray(events) ? events : [];
    state.searchPool = state.eventsCache;
    searchPoolFailed = false;
    setEventCount(state.eventsCache.length);
    const sorted = state.eventsCache.slice().sort((a, b) => eventScore(b) - eventScore(a));

    const html = `
      <section class="page-head">
        <div>
          <div class="eyebrow">Data Intake</div>
          <h1>数据导入</h1>
          <p>热搜榜单由后端调用公开 API 自动同步，不需要手动上传；评论明细受平台接口限制，需要按事件上传 CSV，后端完成情感与立场分析后，对应事件详情页自动解锁。</p>
        </div>
        <div class="page-head-actions">
          <button class="btn btn-ghost" type="button" data-action="download-template">${icon("download")}下载 CSV 模板</button>
        </div>
      </section>

      <div class="data-flow">
        <div class="flow-node">
          <span class="flow-icon auto">${icon("globe")}</span>
          <div><b>热搜榜</b><span>公开 API · 整点自动同步</span></div>
          <em class="flow-status auto">自动</em>
        </div>
        <span class="flow-arrow">${icon("arrow-right")}</span>
        <div class="flow-node">
          <span class="flow-icon manual">${icon("upload")}</span>
          <div><b>评论明细</b><span>CSV 上传 · 按事件分析</span></div>
          <em class="flow-status manual">按需</em>
        </div>
        <span class="flow-arrow">${icon("arrow-right")}</span>
        <div class="flow-node">
          <span class="flow-icon insight">${icon("sparkles")}</span>
          <div><b>情感 / 立场洞察</b><span>分析完成后解锁详情页</span></div>
          <em class="flow-status insight">${analysisCount()} / ${state.eventsCache.length}</em>
        </div>
      </div>

      <div class="import-layout">
        <section class="card import-upload-card">
          <div class="card-head">
            <div>
              <div class="eyebrow">Upload Comments</div>
              <h2>上传评论 CSV</h2>
            </div>
            <span class="head-note">选择事件 → 上传 → 分析</span>
          </div>
          ${sorted.length ? uploaderHTML(sorted) : emptyBlock("暂无事件数据", "后端尚未返回事件列表，无法选择事件上传评论。")}
        </section>

        <aside class="card import-rules-card">
          <div class="eyebrow">Data Rules</div>
          <h2>评论数据规则</h2>
          <div class="rule-list">
            <div class="rule-item">
              <span class="rule-icon auto">${icon("globe")}</span>
              <div><b>热搜数据</b><p>由后端定时调用公开热搜 API，自动同步，无需上传。</p></div>
            </div>
            <div class="rule-item">
              <span class="rule-icon manual">${icon("lock")}</span>
              <div><b>评论数据</b><p>平台不开放实时评论接口，需按事件上传 CSV，由后端分析。</p></div>
            </div>
            <div class="rule-item">
              <span class="rule-icon">${icon("file")}</span>
              <div><b>必需字段</b><p>至少包含 <code>text</code> 列；可选 <code>user</code>、<code>platform</code>、<code>time</code>、<code>likes</code>。</p></div>
            </div>
            <div class="rule-item">
              <span class="rule-icon">${icon("shield")}</span>
              <div><b>格式与隐私</b><p>支持 UTF-8 / GBK，不限文件大小（超大文件读取与解析可能需要等待）；仅用于本次教学分析，不上传无关个人信息。</p></div>
            </div>
          </div>
          <div class="rule-foot">${icon("info")}上传成功并分析完成后，该事件的「舆论场结构」「代表性观点」才会显示。</div>
        </aside>
      </div>

      <section class="card import-history-card">
        <div class="card-head">
          <div>
            <div class="eyebrow">Imported Datasets</div>
            <h2>已导入的评论数据</h2>
          </div>
          <span class="head-note" id="import-history-count">${analysisCount()} 个事件已解锁</span>
        </div>
        <div id="import-history">${importHistoryHTML(events)}</div>
      </section>`;

    return {
      title: "数据导入 · 观澜 GUANLAN",
      html,
      mount() {
        const download = $('[data-action="download-template"]', view);
        if (download) download.addEventListener("click", downloadCommentTemplate);

        bindUploader(view, {
          events: sorted,
          onSaved() {
            const eventsNow = state.eventsCache.length ? state.eventsCache : sorted;
            const history = $("#import-history");
            if (history) history.innerHTML = importHistoryHTML(eventsNow);
            const count = $(".flow-status.insight", view);
            if (count) count.textContent = `${analysisCount()} / ${eventsNow.length}`;
            const historyCount = $("#import-history-count");
            if (historyCount) historyCount.textContent = `${analysisCount()} 个事件已解锁`;
            bindImportHistory();
            updateImportBadge();
          },
          onView(meta) {
            location.hash = `#/events/${meta.eventId}`;
          },
        });

        bindImportHistory();
      },
    };
  }

  function bindImportHistory() {
    $$("[data-import-action]", view).forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.dataset.id;
        if (btn.dataset.importAction === "reupload") {
          openUploadModal(id);
          return;
        }
        if (btn.dataset.importAction === "remove") {
          removeAnalysis(id);
          const history = $("#import-history");
          if (history) history.innerHTML = importHistoryHTML(state.eventsCache);
          const count = $(".flow-status.insight", view);
          if (count) count.textContent = `${analysisCount()} / ${state.eventsCache.length}`;
          const historyCount = $("#import-history-count");
          if (historyCount) historyCount.textContent = `${analysisCount()} 个事件已解锁`;
          bindImportHistory();
          toast("已移除该事件的评论分析结果，详情页将重新锁定", { title: "已移除" });
        }
      });
    });
  }

  function importHistoryHTML(events) {
    const entries = Object.values(state.analysis || {})
      .filter((item) => item && item.status === "done")
      .sort((a, b) => String(b.completedAt || "").localeCompare(String(a.completedAt || "")));
    if (!entries.length) {
      return `<div class="import-empty">
        ${icon("lock")}
        <strong>还没有导入评论数据</strong>
        <p>上传某个事件的 CSV 后，这里会显示文件、样本量和分析状态。</p>
      </div>`;
    }
    return `<div class="import-history-list">
      ${entries.map((item) => {
        const event = events.find((e) => e.id === item.eventId);
        return `<div class="import-history-row">
          <div class="import-history-event">
            <b>${esc(event ? event.title : item.eventId)}</b>
            <span>${esc(event ? event.category : "未知事件")} · ${fmtNum(item.sampleCount || item.rowCount || 0)} 条评论</span>
          </div>
          <div class="import-history-file">${icon("file")}<span>${esc(item.fileName)}</span></div>
          <span class="import-state">${icon("check")}已解锁</span>
          <span class="import-time">${esc(item.completedAt || "")}</span>
          <div class="import-history-actions">
            <a class="btn btn-sm btn-ghost" href="#/events/${item.eventId}">查看洞察</a>
            <button class="btn btn-sm btn-ghost" type="button" data-import-action="reupload" data-id="${item.eventId}">重新上传</button>
            <button class="btn btn-sm btn-ghost import-remove" type="button" data-import-action="remove" data-id="${item.eventId}">移除</button>
          </div>
        </div>`;
      }).join("")}
    </div>`;
  }

  function uploaderHTML(events, preselected = "") {
    return `<div class="uploader" data-uploader>
      <div class="form-row" style="margin-top:0">
        <label class="form-label" for="up-event">选择要分析的事件</label>
        <select class="form-input" id="up-event" data-up-event>
          ${events.map((event) => `<option value="${event.id}" ${event.id === preselected ? "selected" : ""}>${esc(event.title)}</option>`).join("")}
        </select>
      </div>

      <div class="dropzone" data-up-drop role="button" tabindex="0" aria-label="选择或拖入评论 CSV 文件">
        <input type="file" accept=".csv,text/csv" data-up-input hidden>
        <span class="dropzone-icon">${icon("upload")}</span>
        <strong>拖拽 CSV 到这里，或点击选择文件</strong>
        <span>CSV · UTF-8 / GBK · 不限文件大小</span>
      </div>

      <div class="up-file" data-up-file hidden></div>
      <div class="up-preview" data-up-preview hidden></div>
      <div class="up-error" data-up-error hidden></div>

      <div class="up-progress" data-up-progress hidden>
        <div class="up-progress-head"><span data-up-stage>准备上传</span><b data-up-percent>0%</b></div>
        <div class="up-track"><i data-up-bar></i></div>
        <div class="up-progress-steps"><span>上传</span><span>解析</span><span>情感 / 立场</span><span>洞察</span></div>
        <div data-up-meta hidden style="margin-top:7px;color:var(--muted-2);font-size:8.5px;line-height:1.6"></div>
        <div class="up-stream" data-up-stream hidden>
          <span class="up-stream-label">${icon("sparkles")} AI 观点摘要生成中…</span>
          <p data-up-stream-text></p>
        </div>
      </div>

      <div class="up-result" data-up-result hidden></div>

      <div class="up-actions">
        <button class="btn btn-primary" type="button" data-up-start disabled>${icon("upload")}上传并开始分析</button>
        <a class="btn btn-ghost" href="#/events">${icon("flame")}先浏览事件</a>
      </div>
      <p class="up-note">上传后文件会发送到后端分析服务；评论分析较慢时最长等待约 60 分钟，期间显示分析进度与流式摘要，请保持页面打开。</p>
    </div>`;
  }

  function bindUploader(root, opts = {}) {
    const uploader = $("[data-uploader]", root);
    if (!uploader) return;
    const input = $("[data-up-input]", uploader);
    const drop = $("[data-up-drop]", uploader);
    const fileBox = $("[data-up-file]", uploader);
    const preview = $("[data-up-preview]", uploader);
    const errorBox = $("[data-up-error]", uploader);
    const progress = $("[data-up-progress]", uploader);
    const stageEl = $("[data-up-stage]", uploader);
    const percentEl = $("[data-up-percent]", uploader);
    const barEl = $("[data-up-bar]", uploader);
    const streamBox = $("[data-up-stream]", uploader);
    const streamTextEl = $("[data-up-stream-text]", uploader);
    const metaEl = $("[data-up-meta]", uploader);
    const startBtn = $("[data-up-start]", uploader);
    const resultBox = $("[data-up-result]", uploader);
    const select = $("[data-up-event]", uploader);

    let currentFile = null;
    let currentRows = [];
    let currentData = [];
    let currentEncoding = "UTF-8";
    let busy = false;

    function setError(message) {
      errorBox.hidden = !message;
      errorBox.innerHTML = message ? `${icon("alert")}<span>${esc(message)}</span>` : "";
    }

    function setProgress(value, stage) {
      const p = Math.max(0, Math.min(100, Math.round(value || 0)));
      progress.hidden = false;
      stageEl.textContent = stage || "分析中";
      percentEl.textContent = `${p}%`;
      barEl.style.width = `${p}%`;
    }

    function setStream(text) {
      const value = String(text == null ? "" : text).trim();
      streamBox.hidden = !value;
      streamTextEl.textContent = value;
    }

    // A9 流式正文进度：仅当后端返回 streamChars / streamTokens 时显示；旧后端无字段维持原样。
    function setTokenMeta(data) {
      if (!metaEl) return;
      const hasChars = data && data.streamChars != null && data.streamChars !== "" && Number.isFinite(Number(data.streamChars));
      const hasTokens = data && data.streamTokens != null && data.streamTokens !== "" && Number.isFinite(Number(data.streamTokens));
      if (!hasChars && !hasTokens) {
        metaEl.hidden = true;
        metaEl.textContent = "";
        return;
      }
      const chars = Math.max(0, Math.round(Number(data.streamChars) || 0));
      const tokens = hasTokens ? Math.max(0, Math.round(Number(data.streamTokens) || 0)) : Math.round(chars / 3);
      metaEl.textContent = `已生成 ${chars} 字 · 约 ${tokens} tokens`;
      metaEl.hidden = false;
    }

    function resetResult() {
      resultBox.hidden = true;
      resultBox.innerHTML = "";
      progress.hidden = true;
      setStream("");
      setTokenMeta(null);
      setError("");
    }

    function resetAll() {
      currentFile = null;
      currentRows = [];
      currentData = [];
      currentEncoding = "UTF-8";
      input.value = "";
      fileBox.hidden = true;
      preview.hidden = true;
      preview.innerHTML = "";
      startBtn.disabled = true;
      startBtn.hidden = false;
      startBtn.innerHTML = `${icon("upload")}上传并开始分析`;
      drop.hidden = false;
      resultBox.hidden = true;
      resultBox.innerHTML = "";
      progress.hidden = true;
      setStream("");
      setTokenMeta(null);
      setError("");
    }

    async function handleFile(file) {
      if (busy) return;
      resetResult();
      currentFile = null;
      currentRows = [];
      currentData = [];
      startBtn.disabled = true;
      fileBox.hidden = true;
      preview.hidden = true;

      if (!file) return;
      if (!/\.csv$/i.test(file.name)) {
        setError("只支持 .csv 文件，请导出评论数据后重试。");
        return;
      }
      if (!file.size) {
        setError("文件为空，请检查后重试。");
        return;
      }

      try {
        const buffer = await file.arrayBuffer();
        let text = new TextDecoder("utf-8", { fatal: false }).decode(buffer);
        let encoding = "UTF-8";
        const badChars = (text.match(/\uFFFD/g) || []).length;
        if (badChars > 2) {
          try {
            text = new TextDecoder("gbk").decode(buffer);
            encoding = "GBK";
          } catch (error) {
            /* keep UTF-8 */
          }
        }
        text = text.replace(/^\uFEFF/, "");
        const rows = parseCSV(text);
        if (rows.length < 2) {
          setError("CSV 至少需要一行表头和一行评论数据。");
          return;
        }
        const headers = rows[0].map((h) => h.trim());
        const map = mapCsvHeaders(headers);
        if (map.text == null) {
          setError("未找到评论文本列。请至少提供 text（或 评论 / 内容 / comment）列。");
          return;
        }
        const dataRows = rows.slice(1).filter((row) => row.some((cell) => String(cell).trim() !== ""));
        if (!dataRows.length) {
          setError("没有解析到有效评论，请检查 CSV 内容。");
          return;
        }
        if (!dataRows.some((row) => String(row[map.text] || "").trim())) {
          setError("评论文本列全部为空，请检查 CSV 内容。");
          return;
        }

        currentFile = file;
        currentRows = dataRows;
        currentData = dataRows.slice(0, 3).map((row) => ({
          user: map.user != null ? row[map.user] || "" : "",
          platform: map.platform != null ? row[map.platform] || "" : "",
          time: map.time != null ? row[map.time] || "" : "",
          text: row[map.text] || "",
          likes: map.likes != null ? row[map.likes] || "" : "",
        }));
        currentEncoding = encoding;
        renderSelectedFile();
        startBtn.disabled = false;
        setError("");
      } catch (error) {
        setError("文件读取失败，请确认文件没有损坏。");
      }
    }

    function renderSelectedFile() {
      fileBox.hidden = false;
      fileBox.innerHTML = `<span class="up-file-icon">${icon("file")}</span>
        <span class="up-file-copy"><b>${esc(currentFile.name)}</b><span>${formatBytes(currentFile.size)} · ${fmtNum(currentRows.length)} 条评论 · ${currentEncoding}${currentFile.size > 10 * 1024 * 1024 ? " · 大文件读取与上传可能需要等待" : ""}</span></span>
        <button class="up-file-remove" type="button" data-up-remove aria-label="移除文件">${icon("close")}</button>`;
      preview.hidden = false;
      preview.innerHTML = `<div class="up-preview-head"><span>字段预览</span><span>前 ${currentData.length} 条</span></div>
        <div class="up-preview-table">
          <div class="up-preview-row up-preview-head-row"><span>用户</span><span>平台</span><span>时间</span><span>评论内容</span></div>
          ${currentData.map((row) => `<div class="up-preview-row"><span>${esc(row.user || "—")}</span><span>${esc(row.platform || "—")}</span><span>${esc(row.time || "—")}</span><span title="${esc(row.text)}">${esc(row.text)}</span></div>`).join("")}
        </div>`;
      $("[data-up-remove]", fileBox).addEventListener("click", (event) => {
        event.stopPropagation();
        resetAll();
      });
    }

    async function startAnalysis() {
      if (busy || !currentFile) return;
      const eventId = select.value;
      const event = (opts.events || state.eventsCache).find((e) => e.id === eventId);
      const startedAt = Date.now();
      busy = true;
      startBtn.disabled = true;
      startBtn.innerHTML = `${icon("refresh")}分析中…`;
      resultBox.hidden = true;
      setError("");
      setStream("");
      setTokenMeta(null);
      setProgress(0, "准备上传");

      try {
        const upload = await API.uploadComments(eventId, currentFile, (p, stage) => {
          setProgress(p, stage);
        });
        setProgress(100, "文件已上传，等待分析");
        const result = await API.analysisJob(upload.jobId, (p, stage, data) => {
          setProgress(p, stage);
          if (data) {
            setStream(data.streamText || "");
            setTokenMeta(data);
          }
        });
        if (result.status === "failed") throw new Error(result.message || "分析失败");
        setStream("");

        const insight = result.insight && typeof result.insight === "object" ? result.insight : null;
        const insightSummary = insight && typeof insight.summary === "string" ? insight.summary.trim() : "";
        const insightKeywords =
          insight && Array.isArray(insight.keywords)
            ? insight.keywords.filter((k) => typeof k === "string" && k.trim())
            : [];
        const insightFindings =
          insight && Array.isArray(insight.keyFindings)
            ? insight.keyFindings.filter((k) => typeof k === "string" && k.trim()).map((k) => k.trim())
            : [];
        const insightSource = insight && typeof insight.source === "string" ? insight.source : "";
        const insightModel = insight && typeof insight.model === "string" ? insight.model : "";

        const meta = {
          eventId,
          eventTitle: event ? event.title : eventId,
          fileName: currentFile.name,
          fileSize: currentFile.size,
          rowCount: currentRows.length,
          sampleCount: result.sampleCount || currentRows.length,
          uploadedAt: nowHM(),
          completedAt: nowHM(),
          jobId: upload.jobId,
          mode: result.mode || upload.mode || "live",
          status: "done",
          source: insightSource,
          insightModel,
          insightSummary,
          insightKeywords,
          insightKeyFindings: insightFindings,
        };
        saveAnalysis(eventId, meta);
        setProgress(100, "分析完成");
        const elapsedSeconds = Math.max(1, Math.round((Date.now() - startedAt) / 1000));
        const elapsedText =
          elapsedSeconds >= 60
            ? `${Math.floor(elapsedSeconds / 60)} 分 ${elapsedSeconds % 60} 秒`
            : `${elapsedSeconds} 秒`;
        const insightBlock =
          insight && (insightSummary || insightKeywords.length || insightFindings.length)
            ? `<div class="up-insight">
                <div class="up-insight-head"><span>${icon("sparkles")}AI 观点摘要</span>${insightSource === "rules" ? `<span class="tag tag-neutral">规则版</span>` : ""}</div>
                ${insightSummary ? `<p>${esc(insightSummary)}</p>` : ""}
                ${insightFindings.length ? `<div style="margin-top:8px">
                  <b style="display:block;color:var(--ink);font-size:9.5px">关键发现</b>
                  <ol style="margin:4px 0 0;padding-left:18px;color:var(--muted);font-size:9.5px;line-height:1.8">${insightFindings.map((item) => `<li>${esc(item)}</li>`).join("")}</ol>
                </div>` : ""}
                ${insightKeywords.length ? `<div class="up-insight-keywords">${insightKeywords.map((k) => `<span class="tag tag-neutral">#${esc(k)}</span>`).join("")}</div>` : ""}
              </div>`
            : "";
        resultBox.hidden = false;
        resultBox.innerHTML = `<div class="up-success">
          <span class="up-success-icon">${icon("check")}</span>
          <div><b>评论分析完成，事件已解锁</b><span>${esc(currentFile.name)} · ${fmtNum(meta.sampleCount)} 条评论 · 用时 ${elapsedText}</span></div>
        </div>
        ${insightBlock}
        <div class="up-result-actions">
          <button class="btn btn-primary" type="button" data-up-view>${icon("sparkles")}查看评论洞察</button>
          <button class="btn btn-ghost" type="button" data-up-again>${icon("upload")}继续导入</button>
        </div>`;
        drop.hidden = true;
        fileBox.hidden = true;
        preview.hidden = true;
        startBtn.hidden = true;
        $("[data-up-view]", resultBox).addEventListener("click", () => {
          if (opts.onView) opts.onView(meta);
        });
        $("[data-up-again]", resultBox).addEventListener("click", () => {
          resetAll();
        });
        if (opts.onSaved) opts.onSaved(meta);
        toast(`已解锁「${event ? event.title : eventId}」的评论洞察`, { title: "分析完成" });
      } catch (error) {
        setStream("");
        setTokenMeta(null);
        setError(error.message || "分析失败，请稍后重试。");
        startBtn.disabled = false;
        startBtn.innerHTML = `${icon("upload")}重新尝试`;
        setProgress(0, "分析失败");
      } finally {
        busy = false;
      }
    }

    drop.addEventListener("click", (event) => {
      if (event.target === input) return;
      input.click();
    });
    drop.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        input.click();
      }
    });
    drop.addEventListener("dragover", (event) => {
      event.preventDefault();
      drop.classList.add("drag-over");
    });
    drop.addEventListener("dragleave", () => drop.classList.remove("drag-over"));
    drop.addEventListener("drop", (event) => {
      event.preventDefault();
      drop.classList.remove("drag-over");
      const file = event.dataTransfer.files && event.dataTransfer.files[0];
      if (file) handleFile(file);
    });
    input.addEventListener("change", () => {
      const file = input.files && input.files[0];
      if (file) handleFile(file);
    });
    startBtn.addEventListener("click", startAnalysis);
  }

  async function openUploadModal(preselected = "") {
    let events = Array.isArray(state.eventsCache) ? state.eventsCache : [];
    if (preselected && !events.some((e) => e.id === preselected)) {
      const pool = await ensureSearchPool();
      if (Array.isArray(pool) && pool.length) events = pool;
    }
    openModal({
      title: "上传评论 CSV",
      subtitle: "评论相关洞察需要上传该事件的评论明细后解锁。",
      size: "lg",
      body: events.length
        ? `<div class="modal-note" style="margin:0 0 14px">${icon("info")}文件将发送给后端分析服务，前端只做字段校验与预览。</div>${uploaderHTML(events, preselected)}`
        : emptyBlock("暂无事件数据", "后端尚未返回事件列表，暂时无法选择事件上传评论。"),
      onMount(modal, close) {
        if (!events.length) return;
        bindUploader(modal, {
          events,
          onSaved(meta) {
            updateImportBadge();
            if ($("#import-history")) {
              const history = $("#import-history");
              history.innerHTML = importHistoryHTML(state.eventsCache);
              const count = $(".flow-status.insight", view);
              if (count) count.textContent = `${analysisCount()} / ${state.eventsCache.length}`;
              const historyCount = $("#import-history-count");
              if (historyCount) historyCount.textContent = `${analysisCount()} 个事件已解锁`;
              bindImportHistory();
            }
            if (location.hash === `#/events/${meta.eventId}`) router();
            toast(`「${meta.eventTitle || meta.eventId}」的评论数据已保存`, { title: "已导入" });
          },
          onView(meta) {
            close();
            const target = `#/events/${meta.eventId}`;
            if (location.hash === target) router();
            else location.hash = target;
          },
        });
      },
    });
  }

  function parseCSV(text) {
    const rows = [];
    let row = [];
    let field = "";
    let quoted = false;
    for (let i = 0; i < text.length; i++) {
      const ch = text[i];
      if (quoted) {
        if (ch === '"') {
          if (text[i + 1] === '"') {
            field += '"';
            i += 1;
          } else {
            quoted = false;
          }
        } else {
          field += ch;
        }
      } else if (ch === '"') {
        quoted = true;
      } else if (ch === ",") {
        row.push(field);
        field = "";
      } else if (ch === "\n") {
        row.push(field);
        rows.push(row);
        row = [];
        field = "";
      } else if (ch !== "\r") {
        field += ch;
      }
    }
    if (field.length || row.length) {
      row.push(field);
      rows.push(row);
    }
    return rows.filter((cells) => cells.some((cell) => String(cell).trim() !== ""));
  }

  function mapCsvHeaders(headers) {
    const aliases = {
      text: ["text", "content", "comment", "评论", "评论内容", "内容", "正文"],
      user: ["user", "username", "nickname", "用户", "昵称", "作者"],
      platform: ["platform", "source", "平台", "来源"],
      time: ["time", "createdat", "created_at", "date", "时间", "发布时间"],
      likes: ["likes", "likecount", "like_count", "点赞", "点赞数"],
    };
    const normalized = headers.map((h) => String(h).replace(/^\uFEFF/, "").trim().toLowerCase().replace(/[\s_-]/g, ""));
    const map = {};
    Object.entries(aliases).forEach(([key, names]) => {
      const index = normalized.findIndex((h) => names.includes(h));
      if (index >= 0) map[key] = index;
    });
    return map;
  }

  function formatBytes(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  }

  function downloadCommentTemplate() {
    const rows = [
      ["user", "platform", "time", "text", "likes"],
      ["@示例用户", "微博", "2026-12-06 14:00", "这是一条示例评论，导入前请删除", "12"],
      ["@另一位用户", "小红书", "2026-12-06 14:05", "可以包含逗号，也可以包含引号", "3"],
    ];
    const csv = "\uFEFF" + rows.map((row) => row.map(csvCell).join(",")).join("\r\n");
    downloadText("观澜-评论导入模板.csv", csv, "text/csv;charset=utf-8");
    toast("CSV 模板已开始下载", { title: "模板下载" });
  }

  function csvCell(value) {
    const text = String(value == null ? "" : value);
    return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
  }

  /* ---------------------------------------------------------
     Sources & models
     --------------------------------------------------------- */

  async function sourcesPage() {
    const data = await API.sources();
    const sources = data && Array.isArray(data.sources) ? data.sources : [];
    const pipeline = data && Array.isArray(data.pipeline) ? data.pipeline : [];
    const models = data && Array.isArray(data.models) ? data.models : [];
    state.sourcesCache = data;

    const totalCount = sources.reduce((sum, s) => sum + (isNum(s.count) ? s.count : 0), 0);
    const failed = sources.filter((s) => s.status && s.status !== "正常").length;
    const lastSync = (data && (data.lastSync || data.syncedAt)) || "—";
    const bannerTitle = !sources.length ? "暂无信源数据" : failed ? "部分信源异常" : "热榜同步正常";

    const sourceCards = sources.length
      ? sources.map((s) => `<article class="source-card">
          <div class="source-card-top">
            <span class="source-mark ${esc(s.tone || "")}">${esc(String(s.name || "?").slice(0, 1))}</span>
            <b>${esc(s.name || "未知信源")}</b>
            <span class="status"><i></i>${esc(s.status || "未知")}</span>
          </div>
          <div class="source-card-num"><b>${fmtNum(isNum(s.count) ? s.count : 0)}</b><span>条 / 今日</span></div>
          <div class="source-bar"><i style="width:${Number(s.share) || 0}%;background:${sourceColor(s.tone)}"></i></div>
          <div class="source-card-foot"><span>占比 ${Number(s.share) || 0}%</span>${s.latency ? `<span>延迟 ${esc(s.latency)}</span>` : ""}</div>
        </article>`).join("")
      : emptyBlock("暂无信源数据", "后端尚未返回信源状态。");

    const pipelineBody = pipeline.length
      ? `<div class="pipeline">
          ${pipeline.map((p) => `<div class="pipe-step">
            <span class="pipe-num">${esc(p.n || "")}</span>
            <div class="pipe-body"><b>${esc(p.title || "")}</b><span>${esc(p.tech || "")}</span><p>${esc(p.desc || "")}</p></div>
          </div>`).join("")}
        </div>`
      : emptyBlock("暂无链路数据", "后端尚未返回处理链路说明。");

    const modelsBody = models.length
      ? `<div class="model-grid">
          ${models.map((m) => `<article class="model-item">
            <span class="model-icon">${icon(m.icon === "users" ? "user" : m.icon)}</span>
            <div class="model-body">
              <b>${esc(m.title || "")}</b>
              <p>${esc(m.desc || "")}</p>
              <div class="model-tags"><span>${esc(m.tag || "")}</span><b>${esc(m.value || "")}</b></div>
            </div>
          </article>`).join("")}
        </div>`
      : emptyBlock("暂无能力数据", "分析能力将在评论样本接入后提供。");

    const html = `
      <section class="page-head">
        <div>
          <div class="eyebrow">Data &amp; Sources</div>
          <h1>数据与信源</h1>
          <p>热搜榜单由后端调用公开 API 自动同步；评论明细需人工上传 CSV 后分析。前端呈现结果，后端负责采集、清洗与预警触发。</p>
        </div>
        <div class="page-head-actions">
          <button class="btn btn-ghost" type="button" data-action="refresh-sources">${icon("refresh")}同步数据</button>
        </div>
      </section>

      <div class="data-banner">
        <span class="data-banner-icon">${icon("layers")}</span>
        <div><strong>${bannerTitle}</strong><span>公开榜单 API · 最近同步 <b id="last-sync">${esc(lastSync)}</b> · 评论样本按需上传</span></div>
        <div class="banner-meta">
          <div><b>${fmtNum(totalCount)}</b><span>本次抓取</span></div>
          <div><b>${esc(lastSync)}</b><span>最近同步</span></div>
          <div><b>${failed}</b><span>失败平台</span></div>
        </div>
      </div>

      <section aria-label="信源状态">
        <div class="source-grid">${sourceCards}</div>
      </section>

      <section class="card pipeline-card">
        <div class="card-head">
          <div>
            <div class="eyebrow">Processing Pipeline</div>
            <h2>数据处理链路</h2>
          </div>
          <span class="head-note">采集 → 清洗 → 汇总</span>
        </div>
        ${pipelineBody}
      </section>

      <section class="card models-card">
        <div class="card-head">
          <div>
            <div class="eyebrow">Analysis Capabilities</div>
            <h2>分析能力矩阵</h2>
          </div>
          <span class="head-note">评论样本分析接入后生效</span>
        </div>
        ${modelsBody}
      </section>

      <div class="alert-rule-note" style="margin-top:16px">${icon("shield")}热搜只读取公开榜单；评论由用户主动上传 CSV，前端仅做字段校验与预览。请勿上传含敏感个人信息的评论数据。</div>`;

    return {
      title: "数据与信源 · 观澜 GUANLAN",
      html,
      mount() {
        const btn = $('[data-action="refresh-sources"]', view);
        if (!btn) return;
        btn.addEventListener("click", async () => {
          btn.disabled = true;
          btn.innerHTML = `${icon("refresh")}同步中…`;
          try {
            await API.sources();
            toast(`已重新同步${sources.length ? ` ${sources.length} 个信源` : "信源状态"}`, { title: "同步完成" });
            router();
          } catch (error) {
            toast(error.message || "信源同步失败", { type: "error", title: "同步失败" });
            btn.disabled = false;
            btn.innerHTML = `${icon("refresh")}同步数据`;
          }
        });
      },
    };
  }

  /* ---------------------------------------------------------
     About / navigation / search
     --------------------------------------------------------- */

  function openAboutModal() {
    const team = CFG.TEAM || {};
    const contact = team.contactEmail || "（未配置联系邮箱）";
    openModal({
      hideHead: true,
      size: "lg",
      ariaLabel: "关于观澜",
      body: `<div class="about-hero">
        <span class="brand-seal">观</span>
        <div><h2>观澜 GUANLAN</h2><p>面向新闻热点分析的前端平台</p></div>
      </div>
      <div class="about-grid">
        <div><span>项目方向</span><b>公开数据 + AI 分析</b></div>
        <div><span>小组构成</span><b>${esc(team.members || "2 人小组")}</b></div>
        <div><span>所属学院</span><b>${esc(team.college || "人工智能专业")}</b></div>
        <div><span>课程 / 版本</span><b>${esc(team.course || "AI+专业大作业")} · v${esc(CFG.APP_VERSION || "1.0")}</b></div>
      </div>
      <p class="about-desc">观澜把公开热榜整理成可追踪的事件列表与可复核的简报，帮助研究者观察议题出现、扩散与回落。系统只呈现拿得到的数据：拿不到的内容显示为空态，不做推断性补全。</p>
      <div class="about-project-list">
        <b>关于数据</b>
        <ul>
          <li>事件数据来自公开热榜 API，包含标题、链接、平台、排名与抓取时间。</li>
          <li>情感比例基于热榜标题估计；评论、立场与观点分析需人工上传评论样本后接入。</li>
          <li>首页「真实公开案例」数字来自公开报道，卡片可跳转原始来源。</li>
          <li>数据导出与删除：可导出当前监测清单；如需删除或纠错，请联系 <code>${esc(contact)}</code>。</li>
          <li>接口失败时页面显示空态或错误提示，不会混入示例内容。</li>
        </ul>
      </div>
      <div class="about-tech">
        <span>HTML5</span><span>CSS3</span><span>Vanilla JS</span><span>SVG Charts</span><span>Hash Router</span><span>JSON API</span><span>CSV Upload</span>
      </div>
      <p class="about-desc" style="font-size:10px;color:var(--muted-2);margin-top:12px">${esc(team.college || "人工智能专业")} · ${esc(team.course || "AI+专业大作业")}小组作业。平台名称、团队信息与接口地址可在配置文件中修改。</p>
      <div class="modal-actions"><button class="btn btn-primary" type="button" data-ok>知道了</button></div>`,
      onMount(modal, close) {
        $("[data-ok]", modal).addEventListener("click", close);
      },
    });
  }

  function eventBriefMarkdown(event) {
    const lines = [`# ${event.title}`, "", `**事件简报 · ${dateMeta().month}月${Number(dateMeta().day)}日**`, ""];
    lines.push("## 事件概述", "", event.summary || "暂无摘要。", "");
    lines.push("## 基础信息", "");
    if (event.category) lines.push(`- 分类：${event.category}`);
    if (isNum(event.rank)) lines.push(`- 热榜排名：#${event.rank}`);
    if (isNum(event.heat)) lines.push(`- 监测声量：${fmtHeat(event.heat)}`);
    if (Array.isArray(event.sources) && event.sources.length) lines.push(`- 来源平台：${event.sources.join(" / ")}`);
    if (event.time) lines.push(`- 更新时间：${event.time}`);
    lines.push("");
    const ai = event.ai || null;
    if (ai) {
      if (ai.headline || ai.summary) {
        lines.push(ai.source === "rules" ? "## AI 研判（规则版）" : "## AI 研判", "", ai.headline || "", "", ai.summary || "", "");
      }
      if (Array.isArray(ai.insights) && ai.insights.length) {
        lines.push("## 关键信号", "");
        ai.insights.forEach((s) => lines.push(`- ${s}`));
        lines.push("");
      }
      if (Array.isArray(ai.suggestions) && ai.suggestions.length) {
        lines.push("## 建议动作", "");
        ai.suggestions.forEach((s) => lines.push(`- ${s}`));
        lines.push("");
      }
    }
    lines.push("---", "观澜 GUANLAN · 自动汇总内容，需人工复核");
    return lines.join("\n");
  }

  function openEventBrief(event) {
    const md = eventBriefMarkdown(event);
    const ai = event.ai || null;
    const suggestions = ai && Array.isArray(ai.suggestions) ? ai.suggestions : [];
    const meta = [];
    if (event.category) meta.push(`分类：${event.category}`);
    if (isNum(event.rank)) meta.push(`排名：#${event.rank}`);
    if (isNum(event.heat)) meta.push(`监测声量：${fmtHeat(event.heat)}`);
    if (event.time) meta.push(`更新：${event.time}`);
    openModal({
      title: "事件简报",
      subtitle: event.title,
      size: "lg",
      body: `<div class="report-highlight" style="margin-top:0"><b>${ai && ai.headline ? `AI 研判${ai.source === "rules" ? "（规则版）" : ""}：` : "数据说明："}</b>${esc(ai && ai.headline ? ai.headline : "本简报仅汇总公开热榜中可获取的事件信息，情感与立场分析待评论样本接入。")}</div>
        ${meta.length ? `<p style="margin-top:12px;color:var(--muted);font-size:10px;line-height:1.9">${esc(meta.join(" · "))}</p>` : ""}
        <p style="margin-top:12px;color:var(--muted);font-size:10.5px;line-height:1.95">${esc(event.summary || "暂无摘要。")}</p>
        ${suggestions.length ? `<div class="about-project-list" style="border-left-color:var(--teal);background:rgba(227,239,235,.35)">
          <b>建议动作</b>
          <ul>${suggestions.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>
        </div>` : ""}
        <div class="modal-note">${icon("info")}下载内容为 Markdown 格式，可直接粘贴到 Word 或飞书文档继续编辑。</div>
        <div class="modal-actions">
          <button class="btn btn-ghost" type="button" data-copy>${icon("copy")}复制正文</button>
          <button class="btn btn-primary" type="button" data-download>${icon("download")}下载简报</button>
        </div>`,
      onMount(modal, close) {
        $("[data-copy]", modal).addEventListener("click", async () => {
          await copyText(md);
          toast("事件简报已复制", { title: "复制成功" });
        });
        $("[data-download]", modal).addEventListener("click", () => {
          downloadText(`观澜事件简报-${event.id}.md`, md);
          close();
          toast("简报文件已开始下载", { title: "下载中" });
        });
      },
    });
  }

  async function refreshAlertBadges() {
    try {
      const alerts = await API.alerts();
      state.alertsCache = Array.isArray(alerts) ? alerts : [];
      setAlertBadges(state.alertsCache);
    } catch (error) {
      state.alertsCache = [];
      setAlertBadges([]);
    }
  }

  function closeMobileNav() {
    document.body.classList.remove("nav-open");
    if (scrim) scrim.hidden = true;
    if (menuBtn) menuBtn.setAttribute("aria-expanded", "false");
  }

  function openMobileNav() {
    document.body.classList.add("nav-open");
    if (scrim) scrim.hidden = false;
    if (menuBtn) menuBtn.setAttribute("aria-expanded", "true");
  }

  /* search */

  function ensureSearchPool(force = false) {
    if (!force && Array.isArray(state.searchPool)) return Promise.resolve(state.searchPool);
    if (!force && searchPoolPromise) return searchPoolPromise;
    const pending = API.events({ scope: "all" })
      .then((list) => {
        state.searchPool = Array.isArray(list) ? list : [];
        searchPoolFailed = false;
        return state.searchPool;
      })
      .catch(() => {
        searchPoolFailed = true;
        return Array.isArray(state.searchPool) ? state.searchPool : [];
      });
    searchPoolPromise = pending;
    pending.then(() => {
      if (searchPoolPromise === pending) searchPoolPromise = null;
    });
    return pending;
  }

  function searchPoolReady() {
    return Array.isArray(state.searchPool) || searchPoolFailed;
  }

  function loadPoolForSearch() {
    if (searchPoolReady()) return Promise.resolve(Array.isArray(state.searchPool) ? state.searchPool : []);
    return ensureSearchPool().then((pool) => {
      if (!searchPop.hidden && searchInput.value.trim()) paintSearchPop(searchInput.value);
      return pool;
    });
  }

  function searchMatches(query) {
    const q = query.trim().toLowerCase();
    if (!q) return [];
    const pool = Array.isArray(state.searchPool) ? state.searchPool : Array.isArray(state.eventsCache) ? state.eventsCache : [];
    return pool
      .filter((e) => {
        const haystack = [e.title, e.summary, e.category, ...(Array.isArray(e.keywords) ? e.keywords : [])]
          .filter(Boolean)
          .join(" ")
          .toLowerCase();
        return haystack.includes(q);
      })
      .slice(0, 5);
  }

  function paintSearchPop(query) {
    const list = searchMatches(query);
    if (!query.trim()) {
      searchPop.hidden = true;
      return;
    }
    const pending = !searchPoolReady();
    if (!list.length) {
      searchPop.innerHTML = pending
        ? `<div class="search-pop-empty">正在全量事件库中搜索“${esc(query)}”…</div>`
        : `<div class="search-pop-empty">没有找到“${esc(query)}”相关事件</div>`;
    } else {
      searchPop.innerHTML = `<div class="search-pop-label">相关事件${pending ? " · 正在加载全量事件库，先显示当前热点" : ""}</div>` + list.map((e) => `
        <button class="search-result" type="button" data-event-id="${e.id}">
          <span class="sr-icon">${icon("flame")}</span>
          <span style="min-width:0"><b>${esc(e.title)}</b><span>${esc(e.category || "未分类")} · ${heatText(e)}${e.time ? ` · ${esc(e.time)}` : ""}</span></span>
        </button>`).join("");
    }
    searchPop.hidden = false;
  }

  /* ---------------------------------------------------------
     Global bindings
     --------------------------------------------------------- */

  document.addEventListener("click", (e) => {
    const modalTrigger = e.target.closest("[data-modal]");
    if (modalTrigger) {
      e.preventDefault();
      openAboutModal();
      return;
    }

    const result = e.target.closest(".search-result");
    if (result) {
      searchInput.value = "";
      searchPop.hidden = true;
      location.hash = `#/events/${result.dataset.eventId}`;
      return;
    }

    if (!e.target.closest("#global-search")) searchPop.hidden = true;

    const navLink = e.target.closest(".nav-item");
    if (navLink) closeMobileNav();
  });

  if (searchInput) {
    searchInput.addEventListener("input", () => {
      paintSearchPop(searchInput.value);
      if (searchInput.value.trim()) loadPoolForSearch();
    });
    searchInput.addEventListener("focus", () => {
      if (searchInput.value.trim()) {
        paintSearchPop(searchInput.value);
        loadPoolForSearch();
      }
    });
    searchInput.addEventListener("keydown", async (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        const query = searchInput.value.trim();
        if (!query) return;
        if (!searchPoolReady()) {
          paintSearchPop(query);
          await ensureSearchPool();
          if (searchInput.value.trim() !== query) return;
        }
        const first = searchMatches(query)[0];
        if (first) {
          searchInput.value = "";
          searchPop.hidden = true;
          location.hash = `#/events/${first.id}`;
        } else {
          state.eventQuery = query;
          state.eventCategory = "全部";
          searchInput.value = "";
          searchPop.hidden = true;
          if (parseRoute().name === "events") router();
          else location.hash = "#/events";
        }
      }
      if (e.key === "Escape") {
        searchPop.hidden = true;
        searchInput.blur();
      }
    });
  }

  document.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      if (searchInput) searchInput.focus();
    }
    if (e.key === "Escape") {
      closeMobileNav();
      if (searchPop) searchPop.hidden = true;
    }
  });

  if (menuBtn) {
    menuBtn.addEventListener("click", () => {
      if (document.body.classList.contains("nav-open")) closeMobileNav();
      else openMobileNav();
    });
  }
  if (scrim) scrim.addEventListener("click", closeMobileNav);

  window.addEventListener("hashchange", router);

  API.onModeChange((mode, error) => {
    const chip = document.getElementById("demo-chip");
    if (!chip) return;
    if (mode === "live") {
      chip.innerHTML = `<span style="background:var(--green)"></span>公开热榜`;
      chip.title = "已连接数据服务，数据来自公开热榜 API";
    } else {
      chip.innerHTML = `<span style="background:var(--gold)"></span>接口异常`;
      chip.title = error || "数据服务暂不可用，页面显示为空态";
    }
  });

  refreshAlertBadges();
  updateImportBadge();
  updateSyncTimeEl();
  API.hotNewsStatus()
    .then((status) => applyHotNewsStatus(status))
    .catch(() => updateSyncTimeEl());
  router();

  /* expose a few helpers for backend integration & debugging */
  window.GuanlanApp = {
    refresh: router,
    toast,
    state,
  };
})();
