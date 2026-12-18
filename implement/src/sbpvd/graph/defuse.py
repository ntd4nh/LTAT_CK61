"""Cạnh def-use và phép số học thô của nút (X-05, X-04). Đặc tả: ``docs/specs/def-use-spec.md`` mục 3–4 và
``docs/specs/overflow-label-spec.md`` mục 7.2.

**Cạnh def-use** (reaching definitions trong một hàm, giữa các nút câu lệnh sống của G-02/G-03): có cạnh d → u khi
câu lệnh d ghi biến x, câu lệnh u đọc x, và trên CFG có đường từ d tới u không qua câu lệnh nào ghi mạnh x.

- Khóa của biến là id của ``VariableDeclaration`` (``referencedDeclaration``), không phải tên.
- Ghi mạnh: vế trái là đúng một ``Identifier``, hoặc khai báo biến; chặn (KILL) mọi lần ghi khác của biến đó.
  Ghi yếu: vế trái là ``IndexAccess``/``IndexRangeAccess``/``MemberAccess`` có gốc là biến, hoặc ``push``/``pop``;
  không chặn gì. Ghi mạnh thắng ghi yếu trong cùng một nút.
- ``x op= e`` và ``++``/``--`` vừa đọc vừa ghi; ``delete x`` chỉ ghi; ``push``/``pop`` ghi yếu và đọc gốc.
- Mọi phép đọc của một nút xảy ra trước mọi phép ghi của chính nút đó. Phần đầu ``try`` ghi mạnh tham số của mọi
  mệnh đề. ``InlineAssembly`` không đọc, không ghi. Biến dựng sẵn (``msg``, ``block``, ``this``…) bị bỏ qua.
- Bỏ cạnh tự nối, gộp theo cặp nút, sắp theo (nguồn, đích); nút không sống không có cạnh dữ liệu.

**Phép số học thô** (``arith_ops``): token trong {``+``, ``-``, ``*``} từ phần thuộc nút: ``BinaryOperation`` có toán
tử đó và ``typeString`` của kết quả khớp ``^u?int[0-9]*$`` (loại biểu thức hằng ``int_const``, ``rational_const``);
``Assignment`` ``+=``, ``-=``, ``*=`` trên số nguyên; ``++`` (cho ``+``) và ``--`` (cho ``-``) trên số nguyên.

``graph_v2(record, fs, cfg, vulnerability)`` thêm ba trường của ``graph-v2`` vào một bản ghi ``graph-v1`` của
``cfg.to_graph``; mọi trường cũ giữ nguyên.
"""

from __future__ import annotations

import re
from collections import defaultdict, deque
from typing import Any

from sbpvd.graph.cfg import Cfg, build_cfg
from sbpvd.graph.statements import FunctionStatements

Node = dict[str, Any]

ACCESS = ("IndexAccess", "IndexRangeAccess", "MemberAccess")
INT_TYPE = re.compile(r"^u?int[0-9]*$")
ARITH = ("*", "+", "-")
COMPOUND_ARITH = {"+=": "+", "-=": "-", "*=": "*"}
VULNERABILITIES = ("reentrancy", "integer-overflow")


# ---------------------------------------------------------------------------
# Đọc và ghi của từng nút (mục 3)
# ---------------------------------------------------------------------------

def _var(ast, ident: Node) -> int | None:
    """id khai báo biến mà ``Identifier`` trỏ tới; ``None`` nếu là biến dựng sẵn hay không phải biến."""
    if ident.get("nodeType") != "Identifier" or ast.is_builtin(ident):
        return None
    decl = ast.declaration(ident)
    if decl is None or decl.get("nodeType") != "VariableDeclaration":
        return None
    return decl["id"]


def _root(expr: Node) -> tuple[Node, list[Node]]:
    """(gốc của một vế trái truy cập phần tử hay thành viên, các biểu thức chỉ số bị đọc trên đường đi)."""
    reads: list[Node] = []
    while expr["nodeType"] in ACCESS:
        if expr["nodeType"] == "IndexAccess" and expr.get("indexExpression"):
            reads.append(expr["indexExpression"])
        if expr["nodeType"] == "IndexRangeAccess":
            reads.extend(x for x in (expr.get("startExpression"), expr.get("endExpression")) if x)
        expr = expr.get("baseExpression") or expr["expression"]
    return expr, reads


