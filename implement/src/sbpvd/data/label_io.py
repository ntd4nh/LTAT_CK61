"""Gán nhãn tràn số theo luật L2 và xuất mẫu ``sample-v2`` (việc X-04; ``overflow-label-spec.md`` mục 5–8).

Với mỗi đơn vị biên dịch solc < 0.8 đã biên dịch được ở D-02, theo đúng khuôn của D-05 (``data.label``):

1. Nạp AST gốc, chạy lại bộ nhận R2 (``safemath_detect``) trên các tệp giao cho đơn vị.
2. Mỗi hàm trong phạm vi (P-02 mục 5: hàm có thân trong ``contract``, ``kind`` ∈ {function, fallback, receive})
   đi về đúng một ngả:

   - **stripped**: hàm có lời gọi R2 được nhận. Lấy biến thể ``strip-R2`` (``safemath_strip``, chỉ ``status = ok``),
     tìm lại hàm theo ``function_src_variant``, gán nhãn 1 cho mỗi nút câu lệnh chứa một phép đã gỡ
     (``enclosing_statement`` của G-02 trên ``binop_src_variant``);
   - **original_unguarded**: hàm không có lời gọi R2 nào; mọi câu lệnh nhãn 0, ghi ``neutral_source``;
   - **bị loại** (mục 8): ``sbp_helper``, ``unrecognized_safe_call``, ``message_not_literal``, lỗi của biến thể,
     lý do G-02 bỏ hàm, ``function_named_constructor``.

3. Mọi mẫu ghi ``statement_arith`` (``graph.defuse.arith_ops``: đúng định nghĩa ``arith_ops`` của ``graph-v2``) và
   ``statement_calls`` (``data.label.statement_calls``: giống hệt reentrancy).

``file_path`` của mẫu là đơn vị gốc hoặc tệp biến thể ở ``data/io/variants/files/``; ``make_compiler`` biên dịch cả
hai qua đơn vị gốc, nên G-04 (``graph.export`` với ``schema = "graph-v2"``) nạp lại đúng AST đã dùng ở đây.

Dùng (trong ``implement/``)::

    python -m sbpvd.data.label_io file tests/fixtures/overflow/r2_oz1_v04.sol --version 0.4.26
    python -m sbpvd.data.label_io batch [--workers 8]    # → data/io/samples/<nguồn>.jsonl, excluded.jsonl, run.json
    python -m sbpvd.data.label_io graphs [--workers 8]   # → data/io/graphs/<nguồn>.jsonl (graph-v2, integer-overflow)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable, Iterable

from sbpvd.data.calls import CallDetector
from sbpvd.data.label import Compiler, _find_function, _take, _write_jsonl, _write_sorted, statement_calls
from sbpvd.data.safemath_detect import SYMBOL, R2Detector
from sbpvd.data.sbp_detect import FUNCTION_KINDS, _source_name_to_local
from sbpvd.graph.defuse import arith_ops
from sbpvd.graph.statements import Skipped, extract_function
from sbpvd.solidity.ast_loader import SolidityAst

Node = dict[str, Any]
ROOT = Path(__file__).resolve().parents[3]
IO_DIR = ROOT / "data" / "io"
SAMPLES_DIR = IO_DIR / "samples"

SCHEMA_VERSION = "sample-v2"
VULNERABILITY = "integer-overflow"
TAG = "strip-R2"
EXCLUDED_REASONS = ("sbp_helper", "unrecognized_safe_call", "message_not_literal", "strip_compile_failed",
                    "ast_diff_mismatch", "strip_error", "variant_missing", "label_not_arith", "empty_body",
                    "too_many_nodes", "unsupported_construct", "function_named_constructor", "duplicate_sample_id")


def in_scope(contract: Node, fn: Node) -> bool:
    """Phạm vi hàm của P-02 mục 5 (như ``sbp_detect.Detector.in_universe``)."""
    return contract.get("contractKind") == "contract" and fn.get("kind", "function") in FUNCTION_KINDS \
        and bool(fn.get("body")) and fn.get("implemented", True) is not False


def statement_arith(fs) -> list[dict[str, Any]]:
    ops = arith_ops(fs)
    return sorted(({"stmt_src": n.src, "ops": ops[n.id]} for n in fs.nodes if ops[n.id]),
                  key=lambda a: int(a["stmt_src"].split(":")[0]))


class UnitLabeler:
    """Gán nhãn L2 cho mọi hàm trong các tệp ``files`` của một đơn vị biên dịch."""

    def __init__(self, unit_path: str, version: str, files: list[dict[str, str]], variants: list[dict[str, Any]],
                 compiler: Compiler, base: Path = ROOT):
        self.unit_path, self.version, self.compiler, self.base = unit_path, version, compiler, base
        self.files = files
        self.variants = {v["file"]: v for v in variants}
        self._variant_ast: dict[str, SolidityAst | Exception] = {}

    def _load(self, file_path: str) -> SolidityAst:
        output, contents = self.compiler(file_path, self.version)
        return SolidityAst(output, contents, self.version)

    def variant_ast(self, rec: dict[str, Any]) -> SolidityAst:
        key = rec["variant_path"]
        if key not in self._variant_ast:
            try:
                self._variant_ast[key] = self._load(key)
            except Exception as exc:                            # noqa: BLE001
                self._variant_ast[key] = exc
        got = self._variant_ast[key]
        if isinstance(got, Exception):
            raise got
        return got

    def run(self) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        ast = self._load(self.unit_path)
        paths = dict(ast.paths)
        det = R2Detector(ast)
        by_local = {r["local_path"]: r for r in self.files}
        todo = []
        for name, local in _source_name_to_local(self.unit_path, ast.units, self.base).items():
            row = by_local.get(local)
            if row is None:
                continue
            for contract in ast.contracts(name):
                for fn in ast.functions(contract):
                    if in_scope(contract, fn):
                        todo.append((name, row, contract, fn, [info for _, info in det.calls(fn.get("body"))]))

        users = {ast.enclosing(fn, "ContractDefinition")["id"] for *_, fn, calls in todo
                 if any(c["accepted"] for c in calls)}
        in_safemath = set()
        for d in ast.contracts():
            bases = d.get("linearizedBaseContracts") or [d["id"]]
            if users & set(bases):
                in_safemath.update(bases)

        cd = CallDetector(ast)
        samples, excluded = [], []
        for name, row, contract, fn, calls in todo:
            base = self._base(row, contract, fn, ast)
            acc = [c for c in calls if c["accepted"]]
            rejected = sorted({c["name"] for c in calls if not c["accepted"]})
            if base["function"] == "constructor":
                rec, why = None, ("function_named_constructor", "")
            elif det.verdict(fn).accepted:
                rec, why = None, ("sbp_helper", "")
            elif rejected:
                rec, why = None, ("unrecognized_safe_call", ", ".join(rejected))
            elif any(c.get("message") == "nonliteral" for c in acc):
                rec, why = None, ("message_not_literal", "")
            elif acc:
                rec, why = self._stripped(base, paths[int(fn["src"].split(":")[2])], contract, fn, acc)
            else:
                source = "unguarded_in_safemath_contract" if contract["id"] in in_safemath \
                    else "contract_without_safemath"
                rec, why = self._sample(base, ast, contract, fn, cd, "original_unguarded", [], [], source,
                                        self.unit_path)
            if rec is not None:
                samples.append(rec)
            else:
                excluded.append({**{k: base[k] for k in ("contract_uid", "source_dataset", "source_ref", "contract",
                                                          "function")},
                                 "unit_path": self.unit_path, "file": name, "function_src": fn["src"],
                                 "r2_calls": len(acc), "excluded_reason": why[0], "detail": why[1]})
        return samples, excluded

    @staticmethod
    def _base(row: dict[str, str], contract: Node, fn: Node, ast: SolidityAst) -> dict[str, Any]:
        overloaded = sum(1 for f in ast.functions(contract) if ast.function_name(f) == ast.function_name(fn)) > 1
        return {"contract_uid": row["contract_uid"], "source_dataset": row["source_dataset"],
                "source_ref": row["source_ref"], "source_sha256": row["sha256"], "contract": contract["name"],
                "function": ast.function_name(fn), "overloaded": overloaded}

    def _stripped(self, base: dict[str, Any], file: str, contract: Node, fn: Node, acc: list[dict[str, Any]]):
        var = self.variants.get(file)
        if var is None:
            return None, ("variant_missing", f"không có biến thể {TAG} cho {file}")
        if var["status"] != "ok":
            return None, (var["status"], var.get("reason") or "")
        info = next((f for f in var["functions"] if f["function_src"] == fn["src"]), None)
        replaced = [r for r in var["replaced"] if r["function_src"] == fn["src"]]
        if info is None or len(replaced) != len(acc):
            return None, ("variant_missing", f"biến thể thay {len(replaced)}/{len(acc)} lời gọi R2 của hàm")
        try:
            vast = self.variant_ast(var)
        except Exception as exc:                                # noqa: BLE001
            return None, ("strip_compile_failed", f"{type(exc).__name__}: {exc}"[:200])
        found = _find_function(vast, contract["name"], info["function_src_variant"])
        if found is None:
            return None, ("variant_missing", f"không thấy hàm tại {info['function_src_variant']} trong biến thể")
        vcontract, vfn = found
        sbp = [{"type": "R2", "name": r["name"], "pattern": r["pattern"], "form": r["form"],
                "removed_src": r["removed_src"]} for r in replaced]
        return self._sample(base, vast, vcontract, vfn, CallDetector(vast), "stripped", sbp, replaced, None,
                            var["variant_path"])

    def _sample(self, base: dict[str, Any], ast: SolidityAst, contract: Node, fn: Node, cd: CallDetector,
                variant: str, sbp: list[dict[str, Any]], replaced: list[dict[str, Any]], neutral_source: str | None,
                file_path: str):
        fs = extract_function(ast, contract, fn)
        if isinstance(fs, Skipped):
            return None, (fs.reason if fs.reason in EXCLUDED_REASONS else "unsupported_construct", fs.detail)
        calls = statement_calls(ast, fs, fn, cd)
        arith = statement_arith(fs)
        kind_of = {c["stmt_src"]: c["call_kind"] for c in calls}
        arith_of = {a["stmt_src"]: set(a["ops"]) for a in arith}
        by_node: dict[str, set[str]] = defaultdict(set)
        for r in replaced:
            node = fs.enclosing_statement(r["binop_src_variant"])
            if node is None:
                return None, ("label_not_arith", f"phép đã gỡ {r['binop_src_variant']} không thuộc nút câu lệnh nào")
            by_node[node.src].add(SYMBOL[r["pattern"]])
        for src, ops in by_node.items():
            if not ops <= arith_of.get(src, set()):
                return None, ("label_not_arith", f"nút {src}: phép {sorted(ops)} không có trong arith_ops")
        labels = [{"stmt_src": src, "label": 1, "rule": "L2", "ops": sorted(ops), "call_kind": kind_of.get(src)}
                  for src, ops in sorted(by_node.items(), key=lambda kv: int(kv[0].split(":")[0]))]
        sid = f"{base['contract_uid']}__{base['contract']}__{base['function']}"
        if base["overloaded"]:
            sid += f"@{fn['src'].split(':')[0]}"
        rec = {"schema_version": SCHEMA_VERSION, "vulnerability": VULNERABILITY,
               "sample_id": f"{sid}__{TAG if variant == 'stripped' else 'orig'}", "contract_uid": base["contract_uid"],
               "group_id": None, "source_dataset": base["source_dataset"], "source_ref": base["source_ref"],
               "source_sha256": base["source_sha256"], "variant": variant, "sbp": sbp, "neutral_source": neutral_source,
               "solc_version": self.version, "file_path": file_path, "contract": base["contract"],
               "function": base["function"], "function_src": fn["src"], "statement_labels": labels,
               "statement_arith": arith, "statement_calls": calls, "default_label": 0}
        return rec, None


def label_unit(unit_path: str, version: str, files: list[dict[str, str]], variants: list[dict[str, Any]],
               compiler: Compiler, base: Path = ROOT) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    return UnitLabeler(unit_path, version, files, variants, compiler, base).run()


def make_compiler(base: Path = ROOT, cache_dir: Path | None = None,
                  variants: Iterable[dict[str, Any]] = ()) -> Compiler:
    """``Compiler`` của D-02 cho mẫu X-04: tệp biến thể ``strip-R2`` biên dịch qua đơn vị gốc (như ``label``)."""
    from sbpvd.data.label import make_compiler as _make

    return _make(base, cache_dir, [v for v in variants if v.get("variant_path")])


class IoCompiler:
    """Như ``make_compiler`` nhưng pickle được (``graph.export.run_export`` gửi compiler sang tiến trình con):
    chỉ giữ đường dẫn, đọc ``variants.jsonl`` lần đầu được gọi."""

    def __init__(self, variants_path: Path | str, base: Path | str = ROOT, cache_dir: Path | str | None = None):
        self.variants_path, self.base = str(variants_path), str(base)
        self.cache_dir = str(cache_dir) if cache_dir else None
        self._fn: Compiler | None = None

    def __getstate__(self) -> dict[str, Any]:
        return {**self.__dict__, "_fn": None}

    def __call__(self, file_path: str, version: str) -> tuple[dict, dict[str, bytes]]:
        if self._fn is None:
            from sbpvd.data.safemath_strip import read_variants

            self._fn = make_compiler(Path(self.base), Path(self.cache_dir) if self.cache_dir else None,
                                     read_variants(Path(self.variants_path)))
        return self._fn(file_path, version)


def run_graphs(samples_dir: Path = SAMPLES_DIR, out_dir: Path = IO_DIR / "graphs", variants_path: Path | None = None,
               workers: int = 1, limit: int | None = None, log: Callable[[str], None] = print) -> dict[str, Any]:
    """G-04 cho mẫu ``sample-v2``: ``graph-v2`` với ``vulnerability = integer-overflow`` → ``data/io/graphs/``."""
    from sbpvd.data.safemath_strip import VARIANTS_PATH
    from sbpvd.graph.export import run_export

    return run_export(sample_files(samples_dir), out_dir, workers=workers, limit=limit, log=log, schema="graph-v2",
                      compiler=IoCompiler(variants_path or VARIANTS_PATH))


# ---------------------------------------------------------------------------
# Chạy hàng loạt
# ---------------------------------------------------------------------------

_WORKER: dict[str, Any] = {}


def _init_worker(base: str, cache_dir: str, variants_path: str) -> None:
    from sbpvd.data.safemath_strip import read_variants

    variants = read_variants(Path(variants_path)) if Path(variants_path).exists() else []
    by_unit: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for v in variants:
        by_unit[v["unit_path"]].append(v)
    _WORKER.update(base=Path(base), by_unit=by_unit, compiler=make_compiler(Path(base), Path(cache_dir), variants))


def _run_unit(unit_path: str, version: str, files: list[dict[str, str]]) -> dict[str, Any]:
    try:
        samples, excluded = label_unit(unit_path, version, files, _WORKER["by_unit"].get(unit_path, []),
                                       _WORKER["compiler"], _WORKER["base"])
        return {"unit": unit_path, "error": None, "samples": samples, "excluded": excluded}
    except Exception as exc:                                    # noqa: BLE001
        return {"unit": unit_path, "error": f"{type(exc).__name__}: {exc}"[:300], "samples": [], "excluded": []}


def run_batch(status_path: Path | None = None, variants_path: Path | None = None, out_dir: Path = SAMPLES_DIR,
              base: Path = ROOT, cache_dir: Path | None = None, workers: int | None = None, limit: int | None = None,
              log: Callable[[str], None] = print) -> dict[str, Any]:
    from sbpvd.data.safemath_strip import VARIANTS_PATH, plan_units
    from sbpvd.solidity.compile import CACHE_DIR, read_csv

    t0 = time.time()
    status_path = status_path or CACHE_DIR / "status.csv"
    variants_path = variants_path or VARIANTS_PATH
    cache_dir = cache_dir or CACHE_DIR
    units = plan_units(read_csv(status_path))
    if limit:
        units = units[:limit]
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    log(f"[..] {len(units)} đơn vị biên dịch solc < 0.8; {workers} tiến trình")
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = out_dir / "samples.unsorted.tmp"
    index: list[tuple[str, str, str, int, str]] = []
    excluded: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    counts: Counter = Counter()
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
                counts[f"samples:{smp['variant']}"] += 1
                counts["positive_statements"] += len(smp["statement_labels"])
                counts["candidate_statements"] += len(smp["statement_arith"])
                index.append((smp["source_dataset"], smp["contract_uid"], smp["sample_id"], tmp.tell(),
                              smp["function_src"]))
                tmp.write((json.dumps(smp, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
            excluded.extend(out["excluded"])
            if out["error"]:
                errors.append({"unit": out["unit"], "error": out["error"]})
            if done % 5000 == 0:
                log(f"[..] {done}/{len(units)} đơn vị, {len(index)} mẫu; {time.time() - t0:.0f} giây")
    dropped = _write_sorted(tmp_path, index, out_dir)
    for d in dropped:
        d.pop("sbp_types", None)
    excluded += dropped
    tmp_path.unlink()
    excluded.sort(key=lambda e: (e["source_dataset"], e["contract_uid"], e.get("file") or "", e["function_src"]))
    _write_jsonl(out_dir / "excluded.jsonl", excluded)
    counts.update(f"excluded:{e['excluded_reason']}" for e in excluded)
    run = {"format": "io-label-run-v1", "units": len(units), "limit": limit,
           "samples": len(index) - counts["excluded:duplicate_sample_id"], "excluded": len(excluded),
           "errors": sorted(errors, key=lambda e: e["unit"]), "counts": dict(sorted(counts.items())),
           "seconds": round(time.time() - t0, 1)}
    (out_dir / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                                      encoding="utf-8")
    log(f"[OK] {run['samples']} mẫu, {len(excluded)} hàm bị loại, {len(errors)} đơn vị lỗi; {run['seconds']} giây")
    return run


def sample_files(out_dir: Path = SAMPLES_DIR) -> list[Path]:
    return sorted(p for p in out_dir.glob("*.jsonl") if p.name != "excluded.jsonl")


def label_file(path: Path, version: str | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Cả chuỗi X-04 trên một tệp (fixture, thử tay): gỡ R2 vào thư mục tạm, rồi gán nhãn. Dùng cho test."""
    import hashlib
    import tempfile

    from sbpvd.data.safemath_strip import strip_file, variant_id
    from sbpvd.solidity.compile import compile_file

    path = Path(path).resolve()
    res = compile_file(path, version)
    res.raise_for_error()
    tmp = Path(tempfile.mkdtemp(prefix="label_io_"))
    unit_rel = path.name
    (tmp / unit_rel).write_bytes(path.read_bytes())
    rec = strip_file(res.output, res.contents, res.version, res.main,
                     lambda new: compile_file(path, res.version, overrides={res.main: new}))
    new = rec.pop("new_bytes")
    variants = []
    if rec["status"] == "ok":
        vid = variant_id(unit_rel, res.main)
        vpath = tmp / "variants" / vid / path.name
        vpath.parent.mkdir(parents=True)
        vpath.write_bytes(new)
        variants.append({**rec, "unit_path": unit_rel, "file": res.main, "variant_path": vpath.relative_to(tmp).as_posix(),
                         "variant_sha256": hashlib.sha256(new).hexdigest()})
    elif rec["status"] != "no_call":
        variants.append({**rec, "unit_path": unit_rel, "file": res.main, "variant_path": None})
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    row = {"local_path": unit_rel, "contract_uid": "fixture", "source_dataset": "fixture", "source_ref": path.name,
           "sha256": sha}
    return label_unit(unit_rel, res.version, [row], variants, make_compiler(tmp, None, variants), tmp)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Gán nhãn L2 và xuất sample-v2 (X-04).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("file", help="cả chuỗi gỡ + gán nhãn trên một tệp; in mẫu và hàm bị loại")
    p.add_argument("path")
    p.add_argument("--version")
    b = sub.add_parser("batch", help="cả corpus solc < 0.8 → data/io/samples/")
    b.add_argument("--workers", type=int)
    b.add_argument("--limit", type=int)
    b.add_argument("--status")
    g = sub.add_parser("graphs", help="xuất graph-v2 cho data/io/samples → data/io/graphs (G-04)")
    g.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    g.add_argument("--limit", type=int)
    args = ap.parse_args(argv)
    if args.cmd == "file":
        samples, excluded = label_file(Path(args.path), args.version)
        print(json.dumps({"samples": samples, "excluded": excluded}, ensure_ascii=False, indent=1))
        return 0
    if args.cmd == "graphs":
        run_graphs(workers=args.workers, limit=args.limit)
        return 0
    run = run_batch(Path(args.status) if args.status else None, workers=args.workers, limit=args.limit)
    return 1 if run["errors"] and len(run["errors"]) == run["units"] else 0


if __name__ == "__main__":
    sys.exit(main())
