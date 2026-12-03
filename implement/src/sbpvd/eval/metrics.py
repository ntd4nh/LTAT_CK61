"""Bộ tính chỉ số (việc E-01). Công thức: đặc tả P-04 mục 7 (``docs/specs/model-eval-protocol.md``).

Từ dự đoán (``prediction-v1``) và nhãn gốc lấy từ đồ thị (``graph-v1``, theo cặp ``graph_id``, ``node_id``),
tính ba khối chỉ số, mỗi khối gồm ``tp, fp, fn, tn, precision, recall, f1, fpr, pr_auc, support_pos, support_neg``:

- ``statement``: mọi nút câu lệnh (không ảo) — mục 7.1;
- ``statement_candidates``: nút có ``call_kind`` khác null, kể cả câu lệnh neutral — mục 7.2;
- ``contract``: đơn vị là cặp (``file_path``, ``contract``); ``gold`` = có nút nhãn 1; ``score`` = điểm lớn nhất;
  ``pred`` = ``score ≥ τ_c`` với phương pháp có điểm liên tục, = OR của ``pred`` với B0, B1 — mục 7.3;

cộng khối tùy chọn ``by_call_kind`` (mục 8.2). Giá trị không xác định ghi ``null`` và không bao giờ chia cho 0:

- không dự đoán dương nào (TP + FP = 0): ``precision = null``, ``f1 = 0``;
- không có nhãn dương (TP + FN = 0): ``recall = null``, ``f1 = null``;
- ``pr_auc`` (average precision) chỉ cho ``ssgnn``, ``b2``, ``b3``; với B0, B1 là ``null``.

Nhãn **không** đọc từ tệp dự đoán (P-04 mục 8.2), để không ai sửa được nhãn khi đánh giá.

Dùng::

    python -m sbpvd.eval.metrics --predictions runs/x/pred.jsonl --graphs data/graphs/test.jsonl \\
        --split test --threshold-contract 0.42 --out runs/x/metrics.json --md runs/x/metrics.md

Ghi chú: schema ``prediction-v1``/``metrics-v1`` do S-03 (C) chốt; module này theo danh sách trường ở P-04 mục 8.2.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

CONTINUOUS_METHODS = frozenset({"ssgnn", "b2", "b3"})
METHODS = CONTINUOUS_METHODS | {"b0a", "b0b", "b1"}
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


def block(labels: Sequence[int], preds: Sequence[int], scores: Sequence[float] | None) -> dict[str, Any]:
    """Một khối chỉ số; ``scores=None`` thì không tính PR-AUC (B0, B1)."""
    tp, fp, fn, tn = confusion(labels, preds)
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    if recall is None:
        f1 = None
    elif precision is None or precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": precision, "recall": recall, "f1": f1,
            "fpr": fp / (fp + tn) if fp + tn else None,
            "pr_auc": average_precision(labels, scores) if scores is not None else None,
            "support_pos": tp + fn, "support_neg": fp + tn}


def best_threshold(labels: Sequence[int], scores: Sequence[float]) -> tuple[float, float]:
    """Ngưỡng cho F1 cao nhất (P-04 mục 4.3): duyệt mọi giá trị điểm có trong dữ liệu, hòa thì lấy ngưỡng
    lớn hơn. Trả về (τ, F1). Tiện ích cho M-03 (C) — chỉ dùng trên validation."""
    best = (float("-inf"), -1.0)
    for tau in sorted(set(scores), reverse=True):
        f1 = block(labels, [int(s >= tau) for s in scores], None)["f1"] or 0.0
        if f1 > best[1]:
            best = (tau, f1)
    if best[1] < 0:
        raise EvalError("không có điểm nào để chọn ngưỡng")
    return best


# ---------------------------------------------------------------------------
# Ba mức (mục 7.1–7.3)
# ---------------------------------------------------------------------------

def compute_metrics(nodes: Sequence[NodeEval], *, method: str, threshold: float, threshold_contract: float | None,
                    run_id: str, split: str, seed: int | None) -> tuple[dict[str, Any], list[str]]:
    """Trả về (bản ghi ``metrics-v1``, các cảnh báo cần báo rõ cho người đọc)."""
    if method not in METHODS:
        raise EvalError(f"method {method!r} không thuộc {sorted(METHODS)}")
    if not nodes:
        raise EvalError("không có nút nào để đánh giá")
    continuous = method in CONTINUOUS_METHODS
    warnings: list[str] = []
    if continuous and threshold_contract is None:
        warnings.append("chưa có τ_c (threshold_contract): mức hợp đồng tạm dùng τ của mức câu lệnh")
        threshold_contract = threshold

    def blk(sub: Sequence[NodeEval]) -> dict[str, Any]:
        return block([n.label for n in sub], [n.pred for n in sub], [n.score for n in sub] if continuous else None)

    candidates = [n for n in nodes if n.call_kind]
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

    by_kind = {kind: blk([n for n in candidates if n.call_kind == kind])
               for kind in sorted({n.call_kind for n in candidates})}
    metrics = {"run_id": run_id, "method": method, "split": split, "seed": seed, "threshold": threshold,
               "threshold_contract": threshold_contract if continuous else None,
               "statement": blk(nodes), "statement_candidates": blk(candidates) if candidates else block([], [], None),
               "contract": contract, "by_call_kind": by_kind}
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

    Trả về (danh sách nút, thông tin chung của lần chạy: run_id, method, seed, threshold)."""
    truth: dict[tuple[str, int], tuple[dict, dict]] = {}
    for g in graphs:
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
                            (g["file_path"], g["contract"]), node["call_kind"]))
    if len(runs) != 1:
        raise EvalError(f"tệp dự đoán phải thuộc đúng một lần chạy (run_id, method, seed, threshold), đang có {len(runs)}")
    missing = [k for k, (_, node) in truth.items() if not node["virtual"] and k not in seen]
    if missing:
        raise EvalError(f"thiếu dự đoán cho {len(missing)} nút câu lệnh, ví dụ {missing[:3]}")
    run_id, method, seed, threshold = runs.pop()
    return out, {"run_id": run_id, "method": method, "seed": seed, "threshold": threshold}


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
    parser = argparse.ArgumentParser(description="Tính chỉ số từ dự đoán (prediction-v1) và đồ thị (graph-v1).")
    parser.add_argument("--predictions", required=True, help="tệp .jsonl dự đoán của một lần chạy")
    parser.add_argument("--graphs", required=True, nargs="+", help="tệp .jsonl đồ thị của tập được đánh giá")
    parser.add_argument("--split", required=True, help="train | val | test")
    parser.add_argument("--threshold-contract", type=float, default=None, help="τ_c (bắt buộc với ssgnn, b2, b3)")
    parser.add_argument("--out", help="ghi metrics.json")
    parser.add_argument("--md", help="ghi bảng Markdown")
    args = parser.parse_args(argv)
    graphs = [g for path in args.graphs for g in read_jsonl(path)]
    try:
        nodes, run = join(read_jsonl(args.predictions), graphs)
        metrics, warnings = compute_metrics(nodes, split=args.split, threshold_contract=args.threshold_contract, **run)
    except EvalError as exc:
        print(f"[LỖI] {exc}", file=sys.stderr)
        return 1
    if args.out:
        Path(args.out).write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    table = to_markdown(metrics, warnings)
    if args.md:
        Path(args.md).write_text(table, encoding="utf-8")
    print(table)
    return 0


if __name__ == "__main__":
    sys.exit(main())
