"""Kiểm tra từ vựng và tensor hóa (việc G-05).

Tiêu chí hoàn thành:
  1. API từ chối xây từ vựng khi đầu vào không được đánh dấu là train;
  2. batch k đồ thị giữ đúng số nút, cạnh và độ dời chỉ số (so với xử lý từng đồ thị riêng);
  3. chạy hết mock không lỗi.

Cần nhóm thư viện ``ml`` (torch, torch_geometric); thiếu thì bỏ qua cả tệp kèm hướng dẫn.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

torch = pytest.importorskip("torch", reason='cần nhóm ml: xem README, mục "Cài thêm khi cần"')
pytest.importorskip("torch_geometric", reason='cần nhóm ml: xem README, mục "Cài thêm khi cần"')

from sbpvd.features import tensorize as T  # noqa: E402
from sbpvd.features.vocab import NONE, PAD, UNK, Vocab, VocabError, Vocabs, build_vocabs  # noqa: E402
from sbpvd.graph import mock  # noqa: E402

HAND_GRAPHS = sorted((Path(__file__).parent / "fixtures" / "graph_v1" / "valid").glob("*.json"))


@pytest.fixture(scope="module")
def graphs():
    return mock.generate(200, seed=0)


@pytest.fixture(scope="module")
def vocabs(graphs):
    return build_vocabs(graphs[:150], split="train")


# ---------------------------------------------------------------------------
# 1. Từ vựng
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("split", ["val", "test", "validation", "", "TRAIN"])
def test_refuses_to_build_vocab_from_non_train(graphs, split):
    with pytest.raises(VocabError, match="train"):
        build_vocabs(graphs, split=split)


def test_split_is_a_required_keyword(graphs):
    with pytest.raises(TypeError):
        build_vocabs(graphs)  # type: ignore[call-arg]


def test_vocab_specials_unk_none_and_min_freq():
    g = {"nodes": [{"ast": {"types": ["A", "A", "B"], "values": ["", "x", "x"], "parent": [-1, 0, 0]}}]}
    v = build_vocabs([g], split="train", min_freq=2)
    assert v.types.itos[:3] == (PAD, UNK, NONE) and v.values.itos[:3] == (PAD, UNK, NONE)
    assert v.types.encode("A") >= 3 and v.types.encode("B") == v.types.stoi[UNK]  # B chỉ gặp 1 lần
    assert v.values.encode("") == v.values.stoi[NONE] and v.values.encode("x") >= 3
    assert v.values.encode("chưa thấy") == v.values.stoi[UNK]


def test_vocab_is_deterministic_and_hash_tracks_content(graphs):
    a, b = build_vocabs(graphs[:150], split="train"), build_vocabs(list(reversed(graphs[:150])), split="train")
    assert a == b and a.hash == b.hash
    assert build_vocabs(graphs[:50], split="train").hash != a.hash
    assert build_vocabs(graphs[:150], split="train", min_freq=1).hash != a.hash


def test_vocab_save_load_round_trip_and_tamper_detection(tmp_path, vocabs):
    path = vocabs.save(tmp_path / "vocab.json")
    assert Vocabs.load(path) == vocabs
    d = json.loads(path.read_text(encoding="utf-8"))
    d["values"].append("token-lạ")
    path.write_text(json.dumps(d), encoding="utf-8")
    with pytest.raises(VocabError, match="hash"):
        Vocabs.load(path)
    with pytest.raises(VocabError):
        Vocab(("x",))


# ---------------------------------------------------------------------------
# Một đồ thị
# ---------------------------------------------------------------------------

def test_tree_heights():
    #      0
    #    1   4
    #   2 3   5
    assert T.tree_heights([-1, 0, 1, 1, 0, 4]) == [2, 1, 0, 0, 1, 0]
    assert T.tree_heights([-1]) == [0]
    with pytest.raises(T.TensorizeError):
        T.tree_heights([-1, 2, 0])


def test_single_graph_tensors_match_the_graph(graphs, vocabs):
    g = graphs[0]
    d = T.graph_to_data(g, vocabs)
    n = len(g["nodes"])
    sizes = [len(node["ast"]["types"]) for node in g["nodes"]]
    assert d.num_nodes == n and d.x_type.size(0) == d.x_value.size(0) == sum(sizes)
    assert d.tree_edge_index.size(1) == sum(sizes) - n
    assert d.edge_index.size(1) == d.edge_type.size(0) == len(g["edges"])
    assert d.y.tolist() == [node["label"] for node in g["nodes"]]
    assert d.stmt_mask.tolist() == [not node["virtual"] for node in g["nodes"]]
    assert d.has_call.tolist() == [node["call_kind"] is not None for node in g["nodes"]]
    # gốc cây: không có cha, thuộc đúng nút câu lệnh, token đúng
    has_parent = set(d.tree_edge_index[0].tolist())
    for i, node in enumerate(g["nodes"]):
        r = int(d.tree_root[i])
        assert r not in has_parent and int(d.tree_owner[r]) == i
        assert vocabs.types.itos[int(d.x_type[r])] in (node["ast"]["types"][0], UNK)
    # cạnh cây: cha cùng nút câu lệnh với con, độ cao cha > con
    for c, p in d.tree_edge_index.t().tolist():
        assert d.tree_owner[c] == d.tree_owner[p] and d.tree_height[p] > d.tree_height[c]
    assert [T.EDGE_TYPES[t] for t in d.edge_type.tolist()] == [e[2] for e in g["edges"]]


# ---------------------------------------------------------------------------
# 2. Batch giữ đúng số lượng và độ dời chỉ số
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("k", [1, 2, 7, 32])
def test_batch_matches_graphs_one_by_one(graphs, vocabs, k):
    items = T.tensorize(graphs[10:10 + k], vocabs)
    b = T.collate(items)
    assert b.num_graphs == k
    assert b.num_nodes == sum(d.num_nodes for d in items)
    assert b.x_type.size(0) == sum(d.x_type.size(0) for d in items)
    assert b.edge_index.size(1) == sum(d.edge_index.size(1) for d in items)
    assert b.tree_edge_index.size(1) == sum(d.tree_edge_index.size(1) for d in items)
    node_off = tree_off = edge_off = tedge_off = 0
    for i, d in enumerate(items):
        n, t, e, te = d.num_nodes, d.x_type.size(0), d.edge_index.size(1), d.tree_edge_index.size(1)
        assert torch.equal(b.edge_index[:, edge_off:edge_off + e] - node_off, d.edge_index)
        assert torch.equal(b.tree_edge_index[:, tedge_off:tedge_off + te] - tree_off, d.tree_edge_index)
        assert torch.equal(b.tree_owner[tree_off:tree_off + t] - node_off, d.tree_owner)
        assert torch.equal(b.tree_root[node_off:node_off + n] - tree_off, d.tree_root)
        for name in ("x_type", "x_value", "tree_height"):
            assert torch.equal(getattr(b, name)[tree_off:tree_off + t], getattr(d, name))
        for name in ("y", "stmt_mask", "has_call"):
            assert torch.equal(getattr(b, name)[node_off:node_off + n], getattr(d, name))
        assert torch.equal(b.batch[node_off:node_off + n], torch.full((n,), i))
        assert b.graph_id[i] == d.graph_id
        node_off, tree_off, edge_off, tedge_off = node_off + n, tree_off + t, edge_off + e, tedge_off + te


def test_batch_roots_and_owners_stay_consistent(graphs, vocabs):
    b = T.collate(T.tensorize(graphs[:16], vocabs))
    assert torch.equal(b.tree_owner[b.tree_root], torch.arange(b.num_nodes))
    child, parent = b.tree_edge_index
    assert torch.equal(b.tree_owner[child], b.tree_owner[parent])
    assert int(b.edge_index.max()) < b.num_nodes and int(b.tree_edge_index.max()) < b.x_type.size(0)


# ---------------------------------------------------------------------------
# 3. Chạy hết mock, đồ thị viết tay và cache
# ---------------------------------------------------------------------------

def test_tensorize_all_mock_graphs(graphs, vocabs):
    items = T.tensorize(graphs, vocabs)
    assert len(items) == 200
    stats = T.summarize(items)
    assert stats["statement_nodes"] == sum(1 for g in graphs for n in g["nodes"] if not n["virtual"])
    assert stats["unk_type"] + stats["unk_value"] < stats["tree_nodes"] * 2


def test_tensorize_hand_written_graphs(vocabs):
    """4 đồ thị viết tay của S-02 (từ fixture P-03, có cả bản 0.4.26) cũng tensor hóa được và gộp batch đúng."""
    assert len(HAND_GRAPHS) >= 4
    hand = [json.loads(p.read_text(encoding="utf-8")) for p in HAND_GRAPHS]
    items = T.tensorize(hand, vocabs)
    for g, d in zip(hand, items):
        assert d.num_nodes == len(g["nodes"]) and d.y.tolist() == [n["label"] for n in g["nodes"]]
    b = T.collate(items)
    assert b.num_nodes == sum(len(g["nodes"]) for g in hand)


def test_cache_round_trip_and_invalidation(tmp_path, graphs, vocabs):
    gpath = mock.write_jsonl(graphs[:20], tmp_path / "g.jsonl")
    first, cached = T.load_or_tensorize(gpath, vocabs, tmp_path / "cache")
    assert not cached
    again, cached = T.load_or_tensorize(gpath, vocabs, tmp_path / "cache")
    assert cached and len(again) == len(first)
    assert all(torch.equal(a.x_type, b.x_type) and torch.equal(a.edge_index, b.edge_index) for a, b in zip(first, again))
    other = build_vocabs(graphs[:20], split="train", min_freq=1)
    assert T.cache_key(gpath, other) != T.cache_key(gpath, vocabs)


def test_cli(tmp_path, graphs):
    from sbpvd.features import vocab as V

    gpath = mock.write_jsonl(graphs[:30], tmp_path / "g.jsonl")
    vpath = tmp_path / "vocab.json"
    assert V.main(["--graphs", str(gpath), "--split", "val", "--out", str(vpath)]) == 1 and not vpath.exists()
    assert V.main(["--graphs", str(gpath), "--split", "train", "--out", str(vpath)]) == 0
    assert T.main(["--graphs", str(gpath), "--vocab", str(vpath), "--cache-dir", str(tmp_path / "c")]) == 0