class NodeFacts:
    """Ba tập của một nút: ghi mạnh, ghi yếu (gộp trong ``defs``: id biến → ``"strong"``/``"weak"``) và đọc."""

    def __init__(self, ast):
        self.ast = ast
        self.defs: dict[int, str] = {}
        self.uses: set[int] = set()

    def add_def(self, var: int | None, strong: bool) -> None:
        if var is None:
            return
        if strong:
            self.defs[var] = "strong"
        else:
            self.defs.setdefault(var, "weak")

    def write(self, expr: Node, also_read: bool) -> None:
        kind = expr["nodeType"]
        if kind == "TupleExpression":
            for comp in expr.get("components") or []:
                if comp:
                    self.write(comp, also_read)
            return
        if kind == "Identifier":
            var = _var(self.ast, expr)
            if var is not None:
                self.add_def(var, True)
                if also_read:
                    self.uses.add(var)
            return
        if kind in ACCESS:
            base, reads = _root(expr)
            for r in reads:
                self.read(r)
            var = _var(self.ast, base) if base["nodeType"] == "Identifier" else None
            if var is None:
                self.read(base)
            else:
                self.add_def(var, False)
                if also_read:
                    self.uses.add(var)
            return
        self.read(expr)  # vế trái không thuộc các dạng trên: chỉ đọc

    def read(self, expr: Node) -> None:
        stack = [expr]
        while stack:
            n = stack.pop()
            kind = n["nodeType"]
            if kind == "Assignment":
                self.write(n["leftHandSide"], also_read=n["operator"] != "=")
                stack.append(n["rightHandSide"])
            elif kind == "UnaryOperation" and n["operator"] in ("++", "--"):
                self.write(n["subExpression"], also_read=True)
            elif kind == "UnaryOperation" and n["operator"] == "delete":
                self.write(n["subExpression"], also_read=False)
            elif (kind == "FunctionCall" and n["expression"]["nodeType"] == "MemberAccess"
                  and n["expression"]["memberName"] in ("push", "pop") and self.ast.is_builtin(n["expression"])):
                base, reads = _root(n["expression"]["expression"])
                stack.extend(reads)
                var = _var(self.ast, base) if base["nodeType"] == "Identifier" else None
                if var is None:
                    stack.append(base)
                else:
                    self.add_def(var, False)
                    self.uses.add(var)
                stack.extend(n.get("arguments") or [])
            elif kind == "VariableDeclarationStatement":
                for decl in n.get("declarations") or []:
                    if decl:
                        self.add_def(decl["id"], True)
                if n.get("initialValue"):
                    stack.append(n["initialValue"])
            elif kind == "Identifier":
                var = _var(self.ast, n)
                if var is not None:
                    self.uses.add(var)
            elif kind == "InlineAssembly":
                continue
            else:
                stack.extend(self.ast.children(n))


def node_parts(sn) -> list[Node]:
    """Phần thuộc nút (P-03 mục 2.1): cả câu lệnh, hoặc các phần đầu của câu lệnh điều khiển."""
    s = sn.stmt
    if not sn.is_header:
        return [s]
    kind = s["nodeType"]
    if kind == "TryStatement":
        return [s["externalCall"]]
    if kind == "ForStatement":
        return [s[k] for k in ("initializationExpression", "condition", "loopExpression") if s.get(k)]
    return [s["condition"]]


def node_facts(fs: FunctionStatements) -> dict[int, NodeFacts]:
    facts: dict[int, NodeFacts] = {}
    for sn in fs.nodes:
        f = NodeFacts(fs.ast)
        if sn.kind != "InlineAssembly":
            if sn.is_header and sn.stmt["nodeType"] == "TryStatement":
                for clause in sn.stmt.get("clauses") or []:
                    for p in (clause.get("parameters") or {}).get("parameters") or []:
                        f.add_def(p["id"], True)
            for part in node_parts(sn):
                f.read(part)
        facts[sn.id] = f
    return facts


# ---------------------------------------------------------------------------
# Reaching definitions (mục 4)
# ---------------------------------------------------------------------------

def def_use_edges(fs: FunctionStatements, cfg: Cfg | None = None) -> list[list[int]]:
    """Cạnh def-use ``[[nguồn, đích], …]`` của một hàm, theo mục 4 (đã bỏ tự nối, gộp, sắp)."""
    cfg = cfg or build_cfg(fs)
    facts = node_facts(fs)
    live = {n.id for n in fs.nodes} - set(cfg.unreachable)
    preds: dict[int, set[int]] = defaultdict(set)
    succs: dict[int, set[int]] = defaultdict(set)
    for s, d, _ in cfg.edges:
        if s in live and d in live:
            preds[d].add(s)
            succs[s].add(d)
    defs_of: dict[int, set[int]] = defaultdict(set)
    for nid in live:
        for var in facts[nid].defs:
            defs_of[var].add(nid)
    kill = {nid: {(d, var) for var, k in facts[nid].defs.items() if k == "strong" for d in defs_of[var] if d != nid}
            for nid in live}
    gen = {nid: {(nid, var) for var in facts[nid].defs} for nid in live}
    reach_in: dict[int, set[tuple[int, int]]] = {n: set() for n in live}
    reach_out: dict[int, set[tuple[int, int]]] = {n: set() for n in live}
    work = deque(sorted(live))
    queued = set(work)
    while work:
        n = work.popleft()
        queued.discard(n)
        reach_in[n] = set().union(*(reach_out[p] for p in preds[n])) if preds[n] else set()
        new_out = gen[n] | (reach_in[n] - kill[n])
        if new_out != reach_out[n]:
            reach_out[n] = new_out
            for m in sorted(succs[n]):
                if m not in queued:
                    work.append(m)
                    queued.add(m)
    pairs = {(d, u) for u in live for (d, var) in reach_in[u] if d != u and var in facts[u].uses}
    return [list(p) for p in sorted(pairs)]


