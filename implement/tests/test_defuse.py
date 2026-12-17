"""Test cạnh def-use và ``graph-v2`` (X-05, ``docs/specs/def-use-spec.md``).

1. Năm hàm của mục 7 × các bản solc ghi trong ``fixtures/defuse/expected.json``: cạnh def-use và ``arith_ops`` khớp
   đáp án viết tay.
2. ``graph_v2`` qua validator ``graph-v2``; bỏ phần mới thì ra đúng bản ghi ``graph-v1``; validator bắt cạnh dữ liệu
   sai (tự nối, trùng, sai thứ tự, không có đường CFG, nút ảo) và nhãn L2 đặt sai.
3. Mọi hàm của mọi fixture đồ thị P-03: cạnh def-use thỏa bất biến 1–3 của mục 6.

Chạy trong implement/: python -m pytest tests/test_defuse.py
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

import test_ast_srcmap as g01
import test_graph_fixtures as p03
from sbpvd.graph.cfg import build_cfg, to_graph
from sbpvd.graph.defuse import arith_ops, def_use_edges, graph_v2, to_v1
from sbpvd.graph.statements import extract_all
from sbpvd.graph.validate import validate_graph

FIX = Path(__file__).parent / "fixtures"
EXPECTED = json.loads((FIX / "defuse" / "expected.json").read_text(encoding="utf-8"))
CASES = [(c, v) for c in EXPECTED["cases"] for v in c["solc"]]


def _function(case, version):
    ast = g01.load(FIX / case.get("dir", "defuse"), [case["file"]], version)
    graphs, _ = extract_all(ast)
    return next(f for f in graphs if (f.contract, f.function) == (case["contract"], case["function"]))


@pytest.mark.parametrize("case,version", CASES, ids=[f"{c['file']}@{v}" for c, v in CASES])
def test_hand_examples(case, version):
    fs = _function(case, version)
    cfg = build_cfg(fs)
    assert def_use_edges(fs, cfg) == case["edges"]
    assert {str(k): v for k, v in arith_ops(fs).items() if v} == case["arith"]


def _record(case, version, vulnerability="reentrancy"):
    fs = _function(case, version)
    cfg = build_cfg(fs)
    v1 = to_graph(fs, cfg, sample_id=f"u__{fs.contract}__{fs.function}__orig", file_path="x.sol", solc_version=version)
    return v1, graph_v2(v1, fs, cfg, vulnerability)


def test_graph_v2_record_validates_and_round_trips():
    v1, v2 = _record(EXPECTED["cases"][4], "0.8.34")
    assert validate_graph(v1) == [] and validate_graph(v2) == []
    assert v2["schema_version"] == "graph-v2" and v2["vulnerability"] == "reentrancy"
    assert to_v1(v2) == v1 and json.dumps(to_v1(v2), sort_keys=True) == json.dumps(v1, sort_keys=True)
    assert all(n["arith_ops"] == [] for n in v2["nodes"] if n["virtual"])
    assert validate_graph({**v2, "data_edges": []}) == []  # rỗng vẫn hợp lệ
    assert "vulnerability" in {i.path for i in validate_graph({k: v for k, v in v2.items() if k != "vulnerability"})}


@pytest.mark.parametrize("edges,path", [
    ([[3, 3]], "data_edges[0]"),                   # tự nối
    ([[3, 4], [3, 4]], "data_edges[1]"),           # trùng
    ([[4, 5], [3, 4]], "data_edges[1]"),           # sai thứ tự
    ([[8, 3]], "data_edges[0]"),                   # không có đường CFG 8 → 3 (return rồi thoát)
    ([[0, 3]], "data_edges[0][0]"),                # ENTRY là nút ảo
])
def test_validator_rejects_bad_data_edges(edges, path):
    _, v2 = _record(EXPECTED["cases"][4], "0.8.34")
    issues = validate_graph({**v2, "data_edges": edges})
    assert path in {i.path for i in issues}, issues


def test_label_rule_follows_vulnerability():
    _, v2 = _record(EXPECTED["cases"][4], "0.8.34", "integer-overflow")
    bad = copy.deepcopy(v2)
    bad["nodes"][4]["label"] = 1  # bal[a] = x: không có phép số học thô
    assert "nodes[4].label" in {i.path for i in validate_graph(bad)}
    ok = copy.deepcopy(v2)
    ok["nodes"][5]["label"] = 1   # bal[a] += y
    assert validate_graph(ok) == []
    assert validate_graph({**ok, "sample_id": ok["sample_id"].replace("__orig", "__strip-R2")}) == []
    unsorted = copy.deepcopy(v2)
    unsorted["nodes"][5]["arith_ops"] = ["-", "+"]
    assert "nodes[5].arith_ops" in {i.path for i in validate_graph(unsorted)}


@pytest.mark.parametrize("name,version", list(g01.p03_cases()))
def test_invariants_on_every_p03_function(name, version):
    ast = g01.load(p03.FIXTURE_DIR, [f"{name}.sol"], version)
    for fs in extract_all(ast)[0]:
        cfg = build_cfg(fs)
        v1 = to_graph(fs, cfg, sample_id=f"u__{fs.contract}__{fs.function}__orig", file_path="x.sol",
                      solc_version=version)
        v2 = graph_v2(v1, fs, cfg)
        assert validate_graph(v2) == [], (fs.function, validate_graph(v2))
