"""Kiểm tra xuất dự đoán ``prediction-v1`` (việc M-04).

Tiêu chí hoàn thành:
  1. đầu ra qua validator (S-03), kể cả phủ đủ nút câu lệnh của tệp đồ thị;
  2. số dòng bằng số nút không ảo;
  3. chạy hai lần cho kết quả giống hệt (từng byte).
Kèm: τ lấy đúng từ checkpoint; dự đoán lại validation ra đúng F1 mà M-03 đã ghi; từ vựng khác hash, đồ thị sai
schema, điểm không hữu hạn đều bị từ chối và không ghi tệp.
"""

from __future__ import annotations

import hashlib
import json

import pytest

torch = pytest.importorskip("torch", reason='cần nhóm ml: xem README, mục "Cài thêm khi cần"')
pytest.importorskip("torch_geometric", reason='cần nhóm ml: xem README, mục "Cài thêm khi cần"')

from sbpvd.eval.validate import validate_prediction_records  # noqa: E402
from sbpvd.features.vocab import build_vocabs  # noqa: E402
from sbpvd.graph import mock  # noqa: E402
from sbpvd.models import ssgnn as S  # noqa: E402
from sbpvd.train import predict as P  # noqa: E402
from sbpvd.train import train as TR  # noqa: E402

CONFIGS = {v: S.ROOT / "configs" / "model" / f"{v}.yaml" for v in S.VARIANTS}


def small_cfg(variant="ssgnn", **train):
    cfg = S.load_config(CONFIGS[variant])
    cfg["model"].update(d_x=16, d_h=16)
    cfg["train"].update({"lr": 0.01, "max_epochs": 3, "batch_size": 4, **train})
    return cfg


@pytest.fixture(scope="module")
def graphs():
    return mock.generate(70, seed=11)


@pytest.fixture(scope="module")
def files(graphs, tmp_path_factory):
    d = tmp_path_factory.mktemp("graphs")
    paths = {"train": d / "train.jsonl", "val": d / "val.jsonl", "test": d / "test.jsonl"}
    mock.write_jsonl(graphs[:40], paths["train"])
    mock.write_jsonl(graphs[40:52], paths["val"])
    mock.write_jsonl(graphs[52:], paths["test"])
    return paths


@pytest.fixture(scope="module")
def run(graphs, tmp_path_factory):
    """Checkpoint M-03 nhỏ; batch_size = 4 để tệp test (18 đồ thị) có nhiều lô, lô cuối thiếu."""
    res = TR.train_model(small_cfg(seed=2), graphs[:40], graphs[40:52], split_manifest=None, run_id="m04")
    run_dir = tmp_path_factory.mktemp("run") / "m04"
    TR.write_run(res, run_dir)
    return run_dir


def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def stmt_nodes(gs):
    return [(g["graph_id"], n["id"]) for g in gs for n in g["nodes"] if not n["virtual"]]


# ---------------------------------------------------------------------------
# 1–3. Validator, số dòng, chạy hai lần
# ---------------------------------------------------------------------------

def test_output_passes_validator_with_coverage(run, files, graphs, tmp_path):
    out, count = P.predict_file(run / "checkpoint.pt", files["test"], tmp_path / "p.jsonl")
    rows = read(out)
    assert validate_prediction_records(enumerate(rows, start=1), graphs[52:]) == []
    assert count == len(rows)


def test_one_line_per_non_virtual_node_in_order(run, files, graphs, tmp_path):
    out, count = P.predict_file(run / "checkpoint.pt", files["test"], tmp_path / "p.jsonl")
    rows = read(out)
    assert count == len(rows) == len(stmt_nodes(graphs[52:]))
    assert [(r["graph_id"], r["node_id"]) for r in rows] == stmt_nodes(graphs[52:])


def test_two_runs_give_identical_bytes(run, files, tmp_path):
    a, _ = P.predict_file(run / "checkpoint.pt", files["test"], tmp_path / "a.jsonl")
    b, _ = P.predict_file(run / "checkpoint.pt", files["test"], tmp_path / "b.jsonl")
    assert hashlib.sha256(a.read_bytes()).digest() == hashlib.sha256(b.read_bytes()).digest()


