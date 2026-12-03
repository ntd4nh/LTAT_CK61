"""Test xuất đồ thị và ghép nhãn (việc G-04, phần chuẩn bị trước khi có D-05).

Dữ liệu: 4 mẫu sample-v1 hợp lệ của S-01 (tests/fixtures/samples/valid/), cộng các mẫu làm hỏng có chủ đích.

1. Mọi mẫu hợp lệ ra đồ thị graph-v1 hợp lệ; nhãn 1 và call_kind rơi đúng nút theo stmt_src; nút ảo label = -1.
2. Mỗi lý do bỏ qua được ghi đúng; bất biến "nhãn dương trong đồ thị = trong mẫu − của mẫu bị bỏ" luôn giữ.
3. Thống kê, báo cáo Markdown, dòng lệnh; tất định; mỗi tệp chỉ biên dịch một lần.

Chạy trong implement/: python -m pytest tests/test_graph_export.py
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from sbpvd.graph import export as ex
from sbpvd.graph.validate import validate_jsonl

VALID = Path(__file__).parent / "fixtures" / "samples" / "valid"
SAMPLES = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(VALID.glob("*.json"))}


def counting_compiler():
    calls = []

    def compiler(path, version):
        calls.append((path, version))
        return ex.compile_with_solcx(path, version)
    return compiler, calls


def test_valid_samples_become_valid_graphs():
    compiler, calls = counting_compiler()
    result = ex.export(SAMPLES.values(), compiler)
    assert len(result.graphs) == 4 and result.skipped == []
    assert result.positives_in_samples == result.positives_in_graphs == 2
    assert len(calls) == len({(s["file_path"], s["solc_version"]) for s in SAMPLES.values()})  # nhớ đệm theo tệp
    by_id = {g["sample_id"]: g for g in result.graphs}
    for name, sample in SAMPLES.items():
        g = by_id[sample["sample_id"]]
        assert g["graph_id"] == sample["sample_id"] and g["function_src"] == sample["function_src"]
        nodes = {n["src"]: n for n in g["nodes"] if not n["virtual"]}
        assert all(n["label"] == -1 for n in g["nodes"] if n["virtual"])
        for lab in sample["statement_labels"]:
            assert nodes[lab["stmt_src"]]["label"] == 1 and nodes[lab["stmt_src"]]["call_kind"] == lab["call_kind"]
        for call in sample["statement_calls"]:
            assert nodes[call["stmt_src"]]["call_kind"] == call["call_kind"]
        labelled = {lab["stmt_src"] for lab in sample["statement_labels"]}
        called = {c["stmt_src"] for c in sample["statement_calls"]}
        for src, n in nodes.items():
            assert n["label"] == int(src in labelled), (name, src)
            assert (n["call_kind"] is not None) == (src in called), (name, src)


def _spin_sample():
    """Mẫu neutral trỏ vào hàm spin của s08 (for(;;) không thoát được)."""
    from sbpvd.solidity.ast_loader import SolidityAst

    path = "tests/fixtures/solidity/s08_cfg_cases.sol"
    out, contents = ex.compile_with_solcx(path, "0.8.34")
    ast = SolidityAst(out, contents, "0.8.34")
    fn = next(f for f in ast.find_all("FunctionDefinition") if f.get("name") == "spin")
    s = copy.deepcopy(SAMPLES["neutral_no_sbp"])
    s.update(file_path=path, contract="S08", function="spin", function_src=fn["src"], statement_calls=[],
             sample_id="fx-s08__S08__spin__orig", contract_uid="fx-s08")
    return s


def _broken(name, **changes):
    s = copy.deepcopy(SAMPLES[name])
    for key, value in changes.items():
        if callable(value):
            value(s)
        else:
            s[key] = value
    return s


def _shift_label(s):  # vẫn nằm trong hàm nên qua validator sample-v1, nhưng không trùng src của nút nào
    for item in s["statement_labels"] + s["statement_calls"]:
        item["stmt_src"] = "1347:33:0"


def _drop_field(s):
    del s["function_src"]


def test_each_skip_reason_is_recorded_and_label_totals_hold():
    fs = SAMPLES["r1a_stripped"]["function_src"].split(":")
    wrong_fn = f"{int(fs[0]) - 1}:{int(fs[1]) + 1}:0"

    def compiler(path, version):
        if "f12" in path:
            raise RuntimeError("ParserError: giả lập lỗi biên dịch")
        return ex.compile_with_solcx(path, version)

    cases = [
        (_broken("r1a_stripped", function_src=wrong_fn), "function_not_found", 1),
        (_broken("r1a_stripped", statement_labels=_shift_label), "label_mismatch", 1),
        (_broken("neutral_unguarded", sample_id=_drop_field), "invalid_sample", 0),
        (SAMPLES["neutral_no_sbp"], "compile_failed", 0),
        (_spin_sample(), "exit_unreachable", 0),
    ]
    samples = [c[0] for c in cases] + [SAMPLES["r1b_stripped"]]
    result = ex.export(samples, compiler)
    assert [(s["reason"], s["positives"]) for s in result.skipped] == [(r, p) for _, r, p in cases]
    assert [g["sample_id"] for g in result.graphs] == [SAMPLES["r1b_stripped"]["sample_id"]]
    assert result.positives_in_samples == 3 and result.positives_in_graphs == 1 and result.positives_skipped == 2
    assert "ParserError" in result.skipped[3]["detail"]


def test_label_total_check_catches_lost_labels():
    result = ex.export([SAMPLES["r1a_stripped"]])
    result.graphs[0]["nodes"] = [{**n, "label": 0} if n["label"] == 1 else n for n in result.graphs[0]["nodes"]]
    with pytest.raises(AssertionError, match="nhãn dương"):
        result.check_label_totals()


def test_stats_report_cli_and_determinism(tmp_path, capsys):
    samples_file = tmp_path / "samples.jsonl"
    samples_file.write_text("".join(json.dumps(s) + "\n" for s in SAMPLES.values()) + json.dumps(_spin_sample()) + "\n",
                            encoding="utf-8")
    out, report = tmp_path / "graphs", tmp_path / "graph-stats.md"
    assert ex.main([str(samples_file), "--out", str(out), "--report", str(report)]) == 0
    assert validate_jsonl(out / "graphs.jsonl") == []
    skipped = [json.loads(line) for line in (out / "skipped.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [s["reason"] for s in skipped] == ["exit_unreachable"]
    stats = json.loads((out / "stats.json").read_text(encoding="utf-8"))
    assert stats["graphs"] == 4 and stats["skipped_by_reason"] == {"exit_unreachable": {"count": 1, "rate": 0.2}}
    assert stats["positives"] == {"samples": 2, "graphs": 2, "skipped": 0}
    text = report.read_text(encoding="utf-8")
    assert "| `exit_unreachable` | 1 | 20.00% |" in text and "Độ sâu cây AST con" in text
    assert "4/5 mẫu ra đồ thị" in capsys.readouterr().out
    first = (out / "graphs.jsonl").read_bytes()
    assert ex.main([str(samples_file), "--out", str(out)]) == 0
    assert (out / "graphs.jsonl").read_bytes() == first
