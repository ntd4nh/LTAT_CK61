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
    assert all("function_code" in s for s in samples)
    sheet = (out / "results" / "analysis" / "error-causes.csv").read_text(encoding="utf-8")
    assert sheet.count("\n") == len(samples) + 1 and (out / "runs" / "analysis" / "error-cards.md").exists()
    err = (out / "error-analysis.md").read_text(encoding="utf-8")
    assert "**Chưa có kết quả.**" in err and "| SS-GNN | 0 |" in err  # khung có sẵn E5-audit (bảng theo seed)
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
    assert {(p["model"]["d_h"], p["model"]["dropout"]) for p in RF.grid_points("ssgnn", "reduced")} == {(64, 0.1)}
    # X-01: mỗi phương pháp rq3-* dùng đúng lưới của B2 (cùng cách chọn, chỉ đổi lớp GNN)
    for m in RF.RQ3_METHODS:
        assert RF.grid_points(m, "reduced") == RF.grid_points("b2", "reduced")
        assert RF.grid_points(m, "full") == RF.grid_points("b2", "full")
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


def test_resume_refuses_a_different_grid(straight):
    out, _ = straight
    ctx = _ctx(out)
    try:
        ctx.grid = "reduced"
        with pytest.raises(RF.RunFullError, match="đã chạy với --grid smoke"):
            RF.preflight(ctx)
    finally:
        ctx.log.close()


def test_technical_check_never_touches_test_or_registry(tmp_path, monkeypatch):
    """``--check`` (chạy trước trên máy sẽ train): 1 epoch, nạp lại, dự đoán val qua validator và E-01, ước tính giờ
    cho hai lưới; thư mục riêng, không registry, không đọc tệp test (trừ băm sha256 khi kiểm tra khóa dữ liệu)."""
    from sbpvd.train import train as TR

    read = []
    real_read = TR.read_graphs
    monkeypatch.setattr(TR, "read_graphs", lambda p: read.append(Path(p).name) or real_read(p))
    rc = RF.main(["--check", "--mock", "--grid", "smoke", "--mock-dir", str(tmp_path), "--device", "cpu", "--quiet"])
    assert rc == 0
    info = json.loads((tmp_path / "results" / "check" / "technical-check.json").read_text(encoding="utf-8"))
    run = info["run"]
    assert run["run_id"].startswith("check-ssgnn-1ep-") and run["prediction_issues"] == 0
    assert run["metrics_issues"] == 0 and run["reload_matches_checkpoint"] is True
    assert set(info["estimate_seconds"]) == {"full", "reduced", "x01-reduced"}
    full, reduced = info["estimate_seconds"]["full"], info["estimate_seconds"]["reduced"]
    assert full["11"] < full["30"] < full["100"] and reduced["30"] < full["30"]
    # (phương pháp, d_h, L): 14 của lưới đầy đủ E-04, 12 của lưới thu gọn X-01
    assert len(info["timing"]["ms_per_batch"]) == 26
    assert "test.jsonl" not in read
    assert not (tmp_path / "results" / "registry.csv").exists()
    assert not (tmp_path / "results" / "check" / "registry.csv").exists()
    assert not list((tmp_path / "runs").rglob("test.jsonl"))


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


def test_rel_keeps_paths_under_implement_relative():
    # runs/ có thể là junction sang ổ khác; đường dẫn ghi ra vẫn phải tính từ implement/
    assert RF._rel(RF.ROOT / "runs" / "check" / "x") == "runs/check/x"
    assert RF._rel(RF.ROOT / "results" / "check") == "results/check"


def test_outputs_to_commit_have_no_machine_paths(tmp_path, monkeypatch):
    # results/ được commit sau lần chạy chính thức: registry, DONE.json, log, con trỏ checkpoint không được lộ
    # đường dẫn của máy (tên người dùng, ổ đĩa), chỉ ghi đường dẫn tính từ implement/
    monkeypatch.setattr(RF, "REL_BASE", tmp_path)
    out = tmp_path / "m"
    _run(out)
    res = out / "results"
    for f in (res / "registry.csv", res / "DONE.json", res / "logs" / "run_full.log", res / "final-checkpoint.json",
              res / "analysis.json"):  # tolerance.json chỉ có khi chạy GPU
        text = f.read_text(encoding="utf-8")
        for prefix in {str(tmp_path), tmp_path.as_posix(), str(tmp_path.resolve()), tmp_path.resolve().as_posix()}:
            assert prefix not in text, (f.name, prefix)
    rows = R.read(res / "registry.csv")
    assert rows and all(r["checkpoint_path"].startswith("m/runs/") for r in rows if r["checkpoint_path"])


def test_transient_file_lock_reruns_and_other_errors_do_not(monkeypatch):
    # Windows: trình quét virus mở đúng tệp vừa ghi → os.replace báo PermissionError; run chạy tiếp được nên gọi lại
    calls, waits, logged = [], [], []
    ctx = type("C", (), {"log": staticmethod(logged.append)})()

    def flaky(_ctx):
        calls.append(1)
        if len(calls) < 3:
            raise PermissionError(5, "Access is denied", str(RF.REL_BASE / "runs" / "x" / "registry.csv"))
        return {"ok": True}

    monkeypatch.setattr(RF, "run", flaky)
    assert RF.run_with_retry(ctx, sleep=waits.append) == {"ok": True}
    assert len(calls) == 3 and waits == list(RF.TRANSIENT_WAITS[:2]) and len(logged) == 2

    def missing(_ctx):
        raise FileNotFoundError(2, "No such file", "x")

    monkeypatch.setattr(RF, "run", missing)
    with pytest.raises(FileNotFoundError):
        RF.run_with_retry(ctx, sleep=waits.append)
    assert len(waits) == 2  # lỗi không phải khóa tệp: không chờ, không chạy lại

    def always(_ctx):
        raise PermissionError(5, "Access is denied", "x")

    monkeypatch.setattr(RF, "run", always)
    with pytest.raises(PermissionError):
        RF.run_with_retry(ctx, sleep=lambda s: None)