def test_chunking_does_not_change_scores(run, graphs, monkeypatch):
    model, vocabs, meta = TR.load_checkpoint(run / "checkpoint.pt")
    whole = P.predict(model, vocabs, meta, graphs[40:])
    monkeypatch.setattr(P, "CHUNK_BATCHES", 1)  # tensor hóa từng lô một
    assert P.predict(model, vocabs, meta, graphs[40:]) == whole


# ---------------------------------------------------------------------------
# Nội dung dòng: τ, run_id, method, seed, trường lấy từ đồ thị
# ---------------------------------------------------------------------------

def test_rows_use_checkpoint_threshold_and_run(run, files, graphs, tmp_path):
    _, _, meta = TR.load_checkpoint(run / "checkpoint.pt")
    rows = read(P.predict_file(run / "checkpoint.pt", files["test"], tmp_path / "p.jsonl")[0])
    assert {r["threshold"] for r in rows} == {meta["threshold"]}
    assert {(r["run_id"], r["method"], r["seed"], r["schema_version"]) for r in rows} == {("m04", "ssgnn", 2, "prediction-v1")}
    assert all(r["pred"] == int(r["score"] >= r["threshold"]) and 0 <= r["score"] <= 1 for r in rows)
    assert "label" not in rows[0] and "y" not in rows[0]  # P-04 mục 8.2: không chứa nhãn gốc
    by_key = {(g["graph_id"], n["id"]): (g, n) for g in graphs[52:] for n in g["nodes"]}
    for r in rows:
        g, n = by_key[(r["graph_id"], r["node_id"])]
        assert (r["file_path"], r["contract"], r["span"]) == (g["file_path"], g["contract"], n["span"])


def test_predictions_on_validation_reproduce_checkpoint_f1(run, files, graphs, tmp_path):
    """Dự đoán lại validation bằng M-04 → F1 ở τ đúng bằng F1 tốt nhất M-03 đã ghi (cùng điểm, cùng τ)."""
    _, _, meta = TR.load_checkpoint(run / "checkpoint.pt")
    rows = read(P.predict_file(run / "checkpoint.pt", files["val"], tmp_path / "v.jsonl")[0])
    label = {(g["graph_id"], n["id"]): n["label"] for g in graphs[40:52] for n in g["nodes"]}
    tp = sum(r["pred"] == 1 and label[(r["graph_id"], r["node_id"])] == 1 for r in rows)
    fp = sum(r["pred"] == 1 and label[(r["graph_id"], r["node_id"])] == 0 for r in rows)
    fn = sum(r["pred"] == 0 and label[(r["graph_id"], r["node_id"])] == 1 for r in rows)
    assert tp + fn > 0
    assert 2 * tp / (2 * tp + fp + fn) == meta["val"]["f1"]


def test_scores_equal_validation_scoring_bitwise_full_size(graphs):
    """Với mô hình đủ kích thước (d_h = 150), điểm trên CPU có thể lệch ~1e-7 khi đổi kích thước lô. M-04 phải
    chấm bằng đúng kích thước lô mà M-03 dùng khi chọn τ, để điểm trùng từng bit và τ là một điểm có thật."""
    cfg = S.load_config(CONFIGS["ssgnn"])
    cfg["train"].update(max_epochs=1, batch_size=4)
    res = TR.train_model(cfg, graphs[:40], graphs[40:52], split_manifest=None, run_id="full")
    meta = {k: v for k, v in res.checkpoint.items() if k != "model_state"}
    rows = P.predict(res.model, res.vocabs, meta, graphs[40:52])
    data = TR.GraphSet.build(graphs[40:52], res.vocabs)
    ref = [float(s) for d, p in zip(data.items, TR.score_items(res.model, data.items, 4)) for s in p[d.stmt_mask]]
    assert [r["score"] for r in rows] == ref
    assert meta["threshold"] in {r["score"] for r in rows}


