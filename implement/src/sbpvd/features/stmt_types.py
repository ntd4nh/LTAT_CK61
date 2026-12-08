"""Loại câu lệnh và khối lặp của một đồ thị ``graph-v1``: đầu vào của attention theo loại câu lệnh và của nút ảo
``v_fun``, ``v_loop`` trong SS-GNN theo bài báo (P-04 mục 3.1). Mọi thứ ở đây suy ra từ ``graph-v1``, không đổi schema.

**Loại câu lệnh** [TL tr. 6, mục 3.2]: ``nodeType`` của gốc cây AST con của câu lệnh; riêng ``Assignment`` tách thành
``State Assignment`` / ``Memory Assignment`` theo biến bị gán, ``FunctionCall`` tách thành ``External FunctionCall`` /
``Internal FunctionCall`` theo việc hàm được gọi có tương tác với hợp đồng ngoài hay không. Cách nhóm lấy từng ý:

- gốc câu lệnh là ``kind`` của nút (``nodeType`` của solc, P-02 mục 2.1; sự kiện không ``emit`` ở 0.4 đã được ghi
  là ``EmitStatement``). Với ``ExpressionStatement``, lấy ``nodeType`` của biểu thức bên trong (``ast.types[1]``),
  vì ``Assignment`` và ``FunctionCall`` mà bài báo nêu là biểu thức nằm trong câu lệnh biểu thức [ĐX];
- ``Assignment``: ``State Assignment`` khi ``writes_state`` (vế bị ghi có biến gốc là biến trạng thái hoặc con trỏ
  ``storage``, G-02), ngược lại ``Memory Assignment`` [ĐX: dùng ``writes_state`` của cả câu lệnh];
- ``FunctionCall``: ``External FunctionCall`` khi ``call_kind`` khác null. ``call_kind`` đã gồm lời gọi qua hàm bọc
  (``wrapper``, D-05), là phần phân tích liên thủ tục mà nhóm có [ĐX; bài báo không nói phân tích tới mức nào];
- các loại khác giữ ``nodeType`` (``VariableDeclarationStatement``, ``IfStatement``, ``ForStatement``, ...), kể cả
  khi trong câu lệnh có lời gọi ra ngoài, đúng như câu chữ của bài báo [TL tr. 6].

Danh sách loại cố định (``STMT_TYPES``), không học từ dữ liệu, nên không phụ thuộc tập train. Đổi danh sách thì phải
tăng ``STMT_TYPES_VERSION``: checkpoint ghi phiên bản này và từ chối nạp khi khác.

**Khối lặp** cho ``v_loop`` [TL tr. 7: mọi nút trong một khối lặp nối tới ``v_loop`` của khối đó]. Graph-v1 không
ghi phạm vi cú pháp của vòng lặp, nên suy ra từ CFG [ĐX]:

1. tìm vòng lặp tự nhiên: cạnh ngược là cạnh ``u → h`` mà ``h`` trội (dominate) ``u`` tính từ ENTRY; ``h`` là đầu
   vòng lặp (nút phần đầu của ``while``/``for``; câu lệnh đầu của thân với ``do-while``);
2. khối lặp gồm ``h`` và mọi nút bị ``h`` trội có mã nằm trước nút ra khỏi vòng lặp (đích của cạnh ``false`` từ nút
   điều kiện của vòng lặp). Nút được đánh số theo thứ tự byte của mã nguồn (code-graph-spec mục 2.3), nên câu lệnh
   trong thân có mã liền sau đầu vòng lặp; nhờ đó khối lặp gồm cả ``return``/``break`` và các câu lệnh đứng trước
   chúng trong thân (ví dụ ``if (x) { a.call(); return; }``), là những nút vòng lặp tự nhiên bỏ sót;
3. vòng lặp không có cạnh ``false`` (``for (;;)``) thì nút ra khỏi vòng lặp là đích ``break`` xa nhất; không có
   cả ``break`` thì lấy mọi nút bị ``h`` trội.

Mọi nút phần đầu ``while``/``for`` đến được đều là đầu vòng lặp, kể cả khi thân luôn ``break``/``return`` nên CFG
không có cạnh ngược.

Vòng lặp lồng nhau: nút của vòng trong thuộc cả vòng ngoài. Mã chết (``unreachable``) không có dominator nên không
thuộc khối lặp nào [ĐX].
"""