def test_log_lines_drop_the_machine_prefix(tmp_path):
    log = RF.Log(tmp_path / "l.log", echo=None)
    base = RF.REL_BASE
    log(f"[LỖI] PermissionError: [WinError 5] Access is denied: {str(base / 'runs' / 'a.tmp')!r} -> "
        f"{str(base / 'runs' / 'a')!r}; xong → {(base / 'results' / 'DONE.json').as_posix()}")
    log.close()
    text = (tmp_path / "l.log").read_text(encoding="utf-8")
    assert str(base) not in text and base.as_posix() not in text and str(base).replace("\\", "\\\\") not in text
    assert "results/DONE.json" in text


def test_registry_write_retries_a_briefly_locked_file(tmp_path, monkeypatch):
    real, fails = Path.replace, []

    def flaky(self, target):
        if len(fails) < 2:
            fails.append(1)
            raise PermissionError(5, "Access is denied")
        return real(self, target)

    monkeypatch.setattr(Path, "replace", flaky)
    monkeypatch.setattr(R.time, "sleep", lambda s: None)
    R.write(tmp_path / "registry.csv", [{"run_id": "a", "split": "val"}])
    assert len(fails) == 2 and R.read(tmp_path / "registry.csv")[0]["run_id"] == "a"



def test_reproduce_retrains_a_registry_run_without_test_or_registry_writes(straight, tmp_path, monkeypatch):
    """``--reproduce RUN_ID`` (I-04) trên một bản "clone sạch": không có runs/, chỉ có registry, cấu hình final và dữ
    liệu. Run E4-tune không được chọn (cấu hình dựng lại từ lưới) và run E4-main seed 1 (từ cấu hình final) đều ra
    đúng P/R/F1 val của registry trên CPU; không đọc test, không ghi registry."""
    import shutil

    from sbpvd.train import train as TR

    out, done = straight
    clone = tmp_path / "clone"
    shutil.copytree(out, clone, ignore=shutil.ignore_patterns("runs", "cache"))
    registry = (clone / "results" / "registry.csv").read_bytes()
    rows = R.read(clone / "results" / "registry.csv")
    tune_other = next(r["run_id"] for r in rows if r["experiment"] == "E4-tune" and r["method"] == "b2"
                      and r["run_id"] != done["finals"]["b2"])
    main_s1 = next(r["run_id"] for r in rows if r["run_id"].startswith("main-ssgnn-s1-") and r["split"] == "val")
    read = []
    real_read = TR.read_graphs
    monkeypatch.setattr(TR, "read_graphs", lambda p: read.append(Path(p).name) or real_read(p))
    base = ["--mock", "--grid", "smoke", "--mock-dir", str(clone), "--device", "cpu", "--quiet"]
    for run_id in (tune_other, main_s1):
        assert RF.main(base + ["--reproduce", run_id]) == 0, run_id
        rep = json.loads((clone / "results" / "reproduce" / f"{run_id}.json").read_text(encoding="utf-8"))
        assert rep["verdict"] == "trung_khop" and rep["split"] == "val"
        assert rep["compare"]["statement_f1"]["abs_diff"] == 0
        assert (clone / "runs" / "reproduce" / run_id / "checkpoint.pt").exists()
    assert "lưới smoke" in json.loads((clone / "results" / "reproduce" / f"{tune_other}.json").read_text(
        encoding="utf-8"))["config_source"]
    # Số luồng CPU: lần chạy chính thức ghi vào preflight; tái lập trên CPU tự dùng lại đúng số đó (trên CPU, kết quả
    # chỉ trùng khớp khi cùng số luồng) và ghi cả hai số vào kết quả
    import torch

    mine = torch.get_num_threads()
    marker = clone / "results" / "steps" / "preflight.json"
    official = json.loads(marker.read_text(encoding="utf-8"))
    assert official["torch_threads"] == mine and official["cpu"]
    rep = json.loads((clone / "results" / "reproduce" / f"{main_s1}.json").read_text(encoding="utf-8"))
    assert rep["torch_threads"] == rep["torch_threads_official"] == mine
    other = 1 if mine != 1 else 2
    marker.write_text(json.dumps({**official, "torch_threads": other}), encoding="utf-8")
    try:
        assert RF.main(base + ["--reproduce", main_s1]) == 0
        assert torch.get_num_threads() == other
    finally:
        torch.set_num_threads(mine)
    log = (clone / "results" / "logs" / "run_full.log").read_text(encoding="utf-8")
    assert f"đặt số luồng CPU = {other} như lần chạy chính thức (máy này mặc định {mine})" in log
    rep = json.loads((clone / "results" / "reproduce" / f"{main_s1}.json").read_text(encoding="utf-8"))
    assert rep["torch_threads"] == rep["torch_threads_official"] == other
    assert "test.jsonl" not in read
    assert (clone / "results" / "registry.csv").read_bytes() == registry
    assert RF.main(base + ["--reproduce", "b0a-mock"]) == 1  # luật: không có gì để huấn luyện lại
    assert RF.main(base + ["--reproduce", "khong-co-run-nay"]) == 1
    assert RF.main(base + ["--reproduce", main_s1, "--check"]) == 2


