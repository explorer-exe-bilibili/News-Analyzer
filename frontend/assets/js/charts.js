/* 观澜 GUANLAN · 轻量 SVG 图表（无第三方依赖） */
(function () {
  "use strict";

  let uid = 0;

  const clamp = (v, min, max) => Math.min(max, Math.max(min, v));

  function smoothPath(pts) {
    if (!pts.length) return "";
    if (pts.length === 1) return `M${pts[0].x},${pts[0].y}`;
    let d = `M${pts[0].x.toFixed(2)},${pts[0].y.toFixed(2)}`;
    for (let i = 0; i < pts.length - 1; i++) {
      const p0 = pts[i - 1] || pts[i];
      const p1 = pts[i];
      const p2 = pts[i + 1];
      const p3 = pts[i + 2] || p2;
      const cp1x = p1.x + (p2.x - p0.x) / 6;
      const cp1y = p1.y + (p2.y - p0.y) / 6;
      const cp2x = p2.x - (p3.x - p1.x) / 6;
      const cp2y = p2.y - (p3.y - p1.y) / 6;
      d += ` C${cp1x.toFixed(2)},${cp1y.toFixed(2)} ${cp2x.toFixed(2)},${cp2y.toFixed(2)} ${p2.x.toFixed(2)},${p2.y.toFixed(2)}`;
    }
    return d;
  }

  function niceMax(value) {
    if (!value || value <= 0) return 10;
    const mag = Math.pow(10, Math.floor(Math.log10(value)));
    const norm = value / mag;
    const steps = [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10];
    const step = steps.find((s) => norm <= s) || 10;
    return step * mag;
  }

  function formatAxis(v) {
    if (v >= 1000) return (v / 1000).toFixed(v % 1000 === 0 ? 0 : 1) + "k";
    if (v >= 100) return String(Math.round(v));
    if (v >= 10) return String(Math.round(v * 10) / 10);
    return String(Math.round(v * 10) / 10);
  }

  /**
   * 声量走势图
   * @param {HTMLElement} el 容器
   * @param {{labels:string[], total:number[], negative:number[]}} data
   */
  function lineChart(el, data, opts = {}) {
    if (!el || !data) return;
    const width = Math.max(320, Math.round(el.clientWidth || 920));
    const height = opts.height || (width < 520 ? 240 : 300);
    const pad = { l: 44, r: 14, t: 24, b: 32 };
    const plotW = width - pad.l - pad.r;
    const plotH = height - pad.t - pad.b;
    const n = data.labels.length;
    const totalColor = opts.totalColor || "#1f6f6b";
    const negativeColor = opts.negativeColor || "#c4452c";
    const gid = `gl-grad-${++uid}`;
    const hasNegative = opts.negativeSeries === true && Array.isArray(data.negative) && data.negative.length === n;
    const unit = opts.unit || "条";
    const formatValue = (v) => `${Math.round(Number(v) || 0).toLocaleString("zh-CN")} ${unit}`;
    const values = hasNegative ? data.total.concat(data.negative) : data.total;
    const max = niceMax(Math.max(...values) * 1.08);

    const xAt = (i) => pad.l + (n <= 1 ? plotW / 2 : (i / (n - 1)) * plotW);
    const yAt = (v) => pad.t + (1 - v / max) * plotH;

    const totalPts = data.total.map((v, i) => ({ x: xAt(i), y: yAt(v) }));
    const negPts = hasNegative ? data.negative.map((v, i) => ({ x: xAt(i), y: yAt(v) })) : [];
    const totalPath = smoothPath(totalPts);
    const negPath = hasNegative ? smoothPath(negPts) : "";
    const areaPath = `${totalPath} L${xAt(n - 1).toFixed(2)},${(pad.t + plotH).toFixed(2)} L${pad.l.toFixed(2)},${(pad.t + plotH).toFixed(2)} Z`;

    const ticks = 4;
    let grid = "";
    for (let i = 0; i <= ticks; i++) {
      const y = pad.t + (plotH / ticks) * i;
      const val = max - (max / ticks) * i;
      grid += `<line class="grid-line" x1="${pad.l}" y1="${y}" x2="${width - pad.r}" y2="${y}"/>`;
      grid += `<text class="axis-text axis-y" x="${pad.l - 10}" y="${y + 4}" text-anchor="end">${formatAxis(val)}</text>`;
    }

    const labelStep = Math.max(1, Math.ceil(n / 6));
    const labelIndices = [];
    for (let i = 0; i < n; i += labelStep) labelIndices.push(i);
    if (labelIndices[labelIndices.length - 1] !== n - 1) {
      const prev = labelIndices[labelIndices.length - 1];
      if (xAt(n - 1) - xAt(prev) >= 54) labelIndices.push(n - 1);
    }
    let xLabels = "";
    labelIndices.forEach((i) => {
      const anchor = i === 0 ? "start" : i === n - 1 ? "end" : "middle";
      xLabels += `<text class="axis-text" x="${xAt(i)}" y="${height - 11}" text-anchor="${anchor}">${data.labels[i]}</text>`;
    });

    let markers = "";
    (opts.markers || []).forEach((m) => {
      const idx = clamp(m.index, 0, n - 1);
      const x = xAt(idx);
      const y = yAt(data.total[idx]);
      const labelW = m.label.length * 12 + 18;
      let lx = x - labelW / 2;
      lx = clamp(lx, pad.l + 2, width - pad.r - labelW - 2);
      markers += `<g class="chart-marker">
        <line x1="${x}" y1="${pad.t + 6}" x2="${x}" y2="${pad.t + plotH}" stroke="${m.color || "#8c8577"}" stroke-dasharray="3 5" stroke-width="1"/>
        <circle cx="${x}" cy="${y}" r="4.2" fill="#fff" stroke="${m.color || "#8c8577"}" stroke-width="2"/>
        <rect x="${lx}" y="${pad.t - 2}" width="${labelW}" height="22" rx="11" fill="#fff" stroke="rgba(16,28,44,.12)"/>
        <text x="${lx + labelW / 2}" y="${pad.t + 13}" text-anchor="middle" class="marker-text" fill="${m.color || "#5f5a50"}">${m.label}</text>
      </g>`;
    });

    el.innerHTML = `
      <div class="chart-canvas">
        <svg viewBox="0 0 ${width} ${height}" class="line-svg" role="img" aria-label="${opts.ariaLabel || "监测声量走势图"}">
          <defs>
            <linearGradient id="${gid}" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="${totalColor}" stop-opacity=".20"/>
              <stop offset="70%" stop-color="${totalColor}" stop-opacity=".045"/>
              <stop offset="100%" stop-color="${totalColor}" stop-opacity="0"/>
            </linearGradient>
          </defs>
          <g class="chart-grid">${grid}</g>
          <g class="chart-x">${xLabels}</g>
          <path class="chart-area" d="${areaPath}" fill="url(#${gid})"/>
          <path class="chart-line line-total" d="${totalPath}" fill="none" stroke="${totalColor}" stroke-width="2.4" stroke-linecap="round"/>
          ${hasNegative ? `<path class="chart-line line-negative" d="${negPath}" fill="none" stroke="${negativeColor}" stroke-width="1.8" stroke-dasharray="5 4" stroke-linecap="round" opacity=".86"/>` : ""}
          ${markers}
          <g class="chart-hover" visibility="hidden">
            <line class="hover-line" y1="${pad.t}" y2="${pad.t + plotH}" stroke="rgba(16,28,44,.22)" stroke-width="1" stroke-dasharray="3 3"/>
            <circle class="hover-dot dot-total" r="4.5" fill="#fff" stroke="${totalColor}" stroke-width="2.2"/>
            ${hasNegative ? `<circle class="hover-dot dot-neg" r="3.6" fill="#fff" stroke="${negativeColor}" stroke-width="2"/>` : ""}
          </g>
          <rect class="chart-hit" x="${pad.l}" y="${pad.t}" width="${plotW}" height="${plotH}" fill="transparent"/>
        </svg>
        <div class="chart-tooltip" hidden></div>
      </div>`;

    const svg = el.querySelector("svg");
    const hit = el.querySelector(".chart-hit");
    const hover = el.querySelector(".chart-hover");
    const hoverLine = el.querySelector(".hover-line");
    const dotTotal = el.querySelector(".dot-total");
    const dotNeg = el.querySelector(".dot-neg");
    const tip = el.querySelector(".chart-tooltip");
    const canvas = el.querySelector(".chart-canvas");

    function showAt(i) {
      const idx = clamp(i, 0, n - 1);
      const x = xAt(idx);
      hover.setAttribute("visibility", "visible");
      hoverLine.setAttribute("x1", x);
      hoverLine.setAttribute("x2", x);
      dotTotal.setAttribute("cx", x);
      dotTotal.setAttribute("cy", yAt(data.total[idx]));
      if (dotNeg) {
        dotNeg.setAttribute("cx", x);
        dotNeg.setAttribute("cy", yAt(data.negative[idx]));
      }
      tip.innerHTML = `
        <span class="tt-label">${data.labels[idx]}</span>
        <span class="tt-row"><i style="background:${totalColor}"></i>${opts.totalName || "监测声量"}<b>${formatValue(data.total[idx])}</b></span>
        ${hasNegative ? `<span class="tt-row"><i style="background:${negativeColor}"></i>${opts.negativeName || "负面声量"}<b>${formatValue(data.negative[idx])}</b></span>` : ""}`;
      tip.hidden = false;
      const scale = canvas.getBoundingClientRect().width / width;
      const px = x * scale;
      const tipW = tip.offsetWidth || 150;
      let left = px + 14;
      if (left + tipW > canvas.clientWidth - 4) left = px - tipW - 14;
      tip.style.left = `${clamp(left, 4, Math.max(4, canvas.clientWidth - tipW - 4))}px`;
      tip.style.top = `12px`;
    }

    function hide() {
      hover.setAttribute("visibility", "hidden");
      tip.hidden = true;
    }

    hit.addEventListener("pointermove", (evt) => {
      const rect = svg.getBoundingClientRect();
      const x = ((evt.clientX - rect.left) / rect.width) * width;
      const i = Math.round(((x - pad.l) / plotW) * (n - 1));
      showAt(i);
    });
    hit.addEventListener("pointerleave", hide);
    hit.addEventListener("pointerdown", (evt) => {
      const rect = svg.getBoundingClientRect();
      const x = ((evt.clientX - rect.left) / rect.width) * width;
      showAt(Math.round(((x - pad.l) / plotW) * (n - 1)));
    });
  }

  /**
   * 环形图
   * @param {HTMLElement} el
   * @param {{label:string,value:number,color:string}[]} segments
   */
  function donut(el, segments, opts = {}) {
    if (!el) return;
    const size = opts.size || 168;
    const stroke = opts.stroke || 14;
    const r = (size - stroke) / 2;
    const c = 2 * Math.PI * r;
    const cx = size / 2;
    let offset = 0;
    const total = segments.reduce((a, s) => a + s.value, 0) || 1;
    const circles = segments
      .map((s) => {
        const frac = s.value / total;
        const len = Math.max(0, frac * c - 3);
        const dash = `${len} ${c - len}`;
        const el = `<circle class="donut-seg" cx="${cx}" cy="${cx}" r="${r}" fill="none" stroke="${s.color}" stroke-width="${stroke}" stroke-dasharray="${dash}" stroke-dashoffset="${-offset}" transform="rotate(-90 ${cx} ${cx})"><title>${s.label} ${s.value}%</title></circle>`;
        offset += frac * c;
        return el;
      })
      .join("");
    el.innerHTML = `
      <svg viewBox="0 0 ${size} ${size}" class="donut-svg" role="img" aria-label="${opts.ariaLabel || "情感分布环形图"}">
        <circle cx="${cx}" cy="${cx}" r="${r}" fill="none" stroke="#eee9dd" stroke-width="${stroke}"/>
        ${circles}
        <text x="${cx}" y="${cx - 2}" text-anchor="middle" class="donut-value">${opts.centerValue || ""}</text>
        <text x="${cx}" y="${cx + 18}" text-anchor="middle" class="donut-label">${opts.centerLabel || ""}</text>
      </svg>`;
  }

  /**
   * 迷你走势线
   */
  function sparkline(values, color, opts = {}) {
    if (!values || !values.length) return "";
    const w = opts.width || 104;
    const h = opts.height || 34;
    const min = Math.min(...values);
    const max = Math.max(...values);
    const span = max - min || 1;
    const pts = values.map((v, i) => ({
      x: (i / (values.length - 1)) * (w - 2) + 1,
      y: h - 2 - ((v - min) / span) * (h - 6),
    }));
    const d = smoothPath(pts);
    const area = `${d} L${w - 1},${h} L1,${h} Z`;
    return `<svg class="sparkline" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" aria-hidden="true">
      <path d="${area}" fill="${color}" opacity=".08"/>
      <path d="${d}" fill="none" stroke="${color}" stroke-width="1.8" stroke-linecap="round"/>
      <circle cx="${pts[pts.length - 1].x}" cy="${pts[pts.length - 1].y}" r="2.2" fill="${color}"/>
    </svg>`;
  }

  window.GuanlanCharts = { lineChart, donut, sparkline, smoothPath };
})();
