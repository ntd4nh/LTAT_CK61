"""Test baseline B1 Slither (việc E-03, phần chuẩn bị trước khi có D-06, G-04, S-03).

Không cần cài Slither: dùng kết quả thật của Slither 0.11.6 trên 17 fixture P-02, ghi sẵn ở
tests/fixtures/slither/recorded_results.json (chỉ giữ các trường cần).

1. Ánh xạ cảnh báo → nút theo dòng của lời gọi ra ngoài (P-04 mục 3.2): đúng nút, kể cả lời gọi trong điều kiện while;
   dòng "ghi trạng thái" của cảnh báo không làm nút bị báo; bản mở rộng thêm reentrancy-benign.
2. Tệp làm Slither lỗi được ghi lại và loại khỏi phép so sánh; tỷ lệ chạy được.
3. Dự đoán đúng dạng prediction-v1 (P-04 mục 8.2); dòng lệnh ghi predictions, failures, meta.

Chạy trong implement/: python -m pytest tests/test_slither_baseline.py
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import solcx

from sbpvd.eval import slither_baseline as sb
from sbpvd.graph.cfg import build_cfg, to_graph
from sbpvd.graph.statements import extract_all
from sbpvd.graph.validate import ROOT, validate_graph
from sbpvd.solidity.ast_loader import SolidityAst

RECORDED = json.loads((Path(__file__).parent / "fixtures" / "slither" / "recorded_results.json").read_text(encoding="utf-8"))
SBP = json.loads((Path(__file__).parent / "fixtures" / "sbp" / "expected_labels.json").read_text(encoding="utf-8"))
PREDICTION_FIELDS = {"run_id", "method", "seed", "graph_id", "node_id", "file_path", "contract", "span", "score", "pred",
                     "threshold"}


def recorded_runner(file_path, version, checks):
    return RECORDED["results"][f"{file_path}@{version}"]


@lru_cache(maxsize=None)
def graphs_of(file_path: str, version: str) -> tuple[dict, ...]:
    data = (ROOT / file_path).read_bytes()
    out = solcx.compile_standard({"language": "Solidity", "sources": {file_path: {"content": data.decode("utf-8")}},
                                  "settings": {"outputSelection": {"*": {"": ["ast"]}}}}, solc_version=version)
    graphs, _ = extract_all(SolidityAst(out, {file_path: data}, version))
    stem = Path(file_path).stem
    return tuple(to_graph(fs, build_cfg(fs), sample_id=f"{stem}__{fs.contract}__{fs.function}@{fs.function_src.split(':')[0]}__orig",
                          file_path=file_path, solc_version=version) for fs in graphs)


def all_graphs() -> list[dict]:
    return [g for fx in SBP["fixtures"] for g in graphs_of(f"tests/fixtures/sbp/{fx['file']}", fx["compile_versions"][-1])]


def flagged(predictions) -> set[tuple[str, str, int]]:
    """(tệp, hàm, dòng đầu của nút) của các nút bị báo."""
    graphs = {g["graph_id"]: g for g in all_graphs()}
    return {(Path(p["file_path"]).stem[:3], graphs[p["graph_id"]]["function"], p["span"]["start_line"])
            for p in predictions if p["pred"] == 1}


def test_recorded_results_cover_all_p02_fixtures():
    assert RECORDED["slither_version"] and set(RECORDED["checks"]) == set(sb.EXTENDED_CHECKS)
    assert len(RECORDED["results"]) == len(SBP["fixtures"]) == 17


def test_warnings_map_to_statement_nodes_by_call_line():
    result = sb.run(all_graphs(), run_id="b1-fx", runner=recorded_runner)
    assert result.failures == [] and result.success_rate == 1.0
    assert flagged(result.predictions) == {
        ("f01", "withdraw", 39), ("f02", "claim", 32), ("f05", "redeem", 36), ("f06", "withdrawTo", 41),
        ("f07", "exit", 31), ("f08", "flashLoan", 33), ("f08", "flashLoan", 34), ("f12", "release", 26),
        ("f15", "withdrawCall", 26), ("f17", "withdrawAll", 28),
        ("f09", "drain", 44),               # lời gọi trong điều kiện while → nút phần đầu while
        ("f13", "claim", 46),               # Slither phân tích xuyên hàm: lời gọi hàm nội bộ _pay(...) cũng bị báo
        ("f13", "_pay", 42),
    }
    by_key = {(p["graph_id"], p["node_id"]): p for p in result.predictions}
    for g in all_graphs():  # đúng một dự đoán cho mỗi nút câu lệnh, không dự đoán nút ảo
        assert {n["id"] for n in g["nodes"] if not n["virtual"]} == {k[1] for k in by_key if k[0] == g["graph_id"]}
    drain = next(g for g in all_graphs() if g["function"] == "drain")
    header = next(n for n in drain["nodes"] if n["span"] and n["span"]["start_line"] == 44)
    assert header["kind"] == "WhileStatement" and by_key[(drain["graph_id"], header["id"])]["pred"] == 1


def test_state_write_lines_are_not_flagged_and_extended_checks():
    lines = sb.call_lines(RECORDED["results"]["tests/fixtures/sbp/f12_neutral_no_sbp.sol@0.8.34"],
                          "tests/fixtures/sbp/f12_neutral_no_sbp.sol")
    assert lines == {26}  # dòng 27 (deposits[to] = 0) là "variables_written", không phải lời gọi
    base = flagged(sb.run(all_graphs(), run_id="b1", runner=recorded_runner).predictions)
    extended = flagged(sb.run(all_graphs(), run_id="b1x", checks=sb.EXTENDED_CHECKS, runner=recorded_runner).predictions)
    assert base < extended and ("f01", "deposit", 33) in extended - base  # reentrancy-benign chỉ có ở bản mở rộng


def test_failed_files_are_recorded_and_excluded():
    def runner(file_path, version, checks):
        if "f12" in file_path:
            raise RuntimeError("InvalidCompilation: giả lập Slither lỗi\nchi tiết")
        return recorded_runner(file_path, version, checks)

    result = sb.run(all_graphs(), run_id="b1", runner=runner)
    assert result.failures == [{"file_path": "tests/fixtures/sbp/f12_neutral_no_sbp.sol", "solc_version": "0.8.34",
                                "error": "RuntimeError: InvalidCompilation: giả lập Slither lỗi"}]
    assert not any("f12" in p["file_path"] for p in result.predictions)
    assert result.success_rate == 1 - 1 / 17


def test_predictions_follow_prediction_v1_fields():
    rows = sb.run(all_graphs(), run_id="b1", runner=recorded_runner).predictions
    assert rows and all(set(r) == PREDICTION_FIELDS for r in rows)
    assert all(r["method"] == "b1" and r["seed"] is None and r["threshold"] == 0.5 and r["score"] == r["pred"] for r in rows)
    assert all(validate_graph(g) == [] for g in all_graphs())


def test_cli_writes_outputs(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sb, "run_slither", recorded_runner)
    monkeypatch.setattr("importlib.metadata.version", lambda name: "0.11.6-ghi-san")
    graphs_file = tmp_path / "graphs.jsonl"
    graphs_file.write_text("".join(json.dumps(g) + "\n" for g in all_graphs()), encoding="utf-8")
    out = tmp_path / "runs" / "slither-fx"
    assert sb.main([str(graphs_file), "--out", str(out), "--run-id", "slither-fx"]) == 0
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    assert meta["slither_version"] == "0.11.6-ghi-san" and meta["success_rate"] == 1.0 and meta["files"] == 17
    rows = [json.loads(line) for line in (out / "predictions.jsonl").read_text(encoding="utf-8").splitlines()]
    assert sum(r["pred"] for r in rows) == 13 and (out / "failures.jsonl").read_text(encoding="utf-8") == ""
    assert "17/17 tệp" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# Bộ chạy thật: dựng lại đơn vị biên dịch của D-02, tiến trình con, cache (bổ sung khi chạy trên tập test)
# ---------------------------------------------------------------------------

import importlib.util  # noqa: E402

import pytest  # noqa: E402

from sbpvd.solidity.compile import Unit  # noqa: E402


def test_materialize_keeps_parent_relative_names_inside(tmp_path):
    unit = Unit(root=tmp_path, main="Main.sol", sources={"Main.sol": b"a", "../Lib.sol": b"b", "@oz/x/Y.sol": b"c"},
                pragmas={}, imports={})
    root = sb.materialize(unit, tmp_path / "w")
    assert (root / "Main.sol").read_bytes() == b"a"
    assert (root / "@oz" / "x" / "Y.sol").read_bytes() == b"c"
    assert (root.parent / "Lib.sol").read_bytes() == b"b" and (tmp_path / "w") in root.parents
    with pytest.raises(sb.SlitherFailure):
        sb.materialize(Unit(root=tmp_path, main="/abs.sol", sources={"/abs.sol": b""}, pragmas={}, imports={}),
                       tmp_path / "w2")


def test_relabel_only_counts_the_target_file():
    results = [{"check": "reentrancy-eth", "elements": [
        {"type": "node", "additional_fields": {"underlying_type": "external_calls"},
         "source_mapping": {"filename_relative": "Main.sol", "lines": [10]}},
        {"type": "node", "additional_fields": {"underlying_type": "external_calls"},
         "source_mapping": {"filename_relative": "@oz/Main.sol", "lines": [20]}}]}]
    out = sb.relabel(results, "Main.sol", "data/variants/files/abc/Main.sol")
    names = [e["source_mapping"]["filename_relative"] for e in out[0]["elements"]]
    assert names == ["data/variants/files/abc/Main.sol", "unit:@oz/Main.sol"]
    assert sb.call_lines(out, "data/variants/files/abc/Main.sol") == {10}


def test_cache_reuses_results_and_retries_transient_failures(tmp_path, monkeypatch):
    monkeypatch.setattr(sb, "slither_version", lambda: "test")
    calls = []

    def runner(file_path, version, checks):
        calls.append(file_path)
        if "f12" in file_path and calls.count(file_path) == 1:
            raise MemoryError("giả lập thiếu bộ nhớ")
        return recorded_runner(file_path, version, checks)

    first = sb.run(all_graphs(), run_id="b1", runner=runner, workers=3, cache_dir=tmp_path)
    assert first.failures == [] and calls.count("tests/fixtures/sbp/f12_neutral_no_sbp.sol") == 2
    n_calls = len(calls)
    second = sb.run(all_graphs(), run_id="b1", runner=runner, workers=1, cache_dir=tmp_path)
    assert len(calls) == n_calls  # lần hai lấy hết từ cache
    assert second.predictions == first.predictions == sb.run(all_graphs(), run_id="b1", runner=recorded_runner).predictions


def test_failure_kind():
    assert sb.failure_kind("SlitherFailure: timeout: Slither chạy quá 600 giây") == "timeout"
    assert sb.failure_kind("SlitherFailure: InvalidCompilation: lỗi") == "InvalidCompilation"


def _have_slither_and_solc(version: str) -> bool:
    if importlib.util.find_spec("slither") is None:
        return False
    return version in {str(v) for v in solcx.get_installed_solc_versions()}


@pytest.mark.skipif(not _have_slither_and_solc("0.8.34"), reason="cần Slither (nhóm eval) và solc 0.8.34")
def test_real_slither_in_subprocess_matches_recorded_lines():
    fp = "tests/fixtures/sbp/f12_neutral_no_sbp.sol"
    results = sb.run_slither(fp, "0.8.34", sb.B1_CHECKS, timeout=300)
    assert sb.call_lines(results, fp) == sb.call_lines(RECORDED["results"][f"{fp}@0.8.34"], fp) == {26}


def test_function_in_imported_file_is_mapped_with_lines_of_that_file(tmp_path):
    """Hàm nằm trong tệp được import (lỗi phát hiện ở D-07): ``span`` tính trên tệp đó, nên B1 phải so với dòng lời
    gọi của tệp đó, không so với dòng của ``file_path`` (tệp chính của đơn vị)."""
    from sbpvd.eval.graph_source import SourceResolver
    from sbpvd.solidity.compile import compile_file

    unit = tmp_path / "u"
    unit.mkdir()
    (unit / "Lib.sol").write_text(
        'pragma solidity 0.8.34;\ncontract Lib {\n    mapping(address => uint) b;\n    function pay() public {\n'
        '        (bool ok, ) = msg.sender.call{value: b[msg.sender]}("");\n        require(ok);\n'
        '        b[msg.sender] = 0;\n    }\n}\n', encoding="utf-8")
    (unit / "Main.sol").write_text(
        'pragma solidity 0.8.34;\nimport "./Lib.sol";\ncontract Main is Lib {\n    function noop() public {\n'
        '        uint x = 1;\n        x += 1;\n    }\n}\n', encoding="utf-8")
    res = compile_file(unit / "Main.sol", "0.8.34").raise_for_error()
    fns, _ = extract_all(SolidityAst(res.output, res.contents, res.version))
    fp = "u/Main.sol"
    graphs = {fs.function: to_graph(fs, build_cfg(fs), sample_id=f"u__{fs.contract}__{fs.function}__orig", file_path=fp,
                                    solc_version="0.8.34") for fs in fns}
    assert set(graphs) == {"pay", "noop"}
    resolver = SourceResolver(tmp_path)
    pay, noop = resolver(graphs["pay"]), resolver(graphs["noop"])
    assert (pay.name, pay.is_main, pay.path) == ("Lib.sol", False, unit / "Lib.sol")  # chỉ số nguồn 0 < Main.sol
    assert (noop.name, noop.is_main) == ("Main.sol", True)
    line5 = {g: [n["id"] for n in graphs[g]["nodes"] if not n["virtual"] and n["span"]["start_line"] == 5]
             for g in graphs}
    assert all(len(v) == 1 for v in line5.values())  # dòng 5 của mỗi tệp có đúng một câu lệnh

    def hits(lines_by_file, other):
        rows = sb.predict(graphs.values(), lines_by_file, run_id="b1", other_lines=other, resolver=resolver)
        return {(r["graph_id"].split("__")[2],
                 r["span"]["start_line"]) for r in rows if r["pred"]}

    assert hits({fp: {5}}, {}) == {("noop", 5)}                       # trước khi sửa: ("pay", 5) cũng bị báo
    assert hits({fp: set()}, {fp: {"Lib.sol": {5}}}) == {("pay", 5)}  # cảnh báo trong Lib.sol về đúng nút của pay
    relabelled = sb.relabel([{"check": "reentrancy-eth", "elements": [
        {"type": "node", "additional_fields": {"underlying_type": "external_calls_sending_eth"},
         "source_mapping": {"filename_relative": "Lib.sol", "lines": [5]}}]}], "Main.sol", fp)
    assert sb.other_call_lines(relabelled) == {"Lib.sol": {5}} and sb.call_lines(relabelled, fp) == set()