def test_gpu_tolerance_rule_and_verdict():
    """Quy tắc dung sai GPU (docs/reproduce.md mục 7): dung sai = 3·√2·s làm tròn lên tới 0,001, s là độ lệch chuẩn mẫu
    của K lần chạy lặp; run GPU đạt khi TỪNG hiệu nằm trong dung sai của chỉ số đó; thiếu dung sai đo được thì giữ
    0,005; run CPU không dùng dung sai GPU."""
    import math
    import statistics

    values = [0.5877, 0.6112, 0.6031, 0.5950, 0.6080]
    s, tol = RF.repeat_tolerance_value(values)
    assert s == pytest.approx(statistics.stdev(values))
    assert tol == math.ceil(3 * math.sqrt(2) * s * 1000) / 1000 and tol >= 3 * math.sqrt(2) * s
    assert RF.repeat_tolerance_value([0.5, 0.5, 0.5]) == (0.0, 0.0)
    assert RF.repeat_tolerance_value([0.5, 0.5 + 0.001 / (3 * math.sqrt(2))])[1] == pytest.approx(0.001)  # không 0,002

    doc = {"run_id": "main-x", "k": 5, "tolerance": {"statement_precision": 0.02, "statement_recall": 0.05,
                                                     "statement_f1": 0.03}}
    keys = RF.STATEMENT_KEYS
    within = dict(zip(keys, (0.01, 0.049, 0.029)))
    verdict, tol_used = RF.reproduce_verdict(within, gpu_run=True, tol_doc=doc)
    assert verdict == "trong_dung_sai" and tol_used["per_metric"] == doc["tolerance"]
    assert tol_used["source"] == "results/tolerance-gpu.json" and tol_used["measured_on"] == "main-x"
    assert RF.reproduce_verdict(dict(zip(keys, (0.01, 0.051, 0.0))), gpu_run=True, tol_doc=doc)[0] == "khac"
    assert RF.reproduce_verdict(dict(zip(keys, (0.0, 0.0, 0.0))), gpu_run=True, tol_doc=doc)[0] == "trung_khop"
    assert RF.reproduce_verdict(dict(zip(keys, (0.004, 0.004, 0.004))), gpu_run=True, tol_doc=None) == (
        "trong_dung_sai", {"exact": RF.REPRODUCE_EXACT, "fixed": 0.005})
    assert RF.reproduce_verdict(dict(zip(keys, (0.01, 0.01, 0.01))), gpu_run=False, tol_doc=doc)[0] == "khac"
    assert RF.reproduce_verdict({**within, "statement_f1": None}, gpu_run=True, tol_doc=doc)[0] == "khac"


def test_repeats_measure_tolerance_and_reproduce_uses_it(straight, tmp_path):
    """``--reproduce RUN_ID --repeats K`` trên bản "clone sạch": K run trong runs/reproduce-lap/, ghi
    results/tolerance-gpu.json, không đọc test, không ghi registry; chạy lại đúng lệnh thì bỏ qua lần đã xong. Sau đó
    ``--reproduce`` của một run GPU dùng dung sai đo được thay cho 0,005."""
    import shutil

    out, _ = straight
    clone = tmp_path / "clone"
    shutil.copytree(out, clone, ignore=shutil.ignore_patterns("runs", "cache"))
    reg_path = clone / "results" / "registry.csv"
    registry = reg_path.read_bytes()
    main_s1 = next(r["run_id"] for r in R.read(reg_path) if r["run_id"].startswith("main-ssgnn-s1-") and r["split"] == "val")
    base = ["--mock", "--grid", "smoke", "--mock-dir", str(clone), "--device", "cpu", "--quiet"]

    assert RF.main(base + ["--reproduce", main_s1, "--repeats", "2"]) == 0
    tol_path = clone / "results" / "tolerance-gpu.json"
    tol = json.loads(tol_path.read_text(encoding="utf-8"))
    assert tol["k"] == 2 and len(tol["repeats"]) == 2 and tol["method"] == "ssgnn" and tol["split"] == "val"
    assert tol["run_id"] == main_s1 and tol["rule"] == RF.TOLERANCE_RULE
    for key in RF.STATEMENT_KEYS:  # CPU: mọi lần chạy giống hệt registry, nên s = 0 và dung sai 0
        assert all(r[key] == tol["registry"][key] for r in tol["repeats"])
        assert tol["sd"][key] == 0 and tol["tolerance"][key] == 0
        assert tol["side"][key] == {"above_registry": 0, "below_registry": 0}
    for i in (1, 2):
        assert (clone / "runs" / "reproduce-lap" / f"{main_s1}-r{i}" / "checkpoint.pt").exists()
    assert not (clone / "runs" / "reproduce").exists()
    assert reg_path.read_bytes() == registry
    # chạy lại đúng lệnh: không huấn luyện lại lần nào
    assert RF.main(base + ["--reproduce", main_s1, "--repeats", "2"]) == 0
    log = (clone / "results" / "logs" / "run_full.log").read_text(encoding="utf-8")
    assert f"[I-04 chạy lặp 2/2] {main_s1}-r2: đã xong, bỏ qua" in log
    assert RF.main(base + ["--repeats", "2"]) == 2
    assert RF.main(base + ["--reproduce", main_s1, "--repeats", "1"]) == 2

    # Run gốc "huấn luyện trên GPU" có dung sai đo được: registry của bản clone lệch 0,02 F1, dung sai F1 0,03 → đạt;
    # dung sai F1 0,01 → khac
    marker = clone / "results" / "steps" / "preflight.json"
    marker.write_text(json.dumps({**json.loads(marker.read_text(encoding="utf-8")), "device": "cuda"}), encoding="utf-8")
    rows = R.read(reg_path)
    with reg_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            if r["run_id"] == main_s1 and r["split"] == "val":
                r = {**r, "statement_f1": str(float(r["statement_f1"]) + 0.02)}
            w.writerow(r)
    for f1_tol, want, code in ((0.03, "trong_dung_sai", 0), (0.01, "khac", 1)):
        tol["tolerance"] = {"statement_precision": 0.0, "statement_recall": 0.0, "statement_f1": f1_tol}
        tol_path.write_text(json.dumps(tol), encoding="utf-8")
        assert RF.main(base + ["--reproduce", main_s1]) == code
        rep = json.loads((clone / "results" / "reproduce" / f"{main_s1}.json").read_text(encoding="utf-8"))
        assert rep["verdict"] == want and rep["device_official"] == "cuda"
        assert rep["tolerance"]["per_metric"]["statement_f1"] == f1_tol
        assert rep["compare"]["statement_f1"]["abs_diff"] == pytest.approx(0.02)


