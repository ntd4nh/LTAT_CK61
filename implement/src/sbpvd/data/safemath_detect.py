"""Nhận hàm bảo vệ tràn số (R2) theo hành vi và tìm lời gọi R2 (việc X-04; đặc tả ``overflow-label-spec.md`` mục 3).

Một hàm F là **hàm R2** cho phép ``add``/``sub``/``mul`` khi (mục 3):

1. F là ``internal``/``private`` (trong ``library`` hay hợp đồng);
2. hai tham số đầu cùng một kiểu số nguyên không dấu T, có thể thêm tham số thứ ba kiểu ``string``; trả về đúng một T;
3. thân khớp một mẫu: phép tính ``a OP b`` (vào biến c, tham số trả về có tên, hay trả thẳng) và một CHECK đúng
   dạng (``require``/``assert``/``if (...) revert|throw``) theo bảng của mục 3;
4. không có gì khác: không câu lệnh ngoài mẫu, không gọi hàm nào ngoài ``require``/``assert``/``revert``.

Tên **không** là tiêu chí; ``io.safe_name_pattern`` của ``configs/data.yaml`` chỉ dùng để ghi lại hàm bị từ chối và
nhận ra ``unrecognized_safe_call`` (mục 8).

Ba điểm làm rõ so với chữ của đặc tả [ĐX], ghi ở báo cáo X-04:

- **Hàm bọc chuyển tiếp**: thân chỉ gồm ``return G(a, b, "<chuỗi>")`` với G là hàm R2 cùng phép có tham số thông
  báo (``sub(a, b)`` của OpenZeppelin 2.4–3.x) cũng là R2, vì hành vi giống hệt G;
- ``add``, ``mul`` nhận cả thứ tự ``b OP a`` (giao hoán, cùng giá trị); ``sub`` chỉ nhận ``a - b`` (``operand_order``);
- CHECK dạng ``if (C) revert/throw`` được hiểu là CHECK(¬C), có đổi chiều phép so sánh (``c < a`` ≡ ¬(``c >= a``)).

Lời gọi R2 có ba dạng (mục 2): **gắn** ``a.add(b)``, **tĩnh** ``L.add(a, b)``, **nội bộ** ``add(a, b)``.

Dùng (trong ``implement/``)::

    python -m sbpvd.data.safemath_detect file tests/fixtures/overflow/r2_accept.sol [--version 0.5.17]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Iterator

import yaml

from sbpvd.solidity.ast_loader import SolidityAst

Node = dict[str, Any]
ROOT = Path(__file__).resolve().parents[3]
CONFIG_PATH = ROOT / "configs" / "data.yaml"
OPS = {"+": "add", "-": "sub", "*": "mul"}
SYMBOL = {v: k for k, v in OPS.items()}
REJECT_REASONS = ("signed_type", "not_internal", "signature_mismatch", "no_overflow_check", "operand_order",
                  "extra_statements", "out_of_scope_op")
FORMS = ("bound", "static", "internal")
_UNSIGNED = re.compile(r"^uint[0-9]*$")
_SIGNED = re.compile(r"^int[0-9]*$")
_FLIP = {"<=": ">=", "<": ">"}       # x <= y ≡ y >= x
_NEG = {">=": "<", ">": "<=", "<=": ">", "<": ">=", "==": "!=", "!=": "=="}


@lru_cache(maxsize=4)
def safe_name_pattern(path: Path = CONFIG_PATH) -> re.Pattern:
    cfg = (yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}).get("io") or {}
    return re.compile(cfg.get("safe_name_pattern", r"^(safe_?)?(add|sub|mul|plus|minus|times)$"), re.IGNORECASE)


@dataclass
class Verdict:
    accepted: bool
    op: str | None = None                # add | sub | mul
    check: str | None = None             # dạng kiểm tra đã khớp
    reason: str | None = None            # một trong REJECT_REASONS
    type: str | None = None              # T
    message_param: bool = False          # có tham số thứ ba kiểu string


def _unparen(e: Node | None) -> Node | None:
    while e is not None and e.get("nodeType") == "TupleExpression" and not e.get("isInlineArray") \
            and len(e.get("components") or []) == 1 and e["components"][0] is not None:
        e = e["components"][0]
    return e


def _type(n: Node | None) -> str:
    return ((n or {}).get("typeDescriptions") or {}).get("typeString") or ""


def _builtin_name(call: Node, ast: SolidityAst | None = None) -> str | None:
    """``require``/``assert``/``revert`` nếu ``call`` gọi hàm dựng sẵn đó (không phải hàm cùng tên tự viết)."""
    callee = call.get("expression") or {}
    if callee.get("nodeType") == "Identifier" and callee.get("name") in ("require", "assert", "revert"):
        if ast is None:
            ref = callee.get("referencedDeclaration")
            return callee["name"] if ref is None or ref < 0 else None
        return callee["name"] if ast.is_builtin(callee) else None
    return None


def _is_string(n: Node | None) -> bool:
    return _type(n).startswith(("literal_string", "string"))


class _Body:
    """Phân tích thân một hàm ứng viên R2 (mục 3, điều kiện 3–4)."""

    def __init__(self, a: int, b: int, ret: int | None, ast: SolidityAst | None = None):
        self.ast = ast
        self.a, self.b, self.c = a, b, ret
        self.named = ret is not None
        self.compute: tuple[str, bool] | None = None    # (toán tử, đúng thứ tự a, b)
        self.computed_at = -1                           # chỉ số câu lệnh có phép tính
        self.checks: list[tuple[int, Any]] = []         # (chỉ số câu lệnh, điều kiện đã chuẩn hóa)
        self.zero_guard: str | None = None
        self.returned = False
        self.direct_return = False
        self.extra = False
        self.other_op: str | None = None

    # -- biểu thức ------------------------------------------------------------------------------

    def ref(self, e: Node | None) -> str | None:
        e = _unparen(e)
        if e is None:
            return None
        if e.get("nodeType") == "Identifier":
            r = e.get("referencedDeclaration")
            return {self.a: "a", self.b: "b"}.get(r) or ("c" if self.c is not None and r == self.c else None)
        return None

    def op_of(self, e: Node | None) -> tuple[str, bool] | None:
        """(toán tử, thứ tự a, b) nếu ``e`` là ``a OP b`` hoặc ``b OP a``."""
        e = _unparen(e)
        if e is None or e.get("nodeType") != "BinaryOperation":
            return None
        lr = (self.ref(e.get("leftExpression")), self.ref(e.get("rightExpression")))
        if lr == ("a", "b"):
            return e["operator"], True
        if lr == ("b", "a"):
            return e["operator"], False
        return None

    def set_compute(self, op: tuple[str, bool], at: int) -> None:
        if self.compute is not None:
            self.extra = True
        self.compute, self.computed_at = op, at

    def term(self, e: Node | None, at: int) -> Any:
        e = _unparen(e)
        if e is None:
            return "?"
        t = e.get("nodeType")
        if t == "Assignment" and e.get("operator") == "=":
            lhs = _unparen(e.get("leftHandSide"))
            op = self.op_of(e.get("rightHandSide"))
            if op is not None and lhs is not None and lhs.get("nodeType") == "Identifier" \
                    and self.c is not None and lhs.get("referencedDeclaration") == self.c:
                self.set_compute(op, at)      # c phải là biến cục bộ đã khai báo hoặc tham số trả về có tên
                return "c"
            return "?"
        if t == "Identifier":
            return self.ref(e) or "?"
        if t == "Literal" and e.get("kind") == "number" and e.get("value") in ("0", "0x0"):
            return "0"
        if t == "BinaryOperation" and e.get("operator") == "/":
            return ("/", self.term(e.get("leftExpression"), at), self.term(e.get("rightExpression"), at))
        return "?"

    def cond(self, e: Node | None, at: int, negate: bool = False) -> Any:
        """Điều kiện đã chuẩn hóa: ("cmp", op, x, y) với op ∈ {>=, >, ==, !=}, ("and"|"or", p, q); "?" nếu lạ."""
        e = _unparen(e)
        if e is None:
            return "?"
        t = e.get("nodeType")
        if t == "UnaryOperation" and e.get("operator") == "!":
            return self.cond(e.get("subExpression"), at, not negate)
        if t == "BinaryOperation" and e.get("operator") in ("&&", "||"):
            op = e["operator"]
            if negate:
                op = "||" if op == "&&" else "&&"
            p = self.cond(e.get("leftExpression"), at, negate)
            q = self.cond(e.get("rightExpression"), at, negate)
            return ("and" if op == "&&" else "or", p, q)
        if t == "BinaryOperation" and e.get("operator") in _NEG:
            op = e["operator"]
            x, y = self.term(e.get("leftExpression"), at), self.term(e.get("rightExpression"), at)
            if negate:
                op = _NEG[op]
            if op in _FLIP:
                op, x, y = _FLIP[op], y, x
            if op in ("==", "!=") and repr(x) > repr(y):
                x, y = y, x
            return ("cmp", op, x, y)
        return "?"

    # -- câu lệnh ---------------------------------------------------------------------------------

    def blocking(self, body: Node | None) -> bool:
        """Nhánh ``if`` chỉ gồm revert/throw (CHECK ở P-02 mục 2)."""
        if body is None:
            return False
        if body.get("nodeType") == "Block":
            stmts = body.get("statements") or []
            return len(stmts) == 1 and self.blocking(stmts[0])
        t = body.get("nodeType")
        if t in ("Throw", "RevertStatement"):
            return True
        if t == "ExpressionStatement":
            ex = body.get("expression") or {}
            return ex.get("nodeType") == "FunctionCall" and _builtin_name(ex, self.ast) == "revert"
        return False

    def returns_zero(self, body: Node | None) -> bool:
        if body is not None and body.get("nodeType") == "Block":
            stmts = body.get("statements") or []
            return len(stmts) == 1 and self.returns_zero(stmts[0])
        if body is None or body.get("nodeType") != "Return":
            return False
        e = _unparen(body.get("expression"))
        return e is not None and e.get("nodeType") == "Literal" and e.get("value") in ("0", "0x0")

    def statement(self, s: Node, i: int) -> None:
        t = s.get("nodeType")
        if self.returned:
            self.extra = True
            return
        if t == "VariableDeclarationStatement":
            decls = [d for d in s.get("declarations") or [] if d is not None]
            if len(decls) != 1 or self.c is not None:        # một biến c duy nhất; có tham số trả về tên thì thừa
                self.extra = True
                return
            self.c = decls[0]["id"]
            init = s.get("initialValue")
            if init is not None:
                op = self.op_of(init)
                if op is None:
                    self.other(init)
                    return
                self.set_compute(op, i)
            return
        if t == "ExpressionStatement":
            ex = s.get("expression") or {}
            if ex.get("nodeType") == "Assignment" and ex.get("operator") == "=":
                if self.term(ex, i) != "c":
                    self.other(ex.get("rightHandSide"))
                return
            if ex.get("nodeType") == "FunctionCall" and _builtin_name(ex, self.ast) in ("require", "assert"):
                args = ex.get("arguments") or []
                if not args or len(args) > 2 or (len(args) == 2 and not _is_string(args[1])):
                    self.extra = True
                    return
                self.checks.append((i, self.cond(args[0], i)))
                return
            self.extra = True
            return
        if t == "IfStatement":
            if s.get("falseBody") is None and self.blocking(s.get("trueBody")):
                self.checks.append((i, self.cond(s.get("condition"), i, negate=True)))
                return
            c = self.cond(s.get("condition"), i)
            if s.get("falseBody") is None and self.returns_zero(s.get("trueBody")) and self.compute is None \
                    and isinstance(c, tuple) and c[0] == "cmp" and c[1] == "==" and "0" in (c[2], c[3]):
                other = c[3] if c[2] == "0" else c[2]
                if other in ("a", "b") and self.zero_guard is None:
                    self.zero_guard = other
                    return
            self.extra = True
            return
        if t == "Return":
            e = s.get("expression")
            self.returned = True
            if e is None:
                if not self.named:
                    self.extra = True
                return
            if self.ref(e) == "c":
                return
            op = self.op_of(e)
            if op is not None:
                self.set_compute(op, i)
                self.direct_return = True
                return
            self.other(e)
            return
        self.extra = True

    def other(self, e: Node | None) -> None:
        """Biểu thức lạ: ghi toán tử nếu là phép hai ngôi trên a, b (div, mod, …), không thì là câu lệnh thừa."""
        e = _unparen(e)
        if e is not None and e.get("nodeType") == "BinaryOperation":
            lr = {self.ref(e.get("leftExpression")), self.ref(e.get("rightExpression"))}
            if lr == {"a", "b"}:
                self.other_op = e["operator"]
                return
        self.extra = True


def _check_ok(op: str, b: _Body) -> tuple[str | None, bool]:
    """(dạng kiểm tra đã khớp hoặc None, có CHECK nào khác ngoài mẫu không) theo mục 3, bảng điều kiện 3."""
    found, extra = None, False
    for i, c in b.checks:
        one = _one_check(op, b, i, c)
        if one is None:
            extra = True
        else:
            found = one
    return found, extra


def _one_check(op: str, b: _Body, i: int, c: Any) -> str | None:
    """Một CHECK ở vị trí ``i`` có đúng mẫu của ``op`` không; trả tên mẫu hoặc None."""
    at = b.computed_at
    if op == "add" and i >= at:
        forms = {("cmp", ">=", "c", "a"): "c>=a", ("cmp", ">=", "c", "b"): "c>=b"}
        if c in forms:
            return forms[c]
        if isinstance(c, tuple) and c[0] == "and" and {c[1], c[2]} == set(forms):
            return "c>=a&&c>=b"
        return None
    if op == "sub":
        if c == ("cmp", ">=", "a", "b") and i <= at:
            return "a>=b"
        if c == ("cmp", ">=", "a", "c") and i >= at and not b.direct_return:
            return "c<=a"
        return None
    if op == "mul" and i >= at:
        good = {("cmp", "==", ("/", "c", "a"), "b"): "a", ("cmp", "==", "b", ("/", "c", "a")): "a",
                ("cmp", "==", ("/", "c", "b"), "a"): "b", ("cmp", "==", "a", ("/", "c", "b")): "b"}
        div, guard = None, False
        if c in good:
            div = good[c]
        elif isinstance(c, tuple) and c[0] == "or":
            for z, d in ((c[1], c[2]), (c[2], c[1])):
                if d in good and z == ("cmp", "==", "0", good[d]):
                    div, guard = good[d], True
        if div is None or (b.zero_guard is not None and b.zero_guard != div):
            return None
        return f"c/{div}=={'b' if div == 'a' else 'a'}" + ("+zero" if guard or b.zero_guard else "")
    return None


class R2Detector:
    """Phán quyết R2 cho từng ``FunctionDefinition`` (có cache theo id) và tìm lời gọi R2 trong một thân hàm."""

    def __init__(self, ast: SolidityAst, name_pattern: re.Pattern | None = None):
        self.ast = ast
        self.name_pattern = name_pattern or safe_name_pattern()
        self._cache: dict[int, Verdict] = {}

    def verdict(self, fn: Node) -> Verdict:
        if fn["id"] not in self._cache:
            self._cache[fn["id"]] = Verdict(False, reason="extra_statements")   # chặn đệ quy qua hàm bọc
            self._cache[fn["id"]] = self._verdict(fn)
        return self._cache[fn["id"]]

    def _verdict(self, fn: Node) -> Verdict:
        params = (fn.get("parameters") or {}).get("parameters") or []
        rets = (fn.get("returnParameters") or {}).get("parameters") or []
        types = [_type(p) for p in params]
        if len(params) >= 2 and _SIGNED.match(types[0] or "") and types[0] == types[1]:
            return Verdict(False, reason="signed_type", type=types[0])
        if fn.get("visibility") not in ("internal", "private"):
            return Verdict(False, reason="not_internal")
        if not (2 <= len(params) <= 3) or not _UNSIGNED.match(types[0]) or types[0] != types[1] \
                or (len(params) == 3 and not types[2].startswith("string")) \
                or len(rets) != 1 or _type(rets[0]) != types[0] or not fn.get("body"):
            return Verdict(False, reason="signature_mismatch")
        T, msg = types[0], len(params) == 3
        if fn.get("modifiers"):
            return Verdict(False, reason="extra_statements", type=T)
        stmts = fn["body"].get("statements") or []
        delegate = self._delegate(fn, stmts, params)
        if delegate is not None:
            return delegate
        named = rets[0]["id"] if rets[0].get("name") else None
        b = _Body(params[0]["id"], params[1]["id"], named, self.ast)
        for i, s in enumerate(stmts):
            b.statement(s, i)
        if any(n.get("nodeType") == "InlineAssembly" for n in self.ast.walk(fn["body"])):
            return Verdict(False, reason="extra_statements", type=T)
        if b.compute is None:
            if b.other_op is not None and not b.extra:
                return Verdict(False, reason="out_of_scope_op", type=T)
            return Verdict(False, reason="extra_statements" if b.extra else "no_overflow_check", type=T)
        sym, ordered = b.compute
        if sym not in OPS:
            return Verdict(False, reason="out_of_scope_op", type=T)
        op = OPS[sym]
        if op == "sub" and not ordered:
            return Verdict(False, reason="operand_order", op=op, type=T)
        if b.extra or b.other_op is not None:
            return Verdict(False, reason="extra_statements", op=op, type=T)
        if not (b.returned and (b.direct_return or b.c is not None)) and not (b.named and not b.returned):
            return Verdict(False, reason="extra_statements", op=op, type=T)
        if b.zero_guard is not None and op != "mul":
            return Verdict(False, reason="extra_statements", op=op, type=T)
        if b.direct_return and op != "sub":
            return Verdict(False, reason="no_overflow_check", op=op, type=T)
        check, extra = _check_ok(op, b)
        if check is None:
            return Verdict(False, reason="no_overflow_check", op=op, type=T)
        if extra:
            return Verdict(False, reason="extra_statements", op=op, type=T)
        return Verdict(True, op=op, check=check, type=T, message_param=msg)

    def _delegate(self, fn: Node, stmts: list[Node], params: list[Node]) -> Verdict | None:
        """Hàm bọc chuyển tiếp ``return G(a, b, "<chuỗi>")`` (OpenZeppelin 2.4–3.x) [ĐX]."""
        if len(params) != 2 or len(stmts) != 1 or stmts[0].get("nodeType") != "Return":
            return None
        call = _unparen(stmts[0].get("expression"))
        if call is None or call.get("nodeType") != "FunctionCall" or call.get("kind") != "functionCall":
            return None
        args = call.get("arguments") or []
        if len(args) != 3 or any((_unparen(x) or {}).get("nodeType") != "Identifier" for x in args[:2]) \
                or [(_unparen(x) or {}).get("referencedDeclaration") for x in args[:2]] != [params[0]["id"], params[1]["id"]] \
                or (_unparen(args[2]) or {}).get("nodeType") != "Literal":
            return None
        target = self.ast.called_function(call)
        if target is None or target.get("nodeType") != "FunctionDefinition" or target is fn:
            return None
        v = self.verdict(target)
        if not v.accepted or not v.message_param or v.type != _type(params[0]):
            return None
        return Verdict(True, op=v.op, check=f"delegate:{v.check}", type=v.type, message_param=False)

    # -- lời gọi --------------------------------------------------------------------------------

    def call_info(self, call: Node) -> dict[str, Any] | None:
        """Thông tin một lời gọi tới hàm R2 hoặc tới hàm có tên khớp ``io.safe_name_pattern`` bị từ chối."""
        if call.get("nodeType") != "FunctionCall" or call.get("kind") != "functionCall":
            return None
        decl = self.ast.called_function(call)
        if decl is None or decl.get("nodeType") != "FunctionDefinition":
            return None
        v = self.verdict(decl)
        name = decl.get("name") or ""
        if not v.accepted and (not self.name_pattern.search(name) or v.reason == "signature_mismatch"):
            return None                     # tên giống nhưng chữ ký khác hẳn (ví dụ add(address)): không liên quan
        callee = call["expression"]
        args = call.get("arguments") or []
        if callee.get("nodeType") == "MemberAccess":
            base = callee.get("expression") or {}
            target = self.ast.declaration(base) if base.get("nodeType") in ("Identifier", "MemberAccess") else None
            if (target is not None and target.get("nodeType") == "ContractDefinition") \
                    or _type(base).startswith(("type(library", "type(contract")):
                form, left, rest = "static", (args[0] if args else None), args[1:]
            else:
                form, left, rest = "bound", base, args
        elif callee.get("nodeType") == "Identifier":
            form, left, rest = "internal", (args[0] if args else None), args[1:]
        else:
            return None
        owner = self.ast.enclosing(decl, "ContractDefinition") or {}
        info: dict[str, Any] = {"name": f"{owner.get('name')}.{name}", "accepted": v.accepted, "form": form,
                                "pattern": v.op, "check": v.check, "reject_reason": v.reason,
                                "removed_src": call["src"], "type": v.type, "declaration_src": decl["src"]}
        if v.accepted:
            if left is None or not rest or len(rest) > 2:
                info.update(accepted=False, reject_reason="signature_mismatch")
                return info
            info["left_src"], info["right_src"] = left["src"], rest[0]["src"]
            info["left_type"] = _type(left)
            message = rest[1] if len(rest) == 2 else None
            info["message"] = None if message is None else (
                "literal" if (_unparen(message) or {}).get("nodeType") == "Literal" else "nonliteral")
        return info

    def calls(self, root: Node | None) -> list[tuple[Node, dict[str, Any]]]:
        if root is None:
            return []
        out = []
        for call in self.ast.find_all("FunctionCall", root):
            info = self.call_info(call)
            if info is not None:
                out.append((call, info))
        return out

    def r2_functions(self, path: str | None = None) -> Iterator[tuple[Node, Node, Verdict]]:
        """Mọi (hợp đồng/thư viện, hàm, phán quyết) trong ``path`` có tên khớp mẫu hoặc được nhận là R2."""
        for contract in self.ast.contracts(path):
            for fn in self.ast.functions(contract):
                v = self.verdict(fn)
                if v.accepted or self.name_pattern.search(fn.get("name") or ""):
                    yield contract, fn, v


def describe(ast: SolidityAst, paths: Iterable[str] | None = None) -> dict[str, Any]:
    """Tóm tắt cho lệnh ``file``: hàm R2 (nhận/từ chối) và lời gọi trong các hàm của hợp đồng."""
    det = R2Detector(ast)
    out: dict[str, Any] = {"r2": [], "calls": []}
    for path in (list(paths) if paths is not None else list(ast.units)):
        for contract, fn, v in det.r2_functions(path):
            out["r2"].append({"contract": contract["name"], "function": fn.get("name"), "accepted": v.accepted,
                              "op": v.op, "check": v.check, "reject_reason": v.reason})
        for contract in ast.contracts(path):
            for fn in ast.functions(contract):
                for _, info in det.calls(fn.get("body")):
                    out["calls"].append({"contract": contract["name"], "function": ast.function_name(fn),
                                         "line": ast.span(info["removed_src"]).start_line,
                                         **{k: info.get(k) for k in ("name", "accepted", "form", "pattern",
                                                                     "reject_reason", "message")}})
    return out


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Nhận hàm R2 và lời gọi R2 trên một tệp (X-04).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("file")
    p.add_argument("path")
    p.add_argument("--version")
    args = ap.parse_args(argv)
    from sbpvd.solidity.compile import compile_file

    res = compile_file(Path(args.path).resolve(), args.version)
    if not res.ok:
        print(f"[LỖI] {res.error_kind}: {res.error}", file=sys.stderr)
        return 1
    print(json.dumps(describe(SolidityAst(res.output, res.contents, res.version), [res.main]), ensure_ascii=False,
                     indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
