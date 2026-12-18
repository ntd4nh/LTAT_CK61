"""Đồ thị đã tensor hóa, lưu gọn cho cả một tập (sửa M-03 để huấn luyện trên ``data-v1`` vừa RAM; phục vụ E-04, I-04).

Cách cũ giữ mỗi đồ thị là một ``CodeGraphData`` của PyG (vài KB mỗi đồ thị, cộng bản ghi JSON đọc vào trước đó).
``PackedGraphs`` giữ cả tập trong vài mảng numpy nối liền (kiểu CSR) và các mảng độ dời:

| Mảng | Kích thước | Nghĩa (chỉ số **cục bộ** trong đồ thị) |
| --- | --- | --- |
| ``x_type``, ``x_value``, ``tree_height``, ``tree_owner``, ``tree_parent`` | [T] | nút cây; ``tree_parent = -1`` ở gốc |
| ``y``, ``stmt_mask``, ``has_call``, ``tree_root``, ``stmt_type`` | [N] | nút câu lệnh (gồm ENTRY/EXIT) |
| ``edge_src``, ``edge_dst``, ``edge_type`` | [E] | cạnh CFG |
| ``virt_type`` | [V] | nút ảo ``v_fun``/``v_loop`` của bài báo (``stmt_types.virtual_layout``) |
| ``virt_src``, ``virt_dst`` | [M] | cạnh nút câu lệnh → nút ảo |
| ``t_off``, ``n_off``, ``e_off``, ``v_off``, ``m_off`` | [G + 1] | độ dời của từng đồ thị trong năm nhóm mảng trên |
| ``data_src``, ``data_dst``; ``d_off`` | [D]; [G + 1] | chỉ ``packed-v3``: cạnh def-use D' (``defuse.extra_data_edges``) |

``packed-v2`` = ``packed-v1`` cộng loại câu lệnh và nút ảo (giống ``tensorize`` từ ``tensor-v2``). Đồ thị
``graph-v1`` luôn cho ``packed-v2``, đúng mảng và đúng ``digest`` như trước X-05.

``packed-v3`` (X-05, def-use-spec.md mục 8.1) là định dạng của đồ thị ``graph-v2``: ``packed-v2`` cộng ba mảng cạnh
def-use. Lô của nó có thêm ``data_edge_index`` (chỉ số nút câu lệnh, dời như ``edge_index``); mô hình chỉ dùng tensor
này khi cấu hình có ``data_edges: true``. Một tệp chỉ được chứa một phiên bản schema.

``batch(idx)`` ghép một lô bằng cách cắt đoạn của từng đồ thị rồi cộng độ dời đúng như ``Batch.from_data_list`` làm
với ``CodeGraphData`` (``tensorize.CodeGraphData.__inc__``): chỉ số nút cây dời theo số nút cây, chỉ số nút câu lệnh
dời theo số nút câu lệnh, ``virt_dst`` dời theo số nút ảo. Mọi tensor của lô **giống hệt từng phần tử và kiểu** với cách cũ, nên mô hình cho cùng logit;
``tests/test_packed.py`` kiểm tra điều này.

Đọc tệp đồ thị theo luồng (``from_file``): không giữ bản ghi JSON trong bộ nhớ, và kiểm tra split manifest (P-04 mục
5.2) ngay khi đọc. Có cache ``.npz`` theo sha256 tệp đồ thị, hash từ vựng, tập và hash split manifest.
"""

from __future__ import annotations

import hashlib
import json
from array import array
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, Sequence

import numpy as np
import torch

from sbpvd.features import tensorize as T
from sbpvd.features.stmt_types import STMT_TYPES_VERSION, virtual_layout
from sbpvd.features.vocab import Vocabs
from sbpvd.graph.defuse import extra_data_edges

FORMAT = "packed-v2"  # đồ thị graph-v1
FORMAT_V3 = "packed-v3"  # đồ thị graph-v2: thêm cạnh def-use D' (X-05)
GRAPH_SCHEMA = "graph-v1"
GRAPH_SCHEMAS = {"graph-v1": FORMAT, "graph-v2": FORMAT_V3}
DATA_ARRAYS = ("data_src", "data_dst", "d_off")