def test_post_train_agent_gets_only_the_tools_it_needs(tmp_path, monkeypatch):
    """``--post-train-agent``: quyền tối thiểu (đọc/sửa tệp, git, python của repo và của bản clone I-04, tác tử con);
    không Bash tự do, không công cụ mạng. Prompt mở đầu bằng đường dẫn tuyệt đối của bản clone."""
    clone = tmp_path / "repo-i04-clone"
    tools = RF.post_train_tools(clone)
    assert tools[:len(RF.POST_TRAIN_TOOLS)] == RF.POST_TRAIN_TOOLS
    assert f"Bash({clone.as_posix()}/implement/.venv/Scripts/python:*)" in tools
    assert f"Bash({clone.as_posix()}/implement/.venv/bin/python:*)" in tools
    assert "Bash" not in tools and "Bash(*)" not in tools
    assert not {t for t in tools if t.split("(")[0] in ("WebFetch", "WebSearch")}
    assert all(t.startswith(("Read", "Edit", "Write", "Glob", "Grep", "Agent", "Bash(")) for t in tools)
    prompt = tmp_path / "prompt.md"
    prompt.write_text("# Prompt sau train\n", encoding="utf-8")
    monkeypatch.setattr(RF, "POST_TRAIN_PROMPT", prompt)
    text = RF.post_train_prompt(clone)
    assert text.startswith("<!-- run_full --post-train-agent:") and clone.as_posix() in text.splitlines()[0]
    assert text.endswith("# Prompt sau train\n")
    calls = []
    monkeypatch.setattr(RF.shutil, "which", lambda name: None)
    assert RF.post_train_agent(calls.append) == 1 and "không thấy lệnh claude" in calls[0]


def test_post_train_prompt_matches_the_repository(straight, capsys):
    """``prompt/prompt-sau-train.md`` được một phiên không có ngữ cảnh làm theo, nên phải khớp repo:

    - mọi tệp đầu vào nó nhắc tới đều có (trừ đầu ra của lần chạy và tệp phiên đó tạo mới);
    - mọi ``python -m <mô-đun>`` đều có mô-đun;
    - đoạn Python so bảng với registry (mục 1) chạy được trên lần chạy giả và cho ``True`` ở mọi bảng."""
    import importlib.util
    import re
    import textwrap

    text = RF.POST_TRAIN_PROMPT.read_text(encoding="utf-8")
    outputs = ("results/", "runs/", "data/", "configs/experiments/", "plan/bao-cao-viec/", "docs/tom-tat-viec/")
    missing = []
    for tick in set(re.findall(r"`([^`\s<>]+\.(?:md|py|ps1|sh|txt|csv|json|yaml))`", text)):
        rel = tick.removeprefix("../").removeprefix("implement/")
        if "/" not in tick or rel.startswith(outputs) or "*" in rel:
            continue
        if not ((RF.REPO / tick).exists() or (RF.ROOT / rel).exists()):
            missing.append(tick)
    assert not missing, f"prompt nhắc tới tệp không có: {sorted(missing)}"
    modules = set(re.findall(r"python -m (sbpvd[\w.]*)", text))
    assert {"sbpvd.scripts.run_full", "sbpvd.eval.error_analysis", "sbpvd.scripts.build_report"} <= modules
    assert all(importlib.util.find_spec(m) is not None for m in modules), modules
    for flag in set(re.findall(r"run_full[^`\n]*?(--[a-z-]+)", text)):
        assert flag in {a for act in RF.parser()._actions for a in act.option_strings}, flag

    out, _ = straight
    code = textwrap.dedent(re.search(r"```python\n(.*?)```", text, re.S).group(1))  # khối mã nằm trong danh sách
    assert 'res = Path("results")' in code
    exec(code.replace('Path("results")', f"Path({str(out / 'results')!r})"), {})
    printed = capsys.readouterr().out.split()
    assert printed == ["main", "True", "bootstrap", "True", "break", "True", "audit", "True", "tolerance", "True"]


def test_verify_traces_every_registry_row_and_catches_tampering(straight, tmp_path):
    """``--verify``: trên lần chạy giả liền mạch thì đạt; sửa một số, một sha256 hay một đường dẫn trong registry thì
    báo đúng dòng đó."""
    import shutil

    out, _ = straight
    clone = tmp_path / "copy"
    shutil.copytree(out, clone, ignore=shutil.ignore_patterns("runs", "cache"))  # registry trỏ tới tệp của `out`
    base = ["--mock", "--grid", "smoke", "--mock-dir", str(clone), "--device", "cpu", "--quiet", "--verify"]
    assert RF.main(base) == 0
    rep = json.loads((clone / "results" / "verify.json").read_text(encoding="utf-8"))
    assert rep["ok"] and rep["test_rows"] == 12 and rep["rows"] > rep["test_rows"]
    rows = R.read(clone / "results" / "registry.csv")
    # định danh kiến trúc có trong registry: phương pháp học mang kiến trúc theo bài báo, B0/B1 để trống
    arch = {r["method"]: r["architecture"] for r in rows}
    assert arch["ssgnn"] == arch["b2"] == "paper/typeattn/stmt-types-v1" and arch["b3"] == "paper/none/stmt-types-v1"
    assert arch["b0a"] == arch["b1"] == ""
    t = next(i for i, r in enumerate(rows) if r["split"] == "test" and r["method"] == "ssgnn")
    rows[t]["statement_f1"] = "0.123"
    v = next(i for i, r in enumerate(rows) if r["split"] == "val" and r["checkpoint_sha256"])
    rows[v]["checkpoint_sha256"] = "0" * 64
    b = next(i for i, r in enumerate(rows) if r["method"] == "b0a" and r["split"] == "val")
    rows[b]["predictions_path"] = str(tmp_path / "khong-co.jsonl")
    a = next(i for i, r in enumerate(rows) if r["split"] == "val" and r["method"] == "b2" and i != v)
    rows[a]["architecture"] = "legacy/ggnn"
    R.write(clone / "results" / "registry.csv", rows)
    assert RF.main(base) == 1
    issues = "\n".join(json.loads((clone / "results" / "verify.json").read_text(encoding="utf-8"))["issues"])
    assert f"{rows[t]['run_id']}/test: statement_f1 = 0.123" in issues
    assert f"{rows[v]['run_id']}/val: sha256 của" in issues
    assert f"{rows[b]['run_id']}/val: không thấy predictions_path" in issues
    assert f"{rows[a]['run_id']}/val: kiến trúc paper/typeattn/stmt-types-v1 theo config.yaml, registry ghi " \
           "legacy/ggnn" in issues


