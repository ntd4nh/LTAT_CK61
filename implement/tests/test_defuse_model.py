"""Cạnh def-use trong tensor, bản đóng gói và mô hình (X-05, def-use-spec.md mục 8.1).

- ``graph-v1`` vẫn cho ``tensor-v2``/``packed-v2`` như trước (không có ``data_edge_index``);
- ``graph-v2`` cho ``tensor-v3``/``packed-v3``: ``data_edge_index`` là D' (cạnh def-use chưa có trong CFG theo chiều
  nào), lô đóng gói giống hệt ``Batch.from_data_list``;
- cấu hình không có ``data_edges`` giữ nguyên ``config_hash``; ``ssgnn-du`` mang trọng số của SS-GNN cho logit giống
  hệt SS-GNN khi D' rỗng.
"""

from __future__ import annotations

import copy
import random

import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("torch_geometric")

from sbpvd.features import tensorize as T  # noqa: E402
from sbpvd.features.vocab import build_vocabs  # noqa: E402
from sbpvd.graph import mock  # noqa: E402
from sbpvd.graph.defuse import extra_data_edges  # noqa: E402
from sbpvd.models import ssgnn as S  # noqa: E402
from sbpvd.train import train as TR  # noqa: E402
from sbpvd.train.packed import FORMAT, FORMAT_V3, PackedBatch, PackedGraphs, PackError  # noqa: E402


def to_v2(g: dict, rng: random.Random, with_edges: bool = True) -> dict:
    """Đồ thị giả ``graph-v2``: cạnh def-use gồm vài cạnh trùng CFG (phải bị bỏ khỏi D') và vài cạnh mới."""
    live = [n["id"] for n in g["nodes"] if not n["virtual"] and not n["unreachable"]]
    pairs: set[tuple[int, int]] = set()
    if with_edges and len(live) >= 2:
        cfg = [(s, d) for s, d, _ in g["edges"] if s in live and d in live]
        pairs |= set(rng.sample(cfg, min(2, len(cfg))))
        pairs |= {(d, s) for s, d in rng.sample(cfg, min(1, len(cfg)))}
        for _ in range(3):
            a, b = rng.sample(live, 2)
            pairs.add((a, b))
    out = {"schema_version": "graph-v2", "vulnerability": "reentrancy"}
    out.update({k: v for k, v in g.items() if k != "schema_version"})
    out["nodes"] = [{**n, "arith_ops": []} for n in g["nodes"]]
    out["data_edges"] = [list(p) for p in sorted(pairs)]
    return out


@pytest.fixture(scope="module")
def graphs():
    return mock.generate(30, seed=11)


@pytest.fixture(scope="module")
def graphs_v2(graphs):
    rng = random.Random(5)
    return [to_v2(g, rng) for g in graphs]


@pytest.fixture(scope="module")
def vocabs(graphs):
    return build_vocabs(graphs[:20], split="train")


def _orders(n):
    rng = random.Random(0)
    yield list(range(n))
    yield [5]
    yield [n - 1, 0, 3]
    for _ in range(4):
        yield rng.sample(range(n), rng.randint(2, n))


def test_v1_keeps_old_formats(graphs, vocabs):
    data = T.graph_to_data(graphs[0], vocabs)
    assert "data_edge_index" not in data
    packed = PackedGraphs.from_graphs(graphs, vocabs)
    assert packed.format == FORMAT == "packed-v2" and packed.meta["format"] == FORMAT
    assert not packed.has_data_edges and packed.arrays() == PackedGraphs.ARRAYS
    assert "graph_schema" not in packed.meta and "vulnerability" not in packed.meta
    assert packed.batch([0, 1]).data_edge_index is None


def test_extra_data_edges_drops_cfg_pairs_in_both_directions(graphs_v2):
    seen_dropped = False
    for g in graphs_v2:
        cfg = {(s, d) for s, d, _ in g["edges"]}
        extra = extra_data_edges(g)
        for d, u in extra:
            assert (d, u) not in cfg and (u, d) not in cfg
        dropped = [tuple(e) for e in g["data_edges"] if tuple(e) not in set(extra)]
        assert all(e in cfg or e[::-1] in cfg for e in dropped)
        seen_dropped |= bool(dropped)
    assert seen_dropped


