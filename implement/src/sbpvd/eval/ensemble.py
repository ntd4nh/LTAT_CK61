"""Gộp nhiều mô hình cùng loại bằng luật đa số (việc X-09; đặc tả: ``docs/specs/ensemble-protocol.md``).

Không huấn luyện: đọc tệp dự đoán đã có của từng mô hình thành viên, mỗi mô hình giữ ngưỡng τ_i chọn trên validation.
Câu lệnh bị báo khi quá nửa số mô hình báo. Điểm gộp là ``sigmoid(trung vị(logit(s_i) − logit(τ_i)))`` với ngưỡng
0,5: với số mô hình lẻ, điểm này vượt ngưỡng đúng khi đa số mô hình vượt ngưỡng của mình (kiểm lại ở mọi nút).

Module này không tính chỉ số và không đọc nhãn; chỉ ``run_full --x09`` được dùng nó trên test.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
from typing import Any, Iterable, Iterator, Sequence

THRESHOLD = 0.5
RULE = "majority-median-margin-v1"
# Điểm của mô hình là float32: số lớn nhất dưới 1 là 1 − 2^-24, nên chặn ở 1 − 2^-30 không làm hai điểm khác nhau
# thành bằng nhau.
_LO, _HI = 1e-300, 1.0 - 2.0 ** -30
_SAME = ("graph_id", "node_id", "file_path", "contract", "span")


class EnsembleError(ValueError):
    """Các tệp dự đoán không gộp được với nhau."""


def logit(p: float) -> float:
    p = min(max(p, _LO), _HI)
    return math.log(p) - math.log1p(-p)


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x)) if x >= 0 else math.exp(x) / (1.0 + math.exp(x))


def combine(scores: Sequence[float], thresholds: Sequence[float]) -> tuple[float, int]:
    """(điểm gộp, 0/1) của một câu lệnh. Số mô hình phải lẻ để luôn có đa số."""
    if len(scores) != len(thresholds) or len(scores) < 3 or len(scores) % 2 == 0:
        raise EnsembleError(f"cần một số lẻ mô hình, ít nhất 3, mỗi mô hình một ngưỡng (đang có {len(scores)} điểm, "
                            f"{len(thresholds)} ngưỡng)")
    margins = sorted(logit(s) - logit(t) for s, t in zip(scores, thresholds))
    score = sigmoid(margins[len(margins) // 2])
    vote = int(2 * sum(s >= t for s, t in zip(scores, thresholds)) > len(scores))
    if int(score >= THRESHOLD) != vote:
        raise EnsembleError(f"điểm gộp {score!r} không khớp luật đa số (điểm {list(scores)}, ngưỡng {list(thresholds)})")
    return score, vote


def definition(members: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Định nghĩa bộ gộp: luật và thành viên (``run_id``, ``seed``, ``checkpoint_path``, ``checkpoint_sha256``, ``threshold``)."""
    return {"format": "ensemble-v1", "rule": RULE, "threshold": THRESHOLD,
            "members": [{k: m[k] for k in ("run_id", "seed", "checkpoint_path", "checkpoint_sha256", "threshold")}
                        for m in members]}


def definition_hash(doc: dict[str, Any]) -> str:
    """Hash của phần quyết định kết quả: luật, ngưỡng, và sha256 checkpoint cùng τ của từng thành viên."""
    core = {"rule": doc["rule"], "threshold": doc["threshold"],
            "members": [[m["run_id"], m["checkpoint_sha256"], m["threshold"]] for m in doc["members"]]}
    return hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def combine_predictions(members: Sequence[Iterable[dict]], *, run_id: str, seed: int = 0) -> Iterator[dict[str, Any]]:
    """Gộp các luồng dự đoán (cùng tập nút, cùng thứ tự) thành một luồng ``prediction-v1``."""
    for i, rows in enumerate(zip(*members, strict=True), start=1):
        first = rows[0]
        for r in rows[1:]:
            if any(r.get(k) != first.get(k) for k in _SAME):
                raise EnsembleError(f"dòng {i}: các mô hình không cùng một câu lệnh ({first['graph_id']}:"
                                    f"{first['node_id']} và {r['graph_id']}:{r['node_id']})")
        if {r["method"] for r in rows} != {first["method"]}:
            raise EnsembleError(f"dòng {i}: các mô hình khác loại {sorted({r['method'] for r in rows})}")
        score, pred = combine([r["score"] for r in rows], [r["threshold"] for r in rows])
        yield {**first, "run_id": run_id, "seed": seed, "score": score, "pred": pred, "threshold": THRESHOLD}


def _stream(path: Path) -> Iterator[dict[str, Any]]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def combine_files(paths: Sequence[Path], out: Path, *, run_id: str, seed: int = 0) -> int:
    """Gộp các tệp dự đoán, ghi ``out`` nguyên khối. Trả về số dòng."""
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    count = 0
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            try:
                for row in combine_predictions([_stream(p) for p in paths], run_id=run_id, seed=seed):
                    f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
                    count += 1
            except ValueError as exc:
                if isinstance(exc, EnsembleError):
                    raise
                raise EnsembleError(f"các tệp dự đoán khác số dòng hoặc hỏng: {exc}") from None
        os.replace(tmp, out)
    finally:
        if tmp.exists():
            tmp.unlink()
    return count
