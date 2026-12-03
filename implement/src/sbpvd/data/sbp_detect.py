"""Nhận diện SBP chống reentrancy trên AST: R1a (modifier khóa) và R1b (khóa viết trong thân hàm) — việc D-03.

Đặc tả: ``docs/specs/sbp-label-spec.md`` (P-02) mục 2, 3, 4. Tên modifier hay tên biến **không** quyết định nhận
hay từ chối; tên chỉ dùng để quyết định có ghi một khóa bị từ chối ra ``sbp_hits.jsonl`` không, và để thống kê.

Chạy trong ``implement/``::

    python -m sbpvd.data.sbp_detect file tests/fixtures/sbp/f04_r1a_helper_functions.sol [--version 0.8.34] [--json]
    python -m sbpvd.data.sbp_detect batch [--only sbp_dataset] [--limit N] [--workers N]
    python -m sbpvd.data.sbp_detect report        # sinh lại docs/reports/sbp-detect-stats.md từ data/sbp_hits.jsonl
    python -m sbpvd.data.sbp_detect audit [--seed 0] [--n 30] [--force]   # mẫu kiểm tra tay

``batch`` đọc ``data/compiled/status.csv`` (D-02): mỗi tệp biên dịch được phân tích một lần, trong đơn vị biên dịch
ghi ở cột ``unit_path``, kết quả lấy từ cache của D-02. Đầu ra:

- ``data/sbp_hits.jsonl`` (``sbp-hits-v1``): một dòng cho mỗi hàm có ít nhất một ứng viên SBP được ghi lại;
- ``data/sbp_detect_run.json``: số liệu của lần chạy;
- ``docs/reports/sbp-detect-stats.md``: thống kê.

Hàm được xét (P-02 mục 5): ``FunctionDefinition`` có thân, ``kind`` ∈ {function, fallback, receive}, trong hợp đồng
``contractKind = contract`` (kể cả ``abstract``). Một hàm có thể có nhiều ứng viên (ví dụ cả R1a và R1b); D-05 quyết
định loại mẫu (``multiple_sbp_kinds``, ``no_external_call``, ``sbp_helper`` …).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Iterable, Iterator

import yaml

from sbpvd.data.calls import CONFIG_PATH, CallDetector, declaration, load_wrappers
from sbpvd.solidity.ast_loader import SolidityAst

Node = dict[str, Any]
ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "data"
STATUS_PATH = DATA_DIR / "compiled" / "status.csv"
HITS_PATH = DATA_DIR / "sbp_hits.jsonl"
RUN_PATH = DATA_DIR / "sbp_detect_run.json"
REPORT_PATH = ROOT / "docs" / "reports" / "sbp-detect-stats.md"
AUDIT_PATH = ROOT / "docs" / "reports" / "sbp-detect-audit.md"
SCHEMA_VERSION = "sbp-hits-v1"

R1A_REASONS = ("unresolved_modifier", "placeholder_count", "no_lock_pattern", "no_lock_check", "lock_not_released",
               "check_does_not_block", "lock_var_not_state", "assembly_lock")
R1B_REASONS = ("no_lock_check", "lock_not_released", "nested_lock", "reset_not_last", "call_before_lock",
               "check_does_not_block", "lock_var_not_state", "no_lock_pattern")
PATTERNS = ("flag", "flag-via-helpers", "counter")
FUNCTION_KINDS = ("function", "fallback", "receive")
LOCK_TYPES = ("bool", "uint", "int")
TRAILING_OK = ("Return", "EmitStatement")
REVERT_TYPES = ("RevertStatement", "Throw")


@dataclass(frozen=True)
class Settings:
    lock_name: re.Pattern
    helper_depth: int = 2

    @classmethod
    def load(cls, path: Path = CONFIG_PATH) -> "Settings":
        cfg = (yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}).get("sbp") or {}
        return cls(re.compile(cfg.get("lock_name_pattern", "reentr|mutex|lock|entered"), re.IGNORECASE),
                   int(cfg.get("helper_depth", 2)))


# ---------------------------------------------------------------------------
# Từ vựng khóa (P-02 mục 2): biến khóa, hằng khóa, CHECK, SET/RESET, INC
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Ref:
    """Một biểu thức có thể là biến khóa. ``state`` = biến trạng thái kiểu bool/số nguyên, không constant/immutable."""
    key: str
    name: str
    state: bool
    decl_src: str | None


@dataclass(frozen=True)
class Check:
    ref: Ref
    passes: Callable[[Any], bool] | None      # thực thi đi tiếp khi biến khóa có giá trị này (None: dạng bộ đếm)
    local: int | None = None                  # dạng bộ đếm: id biến cục bộ x trong require(x == v)


@dataclass(frozen=True)
class Assign:
    ref: Ref
    value: Any


@dataclass(frozen=True)
class Inc:
    ref: Ref


@dataclass(frozen=True)
class Copy:
    ref: Ref
    local: int
    plus_one: bool = False                    # uint x = v + 1 (biến thể dYdX), thay vì uint x = v


@dataclass(frozen=True)
class SetLocal:
    ref: Ref                                  # v = x, với x là biến cục bộ (biến thể dYdX)
    local: int


Event = Check | Assign | Inc | Copy | SetLocal


@dataclass
class Item:
    """Một câu lệnh trong PRE/POST (đã thay hàm trợ giúp), kèm chuỗi hàm trợ giúp nó đến từ."""
    stmt: Node
    event: Event | None
    via: tuple[Node, ...] = ()


@dataclass
class Verdict:
    accepted: bool
    pattern: str | None = None
    reason: str | None = None
    lock_var: str | None = None
    lock_var_src: str | None = None
    helpers: list[Node] = field(default_factory=list)
    lockish: bool = False                     # có dấu hiệu khóa (dùng để quyết định có ghi ứng viên bị từ chối)


def _unwrap(expr: Node | None) -> Node | None:
    while expr is not None and expr.get("nodeType") == "TupleExpression" and len(expr.get("components") or []) == 1:
        expr = expr["components"][0]
    return expr


def _int(text: str) -> int | None:
    text = text.replace("_", "")
    try:
        return int(text, 0)
    except ValueError:
        try:
            return int(text)
        except ValueError:
            return None


class Detector:
    """Nhận diện R1a, R1b trên một ``SolidityAst``."""

    def __init__(self, ast: SolidityAst, settings: Settings | None = None, calls: CallDetector | None = None):
        self.ast = ast
        self.settings = settings or Settings.load()
        self.calls = calls or CallDetector(ast)
        self._verdicts: dict[tuple[int, int], Verdict] = {}
        contracts = [c for c in ast.contracts() if c.get("contractKind") == "contract"]
        derived = {b for c in contracts for b in c.get("linearizedBaseContracts", [])[1:]}
        self._finals = [c for c in contracts if c["id"] not in derived]

    # -- biểu thức ---------------------------------------------------------

    def ref(self, expr: Node | None) -> Ref | None:
        expr = _unwrap(expr)
        if expr is None or self.ast.type_group(expr) not in LOCK_TYPES:
            return None
        nt = expr["nodeType"]
        if nt == "Identifier":
            decl = declaration(self.ast, expr)
            if decl is None or decl["nodeType"] != "VariableDeclaration":
                return None
            state = bool(decl.get("stateVariable")) and not decl.get("constant") \
                and decl.get("mutability", "mutable") == "mutable"
            return Ref(f"id:{decl['id']}", decl["name"], state, decl["src"])
        if nt in ("MemberAccess", "IndexAccess"):
            text = re.sub(r"\s+", "", self.ast.text(expr))
            return Ref(f"text:{text}", text, False, None)
        return None

    def const(self, expr: Node | None) -> Any:
        """Giá trị của hằng khóa (literal, hoặc biến ``constant`` có giá trị literal); ``None`` nếu không phải."""
        expr = _unwrap(expr)
        if expr is None:
            return None
        if expr["nodeType"] == "Identifier":
            decl = declaration(self.ast, expr)
            if decl is None or decl["nodeType"] != "VariableDeclaration":
                return None
            if not (decl.get("constant") or decl.get("mutability") == "constant"):
                return None
            expr = _unwrap(decl.get("value"))
            if expr is None:
                return None
        if expr["nodeType"] != "Literal" or expr.get("subdenomination"):
            return None
        if expr.get("kind") == "bool":
            return expr.get("value") == "true"
        if expr.get("kind") == "number":
            return _int(str(expr.get("value")))
        return None

    def _local_id(self, expr: Node | None) -> int | None:
        expr = _unwrap(expr)
        if expr is None or expr["nodeType"] != "Identifier":
            return None
        decl = declaration(self.ast, expr)
        if decl is None or decl["nodeType"] != "VariableDeclaration" or decl.get("stateVariable"):
            return None
        return decl["id"]

    def cond(self, expr: Node | None) -> Check | None:
        """Điều kiện E chỉ đọc biến khóa: ``!v``, ``v``, ``v == c``, ``v != c``, ``c == v``, ``c != v``; hoặc ``x == v``."""
        expr = _unwrap(expr)
        if expr is None:
            return None
        nt = expr["nodeType"]
        if nt == "UnaryOperation" and expr.get("operator") == "!":
            r = self.ref(expr["subExpression"])
            return Check(r, lambda v: not v) if r and self.ast.type_group(_unwrap(expr["subExpression"])) == "bool" else None
        if nt == "BinaryOperation" and expr.get("operator") in ("==", "!="):
            left, right, op = expr["leftExpression"], expr["rightExpression"], expr["operator"]
            for a, b in ((left, right), (right, left)):
                r, c = self.ref(a), self.const(b)
                if r is not None and c is not None:
                    return Check(r, (lambda v, c=c: v == c) if op == "==" else (lambda v, c=c: v != c))
            if op == "==":
                for a, b in ((left, right), (right, left)):
                    r, x = self.ref(a), self._local_id(b)
                    if r is not None and r.state and x is not None:
                        return Check(r, None, local=x)
            return None
        r = self.ref(expr)
        if r is not None and self.ast.type_group(expr) == "bool":
            return Check(r, lambda v: bool(v))
        return None

    def _builtin_call(self, expr: Node | None, names: tuple[str, ...]) -> Node | None:
        if expr is None or expr.get("nodeType") != "FunctionCall":
            return None
        callee = expr["expression"]
        if callee["nodeType"] == "Identifier" and callee.get("name") in names and declaration(self.ast, callee) is None:
            return expr
        return None

    def _reverts(self, stmt: Node | None) -> bool:
        if stmt is None:
            return False
        if stmt["nodeType"] == "Block":
            inner = stmt.get("statements") or []
            return len(inner) == 1 and self._reverts(inner[0])
        if stmt["nodeType"] in REVERT_TYPES:
            return True
        return stmt["nodeType"] == "ExpressionStatement" and self._builtin_call(stmt["expression"], ("revert",)) is not None

    def event(self, stmt: Node) -> Event | None:
        """CHECK / SET-RESET (gán hằng khóa) / INC / sao chép sang biến cục bộ, hoặc None."""
        nt = stmt["nodeType"]
        if nt == "ExpressionStatement":
            expr = stmt["expression"]
            call = self._builtin_call(expr, ("require", "assert"))
            if call is not None:
                args = call.get("arguments") or []
                return self.cond(args[0]) if args else None
            if expr["nodeType"] == "Assignment":
                r = self.ref(expr["leftHandSide"])
                if r is None:
                    return None
                op, rhs = expr["operator"], _unwrap(expr["rightHandSide"])
                if op == "=":
                    c = self.const(rhs)
                    if c is not None:
                        return Assign(r, c)
                    x = self._local_id(rhs)
                    if x is not None and r.state:
                        return SetLocal(r, x)
                    if rhs is not None and rhs["nodeType"] == "BinaryOperation" and rhs.get("operator") == "+":
                        sides = (rhs["leftExpression"], rhs["rightExpression"])
                        for a, b in (sides, sides[::-1]):
                            ra = self.ref(a)
                            if ra is not None and ra.key == r.key and self.const(b) == 1:
                                return Inc(r)
                    return None
                if op == "+=" and self.const(rhs) == 1:
                    return Inc(r)
                return None
            if expr["nodeType"] == "UnaryOperation" and expr.get("operator") == "++":
                r = self.ref(expr["subExpression"])
                return Inc(r) if r is not None else None
            if expr["nodeType"] == "UnaryOperation" and expr.get("operator") == "delete":
                # `delete v` = gán giá trị mặc định (false hoặc 0) [ĐX, bổ sung ở D-03 sau kiểm tra tay]
                r = self.ref(expr["subExpression"])
                if r is None:
                    return None
                is_bool = (expr["subExpression"].get("typeDescriptions") or {}).get("typeString") == "bool"
                return Assign(r, False if is_bool else 0)
            return None
        if nt == "IfStatement" and not stmt.get("falseBody") and self._reverts(stmt.get("trueBody")):
            c = self.cond(stmt["condition"])
            if c is None or c.passes is None:
                return None
            return Check(c.ref, lambda v, f=c.passes: not f(v))
        if nt == "VariableDeclarationStatement":
            decls = [d for d in stmt.get("declarations") or [] if d]
            if len(decls) == 1 and self.ast.type_group(decls[0]) in ("uint", "int"):
                init = _unwrap(stmt.get("initialValue"))
                r = self.ref(init)
                if r is not None and r.state:
                    return Copy(r, decls[0]["id"])
                if init is not None and init["nodeType"] == "BinaryOperation" and init.get("operator") == "+":
                    sides = (init["leftExpression"], init["rightExpression"])
                    for a, b in (sides, sides[::-1]):
                        r = self.ref(a)
                        if r is not None and r.state and self.const(b) == 1:
                            return Copy(r, decls[0]["id"], plus_one=True)
        return None

    # -- hàm trợ giúp (P-02 mục 3.1, điều kiện 4) ---------------------------

    def _helper(self, stmt: Node, allowed: set[int]) -> Node | None:
        if stmt["nodeType"] != "ExpressionStatement":
            return None
        call = stmt["expression"]
        if call["nodeType"] != "FunctionCall" or call.get("arguments") or call["expression"]["nodeType"] != "Identifier":
            return None
        decl = declaration(self.ast, call["expression"])
        if decl is None or decl["nodeType"] != "FunctionDefinition" or not decl.get("body"):
            return None
        if decl.get("visibility") not in ("private", "internal"):
            return None
        owner = self.ast.enclosing(decl, "ContractDefinition")
        return decl if owner is not None and owner["id"] in allowed else None

    def expand(self, stmts: Iterable[Node], allowed: set[int], depth: int | None = None,
               via: tuple[Node, ...] = ()) -> list[Item]:
        depth = self.settings.helper_depth if depth is None else depth
        out: list[Item] = []
        for s in stmts:
            helper = self._helper(s, allowed) if depth > 0 else None
            if helper is not None:
                out.extend(self.expand(helper["body"].get("statements") or [], allowed, depth - 1, via + (helper,)))
            else:
                out.append(Item(s, self.event(s), via))
        return out

    # -- R1a ---------------------------------------------------------------

    def _has_assembly(self, items: list[Item]) -> bool:
        for it in items:
            for n in self.ast.walk(it.stmt):
                if n["nodeType"] == "InlineAssembly" and re.search(r"(?<![A-Za-z0-9_])[st]store(?![A-Za-z0-9_])", json.dumps(n)):
                    return True                                 # chỉ tính khi assembly ghi storage
                if n["nodeType"] == "MemberAccess" and n.get("memberName") in ("tstore", "tload"):
                    return True
        return False

    def modifier_verdict(self, mod: Node, context: Node) -> Verdict:
        """Kết luận cho modifier ``mod`` khi dùng trong hợp đồng ``context`` (P-02 mục 3.1, 3.2)."""
        key = (mod["id"], context["id"])
        if key not in self._verdicts:
            self._verdicts[key] = self._modifier_verdict(mod, context)
        return self._verdicts[key]

    def _modifier_verdict(self, mod: Node, context: Node) -> Verdict:
        body = mod.get("body")
        top = (body or {}).get("statements") or []
        holes = [i for i, s in enumerate(top) if s["nodeType"] == "PlaceholderStatement"]
        allowed = {c["id"] for c in self.ast.bases(context)}
        owner = self.ast.enclosing(mod, "ContractDefinition")
        if owner is not None:
            allowed |= {c["id"] for c in self.ast.bases(owner)}
        if len(holes) != 1:
            items = self.expand([s for s in top if s["nodeType"] != "PlaceholderStatement"], allowed)
            lockish = any(isinstance(it.event, (Check, Assign)) and it.event.ref.state for it in items)
            return Verdict(False, reason="placeholder_count", lockish=lockish)
        pre = self.expand(top[: holes[0]], allowed)
        post = self.expand(top[holes[0] + 1:], allowed)
        polarity_fail = False
        # Dạng cờ: PRE có CHECK(v) rồi SET(v); POST có RESET(v) với hằng khác.
        for i, ci in enumerate(pre):
            c = ci.event
            if not (isinstance(c, Check) and c.passes is not None and c.ref.state):
                continue
            for sj in pre[i + 1:]:
                s = sj.event
                if not (isinstance(s, Assign) and s.ref.key == c.ref.key):
                    continue
                for rk in post:
                    r = rk.event
                    if isinstance(r, Assign) and r.ref.key == c.ref.key and r.value != s.value:
                        if c.passes(r.value) and not c.passes(s.value):
                            helpers = _unique(ci.via + sj.via + rk.via)
                            return Verdict(True, "flag-via-helpers" if helpers else "flag", lock_var=c.ref.name,
                                           lock_var_src=c.ref.decl_src, helpers=helpers, lockish=True)
                        polarity_fail = True
                break                                   # chỉ xét SET đầu tiên sau CHECK
        # Dạng bộ đếm, biến thể dYdX: PRE có uint x = v + 1 rồi v = x; POST có require(v == x).
        for i, ci in enumerate(pre):
            if not (isinstance(ci.event, Copy) and ci.event.plus_one):
                continue
            v, x = ci.event.ref, ci.event.local
            if any(isinstance(sj.event, SetLocal) and sj.event.ref.key == v.key and sj.event.local == x for sj in pre[i + 1:]):
                for ck in post:
                    e = ck.event
                    if isinstance(e, Check) and e.passes is None and e.ref.key == v.key and e.local == x:
                        return Verdict(True, "counter", lock_var=v.name, lock_var_src=v.decl_src,
                                       helpers=_unique(ci.via + ck.via), lockish=True)
        # Dạng bộ đếm (OpenZeppelin 2.x): PRE có INC(v) rồi x = v; POST có require(x == v).
        for i, ii in enumerate(pre):
            if not (isinstance(ii.event, Inc) and ii.event.ref.state):
                continue
            v = ii.event.ref
            for cj in pre[i + 1:]:
                if isinstance(cj.event, Copy) and not cj.event.plus_one and cj.event.ref.key == v.key:
                    for ck in post:
                        e = ck.event
                        if isinstance(e, Check) and e.passes is None and e.ref.key == v.key and e.local == cj.event.local:
                            helpers = _unique(ii.via + cj.via + ck.via)
                            return Verdict(True, "counter", lock_var=v.name, lock_var_src=v.decl_src,
                                           helpers=helpers, lockish=True)
        return self._modifier_reject(pre, post, polarity_fail)

    def _modifier_reject(self, pre: list[Item], post: list[Item], polarity_fail: bool) -> Verdict:
        def keys(items: list[Item], kind: type, state: bool | None = None) -> dict[str, Ref]:
            return {it.event.ref.key: it.event.ref for it in items
                    if isinstance(it.event, kind) and (state is None or it.event.ref.state == state)}

        if polarity_fail:
            return Verdict(False, reason="check_does_not_block", lockish=True)
        checks, sets = keys(pre, Check, True), keys(pre, Assign, True)
        resets = keys(post, Assign, True)
        if set(checks) & set(sets):
            return Verdict(False, reason="lock_not_released", lockish=True,
                           lock_var=checks[next(iter(set(checks) & set(sets)))].name)
        if set(sets) & set(resets):
            k = next(iter(set(sets) & set(resets)))
            return Verdict(False, reason="no_lock_check", lockish=True, lock_var=sets[k].name)
        other_checks, other_sets = keys(pre, Check, False), keys(pre, Assign, False)
        if set(other_checks) & set(other_sets):
            k = next(iter(set(other_checks) & set(other_sets)))
            return Verdict(False, reason="lock_var_not_state", lockish=True, lock_var=other_sets[k].name)
        if self._has_assembly(pre + post):
            return Verdict(False, reason="assembly_lock", lockish=True)
        return Verdict(False, reason="no_lock_pattern")

    def resolve_modifier(self, inv: Node, fn_contract: Node) -> list[tuple[Node, Node]] | None:
        """[(ModifierDefinition, hợp đồng ngữ cảnh)]. Bản ghi đè ở hợp đồng dẫn xuất cuối cùng thắng (P-02 mục 3.1).

        ``None`` nếu không giải được; ``[]`` nếu là lời gọi hàm dựng của lớp cha."""
        name_node = inv.get("modifierName") or {}
        if name_node.get("referencedDeclaration") is None:
            return None
        decl = declaration(self.ast, inv)
        if decl is None:
            return None
        if decl["nodeType"] != "ModifierDefinition":
            return []
        finals = [c for c in self._finals if fn_contract["id"] in c.get("linearizedBaseContracts", [])] or [fn_contract]
        out: list[tuple[Node, Node]] = []
        for ctx in finals:
            found = self.ast.lookup(ctx, decl["name"], "ModifierDefinition") or decl
            if all(found is not d for d, _ in out):
                out.append((found, ctx))
        return out

    # -- R1b ---------------------------------------------------------------

    def inline_candidates(self, fn: Node) -> list[dict[str, Any]]:
        """Các khóa viết trong thân hàm (P-02 mục 4.1), cả được nhận lẫn bị từ chối nhưng có dấu hiệu khóa."""
        body = fn.get("body") or {}
        top = body.get("statements") or []
        top_ids = {id(s) for s in top}
        top_ev = [self.event(s) for s in top]
        nested: list[tuple[Node, Event]] = []
        for n in self.ast.walk(body):
            if n is body or id(n) in top_ids or n["nodeType"] in ("Block", "UncheckedBlock"):
                continue
            if n["nodeType"] in ("ExpressionStatement", "IfStatement", "VariableDeclarationStatement"):
                e = self.event(n)
                if isinstance(e, (Check, Assign)):
                    nested.append((n, e))
        refs: dict[str, Ref] = {}
        for e in [e for e in top_ev if e] + [e for _, e in nested]:
            if isinstance(e, (Check, Assign)):
                refs.setdefault(e.ref.key, e.ref)
        out = []
        for key, ref in refs.items():
            assigns = [e.value for e in top_ev if isinstance(e, Assign) and e.ref.key == key] + \
                      [e.value for _, e in nested if isinstance(e, Assign) and e.ref.key == key]
            has_check = any(isinstance(e, Check) and e.ref.key == key for e in top_ev) or \
                any(isinstance(e, Check) and e.ref.key == key for _, e in nested)
            pair = len(set(map(repr, assigns))) >= 2
            if not (pair or (has_check and assigns)):
                continue
            res = self._inline_one(top, top_ev, nested, ref)
            if res["accepted"] or pair or self.settings.lock_name.search(ref.name):
                out.append(res)
        return sorted(out, key=lambda r: self.ast.src(r["anchor_src"]).start)

    def _inline_one(self, top: list[Node], top_ev: list[Event | None], nested: list[tuple[Node, Event]],
                    ref: Ref) -> dict[str, Any]:
        key = ref.key
        pos = [i for i, e in enumerate(top_ev) if isinstance(e, (Check, Assign)) and e.ref.key == key]
        anchor = top[pos[0]] if pos else min((n for n, e in nested if e.ref.key == key), key=lambda n: self.ast.src(n).start)
        res: dict[str, Any] = {"type": "R1b", "name": ref.name, "accepted": False, "pattern": None, "reject_reason": None,
                               "lock_var": ref.name, "lock_var_src": ref.decl_src, "removed_src": None,
                               "anchor_src": anchor["src"], "external_call_inside": None}
        checks = [i for i in pos if isinstance(top_ev[i], Check) and top_ev[i].passes is not None]
        assigns = [i for i in pos if isinstance(top_ev[i], Assign)]
        nested_check = any(isinstance(e, Check) and e.ref.key == key for _, e in nested)
        nested_assign = any(isinstance(e, Assign) and e.ref.key == key for _, e in nested)
        reason = None
        for i in checks:
            check = top_ev[i]
            later = [j for j in assigns if j > i]
            if not later:
                continue
            j = later[0]
            set_value = top_ev[j].value
            resets = [k for k in assigns if k > j and top_ev[k].value != set_value]
            if not resets:
                reason = reason or "lock_not_released"
                continue
            k = resets[-1]
            if not (check.passes(top_ev[k].value) and not check.passes(set_value)):
                reason = "check_does_not_block"
                continue
            if not all(s["nodeType"] in TRAILING_OK for s in top[k + 1:]):
                reason = "reset_not_last"
                continue
            if any(self.calls.has_call(s) for s in top[:j]):
                reason = "call_before_lock"
                continue
            if not ref.state:
                reason = "lock_var_not_state"
                continue
            res.update(accepted=True, pattern="flag", reject_reason=None, anchor_src=top[i]["src"],
                       removed_src=[self.full_statement_src(top[x]) for x in (i, j, k)],
                       external_call_inside=any(self.calls.has_call(s) for s in top[j + 1:k]))
            return res
        if not ref.state:
            reason = "lock_var_not_state"
        elif reason is None:
            set_reset = any(top_ev[k].value != top_ev[j].value for j in assigns for k in assigns if k > j)
            if set_reset:
                reason = "nested_lock" if nested_check else "no_lock_check"
            elif checks and assigns:
                reason = "nested_lock" if nested_assign else "lock_not_released"
            elif nested_check or nested_assign:
                reason = "nested_lock"
            else:
                reason = "no_lock_pattern"
        elif reason == "lock_not_released" and nested_assign:
            reason = "nested_lock"
        res["reject_reason"] = reason
        return res

    def full_statement_src(self, stmt: Node) -> str:
        """``src`` của câu lệnh, nới thêm dấu ``;`` theo sau nếu có.

        solc (0.4 → 0.8) không tính ``;`` vào span của ``ExpressionStatement``/``VariableDeclarationStatement``; D-04 xóa
        theo span này nên phải gồm cả ``;`` (P-02 mục 4.2: xóa nguyên câu lệnh)."""
        src = self.ast.src(stmt)
        data = self.ast.source(src.file_index).data
        end = src.start + src.length
        k = end
        while k < len(data) and data[k:k + 1] in (b" ", b"	"):
            k += 1
        if data[k:k + 1] == b";":
            end = k + 1
        return f"{src.start}:{end - src.start}:{src.file_index}"

    # -- hàm ---------------------------------------------------------------

    def in_universe(self, contract: Node, fn: Node) -> bool:
        return contract.get("contractKind") == "contract" and fn.get("kind", "function") in FUNCTION_KINDS \
            and bool(fn.get("body")) and fn.get("implemented", True) is not False

    def function_candidates(self, contract: Node, fn: Node) -> list[dict[str, Any]]:
        """Mọi ứng viên SBP của một hàm (R1a theo thứ tự modifier, rồi R1b theo vị trí)."""
        out: list[dict[str, Any]] = []
        for inv in fn.get("modifiers") or []:
            name_node = inv.get("modifierName") or {}
            name = name_node.get("name") or self.ast.text(name_node)
            resolved = self.resolve_modifier(inv, contract)
            if resolved == []:
                continue                                    # hàm dựng của lớp cha
            base = {"type": "R1a", "name": name, "removed_src": inv["src"]}
            if resolved is None:
                if self.settings.lock_name.search(name):
                    out.append({**base, "accepted": False, "pattern": None, "reject_reason": "unresolved_modifier",
                                "lock_var": None, "lock_var_src": None, "modifier_src": None, "modifier_contract": None,
                                "helpers": []})
                continue
            verdicts = [(mod, ctx, self.modifier_verdict(mod, ctx)) for mod, ctx in resolved]
            mod, ctx, v = next(((m, c, x) for m, c, x in verdicts if not x.accepted), verdicts[0])
            overridden = any(m["id"] != (name_node.get("referencedDeclaration")) for m, _, _ in verdicts)
            if not (v.accepted or v.lockish or self.settings.lock_name.search(name)):
                continue
            owner = self.ast.enclosing(mod, "ContractDefinition")
            out.append({**base, "accepted": v.accepted, "pattern": v.pattern, "reject_reason": v.reason,
                        "lock_var": v.lock_var, "lock_var_src": v.lock_var_src, "modifier_src": mod["src"],
                        "modifier_contract": owner["name"] if owner else None,
                        "helpers": [{"contract": (self.ast.enclosing(h, "ContractDefinition") or {}).get("name"),
                                     "function": h.get("name"), "src": h["src"]} for h in v.helpers],
                        **({"overridden": True} if overridden else {})})
        out.extend(self.inline_candidates(fn))
        return out

    def functions(self, path: str | None = None) -> Iterator[tuple[Node, Node]]:
        """Các (hợp đồng, hàm) được xét trong tệp ``path`` (hoặc mọi tệp)."""
        for contract in self.ast.contracts(path):
            for fn in self.ast.functions(contract):
                if self.in_universe(contract, fn):
                    yield contract, fn


def _unique(nodes: Iterable[Node]) -> list[Node]:
    out: list[Node] = []
    for n in nodes:
        if all(n is not m for m in out):
            out.append(n)
    return out


# ---------------------------------------------------------------------------
# Phân tích một AST → bản ghi sbp-hits-v1
# ---------------------------------------------------------------------------

def analyze(ast: SolidityAst, paths: Iterable[str] | None = None, settings: Settings | None = None,
            extra: dict[str, Any] | None = None) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Bản ghi cho mọi hàm có ứng viên trong các tệp ``paths`` (mặc định mọi tệp), và số đếm cơ bản."""
    det = Detector(ast, settings)
    records: list[dict[str, Any]] = []
    counts: Counter = Counter()
    for path in (list(paths) if paths is not None else list(ast.units)):
        if path not in ast.units:
            continue
        counts["files"] += 1
        for contract in ast.contracts(path):
            counts["contracts"] += 1
            for fn in ast.functions(contract):
                if not det.in_universe(contract, fn):
                    continue
                counts["functions"] += 1
                cands = det.function_candidates(contract, fn)
                if not cands:
                    continue
                for c in cands:
                    c["line"] = ast.span(c["removed_src"] if c["type"] == "R1a" else c["anchor_src"]).start_line
                    if c.get("modifier_src"):
                        c["modifier_line"] = ast.span(c["modifier_src"]).start_line
                        c["modifier_file"] = ast.file_path(c["modifier_src"])
                records.append({"schema_version": SCHEMA_VERSION, **(extra or {}), "file": path,
                                "contract": contract["name"], "contract_abstract": bool(contract.get("abstract")),
                                "function": ast.function_name(fn), "function_src": fn["src"],
                                "function_line": ast.span(fn).start_line, "visibility": fn.get("visibility"),
                                "state_mutability": fn.get("stateMutability"), "sbp": cands})
    return records, dict(counts)


