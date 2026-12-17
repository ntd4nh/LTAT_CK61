"""Chuyển đồ thị ``graph-v1`` (và ``graph-v2`` của X-05) thành tensor PyTorch Geometric (việc G-05).

Mỗi đồ thị (một hàm) thành một ``CodeGraphData``. Có hai lớp nút:

- **nút câu lệnh** (N nút, gồm ENTRY/EXIT), là nút của ``edge_index`` và của bộ phân loại;
- **nút cây** (T nút), là mọi nút của các cây AST con, ghép liền nhau theo thứ tự ``id`` của nút câu lệnh.

| Thuộc tính | Kích thước | Nghĩa |
| --- | --- | --- |
| ``x_type``, ``x_value`` | [T] | chỉ số token ``types``/``values`` trong từ vựng (G-05, ``vocab.py``) |
| ``tree_edge_index`` | [2, T − N] | cạnh con → cha của cây: hàng 0 là nút con, hàng 1 là nút cha (chỉ số nút cây) |
| ``tree_height`` | [T] | độ cao: lá = 0, cha = 1 + max(con). Tree-LSTM (M-01) xử lý theo tầng độ cao tăng dần |
| ``tree_owner`` | [T] | nút câu lệnh sở hữu nút cây |
| ``tree_root`` | [N] | nút cây gốc của mỗi nút câu lệnh |
| ``edge_index``, ``edge_type`` | [2, E], [E] | cạnh CFG có hướng và loại cạnh (chỉ số trong ``EDGE_TYPES``); M-02 tự thêm cạnh ngược |
| ``y`` | [N] | nhãn 0/1; −1 với nút ảo |
| ``stmt_mask`` | [N] | ``True`` với nút câu lệnh thật (không ảo) |
| ``has_call`` | [N] | ``True`` khi ``call_kind`` khác null (tập ứng viên, P-04 mục 7.2) |
| ``stmt_type`` | [N] | loại câu lệnh (chỉ số trong ``stmt_types.STMT_TYPES``), cho attention theo loại câu lệnh |
| ``virt_type`` | [V] | loại của nút ảo bài báo: ``v_fun`` (luôn có, chỉ số cục bộ 0) rồi một ``v_loop`` mỗi khối lặp |
| ``virt_src``, ``virt_dst`` | [M], [M] | cạnh nút câu lệnh → nút ảo (``stmt_types.virtual_layout``) |
| ``graph_id`` | chuỗi | khóa để ghép lại với dự đoán (M-04) |

Nút ảo ``v_fun``, ``v_loop`` **không** là nút câu lệnh: không có nhãn, không vào hàm mất mát, chỉ số hay tệp dự
đoán. Mô hình theo bài báo tự ghép chúng sau N nút câu lệnh của batch; mô hình cũ (``arch`` legacy) bỏ qua chúng.
``tensor-v2`` = ``tensor-v1`` cộng bốn thuộc tính trên.

``tensor-v3`` (X-05) là định dạng của đồ thị ``graph-v2``: ``tensor-v2`` cộng ``data_edge_index`` [2, D], các cạnh
def-use chưa có trong CFG theo chiều nào (D' của def-use-spec.md mục 8.1, ``defuse.extra_data_edges``). Đồ thị
``graph-v1`` vẫn cho đúng ``tensor-v2`` như trước.

Khi gộp batch (``collate``), PyG cộng độ dời cho từng loại chỉ số: chỉ số nút cây (``tree_edge_index``,
``tree_root``) dời theo **số nút cây**, chỉ số nút câu lệnh (``edge_index``, ``tree_owner``) dời theo **số nút câu
lệnh**; ``virt_src`` dời theo số nút câu lệnh, ``virt_dst`` theo số nút ảo. Test so batch với từng đồ thị riêng
để chắc độ dời đúng.

Dùng (trong ``implement/``)::

    python -m sbpvd.features.vocab --graphs data/mock/graphs.jsonl --split train --out data/mock/vocab.json
    python -m sbpvd.features.tensorize --graphs data/mock/graphs.jsonl --vocab data/mock/vocab.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

import torch
from torch_geometric.data import Batch, Data

from sbpvd.features.stmt_types import STMT_TYPES_VERSION, virtual_layout
from sbpvd.features.vocab import Vocabs
from sbpvd.graph.defuse import extra_data_edges

ROOT = Path(__file__).resolve().parents[3]
EDGE_TYPES = ("seq", "true", "false", "loop_back", "break", "continue", "return", "revert")
EDGE_TYPE_ID = {t: i for i, t in enumerate(EDGE_TYPES)}
TENSOR_FORMAT = "tensor-v2"  # đồ thị graph-v1
TENSOR_FORMAT_V3 = "tensor-v3"  # đồ thị graph-v2 (X-05)
TENSOR_FORMATS = {"graph-v1": TENSOR_FORMAT, "graph-v2": TENSOR_FORMAT_V3}
DEFAULT_CACHE = "data/cache/tensors"


class TensorizeError(ValueError):
    """Đồ thị không đúng dạng mong đợi (đã qua validator S-02 thì không gặp)."""


class CodeGraphData(Data):
    """``Data`` của PyG, biết cách dời chỉ số của cây khi gộp batch."""

    def __inc__(self, key: str, value: Any, *args: Any, **kwargs: Any) -> Any:
        if key in ("tree_edge_index", "tree_root"):
            return self.x_type.size(0)
        if key in ("tree_owner", "virt_src"):
            return self.num_nodes
        if key == "virt_dst":
            return self.virt_type.size(0)
        return super().__inc__(key, value, *args, **kwargs)


def tree_heights(parent: Sequence[int]) -> list[int]:
    """Độ cao từng nút của một cây duyệt trước (``parent[i] < i``, gốc có ``-1``)."""
    heights = [0] * len(parent)
    for i in range(len(parent) - 1, -1, -1):
        p = parent[i]
        if p >= 0:
            if p >= i:
                raise TensorizeError(f"cây không ở dạng duyệt trước: parent[{i}] = {p}")
            heights[p] = max(heights[p], heights[i] + 1)
    return heights


def graph_to_data(graph: dict[str, Any], vocabs: Vocabs) -> CodeGraphData:
    """Một đồ thị ``graph-v1`` (``tensor-v2``) hoặc ``graph-v2`` (``tensor-v3``) thành một ``CodeGraphData``."""
    version = graph.get("schema_version", "graph-v1")
    if version not in TENSOR_FORMATS:
        raise TensorizeError(f"{graph.get('graph_id')}: schema {version!r} không thuộc {sorted(TENSOR_FORMATS)}")
    nodes = graph["nodes"]
    if [n["id"] for n in nodes] != list(range(len(nodes))):
        raise TensorizeError(f"{graph.get('graph_id')}: id nút phải liên tục từ 0")
    x_type: list[int] = []
    x_value: list[int] = []
    owner: list[int] = []
    height: list[int] = []
    child: list[int] = []
    parent: list[int] = []
    roots: list[int] = []
    for node in nodes:
        ast = node["ast"]
        types, values, par = ast["types"], ast["values"], ast["parent"]
        if not (len(types) == len(values) == len(par)) or not types or par[0] != -1:
            raise TensorizeError(f"{graph.get('graph_id')}: cây của nút {node['id']} không hợp lệ")
        offset = len(x_type)
        roots.append(offset)
        x_type += [vocabs.types.encode(t) for t in types]
        x_value += [vocabs.values.encode(v) for v in values]
        owner += [node["id"]] * len(types)
        height += tree_heights(par)
        for j, p in enumerate(par):
            if p >= 0:
                child.append(offset + j)
                parent.append(offset + p)
    edges = graph["edges"]
    stmt_type, virt_type, virt_src, virt_dst = virtual_layout(graph)
    data = CodeGraphData(
        x_type=torch.tensor(x_type, dtype=torch.long),
        x_value=torch.tensor(x_value, dtype=torch.long),
        tree_edge_index=torch.tensor([child, parent], dtype=torch.long).view(2, -1),
        tree_height=torch.tensor(height, dtype=torch.long),
        tree_owner=torch.tensor(owner, dtype=torch.long),
        tree_root=torch.tensor(roots, dtype=torch.long),
        edge_index=torch.tensor([[e[0] for e in edges], [e[1] for e in edges]], dtype=torch.long).view(2, -1),
        edge_type=torch.tensor([EDGE_TYPE_ID[e[2]] for e in edges], dtype=torch.long),
        y=torch.tensor([n["label"] for n in nodes], dtype=torch.long),
        stmt_mask=torch.tensor([not n["virtual"] for n in nodes], dtype=torch.bool),
        has_call=torch.tensor([n["call_kind"] is not None for n in nodes], dtype=torch.bool),
        stmt_type=torch.tensor(stmt_type, dtype=torch.long),
        virt_type=torch.tensor(virt_type, dtype=torch.long),
        virt_src=torch.tensor(virt_src, dtype=torch.long),
        virt_dst=torch.tensor(virt_dst, dtype=torch.long),
        num_nodes=len(nodes),
    )
    if version == "graph-v2":
        extra = extra_data_edges(graph)
        data.data_edge_index = torch.tensor([[d for d, _ in extra], [u for _, u in extra]], dtype=torch.long).view(2, -1)
    data.graph_id = graph["graph_id"]
    return data


def tensorize(graphs: Iterable[dict[str, Any]], vocabs: Vocabs) -> list[CodeGraphData]:
    return [graph_to_data(g, vocabs) for g in graphs]


def collate(items: Sequence[CodeGraphData]) -> Batch:
    """Gộp nhiều đồ thị thành một batch (PyG cộng độ dời theo ``CodeGraphData.__inc__``)."""
    return Batch.from_data_list(list(items))


# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------

def cache_key(graphs_path: str | Path, vocabs: Vocabs) -> str:
    """Khóa cache: định dạng tensor + bảng loại câu lệnh + sha256 tệp đồ thị + hash từ vựng. Đổi một thứ thì tính lại."""
    data = Path(graphs_path).read_bytes()
    digest = hashlib.sha256(data).hexdigest()[:16]
    first = next((line for line in data.splitlines() if line.strip()), b"")
    version = json.loads(first).get("schema_version", "graph-v1") if first else "graph-v1"
    return f"{TENSOR_FORMATS.get(version, TENSOR_FORMAT)}-{STMT_TYPES_VERSION}-{digest}-{vocabs.hash}"


def read_graphs(path: str | Path) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_or_tensorize(graphs_path: str | Path, vocabs: Vocabs, cache_dir: str | Path = ROOT / DEFAULT_CACHE
                      ) -> tuple[list[CodeGraphData], bool]:
    """Trả về (danh sách tensor, lấy từ cache hay không). Cache chỉ là tệp do chính hàm này ghi ra."""
    path = Path(cache_dir) / f"{cache_key(graphs_path, vocabs)}.pt"
    if path.exists():
        return torch.load(path, weights_only=False), True
    items = tensorize(read_graphs(graphs_path), vocabs)
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(items, path)
    return items, False


def summarize(items: Sequence[CodeGraphData]) -> dict[str, Any]:
    stmt = sum(int(d.stmt_mask.sum()) for d in items)
    return {
        "graphs": len(items), "statement_nodes": stmt, "tree_nodes": sum(d.x_type.size(0) for d in items),
        "edges": sum(d.edge_index.size(1) for d in items), "positive": sum(int((d.y == 1).sum()) for d in items),
        "max_tree_height": max((int(d.tree_height.max()) for d in items), default=0),
        "unk_type": sum(int((d.x_type == 1).sum()) for d in items),
        "unk_value": sum(int((d.x_value == 1).sum()) for d in items),
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Chuyển đồ thị graph-v1/graph-v2 thành tensor PyG, có cache (G-05).")
    parser.add_argument("--graphs", required=True, help="tệp .jsonl đồ thị graph-v1 hoặc graph-v2")
    parser.add_argument("--vocab", required=True, help="tệp từ vựng do sbpvd.features.vocab ghi ra")
    parser.add_argument("--cache-dir", default=DEFAULT_CACHE, help=f"thư mục cache (mặc định {DEFAULT_CACHE})")
    args = parser.parse_args(argv)
    resolve = lambda p: Path(p) if Path(p).is_absolute() else ROOT / p  # noqa: E731
    vocabs = Vocabs.load(resolve(args.vocab))
    items, cached = load_or_tensorize(resolve(args.graphs), vocabs, resolve(args.cache_dir))
    print(json.dumps({"vocab_hash": vocabs.hash, "from_cache": cached, **summarize(items)}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
