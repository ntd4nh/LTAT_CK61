"""Gỡ SBP và kiểm chứng biến thể (D-04; đặc tả P-02 mục 3.3, 4.2, 5, 8).

Đầu vào là ``data/sbp_hits.jsonl`` của D-03. Với mỗi tệp nguồn có SBP được nhận, sinh tối đa hai biến thể:
``strip-R1a`` (xóa mọi lời gọi modifier R1a được nhận trong tệp) và ``strip-R1b`` (xóa mọi câu lệnh khóa R1b được
nhận). Mỗi biến thể được:

1. tạo bằng cách xóa các byte span ``removed_src`` trên đúng byte của tệp gốc (R1a xóa thêm dấu cách hoặc tab liền
   trước, không xóa xuống dòng);
2. biên dịch lại bằng ``compile_file`` của D-02, cùng đơn vị biên dịch và cùng phiên bản solc, chỉ thay nội dung
   của tệp đó (``overrides``);
3. so AST: AST của mọi tệp trong đơn vị sau khi gỡ phải bằng AST trước khi gỡ trừ đúng các nút đã xóa
   (``ModifierInvocation`` với R1a, câu lệnh với R1b). Khi so, bỏ id, vị trí và các trường chứa id.

Biến thể không biên dịch được có ``status = strip_compile_failed``. Biến thể biên dịch được nhưng AST khác ngoài phần
đã xóa có ``status = ast_diff_mismatch``. D-05 chỉ dùng biến thể có ``status = ok``.

Dùng::

    python -m sbpvd.data.sbp_strip batch                 # cả corpus → data/variants/, docs/reports/sbp-strip-stats.md
    python -m sbpvd.data.sbp_strip file <tệp.sol> [--version 0.8.34]   # thử trên một tệp, in biến thể ra màn hình

Đọc lại một biến thể đã sinh::

    from sbpvd.data.sbp_strip import read_variants, compile_variant
    res = compile_variant(rec)                           # CompileResult của biến thể (dùng cache data/compiled)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Iterable

ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "data"
HITS_PATH = DATA_DIR / "sbp_hits.jsonl"
VARIANTS_DIR = DATA_DIR / "variants"
VARIANTS_PATH = VARIANTS_DIR / "variants.jsonl"
RUN_PATH = VARIANTS_DIR / "run.json"
REPORT_PATH = ROOT / "docs" / "reports" / "sbp-strip-stats.md"

SCHEMA_VERSION = "sbp-variant-v1"
VARIANT_KINDS = {"R1a": "strip-R1a", "R1b": "strip-R1b"}
STATUSES = ("ok", "strip_compile_failed", "ast_diff_mismatch", "strip_error")
STATEMENT_TYPES = frozenset({
    "ExpressionStatement", "IfStatement", "VariableDeclarationStatement", "Return", "EmitStatement", "Block",
    "RevertStatement", "Throw", "PlaceholderStatement", "WhileStatement", "DoWhileStatement", "ForStatement",
    "TryStatement", "InlineAssembly", "UncheckedBlock", "Break", "Continue"})

# Trường mang id hoặc vị trí: đổi khi xóa byte nên bỏ khi so AST.
_DROP_KEYS = frozenset({
    "id", "src", "nameLocation", "nativeSrc", "scope", "referencedDeclaration", "overloadedDeclarations",
    "linearizedBaseContracts", "contractDependencies", "usedErrors", "usedEvents", "baseFunctions", "baseModifiers",
    "exportedSymbols", "externalReferences", "internalFunctionIDs", "declaration", "assignments",
    "functionReturnParameters", "sourceUnit", "superFunction"})
_DROP_SUFFIXES = ("Location", "Locations")                      # memberLocation, nameLocations, …
_TYPE_ID_NUM = re.compile(r"_\$(\d+)")


# ---------------------------------------------------------------------------
# Xóa byte
# ---------------------------------------------------------------------------

def parse_src(src: str) -> tuple[int, int, int]:
    start, length, index = (int(x) for x in src.split(":"))
    return start, length, index


def removal_spans(data: bytes, srcs: Iterable[str], kind: str) -> list[tuple[int, int]]:
    """[(đầu, cuối)) byte sẽ xóa, đã sắp và gộp. R1a: lùi đầu qua dấu cách/tab liền trước (P-02 mục 3.3)."""
    spans = []
    for s in srcs:
        start, length, _ = parse_src(s)
        end = start + length
        if end > len(data) or length <= 0:
            raise ValueError(f"span {s} nằm ngoài tệp ({len(data)} byte)")
        if kind == "R1a":
            while start > 0 and data[start - 1:start] in (b" ", b"\t"):
                start -= 1
        spans.append((start, end))
    spans.sort()
    merged: list[tuple[int, int]] = []
    for a, b in spans:
        if merged and a < merged[-1][1]:
            raise ValueError(f"hai span chồng nhau: {merged[-1]} và {(a, b)}")
        merged.append((a, b))
    return merged


def apply_removals(data: bytes, spans: list[tuple[int, int]]) -> bytes:
    out, pos = [], 0
    for a, b in spans:
        out.append(data[pos:a])
        pos = b
    out.append(data[pos:])
    return b"".join(out)


def map_offset(offset: int, spans: list[tuple[int, int]]) -> int:
    """Vị trí byte ``offset`` của tệp gốc trong tệp đã xóa (``offset`` không nằm trong span bị xóa)."""
    return offset - sum(min(b, offset) - a for a, b in spans if a < offset)


def map_src(src: str, spans: list[tuple[int, int]]) -> str:
    start, length, index = parse_src(src)
    new_start, new_end = map_offset(start, spans), map_offset(start + length, spans)
    return f"{new_start}:{new_end - new_start}:{index}"


# ---------------------------------------------------------------------------
# So AST
# ---------------------------------------------------------------------------

def canonical(node: Any, skip: set[int] | None = None, skipped: list[str] | None = None) -> Any:
    """Bản AST không còn id/vị trí. Phần tử danh sách có byte đầu thuộc ``skip`` bị bỏ (ghi ``nodeType`` vào ``skipped``)."""
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            if k in _DROP_KEYS or k.endswith(_DROP_SUFFIXES):
                continue
            if k == "typeIdentifier" and isinstance(v, str):
                v = _TYPE_ID_NUM.sub("_$#", v)
            out[k] = canonical(v, skip, skipped)
        return out
    if isinstance(node, list):
        items = []
        for x in node:
            if skip and isinstance(x, dict) and "src" in x and parse_src(x["src"])[0] in skip:
                if skipped is not None:
                    skipped.append(x.get("nodeType", "?"))
                continue
            items.append(canonical(x, skip, skipped))
        return items
    return node


def ast_diff(before: dict, after: dict, file: str, removed_starts: set[int], kind: str) -> str | None:
    """None nếu AST sau khi gỡ = AST trước trừ đúng các nút đã xóa; không thì mô tả chỗ khác."""
    b_src, a_src = before.get("sources") or {}, after.get("sources") or {}
    if set(b_src) != set(a_src):
        return f"tập tệp khác nhau: {sorted(set(b_src) ^ set(a_src))}"
    for name in sorted(b_src):
        skipped: list[str] = []
        skip = removed_starts if name == file else None
        cb = canonical(b_src[name]["ast"], skip, skipped)
        ca = canonical(a_src[name]["ast"])
        if name == file:
            want = {"R1a": {"ModifierInvocation"}, "R1b": STATEMENT_TYPES}[kind]
            if len(skipped) != len(removed_starts) or not set(skipped) <= want:
                return f"{name}: nút bị xóa không đúng loại hoặc số lượng: {skipped} (cần {len(removed_starts)})"
        if cb != ca:
            return f"{name}: AST khác ngoài phần đã xóa ({_first_diff(cb, ca)})"
    return None


def _first_diff(a: Any, b: Any, path: str = "") -> str:
    if type(a) is not type(b):
        return f"{path or '/'}: kiểu khác"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if a.get(k) != b.get(k):
                return _first_diff(a.get(k), b.get(k), f"{path}/{k}")
    elif isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: {len(a)} so với {len(b)} phần tử"
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                return _first_diff(x, y, f"{path}/{i}")
    return f"{path or '/'}: {str(a)[:60]!r} ≠ {str(b)[:60]!r}"


# ---------------------------------------------------------------------------
# Gom ứng viên và sinh biến thể
# ---------------------------------------------------------------------------

def variant_id(unit_path: str, file: str, kind: str) -> str:
    return hashlib.sha256(f"{unit_path}\n{file}\n{kind}".encode()).hexdigest()[:16]


def plan_groups(records: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Mỗi (đơn vị, tệp, loại SBP) có ứng viên được nhận → một nhóm sẽ thành một biến thể."""
    groups: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    for r in records:
        for c in r["sbp"]:
            if not c["accepted"]:
                continue
            key = (r["unit_path"], r["solc_version"], r["file"], c["type"])
            g = groups.get(key)
            if g is None:
                g = groups[key] = {
                    "unit_path": r["unit_path"], "solc_version": r["solc_version"], "file": r["file"], "type": c["type"],
                    "meta": {k: r.get(k) for k in ("source_dataset", "contract_uid", "source_ref", "local_path",
                                                   "sha256", "compile_key")},
                    "functions": []}
            srcs = c["removed_src"] if isinstance(c["removed_src"], list) else [c["removed_src"]]
            g["functions"].append({"contract": r["contract"], "function": r["function"],
                                   "function_src": r["function_src"], "name": c["name"], "removed_src": srcs})
    return [groups[k] for k in sorted(groups)]


