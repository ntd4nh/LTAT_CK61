"""Gán nhãn câu lệnh theo luật L1 và xuất ``samples`` (việc D-05; đặc tả P-02 mục 5–8, 13; schema ``sample-v1``).

Với mỗi đơn vị biên dịch đã biên dịch được ở D-02:

1. Nạp AST gốc, chạy lại bộ nhận diện của D-03 trên các tệp giao cho đơn vị (cùng cách chia như ``sbp_detect``).
2. Mỗi hàm trong phạm vi xét (P-02 mục 5) đi về đúng một trong ba ngả:

   - **stripped**: hàm có SBP được nhận. Lấy biến thể ``strip-R1a``/``strip-R1b`` của D-04 (chỉ ``status = ok``),
     tìm lại hàm trong AST biến thể theo ``function_src_variant``, gán nhãn 1 cho mọi nút câu lệnh có lời gọi ra ngoài;
   - **original_unguarded**: hàm không có SBP được nhận; mọi câu lệnh mang nhãn 0, ghi ``neutral_source``;
   - **bị loại** (không vào ``samples``), kèm ``excluded_reason`` ở P-02 mục 8.

3. Nút câu lệnh và ``stmt_src`` lấy từ G-02 (``extract_function`` rồi ``enclosing_statement`` của từng lời gọi);
   ``call_kind`` lấy từ ``sbpvd.data.calls``. Mọi câu lệnh có lời gọi ra ngoài được ghi vào ``statement_calls``.

AST luôn lấy qua một hàm ``Compiler`` có cùng chữ ký với G-04: ``(file_path, solc_version) → (output, contents)``.
``file_path`` của mẫu là đơn vị biên dịch gốc (``original_unguarded``) hoặc tệp biến thể (``stripped``);
``compile_for_export`` của D-02 biên dịch được cả hai, nên G-04 nạp lại đúng AST mà D-05 đã dùng.

Dùng::

    python -m sbpvd.data.label batch          # → data/samples/<nguồn>.jsonl, data/samples/excluded.jsonl
    python -m sbpvd.data.label check          # kiểm tra lại: validator + mỗi nhãn dương đúng một nút (G-02)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable, Iterable

from sbpvd.data.calls import CallDetector
from sbpvd.data.sbp_detect import Detector, _source_name_to_local, plan_units
from sbpvd.graph.statements import Skipped, extract_function
from sbpvd.solidity.ast_loader import SolidityAst

Node = dict[str, Any]
Compiler = Callable[[str, str], tuple[dict, dict[str, bytes]]]

ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "data"
SAMPLES_DIR = DATA_DIR / "samples"
EXCLUDED_PATH = SAMPLES_DIR / "excluded.jsonl"
RUN_PATH = SAMPLES_DIR / "run.json"
REPORT_PATH = ROOT / "docs" / "reports" / "label-stats.md"

SCHEMA_VERSION = "sample-v1"
TAG = {"R1a": "strip-R1a", "R1b": "strip-R1b"}
EXCLUDED_REASONS = ("no_external_call", "multiple_sbp_kinds", "sbp_helper", "reachable_from_guarded",
                    "assembly_external_call", "strip_compile_failed", "ast_diff_mismatch", "unsupported_construct",
                    "empty_body", "too_many_nodes", "variant_missing", "duplicate_sample_id",
                    "function_named_constructor")
_ASM_CALL = re.compile(r"(?<![A-Za-z0-9_])(call|callcode|delegatecall|staticcall)(?![A-Za-z0-9_])")


# ---------------------------------------------------------------------------
# Một hàm → nút câu lệnh và lời gọi ra ngoài
# ---------------------------------------------------------------------------

def has_assembly_call(ast: SolidityAst, fn: Node) -> bool:
    """Thân hàm có inline assembly gọi ``call``/``delegatecall``/``callcode``/``staticcall`` (P-02 mục 8)."""
    for n in _walk_all(fn.get("body")):
        if n.get("nodeType") == "InlineAssembly":
            yul = n.get("AST") if n.get("AST") is not None else n.get("operations", "")
            if _ASM_CALL.search(json.dumps(yul) if not isinstance(yul, str) else yul):
                return True
    return False


def _walk_all(node: Any):
    """Đi cả vào InlineAssembly (khác ``SolidityAst.walk``)."""
    stack = [node]
    while stack:
        n = stack.pop()
        if isinstance(n, dict):
            if "nodeType" in n:
                yield n
            stack.extend(v for k, v in n.items() if k != "typeDescriptions")
        elif isinstance(n, list):
            stack.extend(n)


def statement_calls(ast: SolidityAst, fs, fn: Node, det: CallDetector | None = None) -> list[dict[str, Any]]:
    """``statement_calls`` của một hàm: mỗi nút câu lệnh (G-02) có ≥1 lời gọi ra ngoài, theo thứ tự byte.

    ``call_kind`` là của lời gọi đứng đầu trong nút (P-02 mục 6.1); lời gọi không thuộc nút nào thì bỏ qua."""
    det = det or CallDetector(ast)
    by_node: dict[str, dict[str, Any]] = {}
    for call, kind in det.calls(fn["body"]):
        node = fs.enclosing_statement(call["src"])
        if node is None:
            continue
        cur = by_node.get(node.src)
        if cur is None:
            by_node[node.src] = {"stmt_src": node.src, "call_kind": kind, "call_count": 1}
        else:
            cur["call_count"] += 1
    return sorted(by_node.values(), key=lambda c: int(c["stmt_src"].split(":")[0]))


def _find_function(ast: SolidityAst, contract_name: str, src: str) -> tuple[Node, Node] | None:
    for contract in ast.contracts():
        if contract.get("name") != contract_name:
            continue
        for fn in ast.functions(contract):
            if fn["src"] == src:
                return contract, fn
    return None


# ---------------------------------------------------------------------------
# Một đơn vị biên dịch → mẫu và ca bị loại
# ---------------------------------------------------------------------------

class UnitLabeler:
    """Gán nhãn mọi hàm trong các tệp ``files`` của một đơn vị biên dịch."""

    def __init__(self, unit_path: str, version: str, files: list[dict[str, str]], variants: list[dict[str, Any]],
                 compiler: Compiler, base: Path = ROOT):
        self.unit_path, self.version, self.compiler, self.base = unit_path, version, compiler, base
        self.files = files
        self.variants = {(v["file"], v["sbp_type"]): v for v in variants}
        self._variant_ast: dict[str, SolidityAst | Exception] = {}

    def _load(self, file_path: str) -> SolidityAst:
        output, contents = self.compiler(file_path, self.version)
        return SolidityAst(output, contents, self.version)

    def variant_ast(self, rec: dict[str, Any]) -> SolidityAst:
        key = rec["variant_path"]
        if key not in self._variant_ast:
            try:
                self._variant_ast[key] = self._load(key)
            except Exception as exc:                            # noqa: BLE001 — ghi lý do, không làm hỏng cả đơn vị
                self._variant_ast[key] = exc
        got = self._variant_ast[key]
        if isinstance(got, Exception):
            raise got
        return got

    # -- bước 1: phân loại hàm trên AST gốc --------------------------------

    def run(self) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        ast = self._load(self.unit_path)
        self._orig_ast_paths = dict(ast.paths)
        det = Detector(ast)
        names = _source_name_to_local(self.unit_path, ast.units, self.base)
        by_local = {r["local_path"]: r for r in self.files}
        todo: list[tuple[str, dict[str, str], Node, Node, list[dict[str, Any]]]] = []
        for name, local in names.items():
            row = by_local.get(local)
            if row is None:
                continue
            for contract, fn in det.functions(name):
                acc = [c for c in det.function_candidates(contract, fn) if c["accepted"]]
                todo.append((name, row, contract, fn, acc))

        helpers = {h["src"] for *_, acc in todo for c in acc for h in c.get("helpers") or []}
        guarded = [fn for *_, fn, acc in todo if acc]
        reachable: set[str] = set()
        for fn in guarded:
            for call in ast.find_all("FunctionCall", fn.get("body")):
                d = ast.called_function(call)
                if d is not None and d.get("nodeType") == "FunctionDefinition" \
                        and d.get("visibility") in ("internal", "private"):
                    reachable.add(d["src"])
        sbp_contract_ids = {ast.enclosing(fn, "ContractDefinition")["id"] for fn in guarded}
        in_sbp = set()
        for d in ast.contracts():
            bases = d.get("linearizedBaseContracts") or [d["id"]]
            if sbp_contract_ids & set(bases):
                in_sbp.update(bases)

        cd = CallDetector(ast)
        samples, excluded = [], []
        for name, row, contract, fn, acc in todo:
            base = self._base(row, name, contract, fn, ast)
            if base["function"] == "constructor":
                # solc 0.4.x: hàm thường tên "constructor" (không phải hàm dựng); sample-v1 cấm tên này [ĐX]
                rec, why = None, ("function_named_constructor", "")
            elif acc:
                rec, why = self._stripped(base, contract, fn, acc)
            elif fn["src"] in helpers:
                rec, why = None, ("sbp_helper", "")
            elif fn["src"] in reachable:
                rec, why = None, ("reachable_from_guarded", "")
            else:
                source = "unguarded_in_sbp_contract" if contract["id"] in in_sbp else "contract_without_sbp"
                rec, why = self._sample(base, ast, contract, fn, cd, "original_unguarded", [], source,
                                        self.unit_path, fn["src"])
            if rec is not None:
                samples.append(rec)
            else:
                excluded.append({**{k: base[k] for k in ("contract_uid", "source_dataset", "source_ref", "contract",
                                                          "function")},
                                 "unit_path": self.unit_path, "file": name, "function_src": fn["src"],
                                 "sbp_types": sorted({c["type"] for c in acc}),
                                 "excluded_reason": why[0], "detail": why[1]})
        return samples, excluded

    def _base(self, row: dict[str, str], name: str, contract: Node, fn: Node, ast: SolidityAst) -> dict[str, Any]:
        overloaded = sum(1 for f in ast.functions(contract) if ast.function_name(f) == ast.function_name(fn)) > 1
        return {"contract_uid": row["contract_uid"], "source_dataset": row["source_dataset"],
                "source_ref": row["source_ref"], "source_sha256": row["sha256"], "contract": contract["name"],
                "function": ast.function_name(fn), "overloaded": overloaded}

    # -- bước 2: mẫu stripped --------------------------------------------

    def _stripped(self, base: dict[str, Any], contract: Node, fn: Node, acc: list[dict[str, Any]]):
        kinds = {c["type"] for c in acc}
        r1a_names = {c["name"] for c in acc if c["type"] == "R1a"}
        if len(kinds) > 1 or len(r1a_names) > 1 or sum(c["type"] == "R1b" for c in acc) > 1:
            return None, ("multiple_sbp_kinds", ", ".join(sorted(f"{c['type']}:{c['name']}" for c in acc)))
        kind = next(iter(kinds))
        file = self._file_of(fn)
        var = self.variants.get((file, kind))
        if var is None:
            return None, ("variant_missing", f"không có biến thể {TAG[kind]} cho {file}")
        if var["status"] != "ok":
            return None, (var["status"], var.get("reason") or "")
        info = next((f for f in var["functions"] if f["function_src"] == fn["src"]), None)
        if info is None:
            return None, ("variant_missing", "hàm không có trong biến thể")
        try:
            vast = self.variant_ast(var)
        except Exception as exc:                                # noqa: BLE001
            return None, ("strip_compile_failed", f"{type(exc).__name__}: {exc}"[:200])
        found = _find_function(vast, contract["name"], info["function_src_variant"])
        if found is None:
            return None, ("variant_missing", f"không thấy hàm tại {info['function_src_variant']} trong biến thể")
        vcontract, vfn = found
        sbp = [{"type": c["type"], "name": c["name"], "pattern": c["pattern"], "removed_src": c["removed_src"]}
               for c in acc]
        return self._sample(base, vast, vcontract, vfn, CallDetector(vast), "stripped", sbp, None,
                            var["variant_path"], vfn["src"])

    def _file_of(self, fn: Node) -> str:
        return self._orig_ast_paths[int(fn["src"].split(":")[2])]

    # -- chung ------------------------------------------------------------

    def _sample(self, base: dict[str, Any], ast: SolidityAst, contract: Node, fn: Node, cd: CallDetector,
                variant: str, sbp: list[dict[str, Any]], neutral_source: str | None, file_path: str, function_src: str):
        if has_assembly_call(ast, fn):
            return None, ("assembly_external_call", "")
        fs = extract_function(ast, contract, fn)
        if isinstance(fs, Skipped):
            return None, (fs.reason if fs.reason in EXCLUDED_REASONS else "unsupported_construct", fs.detail)
        calls = statement_calls(ast, fs, fn, cd)
        if variant == "stripped":
            if not calls:
                return None, ("no_external_call", "")
            labels = [{"stmt_src": c["stmt_src"], "label": 1, "rule": "L1", "call_kind": c["call_kind"]} for c in calls]
        else:
            labels = []
        tag = TAG[sbp[0]["type"]] if sbp else "orig"
        sid = f"{base['contract_uid']}__{base['contract']}__{base['function']}"
        if base["overloaded"]:
            sid += f"@{function_src.split(':')[0]}"
        rec = {"schema_version": SCHEMA_VERSION, "sample_id": f"{sid}__{tag}", "contract_uid": base["contract_uid"],
               "group_id": None, "source_dataset": base["source_dataset"], "source_ref": base["source_ref"],
               "source_sha256": base["source_sha256"], "variant": variant, "sbp": sbp, "neutral_source": neutral_source,
               "solc_version": self.version, "file_path": file_path, "contract": base["contract"],
               "function": base["function"], "function_src": function_src, "statement_labels": labels,
               "statement_calls": calls, "default_label": 0}
        return rec, None


def label_unit(unit_path: str, version: str, files: list[dict[str, str]], variants: list[dict[str, Any]],
               compiler: Compiler, base: Path = ROOT) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(mẫu, hàm bị loại) của một đơn vị biên dịch."""
    return UnitLabeler(unit_path, version, files, variants, compiler, base).run()


