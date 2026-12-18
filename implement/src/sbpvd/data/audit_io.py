"""Kiểm tra nhãn tràn số của X-04 (``docs/specs/overflow-label-spec.md`` mục 11, quy trình ``audit-protocol.md`` mục 8).

Cùng quy trình hai lượt độc lập với D-07 (``sbpvd.data.audit``), khác ở tổng thể, tầng và mã kết quả:

- tổng thể: nút câu lệnh không ảo trong ``data/splits-io/test.jsonl`` của ``data-io-v1``;
- tầng ``duong``: nút nhãn 1 (câu lệnh chứa phép đã gỡ khỏi SafeMath, mẫu ``stripped``);
- tầng ``ung_vien``: nút nhãn 0 có phép số học trần (``arith_ops`` khác rỗng);
- 50 nút mỗi tầng, ngẫu nhiên đơn, không hoàn lại, seed ``SEED``; trộn hai tầng rồi đánh số ``T001`` … ``T100``.

**Câu hỏi chấm** (cả hai tầng): *phép ``+``, ``-``, ``*`` trần ở câu lệnh được đánh dấu có thể tràn số khi không có
SafeMath không?* Mã kết quả (cột ``ket_qua``):

- ``co_the_tran``: có giá trị đầu vào hợp lệ làm phép tính tràn (hoặc âm với ``-``);
- ``da_kiem_tra_truoc``: không tràn được, vì giá trị đã được kiểm tra hoặc bị giới hạn trước trong hàm
  (``require(a >= b)``, vòng lặp có cận nhỏ, hằng số…);
- ``khong_ro``: không kết luận được từ mã đang thấy (phụ thuộc trạng thái hay hợp đồng khác);
- ``loi_anh_xa``: dòng được đánh dấu không phải câu lệnh có phép số học, hoặc không khớp mã của hàm.

Nhãn 1 hợp lý khi ``co_the_tran``; nhãn 0 hợp lý khi ``da_kiem_tra_truoc``. Kết quả chỉ để báo cáo, không dùng để chọn
siêu tham số, ngưỡng hay cấu hình.

Các lệnh (trong ``implement/``)::

    python -m sbpvd.data.audit_io sample                           # → data/audit-io/: items.csv, sheets/, mẫu CSV
    python -m sbpvd.data.audit_io check data/audit-io/audit_1.csv  # đủ mục, mã hợp lệ, ghi chú
    python -m sbpvd.data.audit_io lock data/audit-io/audit_1.csv   # khóa lượt 1 trước khi nhận lượt 2
    python -m sbpvd.data.audit_io agree                            # → data/audit-io/disagreements.csv
    python -m sbpvd.data.audit_io report                           # → results/x04/audit.json, docs/reports/label-audit-io.md
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Sequence

from sbpvd.data import audit as A

ROOT = Path(__file__).resolve().parents[3]
AUDIT_DIR = ROOT / "data" / "audit-io"
GRAPHS = ROOT / "data" / "splits-io" / "test.jsonl"
SAMPLE_FILES = (ROOT / "data" / "io" / "samples" / "sbp_dataset.jsonl",
                ROOT / "data" / "io" / "samples" / "smartbugs_wild.jsonl")
RESULTS_JSON = ROOT / "results" / "x04" / "audit.json"
REPORT_MD = ROOT / "docs" / "reports" / "label-audit-io.md"

STRATA = ("duong", "ung_vien")
CODES = ("co_the_tran", "da_kiem_tra_truoc", "khong_ro", "loi_anh_xa")
AGREES_WITH_LABEL = {"duong": "co_the_tran", "ung_vien": "da_kiem_tra_truoc"}
ITEM_COLUMNS = ("item_id", "stratum", "graph_id", "node_id", "sample_id", "file_path", "code_file", "function_src",
                "solc_version",
                "contract", "function", "start_line", "end_line", "node_kind", "arith_ops", "auto_label", "variant",
                "neutral_source", "sbp", "original_file")
N_PER_STRATUM = 50
SEED = 20261217


def stratum_of(node: dict[str, Any]) -> str | None:
    if node.get("virtual"):
        return None
    if node["label"] == 1:
        return "duong"
    if node.get("arith_ops"):
        return "ung_vien"
    return None


def candidates(graphs: Iterable[dict[str, Any]]) -> dict[str, list[tuple[str, int]]]:
    out: dict[str, list[tuple[str, int]]] = {s: [] for s in STRATA}
    for g in graphs:
        if g.get("vulnerability") != "integer-overflow":
            raise A.AuditError(f"{g.get('graph_id')}: không phải đồ thị tràn số (vulnerability "
                               f"{g.get('vulnerability')!r})")
        for n in g["nodes"]:
            s = stratum_of(n)
            if s is not None:
                out[s].append((g["graph_id"], n["id"]))
    return out


def draw(cands: dict[str, list[tuple[str, int]]], n: int = N_PER_STRATUM, seed: int = SEED
         ) -> list[tuple[str, str, int]]:
    rng = random.Random(seed)
    picked: list[tuple[str, str, int]] = []
    for s in STRATA:
        pool = sorted(cands[s])
        if len(pool) < n:
            raise A.AuditError(f"tầng {s} chỉ có {len(pool)} câu lệnh, cần {n}")
        picked += [(s, gid, nid) for gid, nid in rng.sample(pool, n)]
    rng.shuffle(picked)
    return picked


def code_file(graph: dict[str, Any], sample: dict[str, Any]) -> str:
    """Tệp chứa đúng các byte của hàm: tệp biến thể với mẫu ``stripped``, tệp gốc ``data/raw/<nguồn>/<source_ref>``
    với mẫu ``original_unguarded`` (``file_path`` của mẫu gốc là tệp chính của đơn vị, hàm có thể nằm ở tệp import)."""
    if sample.get("variant") == "stripped":
        return graph["file_path"]
    return f"data/raw/{sample['source_dataset']}/{sample['source_ref']}"


def _sbp_text(sample: dict[str, Any]) -> str:
    sbp = sample.get("sbp") or []
    names = Counter(s.get("name") for s in sbp)
    return "; ".join(f"`{name}` × {k}" for name, k in sorted(names.items()))


def sheet(item: dict[str, Any], base: Path = ROOT) -> str:
    first, lines = A.function_lines(item["code_file"], item["function_src"], base)
    lo, hi = int(item["start_line"]), int(item["end_line"])
    body = [f"{'>>' if lo <= first + i <= hi else '  '} {first + i:5d} | {text.rstrip()}" for i, text in enumerate(lines)]
    info = [
        f"# Mục {item['item_id']}",
        "",
        f"- Tệp chứa hàm: `{item['code_file']}` (solc {item['solc_version']})",
        f"- Hợp đồng, hàm: `{item['contract']}.{item['function']}`",
        f"- Câu lệnh được đánh dấu: dòng {lo}–{hi} (nút `{item['node_kind']}`), phép số học trần: "
        f"{item['arith_ops'] or 'không có'}",
        f"- Nhãn tự động: **{item['auto_label']}**; loại mẫu: `{item['variant']}`"
        + (f"; `neutral_source`: `{item['neutral_source']}`" if item["neutral_source"] else ""),
    ]
    if item["sbp"]:
        info.append(f"- Lời gọi SafeMath đã gỡ khỏi hàm này (mã bên dưới là bản đã gỡ): {item['sbp']}; tệp gốc còn "
                    f"SafeMath: `{item['original_file']}`")
    info.append(f"- Tầng: `{item['stratum']}`. Mã kết quả hợp lệ: {', '.join(CODES)}")
    info.append("- Câu hỏi: phép `+`, `-`, `*` trần ở câu lệnh được đánh dấu có thể tràn số khi không có SafeMath không?")
    return "\n".join(info) + "\n\n```solidity\n" + "\n".join(body) + "\n```\n"


def run_sample(graphs_path: Path = GRAPHS, out_dir: Path = AUDIT_DIR, *, n: int = N_PER_STRATUM, seed: int = SEED,
               sample_files: Sequence[Path] = SAMPLE_FILES, base: Path = ROOT) -> dict[str, Any]:
    cands = candidates(A.iter_jsonl(graphs_path))
    picked = draw(cands, n, seed)
    wanted = {(gid, nid) for _, gid, nid in picked}
    graphs: dict[str, dict[str, Any]] = {}
    for g in A.iter_jsonl(graphs_path):
        if any((g["graph_id"], node["id"]) in wanted for node in g["nodes"]):
            graphs[g["graph_id"]] = g
    samples = A.samples_by_id({g["sample_id"] for g in graphs.values()}, sample_files)
    missing = sorted({g["sample_id"] for g in graphs.values()} - set(samples))
    if missing:
        raise A.AuditError(f"không thấy mẫu sample-v2 của {len(missing)} đồ thị, ví dụ {missing[0]}")
    items = []
    for i, (stratum, gid, nid) in enumerate(picked, start=1):
        g, s = graphs[gid], samples[graphs[gid]["sample_id"]]
        node = next(x for x in g["nodes"] if x["id"] == nid)
        items.append({"item_id": f"T{i:03d}", "stratum": stratum, "graph_id": gid, "node_id": nid,
                      "sample_id": g["sample_id"], "file_path": g["file_path"], "code_file": code_file(g, s),
                      "function_src": g["function_src"], "solc_version": g["solc_version"], "contract": g["contract"],
                      "function": g["function"], "start_line": node["span"]["start_line"],
                      "end_line": node["span"]["end_line"], "node_kind": node["kind"],
                      "arith_ops": " ".join(node.get("arith_ops") or []), "auto_label": node["label"],
                      "variant": s.get("variant", ""), "neutral_source": s.get("neutral_source") or "",
                      "sbp": _sbp_text(s),
                      "original_file": (f"data/raw/{s['source_dataset']}/{s['source_ref']}"
                                        if s.get("variant") == "stripped" else "")})
    out_dir.mkdir(parents=True, exist_ok=True)
    A.write_csv(out_dir / "items.csv", items, ITEM_COLUMNS)
    sheets = out_dir / "sheets"
    sheets.mkdir(exist_ok=True)
    for it in items:
        (sheets / f"{it['item_id']}.md").write_text(sheet(it, base), encoding="utf-8")
    A.write_csv(out_dir / "audit_template.csv", [{"item_id": it["item_id"]} for it in items], A.AUDIT_COLUMNS)
    info = {"seed": seed, "n_per_stratum": n, "population": {s: len(cands[s]) for s in STRATA},
            "graphs": graphs_path.name, "graphs_sha256": A.sha256_file(graphs_path),
            "items_sha256": A.sha256_file(out_dir / "items.csv"),
            "strata_in_items": dict(Counter(it["stratum"] for it in items))}
    (out_dir / "sample.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return info


def check_audit(rows: list[dict[str, str]], items: list[dict[str, str]]) -> list[str]:
    """Như ``audit.check_audit`` nhưng với bộ mã của X-04 (giống nhau ở cả hai tầng)."""
    issues: list[str] = []
    ids = {it["item_id"] for it in items}
    seen: Counter = Counter(r.get("item_id", "") for r in rows)
    issues += [f"{i}: chấm {c} lần" for i, c in seen.items() if c > 1]
    issues += [f"{i!r}: không có trong items.csv" for i in seen if i not in ids]
    issues += [f"{i}: chưa chấm" for i in sorted(ids) if i not in seen]
    for r in rows:
        i = r.get("item_id", "")
        if i not in ids:
            continue
        if r.get("ket_qua") not in CODES:
            issues.append(f"{i}: ket_qua {r.get('ket_qua')!r} không thuộc {', '.join(CODES)}")
        if r.get("do_tin_cay") not in A.CONFIDENCE:
            issues.append(f"{i}: do_tin_cay {r.get('do_tin_cay')!r} phải là chac hoặc khong_chac")
        if r.get("do_tin_cay") == "khong_chac" and not r.get("ghi_chu"):
            issues.append(f"{i}: không chắc nhưng thiếu ghi_chu")
        if not r.get("nguoi_cham"):
            issues.append(f"{i}: thiếu nguoi_cham")
    return issues


def final_rows(items: list[dict[str, str]], a1: list[dict[str, str]], a2: list[dict[str, str]],
               adj: list[dict[str, str]]) -> list[dict[str, str]]:
    """Kết quả cuối: mục hai lượt trùng nhau lấy kết quả chung; mục bất đồng lấy kết quả phân xử (bắt buộc có lý do)."""
    r1 = {r["item_id"]: r for r in a1}
    r2 = {r["item_id"]: r for r in a2}
    ra = {r["item_id"]: r for r in adj}
    out = []
    for it in items:
        i = it["item_id"]
        if r1[i]["ket_qua"] == r2[i]["ket_qua"]:
            code, how = r1[i]["ket_qua"], "trung"
        else:
            if i not in ra or not ra[i].get("ly_do") or ra[i].get("ket_qua") not in CODES:
                raise A.AuditError(f"{i}: hai lượt bất đồng nhưng adjudication.csv thiếu kết quả hợp lệ hoặc ly_do")
            code, how = ra[i]["ket_qua"], "phan_xu"
        out.append({"item_id": i, "stratum": it["stratum"], "graph_id": it["graph_id"], "node_id": it["node_id"],
                    "auto_label": it["auto_label"], "ket_qua": code, "cach": how})
    return out


def summarize(items: list[dict[str, str]], a1: list[dict[str, str]], a2: list[dict[str, str]],
              final: list[dict[str, str]]) -> dict[str, Any]:
    by: dict[str, Any] = {}
    for s in STRATA:
        rows = [r for r in final if r["stratum"] == s]
        n = len(rows)
        counts = Counter(r["ket_qua"] for r in rows)
        by[s] = {"n": n, "counts": {c: counts.get(c, 0) for c in CODES},
                 "share": {c: (counts.get(c, 0) / n if n else None) for c in CODES},
                 "wilson": {c: list(A.wilson(counts.get(c, 0), n)) for c in CODES},
                 "agrees_with_label": AGREES_WITH_LABEL[s]}
    k1 = {r["item_id"]: r["ket_qua"] for r in a1}
    k2 = {r["item_id"]: r["ket_qua"] for r in a2}
    order = [it["item_id"] for it in items]
    kappa = A.cohen_kappa([k1[i] for i in order], [k2[i] for i in order])
    return {"format": "x04-audit-v1", "strata": by, "kappa_4_codes": kappa,
            "agreement": sum(k1[i] == k2[i] for i in order) / len(order) if order else None,
            "disagreements": sum(k1[i] != k2[i] for i in order),
            "raters": sorted({r["nguoi_cham"] for r in a1} | {r["nguoi_cham"] for r in a2})}


def is_ai(name: str) -> bool:
    """Người chấm là tác tử AI khi tên theo quy ước ``AI-<số> (<mô hình>)`` của ``audit-protocol.md`` mục 3."""
    return name.strip().startswith("AI-")


def report_md(summary: dict[str, Any], sample_info: dict[str, Any]) -> str:
    """Báo cáo ngắn. Người chấm là tác tử AI thì ghi rõ và không gọi là chấm tay (``audit-protocol.md`` mục 6)."""
    people = list(summary["raters"]) + list(summary.get("adjudicators", []))
    ai = bool(people) and all(is_ai(x) for x in people)
    lines = ["# Kiểm tra nhãn tràn số (X-04)", "",
             "Sinh bởi `python -m sbpvd.data.audit_io report`. Không sửa tay. Quy trình: `docs/specs/audit-protocol.md` "
             "mục 8; câu hỏi chấm: phép trần ở câu lệnh có thể tràn khi không có SafeMath không.", ""]
    if ai:
        lines += ["**Người chấm là tác tử AI, không phải người.** Đọc mọi con số dưới đây là kết quả chấm của mô hình "
                  "ngôn ngữ theo cùng một giao thức; chúng không thay được kiểm tra của chuyên gia.", ""]
    lines += [f"- Mẫu: {sample_info['n_per_stratum']} câu lệnh mỗi tầng từ `{sample_info['graphs']}` (sha256 "
              f"`{sample_info['graphs_sha256'][:16]}…`), seed {sample_info['seed']}; tổng thể: "
              + ", ".join(f"{s} {sample_info['population'][s]}" for s in STRATA) + ".",
              f"- Người chấm: {', '.join(summary['raters'])}; phân xử: "
              f"{', '.join(summary.get('adjudicators', [])) or 'không cần (hai lượt trùng nhau)'}.",
              f"- Lượt 1 khóa bằng sha256 `{summary.get('audit_1_sha256', '')[:16]}…` trước khi đọc lượt 2.",
              f"- Đồng thuận giữa hai lượt: {A._pct(summary['agreement'])} ({summary.get('disagreements', 0)} mục bất "
              f"đồng, đã phân xử); Cohen's kappa (4 mã): {A._num(summary['kappa_4_codes'])}.", "",
             "| Tầng | n | " + " | ".join(f"`{c}`" for c in CODES) + " |",
             "| --- | --- |" + " --- |" * len(CODES)]
    for s in STRATA:
        st = summary["strata"][s]
        cells = []
        for c in CODES:
            lo, hi = st["wilson"][c]
            cells.append(f"{st['counts'][c]} ({A._pct(st['share'][c])}; [{A._pct(lo)}; {A._pct(hi)}])"
                         if st["n"] else "—")
        lines.append(f"| `{s}` | {st['n']} | " + " | ".join(cells) + " |")
    lines += ["", "Nhãn tự động hợp lý khi kết quả là `co_the_tran` (tầng `duong`) hoặc `da_kiem_tra_truoc` (tầng "
              "`ung_vien`). Khoảng trong ngoặc vuông là khoảng Wilson 95%."]
    return "\n".join(lines) + "\n"


def run_report(audit_dir: Path = AUDIT_DIR, results_json: Path = RESULTS_JSON, report_path: Path = REPORT_MD
               ) -> dict[str, Any]:
    items = A.read_csv(audit_dir / "items.csv")
    a1, a2 = A.read_csv(audit_dir / "audit_1.csv"), A.read_csv(audit_dir / "audit_2.csv")
    lock = json.loads((audit_dir / "audit_1.lock.json").read_text(encoding="utf-8"))
    A.verify_lock(audit_dir / "audit_1.csv", lock)
    for name, rows in (("audit_1.csv", a1), ("audit_2.csv", a2)):
        issues = check_audit(rows, items)
        if issues:
            raise A.AuditError(f"{name}: {len(issues)} lỗi, ví dụ {issues[0]}")
    adj_path = audit_dir / "adjudication.csv"
    adj = A.read_csv(adj_path) if adj_path.exists() else []
    final = final_rows(items, a1, a2, adj)
    A.write_csv(audit_dir / "audit_final.csv", final, ("item_id", "stratum", "graph_id", "node_id", "auto_label",
                                                       "ket_qua", "cach"))
    sample_info = json.loads((audit_dir / "sample.json").read_text(encoding="utf-8"))
    summary = summarize(items, a1, a2, final)
    used = {r["item_id"] for r in final if r["cach"] == "phan_xu"}
    summary["adjudicators"] = sorted({r["nguoi_phan_xu"] for r in adj if r["item_id"] in used and r.get("nguoi_phan_xu")})
    summary["sample"] = sample_info
    summary["audit_1_sha256"] = lock["sha256"]
    results_json.parent.mkdir(parents=True, exist_ok=True)
    results_json.write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report_md(summary, sample_info), encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Chấm tay nhãn tràn số của X-04 (hai lượt độc lập, như D-07).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sample", help="lấy mẫu 50 + 50 câu lệnh từ test của data-io-v1 và sinh phiếu chấm")
    s.add_argument("--graphs", default=str(GRAPHS))
    s.add_argument("--out", default=str(AUDIT_DIR))
    s.add_argument("--n", type=int, default=N_PER_STRATUM)
    s.add_argument("--seed", type=int, default=SEED)
    c = sub.add_parser("check", help="kiểm tra một lượt chấm")
    c.add_argument("audit")
    c.add_argument("--items", default=str(AUDIT_DIR / "items.csv"))
    lk = sub.add_parser("lock", help="khóa lượt 1 bằng sha256")
    lk.add_argument("audit")
    ag = sub.add_parser("agree", help="so hai lượt, ghi danh sách bất đồng")
    ag.add_argument("--dir", default=str(AUDIT_DIR))
    rp = sub.add_parser("report", help="tổng hợp sau phân xử")
    rp.add_argument("--dir", default=str(AUDIT_DIR))
    args = ap.parse_args(argv)
    if args.cmd == "sample":
        info = run_sample(Path(args.graphs), Path(args.out), n=args.n, seed=args.seed)
        print(f"[OK] {sum(info['strata_in_items'].values())} mục → {args.out} (tổng thể {info['population']})")
        return 0
    if args.cmd == "check":
        issues = check_audit(A.read_csv(Path(args.audit)), A.read_csv(Path(args.items)))
        for x in issues:
            print(f"[LỖI] {x}")
        print(f"[{'OK' if not issues else '!!'}] {args.audit}: {len(issues)} lỗi")
        return 1 if issues else 0
    if args.cmd == "lock":
        path = Path(args.audit)
        lock = A.make_lock(path)
        out = path.with_name(path.stem + ".lock.json")
        out.write_text(json.dumps(lock, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"[OK] {out}: sha256 {lock['sha256'][:16]}…")
        return 0
    d = Path(args.dir)
    if args.cmd == "agree":
        items = A.read_csv(d / "items.csv")
        A.verify_lock(d / "audit_1.csv", json.loads((d / "audit_1.lock.json").read_text(encoding="utf-8")))
        rows = A.disagreements(A.read_csv(d / "audit_1.csv"), A.read_csv(d / "audit_2.csv"), items)
        A.write_csv(d / "disagreements.csv", rows, ("item_id", "stratum", "luot_1", "ghi_chu_1", "luot_2", "ghi_chu_2"))
        print(f"[OK] {len(rows)} mục bất đồng → {d / 'disagreements.csv'}")
        return 0
    summary = run_report(d)
    print(f"[OK] {RESULTS_JSON}; kappa 4 mã {A._num(summary['kappa_4_codes'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
