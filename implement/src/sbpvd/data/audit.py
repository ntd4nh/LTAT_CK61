"""Kiểm tra nhãn bằng tay (việc D-07, D-09). Giao thức: ``docs/specs/audit-protocol.md``.

Các lệnh (trong ``implement/``)::

    python -m sbpvd.data.audit sample                       # lấy mẫu 75 + 75 câu lệnh từ test của data-v1, sinh phiếu
    python -m sbpvd.data.audit check data/audit/audit_1.csv # kiểm tra một lượt chấm (đủ mục, mã hợp lệ, ghi chú)
    python -m sbpvd.data.audit lock data/audit/audit_1.csv  # khóa lượt 1 bằng sha256 trước khi nhận lượt 2
    python -m sbpvd.data.audit agree                        # so hai lượt → data/audit/disagreements.csv
    python -m sbpvd.data.audit report                       # sau phân xử → audit_final.csv, label-audit.md, label-audit.csv

**Hai tầng** (lấy trên tập test của ``data-v1``, ngẫu nhiên đơn, không hoàn lại, seed cố định):

- ``duong``: nút câu lệnh có nhãn tự động 1;
- ``neutral``: nút câu lệnh có nhãn 0 và ``call_kind`` khác null (có lời gọi ra ngoài).

**Mã kết quả** (cột ``ket_qua``): ``dung``; ``khong_khai_thac`` và ``khong_lien_quan`` (chỉ tầng dương);
``nghi_lo_hong`` (chỉ tầng neutral); ``loi_anh_xa`` (cả hai tầng). ``do_tin_cay`` là ``chac`` hoặc ``khong_chac``;
``khong_chac`` thì bắt buộc có ``ghi_chu``.

**Nhãn tay cho E-05** (``manual_label``): tầng dương ``dung`` → 1, ``khong_khai_thac``/``khong_lien_quan`` → 0; tầng
neutral ``dung`` → 0, ``nghi_lo_hong`` → 1; ``loi_anh_xa`` → trống (loại khỏi phép tính).

Kết quả kiểm tra nhãn **không** được dùng để chọn siêu tham số hay ngưỡng: ``sbpvd.train`` không đọc ``data/audit``
hay ``results/audit`` (có test khẳng định).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable, Sequence

ROOT = Path(__file__).resolve().parents[3]
AUDIT_DIR = ROOT / "data" / "audit"
SPLITS_DIR = ROOT / "data" / "splits"
SAMPLE_FILES = (ROOT / "data" / "samples" / "sbp_dataset.jsonl", ROOT / "data" / "samples" / "smartbugs_wild.jsonl")
RESULTS_CSV = ROOT / "results" / "audit" / "label-audit.csv"
REPORT_MD = ROOT / "docs" / "reports" / "label-audit.md"

STRATA = ("duong", "neutral")
CODES = {"duong": ("dung", "khong_khai_thac", "khong_lien_quan", "loi_anh_xa"),
         "neutral": ("dung", "nghi_lo_hong", "loi_anh_xa")}
ALL_CODES = ("dung", "khong_khai_thac", "khong_lien_quan", "nghi_lo_hong", "loi_anh_xa")
CONFIDENCE = ("chac", "khong_chac")
AUDIT_COLUMNS = ("item_id", "ket_qua", "do_tin_cay", "ghi_chu", "nguoi_cham")
ADJ_COLUMNS = ("item_id", "ket_qua", "ly_do", "nguoi_phan_xu")
ITEM_COLUMNS = ("item_id", "stratum", "graph_id", "node_id", "sample_id", "file_path", "solc_version", "contract",
                "function", "start_line", "end_line", "node_kind", "call_kind", "auto_label", "variant",
                "neutral_source", "sbp", "original_file")
N_PER_STRATUM = 75
SEED = 20261207
BOOTSTRAP = 2000


class AuditError(ValueError):
    """Tệp chấm sai giao thức (thiếu mục, mã lạ, lượt 1 bị sửa sau khi khóa…)."""


# ---------------------------------------------------------------------------
# Lấy mẫu và phiếu chấm
# ---------------------------------------------------------------------------

def stratum_of(node: dict[str, Any]) -> str | None:
    if node.get("virtual"):
        return None
    if node["label"] == 1:
        return "duong"
    if node.get("call_kind") is not None:
        return "neutral"
    return None


def candidates(graphs: Iterable[dict[str, Any]]) -> dict[str, list[tuple[str, int]]]:
    """{tầng: [(graph_id, node_id)]} theo thứ tự đầu vào."""
    out: dict[str, list[tuple[str, int]]] = {s: [] for s in STRATA}
    for g in graphs:
        for n in g["nodes"]:
            s = stratum_of(n)
            if s is not None:
                out[s].append((g["graph_id"], n["id"]))
    return out


def draw(cands: dict[str, list[tuple[str, int]]], n: int = N_PER_STRATUM, seed: int = SEED
         ) -> list[tuple[str, str, int]]:
    """[(tầng, graph_id, node_id)] đã xáo: ngẫu nhiên đơn không hoàn lại trong từng tầng, rồi xáo thứ tự mục."""
    rng = random.Random(seed)
    picked: list[tuple[str, str, int]] = []
    for s in STRATA:
        pool = sorted(cands[s])
        if len(pool) < n:
            raise AuditError(f"tầng {s} chỉ có {len(pool)} câu lệnh, cần {n}")
        picked += [(s, gid, nid) for gid, nid in rng.sample(pool, n)]
    rng.shuffle(picked)
    return picked


def iter_jsonl(path: Path) -> Iterable[dict[str, Any]]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


_SID = re.compile(r'"sample_id":\s*"([^"]+)"')


def samples_by_id(wanted: set[str], paths: Sequence[Path] = SAMPLE_FILES) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for p in paths:
        with open(p, encoding="utf-8") as f:
            for line in f:
                m = _SID.search(line)
                if m and m.group(1) in wanted:
                    found[m.group(1)] = json.loads(line)
    return found


def function_lines(file_path: str | Path, function_src: str, base: Path = ROOT) -> tuple[int, list[str]]:
    """(dòng đầu, các dòng) của hàm theo ``function_src`` (byte) trong tệp (đường dẫn tuyệt đối hoặc tính từ ``base``)."""
    start, length = (int(x) for x in function_src.split(":")[:2])
    data = (base / file_path).read_bytes()
    first = data[:start].count(b"\n") + 1
    text = data[start:start + length].decode("utf-8", errors="replace")
    line_start = data.rfind(b"\n", 0, start) + 1               # in cả phần đầu dòng của dòng đầu tiên
    prefix = data[line_start:start].decode("utf-8", errors="replace")
    return first, (prefix + text).split("\n")


def sheet(item: dict[str, Any], graph: dict[str, Any], base: Path = ROOT) -> str:
    """Phiếu chấm Markdown của một mục: thông tin, rồi mã cả hàm với câu lệnh được đánh dấu ``>>``.

    Mã lấy từ **tệp chứa hàm** (``eval.graph_source``). Tệp đó có thể là một tệp được import chứ không phải
    ``file_path``, và ``span`` của nút tính trên tệp đó."""
    from sbpvd.eval.graph_source import function_source

    src = function_source(graph, base)
    first, lines = function_lines(src.path, graph["function_src"], base)
    lo, hi = int(item["start_line"]), int(item["end_line"])
    body = []
    for i, text in enumerate(lines):
        no = first + i
        body.append(f"{'>>' if lo <= no <= hi else '  '} {no:5d} | {text.rstrip()}")
    info = [
        f"# Mục {item['item_id']}",
        "",
        f"- Tệp: `{item['file_path']}` (solc {item['solc_version']})",
        *([] if src.is_main else [f"- Hàm nằm trong tệp được import `{src.name}` "
                                  f"(`{Path(os.path.relpath(src.path, base)).as_posix()}`); số dòng tính theo tệp này"]),
        f"- Hợp đồng, hàm: `{item['contract']}.{item['function']}`",
        f"- Câu lệnh được đánh dấu: dòng {lo}–{hi} (nút `{item['node_kind']}`)",
        f"- Nhãn tự động: **{item['auto_label']}**; `call_kind`: `{item['call_kind']}`",
        f"- Loại mẫu: `{item['variant']}`" + (f"; `neutral_source`: `{item['neutral_source']}`"
                                              if item["neutral_source"] else ""),
    ]
    if item["sbp"]:
        info.append(f"- Khóa đã gỡ khỏi hàm này (mã bên dưới là bản đã gỡ): {item['sbp']}; tệp gốc còn khóa: "
                    f"`{item['original_file']}`")
    info.append(f"- Tầng: `{item['stratum']}`. Mã kết quả hợp lệ: {', '.join(CODES[item['stratum']])}")
    return "\n".join(info) + "\n\n```solidity\n" + "\n".join(body) + "\n```\n"


def _sbp_text(sample: dict[str, Any]) -> str:
    return "; ".join(f"{s.get('type')} `{s.get('name')}` ({s.get('pattern')})" for s in sample.get("sbp") or [])


def run_sample(graphs_path: Path = SPLITS_DIR / "test.jsonl", out_dir: Path = AUDIT_DIR, *,
               n: int = N_PER_STRATUM, seed: int = SEED, sample_files: Sequence[Path] = SAMPLE_FILES,
               base: Path = ROOT) -> dict[str, Any]:
    from sbpvd.data.sbp_strip import variant_for_path

    cands = candidates(iter_jsonl(graphs_path))
    picked = draw(cands, n, seed)
    wanted = {(gid, nid) for _, gid, nid in picked}
    graphs: dict[str, dict[str, Any]] = {}
    for g in iter_jsonl(graphs_path):
        if any((g["graph_id"], node["id"]) in wanted for node in g["nodes"]):
            graphs[g["graph_id"]] = g
    samples = samples_by_id({g["sample_id"] for g in graphs.values()}, sample_files)
    items = []
    for i, (stratum, gid, nid) in enumerate(picked, start=1):
        g = graphs[gid]
        node = next(x for x in g["nodes"] if x["id"] == nid)
        s = samples.get(g["sample_id"], {})
        variant = variant_for_path(g["file_path"]) if g["file_path"].startswith("data/variants/") else None
        items.append({"item_id": f"A{i:03d}", "stratum": stratum, "graph_id": gid, "node_id": nid,
                      "sample_id": g["sample_id"], "file_path": g["file_path"], "solc_version": g["solc_version"],
                      "contract": g["contract"], "function": g["function"],
                      "start_line": node["span"]["start_line"], "end_line": node["span"]["end_line"],
                      "node_kind": node["kind"], "call_kind": node.get("call_kind") or "", "auto_label": node["label"],
                      "variant": s.get("variant", ""), "neutral_source": s.get("neutral_source") or "",
                      "sbp": _sbp_text(s), "original_file": (variant or {}).get("unit_path", "") if variant else ""})
    out_dir.mkdir(parents=True, exist_ok=True)
    write_csv(out_dir / "items.csv", items, ITEM_COLUMNS)
    sheets = out_dir / "sheets"
    sheets.mkdir(exist_ok=True)
    for it in items:
        (sheets / f"{it['item_id']}.md").write_text(sheet(it, graphs[it["graph_id"]], base), encoding="utf-8")
    write_csv(out_dir / "audit_template.csv", [{"item_id": it["item_id"]} for it in items], AUDIT_COLUMNS)
    info = {"seed": seed, "n_per_stratum": n, "population": {s: len(cands[s]) for s in STRATA},
            "graphs": graphs_path.name, "graphs_sha256": sha256_file(graphs_path),
            "items_sha256": sha256_file(out_dir / "items.csv"),
            "strata_in_items": dict(Counter(it["stratum"] for it in items))}
    (out_dir / "sample.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return info


# ---------------------------------------------------------------------------
# Tệp CSV, kiểm tra, khóa
# ---------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_csv(path: Path, rows: Iterable[dict[str, Any]], columns: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(columns), lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in columns})


def read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [{k: (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]


def check_audit(rows: list[dict[str, str]], items: list[dict[str, str]]) -> list[str]:
    """Lỗi của một lượt chấm so với ``items.csv``; rỗng nghĩa là đạt (đủ 100% mục, không ô trống bắt buộc)."""
    issues: list[str] = []
    stratum = {it["item_id"]: it["stratum"] for it in items}
    seen: Counter = Counter(r.get("item_id", "") for r in rows)
    for item_id, c in seen.items():
        if c > 1:
            issues.append(f"{item_id}: chấm {c} lần")
        if item_id not in stratum:
            issues.append(f"{item_id!r}: không có trong items.csv")
    for item_id in stratum:
        if item_id not in seen:
            issues.append(f"{item_id}: chưa chấm")
    for r in rows:
        item_id = r.get("item_id", "")
        if item_id not in stratum:
            continue
        if r.get("ket_qua") not in CODES[stratum[item_id]]:
            issues.append(f"{item_id}: ket_qua {r.get('ket_qua')!r} không hợp lệ cho tầng {stratum[item_id]}")
        if r.get("do_tin_cay") not in CONFIDENCE:
            issues.append(f"{item_id}: do_tin_cay {r.get('do_tin_cay')!r} phải là chac hoặc khong_chac")
        if r.get("do_tin_cay") == "khong_chac" and not r.get("ghi_chu"):
            issues.append(f"{item_id}: không chắc nhưng thiếu ghi_chu")
        if not r.get("nguoi_cham"):
            issues.append(f"{item_id}: thiếu nguoi_cham")
    return issues


def make_lock(path: Path) -> dict[str, Any]:
    return {"file": path.name, "sha256": sha256_file(path), "rows": len(read_csv(path))}


def verify_lock(path: Path, lock: dict[str, Any]) -> None:
    actual = sha256_file(path)
    if actual != lock["sha256"]:
        raise AuditError(f"{path.name} đã bị sửa sau khi khóa (sha256 {actual[:12]}… ≠ {lock['sha256'][:12]}…)")


def disagreements(a1: list[dict[str, str]], a2: list[dict[str, str]], items: list[dict[str, str]]
                  ) -> list[dict[str, str]]:
    r1 = {r["item_id"]: r for r in a1}
    r2 = {r["item_id"]: r for r in a2}
    out = []
    for it in items:
        x, y = r1[it["item_id"]], r2[it["item_id"]]
        if x["ket_qua"] != y["ket_qua"]:
            out.append({"item_id": it["item_id"], "stratum": it["stratum"], "luot_1": x["ket_qua"],
                        "ghi_chu_1": x["ghi_chu"], "luot_2": y["ket_qua"], "ghi_chu_2": y["ghi_chu"]})
    return out


# ---------------------------------------------------------------------------
# Số liệu
# ---------------------------------------------------------------------------

def wilson(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def cohen_kappa(a: Sequence[str], b: Sequence[str]) -> float | None:
    """κ = (p_o − p_e)/(1 − p_e); None khi p_e = 1 (không xác định)."""
    n = len(a)
    if n == 0 or n != len(b):
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    if pe >= 1:
        return None
    return (po - pe) / (1 - pe)


def percentile(xs: Sequence[float], q: float) -> float:
    s = sorted(xs)
    if not s:
        return math.nan
    pos = (len(s) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def manual_label(stratum: str, code: str) -> int | None:
    if code == "loi_anh_xa":
        return None
    if stratum == "duong":
        return 1 if code == "dung" else 0
    return 1 if code == "nghi_lo_hong" else 0


def summarize(items: list[dict[str, str]], a1: list[dict[str, str]], a2: list[dict[str, str]],
              final: dict[str, str], population: dict[str, int], *, seed: int = 0, reps: int = BOOTSTRAP
              ) -> dict[str, Any]:
    """Tỷ lệ đúng (Wilson theo tầng; gia trọng N_h với bootstrap phân tầng) và kappa (bootstrap theo mục)."""
    by_stratum: dict[str, list[int]] = defaultdict(list)
    for it in items:
        by_stratum[it["stratum"]].append(int(final[it["item_id"]] == "dung"))
    strata = {}
    for s in STRATA:
        xs = by_stratum[s]
        lo, hi = wilson(sum(xs), len(xs))
        codes = Counter(final[it["item_id"]] for it in items if it["stratum"] == s)
        strata[s] = {"n": len(xs), "dung": sum(xs), "rate": sum(xs) / len(xs) if xs else math.nan,
                     "wilson_95": [lo, hi], "codes": dict(sorted(codes.items())), "population": population[s]}
    total = sum(population[s] for s in STRATA)
    weights = {s: population[s] / total for s in STRATA}
    weighted = sum(weights[s] * strata[s]["rate"] for s in STRATA)
    rng = random.Random(seed)
    boots = []
    for _ in range(reps):
        boots.append(sum(weights[s] * (sum(rng.choice(by_stratum[s]) for _ in by_stratum[s]) / len(by_stratum[s]))
                         for s in STRATA))
    r1 = {r["item_id"]: r["ket_qua"] for r in a1}
    r2 = {r["item_id"]: r["ket_qua"] for r in a2}
    ids = [it["item_id"] for it in items]
    five_a, five_b = [r1[i] for i in ids], [r2[i] for i in ids]
    bin_a = ["dung" if x == "dung" else "khong" for x in five_a]
    bin_b = ["dung" if x == "dung" else "khong" for x in five_b]
    kappas: dict[str, Any] = {}
    for name, (xa, xb) in {"five_codes": (five_a, five_b), "binary": (bin_a, bin_b)}.items():
        k = cohen_kappa(xa, xb)
        rng = random.Random(seed)
        ks, undefined = [], 0
        for _ in range(reps):
            idx = [rng.randrange(len(ids)) for _ in ids]
            kb = cohen_kappa([xa[i] for i in idx], [xb[i] for i in idx])
            if kb is None:
                undefined += 1
            else:
                ks.append(kb)
        kappas[name] = {"kappa": k, "bootstrap_95": [percentile(ks, 0.025), percentile(ks, 0.975)],
                        "bootstrap_undefined": undefined,
                        "agreement": sum(x == y for x, y in zip(xa, xb)) / len(ids)}
    return {"strata": strata, "weights": weights, "weighted_rate": weighted,
            "weighted_bootstrap_95": [percentile(boots, 0.025), percentile(boots, 0.975)],
            "kappa": kappas, "items": len(items), "disagreements": sum(r1[i] != r2[i] for i in ids),
            "bootstrap": {"reps": reps, "seed": seed}}


def _pct(x: float) -> str:
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.1f}%".replace(".", ",")


def _num(x: float | None, nd: int = 3) -> str:
    return "không xác định" if x is None else f"{x:.{nd}f}".replace(".", ",")


def report_md(summary: dict[str, Any], sample_info: dict[str, Any], lock: dict[str, Any], raters: dict[str, str],
              adjudicated: list[dict[str, str]]) -> str:
    st = summary["strata"]
    names = {"duong": "Dương (nhãn tự động 1)", "neutral": "Neutral có lời gọi ra ngoài"}
    lines = [
        "# Kiểm tra nhãn bằng tay (D-07, D-09)", "",
        "Sinh bằng `python -m sbpvd.data.audit report`. Giao thức: `docs/specs/audit-protocol.md`.", "",
        f"**Người chấm là tác tử AI, không phải người.** Lượt 1: {raters['1']}. Lượt 2: {raters['2']}. "
        f"Phân xử: {raters['adj']}. Đọc mọi con số dưới đây là mức đồng thuận giữa hai lượt chấm của mô hình ngôn ngữ, "
        "theo cùng một giao thức; chúng không thay được kiểm tra của chuyên gia.", "",
        "## 1. Mẫu", "",
        f"- Lấy từ `{sample_info['graphs']}` của `data-v1` (sha256 `{sample_info['graphs_sha256'][:12]}…`), "
        f"seed {sample_info['seed']}, {sample_info['n_per_stratum']} câu lệnh mỗi tầng, ngẫu nhiên đơn không hoàn lại.",
        f"- Cỡ tổng thể: tầng dương N = {st['duong']['population']:,}, tầng neutral có lời gọi N = "
        f"{st['neutral']['population']:,}.".replace(",", "."),
        f"- Lượt 1 khóa bằng sha256 `{lock['sha256'][:16]}…` trước khi đọc lượt 2.", "",
        "## 2. Tỷ lệ nhãn đúng", "",
        "| Tầng | n | Đúng | Tỷ lệ đúng | Khoảng Wilson 95% | Phân bố kết quả cuối |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for s in STRATA:
        x = st[s]
        codes = ", ".join(f"`{k}` {v}" for k, v in x["codes"].items())
        lines.append(f"| {names[s]} | {x['n']} | {x['dung']} | {_pct(x['rate'])} | "
                     f"{_pct(x['wilson_95'][0])} – {_pct(x['wilson_95'][1])} | {codes} |")
    lo, hi = summary["weighted_bootstrap_95"]
    lines += [
        "",
        f"Tỷ lệ đúng chung, gia trọng theo cỡ tầng (trọng số dương {_num(summary['weights']['duong'])}, neutral "
        f"{_num(summary['weights']['neutral'])}): **{_pct(summary['weighted_rate'])}**, khoảng bootstrap phân tầng 95% "
        f"{_pct(lo)} – {_pct(hi)} ({summary['bootstrap']['reps']} lần lặp, seed {summary['bootstrap']['seed']}).", "",
        "Một mục được tính là đúng khi kết quả cuối là `dung`. `loi_anh_xa` được tính là không đúng.", "",
        "## 3. Độ đồng thuận giữa hai lượt", "",
        "| Thang | Tỷ lệ trùng | Cohen's κ | Khoảng bootstrap 95% |", "| --- | --- | --- | --- |",
    ]
    for key, label in (("five_codes", "5 mã kết quả"), ("binary", "đúng / không đúng")):
        k = summary["kappa"][key]
        note = f" ({k['bootstrap_undefined']} lần lặp κ không xác định, bị bỏ)" if k["bootstrap_undefined"] else ""
        lines.append(f"| {label} | {_pct(k['agreement'])} | {_num(k['kappa'])} | "
                     f"{_num(k['bootstrap_95'][0])} – {_num(k['bootstrap_95'][1])}{note} |")
    lines += ["", f"## 4. Phân xử ({summary['disagreements']} bất đồng)", "",
              "| Mục | Tầng | Lượt 1 | Lượt 2 | Kết quả cuối | Lý do |", "| --- | --- | --- | --- | --- | --- |"]
    for d in adjudicated:
        lines.append(f"| {d['item_id']} | {d['stratum']} | `{d['luot_1']}` | `{d['luot_2']}` | `{d['ket_qua']}` | "
                     f"{d['ly_do'].replace('|', '/')} |")
    lines += ["", "## 5. Dùng kết quả", "",
              "- `results/audit/label-audit.csv`: nhãn tay (`manual_label`) của 150 câu lệnh cho E-05 (đánh giá lại "
              "trên nhãn tay). Mục `loi_anh_xa` để trống nhãn tay và bị loại khỏi phép tính.",
              "- Kết quả này không được dùng để chọn siêu tham số hay ngưỡng.", ""]
    return "\n".join(lines)


def run_report(audit_dir: Path = AUDIT_DIR, results_csv: Path = RESULTS_CSV, report_path: Path = REPORT_MD
               ) -> dict[str, Any]:
    items = read_csv(audit_dir / "items.csv")
    lock = json.loads((audit_dir / "audit_1.lock.json").read_text(encoding="utf-8"))
    verify_lock(audit_dir / "audit_1.csv", lock)
    a1, a2 = read_csv(audit_dir / "audit_1.csv"), read_csv(audit_dir / "audit_2.csv")
    for name, rows in (("audit_1.csv", a1), ("audit_2.csv", a2)):
        issues = check_audit(rows, items)
        if issues:
            raise AuditError(f"{name}: {len(issues)} lỗi: {issues[:3]}")
    dis = disagreements(a1, a2, items)
    adj_path = audit_dir / "adjudication.csv"
    adj = {r["item_id"]: r for r in read_csv(adj_path)} if adj_path.exists() else {}
    missing = [d["item_id"] for d in dis if d["item_id"] not in adj]
    if missing:
        raise AuditError(f"còn {len(missing)} bất đồng chưa phân xử: {missing[:5]}")
    stratum = {it["item_id"]: it["stratum"] for it in items}
    for d in dis:
        r = adj[d["item_id"]]
        if r.get("ket_qua") not in CODES[stratum[d["item_id"]]] or not r.get("ly_do"):
            raise AuditError(f"{d['item_id']}: phân xử thiếu mã hợp lệ hoặc lý do")
    r1 = {r["item_id"]: r for r in a1}
    final = {i: (adj[i]["ket_qua"] if i in adj and any(d["item_id"] == i for d in dis) else r1[i]["ket_qua"])
             for i in stratum}
    info = json.loads((audit_dir / "sample.json").read_text(encoding="utf-8"))
    summary = summarize(items, a1, a2, final, info["population"])
    rows = []
    for it in items:
        code = final[it["item_id"]]
        ml = manual_label(it["stratum"], code)
        rows.append({"item_id": it["item_id"], "stratum": it["stratum"], "graph_id": it["graph_id"],
                     "node_id": it["node_id"], "auto_label": it["auto_label"], "call_kind": it["call_kind"],
                     "luot_1": r1[it["item_id"]]["ket_qua"],
                     "luot_2": next(r["ket_qua"] for r in a2 if r["item_id"] == it["item_id"]),
                     "category": code, "manual_label": "" if ml is None else ml})
    cols = ("item_id", "stratum", "graph_id", "node_id", "auto_label", "call_kind", "luot_1", "luot_2", "category",
            "manual_label")
    write_csv(audit_dir / "audit_final.csv", rows, cols)
    write_csv(results_csv, rows, cols)
    raters = {"1": sorted({r["nguoi_cham"] for r in a1})[0], "2": sorted({r["nguoi_cham"] for r in a2})[0],
              "adj": ", ".join(sorted({adj[d["item_id"]]["nguoi_phan_xu"] for d in dis})) or "không cần"}
    adjudicated = [{**d, "ket_qua": adj[d["item_id"]]["ket_qua"], "ly_do": adj[d["item_id"]]["ly_do"]} for d in dis]
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report_md(summary, info, lock, raters, adjudicated), encoding="utf-8")
    (audit_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n",
                                            encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Kiểm tra nhãn bằng tay (D-07, D-09).")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sample", help="lấy mẫu từ test của data-v1 và sinh phiếu chấm")
    s.add_argument("--graphs", default="data/splits/test.jsonl")
    s.add_argument("--out", default="data/audit")
    s.add_argument("--n", type=int, default=N_PER_STRATUM)
    s.add_argument("--seed", type=int, default=SEED)
    c = sub.add_parser("check", help="kiểm tra một lượt chấm")
    c.add_argument("audit")
    c.add_argument("--items", default="data/audit/items.csv")
    lk = sub.add_parser("lock", help="khóa lượt 1 bằng sha256")
    lk.add_argument("audit")
    ag = sub.add_parser("agree", help="so hai lượt, ghi danh sách bất đồng")
    ag.add_argument("--dir", default="data/audit")
    rp = sub.add_parser("report", help="tổng hợp sau phân xử")
    rp.add_argument("--dir", default="data/audit")
    args = p.parse_args(argv)
    resolve = lambda x: Path(x) if Path(x).is_absolute() else ROOT / x  # noqa: E731
    try:
        if args.cmd == "sample":
            info = run_sample(resolve(args.graphs), resolve(args.out), n=args.n, seed=args.seed)
            print(json.dumps(info, ensure_ascii=False, indent=1))
        elif args.cmd == "check":
            issues = check_audit(read_csv(resolve(args.audit)), read_csv(resolve(args.items)))
            for i in issues[:50]:
                print(f"  {i}")
            print(f"[{'OK' if not issues else 'LỖI'}] {args.audit}: {len(issues)} lỗi")
            return 0 if not issues else 1
        elif args.cmd == "lock":
            path = resolve(args.audit)
            lock = make_lock(path)
            out = path.with_name(path.stem + ".lock.json")
            out.write_text(json.dumps(lock, indent=1) + "\n", encoding="utf-8")
            print(f"Đã khóa {path.name}: sha256 {lock['sha256']} → {out.name}")
        elif args.cmd == "agree":
            d = resolve(args.dir)
            lock = json.loads((d / "audit_1.lock.json").read_text(encoding="utf-8"))
            verify_lock(d / "audit_1.csv", lock)
            items = read_csv(d / "items.csv")
            dis = disagreements(read_csv(d / "audit_1.csv"), read_csv(d / "audit_2.csv"), items)
            write_csv(d / "disagreements.csv", dis, ("item_id", "stratum", "luot_1", "ghi_chu_1", "luot_2",
                                                     "ghi_chu_2"))
            print(f"{len(dis)}/{len(items)} mục bất đồng → {d / 'disagreements.csv'}")
        else:
            summary = run_report(resolve(args.dir))
            print(json.dumps({k: summary[k] for k in ("weighted_rate", "weighted_bootstrap_95", "disagreements")},
                             ensure_ascii=False))
    except (AuditError, OSError, KeyError) as exc:
        print(f"[LỖI] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
