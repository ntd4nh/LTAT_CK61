"""Kiểm tra child-sum Tree-LSTM theo tầng (việc M-01).

Tiêu chí hoàn thành:
  1. bản theo tầng và bản đệ quy cho kết quả trùng nhau trong sai số đã ghi trên ≥ 100 cây ngẫu nhiên;
  2. đổi thứ tự nút con không đổi kết quả;
  3. gradient chảy tới embedding của nút lá.

Sai số đã ghi: float64 ≤ 1e-10; float32 ≤ 1e-5 (tuyệt đối).
Bản đệ quy ở đây tính thẳng từ công thức và trọng số, không gọi lại hàm của bản theo tầng.
"""

from __future__ import annotations

import random

import pytest

torch = pytest.importorskip("torch", reason='cần nhóm ml: xem README, mục "Cài thêm khi cần"')

from sbpvd.features.tensorize import tree_heights  # noqa: E402
from sbpvd.models.treelstm import ChildSumTreeLSTM, readout  # noqa: E402

TOL64, TOL32 = 1e-10, 1e-5
IN, HID = 12, 9


# ---------------------------------------------------------------------------
# Cây ngẫu nhiên và bản đệ quy tham chiếu
# ---------------------------------------------------------------------------

def random_parents(rng: random.Random, size: int, shape: str) -> list[int]:
    """Mảng cha dạng duyệt trước (parent[i] < i)."""
    if shape == "chain":
        return [-1] + list(range(size - 1))
    if shape == "star":
        return [-1] + [0] * (size - 1)
    return [-1] + [rng.randrange(i) for i in range(1, size)]


def make_forest(seed: int = 0, count: int = 120) -> list[list[int]]:
    rng = random.Random(seed)
    trees = [random_parents(rng, rng.randint(1, 30), "random") for _ in range(count - 4)]
    trees += [random_parents(rng, 33, "chain"), random_parents(rng, 21, "star"), [-1], [-1, 0]]
    return trees


def pack(trees: list[list[int]]):
    """Ghép rừng cây thành tensor như G-05: tree_edge_index (con → cha), tree_height, gốc."""
    child, parent, heights, roots = [], [], [], []
    off = 0
    for par in trees:
        roots.append(off)
        heights += tree_heights(par)
        for j, p in enumerate(par):
            if p >= 0:
                child.append(off + j)
                parent.append(off + p)
        off += len(par)
    return (torch.tensor([child, parent], dtype=torch.long).view(2, -1), torch.tensor(heights, dtype=torch.long),
            torch.tensor(roots, dtype=torch.long), off)


def reference(model: ChildSumTreeLSTM, x, trees):
    """Bản đệ quy: tính (h, c) từng nút theo đúng công thức P-04 mục 3.1."""
    cell = model.cell
    W_iou, b_iou, U_iou = cell.W_iou.weight, cell.W_iou.bias, cell.U_iou.weight
    W_f, b_f, U_f = cell.W_f.weight, cell.W_f.bias, cell.U_f.weight
    H = cell.hid_dim
    out_h = [None] * x.size(0)
    out_c = [None] * x.size(0)

    def node(j, kids):
        hs, cs = [], []
        for k in kids[j]:
            hk, ck = node(k, kids)
            hs.append(hk)
            cs.append(ck)
        h_tilde = sum(hs) if hs else x.new_zeros(H)
        iou = W_iou @ x[j] + b_iou + U_iou @ h_tilde
        i, o, u = iou[:H], iou[H:2 * H], iou[2 * H:]
        fc = sum((torch.sigmoid(W_f @ x[j] + b_f + U_f @ hk) * ck for hk, ck in zip(hs, cs)), x.new_zeros(H))
        c = torch.sigmoid(i) * torch.tanh(u) + fc
        h = torch.sigmoid(o) * torch.tanh(c)
        out_h[j], out_c[j] = h, c
        return h, c

    off = 0
    for par in trees:
        kids = {off + j: [] for j in range(len(par))}
        for j, p in enumerate(par):
            if p >= 0:
                kids[off + p].append(off + j)
        node(off, kids)
        off += len(par)
    return torch.stack(out_h), torch.stack(out_c)


@pytest.fixture(scope="module")
def forest():
    return make_forest()


# ---------------------------------------------------------------------------
# 1. Bản theo tầng khớp bản đệ quy
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("dtype,tol", [(torch.float64, TOL64), (torch.float32, TOL32)])
def test_layered_matches_recursive_on_random_trees(forest, dtype, tol):
    assert len(forest) >= 100
    torch.manual_seed(0)
    model = ChildSumTreeLSTM(IN, HID).to(dtype)
    tei, height, roots, n = pack(forest)
    x = torch.randn(n, IN, dtype=dtype)
    with torch.no_grad():
        h, c = model(x, tei, height)
        rh, rc = reference(model, x, forest)
    assert (h - rh).abs().max().item() <= tol and (c - rc).abs().max().item() <= tol
    assert int(height.max()) == 32  # có cây xích dài nhất đúng giới hạn độ sâu của P-03


def test_single_node_and_empty_inputs():
    model = ChildSumTreeLSTM(IN, HID).double()
    x = torch.randn(1, IN, dtype=torch.float64)
    h, c = model(x, torch.empty(2, 0, dtype=torch.long), torch.zeros(1, dtype=torch.long))
    rh, rc = reference(model, x, [[-1]])
    assert torch.allclose(h, rh, atol=TOL64) and torch.allclose(c, rc, atol=TOL64)
    h0, _ = model(torch.empty(0, IN, dtype=torch.float64), torch.empty(2, 0, dtype=torch.long),
                  torch.empty(0, dtype=torch.long))
    assert h0.shape == (0, HID)


