"""Tổng hợp kết quả thí nghiệm từ registry và tệp dự đoán (việc I-04, phục vụ E-04). Đặc tả: P-04 mục 7.4.

- ``mean_sd``: trung bình ± độ lệch chuẩn mẫu (n − 1) qua các seed;
- ``contract_counts`` và ``bootstrap_f1_diff``: hiệu F1 mức câu lệnh giữa SS-GNN và một phương pháp X, lấy mẫu
  lại **theo hợp đồng** có ghép cặp 1.000 lần với seed bootstrap 0, cho từng seed của SS-GNN, gộp 3 × 1.000 giá trị
  rồi lấy phân vị 2,5% và 97,5%. Với B0, B1 dùng cùng một bộ dự đoán cho mọi seed;
- ``main_table_md``, ``bootstrap_table_md``: bảng Markdown cho ``docs/reports/experiments.md``;
- ``bar_svg``, ``forest_svg``: hình SVG tĩnh (một màu, có ``<title>`` để rê chuột xem số, có chế độ tối).

Mọi số trong bảng đều lấy từ dòng registry (cột ``run_id``), nên truy được về cấu hình, checkpoint và dự đoán.
"""

from __future__ import annotations

import math
from collections import defaultdict
from html import escape
from typing import Any, Iterable, Sequence

import numpy as np

LEARNED = ("ssgnn", "b2", "b3")
RULES = ("b0a", "b0b", "b1")
METHOD_NAMES = {"ssgnn": "SS-GNN", "b2": "B2 (không Tree-LSTM)", "b3": "B3 (không học trên đồ thị)",
                "b0a": "B0a (mọi lời gọi)", "b0b": "B0b (gọi rồi ghi trạng thái)", "b1": "B1 (Slither)",
                # X-01 (RQ3 của bài báo): B2 với lớp GNN khác thay cho attention theo loại câu lệnh
                "rq3-gcn": "RQ3 GCN", "rq3-ggnn": "RQ3 GGNN", "rq3-gat": "RQ3 GAT", "rq3-gatv2": "RQ3 GATv2",
                # X-08 (RQ2 của bài báo): SmartCheck, luật gần nhất; -npm là bản phụ npm 2.0.1
                "b4": "B4 (SmartCheck, UNCHECKED_CALL)", "b4e": "B4e (SmartCheck, 3 luật)",
                "b4-npm": "B4 (SmartCheck npm 2.0.1)", "b4e-npm": "B4e (SmartCheck npm 2.0.1)",
                "ssgnn-du": "SS-GNN + cạnh def-use",
                "ssgnn-ens": "Gộp 3 SS-GNN (đa số 2/3)",  # X-09
                # X-04 (tràn số): cùng mô hình, học riêng trên data-io-v1; B0-io báo mọi câu lệnh có phép số học thô
                "io-ssgnn": "SS-GNN (tràn số)", "io-b2": "B2 (tràn số)", "io-b3": "B3 (tràn số)",
                "b0io": "B0-io (mọi phép số học)"}
BOOTSTRAP_N = 1000
BOOTSTRAP_SEED = 0


# ---------------------------------------------------------------------------
# Số liệu
# ---------------------------------------------------------------------------

def mean_sd(values: Sequence[float | None]) -> tuple[float | None, float | None, int]:
    """(trung bình, độ lệch chuẩn mẫu, n) bỏ qua giá trị ``None``; n < 2 thì độ lệch chuẩn là ``None``."""
    xs = [float(v) for v in values if v is not None and not (isinstance(v, float) and math.isnan(v))]
    if not xs:
        return None, None, 0
    m = sum(xs) / len(xs)
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) if len(xs) > 1 else None
    return m, sd, len(xs)