# ---------------------------------------------------------------------------
# Phép số học thô (overflow-label-spec.md mục 7.2)
# ---------------------------------------------------------------------------

def _int_type(n: Node) -> bool:
    return bool(INT_TYPE.match((n.get("typeDescriptions") or {}).get("typeString") or ""))


def arith_tokens(ast, expr: Node) -> set[str]:
    """Token phép số học thô trong một biểu thức (kể cả biểu thức con)."""
    out: set[str] = set()
    stack = [expr]
    while stack:
        n = stack.pop()
        kind = n.get("nodeType")
        if kind == "BinaryOperation" and n.get("operator") in ARITH and _int_type(n):
            out.add(n["operator"])
        elif kind == "Assignment" and n.get("operator") in COMPOUND_ARITH and _int_type(n["leftHandSide"]):
            out.add(COMPOUND_ARITH[n["operator"]])
        elif kind == "UnaryOperation" and n.get("operator") in ("++", "--") and _int_type(n["subExpression"]):
            out.add("+" if n["operator"] == "++" else "-")
        if kind == "InlineAssembly":
            continue
        stack.extend(ast.children(n))
    return out


def arith_ops(fs: FunctionStatements) -> dict[int, list[str]]:
    """``{id nút: [token đã sắp]}`` cho mọi nút câu lệnh (nút không có phép nào cho ``[]``)."""
    out = {}
    for sn in fs.nodes:
        toks: set[str] = set()
        if sn.kind != "InlineAssembly":
            for part in node_parts(sn):
                toks |= arith_tokens(fs.ast, part)
        out[sn.id] = sorted(toks)
    return out


# ---------------------------------------------------------------------------
# graph-v2
# ---------------------------------------------------------------------------

def graph_v2(record: dict, fs: FunctionStatements, cfg: Cfg, vulnerability: str = "reentrancy") -> dict:
    """Bản ghi ``graph-v2`` từ bản ghi ``graph-v1`` (``cfg.to_graph``) của cùng hàm: thêm ``vulnerability``,
    ``data_edges`` và ``arith_ops`` của từng nút. Không sửa ``record``."""
    if vulnerability not in VULNERABILITIES:
        raise ValueError(f"vulnerability {vulnerability!r} không thuộc {VULNERABILITIES}")
    ops = arith_ops(fs)
    nodes = [{**n, "arith_ops": [] if n["virtual"] else ops[n["id"]]} for n in record["nodes"]]
    out: dict[str, Any] = {"schema_version": "graph-v2", "vulnerability": vulnerability}
    out.update({k: v for k, v in record.items() if k != "schema_version"})
    out["nodes"] = nodes
    out["data_edges"] = def_use_edges(fs, cfg)
    return out


def extra_data_edges(graph: dict) -> list[tuple[int, int]]:
    """D' của def-use-spec.md mục 8.1: cạnh def-use chưa có trong CFG theo chiều nào. Mô hình ``data_edges: true``
    chỉ thêm các cạnh này, vì cặp đã có trong CFG (theo chiều nào cũng vậy) đã là láng giềng khi ``edge_direction``
    là ``both``."""
    p = {(s, d) for s, d, _ in graph["edges"]}
    return [(d, u) for d, u in graph["data_edges"] if (d, u) not in p and (u, d) not in p]


def to_v1(record: dict) -> dict:
    """Bỏ phần riêng của ``graph-v2``: dùng cho phép đối chiếu với ``data-v1`` (def-use-spec.md mục 6)."""
    out = {k: v for k, v in record.items() if k not in ("vulnerability", "data_edges")}
    out["schema_version"] = "graph-v1"
    out["nodes"] = [{k: v for k, v in n.items() if k != "arith_ops"} for n in record["nodes"]]
    return out