def _merge_functions(functions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_fn: dict[str, dict[str, Any]] = {}
    for f in functions:
        cur = by_fn.setdefault(f["function_src"], {"contract": f["contract"], "function": f["function"],
                                                   "function_src": f["function_src"], "names": [], "removed_src": []})
        cur["names"].append(f["name"])
        cur["removed_src"].extend(f["removed_src"])
    return sorted(by_fn.values(), key=lambda f: parse_src(f["function_src"])[0])


def strip_group(group: dict[str, Any], base: Path = ROOT, cache_dir: Path | None = None,
                out_dir: Path | None = VARIANTS_DIR) -> dict[str, Any]:
    """Sinh, biên dịch lại và kiểm chứng một biến thể. Trả về bản ghi ``sbp-variant-v1``."""
    from sbpvd.solidity.compile import CACHE_DIR, compile_file

    cache_dir = cache_dir or CACHE_DIR
    kind, file = group["type"], group["file"]
    vid = variant_id(group["unit_path"], file, kind)
    functions = _merge_functions(group["functions"])
    srcs = sorted({s for f in functions for s in f["removed_src"]}, key=lambda s: parse_src(s)[0])
    rec: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION, "variant_id": vid, "variant": VARIANT_KINDS[kind], "sbp_type": kind,
        **group["meta"], "unit_path": group["unit_path"], "file": file, "solc_version": group["solc_version"],
        "removed_src": srcs, "functions": functions, "status": None, "reason": None,
        "variant_path": None, "variant_sha256": None, "variant_compile_key": None, "removed_bytes": 0}
    unit = base / group["unit_path"]
    orig = compile_file(unit, group["solc_version"], cache_dir=cache_dir)
    if not orig.ok:
        rec.update(status="strip_error", reason=f"tệp gốc không biên dịch lại được: {orig.error_kind}")
        return rec
    data = orig.contents.get(file)
    index = int(orig.output["sources"][file]["id"]) if data is not None else None
    if data is None or any(parse_src(s)[2] != index for s in srcs):
        rec.update(status="strip_error", reason="span không thuộc tệp cần gỡ")
        return rec
    try:
        spans = removal_spans(data, srcs, kind)
    except ValueError as exc:
        rec.update(status="strip_error", reason=str(exc))
        return rec
    new = apply_removals(data, spans)
    rec["removed_bytes"] = len(data) - len(new)
    rec["variant_sha256"] = hashlib.sha256(new).hexdigest()
    for f in functions:
        f["function_src_variant"] = map_src(f["function_src"], spans)
    if out_dir is not None:
        path = out_dir / "files" / vid / PurePosixPath(file).name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(new)
        try:
            rec["variant_path"] = path.relative_to(base).as_posix()
        except ValueError:
            rec["variant_path"] = path.as_posix()
    res = compile_file(unit, group["solc_version"], overrides={file: new}, cache_dir=cache_dir)
    rec["variant_compile_key"] = res.key
    if not res.ok:
        rec.update(status="strip_compile_failed", reason=f"{res.error_kind}: {res.error}"[:300])
        return rec
    diff = ast_diff(orig.output, res.output, file, {parse_src(s)[0] for s in srcs}, kind)
    rec.update(status="ast_diff_mismatch" if diff else "ok", reason=diff[:300] if diff else None)
    return rec


