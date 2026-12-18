"""Đo nguy cơ học tắt của dữ liệu tràn số (việc X-04; ``overflow-label-spec.md`` mục 10). Chạy trước khi huấn luyện,
chỉ trên train và validation, không đọc test.

Ba dấu vết có thể lộ nhãn, đo trên **đầu vào của mô hình** (token ``types``/``values``/``parent`` của nút, tên biến đã
trừu tượng hóa thành ``LOCAL_VAR``, ``STATE_VAR``, ``PARAM``…), chỉ trong tập ứng viên (nút có ``arith_ops``):

- ``paren``: nút có ``TupleExpression`` (ngoặc). Bản gỡ thêm ngoặc ở một số chỗ (mục 4.1);
- ``cast``: nút có phép ép kiểu sang kiểu cơ bản (``FunctionCall`` ``typeConversion`` với con
  ``ElementaryTypeNameExpression``). Bản gỡ thêm ``T(L)`` khi L hẹp hơn T;
- ``self_assign``: câu lệnh dạng ``x = x op y`` (``Assignment`` ``=`` có vế phải là ``BinaryOperation`` ``+``, ``-``,
  ``*`` mà toán hạng trái trùng vế trái theo token). ``a.add(b)`` gán lại vào ``a`` cho đúng dạng này, trong khi mã
  viết tay hay dùng ``x += y``.

Với mỗi dấu vết: tỷ lệ ở nút nhãn 1 và ở nút ứng viên nhãn 0. Thêm F1 trên tập ứng viên của luật "``self_assign`` thì
nhãn 1". Luật chốt trước (mục 10): F1 ≥ 0,9 trên validation thì báo cáo phải ghi rõ nhãn gần như suy được từ dạng
câu lệnh.

Dùng (trong ``implement/``)::

    python -m sbpvd.eval.io_shortcuts data/splits-io/train.jsonl data/splits-io/val.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable

TRACES = ("paren", "cast", "self_assign")
ARITH = ("+", "-", "*")
RULE_LIMIT = 0.9


def _children(parent: list[int]) -> list[list[int]]:
    kids: list[list[int]] = [[] for _ in parent]
    for i, p in enumerate(parent):
        if p >= 0:
            kids[p].append(i)
    return kids


def _subtree(i: int, kids: list[list[int]], types: list[str], values: list[str]) -> tuple:
    return (types[i], values[i], tuple(_subtree(c, kids, types, values) for c in kids[i]))


def traces(ast: dict[str, list]) -> dict[str, bool]:
    """Ba dấu vết của một nút (``ast`` của ``graph-v1``/``graph-v2``)."""
    types, values, parent = ast["types"], ast["values"], ast["parent"]
    kids = _children(parent)
    cast = any(t == "FunctionCall" and values[i] == "typeConversion"
               and any(types[c] == "ElementaryTypeNameExpression" for c in kids[i]) for i, t in enumerate(types))
    self_assign = False
    for i, t in enumerate(types):
        if t != "Assignment" or values[i] != "=" or len(kids[i]) != 2:
            continue
        lhs, rhs = kids[i]
        if types[rhs] == "BinaryOperation" and values[rhs] in ARITH and kids[rhs] \
                and _subtree(lhs, kids, types, values) == _subtree(kids[rhs][0], kids, types, values):
            self_assign = True
            break
    return {"paren": "TupleExpression" in types, "cast": cast, "self_assign": self_assign}


def measure(graphs: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Tỷ lệ mỗi dấu vết ở nút nhãn 1 / nút ứng viên nhãn 0, và luật ``self_assign`` trên tập ứng viên."""
    n = {1: 0, 0: 0}
    hit = {t: {1: 0, 0: 0} for t in TRACES}
    graphs_n = 0
    for g in graphs:
        graphs_n += 1
        for node in g["nodes"]:
            if node["virtual"] or not node.get("arith_ops"):
                continue
            y = int(node["label"])
            n[y] += 1
            for t, v in traces(node["ast"]).items():
                hit[t][y] += int(v)
    tp, fp = hit["self_assign"][1], hit["self_assign"][0]
    fn = n[1] - tp
    f1 = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None
    rate = lambda a, b: round(a / b, 4) if b else None  # noqa: E731
    return {"graphs": graphs_n, "candidates": n[1] + n[0], "positives": n[1], "negatives": n[0],
            "traces": {t: {"label1": rate(hit[t][1], n[1]), "label0": rate(hit[t][0], n[0]),
                           "count1": hit[t][1], "count0": hit[t][0]} for t in TRACES},
            "self_assign_rule": {"tp": tp, "fp": fp, "fn": fn,
                                 "precision": rate(tp, tp + fp), "recall": rate(tp, tp + fn),
                                 "f1": round(f1, 4) if f1 is not None else None}}


def verdict(val: dict[str, Any]) -> str:
    f1 = val["self_assign_rule"]["f1"]
    if f1 is not None and f1 >= RULE_LIMIT:
        return (f"Luật «x = x op y» đạt F1 {f1} ≥ {RULE_LIMIT} trên tập ứng viên của validation: nhãn gần như suy được "
                "từ dạng câu lệnh, mọi kết quả mô hình phải đọc kèm cảnh báo này (overflow-label-spec.md mục 10).")
    return (f"Luật «x = x op y» đạt F1 {f1} < {RULE_LIMIT} trên tập ứng viên của validation: dạng câu lệnh một mình "
            "chưa suy ra được nhãn.")


def _iter(path: Path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Đo dấu vết học tắt trên train/val của tràn số (X-04, mục 10).")
    ap.add_argument("train")
    ap.add_argument("val")
    args = ap.parse_args(argv)
    out = {"train": measure(_iter(Path(args.train))), "val": measure(_iter(Path(args.val)))}
    out["verdict"] = verdict(out["val"])
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
