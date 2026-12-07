"""Test tích hợp I-01: một lệnh chạy từ đồ thị giả đến metrics.json hợp lệ (S-02 → G-05 → M-03 → M-04 → E-01)."""

import json

import pytest

pytest.importorskip("torch")
pytest.importorskip("torch_geometric")

from sbpvd.eval.validate import validate_metrics, validate_predictions_jsonl  # noqa: E402
from sbpvd.scripts import smoke_mock  # noqa: E402
from sbpvd.train import train as TR  # noqa: E402


@pytest.fixture(scope="module")
def smoke(tmp_path_factory):
    out = tmp_path_factory.mktemp("smoke")
    report = smoke_mock.run(out, count=60, seed=0, epochs=2, log=lambda *_: None)
    return out, report


def test_one_command_reaches_valid_metrics(smoke):
    out, report = smoke
    assert report["ok"]
    metrics = json.loads((out / "run" / "metrics.json").read_text(encoding="utf-8"))
    assert validate_metrics(metrics) == []
    assert metrics["split"] == "test" and metrics["method"] == "ssgnn"
    assert (out / "run" / "metrics.md").read_text(encoding="utf-8").startswith("**ssgnn**")


def test_predictions_cover_every_statement_of_test(smoke):
    out, report = smoke
    pred = out / "run" / "predictions" / "test.jsonl"
    assert validate_predictions_jsonl(pred, out / "data" / "test.jsonl") == []
    graphs = TR.read_graphs(out / "data" / "test.jsonl")
    assert report["predictions"] == sum(1 for g in graphs for n in g["nodes"] if not n["virtual"])


def test_training_ran_with_split_manifest_and_mock_checkpoint_loads(smoke):
    out, _ = smoke
    model, vocabs, meta = TR.load_checkpoint(out / "checkpoint.pt")
    assert meta["split_check"] == "manifest"
    assert meta["run_id"] == "smoke-mock-s0"
    manifest = json.loads((out / "data" / "manifest.json").read_text(encoding="utf-8"))
    assert set(manifest["samples"].values()) == {"train", "val", "test"}


def test_cli_returns_zero(tmp_path, capsys):
    assert smoke_mock.main(["--out", str(tmp_path / "cli"), "--count", "40", "--epochs", "1"]) == 0
    assert '"ok": true' in capsys.readouterr().out


def test_too_few_graphs_is_reported(tmp_path, capsys):
    assert smoke_mock.main(["--out", str(tmp_path / "few"), "--count", "3", "--epochs", "1"]) == 1
    assert "[LỖI]" in capsys.readouterr().err
