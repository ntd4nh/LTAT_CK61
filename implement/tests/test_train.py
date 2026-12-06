"""Kiểm tra huấn luyện, chọn ngưỡng, lưu và nạp checkpoint (việc M-03).

Tiêu chí hoàn thành:
  1. học thuộc được 1–2 đồ thị mock (dự đoán đúng toàn bộ nút);
  2. lưu → nạp → dự đoán trên batch cố định cho kết quả giống hệt;
  3. nạp checkpoint với từ vựng khác hash thì báo lỗi rõ ràng.
Kèm các phần của P-04 mục 4 và 5.2: trọng số lớp, dừng sớm, chọn ngưỡng (hòa lấy ngưỡng lớn hơn), seed, khóa
tập test bằng split manifest, nội dung checkpoint, dòng lệnh.
"""

from __future__ import annotations

import json
import random
from fractions import Fraction

import pytest

torch = pytest.importorskip("torch", reason='cần nhóm ml: xem README, mục "Cài thêm khi cần"')
pytest.importorskip("torch_geometric", reason='cần nhóm ml: xem README, mục "Cài thêm khi cần"')

from sbpvd.features import tensorize as T  # noqa: E402
from sbpvd.features.vocab import Vocabs, build_vocabs  # noqa: E402
from sbpvd.graph import mock  # noqa: E402
from sbpvd.models import ssgnn as S  # noqa: E402
from sbpvd.train import train as TR  # noqa: E402

CONFIGS = {v: S.ROOT / "configs" / "model" / f"{v}.yaml" for v in S.VARIANTS}
SMALL = {"d_x": 16, "d_h": 16, "dropout": 0.0}


def cfg_for(variant: str = "ssgnn", model: dict | None = None, **train) -> dict:
    cfg = S.load_config(CONFIGS[variant])
    cfg["model"].update({**SMALL, **(model or {})})
    cfg["train"].update(train)
    return cfg


def has_positive(g: dict) -> bool:
    return any(n["label"] == 1 for n in g["nodes"])


@pytest.fixture(scope="module")
def graphs():
    return mock.generate(40, seed=3)


@pytest.fixture(scope="module")
def two(graphs):
    return [g for g in graphs if has_positive(g)][:2]


@pytest.fixture(scope="module")
def trained(graphs):
    """Một lần huấn luyện ngắn trên 30 đồ thị, validation 10 đồ thị (dùng chung cho các test lưu/nạp)."""
    return TR.train_model(cfg_for(lr=0.01, max_epochs=4, batch_size=8), graphs[:30], graphs[30:],
                          split_manifest=None, run_id="t-run")


@pytest.fixture(scope="module")
def saved(trained, tmp_path_factory):
    run_dir = tmp_path_factory.mktemp("run")
    summary = TR.write_run(trained, run_dir)
    return run_dir, summary


# ---------------------------------------------------------------------------
# 1. Học thuộc 1–2 đồ thị mock
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("variant", S.VARIANTS)
def test_memorizes_two_mock_graphs(two, variant):
    assert len(two) == 2 and all(has_positive(g) for g in two)
    cfg = cfg_for(variant, lr=0.01, max_epochs=200, patience=30)
    res = TR.train_model(cfg, two, two, split_manifest=None, min_freq=1)
    tau = res.checkpoint["threshold"]
    probs = TR.score_items(res.model, TR.GraphSet.build(two, res.vocabs).items, 32)
    wrong = [(g["graph_id"], n["id"]) for g, p in zip(two, probs) for n in g["nodes"]
             if not n["virtual"] and int(float(p[n["id"]]) >= tau) != n["label"]]
    assert wrong == []
    assert res.checkpoint["val"]["f1"] == 1.0
    assert res.log[res.checkpoint["best_epoch"] - 1]["train_loss"] < res.log[0]["train_loss"]


# ---------------------------------------------------------------------------
# 2. Lưu → nạp → dự đoán giống hệt
# ---------------------------------------------------------------------------

