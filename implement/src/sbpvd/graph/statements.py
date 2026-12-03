"""Nút câu lệnh và cây AST con của từng hàm; ``enclosing_statement`` (việc G-02).

Đặc tả P-03 (``docs/specs/code-graph-spec.md``):

- mục 1, 2: mỗi hàm có thân thành một danh sách nút câu lệnh; ``Block``/``UncheckedBlock`` làm phẳng;
  câu lệnh điều khiển (``if``, ``while``, ``do-while``, ``for``, ``try``) chỉ giữ **phần đầu**;
  nút đánh số 1…n theo byte đầu của ``src``; hàm không thân, thân rỗng, quá nhiều nút thì bỏ qua kèm lý do;
- mục 4, 5: cây AST con tuần tự hóa theo duyệt trước (``types``/``values``/``parent``), token đã chuẩn hóa
  (bỏ tên do người viết mã đặt), cắt theo ``configs/graph.yaml``;
- mục 6.2: ``writes_state``;
- mục 2.4: ``enclosing_statement(src)`` trả về nút chứa một đoạn mã (để D-05 đặt nhãn đúng nút).

Đầu vào là ``SolidityAst`` của G-01 (đã chuẩn hóa phiên bản). Cạnh CFG do G-03 dựng; nhãn và ``call_kind``
do G-04 ghép từ ``sample-v1`` (bộ nhận diện lời gọi ra ngoài thuộc D-05).

Dùng::

    from sbpvd.graph.statements import extract_all, enclosing_statement
    graphs, skipped = extract_all(ast)                  # ast: SolidityAst
    for fs in graphs:
        for node in fs.nodes:
            print(node.id, node.kind, node.span, node.ast["values"])
    node = enclosing_statement(ast, call["src"])        # nút câu lệnh chứa lời gọi, hoặc None
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Iterable

import yaml

from sbpvd.graph.tree import TRUNC, TreeNode, truncate
from sbpvd.graph.validate import CONFIG_PATH, load_limits
from sbpvd.solidity.ast_loader import SolidityAst, type_group
from sbpvd.solidity.srcmap import Span, Src, SrcLike

Node = dict[str, Any]

SIMPLE_KINDS = frozenset({
    "ExpressionStatement", "VariableDeclarationStatement", "Return", "EmitStatement", "RevertStatement",
    "Throw", "Break", "Continue", "InlineAssembly",
})
HEADER_KINDS = frozenset({"IfStatement", "WhileStatement", "DoWhileStatement", "ForStatement", "TryStatement"})
FLATTENED = frozenset({"Block", "UncheckedBlock"})
LEAF_KINDS = frozenset({"Throw", "Break", "Continue", "InlineAssembly"})
FOR_PARTS = ("initializationExpression", "condition", "loopExpression")
# Cây typeName bị bỏ ở các nút này (đặc tả mục 4); UserDefinedTypeName chỉ giữ một nút (bỏ IdentifierPath).
DROP_TYPE_NAME = frozenset({"VariableDeclaration", "ElementaryTypeNameExpression"})
OPERATOR_TYPES = frozenset({"BinaryOperation", "UnaryOperation", "Assignment"})
ROLE_OF = {
    "FunctionDefinition": "FUNC", "ModifierDefinition": "MODIFIER", "EventDefinition": "EVENT",
    "ErrorDefinition": "ERROR", "StructDefinition": "TYPE", "EnumDefinition": "TYPE",
    "UserDefinedValueTypeDefinition": "TYPE", "EnumValue": "ENUM_VALUE",
}
CONTRACT_ROLE = {"contract": "CONTRACT", "interface": "INTERFACE", "library": "LIBRARY"}


@lru_cache(maxsize=1)
def load_keep_names() -> frozenset[str]:
    """Danh sách giữ tên của ``MemberAccess`` (``configs/graph.yaml``, khóa ``tokens.keep_member_names``)."""
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    return frozenset(config["tokens"]["keep_member_names"])


@dataclass
class StatementNode:
    """Một nút câu lệnh của đồ thị (id 1…n)."""

    id: int
    kind: str
    src: str
    span: Span
    stmt: Node = field(repr=False)
    """Nút AST của câu lệnh; với nút phần đầu là cả câu lệnh điều khiển (G-03 đọc thân từ đây)."""
    region: tuple[Src, ...] = field(repr=False)
    """Các đoạn mã thuộc về nút: cả câu lệnh, hoặc chỉ các phần đầu với nút điều khiển."""
    ast: dict[str, list]
    truncated: bool
    writes_state: bool

    @property
    def is_header(self) -> bool:
        return self.kind in HEADER_KINDS

    def to_graph_node(self, *, label: int = 0, call_kind: str | None = None, unreachable: bool = False) -> dict:
        """Nút ``graph-v1``. Nhãn, ``call_kind`` (G-04) và ``unreachable`` (G-03) do bước sau điền."""
        return {"id": self.id, "kind": self.kind, "virtual": False, "src": self.src, "span": self.span.as_dict(),
                "label": label, "call_kind": call_kind, "writes_state": self.writes_state,
                "unreachable": unreachable, "truncated": self.truncated,
                "ast": {k: list(v) for k, v in self.ast.items()}}

    def contains(self, src: SrcLike) -> bool:
        return any(part.contains(src) for part in self.region)


def virtual_node(node_id: int, kind: str) -> dict:
    """Nút ảo ENTRY/EXIT của ``graph-v1`` (đặc tả mục 2.2, 6.3)."""
    return {"id": node_id, "kind": kind, "virtual": True, "src": None, "span": None, "label": -1,
            "call_kind": None, "writes_state": False, "unreachable": False, "truncated": False,
            "ast": {"types": [kind], "values": [kind], "parent": [-1]}}


@dataclass
class FunctionStatements:
    """Các nút câu lệnh của một hàm."""

    contract: str
    function: str
    function_src: str
    definition: Node = field(repr=False)
    nodes: list[StatementNode]
    ast: SolidityAst | None = field(default=None, repr=False, compare=False)
    """AST đã nạp (G-01) mà các nút trỏ vào; G-03 dùng để tra khai báo."""

    @property
    def unsupported(self) -> list[str]:
        """Giá trị trường ``unsupported`` của ``graph-v1``."""
        return ["InlineAssembly"] if any(n.kind == "InlineAssembly" for n in self.nodes) else []

    @property
    def exit_id(self) -> int:
        return len(self.nodes) + 1

    def node(self, node_id: int) -> StatementNode:
        return self.nodes[node_id - 1]

    def node_for(self, stmt: Node) -> StatementNode | None:
        """Nút ứng với một câu lệnh AST (câu lệnh điều khiển → nút phần đầu của nó)."""
        return next((n for n in self.nodes if n.stmt is stmt), None)

    def enclosing_statement(self, src: SrcLike) -> StatementNode | None:
        """Nút câu lệnh chứa trọn ``src`` (đặc tả mục 2.4); ``None`` nếu không nút nào chứa.

        Với câu lệnh điều khiển, chỉ phần đầu thuộc về nút phần đầu: lời gọi trong điều kiện ``if``/``while``,
        trong đầu ``for`` hoặc ngay sau ``try`` thuộc nút phần đầu; câu lệnh trong thân là nút riêng.
        """
        s = Src.parse(src)
        found = [n for n in self.nodes if n.contains(s)]
        return min(found, key=lambda n: min(p.length for p in n.region if p.contains(s)), default=None)

    def graph_nodes(self) -> list[dict]:
        """Danh sách nút ``graph-v1`` có ENTRY/EXIT (nhãn 0, ``call_kind`` null, chưa có ``unreachable``)."""
        return [virtual_node(0, "ENTRY")] + [n.to_graph_node() for n in self.nodes] + [virtual_node(self.exit_id, "EXIT")]


@dataclass(frozen=True)
class Skipped:
    """Hàm không dựng đồ thị, kèm lý do (ghi vào ``skipped.jsonl``)."""

    contract: str
    function: str
    function_src: str
    reason: str  # no_body | empty_body | too_many_nodes | unsupported_construct
    detail: str = ""


class UnsupportedConstruct(Exception):
    """Gặp loại câu lệnh nằm ngoài đặc tả P-03 mục 2.1."""


class _Builder:
    """Dựng nút câu lệnh của một hàm."""

    def __init__(self, ast: SolidityAst, fn: Node, limits: dict[str, int], keep_names: frozenset[str]):
        self.ast = ast
        self.fn = fn
        self.params = {p["id"] for p in (fn.get("parameters") or {}).get("parameters", [])}
        self.limits = limits
        self.keep_names = keep_names

    # -- liệt kê câu lệnh (mục 2.1) ----------------------------------------
    def statements(self, body: Node) -> list[Node]:
        out: list[Node] = []
        stack = [body]
        while stack:
            s = stack.pop()
            t = s["nodeType"]
            if t in FLATTENED:
                stack.extend(reversed(s["statements"]))
                continue
            if t not in SIMPLE_KINDS and t not in HEADER_KINDS:
                raise UnsupportedConstruct(t)
            out.append(s)
            inner: list[Node] = []
            if t == "IfStatement":
                inner = [s["trueBody"]] + ([s["falseBody"]] if s.get("falseBody") else [])
            elif t in ("WhileStatement", "DoWhileStatement", "ForStatement"):
                inner = [s["body"]]
            elif t == "TryStatement":
                inner = [clause["block"] for clause in s["clauses"]]
            stack.extend(reversed(inner))
        return out

    @staticmethod
    def header_parts(s: Node) -> list[Node]:
        t = s["nodeType"]
        if t == "TryStatement":
            return [s["externalCall"]]
        if t == "ForStatement":
            return [s[k] for k in FOR_PARTS if s.get(k)]
        return [s["condition"]]

    def header_src(self, s: Node) -> str:
        """src của nút phần đầu (mục 2.1): điều kiện, hoặc lời gọi sau ``try``; ``for`` xét lần lượt
        điều kiện, khởi tạo, cập nhật; không có phần nào thì 3 byte đầu (từ khóa ``for``)."""
        if s["nodeType"] != "ForStatement":
            return self.header_parts(s)[0]["src"]
        for key in ("condition", "initializationExpression", "loopExpression"):
            if s.get(key):
                return s[key]["src"]
        start = Src.parse(s["src"])
        return str(Src(start.start, 3, start.file_index))

    # -- token (mục 5) -----------------------------------------------------
    def role(self, decl: Node) -> str:
        t = decl["nodeType"]
        if t == "VariableDeclaration":
            if decl.get("constant") or decl.get("mutability") in ("constant", "immutable"):
                return "CONST"
            if decl.get("stateVariable"):
                return "STATE_VAR"
            scope = self.ast.node(decl.get("scope", -1))
            if scope is not None and scope["nodeType"] == "StructDefinition":
                return "FIELD"
            return "PARAM" if decl["id"] in self.params else "LOCAL_VAR"
        if t == "ContractDefinition":
            return CONTRACT_ROLE.get(decl.get("contractKind"), "CONTRACT")
        return ROLE_OF.get(t, "IDENT")

    def value(self, n: Node) -> str:
        t = n["nodeType"]
        ast = self.ast
        if t in ("Identifier", "UserDefinedTypeName", "IdentifierPath"):
            decl = ast.declaration(n)
            if decl is None:
                return n.get("name", "") if t == "Identifier" else ""
            return self.role(decl)
        if t == "MemberAccess":
            if ast.is_builtin(n) or n["memberName"] in self.keep_names:
                return n["memberName"]
            return self.role(ast.declaration(n))
        if t == "FunctionCall":
            return n["kind"]
        if t == "FunctionCallOptions":
            return ",".join(sorted(n["names"]))
        if t in OPERATOR_TYPES:
            return n["operator"]
        if t == "Literal":
            return self.literal(n)
        if t == "ElementaryTypeNameExpression":
            ts = ast.type_string(n) or ""
            return type_group(ts[5:-1] if ts.startswith("type(") else ts)
        if t == "ElementaryTypeName":
            return type_group(n.get("name"))
        if t == "VariableDeclaration":
            return ast.type_group(n)
        if t == "NewExpression":
            return "new"
        if t == "InlineAssembly":
            return "ASM"
        return ""

    def literal(self, n: Node) -> str:
        kind, value = n.get("kind"), n.get("value")
        if kind == "number":
            if self.ast.type_group(n) in ("address", "address_payable"):
                return "ADDR"
            return value if value in ("0", "1") else "NUM"
        if kind == "bool":
            return value
        if kind == "hexString":
            return "HEX"
        return "EMPTY_STR" if not value and not n.get("hexValue") else "STR"

    # -- cây con (mục 4) ---------------------------------------------------
    def tree(self, n: Node, depth: int) -> TreeNode:
        """Cây con của biểu thức ``n`` ở tầng ``depth``; tầng vượt giới hạn thành TRUNC ngay khi dựng."""
        if depth > self.limits["max_tree_depth"]:
            return TreeNode(TRUNC, TRUNC)
        kids = []
        if n["nodeType"] != "UserDefinedTypeName":
            for c in self.ast.children(n):
                if n["nodeType"] in DROP_TYPE_NAME and c is n.get("typeName"):
                    continue
                kids.append(self.tree(c, depth + 1))
        return TreeNode(n["nodeType"], self.value(n), kids)

    def statement_tree(self, kind: str, s: Node) -> TreeNode:
        if kind in LEAF_KINDS:
            return TreeNode(kind, self.value(s))
        if kind in HEADER_KINDS:
            return TreeNode(kind, "", [self.tree(p, 2) for p in self.header_parts(s)])
        return self.tree(s, 1)

    # -- writes_state (mục 6.2) -------------------------------------------
    def _writes_storage(self, target: Node) -> bool:
        stack = [target]
        while stack:
            e = stack.pop()
            t = e["nodeType"]
            if t == "TupleExpression":
                stack.extend(c for c in e.get("components") or [] if c)
                continue
            while t in ("IndexAccess", "IndexRangeAccess", "MemberAccess"):
                e = e.get("baseExpression") or e["expression"]
                t = e["nodeType"]
            if t == "TupleExpression":
                stack.append(e)
                continue
            if t == "Identifier":
                decl = self.ast.declaration(e)
                if decl is not None and decl["nodeType"] == "VariableDeclaration" and (
                        decl.get("stateVariable") or decl.get("storageLocation") == "storage"):
                    return True
        return False

    def writes_state(self, roots: Iterable[Node]) -> bool:
        for root in roots:
            for n in self.ast.walk(root):
                t = n["nodeType"]
                if t == "Assignment":
                    target = n["leftHandSide"]
                elif t == "UnaryOperation" and n["operator"] in ("++", "--", "delete"):
                    target = n["subExpression"]
                elif t == "FunctionCall" and n["expression"]["nodeType"] == "MemberAccess" \
                        and n["expression"]["memberName"] in ("push", "pop") and self.ast.is_builtin(n["expression"]):
                    target = n["expression"]["expression"]
                else:
                    continue
                if self._writes_storage(target):
                    return True
        return False

    # -- ghép -------------------------------------------------------------
    def build(self) -> list[StatementNode]:
        stmts = self.statements(self.fn["body"])
        items = []
        for s in stmts:
            kind = s["nodeType"]
            if kind in HEADER_KINDS:
                src, roots = self.header_src(s), self.header_parts(s)
                region = tuple(Src.parse(p["src"]) for p in roots) or (Src.parse(src),)
            else:
                src, roots, region = s["src"], ([] if kind == "InlineAssembly" else [s]), (Src.parse(s["src"]),)
            items.append((Src.parse(src).start, kind, src, s, region, roots))
        items.sort(key=lambda item: item[0])
        nodes = []
        for i, (_, kind, src, s, region, roots) in enumerate(items, start=1):
            flat, cut = truncate(self.statement_tree(kind, s), self.limits["max_tree_nodes"], self.limits["max_tree_depth"])
            nodes.append(StatementNode(i, kind, src, self.ast.span(src), s, region, flat, cut, self.writes_state(roots)))
        return nodes


def extract_function(ast: SolidityAst, contract: Node, fn: Node, *, limits: dict[str, int] | None = None,
                     keep_names: frozenset[str] | None = None) -> FunctionStatements | Skipped:
    """Nút câu lệnh của một hàm, hoặc ``Skipped`` kèm lý do (đặc tả mục 1)."""
    limits = limits or load_limits()
    name = ast.function_name(fn)
    skip = lambda reason, detail="": Skipped(contract["name"], name, fn["src"], reason, detail)  # noqa: E731
    body = fn.get("body")
    if not body:
        return skip("no_body")
    builder = _Builder(ast, fn, limits, keep_names or load_keep_names())
    try:
        stmts = builder.statements(body)
    except UnsupportedConstruct as exc:
        return skip("unsupported_construct", str(exc))
    if not stmts:
        return skip("empty_body")
    if len(stmts) > limits["max_statements"]:
        return skip("too_many_nodes", f"{len(stmts)} nút câu lệnh")
    return FunctionStatements(contract["name"], name, fn["src"], fn, builder.build(), ast)


def extract_all(ast: SolidityAst, *, limits: dict[str, int] | None = None,
                keep_names: frozenset[str] | None = None) -> tuple[list[FunctionStatements], list[Skipped]]:
    """Mọi hàm của mọi hợp đồng (kể cả interface, library) trong lần biên dịch, theo thứ tự trong mã."""
    graphs: list[FunctionStatements] = []
    skipped: list[Skipped] = []
    for contract in ast.contracts():
        for fn in ast.functions(contract):
            result = extract_function(ast, contract, fn, limits=limits, keep_names=keep_names)
            (skipped if isinstance(result, Skipped) else graphs).append(result)
    return graphs, skipped


def function_statements(ast: SolidityAst, fn: Node) -> FunctionStatements | Skipped:
    """Như ``extract_function`` nhưng có nhớ đệm theo hàm, dùng cho ``enclosing_statement``."""
    cache = ast.__dict__.setdefault("_g02_statements", {})
    if fn["id"] not in cache:
        cache[fn["id"]] = extract_function(ast, ast.enclosing(fn, "ContractDefinition"), fn)
    return cache[fn["id"]]


def enclosing_statement(ast: SolidityAst, src: SrcLike) -> StatementNode | None:
    """Nút câu lệnh (theo P-03) chứa ``src``, tìm trong mọi hàm của ``ast``; ``None`` nếu ``src`` không nằm
    trong thân hàm nào (ví dụ trong modifier) hoặc hàm bị bỏ qua.

    D-05 gọi hàm này với ``src`` của lời gọi ra ngoài để biết câu lệnh mang nhãn, rồi ghi ``node.src`` vào
    ``stmt_src`` của ``sample-v1``.
    """
    s = Src.parse(src)
    fns = [f for f in ast.find_all("FunctionDefinition") if f.get("body") and ast.src(f["body"]).contains(s)
           and ast.enclosing(f, "ContractDefinition") is not None]  # hàm tự do (0.7.1+) không có đồ thị
    if not fns:
        return None
    fn = min(fns, key=lambda f: ast.src(f).length)
    result = function_statements(ast, fn)
    return None if isinstance(result, Skipped) else result.enclosing_statement(s)
