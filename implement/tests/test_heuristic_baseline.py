"""Test baseline B0 bằng luật (việc E-02). Định nghĩa: P-04 mục 3.2.

1. Đúng đáp án viết tay trên fixture ``tests/fixtures/baseline/b0_cases.sol`` (biên dịch thật, đồ thị dựng bằng
   G-02/G-03, ``call_kind`` bằng bộ nhận diện lời gọi của D-05, như G-04 làm).
2. Đầu ra qua validator ``prediction-v1`` và chạy được qua E-01 (``evaluate``).
3. Ca biên của B0b: đường đi phải có ít nhất một cạnh; đi theo chiều gốc của cạnh; vòng lặp.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sbpvd.data.label import statement_calls
from sbpvd.eval import heuristic_baseline as B0
from sbpvd.eval import metrics as E
from sbpvd.eval.validate import validate_prediction_records
from sbpvd.graph import mock
from sbpvd.graph.cfg import build_cfg, to_graph
from sbpvd.graph.export import compile_with_solcx
from sbpvd.graph.statements import extract_function
from sbpvd.solidity.ast_loader import SolidityAst

FIX = Path(__file__).parent / "fixtures" / "baseline"
EXPECTED = json.loads((FIX / "b0_cases.expected.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def fixture_graphs():
    path = "tests/fixtures/baseline/b0_cases.sol"
    out, contents = compile_with_solcx(path, "0.8.34")
    ast = SolidityAst(out, contents, "0.8.34")
    contract = next(c for c in ast.find_all("ContractDefinition") if c["name"] == "B0Cases")
    graphs = {}
    for fn in ast.find_all("FunctionDefinition"):
        if fn.get("body") is None or fn["name"] not in EXPECTED:
            continue
        fs = extract_function(ast, contract, fn)
        by_src = {n.src: n.id for n in fs.nodes}
        kinds = {by_src[c["stmt_src"]]: c["call_kind"] for c in statement_calls(ast, fs, fn)}
        sid = f"fx-b0__B0Cases__{fn['name']}__orig"
        graphs[fn["name"]] = to_graph(fs, build_cfg(fs), sample_id=sid, file_path=path, solc_version="0.8.34",
                                      call_kinds=kinds)
    assert set(graphs) == set(EXPECTED) - {"_doc"}
    return graphs


@pytest.mark.parametrize("function", sorted(set(EXPECTED) - {"_doc"}))
def test_matches_hand_written_expectation(fixture_graphs, function):
    g = fixture_graphs[function]
    got = {}
    a, b = B0.node_scores(g, "b0a"), B0.node_scores(g, "b0b")
    for n in g["nodes"]:
        if not n["virtual"]:
            got[str(n["span"]["start_line"])] = [a[n["id"]], b[n["id"]]]
    assert got == EXPECTED[function]


def test_b0b_is_subset_of_b0a_on_mock(tmp_path):
    graphs = mock.generate(120, seed=4)
    for g in graphs:
        a, b = B0.node_scores(g, "b0a"), B0.node_scores(g, "b0b")
        assert all(b[k] <= a[k] for k in a)
        assert all(a[n["id"]] == int(n["call_kind"] is not None) for n in g["nodes"] if not n["virtual"])


def test_output_passes_validator_and_e01(fixture_graphs, tmp_path):
    graphs = list(fixture_graphs.values())
    for method in B0.REENTRANCY_METHODS:  # b0io cần graph-v2, xem test riêng ở dưới
        rows = list(B0.predict(graphs, method, f"b0-{method}-fx"))
        assert validate_prediction_records(enumerate(rows, start=1), graphs) == []
        metrics, _ = E.evaluate(rows, graphs, split="val")
        assert metrics["method"] == method and metrics["statement"]["pr_auc"] is None
        assert metrics["statement_candidates"]["support_pos"] + metrics["statement_candidates"]["support_neg"] == 6  # 6 câu lệnh gọi ra ngoài


def _graph(edges, writes, calls):
    """Đồ thị nhỏ: nút 0 ENTRY, nút cuối EXIT, nút 1..k câu lệnh."""
    k = max(max(e[0], e[1]) for e in edges)
    nodes = []
    for i in range(k + 1):
        virtual = i in (0, k)
        nodes.append({"id": i, "virtual": virtual, "writes_state": i in writes, "call_kind": "send" if i in calls else None,
                      "span": {"start_line": i + 1, "start_col": 1, "end_line": i + 1, "end_col": 2}})
    return {"graph_id": "t", "file_path": "t.sol", "contract": "T", "nodes": nodes, "edges": edges}


def test_b0b_needs_at_least_one_edge_and_follows_edge_direction():
    # 1 (gọi, ghi) → 2 (gọi) → 3 (ghi) → EXIT
    g = _graph([[0, 1, "seq"], [1, 2, "seq"], [2, 3, "seq"], [3, 4, "seq"]], writes={1, 3}, calls={1, 2})
    assert B0.node_scores(g, "b0b") == {1: 1, 2: 1, 3: 0}
    # Chỉ ghi ở trước lời gọi: không có đường đi xuôi chiều → 0.
    g = _graph([[0, 1, "seq"], [1, 2, "seq"], [2, 3, "seq"]], writes={1}, calls={2})
    assert B0.node_scores(g, "b0b") == {1: 0, 2: 0}
    # Câu lệnh vừa gọi vừa ghi, nằm trên vòng: có đường đi ≥ 1 cạnh về chính nó → 1.
    g = _graph([[0, 1, "seq"], [1, 2, "true"], [1, 3, "false"], [2, 1, "loop_back"]], writes={2}, calls={2})
    assert B0.node_scores(g, "b0b") == {1: 0, 2: 1}


def test_cli_writes_predictions_and_val_metrics(tmp_path, capsys):
    graphs = mock.generate(30, seed=2)
    path = mock.write_jsonl(graphs, tmp_path / "val.jsonl")
    assert B0.main([str(path), "--out", str(tmp_path / "out"), "--eval-split", "val"]) == 0
    for method in B0.REENTRANCY_METHODS:  # mặc định của CLI: hai luật reentrancy
        m = json.loads((tmp_path / "out" / method / "metrics.json").read_text(encoding="utf-8"))
        assert m["split"] == "val" and m["method"] == method
    assert "b0b:" in capsys.readouterr().out


def test_b0io_flags_every_arithmetic_statement_and_needs_graph_v2():
    g = _graph([[0, 1, "seq"], [1, 2, "seq"], [2, 3, "seq"]], writes=set(), calls={2})
    with pytest.raises(ValueError, match="graph-v2"):
        B0.node_scores(g, "b0io")
    g = {**g, "schema_version": "graph-v2", "vulnerability": "integer-overflow",
         "nodes": [{**n, "arith_ops": ["+"] if n["id"] == 1 else []} for n in g["nodes"]]}
    assert B0.node_scores(g, "b0io") == {1: 1, 2: 0}  # lời gọi ra ngoài không liên quan tới B0-io


def test_cli_refuses_test_split(tmp_path):
    path = mock.write_jsonl(mock.generate(5, seed=2), tmp_path / "test.jsonl")
    with pytest.raises(SystemExit):
        B0.main([str(path), "--out", str(tmp_path / "o"), "--eval-split", "test"])