from __future__ import annotations

from typing import Any, Sequence

STMT_TYPES_VERSION = "stmt-types-v1"
STMT_TYPES: tuple[str, ...] = (
    "<UNK>",
    # nút ảo của graph-v1 và hai loại nút ảo của bài báo
    "ENTRY", "EXIT", "v_fun", "v_loop",
    # câu lệnh (kind của graph-v1)
    "VariableDeclarationStatement", "Return", "EmitStatement", "RevertStatement", "Throw", "Break", "Continue",
    "InlineAssembly", "IfStatement", "WhileStatement", "DoWhileStatement", "ForStatement", "TryStatement",
    "PlaceholderStatement", "ExpressionStatement",
    # biểu thức trong ExpressionStatement; hai loại đầu tách theo bài báo
    "State Assignment", "Memory Assignment", "External FunctionCall", "Internal FunctionCall",
    "UnaryOperation", "BinaryOperation", "Conditional", "TupleExpression", "IndexAccess", "IndexRangeAccess",
    "MemberAccess", "Identifier", "Literal", "NewExpression", "ElementaryTypeNameExpression", "FunctionCallOptions",
)
STMT_TYPE_ID = {t: i for i, t in enumerate(STMT_TYPES)}
V_FUN = STMT_TYPE_ID["v_fun"]
V_LOOP = STMT_TYPE_ID["v_loop"]


def statement_type(node: dict[str, Any]) -> str:
    """Loại câu lệnh của một nút ``graph-v1`` (tên trong ``STMT_TYPES``)."""
    kind = node["kind"]
    if kind != "ExpressionStatement":
        return kind if kind in STMT_TYPE_ID else "<UNK>"
    types = node["ast"]["types"]
    expr = types[1] if len(types) > 1 else "ExpressionStatement"
    if expr == "Assignment":
        return "State Assignment" if node.get("writes_state") else "Memory Assignment"
    if expr == "FunctionCall":
        return "External FunctionCall" if node.get("call_kind") is not None else "Internal FunctionCall"
    return expr if expr in STMT_TYPE_ID else "<UNK>"


def statement_type_ids(nodes: Sequence[dict[str, Any]]) -> list[int]:
    return [STMT_TYPE_ID[statement_type(n)] for n in nodes]


def _dominators(n: int, succ: list[list[int]], pred: list[list[int]], entry: int = 0) -> list[int | None]:
    """Tập dominator (bitmask) của từng nút đến được từ ``entry``; ``None`` với nút không đến được."""
    order: list[int] = []  # thứ tự sau (postorder) của DFS từ entry
    seen = [False] * n
    stack: list[tuple[int, int]] = [(entry, 0)]
    seen[entry] = True
    while stack:
        v, k = stack[-1]
        if k < len(succ[v]):
            stack[-1] = (v, k + 1)
            w = succ[v][k]
            if not seen[w]:
                seen[w] = True
                stack.append((w, 0))
        else:
            stack.pop()
            order.append(v)
    rpo = order[::-1]
    full = (1 << n) - 1
    dom: list[int | None] = [None] * n
    for v in rpo:
        dom[v] = full
    dom[entry] = 1 << entry
    changed = True
    while changed:
        changed = False
        for v in rpo:
            if v == entry:
                continue
            acc = full
            for p in pred[v]:
                if dom[p] is not None:
                    acc &= dom[p]
            new = acc | (1 << v)
            if new != dom[v]:
                dom[v] = new
                changed = True
    return dom


LOOP_HEADERS = ("WhileStatement", "ForStatement")


