"""SS-GNN và hai biến thể B2, B3 (việc M-02; viết lại theo toàn văn bài báo ở E-04). Đặc tả: P-04 mục 3.

Có hai kiến trúc, chọn bằng khóa ``arch`` của phần ``model``:

**``arch: paper``** (mặc định của ``configs/model/{ssgnn,b2,b3}.yaml``), theo bài báo [TL tr. 7–8, Eq. 1–6]::

    x_j       = E_type[types_j] + E_value[values_j]                                    (d_x = 100 [TL tr. 9])
    h_v^syn   = Tree-LSTM child-sum (cây AST con của v), lấy ở gốc                     (Eq. 2; d_h = 64 [TL tr. 9])
    t_v       = E_stmt[loại câu lệnh của v]                                             (stmt_types.py [TL tr. 6])
    h^(0)     = [h^syn của N nút câu lệnh ; 0 cho V nút ảo v_fun, v_loop]              ("no contents" [TL tr. 7])
    h_i^(l+1) = Σ_{j ∈ N(i)} φ^(l)_ij · ReLU(W^(l) h_j^(l))                             (Eq. 1)
    φ^(l)_ij  = (1/K) Σ_k softmax_{j ∈ N(i)} LeakyReLU(a_k^T [U_k t_i | U_k t_j])       (Eq. 4–5)
    h^sem     = h^(L) của N nút câu lệnh
    logit_v   = MLP([h_v^syn | h_v^sem])                                                (Eq. 6)

- ``N(i)``: cạnh CFG, cạnh nút → ``v_fun``/``v_loop`` (``tensorize``), và một vòng tự thân [ĐX]. Bài báo cho cạnh
  có hướng và cạnh tới nút ảo chỉ đi vào nút ảo; với một lớp như Eq. 1 thì nút câu lệnh không bao giờ nhận được gì
  từ ``v_fun``. ``edge_direction: both`` (mặc định [ĐX]) thêm chiều ngược để nút ảo gom rồi trả ngữ cảnh hàm/vòng
  lặp về nút câu lệnh sau ≥ 2 lớp; ``forward`` giữ đúng chiều của bài báo.
- ``U_k`` tách khỏi ``W`` của Eq. 1 vì hai ma trận nhận vector khác cỡ (bài báo dùng chung ký hiệu ``W``) [ĐX].
  ``K`` (``heads``), ``L`` (``num_layers``), ReLU cho δ, cấu trúc MLP là lựa chọn của nhóm [ĐX].
- **B2** (``variant: b2``): thay Tree-LSTM bằng ``h^syn = W_p · mean_j x_j``; phần còn lại giữ nguyên. Bỏ đúng
  thành phần cú pháp dạng cây.
- **B3** (``variant: b3``): bỏ phần học trên đồ thị (attention theo loại câu lệnh + GCN, ``num_layers: 0``);
  ``logit_v = MLP(h_v^syn)``. Bỏ đúng thành phần ngữ nghĩa.
- **X-01** (RQ3 của bài báo): ``gnn_type`` ∈ {gcn, ggnn, gat, gatv2} thay lớp attention theo loại câu lệnh bằng GNN
  phổ biến trên cùng đồ thị, cùng đầu vào và cùng đầu phân loại (``configs/model/rq3-*.yaml``).
- **X-05** (cạnh def-use, def-use-spec.md mục 8.1): khóa tùy chọn ``data_edges: true`` thêm vào N(i) các cạnh def-use
  D' (``batch.data_edge_index``, cần đồ thị ``graph-v2``) ngay sau cạnh CFG, trước cạnh tới nút ảo; chiều ngược và
  vòng tự thân thêm như cũ. Công thức không đổi, chỉ tập láng giềng lớn thêm. Khóa này không có trong
  ``PAPER_DEFAULTS``: cấu hình không ghi nó (hoặc ghi ``false``) giữ nguyên ``config_hash`` và cách dựng đồ thị
  (``configs/model/ssgnn-du.yaml``).

**``arch`` không ghi** (kiến trúc cũ của nhóm, giữ để nạp và tái lập cấu hình cũ, ``configs/model/legacy/``): như
M-02 ban đầu: Tree-LSTM d_h 150 → GNN (mặc định GGNN K = 3) trên CFG hai chiều, bỏ loại cạnh → MLP chỉ trên h^(K).
Cấu hình không có ``arch`` được điền đúng các mặc định cũ, nên ``config_hash`` không đổi.

Mô hình trả về logit cho **mọi** nút câu lệnh (kể cả ENTRY/EXIT), không cho nút ảo ``v_fun``/``v_loop``; M-03 dùng
``stmt_mask`` để bỏ ENTRY/EXIT khỏi hàm mất mát. Chạy thử::

    python -m sbpvd.models.ssgnn --config configs/model/ssgnn.yaml
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path
from typing import Any

import torch
import yaml
from torch import Tensor, nn

from sbpvd.features.stmt_types import STMT_TYPES, STMT_TYPES_VERSION
from sbpvd.models.treelstm import ChildSumTreeLSTM, readout

ROOT = Path(__file__).resolve().parents[3]
VARIANTS = ("ssgnn", "b2", "b3")
ARCHS = ("legacy", "paper")
GNN_TYPES = ("ggnn", "gcn", "gat", "gatv2")  # kiến trúc cũ
PAPER_GNN_TYPES = ("typeattn",) + GNN_TYPES  # typeattn: GCN với attention theo loại câu lệnh (Eq. 1, 4, 5)
EDGE_DIRECTIONS = ("both", "forward")
# Mặc định của kiến trúc cũ: giữ nguyên từng khóa để config_hash của cấu hình cũ không đổi
MODEL_DEFAULTS: dict[str, Any] = {
    "variant": "ssgnn", "d_x": 100, "d_h": 150, "tree_readout": "root", "gnn_type": "ggnn", "num_layers": 3,
    "bidirectional_edges": True, "dropout": 0.1,
}
PAPER_DEFAULTS: dict[str, Any] = {
    "arch": "paper", "variant": "ssgnn", "d_x": 100, "d_h": 64, "tree_readout": "root", "gnn_type": "typeattn",
    "num_layers": 2, "heads": 4, "edge_direction": "both", "virtual_nodes": True, "self_loops": True,
    "dropout": 0.1,
}
# Khóa tùy chọn của arch paper: không điền mặc định, để config_hash của cấu hình không ghi khóa vẫn như cũ
PAPER_OPTIONAL: dict[str, Any] = {"data_edges": False}


class ConfigError(ValueError):
    """Cấu hình mô hình không hợp lệ."""


def arch_of(m: dict[str, Any]) -> str:
    return m.get("arch", "legacy")


def architecture_id(m: dict[str, Any]) -> str:
    """Định danh kiến trúc ghi vào checkpoint và registry: ``paper/typeattn/stmt-types-v1`` hoặc ``legacy/ggnn``."""
    if arch_of(m) == "paper":
        backbone = m["gnn_type"] if m["num_layers"] > 0 else "none"
        if m.get("data_edges"):
            backbone += "+du"
        return f"paper/{backbone}/{STMT_TYPES_VERSION}"
    return f"legacy/{m['gnn_type']}"


def resolve_model_config(m: dict[str, Any] | None) -> dict[str, Any]:
    """Điền mặc định theo ``arch`` rồi kiểm tra. Không có ``arch``: kiến trúc cũ, đúng các mặc định cũ."""
    m = dict(m or {})
    if "arch" in m and m["arch"] not in ("paper",):
        raise ConfigError(f"arch {m['arch']!r}: chỉ ghi 'paper'; bỏ khóa arch để dùng kiến trúc cũ")
    base = PAPER_DEFAULTS if arch_of(m) == "paper" else MODEL_DEFAULTS
    return check_model_config({**base, **m})


def load_config(path: str | Path) -> dict[str, Any]:
    """Đọc tệp YAML gồm khóa ``model`` (và ``train`` cho M-03); điền mặc định và kiểm tra phần ``model``."""
    path = Path(path) if Path(path).is_absolute() else ROOT / path
    cfg = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    cfg["model"] = resolve_model_config(cfg.get("model"))
    return cfg


def check_model_config(m: dict[str, Any]) -> dict[str, Any]:
    paper = arch_of(m) == "paper"
    required = set(PAPER_DEFAULTS) if paper else set(MODEL_DEFAULTS)
    allowed = required | (set(PAPER_OPTIONAL) if paper else set())
    unknown = set(m) - allowed
    if unknown:
        raise ConfigError(f"khóa lạ trong model ({'paper' if paper else 'kiến trúc cũ'}): {sorted(unknown)}")
    missing = required - set(m)
    if missing:
        raise ConfigError(f"thiếu khóa trong model: {sorted(missing)}")
    if m["variant"] not in VARIANTS:
        raise ConfigError(f"variant {m['variant']!r} không thuộc {VARIANTS}")
    types = PAPER_GNN_TYPES if paper else GNN_TYPES
    if m["gnn_type"] not in types:
        raise ConfigError(f"gnn_type {m['gnn_type']!r} không thuộc {types}")
    if m["tree_readout"] not in ("root", "mean"):
        raise ConfigError("tree_readout phải là root hoặc mean")
    if m["variant"] == "b3" and m["num_layers"] != 0:
        raise ConfigError("b3 bắt buộc num_layers = 0 (không truyền thông điệp)")
    if m["variant"] != "b3" and m["num_layers"] < 1:
        raise ConfigError(f"{m['variant']} cần num_layers ≥ 1")
    if not paper and m["d_h"] % 2:
        raise ConfigError("d_h phải chẵn (đầu phân loại dùng d_h/2)")
    if paper:
        if not isinstance(m["heads"], int) or m["heads"] < 1:
            raise ConfigError("heads phải là số nguyên ≥ 1")
        if m["edge_direction"] not in EDGE_DIRECTIONS:
            raise ConfigError(f"edge_direction phải thuộc {EDGE_DIRECTIONS}")
        for key in ("virtual_nodes", "self_loops"):
            if not isinstance(m[key], bool):
                raise ConfigError(f"{key} phải là true hoặc false")
        if "data_edges" in m:
            if not isinstance(m["data_edges"], bool):
                raise ConfigError("data_edges phải là true hoặc false")
            if not m["data_edges"]:
                del m["data_edges"]  # false và không ghi là một: cùng config_hash
            elif m["num_layers"] == 0:
                raise ConfigError("data_edges cần phần học trên đồ thị (num_layers ≥ 1); b3 không dùng cạnh nào")
    if not 0 <= m["dropout"] < 1:
        raise ConfigError("dropout phải trong [0, 1)")
    return m


# ---------------------------------------------------------------------------
# Lớp GCN với attention theo loại câu lệnh (Eq. 1, 4, 5)
# ---------------------------------------------------------------------------

class TypeAttentionConv(nn.Module):
    """``h_i' = Σ_{j∈N(i)} φ_ij · ReLU(W h_j)``, ``φ_ij`` là trung bình K đầu attention chỉ phụ thuộc loại câu lệnh.

    ``edge_index[0]`` là nút gửi ``j``, ``edge_index[1]`` là nút nhận ``i``; softmax chuẩn hóa trên mọi cạnh đi vào
    ``i``. Nút không có cạnh đi vào nhận vector 0 (khi bật vòng tự thân thì không có nút nào như vậy)."""

    def __init__(self, d_in: int, d_out: int, d_type: int, heads: int, negative_slope: float = 0.2) -> None:
        super().__init__()
        self.heads, self.d_att = heads, d_out
        self.lin = nn.Linear(d_in, d_out, bias=False)                 # W của Eq. 1
        self.type_proj = nn.Linear(d_type, heads * d_out, bias=False)  # U_k của Eq. 5, K đầu
        self.att_dst = nn.Parameter(torch.empty(heads, d_out))         # nửa a_k nhân với U_k t_i
        self.att_src = nn.Parameter(torch.empty(heads, d_out))         # nửa a_k nhân với U_k t_j
        self.negative_slope = negative_slope
        nn.init.xavier_uniform_(self.att_dst)
        nn.init.xavier_uniform_(self.att_src)

    def attention(self, t: Tensor, edge_index: Tensor) -> Tensor:
        """φ [E] cho từng cạnh (đã chuẩn hóa softmax theo nút nhận và lấy trung bình qua K đầu)."""
        from torch_geometric.utils import softmax

        src, dst = edge_index
        u = self.type_proj(t).view(-1, self.heads, self.d_att)
        # a^T [U t_i | U t_j]. Lấy hàng bằng index_select (không dùng x[idx]): đạo hàm tất định trên CPU
        score = (u * self.att_dst).sum(-1).index_select(0, dst) + (u * self.att_src).sum(-1).index_select(0, src)
        alpha = softmax(nn.functional.leaky_relu(score, self.negative_slope), dst, num_nodes=t.size(0))
        return alpha.mean(dim=1)

    def forward(self, h: Tensor, t: Tensor, edge_index: Tensor) -> Tensor:
        msg = torch.relu(self.lin(h))
        out = h.new_zeros(h.size(0), msg.size(1))
        if edge_index.numel() == 0:
            return out
        phi = self.attention(t, edge_index)
        src, dst = edge_index
        return out.index_add_(0, dst, phi.unsqueeze(-1) * msg.index_select(0, src))


def _gnn_layer(kind: str, d: int, heads: int = 1) -> nn.Module:
    from torch_geometric.nn import GATConv, GATv2Conv, GCNConv

    if kind == "gcn":
        return GCNConv(d, d)
    if kind == "gat":
        return GATConv(d, d, heads=heads, concat=False) if heads > 1 else GATConv(d, d, heads=1)
    if kind == "gatv2":
        return GATv2Conv(d, d, heads=heads, concat=False) if heads > 1 else GATv2Conv(d, d, heads=1)
    raise ConfigError(kind)


class SSGNN(nn.Module):
    """SS-GNN và các biến thể; chọn bằng ``arch``, ``variant`` và ``gnn_type`` trong cấu hình."""

    def __init__(self, num_types: int, num_values: int, model_cfg: dict[str, Any]) -> None:
        super().__init__()
        self.cfg = resolve_model_config(model_cfg)
        c = self.cfg
        self.paper = arch_of(c) == "paper"
        d_x, d_h, p = c["d_x"], c["d_h"], c["dropout"]
        self.emb_type = nn.Embedding(num_types, d_x, padding_idx=0)
        self.emb_value = nn.Embedding(num_values, d_x, padding_idx=0)
        if c["variant"] == "b2":
            self.tree = None
            self.bag_proj = nn.Linear(d_x, d_h)
        else:
            self.tree = ChildSumTreeLSTM(d_x, d_h)
            self.bag_proj = None
        self.ggnn = None
        self.convs = nn.ModuleList()
        self.emb_stmt = None
        self.dropout = nn.Dropout(p)
        if self.paper:
            graph = c["num_layers"] > 0
            if graph and c["gnn_type"] == "typeattn":
                self.emb_stmt = nn.Embedding(len(STMT_TYPES), d_x)
                self.convs = nn.ModuleList(TypeAttentionConv(d_h, d_h, d_x, c["heads"])
                                           for _ in range(c["num_layers"]))
            elif graph and c["gnn_type"] == "ggnn":
                from torch_geometric.nn import GatedGraphConv

                self.ggnn = GatedGraphConv(d_h, num_layers=c["num_layers"])
            elif graph:
                self.convs = nn.ModuleList(_gnn_layer(c["gnn_type"], d_h, c["heads"]) for _ in range(c["num_layers"]))
            d_in = 2 * d_h if graph else d_h
            self.head = nn.Sequential(nn.Linear(d_in, d_h), nn.ReLU(), nn.Dropout(p), nn.Linear(d_h, 1))
        else:
            if c["num_layers"] > 0:
                if c["gnn_type"] == "ggnn":
                    from torch_geometric.nn import GatedGraphConv

                    self.ggnn = GatedGraphConv(d_h, num_layers=c["num_layers"])
                else:
                    self.convs = nn.ModuleList(_gnn_layer(c["gnn_type"], d_h) for _ in range(c["num_layers"]))
            self.head = nn.Sequential(nn.Linear(d_h, d_h // 2), nn.ReLU(), nn.Dropout(p), nn.Linear(d_h // 2, 1))

    # -- các phần ---------------------------------------------------------------------------------

    def statement_vectors(self, batch) -> Tensor:
        """h^syn cho mọi nút câu lệnh: Tree-LSTM (ssgnn, b3) hoặc trung bình embedding token (b2)."""
        x = self.emb_type(batch.x_type) + self.emb_value(batch.x_value)
        if self.tree is not None:
            h, _ = self.tree(x, batch.tree_edge_index, batch.tree_height)
            return readout(h, batch.tree_root, batch.tree_owner, batch.num_nodes, self.cfg["tree_readout"])
        mean = readout(x, batch.tree_root, batch.tree_owner, batch.num_nodes, "mean")
        return self.bag_proj(mean)

    def message_edges(self, batch) -> Tensor:
        """Kiến trúc cũ: cạnh CFG, thêm chiều ngược nếu ``bidirectional_edges``."""
        ei = batch.edge_index
        if self.cfg["bidirectional_edges"] and ei.numel():
            ei = torch.cat([ei, ei.flip(0)], dim=1)
        return ei

    def paper_graph(self, batch) -> tuple[Tensor, Tensor, int]:
        """(cạnh trên N + V nút, loại câu lệnh của N + V nút, V) cho kiến trúc theo bài báo."""
        n = int(batch.num_nodes)
        parts = [batch.edge_index]
        if self.cfg.get("data_edges"):
            de = getattr(batch, "data_edge_index", None)
            if de is None:
                raise ValueError("cấu hình có data_edges: true nhưng lô không có data_edge_index (cần đồ thị graph-v2)")
            parts.append(de)
        types = [batch.stmt_type]
        v = 0
        if self.cfg["virtual_nodes"]:
            v = int(batch.virt_type.size(0))
            parts.append(torch.stack([batch.virt_src, batch.virt_dst + n]))
            types.append(batch.virt_type)
        ei = torch.cat(parts, dim=1)
        if self.cfg["edge_direction"] == "both" and ei.numel():
            ei = torch.cat([ei, ei.flip(0)], dim=1)
        if self.cfg["self_loops"] and self.cfg["gnn_type"] == "typeattn":  # GCN, GAT tự thêm vòng tự thân
            loop = torch.arange(n + v, device=ei.device)
            ei = torch.cat([ei, torch.stack([loop, loop])], dim=1)
        return ei, torch.cat(types), v

    def propagate(self, h: Tensor, edge_index: Tensor, t: Tensor | None = None) -> Tensor:
        if self.ggnn is not None:
            return self.ggnn(h, edge_index)
        for conv in self.convs:
            if isinstance(conv, TypeAttentionConv):
                h = self.dropout(conv(h, t, edge_index))
            elif self.paper:
                h = self.dropout(torch.relu(conv(h, edge_index)))
            else:
                h = h + self.dropout(torch.relu(conv(h, edge_index)))
        return h

    def forward(self, batch) -> Tensor:
        """Logit [N] cho mọi nút câu lệnh của batch (không gồm nút ảo v_fun, v_loop)."""
        h_syn = self.statement_vectors(batch)
        if not self.paper:
            return self.head(self.propagate(h_syn, self.message_edges(batch))).squeeze(-1)
        if self.cfg["num_layers"] == 0:
            return self.head(self.dropout(h_syn)).squeeze(-1)
        ei, stmt_type, v = self.paper_graph(batch)
        n = h_syn.size(0)
        h0 = torch.cat([h_syn, h_syn.new_zeros(v, h_syn.size(1))]) if v else h_syn
        t = self.emb_stmt(stmt_type) if self.emb_stmt is not None else None
        h_sem = self.propagate(h0, ei, t)[:n]
        return self.head(torch.cat([h_syn, h_sem], dim=-1)).squeeze(-1)


def build_model(model_cfg: dict[str, Any], vocabs) -> SSGNN:
    return SSGNN(len(vocabs.types), len(vocabs.values), model_cfg)


def count_parameters(model: nn.Module) -> dict[str, int]:
    """Số tham số theo từng phần (để in ra và đối chiếu B2, B3 với SS-GNN)."""
    groups: dict[str, int] = {}
    for name, p in model.named_parameters():
        part = name.split(".")[0]
        groups[part] = groups.get(part, 0) + p.numel()
    groups["total"] = sum(v for k, v in groups.items())
    return groups


def main(argv: list[str] | None = None) -> int:
    """Chạy thử forward + backward một batch đồ thị giả và in số tham số."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from sbpvd.features import tensorize as T
    from sbpvd.features.vocab import build_vocabs
    from sbpvd.graph import mock

    parser = argparse.ArgumentParser(description="Chạy thử SS-GNN/B2/B3 trên đồ thị giả (M-02).")
    parser.add_argument("--config", required=True, help="configs/model/ssgnn.yaml | b2.yaml | b3.yaml | rq3-*.yaml")
    parser.add_argument("--graphs", type=int, default=32, help="số đồ thị giả trong batch")
    parser.add_argument("--gnn-type", choices=PAPER_GNN_TYPES, help="ghi đè gnn_type trong cấu hình")
    args = parser.parse_args(argv)
    cfg = load_config(args.config)
    model_cfg = copy.deepcopy(cfg["model"])
    if args.gnn_type:
        model_cfg["gnn_type"] = args.gnn_type
    graphs = mock.generate(args.graphs, seed=0)
    vocabs = build_vocabs(graphs, split="train")
    batch = T.collate(T.tensorize(graphs, vocabs))
    torch.manual_seed(cfg.get("train", {}).get("seed", 0))
    model = build_model(model_cfg, vocabs)
    logits = model(batch)
    loss = nn.functional.binary_cross_entropy_with_logits(logits[batch.stmt_mask], batch.y[batch.stmt_mask].float())
    loss.backward()
    grads_ok = all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters() if p.requires_grad)
    print(json.dumps({"config": str(args.config), "model": model_cfg, "architecture": architecture_id(model_cfg),
                      "nodes": int(batch.num_nodes), "logits_shape": list(logits.shape), "loss": round(loss.item(), 4),
                      "grads_finite": grads_ok, "parameters": count_parameters(model)}, ensure_ascii=False, indent=1))
    return 0 if grads_ok else 1


if __name__ == "__main__":
    sys.exit(main())