def test_invalid_heights_are_rejected(forest):
    model = ChildSumTreeLSTM(IN, HID)
    tei, height, _, n = pack(forest[:5])
    bad = height.clone()
    bad[tei[1, 0]] = 0  # cha không cao hơn con
    with pytest.raises(ValueError, match="tree_height"):
        model(torch.randn(n, IN), tei, bad)


# ---------------------------------------------------------------------------
# 2. Đổi thứ tự nút con, đánh số lại nút, không đổi kết quả
# ---------------------------------------------------------------------------

def test_child_order_and_numbering_do_not_change_result(forest):
    torch.manual_seed(1)
    model = ChildSumTreeLSTM(IN, HID).double()
    tei, height, roots, n = pack(forest)
    x = torch.randn(n, IN, dtype=torch.float64)
    with torch.no_grad():
        h, c = model(x, tei, height)
        # (a) xáo thứ tự các cạnh (tức thứ tự cộng các con)
        perm_e = torch.randperm(tei.size(1))
        h_a, c_a = model(x, tei[:, perm_e], height)
        # (b) đánh số lại toàn bộ nút cây
        perm = torch.randperm(n)              # nút cũ j → vị trí mới perm[j]
        x_b = torch.empty_like(x)
        x_b[perm] = x
        height_b = torch.empty_like(height)
        height_b[perm] = height
        h_b, c_b = model(x_b, perm[tei], height_b)
    assert torch.allclose(h, h_a, atol=TOL64) and torch.allclose(c, c_a, atol=TOL64)
    assert torch.allclose(h, h_b[perm], atol=TOL64) and torch.allclose(c, c_b[perm], atol=TOL64)


def test_swapping_two_children_explicitly():
    """Cây 0 ← {1, 2}: đổi chỗ nội dung hai con cho cùng trạng thái ở gốc."""
    torch.manual_seed(2)
    model = ChildSumTreeLSTM(IN, HID).double()
    tei = torch.tensor([[1, 2], [0, 0]])
    height = torch.tensor([1, 0, 0])
    x = torch.randn(3, IN, dtype=torch.float64)
    with torch.no_grad():
        h1, _ = model(x, tei, height)
        h2, _ = model(x[[0, 2, 1]], tei, height)
    assert torch.allclose(h1[0], h2[0], atol=TOL64)


# ---------------------------------------------------------------------------
# 3. Gradient chảy tới embedding của nút lá
# ---------------------------------------------------------------------------

def test_gradient_reaches_leaf_embeddings(forest):
    torch.manual_seed(3)
    trees = forest[-4:-2]          # một cây xích 33 nút và một cây hình sao 21 nút
    tei, height, roots, n = pack(trees)
    tokens = torch.arange(n)       # mỗi nút một token riêng, để đọc gradient của từng nút
    emb = torch.nn.Embedding(n, IN)
    model = ChildSumTreeLSTM(IN, HID)
    h, _ = model(emb(tokens), tei, height)
    h[roots].sum().backward()
    leaves = (height == 0).nonzero(as_tuple=True)[0]
    grad = emb.weight.grad.norm(dim=1)
    assert bool((grad[leaves] > 0).all()), "có nút lá không nhận được gradient"
    deepest = int(leaves[0])       # lá cuối xích, sâu 32 tầng dưới gốc
    assert grad[deepest] > 0
    for p in model.parameters():
        assert p.grad is not None and torch.isfinite(p.grad).all()


# ---------------------------------------------------------------------------
# Readout và chạy trên tensor thật của G-05
# ---------------------------------------------------------------------------

def test_readout_root_and_mean():
    h = torch.tensor([[1.0], [3.0], [5.0], [7.0]])
    root, owner = torch.tensor([0, 2]), torch.tensor([0, 0, 1, 1])
    assert readout(h, root, owner, 2, "root").view(-1).tolist() == [1.0, 5.0]
    assert readout(h, root, owner, 2, "mean").view(-1).tolist() == [2.0, 6.0]
    with pytest.raises(ValueError):
        readout(h, root, owner, 2, "max")


def test_runs_on_g05_batch_of_mock_graphs():
    pytest.importorskip("torch_geometric")
    from sbpvd.features import tensorize as T
    from sbpvd.features.vocab import build_vocabs
    from sbpvd.graph import mock

    graphs = mock.generate(24, seed=5)
    vocabs = build_vocabs(graphs, split="train")
    b = T.collate(T.tensorize(graphs, vocabs))
    torch.manual_seed(4)
    e_type, e_value = torch.nn.Embedding(len(vocabs.types), IN), torch.nn.Embedding(len(vocabs.values), IN)
    model = ChildSumTreeLSTM(IN, HID)
    h, c = model(e_type(b.x_type) + e_value(b.x_value), b.tree_edge_index, b.tree_height)
    z = readout(h, b.tree_root, b.tree_owner, b.num_nodes)
    assert z.shape == (b.num_nodes, HID) and torch.isfinite(z).all()
    z[b.stmt_mask].sum().backward()
    assert e_value.weight.grad is not None and e_value.weight.grad.abs().sum() > 0