def test_save_load_predict_identical(trained, saved, graphs):
    run_dir, _ = saved
    model, vocabs, meta = TR.load_checkpoint(run_dir / "checkpoint.pt")
    assert vocabs.hash == trained.vocabs.hash
    batch = T.collate(T.tensorize(graphs[30:], vocabs))
    trained.model.eval()
    with torch.no_grad():
        assert torch.equal(trained.model(batch), model(batch))
    for k, v in trained.model.state_dict().items():
        assert torch.equal(v, model.state_dict()[k]), k
    assert meta["threshold"] == trained.checkpoint["threshold"]
    assert meta["threshold_contract"] == trained.checkpoint["threshold_contract"]


def test_saved_validation_scores_reproduce_threshold_choice(trained, saved, graphs):
    """Nạp lại và chấm validation ra đúng F1 và τ đã lưu (cùng hàm chấm điểm, cùng batch)."""
    run_dir, _ = saved
    model, vocabs, meta = TR.load_checkpoint(run_dir / "checkpoint.pt")
    val = TR.evaluate(model, TR.GraphSet.build(graphs[30:], vocabs), meta["config"]["train"]["batch_size"], "cpu")
    assert (val["f1"], val["threshold"]) == (meta["val"]["f1"], meta["threshold"])
    assert val["threshold_contract"] == meta["threshold_contract"]


# ---------------------------------------------------------------------------
# 3. Từ vựng khác hash, checkpoint bị sửa
# ---------------------------------------------------------------------------

def test_load_with_different_vocab_hash_fails_clearly(saved):
    run_dir, _ = saved
    other = build_vocabs(mock.generate(10, seed=99), split="train", min_freq=1)
    good = Vocabs.load(run_dir / "vocab.json")
    assert other.hash != good.hash
    with pytest.raises(TR.CheckpointError) as err:
        TR.load_checkpoint(run_dir / "checkpoint.pt", vocabs=other)
    msg = str(err.value)
    assert "từ vựng không khớp" in msg and other.hash in msg and good.hash in msg
    TR.load_checkpoint(run_dir / "checkpoint.pt", vocabs=good)  # đúng từ vựng thì nạp được


@pytest.mark.parametrize("tamper", ["vocab_hash", "vocab_content", "config", "format", "graph_schema"])
def test_tampered_checkpoint_is_rejected(trained, tmp_path, tamper):
    ckpt = {**trained.checkpoint, "vocab": dict(trained.checkpoint["vocab"]),
            "config": json.loads(json.dumps(trained.checkpoint["config"])),
            "schema_versions": dict(trained.checkpoint["schema_versions"])}
    if tamper == "vocab_hash":
        ckpt["vocab_hash"] = "0" * 16
    elif tamper == "vocab_content":
        ckpt["vocab"]["values"] = ckpt["vocab"]["values"][:-1]
    elif tamper == "config":
        ckpt["config"]["model"]["d_h"] = 32
    elif tamper == "format":
        ckpt["format"] = "checkpoint-v0"
    else:
        ckpt["schema_versions"]["graph"] = "graph-v2"
    path = TR.save_checkpoint(ckpt, tmp_path / "bad.pt")
    with pytest.raises(TR.CheckpointError):
        TR.load_checkpoint(path)


def test_garbage_file_is_rejected(tmp_path):
    path = tmp_path / "x.pt"
    path.write_bytes(b"not a checkpoint")
    with pytest.raises(TR.CheckpointError):
        TR.load_checkpoint(path)


# ---------------------------------------------------------------------------
# Nội dung checkpoint và thư mục run
# ---------------------------------------------------------------------------

