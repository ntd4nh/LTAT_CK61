"""Baseline B0 không học máy (việc E-02). Định nghĩa: đặc tả P-04 mục 3.2 và 8.3.

- **B0a** (mọi lời gọi ra ngoài): ``p(v) = 1`` nếu nút có ``call_kind`` khác null, ngược lại 0. ``call_kind`` do bộ
  nhận diện lời gọi của D-05 (``sbpvd.data.calls``) tính và G-04 ghi vào đồ thị cho **mọi** câu lệnh.
- **B0b** (lời gọi rồi ghi trạng thái): ``p(v) = 1`` nếu nút có ``call_kind`` khác null **và** có đường đi trên CFG,
  theo chiều gốc của cạnh và gồm ít nhất một cạnh, từ v tới một nút có ``writes_state = true``; ngược lại 0. Vì cần
  ít nhất một cạnh, chính câu lệnh gọi ra ngoài có ghi trạng thái chỉ được tính khi nó nằm trên một vòng.

- **B0-io** (X-04, ``overflow-label-spec.md`` mục 10): ``p(v) = 1`` nếu nút có phép số học thô (``arith_ops`` của
  ``graph-v2`` khác rỗng), ngược lại 0. Đây là mốc của nguy cơ học tắt "có phép số học thì nhãn 1": trên tập ứng viên
  của tràn số, B0-io báo mọi nút, nên recall bằng 1 và precision bằng tỷ lệ nhãn 1 của tập ứng viên.

Đầu ra ``prediction-v1`` (S-03): ``method`` = ``b0a`` | ``b0b``, ``seed = null``, ``threshold = 0.5`` (danh nghĩa,
P-04 mục 3.2), ``score = pred`` ∈ {0, 1}. Mọi nút câu lệnh không ảo đều có một dòng, theo thứ tự đồ thị rồi ``id``.
B0-io ghi ``prediction-v2`` (phương pháp ``b0io`` chỉ có từ v2) và chỉ nhận đồ thị ``graph-v2``.

Dùng (trong ``implement/``)::

    python -m sbpvd.eval.heuristic_baseline data/splits/val.jsonl --out runs/b0-val --eval-split val
    python -m sbpvd.eval.heuristic_baseline tests/fixtures/... --method b0b --out runs/b0-x

``--eval-split`` chỉ nhận ``train`` hoặc ``val``: chỉ số trên test của B0 chỉ được tính trong lệnh chạy chính thức
``sbpvd.scripts.run_full`` (P-04 mục 5.2), bằng hàm ``predict`` của module này.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable, Iterator

METHODS = ("b0a", "b0b", "b0io")
REENTRANCY_METHODS = ("b0a", "b0b")
THRESHOLD = 0.5
ROOT = Path(__file__).resolve().parents[3]


def nodes_reaching_state_write(graph: dict[str, Any]) -> set[int]:
    """Các nút v có đường đi ≥ 1 cạnh (theo chiều gốc) tới một nút ``writes_state = true``.

    Duyệt ngược từ mọi nút ghi trạng thái: tiền bối trực tiếp của một nút ghi trạng thái, hoặc của một nút đã thuộc
    tập, cũng thuộc tập."""
    preds: dict[int, list[int]] = defaultdict(list)
    for src, dst, _ in graph["edges"]:
        preds[dst].append(src)
    writers = [n["id"] for n in graph["nodes"] if n.get("writes_state")]
    reach: set[int] = set()
    stack = list(writers)
    expanded: set[int] = set()
    while stack:
        u = stack.pop()
        if u in expanded:
            continue
        expanded.add(u)
        for p in preds.get(u, ()):
            if p not in reach:
                reach.add(p)
            stack.append(p)
    return reach


def node_scores(graph: dict[str, Any], method: str) -> dict[int, int]:
    """{id nút câu lệnh không ảo: 0 hoặc 1} theo B0a, B0b hoặc B0-io."""
    if method not in METHODS:
        raise ValueError(f"method {method!r} không thuộc {METHODS}")
    if method == "b0io":
        if graph.get("schema_version") != "graph-v2":
            raise ValueError(f"b0io cần graph-v2 (có arith_ops), gặp {graph.get('schema_version')!r}")
        return {n["id"]: int(bool(n["arith_ops"])) for n in graph["nodes"] if not n["virtual"]}
    reach = nodes_reaching_state_write(graph) if method == "b0b" else set()
    out = {}
    for n in graph["nodes"]:
        if n["virtual"]:
            continue
        has_call = n.get("call_kind") is not None
        out[n["id"]] = int(has_call and (method == "b0a" or n["id"] in reach))
    return out


def predict(graphs: Iterable[dict[str, Any]], method: str, run_id: str) -> Iterator[dict[str, Any]]:
    """Dòng ``prediction-v1`` cho mọi nút câu lệnh không ảo, theo thứ tự đầu vào."""
    for g in graphs:
        scores = node_scores(g, method)
        for n in g["nodes"]:
            if n["virtual"]:
                continue
            s = scores[n["id"]]
            yield {"schema_version": "prediction-v2" if method == "b0io" else "prediction-v1",
                   "run_id": run_id, "method": method, "seed": None,
                   "graph_id": g["graph_id"], "node_id": n["id"], "file_path": g["file_path"],
                   "contract": g["contract"], "span": n["span"], "score": float(s), "pred": s,
                   "threshold": THRESHOLD}


def iter_graphs(paths: Iterable[str | Path]) -> Iterator[dict[str, Any]]:
    for path in paths:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    yield json.loads(line)


def write_predictions(paths: list[Path], method: str, run_id: str, out: Path) -> int:
    """Ghi tệp dự đoán (qua validator ``prediction-v1``, kể cả phủ đủ nút); trả về số dòng."""
    from sbpvd.eval.validate import validate_predictions_jsonl

    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    n = 0
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            for row in predict(iter_graphs(paths), method, run_id):
                f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
                n += 1
        # Một tệp đồ thị: validator kiểm tra cả việc phủ đủ nút. Nhiều tệp: kiểm tra schema, rồi đếm số nút.
        issues = validate_predictions_jsonl(tmp, paths[0] if len(paths) == 1 else None)
        expected = sum(1 for g in iter_graphs(paths) for node in g["nodes"] if not node["virtual"])
        if issues or n != expected:
            raise ValueError(f"dự đoán {method} không hợp lệ: {n} dòng / {expected} nút; {issues[:3]}")
        os.replace(tmp, out)
    finally:
        if tmp.exists():
            tmp.unlink()
    return n


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Baseline B0a, B0b bằng luật (E-02), B0-io (X-04).")
    parser.add_argument("graphs", nargs="+", help="tệp .jsonl đồ thị graph-v1 (b0io: graph-v2)")
    parser.add_argument("--method", nargs="+", choices=METHODS, default=list(REENTRANCY_METHODS))
    parser.add_argument("--out", required=True, help="thư mục ra; mỗi phương pháp ghi <out>/<method>/predictions.jsonl")
    parser.add_argument("--run-id-prefix", default="b0", help="run_id = <tiền tố>-<method>-<tên tệp đồ thị đầu>")
    parser.add_argument("--eval-split", choices=("train", "val"),
                        help="tính chỉ số E-01 trên tập này và ghi metrics.json, metrics.md (test chỉ qua run_full)")
    args = parser.parse_args(argv)
    resolve = lambda p: Path(p) if Path(p).is_absolute() else ROOT / p  # noqa: E731
    paths = [resolve(p) for p in args.graphs]
    out_dir = resolve(args.out)
    try:
        for method in args.method:
            run_id = f"{args.run_id_prefix}-{method}-{paths[0].stem}"
            pred_path = out_dir / method / "predictions.jsonl"
            n = write_predictions(paths, method, run_id, pred_path)
            line = f"{method}: {n} dự đoán (qua validator prediction-v1) → {pred_path}"
            if args.eval_split:
                from sbpvd.eval import metrics as E

                graphs = list(iter_graphs(paths))
                metrics, warnings = E.evaluate(E.read_jsonl(pred_path), graphs, split=args.eval_split)
                (pred_path.parent / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n",
                                                               encoding="utf-8")
                (pred_path.parent / "metrics.md").write_text(E.to_markdown(metrics, warnings), encoding="utf-8")
                st = metrics["statement"]
                line += f"; {args.eval_split}: P {st['precision']}, R {st['recall']}, F1 {st['f1']}"
            print(line)
    except (ValueError, OSError) as exc:
        print(f"[LỖI] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
