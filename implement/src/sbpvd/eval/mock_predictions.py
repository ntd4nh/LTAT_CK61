"""Sinh dự đoán giả theo ``prediction-v1`` (việc S-03).

Dùng để bộ đánh giá (E-01), demo (I-03) và các tích hợp (I-01) chạy thử khi chưa có mô hình thật. Dự đoán
được sinh cho đúng các nút câu lệnh của một tệp đồ thị ``graph-v1`` (ví dụ đồ thị giả của S-02):

- phương pháp có điểm liên tục (``ssgnn``, ``b2``, ``b3``): điểm ngẫu nhiên nhưng có liên hệ với nhãn, để
  chỉ số không tầm thường; nút nhãn 1 thường có điểm cao, nút có lời gọi ra ngoài có điểm trung bình;
- ``b0a``: luật "mọi lời gọi ra ngoài" (điểm 1 nếu ``call_kind`` khác null), đúng như P-04 mục 3.2;
- ``b0b``, ``b1``: điểm 0/1 ngẫu nhiên trên tập ứng viên, chỉ để có dữ liệu đúng định dạng.

Tất định theo ``seed``. Không đọc nhãn để làm gì khác ngoài tạo điểm giả: đây không phải mô hình.

Dùng (trong ``implement/``)::

    python -m sbpvd.graph.mock                       # tạo data/mock/graphs.jsonl (S-02) nếu chưa có
    python -m sbpvd.eval.mock_predictions            # tạo data/mock/predictions.jsonl
    python -m sbpvd.eval.validate predictions data/mock/predictions.jsonl --graphs data/mock/graphs.jsonl
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any, Iterable

from sbpvd.eval.validate import BINARY_METHODS, CONTINUOUS_METHODS, NOMINAL_THRESHOLD

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_GRAPHS = "data/mock/graphs.jsonl"
DEFAULT_OUT = "data/mock/predictions.jsonl"


def _score(rng: random.Random, label: int, call_kind: str | None) -> float:
    if label == 1:
        base = rng.betavariate(5, 2)
    elif call_kind:
        base = rng.betavariate(2, 3)
    else:
        base = rng.betavariate(1, 6)
    return round(base, 6)


def mock_predictions(graphs: Iterable[dict[str, Any]], *, method: str = "ssgnn", seed: int = 0,
                     run_id: str | None = None, threshold: float = 0.5) -> list[dict[str, Any]]:
    """Một dự đoán cho mỗi nút câu lệnh (không ảo) của ``graphs``, theo thứ tự đồ thị rồi ``id``."""
    if method not in CONTINUOUS_METHODS | BINARY_METHODS:
        raise ValueError(f"method {method!r} không hợp lệ")
    rng = random.Random(seed)
    continuous = method in CONTINUOUS_METHODS
    if not continuous:
        threshold = NOMINAL_THRESHOLD
    run_id = run_id or f"mock-{method}-s{seed}"
    rows = []
    for g in graphs:
        for n in g["nodes"]:
            if n["virtual"]:
                continue
            if continuous:
                score = _score(rng, n["label"], n["call_kind"])
            elif method == "b0a":
                score = float(n["call_kind"] is not None)
            else:
                score = float(n["call_kind"] is not None and rng.random() < 0.5)
            rows.append({
                "schema_version": "prediction-v1", "run_id": run_id, "method": method,
                "seed": seed if continuous else None, "graph_id": g["graph_id"], "node_id": n["id"],
                "file_path": g["file_path"], "contract": g["contract"], "span": n["span"],
                "score": score, "pred": int(score >= threshold), "threshold": threshold,
            })
    return rows


def write_jsonl(rows: Iterable[dict[str, Any]], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    return path


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Sinh dự đoán giả prediction-v1 (S-03).")
    parser.add_argument("--graphs", default=DEFAULT_GRAPHS, help=f"tệp đồ thị graph-v1 (mặc định {DEFAULT_GRAPHS})")
    parser.add_argument("--method", default="ssgnn", choices=sorted(CONTINUOUS_METHODS | BINARY_METHODS))
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--threshold", type=float, default=0.5, help="τ cho phương pháp có điểm liên tục")
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--out", default=DEFAULT_OUT, help=f"tệp ra (mặc định {DEFAULT_OUT})")
    args = parser.parse_args(argv)
    graphs_path = Path(args.graphs) if Path(args.graphs).is_absolute() else ROOT / args.graphs
    if not graphs_path.exists():
        print(f"Không thấy {graphs_path}. Tạo đồ thị giả trước: python -m sbpvd.graph.mock")
        return 1
    with open(graphs_path, encoding="utf-8") as f:
        graphs = [json.loads(line) for line in f if line.strip()]
    rows = mock_predictions(graphs, method=args.method, seed=args.seed, run_id=args.run_id, threshold=args.threshold)
    out = Path(args.out) if Path(args.out).is_absolute() else ROOT / args.out
    write_jsonl(rows, out)
    print(f"Đã ghi {len(rows)} dự đoán ({args.method}) cho {len(graphs)} đồ thị vào {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
