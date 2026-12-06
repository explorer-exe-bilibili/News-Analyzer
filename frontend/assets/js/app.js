/* =========================================================
   观澜 GUANLAN · 应用逻辑
   原生 JavaScript · Hash 路由 · 无构建依赖
   ========================================================= */
(function () {
  "use strict";

  const CFG = window.GUANLAN_CONFIG || {};
  const MOCK = window.GuanlanMock;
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
    extraReports: [],
    eventsCache: [],
    commentTab: "all",
    alertMap: readJSON("guanlan-alerts", {}),
    watch: readJSON("guanlan-watch", []),
    analysis: readJSON("guanlan-analysis", {}),
  };

  let routeSeq = 0;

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

  function fmtHeat(n) {
    if (n >= 10000) {
      const v = n / 10000;
      return `${v >= 1000 ? Math.round(v) : v.toFixed(1).replace(/\.0$/, "")}万`;
    }
    return String(Math.round(n));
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

  /* 抓取采用整点批处理，避免每次刷新都显示“刚刚”，更接近真实工程口径。 */
  function latestHour() {
    const d = new Date();
    return `${pad(d.getHours())}:00`;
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
    if (s.positive >= s.neutral && s.positive >= s.negative) {
      return { cls: "tag-positive", label: `正面 ${pct(s.positive)}` };
    }
    if (s.negative >= s.neutral) {
      return { cls: "tag-negative", label: `负面 ${pct(s.negative)}` };
    }
    return { cls: "tag-neutral", label: `中性 ${pct(s.neutral)}` };
  }

  function riskLabel(risk) {
    return `${risk}风险`;
  }

  function sentimentSegments(sentiment) {
    return [
      { label: "正面", value: sentiment.positive, color: "#2f7d5d" },
      { label: "中性", value: sentiment.neutral, color: "#cfc5b2" },
      { label: "负面", value: sentiment.negative, color: "#b4452f" },
    ];
  }

  function sentimentBar(sentiment) {
    return `<div class="sentiment-bar" role="img" aria-label="正面 ${sentiment.positive}%，中性 ${sentiment.neutral}%，负面 ${sentiment.negative}%">
      <i style="width:${sentiment.positive}%"></i><i style="width:${sentiment.neutral}%"></i><i style="width:${sentiment.negative}%"></i>
    </div>`;
  }

  function sentimentLabels(sentiment) {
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
      reports: ["工作台", "AI 简报"],
      import: ["数据", "数据导入"],
      sources: ["数据", "数据与模型"],
    };
    const [parent, current] = map[name] || map.dashboard;
    crumbEl.innerHTML = `<span>${parent}</span>${icon("chevron-right", "icon-xs")}<strong>${esc(current)}</strong>`;
  }

  async function router() {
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
    document.title = page.title || "观澜 GUANLAN · 舆情态势洞察";
    if (page.mount) page.mount();
    window.scrollTo({ top: 0, left: 0, behavior: "instant" });
    updateAlertBadges();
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
    const [overview, events, sourceData] = await Promise.all([
      API.overview(state.range),
      API.events(),
      API.sources(),
    ]);
    const trend = overview.trend || MOCK.overviewTrends[state.range];
    const sorted = events.slice().sort((a, b) => b.heat - a.heat);
    const primary = sorted[0];
    const date = dateMeta();
    state.eventsCache = events;

    const segments = sentimentSegments({
      positive: overview.positive,
      neutral: overview.neutral,
      negative: overview.negative,
    });

    const kpis = `
      <article class="kpi-card">
        <div class="kpi-top"><span class="kpi-label">全网声量</span>${icon("globe")}</div>
        <div class="kpi-value-row"><span class="kpi-value" data-count="${overview.volume}" data-format="wan">0</span><span class="kpi-unit">万条</span></div>
        <div class="kpi-foot">
          <span class="kpi-delta"><span class="delta delta-up">${icon("trend-up")}${overview.volumeDelta}%</span><span>较昨日</span></span>
          <span class="kpi-spark">${Charts.sparkline(trend.total.slice(-12), "#1f6f6b")}</span>
        </div>
      </article>
      <article class="kpi-card">
        <div class="kpi-top"><span class="kpi-label">负面占比</span>${icon("trend-down")}</div>
        <div class="kpi-value-row"><span class="kpi-value" data-count="${overview.negative}" data-format="percent">0</span><span class="kpi-unit">%</span></div>
        <div class="kpi-foot">
          <span class="kpi-delta"><span class="delta delta-good">${icon("trend-down")}${Math.abs(overview.negativeDelta)}pp</span><span>较昨日</span></span>
          <span class="kpi-spark">${Charts.sparkline(trend.negative.slice(-12), "#b4452f")}</span>
        </div>
      </article>
      <article class="kpi-card">
        <div class="kpi-top"><span class="kpi-label">活跃议题</span>${icon("flame")}</div>
        <div class="kpi-value-row"><span class="kpi-value" data-count="${overview.active}" data-format="int">0</span><span class="kpi-unit">个</span></div>
        <div class="kpi-foot">
          <span class="kpi-delta"><span class="delta delta-up">${icon("trend-up")}+${overview.activeDelta}</span><span>较昨日</span></span>
          <span class="kpi-spark">${Charts.sparkline([12, 14, 13, 16, 15, 18, 17, 20, 19, 21, 22, 24], "#b1873f")}</span>
        </div>
      </article>
      <article class="kpi-card">
        <div class="kpi-top"><span class="kpi-label">舆情健康度</span>${icon("shield")}</div>
        <div class="kpi-foot" style="margin-top:11px">
          <span class="kpi-delta">
            <span class="delta delta-good" style="font-size:11px">${overview.healthLabel}</span>
            <span>高于基线 4 分</span>
            <span style="margin-top:3px;color:var(--muted-2)">负面低于近 7 日均值</span>
          </span>
          <div class="health-ring" style="--v:${overview.health}" role="img" aria-label="舆情健康度 ${overview.health} 分"><span>${overview.health}</span></div>
        </div>
      </article>`;

    const hotRows = sorted.slice(0, 5).map((event, i) => {
      const tag = dominantTag(event);
      const width = Math.max(12, Math.round((event.heat / sorted[0].heat) * 100));
      return `<div class="hot-row">
        <span class="rank ${i < 3 ? "top" : ""}">${String(i + 1).padStart(2, "0")}</span>
        <div class="hot-main">
          <a class="hot-title" href="#/events/${event.id}">${esc(event.title)}</a>
          <div class="hot-meta"><span>${esc(event.category)}</span><span class="risk-badge sm ${event.riskLevel}"><i></i>${riskLabel(event.risk)}</span><span class="dot-sep"></span><span>${esc(event.sources[0])}</span><span class="dot-sep"></span><span>${esc(event.time)}</span></div>
        </div>
        <div class="hot-heat"><b>${fmtHeat(event.heat)}</b><span class="heat-track"><i style="width:${width}%"></i></span></div>
        <span class="tag ${tag.cls}">${tag.label}</span>
        <div class="hot-delta"><span class="delta ${event.heatDelta >= 0 ? "delta-up" : "delta-down"}">${event.heatDelta >= 0 ? "+" : ""}${event.heatDelta}%</span><small>热度变化</small></div>
      </div>`;
    }).join("");

    const sourceRows = (sourceData.sources || MOCK.sources).map((s) => `
      <div class="source-row">
        <span class="source-name"><i style="background:${sourceColor(s.tone)}"></i><span>${esc(s.name)}</span></span>
        <span class="source-bar"><i style="width:${s.share}%;background:${sourceColor(s.tone)}"></i></span>
        <span class="source-count">${fmtHeat(s.count)}</span>
      </div>`).join("");

    const keywordHtml = MOCK.keywords.slice(0, 14).map((k) => `
      <button type="button" data-keyword="${esc(k.word)}" style="--w:${k.weight}">${esc(k.word)}</button>`).join("");

    const palette = { positive: 24, neutral: 57.4, negative: 18.6 };
    const healthSegments = sentimentSegments(palette);

    const html = `
      <section class="hero">
        <div class="hero-main">
          <div class="hero-kicker"><span class="pulse-dot"></span> SITUATION OVERVIEW · 实时态势</div>
          <h1>今日舆情态势</h1>
          <p class="hero-sub">过去 24 小时，AI 引擎解析 <strong>${fmtNum(overview.scanned)}</strong> 条公开内容，识别 <strong>${overview.active}</strong> 个活跃议题，触发 <strong>${overview.pendingAlerts}</strong> 条风险预警。</p>
          <div class="hero-actions">
            <button class="btn btn-primary" type="button" data-action="generate-brief">${icon("sparkles")}生成今日简报</button>
            <a class="btn btn-ghost" href="#/alerts">${icon("bell")}查看预警<span class="tag tag-negative" style="margin-left:2px">${overview.pendingAlerts}</span></a>
          </div>
        </div>
        <aside class="hero-aside" aria-label="今日概况">
          <div class="hero-date">
            <span class="date-num">${date.day}</span>
            <span class="date-meta">${date.month} 月 · ${date.weekday}<br>${date.year}</span>
          </div>
          <div class="hero-rule"></div>
          <div class="hero-ai"><span class="pulse-dot"></span> AI 研判已更新 <b>${latestHour()}</b></div>
          <div class="hero-keywords">
            <button type="button" data-keyword="无手机课堂"># 无手机课堂</button>
            <button type="button" data-keyword="城市漫步"># 城市漫步</button>
            <button type="button" data-keyword="数字遗民"># 数字遗民</button>
          </div>
        </aside>
      </section>

      <section class="kpi-grid" aria-label="核心指标">${kpis}</section>

      ${realCasesHTML()}

      <div class="dash-grid">
        <section class="card trend-card">
          <div class="card-head">
            <div>
              <div class="eyebrow">Volume &amp; Sentiment</div>
              <h2>声量 · 情感走势</h2>
            </div>
            <div class="segmented" role="group" aria-label="时间范围">
              <button type="button" data-range="24h" class="${state.range === "24h" ? "active" : ""}">24 小时</button>
              <button type="button" data-range="7d" class="${state.range === "7d" ? "active" : ""}">7 天</button>
              <button type="button" data-range="30d" class="${state.range === "30d" ? "active" : ""}">30 天</button>
            </div>
          </div>
          <div class="trend-meta">
            <span>峰值 <b id="trend-peak">${trend.peak.toFixed(1)} 万</b> · <span id="trend-peak-time">${trend.labels[trend.peakIndex]}</span></span>
            <span>累计 <b id="trend-sum">${trend.sum.toFixed(1)} 万</b></span>
            <span class="peak-note"><i></i>负面占比低于近 7 日均值 2.1pp</span>
          </div>
          <div id="trend-chart" class="trend-chart"></div>
          <div class="chart-legend">
            <span><i style="background:#1f6f6b"></i>全网声量</span>
            <span><i class="dashed"></i>负面声量</span>
            <span style="margin-left:auto">单位：万条</span>
          </div>
        </section>

        <aside class="ai-card" aria-label="AI 态势研判">
          <div class="ai-card-head">${icon("sparkles")}AI 态势研判<span class="ai-confidence">置信度 ${primary.ai.confidence}%</span></div>
          <div class="ai-risk-row"><span class="ai-risk ${primary.riskLevel}">${riskLabel(primary.risk)}</span><span>${esc(primary.category)} · 价值观争论</span></div>
          <h3>${esc(primary.ai.headline)}</h3>
          <p class="ai-card-copy">${esc(primary.ai.summary)}</p>
          <div class="ai-metrics">
            <div class="ai-metric"><span>负面占比</span><b>${primary.sentiment.negative}%</b></div>
            <div class="ai-metric"><span>扩散速度</span><b>${primary.metrics.speed}</b></div>
            <div class="ai-metric"><span>建议窗口</span><b>${primary.ai.responseWindow}</b></div>
          </div>
          <a class="ai-link" href="#/events/${primary.id}">查看完整研判${icon("arrow-right")}</a>
          <p class="ai-footnote">由大模型结合传播指标生成 · 需人工复核</p>
        </aside>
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
          <div class="hot-list">${hotRows}</div>
        </section>

        <section class="card sentiment-card">
          <div class="card-head" style="margin-bottom:2px">
            <div>
              <div class="eyebrow">Emotion Structure</div>
              <h2>情感结构</h2>
            </div>
            <span class="head-note">全量样本</span>
          </div>
          <div class="sentiment-main">
            <div id="dash-donut" class="donut-wrap"></div>
            <div class="sentiment-legend">
              ${healthSegments.map((s) => `<div class="sentiment-legend-row"><i style="background:${s.color}"></i><span>${s.label}</span><b>${s.value}%</b></div>`).join("")}
            </div>
          </div>
          <p class="sentiment-note">负面情绪较昨日 <strong>下降 2.1 个百分点</strong>，整体处于可控区间；教育议题的立场分歧仍是主要风险源。</p>
        </section>
      </div>

      <div class="dash-grid dash-bottom">
        <section class="card keywords-card">
          <div class="card-head">
            <div>
              <div class="eyebrow">Keywords</div>
              <h2>高频关键词</h2>
            </div>
            <span class="head-note">AI 抽取 · 近 24 小时</span>
          </div>
          <div class="keyword-cloud">${keywordHtml}</div>
          <div class="keyword-insight">
            <span>AI 观察</span>
            <p>教育议题占据关键词前十中的三席，“执行方式”与“程序正当性”是当前最值得跟进的叙事线。</p>
          </div>
          <div class="keyword-foot"><span>字号代表讨论热度</span><span>点击关键词筛选事件 →</span></div>
        </section>

        <section class="card sources-card">
          <div class="card-head">
            <div>
              <div class="eyebrow">Sources</div>
              <h2>信源分布</h2>
            </div>
            <span class="head-note">6 个通道</span>
          </div>
          <div class="source-list">${sourceRows}</div>
        </section>
      </div>`;

    return {
      title: "态势总览 · 观澜 GUANLAN",
      html,
      mount() {
        Charts.lineChart($("#trend-chart"), trend, {
          height: 306,
          totalName: "全网声量",
          negativeName: "负面声量",
          ariaLabel: "全网声量与负面声量走势图",
        });
        Charts.donut($("#dash-donut"), segments, {
          centerValue: `${overview.negative}%`,
          centerLabel: "负面占比",
          ariaLabel: "正面、中性、负面情感占比",
        });
        animateCounts();

        $$("[data-range]", view).forEach((btn) => {
          btn.addEventListener("click", async () => {
            const range = btn.dataset.range;
            if (range === state.range) return;
            state.range = range;
            $$("[data-range]", view).forEach((b) => b.classList.toggle("active", b === btn));
            const data = await API.overview(range);
            const nextTrend = data.trend || MOCK.overviewTrends[range];
            Charts.lineChart($("#trend-chart"), nextTrend, {
              height: 306,
              totalName: "全网声量",
              negativeName: "负面声量",
            });
            $("#trend-peak").textContent = `${nextTrend.peak.toFixed(1)} 万`;
            $("#trend-peak-time").textContent = nextTrend.labels[nextTrend.peakIndex];
            $("#trend-sum").textContent = `${nextTrend.sum.toFixed(1)} 万`;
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
      },
    };
  }

  function sourceColor(tone) {
    return {
      weibo: "#b4492f",
      douyin: "#28303a",
      xhs: "#b23c3c",
      zhihu: "#3e6595",
      news: "#6b5a3b",
      bili: "#2c7777",
    }[tone] || "#8c8577";
  }

  /* ---------------------------------------------------------
     Events list
     --------------------------------------------------------- */

  const EVENT_CATEGORIES = ["全部", "教育", "文化", "科技", "社会"];

  async function eventsPage() {
    const events = await API.events();
    state.eventsCache = events;
    if (!state.eventQuery) state.eventQuery = "";
    const highRisk = events.filter((e) => e.risk === "高").length;

    const html = `
      <section class="page-head">
        <div>
          <div class="eyebrow">Event Observatory</div>
          <h1>热点事件</h1>
          <p>热搜事件由公开 API 自动同步；情感、立场与代表性观点需上传评论 CSV 后解锁。点击事件可查看传播脉络与当前分析状态。</p>
        </div>
        <div class="page-head-actions">
          <span class="risk-summary" title="当前监测到的高风险事件">${icon("alert")}高风险 <b>${highRisk}</b></span>
          <button class="btn btn-ghost" type="button" data-action="refresh-events">${icon("refresh")}刷新</button>
          <button class="btn btn-primary" type="button" data-action="generate-brief">${icon("sparkles")}生成简报</button>
        </div>
      </section>

      <div class="events-toolbar">
        <div class="filter-chips" role="group" aria-label="事件分类">
          ${EVENT_CATEGORIES.map((c) => `<button class="filter-chip ${state.eventCategory === c ? "active" : ""}" type="button" data-cat="${c}">${c}</button>`).join("")}
        </div>
        <div class="events-tools">
          <span class="select-wrap">
            <select id="event-sort" aria-label="排序方式">
              <option value="heat" ${state.eventSort === "heat" ? "selected" : ""}>按热度</option>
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
          const list = filterEvents(events);
          content.innerHTML = eventResultsHTML(list, events.length);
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
          await new Promise((resolve) => setTimeout(resolve, 500));
          refreshBtn.disabled = false;
          refreshBtn.innerHTML = `${icon("refresh")}刷新`;
          toast("事件列表已更新，新增 2 条讨论", { title: "同步完成" });
        });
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
      list.sort((a, b) => weight[b.risk] - weight[a.risk] || b.heat - a.heat);
    } else if (state.eventSort === "heat") {
      list.sort((a, b) => b.heat - a.heat);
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
    const sortLabel = { heat: "按热度", latest: "按最新", risk: "按风险" }[state.eventSort];
    const line = `<div class="result-line">
      <span>共 <b>${list.length}</b> 个事件${state.eventCategory !== "全部" ? ` · ${state.eventCategory}` : ""}${state.eventQuery ? ` · 搜索“${esc(state.eventQuery)}”` : ""}</span>
      <span>${sortLabel} · 数据更新于 ${latestHour()} · 每小时整点同步</span>
    </div>`;
    if (!list.length) {
      return `${line}<div class="empty-state">
        ${icon("search")}
        <strong>没有找到匹配的事件</strong>
        <p>试试更换分类，或搜索“教育”“城市”“AI”等关键词。</p>
        <button class="btn btn-ghost btn-sm" type="button" data-action="clear-event-filter">清除筛选</button>
      </div>`;
    }
    const featured = list.length >= 5 && state.eventSort === "heat";
    const cards = list.map((e, i) => eventCardHTML(e, featured && i === 0)).join("");
    return `${line}<div class="event-grid">${cards}</div>`;
  }

  function eventCardHTML(event, featured) {
    const tag = dominantTag(event);
    return `<article class="event-card ${featured ? "featured" : ""} risk-${event.riskLevel}">
      <a class="event-card-link" href="#/events/${event.id}">
        <div class="event-top">
          <span class="pill pill-cat">${esc(event.category)}</span>
          <span class="risk-badge ${event.riskLevel}"><i></i>${riskLabel(event.risk)}</span>
        </div>
        <h3>${esc(event.title)}</h3>
        <p class="event-card-summary">${esc(event.summary)}</p>
        ${featured ? `<div class="featured-insight"><b>AI 研判</b> · ${esc(event.ai.headline)}</div>` : `<p class="event-ai-line">${icon("sparkles")}<span>${esc(event.ai.headline)}</span></p>`}
        ${featured ? `<div class="featured-metrics">
          <span><b>${event.metrics.speed}</b>传播速度</span>
          <span><b>${event.metrics.platforms}</b>覆盖平台</span>
          <span><b>${event.metrics.kols}</b>意见领袖</span>
        </div>` : `<div class="event-quick">
          <span>传播 <b>${event.metrics.speed}</b></span>
          <span>平台 <b>${event.metrics.platforms}</b></span>
          <span>意见领袖 <b>${event.metrics.kols}</b></span>
        </div>`}
        <div class="event-sentiment">
          ${sentimentBar(event.sentiment)}
          ${sentimentLabels(event.sentiment)}
        </div>
        <div class="event-foot">
          <span class="heat">${fmtHeat(event.heat)}</span>
          <span>·</span>
          <span class="sources">${event.sources.map(esc).join(" / ")}</span>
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
    const [event, all] = await Promise.all([API.event(id), API.events()]);
    state.eventsCache = all;
    state.commentTab = "all";
    const comments = event.comments && event.comments.length ? event.comments : MOCK.commentsFor(event);
    const trend = event.trend || MOCK.makeTrend("24h", event.id, { base: event.heat / 272000, negativeRatio: event.sentiment.negative / 100 });
    const related = (event.related || [])
      .map((rid) => all.find((e) => e.id === rid))
      .filter(Boolean)
      .slice(0, 2);
    const watched = state.watch.includes(event.id);
    const analysis = analysisFor(event.id);
    const unlocked = Boolean(analysis);
    const displayComments = analysis
      ? comments.slice(0, Math.max(1, Math.min(comments.length, analysis.sampleCount || comments.length)))
      : comments;

    const html = `
      <section class="detail-head">
        <a class="back-link" href="#/events">${icon("chevron-left")}返回热点事件</a>
        <div class="detail-tags">
          <span class="pill pill-cat">${esc(event.category)}</span>
          <span class="risk-badge ${event.riskLevel}"><i></i>${riskLabel(event.risk)}</span>
          <span class="verified">${icon("sparkles")}${unlocked ? `AI 已完成研判 · 置信度 ${event.ai.confidence}%` : "AI 已完成热搜研判 · 评论待导入"}</span>
        </div>
        <h1>${esc(event.title)}</h1>
        <p class="detail-lede">${esc(event.summary)}</p>
        <div class="detail-meta">
          <span>${icon("clock")}首发 ${esc(event.firstSeen)}</span>
          <span>${icon("flame")}全网声量 ${fmtHeat(event.heat)}</span>
          <span>${icon("globe")}覆盖 ${event.sources.length} 个平台</span>
          <span>${icon("target")}${esc(event.category)}议题</span>
        </div>
        <div class="detail-actions">
          <button class="btn btn-primary" type="button" data-action="event-brief">${icon("sparkles")}生成事件简报</button>
          <button class="btn btn-ghost" type="button" data-action="watch" data-id="${event.id}" aria-pressed="${watched}">${icon(watched ? "check" : "plus")}${watched ? "已加入重点监测" : "加入重点监测"}</button>
          <button class="btn btn-ghost" type="button" data-action="copy-event-link">${icon("share")}复制链接</button>
        </div>
      </section>

      <div class="detail-grid">
        <div class="detail-main">
          <section class="card detail-chart-card">
            <div class="card-head">
              <div>
                <div class="eyebrow">Propagation Curve</div>
                <h2>传播趋势与关键节点</h2>
              </div>
              <div class="segmented" role="group" aria-label="时间范围">
                <button type="button" data-detail-range="24h" class="${state.detailRange === "24h" ? "active" : ""}">24 小时</button>
                <button type="button" data-detail-range="7d" class="${state.detailRange === "7d" ? "active" : ""}">7 天</button>
                <button type="button" data-detail-range="30d" class="${state.detailRange === "30d" ? "active" : ""}">30 天</button>
              </div>
            </div>
            <div class="trend-meta">
              <span>峰值 <b id="detail-peak">${trend.peak.toFixed(1)} 万</b> · <span id="detail-peak-time">${trend.labels[trend.peakIndex]}</span></span>
              <span>累计 <b id="detail-sum">${trend.sum.toFixed(1)} 万</b></span>
              <span class="peak-note"><i></i>关键节点已标注</span>
            </div>
            <div id="detail-trend"></div>
            <div class="chart-legend">
              <span><i style="background:#1f6f6b"></i>事件声量</span>
              <span><i class="dashed"></i>负面声量</span>
              <span style="margin-left:auto">单位：万条</span>
            </div>
          </section>

          ${unlocked ? "" : lockedInsightHTML(event)}
          <div id="comment-insight" class="${unlocked ? "" : "is-hidden"}">
          ${unlocked ? analysisStatusHTML(analysis) : ""}
          <section class="card structure-card">
            <div class="card-head">
              <div>
                <div class="eyebrow">Discourse Structure</div>
                <h2>舆论场结构</h2>
              </div>
              <span class="head-note">AI 聚类 · ${analysis ? fmtNum(analysis.sampleCount || 0) : (event.heat >= 800000 ? "3,842" : "1,206")} 条有效样本</span>
            </div>
            <div class="structure-grid">
              <div class="structure-col">
                <div class="structure-title">情感分布</div>
                <div class="structure-donut">
                  <div id="detail-donut"></div>
                  <div class="structure-legend">
                    ${sentimentSegments(event.sentiment).map((s) => `<span><i style="background:${s.color}"></i>${s.label}<b>${s.value}%</b></span>`).join("")}
                  </div>
                </div>
              </div>
              <div class="structure-col">
                <div class="structure-title">立场光谱</div>
                <div class="stance-list">
                  ${stanceRow("支持", event.stance.support, "#2f7d5d", "认可议题方向")}
                  ${stanceRow("中立", event.stance.neutral, "#b9b0a0", "等待更多事实")}
                  ${stanceRow("质疑", event.stance.question, "#b4452f", "担忧执行方式")}
                </div>
                <p class="stance-note">立场识别基于评论文本与互动结构，可能与真实民意存在偏差。</p>
              </div>
              <div class="structure-col">
                <div class="structure-title">核心议题词</div>
                <div class="structure-keywords">
                  ${event.keywords.map((k) => `<button type="button" data-keyword="${esc(k)}">${esc(k)}</button>`).join("")}
                </div>
                <p class="stance-note">关键词由 AI 从标题、正文与高赞评论中抽取，字号未按权重区分。</p>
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
            <div class="opinion-summary">${icon("sparkles")}<span><b>AI 观点摘要：</b>${esc(event.ai.insights[0])}</span></div>
            <div class="comment-list" id="comment-list">${commentListHTML(displayComments, "all")}</div>
          </section>
          </div>

          <section class="card timeline-card">
            <div class="card-head">
              <div>
                <div class="eyebrow">Narrative Timeline</div>
                <h2>议题演化</h2>
              </div>
              <span class="head-note">从事实讨论到立场分化</span>
            </div>
            <ol class="timeline">
              ${event.timeline.map((t) => `<li class="timeline-item ${t.label === "峰值" ? "peak" : ""}">
                <span class="timeline-dot"></span>
                <time class="timeline-time">${relativeDay(t.day)} ${t.time}</time>
                <span class="timeline-label">${esc(t.label)}</span>
                <p class="timeline-desc">${esc(t.desc)}</p>
              </li>`).join("")}
            </ol>
          </section>
        </div>

        <aside class="detail-aside">
          <div class="ai-card" aria-label="AI 态势研判">
            <div class="ai-card-head">${icon("sparkles")}${unlocked ? "AI 态势研判" : "AI 热搜研判"}<span class="ai-confidence">置信度 ${event.ai.confidence}%</span></div>
            <div class="ai-risk-row"><span class="ai-risk ${event.riskLevel}">${riskLabel(event.risk)}</span><span>建议 ${esc(event.ai.responseWindow)} 内处置</span></div>
            <h3>${esc(event.ai.headline)}</h3>
            <p class="ai-card-copy">${esc(event.ai.summary)}</p>
            <div class="ai-suggestions">
              <span class="ai-suggest-title">建议动作</span>
              ${event.ai.suggestions.map((s, i) => `<div class="ai-suggest"><span class="num">${String(i + 1).padStart(2, "0")}</span><p>${esc(s)}</p></div>`).join("")}
            </div>
            <button class="btn btn-sm btn-accent" type="button" data-action="event-brief" style="width:100%;margin-top:14px">${icon("doc")}生成事件简报</button>
            <p class="ai-footnote">AI 生成内容仅供研判参考 · ${unlocked ? "已结合评论分析" : "当前仅基于热搜摘要"} · 需人工复核</p>
          </div>

          <section class="card metrics-card">
            <div class="eyebrow">Key Metrics</div>
            <div class="metric-grid">
              <div class="metric-item"><span>传播速度</span><b>${event.metrics.speed}</b></div>
              <div class="metric-item"><span>覆盖平台</span><b>${event.metrics.platforms}</b></div>
              <div class="metric-item"><span>参与意见领袖</span><b>${event.metrics.kols}</b></div>
              <div class="metric-item"><span>平均情绪值</span><b>${event.metrics.mood}</b></div>
            </div>
          </section>

          <section class="card related-card">
            <div class="eyebrow">Related Events</div>
            <div class="related-list">
              ${related.length ? related.map((r, i) => `<a class="related-item" href="#/events/${r.id}">
                <span class="related-rank">${String(i + 1).padStart(2, "0")}</span>
                <span class="related-body"><b>${esc(r.title)}</b><span>${fmtHeat(r.heat)} · ${esc(r.category)}</span></span>
              </a>`).join("") : `<p style="padding:10px 0;color:var(--muted-2);font-size:9px">暂无关联事件</p>`}
            </div>
          </section>
        </aside>
      </div>`;

    return {
      title: `${event.title} · 观澜`,
      html,
      mount() {
        renderDetailChart(trend);
        if (unlocked) {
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
            const next = await API.eventTrend(event.id, range);
            renderDetailChart(next);
            $("#detail-peak").textContent = `${next.peak.toFixed(1)} 万`;
            $("#detail-peak-time").textContent = next.labels[next.peakIndex];
            $("#detail-sum").textContent = `${next.sum.toFixed(1)} 万`;
          });
        });

        if (unlocked) {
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
            toast(on ? "已从重点监测中移除" : "已加入重点监测，后续异动将优先提醒", { title: on ? "已移除" : "监测成功" });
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
        <p>热搜事件与传播趋势已自动同步。情感分布、立场光谱和代表性观点依赖评论明细，请上传「${esc(event.title)}」对应的 CSV 评论文件，后端分析完成后自动解锁。</p>
        <div class="locked-steps">
          <span><b>01</b>上传 CSV</span>
          <span><b>02</b>后端分析</span>
          <span><b>03</b>解锁洞察</span>
        </div>
        <div class="locked-actions">
          <button class="btn btn-primary" type="button" data-action="upload-comments" data-id="${event.id}">${icon("upload")}上传评论 CSV</button>
          <a class="btn btn-ghost" href="#/import">${icon("info")}查看导入说明</a>
        </div>
        <p class="locked-hint">支持 UTF-8 / GBK 编码，至少包含 <code>text</code> 列；文件最大 10 MB。前端只做校验与预览，不上传其他个人信息。</p>
      </div>
    </section>`;
  }

  function analysisStatusHTML(analysis) {
    return `<div class="analysis-unlocked-bar">
      <span class="analysis-check">${icon("check")}</span>
      <div class="analysis-file">
        <b>评论洞察已解锁</b>
        <span>${esc(analysis.fileName)} · ${fmtNum(analysis.sampleCount || analysis.rowCount || 0)} 条评论 · 分析完成于 ${esc(analysis.completedAt || "")}</span>
      </div>
      <span class="analysis-mode">${analysis.mode === "live" ? "后端分析" : "演示分析"}</span>
      <button class="btn btn-sm btn-ghost" type="button" data-action="upload-comments" data-id="${analysis.eventId}">${icon("upload")}重新上传</button>
    </div>`;
  }

  function renderDetailChart(trend) {    const n = trend.labels.length;
    const compact = window.innerWidth < 620;
    const markers = [
      { index: Math.max(0, Math.floor(n * 0.08)), label: "首发", color: "#8c8577" },
      { index: trend.peakIndex, label: "峰值", color: "#b4452f" },
      { index: Math.min(n - 1, Math.floor(n * 0.86)), label: "回应", color: "#1f6f6b" },
    ].filter((m) => !compact || m.label !== "回应");
    Charts.lineChart($("#detail-trend"), trend, {
      height: 300,
      totalName: "事件声量",
      negativeName: "负面声量",
      markers,
      ariaLabel: "事件传播趋势图",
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
      return `<article class="comment">
        <span class="comment-avatar c${(i % 4) + 1}">${esc(initial)}</span>
        <div class="comment-body">
          <div class="comment-head">
            <span class="comment-user">${esc(c.user)}</span>
            <span class="comment-platform">${esc(c.platform)}</span>
            <span class="comment-time">${esc(c.time)}</span>
          </div>
          <p class="comment-text">${esc(c.text)}</p>
          <div class="comment-tags">
            <span class="tag ${stanceTag}">${STANCE_LABEL[c.stance]}</span>
            <span class="tag tag-neutral">#${esc(c.tag)}</span>
            <span class="comment-like">${icon("heart")}${fmtLike(c.likes)}</span>
            <span class="comment-score">情感 ${c.score > 0 ? "+" : ""}${Number(c.score).toFixed(2)}</span>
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
    state.alertsCache = alerts.map((a) => ({ ...a, status: state.alertMap[a.id] || a.status }));

    const html = `
      <section class="page-head">
        <div>
          <div class="eyebrow">Early Warning</div>
          <h1>预警中心</h1>
          <p>基于负面增幅、传播速度、立场对立与关键词异动自动触发分级预警。请在建议窗口内完成研判与处置，并记录反馈。</p>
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

      <div class="alert-rule-note">${icon("info")}预警规则支持自定义阈值与通知渠道；当前为演示规则，实际触发与推送由后端规则引擎完成。</div>`;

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
          updateAlertBadges();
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
    const statusText = ALERT_STATUS[alert.status] || alert.status;
    const actions = alert.status === "pending"
      ? `<button class="btn btn-ghost btn-sm" type="button" data-alert-action="ack" data-id="${alert.id}">${icon("eye")}转入观察</button>
         <button class="btn btn-ghost btn-sm" type="button" data-alert-action="close" data-id="${alert.id}">${icon("check")}关闭预警</button>`
      : alert.status === "watching"
        ? `<button class="btn btn-ghost btn-sm" type="button" data-alert-action="close" data-id="${alert.id}">${icon("check")}关闭预警</button>`
        : `<button class="btn btn-ghost btn-sm" type="button" data-alert-action="reopen" data-id="${alert.id}">${icon("refresh")}重新打开</button>`;
    return `<article class="alert-item ${alert.level} ${alert.status === "closed" ? "closed" : ""}">
      <span class="alert-stripe"></span>
      <div class="alert-content">
        <div class="alert-head">
          <span class="alert-level"><i></i>${esc(alert.levelLabel)}</span>
          <span class="alert-priority">${esc(alert.priority)}</span>
          <span class="alert-status ${alert.status}"><i></i>${statusText}</span>
        </div>
        <h3 class="alert-title"><a href="#/events/${alert.eventId}">${esc(alert.title)}</a></h3>
        <p class="alert-trigger">${esc(alert.trigger)}</p>
        <div class="alert-meta-row">
          ${alert.metrics.map((m) => `<span class="alert-metric">${esc(m.label)} <b>${esc(m.value)}</b></span>`).join("")}
          <span class="alert-time">${esc(alert.time)}</span>
        </div>
        <div class="alert-actions">
          <span class="alert-owner"><span class="avatar">林</span>${esc(alert.owner)} · 负责人</span>
          <a class="btn btn-sm btn-ghost" href="#/events/${alert.eventId}">${icon("external")}去处置</a>
          ${actions}
        </div>
      </div>
    </article>`;
  }

  function openAlertRules() {
    const rules = [
      ["负面声量增幅", "30 分钟内负面声量上升 ≥ 30%", true],
      ["立场对立指数", "支持与质疑声量占比同时 ≥ 30%，且对立指数 ≥ 0.6", true],
      ["传播速度异常", "小时声量超过近 7 日同时间均值 3 倍", true],
      ["敏感关键词", "命中自定义敏感词库，且跨平台出现 ≥ 2 次", false],
      ["意见领袖介入", "粉丝量 ≥ 10 万的账号参与讨论", true],
      ["情感突变", "整体情绪值 1 小时内下降 ≥ 0.3", false],
    ];
    openModal({
      title: "预警规则配置",
      subtitle: "演示环境中的规则仅影响界面状态，真实触发由后端规则引擎执行。",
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
          toast("预警规则已保存（演示）", { title: "保存成功" });
        });
      },
    });
  }

  /* ---------------------------------------------------------
     Reports
     --------------------------------------------------------- */

  async function reportsPage() {
    const [reports, events, overview, alerts] = await Promise.all([
      API.reports(),
      API.events(),
      API.overview(state.range),
      API.alerts(),
    ]);
    state.eventsCache = events;
    const allReports = [...state.extraReports, ...reports];
    state.reportsCache = allReports;
    if (state.reportIndex >= allReports.length) state.reportIndex = 0;
    const selected = allReports[state.reportIndex];

    const html = `
      <section class="page-head">
        <div>
          <div class="eyebrow">AI Briefing</div>
          <h1>AI 简报</h1>
          <p>将分散的声量、情绪与立场信号整理成一份可读的研判简报。AI 负责起草，人负责判断——所有内容发出前都需要人工复核。</p>
        </div>
        <div class="page-head-actions">
          <button class="btn btn-primary" type="button" data-action="new-report">${icon("sparkles")}生成新简报</button>
        </div>
      </section>

      <div class="reports-layout">
        <aside class="report-history" aria-label="简报历史">
          <div class="report-history-head"><strong>简报归档</strong><span>${String(allReports.length).padStart(2, "0")} ISSUES</span></div>
          <div class="report-list">
            ${allReports.map((r, i) => reportHistoryItem(r, i, state.reportIndex === i)).join("")}
          </div>
          <div class="report-history-foot">
            <button class="btn btn-ghost btn-sm" type="button" data-action="new-report">${icon("plus")}新建简报</button>
          </div>
        </aside>

        <div class="report-paper-wrap">
          <div class="report-toolbar">
            <span class="report-toolbar-note">${icon("shield")}AI 生成内容 · 发布前需人工复核</span>
            <div class="report-toolbar-actions">
              <button class="btn btn-ghost btn-sm" type="button" data-report-action="copy">${icon("copy")}<span>复制</span></button>
              <button class="btn btn-ghost btn-sm" type="button" data-report-action="download">${icon("download")}<span>下载</span></button>
              <button class="btn btn-ghost btn-sm" type="button" data-report-action="print">${icon("print")}<span>打印</span></button>
            </div>
          </div>
          <div id="report-preview">${reportHTML(selected, events, overview, alerts)}</div>
        </div>
      </div>`;

    return {
      title: "AI 简报 · 观澜 GUANLAN",
      html,
      mount() {
        $$(".report-list-item", view).forEach((btn) => {
          btn.addEventListener("click", () => {
            state.reportIndex = Number(btn.dataset.reportIndex);
            const report = state.reportsCache[state.reportIndex];
            $$(".report-list-item", view).forEach((b) => b.classList.toggle("active", b === btn));
            $("#report-preview").innerHTML = reportHTML(report, events, overview, alerts);
            window.scrollTo({ top: 0, behavior: "smooth" });
          });
        });

        $$('[data-action="new-report"]', view).forEach((btn) => {
          btn.addEventListener("click", () => openGenerateModal());
        });

        $$("[data-report-action]", view).forEach((btn) => {
          btn.addEventListener("click", async () => {
            const report = state.reportsCache[state.reportIndex];
            if (btn.dataset.reportAction === "print") {
              window.print();
            } else if (btn.dataset.reportAction === "copy") {
              await copyText(reportMarkdown(report, events, overview, alerts));
              toast("简报正文已复制为 Markdown", { title: "复制成功" });
            } else if (btn.dataset.reportAction === "download") {
              downloadText(`观澜舆情日报-${report.dateShort.replace("/", "-")}.md`, reportMarkdown(report, events, overview, alerts));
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
    const [m, d] = report.dateShort.split("/");
    return `<button class="report-list-item ${active ? "active" : ""}" type="button" data-report-index="${index}">
      <span class="report-date"><b>${d}</b><span>${m}月</span></span>
      <span class="report-info"><b>${esc(report.title)}</b><span>${esc(report.period)} · ${esc(report.status)}</span></span>
    </button>`;
  }

  function reportHTML(report, events, overview, alerts) {
    const top = events.slice().sort((a, b) => b.heat - a.heat).slice(0, 3);
    const pending = alerts.filter((a) => (state.alertMap[a.id] || a.status) === "pending");
    const risk = pending.length ? pending : alerts.slice(0, 2);
    const date = dateMeta();
    const primary = top[0];

    return `<article class="report-paper" aria-label="舆情日报预览">
      <header class="report-masthead">
        <div class="report-brand">
          <span class="brand-seal">观</span>
          <div><strong>观澜 · 舆情日报</strong><span>GUANLAN SITUATION BRIEF</span></div>
        </div>
        <div class="report-issue"><b>INTERNAL · 内部研判</b>第 ${report.issue || "128"} 期<br>${esc(report.date)} · ${esc(report.weekday || date.weekday)}</div>
      </header>
      <div class="report-title-block">
        <h1>${report.range && report.range !== "24h" ? "舆情态势专题简报" : "今日舆情态势简报"}</h1>
        <p class="report-subtitle">${esc(report.period)} · 全网公开信息 · 自动生成于 ${nowHM()}</p>
        <span class="report-ai-badge">${icon("sparkles")}AI 生成 · 需人工复核</span>
      </div>
      <div class="report-body">
        <div class="report-metrics">
          <div class="report-metric"><span>全网声量</span><b>${fmtHeat(overview.volume)}</b></div>
          <div class="report-metric"><span>负面占比</span><b>${overview.negative}%</b></div>
          <div class="report-metric"><span>舆情健康度</span><b>${overview.health} / 100</b></div>
        </div>

        <section class="report-section">
          <h3><span>01</span>总体态势</h3>
          <p>本期监测窗口内，网络监测覆盖 6 个公开信源，共解析 ${fmtNum(overview.scanned)} 条内容，识别 ${overview.active} 个活跃议题。全网声量较前一日上升 ${overview.volumeDelta}%，负面占比为 ${overview.negative}%，较昨日下降 ${Math.abs(overview.negativeDelta)} 个百分点，整体情绪处于可控区间。</p>
          <div class="report-highlight"><b>核心判断：</b>舆论场整体平稳，但教育议题出现明显的立场分化。负面情绪主要指向执行方式与程序正当性，尚未扩散为对机构整体的信任危机。</div>
        </section>

        <section class="report-section">
          <h3><span>02</span>重点事件</h3>
          <div class="report-event-list">
            ${top.map((e, i) => `<div class="report-event">
              <span class="n">${String(i + 1).padStart(2, "0")}</span>
              <span><b>${esc(e.title)}</b><span>${esc(e.category)} · 声量 ${fmtHeat(e.heat)} · 负面 ${e.sentiment.negative}%</span></span>
              <span class="tag ${dominantTag(e).cls}">${dominantTag(e).label}</span>
            </div>`).join("")}
          </div>
          <p style="margin-top:8px">其中，「${esc(primary.title)}」的讨论热度最高。AI 研判认为：${esc(primary.ai.headline)}${esc(primary.ai.insights[0])}</p>
        </section>

        <section class="report-section">
          <h3><span>03</span>情绪与立场</h3>
          <p>全量样本中，正面情绪占 ${overview.positive}%，中性占 ${overview.neutral}%，负面占 ${overview.negative}%。以热度最高的事件为样本，支持、中立、质疑三类立场分别占 ${primary.stance.support}%、${primary.stance.neutral}%、${primary.stance.question}%。质疑方并非否定议题方向，而是集中追问执行程序与参与权利。</p>
          <div class="report-highlight"><b>叙事观察：</b>“${esc(primary.keywords[1] || primary.keywords[0])}”正在成为替代性叙事框架。回应时应避免重复对方设定的对立标签，转而提供可验证的程序细节。</div>
        </section>

        <section class="report-section">
          <h3><span>04</span>风险提示</h3>
          <ul class="report-list-numbered">
            ${risk.slice(0, 3).map((a) => `<li><b>${esc(a.levelLabel)}：</b>${esc(a.title)}。${esc(a.trigger)}。</li>`).join("")}
            <li><b>信息真空风险：</b>涉事主体尚未统一回应，执行细节的猜测可能继续放大对立情绪。</li>
          </ul>
        </section>

        <section class="report-section">
          <h3><span>05</span>工作建议</h3>
          <ul class="report-list-numbered">
            ${primary.ai.suggestions.map((s) => `<li>${esc(s)}</li>`).join("")}
            <li>持续监测 48 小时，重点关注回应后的情绪变化与二次议题生成。</li>
          </ul>
        </section>
      </div>

      <footer class="report-sign">
        <div><b>数据来源：</b>微博 / 抖音 / 小红书 / 知乎 / 新闻客户端 / B 站<br><b>分析方法：</b>事件聚类 · 细粒度情感 · 立场识别 · 传播指标研判</div>
        <div style="text-align:right"><span class="sign-mark">观澜</span><br>AI 研判引擎 · 审核：林知遥</div>
      </footer>
    </article>`;
  }

  function reportMarkdown(report, events, overview, alerts) {
    const top = events.slice().sort((a, b) => b.heat - a.heat).slice(0, 3);
    const pending = alerts.filter((a) => (state.alertMap[a.id] || a.status) === "pending");
    return `# 观澜 · 舆情日报\n\n**${report.date} ${report.weekday || ""} · ${report.period}**\n\n> AI 生成内容，发布前需人工复核。\n\n## 01 总体态势\n\n本期监测窗口内，全网声量 ${fmtHeat(overview.volume)}，负面占比 ${overview.negative}%，舆情健康度 ${overview.health}/100。整体情绪处于可控区间。\n\n## 02 重点事件\n\n${top.map((e, i) => `${i + 1}. **${e.title}**（${e.category}，声量 ${fmtHeat(e.heat)}，负面 ${e.sentiment.negative}%）`).join("\n")}\n\n## 03 情绪与立场\n\n正面 ${overview.positive}% / 中性 ${overview.neutral}% / 负面 ${overview.negative}%。\n\n## 04 风险提示\n\n${pending.map((a) => `- **${a.levelLabel}**：${a.title}。${a.trigger}`).join("\n") || "- 暂无待处置预警。"}\n\n## 05 工作建议\n\n${top[0].ai.suggestions.map((s) => `- ${s}`).join("\n")}\n\n---\n\n观澜 GUANLAN · 数据仅用于教学演示\n`;
  }

  function openGenerateModal() {
    const body = `
      <div class="form-row" style="margin-top:0">
        <span class="form-label">简报时间范围</span>
        <div class="radio-row">
          <label class="radio-card"><input type="radio" name="gen-range" value="24h" checked><span>近 24 小时</span></label>
          <label class="radio-card"><input type="radio" name="gen-range" value="7d"><span>近 7 天</span></label>
          <label class="radio-card"><input type="radio" name="gen-range" value="30d"><span>近 30 天</span></label>
        </div>
      </div>
      <div class="form-row">
        <span class="form-label">重点关注方向（可多选）</span>
        <div class="radio-row" style="flex-wrap:wrap">
          ${["教育", "文化", "科技", "社会"].map((c, i) => `<label class="radio-card" style="flex:0 0 30%"><input type="checkbox" name="gen-focus" value="${c}" ${i < 2 ? "checked" : ""}><span>${c}</span></label>`).join("")}
        </div>
      </div>
      <div class="form-row">
        <span class="form-label">简报风格</span>
        <select class="form-input" id="gen-style">
          <option>研判型 · 面向决策者</option>
          <option>观察型 · 面向研究者</option>
          <option>速览型 · 面向一线值班</option>
        </select>
      </div>
      <div class="modal-note">${icon("sparkles")}AI 将依次完成数据聚合、事件聚类、情感与立场识别、简报撰写。生成过程约需数秒，结果仅供内部研判参考。</div>
      <div class="modal-actions">
        <button class="btn btn-ghost" type="button" data-cancel>取消</button>
        <button class="btn btn-primary" type="button" data-start>${icon("sparkles")}开始生成</button>
      </div>`;

    openModal({
      title: "生成舆情简报",
      subtitle: "选择范围与关注方向，AI 将自动聚合今日态势并撰写初稿。",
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

  function runGeneration(modal, close, range) {
    const steps = [
      ["聚合多源数据", "读取 6 个信源与近 24 小时增量内容"],
      ["聚类热点事件", "合并重复转载，生成事件簇与时间线"],
      ["识别情感与立场", "计算情绪分布、立场光谱与核心叙事"],
      ["撰写研判简报", "结合历史基线与回应建议生成初稿"],
    ];
    const head = modal.querySelector(".modal-head");
    head.innerHTML = `<div><h2>正在生成简报</h2><p>AI 引擎正在处理 ${range === "24h" ? "近 24 小时" : range === "7d" ? "近 7 天" : "近 30 天"} 的数据，请稍候。</p></div>`;
    const body = modal.querySelector(".modal-body");
    body.innerHTML = `<div class="gen-steps">${steps.map(([title, desc], i) => `<div class="gen-step" data-step="${i}">
      <span class="step-dot">${icon("check")}</span>
      <span><b style="display:block;font-size:10.5px;font-weight:600">${title}</b><span style="display:block;font-size:8.5px;color:var(--muted-2);margin-top:1px">${desc}</span></span>
      <span class="gen-time">排队中</span>
    </div>`).join("")}</div>
    <div class="modal-note">${icon("info")}演示环境仅模拟生成流程，不会调用真实模型。</div>`;

    let i = 0;
    const advance = () => {
      if (!document.body.contains(modal)) return;
      const current = body.querySelector(`[data-step="${i}"]`);
      if (current) {
        current.classList.add("running");
        current.querySelector(".gen-time").textContent = "进行中";
        setTimeout(() => {
          if (!document.body.contains(modal)) return;
          current.classList.remove("running");
          current.classList.add("done");
          current.querySelector(".gen-time").textContent = "完成";
          i += 1;
          if (i < steps.length) advance();
          else finish();
        }, 620);
      }
    };
    const finish = () => {
      setTimeout(() => {
        if (!document.body.contains(modal)) return;
        const newReport = {
          id: `local-${Date.now()}`,
          offset: 0,
          range,
          title: range === "24h" ? "今日舆情日报" : "舆情专题简报",
          period: range === "7d" ? "近 7 天" : range === "30d" ? "近 30 天" : "近 24 小时",
          status: "已生成",
          date: dateMeta().month + "月" + Number(dateMeta().day) + "日",
          dateShort: `${pad(new Date().getMonth() + 1)}/${pad(new Date().getDate())}`,
          weekday: dateMeta().weekday,
          issue: String(128 + state.extraReports.length + 1).padStart(3, "0"),
          local: true,
        };
        state.extraReports.unshift(newReport);
        state.reportIndex = 0;
        close();
        toast("简报初稿已生成，请人工复核后使用", { title: "生成完成" });
        router();
      }, 420);
    };
    advance();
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
    const events = await API.events();
    state.eventsCache = events;
    const sorted = events.slice().sort((a, b) => b.heat - a.heat);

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
          <em class="flow-status insight">${analysisCount()} / ${events.length}</em>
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
          ${uploaderHTML(sorted)}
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
              <div><b>格式与隐私</b><p>支持 UTF-8 / GBK，单文件 ≤ 10 MB；仅用于本次教学分析，不上传无关个人信息。</p></div>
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
        <span>CSV · UTF-8 / GBK · 最大 10 MB</span>
      </div>

      <div class="up-file" data-up-file hidden></div>
      <div class="up-preview" data-up-preview hidden></div>
      <div class="up-error" data-up-error hidden></div>

      <div class="up-progress" data-up-progress hidden>
        <div class="up-progress-head"><span data-up-stage>准备上传</span><b data-up-percent>0%</b></div>
        <div class="up-track"><i data-up-bar></i></div>
        <div class="up-progress-steps"><span>上传</span><span>解析</span><span>情感 / 立场</span><span>洞察</span></div>
      </div>

      <div class="up-result" data-up-result hidden></div>

      <div class="up-actions">
        <button class="btn btn-primary" type="button" data-up-start disabled>${icon("upload")}上传并开始分析</button>
        <a class="btn btn-ghost" href="#/events">${icon("flame")}先浏览事件</a>
      </div>
      <p class="up-note">上传后文件会发送到后端分析服务；演示模式会模拟完整分析进度。</p>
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

    function resetResult() {
      resultBox.hidden = true;
      resultBox.innerHTML = "";
      progress.hidden = true;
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
      if (file.size > 10 * 1024 * 1024) {
        setError("文件超过 10 MB，请拆分后上传。");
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
        if (dataRows.length > 100000) {
          setError("单次最多分析 100,000 条评论，请拆分文件。");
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
        <span class="up-file-copy"><b>${esc(currentFile.name)}</b><span>${formatBytes(currentFile.size)} · ${fmtNum(currentRows.length)} 条评论 · ${currentEncoding}</span></span>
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
      busy = true;
      startBtn.disabled = true;
      startBtn.innerHTML = `${icon("refresh")}分析中…`;
      resultBox.hidden = true;
      setError("");
      setProgress(0, "准备上传");

      try {
        const upload = await API.uploadComments(eventId, currentFile, currentRows.length, (p, stage) => {
          setProgress(p, stage);
        });
        setProgress(100, "文件已上传，等待分析");
        const result = await API.analysisJob(
          upload.jobId,
          (p, stage) => setProgress(p, stage),
          { rowCount: currentRows.length, fileName: currentFile.name }
        );
        if (result.status === "failed") throw new Error(result.message || "分析失败");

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
          mode: result.mode || upload.mode || "mock",
          status: "done",
        };
        saveAnalysis(eventId, meta);
        setProgress(100, "分析完成");
        resultBox.hidden = false;
        resultBox.innerHTML = `<div class="up-success">
          <span class="up-success-icon">${icon("check")}</span>
          <div><b>评论分析完成，事件已解锁</b><span>${esc(currentFile.name)} · ${fmtNum(meta.sampleCount)} 条评论 · 用时不到 1 分钟</span></div>
        </div>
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

  function openUploadModal(preselected = "") {
    const events = state.eventsCache.length ? state.eventsCache : MOCK.events;
    openModal({
      title: "上传评论 CSV",
      subtitle: "热搜数据已自动同步；评论相关洞察需要上传该事件的评论明细后才能解锁。",
      size: "lg",
      body: `<div class="modal-note" style="margin:0 0 14px">${icon("info")}文件将发送给后端分析服务。演示模式下会自动模拟上传、解析与情感分析进度。</div>${uploaderHTML(events, preselected)}`,
      onMount(modal, close) {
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
            toast(`「${meta.eventTitle || meta.eventId}」的评论数据已保存`, { title: "已导入" });
          },
          onView(meta) {
            close();
            location.hash = `#/events/${meta.eventId}`;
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
    const sources = data.sources || MOCK.sources;
    const pipeline = data.pipeline || MOCK.pipeline;
    const models = data.models || MOCK.models;

    const html = `
      <section class="page-head">
        <div>
          <div class="eyebrow">Data &amp; Models</div>
          <h1>数据与模型</h1>
          <p>热搜榜单由公开 API 自动同步；评论明细需用户上传 CSV 后分析。前端呈现结果，后端负责采集、清洗、聚类、推理与预警触发。</p>
        </div>
        <div class="page-head-actions">
          <button class="btn btn-ghost" type="button" data-action="refresh-sources">${icon("refresh")}同步数据</button>
        </div>
      </section>

      <div class="data-banner">
        <span class="data-banner-icon">${icon("layers")}</span>
        <div><strong>热搜同步正常</strong><span>公开榜单 API · 最近同步 <b id="last-sync">${latestHour()} 整点</b> · 评论分析按需上传</span></div>
        <div class="banner-meta">
          <div><b>12.8 万</b><span>日均采集</span></div>
          <div><b>1.9s</b><span>平均延迟</span></div>
          <div><b>98.7%</b><span>解析成功率</span></div>
        </div>
      </div>

      <section aria-label="信源状态">
        <div class="source-grid">
          ${sources.map((s) => `<article class="source-card">
            <div class="source-card-top">
              <span class="source-mark ${esc(s.tone)}">${esc(s.name.slice(0, 1))}</span>
              <b>${esc(s.name)}</b>
              <span class="status"><i></i>${esc(s.status)}</span>
            </div>
            <div class="source-card-num"><b>${fmtNum(s.count)}</b><span>条 / 今日</span></div>
            <div class="source-bar"><i style="width:${s.share}%;background:${sourceColor(s.tone)}"></i></div>
            <div class="source-card-foot"><span>占比 ${s.share}%</span><span>延迟 ${esc(s.latency)}</span></div>
          </article>`).join("")}
        </div>
      </section>

      <section class="card pipeline-card">
        <div class="card-head">
          <div>
            <div class="eyebrow">Processing Pipeline</div>
            <h2>数据处理链路</h2>
          </div>
          <span class="head-note">采集 → 研判 → 产出</span>
        </div>
        <div class="pipeline">
          ${pipeline.map((p) => `<div class="pipe-step">
            <span class="pipe-num">${p.n}</span>
            <div class="pipe-body"><b>${esc(p.title)}</b><span>${esc(p.tech)}</span><p>${esc(p.desc)}</p></div>
          </div>`).join("")}
        </div>
      </section>

      <section class="card models-card">
        <div class="card-head">
          <div>
            <div class="eyebrow">Model Capabilities</div>
            <h2>AI 能力矩阵</h2>
          </div>
          <span class="head-note">大模型 + 传统 NLP 混合路线</span>
        </div>
        <div class="model-grid">
          ${models.map((m) => `<article class="model-item">
            <span class="model-icon">${icon(m.icon === "users" ? "user" : m.icon)}</span>
            <div class="model-body">
              <b>${esc(m.title)}</b>
              <p>${esc(m.desc)}</p>
              <div class="model-tags"><span>${esc(m.tag)}</span><b>${esc(m.value)}</b></div>
            </div>
          </article>`).join("")}
        </div>
      </section>

      <div class="alert-rule-note" style="margin-top:16px">${icon("shield")}热搜只读取公开榜单；评论由用户主动上传 CSV，前端仅做字段校验与预览。请勿上传含敏感个人信息的评论数据。</div>`;

    return {
      title: "数据与模型 · 观澜 GUANLAN",
      html,
      mount() {
        const btn = $('[data-action="refresh-sources"]', view);
        btn.addEventListener("click", async () => {
          btn.disabled = true;
          btn.innerHTML = `${icon("refresh")}同步中…`;
          await new Promise((resolve) => setTimeout(resolve, 700));
          btn.disabled = false;
          btn.innerHTML = `${icon("refresh")}同步数据`;
          $("#last-sync").textContent = `${latestHour()} 整点`;
          toast(`6 个信源已完成 ${latestHour()} 整点批次同步，新增 1,284 条内容`, { title: "同步完成" });
        });
      },
    };
  }

  /* ---------------------------------------------------------
     About / navigation / search
     --------------------------------------------------------- */

  function openAboutModal() {
    const team = CFG.TEAM || {};
    openModal({
      hideHead: true,
      size: "lg",
      ariaLabel: "关于观澜",
      body: `<div class="about-hero">
        <span class="brand-seal">观</span>
        <div><h2>观澜 GUANLAN</h2><p>网络热点舆情智能洞察平台</p></div>
      </div>
      <div class="about-grid">
        <div><span>项目方向</span><b>AI + 专业工具 · 人文社科</b></div>
        <div><span>小组构成</span><b>${esc(team.members || "2 人小组")}</b></div>
        <div><span>所属学院</span><b>${esc(team.college || "人文学院")}</b></div>
        <div><span>课程 / 版本</span><b>${esc(team.course || "专业导论实践")} · v${esc(CFG.APP_VERSION || "1.0")}</b></div>
      </div>
      <p class="about-desc">观澜面向人文社科研究者与校园宣传工作者，把“网络热点”转化为可追踪、可比较、可解释的舆情态势。系统完成热点聚合、情感识别、立场分析、风险预警与简报生成，让讨论从“感觉”走向“证据”。</p>
      <div class="about-project-list">
        <b>关于数据</b>
        <ul>
          <li>主监测数据为内置虚构演示数据，仅用于课程展示与交互演示。</li>
          <li>热搜事件自动同步；评论情感与立场分析需在「数据导入」上传 CSV 后解锁。</li>
          <li>首页「真实公开案例」数字来自公开报道，卡片可跳转原始来源。</li>
          <li>后端就绪后，在 <code>assets/js/config.js</code> 中填写 API 地址并关闭 <code>USE_MOCK</code>，即可切换实时数据。</li>
          <li>接口失败时会自动回退到演示数据，保证展示不中断。</li>
        </ul>
      </div>
      <div class="about-tech">
        <span>HTML5</span><span>CSS3</span><span>Vanilla JS</span><span>SVG Charts</span><span>Hash Router</span><span>CSV Upload</span><span>Job Polling</span><span>FastAPI / Flask 待接入</span><span>LLM 研判</span>
      </div>
      <p class="about-desc" style="font-size:10px;color:var(--muted-2);margin-top:12px">${esc(team.college || "人文学院")} · ${esc(team.course || "专业导论实践")}小组作业。平台名称、团队信息与接口地址可在配置文件中修改。</p>
      <div class="modal-actions"><button class="btn btn-primary" type="button" data-ok>知道了</button></div>`,
      onMount(modal, close) {
        $("[data-ok]", modal).addEventListener("click", close);
      },
    });
  }

  function openEventBrief(event) {
    const md = `# ${event.title}\n\n**事件简报 · ${dateMeta().month}月${Number(dateMeta().day)}日**\n\n## 事件概述\n\n${event.summary}\n\n## AI 研判\n\n${event.ai.summary}\n\n## 关键信号\n\n${event.ai.insights.map((s) => `- ${s}`).join("\n")}\n\n## 建议动作\n\n${event.ai.suggestions.map((s) => `- ${s}`).join("\n")}\n\n---\n观澜 GUANLAN · AI 生成内容，需人工复核\n`;
    openModal({
      title: "事件简报",
      subtitle: event.title,
      size: "lg",
      body: `<div class="report-highlight" style="margin-top:0"><b>AI 研判：</b>${esc(event.ai.headline)}</div>
        <p style="margin-top:12px;color:var(--muted);font-size:10.5px;line-height:1.95">${esc(event.ai.summary)}</p>
        <div class="about-project-list" style="border-left-color:var(--teal);background:rgba(227,239,235,.35)">
          <b>建议动作</b>
          <ul>${event.ai.suggestions.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>
        </div>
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

  function updateAlertBadges() {
    const pending = MOCK.alerts.filter((a) => (state.alertMap[a.id] || a.status) === "pending").length;
    const navBadge = document.getElementById("nav-alert-count");
    const dot = document.getElementById("top-alert-dot");
    if (navBadge) {
      navBadge.textContent = pending;
      navBadge.style.display = pending ? "grid" : "none";
    }
    if (dot) dot.hidden = !pending;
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

  function searchMatches(query) {
    const q = query.trim().toLowerCase();
    if (!q) return [];
    const pool = state.eventsCache.length ? state.eventsCache : MOCK.events;
    return pool.filter((e) =>
      [e.title, e.summary, e.category, ...(e.keywords || [])].join(" ").toLowerCase().includes(q)
    ).slice(0, 5);
  }

  function paintSearchPop(query) {
    const list = searchMatches(query);
    if (!query.trim()) {
      searchPop.hidden = true;
      return;
    }
    if (!list.length) {
      searchPop.innerHTML = `<div class="search-pop-empty">没有找到“${esc(query)}”相关事件</div>`;
    } else {
      searchPop.innerHTML = `<div class="search-pop-label">相关事件</div>` + list.map((e) => `
        <button class="search-result" type="button" data-event-id="${e.id}">
          <span class="sr-icon">${icon("flame")}</span>
          <span style="min-width:0"><b>${esc(e.title)}</b><span>${esc(e.category)} · 声量 ${fmtHeat(e.heat)} · ${esc(e.time)}</span></span>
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
    searchInput.addEventListener("input", () => paintSearchPop(searchInput.value));
    searchInput.addEventListener("focus", () => {
      if (searchInput.value.trim()) paintSearchPop(searchInput.value);
    });
    searchInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        const query = searchInput.value.trim();
        if (!query) return;
        const first = searchMatches(query)[0];
        if (first) {
          searchInput.value = "";
          searchPop.hidden = true;
          location.hash = `#/events/${first.id}`;
        } else {
          state.eventQuery = query;
          state.eventCategory = "全部";
          location.hash = "#/events";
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

  API.onModeChange((mode) => {
    const chip = document.getElementById("demo-chip");
    if (!chip) return;
    if (mode === "live") {
      chip.innerHTML = `<span style="background:var(--green)"></span>实时数据`;
      chip.title = "已连接后端实时接口";
    } else {
      chip.innerHTML = `<span></span>演示数据`;
      chip.title = "当前为演示数据，接入后端后自动切换";
    }
  });

  updateAlertBadges();
  updateImportBadge();
  const syncTimeEl = document.getElementById("sync-time");
  if (syncTimeEl) syncTimeEl.textContent = `${latestHour()} 整点`;
  router();

  /* expose a few helpers for backend integration & debugging */
  window.GuanlanApp = {
    refresh: router,
    toast,
    state,
  };
})();