@lru_cache(maxsize=2)
def _variant_index(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    return {r["variant_path"]: {"unit_path": r["unit_path"], "file": r["file"], "solc_version": r["solc_version"]}
            for r in read_variants(path) if r.get("variant_path")}


def variant_for_path(file_path: str, path: Path = VARIANTS_PATH) -> dict[str, Any] | None:
    """Bản ghi rút gọn (``unit_path``, ``file``, ``solc_version``) nếu ``file_path`` là một tệp biến thể; không thì None."""
    if not file_path.startswith("data/variants/"):
        return None
    return _variant_index(path).get(file_path)


def compile_variant(rec: dict[str, Any], base: Path = ROOT, cache_dir: Path | None = None):
    """Biên dịch lại một biến thể đã sinh (``status = ok``) → ``CompileResult``; dùng cho D-05, G-04."""
    from sbpvd.solidity.compile import CACHE_DIR, compile_file

    new = (base / rec["variant_path"]).read_bytes()
    if hashlib.sha256(new).hexdigest() != rec["variant_sha256"]:
        raise ValueError(f"{rec['variant_path']}: nội dung khác variant_sha256")
    return compile_file(base / rec["unit_path"], rec["solc_version"], overrides={rec["file"]: new},
                        cache_dir=cache_dir or CACHE_DIR)


# ---------------------------------------------------------------------------
# Chạy hàng loạt
# ---------------------------------------------------------------------------

def _worker(group: dict[str, Any], base: str, cache_dir: str, out_dir: str) -> dict[str, Any]:
    try:
        return strip_group(group, Path(base), Path(cache_dir), Path(out_dir))
    except Exception as exc:                                    # một biến thể lỗi không làm hỏng cả lần chạy
        return {"schema_version": SCHEMA_VERSION, "variant_id": variant_id(group["unit_path"], group["file"], group["type"]),
                "variant": VARIANT_KINDS[group["type"]], "sbp_type": group["type"], **group["meta"],
                "unit_path": group["unit_path"], "file": group["file"], "solc_version": group["solc_version"],
                "functions": _merge_functions(group["functions"]), "status": "strip_error",
                "reason": f"{type(exc).__name__}: {exc}"[:300]}


def _sort_key(rec: dict[str, Any]) -> tuple:
    return (rec.get("source_dataset") or "", rec["unit_path"], rec["file"], rec["sbp_type"])


def run_batch(hits_path: Path = HITS_PATH, variants_path: Path = VARIANTS_PATH, run_path: Path = RUN_PATH,
              out_dir: Path = VARIANTS_DIR, base: Path = ROOT, cache_dir: Path | None = None,
              workers: int | None = None, limit: int | None = None,
              log: Callable[[str], None] = print) -> dict[str, Any]:
    from sbpvd.data.sbp_detect import read_hits
    from sbpvd.solidity.compile import CACHE_DIR

    t0 = time.time()
    cache_dir = cache_dir or CACHE_DIR
    groups = plan_groups(read_hits(hits_path))
    if limit:
        groups = groups[:limit]
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    log(f"[..] {len(groups)} biến thể sẽ sinh; {workers} tiến trình")
    out: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_worker, g, str(base), str(cache_dir), str(out_dir)) for g in groups]
        for fut in as_completed(futures):
            out.append(fut.result())
            if len(out) % 1000 == 0:
                log(f"[..] {len(out)}/{len(groups)} biến thể")
    out.sort(key=_sort_key)
    variants_path.parent.mkdir(parents=True, exist_ok=True)
    with variants_path.open("w", encoding="utf-8", newline="\n") as fh:
        for rec in out:
            fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
    counts = Counter(f"{r['sbp_type']}:{r['status']}" for r in out)
    run = {"variants": len(out), "counts": dict(sorted(counts.items())), "seconds": round(time.time() - t0, 1)}
    run_path.write_text(json.dumps(run, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    log(f"[OK] {len(out)} biến thể → {variants_path}; {dict(counts)}; {run['seconds']} giây")
    return run


def read_variants(path: Path = VARIANTS_PATH) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


# ---------------------------------------------------------------------------
# Báo cáo
# ---------------------------------------------------------------------------

def _table(header: list[str], rows: list[list[Any]]) -> list[str]:
    return ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |",
            *("| " + " | ".join(str(x) for x in r) + " |" for r in rows)]


def _pct(a: int, b: int) -> str:
    return f"{100 * a / b:.1f}%" if b else "—"


def _reason_group(rec: dict[str, Any]) -> str:
    if rec["status"] == "strip_compile_failed":
        return (rec.get("reason") or "").split(":", 1)[0]
    if rec["status"] == "ast_diff_mismatch":
        m = re.search(r"\((/[^ ]*)", rec.get("reason") or "")
        return m.group(1).split("/")[-1] if m else "khác"
    return (rec.get("reason") or "")[:40]


def render_report(recs: list[dict[str, Any]], run: dict[str, Any] | None = None) -> str:
    lines = ["# Thống kê gỡ SBP và kiểm chứng biến thể (D-04)", "",
             "Sinh bằng `python -m sbpvd.data.sbp_strip batch` từ `data/sbp_hits.jsonl` (D-03). Một biến thể = một tệp "
             "nguồn đã gỡ mọi SBP được nhận của một loại (P-02 mục 3.3, 4.2). Chỉ biến thể `ok` đi tiếp sang D-05.", "",
             "## 1. Biến thể theo loại và trạng thái", ""]
    by = Counter((r["sbp_type"], r["status"]) for r in recs)
    fns = Counter()
    for r in recs:
        fns[(r["sbp_type"], r["status"])] += len(r.get("functions") or [])
    rows = []
    for t in ("R1a", "R1b"):
        total = sum(by[(t, s)] for s in STATUSES)
        rows.append([t, total, *(by[(t, s)] for s in STATUSES), _pct(by[(t, "ok")], total),
                     sum(fns[(t, s)] for s in STATUSES), fns[(t, "ok")]])
    total = len(recs)
    rows.append(["**Tổng**", total, *(sum(by[(t, s)] for t in ("R1a", "R1b")) for s in STATUSES),
                 _pct(sum(by[(t, "ok")] for t in ("R1a", "R1b")), total),
                 sum(fns.values()), sum(fns[(t, "ok")] for t in ("R1a", "R1b"))])
    lines += _table(["Loại", "Biến thể", *STATUSES, "Tỷ lệ giữ", "Hàm đã gỡ", "Hàm trong biến thể ok"], rows)
    lines += ["", "## 2. Theo nguồn dữ liệu", ""]
    ds = Counter((r.get("source_dataset"), r["status"]) for r in recs)
    names = sorted({d for d, _ in ds}, key=str)
    lines += _table(["Nguồn", *STATUSES], [[d, *(ds[(d, s)] for s in STATUSES)] for d in names])
    lines += ["", "## 3. Biến thể bị loại theo lý do", ""]
    reasons = Counter((r["status"], _reason_group(r)) for r in recs if r["status"] != "ok")
    if reasons:
        lines += _table(["Trạng thái", "Lý do", "Số"], [[f"`{s}`", f"`{g}`", n]
                                                        for (s, g), n in sorted(reasons.items(), key=lambda x: -x[1])])
        lines += ["", "Ví dụ (tối đa 5 mỗi trạng thái):", ""]
        for s in STATUSES[1:]:
            for r in [r for r in recs if r["status"] == s][:5]:
                lines.append(f"- `{s}` `{r.get('source_ref') or r['file']}`: {r.get('reason')}")
    else:
        lines.append("Không có.")
    if run:
        lines += ["", f"Thời gian chạy: {run.get('seconds')} giây."]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _file(path: str, version: str | None) -> int:
    from sbpvd.data.sbp_detect import analyze
    from sbpvd.solidity.ast_loader import SolidityAst
    from sbpvd.solidity.compile import compile_file

    p = Path(path).resolve()
    res = compile_file(p, version)
    if not res.ok:
        print(f"[LỖI] {path}: {res.error_kind}: {res.error}", file=sys.stderr)
        return 1
    records, _ = analyze(SolidityAst(res.output, res.contents, res.version), [res.main],
                         extra={"unit_path": p.name, "solc_version": res.version})
    groups = plan_groups(records)
    if not groups:
        print("Không có SBP nào được nhận; không sinh biến thể.")
        return 0
    for g in groups:
        rec = strip_group(g, base=p.parent, cache_dir=None, out_dir=None)
        print(f"== {rec['variant']}: {rec['status']}" + (f" ({rec['reason']})" if rec["reason"] else ""))
        for f in rec["functions"]:
            print(f"   {f['contract']}.{f['function']}: gỡ {', '.join(f['names'])}")
        if rec["status"] in ("ok", "ast_diff_mismatch"):
            data = res.contents[rec["file"]]
            new = apply_removals(data, removal_spans(data, rec["removed_src"], rec["sbp_type"]))
            print(new.decode("utf-8", "replace"))
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):                     # Windows: tránh lỗi cp1252 khi chuyển hướng ra tệp
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Gỡ SBP, biên dịch lại và so AST — D-04.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_file = sub.add_parser("file", help="thử trên một tệp .sol")
    p_file.add_argument("path")
    p_file.add_argument("--version")
    p_batch = sub.add_parser("batch", help="sinh biến thể cho cả corpus")
    p_batch.add_argument("--workers", type=int)
    p_batch.add_argument("--limit", type=int)
    sub.add_parser("report", help="viết lại bảng thống kê từ data/variants/variants.jsonl")
    args = ap.parse_args(argv)
    if args.cmd == "file":
        return _file(args.path, args.version)
    if args.cmd == "batch":
        run = run_batch(workers=args.workers, limit=args.limit)
    else:
        run = json.loads(RUN_PATH.read_text(encoding="utf-8")) if RUN_PATH.exists() else None
    REPORT_PATH.write_text(render_report(read_variants(), run), encoding="utf-8")
    print(f"[OK] {REPORT_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
