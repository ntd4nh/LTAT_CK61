"""Gỡ R2 và kiểm chứng biến thể ``strip-R2`` (việc X-04; đặc tả ``overflow-label-spec.md`` mục 4).

Với mỗi tệp nguồn (solc < 0.8) có lời gọi R2 được nhận (``safemath_detect``), sinh **một** biến thể ``strip-R2``:

1. mỗi lời gọi R2 thành phép thô ``L OP R`` (bảng mục 4.1: dạng gắn, tĩnh, nội bộ); đối số thông báo bị bỏ;
   lời gọi lồng nhau được gỡ từ trong ra ngoài, ghép trên đúng byte của tệp gốc;
2. **ngoặc tối thiểu**: phép thô được bọc ngoặc khi đứng ở chỗ cần biểu thức nguyên tố (trước ``.member``, trước
   ``[i]``, sau toán tử một ngôi) hoặc làm toán hạng của phép có độ ưu tiên cao hơn, hay bằng nhưng ở vế phải;
   toán hạng L được bọc khi có độ ưu tiên thấp hơn OP, toán hạng R khi thấp hơn hay bằng OP;
3. **ép kiểu**: L có kiểu khác T thì viết ``T(L)`` (literal luôn bị ép);
4. biên dịch lại cùng đơn vị, cùng phiên bản solc, chỉ thay tệp đó (như D-04);
5. so AST song song (mục 4.2): mỗi lời gọi đã thay phải thành đúng một ``BinaryOperation`` toán tử OP, chỉ thêm
   ngoặc và ép kiểu ở đúng chỗ đã thêm, hai toán hạng trùng cây con gốc; phần còn lại của mọi tệp trùng hẳn
   (bỏ id, vị trí, và ``isPure``/``isConstant`` vì hai cờ này lan lên cha khi lời gọi thành phép tính).

Không thay: lời gọi nằm trong chính một hàm R2 (hàm bọc chuyển tiếp, thư viện giữ nguyên) và lời gọi có đối số
thông báo không phải literal (hàm chứa nó bị loại ``message_not_literal`` ở bước gán nhãn).

Hai điểm làm rõ so với chữ của đặc tả [ĐX], ghi ở báo cáo X-04: phép thô ở vế phải của **mọi** phép cùng độ ưu
tiên đều được bọc (không chỉ ``-``), vì mục 4.2 đòi AST giữ đúng cây (``x + (a + b)`` khác ``x + a + b``); toán hạng
R cùng độ ưu tiên với OP cũng được bọc, cùng lý do.

Dùng (trong ``implement/``)::

    python -m sbpvd.data.safemath_strip file tests/fixtures/overflow/strip_cases.sol [--version 0.5.17]
    python -m sbpvd.data.safemath_strip batch [--workers 8]     # → data/io/variants/, data/io/r2_hits.jsonl
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Iterable

from sbpvd.data.safemath_detect import SYMBOL, R2Detector, _type
from sbpvd.data.sbp_strip import _DROP_KEYS, _DROP_SUFFIXES, _TYPE_ID_NUM, canonical, parse_src
from sbpvd.solidity.ast_loader import SolidityAst

Node = dict[str, Any]
ROOT = Path(__file__).resolve().parents[3]
IO_DIR = ROOT / "data" / "io"
VARIANTS_DIR = IO_DIR / "variants"
VARIANTS_PATH = VARIANTS_DIR / "variants.jsonl"
HITS_PATH = IO_DIR / "r2_hits.jsonl"
RUN_PATH = VARIANTS_DIR / "run.json"

SCHEMA_VERSION = "io-variant-v1"
VARIANT = "strip-R2"
STATUSES = ("ok", "strip_compile_failed", "ast_diff_mismatch", "strip_error")
MAX_MINOR = (0, 8)                      # chỉ solc < 0.8 (mục 1)
_IGNORE = frozenset({"isPure", "isConstant"})

# Độ ưu tiên của Solidity (số lớn gắn chặt hơn): docs "Order of Precedence of Operators".
_BINARY_PREC = {"**": 13, "*": 12, "/": 12, "%": 12, "+": 11, "-": 11, "<<": 10, ">>": 10, ">>>": 10, "&": 9,
                "^": 8, "|": 7, "<": 6, ">": 6, "<=": 6, ">=": 6, "==": 5, "!=": 5, "&&": 4, "||": 3}
_PRIMARY = 16


def solc_in_scope(version: str) -> bool:
    major, minor, *_ = (int(x) for x in version.split("."))
    return (major, minor) < MAX_MINOR


def _span(node: Node) -> tuple[int, int]:
    s, length, _ = parse_src(node["src"])
    return s, s + length


def _prec(node: Node, plans: dict[int, "Plan"]) -> int:
    if node.get("id") in plans:
        return _BINARY_PREC[plans[node["id"]].symbol]
    t = node.get("nodeType")
    if t == "BinaryOperation":
        return _BINARY_PREC.get(node.get("operator"), 0)
    if t == "Conditional":
        return 2
    if t == "Assignment":
        return 1
    if t == "UnaryOperation":
        return 14 if node.get("prefix") else 15
    return _PRIMARY


def _is_paren(n: Any) -> bool:
    return isinstance(n, dict) and n.get("nodeType") == "TupleExpression" and not n.get("isInlineArray") \
        and len(n.get("components") or []) == 1 and n["components"][0] is not None


# ---------------------------------------------------------------------------
# Kế hoạch thay và dựng văn bản
# ---------------------------------------------------------------------------

@dataclass
class Plan:
    call: Node
    info: dict[str, Any]
    left: Node
    right: Node
    symbol: str
    type: str
    cast: bool
    wrap_left: bool = False
    wrap_right: bool = False
    outer_wrap: bool = False


def make_plans(ast: SolidityAst, items: Iterable[tuple[Node, dict[str, Any]]]) -> dict[int, Plan]:
    out: dict[int, Plan] = {}
    for call, info in items:
        callee = call["expression"]
        args = call.get("arguments") or []
        if info["form"] == "bound":
            left, right = callee["expression"], args[0]
        else:
            left, right = args[0], args[1]
        out[call["id"]] = Plan(call, info, left, right, SYMBOL[info["pattern"]], info["type"],
                               cast=_type(left) != info["type"])
    return out


class Renderer:
    """Dựng lại byte của tệp với mọi lời gọi trong ``plans`` đã thay (mục 4.1)."""

    def __init__(self, ast: SolidityAst, data: bytes, plans: dict[int, Plan]):
        self.ast, self.data, self.plans = ast, data, plans

    def _topmost(self, node: Node) -> list[Node]:
        out, stack = [], list(self.ast.children(node))
        while stack:
            n = stack.pop()
            if n.get("id") in self.plans and n.get("nodeType") == "FunctionCall":
                out.append(n)
            else:
                stack.extend(self.ast.children(n))
        return sorted(out, key=lambda n: _span(n)[0])

    def _context_wrap(self, call: Node) -> bool:
        parent = self.ast.parent(call)
        if parent is None:
            return False
        t = parent.get("nodeType")
        if t == "MemberAccess":
            return parent.get("expression") is call
        if t == "IndexAccess":
            return parent.get("baseExpression") is call
        if t == "UnaryOperation":
            return True
        if t == "BinaryOperation":
            p, q = _BINARY_PREC[self.plans[call["id"]].symbol], _BINARY_PREC.get(parent.get("operator"), 0)
            return q > p or (q == p and parent.get("rightExpression") is call)
        if t == "FunctionCall":
            return parent.get("expression") is call
        if t == "Conditional":
            return parent.get("condition") is call
        return False

    def emit(self, node: Node) -> bytes:
        if node.get("id") in self.plans and node.get("nodeType") == "FunctionCall":
            return self._emit_plan(self.plans[node["id"]])
        start, end = _span(node)
        out, pos = [], start
        for d in self._topmost(node):
            ds, de = _span(d)
            text = self._emit_plan(self.plans[d["id"]])
            if self._context_wrap(d):
                self.plans[d["id"]].outer_wrap = True
                text = b"(" + text + b")"
            out += [self.data[pos:ds], text]
            pos = de
        out.append(self.data[pos:end])
        return b"".join(out)

    def _emit_plan(self, p: Plan) -> bytes:
        prec = _BINARY_PREC[p.symbol]
        lt, rt = self.emit(p.left), self.emit(p.right)
        if p.cast:
            lt = p.type.encode() + b"(" + lt + b")"
        elif _prec(p.left, self.plans) < prec:
            p.wrap_left, lt = True, b"(" + lt + b")"
        if _prec(p.right, self.plans) <= prec:
            p.wrap_right, rt = True, b"(" + rt + b")"
        return lt + b" " + p.symbol.encode() + b" " + rt

    def render_file(self, unit: Node) -> bytes:
        """Byte của cả tệp sau khi thay (``unit`` là ``SourceUnit`` của tệp)."""
        start, end = _span(unit)
        body = self.emit(unit)
        return self.data[:start] + body + self.data[end:]


# ---------------------------------------------------------------------------
# So AST song song (mục 4.2)
# ---------------------------------------------------------------------------

class Mismatch(Exception):
    pass


@dataclass
class MatchResult:
    binops: dict[int, str] = field(default_factory=dict)        # id lời gọi gốc → src của BinaryOperation trong biến thể
    functions: dict[str, str] = field(default_factory=dict)     # src hàm gốc → src hàm trong biến thể


def _keep(k: str) -> bool:
    return not (k in _DROP_KEYS or k.endswith(_DROP_SUFFIXES) or k in _IGNORE)


class Matcher:
    def __init__(self, plans: dict[int, Plan]):
        self.plans = plans
        self.out = MatchResult()

    def match(self, o: Any, v: Any, path: str = "") -> None:
        if isinstance(o, dict):
            if not isinstance(v, dict):
                raise Mismatch(f"{path}: kiểu khác")
            if o.get("nodeType") == "FunctionCall" and o.get("id") in self.plans:
                self._match_plan(self.plans[o["id"]], v, path)
                return
            for k in sorted({k for k in o if _keep(k)} | {k for k in v if _keep(k)}):
                self.match(o.get(k), v.get(k), f"{path}/{k}")
            if o.get("nodeType") == "FunctionDefinition":
                self.out.functions[o["src"]] = v["src"]
        elif isinstance(o, list):
            if not isinstance(v, list) or len(o) != len(v):
                raise Mismatch(f"{path}: số phần tử khác")
            for i, (x, y) in enumerate(zip(o, v)):
                self.match(x, y, f"{path}/{i}")
        else:
            if isinstance(o, str) and isinstance(v, str) and "$" in o:
                o, v = _TYPE_ID_NUM.sub("_$#", o), _TYPE_ID_NUM.sub("_$#", v)
            if o != v:
                raise Mismatch(f"{path}: {str(o)[:60]!r} ≠ {str(v)[:60]!r}")

    def _match_plan(self, p: Plan, v: Node, path: str) -> None:
        here = f"{path}<{p.info['name']}>"
        if p.outer_wrap:
            if not _is_paren(v):
                raise Mismatch(f"{here}: thiếu ngoặc ngoài")
            v = v["components"][0]
        if v.get("nodeType") != "BinaryOperation" or v.get("operator") != p.symbol:
            raise Mismatch(f"{here}: không thành BinaryOperation {p.symbol!r}")
        left, right = v["leftExpression"], v["rightExpression"]
        if p.cast:
            if left.get("nodeType") != "FunctionCall" or left.get("kind") != "typeConversion" \
                    or len(left.get("arguments") or []) != 1 or _type(left) != p.type:
                raise Mismatch(f"{here}: thiếu ép kiểu {p.type}(…)")
            left = left["arguments"][0]
        elif p.wrap_left:
            if not _is_paren(left):
                raise Mismatch(f"{here}: thiếu ngoặc quanh L")
            left = left["components"][0]
        if p.wrap_right:
            if not _is_paren(right):
                raise Mismatch(f"{here}: thiếu ngoặc quanh R")
            right = right["components"][0]
        self.match(p.left, left, f"{here}/L")
        self.match(p.right, right, f"{here}/R")
        self.out.binops[p.call["id"]] = v["src"]


def ast_match(before: dict, after: dict, file: str, plans: dict[int, Plan]) -> tuple[MatchResult | None, str | None]:
    """(kết quả, None) nếu AST biến thể đúng như mục 4.2; không thì (None, mô tả chỗ khác)."""
    b_src, a_src = before.get("sources") or {}, after.get("sources") or {}
    if set(b_src) != set(a_src):
        return None, f"tập tệp khác nhau: {sorted(set(b_src) ^ set(a_src))}"
    m = Matcher(plans)
    for name in sorted(b_src):
        if name == file:
            try:
                m.match(b_src[name]["ast"], a_src[name]["ast"])
            except Mismatch as exc:
                return None, f"{name}: {exc}"
        elif canonical(b_src[name]["ast"]) != canonical(a_src[name]["ast"]):
            return None, f"{name}: AST đổi ở tệp không gỡ"
    if len(m.out.binops) != len(plans):
        return None, f"{file}: tìm lại {len(m.out.binops)}/{len(plans)} phép đã thay"
    return m.out, None


# ---------------------------------------------------------------------------
# Một tệp → một biến thể
# ---------------------------------------------------------------------------

def replaceable_calls(ast: SolidityAst, det: R2Detector, file: str) -> tuple[list[tuple[Node, dict[str, Any]]],
                                                                            list[dict[str, Any]]]:
    """(lời gọi sẽ thay, mọi lời gọi liên quan R2 trong tệp kèm ``skip`` nếu không thay)."""
    todo, seen = [], []
    for call in ast.find_all("FunctionCall", ast.units[file]):
        info = det.call_info(call)
        if info is None:
            continue
        fn = ast.enclosing(call, "FunctionDefinition", "ModifierDefinition")
        skip = None
        if not info["accepted"]:
            skip = "rejected"
        elif fn is not None and fn.get("nodeType") == "FunctionDefinition" and det.verdict(fn).accepted:
            skip = "inside_r2_function"
        elif info.get("message") == "nonliteral":
            skip = "message_not_literal"
        seen.append({**info, "skip": skip, "function_src": fn["src"] if fn is not None else None})
        if skip is None:
            todo.append((call, info))
    return todo, seen


def variant_id(unit_path: str, file: str) -> str:
    return hashlib.sha256(f"{unit_path}\n{file}\n{VARIANT}".encode()).hexdigest()[:16]


def strip_file(output: dict, contents: dict[str, bytes], version: str, file: str,
               recompile: Callable[[bytes], Any]) -> dict[str, Any]:
    """Sinh và kiểm chứng biến thể của ``file``. ``recompile(byte mới)`` → kết quả có ``ok``, ``output``, ``key``,
    ``error_kind``, ``error``. Trả về phần bản ghi phụ thuộc nội dung (``status``, ``replaced``, ``new_bytes``…)."""
    raw = copy.deepcopy(output)                                # SolidityAst(normalize=False) không sửa cây, vẫn chép cho chắc
    ast = SolidityAst(raw, contents, version, normalize=False)
    det = R2Detector(ast)
    todo, seen = replaceable_calls(ast, det, file)
    rec: dict[str, Any] = {"status": None, "reason": None, "replaced": [], "skipped_calls": [],
                           "functions": [], "new_bytes": None, "variant_compile_key": None}
    rec["skipped_calls"] = [{k: c.get(k) for k in ("name", "form", "pattern", "removed_src", "function_src", "skip",
                                                    "reject_reason")} for c in seen if c["skip"]]
    if not todo:
        rec["status"] = "no_call"
        return rec
    plans = make_plans(ast, todo)
    data = contents[file] if isinstance(contents[file], bytes) else contents[file].encode("utf-8")
    new = Renderer(ast, data, plans).render_file(ast.units[file])
    rec["new_bytes"] = new
    res = recompile(new)
    rec["variant_compile_key"] = getattr(res, "key", None)
    fn_of = {c["removed_src"]: c["function_src"] for c in seen}
    replaced = [{"name": p.info["name"], "pattern": p.info["pattern"], "form": p.info["form"],
                 "removed_src": p.call["src"], "function_src": fn_of.get(p.call["src"]), "cast": p.cast,
                 "message": p.info.get("message"), "binop_src_variant": None}
                for p in sorted(plans.values(), key=lambda p: _span(p.call)[0])]
    rec["replaced"] = replaced
    if not res.ok:
        rec.update(status="strip_compile_failed", reason=f"{res.error_kind}: {res.error}"[:300])
        return rec
    found, diff = ast_match(output, res.output, file, plans)
    if diff:
        rec.update(status="ast_diff_mismatch", reason=diff[:300])
        return rec
    by_src = {plans[i].call["src"]: s for i, s in found.binops.items()}
    for r in replaced:
        r["binop_src_variant"] = by_src[r["removed_src"]]
    fns = sorted({r["function_src"] for r in replaced if r["function_src"]}, key=lambda s: parse_src(s)[0])
    rec["functions"] = [{"function_src": s, "function_src_variant": found.functions[s]}
                        for s in fns if s in found.functions]
    rec["status"] = "ok"
    return rec


# ---------------------------------------------------------------------------
# Chạy hàng loạt
# ---------------------------------------------------------------------------

def r2_rows(ast: SolidityAst, det: R2Detector, path: str) -> list[dict[str, Any]]:
    """Dòng của ``r2_hits.jsonl``: mọi hàm được nhận là R2 hoặc có tên khớp ``io.safe_name_pattern``."""
    return [{"contract": c["name"], "contract_kind": c.get("contractKind"), "function": fn.get("name"),
             "function_src": fn["src"], "visibility": fn.get("visibility"), "accepted": v.accepted, "op": v.op,
             "check": v.check, "reject_reason": v.reason, "type": v.type}
            for c, fn, v in det.r2_functions(path)]


def _run_unit(unit_path: str, version: str, files: list[dict[str, str]], base: str, cache_dir: str,
              out_dir: str) -> dict[str, Any]:
    from sbpvd.data.sbp_detect import _source_name_to_local
    from sbpvd.solidity.compile import compile_file

    out: dict[str, Any] = {"unit": unit_path, "error": None, "variants": [], "hits": []}
    try:
        orig = compile_file(Path(base) / unit_path, version, cache_dir=cache_dir)
        if not orig.ok:
            out["error"] = f"{orig.error_kind}: {orig.error}"[:300]
            return out
        ast = SolidityAst(orig.output, orig.contents, version, normalize=False)
        det = R2Detector(ast)
        by_local = {r["local_path"]: r for r in files}
        for name, local in _source_name_to_local(unit_path, ast.units, Path(base)).items():
            row = by_local.get(local)
            if row is None:
                continue
            meta = {k: row[k] for k in ("source_dataset", "contract_uid", "source_ref", "local_path", "sha256")}
            meta["compile_key"] = row["key"]
            for h in r2_rows(ast, det, name):
                out["hits"].append({**meta, "unit_path": unit_path, "solc_version": version, "file": name, **h})

            def recompile(new: bytes, _name: str = name):
                return compile_file(Path(base) / unit_path, version, overrides={_name: new}, cache_dir=cache_dir)

            rec = strip_file(orig.output, orig.contents, version, name, recompile)
            if rec["status"] == "no_call" and not rec["skipped_calls"]:
                continue
            vid = variant_id(unit_path, name)
            new = rec.pop("new_bytes")
            full = {"schema_version": SCHEMA_VERSION, "variant_id": vid, "variant": VARIANT, "sbp_type": "R2",
                    **meta, "unit_path": unit_path, "file": name, "solc_version": version, **rec,
                    "variant_path": None, "variant_sha256": None}
            if new is not None:
                full["variant_sha256"] = hashlib.sha256(new).hexdigest()
                if rec["status"] == "ok":
                    path = Path(out_dir) / "files" / vid / PurePosixPath(name).name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(new)
                    try:
                        full["variant_path"] = path.relative_to(Path(base)).as_posix()
                    except ValueError:
                        full["variant_path"] = path.as_posix()
            out["variants"].append(full)
    except Exception as exc:                                    # noqa: BLE001 — một đơn vị lỗi không làm hỏng cả lần chạy
        out["error"] = f"{type(exc).__name__}: {exc}"[:300]
    return out


def plan_units(status_rows: list[dict[str, str]]) -> list[tuple[str, str, list[dict[str, str]]]]:
    from sbpvd.data.sbp_detect import plan_units as _plan

    return [(u, v, f) for u, v, f in _plan(status_rows) if solc_in_scope(v)]


def run_batch(status_path: Path | None = None, out_dir: Path = VARIANTS_DIR, hits_path: Path = HITS_PATH,
              base: Path = ROOT, cache_dir: Path | None = None, workers: int | None = None, limit: int | None = None,
              log: Callable[[str], None] = print) -> dict[str, Any]:
    from sbpvd.solidity.compile import CACHE_DIR, read_csv

    t0 = time.time()
    cache_dir = cache_dir or CACHE_DIR
    status_path = status_path or CACHE_DIR / "status.csv"
    rows = read_csv(status_path)
    units = plan_units(rows)
    out_of_scope = len({(r["unit_path"], r["solc_version"]) for r in rows if r["status"] == "ok"}) - len(units)
    if limit:
        units = units[:limit]
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    log(f"[..] {len(units)} đơn vị solc < 0.8 ({out_of_scope} đơn vị solc ≥ 0.8 ngoài phạm vi); {workers} tiến trình")
    out_dir.mkdir(parents=True, exist_ok=True)
    variants, hits, errors = [], [], []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_run_unit, u, v, f, str(base), str(cache_dir), str(out_dir)) for u, v, f in units]
        for i, fut in enumerate(as_completed(futures), 1):
            res = fut.result()
            variants += res["variants"]
            hits += res["hits"]
            if res["error"]:
                errors.append({"unit": res["unit"], "error": res["error"]})
            if i % 2000 == 0:
                log(f"[..] {i}/{len(units)} đơn vị, {len(variants)} tệp có lời gọi R2; {time.time() - t0:.0f} giây")
    variants.sort(key=lambda r: (r["source_dataset"], r["unit_path"], r["file"]))
    hits.sort(key=lambda r: (r["source_dataset"], r["unit_path"], r["file"], parse_src(r["function_src"])[0]))
    _write_jsonl(out_dir / "variants.jsonl", variants)
    _write_jsonl(hits_path, hits)
    counts = Counter(r["status"] for r in variants)
    calls = Counter()
    for r in variants:
        calls.update(f"replaced:{c['pattern']}:{c['form']}" for c in r["replaced"])
        calls.update(f"skipped:{c['skip']}" for c in r["skipped_calls"])
    run = {"format": "io-strip-run-v1", "units": len(units), "units_solc_ge_0_8": out_of_scope, "limit": limit,
           "variants": len(variants), "status": dict(sorted(counts.items())), "calls": dict(sorted(calls.items())),
           "r2_functions": dict(sorted(Counter(f"{'accepted' if h['accepted'] else h['reject_reason']}"
                                               for h in hits).items())),
           "errors": sorted(errors, key=lambda e: e["unit"]), "seconds": round(time.time() - t0, 1)}
    (out_dir / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                                      encoding="utf-8")
    log(f"[OK] {len(variants)} tệp; {dict(counts)}; {len(errors)} đơn vị lỗi; {run['seconds']} giây → {out_dir}")
    return run


def read_variants(path: Path = VARIANTS_PATH) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _write_jsonl(path: Path, items: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for it in items:
            fh.write(json.dumps(it, ensure_ascii=False, sort_keys=True) + "\n")


def _file(path: str, version: str | None, show: bool) -> int:
    from sbpvd.solidity.compile import compile_file

    p = Path(path).resolve()
    res = compile_file(p, version)
    if not res.ok:
        print(f"[LỖI] {res.error_kind}: {res.error}", file=sys.stderr)
        return 1
    rec = strip_file(res.output, res.contents, res.version, res.main,
                     lambda new: compile_file(p, res.version, overrides={res.main: new}))
    new = rec.pop("new_bytes")
    print(json.dumps({k: v for k, v in rec.items()}, ensure_ascii=False, indent=1))
    if show and new is not None:
        sys.stdout.write(new.decode("utf-8", errors="replace"))
    return 0 if rec["status"] in ("ok", "no_call") else 2


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Gỡ R2 và kiểm chứng biến thể strip-R2 (X-04).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("file", help="thử trên một tệp; in bản ghi và (với --show) tệp đã gỡ")
    p.add_argument("path")
    p.add_argument("--version")
    p.add_argument("--show", action="store_true")
    b = sub.add_parser("batch", help="cả corpus solc < 0.8 → data/io/variants/, data/io/r2_hits.jsonl")
    b.add_argument("--workers", type=int)
    b.add_argument("--limit", type=int)
    b.add_argument("--status", help="status.csv của D-02 (mặc định data/compiled/status.csv)")
    args = ap.parse_args(argv)
    if args.cmd == "file":
        return _file(args.path, args.version, args.show)
    run = run_batch(Path(args.status) if args.status else None, workers=args.workers, limit=args.limit)
    return 1 if run["errors"] and len(run["errors"]) == run["units"] else 0


if __name__ == "__main__":
    sys.exit(main())
