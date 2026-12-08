"""Kiểm tra SS-GNN và biến thể B2, B3 của **kiến trúc cũ** (việc M-02, ``configs/model/legacy/``).

Kiến trúc theo bài báo (mô hình chính của E-04) được kiểm tra ở ``tests/test_ssgnn_paper.py``; tệp này giữ để chắc
đường nạp và định danh cấu hình GGNN cũ vẫn dùng được.

Tiêu chí hoàn thành:
  1. cả 3 cấu hình chạy forward và backward trên batch mock;
  2. in số tham số;
  3. B2, B3 chỉ khác SS-GNN đúng thành phần cần loại bỏ (nhóm bỏ review: kiểm tra bằng cấu hình, bằng danh sách
     tham số, và bằng hành vi: B3 không phụ thuộc cạnh CFG, B2 không phụ thuộc hình dạng cây).
"""

from __future__ import annotations

import copy

import pytest
import yaml

torch = pytest.importorskip("torch", reason='cần nhóm ml: xem README, mục "Cài thêm khi cần"')
pytest.importorskip("torch_geometric", reason='cần nhóm ml: xem README, mục "Cài thêm khi cần"')

from sbpvd.features import tensorize as T  # noqa: E402
from sbpvd.features.vocab import build_vocabs  # noqa: E402
from sbpvd.graph import mock  # noqa: E402
from sbpvd.models import ssgnn as S  # noqa: E402

CONFIGS = {v: S.ROOT / "configs" / "model" / "legacy" / f"{v}.yaml" for v in S.VARIANTS}
SMALL = {"d_x": 16, "d_h": 20}


@pytest.fixture(scope="module")
def data():
    graphs = mock.generate(24, seed=7)
    vocabs = build_vocabs(graphs, split="train")
    return vocabs, T.collate(T.tensorize(graphs, vocabs))


def make(variant, vocabs, seed=0, **over):
    cfg = {**S.load_config(CONFIGS[variant])["model"], **SMALL, **over}
    torch.manual_seed(seed)
    return S.build_model(cfg, vocabs).eval()


# ---------------------------------------------------------------------------
# 1–2. Forward, backward, số tham số
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("gnn_type", S.GNN_TYPES)
@pytest.mark.parametrize("variant", S.VARIANTS)
def test_forward_backward_on_mock_batch(data, variant, gnn_type):
    vocabs, b = data
    model = make(variant, vocabs, gnn_type=gnn_type).train()
    logits = model(b)
    assert logits.shape == (b.num_nodes,) and torch.isfinite(logits).all()
    loss = torch.nn.functional.binary_cross_entropy_with_logits(logits[b.stmt_mask], b.y[b.stmt_mask].float())
    loss.backward()
    for name, p in model.named_parameters():
        assert p.grad is not None and torch.isfinite(p.grad).all(), name


@pytest.mark.parametrize("variant", S.VARIANTS)
def test_cli_runs_full_size_configs_and_prints_parameters(variant, capsys):
    assert S.main(["--config", str(CONFIGS[variant]), "--graphs", "8"]) == 0
    out = capsys.readouterr().out
    assert '"parameters"' in out and '"total"' in out and '"grads_finite": true' in out


# ---------------------------------------------------------------------------
# 3. B2, B3 chỉ khác đúng thành phần cần loại bỏ
# ---------------------------------------------------------------------------

def test_config_files_differ_only_in_the_removed_component():
    raw = {v: yaml.safe_load(p.read_text(encoding="utf-8")) for v, p in CONFIGS.items()}
    for v in ("b2", "b3"):
        assert raw[v]["train"] == raw["ssgnn"]["train"]
    diff = lambda a, b: {k for k in a["model"] if a["model"][k] != b["model"][k]}  # noqa: E731
    assert diff(raw["b2"], raw["ssgnn"]) == {"variant"}
    assert diff(raw["b3"], raw["ssgnn"]) == {"variant", "num_layers"} and raw["b3"]["model"]["num_layers"] == 0


