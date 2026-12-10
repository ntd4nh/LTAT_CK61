/* Giao diện web của demo (X-06). JavaScript thuần, không thư viện, không gọi ra ngoài máy.
   Máy chủ trả điểm của MỌI câu lệnh; ngưỡng được áp ở đây, nên kéo thanh ngưỡng không gọi lại máy chủ.
   Mọi chuỗi từ người dùng hay từ mã nguồn chỉ được chèn vào DOM qua textContent. */
"use strict";

(() => {
  const $ = (id) => document.getElementById(id);
  const NF3 = new Intl.NumberFormat("vi-VN", { minimumFractionDigits: 3, maximumFractionDigits: 3 });
  const NF1 = new Intl.NumberFormat("vi-VN", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const NFAXIS = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 1 });
  const fmt3 = (x) => NF3.format(x);
  const fmtScore = (x) => (x < 0.001 ? "≈ 0" : NF3.format(x));
  const fmtSigned = (x) => (x > 0 ? "+" : x < 0 ? "−" : "") + NF3.format(Math.abs(x));
  const fmtStat = (s) => (s ? (s.sd == null ? fmt3(s.mean) : `${fmt3(s.mean)} ± ${fmt3(s.sd)}`) : "—");
  const linesLabel = (a, b) => (a === b ? `dòng ${a}` : `dòng ${a}–${b}`);
  const MAX_BYTES = 1024 * 1024;
  const PRESENT_KEY = "sbpvd-demo-present";
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const lf = (text) => text.replace(/\r\n?/g, "\n");   // ô soạn thảo luôn đổi CRLF thành LF

  // --- Biểu tượng: SVG tĩnh của trang (không chứa dữ liệu người dùng) ---
  const SVG = (body) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${body}</svg>`;
  const ICONS = {
    warn: SVG('<path d="M12 3.8 2.6 20h18.8L12 3.8Z"/><path d="M12 10v4.6"/><path d="M12 17.4v.2"/>'),
    check: SVG('<path d="M4.5 12.5l5 5 10-11"/>'),
    file: SVG('<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5Z"/><path d="M14 3v5h5"/>'),
    pen: SVG('<path d="M4 20h4L19 9l-4-4L4 16v4Z"/><path d="M13.5 6.5l4 4"/>'),
    expand: SVG('<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>'),
    help: SVG('<circle cx="12" cy="12" r="9"/><path d="M9.6 9.4a2.5 2.5 0 1 1 3.4 2.4c-.6.3-1 .8-1 1.5v.6"/><path d="M12 16.8v.2"/>'),
    error: SVG('<circle cx="12" cy="12" r="9"/><path d="M12 7.5v5.6"/><path d="M12 16.4v.2"/>'),
  };
  function icon(name) {
    const t = document.createElement("template");
    t.innerHTML = ICONS[name];
    return t.content.firstElementChild;
  }
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  // --- Trạng thái ---
  const S = {
    info: null,
    tau: 0.5,
    thr: 0.5,
    showAll: false,
    doc: null,        // {sample, file, original, source}: mã đang làm việc
    prevDoc: undefined,
    result: null,     // phản hồi phân tích thành công gần nhất
    stmts: [],        // câu lệnh của kết quả, kèm dòng và nhãn điểm trên khung mã
    lineEls: [],
    flagged: [],      // câu lệnh vượt ngưỡng, sắp theo điểm giảm dần
    cursor: -1,
    mode: "empty",    // empty | view | edit
    busy: false,
  };

  // =====================================================================
  // Tô cú pháp Solidity (nhẹ, tự viết)
  // =====================================================================
  const KEYWORDS = new Set(("pragma solidity contract interface library abstract function modifier constructor returns return " +
    "if else for while do break continue emit event error require revert assert mapping struct enum public private " +
    "internal external view pure payable memory storage calldata unchecked using new delete try catch is override " +
    "virtual constant immutable indexed anonymous fallback receive assembly type import from as").split(" "));
  const TYPE_RE = /^(address|bool|string|byte|bytes\d*|u?int\d*|u?fixed[\dx]*|var)$/;

  function tokenize(line, state) {
    const out = [];
    let plain = "";
    const flush = () => { if (plain) { out.push(["", plain]); plain = ""; } };
    const push = (cls, s) => { flush(); if (s) out.push([cls, s]); };
    let i = 0;
    const n = line.length;
    while (i < n) {
      if (state.block) {
        const end = line.indexOf("*/", i);
        if (end < 0) { push("tk-com", line.slice(i)); return out; }
        push("tk-com", line.slice(i, end + 2));
        i = end + 2;
        state.block = false;
        continue;
      }
      const c = line[i];
      const next = line[i + 1];
      if (c === "/" && next === "/") { push("tk-com", line.slice(i)); return out; }
      if (c === "/" && next === "*") {
        const end = line.indexOf("*/", i + 2);
        if (end < 0) { push("tk-com", line.slice(i)); state.block = true; return out; }
        push("tk-com", line.slice(i, end + 2));
        i = end + 2;
        continue;
      }
      if (c === '"' || c === "'") {
        let j = i + 1;
        while (j < n && line[j] !== c) j += line[j] === "\\" ? 2 : 1;
        push("tk-str", line.slice(i, Math.min(j + 1, n)));
        i = j + 1;
        continue;
      }
      if (c >= "0" && c <= "9" && !/[A-Za-z0-9_$]/.test(line[i - 1] || "")) {
        const m = /^(0[xX][0-9a-fA-F_]+|[0-9][0-9_]*(\.[0-9_]+)?([eE][-+]?[0-9_]+)?)/.exec(line.slice(i));
        push("tk-num", m[0]);
        i += m[0].length;
        continue;
      }
      if (/[A-Za-z_$]/.test(c)) {
        const w = /^[A-Za-z_$][A-Za-z0-9_$]*/.exec(line.slice(i))[0];
        if (KEYWORDS.has(w)) push("tk-kw", w);
        else if (TYPE_RE.test(w)) push("tk-ty", w);
        else plain += w;
        i += w.length;
        continue;
      }
      plain += c;
      i += 1;
    }
    flush();
    return out;
  }

  // =====================================================================
  // Khởi động
  // =====================================================================
  function init() {
    document.querySelectorAll("[data-icon]").forEach((e) => e.appendChild(icon(e.dataset.icon)));
    $("btn-help").appendChild(icon("help"));
    setPresent(localStorage.getItem(PRESENT_KEY) === "1");
    bindEvents();
    renderPanels();
    loadInfo();
  }

  async function loadInfo() {
    try {
      const res = await fetch("/api/info", { cache: "no-store" });
      S.info = await res.json();
    } catch (err) {
      $("model-chip").textContent = "Không kết nối được máy chủ demo";
      showError({ kind: "network", message: String(err) });
      return;
    }
    const m = S.info.model;
    S.tau = m.threshold;
    S.thr = m.threshold;
    const chip = $("model-chip");
    chip.textContent = "";
    chip.append("Mô hình ", el("b", "mono", m.run_id), ` · τ = ${fmt3(m.threshold)} · ${m.device}`);
    chip.title = `Checkpoint: ${m.checkpoint}`;
    $("mock-banner").hidden = !m.mock;
    $("tau-mark").style.setProperty("--p", String(Math.min(1, Math.max(0, (S.tau - 0.5) / 0.5))));
    $("tau-mark").title = `τ = ${fmt3(S.tau)}`;
    renderSamples();
    renderMetrics();
    applyThreshold();
    const m2 = /^#(d[1-9])$/.exec(window.location.hash);   // #d1 … #d5: mở thẳng một mẫu
    if (m2) selectSample(m2[1]);
  }

  // =====================================================================
  // Thanh bên: mẫu, số liệu trên tập test
  // =====================================================================
  function renderSamples() {
    const box = $("sample-list");
    box.textContent = "";
    S.info.samples.forEach((s, k) => {
      const b = el("button", "sample");
      b.type = "button";
      b.dataset.id = s.id;
      b.disabled = !s.available;
      b.title = s.available ? `${s.file} (phím ${k + 1})` : s.note;
      b.append(el("span", "sample-num", String(k + 1)), el("span", "sample-title", s.title), el("span", "sample-note", s.note));
      b.addEventListener("click", () => selectSample(s.id));
      box.appendChild(b);
    });
    markSample();
  }

  function markSample() {
    document.querySelectorAll(".sample").forEach((b) => {
      b.setAttribute("aria-current", S.doc && S.doc.sample === b.dataset.id ? "true" : "false");
    });
  }

  const SHORT = { ssgnn: "SS-GNN", b2: "B2", b3: "B3", b0a: "B0a", b0b: "B0b", b1: "B1 Slither" };
  const shortLabel = (m) => SHORT[m.method] || m.label;

  function renderMetrics() {
    const metrics = S.info.metrics;
    const block = $("block-metrics");
    if (!metrics || !metrics.length) { block.hidden = true; return; }
    block.hidden = false;
    const boot = new Map((S.info.bootstrap || []).map((b) => [b.other, b]));
    const f1s = metrics.filter((m) => m.f1).map((m) => m.f1.mean);
    const axisMax = Math.max(0.1, Math.ceil(Math.max(...f1s, 0) * 10 - 1e-9) / 10);
    const ticks = [];
    for (let k = 0; k <= Math.round(axisMax * 10); k += 1) ticks.push(k / 10);
    const pct = (v) => `${(v / axisMax) * 100}%`;

    const chart = $("chart");
    chart.textContent = "";
    let group = null;
    for (const m of metrics) {
      if (!m.f1) continue;
      if (m.group !== group) {
        group = m.group;
        chart.appendChild(el("div", "chart-group", group));
      }
      const row = el("div", "chart-row" + (m.method === "ssgnn" ? " self" : ""));
      row.tabIndex = 0;
      row.setAttribute("role", "img");
      row.setAttribute("aria-label", `${m.label}: F1 ${fmtStat(m.f1)}`);
      const track = el("div", "track");
      for (const t of ticks) {
        const g = el("span", "gridline");
        g.style.left = pct(t);
        track.appendChild(g);
      }
      const bar = el("span", "bar");
      bar.style.width = pct(m.f1.mean);
      const val = el("span", "bar-value", fmt3(m.f1.mean));
      val.style.left = pct(m.f1.mean);
      track.append(bar, val);
      row.append(el("span", "chart-label", shortLabel(m)), track);
      const tip = () => metricTip(m, boot.get(m.method));
      row.addEventListener("mousemove", (e) => showTip(tip(), e.clientX, e.clientY));
      row.addEventListener("mouseleave", hideTip);
      row.addEventListener("focus", () => { const r = row.getBoundingClientRect(); showTip(tip(), r.right - 40, r.bottom - 4); });
      row.addEventListener("blur", hideTip);
      chart.appendChild(row);
    }
    const axis = el("div", "axis");
    const atrack = el("div", "track");
    for (const t of ticks) {
      const lab = el("span", "axis-tick", NFAXIS.format(t));
      lab.style.left = pct(t);
      atrack.appendChild(lab);
    }
    axis.append(el("span"), atrack);
    chart.appendChild(axis);

    // Bảng số cùng nội dung
    const table = el("table");
    const head = el("tr");
    [["", ""], ["F1", "num"], ["P", "num"], ["R", "num"], ["PR-AUC", "num"], ["n", "num"]].forEach(([t, c]) => {
      const th = el("th", c, t);
      th.scope = "col";
      head.appendChild(th);
    });
    const thead = el("thead");
    thead.appendChild(head);
    const tbody = el("tbody");
    // Cột trái hẹp: tên ngắn (tên đầy đủ khi di chuột), độ lệch chuẩn xuống dòng nhỏ dưới giá trị
    const statCell = (s) => {
      const td = el("td", "num", s ? fmt3(s.mean) : "—");
      if (s && s.sd != null) td.appendChild(el("span", "sd", `± ${fmt3(s.sd)}`));
      return td;
    };
    for (const m of metrics) {
      const tr = el("tr");
      const name = el("th", "", shortLabel(m));
      name.scope = "row";
      name.title = m.label;
      tr.append(name, statCell(m.f1), statCell(m.precision), statCell(m.recall), statCell(m.pr_auc),
        el("td", "num", String(m.n)));
      tbody.appendChild(tr);
    }
    table.append(thead, tbody);
    $("metrics-table").textContent = "";
    $("metrics-table").appendChild(table);

    // Chênh lệch bootstrap
    const bs = $("bootstrap");
    bs.textContent = "";
    if (S.info.bootstrap && S.info.bootstrap.length) {
      bs.appendChild(el("div", "bootstrap-title", "Chênh lệch F1 so với SS-GNN (bootstrap 95%)"));
      for (const b of S.info.bootstrap) {
        const row = el("div", "boot-row");
        const line = el("div");
        line.append(el("span", "who", SHORT[b.other] || b.label || b.other), "  ",
          el("span", "ci", `${fmtSigned(b.mean)} [${fmtSigned(b.low)}; ${fmtSigned(b.high)}]`));
        const v = el("div", "verdict");
        if (b.verdict === "SS-GNN tốt hơn") v.appendChild(icon("check"));
        else if (b.verdict === "chưa đủ bằng chứng") v.appendChild(el("span", "", "≈"));
        v.appendChild(el("span", "", b.verdict));
        row.append(line, v);
        if (b.subset && b.subset !== "toàn bộ test") row.appendChild(el("div", "note", `Chỉ tính trên ${b.subset}.`));
        bs.appendChild(row);
      }
    }
  }

  function metricTip(m, b) {
    const box = el("div");
    box.appendChild(el("div", "tt-title", m.label));
    box.appendChild(el("div", "tt-num", `F1 ${fmtStat(m.f1)}`));
    box.appendChild(el("div", "tt-num", `P ${fmtStat(m.precision)} · R ${fmtStat(m.recall)}`));
    if (m.pr_auc) box.appendChild(el("div", "tt-num", `PR-AUC ${fmtStat(m.pr_auc)}`));
    box.appendChild(el("div", "tt-muted", m.n > 1 ? `Trung bình ${m.n} seed` : "Chạy một lần"));
    if (b) {
      const subset = b.subset && b.subset !== "toàn bộ test" ? ` (trên ${b.subset})` : "";
      box.appendChild(el("div", "tt-muted tt-num",
        `SS-GNN − ${SHORT[b.other] || b.other}: ${fmtSigned(b.mean)} [${fmtSigned(b.low)}; ${fmtSigned(b.high)}], ${b.verdict}${subset}`));
    }
    return box;
  }

  // =====================================================================
  // Chú thích nổi
  // =====================================================================
  const tipEl = () => $("tooltip");
  function showTip(content, x, y) {
    const t = tipEl();
    t.textContent = "";
    t.appendChild(content);
    t.hidden = false;
    const w = t.offsetWidth;
    const h = t.offsetHeight;
    let left = x + 14;
    let top = y + 18;
    if (left + w > window.innerWidth - 8) left = Math.max(8, x - w - 14);
    if (top + h > window.innerHeight - 8) top = Math.max(8, y - h - 12);
    t.style.left = `${left}px`;
    t.style.top = `${top}px`;
  }
  function hideTip() { tipEl().hidden = true; }

  // =====================================================================
  // Chọn mẫu, mở tệp, gọi phân tích
  // =====================================================================
  async function selectSample(id) {
    if (S.busy) return;
    const s = S.info && S.info.samples.find((x) => x.id === id);
    if (!s || !s.available) return;
    if (S.mode === "edit") leaveEditor();
    let data;
    try {
      const res = await fetch(`/api/sample/${encodeURIComponent(id)}`, { cache: "no-store" });
      data = await res.json();
      if (!res.ok) { showError(data); return; }
    } catch (err) {
      showError({ kind: "network", message: String(err) });
      return;
    }
    S.prevDoc = undefined;
    S.doc = { sample: id, file: data.file, original: data.source, source: data.source };
    markSample();
    await analyze(data.source);
  }

  function openFile(file) {
    if (!file) return;
    if (!/\.sol$/i.test(file.name)) { showError({ kind: "bad_request", message: `Chỉ nhận tệp .sol (đã chọn: ${file.name})` }); return; }
    if (file.size > MAX_BYTES) { showError({ kind: "too_large", message: `Tệp ${file.name} lớn hơn 1 MB` }); return; }
    file.text().then((text) => {
      if (S.mode === "edit") leaveEditor();
      S.prevDoc = undefined;
      S.doc = { sample: null, file: file.name, original: text, source: text };
      markSample();
      analyze(text);
    });
  }

  function newCode() {
    if (S.busy) return;
    S.prevDoc = S.doc;                       // Hủy thì quay lại mã trước đó
    S.doc = { sample: null, file: "contract.sol", original: null, source: "" };
    markSample();
    enterEditor("");
  }

  let slowTimer = 0;
  async function analyze(source) {
    if (S.busy || !S.doc) return;
    if (new TextEncoder().encode(source).length > MAX_BYTES) {
      showError({ kind: "too_large", message: "Mã lớn hơn 1 MB" });
      return;
    }
    setBusy(true);
    clearError();
    let data = null;
    let status = 0;
    try {
      const res = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json; charset=utf-8" },
        body: JSON.stringify({ source, filename: S.doc.file, sample: S.doc.sample }),
      });
      status = res.status;
      data = await res.json().catch(() => ({ ok: false, kind: "internal", message: `Máy chủ trả mã ${res.status}` }));
    } catch (err) {
      data = { ok: false, kind: "network", message: String(err) };
    }
    setBusy(false);
    if (!data || !data.ok) {
      if (status === 413) data.kind = "too_large";
      showError(data, source);
      S.result = null;
      if (S.mode !== "edit") {               // vẫn hiện mã để người dùng xem và sửa
        S.doc.source = source;
        renderCode(source, []);
        setMode("view");
      }
      applyThreshold();
      return;
    }
    S.doc.source = source;
    S.prevDoc = undefined;
    S.result = data;
    S.cursor = -1;
    renderCode(source, data.statements);
    setMode("view");
    applyThreshold();
    revealFirstFlag();
  }

  function setBusy(on) {
    S.busy = on;
    $("progress").hidden = !on;
    clearTimeout(slowTimer);
    const status = $("status");
    if (on) {
      status.textContent = "Đang biên dịch và chấm điểm…";
      slowTimer = setTimeout(() => {
        status.textContent = "Đang biên dịch và chấm điểm… Lần đầu dùng một phiên bản solc có thể phải tải solc.";
      }, 5000);
    } else {
      status.textContent = "";
    }
    updateButtons();
  }

  // =====================================================================
  // Lỗi
  // =====================================================================
  const ERROR_TITLES = {
    unsupported_version: "Phiên bản Solidity không được hỗ trợ (cần 0.4.24 – 0.8.34)",
    compile_error: "solc báo lỗi biên dịch",
    no_functions: "Tệp không có hàm nào có thân để phân tích",
    too_large: "Mã quá lớn (tối đa 1 MB)",
    bad_request: "Yêu cầu không hợp lệ",
    not_found: "Không có mẫu này trên máy",
    internal: "Lỗi khi phân tích",
    network: "Không kết nối được máy chủ demo",
  };
  function showError(err, source) {
    const box = $("error-box");
    box.textContent = "";
    const title = el("div", "error-title");
    title.append(icon("error"), el("span", "", ERROR_TITLES[err.kind] || ERROR_TITLES.internal));
    box.appendChild(title);
    if (err.message) box.appendChild(el("pre", "", err.message));
    if (err.kind === "compile_error" && source && /^\s*import\b/m.test(source)) {
      box.appendChild(el("p", "error-hint", "Tệp import tệp khác: hãy chạy bằng CLI trong thư mục đủ tệp."));
    }
    if (err.kind === "network") {
      box.appendChild(el("p", "error-hint", "Kiểm tra cửa sổ dòng lệnh đang chạy python -m sbpvd.demo.webapp."));
    }
    box.hidden = false;
  }
  function clearError() { $("error-box").hidden = true; $("error-box").textContent = ""; }

  // =====================================================================
  // Khung mã: dựng DOM một lần cho mỗi kết quả
  // =====================================================================
  function renderCode(source, statements) {
    const view = $("code-view");
    view.textContent = "";
    const lines = source.split(/\r?\n/);
    if (lines.length > 1 && lines[lines.length - 1] === "") lines.pop();
    const state = { block: false };
    const frag = document.createDocumentFragment();
    S.lineEls = lines.map((text, k) => {
      const row = el("div", "line");
      row.dataset.line = String(k + 1);
      const lc = el("span", "lc");
      for (const [cls, s] of tokenize(text, state)) {
        if (cls) lc.appendChild(el("span", cls, s));
        else lc.appendChild(document.createTextNode(s));
      }
      row.append(el("span", "ln", String(k + 1)), lc);
      frag.appendChild(row);
      return row;
    });
    view.appendChild(frag);

    // Mỗi dòng thuộc câu lệnh có khoảng dòng ngắn nhất chứa nó (hòa thì lấy điểm cao hơn)
    S.stmts = statements.map((st, idx) => ({ ...st, idx, rows: [], badge: null }));
    const owner = new Array(lines.length + 1).fill(-1);
    for (const st of S.stmts) {
      const span = st.end_line - st.start_line;
      for (let L = Math.max(1, st.start_line); L <= Math.min(lines.length, st.end_line); L += 1) {
        const cur = owner[L];
        if (cur < 0) { owner[L] = st.idx; continue; }
        const o = S.stmts[cur];
        const oSpan = o.end_line - o.start_line;
        if (span < oSpan || (span === oSpan && st.score > o.score)) owner[L] = st.idx;
      }
    }
    for (let L = 1; L <= lines.length; L += 1) {
      if (owner[L] < 0) continue;
      const row = S.lineEls[L - 1];
      row.classList.add("own");
      row.dataset.owner = String(owner[L]);
      S.stmts[owner[L]].rows.push(row);
    }
    for (const st of S.stmts) {
      if (!st.rows.length) continue;
      const badge = el("span", "badge");
      badge.append(icon("warn"), el("span", "", fmtScore(st.score)));
      badge.hidden = true;
      st.rows[0].appendChild(badge);
      st.badge = badge;
    }
  }

  function stmtTip(st) {
    const box = el("div");
    box.appendChild(el("div", "tt-title", `${st.contract}.${st.function}`));
    box.appendChild(el("div", "tt-muted", st.kind));
    const flagged = st.score >= S.thr;
    box.appendChild(el("div", "tt-num", `Điểm ${fmtScore(st.score)} · ${flagged ? "vượt ngưỡng" : "dưới ngưỡng"}`));
    box.appendChild(el("div", "tt-muted", linesLabel(st.start_line, st.end_line).replace(/^d/, "D")));
    return box;
  }

  // =====================================================================
  // Áp ngưỡng: chỉ đổi class, không dựng lại DOM
  // =====================================================================
  function applyThreshold(from) {
    const thr = S.thr;
    for (const st of S.stmts) {
      const flagged = st.score >= thr;
      for (const row of st.rows) row.classList.toggle("flag", flagged);
      if (st.badge) {
        st.badge.classList.toggle("low", !flagged);
        st.badge.hidden = !(flagged || S.showAll);
      }
    }
    if (from !== "range") $("thr-range").value = String(Math.min(1, Math.max(0.5, thr)));
    if (from !== "text") $("thr-input").value = fmt3(thr);
    renderPanels();
  }

  // =====================================================================
  // Dải tóm tắt và khung kết quả
  // =====================================================================
  const REASONS = {
    no_body: "không có thân (interface hoặc hàm trừu tượng)",
    empty_body: "thân rỗng",
    too_many_nodes: "quá nhiều câu lệnh",
    unsupported_construct: "có cấu trúc chưa hỗ trợ",
  };

  function renderPanels() {
    const r = S.result;
    const flagged = r ? S.stmts.filter((st) => st.score >= S.thr)
      .sort((a, b) => b.score - a.score || a.start_line - b.start_line) : [];
    S.flagged = flagged;
    if (S.cursor >= flagged.length) S.cursor = -1;

    // Thanh trên của khung mã
    const doc = S.doc;
    $("file-name").textContent = r ? r.file : doc ? doc.file : "Chưa chọn tệp";
    $("file-extra").textContent = r ? `· solc ${r.solc_version} · ${r.seconds < 0.05 ? "< 0,1" : NF1.format(r.seconds)} s` : "";
    const edited = S.mode === "edit"
      ? !!(doc && doc.original != null && $("editor-text").value !== lf(doc.original))
      : !!(doc && doc.original != null && doc.source !== doc.original);
    $("edited-tag").hidden = !edited;

    // Dải tóm tắt
    const sum = $("summary");
    sum.textContent = "";
    sum.classList.remove("ok");
    if (r && S.mode !== "edit") {
      const counts = el("span");
      counts.append(el("strong", "", String(r.functions.length)), " hàm · ",
        el("strong", "", String(S.stmts.length)), " câu lệnh · ",
        el("strong", "", String(flagged.length)), " vượt ngưỡng");
      sum.appendChild(counts);
      if (!flagged.length && S.stmts.length) {
        sum.classList.add("ok");
        const main = el("span", "ok-main");
        main.append(icon("check"), el("span", "", "Không có câu lệnh nào vượt ngưỡng"));
        const top = S.stmts.reduce((a, b) => (b.score > a.score ? b : a));
        sum.append(main, el("span", "ok-sub", `Điểm cao nhất: ${linesLabel(top.start_line, top.end_line)}, ${fmtScore(top.score)}`));
      }
      sum.hidden = false;
    } else {
      sum.hidden = true;
    }

    // Câu lệnh bị báo
    $("flag-count").textContent = String(flagged.length);
    const list = $("flag-list");
    list.textContent = "";
    flagged.forEach((st, k) => {
      const li = el("li");
      const b = el("button", "flag-item");
      b.type = "button";
      b.setAttribute("aria-current", k === S.cursor ? "true" : "false");
      const head = el("div", "flag-head");
      const badge = el("span", "badge");
      badge.append(icon("warn"), el("span", "", fmtScore(st.score)));
      head.append(badge, el("span", "flag-lines", linesLabel(st.start_line, st.end_line).replace(/^d/, "D")));
      b.append(head, el("div", "flag-where", `${st.contract}.${st.function}`));
      if (st.code) b.appendChild(el("div", "flag-code", st.code));
      b.addEventListener("click", () => { S.cursor = k; jumpTo(st); renderPanels(); });
      li.appendChild(b);
      list.appendChild(li);
    });
    $("flag-empty").hidden = !!flagged.length;
    $("flag-empty").textContent = r ? "Không có câu lệnh nào vượt ngưỡng." : "Chưa có kết quả.";

    // Theo hàm
    const body = $("fn-body");
    body.textContent = "";
    if (r) {
      for (const f of r.functions) {
        const n = S.stmts.filter((st) => st.contract === f.contract && st.function === f.function && st.score >= S.thr).length;
        const tr = el("tr", n ? "has-flag" : "");
        const name = el("td");
        name.append(`${f.contract}.`, document.createElement("wbr"), f.function);   // chỉ ngắt dòng sau dấu chấm
        tr.append(name, el("td", "num", String(f.statements)), el("td", "num", String(n)));
        body.appendChild(tr);
      }
    }
    $("fn-table").hidden = !r;
    $("fn-empty").hidden = !!r;

    // Đã bỏ qua
    const skip = $("skip-list");
    skip.textContent = "";
    if (r) {
      for (const s of r.skipped) {
        const li = el("li");
        li.append(el("span", "mono", `${s.contract}.${s.function}`), el("span", "why", ` — ${REASONS[s.reason] || s.reason}`));
        skip.appendChild(li);
      }
    }
    $("skip-empty").hidden = !!(r && r.skipped.length);
    $("skip-empty").textContent = r ? "Không có." : "Chưa có kết quả.";
    updateButtons();
  }

  function jumpTo(st) {
    const rows = st.rows.length ? st.rows : [S.lineEls[st.start_line - 1]].filter(Boolean);
    if (!rows.length) return;
    rows[0].scrollIntoView({ block: "center", inline: "start", behavior: reduceMotion ? "auto" : "smooth" });
    for (const row of rows) {
      row.classList.remove("flash");
      void row.offsetWidth;
      row.classList.add("flash");
    }
    setTimeout(() => rows.forEach((row) => row.classList.remove("flash")), 650);
  }

  // Sau mỗi lần phân tích: cuộn khung mã (chỉ khung mã) để câu bị báo đầu tiên theo thứ tự dòng nằm giữa khung
  function revealFirstFlag() {
    const area = $("code-area");
    const first = S.stmts.filter((st) => st.score >= S.thr && st.rows.length)
      .sort((a, b) => a.start_line - b.start_line)[0];
    if (!first) { area.scrollTop = 0; return; }
    const row = first.rows[0];
    const top = row.offsetTop;
    const bottom = first.rows[first.rows.length - 1].offsetTop + row.offsetHeight;
    if (bottom <= area.clientHeight - 8) { area.scrollTop = 0; return; }   // đã thấy ngay từ đầu tệp
    area.scrollTop = Math.max(0, (top + bottom) / 2 - area.clientHeight / 2);
  }

  function step(delta) {
    if (!S.flagged.length) return;
    S.cursor = S.cursor < 0 ? (delta > 0 ? 0 : S.flagged.length - 1)
      : (S.cursor + delta + S.flagged.length) % S.flagged.length;
    jumpTo(S.flagged[S.cursor]);
    renderPanels();
  }

  // =====================================================================
  // Chế độ: trống, xem kết quả, sửa
  // =====================================================================
  function setMode(mode) {
    S.mode = mode;
    $("empty-state").hidden = mode !== "empty";
    $("code-view").hidden = mode !== "view";
    $("editor").hidden = mode !== "edit";
    $("code-area").classList.toggle("editing", mode === "edit");
    $("btn-cancel").hidden = mode !== "edit";
    $("btn-edit").hidden = mode === "edit";
    hideTip();
    updateButtons();
  }

  function updateButtons() {
    $("btn-analyze").disabled = S.busy || !S.doc;
    $("btn-edit").disabled = S.busy || !S.doc;
    $("btn-analyze").textContent = "";
    $("btn-analyze").append("Phân tích");
    if (S.mode === "edit") {
      const k = el("kbd", "", "Ctrl+Enter");
      $("btn-analyze").append(" ", k);
    }
  }

  function enterEditor(text) {
    if (S.busy) return;
    const ta = $("editor-text");
    ta.value = text;
    updateGutter(true);
    setMode("edit");
    renderPanels();
    ta.focus();
    ta.setSelectionRange(0, 0);
    ta.scrollTop = 0;
  }

  function leaveEditor() {
    setMode(S.result || (S.doc && S.doc.source) ? "view" : "empty");
    renderPanels();
  }

  function cancelEdit() {
    clearError();
    if (S.prevDoc !== undefined) { S.doc = S.prevDoc; S.prevDoc = undefined; }
    if (!S.result && !(S.doc && S.doc.source)) S.doc = null;
    leaveEditor();
    markSample();
  }

  let gutterCount = 0;
  function updateGutter(force) {
    const ta = $("editor-text");
    const n = ta.value.split("\n").length;
    if (force || n !== gutterCount) {
      gutterCount = n;
      const parts = new Array(n);
      for (let k = 0; k < n; k += 1) parts[k] = String(k + 1);
      $("editor-gutter").textContent = parts.join("\n");
    }
    $("editor-gutter").scrollTop = ta.scrollTop;
  }

  function runAnalyze() {
    if (S.busy || !S.doc) return;
    if (S.mode === "edit") {
      const text = $("editor-text").value;
      // chưa sửa gì: gửi đúng bản gốc (kể cả CRLF) để máy chủ phân tích chính tệp gốc
      analyze(S.doc.original != null && text === lf(S.doc.original) ? S.doc.original : text);
    } else {
      analyze(S.doc.source);
    }
  }

  // =====================================================================
  // Trình chiếu, phím tắt, hộp trợ giúp
  // =====================================================================
  function setPresent(on) {
    document.body.classList.toggle("present", on);
    $("btn-present").setAttribute("aria-pressed", on ? "true" : "false");
    try { localStorage.setItem(PRESENT_KEY, on ? "1" : "0"); } catch (e) { /* trình duyệt chặn lưu */ }
  }
  function toggleHelp(force) {
    const h = $("help");
    const open = force == null ? h.hidden : force;
    h.hidden = !open;
    if (open) $("help-close").focus();
  }
  function resetTau() { S.thr = S.tau; applyThreshold(); }

  function isTyping(t) {
    if (!t) return false;
    if (t.isContentEditable || t.tagName === "TEXTAREA" || t.tagName === "SELECT") return true;
    return t.tagName === "INPUT" && !["range", "checkbox", "button", "file"].includes(t.type);
  }

  function onKey(e) {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); runAnalyze(); return; }
    if (e.key === "Escape") {
      if (!$("help").hidden) { toggleHelp(false); return; }
      if (S.mode === "edit") { e.preventDefault(); cancelEdit(); }
      return;
    }
    if (isTyping(e.target) || e.ctrlKey || e.metaKey || e.altKey) return;
    const k = e.key;
    if (k >= "1" && k <= "9") {
      const s = S.info && S.info.samples[Number(k) - 1];
      if (s) { e.preventDefault(); selectSample(s.id); }
    } else if (k === "e" || k === "E") {
      if (S.doc && !S.busy) { e.preventDefault(); enterEditor(S.doc.source); }
    } else if (k === "f" || k === "F") {
      e.preventDefault();
      setPresent(!document.body.classList.contains("present"));
    } else if (k === "[") { e.preventDefault(); step(-1); }
    else if (k === "]") { e.preventDefault(); step(1); }
    else if (k === "t" || k === "T") { e.preventDefault(); resetTau(); }
    else if (k === "?") { e.preventDefault(); toggleHelp(); }
  }

  // =====================================================================
  // Gắn sự kiện
  // =====================================================================
  function bindEvents() {
    document.addEventListener("keydown", onKey);
    window.addEventListener("hashchange", () => {
      const m = /^#(d[1-9])$/.exec(window.location.hash);
      if (m && S.info) selectSample(m[1]);
    });
    $("btn-present").addEventListener("click", () => setPresent(!document.body.classList.contains("present")));
    $("btn-help").addEventListener("click", () => toggleHelp());
    $("help-close").addEventListener("click", () => toggleHelp(false));
    document.addEventListener("click", (e) => {
      const h = $("help");
      if (!h.hidden && !h.contains(e.target) && !$("btn-help").contains(e.target)) h.hidden = true;
    });
    $("btn-start").addEventListener("click", () => selectSample("d1"));
    $("btn-open").addEventListener("click", () => $("file-input").click());
    $("file-input").addEventListener("change", (e) => { openFile(e.target.files[0]); e.target.value = ""; });
    $("btn-new").addEventListener("click", newCode);
    $("btn-edit").addEventListener("click", () => { if (S.doc) enterEditor(S.doc.source); });
    $("btn-cancel").addEventListener("click", cancelEdit);
    $("btn-analyze").addEventListener("click", runAnalyze);
    $("btn-table").addEventListener("click", () => {
      const showTable = $("metrics-table").hidden;
      $("metrics-table").hidden = !showTable;
      $("chart").hidden = showTable;
      $("btn-table").setAttribute("aria-pressed", showTable ? "true" : "false");
      $("btn-table").textContent = showTable ? "Xem biểu đồ" : "Xem bảng";
    });

    // Ngưỡng
    $("thr-range").addEventListener("input", (e) => { S.thr = Number(e.target.value); applyThreshold("range"); });
    $("thr-input").addEventListener("input", (e) => {
      const v = Number(e.target.value.trim().replace(",", "."));
      if (e.target.value.trim() !== "" && Number.isFinite(v) && v >= 0 && v <= 1) { S.thr = v; applyThreshold("text"); }
    });
    $("thr-input").addEventListener("change", () => { $("thr-input").value = fmt3(S.thr); });
    $("thr-input").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.target.blur(); } });
    $("btn-tau").addEventListener("click", resetTau);
    $("show-all").addEventListener("change", (e) => { S.showAll = e.target.checked; applyThreshold(); });

    // Chú thích nổi trên dòng mã
    const view = $("code-view");
    view.addEventListener("mousemove", (e) => {
      const row = e.target.closest(".line.own");
      if (!row) { hideTip(); return; }
      showTip(stmtTip(S.stmts[Number(row.dataset.owner)]), e.clientX, e.clientY);
    });
    view.addEventListener("mouseleave", hideTip);
    $("code-area").addEventListener("scroll", hideTip, { passive: true });

    // Trình soạn
    const ta = $("editor-text");
    ta.addEventListener("input", () => { updateGutter(false); renderPanels(); });
    ta.addEventListener("scroll", () => { $("editor-gutter").scrollTop = ta.scrollTop; });
    ta.addEventListener("keydown", (e) => {
      if (e.key === "Tab" && !e.ctrlKey && !e.altKey && !e.metaKey) {
        e.preventDefault();
        if (!document.execCommand || !document.execCommand("insertText", false, "    ")) {
          ta.setRangeText("    ", ta.selectionStart, ta.selectionEnd, "end");
          updateGutter(false);
        }
      }
    });

    // Kéo thả tệp .sol vào khung mã
    const pane = $("code-pane");
    let depth = 0;
    const hasFiles = (e) => e.dataTransfer && Array.from(e.dataTransfer.types || []).includes("Files");
    pane.addEventListener("dragenter", (e) => { if (!hasFiles(e)) return; e.preventDefault(); depth += 1; $("drop-hint").hidden = false; });
    pane.addEventListener("dragover", (e) => { if (hasFiles(e)) e.preventDefault(); });
    pane.addEventListener("dragleave", () => { depth = Math.max(0, depth - 1); if (!depth) $("drop-hint").hidden = true; });
    pane.addEventListener("drop", (e) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      depth = 0;
      $("drop-hint").hidden = true;
      openFile(e.dataTransfer.files[0]);
    });
  }

  document.addEventListener("DOMContentLoaded", init);
})();