def accepted(record: dict[str, Any]) -> list[dict[str, Any]]:
    return [c for c in record["sbp"] if c["accepted"]]


# ---------------------------------------------------------------------------
# Chạy hàng loạt trên corpus (đầu vào: data/compiled/status.csv của D-02)
# ---------------------------------------------------------------------------

def plan_units(rows: list[dict[str, str]], only: str | None = None) -> list[tuple[str, str, list[dict[str, str]]]]:
    """[(unit_path, solc_version, [dòng status của các tệp giao cho đơn vị này])], sắp theo unit_path."""
    groups: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for r in rows:
        if r["status"] != "ok" or (only and r["source_dataset"] != only):
            continue
        groups[(r["unit_path"], r["solc_version"])].append(r)
    return [(u, v, sorted(files, key=lambda r: r["local_path"])) for (u, v), files in sorted(groups.items())]


def _source_name_to_local(unit_path: str, names: Iterable[str], base: Path = ROOT) -> dict[str, str]:
    """Tên nguồn trong đơn vị biên dịch → ``local_path`` của manifest (import kiểu ``@openzeppelin/…`` tìm theo tên tệp)."""
    root = PurePosixPath(unit_path).parent
    out = {}
    for n in names:
        local = (root / n).as_posix()
        if not (base / local).is_file():
            local = (root / PurePosixPath(n).name).as_posix()
        out[n] = local
    return out


