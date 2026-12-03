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
