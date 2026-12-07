"""Thống kê dữ liệu ``data-v1`` và phân tích nhãn (việc D-08).

Dùng (trong ``implement/``)::

    # 1. Mẫu hàm của train cho Slither (dùng bộ chạy của E-03), seed cố định
    python -m sbpvd.data.stats sample --kind neutral --n 200 --out runs/data-stats/neutral-sample.jsonl
    python -m sbpvd.data.stats sample --kind positive --n 100 --out runs/data-stats/positive-sample.jsonl
    python -m sbpvd.eval.slither_baseline runs/data-stats/neutral-sample.jsonl --out runs/data-stats/slither-neutral \\
        --run-id slither-neutral-train --workers 3
    python -m sbpvd.eval.slither_baseline runs/data-stats/positive-sample.jsonl --out runs/data-stats/slither-positive \\
        --run-id slither-positive-train --workers 3
    # 2. Bảng thống kê và báo cáo
    python -m sbpvd.data.stats report        # docs/reports/data-stats.md, results/data-stats.json

Mọi bảng sinh từ ``data/splits`` sau khi kiểm tra sha256 với ``configs/data-v1.lock.json``, cùng thông tin mẫu của
``data/samples``. Số hàm, hợp đồng, câu lệnh và câu lệnh nhãn 1 của từng tập được đếm lại từ tệp đồ thị và so với
``manifest.json`` của D-06; khác nhau thì báo lỗi và không ghi báo cáo.

Thống kê mô tả trên test (số đếm, phân bố) không phải chỉ số của mô hình, nên không phạm khóa tập test. Mẫu cho Slither
chỉ lấy từ train.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from sbpvd.data.audit import wilson
from sbpvd.data.dedup_split import SPLITS, iter_jsonl, verify_lock

ROOT = Path(__file__).resolve().parents[3]
FORMAT = "data-stats-v1"
SAMPLE_FILES = ("data/samples/sbp_dataset.jsonl", "data/samples/smartbugs_wild.jsonl")
# Bài báo, trang 4 [TL]: chỉ so ở mức mô tả (đơn vị "dòng câu lệnh" của bài báo chưa rõ cách đếm [CXM]).
PAPER = {"vulnerable_lines": 21183, "neutral_lines": 103585}


class StatsError(ValueError):
    """Dữ liệu không khớp tệp khóa hoặc manifest."""


def _abs(p: str | Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


def solc_minor(version: str) -> str:
    parts = (version or "?").split(".")
    return ".".join(parts[:2]) if len(parts) >= 2 else version


@dataclass
class SplitStats:
    graphs: int = 0
    statements: int = 0
    positives: int = 0
    graphs_with_positive: int = 0
    call_statements: int = 0
    contracts: set = field(default_factory=set)
    kind_label: Counter = field(default_factory=Counter)        # (call_kind, nhãn) của câu lệnh có lời gọi
    solc: Counter = field(default_factory=Counter)              # phiên bản solc (x.y) theo hàm
    variant: Counter = field(default_factory=Counter)           # biến thể mẫu theo hàm
    dataset: Counter = field(default_factory=Counter)           # nguồn dữ liệu theo hàm
    neutral_source: Counter = field(default_factory=Counter)    # nguồn neutral theo hàm (hàm không có nhãn 1)
    neutral_calls: Counter = field(default_factory=Counter)     # câu lệnh nhãn 0 có lời gọi, theo nguồn neutral
    sbp_types: Counter = field(default_factory=Counter)         # loại SBP đã gỡ, theo hàm có nhãn 1
    stmt_per_fn: list = field(default_factory=list)
    ast_per_stmt: Counter = field(default_factory=Counter)

    def add(self, g: dict[str, Any], meta: dict[str, Any] | None) -> None:
        meta = meta or {}
        nodes = [n for n in g["nodes"] if not n["virtual"]]
        pos = sum(1 for n in nodes if n["label"] == 1)
        self.graphs += 1
        self.statements += len(nodes)
        self.positives += pos
        self.graphs_with_positive += pos > 0
        self.contracts.add(meta.get("contract_uid") or g["sample_id"].split("__")[0])
        self.solc[solc_minor(g.get("solc_version", "?"))] += 1
        self.variant[meta.get("variant") or "?"] += 1
        self.dataset[meta.get("source_dataset") or "?"] += 1
        source = meta.get("neutral_source")
        if pos == 0:
            self.neutral_source[source or "(không ghi)"] += 1
        for t in meta.get("sbp_types", ()):
            if pos:
                self.sbp_types[t] += 1
        self.stmt_per_fn.append(len(nodes))
        for n in nodes:
            self.ast_per_stmt[len(n["ast"]["types"])] += 1
            if n.get("call_kind"):
                self.call_statements += 1
                self.kind_label[(n["call_kind"], n["label"])] += 1
                if n["label"] == 0:
                    self.neutral_calls[source or ("(hàm có nhãn 1)" if pos else "(không ghi)")] += 1

    def summary(self) -> dict[str, Any]:
        return {"graphs": self.graphs, "contracts": len(self.contracts), "statements": self.statements,
                "positives": self.positives, "positive_rate": self.positives / self.statements if self.statements else 0,
                "graphs_with_positive": self.graphs_with_positive, "call_statements": self.call_statements,
                "kind_label": {f"{k}|{lab}": v for (k, lab), v in sorted(self.kind_label.items())},
                "solc": dict(sorted(self.solc.items())), "variant": dict(sorted(self.variant.items())),
                "dataset": dict(sorted(self.dataset.items())), "neutral_source": dict(sorted(self.neutral_source.items())),
                "neutral_calls": dict(sorted(self.neutral_calls.items())), "sbp_types": dict(sorted(self.sbp_types.items())),
                "stmt_per_fn": quantiles(self.stmt_per_fn),
                "ast_per_stmt": quantiles_counter(self.ast_per_stmt)}


def quantiles(values: list[int]) -> dict[str, float]:
    if not values:
        return {}
    v = sorted(values)

    def q(p: float) -> int:
        return v[min(len(v) - 1, int(p * (len(v) - 1) + 0.5))]

    return {"mean": round(sum(v) / len(v), 2), "median": q(0.5), "p90": q(0.9), "p99": q(0.99), "max": v[-1]}


def quantiles_counter(c: Counter) -> dict[str, float]:
    total = sum(c.values())
    if not total:
        return {}
    out: dict[str, float] = {"mean": round(sum(k * v for k, v in c.items()) / total, 2)}
    targets = {"median": 0.5, "p90": 0.9, "p99": 0.99}
    acc = 0
    for k in sorted(c):
        acc += c[k]
        for name, p in list(targets.items()):
            if acc >= p * total:
                out[name] = k
                del targets[name]
    out["max"] = max(c)
    return out


def load_sample_meta(paths: Iterable[Path], keep: set[str]) -> dict[str, dict[str, Any]]:
    """Thông tin mẫu (hợp đồng, biến thể, nguồn neutral, loại SBP) của các ``sample_id`` trong ``keep``."""
    out: dict[str, dict[str, Any]] = {}
    for path in paths:
        if not path.exists():
            continue
        for _, s in iter_jsonl(path):
            if s["sample_id"] in keep:
                out[s["sample_id"]] = {"contract_uid": s.get("contract_uid"), "variant": s.get("variant"),
                                       "neutral_source": s.get("neutral_source"),
                                       "source_dataset": s.get("source_dataset"),
                                       "sbp_types": sorted({x.get("type", "?") for x in s.get("sbp") or []})}
    return out


def compute(splits_dir: Path, lock_path: Path, sample_files: Iterable[Path]) -> dict[str, Any]:
    """Đếm lại mọi bảng từ ``data/splits``; báo lỗi nếu dữ liệu khác bản khóa hoặc số đếm khác manifest."""
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    problems = verify_lock(lock, splits_dir)
    if problems:
        raise StatsError(f"{splits_dir} không khớp {lock_path.name}: " + "; ".join(problems[:5]))
    manifest = json.loads((splits_dir / "manifest.json").read_text(encoding="utf-8"))
    meta = load_sample_meta(sample_files, set(manifest["samples"]))
    stats = {s: SplitStats() for s in SPLITS}
    for split in SPLITS:
        for _, g in iter_jsonl(splits_dir / f"{split}.jsonl"):
            if manifest["samples"].get(g["sample_id"]) != split:
                raise StatsError(f"{g['sample_id']} nằm trong {split}.jsonl nhưng manifest ghi "
                                 f"{manifest['samples'].get(g['sample_id'])!r}")
            stats[split].add(g, meta.get(g["sample_id"]))
    out = {"format": FORMAT, "tag": lock.get("tag"), "manifest_sha256": lock["manifest"]["sha256"],
           "samples_with_meta": len(meta), "counts": manifest.get("counts", {}),
           "splits": {s: stats[s].summary() for s in SPLITS}}
    mismatch = check_against_manifest(out["splits"], manifest["splits"])
    if mismatch:
        raise StatsError("số đếm lại khác manifest: " + "; ".join(mismatch))
    out["label_conflicts"] = conflict_summary(manifest, meta)
    return out


def check_against_manifest(splits: dict[str, dict[str, Any]], manifest_splits: dict[str, dict[str, Any]]) -> list[str]:
    pairs = (("graphs", "samples"), ("contracts", "contracts"), ("statements", "statements"),
             ("positives", "positives"))
    return [f"{s}.{mine}: đếm {splits[s][mine]}, manifest {manifest_splits[s][theirs]}"
            for s in SPLITS for mine, theirs in pairs if splits[s][mine] != manifest_splits[s][theirs]]


def conflict_summary(manifest: dict[str, Any], meta: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Xung đột nhãn của D-06: cùng một hàm (trùng hash) mà các bản có nhãn khác nhau. D-06 giữ bản nhiều nhãn 1 nhất."""
    conflicts = manifest.get("label_conflicts", [])
    share = Counter()
    for c in conflicts:
        r = c["positive_copies"] / c["copies"] if c["copies"] else 0
        share["< 25%" if r < 0.25 else "25–50%" if r < 0.5 else "50–75%" if r < 0.75 else "≥ 75%"] += 1
    kept_split = Counter(manifest["samples"].get(c["kept"], "?") for c in conflicts)
    kept_variant = Counter((meta.get(c["kept"]) or {}).get("variant") or "?" for c in conflicts)
    return {"clusters": len(conflicts), "copies": sum(c["copies"] for c in conflicts),
            "positive_copies": sum(c["positive_copies"] for c in conflicts),
            "positive_share": dict(share), "kept_split": dict(sorted(kept_split.items())),
            "kept_variant": dict(sorted(kept_variant.items())),
            "largest": sorted(conflicts, key=lambda c: (-c["copies"], c["kept"]))[:5]}


