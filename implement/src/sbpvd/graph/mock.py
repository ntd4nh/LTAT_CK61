"""Bộ sinh đồ thị giả ``graph-v1`` (việc S-02).

Cho C phát triển G-05, M-01…M-04 và I-01 khi chưa có đồ thị thật. Mỗi đồ thị giả là một hàm
ngẫu nhiên nhưng đúng đặc tả P-03 (``docs/specs/code-graph-spec.md``):

- **Câu lệnh:** chương trình được sinh thành cây câu lệnh gồm câu lệnh thường, ``if``/``else``,
  ``while``, ``for`` (có hoặc không điều kiện), ``do-while``, ``try``/``catch``, ``break``,
  ``continue``, ``return``, ``revert``/``throw``, ``assembly``; đôi khi có mã chết sau lệnh kết thúc.
- **Cạnh:** dựng đúng luật mục 3.2 (cùng quy ước với đáp án fixture của P-03).
- **Cây AST con:** dạng ``types``/``values``/``parent`` với token đã chuẩn hóa (mục 4, 5); vài cây
  rất sâu hoặc rất rộng để có nút ``truncated``.
- **Vị trí:** ``src``/``span`` tính trên một "văn bản ảo" chỉ có ký tự ASCII nên luôn khớp nhau.
- **Nhãn lệch lớp như dữ liệu thật:** khoảng ``stripped_rate`` số đồ thị giả lập hàm đã gỡ SBP
  (nhãn 1 ở mọi câu lệnh có lời gọi ra ngoài, luật L1); phần còn lại giả lập hàm neutral (mọi nhãn 0,
  vẫn có thể có lời gọi ra ngoài).

Chạy trong ``implement/``::

    python -m sbpvd.graph.mock                       # 200 đồ thị, seed 0 → data/mock/graphs.jsonl
    python -m sbpvd.graph.mock --count 1000 --seed 7 --out data/mock/big.jsonl

Cùng ``count``, ``seed`` và ``stripped_rate`` cho ra cùng tệp, đúng từng byte.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

import yaml

from sbpvd.graph.tree import TreeNode as N
from sbpvd.graph.tree import truncate
from sbpvd.graph.validate import CONFIG_PATH, ROOT, load_limits, validate_records

# Tỷ lệ các loại lời gọi ra ngoài [ĐX], chỉ để mock có đủ mọi loại.
CALL_KIND_WEIGHTS = {
    "external-call": 35, "low-level-call-value": 20, "transfer": 15, "wrapper": 12,
    "send": 8, "low-level-call": 6, "delegatecall": 4,
}
SIMPLE_WEIGHTS = {
    "assign_state": 14, "assign_local": 6, "decl": 10, "require": 8, "emit": 5, "push": 2, "pop": 1,
    "delete": 2, "incdec": 4, "internal_call": 5, "asm": 0.6, "huge": 0.2,
}
FUNCTION_NAMES = ["withdraw", "deposit", "claim", "execute", "pay", "release", "redeem", "settle", "swap", "fallback"]
VERSIONS = (("0.8.34", 0.75), ("0.4.26", 0.25))
TERMINATOR_KINDS = {"Return", "RevertStatement", "Throw", "Break", "Continue"}


@dataclass
class Stmt:
    """Một nút câu lệnh của chương trình giả, kèm các khối con nếu là câu lệnh điều khiển."""

    kind: str
    tree: N
    call_kind: str | None = None
    writes_state: bool = False
    revert_call: bool = False
    lines: int = 1
    body: list["Stmt"] = field(default_factory=list)
    orelse: list["Stmt"] = field(default_factory=list)
    catches: list[list["Stmt"]] = field(default_factory=list)
    has_condition: bool = True
    nid: int = -1
    src: str = ""
    span: dict[str, int] = field(default_factory=dict)

    @property
    def terminates(self) -> bool:
        return self.kind in TERMINATOR_KINDS or self.revert_call

    def always_jumps(self) -> bool:
        """Câu lệnh luôn chuyển điều khiển đi nơi khác (câu lệnh sau nó trong cùng khối là mã chết)."""
        if self.terminates:
            return True
        if self.kind == "IfStatement":
            return bool(self.orelse) and _block_jumps(self.body) and _block_jumps(self.orelse)
        if self.kind == "TryStatement":
            return _block_jumps(self.body) and all(_block_jumps(c) for c in self.catches)
        return False


def _block_jumps(stmts: list[Stmt]) -> bool:
    return any(s.always_jumps() for s in stmts)


def _pick(rng: random.Random, weights: dict[str, float]) -> str:
    keys = list(weights)
    return rng.choices(keys, weights=[weights[k] for k in keys])[0]


# ---------------------------------------------------------------------------
# Sinh chương trình
# ---------------------------------------------------------------------------

class _Program:
    def __init__(self, rng: random.Random, v08: bool, stripped: bool):
        self.rng = rng
        self.v08 = v08
        self.call_rate = 0.25 if stripped else 0.08
        r = rng.random()
        self.budget = rng.randint(3, 15) if r < 0.70 else rng.randint(16, 50) if r < 0.95 else rng.randint(51, 160)

    # -- biểu thức --------------------------------------------------------
    def ident(self, *roles: str) -> N:
        return N("Identifier", self.rng.choice(roles))

    def leaf(self) -> N:
        r = self.rng.random()
        if r < 0.45:
            return self.ident("STATE_VAR", "PARAM", "PARAM", "LOCAL_VAR", "LOCAL_VAR", "CONST")
        if r < 0.70:
            return N("Literal", self.rng.choice(["0", "1", "NUM", "NUM", "true", "false", "STR"]))
        if r < 0.85:
            return N("MemberAccess", self.rng.choice(["sender", "value"]), [N("Identifier", "msg")])
        if r < 0.92:
            return N("MemberAccess", "timestamp", [N("Identifier", "block")])
        return N("MemberAccess", "FIELD", [self.ident("LOCAL_VAR", "PARAM")])

    def expr(self, depth: int = 0) -> N:
        rng = self.rng
        if depth >= 3 or rng.random() < 0.45:
            return self.leaf()
        d = depth + 1
        r = rng.random()
        if r < 0.40:
            op = rng.choice(["+", "-", "*", "/", "%", "<", ">", "<=", ">=", "==", "!=", "&&", "||"])
            return N("BinaryOperation", op, [self.expr(d), self.expr(d)])
        if r < 0.60:
            return N("IndexAccess", "", [self.ident("STATE_VAR"), self.expr(d)])
        if r < 0.70:
            return N("UnaryOperation", rng.choice(["!", "-"]), [self.expr(d)])
        if r < 0.82:
            return N("FunctionCall", "functionCall", [self.ident("FUNC")] + [self.expr(d) for _ in range(rng.randint(0, 2))])
        if r < 0.88:
            etype = N("ElementaryTypeNameExpression", rng.choice(["address", "uint", "bytes"]))
            return N("FunctionCall", "typeConversion", [etype, self.expr(d)])
        if r < 0.94:
            return N("Conditional", "", [self.expr(d), self.expr(d), self.expr(d)])
        return N("TupleExpression", "", [self.expr(d)])

    def condition(self) -> N:
        r = self.rng.random()
        if r < 0.7:
            op = self.rng.choice(["<", ">", "<=", ">=", "==", "!="])
            return N("BinaryOperation", op, [self.expr(1), self.expr(1)])
        if r < 0.85:
            return N("UnaryOperation", "!", [self.expr(1)])
        return self.expr(0)

    # -- lời gọi ra ngoài (P-02 mục 6.1) -----------------------------------
    def receiver(self) -> N:
        return self.ident("PARAM", "STATE_VAR", "LOCAL_VAR")

    def payable(self) -> N:
        r = self.rng.random()
        if r < 0.4:
            return N("MemberAccess", "sender", [N("Identifier", "msg")])
        if r < 0.7 and self.v08:
            return N("FunctionCall", "typeConversion", [N("ElementaryTypeNameExpression", "address_payable"), self.receiver()])
        return self.ident("PARAM", "STATE_VAR")

    def call(self, kind: str) -> N:
        rng = self.rng

        def fc(*kids: N) -> N:
            return N("FunctionCall", "functionCall", list(kids))

        def args(lo: int, hi: int) -> list[N]:
            return [self.expr(1) for _ in range(rng.randint(lo, hi))]

        if kind == "external-call":
            member = rng.choice(["transfer", "transferFrom", "approve", "FUNC", "FUNC", "FUNC"])
            return fc(N("MemberAccess", member, [self.receiver()]), *args(0, 3))
        if kind == "low-level-call":
            return fc(N("MemberAccess", "call", [self.receiver()]), self.ident("PARAM", "LOCAL_VAR"))
        if kind == "low-level-call-value":
            names = rng.choice(["value", "value", "gas,value"])
            options = N("FunctionCallOptions", names, [N("MemberAccess", "call", [self.payable()])] + [self.expr(1) for _ in names.split(",")])
            # Đặc tả mục 4: ở 0.4.x, .call.value(v)() không có đối số "" sau tùy chọn.
            return fc(options, *([N("Literal", "EMPTY_STR")] if self.v08 else []))
        if kind == "delegatecall":
            return fc(N("MemberAccess", "delegatecall", [self.receiver()]), self.ident("PARAM", "LOCAL_VAR"))
        if kind in ("send", "transfer"):
            return fc(N("MemberAccess", kind, [self.payable()]), self.expr(1))
        member = rng.choice(["sendValue", "safeTransfer", "safeTransferFrom", "functionCallWithValue"])
        return fc(N("MemberAccess", member, [self.receiver()]), *args(1, 3))

    # -- câu lệnh ---------------------------------------------------------
    def _lines(self) -> int:
        return self.rng.randint(2, 4) if self.rng.random() < 0.08 else 1

    def call_stmt(self) -> Stmt:
        kind = _pick(self.rng, CALL_KIND_WEIGHTS)
        c = self.call(kind)
        r = self.rng.random()
        if r < 0.5:
            return Stmt("ExpressionStatement", N("ExpressionStatement", "", [c]), call_kind=kind, lines=self._lines())
        if r < 0.75:
            decl = N("VariableDeclaration", self.rng.choice(["bool", "uint"]))
            return Stmt("VariableDeclarationStatement", N("VariableDeclarationStatement", "", [decl, c]), call_kind=kind,
                        lines=self._lines())
        req = N("FunctionCall", "functionCall", [N("Identifier", "require"), c, N("Literal", "STR")])
        return Stmt("ExpressionStatement", N("ExpressionStatement", "", [req]), call_kind=kind, lines=self._lines())

    def state_target(self) -> N:
        r = self.rng.random()
        if r < 0.5:
            return self.ident("STATE_VAR")
        if r < 0.8:
            return N("IndexAccess", "", [self.ident("STATE_VAR"), self.expr(1)])
        return N("MemberAccess", "FIELD", [N("IndexAccess", "", [self.ident("STATE_VAR"), self.expr(1)])])

    def simple(self) -> Stmt:
        self.budget -= 1
        rng = self.rng
        if rng.random() < self.call_rate:
            return self.call_stmt()
        kind = _pick(rng, SIMPLE_WEIGHTS)

        def es(expr: N, writes: bool = False) -> Stmt:
            return Stmt("ExpressionStatement", N("ExpressionStatement", "", [expr]), writes_state=writes, lines=self._lines())

        if kind == "assign_state":
            return es(N("Assignment", rng.choice(["=", "+=", "-="]), [self.state_target(), self.expr()]), True)
        if kind == "assign_local":
            return es(N("Assignment", rng.choice(["=", "+="]), [self.ident("LOCAL_VAR"), self.expr()]))
        if kind == "decl":
            decl = N("VariableDeclaration", rng.choice(["uint", "uint", "address", "bool", "bytes", "struct", "array", "string"]))
            kids = [decl] + ([self.expr()] if rng.random() < 0.9 else [])
            return Stmt("VariableDeclarationStatement", N("VariableDeclarationStatement", "", kids), lines=self._lines())
        if kind == "require":
            msg = [N("Literal", "STR")] if rng.random() < 0.6 else []
            return es(N("FunctionCall", "functionCall", [N("Identifier", "require"), self.condition()] + msg))
        if kind == "emit":
            call = N("FunctionCall", "functionCall", [N("Identifier", "EVENT")] + [self.expr(1) for _ in range(rng.randint(0, 3))])
            return Stmt("EmitStatement", N("EmitStatement", "", [call]), lines=self._lines())
        if kind == "push":
            return es(N("FunctionCall", "functionCall", [N("MemberAccess", "push", [self.ident("STATE_VAR")]), self.expr(1)]), True)
        if kind == "pop":
            return es(N("FunctionCall", "functionCall", [N("MemberAccess", "pop", [self.ident("STATE_VAR")])]), True)
        if kind == "delete":
            return es(N("UnaryOperation", "delete", [self.state_target()]), True)
        if kind == "incdec":
            target = self.ident("STATE_VAR", "LOCAL_VAR")
            return es(N("UnaryOperation", rng.choice(["++", "--"]), [target]), target.value == "STATE_VAR")
        if kind == "internal_call":
            return es(N("FunctionCall", "functionCall", [self.ident("FUNC")] + [self.expr(1) for _ in range(rng.randint(0, 3))]))
        if kind == "asm":
            return Stmt("InlineAssembly", N("InlineAssembly", "ASM"), lines=rng.randint(2, 5))
        # "huge": cây vượt giới hạn để có nút truncated (rất sâu hoặc rất rộng).
        if rng.random() < 0.5:
            chain = self.leaf()
            for _ in range(rng.randint(33, 45)):
                chain = N("BinaryOperation", "+", [chain, self.leaf()])
            return es(N("Assignment", "+=", [self.ident("STATE_VAR"), chain]), True)
        wide = [N("BinaryOperation", "+", [self.leaf(), self.leaf()]) for _ in range(rng.randint(90, 140))]
        return es(N("FunctionCall", "functionCall", [self.ident("FUNC")] + wide))

    def terminator(self, in_loop: bool) -> Stmt:
        self.budget -= 1
        rng = self.rng
        weights = {"return": 4, "revert": 2} | ({"break": 3, "continue": 3} if in_loop else {})
        kind = _pick(rng, weights)
        if kind == "return":
            return Stmt("Return", N("Return", "", [self.expr(1)] if rng.random() < 0.6 else []))
        if kind == "break":
            return Stmt("Break", N("Break"))
        if kind == "continue":
            return Stmt("Continue", N("Continue"))
        if rng.random() < 0.5:
            if self.v08:
                err = N("FunctionCall", "functionCall", [N("Identifier", "ERROR")] + [self.expr(1) for _ in range(rng.randint(0, 2))])
                return Stmt("RevertStatement", N("RevertStatement", "", [err]))
            return Stmt("Throw", N("Throw"))
        call = N("FunctionCall", "functionCall", [N("Identifier", "revert")] + ([N("Literal", "STR")] if rng.random() < 0.7 else []))
        return Stmt("ExpressionStatement", N("ExpressionStatement", "", [call]), revert_call=True)

    def compound(self, depth: int, in_loop: bool) -> Stmt:
        self.budget -= 1
        rng = self.rng
        kind = _pick(rng, {"if": 10, "while": 3, "for": 4, "do": 1.5} | ({"try": 2} if self.v08 else {}))
        inner = depth + 1
        if kind == "if":
            call_kind = None
            cond = self.condition()
            if rng.random() < self.call_rate * 0.6:
                call_kind = rng.choice(["external-call", "send", "wrapper"])
                cond = N("UnaryOperation", "!", [self.call(call_kind)])
            s = Stmt("IfStatement", N("IfStatement", "", [cond]), call_kind=call_kind)
            s.body = self.block(inner, in_loop) if rng.random() > 0.04 else []
            if rng.random() < 0.35:
                s.orelse = self.block(inner, in_loop)
            return s
        if kind == "while":
            s = Stmt("WhileStatement", N("WhileStatement", "", [self.condition()]))
            s.body = self.block(inner, True) if rng.random() > 0.03 else []
            return s
        if kind == "do":
            s = Stmt("DoWhileStatement", N("DoWhileStatement", "", [self.condition()]))
            s.body = self.block(inner, True)
            return s
        if kind == "try":
            s = Stmt("TryStatement", N("TryStatement", "", [self.call("external-call")]), call_kind="external-call")
            s.body = self.block(inner, in_loop)
            s.catches = [self.block(inner, in_loop) for _ in range(rng.randint(1, 2))]
            return s
        # for: mỗi phần của đầu vòng lặp có thể vắng mặt
        parts = []
        if rng.random() < 0.8:
            parts.append(N("VariableDeclarationStatement", "", [N("VariableDeclaration", "uint"), N("Literal", "0")]))
        has_condition = rng.random() < 0.85
        if has_condition:
            parts.append(N("BinaryOperation", "<", [self.ident("LOCAL_VAR"), self.expr(1)]))
        if rng.random() < 0.85:
            parts.append(N("ExpressionStatement", "", [N("UnaryOperation", "++", [self.ident("LOCAL_VAR")])]))
        s = Stmt("ForStatement", N("ForStatement", "", parts), has_condition=has_condition)
        s.body = self.block(inner, True)
        if not has_condition:
            # for không điều kiện: thêm "if (...) break;" ở đầu thân để EXIT đến được.
            self.budget -= 2
            guard = Stmt("IfStatement", N("IfStatement", "", [self.condition()]))
            guard.body = [Stmt("Break", N("Break"))]
            s.body.insert(0, guard)
        return s

    def statement(self, depth: int, in_loop: bool) -> Stmt:
        r = self.rng.random()
        compound_p = 0.28 if depth < 3 and self.budget > 2 else 0.0
        terminator_p = 0.10 if depth > 0 else (0.35 if self.budget <= 1 else 0.03)
        if r < compound_p:
            return self.compound(depth, in_loop)
        if r < compound_p + terminator_p:
            return self.terminator(in_loop)
        return self.simple()

    def block(self, depth: int, in_loop: bool) -> list[Stmt]:
        top = depth == 0
        target = 10**9 if top else self.rng.randint(1, 5)
        out: list[Stmt] = []
        while len(out) < target and (self.budget > 0 or not out):
            s = self.statement(depth, in_loop)
            out.append(s)
            if s.always_jumps():
                if self.rng.random() < 0.06:
                    out.append(self.simple())  # mã chết sau lệnh kết thúc
                break
        return out


# ---------------------------------------------------------------------------
# Vị trí trên văn bản ảo (chỉ ASCII: cột = byte)
# ---------------------------------------------------------------------------

class _Layout:
    def __init__(self, rng: random.Random):
        self.rng = rng
        self.line = rng.randint(3, 300)
        self.col = 1
        self.offset = rng.randint(50, 20000)
        self.order: list[Stmt] = []

    def newline(self) -> None:
        self.offset += 1
        self.line += 1
        self.col = 1

    def skip(self, n: int) -> None:
        self.offset += n
        self.col += n

    def mark(self) -> tuple[int, int, int]:
        return self.offset, self.line, self.col

    def take(self, start: tuple[int, int, int]) -> tuple[str, dict[str, int]]:
        off, line, col = start
        span = {"start_line": line, "start_col": col, "end_line": self.line, "end_col": self.col - 1}
        return f"{off}:{self.offset - off}:0", span

    def text(self, lo: int, hi: int) -> tuple[str, dict[str, int]]:
        m = self.mark()
        self.skip(self.rng.randint(lo, hi))
        return self.take(m)

    def number(self, s: Stmt, src_span: tuple[str, dict[str, int]]) -> None:
        s.src, s.span = src_span
        self.order.append(s)
        s.nid = len(self.order)

    def close(self, indent: int) -> None:
        self.newline()
        self.skip(indent + 1)  # "}"

    def block(self, stmts: list[Stmt], indent: int) -> None:
        for s in stmts:
            self.stmt(s, indent)

    def stmt(self, s: Stmt, indent: int) -> None:
        rng = self.rng
        self.newline()
        self.skip(indent)
        if s.kind == "IfStatement":
            self.skip(4)  # "if ("
            self.number(s, self.text(3, 40))
            self.skip(3)  # ") {"
            self.block(s.body, indent + 4)
            self.close(indent)
            if s.orelse:
                self.skip(7)  # " else {"
                self.block(s.orelse, indent + 4)
                self.close(indent)
        elif s.kind == "WhileStatement":
            self.skip(7)  # "while ("
            self.number(s, self.text(3, 40))
            self.skip(3)
            self.block(s.body, indent + 4)
            self.close(indent)
        elif s.kind == "ForStatement":
            keyword = self.mark()
            self.skip(5)  # "for ("
            part_types = [t.type for t in s.tree.children]
            spans = {}
            for name, present in (("init", "VariableDeclarationStatement" in part_types), ("cond", s.has_condition),
                                  ("update", part_types[-1:] == ["ExpressionStatement"])):
                if present:
                    spans[name] = self.text(5, 20)
                self.skip(2 if name != "update" else 0)  # "; "
            off, line, col = keyword
            fallback = (f"{off}:3:0", {"start_line": line, "start_col": col, "end_line": line, "end_col": col + 2})
            self.number(s, spans.get("cond") or spans.get("init") or spans.get("update") or fallback)
            self.skip(3)  # ") {"
            self.block(s.body, indent + 4)
            self.close(indent)
        elif s.kind == "DoWhileStatement":
            self.skip(4)  # "do {"
            self.block(s.body, indent + 4)
            self.newline()
            self.skip(indent + 9)  # "} while ("
            self.number(s, self.text(3, 30))
            self.skip(2)  # ");"
        elif s.kind == "TryStatement":
            self.skip(4)  # "try "
            self.number(s, self.text(10, 40))
            self.skip(rng.randint(3, 25))  # " returns (...) {"
            self.block(s.body, indent + 4)
            for clause in s.catches:
                self.newline()
                self.skip(indent + rng.randint(9, 30))  # "} catch ... {"
                self.block(clause, indent + 4)
            self.close(indent)
        else:
            m = self.mark()
            self.skip(rng.randint(5, 50))
            for _ in range(s.lines - 1):
                self.newline()
                self.skip(indent + 4 + rng.randint(3, 40))
            self.number(s, self.take(m))
            self.skip(1)  # ";"


# ---------------------------------------------------------------------------
# CFG theo đặc tả mục 3.2
# ---------------------------------------------------------------------------

def _entry(s: Stmt) -> int:
    """Nút đầu tiên được chạy khi vào câu lệnh: do-while vào thẳng thân."""
    if s.kind == "DoWhileStatement" and s.body:
        return _entry(s.body[0])
    return s.nid


def _first(stmts: list[Stmt], default: int) -> int:
    return _entry(stmts[0]) if stmts else default


class _Cfg:
    def __init__(self, exit_id: int):
        self.exit_id = exit_id
        self.edges: set[tuple[int, int, str]] = set()

    def add(self, s: int, d: int, kind: str) -> None:
        self.edges.add((s, d, kind))

    def block(self, stmts: list[Stmt], follow: tuple[int, str], loop: tuple[int, int] | None) -> None:
        """``follow`` = (nút kế, loại cạnh của câu lệnh thường); ``loop`` = (đích continue, đích break)."""
        for i, s in enumerate(stmts):
            nxt = (_entry(stmts[i + 1]), "seq") if i + 1 < len(stmts) else follow
            self.stmt(s, nxt, loop)

    def stmt(self, s: Stmt, nxt: tuple[int, str], loop: tuple[int, int] | None) -> None:
        k, n = s.kind, s.nid
        if k == "IfStatement":
            self.add(n, _first(s.body, nxt[0]), "true")
            self.add(n, _first(s.orelse, nxt[0]), "false")
            self.block(s.body, nxt, loop)
            self.block(s.orelse, nxt, loop)
        elif k in ("WhileStatement", "ForStatement"):
            self.add(n, _first(s.body, n), "true")
            if s.has_condition:
                self.add(n, nxt[0], "false")
            self.block(s.body, (n, "loop_back"), (n, nxt[0]))
        elif k == "DoWhileStatement":
            self.add(n, _first(s.body, n), "loop_back")
            self.add(n, nxt[0], "false")
            self.block(s.body, (n, "seq"), (n, nxt[0]))
        elif k == "TryStatement":
            self.add(n, _first(s.body, nxt[0]), "true")
            self.block(s.body, nxt, loop)
            for clause in s.catches:
                self.add(n, _first(clause, nxt[0]), "false")
                self.block(clause, nxt, loop)
        elif k == "Return":
            self.add(n, self.exit_id, "return")
        elif k in ("RevertStatement", "Throw") or s.revert_call:
            self.add(n, self.exit_id, "revert")
        elif k == "Break":
            assert loop is not None
            self.add(n, loop[1], "break")
        elif k == "Continue":
            assert loop is not None
            self.add(n, loop[0], "continue")
        else:
            self.add(n, nxt[0], nxt[1])


def _reachable(edges: Iterable[tuple[int, int, str]]) -> set[int]:
    out: dict[int, list[int]] = {}
    for s, d, _ in edges:
        out.setdefault(s, []).append(d)
    seen, stack = {0}, [0]
    while stack:
        for d in out.get(stack.pop(), []):
            if d not in seen:
                seen.add(d)
                stack.append(d)
    return seen


# ---------------------------------------------------------------------------
# Ghép thành đồ thị graph-v1
# ---------------------------------------------------------------------------

def _virtual(node_id: int, kind: str) -> dict[str, Any]:
    return {"id": node_id, "kind": kind, "virtual": True, "src": None, "span": None, "label": -1,
            "call_kind": None, "writes_state": False, "unreachable": False, "truncated": False,
            "ast": {"types": [kind], "values": [kind], "parent": [-1]}}


def _try_graph(rng: random.Random, index: int, stripped: bool, limits: dict[str, int]) -> dict[str, Any] | None:
    r = rng.random()
    version = VERSIONS[0][0] if r < VERSIONS[0][1] else VERSIONS[1][0]
    program = _Program(rng, version.startswith("0.8"), stripped)
    body = program.block(0, False)

    layout = _Layout(rng)
    layout.newline()
    layout.skip(4)
    fn_start = layout.mark()
    layout.skip(rng.randint(25, 70))  # "function f(...) public {"
    layout.block(body, 8)
    layout.close(4)
    function_src = f"{fn_start[0]}:{layout.offset - fn_start[0]}:0"

    stmts = layout.order
    exit_id = len(stmts) + 1
    if len(stmts) > limits["max_statements"]:
        return None
    cfg = _Cfg(exit_id)
    cfg.add(0, _first(body, exit_id), "seq")
    cfg.block(body, (exit_id, "seq"), None)
    reached = _reachable(cfg.edges)
    if exit_id not in reached:
        return None  # ví dụ vòng lặp không thoát được: sinh lại
    if stripped and not any(s.call_kind for s in stmts):
        return None  # hàm đã gỡ SBP phải có ≥1 câu lệnh gọi ra ngoài

    nodes = [_virtual(0, "ENTRY")]
    for s in stmts:
        ast, cut = truncate(s.tree, limits["max_tree_nodes"], limits["max_tree_depth"])
        nodes.append({
            "id": s.nid, "kind": s.kind, "virtual": False, "src": s.src, "span": s.span,
            "label": int(stripped and s.call_kind is not None), "call_kind": s.call_kind,
            "writes_state": s.writes_state, "unreachable": s.nid not in reached, "truncated": cut, "ast": ast,
        })
    nodes.append(_virtual(exit_id, "EXIT"))

    uid = f"mock-{index:04d}"
    contract = f"Mock{index:04d}"
    function = rng.choice(FUNCTION_NAMES)
    tag = rng.choice(["strip-R1a", "strip-R1b"]) if stripped else "orig"
    sample_id = f"{uid}__{contract}__{function}__{tag}"
    return {
        "schema_version": "graph-v1", "graph_id": sample_id, "sample_id": sample_id,
        "file_path": f"mock/{uid}.sol", "solc_version": version, "contract": contract, "function": function,
        "function_src": function_src, "nodes": nodes, "edges": [list(e) for e in sorted(cfg.edges)],
        "unsupported": ["InlineAssembly"] if any(s.kind == "InlineAssembly" for s in stmts) else [],
    }


def generate(count: int = 200, seed: int = 0, stripped_rate: float = 0.3,
             limits: dict[str, int] | None = None) -> list[dict[str, Any]]:
    """Sinh ``count`` đồ thị giả graph-v1. Tất định theo ``seed``."""
    limits = limits or load_limits()
    graphs = []
    for index in range(count):
        rng = random.Random(seed * 1_000_003 + index)
        stripped = rng.random() < stripped_rate
        for _ in range(100):
            graph = _try_graph(rng, index, stripped, limits)
            if graph is not None:
                graphs.append(graph)
                break
        else:  # pragma: no cover - không xảy ra với tham số mặc định
            raise RuntimeError(f"không sinh được đồ thị số {index}")
    return graphs


def dumps(graph: dict[str, Any]) -> str:
    """Một dòng JSONL."""
    return json.dumps(graph, ensure_ascii=False, separators=(",", ":"))


def write_jsonl(graphs: Iterable[dict[str, Any]], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for g in graphs:
            f.write(dumps(g) + "\n")
    return path


def summarize(graphs: list[dict[str, Any]]) -> dict[str, Any]:
    """Thống kê nhanh: số nút, tỷ lệ nhãn, loại nút, loại cạnh, call_kind."""
    stmt = [n for g in graphs for n in g["nodes"] if not n["virtual"]]
    pos = sum(n["label"] == 1 for n in stmt)
    sizes = sorted(len(g["nodes"]) - 2 for g in graphs)
    return {
        "graphs": len(graphs),
        "graphs_with_positive": sum(any(n["label"] == 1 for n in g["nodes"]) for g in graphs),
        "statement_nodes": len(stmt),
        "positive_nodes": pos,
        "positive_rate": round(pos / len(stmt), 4) if stmt else 0.0,
        "statements_per_graph": {"min": sizes[0], "median": sizes[len(sizes) // 2], "max": sizes[-1]} if sizes else {},
        "tree_nodes_max": max((len(n["ast"]["types"]) for n in stmt), default=0),
        "truncated_nodes": sum(n["truncated"] for n in stmt),
        "unreachable_nodes": sum(n["unreachable"] for n in stmt),
        "solc_versions": dict(sorted(Counter(g["solc_version"] for g in graphs).items())),
        "node_kinds": dict(sorted(Counter(n["kind"] for n in stmt).items())),
        "edge_types": dict(sorted(Counter(e[2] for g in graphs for e in g["edges"]).items())),
        "call_kinds": dict(sorted(Counter(n["call_kind"] for n in stmt if n["call_kind"]).items())),
        "unsupported": sum(bool(g["unsupported"]) for g in graphs),
    }


def main(argv: list[str] | None = None) -> int:
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))["mock"]
    parser = argparse.ArgumentParser(description="Sinh đồ thị giả graph-v1 (S-02).")
    parser.add_argument("--count", type=int, default=config["count"], help=f"số đồ thị (mặc định {config['count']})")
    parser.add_argument("--seed", type=int, default=config["seed"], help=f"seed (mặc định {config['seed']})")
    parser.add_argument("--stripped-rate", type=float, default=config["stripped_rate"],
                        help=f"tỷ lệ đồ thị có nhãn 1 (mặc định {config['stripped_rate']})")
    parser.add_argument("--out", default=config["out"], help=f"tệp ra, tính từ implement/ (mặc định {config['out']})")
    args = parser.parse_args(argv)

    graphs = generate(args.count, args.seed, args.stripped_rate)
    issues = validate_records(enumerate(graphs, start=1))
    if issues:
        for issue in issues[:20]:
            print(f"[LỖI] đồ thị {issue}", file=sys.stderr)
        print(f"Đồ thị giả không qua validator graph-v1 ({len(issues)} lỗi); không ghi tệp.", file=sys.stderr)
        return 1
    out = Path(args.out)
    path = write_jsonl(graphs, out if out.is_absolute() else ROOT / out)
    print(f"Đã ghi {len(graphs)} đồ thị (qua validator graph-v1) vào {path}")
    print(json.dumps(summarize(graphs), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