def contract_counts(nodes: Iterable[Any]) -> dict[tuple[str, str], tuple[int, int, int]]:
    """(TP, FP, FN) mức câu lệnh của từng hợp đồng, từ ``NodeEval`` của E-01 (``label``, ``pred``, ``contract``)."""
    out: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0, 0])
    for n in nodes:
        c = out[n.contract]
        if n.pred == 1 and n.label == 1:
            c[0] += 1
        elif n.pred == 1:
            c[1] += 1
        elif n.label == 1:
            c[2] += 1
        else:
            out[n.contract]  # hợp đồng không có TP/FP/FN vẫn là một đơn vị lấy mẫu
    return {k: (v[0], v[1], v[2]) for k, v in out.items()}


def _f1(tp: np.ndarray, fp: np.ndarray, fn: np.ndarray) -> np.ndarray:
    den = 2 * tp + fp + fn
    return np.where(den > 0, 2 * tp / np.maximum(den, 1), 0.0)


def bootstrap_f1_diff(a: dict[tuple[str, str], tuple[int, int, int]], b: dict[tuple[str, str], tuple[int, int, int]],
                      *, n: int = BOOTSTRAP_N, seed: int = BOOTSTRAP_SEED) -> np.ndarray:
    """``n`` giá trị F1(a) − F1(b) khi lấy mẫu lại có hoàn lại theo hợp đồng, cùng chỉ số cho a và b (ghép cặp).

    Hai bộ phải có cùng tập hợp đồng (cùng tập test). Bộ sinh ``numpy.random.default_rng(seed)``."""
    if set(a) != set(b):
        raise ValueError(f"hai bộ dự đoán khác tập hợp đồng ({len(set(a) ^ set(b))} hợp đồng lệch)")
    keys = sorted(a)
    A = np.array([a[k] for k in keys], dtype=np.int64)
    B = np.array([b[k] for k in keys], dtype=np.int64)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(keys), size=(n, len(keys)))
    sa, sb = A[idx].sum(axis=1), B[idx].sum(axis=1)  # [n, 3]
    return _f1(sa[:, 0], sa[:, 1], sa[:, 2]) - _f1(sb[:, 0], sb[:, 1], sb[:, 2])


def interval(diffs: np.ndarray) -> tuple[float, float]:
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return float(lo), float(hi)


# ---------------------------------------------------------------------------
# Bảng Markdown
# ---------------------------------------------------------------------------

def _num(v: float | None, digits: int = 4) -> str:
    if v is None:
        return "—"
    return f"{v:.{digits}f}".replace(".", ",")


def _cell(values: Sequence[float | None]) -> str:
    m, sd, k = mean_sd(values)
    if m is None:
        return "—"
    if k == 1:
        return _num(m)
    return f"{_num(m)} ± {_num(sd)}"


def _f(row: dict[str, str], key: str) -> float | None:
    v = row.get(key, "")
    return float(v) if v not in ("", None) else None


TABLE_COLS = (("statement_precision", "P câu lệnh"), ("statement_recall", "R câu lệnh"), ("statement_f1", "F1 câu lệnh"),
              ("statement_pr_auc", "PR-AUC câu lệnh"), ("candidate_f1", "F1 tập ứng viên"),
              ("contract_f1", "F1 hợp đồng"))


def main_table_md(rows: Sequence[dict[str, str]], *, methods: Sequence[str] = LEARNED + RULES) -> str:
    """Bảng chính E4-main trên test: trung bình ± độ lệch chuẩn qua seed (SS-GNN, B2, B3), một lần chạy (B0, B1)."""
    head = "| Phương pháp | Số seed | " + " | ".join(name for _, name in TABLE_COLS) + " | run_id |"
    sep = "| --- | --- | " + " | ".join("---" for _ in TABLE_COLS) + " | --- |"
    lines = [head, sep]
    for m in methods:
        rs = sorted((r for r in rows if r["method"] == m), key=lambda r: r["seed"])
        if not rs:
            continue
        cells = [_cell([_f(r, k) for r in rs]) for k, _ in TABLE_COLS]
        ids = ", ".join(f"`{r['run_id']}`" for r in rs)
        lines.append(f"| {METHOD_NAMES.get(m, m)} | {len(rs)} | " + " | ".join(cells) + f" | {ids} |")
    return "\n".join(lines) + "\n"