class PackError(ValueError):
    """Đồ thị không đóng gói được (sai schema, cây không hợp lệ, không thuộc đúng tập)."""


@dataclass
class PackedBatch:
    """Một lô đồ thị với đúng các thuộc tính mô hình và vòng huấn luyện dùng (như ``torch_geometric.data.Batch``)."""

    x_type: torch.Tensor
    x_value: torch.Tensor
    tree_edge_index: torch.Tensor
    tree_height: torch.Tensor
    tree_owner: torch.Tensor
    tree_root: torch.Tensor
    edge_index: torch.Tensor
    edge_type: torch.Tensor
    y: torch.Tensor
    stmt_mask: torch.Tensor
    has_call: torch.Tensor
    stmt_type: torch.Tensor
    virt_type: torch.Tensor
    virt_src: torch.Tensor
    virt_dst: torch.Tensor
    ptr: torch.Tensor
    num_nodes: int
    num_graphs: int
    data_edge_index: torch.Tensor | None = None  # chỉ lô của packed-v3

    TENSORS = ("x_type", "x_value", "tree_edge_index", "tree_height", "tree_owner", "tree_root", "edge_index",
               "edge_type", "y", "stmt_mask", "has_call", "stmt_type", "virt_type", "virt_src", "virt_dst", "ptr")

    def to(self, device: str | torch.device) -> "PackedBatch":
        moved = {k: getattr(self, k).to(device) for k in self.TENSORS}
        de = None if self.data_edge_index is None else self.data_edge_index.to(device)
        return PackedBatch(**moved, num_nodes=self.num_nodes, num_graphs=self.num_graphs, data_edge_index=de)


