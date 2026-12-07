"""Test lệnh chạy toàn bộ (việc I-04, phục vụ E-04): ``python -m sbpvd.scripts.run_full``.

1. Chạy trọn chuỗi trên dữ liệu giả, kể cả bước test, tới ``DONE.json`` và bảng kết quả trong ``experiments.md``.
2. Bị ngắt giữa một run (sau một số epoch) và giữa hai bước, rồi chạy lại đúng lệnh: registry, dự đoán, bảng và
   bootstrap giống hệt lần chạy liền một mạch (CPU).
3. Khóa tập test trong mã: cấu hình không ``final`` hoặc (phương pháp, seed) đã có dòng test thì bị từ chối **trước**
   khi đọc tệp test.
4. Lưới của P-04 mục 6.1; registry (cột P-05 giữ nguyên, dòng không hợp lệ được giữ lại); kiểm tra hash dữ liệu.

Chạy trong implement/: python -m pytest tests/test_run_full.py   (cần nhóm ml; khoảng 30 giây)
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

pytest.importorskip("torch")
pytest.importorskip("torch_geometric")

from sbpvd.eval import aggregate as A  # noqa: E402
from sbpvd.eval import registry as R  # noqa: E402
from sbpvd.scripts import run_full as RF  # noqa: E402

PATH_COLS = ("checkpoint_path", "checkpoint_sha256", "metrics_path", "predictions_path")


def _ctx(mock_dir: Path, **extra):
    args = RF.parser().parse_args(["--mock", "--grid", "smoke", "--mock-dir", str(mock_dir), "--device", "cpu",
                                   "--quiet", "--report-mock"])
    ctx = RF.build_ctx(args)
    for k, v in extra.items():
        setattr(ctx, k, v)
    return ctx


def _run(mock_dir: Path, **extra):
    ctx = _ctx(mock_dir, **extra)
    try:
        return RF.run(ctx)
    finally:
        ctx.log.close()


def _comparable(results: Path) -> dict:
    """Mọi thứ phải giống hệt giữa hai lần chạy trên CPU (bỏ cột đường dẫn và sha256 của checkpoint: checkpoint ghi
    cả số lần chạy tiếp ``resumes``)."""
    rows = [{k: v for k, v in r.items() if k not in PATH_COLS} for r in R.read(results / "registry.csv")]
    tables = {p.name: p.read_text(encoding="utf-8") for p in sorted((results / "tables").glob("*.md"))}
    analysis = json.loads((results / "analysis.json").read_text(encoding="utf-8"))
    analysis.pop("audit_file")  # đường dẫn tuyệt đối của thư mục giả
    return {"registry": rows, "tables": tables, "analysis": analysis,
            "bootstrap": json.loads((results / "bootstrap.json").read_text(encoding="utf-8"))}


@pytest.fixture(scope="module")
def straight(tmp_path_factory):
    out = tmp_path_factory.mktemp("full-mock-straight")
    done = _run(out)
    return out, done


def test_mock_full_run_reaches_done_and_fills_report(straight):
    out, done = straight
    assert (out / "results" / "DONE.json").exists() and done["missing"] == []
    assert set(done["steps"]) == set(RF.STEPS)
    rows = R.read(out / "results" / "registry.csv")
    test = R.find(rows, split="test")
    assert sorted((r["method"], r["seed"]) for r in test) == sorted(
        [(m, str(s)) for m in RF.LEARNED for s in RF.SEEDS] + [("b0a", ""), ("b0b", ""), ("b1", "")])
    assert all(r["final"] == "true" and r["grid"] == "smoke" for r in test)
    report = (out / "experiments.md").read_text(encoding="utf-8")
    for name in ("grid", "tune", "main", "bootstrap", "break", "audit", "tolerance"):
        block = report.split(f"<!-- AUTO:{name} -->")[1].split(f"<!-- /AUTO:{name} -->")[0]
        assert "(chưa chạy)" not in block and block.strip(), name
    assert "SS-GNN − B0a" in report and "`tune-ssgnn-" in report
    pointer = json.loads((out / "results" / "final-checkpoint.json").read_text(encoding="utf-8"))
    assert pointer["run_id"] == done["finals"]["ssgnn"] and Path(pointer["checkpoint_path"]).name == "checkpoint.pt"
    assert (out / "results" / "demo" / "d1_classic_reentrancy.json").exists()
    assert not list((out / "results" / "demo").glob("d5_*.html"))  # mẫu 5: không ghi mã của tác giả
    samples = [json.loads(line) for line in open(out / "runs" / "analysis" / "error-samples.jsonl", encoding="utf-8")]
    assert samples and {s["kind"] for s in samples} <= {"FP", "FN"} and all("span" in s for s in samples)
    log = (out / "results" / "logs" / "run_full.log").read_text(encoding="utf-8")
    assert "epoch 1/3" in log and "còn khoảng" in log and "XONG" in log


def test_rerun_after_done_changes_nothing(straight, tmp_path):
    out, _ = straight
    before = _comparable(out / "results")
    _run(out)
    assert _comparable(out / "results") == before


def test_interrupted_runs_resume_to_identical_results(straight, tmp_path):
    out, _ = straight
    mock_dir = tmp_path / "interrupted"
    with pytest.raises(KeyboardInterrupt):
        _run(mock_dir, stop_after_epochs=4)  # giữa run thứ hai của E4-tune, sau khi state.pt của epoch 1 đã ghi
    assert any((mock_dir / "runs").glob("tune-*/state.pt"))
    with pytest.raises(KeyboardInterrupt):
        _run(mock_dir, stop_after_epochs=10)  # giữa E4-main
    with pytest.raises(KeyboardInterrupt):
        _run(mock_dir, stop_after="bootstrap")  # giữa hai bước sau huấn luyện
    _run(mock_dir)
    assert _comparable(mock_dir / "results") == _comparable(out / "results")
    log = (mock_dir / "results" / "logs" / "run_full.log").read_text(encoding="utf-8")
    assert "chạy tiếp" in log and "đã xong, bỏ qua" in log


def test_test_lock_refuses_before_reading_test_file(straight, tmp_path):
    out, _ = straight
    rows = R.read(out / "results" / "registry.csv")
    with pytest.raises(R.TestLockError, match="final"):
        R.check_test_allowed([], method="ssgnn", seed=0, final=False)
    with pytest.raises(R.TestLockError, match="đã có dòng test"):
        R.check_test_allowed(rows, method="ssgnn", seed=1, final=True)
    with pytest.raises(R.TestLockError, match="config_hash"):
        R.check_test_allowed([], method="ssgnn", seed=5, final=True, config_hash="a", final_config_hash="b")
    ctx = _ctx(out)
    try:
        summary = json.loads(next((out / "runs").glob("tune-ssgnn-00-*/summary.json")).read_text(encoding="utf-8"))
        ctx.splits = tmp_path / "khong-co-tep-test"  # nếu khóa test kiểm tra sau khi đọc tệp, lỗi sẽ là thiếu tệp
        with pytest.raises(R.TestLockError):
            RF.evaluate_run(ctx, summary, "test", experiment="E4-main", final=False)
    finally:
        ctx.log.close()


def test_registry_keeps_p05_columns_and_invalid_rows(tmp_path):
    path = tmp_path / "registry.csv"
    R.append(path, {"run_id": "r1", "split": "test", "method": "ssgnn", "seed": 0, "statement_f1": 0.5})
    with pytest.raises(R.RegistryError, match="đã có dòng hợp lệ"):
        R.append(path, {"run_id": "r1", "split": "test", "method": "ssgnn", "seed": 0})
    with pytest.raises(R.RegistryError, match="cột lạ"):
        R.append(path, {"run_id": "r2", "split": "val", "method": "ssgnn", "bogus": 1})
    assert R.invalidate(path, "r1", "test", "lỗi nhãn") == 1
    rows = R.read(path)
    assert rows[0]["valid"] == "false" and "lỗi nhãn" in rows[0]["note"] and R.find(rows, run_id="r1") == []
    R.append(path, {"run_id": "r1", "split": "test", "method": "ssgnn", "seed": 0, "statement_f1": 0.6})
    with open(path, encoding="utf-8", newline="") as f:
        header = next(csv.reader(f))
    assert tuple(header[:12]) == R.P05_COLUMNS and len(R.read(path)) == 2
    bad = tmp_path / "bad.csv"
    bad.write_text("run_id,seed\n", encoding="utf-8")
    with pytest.raises(R.RegistryError):
        R.read(bad)


def test_grids_follow_p04():
    sizes = {g: {m: len(RF.grid_points(m, g)) for m in RF.LEARNED} for g in ("full", "reduced")}
    assert sizes == {"full": {"ssgnn": 24, "b2": 24, "b3": 8}, "reduced": {"ssgnn": 6, "b2": 6, "b3": 2}}
    assert all(p["model"]["num_layers"] == 0 for p in RF.grid_points("b3", "full"))
    assert {(p["model"]["d_h"], p["model"]["dropout"]) for p in RF.grid_points("ssgnn", "reduced")} == {(150, 0.1)}
    cfg = RF.make_config("ssgnn", RF.grid_points("ssgnn", "full")[0], seed=2)
    assert cfg["train"]["seed"] == 2 and cfg["train"]["max_epochs"] == 100 and cfg["train"]["patience"] == 10


def test_preflight_rejects_data_that_does_not_match_lock(straight, tmp_path):
    out, _ = straight
    ctx = _ctx(out)
    try:
        assert RF.preflight(ctx)["data"]["manifest_sha256"]
        lock = json.loads(ctx.lock.read_text(encoding="utf-8"))
        lock["files"]["val"]["sha256"] = "0" * 64
        ctx.lock = tmp_path / "lock.json"
        ctx.lock.write_text(json.dumps(lock), encoding="utf-8")
        with pytest.raises(RF.RunFullError, match="không khớp"):
            RF.preflight(ctx)
    finally:
        ctx.log.close()


def test_final_config_is_not_silently_overwritten(straight, tmp_path):
    out, _ = straight
    ctx = _ctx(out)
    try:
        doc = RF.load_final(ctx, "ssgnn")
        path = ctx.exp_dir / "ssgnn.yaml"
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace(doc["config_hash"], "0" * 16), encoding="utf-8")
        with pytest.raises(RF.RunFullError, match="bị sửa"):
            RF.load_final(ctx, "ssgnn")
        path.write_text(text, encoding="utf-8")
    finally:
        ctx.log.close()


def test_bootstrap_is_paired_by_contract_and_deterministic():
    a = {("f", f"c{i}"): (i % 3, 1, i % 2) for i in range(20)}
    b = {k: (0, 2, 1) for k in a}
    d1, d2 = A.bootstrap_f1_diff(a, b), A.bootstrap_f1_diff(a, b)
    assert d1.shape == (1000,) and (d1 == d2).all() and (d1 > 0).all()
    with pytest.raises(ValueError, match="khác tập hợp đồng"):
        A.bootstrap_f1_diff(a, {("f", "x"): (0, 0, 0)})
    assert A.mean_sd([0.5, 0.7, 0.6])[:2] == pytest.approx((0.6, 0.1))
    text = "a\n<!-- AUTO:main -->\ncũ\n<!-- /AUTO:main -->\nb\n"
    assert A.replace_block(text, "main", "mới") == "a\n<!-- AUTO:main -->\nmới\n<!-- /AUTO:main -->\nb\n"