def test_x01_runs_after_e04_with_its_own_rows_and_test_lock(straight, tmp_path):
    """X-01 (--x01): chỉ chạy sau E-04; thêm dòng X1-tune/X1-main cho rq3-*, mỗi (phương pháp, seed) test một lần;
    tệp dự đoán giữ schema v1 (họ b2), checkpoint và registry mang tên rq3-*; --verify đạt; chạy lại không đổi gì."""
    import shutil

    from sbpvd.eval import metrics as E

    fresh = tmp_path / "fresh"
    args = ["--mock", "--grid", "smoke", "--device", "cpu", "--quiet", "--report-mock", "--x01"]
    assert RF.main(args + ["--mock-dir", str(fresh)]) == 1  # chưa có DONE.json của E-04
    clone = tmp_path / "clone"
    shutil.copytree(straight[0], clone)
    before = R.read(clone / "results" / "registry.csv")
    assert RF.main(args + ["--mock-dir", str(clone)]) == 0
    rows = R.read(clone / "results" / "registry.csv")
    assert rows[:len(before)] == before  # dòng E-04 giữ nguyên
    new = rows[len(before):]
    assert {r["experiment"] for r in new} == {"X1-tune", "X1-main"}
    tests = [r for r in new if r["split"] == "test"]
    assert sorted((r["method"], r["seed"]) for r in tests) == sorted(
        (m, str(s)) for m in RF.RQ3_METHODS for s in RF.SEEDS)
    assert all(r["gnn_type"] == r["method"].split("-")[1] and r["final"] == "true" for r in tests)
    for r in tests:
        preds = E.read_jsonl(clone / r["predictions_path"]) if not Path(r["predictions_path"]).is_absolute()             else E.read_jsonl(Path(r["predictions_path"]))
        assert {p["method"] for p in preds} == {"b2"}
    done = json.loads((clone / "results" / "x01" / "DONE.json").read_text(encoding="utf-8"))
    assert done["x01_test_rows"] == 12 and set(done["finals"]) == set(RF.RQ3_METHODS)
    boot = json.loads((clone / "results" / "x01" / "bootstrap.json").read_text(encoding="utf-8"))
    assert sorted((b["base"], b["other"]) for b in boot) == sorted(
        (base, m) for base in ("b2", "ssgnn") for m in RF.RQ3_METHODS)
    report = (clone / "experiments.md").read_text(encoding="utf-8")
    assert "RQ3 GATv2" in report and "B2 (không Tree-LSTM) − RQ3 GCN" in report
    assert RF.main(["--mock", "--grid", "smoke", "--device", "cpu", "--quiet", "--mock-dir", str(clone),
                    "--verify"]) == 0
    rep = json.loads((clone / "results" / "verify.json").read_text(encoding="utf-8"))
    assert rep["ok"] and rep["test_rows"] == 24
    registry = (clone / "results" / "registry.csv").read_bytes()
    assert RF.main(args + ["--mock-dir", str(clone)]) == 0  # chạy lại: mọi run đã xong, registry không đổi
    assert (clone / "results" / "registry.csv").read_bytes() == registry


