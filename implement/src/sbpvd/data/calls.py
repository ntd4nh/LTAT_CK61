"""Nhận diện lời gọi ra ngoài và ``call_kind`` (đặc tả P-02 mục 6.1, 6.2).

Viết ở D-03 (điều kiện 1 và 4 của R1b cần biết câu lệnh nào có lời gọi ra ngoài) và dùng lại ở D-05
(``statement_calls`` của ``sample-v1``). G-04 nếu tự tính ``call_kind`` thì phải gọi đúng các hàm ở đây.

Dùng::

    from sbpvd.data.calls import CallDetector
    det = CallDetector(ast)                       # ast: SolidityAst (G-01), đã chuẩn hóa phiên bản
    det.kind(call)                                # call_kind của một FunctionCall, hoặc None
    det.calls(stmt)                               # [(FunctionCall, call_kind)] trong cây con, theo thứ tự byte
    det.statement_kind(stmt)                      # (call_kind của lời gọi đứng đầu, số lời gọi) hoặc (None, 0)

Chỉ dùng thông tin kiểu và ``referencedDeclaration`` của solc, không dựa vào tên biến. Không tính là lời gọi ra
ngoài: hàm ``view``/``pure`` (kể cả getter của biến ``public``), ``staticcall``, ``this.f()``, ``super.f()``,
``new C()``, hàm dựng sẵn, sự kiện, lỗi, hàm nội bộ và hàm thư viện không có trong danh sách hàm bọc.
Lời gọi bên trong inline assembly không được xét (``SolidityAst.children`` không đi vào Yul).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Mapping

import yaml

from sbpvd.solidity.ast_loader import SolidityAst

Node = dict[str, Any]
ROOT = Path(__file__).resolve().parents[3]
CONFIG_PATH = ROOT / "configs" / "data.yaml"

CALL_KINDS = ("external-call", "low-level-call", "low-level-call-value", "delegatecall", "send", "transfer", "wrapper")
LOW_LEVEL = {"call", "delegatecall", "callcode", "send", "transfer", "staticcall"}
ADDRESS_GROUPS = {"address", "address_payable"}


@lru_cache(maxsize=4)
def load_wrappers(path: Path = CONFIG_PATH) -> dict[str, frozenset[str]]:
    """Danh sách hàm bọc ``{tên thư viện hoặc hợp đồng: {tên hàm}}`` từ ``configs/data.yaml`` (khóa ``sbp.wrappers``)."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    wrappers = (data.get("sbp") or {}).get("wrappers") or {}
    return {str(owner): frozenset(map(str, names)) for owner, names in wrappers.items()}


DECLARATION_TYPES = frozenset({
    "FunctionDefinition", "ModifierDefinition", "VariableDeclaration", "EventDefinition", "ErrorDefinition",
    "ContractDefinition", "StructDefinition", "EnumDefinition", "EnumValue", "UserDefinedValueTypeDefinition",
    "ImportDirective", "SourceUnit"})


def declaration(ast: SolidityAst, node: Node) -> Node | None:
    """``ast.declaration(node)`` nhưng chỉ nhận nút khai báo thật.

    Ở solc 0.4.x, hàm dựng sẵn (``require``, ``now`` …) có ``referencedDeclaration`` dương. Id mới mà G-01 cấp cho nút
    tạo ra khi chuẩn hóa có thể trùng số đó, nên ``ast.declaration`` trả về một biểu thức thay vì ``None``."""
    decl = ast.declaration(node)
    if decl is None or decl.get("nodeType") not in DECLARATION_TYPES or "_normalized" in decl:
        return None
    return decl


def _is_view(decl: Node) -> bool:
    """Hàm hoặc getter không sửa được trạng thái (``view``/``pure``; 0.4.x còn có ``constant``)."""
    if decl["nodeType"] == "VariableDeclaration":
        return True
    return decl.get("stateMutability") in ("view", "pure") or decl.get("constant") is True


