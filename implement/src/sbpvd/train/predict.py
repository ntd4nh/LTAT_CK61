"""Xuất dự đoán ``prediction-v1`` từ checkpoint và tệp đồ thị (việc M-04). Đặc tả: P-04 mục 2, 4.3 và 8.2.

Từ một checkpoint ``checkpoint-v1`` (M-03) và một tệp đồ thị ``graph-v1``, ghi một tệp JSONL: mỗi dòng là một nút
câu lệnh **không ảo**, theo thứ tự đồ thị trong tệp rồi theo ``id`` nút:

- ``run_id``, ``method``, ``seed`` lấy từ checkpoint. ``method`` thuộc tập của ``prediction-v1`` (``ssgnn``, ``b2``,
  ``b3``); run X-01 (``rq3-gcn``...) ghi họ mô hình (``variant``, tức ``b2``), còn tên ``rq3-…`` nằm trong checkpoint,
  ``summary.json`` và registry, nên schema không đổi;
- ``graph_id``, ``node_id``, ``file_path``, ``contract``, ``span`` lấy từ đồ thị;
- ``score`` = σ(logit) ∈ [0, 1]; ``threshold`` = τ đã chọn trên validation và lưu trong checkpoint;
  ``pred`` = 1[score ≥ τ].

Tệp dự đoán không chứa nhãn gốc (P-04 mục 8.2). Điểm được tính bằng đúng hàm ``score_items`` và cùng kích thước
lô mà M-03 dùng để chọn τ, nên dự đoán lại trên validation ra đúng F1 đã ghi trong checkpoint, và chạy hai lần ra
cùng một tệp đến từng byte. Trước khi ghi, toàn bộ đầu ra được kiểm tra bằng validator của S-03 (kể cả phủ đủ mọi
nút câu lệnh của tệp đồ thị); không qua thì không ghi tệp.

Dùng (trong ``implement/``)::

    python -m sbpvd.train.predict --checkpoint runs/<run_id>/checkpoint.pt --graphs data/graphs/test.jsonl
    python -m sbpvd.train.predict --checkpoint ... --graphs ... --out runs/<run_id>/pred-test.jsonl --vocab runs/<run_id>/vocab.json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path
from typing import Any, Iterable, Iterator, Sequence

import torch

from sbpvd.eval.validate import CONTINUOUS_METHODS, validate_predictions_jsonl
from sbpvd.features.vocab import Vocabs
from sbpvd.models.ssgnn import SSGNN
from sbpvd.train import train as TR
from sbpvd.train.packed import iter_jsonl

ROOT = TR.ROOT
SCHEMA_VERSION = "prediction-v1"
CHUNK_BATCHES = 32  # số lô tensor hóa một lần; cắt theo bội số của batch_size để ranh giới lô không đổi


class PredictError(ValueError):
    """Không tạo được dự đoán hợp lệ (đồ thị sai schema, điểm không hữu hạn, đầu ra không qua validator)."""


def iter_predictions(model: SSGNN, vocabs: Vocabs, meta: dict[str, Any], graphs: Iterable[dict[str, Any]], *,
                     device: str = "cpu") -> Iterator[dict[str, Any]]:
    """Sinh từng dòng ``prediction-v1`` cho mọi nút câu lệnh không ảo của ``graphs``, theo thứ tự đầu vào."""
    batch_size = int(meta["config"]["train"]["batch_size"])
    tau = float(meta["threshold"])
    method = meta["method"] if meta["method"] in CONTINUOUS_METHODS else meta["config"]["model"]["variant"]
    common = {"schema_version": SCHEMA_VERSION, "run_id": meta["run_id"], "method": method,
              "seed": int(meta["seed"])}
    chunk: list[dict[str, Any]] = []
    for g in graphs:
        chunk.append(g)
        if len(chunk) == batch_size * CHUNK_BATCHES:
            yield from _score_chunk(model, vocabs, chunk, batch_size, tau, common, device)
            chunk = []
    if chunk:
        yield from _score_chunk(model, vocabs, chunk, batch_size, tau, common, device)


def _score_chunk(model: SSGNN, vocabs: Vocabs, graphs: Sequence[dict[str, Any]], batch_size: int, tau: float,
                 common: dict[str, Any], device: str) -> Iterator[dict[str, Any]]:
    try:
        data = TR.GraphSet.build(graphs, vocabs)
    except TR.TrainError as exc:
        raise PredictError(str(exc)) from exc
    probs = TR.score_items(model, data.items, batch_size, device)
    for g, p in zip(graphs, probs):
        for n in g["nodes"]:
            if n["virtual"]:
                continue
            score = float(p[n["id"]])
            if not math.isfinite(score):
                raise PredictError(f"đồ thị {g['graph_id']}, nút {n['id']}: điểm không hữu hạn ({score})")
            yield {**common, "graph_id": g["graph_id"], "node_id": n["id"], "file_path": g["file_path"],
                   "contract": g["contract"], "span": n["span"], "score": score, "pred": int(score >= tau),
                   "threshold": tau}


def predict(model: SSGNN, vocabs: Vocabs, meta: dict[str, Any], graphs: Iterable[dict[str, Any]], *,
            device: str = "cpu") -> list[dict[str, Any]]:
    return list(iter_predictions(model, vocabs, meta, graphs, device=device))


def dumps(row: dict[str, Any]) -> str:
    return json.dumps(row, ensure_ascii=False, separators=(",", ":"))


def default_out(checkpoint: Path, graphs_path: Path) -> Path:
    return checkpoint.parent / "predictions" / f"{graphs_path.stem}.jsonl"


def predict_file(checkpoint: str | Path, graphs_path: str | Path, out: str | Path | None = None, *,
                 vocab: str | Path | None = None, device: str = "cpu") -> tuple[Path, int]:
    """Đọc checkpoint và tệp đồ thị, ghi tệp dự đoán đã qua validator. Trả về (đường dẫn tệp, số dòng)."""
    checkpoint, graphs_path = Path(checkpoint), Path(graphs_path)
    vocabs = Vocabs.load(vocab) if vocab is not None else None
    model, vocabs, meta = TR.load_checkpoint(checkpoint, vocabs=vocabs, device=device)
    out = Path(out) if out is not None else default_out(checkpoint, graphs_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    count = 0
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            for row in iter_predictions(model, vocabs, meta, iter_jsonl(graphs_path), device=device):  # theo luồng
                f.write(dumps(row) + "\n")
                count += 1
        issues = validate_predictions_jsonl(tmp, graphs_path)
        if issues:
            shown = "; ".join(str(i) for i in issues[:5])
            raise PredictError(f"đầu ra không qua validator prediction-v1 ({len(issues)} lỗi): {shown}")
        os.replace(tmp, out)
    finally:
        if tmp.exists():
            tmp.unlink()
    return out, count


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Xuất dự đoán prediction-v1 từ checkpoint và tệp đồ thị (M-04).")
    parser.add_argument("--checkpoint", required=True, help="runs/<run_id>/checkpoint.pt (M-03)")
    parser.add_argument("--graphs", required=True, help="tệp .jsonl đồ thị graph-v1 cần dự đoán")
    parser.add_argument("--out", help="tệp ra (mặc định runs/<run_id>/predictions/<tên tệp đồ thị>.jsonl)")
    parser.add_argument("--vocab", help="từ vựng định dùng; khác hash từ vựng của checkpoint thì báo lỗi")
    parser.add_argument("--device", default="cpu", help="cpu | cuda")
    args = parser.parse_args(argv)
    resolve = lambda p: Path(p) if Path(p).is_absolute() else ROOT / p  # noqa: E731
    try:
        out, count = predict_file(resolve(args.checkpoint), resolve(args.graphs),
                                  resolve(args.out) if args.out else None,
                                  vocab=resolve(args.vocab) if args.vocab else None, device=args.device)
    except (ValueError, OSError) as exc:  # PredictError, CheckpointError, VocabError, JSON hỏng, thiếu tệp
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1
    print(f"Đã ghi {count} dự đoán (qua validator {SCHEMA_VERSION}) vào {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
