"""Test khung demo CLI (việc I-03, phần chuẩn bị trước khi có M-04, D-02, I-01).

Bộ chấm điểm thật (M-04) chưa có, nên test dùng một bộ chấm điểm GIẢ chỉ để thử giao diện:
câu lệnh có token ``call`` hoặc ``transfer`` trong cây được 0,9 điểm, câu lệnh khác 0,1.

1. Ba định dạng đầu ra (text, json, html) trên 4 tệp demo: đúng câu lệnh, đúng dòng–cột, HTML tô sáng mọi dòng
   của câu lệnh nhiều dòng và giữ nguyên Unicode.
2. Mã lỗi riêng: sai tham số, không thấy tệp, phiên bản không hỗ trợ, lỗi biên dịch, không có hàm, chưa có M-04.

Chạy trong implement/: python -m pytest tests/test_demo.py
"""

from __future__ import annotations

import json
from pathlib import Path

from sbpvd.demo.__main__ import main
from sbpvd.demo.pipeline import ExitCode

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
    code, _, err = run(capsys, SAMPLES / "d1_classic_reentrancy.sol", scorer=None)
    assert code == ExitCode.NO_SCORER and "M-04" in err