def test_v2_tensor_and_packed_batch_match(graphs_v2, vocabs):
    items = T.tensorize(graphs_v2, vocabs)
    for g, d in zip(graphs_v2, items):
        assert d.data_edge_index.tolist() == [[a for a, _ in extra_data_edges(g)], [b for _, b in extra_data_edges(g)]]
    packed = PackedGraphs.from_graphs(graphs_v2, vocabs)
    assert packed.format == FORMAT_V3 and packed.meta["graph_schema"] == "graph-v2"
    assert packed.meta["vulnerability"] == "reentrancy"
    for idx in _orders(len(graphs_v2)):
        ref = T.collate([items[i] for i in idx])
        got = packed.batch(idx)
        for key in PackedBatch.TENSORS + ("data_edge_index",):
            a, b = getattr(ref, key), getattr(got, key)
            assert a.dtype == b.dtype and a.shape == b.shape and torch.equal(a, b), key


def test_v2_save_load_and_digest(graphs, graphs_v2, vocabs, tmp_path):
    v1 = PackedGraphs.from_graphs(graphs, vocabs)
    v2 = PackedGraphs.from_graphs(graphs_v2, vocabs)
    assert v1.digest() != v2.digest()
    back = PackedGraphs.load(v2.save(tmp_path / "p.npz"))
    assert back.digest() == v2.digest() and back.format == FORMAT_V3
    back1 = PackedGraphs.load(v1.save(tmp_path / "p1.npz"))
    assert back1.digest() == v1.digest() and not back1.has_data_edges
    # cùng nội dung, chỉ khác có D' rỗng: vẫn là định dạng khác, digest khác
    empty = PackedGraphs.from_graphs([to_v2(g, random.Random(0), with_edges=False) for g in graphs], vocabs)
    assert empty.has_data_edges and int(empty.d_off[-1]) == 0 and empty.digest() != v1.digest()


def test_mixed_schemas_or_vulnerabilities_are_rejected(graphs, graphs_v2, vocabs):
    with pytest.raises(PackError, match="lẫn"):
        PackedGraphs.from_graphs([graphs_v2[0], graphs[1]], vocabs)
    other = copy.deepcopy(graphs_v2[1])
    other["vulnerability"] = "integer-overflow"
    with pytest.raises(PackError, match="lỗ hổng"):
        PackedGraphs.from_graphs([graphs_v2[0], other], vocabs)
    with pytest.raises(TR.TrainError, match="lẫn"):
        TR.GraphSet.build([graphs_v2[0], graphs[1]], vocabs)


def test_config_without_data_edges_keeps_hash():
    base = S.load_config(S.ROOT / "configs" / "model" / "ssgnn.yaml")
    du = S.load_config(S.ROOT / "configs" / "model" / "ssgnn-du.yaml")
    assert "data_edges" not in base["model"]
    assert {k: v for k, v in du["model"].items() if k != "data_edges"} == base["model"] and du["model"]["data_edges"]
    assert du["train"] == base["train"]
    off = copy.deepcopy(base)
    off["model"]["data_edges"] = False
    off["model"] = S.resolve_model_config(off["model"])
    assert off == base and TR.config_hash(off) == TR.config_hash(base)
    assert TR.config_hash(du) != TR.config_hash(base)
    assert S.architecture_id(du["model"]) == "paper/typeattn+du/" + S.STMT_TYPES_VERSION
    assert S.architecture_id(base["model"]) == "paper/typeattn/" + S.STMT_TYPES_VERSION
    with pytest.raises(S.ConfigError, match="data_edges"):
        S.resolve_model_config({"arch": "paper", "data_edges": "yes"})
    with pytest.raises(S.ConfigError, match="num_layers"):
        S.resolve_model_config({"arch": "paper", "variant": "b3", "num_layers": 0, "data_edges": True})
    with pytest.raises(S.ConfigError, match="khóa lạ"):
        S.resolve_model_config({"data_edges": True})  # kiến trúc cũ không có khóa này