def bootstrap_table_md(results: Sequence[dict[str, Any]]) -> str:
    lines = ["| So sánh | Hiệu F1 trung bình (A − B) | Khoảng 95% | Rõ? | Số giá trị gộp |",
             "| --- | --- | --- | --- | --- |"]
    for r in results:
        clear = "có" if r["low"] > 0 or r["high"] < 0 else "không"
        base = METHOD_NAMES.get(r.get("base", "ssgnn"), r.get("base", "ssgnn"))
        lines.append(f"| {base} − {METHOD_NAMES.get(r['other'], r['other'])} | {_num(r['mean'])} | "
                     f"[{_num(r['low'])}; {_num(r['high'])}] | {clear} | {r['n']} |")
    return "\n".join(lines) + "\n"


def _by(analysis_part: dict[str, Any], method: str) -> list[dict[str, Any]]:
    return [v for k, v in sorted(analysis_part.items()) if k.split(":")[0] == method]


def break_table_md(analysis: dict[str, Any], *, methods: Sequence[str] = ("ssgnn", "b0a")) -> str:
    """E4-break (P-04 mục 6): F1 theo ``call_kind`` và tỷ lệ cảnh báo nhầm trên nút neutral theo ``neutral_source``,
    SS-GNN (trung bình qua seed) đặt cạnh B0a."""
    brk = analysis.get("break", {})
    kinds = sorted({k for v in brk.values() for k in v.get("by_call_kind", {})})
    names = [METHOD_NAMES.get(m, m) for m in methods]
    lines = ["**F1 mức câu lệnh theo `call_kind`** (số nút nhãn 1 / nhãn 0 trong ngoặc)", "",
             "| `call_kind` | " + " | ".join(names) + " |", "| --- | " + " | ".join("---" for _ in methods) + " |"]
    for kind in kinds:
        cells, support = [], ""
        for m in methods:
            runs = [r["by_call_kind"].get(kind, {}) for r in _by(brk, m)]
            cells.append(_cell([r.get("f1") for r in runs]))
            if runs and runs[0]:
                support = f" ({runs[0].get('support_pos', 0)} / {runs[0].get('support_neg', 0)})"
        lines.append(f"| `{kind}`{support} | " + " | ".join(cells) + " |")
    sources = sorted({k for v in brk.values() for k in v.get("neutral_fpr", {})})
    lines += ["", "**Tỷ lệ cảnh báo nhầm trên nút nhãn 0 theo `neutral_source`** (FP / số nút nhãn 0)", "",
              "| Nguồn | " + " | ".join(names) + " |", "| --- | " + " | ".join("---" for _ in methods) + " |"]
    for src in sources:
        cells, neg = [], ""
        for m in methods:
            runs = [r["neutral_fpr"].get(src, {}) for r in _by(brk, m)]
            cells.append(_cell([r.get("fpr") for r in runs]))
            if runs and runs[0]:
                neg = f" ({runs[0].get('negatives', 0)} nút)"
        lines.append(f"| `{src}`{neg} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def audit_table_md(analysis: dict[str, Any]) -> str:
    """E5-audit (P-04 mục 6): P/R/F1 trên tập con đã chấm tay, theo nhãn chấm tay và theo nhãn tự động của cùng
    tập con. Trung bình qua seed với SS-GNN, B2, B3."""
    aud = analysis.get("audit", {})
    if not aud:
        return "Chưa có bảng chấm tay đã phân xử (D-07, D-09): bước E5-audit bị bỏ qua.\n"
    lines = ["| Phương pháp | Số nút | P (tự động) | R (tự động) | F1 (tự động) | P (chấm tay) | R (chấm tay) | "
             "F1 (chấm tay) | F1 chấm tay − tự động |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for m in LEARNED + RULES:
        runs = [r for r in _by(aud, m) if r.get("nodes")]
        if not runs:
            continue
        cell = lambda side, key: _cell([r[side].get(key) for r in runs])  # noqa: E731
        lines.append(f"| {METHOD_NAMES.get(m, m)} | {runs[0]['nodes']} | {cell('auto', 'precision')} | "
                     f"{cell('auto', 'recall')} | {cell('auto', 'f1')} | {cell('manual', 'precision')} | "
                     f"{cell('manual', 'recall')} | {cell('manual', 'f1')} | "
                     f"{_cell([r.get('f1_diff_manual_minus_auto') for r in runs])} |")
    return "\n".join(lines) + "\n"


def tolerance_md(tol: dict[str, Any] | None) -> str:
    """Dung sai khi chạy lại trên GPU (P-04 mục 4.4)."""
    if not tol:
        return "Không chạy lặp: lệnh chạy trên CPU, nơi cùng cấu hình và seed cho kết quả giống hệt (P-04 mục 4.4).\n"
    return (f"Chạy lại cấu hình final của SS-GNN, seed 0, trên `{tol['device']}`: `{tol['runs'][0]}` và "
            f"`{tol['runs'][1]}`. Trên validation, |ΔF1| = {_num(tol['abs_diff_val_f1'], 6)}, "
            f"|Δđiểm| lớn nhất = {_num(tol['max_abs_diff_score'], 6)}, best epoch {tol['best_epoch'][0]} và "
            f"{tol['best_epoch'][1]}.\n")


# ---------------------------------------------------------------------------
# Hình SVG (một màu; chữ dùng màu chữ, không dùng màu dữ liệu)
# ---------------------------------------------------------------------------

_STYLE = """<style>
  .bg { fill: #ffffff; } .ink { fill: #191919; } .ink2 { fill: #666666; } .grid { stroke: #e5e5e5; }
  .mark { fill: #257de0; } .line { stroke: #257de0; } .axis { stroke: #b3b3b3; }
  @media (prefers-color-scheme: dark) {
    .bg { fill: #191919; } .ink { fill: #efefef; } .ink2 { fill: #9c9c9c; } .grid { stroke: #333333; }
    .mark { fill: #338ced; } .line { stroke: #338ced; } .axis { stroke: #555555; }
  }
  text { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; font-size: 12px; }
</style>"""


def bar_svg(items: Sequence[tuple[str, float | None, float | None]], *, title: str, width: int = 640) -> str:
    """Thanh ngang: (nhãn, giá trị trong [0, 1], độ lệch chuẩn hoặc ``None``). Nhãn số đặt ở cuối thanh."""
    row_h, top, left, right = 30, 36, 210, 70
    height = top + row_h * len(items) + 30
    plot_w = width - left - right
    x = lambda v: left + plot_w * max(0.0, min(1.0, v))  # noqa: E731
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
           f'role="img" aria-label="{escape(title)}">', _STYLE, f'<rect class="bg" width="{width}" height="{height}"/>',
           f'<text class="ink" x="12" y="22" font-weight="600">{escape(title)}</text>']
    for t in (0, 0.25, 0.5, 0.75, 1.0):
        out.append(f'<line class="grid" x1="{x(t):.1f}" x2="{x(t):.1f}" y1="{top - 6}" y2="{height - 24}"/>')
        out.append(f'<text class="ink2" x="{x(t):.1f}" y="{height - 8}" text-anchor="middle">{_num(t, 2)}</text>')
    for i, (label, v, sd) in enumerate(items):
        y = top + i * row_h
        out.append(f'<text class="ink" x="{left - 10}" y="{y + 17}" text-anchor="end">{escape(label)}</text>')
        if v is None:
            out.append(f'<text class="ink2" x="{left + 4}" y="{y + 17}">không có số</text>')
            continue
        w = max(x(v) - left, 1.0)
        tip = f"{label}: {_num(v)}" + (f" ± {_num(sd)}" if sd is not None else "")
        out.append(f'<g><title>{escape(tip)}</title><rect class="mark" x="{left}" y="{y + 6}" width="{w:.1f}" '
                   f'height="16" rx="4"/></g>')
        end = x(v)
        if sd is not None:
            lo, hi = x(v - sd), x(v + sd)
            out.append(f'<line class="axis" x1="{lo:.1f}" x2="{hi:.1f}" y1="{y + 14}" y2="{y + 14}" stroke-width="2"/>')
            end = max(end, hi)
        out.append(f'<text class="ink" x="{end + 6:.1f}" y="{y + 18}">{_num(v, 3)}</text>')
    out.append(f'<line class="axis" x1="{left}" x2="{left}" y1="{top - 6}" y2="{height - 24}"/>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def forest_svg(results: Sequence[dict[str, Any]], *, title: str, width: int = 640) -> str:
    """Khoảng bootstrap 95% của hiệu F1 (A − B; A mặc định là SS-GNN); đường dọc ở 0."""
    row_h, top, left, right = 30, 36, 230, 40
    height = top + row_h * len(results) + 30
    vals = [v for r in results for v in (r["low"], r["high"])] + [0.0]
    lo_v, hi_v = min(vals), max(vals)
    pad = max((hi_v - lo_v) * 0.1, 0.01)
    lo_v, hi_v = lo_v - pad, hi_v + pad
    plot_w = width - left - right
    x = lambda v: left + plot_w * (v - lo_v) / (hi_v - lo_v)  # noqa: E731
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
           f'role="img" aria-label="{escape(title)}">', _STYLE, f'<rect class="bg" width="{width}" height="{height}"/>',
           f'<text class="ink" x="12" y="22" font-weight="600">{escape(title)}</text>',
           f'<line class="axis" x1="{x(0):.1f}" x2="{x(0):.1f}" y1="{top - 6}" y2="{height - 24}" stroke-width="1"/>',
           f'<text class="ink2" x="{x(0):.1f}" y="{height - 8}" text-anchor="middle">0</text>',
           f'<text class="ink2" x="{left}" y="{height - 8}">{_num(lo_v, 2)}</text>',
           f'<text class="ink2" x="{width - right}" y="{height - 8}" text-anchor="end">{_num(hi_v, 2)}</text>']
    for i, r in enumerate(results):
        y = top + i * row_h + 14
        base = r.get("base", "ssgnn")
        label = f"{METHOD_NAMES.get(base, base)} − {METHOD_NAMES.get(r['other'], r['other'])}"
        tip = f"{label}: {_num(r['mean'])} [{_num(r['low'])}; {_num(r['high'])}]"
        out.append(f'<text class="ink" x="{left - 10}" y="{y + 4}" text-anchor="end">{escape(label)}</text>')
        out.append(f'<g><title>{escape(tip)}</title>'
                   f'<line class="line" x1="{x(r["low"]):.1f}" x2="{x(r["high"]):.1f}" y1="{y}" y2="{y}" stroke-width="2"/>'
                   f'<circle class="mark" cx="{x(r["mean"]):.1f}" cy="{y}" r="5"/></g>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def replace_block(text: str, name: str, body: str) -> str:
    """Thay nội dung giữa ``<!-- AUTO:<name> -->`` và ``<!-- /AUTO:<name> -->`` (giữ hai dấu mốc)."""
    start, end = f"<!-- AUTO:{name} -->", f"<!-- /AUTO:{name} -->"
    i, j = text.find(start), text.find(end)
    if i < 0 or j < 0 or j < i:
        raise ValueError(f"không thấy dấu mốc {start} … {end}")
    return text[:i + len(start)] + "\n" + body.rstrip("\n") + "\n" + text[j:]
