"""Cây AST con của một nút câu lệnh (đặc tả P-03 mục 4) — tiện ích dùng chung.

Một cây được lưu thành ba mảng cùng độ dài theo thứ tự duyệt trước (pre-order):
``types``, ``values``, ``parent`` (``parent = -1`` ở gốc, chỉ số 0).

- ``TreeNode`` + ``flatten``: dựng cây rồi tuần tự hóa (mock của S-02, G-02 dùng lại).
- ``truncate``: cắt cây theo giới hạn độ sâu và số nút trong ``configs/graph.yaml``.
- ``preorder_error``, ``depths``: kiểm tra cây đã tuần tự hóa (validator của S-02).

Quy ước độ sâu (chốt ở S-02): gốc ở tầng 1. Cây được giữ tối đa ``max_depth`` tầng nút thật;
mỗi cây con bắt đầu ở tầng ``max_depth + 1`` được thay bằng **một** lá ``TRUNC``. Sau đó, nếu
cây còn quá ``max_nodes`` nút thì giữ ``max_nodes`` nút đầu theo thứ tự duyệt trước.
"""

from __future__ import annotations

from dataclasses import dataclass, field

TRUNC = "TRUNC"


@dataclass
class TreeNode:
    """Một nút cây: ``type`` là nodeType, ``value`` là token đã chuẩn hóa (rỗng nếu không có)."""

    type: str
    value: str = ""
    children: list["TreeNode"] = field(default_factory=list)


def flatten(root: TreeNode) -> dict[str, list]:
    """Tuần tự hóa theo duyệt trước; con giữ đúng thứ tự trong ``children``."""
    types: list[str] = []
    values: list[str] = []
    parent: list[int] = []
    stack: list[tuple[TreeNode, int]] = [(root, -1)]
    while stack:
        node, p = stack.pop()
        index = len(types)
        types.append(node.type)
        values.append(node.value)
        parent.append(p)
        for child in reversed(node.children):
            stack.append((child, index))
    return {"types": types, "values": values, "parent": parent}


def truncate(root: TreeNode, max_nodes: int, max_depth: int) -> tuple[dict[str, list], bool]:
    """Tuần tự hóa và cắt cây theo giới hạn. Trả về (cây, có bị cắt không)."""
    cut = False

    def copy(node: TreeNode, depth: int) -> TreeNode:
        nonlocal cut
        if depth > max_depth:
            cut = True
            return TreeNode(TRUNC, TRUNC)
        return TreeNode(node.type, node.value, [copy(c, depth + 1) for c in node.children])

    flat = flatten(copy(root, 1))
    if len(flat["types"]) > max_nodes:
        cut = True
        flat = {key: arr[:max_nodes] for key, arr in flat.items()}
    return flat, cut


def preorder_error(parent: list[int]) -> str | None:
    """Trả về mô tả lỗi nếu ``parent`` không phải một cây duyệt trước hợp lệ, ngược lại ``None``.

    Hợp lệ khi: ``parent[0] == -1``; với i ≥ 1, ``parent[i]`` là tổ tiên (hoặc chính) nút i-1.
    Điều này kéo theo 0 ≤ parent[i] < i và cây có đúng một gốc.
    """
    if not parent:
        return "cây rỗng"
    if parent[0] != -1:
        return f"parent[0] phải là -1 (gốc), đang là {parent[0]}"
    path = [0]
    for i in range(1, len(parent)):
        p = parent[i]
        if p == -1:
            return f"parent[{i}] = -1: cây chỉ được có một gốc"
        if not 0 <= p < i:
            return f"parent[{i}] = {p} không trỏ tới nút đứng trước"
        while path and path[-1] != p:
            path.pop()
        if not path:
            return f"parent[{i}] = {p} sai thứ tự duyệt trước"
        path.append(i)
    return None


def depths(parent: list[int]) -> list[int]:
    """Tầng của từng nút (gốc là 1). Yêu cầu ``parent`` đã hợp lệ theo ``preorder_error``."""
    out: list[int] = []
    for p in parent:
        out.append(1 if p == -1 else out[p] + 1)
    return out