def loop_blocks(nodes: Sequence[dict[str, Any]], edges: Sequence[Sequence[Any]]) -> list[list[int]]:
    """Khối lặp: mỗi phần tử là danh sách nút (tăng dần) của một vòng lặp, theo thứ tự nút đầu vòng lặp."""
    num_nodes = len(nodes)
    if num_nodes == 0:
        return []
    kinds = [n["kind"] for n in nodes]
    succ: list[list[int]] = [[] for _ in range(num_nodes)]
    pred: list[list[int]] = [[] for _ in range(num_nodes)]
    false_to: dict[int, list[int]] = {}
    break_edges: list[tuple[int, int]] = []
    for e in edges:
        s, d = int(e[0]), int(e[1])
        succ[s].append(d)
        pred[d].append(s)
        if e[2] == "false":
            false_to.setdefault(s, []).append(d)
        elif e[2] == "break":
            break_edges.append((s, d))
    dom = _dominators(num_nodes, succ, pred)
    tails: dict[int, list[int]] = {}
    for s in range(num_nodes):
        if dom[s] is None:
            continue
        for d in succ[s]:
            if (dom[s] >> d) & 1:  # d trội s: cạnh ngược s → d, d là đầu vòng lặp
                tails.setdefault(d, []).append(s)
    # đầu vòng lặp: đích của cạnh ngược, và mọi nút phần đầu while/for đến được (kể cả khi thân luôn break/return
    # nên không có cạnh ngược)
    heads = sorted(set(tails) | {v for v in range(num_nodes) if kinds[v] in LOOP_HEADERS and dom[v] is not None})
    exit_id = num_nodes - 1
    blocks = []
    for head in heads:
        natural = {head}
        stack = [t for t in tails.get(head, []) if t != head]
        natural.update(stack)
        while stack:
            v = stack.pop()
            for p in pred[v]:
                if p not in natural:
                    natural.add(p)
                    stack.append(p)
        # nút điều kiện: chính đầu vòng lặp (while/for), hoặc nút do-while có cạnh ngược về đầu vòng lặp
        conds = ([head] if kinds[head] in LOOP_HEADERS
                 else [t for t in tails.get(head, []) if kinds[t] == "DoWhileStatement"])
        exits = [d for c in conds for d in false_to.get(c, [])]
        if exits:
            after = [d for d in exits if d > head]
            bound = min(after) if after else exit_id
        else:  # for (;;): ra khỏi vòng lặp chỉ bằng break; break của vòng trong nhảy tới nút còn trong thân
            breaks = [d for s, d in break_edges if d > head and dom[s] is not None and (dom[s] >> head) & 1]
            bound = max(breaks) if breaks else exit_id
        body = natural | {v for v in range(head + 1, bound)
                          if v != exit_id and dom[v] is not None and (dom[v] >> head) & 1}
        blocks.append(sorted(body))
    return blocks


def virtual_layout(graph: dict[str, Any]) -> tuple[list[int], list[int], list[int], list[int]]:
    """(loại câu lệnh của từng nút, loại của từng nút ảo, nút nguồn, nút ảo đích) cho một đồ thị ``graph-v1``.

    Nút ảo đánh số cục bộ ``0 … V-1``: ``0`` là ``v_fun`` (mọi nút CFG nối tới, kể cả ENTRY/EXIT [TL tr. 7]), sau đó
    một ``v_loop`` cho mỗi khối lặp (mọi nút trong khối nối tới). Cạnh đi **từ nút CFG tới nút ảo** đúng như bài báo;
    mô hình quyết định có dùng thêm chiều ngược hay không (``edge_direction``)."""
    nodes = graph["nodes"]
    n = len(nodes)
    types = statement_type_ids(nodes)
    loops = loop_blocks(nodes, graph["edges"])
    vtypes = [V_FUN] + [V_LOOP] * len(loops)
    src = list(range(n))
    dst = [0] * n
    for k, block in enumerate(loops, start=1):
        src += block
        dst += [k] * len(block)
    return types, vtypes, src, dst