@pytest.mark.parametrize("variant", ["b2", "b3"])
def test_variants_write_their_method_name(graphs, tmp_path, variant):
    res = TR.train_model(small_cfg(variant, max_epochs=1), graphs[:20], graphs[20:30], split_manifest=None,
                         run_id=f"r-{variant}")
    model, vocabs, meta = res.model, res.vocabs, {k: v for k, v in res.checkpoint.items() if k != "model_state"}
    rows = P.predict(model, vocabs, meta, graphs[30:36])
    assert {r["method"] for r in rows} == {variant}
    assert validate_prediction_records(enumerate(rows, start=1), graphs[30:36]) == []


def test_default_output_path_is_inside_run(run, files):
    out, _ = P.predict_file(run / "checkpoint.pt", files["test"])
    assert out == run / "predictions" / "test.jsonl" and out.exists()


# ---------------------------------------------------------------------------
# Lỗi: từ vựng, schema, điểm không hữu hạn, đầu ra sai
# ---------------------------------------------------------------------------

def test_other_vocab_is_rejected_and_nothing_written(run, files, tmp_path, capsys):
    other = build_vocabs(mock.generate(8, seed=123), split="train", min_freq=1)
    vocab_path = other.save(tmp_path / "other_vocab.json")
    out = tmp_path / "p.jsonl"
    code = P.main(["--checkpoint", str(run / "checkpoint.pt"), "--graphs", str(files["test"]), "--out", str(out),
                   "--vocab", str(vocab_path)])
    assert code == 1 and not out.exists()
    assert "từ vựng không khớp" in capsys.readouterr().err
    assert P.main(["--checkpoint", str(run / "checkpoint.pt"), "--graphs", str(files["test"]), "--out", str(out),
                   "--vocab", str(run / "vocab.json")]) == 0


def test_wrong_graph_schema_is_rejected(run, graphs, tmp_path):
    bad = [dict(g) for g in graphs[52:55]]
    bad[1]["schema_version"] = "graph-v2"
    path = tmp_path / "bad.jsonl"
    mock.write_jsonl(bad, path)
    with pytest.raises(P.PredictError, match="graph-v2"):
        P.predict_file(run / "checkpoint.pt", path, tmp_path / "p.jsonl")
    assert not (tmp_path / "p.jsonl").exists() and not (tmp_path / "p.jsonl.tmp").exists()


def test_non_finite_scores_are_rejected(run, graphs, monkeypatch):
    model, vocabs, meta = TR.load_checkpoint(run / "checkpoint.pt")
    monkeypatch.setattr(TR, "score_items", lambda m, items, bs, device="cpu": [torch.full((d.num_nodes,), float("nan")) for d in items])
    with pytest.raises(P.PredictError, match="không hữu hạn"):
        P.predict(model, vocabs, meta, graphs[52:54])


def test_output_failing_validator_is_not_written(run, files, tmp_path, monkeypatch):
    real = P.iter_predictions

    def drop_last(*a, **k):
        rows = list(real(*a, **k))
        return iter(rows[:-1])  # thiếu một nút: validator (phủ đủ nút) phải bắt

    monkeypatch.setattr(P, "iter_predictions", drop_last)
    out = tmp_path / "p.jsonl"
    with pytest.raises(P.PredictError, match="không qua validator"):
        P.predict_file(run / "checkpoint.pt", files["test"], out)
    assert not out.exists() and not out.with_name("p.jsonl.tmp").exists()


def test_cli_writes_file(run, files, tmp_path, capsys):
    out = tmp_path / "cli.jsonl"
    assert P.main(["--checkpoint", str(run / "checkpoint.pt"), "--graphs", str(files["test"]), "--out", str(out)]) == 0
    assert "qua validator prediction-v1" in capsys.readouterr().out
    assert len(out.read_text(encoding="utf-8").splitlines()) == len(stmt_nodes(json.loads(line) for line in
                                                                                files["test"].read_text(encoding="utf-8").splitlines()))
    assert P.main(["--checkpoint", str(tmp_path / "missing.pt"), "--graphs", str(files["test"])]) == 1
