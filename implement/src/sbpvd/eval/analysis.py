"""Phân tích trên dự đoán của E4-main (việc I-04, phục vụ E-04 và E-05). Đặc tả: P-04 mục 6 (E4-break, E5-audit).

- ``neutral_fpr``: tỷ lệ cảnh báo nhầm trên nút neutral (nhãn 0) theo ``neutral_source`` của mẫu (E4-break);
  P/R/F1 theo ``call_kind`` đã có sẵn ở khối ``by_call_kind`` của ``metrics-v1`` (E-01);
- ``audit_metrics``: P/R/F1 trên tập con test đã chấm tay (D-07, D-09) bằng **nhãn chấm tay**, đặt cạnh P/R/F1 trên
  **nhãn tự động của cùng tập con** (E5-audit). Nhãn chấm tay chỉ dùng để báo cáo, không chỉnh mô hình hay ngưỡng
  (P-04 mục 5.2, ý 5);
- ``error_samples``: lấy mẫu cảnh báo nhầm (FP) và bỏ sót (FN) với seed cố định cho E-05, mỗi mẫu kèm span, đoạn
  mã, nhãn tự động, nhãn chấm tay (nếu có) và điểm.
"""

from __future__ import annotations

import csv
import json
import random
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable, Sequence

from sbpvd.eval.metrics import block, f1_score

NEUTRAL_SOURCES = ("unguarded_in_sbp_contract", "contract_without_sbp")


def neutral_sources(sample_paths: Iterable[Path], wanted: set[str]) -> dict[str, str | None]:
    """sample_id → ``neutral_source`` cho các mẫu trong ``wanted`` (đọc theo luồng)."""
    out: dict[str, str | None] = {}
    for path in sample_paths:
        if not Path(path).exists():
            continue
        with open(path, encoding="utf-8") as f:
            for line in f:
                i = line.find('"sample_id": "')
                if i < 0:
                    continue
                sid = line[i + 14:line.index('"', i + 14)]
                if sid in wanted:
                    out[sid] = json.loads(line).get("neutral_source")
    return out


def node_table(graphs: Iterable[dict]) -> dict[tuple[str, int], dict[str, Any]]:
    """(graph_id, node_id) → thông tin nút không ảo cần cho phân tích."""
    out = {}
    for g in graphs:
        for n in g["nodes"]:
            if n["virtual"]:
                continue
            out[(g["graph_id"], n["id"])] = {"label": n["label"], "call_kind": n["call_kind"], "span": n["span"],
                                             "sample_id": g.get("sample_id") or g["graph_id"],
                                             "file_path": g["file_path"], "contract": g["contract"],
                                             "function": g.get("function"), "function_src": g.get("function_src"),
                                             "graph_id": g["graph_id"]}
    return out


def neutral_fpr(preds: Iterable[dict], nodes: dict[tuple[str, int], dict[str, Any]],
                source_of: dict[str, str | None]) -> dict[str, dict[str, Any]]:
    """FP / số nút nhãn 0 theo ``neutral_source`` (mẫu ``stripped`` có ``neutral_source = null``: nhóm ``stripped``)."""
    fp: dict[str, int] = defaultdict(int)
    neg: dict[str, int] = defaultdict(int)
    for p in preds:
        n = nodes[(p["graph_id"], p["node_id"])]
        if n["label"] != 0:
            continue
        key = source_of.get(n["sample_id"], "unknown") or "stripped"
        neg[key] += 1
        fp[key] += int(p["pred"])
    return {k: {"fp": fp[k], "negatives": neg[k], "fpr": fp[k] / neg[k] if neg[k] else None} for k in sorted(neg)}


def read_audit(path: Path) -> dict[tuple[str, int], dict[str, str]]:
    """Bảng chấm tay đã phân xử (D-07): (graph_id, node_id) → dòng. Cột cần: ``graph_id``, ``node_id``,
    ``manual_label`` (0, 1, hoặc rỗng nếu loại khỏi phép tính), ``category``."""
    out = {}
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            out[(row["graph_id"], int(row["node_id"]))] = row
    return out


def audit_metrics(preds: Iterable[dict], nodes: dict[tuple[str, int], dict[str, Any]],
                  audit: dict[tuple[str, int], dict[str, str]]) -> dict[str, Any]:
    """P/R/F1 trên tập con đã chấm tay: theo nhãn chấm tay và theo nhãn tự động của cùng tập con."""
    auto_y, manual_y, pred = [], [], []
    for p in preds:
        key = (p["graph_id"], p["node_id"])
        row = audit.get(key)
        if row is None or row.get("manual_label", "") == "":
            continue
        auto_y.append(int(nodes[key]["label"]))
        manual_y.append(int(row["manual_label"]))
        pred.append(int(p["pred"]))
    if not pred:
        return {"nodes": 0}
    auto, manual = block(auto_y, pred, None), block(manual_y, pred, None)
    return {"nodes": len(pred), "auto": auto, "manual": manual,
            "f1_diff_manual_minus_auto": (manual["f1"] - auto["f1"])
            if manual["f1"] is not None and auto["f1"] is not None else None}