def _pair(vocabs):
    cfg = S.load_config(S.ROOT / "configs" / "model" / "ssgnn.yaml")["model"]
    cfg.update({"d_x": 16, "d_h": 16})
    torch.manual_seed(0)
    base = S.build_model(S.resolve_model_config(cfg), vocabs).eval()
    du = S.build_model(S.resolve_model_config({**cfg, "data_edges": True}), vocabs).eval()
    du.load_state_dict(base.state_dict())
    return base, du


def test_empty_extra_edges_give_identical_logits(graphs, vocabs):
    base, du = _pair(vocabs)
    rng = random.Random(1)
    # D' rỗng: cạnh def-use chỉ gồm cặp đã có trong CFG
    v2 = []
    for g in graphs:
        h = to_v2(g, rng, with_edges=False)
        h["data_edges"] = sorted([s, d] for s, d, _ in g["edges"][:2] if s != d)
        v2.append(h)
    packed1 = PackedGraphs.from_graphs(graphs, vocabs)
    packed2 = PackedGraphs.from_graphs(v2, vocabs)
    assert int(packed2.d_off[-1]) == 0
    with torch.no_grad():
        for idx in _orders(len(graphs)):
            assert torch.equal(base(packed1.batch(idx)), du(packed2.batch(idx)))


def test_extra_edges_change_logits_and_need_graph_v2(graphs, graphs_v2, vocabs):
    base, du = _pair(vocabs)
    p1 = PackedGraphs.from_graphs(graphs, vocabs)
    p2 = PackedGraphs.from_graphs(graphs_v2, vocabs)
    assert int(p2.d_off[-1]) > 0
    idx = list(range(len(graphs)))
    with torch.no_grad():
        assert not torch.equal(base(p1.batch(idx)), du(p2.batch(idx)))
        assert torch.equal(base(p1.batch(idx)), base(p2.batch(idx)))  # SS-GNN bỏ qua data_edge_index
        with pytest.raises(ValueError, match="data_edge_index"):
            du(p1.batch(idx))


def test_train_and_predict_on_graph_v2(graphs_v2, vocabs, tmp_path):
    cfg = S.load_config(S.ROOT / "configs" / "model" / "ssgnn-du.yaml")
    cfg["model"].update({"d_x": 16, "d_h": 16})
    cfg["train"].update({"max_epochs": 2, "patience": 1, "batch_size": 8})
    TR.train_run(cfg, graphs_v2[:20], graphs_v2[20:], tmp_path / "run", split_manifest=None, vocabs=vocabs,
                 run_id="du-test")
    model, _, meta = TR.load_checkpoint(tmp_path / "run" / "checkpoint.pt")
    from sbpvd.train.predict import predict
    rows = predict(model, vocabs, meta, graphs_v2[20:])
    assert len(rows) == sum(1 for g in graphs_v2[20:] for n in g["nodes"] if not n["virtual"])
    assert {r["method"] for r in rows} == {"ssgnn"}
    assert meta["schema_versions"]["graph"] == "graph-v2" and meta["schema_versions"]["tensor"] == "tensor-v3"
    assert meta["data"]["vulnerability"] == "reentrancy"
    assert meta["architecture"].startswith("paper/typeattn+du/")
    with pytest.raises(TR.TrainError, match="data_edges"):
        TR.train_model(cfg, [g for g in mock.generate(6, seed=3)], mock.generate(4, seed=4), split_manifest=None,
                       vocabs=vocabs)


def test_graph_v1_checkpoint_keeps_old_keys(graphs, vocabs, tmp_path):
    cfg = S.load_config(S.ROOT / "configs" / "model" / "ssgnn.yaml")
    cfg["model"].update({"d_x": 16, "d_h": 16})
    cfg["train"].update({"max_epochs": 1, "patience": 1, "batch_size": 8})
    TR.train_run(cfg, graphs[:20], graphs[20:], tmp_path / "run", split_manifest=None, vocabs=vocabs, run_id="v1")
    _, _, meta = TR.load_checkpoint(tmp_path / "run" / "checkpoint.pt")
    assert meta["schema_versions"]["graph"] == "graph-v1" and meta["schema_versions"]["tensor"] == "tensor-v2"
    assert "vulnerability" not in meta["data"]
