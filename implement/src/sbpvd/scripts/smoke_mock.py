"""Điểm tích hợp 1 trên dữ liệu giả (việc I-01): đồ thị giả (S-02) → từ vựng, tensor (G-05) → huấn luyện ngắn
(M-03) → dự đoán (M-04) → chỉ số (E-01).

Một lệnh chạy từ đầu đến ``metrics.json`` hợp lệ (qua validator ``metrics-v1`` của S-03)::

    python -m sbpvd.scripts.smoke_mock                       # ghi vào runs/smoke-mock/
    python -m sbpvd.scripts.smoke_mock --epochs 3 --out runs/smoke-mock-x --device cuda

Các bước (mọi bước đều dùng đúng API mà dữ liệu thật dùng):

1. sinh ``--count`` đồ thị giả bằng ``sbpvd.graph.mock.generate`` (tất định theo ``--seed``) và kiểm tra bằng
   validator ``graph-v1``;
2. chia theo thứ tự đồ thị 80/10/10 thành ``train``/``val``/``test``, ghi ``data/{train,val,test}.jsonl`` và một
   split manifest giả ``data/manifest.json`` (khóa ``samples`` như D-06), để huấn luyện chạy **có** kiểm tra split
   manifest như trên dữ liệu thật;
3. huấn luyện SS-GNN theo ``configs/model/ssgnn.yaml`` (lô 32 vì dữ liệu giả nhỏ) trong ``--epochs`` epoch (``train.train_model``), ghi thư mục
   run (``train.write_run``);
4. dự đoán trên ``test`` bằng ``train.predict.predict_file`` (tự chạy validator ``prediction-v1``);
5. tính chỉ số bằng ``eval.metrics.evaluate`` với τ_c lưu trong checkpoint, ghi ``metrics.json`` và ``metrics.md``.

Checkpoint ở ``<out>/checkpoint.pt`` (bản chép của checkpoint trong thư mục run) là **checkpoint mock** cho demo
I-03 dùng tạm trước khi có checkpoint thật của E-04. Đây là dữ liệu giả: chỉ số chỉ để kiểm tra luồng chạy, không
mang ý nghĩa thực nghiệm.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUT = "runs/smoke-mock"
SPLITS = ("train", "val", "test")


class SmokeError(RuntimeError):
    """Một bước của chuỗi tích hợp không cho kết quả hợp lệ."""


def split_mock(graphs: list[dict[str, Any]], ratios: tuple[float, float, float] = (0.8, 0.1, 0.1)
               ) -> dict[str, list[dict[str, Any]]]:
    """Chia theo thứ tự đồ thị (đồ thị giả độc lập nhau nên không cần gom nhóm như D-06)."""
    n = len(graphs)
    n_train = int(round(n * ratios[0]))
    n_val = int(round(n * ratios[1]))
    parts = {"train": graphs[:n_train], "val": graphs[n_train:n_train + n_val], "test": graphs[n_train + n_val:]}
    for name, part in parts.items():
        if not part:
            raise SmokeError(f"tập {name} rỗng: tăng --count (đang là {n})")
    if not any(n_["label"] == 1 for g in parts["train"] for n_ in g["nodes"]):
        raise SmokeError("tập train giả không có nhãn 1: đổi --seed hoặc tăng --count")
    return parts


MOCK_BATCH = 32  # lô khi chạy thử trên dữ liệu giả (cấu hình cũ cũng là 32)


def run(out: str | Path = DEFAULT_OUT, *, count: int = 200, seed: int = 0, epochs: int = 5, device: str = "cpu",
        config: str | Path = "configs/model/ssgnn.yaml", log=print) -> dict[str, Any]:
    from sbpvd.eval import metrics as E
    from sbpvd.eval.validate import validate_metrics
    from sbpvd.graph import mock
    from sbpvd.graph.validate import validate_records
    from sbpvd.models import ssgnn as S
    from sbpvd.train import predict as P
    from sbpvd.train import train as TR

    out = Path(out) if Path(out).is_absolute() else ROOT / out
    data_dir = out / "data"
    started = time.perf_counter()

    # 1. Đồ thị giả qua validator graph-v1.
    graphs = mock.generate(count, seed=seed)
    issues = validate_records(enumerate(graphs, start=1))
    if issues:
        raise SmokeError(f"đồ thị giả không qua validator graph-v1: {issues[:3]}")
    log(f"[1/5] {len(graphs)} đồ thị giả (seed {seed}) qua validator graph-v1")

    # 2. Chia tập, ghi tệp và split manifest giả.
    parts = split_mock(graphs)
    paths = {s: mock.write_jsonl(parts[s], data_dir / f"{s}.jsonl") for s in SPLITS}
    manifest = {"format": "split-v1", "note": "split manifest giả của smoke_mock (I-01), không phải data-v1",
                "samples": {g["sample_id"]: s for s in SPLITS for g in parts[s]}}
    manifest_path = data_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                             encoding="utf-8", newline="\n")
    split_map, manifest_hash = TR.load_split_manifest(manifest_path)
    log(f"[2/5] chia {', '.join(f'{s} {len(parts[s])}' for s in SPLITS)}; split manifest {manifest_path}")

    # 3. Huấn luyện ngắn có kiểm tra split manifest.
    cfg = S.load_config(config if Path(config).is_absolute() else ROOT / config)
    cfg.setdefault("train", {})["max_epochs"] = epochs
    cfg["train"]["seed"] = seed
    # 160 đồ thị train giả: lô 1024 của bài báo chỉ cho một bước tối ưu mỗi epoch, nên chạy thử dùng lô nhỏ [ĐX]
    cfg["train"]["batch_size"] = min(cfg["train"].get("batch_size", MOCK_BATCH), MOCK_BATCH)
    result = TR.train_model(TR.resolve_config(cfg), TR.read_graphs(paths["train"]), TR.read_graphs(paths["val"]),
                            split_manifest=split_map, manifest_hash=manifest_hash, run_id=f"smoke-mock-s{seed}",
                            device=device,
                            on_epoch=lambda r: log(f"      epoch {r['epoch']}: train_loss {r['train_loss']:.4f}, "
                                                   f"val_f1 {r['val_f1']:.4f}"))
    run_dir = out / "run"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    summary = TR.write_run(result, run_dir, train_path=paths["train"], val_path=paths["val"])
    ckpt = run_dir / "checkpoint.pt"
    shutil.copyfile(ckpt, out / "checkpoint.pt")
    log(f"[3/5] huấn luyện {summary['epochs_run']} epoch, epoch tốt nhất {summary['best_epoch']}, "
        f"τ = {summary['threshold']:.4f}, τ_c = {summary['threshold_contract']:.4f} → {ckpt}")

    # 4. Dự đoán trên test (tự chạy validator prediction-v1).
    pred_path, n_pred = P.predict_file(ckpt, paths["test"], run_dir / "predictions" / "test.jsonl", device=device)
    n_nodes = sum(1 for g in parts["test"] for n in g["nodes"] if not n["virtual"])
    if n_pred != n_nodes:
        raise SmokeError(f"số dự đoán {n_pred} khác số nút câu lệnh {n_nodes}")
    log(f"[4/5] {n_pred} dự đoán (= số nút câu lệnh của test) qua validator prediction-v1 → {pred_path}")

    # 5. Chỉ số (E-01), kiểm tra lại bằng validator metrics-v1.
    metrics, warnings = E.evaluate(E.read_jsonl(pred_path), TR.read_graphs(paths["test"]), split="test",
                                   threshold_contract=summary["threshold_contract"])
    problems = validate_metrics(metrics)
    if problems:
        raise SmokeError(f"metrics.json không qua validator metrics-v1: {problems[:3]}")
    metrics_path = run_dir / "metrics.json"
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (run_dir / "metrics.md").write_text(E.to_markdown(metrics, warnings), encoding="utf-8")
    st = metrics["statement"]
    log(f"[5/5] metrics.json qua validator metrics-v1 → {metrics_path} (dữ liệu giả: F1 câu lệnh {st['f1']}, "
        f"PR-AUC {st['pr_auc']})")
    report = {"ok": True, "out": out.as_posix(), "checkpoint": (out / "checkpoint.pt").as_posix(),
              "run_dir": run_dir.as_posix(), "metrics": metrics_path.as_posix(), "predictions": n_pred,
              "epochs_run": summary["epochs_run"], "seconds": round(time.perf_counter() - started, 1),
              "device": device}
    (out / "smoke.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Chạy thông cả chuỗi trên dữ liệu giả (I-01).")
    parser.add_argument("--out", default=DEFAULT_OUT, help=f"thư mục ra (mặc định {DEFAULT_OUT})")
    parser.add_argument("--count", type=int, default=200, help="số đồ thị giả (mặc định 200)")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--epochs", type=int, default=5, help="số epoch tối đa (mặc định 5)")
    parser.add_argument("--device", default="cpu", help="cpu | cuda")
    parser.add_argument("--config", default="configs/model/ssgnn.yaml")
    args = parser.parse_args(argv)
    try:
        report = run(args.out, count=args.count, seed=args.seed, epochs=args.epochs, device=args.device,
                     config=args.config)
    except (ValueError, OSError, RuntimeError) as exc:
        print(f"[LỖI] {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
