"""Test demo CLI (việc I-03).

Phần giao diện dùng một bộ chấm điểm GIẢ để kết quả không phụ thuộc mô hình: câu lệnh có token ``call`` hoặc
``transfer`` trong cây được 0,9 điểm, câu lệnh khác 0,1. Phần mô hình thật dùng checkpoint mock của I-01.

1. Ba định dạng đầu ra (text, json, html) trên 4 tệp demo: đúng câu lệnh, đúng dòng–cột, HTML tô sáng mọi dòng
   của câu lệnh nhiều dòng và giữ nguyên Unicode.
2. Mã lỗi riêng: sai tham số, không thấy tệp, phiên bản không hỗ trợ, lỗi biên dịch, không có hàm, không có
   hoặc không nạp được checkpoint.
3. Chọn checkpoint mặc định: checkpoint final của ``run_full`` trước, rồi checkpoint mock.
4. Huấn luyện lại checkpoint mock cố định (``smoke_mock`` seed 0, 5 epoch, CPU) và so khớp đầu ra của 5 mẫu với
   ``demo/expected/`` (mẫu 5 bị bỏ qua nếu máy không có ``data/``).

Chạy trong implement/: python -m pytest tests/test_demo.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sbpvd.demo import expected as X
from sbpvd.demo.__main__ import main
from sbpvd.demo.pipeline import ExitCode, default_checkpoint, load_scorer

SAMPLES = Path(__file__).resolve().parents[1] / "demo" / "samples"


def fake_scorer(graphs):
    """Điểm giả (không phải mô hình): chỉ để thử giao diện."""
    return {(g["graph_id"], n["id"]): (0.9 if {"call", "transfer"} & set(n["ast"]["values"]) else 0.1)
            for g in graphs for n in g["nodes"] if not n["virtual"]}


def run(capsys, *args, scorer=fake_scorer):
    code = main([str(a) for a in args], scorer=scorer)
    out = capsys.readouterr()
    return code, out.out, out.err


def test_json_output_lists_suspicious_statements(capsys):
    code, out, _ = run(capsys, SAMPLES / "d1_classic_reentrancy.sol", "--format", "json")
    assert code == ExitCode.OK
    data = json.loads(out)
    assert data["solc_version"] == "0.8.34" and data["threshold"] == 0.5
    assert [(f["function"], f["start_line"], f["start_col"], f["code"]) for f in data["findings"]] == [
        ("withdraw", 14, 9, '(bool ok, ) = msg.sender.call{value: amount}("")')]
    assert {f["function"]: f["flagged"] for f in data["functions"]} == {"deposit": 0, "withdraw": 1}


def test_demo_graphs_carry_call_kind_like_the_dataset():
    """Đồ thị của demo có ``call_kind`` tính như D-05 khi dựng ``data-v1``, nên loại câu lệnh (External/Internal
    FunctionCall) lúc suy luận giống lúc huấn luyện. Trước khi sửa, demo để ``call_kind`` rỗng ở mọi nút."""
    from sbpvd.demo.pipeline import analyze
    from sbpvd.features.stmt_types import STMT_TYPES, virtual_layout

    graphs = []

    def capture(gs):
        graphs.extend(gs)
        return fake_scorer(gs)

    fixture = Path(__file__).resolve().parent / "fixtures" / "sbp" / "f02_r1a_bool_custom_name.sol"
    analyze(fixture, scorer=capture)
    claim = next(g for g in graphs if g["function"] == "claim")
    types, *_ = virtual_layout(claim)
    got = [(n["id"], n["call_kind"], STMT_TYPES[t]) for n, t in zip(claim["nodes"], types)]
    assert got == [(0, None, "ENTRY"), (1, None, "VariableDeclarationStatement"),
                   (2, "external-call", "External FunctionCall"), (3, None, "State Assignment"), (4, None, "EXIT")]


def test_text_output_and_limitation_note(capsys):
    code, out, _ = run(capsys, SAMPLES / "d3_nonreentrant_guard.sol")
    assert code == ExitCode.OK
    assert "GuardedBank.withdraw" in out and "modifier" in out  # hàm có nonReentrant vẫn bị báo: hạn chế đã nêu


def test_html_highlights_every_line_of_multiline_statement(capsys, tmp_path):
    page = tmp_path / "d4.html"
    code, out, _ = run(capsys, SAMPLES / "d4_multiline_unicode.sol", "--format", "html", "--out", page)
    assert code == ExitCode.OK and "Đã ghi html" in out
    text = page.read_text(encoding="utf-8")
    hits = [line for line in text.split("<tr") if line.startswith(' class="hit"')]
    assert len(hits) == 4  # bool ok = token.transfer( … ); trải dòng 20–23
    assert '<td class="n">20</td>' in hits[0] and '<td class="n">23</td>' in hits[-1]
    assert "🚀" in text and "ă â đ ê ô ơ ư" in text  # Unicode giữ nguyên
    source_table = text.split('<table class="src">')[1]
    assert "address =&gt; uint256" in source_table and "address => uint256" not in source_table  # mã nguồn được escape
    assert "<script" not in text


def test_all_demo_samples_run_and_are_deterministic(capsys):
    for sample in sorted(SAMPLES.glob("*.sol")):
        first = run(capsys, sample, "--format", "json")
        second = run(capsys, sample, "--format", "json")
        assert first[0] == ExitCode.OK and first == second, sample.name
    d2 = json.loads(run(capsys, SAMPLES / "d2_checks_effects_interactions.sol", "--format", "json")[1])
    assert len(d2["findings"]) == 1  # bộ chấm giả không phân biệt thứ tự; mô hình thật mới phân biệt được


def test_error_codes(capsys, tmp_path):
    assert run(capsys, "--format", "pdf", SAMPLES / "d1_classic_reentrancy.sol")[0] == ExitCode.USAGE
    code, _, err = run(capsys, tmp_path / "khong_co.sol")
    assert code == ExitCode.FILE_NOT_FOUND and "không tìm thấy" in err
    old = tmp_path / "old.sol"
    old.write_text("pragma solidity 0.3.6;\ncontract A { function f() public {} }\n", encoding="utf-8")
    code, _, err = run(capsys, old)
    assert code == ExitCode.UNSUPPORTED_VERSION and "0.3.6" in err
    broken = tmp_path / "broken.sol"
    broken.write_text("pragma solidity ^0.8.0;\ncontract A { function f() public { uint x = ; } }\n", encoding="utf-8")
    code, _, err = run(capsys, broken)
    assert code == ExitCode.COMPILE_ERROR and "lỗi biên dịch" in err
    iface = tmp_path / "iface.sol"
    iface.write_text("pragma solidity ^0.8.0;\ninterface I { function f() external; }\n", encoding="utf-8")
    assert run(capsys, iface)[0] == ExitCode.NO_FUNCTIONS
    code, _, err = run(capsys, SAMPLES / "d1_classic_reentrancy.sol", "--checkpoint", tmp_path / "khong_co.pt",
                       scorer=None)
    assert code == ExitCode.NO_SCORER and "M-04" in err
    bad = tmp_path / "hong.pt"
    bad.write_bytes(b"khong phai checkpoint")
    code, _, err = run(capsys, SAMPLES / "d1_classic_reentrancy.sol", "--checkpoint", bad, scorer=None)
    assert code == ExitCode.NO_SCORER and "không nạp được" in err


def test_default_checkpoint_prefers_final_then_mock(tmp_path):
    pointer, mock = tmp_path / "results" / "final-checkpoint.json", tmp_path / "mock.pt"
    assert default_checkpoint(pointer, mock) == (None, False)
    mock.write_bytes(b"x")
    assert default_checkpoint(pointer, mock) == (mock, True)
    final = tmp_path / "final.pt"
    pointer.parent.mkdir()
    pointer.write_text(json.dumps({"checkpoint_path": str(final)}), encoding="utf-8")
    assert default_checkpoint(pointer, mock) == (mock, True)  # con trỏ trỏ tới tệp chưa có thì vẫn dùng mock
    final.write_bytes(b"x")
    assert default_checkpoint(pointer, mock) == (final, False)


@pytest.fixture(scope="module")
def mock_checkpoint(tmp_path_factory):
    """Checkpoint mock cố định mà ``demo/expected/`` gắn với: smoke_mock seed 0, 200 đồ thị, 5 epoch, CPU."""
    from sbpvd.scripts import smoke_mock

    out = tmp_path_factory.mktemp("mock-ckpt")
    smoke_mock.run(out, count=200, seed=0, epochs=5, device="cpu", log=lambda *a, **k: None)
    return out / "checkpoint.pt"


def _close(a, b, tol=2e-3):
    return abs(a - b) <= tol


def test_mock_checkpoint_reproduces_expected_outputs(mock_checkpoint):
    ckpt = load_scorer(mock_checkpoint)
    assert ckpt.is_mock and ckpt.run_id == "smoke-mock-s0"
    names = [name for name, _, _ in X.samples()]
    assert names[:4] == ["d1_classic_reentrancy", "d2_checks_effects_interactions", "d3_nonreentrant_guard",
                         "d4_multiline_unicode"]
    assert sorted(p.stem for p in X.EXPECTED.glob("*.json")) == names + (
        [] if "d5_test_contract" in names else ["d5_test_contract"])
    for name, path, keep in X.samples():
        got = X.report_json(path, ckpt, keep_code=keep)
        want = json.loads((X.EXPECTED / f"{name}.json").read_text(encoding="utf-8"))
        assert _close(got["threshold"], want["threshold"]), name
        assert {k: got[k] for k in ("file", "solc_version", "model", "functions", "skipped")} ==                {k: want[k] for k in ("file", "solc_version", "model", "functions", "skipped")}, name
        assert len(got["findings"]) == len(want["findings"]), name
        for g, w in zip(got["findings"], want["findings"]):
            assert _close(g.pop("score"), w.pop("score")) and g == w, name
        assert keep or all("code" not in f for f in got["findings"])  # mẫu 5: không chép mã của tác giả


def test_ensemble_scorer_follows_the_majority_rule(mock_checkpoint, tmp_path, capsys, monkeypatch):
    """--ensemble (X-09): điểm gộp vượt 0,5 đúng khi ít nhất 2 trong 3 mô hình vượt ngưỡng của mình; checkpoint khác
    sha256 thì bị từ chối; không dùng cùng --checkpoint."""
    import hashlib

    from sbpvd.demo import pipeline as PL

    sha = hashlib.sha256(Path(mock_checkpoint).read_bytes()).hexdigest()
    taus = (0.0, 0.0, 1.0)  # hai mô hình luôn báo, một mô hình gần như không báo: đa số luôn báo
    doc = {"run_id": "x09-mock", "members": [{"run_id": f"m{i}", "seed": i, "checkpoint_path": str(mock_checkpoint),
                                              "checkpoint_sha256": sha, "threshold": t} for i, t in enumerate(taus)]}
    pointer = tmp_path / "ensemble.json"
    pointer.write_text(json.dumps(doc), encoding="utf-8")
    ckpt = PL.load_ensemble(pointer)
    single = load_scorer(mock_checkpoint)
    assert ckpt.threshold == 0.5 and ckpt.n_params == 3 * single.n_params and ckpt.is_mock
    sample = SAMPLES / "d1_classic_reentrancy.sol"
    rep = PL.analyze(sample, scorer=ckpt.scorer, threshold=ckpt.threshold)
    assert rep.findings and all(f.score >= 0.5 for f in rep.findings)
    doc["members"][1]["threshold"] = 1.0  # chỉ còn một mô hình báo
    pointer.write_text(json.dumps(doc), encoding="utf-8")
    ckpt = PL.load_ensemble(pointer)
    assert not PL.analyze(sample, scorer=ckpt.scorer, threshold=ckpt.threshold).findings
    doc["members"][1]["checkpoint_sha256"] = "0" * 64
    pointer.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(PL.DemoError):
        PL.load_ensemble(pointer)
    assert run(capsys, sample, "--ensemble", "--checkpoint", mock_checkpoint, scorer=None)[0] == ExitCode.USAGE


def test_all_formats_never_write_source_of_author_sample(tmp_path, mock_checkpoint, monkeypatch):
    """Mẫu không được giữ mã (mẫu 5, dữ liệu của tác giả): chỉ có JSON không trường ``code``; không có text, HTML."""
    author = tmp_path / "x.sol"
    author.write_text((SAMPLES / "d1_classic_reentrancy.sol").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(X, "samples", lambda: [("d1", SAMPLES / "d1_classic_reentrancy.sol", True), ("d5", author, False)])
    written = X.write_all(mock_checkpoint, tmp_path / "out", all_formats=True)
    assert written == ["d1.json", "d1.txt", "d1.html", "d5.json"]
    d5 = json.loads((tmp_path / "out" / "d5.json").read_text(encoding="utf-8"))
    assert d5["findings"] and all("code" not in f for f in d5["findings"])


def test_mock_checkpoint_warns_in_text_output(capsys, mock_checkpoint):
    code, out, _ = run(capsys, SAMPLES / "d1_classic_reentrancy.sol", "--checkpoint", mock_checkpoint, scorer=None)
    assert code == ExitCode.OK and "checkpoint mock" in out and "ClassicBank.withdraw" in out