def test_x08_scores_smartcheck_once_on_the_covered_subset(straight, tmp_path):
    """X-08 (--x08): chỉ chạy sau E-04; b4, b4e (X8-main) và b4-npm, b4e-npm (X8-sens) mỗi phương pháp một dòng test,
    tính trên các đồ thị SmartCheck chạy được; bootstrap SS-GNN − B4 trên cùng tập con; --verify đạt; chạy lại không
    đổi registry; khóa test chặn lần chấm thứ hai."""
    import shutil

    from sbpvd.eval import metrics as E

    args = ["--mock", "--grid", "smoke", "--device", "cpu", "--quiet", "--report-mock", "--x08"]
    assert RF.main(args + ["--mock-dir", str(tmp_path / "fresh")]) == 1  # chưa có DONE.json của E-04
    clone = tmp_path / "clone"
    shutil.copytree(straight[0], clone)
    before = R.read(clone / "results" / "registry.csv")
    assert RF.main(args + ["--mock-dir", str(clone)]) == 0
    rows = R.read(clone / "results" / "registry.csv")
    assert rows[:len(before)] == before
    new = rows[len(before):]
    assert sorted((r["method"], r["experiment"], r["split"], r["seed"], r["final"]) for r in new) == sorted(
        (m, e, "test", "", "true") for m, e in RF.X08_EXPERIMENT.items())
    for r in new:
        m = json.loads((clone / r["metrics_path"]).read_text(encoding="utf-8")) if not Path(r["metrics_path"]).is_absolute() \
            else json.loads(Path(r["metrics_path"]).read_text(encoding="utf-8"))
        assert m["schema_version"] == "metrics-v2" and m["method"] == r["method"].removesuffix("-npm")
        preds = E.read_jsonl(Path(r["predictions_path"]) if Path(r["predictions_path"]).is_absolute()
                             else clone / r["predictions_path"])
        covered = {p["graph_id"] for p in preds}
        test = [json.loads(line) for line in (clone / "data" / "splits" / "test.jsonl").read_text(
            encoding="utf-8").splitlines() if line.strip()]
        assert 0 < len(covered) < len(test)  # tệp lỗi bị loại khỏi phép so
        assert m["statement"]["support_pos"] + m["statement"]["support_neg"] == len(preds)
    boot = json.loads((clone / "results" / "x08" / "bootstrap.json").read_text(encoding="utf-8"))
    assert sorted(b["other"] for b in boot) == ["b4", "b4e"] and all(b["base"] == "ssgnn" for b in boot)
    tables = {p.stem for p in (clone / "results" / "x08" / "tables").glob("*.md")}
    assert tables == {"x08-main", "x08-coverage", "x08-callkind", "x08-bootstrap"}
    main_md = (clone / "results" / "x08" / "tables" / "x08-main.md").read_text(encoding="utf-8")
    assert "B4 (SmartCheck, UNCHECKED_CALL)" in main_md and "SS-GNN" in main_md
    assert RF.main(["--mock", "--grid", "smoke", "--device", "cpu", "--quiet", "--mock-dir", str(clone),
                    "--verify"]) == 0
    registry = (clone / "results" / "registry.csv").read_bytes()
    assert RF.main(args + ["--mock-dir", str(clone)]) == 0
    assert (clone / "results" / "registry.csv").read_bytes() == registry
    with pytest.raises(R.TestLockError):
        R.check_test_allowed(R.read(clone / "results" / "registry.csv"), method="b4", seed=None, final=True)


def test_x05_trains_ssgnn_du_on_splits_v2_with_its_own_rows(straight, tmp_path):
    """X-05 (--x05): chỉ chạy sau E-04; ssgnn-du học trên splits-v2 (graph-v2), dòng X5-tune/X5-main, mỗi seed test một
    lần; checkpoint ghi graph-v2 và kiến trúc +du; so với SS-GNN của E4-main bằng bootstrap và luật kết luận; --verify
    đạt; chạy lại không đổi registry; --x05 --check chỉ ước tính, không ghi registry."""
    import shutil

    from sbpvd.eval import metrics as E
    from sbpvd.train import train as TR

    args = ["--mock", "--grid", "smoke", "--device", "cpu", "--quiet", "--report-mock", "--x05"]
    assert RF.main(args + ["--mock-dir", str(tmp_path / "fresh")]) == 1  # chưa có DONE.json của E-04
    clone = tmp_path / "clone"
    shutil.copytree(straight[0], clone)
    before = R.read(clone / "results" / "registry.csv")
    assert RF.main(args + ["--mock-dir", str(clone), "--check"]) == 0
    check = json.loads((clone / "results" / "x05" / "check.json").read_text(encoding="utf-8"))
    assert check["data"]["train_extra_edges"] > 0 and check["estimate_seconds"] > 0
    assert check["this_device"]["estimate_seconds"] > 0 and check["this_device"]["calibration"]["calibration"] > 0
    assert R.read(clone / "results" / "registry.csv") == before
    assert RF.main(args + ["--mock-dir", str(clone)]) == 0
    rows = R.read(clone / "results" / "registry.csv")
    assert rows[:len(before)] == before
    new = rows[len(before):]
    assert {r["experiment"] for r in new} == {"X5-tune", "X5-main"} and {r["method"] for r in new} == {"ssgnn-du"}
    tests = [r for r in new if r["split"] == "test"]
    assert sorted(r["seed"] for r in tests) == [str(s) for s in RF.SEEDS]
    assert all(r["architecture"].startswith("paper/typeattn+du/") and r["final"] == "true" for r in tests)
    for r in tests:
        path = Path(r["predictions_path"]) if Path(r["predictions_path"]).is_absolute() else clone / r["predictions_path"]
        assert {p["method"] for p in E.read_jsonl(path)} == {"ssgnn"}
        ckpt = Path(r["checkpoint_path"]) if Path(r["checkpoint_path"]).is_absolute() else clone / r["checkpoint_path"]
        _, _, meta = TR.load_checkpoint(ckpt)
        assert meta["schema_versions"]["graph"] == "graph-v2" and meta["schema_versions"]["tensor"] == "tensor-v3"
        assert meta["method"] == "ssgnn-du"
    cmp_ = json.loads((clone / "results" / "x05" / "compare.json").read_text(encoding="utf-8"))
    assert cmp_["bootstrap"]["base"] == "ssgnn-du" and cmp_["bootstrap"]["other"] == "ssgnn"
    assert cmp_["bootstrap"]["seeds"] == 3 and set(cmp_["per_seed_f1_diff"]) == {"0", "1", "2"}
    assert cmp_["verdict"] in ("cạnh def-use giúp", "cạnh def-use làm giảm", "chưa thấy khác biệt rõ")
    tables = {p.stem for p in (clone / "results" / "x05" / "tables").glob("*.md")}
    assert tables == {"x05-main", "x05-bootstrap", "x05-verdict", "x05-groups", "x05-tune"}
    done = json.loads((clone / "results" / "x05" / "DONE.json").read_text(encoding="utf-8"))
    assert done["x05_test_rows"] == 3 and done["data"]["tag"] == "mock-du"
    assert RF.main(["--mock", "--grid", "smoke", "--device", "cpu", "--quiet", "--mock-dir", str(clone),
                    "--verify"]) == 0
    registry = (clone / "results" / "registry.csv").read_bytes()
    assert RF.main(args + ["--mock-dir", str(clone)]) == 0
    assert (clone / "results" / "registry.csv").read_bytes() == registry
    with pytest.raises(R.TestLockError):
        R.check_test_allowed(R.read(clone / "results" / "registry.csv"), method="ssgnn-du", seed=0, final=True)