# ---------------------------------------------------------------------------
# Mẫu cho Slither, kết quả Slither, kết quả kiểm tra nhãn
# ---------------------------------------------------------------------------

def eligible(g: dict[str, Any], kind: str) -> bool:
    nodes = [n for n in g["nodes"] if not n["virtual"]]
    if kind == "positive":
        return any(n["label"] == 1 for n in nodes)
    return all(n["label"] == 0 for n in nodes) and any(n.get("call_kind") for n in nodes)


def draw_sample(train: Path, kind: str, n: int, seed: int, out: Path) -> dict[str, Any]:
    """``n`` hàm của train (ngẫu nhiên đơn, ``seed``): ``neutral`` là hàm không có nhãn 1 nhưng có lời gọi ra ngoài;
    ``positive`` là hàm có ít nhất một câu lệnh nhãn 1. Ghi nguyên bản ghi đồ thị để bộ chạy Slither của E-03 dùng."""
    if kind not in ("neutral", "positive"):
        raise StatsError(f"--kind {kind!r} không hợp lệ")
    pool = [i for i, (_, g) in enumerate(iter_jsonl(train)) if eligible(g, kind)]
    if n > len(pool):
        raise StatsError(f"chỉ có {len(pool)} hàm {kind}, không lấy được {n}")
    chosen = set(random.Random(seed).sample(pool, n))
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        for i, (_, g) in enumerate(iter_jsonl(train)):
            if i in chosen:
                f.write(json.dumps(g, ensure_ascii=False, separators=(",", ":")) + "\n")
    info = {"kind": kind, "n": n, "seed": seed, "population": len(pool), "source": train.name}
    out.with_suffix(".json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return info


def slither_summary(sample: Path, run_dir: Path, meta: dict[str, dict[str, Any]] | None = None) -> dict[str, Any] | None:
    """Tỷ lệ hàm trong mẫu có ít nhất một câu lệnh bị Slither (``reentrancy-eth``/``-no-eth``) cảnh báo; chỉ tính hàm
    nằm trong tệp Slither chạy được."""
    pred, fail = run_dir / "predictions.jsonl", run_dir / "failures.jsonl"
    if not (sample.exists() and pred.exists() and fail.exists()):
        return None
    graphs = {g["graph_id"]: g for _, g in iter_jsonl(sample)}
    failed = {json.loads(x)["file_path"] for x in fail.read_text(encoding="utf-8").splitlines() if x.strip()}
    flagged: set[str] = set()
    for _, p in iter_jsonl(pred):
        if p["pred"] == 1:
            flagged.add(p["graph_id"])
    ok = [gid for gid, g in graphs.items() if g["file_path"] not in failed]
    k = sum(1 for gid in ok if gid in flagged)
    by_source: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for gid in ok:
        src = ((meta or {}).get(graphs[gid]["sample_id"]) or {}).get("neutral_source") or "(không ghi)"
        by_source[src][0] += gid in flagged
        by_source[src][1] += 1
    info = json.loads(sample.with_suffix(".json").read_text(encoding="utf-8")) if sample.with_suffix(".json").exists() else {}
    lo, hi = wilson(k, len(ok))
    return {"sample": info, "graphs": len(graphs), "analyzed": len(ok), "failed_files": len(failed), "flagged": k,
            "rate": k / len(ok) if ok else None, "wilson_95": [lo, hi],
            "by_neutral_source": {s: {"flagged": v[0], "analyzed": v[1]} for s, v in sorted(by_source.items())}}


def audit_summary(path: Path) -> dict[str, Any] | None:
    """Kết quả cuối của D-07/D-09 (``results/audit/label-audit.csv``): phân bố mã theo tầng."""
    if not path.exists():
        return None
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    out: dict[str, Any] = {}
    for stratum in ("duong", "neutral"):
        codes = Counter(r["category"] for r in rows if r["stratum"] == stratum)
        n = sum(codes.values())
        k = codes.get("dung", 0)
        out[stratum] = {"n": n, "codes": dict(sorted(codes.items())), "dung": k, "wilson_95": list(wilson(k, n))}
    return out


# ---------------------------------------------------------------------------
# Báo cáo Markdown
# ---------------------------------------------------------------------------

def _n(x: Any) -> str:
    if isinstance(x, float):
        return f"{x:.2f}".replace(".", ",")
    if isinstance(x, int):
        return f"{x:,}".replace(",", ".")
    return str(x)


def _pct(k: float, n: float, digits: int = 2) -> str:
    return (f"{100 * k / n:.{digits}f}%".replace(".", ",")) if n else "—"


def render(st: dict[str, Any], audit: dict[str, Any] | None, slither: dict[str, dict[str, Any] | None]) -> str:
    sp = st["splits"]
    tot = {k: sum(sp[s][k] for s in SPLITS) for k in ("graphs", "contracts", "statements", "positives",
                                                       "graphs_with_positive", "call_statements")}
    L: list[str] = ["# Thống kê dữ liệu và phân tích nhãn (D-08)", "",
                    "Sinh bằng `python -m sbpvd.data.stats report`. Không sửa tay. Dữ liệu: "
                    f"`{st['tag']}` (manifest `{st['manifest_sha256'][:16]}…`), đã kiểm tra sha256 với "
                    "`configs/data-v1.lock.json`. Mọi số đếm theo tập được đếm lại từ tệp đồ thị và khớp "
                    "`manifest.json` của D-06.", "",
                    "Các thống kê trên test ở đây chỉ là số đếm và phân bố của dữ liệu, không phải chỉ số của mô hình.",
                    ""]
    c = st.get("counts") or {}
    if c.get("samples_in"):
        rem = c.get("removed", {})
        L += ["## 0. Từ mẫu tới `data-v1`", "",
              "Số liệu lấy từ khóa `counts` của `manifest.json` (D-06). Mẫu là một hàm của một biến thể tệp (D-05).", "",
              "| Bước | Số mẫu (hàm) | Số hợp đồng |", "| --- | ---: | ---: |",
              f"| Mẫu có đồ thị (D-05, G-04) | {_n(c['samples_in'])} | {_n(c.get('contracts_in', 0))} |"]
        for reason, label in (("dup_contract", "Loại: hợp đồng trùng tuyệt đối"), ("no_graph", "Loại: không có đồ thị"),
                              ("dup_function", "Loại: hàm trùng (cùng hash)")):
            if reason in rem:
                L.append(f"| {label} | {_n(rem[reason])} | |")
        L += [f"| **Còn lại trong `data-v1`** | **{_n(c.get('samples_kept', 0))}** | **{_n(c.get('contracts_kept', 0))}** |",
              "", f"Hợp đồng còn lại được gom thành {_n(c.get('groups', 0))} nhóm gần trùng ({_n(c.get('near_dup_pairs', 0))} "
              "cặp gần trùng), rồi chia train/val/test theo nhóm.", ""]
    L += ["## 1. Quy mô theo tập", "",
                    "| Tập | Hợp đồng | Hàm (đồ thị) | Câu lệnh | Nhãn 1 | Tỷ lệ nhãn 1 | Hàm có nhãn 1 | Câu lệnh có lời gọi ra ngoài |",
                    "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for s in SPLITS:
        x = sp[s]
        L.append(f"| {s} | {_n(x['contracts'])} | {_n(x['graphs'])} | {_n(x['statements'])} | {_n(x['positives'])} | "
                 f"{_pct(x['positives'], x['statements'])} | {_n(x['graphs_with_positive'])} | {_n(x['call_statements'])} |")
    L.append(f"| **Tổng** | {_n(tot['contracts'])} | {_n(tot['graphs'])} | {_n(tot['statements'])} | "
             f"{_n(tot['positives'])} | {_pct(tot['positives'], tot['statements'])} | {_n(tot['graphs_with_positive'])} | "
             f"{_n(tot['call_statements'])} |")
    L += ["", "Tỷ lệ lớp: cứ khoảng "
          f"{round(tot['statements'] / tot['positives']) if tot['positives'] else '—'} câu lệnh mới có một câu lệnh "
          "nhãn 1. Vì vậy chỉ số chính là F1 của lớp dương, không dùng độ chính xác (accuracy).", "",
          "**So với bài báo, chỉ ở mức mô tả.** Bài báo ghi 21.183 \"lines of vulnerable statements\" và 103.585 "
          "\"lines of neutral statements\" [TL, trang 4]. Chưa rõ bài báo đếm câu lệnh nhiều dòng thế nào [CXM], "
          f"nên không so trực tiếp. Sau khi lọc trùng, `data-v1` có {_n(tot['positives'])} câu lệnh nhãn 1 và "
          f"{_n(tot['statements'] - tot['positives'])} câu lệnh nhãn 0, trên tập hợp đồng và luật nhãn của nhóm.", ""]

    # 2. Loại lời gọi
    kinds = sorted({k.split("|")[0] for s in SPLITS for k in sp[s]["kind_label"]})
    L += ["## 2. Câu lệnh có lời gọi ra ngoài theo loại (`call_kind`)", "",
          "Đếm trên cả ba tập. Cột cuối là số câu lệnh nhãn 0 ứng với mỗi câu lệnh nhãn 1 cùng loại lời gọi.", "",
          "| `call_kind` | Nhãn 1 | Nhãn 0 | Tỷ lệ nhãn 1 | Nhãn 0 trên mỗi nhãn 1 |", "| --- | ---: | ---: | ---: | ---: |"]
    pos_kinds = set()
    pos_total = neg_total = 0
    for k in kinds:
        p = sum(sp[s]["kind_label"].get(f"{k}|1", 0) for s in SPLITS)
        z = sum(sp[s]["kind_label"].get(f"{k}|0", 0) for s in SPLITS)
        pos_total, neg_total = pos_total + p, neg_total + z
        if p:
            pos_kinds.add(k)
        L.append(f"| `{k}` | {_n(p)} | {_n(z)} | {_pct(p, p + z)} | {_n(round(z / p, 1)) if p else '—'} |")
    same = sum(sp[s]["kind_label"].get(f"{k}|0", 0) for s in SPLITS for k in pos_kinds)
    neutral_all = tot["statements"] - tot["positives"]
    L += [f"| **Tổng** | {_n(pos_total)} | {_n(neg_total)} | {_pct(pos_total, pos_total + neg_total)} | "
          f"{_n(round(neg_total / pos_total, 1)) if pos_total else '—'} |", "",
          f"Câu lệnh nhãn 1 nào cũng có lời gọi ra ngoài ({_n(pos_total)}/{_n(tot['positives'])}). Có {_n(same)} câu lệnh "
          f"nhãn 0 ({_pct(same, neutral_all)} số câu lệnh nhãn 0) mang cùng loại lời gọi với một câu lệnh nhãn 1. Đây là "
          "những câu lệnh mà mô hình phải phân biệt chỉ bằng ngữ cảnh, không bằng dạng của lời gọi.", ""]

    # 3. Nguồn neutral, biến thể, nguồn dữ liệu
    L += ["## 3. Biến thể mẫu và nguồn của mẫu neutral", "",
          "| Tập | " + " | ".join(f"`{v}`" for v in sorted({v for s in SPLITS for v in sp[s]['variant']})) + " |",
          "| --- |" + " ---: |" * len({v for s in SPLITS for v in sp[s]['variant']})]
    variants = sorted({v for s in SPLITS for v in sp[s]["variant"]})
    for s in SPLITS:
        L.append(f"| {s} | " + " | ".join(_n(sp[s]["variant"].get(v, 0)) for v in variants) + " |")
    sources = sorted({v for s in SPLITS for v in sp[s]["neutral_source"]})
    L += ["", "Hàm không có câu lệnh nhãn 1, theo nguồn neutral, và số câu lệnh nhãn 0 có lời gọi ra ngoài của nhóm đó "
          "(cả ba tập):", "", "| Nguồn neutral | Hàm | Câu lệnh nhãn 0 có lời gọi |", "| --- | ---: | ---: |"]
    for v in sources:
        L.append(f"| `{v}` | {_n(sum(sp[s]['neutral_source'].get(v, 0) for s in SPLITS))} | "
                 f"{_n(sum(sp[s]['neutral_calls'].get(v, 0) for s in SPLITS))} |")
    hp = sum(sp[s]["neutral_calls"].get("(hàm có nhãn 1)", 0) for s in SPLITS)
    L += [f"| (nằm trong hàm có nhãn 1) | — | {_n(hp)} |", "",
          "- `stripped`: hàm đã gỡ khóa (SBP); câu lệnh có lời gọi trong hàm này mang nhãn 1.",
          "- `unguarded_in_sbp_contract`: hàm không có khóa nằm trong hợp đồng có khóa ở hàm khác.",
          "- `contract_without_sbp`: hàm của hợp đồng không có khóa nào.", ""]
    datasets = sorted({v for s in SPLITS for v in sp[s]["dataset"]})
    L += ["Nguồn dữ liệu theo hàm: " + "; ".join(
        f"`{d}` {_n(sum(sp[s]['dataset'].get(d, 0) for s in SPLITS))}" for d in datasets) + ".", ""]
    types = sorted({t for s in SPLITS for t in sp[s]["sbp_types"]})
    if types:
        L += ["Loại SBP đã gỡ ở các hàm có nhãn 1 (một hàm có thể có nhiều loại): " + "; ".join(
            f"`{t}` {_n(sum(sp[s]['sbp_types'].get(t, 0) for s in SPLITS))}" for t in types) + ".", ""]

    # 4. Phiên bản solc, độ dài
    vers = sorted({v for s in SPLITS for v in sp[s]["solc"]}, key=lambda v: [int(x) if x.isdigit() else 0 for x in v.split(".")])
    L += ["## 4. Phiên bản solc và độ dài", "", "| Tập | " + " | ".join(f"solc {v}" for v in vers) + " |",
          "| --- |" + " ---: |" * len(vers)]
    for s in SPLITS:
        L.append(f"| {s} | " + " | ".join(_n(sp[s]["solc"].get(v, 0)) for v in vers) + " |")
    L += ["", "| Tập | Câu lệnh mỗi hàm: trung bình | trung vị | p90 | p99 | lớn nhất | Nút AST mỗi câu lệnh: trung bình | trung vị | p99 | lớn nhất |",
          "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for s in SPLITS:
        a, b = sp[s]["stmt_per_fn"], sp[s]["ast_per_stmt"]
        L.append(f"| {s} | {_n(a['mean'])} | {_n(a['median'])} | {_n(a['p90'])} | {_n(a['p99'])} | {_n(a['max'])} | "
                 f"{_n(b['mean'])} | {_n(b['median'])} | {_n(b['p99'])} | {_n(b['max'])} |")

    # 5. Xung đột nhãn
    lc = st["label_conflicts"]
    L += ["", "## 5. Xung đột nhãn khi lọc trùng", "",
          f"D-06 gặp {_n(lc['clusters'])} cụm hàm trùng nhau (cùng hash) mà các bản lại có nhãn khác nhau: tổng "
          f"{_n(lc['copies'])} bản, trong đó {_n(lc['positive_copies'])} bản có nhãn 1. Điều này xảy ra khi cùng một hàm "
          "được khóa ở hợp đồng này nhưng không ở hợp đồng khác. D-06 giữ bản có nhiều nhãn 1 nhất.", "",
          "| Tỷ lệ bản có nhãn 1 trong cụm | Số cụm |", "| --- | ---: |"]
    for k in ("< 25%", "25–50%", "50–75%", "≥ 75%"):
        L.append(f"| {k} | {_n(lc['positive_share'].get(k, 0))} |")
    L += ["", "Bản được giữ nằm ở: " + "; ".join(f"{k} {_n(v)}" for k, v in lc["kept_split"].items()) + ".", ""]

    # 6. Hạn chế nhãn
    L += ["## 6. Hạn chế nhãn", "",
          "Nhãn của dữ liệu không phải nhãn lỗ hổng đã được xác nhận. Nhãn 1 nghĩa là nhà phát triển đã đặt khóa chống "
          "reentrancy (SBP) ở hàm đó; nhãn 0 nghĩa là hàm không có khóa. Các số dưới đây cho thấy hai điều này khác nhau "
          "tới mức nào.", ""]
    point = 1
    if audit:
        d, n = audit["duong"], audit["neutral"]
        L += [f"{point}. **Loại SBP không đồng nghĩa chắc chắn khai thác được.** Trong {d['n']} câu lệnh nhãn 1 lấy ngẫu "
              f"nhiên từ test và được kiểm tra (D-07, D-09; người chấm là tác tử AI), chỉ {d['dung']} câu "
              f"({_pct(d['dung'], d['n'], 1)}, khoảng Wilson 95% {_pct(d['wilson_95'][0], 1, 1)}–{_pct(d['wilson_95'][1], 1, 1)}) "
              f"là reentrancy gây hại được. {d['codes'].get('khong_khai_thac', 0)} câu có lời gọi ra ngoài nhưng không khai "
              f"thác được (khóa đặt để phòng xa), {d['codes'].get('khong_lien_quan', 0)} câu là lời gọi không liên quan.",
              f"{point + 1}. **Neutral không đồng nghĩa an toàn.** Trong {n['n']} câu lệnh nhãn 0 có lời gọi ra ngoài được "
              f"kiểm tra, {n['codes'].get('nghi_lo_hong', 0)} câu nghi có lỗ hổng. Tỷ lệ nhãn đúng là "
              f"{_pct(n['dung'], n['n'], 1)} (Wilson 95% {_pct(n['wilson_95'][0], 1, 1)}–{_pct(n['wilson_95'][1], 1, 1)})."]
        point += 2
    sn, spos = slither.get("neutral"), slither.get("positive")
    if sn:
        line = (f"{point}. **Slither trên hàm neutral.** Lấy {sn['graphs']} hàm neutral có lời gọi ra ngoài từ train "
                f"(seed {sn['sample'].get('seed', '?')}, trong {_n(sn['sample'].get('population', 0))} hàm như vậy), chạy "
                f"Slither (`reentrancy-eth`, `reentrancy-no-eth`) bằng bộ chạy của E-03. Slither chạy được "
                f"{sn['analyzed']} hàm và cảnh báo reentrancy ở {sn['flagged']} hàm "
                f"({_pct(sn['flagged'], sn['analyzed'], 1)}, Wilson 95% {_pct(sn['wilson_95'][0], 1, 1)}–"
                f"{_pct(sn['wilson_95'][1], 1, 1)}).")
        if spos:
            line += (f" Để so sánh: trên {spos['analyzed']} hàm có nhãn 1 lấy cùng cách, Slither cảnh báo "
                     f"{spos['flagged']} hàm ({_pct(spos['flagged'], spos['analyzed'], 1)}).")
        line += (" Cảnh báo của Slither không phải xác nhận lỗ hổng; con số này chỉ là cận thô cho phần neutral "
                 "có dạng reentrancy.")
        L.append(line)
        point += 1
    L += [f"{point}. **Bộ nhận diện SBP có thể bỏ sót khóa.** Ví dụ mục A042 của đợt kiểm tra: "
          "`PendleRouter.tokenizeYield` có modifier `nonReentrant` tự viết. Khóa này là một bộ đếm tăng rồi giảm, với "
          "phần kiểm tra nằm trong `if`/`else` của một hàm trợ giúp, nên không thuộc hai dạng R1a mà P-02 nhận (mục 3.1). "
          "Kết quả là hàm bị xếp `contract_without_sbp`. Nhãn 0 vẫn đúng vì hàm được khóa, nhưng nhóm neutral có lẫn cả "
          "hàm đã khóa.",
          f"{point + 1}. **Mô hình chỉ thấy thân hàm.** Modifier như `nonReentrant` không có trong đồ thị (P-03 mục 1), "
          f"nên với {_n(same)} câu lệnh nhãn 0 cùng loại lời gọi với câu lệnh nhãn 1 (mục 2), mô hình phải dựa vào ngữ "
          "cảnh trong thân hàm để đoán nhà phát triển có đặt khóa hay không.",
          f"{point + 2}. **Nhãn không nhất quán giữa các bản của cùng một hàm:** {_n(lc['clusters'])} cụm (mục 5).", "",
          "Vì vậy, chỉ số của mô hình trên dữ liệu này nên đọc là khả năng tìm lại chỗ nhà phát triển đã đặt khóa, không "
          "phải khả năng tìm lỗ hổng đã được xác nhận. E-04 tính thêm chỉ số trên nhãn đã kiểm tra (E5-audit).", ""]
    return "\n".join(L)


def run_report(splits_dir: Path, lock: Path, sample_files: list[Path], audit: Path, data_stats_runs: Path,
               out_md: Path, out_json: Path) -> dict[str, Any]:
    st = compute(splits_dir, lock, sample_files)
    manifest = json.loads((splits_dir / "manifest.json").read_text(encoding="utf-8"))
    meta = load_sample_meta(sample_files, set(manifest["samples"])) if data_stats_runs.exists() else {}
    slither = {k: slither_summary(data_stats_runs / f"{k}-sample.jsonl", data_stats_runs / f"slither-{k}", meta)
               for k in ("neutral", "positive")}
    au = audit_summary(audit)
    st["audit"], st["slither"] = au, slither
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(render(st, au, slither), encoding="utf-8", newline="\n")
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(st, ensure_ascii=False, indent=1, default=list) + "\n", encoding="utf-8")
    return st


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="python -m sbpvd.data.stats", description="Thống kê dữ liệu và phân tích nhãn (D-08)")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sample", help="mẫu hàm của train cho Slither")
    s.add_argument("--kind", choices=("neutral", "positive"), required=True)
    s.add_argument("--n", type=int, default=200)
    s.add_argument("--seed", type=int, default=0)
    s.add_argument("--train", default="data/splits/train.jsonl")
    s.add_argument("--out", required=True)
    r = sub.add_parser("report", help="docs/reports/data-stats.md và results/data-stats.json")
    r.add_argument("--splits", default="data/splits")
    r.add_argument("--lock", default="configs/data-v1.lock.json")
    r.add_argument("--samples", nargs="*", default=list(SAMPLE_FILES))
    r.add_argument("--audit", default="results/audit/label-audit.csv")
    r.add_argument("--runs", default="runs/data-stats", help="mẫu và kết quả Slither của lệnh sample")
    r.add_argument("--out", default="docs/reports/data-stats.md")
    r.add_argument("--json", default="results/data-stats.json")
    args = p.parse_args(argv)
    try:
        if args.cmd == "sample":
            info = draw_sample(_abs(args.train), args.kind, args.n, args.seed, _abs(args.out))
            print(json.dumps(info, ensure_ascii=False))
            return 0
        st = run_report(_abs(args.splits), _abs(args.lock), [_abs(x) for x in args.samples], _abs(args.audit),
                        _abs(args.runs), _abs(args.out), _abs(args.json))
    except StatsError as exc:
        print(f"[LỖI] {exc}", file=sys.stderr)
        return 1
    tot = sum(st["splits"][s]["graphs"] for s in SPLITS)
    print(f"Đã ghi {args.out} và {args.json}: {tot} hàm, khớp manifest {st['manifest_sha256'][:12]}…")
    return 0


if __name__ == "__main__":
    sys.exit(main())
