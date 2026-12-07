"""Chạy tiếp sau khi bị ngắt (sửa M-03, phục vụ I-04): trên CPU, ngắt rồi chạy tiếp cho kết quả giống hệt chạy liền.

Kiểm tra: ngắt sau một epoch và ngắt giữa epoch; trạng thái của run khác thì bị từ chối; thư mục đã có checkpoint
bị từ chối trước khi huấn luyện; dòng lệnh đọc theo luồng và chạy tiếp được."""

from __future__ import annotations

import json

import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("torch_geometric")

from sbpvd.graph import mock  # noqa: E402
from sbpvd.models import ssgnn as S  # noqa: E402
from sbpvd.train import train as TR  # noqa: E402

# dropout > 0 để vòng huấn luyện thực sự dùng bộ sinh số ngẫu nhiên của torch
CFG = {"model": {"variant": "ssgnn", "d_x": 16, "d_h": 16, "dropout": 0.2},
       "train": {"lr": 0.01, "batch_size": 8, "max_epochs": 5, "patience": 5, "seed": 1}}


class Stop(Exception):
    pass


@pytest.fixture(scope="module")
def graphs():
    return mock.generate(40, seed=5)


@pytest.fixture(scope="module")
def reference(graphs, tmp_path_factory):
    run = tmp_path_factory.mktemp("ref") / "run"
    summary = TR.train_run(CFG, graphs[:30], graphs[30:], run, split_manifest=None, run_id="r")
    return run, summary


def _same(run_a, run_b):
    a = torch.load(run_a / "checkpoint.pt", weights_only=True)
    b = torch.load(run_b / "checkpoint.pt", weights_only=True)
    assert a["model_state"].keys() == b["model_state"].keys()
    for k in a["model_state"]:
        assert torch.equal(a["model_state"][k], b["model_state"][k]), k
    for k in ("threshold", "threshold_contract", "best_epoch", "epochs_run", "val", "pos_weight", "config_hash",
              "vocab_hash"):
        assert a[k] == b[k], k
    strip = lambda p: [{k: v for k, v in json.loads(line).items() if k != "seconds"}  # noqa: E731
                       for line in (p / "train_log.jsonl").read_text(encoding="utf-8").splitlines()]
    assert strip(run_a) == strip(run_b)
    return a, b


def test_reference_run_writes_run_dir_and_drops_state(reference):
    run, summary = reference
    assert (run / "checkpoint.pt").exists() and not (run / "state.pt").exists()
    assert summary["epochs_run"] == 5


def test_resume_after_epoch_is_identical(graphs, reference, tmp_path):
    run = tmp_path / "run"

    def stop_after_2(row):
        if row["epoch"] == 2:
            raise Stop

    with pytest.raises(Stop):
        TR.train_run(CFG, graphs[:30], graphs[30:], run, split_manifest=None, run_id="r", on_epoch=stop_after_2)
    assert (run / "state.pt").exists() and not (run / "checkpoint.pt").exists()
    assert len((run / "train_log.jsonl").read_text(encoding="utf-8").splitlines()) == 2
    msgs = []
    TR.train_run(CFG, graphs[:30], graphs[30:], run, split_manifest=None, run_id="r", log=msgs.append)
    assert any("chạy tiếp" in m and "epoch 2" in m for m in msgs)
    _, b = _same(reference[0], run)
    assert b["resumes"] == 1


def test_resume_after_mid_epoch_crash_is_identical(graphs, reference, tmp_path, monkeypatch):
    run = tmp_path / "run"
    real = TR.masked_loss
    calls = {"n": 0}

    def crash_in_epoch_3(*a, **k):
        calls["n"] += 1
        if calls["n"] == 2 * 4 + 2:  # 30 đồ thị / lô 8 = 4 lô mỗi epoch: lô thứ 2 của epoch 3
            raise Stop
        return real(*a, **k)

    monkeypatch.setattr(TR, "masked_loss", crash_in_epoch_3)
    with pytest.raises(Stop):
        TR.train_run(CFG, graphs[:30], graphs[30:], run, split_manifest=None, run_id="r")
    monkeypatch.setattr(TR, "masked_loss", real)
    assert len((run / "train_log.jsonl").read_text(encoding="utf-8").splitlines()) == 2
    TR.train_run(CFG, graphs[:30], graphs[30:], run, split_manifest=None, run_id="r")
    _same(reference[0], run)