def test_x09_combines_the_three_ssgnn_runs_once(straight, tmp_path):
    """X-09 (--x09): chỉ chạy sau E-04; gộp dự đoán có sẵn của ba seed SS-GNN, một dòng val và một dòng test (X9-main);
    mọi câu lệnh bị báo đúng khi ít nhất 2 mô hình báo; không huấn luyện; --verify đạt và phát hiện khi ngưỡng của một
    thành viên bị đổi; chạy lại không đổi registry; khóa test chặn lần chấm thứ hai."""
    import shutil

    from sbpvd.eval import metrics as E

    args = ["--mock", "--grid", "smoke", "--device", "cpu", "--quiet", "--report-mock", "--x09"]
    assert RF.main(args + ["--mock-dir", str(tmp_path / "fresh")]) == 1  # chưa có DONE.json của E-04
    clone = tmp_path / "clone"
    shutil.copytree(straight[0], clone)
    at = lambda p: Path(p) if Path(p).is_absolute() else clone / p  # noqa: E731
    before = R.read(clone / "results" / "registry.csv")
    ckpts = sorted((clone / "runs").rglob("checkpoint.pt"))
    assert RF.main(args + ["--mock-dir", str(clone)]) == 0
    assert sorted((clone / "runs").rglob("checkpoint.pt")) == ckpts
    rows = R.read(clone / "results" / "registry.csv")
    assert rows[:len(before)] == before
    new = rows[len(before):]
    assert [(r["method"], r["experiment"], r["split"], r["seed"], r["final"], r["checkpoint_path"]) for r in new] == [
        ("ssgnn-ens", "X9-main", s, "0", "true", "") for s in ("val", "test")]
    members = sorted((r for r in before if r["method"] == "ssgnn" and r["split"] == "test"), key=lambda r: r["seed"])
    votes: dict = {}
    for r in members:
        for p in E.read_jsonl(at(r["predictions_path"])):
            votes[(p["graph_id"], p["node_id"])] = votes.get((p["graph_id"], p["node_id"]), 0) + p["pred"]
    ens = E.read_jsonl(at(new[1]["predictions_path"]))
    assert len(ens) == len(votes) and all(p["pred"] == int(votes[(p["graph_id"], p["node_id"])] >= 2) for p in ens)
    doc = json.loads((clone / "results" / "x09" / "ensemble.json").read_text(encoding="utf-8"))
    assert [m["run_id"] for m in doc["members"]] == [r["run_id"] for r in members]
    assert new[0]["threshold_contract"] == new[1]["threshold_contract"] == repr(doc["threshold_contract"])
    cmp_ = json.loads((clone / "results" / "x09" / "compare.json").read_text(encoding="utf-8"))
    assert cmp_["bootstrap"]["base"] == "ssgnn-ens" and cmp_["bootstrap"]["seeds"] == 3
    assert cmp_["verdict"] in ("gộp giúp", "gộp làm giảm", "chưa thấy khác biệt rõ")
    assert [len(v) for v in cmp_["counts"].values()] == [4, 4]
    assert {p.stem for p in (clone / "results" / "x09" / "tables").glob("*.md")} == {
        "x09-main", "x09-bootstrap", "x09-verdict", "x09-counts"}
    verify = ["--mock", "--grid", "smoke", "--device", "cpu", "--quiet", "--mock-dir", str(clone), "--verify"]
    assert RF.main(verify) == 0
    registry = (clone / "results" / "registry.csv").read_bytes()
    assert RF.main(args + ["--mock-dir", str(clone)]) == 0
    assert (clone / "results" / "registry.csv").read_bytes() == registry
    with pytest.raises(R.TestLockError):
        R.check_test_allowed(rows, method="ssgnn-ens", seed=0, final=True)
    moved = [{**r, "threshold": "0.123"} if r["run_id"] == members[1]["run_id"] else r for r in rows]
    R.write(clone / "results" / "registry.csv", moved)
    assert RF.main(verify) == 1 and RF.main(args + ["--mock-dir", str(clone)]) == 1


def test_x09_verdict_rule():
    boot = lambda lo, hi: {"low": lo, "high": hi}  # noqa: E731
    assert RF.x09_verdict(boot(0.01, 0.05), {"0": 0.02, "1": 0.01, "2": 0.03}) == "gộp giúp"
    assert RF.x09_verdict(boot(0.01, 0.05), {"0": 0.02, "1": -0.01, "2": 0.03}) == "chưa thấy khác biệt rõ"
    assert RF.x09_verdict(boot(-0.01, 0.05), {"0": 0.02, "1": 0.01, "2": 0.03}) == "chưa thấy khác biệt rõ"
    assert RF.x09_verdict(boot(-0.05, -0.01), {"0": -0.02, "1": -0.01, "2": -0.03}) == "gộp làm giảm"
    assert RF.x09_verdict(None, {"0": 0.02, "1": 0.01, "2": 0.03}) == "chưa đủ dữ liệu"


def test_x05_verdict_rule():
    boot = lambda lo, hi: {"low": lo, "high": hi}  # noqa: E731
    assert RF.x05_verdict(boot(0.01, 0.05), {"0": 0.02, "1": 0.01, "2": 0.03}) == "cạnh def-use giúp"
    assert RF.x05_verdict(boot(0.01, 0.05), {"0": 0.02, "1": -0.01, "2": 0.03}) == "chưa thấy khác biệt rõ"
    assert RF.x05_verdict(boot(-0.01, 0.05), {"0": 0.02, "1": 0.01, "2": 0.03}) == "chưa thấy khác biệt rõ"
    assert RF.x05_verdict(boot(-0.05, -0.01), {"0": -0.02, "1": -0.01, "2": -0.03}) == "cạnh def-use làm giảm"
    assert RF.x05_verdict(None, {"0": 0.1, "1": 0.1, "2": 0.1}) == "chưa đủ dữ liệu"


