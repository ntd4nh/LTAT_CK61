"""Loại câu lệnh và khối lặp suy ra từ ``graph-v1`` (đầu vào của attention theo loại câu lệnh và nút ảo ``v_fun``,
``v_loop`` của SS-GNN theo bài báo, E-04). Đáp án viết tay theo mã nguồn của fixture P-03/G-02."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sbpvd.features import stmt_types as ST
from sbpvd.graph import mock

FIX = Path(__file__).parent / "fixtures"


def _fixture_function(name: str, function: str) -> dict:
    data = json.loads((FIX / "graph" / f"{name}.expected.json").read_text(encoding="utf-8"))
    return next(f for f in data["functions"] if f["function"] == function)


def _graph_v1(name: str) -> dict:
    return json.loads((FIX / "graph_v1" / "valid" / f"{name}.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Loại câu lệnh [TL tr. 6]
# ---------------------------------------------------------------------------

def test_statement_types_on_calls_and_state_fixture():
    got = {n["id"]: ST.statement_type(n) for n in _graph_v1("g14_calls_and_state__settle")["nodes"]}
    assert got[0] == "ENTRY" and got[15] == "EXIT"
    assert got[3] == "State Assignment"          # ghi biến trạng thái
    assert got[14] == "Memory Assignment"        # gán biến cục bộ
    assert got[8] == got[9] == got[10] == "External FunctionCall"  # delegatecall, transfer, send
    assert got[5] == "Internal FunctionCall"     # gọi hàm nội bộ, không tương tác hợp đồng ngoài
    assert got[11] == "UnaryOperation"
    # câu lệnh khai báo có lời gọi ra ngoài vẫn là VariableDeclarationStatement, đúng câu chữ bài báo
    assert got[4] == "VariableDeclarationStatement"
    assert got[6] == "IfStatement"


def test_statement_types_on_legacy_fixture():
    got = [ST.statement_type(n) for n in _graph_v1("g08_v04_legacy__pay")["nodes"]]
    assert got == ["ENTRY", "IfStatement", "Throw", "External FunctionCall", "State Assignment", "EmitStatement",
                   "State Assignment", "External FunctionCall", "EXIT"]


def test_statement_type_table_is_fixed_and_covers_every_kind():
    assert ST.STMT_TYPES[0] == "<UNK>" and len(set(ST.STMT_TYPES)) == len(ST.STMT_TYPES)
    for kind in ("VariableDeclarationStatement", "Return", "EmitStatement", "RevertStatement", "Throw", "Break",
                 "Continue", "InlineAssembly", "IfStatement", "WhileStatement", "DoWhileStatement", "ForStatement",
                 "TryStatement", "ENTRY", "EXIT"):
        assert ST.statement_type({"kind": kind, "ast": {"types": [kind]}}) == kind
    odd = {"kind": "ExpressionStatement", "ast": {"types": ["ExpressionStatement", "SomethingNew"]}}
    assert ST.statement_type(odd) == "<UNK>"
    assert ST.statement_type({"kind": "ExpressionStatement", "ast": {"types": ["ExpressionStatement"]}}) == \
        "ExpressionStatement"


def test_mock_graphs_have_no_unknown_statement_type():
    for g in mock.generate(60, seed=3):
        assert ST.STMT_TYPE_ID["<UNK>"] not in ST.statement_type_ids(g["nodes"]), g["graph_id"]


# ---------------------------------------------------------------------------
# Khối lặp cho v_loop [TL tr. 7] — đáp án theo mã nguồn của fixture
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name, function, want", [
    # while có continue/break: thân 3..8, gồm cả continue (5) và break (7)
    ("g03_while_break_continue", "loop", [[2, 3, 4, 5, 6, 7, 8]]),
    # do-while: đầu vòng lặp là câu lệnh đầu của thân (2), điều kiện (6) đứng sau thân
    ("g04_do_while", "run", [[2, 3, 4, 5, 6]]),
    # for thường; for trong if có break; for (;;) thân luôn break nên không có cạnh ngược
    ("g05_for_loops", "sum", [[1, 2], [4, 5, 6, 7], [8, 9, 10]]),
    # vòng lồng nhau: vòng ngoài chứa vòng trong; return (6) và break (10, 13) trong thân vẫn thuộc khối lặp
    ("g13_nested_loops", "scan", [list(range(1, 14)), list(range(3, 12))]),
    # thân rỗng: cạnh true quay về chính đầu vòng lặp
    ("g16_empty_blocks", "choose", [[6]]),
])
def test_loop_blocks_follow_source_structure(name, function, want):
    f = _fixture_function(name, function)
    assert ST.loop_blocks(f["nodes"], f["edges"]) == want


def test_no_loop_no_block():
    f = _fixture_function("g16_empty_blocks", "choose")
    nodes = [dict(n, kind="ExpressionStatement") if n["kind"] == "WhileStatement" else n for n in f["nodes"]]
    edges = [e for e in f["edges"] if e[:2] != [6, 6]]
    assert ST.loop_blocks(nodes, edges) == []


def test_virtual_layout_links_every_node_to_v_fun_and_loop_nodes_to_v_loop():
    f = _fixture_function("g13_nested_loops", "scan")
    graph = {"nodes": [dict(n, ast={"types": [n["kind"]]}, call_kind=None, writes_state=False) for n in f["nodes"]],
             "edges": f["edges"]}
    types, vtypes, src, dst = ST.virtual_layout(graph)
    n = len(graph["nodes"])
    assert len(types) == n and vtypes == [ST.V_FUN, ST.V_LOOP, ST.V_LOOP]
    assert sorted(s for s, d in zip(src, dst) if d == 0) == list(range(n))  # mọi nút CFG → v_fun, kể cả ENTRY/EXIT
    assert sorted(s for s, d in zip(src, dst) if d == 1) == list(range(1, 14))
    assert sorted(s for s, d in zip(src, dst) if d == 2) == list(range(3, 12))