def _lf_lines(data: bytes) -> list[str]:
    """Tách dòng theo LF, giống cách ``span`` đếm dòng (``count(b"\\n") + 1``), và bỏ CR ở cuối mỗi dòng.

    Không dùng ``str.splitlines()`` hay ``read_text()``: chúng coi cả CR đứng riêng là xuống dòng, nên với tệp xuống
    dòng bằng CR CR LF (có trong dữ liệu thật) số dòng lệch dần và đoạn mã rơi vào dòng khác."""
    return [x.rstrip("\r") for x in data.decode("utf-8", errors="replace").split("\n")]


def _snippet(root: Path, node: dict[str, Any], span: dict[str, int], resolver=None, context: int = 0) -> str:
    """Các dòng của câu lệnh trong **tệp chứa hàm** (``graph_source``): ``span`` tính trên tệp đó, có thể khác
    ``file_path`` khi hàm nằm trong tệp được import. Không đọc được (ví dụ dữ liệu giả) thì trả về chuỗi rỗng."""
    from sbpvd.eval.graph_source import SourceResolver

    try:
        src = (resolver or SourceResolver(root))({"graph_id": node["graph_id"], "file_path": node["file_path"],
                                                  "function_src": node["function_src"]})
        lines = _lf_lines(src.path.read_bytes())
    except Exception:  # noqa: BLE001 - tệp không có (dữ liệu giả) hoặc không dựng được đơn vị biên dịch
        return ""
    a = max(span["start_line"] - 1 - context, 0)
    b = min(span["end_line"] + context, len(lines))
    return "\n".join(lines[a:b])


FUNCTION_MAX_LINES = 200  # mã của cả hàm trong mẫu lỗi: cắt bớt hàm quá dài


def _function_code(root: Path, node: dict[str, Any], resolver) -> tuple[int | None, str]:
    """(dòng đầu, mã của cả hàm) theo ``function_src`` trên **tệp chứa hàm**, để người phân loại nguyên nhân (E-05)
    đọc được ngữ cảnh. Không đọc được (dữ liệu giả, thiếu tệp) thì trả về ``(None, "")``."""
    try:
        start, length, _ = (int(x) for x in node["function_src"].split(":"))
        src = resolver({"graph_id": node["graph_id"], "file_path": node["file_path"],
                        "function_src": node["function_src"]})
        data = src.path.read_bytes()
    except Exception:  # noqa: BLE001 - giống _snippet
        return None, ""
    lines = _lf_lines(data[start:start + length])
    if len(lines) > FUNCTION_MAX_LINES:
        lines = lines[:FUNCTION_MAX_LINES] + [f"// … (cắt bớt: hàm dài {len(lines)} dòng)"]
    return data[:start].count(b"\n") + 1, "\n".join(lines)


def error_samples(preds: Sequence[dict], nodes: dict[tuple[str, int], dict[str, Any]], *, method: str, k: int = 30,
                  seed: int = 0, root: Path, audit: dict[tuple[str, int], dict[str, str]] | None = None,
                  source_of: dict[str, str | None] | None = None) -> list[dict[str, Any]]:
    """Tối đa ``k`` FP và ``k`` FN, lấy ngẫu nhiên có seed sau khi sắp theo (graph_id, node_id)."""
    fps, fns = [], []
    for p in sorted(preds, key=lambda p: (p["graph_id"], p["node_id"])):
        n = nodes[(p["graph_id"], p["node_id"])]
        if p["pred"] == 1 and n["label"] == 0:
            fps.append(p)
        elif p["pred"] == 0 and n["label"] == 1:
            fns.append(p)
    from sbpvd.eval.graph_source import SourceResolver

    resolver = SourceResolver(root)
    out = []
    for kind, pool in (("FP", fps), ("FN", fns)):
        rng = random.Random(f"{seed}:{method}:{kind}")
        chosen = sorted(rng.sample(range(len(pool)), min(k, len(pool))))
        for i in chosen:
            p = pool[i]
            key = (p["graph_id"], p["node_id"])
            n = nodes[key]
            a = (audit or {}).get(key)
            fn_line, fn_code = _function_code(root, n, resolver)
            out.append({"method": method, "run_id": p["run_id"], "kind": kind, "graph_id": key[0], "node_id": key[1],
                        "sample_id": n["sample_id"], "file_path": n["file_path"], "contract": n["contract"],
                        "function": n["function"], "span": n["span"], "call_kind": n["call_kind"],
                        "neutral_source": (source_of or {}).get(n["sample_id"]), "auto_label": n["label"],
                        "manual_label": (a or {}).get("manual_label"), "audit_category": (a or {}).get("category"),
                        "score": p["score"], "threshold": p["threshold"],
                        "code": _snippet(root, n, n["span"], resolver),
                        "function_start_line": fn_line, "function_code": fn_code,
                        "cause": None})  # E-05: tác tử AI điền nguyên nhân theo tiêu chí của E-05
    return out


__all__ = ["neutral_sources", "node_table", "neutral_fpr", "read_audit", "audit_metrics", "error_samples",
           "f1_score", "NEUTRAL_SOURCES"]
