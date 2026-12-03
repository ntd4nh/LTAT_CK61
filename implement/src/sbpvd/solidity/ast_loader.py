"""Nạp AST của solc, tra cứu nút và chuẩn hóa giữa các phiên bản (việc G-01).

Đầu vào là **đầu ra standard JSON** của solc (có ``sources[path].id`` và ``sources[path].ast``, tức
``outputSelection`` gồm ``{"*": {"": ["ast"]}}``) cùng **đúng các byte** đã đưa cho solc của từng tệp.
Bộ biên dịch hàng loạt (D-02, ``compile_file()``) chỉ cần trả về hai thứ này.

Dùng::

    from sbpvd.solidity.ast_loader import SolidityAst
    ast = SolidityAst(output, {"a.sol": data_bytes}, solc_version="0.8.34")
    for contract in ast.contracts():
        for fn in ast.functions(contract):
            for inv, mod in ast.modifier_invocations(fn):     # modifier đã giải, kể cả kế thừa, khác tệp
                print(ast.function_name(fn), mod["name"], ast.span(inv).start_line)
    decl = ast.declaration(identifier)        # khai báo được trỏ tới; None nếu là dựng sẵn (msg, now…)
    ast.type_string(expr)                     # typeDescriptions.typeString
    ast.text(stmt), ast.span(stmt)            # đoạn mã, dòng–cột (srcmap)

**Chuẩn hóa phiên bản** (đặc tả P-03 mục 5.3), làm ngay khi nạp (tắt bằng ``normalize=False``).
Sau chuẩn hóa, mã ở mọi phiên bản 0.4–0.8 có cùng hình dạng AST với cú pháp mới:

=====================================  ===========================================================
Cú pháp cũ                             Sau chuẩn hóa
=====================================  ===========================================================
``x.call.value(v).gas(g)(args)``       ``FunctionCall → FunctionCallOptions{names, options} → x.call``
``c.f.value(v)(args)`` (hàm external)  như trên, giống ``c.f{value: v}(args)``
``now``                                ``MemberAccess timestamp → Identifier block``
``Ev(args);`` (sự kiện không ``emit``)  ``EmitStatement{eventCall}``
``sha3(…)``, ``suicide(…)``            ``keccak256(…)``, ``selfdestruct(…)``
``block.blockhash(n)``, ``msg.gas``    ``blockhash(n)``, ``gasleft()``
FunctionDefinition 0.4 thiếu ``kind``  thêm ``kind`` = constructor / fallback / function
=====================================  ===========================================================

``throw`` giữ nguyên (``Throw``). Nút tạo mới có id mới (lớn hơn mọi id của solc) và khóa
``"_normalized"`` ghi lý do; danh sách các lần chuẩn hóa ở ``ast.normalizations``. ``src`` của câu lệnh
không bao giờ đổi, nên nhãn ghép theo ``stmt_src`` (sample-v1) vẫn đúng.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass
from typing import Any, Iterable, Iterator, Mapping

from sbpvd.solidity.srcmap import SourceMap, SourceText, Span, Src, SrcLike

Node = dict[str, Any]
NORMALIZED = "_normalized"
SKIP_KEYS = frozenset({"typeDescriptions", "documentation"})
LEGACY_RENAMES = {"sha3": "keccak256", "suicide": "selfdestruct"}


class AstLoadError(ValueError):
    """Đầu ra của solc không dùng được (thiếu AST compact, có lỗi biên dịch, thiếu nội dung tệp)."""


@dataclass(frozen=True)
class Normalization:
    """Một lần chuẩn hóa: lý do và src của đoạn mã bị đổi hình dạng."""

    reason: str
    src: str


def type_group(type_string: str | None) -> str:
    """Nhóm kiểu từ ``typeDescriptions.typeString`` (đặc tả P-03 mục 5.1).

    Trả về một trong: ``address``, ``address_payable``, ``uint``, ``int``, ``bytes``, ``bool``, ``string``,
    ``mapping``, ``array``, ``struct``, ``contract`` (gồm interface), ``enum``, ``function``, ``tuple``,
    ``type``, ``magic`` (msg, block, tx, abi), ``literal``, ``other``.
    """
    if not type_string:
        return "other"
    ts = type_string
    for suffix in (" storage ref", " storage pointer", " memory", " calldata", " pointer", " ref"):
        if ts.endswith(suffix):
            ts = ts[: -len(suffix)]
            break
    if ts.startswith(("int_const", "rational_const", "literal_string")):
        return "literal"
    if ts.startswith("mapping("):
        return "mapping"
    if ts.endswith("]"):
        return "array"
    for prefix, group in (("struct ", "struct"), ("contract ", "contract"), ("enum ", "enum"),
                          ("function ", "function"), ("function(", "function"), ("tuple(", "tuple"),
                          ("type(", "type")):
        if ts.startswith(prefix):
            return group
    if ts in ("msg", "block", "tx", "abi"):
        return "magic"
    if ts == "address payable":
        return "address_payable"
    if ts == "address":
        return "address"
    for prefix in ("uint", "int", "bytes", "bool", "string"):
        if ts.startswith(prefix):
            return prefix
    return "other"


def _is_node(x: Any) -> bool:
    return isinstance(x, dict) and "nodeType" in x


def _start(node: Node) -> int:
    return int(node["src"].split(":", 1)[0])


class SolidityAst:
    """AST của một lần biên dịch (một hoặc nhiều tệp), đã đánh chỉ mục để tra cứu."""

    def __init__(self, output: Mapping[str, Any], contents: Mapping[str, bytes | str],
                 solc_version: str | None = None, *, normalize: bool = True):
        errors = [e.get("formattedMessage", e.get("message", "")) for e in output.get("errors", [])
                  if e.get("severity") == "error"]
        if errors:
            raise AstLoadError("solc báo lỗi biên dịch:\n" + "\n".join(errors))
        sources = output.get("sources") or {}
        if not sources:
            raise AstLoadError("đầu ra của solc không có 'sources'")
        self.solc_version = solc_version
        self.units: dict[str, Node] = {}
        self.paths: dict[int, str] = {}
        files: dict[int, SourceText] = {}
        for path, entry in sources.items():
            unit = entry.get("ast")
            if not _is_node(unit) or unit["nodeType"] != "SourceUnit":
                raise AstLoadError(f"{path}: không có AST compact; cần outputSelection {{'*': {{'': ['ast']}}}}")
            if path not in contents:
                raise AstLoadError(f"thiếu nội dung tệp {path} (cần đúng các byte đã đưa cho solc)")
            index = int(entry["id"])
            self.units[path] = unit
            self.paths[index] = path
            files[index] = SourceText(contents[path], path)
        self.sources = SourceMap(files)

        self._by_id: dict[int, Node] = {}
        self._parent: dict[int, Node | None] = {}
        self._index()
        self.normalizations: list[Normalization] = []
        if normalize:
            self._next_id = itertools.count(max(self._by_id, default=0) + 1)
            for path, unit in self.units.items():
                self.units[path] = self._normalize(unit)
            self._index()

    # ------------------------------------------------------------------
    # Duyệt cây
    # ------------------------------------------------------------------

    @staticmethod
    def children(node: Node) -> list[Node]:
        """Các nút con trực tiếp, sắp theo byte đầu của ``src``.

        Bỏ ``typeDescriptions``, ``documentation`` và phần Yul bên trong ``InlineAssembly``.
        """
        if node.get("nodeType") == "InlineAssembly":
            return []
        out: list[Node] = []
        for key, value in node.items():
            if key in SKIP_KEYS:
                continue
            if _is_node(value):
                out.append(value)
            elif isinstance(value, list):
                out.extend(x for x in value if _is_node(x))
        return sorted(out, key=_start)

    def walk(self, root: Node | None = None) -> Iterator[Node]:
        """Duyệt trước (pre-order) từ ``root``, hoặc mọi tệp nếu không đưa ``root``."""
        stack = list(reversed(list(self.units.values()))) if root is None else [root]
        while stack:
            node = stack.pop()
            yield node
            stack.extend(reversed(self.children(node)))

    def find_all(self, node_types: str | Iterable[str], root: Node | None = None) -> list[Node]:
        """Mọi nút có ``nodeType`` thuộc ``node_types`` dưới ``root`` (theo thứ tự duyệt trước)."""
        wanted = {node_types} if isinstance(node_types, str) else set(node_types)
        return [n for n in self.walk(root) if n["nodeType"] in wanted]

    def node(self, node_id: int) -> Node | None:
        return self._by_id.get(node_id)

    def parent(self, node: Node) -> Node | None:
        return self._parent.get(id(node))

    def ancestors(self, node: Node) -> Iterator[Node]:
        p = self.parent(node)
        while p is not None:
            yield p
            p = self.parent(p)

    def enclosing(self, node: Node, *node_types: str) -> Node | None:
        """Tổ tiên gần nhất có ``nodeType`` thuộc ``node_types``."""
        return next((a for a in self.ancestors(node) if a["nodeType"] in node_types), None)

    # ------------------------------------------------------------------
    # Tra cứu khai báo và kiểu
    # ------------------------------------------------------------------

    def _ref(self, node: Node) -> Any:
        if node["nodeType"] == "ModifierInvocation":
            node = node["modifierName"]
        elif node["nodeType"] == "InheritanceSpecifier":
            node = node["baseName"]
        return node.get("referencedDeclaration")

    def is_builtin(self, node: Node) -> bool:
        """Nút tham chiếu tới thứ dựng sẵn: ``referencedDeclaration`` rỗng, âm, hoặc không trỏ tới nút nào.

        Ở 0.4.x, ``msg``/``now`` có số dương nhưng không trỏ tới khai báo nào (đặc tả P-03 mục 5.2).
        """
        ref = self._ref(node)
        return ref is None or ref < 0 or ref not in self._by_id

    def declaration(self, node: Node) -> Node | None:
        """Khai báo mà ``node`` trỏ tới (Identifier, MemberAccess, IdentifierPath, UserDefinedTypeName,
        ModifierInvocation, InheritanceSpecifier); ``None`` nếu là thứ dựng sẵn."""
        return None if self.is_builtin(node) else self._by_id[self._ref(node)]

    @staticmethod
    def type_string(node: Node) -> str | None:
        return (node.get("typeDescriptions") or {}).get("typeString")

    @staticmethod
    def type_identifier(node: Node) -> str | None:
        return (node.get("typeDescriptions") or {}).get("typeIdentifier")

    def type_group(self, node: Node) -> str:
        """Nhóm kiểu của biểu thức hoặc biến (xem hàm ``type_group`` của module)."""
        return type_group(self.type_string(node))

    def called_function(self, call: Node) -> Node | None:
        """Khai báo được gọi trong ``FunctionCall`` (hàm, modifier, sự kiện, lỗi, hợp đồng khi ép kiểu).

        Giải theo ``referencedDeclaration`` của solc (khai báo tĩnh); không giải hàm ảo bị ghi đè.
        ``None`` với hàm dựng sẵn và lời gọi cấp thấp (``call``, ``send``, ``transfer``…).
        """
        callee = call["expression"]
        while callee["nodeType"] in ("FunctionCallOptions", "FunctionCall"):
            callee = callee["expression"]
        if callee["nodeType"] in ("Identifier", "MemberAccess", "IdentifierPath"):
            return self.declaration(callee)
        return None

    # ------------------------------------------------------------------
    # Hợp đồng, hàm, modifier
    # ------------------------------------------------------------------

    def contracts(self, path: str | None = None) -> list[Node]:
        units = [self.units[path]] if path else list(self.units.values())
        return [n for u in units for n in u["nodes"] if n["nodeType"] == "ContractDefinition"]

    def contract(self, name: str, path: str | None = None) -> Node:
        found = [c for c in self.contracts(path) if c["name"] == name]
        if len(found) != 1:
            raise KeyError(f"tìm thấy {len(found)} hợp đồng tên {name!r}")
        return found[0]

    def bases(self, contract: Node) -> list[Node]:
        """Hợp đồng và các lớp cha theo thứ tự tuyến tính hóa C3 của solc (dẫn xuất nhất đứng đầu)."""
        return [self._by_id[i] for i in contract.get("linearizedBaseContracts", [contract["id"]])]

    def _members(self, contract: Node, node_type: str, inherited: bool) -> list[Node]:
        owners = self.bases(contract) if inherited else [contract]
        return [n for c in owners for n in c["nodes"] if n["nodeType"] == node_type]

    def functions(self, contract: Node, inherited: bool = False) -> list[Node]:
        return self._members(contract, "FunctionDefinition", inherited)

    def modifiers(self, contract: Node, inherited: bool = False) -> list[Node]:
        return self._members(contract, "ModifierDefinition", inherited)

    def state_variables(self, contract: Node, inherited: bool = True) -> list[Node]:
        return self._members(contract, "VariableDeclaration", inherited)

    def lookup(self, contract: Node, name: str, node_type: str) -> Node | None:
        """Định nghĩa tên ``name`` có hiệu lực trong ``contract`` (tìm theo tuyến tính hóa: bản ghi đè thắng)."""
        return next((n for c in self.bases(contract) for n in c["nodes"]
                     if n["nodeType"] == node_type and n.get("name") == name), None)

    @staticmethod
    def function_name(fn: Node) -> str:
        """Tên hàm theo đặc tả P-03 mục 1: ``constructor``, ``receive``, ``fallback`` cho ba loại đặc biệt."""
        kind = fn.get("kind")
        if kind in ("constructor", "receive", "fallback"):
            return kind
        if fn.get("isConstructor"):
            return "constructor"
        return fn.get("name") or "fallback"

    def modifier_invocations(self, fn: Node) -> list[tuple[Node, Node]]:
        """Các cặp (``ModifierInvocation``, ``ModifierDefinition``) của hàm.

        Bỏ lời gọi hàm dựng của lớp cha (``constructor() Base(1)``). Giải được modifier kế thừa và
        modifier ở tệp khác; ``ModifierInvocation.modifierName`` là Identifier (≤0.7) hay IdentifierPath (0.8)
        đều được.
        """
        out = []
        for inv in fn.get("modifiers") or []:
            decl = self.declaration(inv)
            if decl is not None and decl["nodeType"] == "ModifierDefinition":
                out.append((inv, decl))
        return out

    # ------------------------------------------------------------------
    # Vị trí
    # ------------------------------------------------------------------

    @staticmethod
    def src(node_or_src: Node | SrcLike) -> Src:
        return Src.parse(node_or_src["src"] if isinstance(node_or_src, dict) else node_or_src)

    def file_path(self, node_or_src: Node | SrcLike) -> str:
        return self.paths[self.src(node_or_src).file_index]

    def source(self, path_or_index: str | int) -> SourceText:
        if isinstance(path_or_index, str):
            index = next(i for i, p in self.paths.items() if p == path_or_index)
            return self.sources[index]
        return self.sources[path_or_index]

    def span(self, node_or_src: Node | SrcLike) -> Span:
        return self.sources.span(self.src(node_or_src))

    def text(self, node_or_src: Node | SrcLike) -> str:
        return self.sources.text(self.src(node_or_src))

    # ------------------------------------------------------------------
    # Chỉ mục và chuẩn hóa
    # ------------------------------------------------------------------

    def _index(self) -> None:
        self._by_id.clear()
        self._parent.clear()
        for unit in self.units.values():
            self._parent[id(unit)] = None
            stack = [unit]
            while stack:
                node = stack.pop()
                if "id" in node:
                    self._by_id[node["id"]] = node
                for child in self.children(node):
                    self._parent[id(child)] = node
                    stack.append(child)

    def _new(self, reason: str, node_type: str, src: str, *, record: bool = True, **fields: Any) -> Node:
        """Tạo nút mới khi chuẩn hóa; ``record`` = ghi một dòng vào ``normalizations`` (một dòng mỗi chỗ đổi)."""
        if record:
            self.normalizations.append(Normalization(reason, src))
        return {"id": next(self._next_id), "nodeType": node_type, "src": src, **fields, NORMALIZED: reason}

    def _normalize(self, node: Node) -> Node:
        """Chuẩn hóa cây con (con trước, cha sau); trả về nút thay thế."""
        if node.get("nodeType") == "InlineAssembly":
            return node
        for key, value in list(node.items()):
            if key in SKIP_KEYS:
                continue
            if _is_node(value):
                node[key] = self._normalize(value)
            elif isinstance(value, list):
                node[key] = [self._normalize(x) if _is_node(x) else x for x in value]
        t = node["nodeType"]
        if t == "FunctionCall":
            return self._legacy_call_options(node)
        if t == "Identifier":
            return self._legacy_identifier(node)
        if t == "MemberAccess":
            return self._legacy_member(node)
        if t == "ExpressionStatement":
            return self._event_without_emit(node)
        if t == "FunctionDefinition" and "kind" not in node:
            node["kind"] = "constructor" if node.get("isConstructor") else ("fallback" if not node.get("name") else "function")
            self.normalizations.append(Normalization("function-kind", node["src"]))
        return node

    def _is_option_setter(self, call: Node) -> bool:
        """``f.value(v)`` / ``f.gas(g)`` kiểu cũ: lời gọi một đối số tới thành viên dựng sẵn của một hàm."""
        if call.get("nodeType") != "FunctionCall" or len(call.get("arguments") or []) != 1:
            return False
        member = call["expression"]
        return (member["nodeType"] == "MemberAccess" and member["memberName"] in ("value", "gas")
                and self.is_builtin(member)
                and (self.type_identifier(member["expression"]) or "").startswith("t_function_"))

    def _legacy_call_options(self, call: Node) -> Node:
        options: list[tuple[str, Node]] = []
        callee = call["expression"]
        while self._is_option_setter(callee):
            options.append((callee["expression"]["memberName"], callee["arguments"][0]))
            callee = callee["expression"]["expression"]
        if not options:
            return call
        options.reverse()  # theo thứ tự trong mã nguồn
        outer = call["expression"]
        call["expression"] = self._new(
            "legacy-call-options", "FunctionCallOptions", outer["src"], expression=callee,
            names=[name for name, _ in options], options=[expr for _, expr in options],
            typeDescriptions=dict(outer.get("typeDescriptions") or {}),
            isConstant=False, isLValue=False, isPure=False, lValueRequested=False)
        return call

    def _legacy_identifier(self, ident: Node) -> Node:
        name = ident["name"]
        if not self.is_builtin(ident):
            return ident
        if name == "now":
            block = self._new("now", "Identifier", ident["src"], record=False, name="block", referencedDeclaration=None,
                              overloadedDeclarations=[],
                              typeDescriptions={"typeIdentifier": "t_magic_block", "typeString": "block"})
            return self._new("now", "MemberAccess", ident["src"], memberName="timestamp", expression=block,
                             referencedDeclaration=None,
                             typeDescriptions=dict(ident.get("typeDescriptions") or {}),
                             isConstant=False, isLValue=False, isPure=False, lValueRequested=False)
        if name in LEGACY_RENAMES:
            ident["name"] = LEGACY_RENAMES[name]
            ident[NORMALIZED] = name
            self.normalizations.append(Normalization(name, ident["src"]))
        return ident

    def _legacy_member(self, member: Node) -> Node:
        base = member["expression"]
        if base["nodeType"] != "Identifier" or not self.is_builtin(base) or not self.is_builtin(member):
            return member
        if base["name"] == "block" and member["memberName"] == "blockhash":
            return self._new("block.blockhash", "Identifier", member["src"], name="blockhash",
                             referencedDeclaration=None, overloadedDeclarations=[],
                             typeDescriptions=dict(member.get("typeDescriptions") or {}))
        if base["name"] == "msg" and member["memberName"] == "gas" \
                and not (self.type_identifier(member) or "").startswith("t_function_"):
            callee = self._new("msg.gas", "Identifier", member["src"], record=False, name="gasleft", referencedDeclaration=None,
                               overloadedDeclarations=[],
                               typeDescriptions={"typeIdentifier": "t_function_gasleft_view$__$returns$_t_uint256_$",
                                                 "typeString": "function () view returns (uint256)"})
            return self._new("msg.gas", "FunctionCall", member["src"], kind="functionCall", expression=callee,
                             arguments=[], names=[], typeDescriptions=dict(member.get("typeDescriptions") or {}),
                             isConstant=False, isLValue=False, isPure=False, lValueRequested=False)
        return member

    def _event_without_emit(self, stmt: Node) -> Node:
        call = stmt.get("expression") or {}
        if call.get("nodeType") != "FunctionCall" or call["expression"]["nodeType"] != "Identifier":
            return stmt
        decl = self.declaration(call["expression"])
        if decl is None or decl["nodeType"] != "EventDefinition":
            return stmt
        return self._new("event-without-emit", "EmitStatement", stmt["src"], eventCall=call)
