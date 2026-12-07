"""Điểm tích hợp 2 trên một lát nhỏ dữ liệu thật (việc I-02).

Một lát nhỏ đơn vị biên dịch thật đi qua đúng các module mà dữ liệu thật đi qua::

    D-02 biên dịch (cache mới, gọi solc thật) → D-05 gán nhãn → G-04 xuất đồ thị graph-v1
        → G-05 từ vựng, đóng gói tensor → M-03 huấn luyện ngắn → M-04 dự đoán → E-01 chỉ số

Dùng (trong ``implement/``)::

    python -m sbpvd.scripts.smoke_real                    # ghi vào runs/smoke-real/
    python -m sbpvd.scripts.smoke_real --units 60 --positive-units 15 --epochs 3 --device cuda

**Chỉ lấy hợp đồng thuộc tập train của ``data-v1``.** Mỗi đơn vị được chọn phải có mọi mẫu nằm trong tập train của
split manifest D-06 (``data/splits/manifest.json``); đơn vị có mẫu thuộc val hoặc test bị bỏ qua. Trong lát đó, lệnh
chia **tạm** theo đơn vị thành ``train``/``val``/``test`` (3/1/1) chỉ để chạy thông luồng. Cách chia tạm này không
phải ``data-v1`` và chỉ số in ra không dùng trong báo cáo (kế hoạch, dòng I-02). Tập test của ``data-v1`` không bị
đụng tới.

Ngoài đường chạy, lệnh còn đối chiếu (ghi vào ``smoke.json``):

- mẫu do D-05 sinh lại với mẫu đã lưu trong ``data/samples/`` (cùng ``contract_uid``): cùng ``sample_id``, nhãn và
  ``statement_calls``;
- đồ thị G-04 sinh lại có qua validator ``graph-v1``, giữ đúng tổng nhãn dương, và giống hệt đồ thị cùng
  ``graph_id`` trong ``data/splits/train.jsonl`` của ``data-v1``;
- số dự đoán bằng số nút câu lệnh; ``prediction-v1`` và ``metrics-v1`` qua validator.

Mọi chỗ lệch được ghi thành ``issues`` trong ``smoke.json`` để chép vào ``docs/reports/integration-2.md``.
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUT = "runs/smoke-real"
DEFAULT_MANIFEST = "data/splits/manifest.json"
SPLITS = ("train", "val", "test")
PATTERN = ("train", "train", "train", "val", "test")  # chia tạm 3/1/1 theo đơn vị, xen kẽ để tập nào cũng có nhãn 1
COMPARE_KEYS = ("sample_id", "contract", "function_src", "file_path", "solc_version", "variant", "statement_labels",
                "statement_calls")


class SmokeError(RuntimeError):
    """Một bước của chuỗi tích hợp không cho kết quả hợp lệ."""


def temp_split(units: list[dict[str, Any]]) -> dict[str, str]:
    """contract_uid → tập tạm. Đơn vị có nhãn 1 và không có nhãn 1 được xếp xen kẽ theo ``PATTERN`` riêng từng nhóm."""
    out: dict[str, str] = {}
    for positive in (True, False):
        group = [u for u in units if (u["positives"] > 0) == positive]
        for i, u in enumerate(sorted(group, key=lambda u: u["uid"])):
            out[u["uid"]] = PATTERN[i % len(PATTERN)]
    return out


def stored_samples(uids: set[str], sources: set[str]) -> dict[str, dict[str, Any]]:
    """Mẫu đã lưu của D-05 có ``contract_uid`` thuộc ``uids`` (đọc theo luồng, lọc chuỗi trước khi giải mã JSON)."""
    from sbpvd.data.label import SAMPLES_DIR

    needles = [f'"contract_uid": "{u}"' for u in uids]
    found: dict[str, dict[str, Any]] = {}
    for src in sorted(sources):
        path = SAMPLES_DIR / f"{src}.jsonl"
        if not path.exists():
            continue
        with open(path, encoding="utf-8") as f:
            for line in f:
                if any(n in line for n in needles):
                    s = json.loads(line)
                    if s["contract_uid"] in uids:
                        found[s["sample_id"]] = s
    return found


def graph_id_of(line: str) -> str | None:
    """``graph_id`` của một dòng ``graph-v1`` mà không giải mã cả dòng (G-04 ghi khóa này ở đầu dòng)."""
    key = '"graph_id":"'
    i = line.find(key, 0, 400)
    if i < 0:
        return None
    j = line.find('"', i + len(key))
    return line[i + len(key):j] if j > 0 else None


def stored_graphs(graph_ids: set[str], path: Path) -> dict[str, dict[str, Any]]:
    """Đồ thị đã lưu trong ``path`` (một tệp của ``data/splits``) có ``graph_id`` thuộc ``graph_ids``, đọc theo luồng."""
    found: dict[str, dict[str, Any]] = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            gid = graph_id_of(line)
            if gid in graph_ids:
                found[gid] = json.loads(line)
    return found


def run(out: str | Path = DEFAULT_OUT, *, units: int = 40, positive_units: int = 10, seed: int = 0, epochs: int = 2,
        device: str = "cpu", config: str | Path = "configs/model/ssgnn.yaml", manifest: str | Path = DEFAULT_MANIFEST,
        compare: bool = True, max_tries: int = 400, log: Callable[[str], None] = print) -> dict[str, Any]:
    from sbpvd.data.label import dedupe_sample_ids, label_unit, make_compiler
    from sbpvd.data.sbp_detect import plan_units
    from sbpvd.data.sbp_strip import VARIANTS_PATH, read_variants
    from sbpvd.data.validate import validate_sample
    from sbpvd.eval import metrics as E
    from sbpvd.eval.validate import validate_metrics
    from sbpvd.graph import export as X
    from sbpvd.graph.validate import validate_records
    from sbpvd.models import ssgnn as S
    from sbpvd.solidity.compile import CACHE_DIR, read_csv
    from sbpvd.train import predict as P
    from sbpvd.train import train as TR

    out = Path(out) if Path(out).is_absolute() else ROOT / out
    manifest_path = Path(manifest) if Path(manifest).is_absolute() else ROOT / manifest
    if out.exists():
        shutil.rmtree(out)
    data_dir = out / "data"
    data_dir.mkdir(parents=True)
    started = time.perf_counter()
    issues: list[dict[str, Any]] = []

    # 0. Split manifest data-v1: chỉ để biết mẫu nào thuộc train.
    split_of, manifest_hash = TR.load_split_manifest(manifest_path)
    log(f"[0/7] split manifest data-v1 {manifest_path.name} ({len(split_of)} mẫu, sha256 {manifest_hash[:12]}…)")

    # 1. Chọn đơn vị: xáo tất định theo seed, ưu tiên đơn vị có biến thể (có nhãn 1).
    all_units = plan_units(read_csv(CACHE_DIR / "status.csv"))
    variants = read_variants(VARIANTS_PATH) if VARIANTS_PATH.exists() else []
    by_unit: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for v in variants:
        by_unit[v["unit_path"]].append(v)
    rng = random.Random(seed)
    order = list(range(len(all_units)))
    rng.shuffle(order)
    with_var = [all_units[i] for i in order if any(v.get("status") == "ok" for v in by_unit.get(all_units[i][0], []))]
    without = [all_units[i] for i in order if not by_unit.get(all_units[i][0])]
    compile_dir = out / "compiled"  # cache mới: D-02 gọi solc thật cho từng đơn vị của lát
    compiler = make_compiler(ROOT, compile_dir, variants)
    picked: list[dict[str, Any]] = []
    skipped_units: defaultdict[str, int] = defaultdict(int)
    skip_examples: defaultdict[str, list[str]] = defaultdict(list)
    tries = 0

    def take(pool: list, want: int, need_positive: bool) -> None:
        nonlocal tries
        got = 0
        for unit_path, version, files in pool:
            if got >= want or tries >= max_tries:
                return
            tries += 1
            try:
                samples, _excluded = label_unit(unit_path, version, files, by_unit.get(unit_path, []), compiler, ROOT)
            except Exception as exc:  # noqa: BLE001 - đơn vị lỗi thì ghi lại và lấy đơn vị khác
                reason = f"lỗi D-02/D-05: {type(exc).__name__}"
                skipped_units[reason] += 1
                if len(skip_examples[reason]) < 5:
                    skip_examples[reason].append(f"{unit_path} (solc {version}): {str(exc)[:240]}")
                continue
            samples, _dups = dedupe_sample_ids(samples)
            if not samples:
                skipped_units["không có mẫu"] += 1
                continue
            splits = {split_of.get(s["sample_id"]) for s in samples}
            if splits & {"val", "test"}:
                skipped_units["có mẫu thuộc val/test của data-v1"] += 1
                continue
            kept = [s for s in samples if split_of.get(s["sample_id"]) == "train"]
            if not kept:
                skipped_units["không mẫu nào còn trong data-v1 (bị D-06 lọc)"] += 1
                continue
            bad = [(s["sample_id"], validate_sample(s)) for s in kept]
            bad = [b for b in bad if b[1]]
            if bad:
                issues.append({"module": "D-05", "kind": "sample-v1 không hợp lệ", "detail": str(bad[0])[:300]})
                continue
            positives = sum(lbl["label"] == 1 for s in kept for lbl in s["statement_labels"])
            if need_positive and positives == 0:
                skipped_units["không có nhãn 1"] += 1
                continue
            uid = kept[0]["contract_uid"]
            picked.append({"uid": uid, "unit_path": unit_path, "version": version, "samples": kept,
                           "positives": positives, "source": kept[0]["source_dataset"]})
            got += 1

    take(with_var, positive_units, True)
    take(without, units - len(picked), False)
    n_pos_units = sum(u["positives"] > 0 for u in picked)
    if n_pos_units < len(PATTERN):
        raise SmokeError(f"chỉ chọn được {n_pos_units} đơn vị có nhãn 1 (cần ≥ {len(PATTERN)} để mọi tập tạm có nhãn 1)")
    n_samples = sum(len(u["samples"]) for u in picked)
    compiled = len(list(compile_dir.rglob("*.json.gz"))) if compile_dir.exists() else 0
    log(f"[1/7] D-02 + D-05: {len(picked)} đơn vị thuộc train của data-v1 ({n_pos_units} có nhãn 1), {n_samples} mẫu "
        f"sample-v1; đã thử {tries} đơn vị; {compiled} kết quả biên dịch mới trong {compile_dir.name}/")

    # 1b. Đối chiếu với mẫu đã lưu của D-05.
    compare_info: dict[str, Any] = {"done": False}
    if compare:
        stored = stored_samples({u["uid"] for u in picked}, {u["source"] for u in picked})
        mismatched = []
        for u in picked:
            for s in u["samples"]:
                ref = stored.get(s["sample_id"])
                if ref is None:
                    mismatched.append((s["sample_id"], "không có trong data/samples"))
                    continue
                diff = [k for k in COMPARE_KEYS if s.get(k) != ref.get(k)]
                if diff:
                    mismatched.append((s["sample_id"], diff))
        compare_info = {"done": True, "samples": n_samples, "mismatched": len(mismatched),
                        "examples": [str(m)[:200] for m in mismatched[:5]]}
        if mismatched:
            issues.append({"module": "D-05", "kind": "mẫu sinh lại khác mẫu đã lưu",
                           "detail": f"{len(mismatched)}/{n_samples}: {compare_info['examples']}"})
        log(f"      đối chiếu với data/samples: {n_samples - len(mismatched)}/{n_samples} mẫu trùng khớp")

    # 2. G-04: xuất đồ thị graph-v1, giữ đúng tổng nhãn dương.
    graphs_by_uid: dict[str, list[dict[str, Any]]] = {}
    skipped_graphs = 0
    for u in picked:
        res = X.export(u["samples"], compiler)  # tự kiểm tra bất biến tổng nhãn dương
        graphs_by_uid[u["uid"]] = res.graphs
        skipped_graphs += len(res.skipped)
    graphs = [g for u in picked for g in graphs_by_uid[u["uid"]]]
    problems = validate_records(enumerate(graphs, start=1))
    if problems:
        raise SmokeError(f"đồ thị không qua validator graph-v1: {problems[:3]}")
    log(f"[2/7] G-04: {len(graphs)} đồ thị graph-v1 qua validator ({skipped_graphs} mẫu bị bỏ có lý do)")

    # 2b. Đối chiếu với đồ thị của data-v1 (tập train): G-04 sinh lại phải ra đúng đồ thị đã chia.
    graph_info: dict[str, Any] = {"done": False}
    train_split = manifest_path.parent / "train.jsonl"
    if compare and train_split.exists():
        ref = stored_graphs({g["graph_id"] for g in graphs}, train_split)
        missing = [g["graph_id"] for g in graphs if g["graph_id"] not in ref]
        differ = [g["graph_id"] for g in graphs if g["graph_id"] in ref and ref[g["graph_id"]] != g]
        graph_info = {"done": True, "graphs": len(graphs), "identical": len(graphs) - len(missing) - len(differ),
                      "missing_in_data_v1": len(missing), "different": len(differ),
                      "examples": (missing + differ)[:5]}
        if missing or differ:
            issues.append({"module": "G-04/D-06", "kind": "đồ thị sinh lại khác đồ thị của data-v1",
                           "detail": f"{len(missing)} thiếu, {len(differ)} khác: {graph_info['examples']}"})
        log(f"      đối chiếu với {train_split.name} của data-v1: {graph_info['identical']}/{len(graphs)} đồ thị "
            f"giống hệt")

    # 3. Chia tạm theo đơn vị (chỉ trong train của data-v1), ghi tệp và split manifest tạm.
    split_tmp = temp_split(picked)
    parts = {s: [g for u in picked if split_tmp[u["uid"]] == s for g in graphs_by_uid[u["uid"]]] for s in SPLITS}
    for s in SPLITS:
        if not parts[s]:
            raise SmokeError(f"tập tạm {s} rỗng: tăng --units")
        if not any(n["label"] == 1 for g in parts[s] for n in g["nodes"]):
            raise SmokeError(f"tập tạm {s} không có nhãn 1: tăng --positive-units")
    paths = {}
    for s in SPLITS:
        paths[s] = data_dir / f"{s}.jsonl"
        with open(paths[s], "w", encoding="utf-8", newline="\n") as f:
            for g in parts[s]:
                f.write(json.dumps(g, ensure_ascii=False, separators=(",", ":")) + "\n")
    tmp_manifest = {"format": "split-v1", "note": "chia tạm của smoke_real (I-02), mọi mẫu thuộc train của data-v1; "
                    "không phải data-v1, không dùng trong báo cáo", "data_v1_manifest_sha256": manifest_hash,
                    "samples": {g["sample_id"]: s for s in SPLITS for g in parts[s]}}
    tmp_manifest_path = data_dir / "manifest.json"
    tmp_manifest_path.write_text(json.dumps(tmp_manifest, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                                 encoding="utf-8", newline="\n")
    tmp_split, tmp_hash = TR.load_split_manifest(tmp_manifest_path)
    log(f"[3/7] chia tạm theo đơn vị: " + ", ".join(f"{s} {len(parts[s])} đồ thị" for s in SPLITS))

    # 4. G-05 + M-03: từ vựng từ train tạm, đóng gói, huấn luyện có kiểm tra split manifest tạm, chạy tiếp được.
    cfg = S.load_config(config if Path(config).is_absolute() else ROOT / config)
    cfg.setdefault("train", {})["max_epochs"] = epochs
    cfg["train"]["seed"] = seed
    cfg = TR.resolve_config(cfg)
    run_dir = out / "run"
    summary = TR.train_run(cfg, TR.read_graphs(paths["train"]), TR.read_graphs(paths["val"]), run_dir,
                           split_manifest=tmp_split, manifest_hash=tmp_hash, run_id=f"smoke-real-s{seed}",
                           device=device, train_path=paths["train"], val_path=paths["val"],
                           on_epoch=lambda r: log(f"      epoch {r['epoch']}: train_loss {r['train_loss']:.4f}, "
                                                  f"val_f1 {r['val_f1']:.4f}"))
    ckpt = run_dir / "checkpoint.pt"
    log(f"[4/7] G-05 + M-03: từ vựng {summary['vocab_hash'][:12]}…, {summary['epochs_run']} epoch → {ckpt}")

    # 5. M-04: nạp lại checkpoint, dự đoán trên test tạm (validator prediction-v1 chạy bên trong).
    pred_path, n_pred = P.predict_file(ckpt, paths["test"], run_dir / "predictions" / "test.jsonl", device=device)
    n_nodes = sum(1 for g in parts["test"] for n in g["nodes"] if not n["virtual"])
    if n_pred != n_nodes:
        raise SmokeError(f"số dự đoán {n_pred} khác số nút câu lệnh {n_nodes}")
    log(f"[5/7] M-04: {n_pred} dự đoán (= số nút câu lệnh của test tạm) qua validator prediction-v1")

    # 6. E-01: chỉ số, kiểm tra bằng validator metrics-v1.
    metrics, warnings = E.evaluate(E.read_jsonl(pred_path), TR.read_graphs(paths["test"]), split="test",
                                   threshold_contract=summary["threshold_contract"])
    problems = validate_metrics(metrics)
    if problems:
        raise SmokeError(f"metrics.json không qua validator metrics-v1: {problems[:3]}")
    metrics_path = run_dir / "metrics.json"
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (run_dir / "metrics.md").write_text(E.to_markdown(metrics, warnings), encoding="utf-8")
    log(f"[6/7] E-01: metrics.json qua validator metrics-v1 (chia tạm, không dùng trong báo cáo)")

    report = {
        "ok": True, "out": out.as_posix(), "temporary_split": True, "data_v1_manifest_sha256": manifest_hash,
        "units": len(picked), "positive_units": n_pos_units, "units_tried": tries, "compile_results_new": compiled,
        "units_skipped": dict(sorted(skipped_units.items())),
        "units_skipped_examples": dict(sorted(skip_examples.items())), "samples": n_samples, "graphs": len(graphs),
        "graphs_skipped": skipped_graphs, "split_graphs": {s: len(parts[s]) for s in SPLITS},
        "compare_with_stored_samples": compare_info, "compare_with_data_v1_graphs": graph_info, "predictions": n_pred, "epochs_run": summary["epochs_run"],
        "run_dir": run_dir.as_posix(), "metrics": metrics_path.as_posix(), "issues": issues,
        "unit_list": [{"unit_path": u["unit_path"], "solc": u["version"], "split_tmp": split_tmp[u["uid"]],
                       "samples": len(u["samples"]), "positives": u["positives"]} for u in picked],
        "device": device, "seconds": round(time.perf_counter() - started, 1),
    }
    (out / "smoke.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    log(f"[7/7] xong sau {report['seconds']} giây; {len(issues)} vấn đề giao tiếp → {out / 'smoke.json'}")
    return report


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Chạy thông cả chuỗi trên một lát nhỏ dữ liệu thật (I-02).")
    parser.add_argument("--out", default=DEFAULT_OUT, help=f"thư mục ra (mặc định {DEFAULT_OUT}; bị xóa và ghi lại)")
    parser.add_argument("--units", type=int, default=40, help="số đơn vị biên dịch của lát (mặc định 40)")
    parser.add_argument("--positive-units", type=int, default=10, help="trong đó số đơn vị có nhãn 1 (mặc định 10)")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--epochs", type=int, default=2, help="số epoch tối đa (mặc định 2)")
    parser.add_argument("--device", default="cpu", help="cpu | cuda")
    parser.add_argument("--config", default="configs/model/ssgnn.yaml")
    parser.add_argument("--manifest", default=DEFAULT_MANIFEST, help="split manifest data-v1 của D-06")
    parser.add_argument("--no-compare", action="store_true", help="bỏ bước đối chiếu với data/samples")
    args = parser.parse_args(argv)
    try:
        report = run(args.out, units=args.units, positive_units=args.positive_units, seed=args.seed,
                     epochs=args.epochs, device=args.device, config=args.config, manifest=args.manifest,
                     compare=not args.no_compare)
    except (ValueError, OSError, RuntimeError, AssertionError) as exc:
        print(f"[LỖI] {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({k: v for k, v in report.items() if k != "unit_list"}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
