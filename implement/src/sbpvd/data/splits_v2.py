"""Dựng ``data/splits-v2`` (X-05): đúng các đồ thị của ``data-v1`` ở dạng ``graph-v2`` (thêm cạnh def-use).

Đặc tả: ``docs/specs/def-use-spec.md`` mục 6 (đối chiếu) và 8.2 (dữ liệu).

- Xuất lại bằng ``graph.export.export_sample(..., schema="graph-v2")`` từ ``data/samples`` của D-05, **chỉ** cho các
  ``sample_id`` có trong split manifest của ``data-v1``, rồi ghi vào đúng tập (train, val, test) và đúng thứ tự dòng
  của ``data/splits``. Cách chia tập, nhãn và nút không đổi.
- **Đối chiếu bắt buộc:** với mọi đồ thị, bỏ ``vulnerability``, ``data_edges``, ``arith_ops`` và đổi
  ``schema_version`` về ``graph-v1`` thì phải trùng (JSON đã chuẩn hóa) đồ thị cùng ``graph_id`` của ``data-v1``.
  Lệch một đồ thị, hay một mẫu không xuất được, là dừng và không ghi gì.
- ``manifest.json`` chép nguyên từ ``data-v1`` (cùng sha256), nên registry ghi cùng ``manifest_hash``.
- Khóa sha256 ở ``configs/data-v1-du.lock.json`` (tag ``data-v1-du``); ``data/`` vẫn không lên Git.
- ``run.json`` ghi mật độ cạnh dữ liệu theo tập (def-use-spec.md mục 7.5 và 8.3, phân tích phụ): số cạnh def-use, số
  cạnh D' (cặp chưa có trong CFG theo chiều nào), số đồ thị có D' rỗng.

Dùng (trong ``implement/``)::

    python -m sbpvd.data.splits_v2 build --workers 12
    python -m sbpvd.data.splits_v2 check
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Callable, Iterator

from sbpvd.data.dedup_split import make_lock, verify_lock
from sbpvd.graph.defuse import extra_data_edges, to_v1
from sbpvd.graph.validate import ROOT

SPLITS = ("train", "val", "test")
TAG = "data-v1-du"
DEFAULT_SRC = ROOT / "data" / "splits"
DEFAULT_OUT = ROOT / "data" / "splits-v2"
DEFAULT_LOCK = ROOT / "configs" / "data-v1-du.lock.json"
SRC_LOCK = ROOT / "configs" / "data-v1.lock.json"


class SplitsV2Error(RuntimeError):
    """Không dựng được ``splits-v2`` đúng như ``data-v1``."""


def canonical(record: dict) -> str:
    return json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))




def _filtered_groups(sample_files: list[Path], wanted: set[str]) -> Iterator[list[dict]]:
    from sbpvd.graph.export import iter_groups

    for path in sample_files:
        for group in iter_groups(path):
            keep = [s for s in group if s.get("sample_id") in wanted]
            if keep:
                yield keep


def density(stats: dict[str, Counter]) -> dict[str, Any]:
    out = {}
    for split, c in stats.items():
        g = c["graphs"] or 1
        out[split] = {"graphs": c["graphs"], "statement_nodes": c["nodes"], "cfg_edges": c["cfg_edges"],
                      "data_edges": c["data_edges"], "extra_edges": c["extra_edges"],
                      "graphs_without_data_edges": c["no_data"], "graphs_without_extra_edges": c["no_extra"],
                      "mean_data_edges": round(c["data_edges"] / g, 3), "mean_extra_edges": round(c["extra_edges"] / g, 3),
                      "share_without_extra_edges": round(c["no_extra"] / g, 4),
                      "positive_nodes": c["pos"], "positive_nodes_touching_extra": c["pos_extra"]}
    return out


def build(*, src: Path = DEFAULT_SRC, out: Path = DEFAULT_OUT, lock_path: Path = DEFAULT_LOCK,
          sample_files: list[Path] | None = None, workers: int = 1, compiler=None,
          log: Callable[[str], None] = print) -> dict[str, Any]:
    from sbpvd.graph.export import _init_worker, _ordered, default_compiler, default_sample_files

    t0 = time.time()
    if SRC_LOCK.exists() and src == DEFAULT_SRC:
        problems = verify_lock(json.loads(SRC_LOCK.read_text(encoding="utf-8")), src)
        if problems:
            raise SplitsV2Error(f"{src} không khớp {SRC_LOCK.name}: {problems[:3]}")
    manifest = json.loads((src / "manifest.json").read_text(encoding="utf-8"))
    wanted = set(manifest["samples"])
    sample_files = sample_files or default_sample_files()
    compiler = compiler or default_compiler()
    out.mkdir(parents=True, exist_ok=True)
    all_tmp = out / "_all.jsonl.tmp"
    offsets: dict[str, tuple[int, int]] = {}
    skipped: list[dict] = []
    pool = (ProcessPoolExecutor(max_workers=workers, initializer=_init_worker, initargs=(compiler, "graph-v2"))
            if workers > 1 else None)
    try:
        with open(all_tmp, "wb") as f:
            for res in _ordered(pool, _filtered_groups(sample_files, wanted), max(1, workers) * 8, compiler,
                                "graph-v2"):
                skipped.extend(res.skipped)
                for line in res.lines:
                    data = line.encode("utf-8")
                    gid = json.loads(line)["graph_id"]
                    offsets[gid] = (f.tell(), len(data))
                    f.write(data)
                if len(offsets) // 10000 != (len(offsets) - len(res.lines)) // 10000:
                    log(f"[..] {len(offsets)}/{len(wanted)} đồ thị graph-v2; {time.time() - t0:.0f} giây")
    finally:
        if pool is not None:
            pool.shutdown(cancel_futures=True)
    missing = wanted - set(offsets)
    if skipped or missing:
        all_tmp.unlink(missing_ok=True)
        raise SplitsV2Error(f"{len(missing)} mẫu của data-v1 không xuất lại được graph-v2; ví dụ: "
                            f"{[(s['sample_id'], s['reason'], s['detail'][:120]) for s in skipped[:3]]}")
    stats: dict[str, Counter] = {s: Counter() for s in SPLITS}
    mismatch: list[str] = []
    tmps = []
    with open(all_tmp, "rb") as allf:
        for split in SPLITS:
            tmp = out / f"{split}.jsonl.tmp"
            tmps.append((tmp, out / f"{split}.jsonl"))
            with open(src / f"{split}.jsonl", encoding="utf-8") as sf, open(tmp, "w", encoding="utf-8", newline="\n") as tf:
                for line in sf:
                    if not line.strip():
                        continue
                    old = json.loads(line)
                    pos, length = offsets[old["graph_id"]]
                    allf.seek(pos)
                    text = allf.read(length).decode("utf-8")
                    new = json.loads(text)
                    if canonical(to_v1(new)) != canonical(old):
                        mismatch.append(old["graph_id"])
                        continue
                    tf.write(text)
                    c = stats[split]
                    extra = extra_data_edges(new)
                    touched = {x for e in extra for x in e}
                    c["graphs"] += 1
                    c["nodes"] += sum(1 for n in new["nodes"] if not n["virtual"])
                    c["cfg_edges"] += len(new["edges"])
                    c["data_edges"] += len(new["data_edges"])
                    c["extra_edges"] += len(extra)
                    c["no_data"] += not new["data_edges"]
                    c["no_extra"] += not extra
                    c["pos"] += sum(1 for n in new["nodes"] if n["label"] == 1)
                    c["pos_extra"] += sum(1 for n in new["nodes"] if n["label"] == 1 and n["id"] in touched)
    all_tmp.unlink(missing_ok=True)
    if mismatch:
        for tmp, _ in tmps:
            tmp.unlink(missing_ok=True)
        raise SplitsV2Error(f"{len(mismatch)} đồ thị graph-v2 khác data-v1 sau khi bỏ phần mới (def-use-spec.md "
                            f"mục 6); ví dụ {mismatch[:3]}")
    for tmp, final in tmps:
        os.replace(tmp, final)
    shutil.copyfile(src / "manifest.json", out / "manifest.json")
    lock = make_lock(out, TAG)
    lock["source"] = {"tag": "data-v1", "lock": SRC_LOCK.name, "rule": "def-use-spec.md mục 6 và 8.2"}
    lock_path.write_text(json.dumps(lock, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    run = {"format": "splits-v2-run-v1", "tag": TAG, "source": "data-v1", "graphs": sum(c["graphs"] for c in stats.values()),
           "checked_against_data_v1": True, "density": density(stats), "seconds": round(time.time() - t0, 1)}
    (out / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    log(f"[OK] {run['graphs']} đồ thị graph-v2, đối chiếu data-v1 đạt 100%; khóa → {lock_path.name}; "
        f"{run['seconds']:.0f} giây")
    return run


def check(*, src: Path = DEFAULT_SRC, out: Path = DEFAULT_OUT, lock_path: Path = DEFAULT_LOCK) -> list[str]:
    """Kiểm tra lại: khóa sha256, validator ``graph-v2`` trên mọi đồ thị, đối chiếu từng đồ thị với ``data-v1``."""
    from sbpvd.graph.validate import validate_graph

    problems = verify_lock(json.loads(lock_path.read_text(encoding="utf-8")), out)
    for split in SPLITS:
        with open(src / f"{split}.jsonl", encoding="utf-8") as sf, open(out / f"{split}.jsonl", encoding="utf-8") as nf:
            for k, (a, b) in enumerate(zip(sf, nf), start=1):
                old, new = json.loads(a), json.loads(b)
                issues = validate_graph(new)
                if issues:
                    problems.append(f"{split}:{k}: {issues[0]}")
                if canonical(to_v1(new)) != canonical(old):
                    problems.append(f"{split}:{k}: {new['graph_id']} khác data-v1")
                if len(problems) > 20:
                    return problems
    return problems


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Dựng data/splits-v2 (graph-v2, cạnh def-use) từ data-v1 (X-05).")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    sub.add_parser("check")
    args = p.parse_args(argv)
    try:
        if args.cmd == "build":
            build(workers=args.workers)
            return 0
        problems = check()
    except SplitsV2Error as exc:
        print(f"[LỖI] {exc}", file=sys.stderr)
        return 1
    print("[OK] splits-v2 khớp khóa, qua validator graph-v2 và trùng data-v1" if not problems
          else "[LỖI]\n  " + "\n  ".join(problems))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
