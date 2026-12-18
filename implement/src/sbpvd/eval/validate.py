"""Validator cho schema ``prediction-v2`` và ``metrics-v2`` (việc S-03; v2 thêm ở X-08, X-04).

v2 chỉ thêm phương pháp ``b4``, ``b4e``, ``b0io`` và hai trường tùy chọn của chỉ số (``vulnerability``,
``by_arith_op``), nên mọi bản ghi v1 vẫn hợp lệ. Bản ghi dùng phần mới phải ghi ``schema_version`` v2.

Hai lớp kiểm tra, giống validator ``sample-v1`` (S-01) và ``graph-v1`` (S-02):

1. Cấu trúc theo ``schemas/prediction.schema.json`` và ``schemas/metrics.schema.json`` (JSON Schema 2020-12).
2. Luật liên trường của đặc tả P-04 (``docs/specs/model-eval-protocol.md``, mục 7 và 8.2):

   Dự đoán (mỗi dòng):
     - ``pred = 1[score ≥ threshold]``;
     - ``seed`` là số nguyên với ssgnn, b2, b3 và ``null`` với phương pháp luật và công cụ (b0a, b0b, b1, b4, b4e,
       b0io);
     - phương pháp luật và công cụ chỉ có điểm 0 hoặc 1 và ngưỡng danh nghĩa 0,5;
     - ``schema_version`` (nếu có) là v2 khi phương pháp chỉ có từ v2;
     - ``span`` không đảo ngược (dòng/cột cuối không đứng trước dòng/cột đầu).
   Dự đoán (cả tệp):
     - không trùng cặp (``graph_id``, ``node_id``);
     - đúng một lần chạy (``run_id``, ``method``, ``seed``, ``threshold``);
     - nếu đưa kèm đồ thị: mỗi nút câu lệnh có đúng một dự đoán, không dự đoán nút ảo hay nút không có,
       ``file_path``/``contract``/``span`` khớp đồ thị.
   Chỉ số:
     - ``support_pos = tp + fn``, ``support_neg = fp + tn``;
     - precision, recall, F1, FPR khớp công thức mục 7.1 (kể cả quy tắc ``null`` khi mẫu số bằng 0);
     - ``pr_auc`` chỉ có với ssgnn, b2, b3 và khi có nhãn dương;
     - ``seed``, ``threshold_contract`` đúng theo phương pháp;
     - tổng các khối ``by_call_kind`` bằng khối ``statement_candidates``;
     - ``schema_version`` (nếu có) là v2 khi dùng phương pháp hay trường chỉ có từ v2.

Mỗi lỗi là một ``Issue`` (dùng chung với S-01, S-02) có ``path`` chỉ đúng trường sai.

Dùng trong mã::

    from sbpvd.eval.validate import validate_prediction, validate_predictions_jsonl, validate_metrics

Dùng từ dòng lệnh (trong ``implement/``)::

    python -m sbpvd.eval.validate predictions data/mock/predictions.jsonl --graphs data/mock/graphs.jsonl
    python -m sbpvd.eval.validate metrics runs/x/metrics.json
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

from sbpvd.data.validate import Issue

ROOT = Path(__file__).resolve().parents[3]
PREDICTION_SCHEMA = ROOT / "schemas" / "prediction.schema.json"
METRICS_SCHEMA = ROOT / "schemas" / "metrics.schema.json"

CONTINUOUS_METHODS = frozenset({"ssgnn", "b2", "b3"})
BINARY_METHODS = frozenset({"b0a", "b0b", "b1", "b4", "b4e", "b0io"})
V2_METHODS = frozenset({"b4", "b4e", "b0io"})  # phương pháp chỉ có từ prediction-v2, metrics-v2
V2_METRIC_FIELDS = ("vulnerability", "by_arith_op")
NOMINAL_THRESHOLD = 0.5
BLOCKS = ("statement", "statement_candidates", "contract")
TOL = 1e-9


@lru_cache(maxsize=2)
def _validator(path: Path):
    import jsonschema

    schema = json.loads(path.read_text(encoding="utf-8"))
    cls = jsonschema.validators.validator_for(schema)
    cls.check_schema(schema)
    return cls(schema)


def _join(parts: Iterable[Any]) -> str:
    out = ""
    for p in parts:
        out += f"[{p}]" if isinstance(p, int) else (f".{p}" if out else str(p))
    return out


def _schema_issues(record: Any, schema_path: Path) -> list[Issue]:
    issues = []
    for err in _validator(schema_path).iter_errors(record):
        path = _join(err.absolute_path)
        if err.validator == "required":  # chỉ ra tên trường thiếu
            missing = err.message.split("'")[1] if "'" in err.message else ""
            path = _join(list(err.absolute_path) + [missing]) if missing else path
            issues.append(Issue(path, "thiếu trường bắt buộc"))
        else:
            issues.append(Issue(path, err.message))
    return sorted(set(issues), key=lambda i: (i.path, i.message))


# ---------------------------------------------------------------------------
# prediction-v2 (gồm cả prediction-v1)
# ---------------------------------------------------------------------------

def _prediction_rules(p: dict[str, Any]) -> list[Issue]:
    issues: list[Issue] = []
    if p["pred"] != int(p["score"] >= p["threshold"]):
        issues.append(Issue("pred", f"phải bằng 1[score ≥ threshold] = {int(p['score'] >= p['threshold'])} "
                                    f"(score {p['score']}, threshold {p['threshold']})"))
    method = p["method"]
    if method in CONTINUOUS_METHODS and p["seed"] is None:
        issues.append(Issue("seed", f"phương pháp {method} phải có seed (số nguyên)"))
    if method in BINARY_METHODS:
        if p["seed"] is not None:
            issues.append(Issue("seed", f"phương pháp {method} không có seed (phải là null)"))
        if p["score"] not in (0, 1):
            issues.append(Issue("score", f"phương pháp {method} chỉ cho điểm 0 hoặc 1"))
        if p["threshold"] != NOMINAL_THRESHOLD:
            issues.append(Issue("threshold", f"phương pháp {method} dùng ngưỡng danh nghĩa {NOMINAL_THRESHOLD}"))
    if method in V2_METHODS and p.get("schema_version", "prediction-v2") != "prediction-v2":
        issues.append(Issue("schema_version", f"phương pháp {method} chỉ có từ prediction-v2"))
    s = p["span"]
    if (s["end_line"], s["end_col"]) < (s["start_line"], s["start_col"]):
        issues.append(Issue("span", "điểm cuối đứng trước điểm đầu"))
    return issues


def validate_prediction(record: Any) -> list[Issue]:
    """Lỗi của một dòng dự đoán; rỗng nghĩa là hợp lệ."""
    issues = _schema_issues(record, PREDICTION_SCHEMA)
    return issues or _prediction_rules(record)


def validate_prediction_records(records: Iterable[tuple[int, Any]],
                                graphs: Iterable[dict[str, Any]] | None = None) -> list[Issue]:
    """Kiểm tra cả tệp dự đoán (số dòng, bản ghi). Đưa kèm ``graphs`` để kiểm tra phủ đủ nút câu lệnh."""
    issues: list[Issue] = []
    first: dict[tuple[str, int], int] = {}
    runs: dict[tuple, int] = {}
    good: list[tuple[int, dict]] = []
    for line, rec in records:
        own = validate_prediction(rec)
        issues += [Issue(i.path, i.message, line) for i in own]
        if own:
            continue
        good.append((line, rec))
        key = (rec["graph_id"], rec["node_id"])
        if key in first:
            issues.append(Issue("node_id", f"trùng nút {key} với dòng {first[key]}", line))
        else:
            first[key] = line
        runs.setdefault((rec["run_id"], rec["method"], rec["seed"], rec["threshold"]), line)
    if len(runs) > 1:
        listed = ", ".join(f"{r} (từ dòng {ln})" for r, ln in sorted(runs.items(), key=lambda x: x[1]))
        issues.append(Issue("run_id", f"một tệp chỉ được có một lần chạy (run_id, method, seed, threshold); đang có {listed}"))
    if graphs is not None:
        issues += _coverage_issues(good, graphs)
    return issues


def _coverage_issues(records: list[tuple[int, dict]], graphs: Iterable[dict[str, Any]]) -> list[Issue]:
    issues: list[Issue] = []
    nodes: dict[tuple[str, int], tuple[dict, dict]] = {}
    for g in graphs:
        for n in g["nodes"]:
            nodes[(g["graph_id"], n["id"])] = (g, n)
    seen = set()
    for line, p in records:
        key = (p["graph_id"], p["node_id"])
        seen.add(key)
        if key not in nodes:
            issues.append(Issue("node_id", f"không có nút {key} trong đồ thị", line))
            continue
        g, n = nodes[key]
        if n["virtual"]:
            issues.append(Issue("node_id", f"{key} là nút ảo, không được dự đoán", line))
            continue
        if (p["file_path"], p["contract"]) != (g["file_path"], g["contract"]):
            issues.append(Issue("file_path", f"file_path/contract khác đồ thị {g['graph_id']}", line))
        if p["span"] != n["span"]:
            issues.append(Issue("span", f"khác span của nút trong đồ thị: {n['span']}", line))
    missing = [k for k, (_, n) in nodes.items() if not n["virtual"] and k not in seen]
    if missing:
        issues.append(Issue("", f"thiếu dự đoán cho {len(missing)} nút câu lệnh, ví dụ {missing[:3]}"))
    return issues


def read_jsonl(path: str | Path) -> tuple[list[tuple[int, Any]], list[Issue]]:
    """Đọc tệp JSONL: trả về (danh sách (số dòng, bản ghi), lỗi đọc JSON)."""
    records: list[tuple[int, Any]] = []
    issues: list[Issue] = []
    with open(path, encoding="utf-8") as f:
        for line_no, text in enumerate(f, start=1):
            if not text.strip():
                continue
            try:
                records.append((line_no, json.loads(text)))
            except json.JSONDecodeError as exc:
                issues.append(Issue("", f"không đọc được JSON: {exc.msg}", line_no))
    return records, issues


def validate_predictions_jsonl(path: str | Path, graphs_path: str | Path | None = None) -> list[Issue]:
    records, issues = read_jsonl(path)
    graphs = None
    if graphs_path is not None:
        graph_records, graph_issues = read_jsonl(graphs_path)
        issues += [Issue("graphs", i.message, i.line) for i in graph_issues]
        graphs = [g for _, g in graph_records]
    return issues + validate_prediction_records(records, graphs)


# ---------------------------------------------------------------------------
# metrics-v2 (gồm cả metrics-v1)
# ---------------------------------------------------------------------------

def _close(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return math.isclose(a, b, rel_tol=TOL, abs_tol=TOL)


def _block_rules(name: str, b: dict[str, Any], continuous: bool) -> list[Issue]:
    issues: list[Issue] = []
    tp, fp, fn, tn = b["tp"], b["fp"], b["fn"], b["tn"]
    if b["support_pos"] != tp + fn:
        issues.append(Issue(f"{name}.support_pos", f"phải bằng tp + fn = {tp + fn}"))
    if b["support_neg"] != fp + tn:
        issues.append(Issue(f"{name}.support_neg", f"phải bằng fp + tn = {fp + tn}"))
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    if recall is None:
        f1 = None
    elif precision is None or precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    fpr = fp / (fp + tn) if fp + tn else None
    for field, want in (("precision", precision), ("recall", recall), ("f1", f1), ("fpr", fpr)):
        if not _close(b[field], want):
            issues.append(Issue(f"{name}.{field}", f"khác công thức P-04 mục 7.1: phải là {want}, đang là {b[field]}"))
    if not continuous and b["pr_auc"] is not None:
        issues.append(Issue(f"{name}.pr_auc", "phương pháp cho điểm 0/1 không báo cáo PR-AUC (phải là null)"))
    if continuous and tp + fn > 0 and b["pr_auc"] is None:
        issues.append(Issue(f"{name}.pr_auc", "có nhãn dương nên phải có PR-AUC"))
    if tp + fn == 0 and b["pr_auc"] is not None:
        issues.append(Issue(f"{name}.pr_auc", "không có nhãn dương nên PR-AUC phải là null"))
    return issues


def _metrics_rules(m: dict[str, Any]) -> list[Issue]:
    issues: list[Issue] = []
    continuous = m["method"] in CONTINUOUS_METHODS
    if continuous and m["seed"] is None:
        issues.append(Issue("seed", f"phương pháp {m['method']} phải có seed"))
    if not continuous and m["seed"] is not None:
        issues.append(Issue("seed", f"phương pháp {m['method']} không có seed (phải là null)"))
    if continuous and m["threshold_contract"] is None:
        issues.append(Issue("threshold_contract", f"phương pháp {m['method']} phải có τ_c"))
    if not continuous and m["threshold_contract"] is not None:
        issues.append(Issue("threshold_contract", f"phương pháp {m['method']} không có τ_c (phải là null)"))
    uses_v2 = m["method"] in V2_METHODS or any(f in m for f in V2_METRIC_FIELDS)
    if uses_v2 and m.get("schema_version", "metrics-v2") != "metrics-v2":
        issues.append(Issue("schema_version", "bản ghi dùng phương pháp hay trường của v2 phải ghi metrics-v2"))
    for name in BLOCKS:
        issues += _block_rules(name, m[name], continuous)
    by_kind = m.get("by_call_kind") or {}
    for kind, b in by_kind.items():
        issues += _block_rules(f"by_call_kind.{kind}", b, continuous)
    if by_kind:
        cand = m["statement_candidates"]
        for field in ("tp", "fp", "fn", "tn"):
            total = sum(b[field] for b in by_kind.values())
            if total != cand[field]:
                issues.append(Issue(f"by_call_kind", f"tổng {field} = {total} khác statement_candidates.{field} = {cand[field]}"))
    for op, b in (m.get("by_arith_op") or {}).items():
        issues += _block_rules(f"by_arith_op.{op}", b, continuous)
        for field in ("tp", "fp", "fn", "tn"):
            if b[field] > m["statement_candidates"][field]:
                issues.append(Issue(f"by_arith_op.{op}.{field}", "khối theo phép là tập con của tập ứng viên"))
    stmt, cand = m["statement"], m["statement_candidates"]
    for field in ("tp", "fp", "fn", "tn"):
        if cand[field] > stmt[field]:
            issues.append(Issue(f"statement_candidates.{field}", f"tập ứng viên là tập con nên không thể lớn hơn statement.{field}"))
    return issues


def validate_metrics(record: Any) -> list[Issue]:
    """Lỗi của một bản ghi chỉ số; rỗng nghĩa là hợp lệ."""
    issues = _schema_issues(record, METRICS_SCHEMA)
    return issues or sorted(set(_metrics_rules(record)), key=lambda i: (i.path, i.message))


# ---------------------------------------------------------------------------
# Dòng lệnh
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Kiểm tra tệp dự đoán (prediction-v2) hoặc chỉ số (metrics-v2).")
    sub = parser.add_subparsers(dest="kind", required=True)
    p = sub.add_parser("predictions", help="tệp .jsonl, mỗi dòng một dự đoán")
    p.add_argument("files", nargs="+")
    p.add_argument("--graphs", help="tệp đồ thị graph-v1 tương ứng, để kiểm tra phủ đủ nút câu lệnh")
    m = sub.add_parser("metrics", help="tệp .json, một bản ghi chỉ số")
    m.add_argument("files", nargs="+")
    parser.add_argument("--show", type=int, default=20, help="số lỗi tối đa in ra cho mỗi tệp")
    args = parser.parse_args(argv)

    total = 0
    for name in args.files:
        if args.kind == "predictions":
            issues = validate_predictions_jsonl(name, args.graphs)
            what = "dự đoán"
        else:
            issues = validate_metrics(json.loads(Path(name).read_text(encoding="utf-8")))
            what = "chỉ số"
        total += len(issues)
        print(f"[{'OK' if not issues else 'LỖI'}] {name}: {what}, {len(issues)} lỗi")
        for issue in issues[: args.show]:
            print(f"    {issue}")
        if len(issues) > args.show:
            print(f"    … và {len(issues) - args.show} lỗi khác")
    return 0 if total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