def test_parameter_sets_differ_only_in_the_removed_component(data):
    vocabs, _ = data
    shapes = {v: {k: tuple(t.shape) for k, t in make(v, vocabs).state_dict().items()} for v in S.VARIANTS}
    full = shapes["ssgnn"]
    tree = {k for k in full if k.startswith("tree.")}
    gnn = {k for k in full if k.startswith("ggnn.")}
    assert tree and gnn
    assert set(shapes["b2"]) == (set(full) - tree) | {"bag_proj.weight", "bag_proj.bias"}
    assert set(shapes["b3"]) == set(full) - gnn
    for v in ("b2", "b3"):
        for k in set(shapes[v]) & set(full):
            assert shapes[v][k] == full[k], (v, k)


def _without_edges(b):
    nb = copy.copy(b)
    nb.edge_index = torch.empty(2, 0, dtype=torch.long)
    return nb


def _star_trees(b):
    """Giữ nguyên token và nút sở hữu, nhưng làm phẳng mọi cây thành hình sao quanh gốc."""
    nb = copy.copy(b)
    t = b.x_type.size(0)
    is_root = torch.zeros(t, dtype=torch.bool)
    is_root[b.tree_root] = True
    child = (~is_root).nonzero(as_tuple=True)[0]
    nb.tree_edge_index = torch.stack([child, b.tree_root[b.tree_owner[child]]])
    nb.tree_height = is_root.long() * (torch.zeros(t, dtype=torch.long).index_add(0, b.tree_owner, torch.ones(t, dtype=torch.long))[b.tree_owner] > 1).long()
    return nb


def test_b3_ignores_cfg_edges_but_ssgnn_does_not(data):
    vocabs, b = data
    with torch.no_grad():
        b3, ss = make("b3", vocabs), make("ssgnn", vocabs)
        assert torch.allclose(b3(b), b3(_without_edges(b)), atol=1e-6)
        assert not torch.allclose(ss(b), ss(_without_edges(b)), atol=1e-4)


def test_b2_ignores_tree_shape_but_ssgnn_does_not(data):
    vocabs, b = data
    star = _star_trees(b)
    assert not torch.equal(star.tree_edge_index, b.tree_edge_index)
    with torch.no_grad():
        b2, ss = make("b2", vocabs), make("ssgnn", vocabs)
        assert torch.allclose(b2(b), b2(star), atol=1e-6)
        assert not torch.allclose(ss(b), ss(star), atol=1e-4)


# ---------------------------------------------------------------------------
# Cấu hình sai, tính tất định, các tùy chọn
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("bad", [
    {"variant": "b3", "num_layers": 3}, {"variant": "ssgnn", "num_layers": 0}, {"gnn_type": "sage"},
    {"variant": "b4"}, {"tree_readout": "max"}, {"d_h": 151}, {"hidden": 5},
])
def test_invalid_configs_are_rejected(bad):
    with pytest.raises(S.ConfigError):
        S.check_model_config({**S.MODEL_DEFAULTS, **bad})


def test_same_seed_same_model_and_mean_readout(data):
    vocabs, b = data
    with torch.no_grad():
        assert torch.equal(make("ssgnn", vocabs, seed=3)(b), make("ssgnn", vocabs, seed=3)(b))
        assert not torch.equal(make("ssgnn", vocabs, seed=3)(b), make("ssgnn", vocabs, seed=4)(b))
        mean = make("ssgnn", vocabs, tree_readout="mean")(b)
    assert mean.shape == (b.num_nodes,) and torch.isfinite(mean).all()


def test_directed_edges_option(data):
    vocabs, b = data
    with torch.no_grad():
        bi, di = make("ssgnn", vocabs), make("ssgnn", vocabs, bidirectional_edges=False)
        assert bi.message_edges(b).size(1) == 2 * b.edge_index.size(1)
        assert di.message_edges(b).size(1) == b.edge_index.size(1)
