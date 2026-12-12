/* Trang demo mô hình (R-06): bốn bước — mô hình, thử trực tiếp, tốt đến đâu, chưa làm được.
   Dữ liệu từ GET /api/showcase (hoặc window.SNAPSHOT ở bản tĩnh); sửa mã thì gọi POST /api/analyze.
   Mọi con số đọc từ dữ liệu, không gõ tay. */
(() => {
  "use strict";

  const STEPS = [
    { id: "model", title: "Mô hình" },
    { id: "try", title: "Thử trực tiếp" },
    { id: "results", title: "Tốt đến đâu" },
    { id: "limits", title: "Chưa làm được" },
  ];
  const SNAP = window.SNAPSHOT || null;
  const $ = (s, el = document) => el.querySelector(s);
  const stage = $("#stage");
  const tip = $("#tip");
  const state = {
    step: 0, data: null, error: null, ex: "loi",
    edits: {}, results: {}, editing: false, running: false, runError: null,
  };
  const charts = {};

  // --- định dạng ------------------------------------------------------------
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const int = (n) => (Number.isFinite(n) ? String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ".") : "?");
  const dec = (x, d = 3) => (Number.isFinite(x) ? x.toFixed(d).replace(".", ",") : "?");
  const pct = (x, d = 0) => (Number.isFinite(x) ? (x * 100).toFixed(d).replace(".", ",") + "%" : "?");
  const shortGpu = (g) => (g ? g.replace(/^NVIDIA\s+/i, "").replace(/^GeForce\s+/i, "").replace(/\s+GPU$/i, "") : "");

  // --- truy cập dữ liệu -----------------------------------------------------
  const D = () => state.data;
  const M = () => state.data.model;
  const tau = () => M().threshold;
  const exById = (id) => D().examples.find((e) => e.id === id) || D().examples[0];
  const resultOf = (id) => state.results[id] || exById(id).result || null;
  const sourceOf = (id) => state.edits[id] ?? exById(id).source;
  const isEdited = (id) => state.edits[id] != null && state.edits[id] !== exById(id).source;
  const stmts = (r) => (r && r.ok ? r.statements.slice().sort((a, b) => a.start_line - b.start_line || a.start_col - b.start_col) : []);
  function summary(id) {
    const ss = stmts(resultOf(id));
    const hits = ss.filter((s) => s.score >= tau());
    const top = ss.reduce((a, s) => (!a || s.score > a.score ? s : a), null);
    return { hits, top };
  }

  // --- nạp ------------------------------------------------------------------
  async function load() {
    if (SNAP) {
      state.data = SNAP;
      $("#snap-banner").hidden = false;
    } else {
      try {
        const r = await fetch("/api/showcase");
        const j = await r.json();
        if (!r.ok) throw new Error(j.message || `HTTP ${r.status}`);
        state.data = j;
      } catch (e) {
        state.error = `Không nạp được dữ liệu của trang: ${e.message}. Máy chủ demo còn chạy không?`;
      }
    }
    readUrl();
    render();
  }

  function readUrl() {
    const q = new URLSearchParams(location.search);
    if (state.data && q.get("vd") && state.data.examples.some((e) => e.id === q.get("vd"))) state.ex = q.get("vd");
    const n = parseInt(location.hash.slice(1), 10);
    if (n >= 1 && n <= STEPS.length) state.step = n - 1;
  }

  // --- khung ----------------------------------------------------------------
  function renderSteps() {
    $("#steps").innerHTML = STEPS.map((s, i) =>
      `<button class="step${i === state.step ? " on" : ""}" type="button" data-step="${i}"><span class="n">${i + 1}</span>${esc(s.title)}</button>`).join("");
  }

  function render() {
    renderSteps();
    hideTip();
    if (state.error) { stage.innerHTML = `<p class="err">${esc(state.error)}</p>`; return; }
    if (!state.data) { stage.innerHTML = '<p class="loading">Đang nạp…</p>'; return; }
    stage.innerHTML = [viewModel, viewTry, viewResults, viewLimits][state.step]();
    if (state.step === 0) bindCharts();
    if (state.step === 1) afterTry();
    const m = M();
    $("#foot-model").textContent = `Mô hình ${m.run_id}${m.seed != null ? ` · seed ${m.seed}` : ""} · ngưỡng τ = ${dec(m.threshold)}`
      + (m.device ? ` · chạy trên ${m.device}` : "") + (m.mock ? " · CHECKPOINT THỬ NGHIỆM" : "");
  }

  function go(n) {
    const next = Math.max(0, Math.min(STEPS.length - 1, n));
    if (next === state.step) return;
    state.step = next;
    state.editing = false;
    history.replaceState(null, "", `${location.pathname}${location.search}#${next + 1}`);
    render();
    stage.scrollTop = 0;
  }

  // ===========================================================================
  // Bước 1. Mô hình
  // ===========================================================================
  function viewModel() {
    const m = M(), d = D().data || {};
    const minutes = Number.isFinite(m.train_seconds) ? dec(m.train_seconds / 60, 1) : null;
    const gpu = shortGpu(m.gpu);
    const tiles = [
      [int(m.train_graphs), "hàm Solidity dùng để học (tập train)"],
      [int(m.train_positives), "câu lệnh nhãn 1 trong số đó"],
      [Number.isFinite(m.candidates) ? String(m.candidates) : "?", "cấu hình đã thử, giữ cấu hình tốt nhất trên validation"],
      [minutes ? `${minutes} phút` : "?", `huấn luyện ${m.epochs_run ?? "?"} epoch${gpu ? ` trên GPU ${esc(gpu)}` : ""}`],
    ];
    const log = m.log || [];
    const minLoss = log.reduce((a, r) => (Number.isFinite(r.val_loss) && (!a || r.val_loss < a.val_loss) ? r : a), null);
    const wait = Number.isFinite(m.epochs_run) && Number.isFinite(m.best_epoch) ? m.epochs_run - m.best_epoch : null;
    const chartsHtml = log.length
      ? `<div class="charts">
          <div class="chart"><h4>F1 trên tập validation</h4>${lineChart("f1", log, [{ key: "val_f1", name: "validation", cls: "val" }], { tipFmt: (v) => dec(v) })}</div>
          <div class="chart"><h4>Loss (sai số khi học)</h4>${lineChart("loss", log, [{ key: "train_loss", name: "tập học", cls: "trn" }, { key: "val_loss", name: "validation", cls: "val" }], { tipFmt: (v) => dec(v) })}</div>
        </div>
        <p class="cap">Mỗi epoch là một lượt học hết tập train. F1 trên validation tăng tới epoch ${m.best_epoch ?? "?"} (${dec(m.val_f1)})${wait != null ? `; ${wait} epoch sau đó không tốt hơn nên dừng ở epoch ${m.epochs_run}` : ""}. Mô hình giữ trọng số của epoch ${m.best_epoch ?? "?"}.${minLoss ? ` Loss trên validation thấp nhất ở epoch ${minLoss.epoch} rồi tăng, trong khi loss trên tập học vẫn giảm: nhóm chọn theo F1, thước đo dùng để đánh giá.` : ""}</p>`
      : `<p class="muted">Không có nhật ký huấn luyện trên máy này (thư mục <span class="mono">runs/</span> nằm ngoài Git).</p>`;
    return `<div class="g2">
      <div class="col">
        <div><p class="kicker">Bước 1 · Mô hình</p>
        <h2 class="title">Nhóm đã huấn luyện ra một mô hình chấm điểm từng câu lệnh</h2></div>
        <div class="flow">
          <div class="fbox"><div>Một hợp đồng Solidity<small>tệp .sol bất kỳ</small></div></div>
          <div class="arr">→</div>
          <div class="fbox hl"><div>SS-GNN<small>${Number.isFinite(m.params) ? `${int(m.params)} tham số` : "mô hình của nhóm"}</small></div></div>
          <div class="arr">→</div>
          <div class="fbox"><div>Mỗi câu lệnh một điểm từ 0 đến 1</div></div>
        </div>
        <p class="rule">Câu lệnh có điểm từ <span class="tau num">${dec(tau())}</span> trở lên thì bị báo: nó giống chỗ dễ bị <b>reentrancy</b>, tức gửi tiền hay gọi sang hợp đồng khác trước khi cập nhật sổ, để bên kia gọi ngược lại và rút tiền nhiều lần.</p>
        <div class="panel learn">
          <h3>Mô hình học từ đâu</h3>
          <p>Nhãn không do người gán. Trong ${int(d.functions)} hàm Solidity thật, nhóm tìm ra ${int(d.locked)} hàm mà lập trình viên đã tự đặt khóa chống reentrancy. Câu lệnh gọi ra ngoài trong các hàm đó là chỗ nguy hiểm (nhãn 1); mọi câu lệnh còn lại là nhãn 0.</p>
          <p>Sau khi lọc trùng còn ${int(d.dedup)} hàm, chia thành tập học, tập validation (chọn cấu hình và ngưỡng) và tập test giữ kín tới lần chạy cuối.</p>
          <p class="cap">SS-GNN đọc hai thứ: cây cú pháp của từng câu lệnh (Tree-LSTM) và đồ thị luồng chạy của cả hàm (GNN có attention theo loại câu lệnh).</p>
        </div>
      </div>
      <div class="col">
        <div class="tiles">${tiles.map(([v, l]) => `<div class="tile"><div class="v">${v}</div><div class="l">${l}</div></div>`).join("")}</div>
        <div class="panel"><h3>Quá trình huấn luyện</h3>${chartsHtml}</div>
      </div>
    </div>`;
  }

  function niceScale(maxV) {                    // trục từ 0, tối đa 5 vạch, bước tròn
    for (const step of [0.05, 0.1, 0.2, 0.25, 0.5, 1, 2, 5, 10]) {
      const top = Math.ceil(maxV / step - 1e-9) * step;
      if (top / step <= 5) return { top, step, digits: Math.abs(step * 10 - Math.round(step * 10)) < 1e-9 ? 1 : 2 };
    }
    return { top: maxV, step: maxV / 4, digits: 2 };
  }

  function lineChart(id, log, series, opt) {
    const W = 330, H = 240, L = 30, R = 64, T = 18, B = 24;
    const e0 = log[0].epoch, e1 = log[log.length - 1].epoch;
    const vals = series.flatMap((s) => log.map((r) => r[s.key]).filter(Number.isFinite));
    const sc = niceScale(Math.max(...vals) * 1.05);
    const yMin = 0, yMax = sc.top;
    const x = (e) => L + ((e - e0) / Math.max(1, e1 - e0)) * (W - L - R);
    const y = (v) => T + (1 - (v - yMin) / (yMax - yMin)) * (H - T - B);
    const ticks = [];
    for (let v = 0; v <= yMax + 1e-9; v += sc.step) ticks.push(v);
    const fmt = (v) => dec(v, sc.digits);
    const xt = [e0, ...[10, 20, 30, 40, 50, 60].filter((e) => e > e0 + 3 && e < e1 - 3), e1];
    const best = M().best_epoch;
    const paths = series.map((s) => {
      const pts = log.filter((r) => Number.isFinite(r[s.key])).map((r) => `${x(r.epoch).toFixed(1)},${y(r[s.key]).toFixed(1)}`);
      return `<polyline class="line ${s.cls}" points="${pts.join(" ")}"/>`;
    }).join("");
    let ends = series.map((s) => {
      const last = [...log].reverse().find((r) => Number.isFinite(r[s.key]));
      return { s, ly: y(last[s.key]) };
    });
    if (ends.length === 2 && Math.abs(ends[0].ly - ends[1].ly) < 14) {     // nhãn cuối đường quá gần: tách ra
      const [a, b] = ends[0].ly < ends[1].ly ? [ends[0], ends[1]] : [ends[1], ends[0]];
      const mid = (a.ly + b.ly) / 2; a.ly = mid - 7; b.ly = mid + 7;
    }
    const endLabels = ends.map(({ s, ly }) => `<text class="end-l ${s.cls}" x="${W - R + 6}" y="${(ly + 4).toFixed(1)}">${esc(s.name)}</text>`).join("");
    const bestLine = Number.isFinite(best) && best >= e0 && best <= e1
      ? `<line class="best" x1="${x(best)}" x2="${x(best)}" y1="${T - 6}" y2="${H - B}"/><text class="best-l" x="${x(best) - 4}" y="${T - 8}" text-anchor="end">epoch ${best} được giữ</text>`
      : "";
    charts[id] = { log, series, x, y, e0, e1, W, H, L, R, T, B, opt };
    return `<svg class="lc" id="chart-${id}" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(series.map((s) => s.name).join(", "))} theo epoch">
      <g class="grid">${ticks.map((v) => `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/>`).join("")}</g>
      <g class="axis">${ticks.map((v) => `<text x="${L - 5}" y="${y(v) + 4}" text-anchor="end">${fmt(v)}</text>`).join("")}
        ${xt.map((e) => `<text x="${x(e)}" y="${H - 6}" text-anchor="middle">${e}</text>`).join("")}</g>
      ${bestLine}${paths}${endLabels}
      <g class="hover" visibility="hidden"><line class="cross" y1="${T}" y2="${H - B}"/>${series.map((s) => `<circle class="dot" r="4" style="fill:var(--${s.cls === "val" ? "accent" : "train"})" data-k="${s.key}"/>`).join("")}</g>
      <rect class="hit" x="${L}" y="${T}" width="${W - L - R}" height="${H - T - B}"/>
    </svg>`;
  }

  function bindCharts() {
    for (const id of Object.keys(charts)) {
      const svg = document.getElementById(`chart-${id}`);
      if (!svg) continue;
      const c = charts[id];
      const hover = svg.querySelector(".hover");
      const hit = svg.querySelector(".hit");
      hit.addEventListener("mousemove", (ev) => {
        const box = svg.getBoundingClientRect();
        const px = ((ev.clientX - box.left) / box.width) * c.W;
        const e = Math.round(c.e0 + ((px - c.L) / (c.W - c.L - c.R)) * (c.e1 - c.e0));
        const r = c.log.find((row) => row.epoch === Math.max(c.e0, Math.min(c.e1, e)));
        if (!r) return;
        hover.setAttribute("visibility", "visible");
        const cx = c.x(r.epoch);
        hover.querySelector(".cross").setAttribute("x1", cx);
        hover.querySelector(".cross").setAttribute("x2", cx);
        hover.querySelectorAll(".dot").forEach((dot) => {
          const v = r[dot.dataset.k];
          dot.setAttribute("cx", cx);
          dot.setAttribute("cy", Number.isFinite(v) ? c.y(v) : -99);
        });
        showTip(ev, `<b>Epoch ${r.epoch}</b>${r.epoch === M().best_epoch ? " · được giữ" : ""}<br>`
          + c.series.map((s) => `${esc(s.name)}: ${c.opt.tipFmt(r[s.key])}`).join("<br>"));
      });
      hit.addEventListener("mouseleave", () => { hover.setAttribute("visibility", "hidden"); hideTip(); });
    }
  }

  function showTip(ev, html) {
    tip.innerHTML = html;
    tip.hidden = false;
    const w = tip.offsetWidth, h = tip.offsetHeight;
    let left = ev.clientX + 14, top = ev.clientY - h - 10;
    if (left + w > window.innerWidth - 8) left = ev.clientX - w - 14;
    if (top < 8) top = ev.clientY + 16;
    tip.style.left = `${left}px`;
    tip.style.top = `${top}px`;
  }
  function hideTip() { tip.hidden = true; }

  // ===========================================================================
  // Bước 2. Thử trực tiếp
  // ===========================================================================
  function viewTry() {
    const ex = exById(state.ex);
    const r = resultOf(ex.id);
    const t = tau();
    const edited = isEdited(ex.id);
    const chips = D().examples.map((e, i) =>
      `<button class="ex${e.id === ex.id ? " on" : ""}" type="button" data-ex="${esc(e.id)}"><b>${i + 1}. ${esc(e.title)}</b><span>${esc(e.note)}</span></button>`).join("");
    const live = !SNAP;
    let buttons = "";
    if (live && state.editing) {
      buttons = `<button class="btn primary" type="button" data-act="run"${state.running ? " disabled" : ""}>Chấm lại <kbd>Ctrl</kbd>+<kbd>Enter</kbd></button>
                 <button class="btn" type="button" data-act="cancel"${state.running ? " disabled" : ""}>Hủy</button>`;
    } else if (live) {
      buttons = `<button class="btn" type="button" data-act="edit">Sửa mã <kbd>E</kbd></button>`
        + (edited ? `<button class="btn" type="button" data-act="restore">Khôi phục mã gốc</button>` : "");
    }
    const head = `<div class="ph"><span class="file mono">${esc(ex.file || "HeoDat.sol")}</span>
        <span class="muted small">${r && r.solc_version ? `solc ${esc(r.solc_version)}` : ""}</span>
        <span class="grow">${state.running ? '<span class="running">Đang chấm…</span>' : ""}</span>${buttons}</div>`;
    const err = state.runError ? `<p class="err small" style="padding:0 0 8px">${esc(state.runError)}</p>` : "";
    const left = state.editing
      ? `${err}<textarea class="edit" spellcheck="false" aria-label="Mã Solidity">${esc(sourceOf(ex.id))}</textarea>`
      : codeView(sourceOf(ex.id), stmts(r), t);
    return `<p class="kicker">Bước 2 · Thử trực tiếp</p>
      <h2 class="title">Mô hình làm được gì: đưa vào một hợp đồng, nó chỉ ra câu lệnh nào cần xem lại</h2>
      <div class="ex-row">${chips}</div>
      <div class="try">
        <div class="panel">${head}${left}</div>
        <div class="panel">${resultView(ex, r, t, edited)}</div>
      </div>`;
  }

  function codeView(source, ss, t) {
    const lines = source.replace(/\r\n?/g, "\n").replace(/\n$/, "").split("\n");
    const hitLines = new Set();
    const byLine = {};
    for (const s of ss) {
      (byLine[s.start_line] = byLine[s.start_line] || []).push(s);
      if (s.score >= t) for (let l = s.start_line; l <= s.end_line; l++) hitLines.add(l);
    }
    return `<div class="code" id="code">${lines.map((text, i) => {
      const n = i + 1;
      const chips = (byLine[n] || []).map((s) =>
        `<span class="chip${s.score >= t ? " hit" : s.score >= 0.5 ? " near" : ""}" title="${esc(s.code)}">${dec(s.score)}</span>`).join("");
      return `<div class="ln${hitLines.has(n) ? " hit" : ""}"><span class="no">${n}</span><span class="src">${esc(text) || " "}</span><span>${chips}</span></div>`;
    }).join("")}</div>`;
  }

  function resultView(ex, r, t, edited) {
    if (!r) return `<p class="muted">Chưa có kết quả cho ví dụ này.</p>`;
    if (!r.ok) return `<p class="err">${esc(r.message || "Không chấm được.")}</p>`;
    const ss = stmts(r);
    const hits = ss.filter((s) => s.score >= t);
    const top = ss.reduce((a, s) => (!a || s.score > a.score ? s : a), null);
    const verdict = hits.length
      ? `<div class="verdict hit"><span class="ico">!</span><div>Báo ${hits.length} câu lệnh: dòng ${hits.map((s) => s.start_line).join(", ")}
           <div class="small muted" style="font-weight:400">điểm ${hits.map((s) => dec(s.score)).join(", ")} · ngưỡng ${dec(t)}</div></div></div>`
      : `<div class="verdict none"><span class="ico">–</span><div>Không báo câu lệnh nào
           <div class="small muted" style="font-weight:400">${top ? `điểm cao nhất ${dec(top.score)} (dòng ${top.start_line}), dưới ngưỡng ${dec(t)}` : "không có câu lệnh nào để chấm"}</div></div></div>`;
    const see = edited
      ? `<p class="see edited">Mã đã sửa: kết quả là của mã đang hiện bên trái.</p>`
      : `<p class="see">${esc(ex.see)}</p>`;
    const groups = [];
    for (const s of ss) {
      const key = `${s.contract}.${s.function}`;
      let g = groups.find((x) => x.key === key);
      if (!g) groups.push((g = { key, name: s.function, items: [] }));
      g.items.push(s);
    }
    const bars = groups.map((g) => `<div class="fn-h">Hàm ${esc(g.name)}</div>${g.items.map((s) => {
      const hit = s.score >= t;
      return `<div class="sbar${hit ? " hit" : ""}"><span class="l">dòng ${s.start_line}</span><span class="c" title="${esc(s.code)}">${esc(s.code)}</span>
        <span class="t"><i style="width:${(Math.max(0, Math.min(1, s.score)) * 100).toFixed(1)}%"></i><u style="left:calc(${(t * 100).toFixed(1)}% - 1px)"></u></span><span class="v">${dec(s.score)}</span></div>`;
    }).join("")}`).join("");
    return `${verdict}${see}<h3 style="margin-top:14px">Điểm của từng câu lệnh</h3><div class="sbars">${bars}</div>
      <p class="cap">Vạch đứng là ngưỡng τ = ${dec(t)}, chọn trên tập validation. Điểm gần 1: câu lệnh giống chỗ lập trình viên hay đặt khóa chống reentrancy.</p>`;
  }

  function afterTry() {
    if (state.editing) {
      const ta = $("textarea.edit");
      if (ta) { ta.focus(); ta.setSelectionRange(0, 0); ta.scrollTop = 0; }
      return;
    }
    const code = $("#code");
    const first = code && code.querySelector(".ln.hit");
    if (first && code.scrollHeight > code.clientHeight) code.scrollTop = Math.max(0, first.offsetTop - code.clientHeight / 3);
  }

  async function runEdited() {
    const ta = $("textarea.edit");
    if (!ta || state.running) return;
    const src = ta.value;
    const id = state.ex;
    if (src === exById(id).source) {             // không đổi gì: quay về kết quả gốc
      delete state.edits[id]; delete state.results[id];
      state.editing = false; state.runError = null; render(); return;
    }
    state.edits[id] = src;
    state.running = true; state.runError = null; render();
    try {
      const resp = await fetch("/api/analyze", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source: src, filename: exById(id).file || "HeoDat.sol" }) });
      const j = await resp.json();
      if (!resp.ok || !j.ok) throw new Error(j.message || `HTTP ${resp.status}`);
      state.results[id] = j;
      state.editing = false;
    } catch (e) {
      state.runError = `Không chấm được: ${e.message}`;
    }
    state.running = false;
    render();
  }

  // ===========================================================================
  // Bước 3. Tốt đến đâu
  // ===========================================================================
  function viewResults() {
    const t = D().test, c = D().compare || { metrics: [], bootstrap: [] };
    const met = Object.fromEntries((c.metrics || []).map((m) => [m.method, m]));
    let left;
    if (t) {
      left = `<div class="funnel">
          <div class="frow"><span class="v">${int(t.statements)}</span><span class="t">câu lệnh trong tập test<small>${int(t.graphs)} hàm của ${int(t.contracts)} hợp đồng, mô hình chưa từng thấy</small></span></div>
          <div class="fdown">↓</div>
          <div class="frow"><span class="v">${int(t.candidates)}</span><span class="t">câu lệnh có lời gọi ra ngoài<small>luật đơn giản nhất báo hết số này</small></span></div>
          <div class="fdown">↓</div>
          <div class="frow flag"><span class="v">${int(t.flagged)}</span><span class="t">câu lệnh mô hình báo<small>điểm vượt ngưỡng τ</small></span></div>
          <div class="fdown">↓</div>
          <div class="frow ok"><span class="v">${int(t.tp)}</span><span class="t">câu lệnh báo đúng chỗ có nhãn 1<small>${pct(t.precision)} số câu đã báo</small></span></div>
        </div>
        <p class="callout">Tập test có <b>${int(t.positives)}</b> câu lệnh nhãn 1: mô hình tìm ra <b>${int(t.tp)}</b> (${pct(t.recall)}), bỏ sót ${int(t.fn)}.</p>
        <p class="cap">Số đếm của chính mô hình trong demo (lần huấn luyện seed ${t.seed}, F1 ${dec(t.f1)}). Tập test được giữ kín, chỉ chạy với cấu hình đã chốt.</p>`;
    } else {
      left = `<p class="muted">Không có số đếm trên tập test của checkpoint này trên máy (tệp <span class="mono">metrics-test.json</span> trong thư mục run).</p>`;
    }
    const max = Math.max(0.01, ...(c.metrics || []).map((m) => m.f1 || 0));
    const bars = (c.metrics || []).map((m) => `<div class="hbar${m.method === "ssgnn" ? " me" : ""}"><span class="l">${esc(m.label)}</span>
        <span class="tr"><span class="b" style="width:${((m.f1 || 0) / max * 82).toFixed(1)}%"></span><span class="v">${dec(m.f1)}</span></span></div>`).join("");
    const me = met.ssgnn, rule = met.b0a;
    const oneIn = me && rule && me.precision && rule.precision
      ? `<p class="callout">Cứ khoảng <b>${Math.round(1 / me.precision)}</b> câu mô hình báo thì 1 câu đúng nhãn; luật “báo mọi lời gọi ra ngoài” phải báo khoảng <b>${Math.round(1 / rule.precision)}</b> câu mới trúng 1.</p>` : "";
    const yes = (c.bootstrap || []).filter((b) => b.verdict === "SS-GNN tốt hơn");
    const no = (c.bootstrap || []).filter((b) => b.verdict !== "SS-GNN tốt hơn");
    const name = (b) => `${esc(b.label)}${b.subset && b.subset !== "toàn bộ test" ? ` <span class="muted small">(trên ${esc(b.subset)})</span>` : ""}`;
    const verdicts = (c.bootstrap || []).length ? `<div class="vlist">
        ${yes.length ? `<div class="vrow"><span class="tag yes">Hơn rõ</span><span>${yes.map(name).join(" · ")}</span></div>` : ""}
        ${no.length ? `<div class="vrow"><span class="tag no">Chưa hơn rõ</span><span>${no.map(name).join(" · ")}</span></div>` : ""}
      </div>` : "";
    const seeds = me ? `SS-GNN, B2, B3: trung bình ${me.n} lần huấn luyện; luật và Slither chạy một lần.` : "";
    return `<p class="kicker">Bước 3 · Tốt đến đâu</p>
      <h2 class="title">Trên dữ liệu chưa từng thấy, mô hình thu hẹp chỗ cần xem từ hàng nghìn câu lệnh xuống vài trăm</h2>
      <div class="g2">
        <div class="col">${left}</div>
        <div class="col"><div class="panel"><h3>So với các cách khác: F1 trên tập test</h3>
          <div class="hbars">${bars}</div><div class="after-bars">${oneIn}${verdicts}</div>
          <p class="cap">F1 cân bằng giữa báo đúng và tìm đủ (cao hơn là tốt hơn). “Hơn rõ”: khoảng tin cậy bootstrap 95% của chênh lệch F1 nằm hẳn trên 0. ${seeds}</p>
        </div></div>
      </div>`;
  }

  // ===========================================================================
  // Bước 4. Chưa làm được
  // ===========================================================================
  function viewLimits() {
    const lim = D().limits || {};
    const card = (title, ev, exId) => `<div class="card"><h3>${title}</h3><p class="ev">${ev}</p>
      ${exId && D().examples.some((e) => e.id === exId) ? `<div class="row"><button class="btn" type="button" data-ex="${exId}" data-goto="1">Xem trên mô hình →</button></div>` : ""}</div>`;
    const s = (id) => summary(id);
    const flagText = (id, yes, no) => {
      const { hits, top } = s(id);
      return hits.length ? yes(hits[0]) : no(top);
    };
    const c1 = flagText("dasua",
      (h) => `Ví dụ “Đã sửa thứ tự” gạch sổ trước rồi mới gửi tiền, là cách viết an toàn, mà dòng gửi tiền vẫn bị báo, điểm <b>${dec(h.score)}</b>. Mô hình nhận ra dạng lời gọi gửi tiền, chưa xét nó đứng trước hay sau.`,
      (top) => `Ví dụ “Đã sửa thứ tự”: lần này không bị báo (điểm cao nhất ${dec(top && top.score)}).`);
    const c2 = flagText("cokhoa",
      (h) => `Hàm rút tiền đã có khóa <span class="mono">nonReentrant</span> mà dòng gửi tiền vẫn bị báo, điểm <b>${dec(h.score)}</b>. Mô hình chỉ đọc thân hàm; khóa đặt ở modifier, nằm ngoài thân hàm.`,
      (top) => `Ví dụ “Đã có khóa”: lần này không bị báo (điểm cao nhất ${dec(top && top.score)}).`);
    const e = lim.errors;
    const ctx = e && e.n && Number.isFinite(e.context) ? ` Trong ${int(e.n)} lỗi nhóm đọc lại trên tập test, <b>${int(e.context)}</b> lỗi (${pct(e.context / e.n, 1)}) do thiếu ngữ cảnh ngoài hàm như vậy.` : "";
    const c3 = flagText("hamphu",
      (h) => `Ví dụ “Gửi tiền qua hàm phụ” bị báo ở dòng ${h.start_line}, điểm ${dec(h.score)}.${ctx}`,
      (top) => `Ví dụ “Gửi tiền qua hàm phụ” có lỗi mà không câu lệnh nào vượt ngưỡng${top ? ` (cao nhất ${dec(top.score)}, dòng ${top.start_line})` : ""}: mô hình chấm từng hàm riêng, không biết hàm <span class="mono">guiRa</span> gửi tiền.${ctx}`);
    const a = lim.audit;
    const c4 = a && a.n
      ? `Chấm tay ${int(a.n)} câu lệnh nhãn 1: chỉ <b>${int(a.exploitable)}</b> câu khai thác được thật. Mô hình học “chỗ lập trình viên hay đặt khóa”, nên điểm cao nghĩa là “nên xem lại”, chưa phải “chắc chắn có lỗi”.`
      : "Nhãn tự sinh phản ánh chỗ lập trình viên đặt khóa, chưa phải lỗ hổng đã được xác nhận.";
    const t = D().test, me = (D().compare?.metrics || []).find((m) => m.method === "ssgnn");
    const graders = e && e.graders && e.graders.length ? e.graders.join(", ") : "";
    return `<p class="kicker">Bước 4 · Chưa làm được</p>
      <h2 class="title">Mô hình khoanh vùng cần xem, chưa thay được người kiểm tra</h2>
      <div class="cards">
        ${card("Chưa phân biệt thứ tự trước sau", c1, "dasua")}
        ${card("Không thấy khóa đặt ở modifier", c2, "cokhoa")}
        ${card("Không nhìn sang hàm khác", c3, "hamphu")}
        ${card("Nhãn chưa phải lỗ hổng đã xác nhận", c4, null)}
      </div>
      <div class="closing"><b>Tóm lại:</b> từ nhãn tự sinh, nhóm huấn luyện được một mô hình chỉ ra từng câu lệnh cần xem lại.${me && me.precision ? ` Trên tập test, cứ khoảng ${Math.round(1 / me.precision)} câu nó báo thì 1 câu đúng nhãn, hơn rõ các luật và Slither.` : ""} Nó chưa hiểu thứ tự, khóa và hàm khác, nên là công cụ khoanh vùng cho người kiểm tra.</div>
      ${graders ? `<p class="cap">Phân loại lỗi và chấm nhãn tay do tác tử ${esc(graders)} làm theo quy trình của nhóm, chưa phải chuyên gia; báo cáo ghi rõ điều này.</p>` : ""}`;
  }

  // --- sự kiện --------------------------------------------------------------
  $("#steps").addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-step]");
    if (b) go(+b.dataset.step);
  });

  stage.addEventListener("click", (ev) => {
    const exBtn = ev.target.closest("[data-ex]");
    if (exBtn) {
      state.ex = exBtn.dataset.ex;
      state.editing = false; state.runError = null;
      const q = new URLSearchParams(location.search); q.set("vd", state.ex);
      history.replaceState(null, "", `${location.pathname}?${q}#${state.step + 1}`);
      if (exBtn.dataset.goto != null) go(+exBtn.dataset.goto); else render();
      return;
    }
    const act = ev.target.closest("[data-act]");
    if (!act) return;
    const a = act.dataset.act;
    if (a === "edit") { state.editing = true; state.runError = null; render(); }
    else if (a === "cancel") { state.editing = false; state.runError = null; render(); }
    else if (a === "run") runEdited();
    else if (a === "restore") { delete state.edits[state.ex]; delete state.results[state.ex]; state.runError = null; render(); }
  });

  function toggleFull() {
    if (document.fullscreenElement) document.exitFullscreen?.();
    else document.documentElement.requestFullscreen?.();
  }
  $("#btn-full").addEventListener("click", toggleFull);

  document.addEventListener("keydown", (ev) => {
    if (ev.target.matches && ev.target.matches("textarea")) {
      if ((ev.ctrlKey || ev.metaKey) && ev.key === "Enter") { ev.preventDefault(); runEdited(); }
      else if (ev.key === "Escape") { ev.preventDefault(); state.editing = false; state.runError = null; render(); }
      return;
    }
    if (ev.ctrlKey || ev.altKey || ev.metaKey) return;
    if (ev.key === "ArrowRight" || ev.key === "PageDown") { ev.preventDefault(); go(state.step + 1); }
    else if (ev.key === "ArrowLeft" || ev.key === "PageUp") { ev.preventDefault(); go(state.step - 1); }
    else if (/^[1-4]$/.test(ev.key)) go(+ev.key - 1);
    else if (ev.key === "f" || ev.key === "F") toggleFull();
    else if ((ev.key === "e" || ev.key === "E") && state.step === 1 && !SNAP && state.data) {
      ev.preventDefault(); state.editing = true; state.runError = null; render();
    }
  });

  window.addEventListener("hashchange", () => {
    const n = parseInt(location.hash.slice(1), 10);
    if (n >= 1 && n <= STEPS.length && n - 1 !== state.step) { state.step = n - 1; render(); }
  });

  load();
})();
