/* Trang toàn trình (R-06): một hợp đồng đi qua mọi phần nhóm đã làm. Dữ liệu lấy từ /api/journey/<mẫu> và
   /api/overview của máy chủ demo, hoặc từ window.SNAPSHOT trong bản HTML tĩnh. Không tải gì từ mạng. */
(() => {
  "use strict";

  const SNAP = window.SNAPSHOT || null;
  const STEPS = [
    { id: "data", title: "Dữ liệu", codes: ["P-02", "S-01", "D-01", "D-02", "D-03", "D-04", "D-05", "D-06", "D-08", "D-10"] },
    { id: "graph", title: "Đồ thị mã", codes: ["P-03", "S-02", "G-01", "G-02", "G-03", "G-04", "G-05"] },
    { id: "model", title: "Mô hình", codes: ["P-04", "M-01", "M-02", "M-03", "M-04", "X-01"] },
    { id: "detect", title: "Phát hiện", codes: ["I-03", "X-06"] },
    { id: "results", title: "Kết quả", codes: ["S-03", "E-01", "E-02", "E-03", "E-04", "X-01"] },
    { id: "errors", title: "Lỗi và nhãn", codes: ["D-07", "D-09", "E-05"] },
    { id: "repro", title: "Tái lập", codes: ["P-05", "I-01", "I-02", "I-04"] },
    { id: "summary", title: "Tổng kết", codes: [] },
  ];
  const SAMPLES = [
    { id: "d3", name: "Mẫu 3 · có khóa nonReentrant" },
    { id: "d1", name: "Mẫu 1 · reentrancy kinh điển" },
    { id: "d2", name: "Mẫu 2 · đã sửa thứ tự" },
    { id: "d4", name: "Mẫu 4 · câu lệnh nhiều dòng" },
  ];
  const EDGE_VI = { seq: "", true: "đúng", false: "sai", loop_back: "quay lại", break: "break", continue: "continue",
    return: "return", revert: "revert" };
  const NEUTRAL_VI = { contract_without_sbp: "hợp đồng không có khóa nào", unguarded_in_sbp_contract: "hàm không khóa trong hợp đồng có khóa" };
  const EXCLUDED_VI = { no_external_call: "hàm có khóa nhưng không có lời gọi ra ngoài", sbp_helper: "hàm phụ của khóa",
    reachable_from_guarded: "được gọi từ hàm có khóa", multiple_sbp_kinds: "có nhiều loại khóa",
    assembly_external_call: "lời gọi trong assembly" };
  const AUDIT_VI = { dung: "đúng", khong_khai_thac: "có lời gọi nhưng không khai thác được", khong_lien_quan: "không liên quan reentrancy",
    nghi_lo_hong: "nghi có lỗ hổng" };
  const METHOD_SHORT = { ssgnn: "SS-GNN", b2: "B2", b3: "B3", b0a: "B0a", b0b: "B0b", b1: "B1 (Slither)" };
  const GROUPS = [
    ["P", "Đặc tả và khung"], ["S", "Schema dữ liệu"], ["D", "Dữ liệu"], ["G", "Đồ thị mã"], ["M", "Mô hình"],
    ["E", "Đánh giá"], ["I", "Tích hợp và tái lập"], ["R", "Báo cáo và trình bày"], ["X", "Mở rộng"],
  ];

  const state = { step: 0, sample: "d3", journey: null, overview: null, fn: null, node: null, cache: {} };
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const int = (n) => (n == null ? "?" : Number(n).toLocaleString("vi-VN"));
  const dec = (x, d = 4) => (x == null ? "—" : Number(x).toFixed(d).replace(".", ","));
  const pct = (a, b) => (b ? (100 * a / b).toFixed(1).replace(".", ",") + "%" : "—");
  const score = (s) => (s < 0.001 ? "<0,001" : dec(s, 3));

  // ------------------------------------------------------------------ nạp dữ liệu
  async function getJSON(url) {
    const r = await fetch(url, { cache: "no-store" });
    const j = await r.json().catch(() => ({}));
    if (!r.ok || j.ok === false) throw new Error(j.message || `lỗi ${r.status}`);
    return j;
  }
  async function loadOverview() {
    state.overview = SNAP ? SNAP.overview : await getJSON("/api/overview");
  }
  async function loadJourney(sid) {
    if (state.cache[sid]) return state.cache[sid];
    const j = SNAP ? SNAP.journeys[sid] : await getJSON(`/api/journey/${sid}`);
    if (!j) throw new Error("bản tĩnh không có mẫu này");
    state.cache[sid] = j;
    return j;
  }
  async function selectSample(sid) {
    state.sample = sid;
    state.journey = null;
    render();
    try {
      state.journey = await loadJourney(sid);
      const fns = state.journey.functions;
      const withLab = fns.findIndex((f) => f.nodes.some((n) => n.label === 1));
      const withFlag = fns.findIndex((f) => f.nodes.some((n) => !n.virtual && maxScore(n) >= 0.5));
      state.fn = withLab >= 0 ? withLab : withFlag >= 0 ? withFlag : 0;
      state.node = pickNode(fns[state.fn]);
      updateToolLink();
      updateFoot();
    } catch (e) {
      state.journey = { error: e.message };
    }
    render();
  }
  const maxScore = (n) => Math.max(...Object.values(n.scores || { x: 0 }));
  function pickNode(fn) {
    if (!fn) return null;
    const real = fn.nodes.filter((n) => !n.virtual);
    const best = real.find((n) => n.label === 1) || real.slice().sort((a, b) => maxScore(b) - maxScore(a))[0];
    return best ? best.id : null;
  }
  function updateToolLink() {
    const a = $("tool-link");
    if (SNAP && state.journey && state.journey.file) a.href = state.journey.file.replace(/\.sol$/, ".html");
    else a.href = "/";
  }
  function updateFoot() {
    const j = state.journey;
    if (!j || !j.models || !j.models.length) return;
    const m = j.models[0];
    $("foot-model").textContent = `Mô hình chính ${m.run_id} · τ = ${dec(m.threshold, 3)} · ${j.models.length} mô hình đã nạp`;
  }

  // ------------------------------------------------------------------ khung
  function renderSteps() {
    $("steps").innerHTML = STEPS.map((s, i) =>
      `<button class="step-btn" type="button" data-step="${i}" ${i === state.step ? 'aria-current="step"' : ""}><span class="n">${i + 1}</span>${esc(s.title)}</button>`).join("");
  }
  function head(step, title, lead) {
    const codes = STEPS[step].codes.map((c) => `<span class="code-chip">${c}</span>`).join("");
    return `<div class="step-head"><h2>${title}</h2><div class="codes">${codes}</div><p class="lead">${lead}</p></div>`;
  }
  function render() {
    renderSteps();
    const st = $("stage");
    const id = STEPS[state.step].id;
    const needsJourney = ["data", "graph", "model", "detect"].includes(id);
    if (!state.overview) { st.innerHTML = `<p class="loading">Đang nạp số liệu…</p>`; return; }
    if (needsJourney && !state.journey) { st.innerHTML = `<p class="loading">Đang chạy chuỗi xử lý trên ${esc(state.sample)}: biên dịch, nhận khóa, gỡ khóa, gán nhãn, dựng đồ thị, chấm điểm… (lần đầu khoảng 15 giây)</p>`; return; }
    if (needsJourney && state.journey.error) { st.innerHTML = `<p class="fail">Không chạy được: ${esc(state.journey.error)}</p>`; return; }
    const fn = { data: viewData, graph: viewGraph, model: viewModel, detect: viewDetect, results: viewResults,
      errors: viewErrors, repro: viewRepro, summary: viewSummary }[id];
    try { st.innerHTML = fn(); } catch (e) { st.innerHTML = `<p class="fail">Lỗi hiển thị: ${esc(e.message)}</p>`; console.error(e); }
    st.scrollTop = 0;
    st.querySelectorAll(".code").forEach((c) => {           // cuộn tới dòng đáng xem: dòng gỡ khóa, nhãn 1, vượt ngưỡng
      const t = c.querySelector("del, .ln.lab, .ln.hit");
      const ln = t && t.closest(".ln");
      if (ln && ln.offsetTop + ln.offsetHeight > c.clientHeight) c.scrollTop = Math.max(0, ln.offsetTop - c.clientHeight / 3);
    });
  }
  function go(i) {
    state.step = Math.max(0, Math.min(STEPS.length - 1, i));
    history.replaceState(null, "", `#${state.step + 1}`);
    render();
  }

  // ------------------------------------------------------------------ mã nguồn
  function linesOf(fn, pred) {
    const s = new Set();
    for (const f of fn) for (const n of f.nodes) if (!n.virtual && pred(n, f)) for (let l = n.span.start_line; l <= n.span.end_line; l++) s.add(l);
    return s;
  }
  function codeView(text, o = {}) {
    const lines = text.replace(/\r\n?/g, "\n").split("\n");
    if (lines.length && lines[lines.length - 1] === "") lines.pop();
    return `<div class="code">${lines.map((t, i) => {
      const no = i + 1;
      let cls = o.lab && o.lab.has(no) ? "lab" : o.hit && o.hit.has(no) ? "hit" : o.lock && o.lock.has(no) ? "lock" : "";
      let tx = esc(t);
      const del = o.del && o.del[no];
      if (del) { const k = tx.indexOf(esc(del)); if (k >= 0) tx = tx.slice(0, k) + `<del>${esc(del)}</del>` + tx.slice(k + esc(del).length); }
      const side = (o.side && o.side[no]) || "";
      return `<div class="ln ${cls}"><span class="no">${no}</span><span class="tx">${tx || " "}</span><span>${side}</span></div>`;
    }).join("")}</div>`;
  }

  // ------------------------------------------------------------------ 1. dữ liệu
  function viewData() {
    const j = state.journey, d = j.data, ov = state.overview;
    const acc = d.hits.filter((h) => h.accepted);
    const v = d.variants.find((x) => x.source) || null;
    const labLines = linesOf(j.functions, (n) => n.label === 1);
    let colA, colB, colC;
    const lockLines = new Set(acc.map((h) => h.modifier_line).filter(Boolean).flatMap((l) => [l, l + 1, l + 2, l + 3, l + 4]));
    if (acc.length && v) {
      const del = {};
      v.removed.forEach((r) => { del[r.line] = r.text.trim(); });
      const h = acc[0];
      colA = `<div class="card"><h3><span class="k">1</span>Mã gốc: hàm có khóa</h3>
        <p class="small" style="margin-bottom:8px"><span class="tag blue">${esc(h.type)}</span> <b class="mono">${esc(h.name)}</b> trên hàm <b class="mono">${esc(h.function)}</b>, khóa kiểu <b>${esc(h.pattern)}</b> trên biến <span class="mono">${esc(h.lock_var || "?")}</span></p>
        ${codeView(j.source, { lock: lockLines, del })}</div>`;
      const ok = v.status === "ok";
      colB = `<div class="card"><h3><span class="k">2</span>Gỡ khóa và kiểm chứng</h3>
        <ul class="checks">
          <li><span class="ic ok">✓</span><span>Nhận khóa ${esc(h.type)} <span class="mono">${esc(h.name)}</span> (D-03): luật dựa trên cấu trúc AST, không dựa vào tên</span></li>
          <li><span class="ic ok">✓</span><span>Xóa đúng ${int(v.removed_bytes)} byte của lời gọi modifier ở dòng ${v.removed.map((r) => r.line).join(", ")} (D-04)</span></li>
          <li><span class="ic ${ok ? "ok" : "no"}">${ok ? "✓" : "✗"}</span><span>Biên dịch lại bằng solc ${esc(d.solc_version)} và so AST: ${ok ? "chỉ khác đúng nút đã gỡ" : esc(v.reason || v.status)}</span></li>
          <li><span class="ic ok">✓</span><span>Luật L1 (D-05): trong hàm đã gỡ khóa, mọi câu lệnh có lời gọi ra ngoài thành <span class="tag lab1">nhãn 1</span>; câu lệnh khác nhãn 0</span></li>
        </ul>
        <p class="note">Ý của bài báo: lập trình viên chỉ đặt khóa ở chỗ họ thấy nguy hiểm. Gỡ khóa đi, ta có một hàm “trông như có lỗi” kèm vị trí, mà không ai phải gán nhãn tay.</p></div>`;
      const sideTags = {};
      labLines.forEach((l) => { sideTags[l] = '<span class="tag lab1">nhãn 1</span>'; });
      colC = `<div class="card"><h3><span class="k">3</span>Biến thể đã gỡ khóa và nhãn</h3>
        ${codeView(v.source, { lab: labLines, side: sideTags })}
        ${samplesList(d)}</div>`;
    } else {
      colA = `<div class="card"><h3><span class="k">1</span>Mã gốc</h3>${codeView(j.source, {})}</div>`;
      colB = `<div class="card"><h3><span class="k">2</span>Không có khóa để gỡ</h3>
        <ul class="checks"><li><span class="ic mid">–</span><span>Bộ nhận khóa (D-03) không thấy khóa chống reentrancy nào trong mẫu này${d.hits.length ? ` (có ${d.hits.length} ứng viên bị từ chối)` : ""}.</span></li>
        <li><span class="ic mid">–</span><span>Mọi hàm đi theo ngả <b>original_unguarded</b>: mọi câu lệnh nhãn 0 (mẫu trung tính).</span></li></ul>
        <p class="note">Chọn <b>Mẫu 3</b> để xem trọn bước gỡ khóa và gán nhãn.</p></div>`;
      colC = `<div class="card"><h3><span class="k">3</span>Mẫu sinh ra</h3>${samplesList(d)}</div>`;
    }
    return head(0, "Nhãn tự sinh từ những chỗ lập trình viên đã đặt khóa",
      "Đây là đúng mã nhóm đã dùng để dựng <b>data-v1</b> (D-02 → D-05 → G-04), chạy trực tiếp trên mẫu đang chọn. Hàng dưới là số liệu khi chạy trên cả kho mã.")
      + `<div class="grid g3">${colA}${colB}${colC}</div>` + funnel(ov.funnel);
  }
  function samplesList(d) {
    const rows = d.samples.map((s) => `<li><span class="ic ${s.variant === "stripped" ? "no" : "mid"}">${s.variant === "stripped" ? "1" : "0"}</span><span><b class="mono">${esc(s.contract)}.${esc(s.function)}</b>: ${s.variant === "stripped" ? `gỡ khóa, ${s.positives} câu lệnh nhãn 1` : `trung tính (${esc(NEUTRAL_VI[s.neutral_source] || s.neutral_source)})`}</span></li>`);
    const ex = d.excluded.map((e) => `<li><span class="ic mid">×</span><span><b class="mono">${esc(e.contract)}.${esc(e.function)}</b>: bị loại, ${esc(EXCLUDED_VI[e.reason] || e.reason)}</span></li>`);
    return `<p class="small muted" style="margin:12px 0 6px">Mẫu hàm sinh ra (sample-v1):</p><ul class="checks small">${rows.join("")}${ex.join("")}</ul>`;
  }
  function funnel(f) {
    if (!f || !f.steps || !f.steps.length) return "";
    const cards = f.steps.map((s) => `<div class="fstep"><span class="c">${s.code}</span><div class="v">${int(s.value)}</div><div class="l">${esc(s.label)}</div><div class="d">${esc(s.note)}</div></div>`).join("");
    const sp = f.splits || {};
    const order = ["train", "val", "test"].filter((k) => sp[k]);
    const table = false && order.length ? `<table class="splits"><thead><tr><th>Tập</th><th>Đồ thị</th><th>Hợp đồng</th><th>Câu lệnh</th><th>Nhãn 1</th></tr></thead><tbody>${order.map((k) => `<tr><td>${k}</td><td>${int(sp[k].graphs)}</td><td>${int(sp[k].contracts)}</td><td>${int(sp[k].statements)}</td><td>${int(sp[k].positives)} (${pct(sp[k].positives, sp[k].statements)})</td></tr>`).join("")}</tbody></table>` : "";
    const split = order.length ? `<p class="note small">Chia theo nhóm hợp đồng (D-06), để mã gần giống nhau không rơi vào cả train và test: ${order.map((k) => `<b>${k}</b> ${int(sp[k].graphs)} đồ thị`).join(" · ")}. Chỉ ${pct(sp.test.positives, sp.test.statements)} câu lệnh của test mang nhãn 1, nên nhóm đo bằng F1 và PR-AUC trên câu lệnh.</p>` : "";
    return `<div class="row-gap"><h3 class="small muted" style="margin-bottom:8px">Trên cả kho mã (${esc(f.tag || "data-v1")}): mỗi ô là một bước, đơn vị ghi ở nhãn</h3><div class="funnel">${cards}</div>${split}</div>`;
  }

  // ------------------------------------------------------------------ 2. đồ thị
  function viewGraph() {
    const j = state.journey, f = j.functions[state.fn];
    const tabs = j.functions.map((x, i) => `<button class="fn-tab" type="button" data-fn="${i}" aria-pressed="${i === state.fn}">${esc(x.contract)}.${esc(x.function)}</button>`).join("");
    const node = f.nodes.find((n) => n.id === state.node) || f.nodes.find((n) => !n.virtual);
    const graphs = (state.overview.funnel.steps || []).find((s) => s.code === "G-04");
    return head(1, "Mỗi hàm thành một đồ thị: nút là câu lệnh, trong nút là cây AST",
      "CFG cấp câu lệnh (G-03) nối các câu lệnh theo luồng chạy; mỗi nút giữ cây AST con của câu lệnh (G-02). Nút ảo <span class=\"mono\">v_fun</span>, <span class=\"mono\">v_loop</span> theo bài báo gom ngữ cảnh cả hàm và vòng lặp. Bấm một nút để xem cây của nó; phím ↑ ↓ cũng chuyển nút.")
      + `<div class="grid g2w"><div class="card"><div class="fn-tabs">${tabs}</div><div class="cfg-wrap">${cfgSvg(f)}</div>
          <div class="legend"><span><span class="sw" style="border:2px solid var(--label)"></span>nhãn 1 (bước 1)</span><span><span class="sw" style="background:var(--accent-wash);border:2px solid var(--accent)"></span>nút đang xem</span><span>— cạnh tuần tự · - - nhánh sai, thoát · ⋯ tới nút ảo</span></div></div>
        <div class="card">${nodeDetail(node, j)}</div></div>`
      + (graphs ? `<p class="note">Trên cả kho mã: <b>${int(graphs.value)}</b> đồ thị <span class="mono">graph-v1</span>, kiểm tra lại bằng validator: 0 lỗi. Từ vựng và tensor (G-05) xây chỉ từ tập train.</p>` : "");
  }
  function cfgSvg(f) {
    const nodes = f.nodes, W = 360, H = 48, G = 20, X = 120;
    const idx = new Map(nodes.map((n, i) => [n.id, i]));
    const y = (i) => 12 + i * (H + G);
    const height = y(nodes.length) + 4;
    let right = 0;
    const edges = f.edges.map(([s, t, k]) => {
      const a = idx.get(s), b = idx.get(t);
      if (a == null || b == null) return "";
      const alt = ["false", "break", "continue", "revert", "return"].includes(k);
      if (b === a + 1 && (k === "seq" || k === "true")) {
        return `<line class="e" x1="${X + W / 2}" y1="${y(a) + H}" x2="${X + W / 2}" y2="${y(b) - 2}" marker-end="url(#ar)"/>`
          + (k === "true" ? `<text class="el" x="${X + W / 2 + 6}" y="${y(a) + H + 13}">${EDGE_VI[k]}</text>` : "");
      }
      const off = 30 + Math.min(150, Math.abs(b - a) * 14);
      right = Math.max(right, off);
      const ya = y(a) + H / 2, yb = y(b) + H / 2;
      return `<path class="e ${alt ? "alt" : ""}" d="M${X + W} ${ya} C${X + W + off} ${ya}, ${X + W + off} ${yb}, ${X + W + 2} ${yb}" marker-end="url(#ar)"/>`
        + `<text class="el" x="${X + W + off * 0.75 + 4}" y="${(ya + yb) / 2}">${EDGE_VI[k] || k}</text>`;
    }).join("");
    const mid = y(Math.floor(nodes.length / 2)) + H / 2;
    const vlines = nodes.map((n, i) => `<path class="e v" d="M${X} ${y(i) + H / 2} C${X - 40} ${y(i) + H / 2}, 70 ${mid}, 60 ${mid}"/>`).join("");
    const loops = (f.loops || []).map((blk, k) => {
      const ids = blk.map((id) => idx.get(id)).filter((v) => v != null);
      if (!ids.length) return "";
      const my = (y(Math.min(...ids)) + y(Math.max(...ids)) + H) / 2;
      return ids.map((i) => `<path class="e v" d="M${X} ${y(i) + H / 2} L${92} ${my}"/>`).join("")
        + `<g class="vn"><rect x="62" y="${my - 13}" width="56" height="26" rx="5"/><text x="90" y="${my + 4}" text-anchor="middle">v_loop${(f.loops.length > 1 ? k + 1 : "")}</text></g>`;
    }).join("");
    const boxes = nodes.map((n, i) => {
      const cls = ["nd", n.virtual ? "virt" : "", n.label === 1 ? "lab" : "", n.id === state.node ? "sel" : ""].join(" ");
      const title = n.virtual ? n.kind : `dòng ${n.span.start_line}${n.span.end_line > n.span.start_line ? "–" + n.span.end_line : ""} · `;
      const code = n.virtual ? "" : (n.code.length > 46 ? n.code.slice(0, 45) + "…" : n.code);
      return `<g class="${cls}" data-node="${n.id}" tabindex="0"><rect x="${X}" y="${y(i)}" width="${W}" height="${H}" rx="7"/>`
        + (n.virtual ? `<text x="${X + W / 2}" y="${y(i) + 29}" text-anchor="middle" class="ty">${esc(title)}</text>`
          : `<text x="${X + 10}" y="${y(i) + 19}">${esc(title)}<tspan class="ty">${esc(n.stmt_type)}</tspan></text><text class="code" x="${X + 10}" y="${y(i) + 37}">${esc(code)}</text>`)
        + (n.label === 1 ? `<g><rect x="${X + W - 54}" y="${y(i) + 6}" width="46" height="16" rx="3" style="fill:var(--label);stroke:none"/><text x="${X + W - 31}" y="${y(i) + 18}" text-anchor="middle" style="fill:#fff;font-size:11px;font-weight:700">nhãn 1</text></g>` : "")
        + `</g>`;
    }).join("");
    const width = X + W + right + 70;
    return `<svg class="cfg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" role="img" aria-label="CFG của ${esc(f.function)}">
      <defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#8d8a81"/></marker></defs>
      ${vlines}${loops}<g class="vn"><rect x="6" y="${mid - 14}" width="56" height="28" rx="5"/><text x="34" y="${mid + 4}" text-anchor="middle">v_fun</text></g>${edges}${boxes}</svg>`;
  }
  function treeText(ast) {
    if (!ast || !ast.types) return "";
    const kids = ast.types.map(() => []);
    ast.parent.forEach((p, i) => { if (p >= 0) kids[p].push(i); });
    const out = [];
    const walk = (i, prefix, last, root) => {
      const v = ast.values[i];
      out.push(`<div class="t">${esc(root ? "" : prefix + (last ? "└─ " : "├─ "))}<span class="ty">${esc(ast.types[i])}</span>${v ? ` <span class="va">${esc(v)}</span>` : ""}</div>`);
      kids[i].forEach((k, n) => walk(k, root ? "" : prefix + (last ? "   " : "│  "), n === kids[i].length - 1, false));
    };
    walk(0, "", true, true);
    return out.join("");
  }
  function nodeDetail(n, j) {
    if (!n) return "<p class='muted'>Chọn một nút.</p>";
    if (n.virtual) return `<h3>Nút ${esc(n.kind)}</h3><p class="prose">Nút ảo của CFG: điểm vào và điểm ra của hàm. Không có cây AST, không được chấm điểm.</p>`;
    const main = j.models[0];
    const s = n.scores[main.method];
    return `<h3>Nút đang xem: dòng ${n.span.start_line}</h3>
      <dl class="kv"><dt>Câu lệnh</dt><dd class="mono small">${esc(n.code)}</dd>
      <dt>Loại câu lệnh</dt><dd><b>${esc(n.stmt_type)}</b> <span class="muted small">(đầu vào của attention)</span></dd>
      <dt>Lời gọi ra ngoài</dt><dd>${n.call_kind ? `<span class="tag warn">${esc(n.call_kind)}</span>` : "không"}</dd>
      <dt>Ghi trạng thái</dt><dd>${n.writes_state ? "có" : "không"}</dd>
      <dt>Nhãn (bước 1)</dt><dd>${n.label == null ? "—" : n.label === 1 ? '<span class="tag lab1">nhãn 1</span>' : '<span class="tag lab0">0</span>'}</dd>
      <dt>Điểm ${esc(main.label)}</dt><dd class="mono-num">${score(s)} ${s >= main.threshold ? '<span class="tag flag">vượt τ</span>' : ""}</dd></dl>
      <p class="small muted" style="margin-bottom:6px">Cây AST con (${n.ast.types.length} nút${n.truncated ? ", đã cắt theo giới hạn" : ""}). Tree-LSTM đọc cây từ lá lên gốc thành một vector:</p>
      <div class="tree">${treeText(n.ast)}</div>`;
  }

  // ------------------------------------------------------------------ 3. mô hình
  function viewModel() {
    const j = state.journey, f = j.functions[state.fn];
    const ms = j.models, main = ms[0], c = main.config || {};
    const tabs = j.functions.map((x, i) => `<button class="fn-tab" type="button" data-fn="${i}" aria-pressed="${i === state.fn}">${esc(x.contract)}.${esc(x.function)}</button>`).join("");
    const rows = f.nodes.filter((n) => !n.virtual).sort((a, b) => a.span.start_line - b.span.start_line);
    const th = ms.map((m) => `<th>${esc(m.label)}<span class="sub">${esc(m.note)}</span><span class="sub">τ ${dec(m.threshold, 3)}${m.params ? ` · ${int(m.params)} tham số` : ""}</span></th>`).join("");
    const body = rows.map((n) => `<tr class="${n.label === 1 ? "lab" : ""}"><td class="l mono-num">${n.span.start_line}</td><td class="code" title="${esc(n.code)}">${esc(n.code)}</td><td class="l small">${esc(n.stmt_type)}</td><td>${n.label == null ? "—" : n.label === 1 ? '<span class="tag lab1">1</span>' : '<span class="tag lab0">0</span>'}</td>`
      + ms.map((m) => { const s = n.scores[m.method] ?? 0; return `<td class="s ${s >= m.threshold ? "over" : ""}" style="background:rgba(251,179,21,${(0.08 + 0.75 * s).toFixed(2)})">${score(s)}</td>`; }).join("") + "</tr>").join("");
    const arch = `<div class="arch">
      <div class="blk"><b>Cây AST của câu lệnh</b><span>token: loại nút + giá trị (embedding d<sub>x</sub> = 100)</span></div><div class="to">→</div>
      <div class="blk hl"><b>Tree-LSTM</b><span>h<sub>syn</sub>: nghĩa cú pháp của từng câu lệnh (M-01)</span></div><div class="to">→</div>
      <div class="blk hl"><b>GNN, attention theo loại câu lệnh</b><span>${c.num_layers ?? "L"} lớp, ${c.heads ?? "K"} đầu: h<sub>sem</sub> từ hàng xóm trên CFG và nút ảo</span></div><div class="to">→</div>
      <div class="blk"><b>MLP</b><span>[h<sub>syn</sub> | h<sub>sem</sub>] → điểm 0–1 cho từng câu lệnh</span></div></div>`;
    return head(2, `${ms.length} mô hình nhóm đã huấn luyện cùng chấm một hàm`,
      `SS-GNN theo bài báo (M-02), hai bản bỏ bớt để đo đóng góp từng phần (B2, B3), và bốn lớp GNN phổ biến của X-01. Cấu hình final của SS-GNN: d<sub>h</sub> = ${c.d_h ?? "?"}, L = ${c.num_layers ?? "?"}, K = ${c.heads ?? "?"}, dropout ${dec(c.dropout, 1)}, lr ${main.lr ?? "?"}, chọn trên validation.`)
      + arch + `<div class="card"><div class="fn-tabs">${tabs}</div><div style="overflow:auto"><table class="heat"><thead><tr><th class="l">Dòng</th><th class="l">Câu lệnh</th><th class="l">Loại</th><th>Nhãn</th>${th}</tr></thead><tbody>${body}</tbody></table></div>
        <div class="legend"><span><span class="sw" style="background:rgba(251,179,21,.83)"></span>điểm cao</span><span><span class="sw" style="outline:2px solid var(--flag-edge);outline-offset:-2px;background:#fff"></span>vượt τ của mô hình đó</span><span>Mọi mô hình dùng cùng data-v1, cùng cách chọn cấu hình và ngưỡng trên validation (M-03); điểm xuất bằng M-04.</span></div></div>`;
  }

  // ------------------------------------------------------------------ 4. phát hiện
  function viewDetect() {
    const j = state.journey, m = j.models[0];
    const flagged = [];
    j.functions.forEach((f) => f.nodes.forEach((n) => { if (!n.virtual && n.scores[m.method] >= m.threshold) flagged.push({ f, n }); }));
    const hit = linesOf(j.functions, (n) => n.scores[m.method] >= m.threshold);
    const side = {};
    flagged.forEach(({ n }) => { side[n.span.start_line] = `<span class="tag flag">${score(n.scores[m.method])}</span>`; });
    const list = flagged.length ? `<ul class="checks">${flagged.map(({ f, n }) => `<li><span class="ic no">!</span><span><b>dòng ${n.span.start_line}</b> trong <span class="mono">${esc(f.contract)}.${esc(f.function)}</span>: <span class="mono small">${esc(n.code)}</span> · điểm ${score(n.scores[m.method])}</span></li>`).join("")}</ul>`
      : `<p class="prose">Ở τ = ${dec(m.threshold, 3)} không câu lệnh nào vượt ngưỡng. Mở công cụ phát hiện và hạ ngưỡng để xem câu lệnh có điểm cao nhất.</p>`;
    const notes = {
      d3: flagged.length ? "Hàm đã có khóa <b>nonReentrant</b> mà vẫn bị báo: đồ thị chỉ lấy thân hàm nên mô hình không thấy modifier. Đây cũng chính là cách nhãn được sinh ở bước 1: gỡ khóa đi thì thân hàm y hệt, nên mô hình học “thân hàm kiểu này cần khóa”, không học “khóa đã có chưa”." : "",
      d1: flagged.length ? "Gửi tiền trước, trừ số dư sau: mẫu reentrancy kinh điển. Mô hình chỉ đúng câu lệnh gửi tiền." : "",
      d2: flagged.length ? "Đã sửa theo checks-effects-interactions (trừ số dư trước) mà vẫn bị báo: mô hình nhận ra dạng lời gọi gửi tiền nhưng chưa phân biệt thứ tự trước sau." : "",
      d4: "Câu lệnh trải nhiều dòng, có chú thích tiếng Việt và emoji: vị trí dòng–cột vẫn khớp mã gốc.",
    };
    return head(3, "Đưa vào một tệp .sol, công cụ chỉ ra câu lệnh cần xem lại",
      `Công cụ phát hiện (I-03, giao diện web X-06) dùng checkpoint final <span class="mono">${esc(m.run_id)}</span> và τ = ${dec(m.threshold, 3)} chọn trên validation. Điểm cao là chỗ nên xem lại, chưa phải bằng chứng có lỗ hổng.`)
      + `<div class="grid g2w detect"><div class="card"><h3>${esc(j.file)} · solc ${esc(j.solc_version)}</h3>${codeView(j.source, { hit, side })}</div>
        <div class="card"><h3>Câu lệnh vượt ngưỡng (${flagged.length})</h3>${list}${notes[state.sample] ? `<p class="note">${notes[state.sample]}</p>` : ""}
          <p class="note"><b>Hạn chế đã thấy:</b> không thấy modifier (mẫu 3); không phân biệt thứ tự gửi tiền và trừ số dư (mẫu 2); nhãn huấn luyện là “chỗ người ta đặt khóa”, không phải lỗ hổng đã xác nhận (bước 6).</p>
          <p style="margin-top:14px"><a class="btn btn-primary" href="${SNAP ? esc(j.file.replace(/\.sol$/, ".html")) : "/"}">${SNAP ? "Mở trang kết quả đã sinh sẵn" : "Mở công cụ phát hiện: sửa mã, kéo ngưỡng"}</a></p></div></div>`;
  }

  // ------------------------------------------------------------------ 5. kết quả
  function viewResults() {
    const ov = state.overview, ms = ov.metrics || [], bs = ov.bootstrap || [], x1 = ov.x01 || [];
    const clear = bs.filter((b) => b.low > 0).map((b) => b.label.split(":")[0]);
    const unclear = bs.filter((b) => !(b.low > 0)).map((b) => b.label.split(":")[0]);
    const x1clear = x1.filter((r) => r.low > 0 || r.high < 0).length;
    const max = Math.max(0.6, ...ms.map((m) => (m.f1 ? m.f1.mean + (m.f1.sd || 0) : 0)));
    let grp = "";
    const bars = ms.map((m) => {
      if (!m.f1) return "";
      const g = m.group !== grp ? `<div class="bar-grp">${esc(m.group)}</div>` : "";
      grp = m.group;
      const w = 100 * m.f1.mean / max, sd = m.f1.sd || 0;
      const cls = m.group.startsWith("Luật") ? "g2" : m.group.includes("X-01") ? "g3" : "";
      return g + `<div class="bar-row"><span class="nm" title="${esc(m.label)}">${esc(m.label)}</span><span class="bar-track"><span class="bar-fill ${cls}" style="width:${w}%"></span>${sd ? `<span class="bar-err" style="left:${100 * (m.f1.mean - sd) / max}%;width:${200 * sd / max}%"></span>` : ""}</span><span class="bar-val">${dec(m.f1.mean)}</span></div>`;
    }).join("");
    const all = [...bs, ...x1];
    const lo = Math.min(0, ...all.map((r) => r.low)), hi = Math.max(0, ...all.map((r) => r.high));
    const sx = (v) => 4 + 92 * (v - lo) / (hi - lo || 1);
    const ci = (r) => { const c = r.low > 0 || r.high < 0; return `<div class="ci"><span class="zero" style="left:${sx(0)}%"></span><span class="rng" style="left:${sx(r.low)}%;width:${sx(r.high) - sx(r.low)}%"></span><span class="pt ${c ? "clear" : ""}" style="left:${sx(r.mean)}%"></span></div>`; };
    const verdict = (r) => (r.low > 0 ? '<span class="tag ok">rõ</span>' : r.high < 0 ? '<span class="tag no">kém rõ</span>' : '<span class="tag lab0">chưa rõ</span>');
    const short = (l) => esc(String(l).split(":")[0]);
    const rowsQ = bs.map((b) => `<tr><td><b>${esc(b.question)}</b> ${esc(b.asks)}<span class="tiny muted"> SS-GNN − ${short(b.label)}${b.subset && b.subset !== "toàn bộ test" ? `, ${esc(b.subset)}` : ""}</span></td><td class="ci-cell">${ci(b)}</td><td class="v">${dec(b.mean)} <span class="tiny muted">[${dec(b.low)}; ${dec(b.high)}]</span></td><td>${verdict(b)}</td></tr>`).join("");
    const rowsX = x1.map((r) => `<tr><td>${esc(r.base_label)} − ${esc(r.label)} <span class="tiny muted">${r.base === "b2" ? "chỉ đổi lớp GNN" : "đổi cả biểu diễn và lớp GNN"}</span></td><td class="ci-cell">${ci(r)}</td><td class="v">${dec(r.mean)} <span class="tiny muted">[${dec(r.low)}; ${dec(r.high)}]</span></td><td>${verdict(r)}</td></tr>`).join("");
    return head(4, `SS-GNN hơn rõ ${clear.join(", ") || "—"}; chưa hơn rõ ${unclear.join(", ") || "—"}`,
      `F1 trên câu lệnh của tập test, 3 seed cho mô hình học. Khoảng 95% bằng bootstrap theo hợp đồng (E-01, E-04); một phép so là “rõ” khi khoảng không chứa 0. X-01: ${x1clear}/${x1.length} phép so rõ.`)
      + `<div class="grid gres"><div class="card"><h3>F1 cấp câu lệnh trên test (trung bình ± độ lệch chuẩn)</h3><div class="bars">${bars}</div>
          <p class="note small">B0a, B0b là luật không học máy (E-02); B1 là Slither (E-03), chỉ tính trên tệp Slither chạy được và đo một điều khác nhãn SBP.</p></div>
        <div class="card"><h3>Hiệu F1 và khoảng 95%</h3><table class="forest"><tbody>${rowsQ}<tr><td colspan="4" class="small muted" style="padding-top:10px"><b>X-01</b>: đổi lớp GNN như RQ3 của bài báo</td></tr>${rowsX}</tbody></table></div></div>`;
  }

  // ------------------------------------------------------------------ 6. lỗi và nhãn
  function viewErrors() {
    const ov = state.overview, er = ov.errors, au = (ov.funnel || {}).audit || {};
    let left = "<p class='muted'>Chưa có kết quả phân tích lỗi.</p>";
    if (er) {
      const max = Math.max(...er.causes.map((c) => c.n));
      left = `<div class="bars">${er.causes.map((c) => `<div class="bar-row"><span class="nm">${esc(c.label)}</span><span class="bar-track"><span class="bar-fill" style="width:${100 * c.n / max}%"></span></span><span class="bar-val">${pct(c.n, er.n)}</span></div>`).join("")}</div>`;
      const methods = [...new Set(er.by.map((b) => b.method))];
      const causeKeys = er.causes.map((c) => c.cause);
      const cell = (m, k, c) => (er.by.find((b) => b.method === m && b.kind === k && b.cause === c) || { n: 0 }).n;
      left += `<table class="splits row-gap"><thead><tr><th>Mô hình</th><th>Loại</th>${er.causes.map((c) => `<th>${esc(c.label)}</th>`).join("")}</tr></thead><tbody>${methods.flatMap((m) => ["FP", "FN"].map((k) => `<tr><td>${esc(METHOD_SHORT[m] || m)}</td><td>${k === "FP" ? "báo nhầm" : "bỏ sót"}</td>${causeKeys.map((c) => `<td>${cell(m, k, c)}</td>`).join("")}</tr>`)).join("")}</tbody></table>
        <p class="note small"><b>Thiếu ngữ cảnh:</b> điều quyết định nằm ngoài thân hàm (modifier, hợp đồng khác). <b>Nhiễu nhãn:</b> nhãn tự động sai. <b>Lỗi mô hình:</b> dấu hiệu có trong thân hàm mà mô hình vẫn sai. Người phân loại: ${esc((er.graders || []).join(", ") || "?")}.</p>`;
    }
    const strata = [["duong", "Câu lệnh nhãn 1", ["dung", "khong_khai_thac", "khong_lien_quan"]], ["neutral", "Câu lệnh nhãn 0 có lời gọi", ["dung", "nghi_lo_hong"]]];
    const colors = { dung: "var(--ok-ink)", khong_khai_thac: "var(--flag)", khong_lien_quan: "var(--bar-3)", nghi_lo_hong: "var(--label)" };
    const right = strata.filter(([k]) => au[k]).map(([k, name, keys]) => {
      const s = au[k], n = s.n || 1;
      const segs = keys.map((c) => { const v = (s.codes || {})[c] || 0; return v ? `<span title="${esc(AUDIT_VI[c])}: ${v}" style="display:inline-block;height:100%;width:${100 * v / n}%;background:${colors[c]}"></span>` : ""; }).join("");
      const legend = keys.map((c) => `<span><span class="sw" style="background:${colors[c]}"></span>${esc(AUDIT_VI[c])}: <b>${(s.codes || {})[c] || 0}</b></span>`).join("");
      return `<p class="small" style="margin:10px 0 4px"><b>${name}</b> · ${n} câu lệnh chấm tay</p><div style="height:22px;display:flex;border-radius:4px;overflow:hidden;gap:2px;background:var(--surface)">${segs}</div><div class="legend">${legend}</div>`;
    }).join("");
    return head(5, "Phần lớn lỗi nằm ngoài thân hàm; nhãn tự động là “chỗ đặt khóa”, chưa phải lỗ hổng",
      `E-05 phân loại ${er ? er.n : "?"} cảnh báo nhầm và bỏ sót từ dự đoán đã khóa trên test. D-07, D-09 chấm tay 150 câu lệnh để biết nhãn tự động đúng đến đâu.`)
      + `<div class="grid g2"><div class="card"><h3>Nguyên nhân lỗi (E-05)</h3>${left}</div>
        <div class="card"><h3>Nhãn tự động so với chấm tay (D-07, D-09)</h3>${right || "<p class='muted'>Chưa có kết quả chấm tay.</p>"}
          <p class="note small">Trong 75 câu lệnh nhãn 1, chỉ ${(au.duong && au.duong.codes && au.duong.codes.dung) ?? "?"} câu lệnh khai thác được thật. Nhãn 1 nghĩa là “lập trình viên đã thấy cần khóa ở đây”; đọc điểm của mô hình theo đúng nghĩa đó. Người chấm: hai tác tử AI chấm độc lập và một tác tử AI phân xử (báo cáo D-07).</p></div></div>`;
  }

  // ------------------------------------------------------------------ 7. tái lập
  function viewRepro() {
    const r = state.overview.repro || {}, v = r.verify, t = r.tolerance, p = r.reproduce, f = state.overview.funnel || {};
    const stats = [];
    if (v) stats.push([v.ok ? "Đạt" : "Lỗi", `run_full --verify: ${int(v.rows)} dòng registry, ${int(v.test_rows)} dòng test, ${int((v.issues || []).length)} vấn đề`]);
    if (t) stats.push([`±${dec(t.tolerance.statement_f1, 3)}`, `dung sai F1 đo bằng ${t.k} lần chạy lặp trên cùng GPU`]);
    if (p) stats.push([p.verdict === "trong_dung_sai" ? "Trong dung sai" : esc(p.verdict), `chạy lại ${esc(p.run_id)} trên bản clone sạch`]);
    if (f.manifest_sha256) stats.push([esc(f.tag || "data-v1"), `dữ liệu khóa bằng sha256 ${esc(f.manifest_sha256.slice(0, 12))}…`]);
    const names = { statement_precision: "Precision", statement_recall: "Recall", statement_f1: "F1" };
    const tbl = p && p.compare ? `<table class="splits"><thead><tr><th>Chỉ số (validation)</th><th>Registry</th><th>Chạy lại</th><th>|Δ|</th><th>Dung sai</th></tr></thead><tbody>${Object.entries(p.compare).map(([k, c]) => `<tr><td>${names[k] || k}</td><td>${dec(c.registry)}</td><td>${dec(c.reproduced)}</td><td>${dec(c.abs_diff)}</td><td>${t ? dec(t.tolerance[k], 3) : "—"}</td></tr>`).join("")}</tbody></table>` : "";
    return head(6, "Mọi con số truy được về một run và chạy lại được",
      "Registry ghi run ID, cấu hình, commit, hash dữ liệu và từ vựng, checkpoint, dự đoán của từng lần chạy. Bảng, hình, slide và trang này đều đọc từ đó, không chép tay số liệu.")
      + `<div class="stats">${stats.map(([a, b]) => `<div class="stat"><div class="v">${a}</div><div class="l">${b}</div></div>`).join("")}</div>`
      + `<div class="grid g2 row-gap"><div class="card"><h3>Tái lập trên bản clone sạch (I-04)</h3>${tbl || "<p class='muted'>Chưa có.</p>"}<p class="note small">Trên GPU, hai lần chạy cùng seed vẫn lệch nhẹ, nên nhóm đo dung sai bằng chạy lặp rồi mới so: dung sai = 3·√2·s.</p></div>
        <div class="card"><h3>Chạy lại</h3><div class="cmd">.\\run-full.ps1                        # cả chuỗi: chọn cấu hình → test → bảng → demo
python -m sbpvd.scripts.run_full --verify
python -m sbpvd.scripts.run_full --reproduce main-ssgnn-s1-5bb645af
python -m pytest                        # trong implement/
python -m sbpvd.demo.journey --snapshot # bản tĩnh của trang này</div>
        <p class="note small">I-01, I-02 chạy thông cả chuỗi trên dữ liệu giả và một lát dữ liệu thật trước khi huấn luyện chính thức.</p></div></div>`;
  }

  // ------------------------------------------------------------------ 8. tổng kết
  function viewSummary() {
    const tasks = (state.overview.tasks || []).filter((t) => !(t.code.startsWith("X-") && !t.status.includes("✅")));
    const done = tasks.filter((t) => t.status.includes("✅")).length;
    const groups = GROUPS.map(([p, name]) => {
      const ts = tasks.filter((t) => t.code.startsWith(p + "-")).sort((a, b) => a.code.localeCompare(b.code));
      if (!ts.length) return "";
      return `<div class="card tg"><h3>${esc(name)}</h3><div class="tasks">${ts.map((t) => `<button class="task" type="button" data-task="${t.code}"><span class="c">${t.code}</span><span class="nm" title="${esc(t.name.replace(/`/g, ""))}">${esc(t.name.replace(/`/g, ""))}</span><span class="s">${t.status.includes("✅") ? "✅" : '<span class="tag warn">đang làm</span>'}</span></button>`).join("")}</div></div>`;
    }).join("");
    return head(7, `Nhóm đã làm ${done}/${tasks.length} việc`,
      "Bấm một việc để quay lại bước minh họa nó. Việc mở rộng nhóm chọn làm: X-01 (so sánh 4 lớp GNN) và X-06 (giao diện web). R-05, R-06 còn phần cần người thật: bản PDF và video demo.")
      + `<div class="task-groups">${groups}</div>`;
  }

  // ------------------------------------------------------------------ sự kiện
  function bind() {
    $("steps").addEventListener("click", (e) => { const b = e.target.closest("[data-step]"); if (b) go(+b.dataset.step); });
    $("stage").addEventListener("click", (e) => {
      const fn = e.target.closest("[data-fn]");
      if (fn) { state.fn = +fn.dataset.fn; state.node = pickNode(state.journey.functions[state.fn]); render(); return; }
      const nd = e.target.closest("[data-node]");
      if (nd) { state.node = +nd.dataset.node; render(); return; }
      const t = e.target.closest("[data-task]");
      if (t) { const i = STEPS.findIndex((s) => s.codes.includes(t.dataset.task)); if (i >= 0) go(i); }
    });
    $("sample").innerHTML = SAMPLES.map((s) => `<option value="${s.id}">${esc(s.name)}</option>`).join("");
    $("sample").addEventListener("change", (e) => selectSample(e.target.value));
    $("btn-full").addEventListener("click", toggleFull);
    document.addEventListener("keydown", (e) => {
      if (e.target.closest("select, input, textarea") || e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key === "ArrowRight" || e.key === "PageDown") { e.preventDefault(); go(state.step + 1); }
      else if (e.key === "ArrowLeft" || e.key === "PageUp") { e.preventDefault(); go(state.step - 1); }
      else if (/^[1-8]$/.test(e.key)) go(+e.key - 1);
      else if (e.key === "f" || e.key === "F") toggleFull();
      else if ((e.key === "ArrowDown" || e.key === "ArrowUp") && STEPS[state.step].id === "graph" && state.journey && !state.journey.error) {
        e.preventDefault();
        const nodes = state.journey.functions[state.fn].nodes;
        const i = nodes.findIndex((n) => n.id === state.node);
        const k = Math.max(0, Math.min(nodes.length - 1, i + (e.key === "ArrowDown" ? 1 : -1)));
        state.node = nodes[k].id;
        render();
      }
    });
  }
  function toggleFull() {
    if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen().catch(() => {});
  }

  async function start() {
    bind();
    if (SNAP) $("snap-banner").hidden = false;
    const m = /^#(\d)$/.exec(location.hash);
    if (m) state.step = Math.max(0, Math.min(STEPS.length - 1, +m[1] - 1));
    render();
    loadOverview().then(render).catch((e) => {
      state.overview = { funnel: {}, metrics: [], bootstrap: [], x01: [], errors: null, repro: {}, tasks: [], error: e.message };
      render();
    });
    const q = new URLSearchParams(location.search).get("mau");   // ?mau=d1 mở thẳng một mẫu
    const sid = SAMPLES.some((s) => s.id === q) ? q : "d3";
    $("sample").value = sid;
    selectSample(sid);
  }
  start();
})();