def _run_unit(unit_path: str, version: str, files: list[dict[str, str]], base: str, cache_dir: str) -> dict[str, Any]:
    from sbpvd.solidity.compile import compile_file

    try:
        res = compile_file(Path(base) / unit_path, version, cache_dir=cache_dir)
        if not res.ok:
            return {"unit": unit_path, "error": f"{res.error_kind}: {res.error}"[:300], "records": [], "counts": {}}
        ast = SolidityAst(res.output, res.contents, res.version)
        by_local = {r["local_path"]: r for r in files}
        name_to_local = _source_name_to_local(unit_path, ast.units, Path(base))
        records, counts = [], Counter()
        for name, local in name_to_local.items():
            row = by_local.get(local)
            if row is None:
                continue
            extra = {"source_dataset": row["source_dataset"], "contract_uid": row["contract_uid"],
                     "source_ref": row["source_ref"], "local_path": local, "sha256": row["sha256"],
                     "unit_path": unit_path, "solc_version": version, "compile_key": row["key"]}
            recs, cnt = analyze(ast, [name], extra=extra)
            records.extend(recs)
            counts.update(cnt)
            counts[f"functions:{row['source_dataset']}"] += cnt.get("functions", 0)
            counts[f"files:{row['source_dataset']}"] += cnt.get("files", 0)
        return {"unit": unit_path, "error": None, "records": records, "counts": dict(counts),
                "runs": res.solc_runs}
    except Exception as exc:                                   # một đơn vị lỗi không làm hỏng cả lần chạy
        return {"unit": unit_path, "error": f"{type(exc).__name__}: {exc}"[:300], "records": [], "counts": {}}


