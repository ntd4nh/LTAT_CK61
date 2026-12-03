"""CFG cấp câu lệnh (việc G-03).

Đặc tả P-03 mục 3 (``docs/specs/code-graph-spec.md``). Đầu vào là nút câu lệnh của G-02
(``FunctionStatements``); đầu ra là danh sách cạnh ``[nguồn, đích, loại]`` và tập nút mã chết.

- **Nút kế (follow)** của một câu lệnh là nút đầu tiên của câu lệnh đứng sau nó trong cùng khối; câu lệnh cuối
  khối lấy nút kế của cấu trúc bao ngoài (phần đầu vòng lặp, phần đầu do-while, hoặc EXIT ở cuối hàm).
- Câu lệnh thường: một cạnh ``seq`` tới nút kế, hoặc ``loop_back`` nếu nút kế là phần đầu ``while``/``for``
  do đi hết thân vòng lặp.
- ``if``: ``true``/``false``; nhánh rỗng đi thẳng tới nút kế. ``while``/``for``: ``true`` vào thân (thân rỗng
  thì quay về chính phần đầu), ``false`` ra sau vòng lặp (``for`` không điều kiện thì không có ``false``).
  ``do-while``: vào thẳng thân; phần đầu ``loop_back`` về đầu thân, ``false`` ra ngoài.
  ``try``: ``true`` vào khối thành công, mỗi ``catch`` một cạnh ``false``.
- ``break``/``continue`` theo vòng lặp gần nhất; ``return`` → EXIT; ``revert``, ``throw``, ``revert(...)`` → EXIT.
- Không có cạnh ngoại lệ cho ``require``/``assert``; mã chết vẫn có cạnh đi ra nhưng không có cạnh đi vào.

Dùng::

    from sbpvd.graph.statements import extract_all
    from sbpvd.graph.cfg import build_cfg, to_graph
    graphs, skipped = extract_all(ast)
    cfg = build_cfg(graphs[0])                 # cfg.edges, cfg.unreachable, cfg.exit_reachable
    record = to_graph(graphs[0], cfg, sample_id=..., file_path=..., solc_version=...)   # graph-v1
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Mapping

from sbpvd.graph.statements import FunctionStatements, virtual_node
from sbpvd.graph.validate import validate_graph

Node = dict[str, Any]
Edge = tuple[int, int, str]
FLATTENED = ("Block", "UncheckedBlock")


@dataclass(frozen=True)
class Cfg:
    """CFG của một hàm: cạnh đã sắp, nút không đến được từ ENTRY."""

    edges: tuple[Edge, ...]
    unreachable: frozenset[int]
    exit_id: int

    @property
    def exit_reachable(self) -> bool:
        """EXIT đến được từ ENTRY (bất biến mục 3.2). Sai khi hàm có vòng lặp không thoát được."""
        return self.exit_id in _reachable(self.edges)


def _reachable(edges) -> set[int]:
    """Các nút đến được từ ENTRY (id 0)."""
    out: dict[int, list[int]] = {}
    for s, d, _ in edges:
        out.setdefault(s, []).append(d)
    seen, queue = {0}, deque([0])
    while queue:
        for d in out.get(queue.popleft(), []):
            if d not in seen:
                seen.add(d)
                queue.append(d)
    return seen


def _flat(stmt: Node | None) -> list[Node]:
    """Danh sách câu lệnh của một thân (Block, UncheckedBlock và khối đứng riêng được làm phẳng)."""
    if stmt is None:
        return []
    out: list[Node] = []
    stack = [stmt]
    while stack:
        s = stack.pop()
        if s["nodeType"] in FLATTENED:
            stack.extend(reversed(s["statements"]))
        else:
            out.append(s)
    return out


class _Builder:
    def __init__(self, fs: FunctionStatements):
        self.fs = fs
        self.exit = fs.exit_id
        self.node_of = {id(n.stmt): n.id for n in fs.nodes}
        self.edges: set[Edge] = set()

    def add(self, s: int, d: int, kind: str) -> None:
        self.edges.add((s, d, kind))

    def entry(self, s: Node) -> int:
        """Nút được chạy đầu tiên khi vào câu lệnh ``s``: do-while vào thẳng thân."""
        if s["nodeType"] == "DoWhileStatement":
            first = self.first(_flat(s["body"]))
            if first is not None:
                return first
        return self.node_of[id(s)]

    def first(self, stmts: list[Node]) -> int | None:
        return self.entry(stmts[0]) if stmts else None

    def is_revert_call(self, s: Node) -> bool:
        call = s.get("expression") or {}
        if call.get("nodeType") != "FunctionCall" or call["expression"]["nodeType"] != "Identifier":
            return False
        callee = call["expression"]
        if callee["name"] != "revert":
            return False
        ast = self.fs.ast
        return ast is None or ast.is_builtin(callee)

    def block(self, stmts: list[Node], follow: tuple[int, str], loop: tuple[int, int] | None) -> None:
        """``follow`` = (nút kế, loại cạnh của câu lệnh thường); ``loop`` = (đích continue, đích break)."""
        for i, s in enumerate(stmts):
            nxt = (self.entry(stmts[i + 1]), "seq") if i + 1 < len(stmts) else follow
            self.stmt(s, nxt, loop)

    def stmt(self, s: Node, nxt: tuple[int, str], loop: tuple[int, int] | None) -> None:
        t = s["nodeType"]
        n = self.node_of[id(s)]
        if t == "IfStatement":
            body, orelse = _flat(s["trueBody"]), _flat(s.get("falseBody"))
            self.add(n, self._or(self.first(body), nxt[0]), "true")
            self.add(n, self._or(self.first(orelse), nxt[0]), "false")
            self.block(body, nxt, loop)
            self.block(orelse, nxt, loop)
        elif t in ("WhileStatement", "ForStatement"):
            body = _flat(s["body"])
            self.add(n, self._or(self.first(body), n), "true")
            if t == "WhileStatement" or s.get("condition"):
                self.add(n, nxt[0], "false")
            self.block(body, (n, "loop_back"), (n, nxt[0]))
        elif t == "DoWhileStatement":
            body = _flat(s["body"])
            self.add(n, self._or(self.first(body), n), "loop_back")
            self.add(n, nxt[0], "false")
            self.block(body, (n, "seq"), (n, nxt[0]))
        elif t == "TryStatement":
            for i, clause in enumerate(s["clauses"]):
                body = _flat(clause["block"])
                self.add(n, self._or(self.first(body), nxt[0]), "true" if i == 0 else "false")
                self.block(body, nxt, loop)
        elif t == "Return":
            self.add(n, self.exit, "return")
        elif t in ("Throw", "RevertStatement") or (t == "ExpressionStatement" and self.is_revert_call(s)):
            self.add(n, self.exit, "revert")
        elif t == "Break":
            self.add(n, self._loop(loop, s)[1], "break")
        elif t == "Continue":
            self.add(n, self._loop(loop, s)[0], "continue")
        else:
            self.add(n, nxt[0], nxt[1])

    @staticmethod
    def _or(value: int | None, default: int) -> int:
        return default if value is None else value

    @staticmethod
    def _loop(loop: tuple[int, int] | None, s: Node) -> tuple[int, int]:
        if loop is None:  # solc không cho break/continue ngoài vòng lặp
            raise ValueError(f"{s['nodeType']} ở {s['src']} nằm ngoài vòng lặp")
        return loop

    def build(self) -> Cfg:
        body = _flat(self.fs.definition["body"])
        self.add(0, self._or(self.first(body), self.exit), "seq")
        self.block(body, (self.exit, "seq"), None)
        edges = tuple(sorted(self.edges, key=lambda e: (e[0], e[1], e[2])))
        reach = _reachable(edges)
        return Cfg(edges, frozenset(n.id for n in self.fs.nodes if n.id not in reach), self.exit)


def build_cfg(fs: FunctionStatements) -> Cfg:
    """CFG cấp câu lệnh của một hàm (đặc tả P-03 mục 3)."""
    return _Builder(fs).build()


def to_graph(fs: FunctionStatements, cfg: Cfg | None = None, *, sample_id: str, file_path: str, solc_version: str,
             graph_id: str | None = None, labels: Mapping[int, int] | None = None,
             call_kinds: Mapping[int, str | None] | None = None) -> dict:
    """Bản ghi ``graph-v1`` từ nút (G-02) và CFG (G-03).

    ``labels`` và ``call_kinds`` theo id nút (G-04 ghép từ ``sample-v1``); thiếu thì nhãn 0, ``call_kind`` null.
    """
    cfg = cfg or build_cfg(fs)
    labels, call_kinds = labels or {}, call_kinds or {}
    nodes = [virtual_node(0, "ENTRY")]
    for n in fs.nodes:
        nodes.append(n.to_graph_node(label=labels.get(n.id, 0), call_kind=call_kinds.get(n.id),
                                     unreachable=n.id in cfg.unreachable))
    nodes.append(virtual_node(fs.exit_id, "EXIT"))
    return {"schema_version": "graph-v1", "graph_id": graph_id or sample_id, "sample_id": sample_id,
            "file_path": file_path, "solc_version": solc_version, "contract": fs.contract, "function": fs.function,
            "function_src": fs.function_src, "nodes": nodes, "edges": [list(e) for e in cfg.edges],
            "unsupported": fs.unsupported}


def check_invariants(fs: FunctionStatements, cfg: Cfg | None = None) -> list[str]:
    """Kiểm tra bất biến mục 3.2 bằng validator ``graph-v1`` (một nguồn sự thật với S-02).

    Trả về danh sách lỗi (rỗng nếu đạt): mọi nút trừ EXIT có cạnh ra, ENTRY không có cạnh vào, số cạnh
    theo loại nút, đích của return/revert/continue/loop_back, nút đến được khớp ``unreachable``, EXIT đến được.
    """
    record = to_graph(fs, cfg, sample_id=f"cfg-check__{fs.contract}__{fs.function}__orig", file_path="cfg-check.sol",
                      solc_version=(fs.ast.solc_version if fs.ast and fs.ast.solc_version else "0.0.0"))
    return [str(i) for i in validate_graph(record)]