@dataclass
class PackedGraphs:
    x_type: np.ndarray
    x_value: np.ndarray
    tree_height: np.ndarray
    tree_owner: np.ndarray
    tree_parent: np.ndarray
    y: np.ndarray
    stmt_mask: np.ndarray
    has_call: np.ndarray
    tree_root: np.ndarray
    stmt_type: np.ndarray
    edge_src: np.ndarray
    edge_dst: np.ndarray
    edge_type: np.ndarray
    virt_type: np.ndarray
    virt_src: np.ndarray
    virt_dst: np.ndarray
    t_off: np.ndarray
    n_off: np.ndarray
    e_off: np.ndarray
    v_off: np.ndarray
    m_off: np.ndarray
    contract_idx: np.ndarray
    contract_keys: list[tuple[str, str]]
    graph_ids: list[str]
    meta: dict[str, Any] = field(default_factory=dict)
    data_src: np.ndarray | None = None  # ba mảng của packed-v3; None ở packed-v2
    data_dst: np.ndarray | None = None
    d_off: np.ndarray | None = None

    ARRAYS = ("x_type", "x_value", "tree_height", "tree_owner", "tree_parent", "y", "stmt_mask", "has_call",
              "tree_root", "stmt_type", "edge_src", "edge_dst", "edge_type", "virt_type", "virt_src", "virt_dst",
              "t_off", "n_off", "e_off", "v_off", "m_off", "contract_idx")

    # -- kích thước ------------------------------------------------------------------------------

    def __len__(self) -> int:
        return len(self.t_off) - 1

    @property
    def contracts(self) -> list[tuple[str, str]]:
        """(file_path, contract) của từng đồ thị, theo thứ tự."""
        return [self.contract_keys[i] for i in self.contract_idx.tolist()]

    @property
    def format(self) -> str:
        return FORMAT if self.d_off is None else FORMAT_V3

    @property
    def has_data_edges(self) -> bool:
        return self.d_off is not None

    def arrays(self) -> tuple[str, ...]:
        """Tên các mảng có mặt: ``ARRAYS``, cộng ``DATA_ARRAYS`` với ``packed-v3``."""
        return self.ARRAYS + (DATA_ARRAYS if self.has_data_edges else ())

    def nbytes(self) -> int:
        return int(sum(getattr(self, k).nbytes for k in self.arrays()))

    def digest(self) -> str:
        """sha256 của toàn bộ nội dung (mảng, khóa hợp đồng, id đồ thị): dấu vân tay dữ liệu cho việc chạy tiếp.
        Với ``packed-v2`` giá trị không đổi so với trước X-05."""
        h = hashlib.sha256(self.format.encode())
        for k in self.arrays():
            a = np.ascontiguousarray(getattr(self, k))
            h.update(f"{k}:{a.dtype}:{a.size};".encode())
            h.update(memoryview(a).cast("B"))
        h.update(json.dumps([self.contract_keys, self.graph_ids], ensure_ascii=False).encode("utf-8"))
        return h.hexdigest()

    def node_slice(self, i: int) -> slice:
        return slice(int(self.n_off[i]), int(self.n_off[i + 1]))

    # -- đếm nhãn (P-04 mục 4.1) ---------------------------------------------------------------

    def count_labels(self) -> tuple[int, int]:
        y = self.y[self.stmt_mask.astype(bool)]  # mảng int8 phải đổi sang bool, nếu không numpy hiểu là chỉ số
        return int((y == 1).sum()), int((y == 0).sum())

    # -- ghép lô ----------------------------------------------------------------------------------

    def batch(self, idx: Sequence[int]) -> PackedBatch:
        idx = np.asarray(idx, dtype=np.int64)
        t0, t1 = self.t_off[idx], self.t_off[idx + 1]
        n0, n1 = self.n_off[idx], self.n_off[idx + 1]
        e0, e1 = self.e_off[idx], self.e_off[idx + 1]
        v0, v1 = self.v_off[idx], self.v_off[idx + 1]
        m0, m1 = self.m_off[idx], self.m_off[idx + 1]
        tc, nc, ec, vc, mc = t1 - t0, n1 - n0, e1 - e0, v1 - v0, m1 - m0
        t_shift = np.concatenate([[0], np.cumsum(tc)[:-1]]).astype(np.int64)
        n_shift = np.concatenate([[0], np.cumsum(nc)[:-1]]).astype(np.int64)
        v_shift = np.concatenate([[0], np.cumsum(vc)[:-1]]).astype(np.int64)

        def take(arr: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
            return np.concatenate([arr[x:y] for x, y in zip(a.tolist(), b.tolist())]) if len(a) else arr[:0]

        tree_parent = take(self.tree_parent, t0, t1).astype(np.int64)
        t_rep = np.repeat(t_shift, tc)
        child = np.flatnonzero(tree_parent >= 0)
        parent = tree_parent[child] + t_rep[child]
        ei = np.stack([take(self.edge_src, e0, e1).astype(np.int64) + np.repeat(n_shift, ec),
                       take(self.edge_dst, e0, e1).astype(np.int64) + np.repeat(n_shift, ec)])
        long = lambda a: torch.from_numpy(np.ascontiguousarray(a, dtype=np.int64))  # noqa: E731
        de = None
        if self.has_data_edges:
            d0, d1 = self.d_off[idx], self.d_off[idx + 1]
            dc = d1 - d0
            de = long(np.stack([take(self.data_src, d0, d1).astype(np.int64) + np.repeat(n_shift, dc),
                                take(self.data_dst, d0, d1).astype(np.int64) + np.repeat(n_shift, dc)]).reshape(2, -1))
        return PackedBatch(
            x_type=long(take(self.x_type, t0, t1)),
            x_value=long(take(self.x_value, t0, t1)),
            tree_edge_index=long(np.stack([child, parent]).reshape(2, -1)),
            tree_height=long(take(self.tree_height, t0, t1)),
            tree_owner=long(take(self.tree_owner, t0, t1).astype(np.int64) + np.repeat(n_shift, tc)),
            tree_root=long(take(self.tree_root, n0, n1).astype(np.int64) + np.repeat(t_shift, nc)),
            edge_index=long(ei.reshape(2, -1)),
            edge_type=long(take(self.edge_type, e0, e1)),
            y=long(take(self.y, n0, n1)),
            stmt_mask=torch.from_numpy(take(self.stmt_mask, n0, n1).astype(bool)),
            has_call=torch.from_numpy(take(self.has_call, n0, n1).astype(bool)),
            stmt_type=long(take(self.stmt_type, n0, n1)),
            virt_type=long(take(self.virt_type, v0, v1)),
            virt_src=long(take(self.virt_src, m0, m1).astype(np.int64) + np.repeat(n_shift, mc)),
            virt_dst=long(take(self.virt_dst, m0, m1).astype(np.int64) + np.repeat(v_shift, mc)),
            ptr=long(np.concatenate([[0], np.cumsum(nc)])),
            num_nodes=int(nc.sum()),
            num_graphs=len(idx),
            data_edge_index=de,
        )

    def batches(self, batch_size: int, order: Sequence[int] | None = None) -> Iterator[PackedBatch]:
        idx = list(order) if order is not None else list(range(len(self)))
        for i in range(0, len(idx), batch_size):
            yield self.batch(idx[i:i + batch_size])

    # -- dựng ------------------------------------------------------------------------------------

    @classmethod
    def from_graphs(cls, graphs: Iterable[dict[str, Any]], vocabs: Vocabs, *,
                    check: Callable[[dict[str, Any]], None] | None = None, meta: dict[str, Any] | None = None
                    ) -> "PackedGraphs":
        """Đóng gói theo luồng. ``check(g)`` (nếu có) được gọi với từng đồ thị trước khi đóng gói (kiểm tra split).

        Mọi đồ thị phải cùng một schema: ``graph-v1`` cho ``packed-v2``, ``graph-v2`` cho ``packed-v3``."""
        b = {k: array("i") for k in ("x_type", "x_value", "tree_height", "tree_owner", "tree_parent", "tree_root",
                                     "edge_src", "edge_dst", "virt_src", "virt_dst", "data_src", "data_dst")}
        y, mask, call, etype, stype, vtype = array("b"), array("b"), array("b"), array("b"), array("b"), array("b")
        t_off, n_off, e_off, cidx = array("q", [0]), array("q", [0]), array("q", [0]), array("i")
        v_off, m_off, d_off = array("q", [0]), array("q", [0]), array("q", [0])
        keys: dict[tuple[str, str], int] = {}
        gids: list[str] = []
        schema: str | None = None
        vulns: set[str] = set()
        enc_t, enc_v = vocabs.types.encode, vocabs.values.encode
        for g in graphs:
            version = g.get("schema_version", GRAPH_SCHEMA)
            if version not in GRAPH_SCHEMAS:
                raise PackError(f"đồ thị {g.get('graph_id')}: schema {version!r}, mô hình chỉ nhận "
                                f"{sorted(GRAPH_SCHEMAS)}")
            if schema is None:
                schema = version
            elif version != schema:
                raise PackError(f"đồ thị {g.get('graph_id')}: schema {version!r} lẫn với {schema!r} trong cùng một tệp")
            if version == "graph-v2":
                if "vulnerability" not in g:
                    raise PackError(f"đồ thị {g.get('graph_id')}: graph-v2 thiếu trường vulnerability")
                vulns.add(g["vulnerability"])
                if len(vulns) > 1:
                    raise PackError(f"đồ thị {g.get('graph_id')}: lẫn nhiều loại lỗ hổng {sorted(vulns)}")
                extra = extra_data_edges(g)
                b["data_src"].extend(d for d, _ in extra)
                b["data_dst"].extend(u for _, u in extra)
                d_off.append(d_off[-1] + len(extra))
            if check is not None:
                check(g)
            nodes = g["nodes"]
            if [n["id"] for n in nodes] != list(range(len(nodes))):
                raise PackError(f"{g.get('graph_id')}: id nút phải liên tục từ 0")
            local = 0
            for node in nodes:
                ast = node["ast"]
                types, values, par = ast["types"], ast["values"], ast["parent"]
                if not (len(types) == len(values) == len(par)) or not types or par[0] != -1:
                    raise PackError(f"{g.get('graph_id')}: cây của nút {node['id']} không hợp lệ")
                b["tree_root"].append(local)
                b["x_type"].extend(enc_t(t) for t in types)
                b["x_value"].extend(enc_v(v) for v in values)
                b["tree_owner"].extend([node["id"]] * len(types))
                try:
                    b["tree_height"].extend(T.tree_heights(par))
                except T.TensorizeError as exc:
                    raise PackError(f"{g.get('graph_id')}: {exc}") from exc
                b["tree_parent"].extend(local + p if p >= 0 else -1 for p in par)
                local += len(types)
                y.append(node["label"])
                mask.append(0 if node["virtual"] else 1)
                call.append(0 if node["call_kind"] is None else 1)
            for s, d, kind in g["edges"]:
                b["edge_src"].append(s)
                b["edge_dst"].append(d)
                etype.append(T.EDGE_TYPE_ID[kind])
            st, vt, vs, vd = virtual_layout(g)
            stype.extend(st)
            vtype.extend(vt)
            b["virt_src"].extend(vs)
            b["virt_dst"].extend(vd)
            t_off.append(t_off[-1] + local)
            n_off.append(n_off[-1] + len(nodes))
            e_off.append(e_off[-1] + len(g["edges"]))
            v_off.append(v_off[-1] + len(vt))
            m_off.append(m_off[-1] + len(vs))
            key = (g["file_path"], g["contract"])
            cidx.append(keys.setdefault(key, len(keys)))
            gids.append(g["graph_id"])
        if len(gids) == 0:
            raise PackError("không có đồ thị nào")
        arr = lambda a, dt: np.frombuffer(a, dtype=dt).copy() if len(a) else np.zeros(0, dt)  # noqa: E731
        v3 = schema == "graph-v2"
        extra_meta: dict[str, Any] = {"graph_schema": schema, "vulnerability": vulns.pop()} if v3 else {}
        return cls(
            x_type=arr(b["x_type"], np.int32), x_value=arr(b["x_value"], np.int32),
            tree_height=arr(b["tree_height"], np.int32), tree_owner=arr(b["tree_owner"], np.int32),
            tree_parent=arr(b["tree_parent"], np.int32), y=arr(y, np.int8), stmt_mask=arr(mask, np.int8),
            has_call=arr(call, np.int8), tree_root=arr(b["tree_root"], np.int32), stmt_type=arr(stype, np.int8),
            edge_src=arr(b["edge_src"], np.int32), edge_dst=arr(b["edge_dst"], np.int32), edge_type=arr(etype, np.int8),
            virt_type=arr(vtype, np.int8), virt_src=arr(b["virt_src"], np.int32), virt_dst=arr(b["virt_dst"], np.int32),
            t_off=arr(t_off, np.int64), n_off=arr(n_off, np.int64), e_off=arr(e_off, np.int64),
            v_off=arr(v_off, np.int64), m_off=arr(m_off, np.int64), contract_idx=arr(cidx, np.int32),
            contract_keys=list(keys), graph_ids=gids, meta={**(meta or {}), "format": GRAPH_SCHEMAS[schema],
                                                            "stmt_types": STMT_TYPES_VERSION,
                                                            "vocab_hash": vocabs.hash, "graphs": len(gids),
                                                            **extra_meta},
            data_src=arr(b["data_src"], np.int32) if v3 else None, data_dst=arr(b["data_dst"], np.int32) if v3 else None,
            d_off=arr(d_off, np.int64) if v3 else None)

    @classmethod
    def from_file(cls, path: str | Path, vocabs: Vocabs, *, split: str | None = None,
                  manifest: dict[str, str] | None = None, manifest_hash: str | None = None,
                  cache_dir: str | Path | None = None, log: Callable[[str], None] | None = None) -> "PackedGraphs":
        """Đọc tệp đồ thị theo luồng và đóng gói. Có ``manifest`` thì mọi đồ thị phải thuộc ``split`` (P-04 mục 5.2).

        ``cache_dir``: lưu/nạp bản đóng gói ``.npz``; khóa gồm định dạng, bảng loại câu lệnh, sha256 tệp, hash từ vựng,
        tập và hash manifest."""
        path = Path(path)
        file_hash = sha256_file(path)
        meta = {"source": path.name, "source_sha256": file_hash, "split": split, "manifest_hash": manifest_hash,
                "split_check": "manifest" if manifest is not None else "skipped"}
        cache = None
        if cache_dir is not None:
            fmt = GRAPH_SCHEMAS.get(peek_schema(path), FORMAT)
            key = hashlib.sha256(json.dumps([fmt, STMT_TYPES_VERSION, file_hash, vocabs.hash, split,
                                             manifest_hash]).encode()).hexdigest()
            cache = Path(cache_dir) / f"{fmt}-{key[:24]}.npz"
            if cache.exists():
                if log:
                    log(f"nạp bản đóng gói từ cache {cache.name}")
                return cls.load(cache)
        check = None
        if manifest is not None:
            if split not in ("train", "val"):
                from sbpvd.train.train import SplitLeakError

                raise SplitLeakError(f"mã huấn luyện chỉ đọc train và val, không đọc {split!r}")
            check = _split_checker(split, manifest)
        packed = cls.from_graphs(iter_jsonl(path), vocabs, check=check, meta=meta)
        if cache is not None:
            packed.save(cache)
        return packed

    # -- lưu, nạp ---------------------------------------------------------------------------------

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.stem + ".tmp.npz")
        extra = json.dumps({"meta": self.meta, "contract_keys": self.contract_keys, "graph_ids": self.graph_ids},
                           ensure_ascii=False)
        np.savez(tmp, **{k: getattr(self, k) for k in self.arrays()},
                 _extra=np.frombuffer(extra.encode("utf-8"), dtype=np.uint8))
        tmp.replace(path)
        return path

    @classmethod
    def load(cls, path: str | Path) -> "PackedGraphs":
        with np.load(path, allow_pickle=False) as z:
            extra = json.loads(bytes(z["_extra"]).decode("utf-8"))
            fmt = extra["meta"].get("format")
            if fmt not in (FORMAT, FORMAT_V3) or extra["meta"].get("stmt_types") != STMT_TYPES_VERSION:
                raise PackError(f"{path}: không phải bản đóng gói {FORMAT}/{FORMAT_V3} với {STMT_TYPES_VERSION}")
            names = cls.ARRAYS + (DATA_ARRAYS if fmt == FORMAT_V3 else ())
            arrays = {k: z[k] for k in names}
        return cls(**arrays, contract_keys=[tuple(k) for k in extra["contract_keys"]], graph_ids=extra["graph_ids"],
                   meta=extra["meta"])


def _split_checker(expected: str, manifest: dict[str, str]) -> Callable[[dict[str, Any]], None]:
    from sbpvd.train.train import SplitLeakError

    def check(g: dict[str, Any]) -> None:
        sid = g.get("sample_id") or g["graph_id"]
        actual = manifest.get(sid)
        if actual is None:
            raise SplitLeakError(f"đồ thị {g['graph_id']} (sample_id {sid}) không có trong split manifest")
        if actual != expected:
            raise SplitLeakError(f"đồ thị {g['graph_id']} thuộc tập {actual!r} theo split manifest, "
                                 f"không được đưa vào {expected!r}")
    return check


def peek_schema(path: str | Path) -> str | None:
    """``schema_version`` của dòng đầu tiên (không đọc cả tệp)."""
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                return json.loads(line).get("schema_version", GRAPH_SCHEMA)
    return None


def iter_jsonl(path: str | Path) -> Iterator[dict[str, Any]]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