def _sort_key(rec: dict[str, Any]) -> tuple:
    return (rec.get("source_dataset", ""), rec.get("source_ref", ""), rec["contract"],
            int(rec["function_src"].split(":")[0]))


def run_batch(only: str | None = None, limit: int | None = None, workers: int | None = None,
              status_path: Path = STATUS_PATH, hits_path: Path = HITS_PATH, run_path: Path = RUN_PATH,
              base: Path = ROOT, cache_dir: Path | None = None, log: Callable[[str], None] = print) -> dict[str, Any]:
    from sbpvd.solidity.compile import CACHE_DIR, read_csv

    cache_dir = cache_dir or CACHE_DIR

    t0 = time.time()
    units = plan_units(read_csv(status_path), only)
    if limit:
        units = units[:limit]
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    log(f"[..] {len(units)} đơn vị biên dịch, {sum(len(f) for _, _, f in units)} tệp; {workers} tiến trình")
    records: list[dict[str, Any]] = []
    counts: Counter = Counter()
    errors: list[dict[str, str]] = []
    solc_runs = 0
    done = 0
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_run_unit, u, v, f, str(base), str(cache_dir)) for u, v, f in units]
        for fut in as_completed(futures):
            out = fut.result()
            done += 1
            records.extend(out["records"])
            counts.update(out["counts"])
            solc_runs += out.get("runs", 0) or 0
            if out["error"]:
                errors.append({"unit": out["unit"], "error": out["error"]})
            if done % 2000 == 0:
                log(f"[..] {done}/{len(units)} đơn vị, {len(records)} hàm có ứng viên")
    records.sort(key=_sort_key)
    hits_path.parent.mkdir(parents=True, exist_ok=True)
    with hits_path.open("w", encoding="utf-8", newline="\n") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
    run = {"units": len(units), "only": only, "limit": limit, "errors": sorted(errors, key=lambda e: e["unit"]),
           "counts": dict(sorted(counts.items())), "records": len(records), "solc_runs": solc_runs,
           "seconds": round(time.time() - t0, 1)}
    run_path.write_text(json.dumps(run, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    log(f"[OK] {len(records)} hàm có ứng viên SBP → {hits_path}; "
        f"{len(errors)} đơn vị lỗi; gọi solc {solc_runs} lần; {run['seconds']} giây")
    return run


def read_hits(path: Path = HITS_PATH) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


# ---------------------------------------------------------------------------
# Báo cáo thống kê
# ---------------------------------------------------------------------------

def _table(header: list[str], rows: list[list[Any]]) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return out


def _pct(a: int, b: int) -> str:
    return f"{100 * a / b:.1f}%" if b else "—"


def render_report(records: list[dict[str, Any]], run: dict[str, Any], settings: Settings | None = None) -> str:
    settings = settings or Settings.load()
    counts = run.get("counts", {})
    datasets = sorted({k.split(":", 1)[1] for k in counts if k.startswith("functions:")})
    lines = ["# Thống kê nhận diện SBP (D-03)", "",
             "Sinh tự động bằng `python -m sbpvd.data.sbp_detect report` từ `data/sbp_hits.jsonl`. Đặc tả: "
             "`docs/specs/sbp-label-spec.md` mục 3, 4. Đơn vị đếm là **hàm trong một tệp** (tệp trùng nội dung ở "
             "nhiều dự án được đếm nhiều lần; lọc trùng là việc của D-06).", ""]
    lines += ["## 1. Tổng quan", ""]
    rows = []
    for ds in datasets + [None]:
        recs = [r for r in records if ds is None or r.get("source_dataset") == ds]
        fns = counts.get(f"functions:{ds}", 0) if ds else counts.get("functions", 0)
        files = counts.get(f"files:{ds}", 0) if ds else counts.get("files", 0)
        a = [r for r in recs if accepted(r)]
        r1a = sum(1 for r in a if any(c["type"] == "R1a" for c in accepted(r)))
        r1b = sum(1 for r in a if any(c["type"] == "R1b" for c in accepted(r)))
        both = sum(1 for r in a if {c["type"] for c in accepted(r)} == {"R1a", "R1b"})
        files_with = len({r["local_path"] for r in a})
        rows.append([ds or "**Tổng**", files, fns, files_with, len(a), _pct(len(a), fns), r1a, r1b, both])
    lines += _table(["Nguồn", "Tệp đã phân tích", "Hàm được xét", "Tệp có SBP", "Hàm có SBP được nhận", "Tỷ lệ",
                     "Có R1a", "Có R1b", "Có cả hai"], rows)
    lines += ["", f"Lỗi khi phân tích: {len(run.get('errors', []))} đơn vị biên dịch.", ""]

    cands = [(r, c) for r in records for c in r["sbp"]]
    lines += ["## 2. Ứng viên được nhận theo dạng", ""]
    pat = Counter((c["type"], c["pattern"]) for _, c in cands if c["accepted"])
    lines += _table(["Loại", "Dạng", "Số lời gọi / khóa"], [[t, p, n] for (t, p), n in sorted(pat.items())])
    names = Counter(c["name"] for _, c in cands if c["accepted"] and c["type"] == "R1a")
    lines += ["", "Tên modifier R1a được nhận nhiều nhất:", ""]
    lines += _table(["Tên", "Số lời gọi"], [[f"`{n}`", k] for n, k in names.most_common(10)])
    locks = Counter(c["lock_var"] for _, c in cands if c["accepted"])
    lines += ["", "Tên biến khóa nhiều nhất (R1a và R1b):", ""]
    lines += _table(["Biến khóa", "Số"], [[f"`{n}`", k] for n, k in locks.most_common(10)])
    inside = Counter(c["external_call_inside"] for _, c in cands if c["accepted"] and c["type"] == "R1b")
    lines += ["", f"R1b được nhận: {inside.get(True, 0)} khóa có lời gọi ra ngoài giữa SET và RESET; "
              f"{inside.get(False, 0)} khóa không có (D-05 sẽ loại với lý do `no_external_call`).", ""]

    lines += ["## 3. Ứng viên bị từ chối theo lý do", "",
              "Chỉ ứng viên có dấu hiệu khóa hoặc có tên giống khóa mới được ghi (mẫu tên: "
              f"`{settings.lock_name.pattern}`, không phân biệt hoa thường). Modifier như `onlyOwner` không được ghi.", ""]
    rej = Counter((c["type"], c["reject_reason"], bool(settings.lock_name.search(c["name"]))) for _, c in cands
                  if not c["accepted"])
    rows = []
    for t, reasons in (("R1a", R1A_REASONS), ("R1b", R1B_REASONS)):
        for reason in reasons:
            n_like, n_other = rej.get((t, reason, True), 0), rej.get((t, reason, False), 0)
            if n_like or n_other:
                rows.append([t, f"`{reason}`", n_like + n_other, n_like])
    lines += _table(["Loại", "Lý do", "Số", "Trong đó tên giống khóa"], rows)
    like = Counter(c["name"] for _, c in cands if not c["accepted"] and settings.lock_name.search(c["name"]))
    lines += ["", "Tên giống khóa nhưng bị từ chối, nhiều nhất:", ""]
    lines += _table(["Tên", "Số", "Lý do chính"],
                    [[f"`{n}`", k, Counter(c["reject_reason"] for _, c in cands if not c["accepted"] and c["name"] == n)
                      .most_common(1)[0][0]] for n, k in like.most_common(15)])
    lines += ["", "## 4. Hàm trợ giúp và ghi đè", ""]
    helpers = Counter(h["function"] for _, c in cands if c["accepted"] for h in c.get("helpers", []))
    lines += [f"- Lời gọi R1a dạng `flag-via-helpers`: {pat.get(('R1a', 'flag-via-helpers'), 0)}; hàm trợ giúp "
              f"(D-05 loại với lý do `sbp_helper`): " + (", ".join(f"`{h}` ({n})" for h, n in helpers.most_common(6)) or "không có") + ".",
              f"- Lời gọi modifier bị ghi đè ở hợp đồng dẫn xuất: {sum(1 for _, c in cands if c.get('overridden'))}.", ""]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Mẫu kiểm tra tay
# ---------------------------------------------------------------------------

def _stratified(items: list[Any], strata: Callable[[Any], str], n: int, rng: random.Random) -> list[Any]:
    """Lấy ``n`` phần tử, chia đều theo tầng (mỗi tầng ít nhất 1 nếu có), phần dư theo tỷ lệ."""
    groups: dict[str, list[Any]] = defaultdict(list)
    for it in items:
        groups[strata(it)].append(it)
    for g in groups.values():
        rng.shuffle(g)
    keys = sorted(groups, key=lambda k: (-len(groups[k]), k))
    take = {k: 0 for k in keys}
    remaining = n
    while remaining > 0 and any(take[k] < len(groups[k]) for k in keys):
        for k in keys:
            if remaining and take[k] < len(groups[k]):
                take[k] += 1
                remaining -= 1
    return [it for k in keys for it in groups[k][: take[k]]]


def audit_sample(records: list[dict[str, Any]], n: int = 30, seed: int = 0,
                 settings: Settings | None = None) -> tuple[list[tuple[dict, dict]], list[tuple[dict, dict]]]:
    """(n hàm được nhận, n hàm có ứng viên tên giống khóa nhưng bị từ chối), lấy mẫu phân tầng, cố định theo seed.

    Mỗi phần tử là (bản ghi, ứng viên). Chỉ lấy một hàm cho mỗi nội dung tệp (sha256) để mẫu không lặp lại cùng một mã.
    """
    settings = settings or Settings.load()
    rng = random.Random(seed)
    seen: set[tuple[str, str, str]] = set()
    acc, rej = [], []
    for r in records:
        for c in r["sbp"]:
            k = (r.get("sha256", r["file"]), r["contract"], c["type"])
            if k in seen:
                continue
            if c["accepted"]:
                acc.append((r, c)); seen.add(k)
            elif settings.lock_name.search(c["name"]) and not accepted(r):
                rej.append((r, c)); seen.add(k)
    pick_a = _stratified(acc, lambda rc: f"{rc[1]['type']}/{rc[1]['pattern']}", n, rng)
    pick_r = _stratified(rej, lambda rc: f"{rc[1]['type']}/{rc[1]['reject_reason']}", n, rng)
    return pick_a, pick_r


def render_audit(sample_a: list[tuple[dict, dict]], sample_r: list[tuple[dict, dict]], seed: int) -> str:
    def row(i: int, r: dict, c: dict) -> list[Any]:
        verdict = c["pattern"] if c["accepted"] else c["reject_reason"]
        return [i, r.get("source_dataset", ""), f"`{r.get('source_ref', r['file'])}`", f"`{r['contract']}.{r['function']}`",
                c["type"], f"`{c['name']}`", f"`{verdict}`", c.get("line", ""), "", ""]

    header = ["#", "Nguồn", "Tệp", "Hàm", "Loại", "Tên", "Kết luận của D-03", "Dòng", "Đúng?", "Ghi chú"]
    lines = ["# Kiểm tra tay kết quả nhận diện SBP (D-03)", "",
             f"Mẫu sinh bằng `python -m sbpvd.data.sbp_detect audit --seed {seed}` từ `data/sbp_hits.jsonl`, phân tầng theo "
             "dạng (hàm được nhận) và theo lý do (hàm bị từ chối), mỗi nội dung tệp lấy tối đa một hàm cho mỗi loại SBP. "
             "Cột \"Đúng?\" và \"Ghi chú\" điền tay sau khi đọc mã nguồn theo đặc tả P-02 mục 3, 4.", "",
             "## 1. Hàm được nhận", ""]
    lines += _table(header, [row(i, r, c) for i, (r, c) in enumerate(sample_a, 1)])
    lines += ["", "## 2. Hàm có tên giống khóa nhưng bị từ chối", ""]
    lines += _table(header, [row(i, r, c) for i, (r, c) in enumerate(sample_r, 1)])
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _print_file(path: str, version: str | None, as_json: bool) -> int:
    from sbpvd.solidity.compile import compile_file

    res = compile_file(path, version)
    if not res.ok:
        print(f"[LỖI] {path}: {res.error_kind}: {res.error}", file=sys.stderr)
        return 1
    ast = SolidityAst(res.output, res.contents, res.version)
    records, counts = analyze(ast, [res.main], extra={"solc_version": res.version})
    if as_json:
        for r in records:
            print(json.dumps(r, ensure_ascii=False, sort_keys=True))
        return 0
    print(f"[OK] {res.main}: solc {res.version}; {counts.get('functions', 0)} hàm được xét, {len(records)} hàm có ứng viên")
    for r in records:
        for c in r["sbp"]:
            mark = "NHẬN" if c["accepted"] else "TỪ CHỐI"
            why = c["pattern"] if c["accepted"] else c["reject_reason"]
            extra = f", khóa {c['lock_var']}" if c.get("lock_var") else ""
            helpers = f", trợ giúp {', '.join(h['function'] for h in c['helpers'])}" if c.get("helpers") else ""
            print(f"  {r['contract']}.{r['function']} (dòng {r['function_line']}): {c['type']} {c['name']} "
                  f"dòng {c['line']} — {mark} ({why}{extra}{helpers})")
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):                 # Windows: tránh lỗi cp1252 khi chuyển hướng ra tệp
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Nhận diện SBP chống reentrancy (R1a, R1b) trên AST — D-03.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_file = sub.add_parser("file", help="phân tích một tệp .sol")
    p_file.add_argument("path")
    p_file.add_argument("--version", help="phiên bản solc (mặc định: tự chọn theo pragma)")
    p_file.add_argument("--json", action="store_true", help="in bản ghi sbp-hits-v1")
    p_batch = sub.add_parser("batch", help="chạy trên mọi tệp biên dịch được (data/compiled/status.csv)")
    p_batch.add_argument("--only", help="chỉ một nguồn (sbp_dataset, smartbugs_wild)")
    p_batch.add_argument("--limit", type=int, help="chỉ N đơn vị đầu (thử nhanh; không ghi báo cáo)")
    p_batch.add_argument("--workers", type=int)
    sub.add_parser("report", help="sinh lại docs/reports/sbp-detect-stats.md")
    p_audit = sub.add_parser("audit", help="lấy mẫu kiểm tra tay vào docs/reports/sbp-detect-audit.md")
    p_audit.add_argument("--seed", type=int, default=0)
    p_audit.add_argument("--n", type=int, default=30)
    p_audit.add_argument("--force", action="store_true", help="ghi đè tệp kiểm tra tay đã có")
    args = ap.parse_args(argv)
    if args.cmd == "file":
        return _print_file(args.path, args.version, args.json)
    if args.cmd == "batch":
        run = run_batch(args.only, args.limit, args.workers)
        if not args.only and not args.limit:
            REPORT_PATH.write_text(render_report(read_hits(), run), encoding="utf-8", newline="\n")
            print(f"[OK] {REPORT_PATH.relative_to(ROOT)}")
        return 0
    if args.cmd == "report":
        run = json.loads(RUN_PATH.read_text(encoding="utf-8"))
        REPORT_PATH.write_text(render_report(read_hits(), run), encoding="utf-8", newline="\n")
        print(f"[OK] {REPORT_PATH.relative_to(ROOT)}")
        return 0
    if args.cmd == "audit":
        if AUDIT_PATH.exists() and not args.force:
            print(f"[LỖI] {AUDIT_PATH.relative_to(ROOT)} đã có (có thể đã điền kết quả kiểm tra tay); "
                  "dùng --force để ghi đè", file=sys.stderr)
            return 1
        a, r = audit_sample(read_hits(), args.n, args.seed)
        AUDIT_PATH.write_text(render_audit(a, r, args.seed), encoding="utf-8", newline="\n")
        print(f"[OK] {AUDIT_PATH.relative_to(ROOT)}: {len(a)} hàm được nhận, {len(r)} hàm bị từ chối")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
