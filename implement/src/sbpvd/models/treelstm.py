"""Child-sum Tree-LSTM theo tầng (việc M-01).

Công thức của Tai và cộng sự (2015), đúng như đặc tả P-04 mục 3.1 [TL: bài báo dùng child-sum tree-LSTM cell,
trang 2]. Với nút cây j có tập con C(j) (lá thì C(j) rỗng):

    h̃_j  = Σ_{k∈C(j)} h_k
    i_j  = σ(W_i x_j + U_i h̃_j + b_i)
    f_jk = σ(W_f x_j + U_f h_k  + b_f)          (một cổng quên cho mỗi con k)
    o_j  = σ(W_o x_j + U_o h̃_j + b_o)
    u_j  = tanh(W_u x_j + U_u h̃_j + b_u)
    c_j  = i_j ⊙ u_j + Σ_{k∈C(j)} f_jk ⊙ c_k
    h_j  = o_j ⊙ tanh(c_j)

**Cách tính theo tầng.** Mọi cây của cả batch được tính cùng lúc. Nút có độ cao 0 (lá) trước, rồi độ cao 1, …;
mỗi tầng là một lần tính véc-tơ hóa. Phép cộng trạng thái các con (h̃_j và Σ f_jk ⊙ c_k) dùng
``index_add`` (phép scatter có sẵn của PyTorch), nên không cần thư viện scatter riêng. Thứ tự các con không ảnh
hưởng kết quả (phép cộng giao hoán), đúng tinh thần "child-sum".

Đầu vào lấy thẳng từ ``CodeGraphData`` của G-05: ``tree_edge_index`` (con → cha) và ``tree_height``. Véc-tơ của
một câu lệnh là trạng thái ẩn ở gốc cây (``readout(..., "root")``); lấy trung bình mọi nút cây
(``"mean"``, như mã BSP_SC [NTC]) chỉ là tùy chọn (P-04 mục 3.1).

Bản cài đặt đệ quy dùng để đối chiếu nằm trong ``tests/test_treelstm.py``, không dùng khi huấn luyện.
"""

from __future__ import annotations

import torch
from torch import Tensor, nn


class ChildSumTreeLSTMCell(nn.Module):
    """Tham số của một ô child-sum Tree-LSTM.

    ``W_*`` có bias (b_i, b_f, b_o, b_u); ``U_*`` không có bias để mỗi cổng chỉ có một bias, đúng công thức."""

    def __init__(self, in_dim: int, hid_dim: int) -> None:
        super().__init__()
        self.in_dim, self.hid_dim = in_dim, hid_dim
        self.W_iou = nn.Linear(in_dim, 3 * hid_dim)
        self.U_iou = nn.Linear(hid_dim, 3 * hid_dim, bias=False)
        self.W_f = nn.Linear(in_dim, hid_dim)
        self.U_f = nn.Linear(hid_dim, hid_dim, bias=False)

    def node_update(self, wx_iou: Tensor, h_tilde: Tensor, fc_sum: Tensor) -> tuple[Tensor, Tensor]:
        """(c_j, h_j) cho một nhóm nút, từ W·x đã tính sẵn, tổng h của con và tổng f ⊙ c của con."""
        i, o, u = (wx_iou + self.U_iou(h_tilde)).chunk(3, dim=-1)
        c = torch.sigmoid(i) * torch.tanh(u) + fc_sum
        h = torch.sigmoid(o) * torch.tanh(c)
        return c, h

    def forget(self, wx_f_parent: Tensor, h_child: Tensor, c_child: Tensor) -> Tensor:
        """f_jk ⊙ c_k cho từng cạnh con → cha."""
        return torch.sigmoid(wx_f_parent + self.U_f(h_child)) * c_child


class ChildSumTreeLSTM(nn.Module):
    """Tính (h, c) cho mọi nút cây của một batch, theo tầng độ cao từ lá lên gốc."""

    def __init__(self, in_dim: int, hid_dim: int) -> None:
        super().__init__()
        self.cell = ChildSumTreeLSTMCell(in_dim, hid_dim)

    @property
    def hid_dim(self) -> int:
        return self.cell.hid_dim

    def forward(self, x: Tensor, tree_edge_index: Tensor, tree_height: Tensor) -> tuple[Tensor, Tensor]:
        """``x`` [T, in_dim]; ``tree_edge_index`` [2, E] (hàng 0 con, hàng 1 cha); ``tree_height`` [T].

        Trả về ``(h, c)``, mỗi cái [T, hid_dim]."""
        n = x.size(0)
        hid = self.cell.hid_dim
        h = x.new_zeros(n, hid)
        c = x.new_zeros(n, hid)
        if n == 0:
            return h, c
        child, parent = tree_edge_index
        if child.numel() and bool((tree_height[parent] <= tree_height[child]).any()):
            raise ValueError("tree_height không hợp lệ: nút cha phải cao hơn nút con")
        wx_iou = self.cell.W_iou(x)
        wx_f = self.cell.W_f(x)
        parent_height = tree_height[parent]
        for level in range(int(tree_height.max()) + 1):
            nodes = (tree_height == level).nonzero(as_tuple=True)[0]
            if nodes.numel() == 0:
                continue
            emask = parent_height == level
            e_child, e_parent = child[emask], parent[emask]
            # Gom trạng thái các con về cha (con đều ở tầng thấp hơn nên đã tính xong). Lấy hàng bằng index_select,
            # không dùng x[idx]: đạo hàm của x[idx] cộng dồn bằng index_put_, trên CPU nhiều luồng không tất định khi
            # chỉ số lặp lại (nhiều con cùng một cha); index_select cho cùng giá trị và đạo hàm tất định (E-04).
            h_child = h.index_select(0, e_child)
            h_tilde = x.new_zeros(n, hid).index_add(0, e_parent, h_child)
            fc = self.cell.forget(wx_f.index_select(0, e_parent), h_child, c.index_select(0, e_child))
            fc_sum = x.new_zeros(n, hid).index_add(0, e_parent, fc)
            c_new, h_new = self.cell.node_update(wx_iou.index_select(0, nodes), h_tilde.index_select(0, nodes),
                                                 fc_sum.index_select(0, nodes))
            h = h.index_copy(0, nodes, h_new)
            c = c.index_copy(0, nodes, c_new)
        return h, c


def readout(h: Tensor, tree_root: Tensor, tree_owner: Tensor, num_nodes: int, mode: str = "root") -> Tensor:
    """Véc-tơ của từng nút câu lệnh từ trạng thái các nút cây (P-04 mục 3.1).

    ``"root"`` (mặc định): trạng thái ở gốc cây. ``"mean"``: trung bình mọi nút cây của câu lệnh."""
    if mode == "root":
        return h.index_select(0, tree_root)
    if mode == "mean":
        total = h.new_zeros(num_nodes, h.size(1)).index_add(0, tree_owner, h)
        count = h.new_zeros(num_nodes).index_add(0, tree_owner, torch.ones_like(tree_owner, dtype=h.dtype))
        return total / count.clamp(min=1).unsqueeze(1)
    raise ValueError(f"tree_readout {mode!r} không hợp lệ (root | mean)")
