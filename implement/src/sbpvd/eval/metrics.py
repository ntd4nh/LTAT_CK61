"""Bộ tính chỉ số (việc E-01). Công thức: đặc tả P-04 mục 7 (``docs/specs/model-eval-protocol.md``).

Từ dự đoán (``prediction-v2``) và nhãn gốc lấy từ đồ thị (``graph-v1``/``graph-v2``, theo cặp ``graph_id``, ``node_id``),
tính ba khối chỉ số, mỗi khối gồm ``tp, fp, fn, tn, precision, recall, f1, fpr, pr_auc, support_pos, support_neg``:

- ``statement``: mọi nút câu lệnh (không ảo) — mục 7.1;
- ``statement_candidates``: nút có ``call_kind`` khác null, kể cả câu lệnh neutral — mục 7.2;
- ``contract``: đơn vị là cặp (``file_path``, ``contract``); ``gold`` = có nút nhãn 1; ``score`` = điểm lớn nhất;
  ``pred`` = ``score ≥ τ_c`` với phương pháp có điểm liên tục, = OR của ``pred`` với B0, B1 — mục 7.3;

cộng khối tùy chọn ``by_call_kind`` (mục 8.2).

**Tràn số (X-04, ``metrics-v2``).** Với đồ thị ``graph-v2`` có ``vulnerability = "integer-overflow"``, tập ứng viên là
nút có ``arith_ops`` khác rỗng (``overflow-label-spec.md`` mục 11), và khối ``by_arith_op`` thay cho ``by_call_kind``.
Bản ghi ghi ``schema_version`` thấp nhất mô tả được nó: ``metrics-v1`` cho reentrancy với sáu phương pháp cũ (nên kết
quả E-04, X-01 không đổi một byte), ``metrics-v2`` khi có phương pháp mới (``b4``, ``b4e``, ``b0io``) hoặc tràn số. Giá trị không xác định ghi ``null`` và không bao giờ chia cho 0:

- không dự đoán dương nào (TP + FP = 0): ``precision = null``, ``f1 = 0``;
- không có nhãn dương (TP + FN = 0): ``recall = null``, ``f1 = null``;
- ``pr_auc`` (average precision) chỉ cho ``ssgnn``, ``b2``, ``b3``; với B0, B1 là ``null``.

Nhãn **không** đọc từ tệp dự đoán (P-04 mục 8.2), để không ai sửa được nhãn khi đánh giá.

Dùng chung cho mọi phương pháp (mô hình, B0, B1) qua ``evaluate()``: kiểm tra tệp dự đoán bằng validator
``prediction-v2`` của S-03 (kể cả phủ đủ nút câu lệnh), ghép nhãn, tính chỉ số, rồi kiểm tra bản ghi bằng
validator ``metrics-v2`` trước khi trả về. Dòng lệnh::

    python -m sbpvd.eval.metrics --predictions runs/x/pred.jsonl --graphs data/graphs/test.jsonl \\
        --split test --threshold-contract 0.42 --out runs/x/metrics.json --md runs/x/metrics.md
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

from sbpvd.eval.validate import validate_metrics, validate_prediction_records

SCHEMA_VERSION = "metrics-v1"      # bản ghi reentrancy của sáu phương pháp cũ
SCHEMA_VERSION_V2 = "metrics-v2"   # phương pháp mới hoặc tràn số
VULNERABILITIES = ("reentrancy", "integer-overflow")
SPLITS = ("train", "val", "test")
CONTINUOUS_METHODS = frozenset({"ssgnn", "b2", "b3"})
V1_METHODS = CONTINUOUS_METHODS | {"b0a", "b0b", "b1"}
METHODS = V1_METHODS | {"b4", "b4e", "b0io"}
BLOCK_KEYS = ("tp", "fp", "fn", "tn", "precision", "recall", "f1", "fpr", "pr_auc", "support_pos", "support_neg")


class EvalError(ValueError):
    """Dự đoán và đồ thị không khớp nhau (thiếu, thừa, trùng, mâu thuẫn)."""


@dataclass(frozen=True)
class NodeEval:
    """Một nút câu lệnh đã ghép nhãn gốc và dự đoán."""

    graph_id: str
    node_id: int
    label: int
    score: float
    pred: int
    contract: tuple[str, str]  # (file_path, contract)
    call_kind: str | None
    arith_ops: tuple[str, ...] = ()  # graph-v2: phép số học thô của nút (X-04)


# ---------------------------------------------------------------------------
# Công thức (mục 7.1)
# ---------------------------------------------------------------------------

def confusion(labels: Sequence[int], preds: Sequence[int]) -> tuple[int, int, int, int]:
    """(TP, FP, FN, TN) của lớp dương. Dự đoán 1 mà nhãn 0 là FP; dự đoán 0 mà nhãn 1 là FN."""
    tp = fp = fn = tn = 0
    for y, p in zip(labels, preds, strict=True):
        if p == 1 and y == 1:
            tp += 1
        elif p == 1:
            fp += 1
        elif y == 1:
            fn += 1
        else:
            tn += 1
    return tp, fp, fn, tn


def average_precision(labels: Sequence[int], scores: Sequence[float]) -> float | None:
    """PR-AUC = Σ_n (R_n − R_{n−1}) · P_n, duyệt các ngưỡng phân biệt theo điểm giảm dần (điểm bằng nhau
    gộp một ngưỡng). ``None`` khi không có nhãn dương."""
    n_pos = sum(labels)
    if n_pos == 0:
        return None
    pairs = sorted(zip(scores, labels), key=lambda x: -x[0])
    ap = tp = seen = 0
    prev_recall = 0.0
    i = 0
    while i < len(pairs):
        j = i
        while j < len(pairs) and pairs[j][0] == pairs[i][0]:
            tp += pairs[j][1]
            j += 1
        seen = j
        recall = tp / n_pos
        ap += (recall - prev_recall) * (tp / seen)
        prev_recall = recall
        i = j
    return ap


def f1_score(tp: int, fp: int, fn: int) -> float | None:
    """F1 = 2·P·R / (P + R), viết dạng tương đương 2·TP / (2·TP + FP + FN) để không có sai số làm tròn ở bước
    trung gian: hai F1 bằng nhau về toán học luôn ra cùng một số thực. ``None`` khi không có nhãn dương; 0 khi
    không có dự đoán dương (mục 7.1)."""
    if tp + fn == 0:
        return None
    return 2 * tp / (2 * tp + fp + fn)


def block(labels: Sequence[int], preds: Sequence[int], scores: Sequence[float] | None) -> dict[str, Any]:
    """Một khối chỉ số; ``scores=None`` thì không tính PR-AUC (B0, B1)."""
    tp, fp, fn, tn = confusion(labels, preds)
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "f1": f1_score(tp, fp, fn),
            "fpr": fp / (fp + tn) if fp + tn else None,
            "pr_auc": average_precision(labels, scores) if scores is not None else None,
            "support_pos": tp + fn, "support_neg": fp + tn}


def best_threshold(labels: Sequence[int], scores: Sequence[float]) -> tuple[float, float]:
    """Ngưỡng cho F1 cao nhất (P-04 mục 4.3): duyệt mọi giá trị điểm có trong dữ liệu (dự đoán dương khi
    ``score ≥ τ``), hòa thì lấy ngưỡng lớn hơn. Trả về (τ, F1). Chỉ dùng trên validation.

    Một lượt sau khi sắp xếp (O(n log n)). F1 so sánh dưới dạng phân số 2·TP / (2·TP + FP + FN) bằng phép nhân
    chéo số nguyên, nên ca hòa đúng về toán học luôn được nhận là hòa. Không có nhãn dương thì F1 ở mọi
    ngưỡng là 0 và τ là điểm lớn nhất (giống ``best_f1_threshold`` của M-03)."""
    if len(labels) != len(scores):
        raise EvalError(f"labels ({len(labels)}) và scores ({len(scores)}) khác độ dài")
    if not len(scores):
        raise EvalError("không có điểm nào để chọn ngưỡng")
    n_pos = sum(1 for y in labels if y == 1)
    pairs = sorted(zip(scores, labels), key=lambda x: -x[0])
    best_tau, best_num, best_den = pairs[0][0], -1, 1
    tp = fp = i = 0
    while i < len(pairs):
        tau = pairs[i][0]
        while i < len(pairs) and pairs[i][0] == tau:  # điểm bằng nhau cùng vượt một ngưỡng
            if pairs[i][1] == 1:
                tp += 1
            else:
                fp += 1
            i += 1
        num, den = 2 * tp, 2 * tp + fp + (n_pos - tp)  # den ≥ 1 vì đã có ít nhất một dự đoán dương
        if num * best_den > best_num * den:  # lớn hơn hẳn mới đổi: hòa thì giữ ngưỡng lớn hơn đã gặp trước
            best_tau, best_num, best_den = tau, num, den
    return best_tau, best_num / best_den


# ---------------------------------------------------------------------------
# Ba mức (mục 7.1–7.3)
# ---------------------------------------------------------------------------

def compute_metrics(nodes: Sequence[NodeEval], *, method: str, threshold: float, threshold_contract: float | None,
                    run_id: str, split: str, seed: int | None, vulnerability: str = "reentrancy"
                    ) -> tuple[dict[str, Any], list[str]]:
    """Trả về (bản ghi ``metrics-v1`` hoặc ``metrics-v2``, các cảnh báo cần báo rõ cho người đọc)."""
    if method not in METHODS:
        raise EvalError(f"method {method!r} không thuộc {sorted(METHODS)}")
    if vulnerability not in VULNERABILITIES:
        raise EvalError(f"vulnerability {vulnerability!r} không thuộc {list(VULNERABILITIES)}")
    overflow = vulnerability == "integer-overflow"
    if not nodes:
        raise EvalError("không có nút nào để đánh giá")
    continuous = method in CONTINUOUS_METHODS
    warnings: list[str] = []
    if continuous and threshold_contract is None:
        warnings.append("chưa có τ_c (threshold_contract): mức hợp đồng tạm dùng τ của mức câu lệnh")
        threshold_contract = threshold

    def blk(sub: Sequence[NodeEval]) -> dict[str, Any]:
        return block([n.label for n in sub], [n.pred for n in sub], [n.score for n in sub] if continuous else None)

    candidates = [n for n in nodes if (n.arith_ops if overflow else n.call_kind)]
    by_contract: dict[tuple[str, str], list[NodeEval]] = defaultdict(list)
    for n in nodes:
        by_contract[n.contract].append(n)
    keys = sorted(by_contract)
    gold = [int(any(n.label for n in by_contract[k])) for k in keys]
    score = [max(n.score for n in by_contract[k]) for k in keys]
    if continuous:
        pred = [int(s >= threshold_contract) for s in score]
    else:
        pred = [int(any(n.pred for n in by_contract[k])) for k in keys]
    contract = block(gold, pred, score if continuous else None)

    v2 = overflow or method not in V1_METHODS
    metrics = {"schema_version": SCHEMA_VERSION_V2 if v2 else SCHEMA_VERSION,
               "run_id": run_id, "method": method, "split": split, "seed": seed, "threshold": threshold,
               "threshold_contract": threshold_contract if continuous else None,
               "statement": blk(nodes), "statement_candidates": blk(candidates) if candidates else block([], [], None),
               "contract": contract}
    if overflow:
        metrics["vulnerability"] = vulnerability
        metrics["by_arith_op"] = {op: blk([n for n in candidates if op in n.arith_ops])
                                  for op in ("+", "-", "*") if any(op in n.arith_ops for n in candidates)}
    else:
        metrics["by_call_kind"] = {kind: blk([n for n in candidates if n.call_kind == kind])
                                   for kind in sorted({n.call_kind for n in candidates})}
    for name in ("statement", "statement_candidates", "contract"):
        b = metrics[name]
        if b["tp"] + b["fp"] == 0:
            warnings.append(f"{name}: không có dự đoán dương nào → precision không xác định, F1 = 0")
        if b["support_pos"] == 0:
            warnings.append(f"{name}: không có nhãn dương nào → recall và F1 không xác định")
    return metrics, warnings


# ---------------------------------------------------------------------------
# Ghép dự đoán với nhãn trong đồ thị
# ---------------------------------------------------------------------------

def join(predictions: Iterable[dict], graphs: Iterable[dict]) -> tuple[list[NodeEval], dict[str, Any]]:
    """Ghép mỗi dự đoán với nút trong đồ thị. Báo lỗi khi thiếu, thừa, trùng, dự đoán cho nút ảo, nhiều
    ``run_id``/``method``, hoặc ``pred`` mâu thuẫn với ``score`` và ``threshold``.

    Trả về (danh sách nút, thông tin chung của lần chạy: run_id, method, seed, threshold, vulnerability). Mọi đồ thị
    phải cùng một ``vulnerability`` (``graph-v1`` không có trường này nghĩa là reentrancy)."""
    truth: dict[tuple[str, int], tuple[dict, dict]] = {}
    vulns: set[str] = set()
    for g in graphs:
        vulns.add(g.get("vulnerability", "reentrancy"))
        for node in g["nodes"]:
            truth[(g["graph_id"], node["id"])] = (g, node)
    seen: set[tuple[str, int]] = set()
    runs: set[tuple] = set()
    out: list[NodeEval] = []
    for i, p in enumerate(predictions, start=1):
        key = (p["graph_id"], p["node_id"])
        if key in seen:
            raise EvalError(f"dự đoán thứ {i}: trùng nút {key}")
        seen.add(key)
        if key not in truth:
            raise EvalError(f"dự đoán thứ {i}: không có nút {key} trong đồ thị")
        g, node = truth[key]
        if node["virtual"]:
            raise EvalError(f"dự đoán thứ {i}: {key} là nút ảo (không được dự đoán)")
        runs.add((p["run_id"], p["method"], p.get("seed"), p["threshold"]))
        if p["pred"] != int(p["score"] >= p["threshold"]):
            raise EvalError(f"dự đoán thứ {i}: pred = {p['pred']} mâu thuẫn với score {p['score']} và ngưỡng {p['threshold']}")
        if (p.get("file_path"), p.get("contract")) != (g["file_path"], g["contract"]):
            raise EvalError(f"dự đoán thứ {i}: file_path/contract khác đồ thị {g['graph_id']}")
        out.append(NodeEval(key[0], key[1], node["label"], float(p["score"]), int(p["pred"]),
                            (g["file_path"], g["contract"]), node["call_kind"], tuple(node.get("arith_ops") or ())))
    if len(runs) != 1:
        raise EvalError(f"tệp dự đoán phải thuộc đúng một lần chạy (run_id, method, seed, threshold), đang có {len(runs)}")
    missing = [k for k, (_, node) in truth.items() if not node["virtual"] and k not in seen]
    if missing:
        raise EvalError(f"thiếu dự đoán cho {len(missing)} nút câu lệnh, ví dụ {missing[:3]}")
    if len(vulns) > 1:
        raise EvalError(f"các đồ thị phải cùng một loại lỗ hổng, đang có {sorted(vulns)}")
    run_id, method, seed, threshold = runs.pop()
    return out, {"run_id": run_id, "method": method, "seed": seed, "threshold": threshold,
                 "vulnerability": vulns.pop() if vulns else "reentrancy"}


def _shown(issues: Sequence[Any], limit: int = 5) -> str:
    text = "; ".join(str(i) for i in issues[:limit])
    return text + (f"; … và {len(issues) - limit} lỗi khác" if len(issues) > limit else "")


def evaluate(predictions: Sequence[dict], graphs: Sequence[dict], *, split: str,
             threshold_contract: float | None = None) -> tuple[dict[str, Any], list[str]]:
    """Đường dùng chung cho mô hình, B0, B1 và B4: kiểm tra dự đoán bằng validator ``prediction-v2`` (S-03, có
    kiểm tra phủ đủ nút câu lệnh của ``graphs``), ghép nhãn, tính chỉ số, rồi kiểm tra bản ghi bằng validator
    ``metrics-v2`` trước khi trả về. Trả về (bản ghi chỉ số, các lưu ý cho người đọc).

    Báo ``EvalError`` khi đầu vào không hợp lệ; bản ghi chỉ số không qua validator là lỗi của chính module này."""
    if split not in SPLITS:
        raise EvalError(f"split {split!r} không thuộc {list(SPLITS)}")
    issues = validate_prediction_records(enumerate(predictions, start=1), graphs)
    if issues:
        raise EvalError(f"tệp dự đoán không qua validator prediction-v2 ({len(issues)} lỗi): {_shown(issues)}")
    nodes, run = join(predictions, graphs)
    metrics, warnings = compute_metrics(nodes, split=split, threshold_contract=threshold_contract, **run)
    issues = validate_metrics(metrics)
    if issues:  # không xảy ra nếu công thức đúng; để lỗi lộ ra ngay thay vì ghi một tệp sai
        raise AssertionError(f"metrics.json không qua validator metrics-v2: {_shown(issues)}")
    return metrics, warnings


# ---------------------------------------------------------------------------
# Bảng Markdown và dòng lệnh
# ---------------------------------------------------------------------------

def _fmt(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.4f}".replace(".", ",")
    return str(value)


def to_markdown(metrics: dict[str, Any], warnings: Sequence[str] = ()) -> str:
    """Bảng chỉ số theo mẫu bảng ở P-04 mục 7.5 (dấu phẩy thập phân, "—" là không xác định/không áp dụng)."""
    lines = [f"**{metrics['method']}** · run `{metrics['run_id']}` · split `{metrics['split']}` · seed "
             f"{_fmt(metrics['seed'])} · τ = {_fmt(float(metrics['threshold']))} · τ_c = "
             f"{_fmt(None if metrics['threshold_contract'] is None else float(metrics['threshold_contract']))}", "",
             "| Mức | TP | FP | FN | TN | Precision | Recall | F1 | FPR | PR-AUC | Dương | Âm |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    rows = [("Câu lệnh", metrics["statement"]), ("Tập ứng viên", metrics["statement_candidates"]),
            ("Hợp đồng", metrics["contract"])]
    rows += [(f"Ứng viên `{k}`", b) for k, b in metrics.get("by_call_kind", {}).items()]
    rows += [(f"Ứng viên có `{k}`", b) for k, b in metrics.get("by_arith_op", {}).items()]
    for name, b in rows:
        lines.append(f"| {name} | " + " | ".join(_fmt(b[k]) for k in BLOCK_KEYS) + " |")
    lines += ["", "Mức hợp đồng dùng dữ liệu, nhãn và đơn vị khác bài báo, nên không so được với kết quả cấp hợp "
                  "đồng ở trang 5 của bài báo (P-04 mục 7.3)."]
    if warnings:
        lines += [""] + [f"- Lưu ý: {w}" for w in warnings]
    return "\n".join(lines) + "\n"


def read_jsonl(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Tính chỉ số từ dự đoán (prediction-v2) và đồ thị (graph-v1, graph-v2).")
    parser.add_argument("--predictions", required=True, help="tệp .jsonl dự đoán của một lần chạy")
    parser.add_argument("--graphs", required=True, nargs="+", help="tệp .jsonl đồ thị của tập được đánh giá")
    parser.add_argument("--split", required=True, choices=SPLITS)
    parser.add_argument("--threshold-contract", type=float, default=None, help="τ_c (bắt buộc với ssgnn, b2, b3)")
    parser.add_argument("--out", help="ghi metrics.json")
    parser.add_argument("--md", help="ghi bảng Markdown")
    args = parser.parse_args(argv)
    graphs = [g for path in args.graphs for g in read_jsonl(path)]
    try:
        metrics, warnings = evaluate(read_jsonl(args.predictions), graphs, split=args.split,
                                     threshold_contract=args.threshold_contract)
    except EvalError as exc:
        print(f"[LỖI] {exc}", file=sys.stderr)
        return 1
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    table = to_markdown(metrics, warnings)
    if args.md:
        Path(args.md).write_text(table, encoding="utf-8")
    print(table)
    return 0


if __name__ == "__main__":
    sys.exit(main())