def test_x04_trains_io_models_on_overflow_data_with_its_own_rows(straight, tmp_path):
    """X-04 (--x04): chỉ chạy sau E-04; io-ssgnn, io-b2, io-b3 học trên data-io-v1 giả (graph-v2, integer-overflow) với
    từ vựng riêng, dòng X4-tune/X4-main, mỗi (phương pháp, seed) test một lần, B0-io một lần; chỉ số metrics-v2 có
    by_arith_op; bootstrap io-ssgnn − {B0-io, io-b2, io-b3}; --verify đạt; chạy lại không đổi registry; --x04 --check chỉ
    ước tính, không ghi registry, không đụng từ vựng của lần chạy thật."""
    import shutil

    from sbpvd.eval import metrics as E
    from sbpvd.train import train as TR

    args = ["--mock", "--grid", "smoke", "--device", "cpu", "--quiet", "--report-mock", "--x04"]
    assert RF.main(args + ["--mock-dir", str(tmp_path / "fresh")]) == 1  # chưa có DONE.json của E-04
    clone = tmp_path / "clone"
    shutil.copytree(straight[0], clone)
    before = R.read(clone / "results" / "registry.csv")
    assert RF.main(args + ["--mock-dir", str(clone), "--check"]) == 0
    check = json.loads((clone / "results" / "x04" / "check.json").read_text(encoding="utf-8"))
    assert check["estimate_seconds"] > 0 and check["data"]["train_label1"] > 0
    assert check["this_device"]["estimate_seconds"] > 0 and check["this_device"]["calibration"]["calibration"] > 0
    assert R.read(clone / "results" / "registry.csv") == before
    assert not (clone / "results" / "x04" / "vocab.json").exists()
    assert RF.main(args + ["--mock-dir", str(clone)]) == 0
    rows = R.read(clone / "results" / "registry.csv")
    assert rows[:len(before)] == before
    new = rows[len(before):]
    assert {r["experiment"] for r in new} == {"X4-tune", "X4-main"}
    assert {r["method"] for r in new} == set(RF.X04_METHODS) | {"b0io"}
    tests = [r for r in new if r["split"] == "test"]
    assert sorted((r["method"], r["seed"]) for r in tests) == sorted(
        [(m, str(s)) for m in RF.X04_METHODS for s in RF.SEEDS] + [("b0io", "")])
    resolve = lambda v: Path(v) if Path(v).is_absolute() else clone / v  # noqa: E731
    for r in tests:
        m = json.loads(resolve(r["metrics_path"]).read_text(encoding="utf-8"))
        assert m["schema_version"] == "metrics-v2" and m["vulnerability"] == "integer-overflow" and m["by_arith_op"]
        assert "by_call_kind" not in m
        if r["method"] == "b0io":
            continue
        assert {p["method"] for p in E.read_jsonl(resolve(r["predictions_path"]))} == {RF.X04_BASE_OF[r["method"]]}
        _, _, meta = TR.load_checkpoint(resolve(r["checkpoint_path"]))
        assert meta["method"] == r["method"] and meta["schema_versions"]["graph"] == "graph-v2"
    done = json.loads((clone / "results" / "x04" / "DONE.json").read_text(encoding="utf-8"))
    assert done["x04_test_rows"] == 10 and done["data"]["tag"] == "mock-io" and set(done["finals"]) == set(RF.X04_METHODS)
    assert (clone / "results" / "x04" / "vocab.json").exists()
    boot = json.loads((clone / "results" / "x04" / "bootstrap.json").read_text(encoding="utf-8"))
    assert sorted(b["other"] for b in boot) == ["b0io", "io-b2", "io-b3"] and {b["base"] for b in boot} == {"io-ssgnn"}
    sc = json.loads((clone / "results" / "x04" / "shortcuts.json").read_text(encoding="utf-8"))
    assert set(sc) >= {"train", "val", "verdict"}
    tables = {p.stem for p in (clone / "results" / "x04" / "tables").glob("*.md")}
    assert tables == {"x04-main", "x04-bootstrap", "x04-arith", "x04-neutral", "x04-tune", "x04-shortcuts"}
    main_md = (clone / "results" / "x04" / "tables" / "x04-main.md").read_text(encoding="utf-8")
    assert "SS-GNN (tràn số)" in main_md and "B0-io (mọi phép số học)" in main_md
    assert RF.main(["--mock", "--grid", "smoke", "--device", "cpu", "--quiet", "--mock-dir", str(clone),
                    "--verify"]) == 0
    registry = (clone / "results" / "registry.csv").read_bytes()
    assert RF.main(args + ["--mock-dir", str(clone)]) == 0
    assert (clone / "results" / "registry.csv").read_bytes() == registry
    with pytest.raises(R.TestLockError):
        R.check_test_allowed(R.read(clone / "results" / "registry.csv"), method="io-ssgnn", seed=1, final=True)
    with pytest.raises(R.TestLockError):
        R.check_test_allowed(R.read(clone / "results" / "registry.csv"), method="b0io", seed=None, final=True)


def test_x04_grid_and_test_experiment():
    assert [p["model"]["num_layers"] for p in RF.grid_points("io-b3", "reduced")] == [0, 0]
    assert len(RF.grid_points("io-ssgnn", "reduced")) == len(RF.grid_points("io-b2", "reduced")) == 6
    assert {RF.test_experiment(m) for m in RF.X04_METHODS + ("b0io",)} == {"X4-main"}
    assert RF.test_experiment("ssgnn") == "E4-main"
    assert RF._pct(0.125) == "12,5%" and RF._pct(None) == "—"
