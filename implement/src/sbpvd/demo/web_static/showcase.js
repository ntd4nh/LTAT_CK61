/* Trang demo (R-06): công cụ phát hiện của nhóm chạy thật trên các hợp đồng tình huống.
   Dữ liệu từ GET /api/showcase (hoặc window.SNAPSHOT ở bản tĩnh); bấm Kiểm tra thì gọi POST /api/check.
   Trang không hiện điểm hay ngưỡng: câu lệnh bị báo là câu lệnh có flag = true (máy chủ tính theo ngưỡng của
   checkpoint). Mọi kết quả trên trang là kết quả thật của mô hình. */
(() => {
  "use strict";

  const SNAP = window.SNAPSHOT || null;
  const OWN = { id: "rieng", title: "Mã của bạn", note: "Dán mã hoặc mở tệp .sol", file: "HopDong.sol", about: "",
                source: "", own: true };
  const CALL_VI = {                            // câu lệnh bị báo làm gì, theo loại lời gọi ra ngoài (call_kind)
    "low-level-call-value": 'gửi tiền ra một địa chỉ bên ngoài bằng <span class="mono">.call{value: …}</span>.',
    "low-level-call": 'gọi sang một địa chỉ bên ngoài bằng <span class="mono">.call</span>.',
    "external-call": "gọi một hàm của hợp đồng khác.",
    "delegatecall": 'chạy mã của một hợp đồng khác bằng <span class="mono">delegatecall</span>.',
    "send": 'gửi tiền ra ngoài bằng <span class="mono">.send</span>.',
    "transfer": 'gửi tiền ra ngoài bằng <span class="mono">.transfer</span>.',
    "wrapper": "gửi tiền hoặc gọi ra ngoài qua một hàm thư viện.",
  };
  const $ = (s, el = document) => el.querySelector(s);
  const stage = $("#stage");
  const state = {
    data: null, error: null, ex: null,
    sources: {},          // id → mã đang hiện, khi đã sửa hoặc đã dán
    files: {},            // id → tên tệp đã mở (mã của bạn)
    results: {},          // id → { src, result }: kết quả của đúng mã src
    editing: false, running: false,
  };

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const exList = () => (state.data ? state.data.examples : []).concat(SNAP ? [] : [OWN]);
  const cur = () => exList().find((e) => e.id === state.ex) || exList()[0];
  const sourceOf = (ex) => state.sources[ex.id] ?? ex.source;
  const fileOf = (ex) => state.files[ex.id] || ex.file;
  const isEdited = (ex) => !ex.own && state.sources[ex.id] != null && state.sources[ex.id] !== ex.source;
  const resultOf = (ex) => {
    const r = state.results[ex.id];
    return r && r.src === sourceOf(ex) ? r.result : null;
  };
  const mustEdit = (ex) => ex.own && !sourceOf(ex);          // mã của bạn còn trống: mở sẵn khung dán mã

  // --- nạp ------------------------------------------------------------------
  async function load() {
    if (SNAP) {
      state.data = SNAP;
      $("#snap-banner").hidden = false;
      $("#foot-keys").innerHTML = "<kbd>1</kbd>–<kbd>4</kbd> chọn tình huống · <kbd>Enter</kbd> kiểm tra · <kbd>F</kbd> toàn màn hình";
    } else {
      try {
        const r = await fetch("/api/showcase");
        const j = await r.json();
        if (!r.ok) throw new Error(j.message || `HTTP ${r.status}`);
        state.data = j;
      } catch (e) {
        state.error = `Không nạp được trang: ${e.message}. Máy chủ demo còn chạy không?`;
      }
    }
    if (state.data) {
      const q = new URLSearchParams(location.search).get("th");
      state.ex = exList().some((e) => e.id === q) ? q : exList()[0].id;
    }
    render();
  }

  // --- vẽ -------------------------------------------------------------------
  function render() {
    renderCases();
    if (state.error) { stage.innerHTML = `<p class="err">${esc(state.error)}</p>`; return; }
    if (!state.data) { stage.innerHTML = '<p class="loading">Đang nạp…</p>'; return; }
    const ex = cur();
    stage.innerHTML = `<div class="work">
      <section class="panel" id="code-panel">${codePanel(ex)}</section>
      <section class="panel">${resultPanel(ex)}</section>
    </div>`;
    after(ex);
    footer();
  }

  function renderCases() {
    if (!state.data) { $("#cases").innerHTML = ""; return; }
    $("#cases").innerHTML = exList().map((e, i) => {
      const r = resultOf(e);
      const dot = r && r.ok ? `<i class="dot ${r.statements.some((s) => s.flag) ? "bad" : "ok"}"></i>` : "";
      return `<button class="case${e.id === state.ex ? " on" : ""}${e.own ? " own" : ""}" type="button" data-ex="${esc(e.id)}">
        <span class="n">${i + 1}</span><span><b>${esc(e.title)}</b><span class="t">${esc(e.note)}</span></span>${dot}</button>`;
    }).join("");
  }

  function codePanel(ex) {
    const live = !SNAP;
    const src = sourceOf(ex);
    const editing = live && (state.editing || mustEdit(ex));
    const busy = state.running ? " disabled" : "";
    const btns = [];
    if (live && ex.own) btns.push(`<button class="btn" type="button" data-act="open"${busy}>Mở tệp .sol</button>`);
    if (editing) {
      if (!mustEdit(ex)) btns.push(`<button class="btn" type="button" data-act="cancel"${busy}>Hủy</button>`);
      btns.push(`<button class="btn primary big" type="button" data-act="check"${busy}>Kiểm tra <kbd>Ctrl</kbd>+<kbd>Enter</kbd></button>`);
    } else {
      if (live) btns.push(`<button class="btn" type="button" data-act="edit"${busy}>Sửa mã <kbd>E</kbd></button>`);
      if (isEdited(ex)) btns.push(`<button class="btn" type="button" data-act="restore"${busy}>Khôi phục mã gốc</button>`);
      btns.push(`<button class="btn primary big" type="button" data-act="check"${busy}>Kiểm tra <kbd>Enter</kbd></button>`);
    }
    const head = `<div class="ph"><span class="file mono">${esc(fileOf(ex))}</span>
      ${isEdited(ex) ? '<span class="note">đã sửa</span>' : ""}<span class="grow"></span>${btns.join("")}</div>`;
    const about = ex.about ? `<p class="about">${esc(ex.about)}</p>` : "";
    const body = editing
      ? `<textarea class="edit" spellcheck="false" aria-label="Mã Solidity" placeholder="Dán mã Solidity vào đây, hoặc kéo thả một tệp .sol">${esc(src)}</textarea>`
      : codeView(src, resultOf(ex));
    return head + about + body;
  }

  function codeView(src, r) {
    const lines = src.replace(/\r\n?/g, "\n").replace(/\n$/, "").split("\n");
    const starts = new Set();
    const span = new Set();
    for (const s of (r && r.ok ? r.statements : [])) {
      if (!s.flag) continue;
      starts.add(s.start_line);
      for (let l = s.start_line; l <= s.end_line; l++) span.add(l);
    }
    return `<div class="code" id="code">${lines.map((text, i) => {
      const n = i + 1;
      return `<div class="ln${span.has(n) ? " bad" : ""}" data-line="${n}"><span class="no">${n}</span><span class="src">${esc(text) || " "}</span>`
        + (starts.has(n) ? '<span class="mark" title="nguy cơ reentrancy">⚠<span class="mt"> nguy cơ reentrancy</span></span>' : "") + "</div>";
    }).join("")}</div>`;
  }

  function resultPanel(ex) {
    const r = resultOf(ex);
    let body;
    if (state.running) body = '<div class="wait"><span class="spin"></span>Mô hình đang đọc hợp đồng…</div>';
    else if (!r) body = intro(ex);
    else if (!r.ok) {
      body = `<div class="verdict fail"><span class="ico">?</span><div><b>Không kiểm tra được</b><small>${esc(r.message || "")}</small></div></div>
        <p class="note">Công cụ cần mã Solidity biên dịch được, gói trong một tệp (không import tệp khác).</p>`;
    } else body = report(ex, r);
    const tag = r && r.fallback ? '<span class="note">kết quả chạy sẵn lúc khởi động</span>' : "";
    return `<div class="ph"><span class="file">Kết quả</span><span class="grow"></span>${tag}</div><div class="res" id="res">${body}</div>`;
  }

  function intro(ex) {
    const first = mustEdit(ex)
      ? "Dán mã Solidity vào khung bên trái hoặc mở một tệp .sol, rồi bấm <b>Kiểm tra</b>."
      : "Bấm <b>Kiểm tra</b> để mô hình đọc hợp đồng này.";
    return `<div class="intro">
      <p class="big">${first}</p>
      <p>Mô hình đọc từng hàm, xét từng câu lệnh, rồi chỉ ra câu lệnh nào có nguy cơ bị tấn công reentrancy.</p>
      <div class="what"><b>Reentrancy</b> là khi hợp đồng gửi tiền hay gọi sang một địa chỉ bên ngoài trước khi cập nhật sổ sách. Bên nhận gọi ngược lại hợp đồng và rút tiền thêm lần nữa, trong lúc số dư chưa kịp trừ.</div>
    </div>`;
  }

  function functionsOf(r) {
    const ss = r.statements || [];
    const many = new Set((r.functions || []).map((f) => f.contract)).size > 1;
    return (r.functions || []).map((f) => {
      const mine = ss.filter((s) => s.contract === f.contract && s.function === f.function);
      return { name: (many ? `${f.contract}.` : "") + f.function, first: Math.min(...mine.map((s) => s.start_line)),
               hits: mine.filter((s) => s.flag) };
    }).sort((a, b) => a.first - b.first);
  }

  function report(ex, r) {
    const ss = r.statements || [];
    const hits = ss.filter((s) => s.flag);
    const fns = functionsOf(r);
    const read = `Đã đọc ${ss.length} câu lệnh trong ${fns.length} hàm`;
    let html;
    if (hits.length) {
      const names = [...new Set(hits.map((s) => s.function))].map((n) => `<span class="mono">${esc(n)}</span>`).join(", ");
      html = `<div class="verdict bad"><span class="ico">!</span><div><b>Phát hiện ${hits.length} câu lệnh có nguy cơ reentrancy</b>
        <small>${read}; cần xem lại hàm ${names}</small></div></div>`
        + hits.map(findCard).join("")
        + '<p class="hint"><b>Người kiểm tra xem lại:</b> số dư hay trạng thái đã được cập nhật trước câu lệnh này chưa, và hàm đã có khóa chống gọi lại chưa.</p>';
    } else {
      html = `<div class="verdict ok"><span class="ico">✓</span><div><b>Không phát hiện câu lệnh nào có nguy cơ reentrancy</b><small>${read}</small></div></div>`;
    }
    html += `<div class="fns"><h3>Từng hàm mô hình đã đọc</h3><ul${fns.length > 4 ? ' class="two"' : ""}>${fns.map((f) =>
      `<li class="${f.hits.length ? "bad" : ""}"${Number.isFinite(f.first) ? ` data-line="${f.first}"` : ""}><span class="st">${f.hits.length ? "!" : "✓"}</span>`
      + `<span class="fn" title="${esc(f.name)}">${esc(f.name)}</span><span class="ex">${f.hits.length ? `dòng ${f.hits.map((s) => s.start_line).join(", ")}` : (fns.length > 4 ? "" : "không phát hiện gì")}</span></li>`).join("")}</ul></div>`;
    if (r.skipped && r.skipped.length) html += `<p class="note">Bỏ qua ${r.skipped.length} hàm không có thân (interface, hàm trừu tượng).</p>`;
    if (isEdited(ex)) html += '<p class="note">Đây là kết quả của mã đã sửa đang hiện bên trái.</p>';
    return html;
  }

  function findCard(s) {
    const what = CALL_VI[s.call] || "không có lời gọi ra ngoài trực tiếp, nhưng giống những chỗ hay bị tấn công reentrancy.";
    const risk = s.call
      ? `<p><span class="k">Nguy cơ:</span> nếu bên nhận là một hợp đồng, nó có thể gọi ngược lại <span class="mono">${esc(s.function)}</span> trước khi hàm này chạy xong.</p>`
      : "";
    return `<div class="find" data-line="${s.start_line}" title="Bấm để tới dòng này trong mã">
      <div class="fh"><span class="l">Dòng ${s.start_line}${s.end_line > s.start_line ? `–${s.end_line}` : ""}</span><span>hàm <b class="mono">${esc(s.function)}</b></span></div>
      <code>${esc(s.code)}</code>
      <p><span class="k">Câu lệnh này</span> ${what}</p>${risk}
    </div>`;
  }

  function footer() {
    const m = state.data.model || {};
    const el = $("#foot-model");
    el.textContent = (m.mock ? "CHECKPOINT THỬ NGHIỆM: kết quả không có ý nghĩa" : "Mô hình SS-GNN của nhóm")
      + (SNAP ? " · kết quả chạy sẵn" : ` · chạy trực tiếp trên ${m.device || "CPU"}`);
    el.title = `checkpoint ${m.run_id || "?"}`;
  }

  function scrollToLine(n, flash) {
    const code = $("#code");
    const el = code && code.querySelector(`.ln[data-line="${n}"]`);
    if (!el) return;
    code.scrollTop = Math.max(0, el.offsetTop - code.clientHeight / 3);
    if (flash && el.classList.contains("bad")) {
      el.classList.remove("flash");
      void el.offsetWidth;
      el.classList.add("flash");
    }
  }

  function after(ex) {
    const ta = $("textarea.edit");
    if (ta) {
      if (!state.editing) return;          // mã của bạn còn trống: chưa giữ phím, để 1–5 vẫn chuyển tình huống
      ta.focus();
      ta.setSelectionRange(0, 0);
      ta.scrollTop = 0;
      return;
    }
    const r = resultOf(ex);
    const first = r && r.ok && r.statements.find((s) => s.flag);
    if (first) scrollToLine(first.start_line, false);
  }

  // --- hành động --------------------------------------------------------------
  function select(id) {
    if (state.running || !exList().some((e) => e.id === id)) return;
    const ta = $("textarea.edit");
    if (ta && cur().own) state.sources[OWN.id] = ta.value;   // giữ mã đang dán khi chuyển tình huống
    state.ex = id;
    state.editing = false;
    history.replaceState(null, "", `${location.pathname}?th=${encodeURIComponent(id)}`);
    render();
  }

  async function check() {
    if (state.running || !state.data) return;
    const ex = cur();
    const ta = $("textarea.edit");
    if (ta) state.sources[ex.id] = ta.value;
    const src = sourceOf(ex);
    if (!src.trim()) return;
    state.editing = false;
    const pre = !ex.own && src === ex.source ? ex.result : null;
    if (SNAP) {
      state.results[ex.id] = { src, result: pre || { ok: false, message: "Bản tĩnh chỉ có kết quả của mã gốc." } };
      render();
      return;
    }
    state.running = true;
    render();
    let result;
    try {
      const r = await fetch("/api/check", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source: src, filename: fileOf(ex) }),
      });
      const j = await r.json();
      if (!r.ok || !j.ok) throw new Error(j.message || `HTTP ${r.status}`);
      result = j;
    } catch (e) {
      result = pre && pre.ok ? { ...pre, fallback: true } : { ok: false, message: e.message };
    }
    state.results[ex.id] = { src, result };
    state.running = false;
    render();
  }

  function loadOwn(file) {
    if (!file || !/\.sol$/i.test(file.name) || SNAP) return;
    const reader = new FileReader();
    reader.onload = () => {
      state.sources[OWN.id] = String(reader.result || "");
      state.files[OWN.id] = file.name.replace(/[^A-Za-z0-9_.-]/g, "") || OWN.file;
      state.ex = OWN.id;
      state.editing = false;
      history.replaceState(null, "", `${location.pathname}?th=${OWN.id}`);
      render();
    };
    reader.readAsText(file);
  }

  function toggleFull() {
    if (document.fullscreenElement) document.exitFullscreen();
    else document.documentElement.requestFullscreen?.();
  }

  document.addEventListener("click", (e) => {
    const t = e.target.closest("[data-ex], [data-act], .find[data-line], .fns li[data-line]");
    if (!t) return;
    if (t.dataset.ex) { select(t.dataset.ex); return; }
    const act = t.dataset.act;
    if (act === "check") check();
    else if (act === "edit") { state.editing = true; render(); }
    else if (act === "cancel") { state.editing = false; render(); }
    else if (act === "restore") { delete state.sources[cur().id]; state.editing = false; render(); }
    else if (act === "open") $("#file-input").click();
    else if (t.dataset.line) scrollToLine(+t.dataset.line, true);
  });
  $("#file-input").addEventListener("change", (e) => { loadOwn(e.target.files[0]); e.target.value = ""; });
  $("#btn-full").addEventListener("click", toggleFull);
  document.addEventListener("dragover", (e) => { if (!SNAP) { e.preventDefault(); $("#code-panel")?.classList.add("drop"); } });
  document.addEventListener("dragleave", (e) => { if (!e.relatedTarget) $("#code-panel")?.classList.remove("drop"); });
  document.addEventListener("drop", (e) => {
    if (SNAP) return;
    e.preventDefault();
    $("#code-panel")?.classList.remove("drop");
    loadOwn(e.dataTransfer.files[0]);
  });

  document.addEventListener("keydown", (e) => {
    if (!state.data) return;
    if (e.target && e.target.tagName === "TEXTAREA") {
      if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); check(); }
      else if (e.key === "Escape" && !mustEdit(cur())) { e.preventDefault(); state.editing = false; render(); }
      else if (e.key === "Tab") {
        e.preventDefault();
        const ta = e.target, a = ta.selectionStart;
        ta.setRangeText("    ", a, ta.selectionEnd, "end");
      }
      return;
    }
    if (e.altKey) return;
    if (e.key === "Enter") { e.preventDefault(); check(); return; }
    if (e.ctrlKey || e.metaKey) return;
    const list = exList();
    const i = list.findIndex((x) => x.id === state.ex);
    const n = parseInt(e.key, 10);
    if (n >= 1 && n <= list.length) select(list[n - 1].id);
    else if (e.key === "ArrowRight" || e.key === "PageDown") select(list[Math.min(list.length - 1, i + 1)].id);
    else if (e.key === "ArrowLeft" || e.key === "PageUp") select(list[Math.max(0, i - 1)].id);
    else if ((e.key === "e" || e.key === "E") && !SNAP) { state.editing = true; render(); }
    else if (e.key === "f" || e.key === "F") toggleFull();
    else return;
    e.preventDefault();
  });

  load();
})();