def test_state_of_other_run_is_refused(graphs, tmp_path):
    run = tmp_path / "run"
    with pytest.raises(Stop):
        TR.train_run(CFG, graphs[:30], graphs[30:], run, split_manifest=None, run_id="r",
                     on_epoch=lambda r: (_ for _ in ()).throw(Stop()))
    other = {**CFG, "train": {**CFG["train"], "lr": 0.02}}
    with pytest.raises(TR.TrainError, match="config_hash"):
        TR.train_run(other, graphs[:30], graphs[30:], run, split_manifest=None, run_id="r")
    with pytest.raises(TR.TrainError, match="train"):
        TR.train_run(CFG, graphs[:29], graphs[30:], run, split_manifest=None, run_id="r")


def test_finished_run_dir_is_refused_before_training(graphs, reference):
    run, _ = reference
    epochs = []
    with pytest.raises(TR.TrainError, match="checkpoint"):
        TR.train_run(CFG, graphs[:30], graphs[30:], run, split_manifest=None, run_id="r", on_epoch=epochs.append)
    with pytest.raises(TR.TrainError, match="checkpoint"):
        TR.train_model(CFG, graphs[:30], graphs[30:], split_manifest=None, state_dir=run, on_epoch=epochs.append)
    assert epochs == []


def test_overwrite_restarts_from_scratch(graphs, tmp_path, reference):
    run = tmp_path / "run"
    TR.train_run({**CFG, "train": {**CFG["train"], "max_epochs": 1}}, graphs[:30], graphs[30:], run,
                 split_manifest=None, run_id="r")
    with pytest.raises(TR.TrainError):
        TR.train_run(CFG, graphs[:30], graphs[30:], run, split_manifest=None, run_id="r")
    TR.train_run(CFG, graphs[:30], graphs[30:], run, split_manifest=None, run_id="r", overwrite=True)
    _same(reference[0], run)


def test_without_state_dir_matches_train_run(graphs, reference):
    res = TR.train_model(CFG, graphs[:30], graphs[30:], split_manifest=None, run_id="r")
    ref = torch.load(reference[0] / "checkpoint.pt", weights_only=True)
    assert all(torch.equal(res.checkpoint["model_state"][k], ref["model_state"][k]) for k in ref["model_state"])


def _write(path, graphs):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for g in graphs:
            f.write(json.dumps(g) + "\n")
    return path


def test_cli_streams_checks_split_resumes_and_refuses_finished(graphs, tmp_path, capsys):
    import yaml

    cfg_path = tmp_path / "cfg.yaml"
    cfg_path.write_text(yaml.safe_dump(CFG), encoding="utf-8")
    train, val = _write(tmp_path / "train.jsonl", graphs[:30]), _write(tmp_path / "val.jsonl", graphs[30:])
    manifest = {**{g["sample_id"]: "train" for g in graphs[:30]}, **{g["sample_id"]: "val" for g in graphs[30:]}}
    mpath = tmp_path / "manifest.json"
    mpath.write_text(json.dumps({"samples": manifest}), encoding="utf-8")
    args = ["--config", str(cfg_path), "--train", str(train), "--val", str(val), "--split-manifest", str(mpath),
            "--runs-dir", str(tmp_path / "runs"), "--run-id", "cli", "--cache-dir", str(tmp_path / "cache"),
            "--min-freq", "2"]
    assert TR.main(args) == 0
    capsys.readouterr()
    summary = json.loads((tmp_path / "runs" / "cli" / "summary.json").read_text(encoding="utf-8"))
    assert summary["split_check"] == "manifest" and summary["epochs_run"] == 5
    assert summary["data"]["train_sha256"] == TR.file_sha256(train)
    assert list((tmp_path / "cache").glob("*.npz"))
    assert TR.main(args) == 1  # đã có checkpoint: từ chối ngay
    assert "đã có checkpoint" in capsys.readouterr().err
    swapped = ["--config", str(cfg_path), "--train", str(val), "--val", str(train), "--split-manifest", str(mpath),
               "--runs-dir", str(tmp_path / "runs"), "--run-id", "cli2", "--no-cache"]
    assert TR.main(swapped) == 1
    assert "split manifest" in capsys.readouterr().err