class CallDetector:
    """Bộ nhận diện lời gọi ra ngoài trên một ``SolidityAst``."""

    def __init__(self, ast: SolidityAst, wrappers: Mapping[str, Iterable[str]] | None = None):
        self.ast = ast
        self.wrappers = {k: frozenset(v) for k, v in (wrappers if wrappers is not None else load_wrappers()).items()}

    # ------------------------------------------------------------------

    def _owner_name(self, decl: Node) -> str | None:
        owner = self.ast.enclosing(decl, "ContractDefinition")
        return owner["name"] if owner else None

    def _is_wrapper(self, decl: Node | None) -> bool:
        if decl is None or decl["nodeType"] != "FunctionDefinition":
            return False
        owner = self._owner_name(decl)
        return owner is not None and decl.get("name") in self.wrappers.get(owner, ())

    @staticmethod
    def _callee(call: Node) -> tuple[Node, Node | None]:
        """(biểu thức được gọi sau khi bỏ ``{value: …}``/``.gas()``, nút FunctionCallOptions nếu có)."""
        callee, options = call["expression"], None
        while callee["nodeType"] == "FunctionCallOptions":
            options = options or callee
            callee = callee["expression"]
        return callee, options

    # ------------------------------------------------------------------

    def kind(self, call: Node) -> str | None:
        """``call_kind`` của một ``FunctionCall`` theo P-02 mục 6.1; ``None`` nếu không phải lời gọi ra ngoài."""
        if call.get("nodeType") != "FunctionCall" or call.get("kind", "functionCall") != "functionCall":
            return None
        callee, options = self._callee(call)
        node_type = callee["nodeType"]
        if node_type in ("Identifier", "IdentifierPath"):
            # Hàm nội bộ: chỉ tính khi là hàm bọc (ví dụ _safeMint của ERC721).
            return "wrapper" if self._is_wrapper(declaration(self.ast, callee)) else None
        if node_type != "MemberAccess":
            return None                                         # new C(), lời gọi qua biến kiểu hàm, …
        decl = declaration(self.ast, callee)
        if self._is_wrapper(decl):
            return "wrapper"                                    # Address.sendValue(…) hoặc qua using … for
        base = callee["expression"]
        if base["nodeType"] == "Identifier" and base.get("name") in ("this", "super"):
            return None
        member = callee.get("memberName")
        group = self.ast.type_group(base)
        if decl is None and member in LOW_LEVEL and group in ADDRESS_GROUPS | {"contract"}:
            # Thành viên dựng sẵn của address (0.4.x cho phép gọi thẳng trên biến kiểu hợp đồng).
            if member == "call":
                names = (options or {}).get("names") or []
                return "low-level-call-value" if "value" in names else "low-level-call"
            if member in ("delegatecall", "callcode"):
                return "delegatecall"
            if member in ("send", "transfer"):
                return member
            return None                                         # staticcall
        if group == "contract" and decl is not None and decl["nodeType"] in ("FunctionDefinition", "VariableDeclaration"):
            if decl["nodeType"] == "FunctionDefinition" and decl.get("visibility") not in ("external", "public"):
                return None
            return None if _is_view(decl) else "external-call"
        return None

    def calls(self, root: Node) -> list[tuple[Node, str]]:
        """Mọi lời gọi ra ngoài trong cây con của ``root`` (kể cả ``root``), sắp theo byte đầu trong mã nguồn."""
        found = [(n, k) for n in self.ast.walk(root) if n["nodeType"] == "FunctionCall" and (k := self.kind(n))]
        return sorted(found, key=lambda nk: int(nk[0]["src"].split(":", 1)[0]))

    def statement_kind(self, root: Node) -> tuple[str | None, int]:
        """(``call_kind`` của lời gọi đứng đầu, số lời gọi ra ngoài) của một câu lệnh hoặc phần đầu câu lệnh."""
        found = self.calls(root)
        return (found[0][1], len(found)) if found else (None, 0)

    def has_call(self, root: Node) -> bool:
        return any(n["nodeType"] == "FunctionCall" and self.kind(n) for n in self.ast.walk(root))