def test_checkpoint_has_required_fields(trained, saved):
    ck = trained.checkpoint
    for key in ("model_state", "config", "config_hash", "vocab", "vocab_hash", "schema_versions", "commit",
                "threshold", "threshold_contract", "best_epoch", "seed", "method", "split_check"):
        assert key in ck, key
    assert ck["schema_versions"]["graph"] == "graph-v1" and ck["schema_versions"]["prediction"] == "prediction-v1"
    assert ck["vocab_hash"] == trained.vocabs.hash and ck["config_hash"] == TR.config_hash(ck["config"])
    assert ck["commit"] == "unknown" or len(ck["commit"].split("+")[0]) == 40
    assert 0 <= ck["threshold"] <= 1 and 0 <= ck["threshold_contract"] <= 1
    assert ck["split_check"] == "skipped" and ck["method"] == "ssgnn"
    run_dir, summary = saved
    assert {p.name for p in run_dir.iterdir()} >= {"checkpoint.pt", "vocab.json", "config.yaml", "train_log.jsonl",
                                                    "summary.json"}
    assert summary["checkpoint_sha256"] == TR.file_sha256(run_dir / "checkpoint.pt")
    log = (run_dir / "train_log.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(log) == ck["epochs_run"] == len(trained.log)
    assert set(json.loads(log[0])) >= {"epoch", "train_loss", "val_loss", "val_f1", "val_threshold"}


# ---------------------------------------------------------------------------
# Seed, dừng sớm, trọng số lớp
# ---------------------------------------------------------------------------

def _strip_time(log):
    return [{k: v for k, v in r.items() if k != "seconds"} for r in log]


def test_same_seed_same_weights_and_log(graphs):
    runs = [TR.train_model(cfg_for(lr=0.01, max_epochs=3, batch_size=8, seed=s), graphs[:20], graphs[20:30],
                           split_manifest=None) for s in (5, 5, 6)]
    a, b, c = (r.model.state_dict() for r in runs)
    assert all(torch.equal(a[k], b[k]) for k in a)
    assert _strip_time(runs[0].log) == _strip_time(runs[1].log)
    assert not all(torch.equal(a[k], c[k]) for k in a)


def test_early_stopping_after_patience_epochs(graphs):
    res = TR.train_model(cfg_for(lr=0.0, max_epochs=50, patience=3, batch_size=8), graphs[:10], graphs[10:20],
                         split_manifest=None)
    assert res.checkpoint["epochs_run"] == 4 and res.checkpoint["best_epoch"] == 1
    assert len({r["val_f1"] for r in res.log}) == 1


def test_best_epoch_weights_are_kept(graphs):
    res = TR.train_model(cfg_for(lr=0.01, max_epochs=8, patience=8, batch_size=8), graphs[:20], graphs[20:30],
                         split_manifest=None)
    best = res.checkpoint["best_epoch"]
    assert res.log[best - 1]["val_f1"] == max(r["val_f1"] for r in res.log) == res.checkpoint["val"]["f1"]


def test_loss_ignores_virtual_nodes_and_uses_pos_weight(graphs):
    vocabs = build_vocabs(graphs, split="train")
    batch = T.collate(T.tensorize(graphs[:6], vocabs))
    logits = torch.randn(batch.num_nodes, generator=torch.Generator().manual_seed(0))
    fn = torch.nn.BCEWithLogitsLoss(pos_weight=torch.tensor(7.0))
    loss, n = TR.masked_loss(logits, batch, fn)
    assert n == int(batch.stmt_mask.sum()) < batch.num_nodes
    moved = logits.clone()
    moved[~batch.stmt_mask] += 100.0  # đổi logit của nút ảo: loss không được đổi
    assert torch.equal(TR.masked_loss(moved, batch, fn)[0], loss)
    m, y = batch.stmt_mask, batch.y[batch.stmt_mask].float()
    x = logits[m]
    manual = -(7.0 * y * torch.nn.functional.logsigmoid(x) + (1 - y) * torch.nn.functional.logsigmoid(-x)).mean()
    assert loss.item() == pytest.approx(manual.item(), rel=1e-6)  # đúng công thức P-04 mục 4.1


def test_pos_weight_counts_only_real_nodes_and_is_capped(graphs):
    vocabs = build_vocabs(graphs, split="train")
    items = T.tensorize(graphs, vocabs)
    stmt = [n for g in graphs for n in g["nodes"] if not n["virtual"]]
    pos = sum(n["label"] == 1 for n in stmt)
    neg = sum(n["label"] == 0 for n in stmt)
    assert TR.count_labels(items) == (pos, neg)
    assert TR.pos_weight(items, 50) == pytest.approx(min(neg / pos, 50))
    assert TR.pos_weight(items, 1) == 1.0
    with pytest.raises(TR.TrainError, match="không có nút nhãn 1"):
        TR.pos_weight(T.tensorize([g for g in graphs if not has_positive(g)], vocabs), 50)


# ---------------------------------------------------------------------------
# Chọn ngưỡng (P-04 mục 4.3)
# ---------------------------------------------------------------------------

P04_LABELS = [1, 1, 1, 0, 0, 0, 0, 0, 0, 0]
P04_SCORES = [0.9, 0.6, 0.3, 0.8, 0.4, 0.2, 0.1, 0.55, 0.05, 0.35]


def test_threshold_on_p04_example():
    tau, f1 = TR.best_f1_threshold(P04_LABELS, P04_SCORES)
    assert tau == 0.6 and f1 == pytest.approx(2 / 3)


def test_threshold_tie_takes_larger_and_equal_scores_grouped():
    # τ = 0,9: TP 1, FP 0, FN 1 → F1 2/3; τ = 0,6: TP 2, FP 2 → F1 2/3. Hòa → lấy 0,9.
    assert TR.best_f1_threshold([1, 0, 0, 1], [0.9, 0.8, 0.7, 0.6]) == (0.9, pytest.approx(2 / 3))
    # Hai điểm 0,5 bằng nhau là một ngưỡng: dự đoán dương cả hai.
    assert TR.best_f1_threshold([1, 0, 0], [0.5, 0.5, 0.1]) == (0.5, pytest.approx(2 / 3))
    assert TR.best_f1_threshold([0, 0], [0.3, 0.7]) == (0.7, 0.0)


def _exact_best(labels, scores):
    """Bản tham chiếu duyệt vét cạn, F1 tính bằng phân số chính xác (không sai số làm tròn khi so hòa)."""
    best = None
    n_pos = sum(labels)
    for tau in sorted(set(scores), reverse=True):
        tp = sum(1 for y, s in zip(labels, scores) if y and s >= tau)
        fp = sum(1 for y, s in zip(labels, scores) if not y and s >= tau)
        f1 = Fraction(2 * tp, 2 * tp + fp + (n_pos - tp)) if n_pos else Fraction(0)
        if best is None or f1 > best[1]:
            best = (tau, f1)
    return best


def _random_cases(n_cases=300, seed=0):
    rng = random.Random(seed)
    for _ in range(n_cases):
        n = rng.randint(1, 40)
        labels = [int(rng.random() < 0.3) for _ in range(n)]
        scores = [rng.choice([0.1, 0.2, 0.5, 0.7, 0.9]) if rng.random() < 0.5 else rng.random() for _ in range(n)]
        yield labels, scores


def test_threshold_matches_exact_reference_on_random_data():
    for labels, scores in _random_cases():
        ref_tau, ref_f1 = _exact_best(labels, scores)
        tau, f1 = TR.best_f1_threshold(labels, scores)
        assert tau == ref_tau and f1 == pytest.approx(float(ref_f1), abs=1e-12)


def test_threshold_f1_agrees_with_e01():
    """Cùng F1 tốt nhất với ``best_threshold`` của E-01. Không so ngưỡng: khi F1 hòa đúng, E-01 so F1 dạng
    2PR/(P+R) có sai số làm tròn nên có lúc chọn ngưỡng nhỏ hơn (đã báo B – Trường, xem báo cáo M-03)."""
    metrics = pytest.importorskip("sbpvd.eval.metrics")
    if not hasattr(metrics, "best_threshold"):
        pytest.skip("E-01 chưa có best_threshold")
    for labels, scores in _random_cases():
        if any(labels):
            assert TR.best_f1_threshold(labels, scores)[1] == pytest.approx(metrics.best_threshold(labels, scores)[1])


def test_contract_threshold_on_p04_example():
    per_graph = [(("f.sol", "c1"), P04_LABELS[:5], P04_SCORES[:5]), (("f.sol", "c2"), P04_LABELS[5:], P04_SCORES[5:])]
    gold, score = TR.contract_scores(per_graph)
    assert (gold, score) == ([1, 0], [0.9, 0.55])
    assert TR.best_f1_threshold(gold, score) == (0.9, 1.0)


# ---------------------------------------------------------------------------
# Khóa tập test (P-04 mục 5.2, ý 4)
# ---------------------------------------------------------------------------

def _manifest(train, val, test=()):
    return {**{g["sample_id"]: "train" for g in train}, **{g["sample_id"]: "val" for g in val},
            **{g["sample_id"]: "test" for g in test}}


def test_split_manifest_accepts_train_and_val(graphs):
    m = _manifest(graphs[:10], graphs[10:15], graphs[15:20])
    res = TR.train_model(cfg_for(max_epochs=1, batch_size=8), graphs[:10], graphs[10:15], split_manifest=m,
                         manifest_hash="abc")
    assert res.checkpoint["split_check"] == "manifest" and res.checkpoint["split_manifest_hash"] == "abc"


@pytest.mark.parametrize("case", ["test_in_val", "test_in_train", "val_in_train", "missing"])
def test_split_manifest_blocks_leaks(graphs, case):
    train, val, test = graphs[:10], graphs[10:15], graphs[15:20]
    m = _manifest(train, val, test)
    if case == "test_in_val":
        val = val + test[:1]
    elif case == "test_in_train":
        train = train + test[:1]
    elif case == "val_in_train":
        train = train + val[:1]
    else:
        train = train + graphs[30:31]
    with pytest.raises(TR.SplitLeakError):
        TR.train_model(cfg_for(max_epochs=1), train, val, split_manifest=m)


def test_split_check_refuses_test_and_manifest_must_be_explicit(graphs, tmp_path):
    with pytest.raises(TR.SplitLeakError):
        TR.check_split(graphs[:2], "test", _manifest([], [], graphs[:2]))
    with pytest.raises(TypeError):
        TR.train_model(cfg_for(), graphs[:2], graphs[2:4])  # thiếu split_manifest: phải nói rõ
    bad = tmp_path / "m.json"
    bad.write_text(json.dumps({"samples": {"a": "dev"}}), encoding="utf-8")
    with pytest.raises(TR.TrainError):
        TR.load_split_manifest(bad)
    good = tmp_path / "ok.json"
    good.write_text(json.dumps({"samples": {"a": "train", "b": "test"}}), encoding="utf-8")
    assert TR.load_split_manifest(good)[0] == {"a": "train", "b": "test"}


@pytest.mark.parametrize("bad", [{"lr": -1}, {"batch_size": 0}, {"optimizer": "sgd"}, {"pos_weight_cap": 0.5},
                                 {"seed": -1}])
def test_invalid_train_config_is_rejected(bad):
    with pytest.raises(S.ConfigError):
        TR.check_train_config(bad)


# ---------------------------------------------------------------------------
# Dòng lệnh
# ---------------------------------------------------------------------------

def test_cli_trains_and_writes_run(graphs, tmp_path, capsys):
    train, val = tmp_path / "train.jsonl", tmp_path / "val.jsonl"
    mock.write_jsonl(graphs[:16], train)
    mock.write_jsonl(graphs[16:24], val)
    base = ["--config", str(CONFIGS["b3"]), "--train", str(train), "--val", str(val), "--runs-dir", str(tmp_path),
            "--run-id", "cli", "--max-epochs", "2"]
    assert TR.main(base + ["--no-split-check"]) == 0
    summary = json.loads((tmp_path / "cli" / "summary.json").read_text(encoding="utf-8"))
    assert summary["epochs_run"] == 2 and summary["split_check"] == "skipped" and summary["method"] == "b3"
    assert TR.main(base + ["--no-split-check"]) == 1  # đã có checkpoint, không ghi đè
    assert "đã có checkpoint" in capsys.readouterr().err
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"samples": _manifest(graphs[:16], graphs[16:20], graphs[20:24])}), encoding="utf-8")
    assert TR.main(base + ["--split-manifest", str(manifest), "--run-id", "leak"]) == 1
    assert "thuộc tập 'test'" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        TR.main(base)  # thiếu cả --split-manifest lẫn --no-split-check