# ---------------------------------------------------------------------------
# Biên dịch: cùng đầu vào với compile_for_export của D-02
# ---------------------------------------------------------------------------

def make_compiler(base: Path = ROOT, cache_dir: Path | None = None,
                  variants: Iterable[dict[str, Any]] = ()) -> Compiler:
    """``Compiler`` dùng ``compile_file`` của D-02: tệp biến thể (``variant_path``) biên dịch qua đơn vị gốc."""
    from sbpvd.solidity.compile import CACHE_DIR, CompileError, compile_file

    cache = cache_dir or CACHE_DIR
    by_path = {v["variant_path"]: v for v in variants if v.get("variant_path")}

    def compiler(file_path: str, version: str) -> tuple[dict, dict[str, bytes]]:
        v = by_path.get(file_path)
        if v is not None:
            new = (base / file_path).read_bytes()
            res = compile_file(base / v["unit_path"], version, overrides={v["file"]: new}, cache_dir=cache)
        else:
            res = compile_file(base / file_path, version, cache_dir=cache)
        if not res.ok:
            raise CompileError(res.error_kind or "compiler_error", res.error or "", res)
        return res.output, res.contents  # type: ignore[return-value]

    return compiler


# ---------------------------------------------------------------------------
# Chạy hàng loạt
# ---------------------------------------------------------------------------

