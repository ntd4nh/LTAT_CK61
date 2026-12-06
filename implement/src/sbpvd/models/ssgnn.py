"""SS-GNN theo cách hiểu của nhóm và hai biến thể B2, B3 (việc M-02). Đặc tả: P-04 mục 3 [ĐX, CXM].

Luồng tính cho một batch ``CodeGraphData`` (G-05):

    x_j      = E_type[types_j] + E_value[values_j]                       (d_x, mặc định 100)
    z_v      = Tree-LSTM(cây AST con của v), lấy ở gốc                   (d_h, mặc định 150)  — M-01
    h^(0)    = z_v
    h^(l+1)  = h^(l) + Dropout(ReLU(GNNLayer(h^(l), E)))                  l = 0 … K-1 (gcn, gat, gatv2)
    h^(K)    = GatedGraphConv(h^(0), E) với K bước                        (ggnn: có GRU riêng, không cộng dư)
    logit_v  = W_2 · Dropout(ReLU(W_1 h^(K) + b_1)) + b_2                 (W_1: d_h → d_h/2)

- Cạnh CFG được dùng **hai chiều** (thêm cạnh ngược) và **bỏ qua loại cạnh** (P-04 mục 3.1).
- **B2** (``variant: b2``): thay Tree-LSTM bằng ``z_v = W_p · mean_j x_j`` (chiếu d_x → d_h). Phần GNN và đầu
  phân loại giữ nguyên. Trả lời: Tree-LSTM có giúp gì không.
- **B3** (``variant: b3``): ``num_layers = 0``, không truyền thông điệp; mỗi câu lệnh phân loại riêng từ ``z_v``.
  Trả lời: ngữ cảnh CFG có giúp gì không.

Mô hình trả về logit cho **mọi** nút câu lệnh, kể cả nút ảo; M-03 dùng ``stmt_mask`` để bỏ nút ảo khỏi hàm mất mát.

Cấu hình đọc từ ``configs/model/{ssgnn,b2,b3}.yaml`` (mẫu ở P-04 mục 6.1). Chạy thử::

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

from sbpvd.models.treelstm import ChildSumTreeLSTM, readout

ROOT = Path(__file__).resolve().parents[3]
VARIANTS = ("ssgnn", "b2", "b3")
GNN_TYPES = ("ggnn", "gcn", "gat", "gatv2")
MODEL_DEFAULTS: dict[str, Any] = {
    "variant": "ssgnn", "d_x": 100, "d_h": 150, "tree_readout": "root", "gnn_type": "ggnn", "num_layers": 3,
    "bidirectional_edges": True, "dropout": 0.1,
}


class ConfigError(ValueError):
    """Cấu hình mô hình không hợp lệ."""


def load_config(path: str | Path) -> dict[str, Any]:
    """Đọc tệp YAML gồm khóa ``model`` (và ``train`` cho M-03); điền mặc định và kiểm tra phần ``model``."""
    path = Path(path) if Path(path).is_absolute() else ROOT / path
    cfg = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    cfg["model"] = check_model_config({**MODEL_DEFAULTS, **(cfg.get("model") or {})})
    return cfg


def check_model_config(m: dict[str, Any]) -> dict[str, Any]:
    unknown = set(m) - set(MODEL_DEFAULTS)
    if unknown:
        raise ConfigError(f"khóa lạ trong model: {sorted(unknown)}")
    if m["variant"] not in VARIANTS:
        raise ConfigError(f"variant {m['variant']!r} không thuộc {VARIANTS}")
    if m["gnn_type"] not in GNN_TYPES:
        raise ConfigError(f"gnn_type {m['gnn_type']!r} không thuộc {GNN_TYPES}")
    if m["tree_readout"] not in ("root", "mean"):
        raise ConfigError("tree_readout phải là root hoặc mean")
    if m["variant"] == "b3" and m["num_layers"] != 0:
        raise ConfigError("b3 bắt buộc num_layers = 0 (không truyền thông điệp)")
    if m["variant"] != "b3" and m["num_layers"] < 1:
        raise ConfigError(f"{m['variant']} cần num_layers ≥ 1")
    if m["d_h"] % 2:
        raise ConfigError("d_h phải chẵn (đầu phân loại dùng d_h/2)")
    return m


def _gnn_layer(kind: str, d: int) -> nn.Module:
    from torch_geometric.nn import GATConv, GATv2Conv, GCNConv

    if kind == "gcn":
        return GCNConv(d, d)
    if kind == "gat":
        return GATConv(d, d, heads=1)
    if kind == "gatv2":
        return GATv2Conv(d, d, heads=1)
    raise ConfigError(kind)


class SSGNN(nn.Module):
    """SS-GNN và các biến thể; chọn bằng ``variant`` trong cấu hình."""

    def __init__(self, num_types: int, num_values: int, model_cfg: dict[str, Any]) -> None:
        super().__init__()
        self.cfg = check_model_config({**MODEL_DEFAULTS, **model_cfg})
        c = self.cfg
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
        if c["num_layers"] > 0:
            if c["gnn_type"] == "ggnn":
                from torch_geometric.nn import GatedGraphConv

                self.ggnn = GatedGraphConv(d_h, num_layers=c["num_layers"])
            else:
                self.convs = nn.ModuleList(_gnn_layer(c["gnn_type"], d_h) for _ in range(c["num_layers"]))
        self.dropout = nn.Dropout(p)
        self.head = nn.Sequential(nn.Linear(d_h, d_h // 2), nn.ReLU(), nn.Dropout(p), nn.Linear(d_h // 2, 1))

    # -- các phần ---------------------------------------------------------------------------------

    def statement_vectors(self, batch) -> Tensor:
        """z_v cho mọi nút câu lệnh: Tree-LSTM (ssgnn, b3) hoặc trung bình embedding token (b2)."""
        x = self.emb_type(batch.x_type) + self.emb_value(batch.x_value)
        if self.tree is not None:
            h, _ = self.tree(x, batch.tree_edge_index, batch.tree_height)
            return readout(h, batch.tree_root, batch.tree_owner, batch.num_nodes, self.cfg["tree_readout"])
        mean = readout(x, batch.tree_root, batch.tree_owner, batch.num_nodes, "mean")
        return self.bag_proj(mean)

    def message_edges(self, batch) -> Tensor:
        ei = batch.edge_index
        if self.cfg["bidirectional_edges"] and ei.numel():
            ei = torch.cat([ei, ei.flip(0)], dim=1)
        return ei

    def propagate(self, h: Tensor, edge_index: Tensor) -> Tensor:
        if self.ggnn is not None:
            return self.ggnn(h, edge_index)
        for conv in self.convs:
            h = h + self.dropout(torch.relu(conv(h, edge_index)))
        return h

    def forward(self, batch) -> Tensor:
        """Logit [N] cho mọi nút câu lệnh của batch."""
        h = self.statement_vectors(batch)
        h = self.propagate(h, self.message_edges(batch))
        return self.head(h).squeeze(-1)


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
    parser.add_argument("--config", required=True, help="configs/model/ssgnn.yaml | b2.yaml | b3.yaml")
    parser.add_argument("--graphs", type=int, default=32, help="số đồ thị giả trong batch")
    parser.add_argument("--gnn-type", choices=GNN_TYPES, help="ghi đè gnn_type trong cấu hình")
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
    print(json.dumps({"config": str(args.config), "model": model_cfg, "nodes": int(batch.num_nodes),
                      "logits_shape": list(logits.shape), "loss": round(loss.item(), 4), "grads_finite": grads_ok,
                      "parameters": count_parameters(model)}, ensure_ascii=False, indent=1))
    return 0 if grads_ok else 1


if __name__ == "__main__":
    sys.exit(main())
