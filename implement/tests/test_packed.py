"""Bản đóng gói ``PackedGraphs`` (sửa M-03): lô ghép ra giống hệt ``Batch.from_data_list`` của G-05, nên mô hình cho
cùng logit; lưu/nạp, cache, kiểm tra tập khi đọc theo luồng."""

from __future__ import annotations

import json
import random

import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("torch_geometric")

from sbpvd.features import tensorize as T  # noqa: E402
from sbpvd.features.vocab import build_vocabs  # noqa: E402
from sbpvd.graph import mock  # noqa: E402
from sbpvd.models import ssgnn as S  # noqa: E402
from sbpvd.train import train as TR  # noqa: E402
from sbpvd.train.packed import PackedBatch, PackedGraphs, PackError  # noqa: E402


@pytest.fixture(scope="module")
def graphs():
    return mock.generate(30, seed=11)


@pytest.fixture(scope="module")
def vocabs(graphs):
    return build_vocabs(graphs[:20], split="train")


@pytest.fixture(scope="module")
def packed(graphs, vocabs):
    return PackedGraphs.from_graphs(graphs, vocabs)


def _orders(n):
    rng = random.Random(0)
    yield list(range(n))
    yield [5]
    yield [n - 1, 0, 3]
    for _ in range(5):
        yield rng.sample(range(n), rng.randint(2, n))


def test_batch_matches_pyg_collate_exactly(graphs, vocabs, packed):
    items = T.tensorize(graphs, vocabs)
    for idx in _orders(len(graphs)):
        ref = T.collate([items[i] for i in idx])
        got = packed.batch(idx)
        for key in PackedBatch.TENSORS:
            a, b = getattr(ref, key), getattr(got, key)
            assert a.dtype == b.dtype, key
            assert a.shape == b.shape, key
            assert torch.equal(a, b), key
        assert got.num_nodes == ref.num_nodes and got.num_graphs == ref.num_graphs


@pytest.mark.parametrize("name", ["ssgnn", "b2", "b3", "rq3-gcn", "rq3-ggnn", "rq3-gat", "rq3-gatv2", "legacy/ssgnn",
                                  "legacy/b2", "legacy/b3"])
def test_model_gives_same_logits_on_packed_batches(graphs, vocabs, packed, name):
    cfg = S.load_config(S.ROOT / "configs" / "model" / f"{name}.yaml")
    cfg["model"].update({"d_x": 16, "d_h": 16})
    torch.manual_seed(0)
    model = S.build_model(S.resolve_model_config(cfg["model"]), vocabs).eval()
    items = T.tensorize(graphs, vocabs)
    with torch.no_grad():
        for idx in _orders(len(graphs)):
            assert torch.equal(model(T.collate([items[i] for i in idx])), model(packed.batch(idx)))


def test_score_items_and_labels_match_graphset(graphs, vocabs, packed):
    data = TR.GraphSet.build(graphs, vocabs)
    torch.manual_seed(0)
    model = S.build_model(S.resolve_model_config({"arch": "paper", "d_x": 16, "d_h": 16}), vocabs)
    a = TR.score_items(model, data.items, 4)
    b = TR.score_items(model, packed, 4)
    assert all(torch.equal(x, y) for x, y in zip(a, b)) and len(a) == len(b)
    assert TR.count_labels(data.items) == TR.count_labels(packed)
    assert TR.evaluate(model, data, 4, "cpu") == TR.evaluate(model, packed, 4, "cpu")
    assert packed.contracts == data.contracts


def test_save_load_roundtrip_and_digest(tmp_path, packed):
    path = packed.save(tmp_path / "p.npz")
    again = PackedGraphs.load(path)
    assert again.digest() == packed.digest()
    assert again.graph_ids == packed.graph_ids and again.contract_keys == packed.contract_keys
    for key in PackedGraphs.ARRAYS:
        assert getattr(again, key).dtype == getattr(packed, key).dtype


def test_digest_changes_with_content(graphs, vocabs, packed):
    assert PackedGraphs.from_graphs(graphs[:-1], vocabs).digest() != packed.digest()


def _write(path, graphs):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for g in graphs:
            f.write(json.dumps(g) + "\n")
    return path


def test_from_file_checks_split_and_uses_cache(tmp_path, graphs, vocabs):
    path = _write(tmp_path / "train.jsonl", graphs[:10])
    manifest = {g["sample_id"]: "train" for g in graphs[:10]}
    logs = []
    a = PackedGraphs.from_file(path, vocabs, split="train", manifest=manifest, manifest_hash="h",
                               cache_dir=tmp_path / "cache", log=logs.append)
    b = PackedGraphs.from_file(path, vocabs, split="train", manifest=manifest, manifest_hash="h",
                               cache_dir=tmp_path / "cache", log=logs.append)
    assert a.digest() == b.digest() and any("cache" in m for m in logs)
    assert b.meta["split"] == "train" and b.meta["split_check"] == "manifest"
    with pytest.raises(TR.SplitLeakError):
        PackedGraphs.from_file(path, vocabs, split="val", manifest=manifest)
    with pytest.raises(TR.SplitLeakError):
        PackedGraphs.from_file(path, vocabs, split="test", manifest={**manifest})
    leaky = _write(tmp_path / "leak.jsonl", graphs[:11])
    with pytest.raises(TR.SplitLeakError):
        PackedGraphs.from_file(leaky, vocabs, split="train", manifest=manifest)


def test_rejects_other_schema_and_empty(graphs, vocabs):
    bad = {**graphs[0], "schema_version": "graph-v9"}
    with pytest.raises(PackError):
        PackedGraphs.from_graphs([bad], vocabs)
    no_vuln = {**graphs[0], "schema_version": "graph-v2"}  # graph-v2 thiếu vulnerability: báo lỗi rõ, không KeyError
    no_vuln.pop("vulnerability", None)
    with pytest.raises(PackError, match="vulnerability"):
        PackedGraphs.from_graphs([no_vuln], vocabs)
    with pytest.raises(PackError):
        PackedGraphs.from_graphs([], vocabs)


def test_train_model_refuses_mismatched_packed_inputs(graphs, vocabs, packed):
    cfg = {"model": {"d_x": 16, "d_h": 16}, "train": {"max_epochs": 1}}
    with pytest.raises(TR.TrainError):  # thiếu từ vựng
        TR.train_model(cfg, packed, packed, split_manifest=None)
    other = build_vocabs(graphs[:5], split="train", min_freq=1)
    with pytest.raises(TR.TrainError):  # từ vựng khác bản đóng gói
        TR.train_model(cfg, packed, packed, split_manifest=None, vocabs=other)
    manifest = {g["sample_id"]: "train" for g in graphs}
    with pytest.raises(TR.SplitLeakError):  # bản đóng gói chưa kiểm tra với manifest
        TR.train_model(cfg, packed, packed, split_manifest=manifest, vocabs=vocabs)