_WORKER: dict[str, Any] = {}


def _init_worker(base: str, cache_dir: str, variants_path: str) -> None:
    from sbpvd.data.sbp_strip import read_variants

    variants = read_variants(Path(variants_path)) if Path(variants_path).exists() else []
    by_unit: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for v in variants:
        by_unit[v["unit_path"]].append(v)
    _WORKER.update(base=Path(base), by_unit=by_unit,
                   compiler=make_compiler(Path(base), Path(cache_dir), variants))


def _run_unit(unit_path: str, version: str, files: list[dict[str, str]]) -> dict[str, Any]:
    try:
        samples, excluded = label_unit(unit_path, version, files, _WORKER["by_unit"].get(unit_path, []),
                                       _WORKER["compiler"], _WORKER["base"])
        return {"unit": unit_path, "error": None, "samples": samples, "excluded": excluded}
    except Exception as exc:                                    # noqa: BLE001 — một đơn vị lỗi không làm hỏng cả lần chạy
        return {"unit": unit_path, "error": f"{type(exc).__name__}: {exc}"[:300], "samples": [], "excluded": []}


def dedupe_sample_ids(samples: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """``sample_id`` trùng (cùng tên hợp đồng ở hai tệp của một thư mục): thêm ``@<byte đầu>``; còn trùng thì loại."""
    count = Counter(s["sample_id"] for s in samples)
    kept, dropped, seen = [], [], set()
    for s in samples:
        if count[s["sample_id"]] > 1 and "@" not in s["sample_id"]:
            head, tag = s["sample_id"].rsplit("__", 1)
            s = {**s, "sample_id": f"{head}@{s['function_src'].split(':')[0]}__{tag}"}
        if s["sample_id"] in seen:
            dropped.append(_dup_record(s, s["sample_id"]))
            continue
        seen.add(s["sample_id"])
        kept.append(s)
    return kept, dropped


def run_batch(status_path: Path | None = None, variants_path: Path | None = None, out_dir: Path = SAMPLES_DIR,
              base: Path = ROOT, cache_dir: Path | None = None, workers: int | None = None, limit: int | None = None,
              only: str | None = None, log: Callable[[str], None] = print) -> dict[str, Any]:
    """Chạy cả corpus. Mẫu được ghi dần ra tệp tạm (không giữ cả triệu bản ghi trong RAM), rồi sắp và ghi lại."""
    from sbpvd.data.sbp_strip import VARIANTS_PATH
    from sbpvd.solidity.compile import CACHE_DIR, read_csv

    t0 = time.time()
    status_path = status_path or CACHE_DIR / "status.csv"
    variants_path = variants_path or VARIANTS_PATH
    cache_dir = cache_dir or CACHE_DIR
    units = plan_units(read_csv(status_path), only)
    if limit:
        units = units[:limit]
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    log(f"[..] {len(units)} đơn vị biên dịch; {workers} tiến trình")
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = out_dir / "samples.unsorted.tmp"
    index: list[tuple[str, str, str, int, str]] = []            # (nguồn, contract_uid, sample_id, vị trí byte, function_src)
    excluded: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    done = 0
    with tmp_path.open("wb") as tmp, ProcessPoolExecutor(
            max_workers=workers, initializer=_init_worker,
            initargs=(str(base), str(cache_dir), str(variants_path))) as pool:
        pending = iter(units)
        futures = {pool.submit(_run_unit, *u) for u in _take(pending, workers * 4)}
        while futures:
            fut = next(as_completed(futures))
            futures.remove(fut)
            futures.update(pool.submit(_run_unit, *u) for u in _take(pending, 1))
            out = fut.result()
            done += 1
            for smp in out["samples"]:
                index.append((smp["source_dataset"], smp["contract_uid"], smp["sample_id"], tmp.tell(),
                              smp["function_src"]))
                tmp.write((json.dumps(smp, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
            excluded.extend(out["excluded"])
            if out["error"]:
                errors.append({"unit": out["unit"], "error": out["error"]})
            if done % 5000 == 0:
                log(f"[..] {done}/{len(units)} đơn vị, {len(index)} mẫu")
    excluded += _write_sorted(tmp_path, index, out_dir)
    tmp_path.unlink()
    excluded.sort(key=lambda e: (e["source_dataset"], e["contract_uid"], e.get("file") or "", e["function_src"]))
    _write_jsonl(out_dir / "excluded.jsonl", excluded)
    counts = Counter(f"excluded:{e['excluded_reason']}" for e in excluded)
    run = {"units": len(units), "samples": len(index) - counts["excluded:duplicate_sample_id"],
           "excluded": len(excluded), "errors": sorted(errors, key=lambda e: e["unit"]),
           "counts": dict(sorted(counts.items())), "seconds": round(time.time() - t0, 1)}
    (out_dir / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                                      encoding="utf-8")
    log(f"[OK] {run['samples']} mẫu, {len(excluded)} hàm bị loại, {len(errors)} đơn vị lỗi; {run['seconds']} giây")
    return run


def _take(it, n: int) -> list:
    out = []
    for _ in range(n):
        try:
            out.append(next(it))
        except StopIteration:
            break
    return out


def _write_sorted(tmp_path: Path, index: list[tuple[str, str, str, int, str]], out_dir: Path) -> list[dict[str, Any]]:
    """Ghi ``<nguồn>.jsonl`` theo (nguồn, contract_uid, sample_id); xử lý ``sample_id`` trùng như ``dedupe_sample_ids``."""
    for old in out_dir.glob("*.jsonl"):
        old.unlink()
    count = Counter(sid for _, _, sid, _, _ in index)

    def final_id(sid: str, fsrc: str) -> str:
        if count[sid] > 1 and "@" not in sid:
            head, tag = sid.rsplit("__", 1)
            return f"{head}@{fsrc.split(':')[0]}__{tag}"
        return sid

    index.sort(key=lambda t: (t[0], t[1], final_id(t[2], t[4])))
    dropped: list[dict[str, Any]] = []
    seen: set[str] = set()
    handles: dict[str, Any] = {}
    try:
        with tmp_path.open("rb") as src:
            for ds, _, sid, pos, fsrc in index:
                src.seek(pos)
                line = src.readline()
                new_id = final_id(sid, fsrc)
                if new_id in seen:
                    smp = json.loads(line)
                    dropped.append(_dup_record(smp, new_id))
                    continue
                seen.add(new_id)
                if new_id != sid:
                    smp = json.loads(line)
                    smp["sample_id"] = new_id
                    line = (json.dumps(smp, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")
                fh = handles.get(ds)
                if fh is None:
                    fh = handles[ds] = (out_dir / f"{ds}.jsonl").open("wb")
                fh.write(line)
    finally:
        for fh in handles.values():
            fh.close()
    return dropped


def _dup_record(s: dict[str, Any], sid: str) -> dict[str, Any]:
    return {**{k: s[k] for k in ("contract_uid", "source_dataset", "source_ref", "contract", "function",
                                 "function_src")},
            "unit_path": None, "file": s["file_path"], "sbp_types": [x["type"] for x in s["sbp"]],
            "excluded_reason": "duplicate_sample_id", "detail": sid}


def _write_jsonl(path: Path, items: Iterable[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for it in items:
            fh.write(json.dumps(it, ensure_ascii=False, sort_keys=True) + "\n")


def sample_files(out_dir: Path = SAMPLES_DIR) -> list[Path]:
    return sorted(p for p in out_dir.glob("*.jsonl") if p.name != "excluded.jsonl")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


# ---------------------------------------------------------------------------
# Kiểm tra lại (tiêu chí hoàn thành)
# ---------------------------------------------------------------------------

def check_samples(samples: Iterable[dict[str, Any]], compiler: Compiler) -> Counter:
    """Mỗi nhãn dương và mỗi ``statement_calls`` ánh xạ đúng một nút G-02 khi nạp lại AST bằng ``compiler``."""
    out: Counter = Counter()
    asts: dict[tuple[str, str], SolidityAst] = {}
    for s in samples:
        if s["variant"] == "original_unguarded" and s["statement_labels"]:
            out["neutral_with_positive"] += 1
        key = (s["file_path"], s["solc_version"])
        if key not in asts:
            if len(asts) > 64:
                asts.clear()
            asts[key] = SolidityAst(*compiler(*key), s["solc_version"])
        ast = asts[key]
        found = _find_function(ast, s["contract"], s["function_src"])
        if found is None:
            out["function_not_found"] += 1
            continue
        fs = extract_function(ast, *found)
        if isinstance(fs, Skipped):
            out["function_skipped"] += 1
            continue
        srcs = Counter(n.src for n in fs.nodes)
        for item in s["statement_labels"]:
            out["positive_one_node" if srcs[item["stmt_src"]] == 1 else "positive_bad_node"] += 1
        for item in s["statement_calls"]:
            out["call_one_node" if srcs[item["stmt_src"]] == 1 else "call_bad_node"] += 1
        out["samples"] += 1
    return out


def _check_worker(path: str, start: int, stop: int, base: str, cache_dir: str, variants_path: str) -> dict[str, int]:
    _init_worker(base, cache_dir, variants_path)
    items = []
    with open(path, encoding="utf-8") as fh:
        for i, line in enumerate(fh):
            if start <= i < stop:
                items.append(json.loads(line))
    return dict(check_samples(items, _WORKER["compiler"]))


# ---------------------------------------------------------------------------
# Báo cáo
# ---------------------------------------------------------------------------

def _table(header: list[str], rows: list[list[Any]]) -> list[str]:
    return ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |",
            *("| " + " | ".join(str(x) for x in r) + " |" for r in rows)]


def collect_stats(samples: Iterable[dict[str, Any]]) -> dict[str, Counter]:
    """Đếm trong một lượt (không giữ mẫu trong RAM)."""
    st: dict[str, Counter] = defaultdict(Counter)
    for s in samples:
        ds = s["source_dataset"]
        for key in (ds, "**Tổng**"):
            c = st[f"ds:{key}"]
            c["samples"] += 1
            if s["variant"] == "stripped":
                c["stripped"] += 1
                c[s["sbp"][0]["type"]] += 1
                c["labels"] += len(s["statement_labels"])
            else:
                c["orig"] += 1
        if s["variant"] == "original_unguarded":
            st["neutral"][s["neutral_source"]] += 1
            if s["statement_calls"]:
                st["neutral_with_call"][s["neutral_source"]] += 1
        else:
            st["labels_per_sample"][len(s["statement_labels"])] += 1
        for lab in s["statement_labels"]:
            st["label_kind"][lab["call_kind"]] += 1
        for c in s["statement_calls"]:
            st["call_kind"][c["call_kind"]] += 1
    return st


def render_report(samples: Iterable[dict[str, Any]], excluded: list[dict[str, Any]],
                  run: dict[str, Any] | None = None, check: dict[str, Any] | None = None) -> str:
    st = collect_stats(samples)
    lines = ["# Thống kê gán nhãn và tập mẫu (D-05)", "",
             "Sinh bằng `python -m sbpvd.data.label batch`. Luật nhãn L1 và các ca bị loại theo đặc tả P-02 mục 5–8. "
             "Một mẫu = một hàm trong một biến thể (`sample-v1`).", "", "## 1. Mẫu theo nguồn và loại", ""]
    ex_ds = Counter(e["source_dataset"] for e in excluded)
    ds_names = sorted({k[3:] for k in st if k.startswith("ds:") and k != "ds:**Tổng**"} | set(ex_ds))
    rows = []
    for ds in ds_names + ["**Tổng**"]:
        c = st[f"ds:{ds}"]
        rows.append([ds, c["samples"], c["stripped"], c["R1a"], c["R1b"], c["orig"], c["labels"],
                     sum(ex_ds.values()) if ds == "**Tổng**" else ex_ds[ds]])
    lines += _table(["Nguồn", "Mẫu", "stripped", "trong đó R1a", "trong đó R1b", "original_unguarded",
                     "Nhãn 1", "Hàm bị loại"], rows)
    lines += ["", "## 2. Neutral theo `neutral_source`", ""]
    lines += _table(["`neutral_source`", "Mẫu", "Có ≥1 câu lệnh gọi ra ngoài"],
                    [[f"`{k}`", n, st["neutral_with_call"][k]] for k, n in sorted(st["neutral"].items())])
    lines += ["", "## 3. Nhãn 1 theo `call_kind`", ""]
    lines += _table(["`call_kind`", "Nhãn 1 (stripped)", "Mọi câu lệnh có lời gọi (mọi mẫu)"],
                    [[f"`{k}`", st["label_kind"][k], n] for k, n in sorted(st["call_kind"].items())])
    per = st["labels_per_sample"]
    lines += ["", "Số nhãn 1 trong một mẫu stripped: " + ", ".join(f"{k}: {v}" for k, v in sorted(per.items())) + "."]
    lines += ["", "## 4. Hàm bị loại theo lý do (P-02 mục 8)", ""]
    ex = Counter((e["excluded_reason"], ",".join(e.get("sbp_types") or []) or "—") for e in excluded)
    lines += _table(["`excluded_reason`", "Loại SBP", "Số hàm"],
                    [[f"`{r}`", t, n] for (r, t), n in sorted(ex.items(), key=lambda x: (-x[1], x[0]))])
    if run:
        lines += ["", f"Đơn vị biên dịch: {run['units']}; đơn vị lỗi: {len(run['errors'])}; thời gian: {run['seconds']} giây."]
        for e in run["errors"][:10]:
            lines.append(f"- `{e['unit']}`: {e['error']}")
    if check:
        lines += ["", "## 5. Kiểm tra lại (`python -m sbpvd.data.label check`)", "",
                  *(f"- `{k}`: {v}" for k, v in sorted(check.items()))]
    return "\n".join(lines) + "\n"


def iter_samples(out_dir: Path = SAMPLES_DIR):
    for p in sample_files(out_dir):
        with p.open(encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    yield json.loads(line)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Gán nhãn L1 và xuất samples (sample-v1) — D-05.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_batch = sub.add_parser("batch")
    p_batch.add_argument("--workers", type=int)
    p_batch.add_argument("--limit", type=int)
    p_batch.add_argument("--only")
    p_batch.add_argument("--out", type=Path, help="thư mục ghi mẫu (mặc định data/samples); chỉ dùng để chạy thử")
    p_check = sub.add_parser("check", help="validator sample-v1 + mỗi nhãn dương đúng một nút G-02")
    p_check.add_argument("--workers", type=int)
    sub.add_parser("report")
    args = ap.parse_args(argv)
    run = check = None
    if args.cmd == "batch":
        if args.out:
            run_batch(out_dir=args.out, workers=args.workers, limit=args.limit, only=args.only)
            return 0
        run = run_batch(workers=args.workers, limit=args.limit, only=args.only)
    if args.cmd == "check":
        from sbpvd.data.sbp_strip import VARIANTS_PATH
        from sbpvd.data.validate import validate_jsonl
        from sbpvd.solidity.compile import CACHE_DIR

        check = Counter()
        for path in sample_files():
            issues = validate_jsonl(path)
            check[f"validator_issues:{path.name}"] = len(issues)
            for i in issues[:5]:
                print(f"    {path.name} {i}")
        workers = args.workers or max(1, (os.cpu_count() or 2) - 1)
        jobs = []
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for path in sample_files():
                n = sum(1 for _ in path.open(encoding="utf-8"))
                step = max(1, n // (workers * 4) + 1)
                jobs += [pool.submit(_check_worker, str(path), a, a + step, str(ROOT), str(CACHE_DIR),
                                     str(VARIANTS_PATH)) for a in range(0, n, step)]
            for fut in as_completed(jobs):
                check.update(fut.result())
        check = dict(sorted(check.items()))
        (SAMPLES_DIR / "check.json").write_text(json.dumps(check, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(check, ensure_ascii=False, indent=1))
    if run is None and RUN_PATH.exists():
        run = json.loads(RUN_PATH.read_text(encoding="utf-8"))
    if check is None and (SAMPLES_DIR / "check.json").exists():
        check = json.loads((SAMPLES_DIR / "check.json").read_text(encoding="utf-8"))
    excluded = read_jsonl(EXCLUDED_PATH) if EXCLUDED_PATH.exists() else []
    REPORT_PATH.write_text(render_report(iter_samples(), excluded, run, check), encoding="utf-8")
    print(f"[OK] {REPORT_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
