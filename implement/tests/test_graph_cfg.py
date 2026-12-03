"""Test CFG cấp câu lệnh (việc G-03).

1. Mọi fixture P-03 × mọi phiên bản biên dịch được: cạnh và mã chết khớp expected.json; đạt mọi bất biến mục 3.2.
2. Fixture s08 (các ca khó ngoài P-03) × 3 phiên bản: khớp đáp án cạnh viết tay; ``for(;;)`` không thoát được bị
   phát hiện (EXIT không đến được).
3. Đồ thị đầy đủ (G-02 + G-03) khớp 4 đồ thị viết tay của S-02; mọi hàm của fixture P-02 cho đồ thị graph-v1 hợp lệ.
4. Logic đối chiếu với Slither (cfg_crosscheck) trên dữ liệu nút Slither ghi sẵn — không cần cài Slither.

Chạy trong implement/: python -m pytest tests/test_graph_cfg.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import test_ast_srcmap as g01
import test_graph_fixtures as p03
from sbpvd.graph import cfg_crosscheck as cc
from sbpvd.graph.cfg import build_cfg, check_invariants, to_graph
from sbpvd.graph.statements import extract_all
from sbpvd.graph.validate import validate_graph

S08 = json.loads((g01.SOL_DIR / "s08_cfg_cases.expected.json").read_text(encoding="utf-8"))


def graphs_of(directory: Path, name: str, version: str):
    ast = g01.load(directory, [name], version)
    return ast, extract_all(ast)[0]


def by_key(graphs, contract, function):
    return next(f for f in graphs if (f.contract, f.function) == (contract, function))


# ---------------------------------------------------------------------------
# 1. Fixture P-03
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name,version", list(g01.p03_cases()))
def test_p03_edges_and_dead_code(name, version):
    _, graphs = graphs_of(p03.FIXTURE_DIR, f"{name}.sol", version)
    for ef in p03.load_expected(name)["functions"]:
        fs = by_key(graphs, ef["contract"], ef["function"])
        cfg = build_cfg(fs)
        assert set(cfg.edges) == {tuple(e) for e in ef["edges"]}, ef["function"]
        assert len(cfg.edges) == len(ef["edges"])
        assert sorted(cfg.unreachable) == ef["unreachable"], ef["function"]
        assert cfg.exit_reachable
        assert check_invariants(fs, cfg) == [], ef["function"]


# ---------------------------------------------------------------------------
# 2. Fixture s08
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("version", S08["solc"])
def test_s08_hard_cases(version):
    ast, graphs = graphs_of(g01.SOL_DIR, S08["file"], version)
    for ef in S08["functions"]:
        fs = by_key(graphs, ef["contract"], ef["function"])
        assert [(n.kind, ast.text(n.src)) for n in fs.nodes] == [(n["kind"], n["text"]) for n in ef["nodes"]]
        cfg = build_cfg(fs)
        assert set(cfg.edges) == {tuple(e) for e in ef["edges"]}, ef["function"]
        assert sorted(cfg.unreachable) == ef["unreachable"], ef["function"]
        assert cfg.exit_reachable is ef["exit_reachable"], ef["function"]
        problems = check_invariants(fs, cfg)
        if ef["exit_reachable"]:
            assert problems == [], ef["function"]
        else:  # for(;;) không break: G-04 phải bỏ hàm này (validator từ chối)
            assert problems == ["edges: EXIT không đến được từ ENTRY"]


# ---------------------------------------------------------------------------
# 3. Đồ thị đầy đủ
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", sorted(g01.GRAPH_V1_DIR.glob("*.json")), ids=lambda p: p.stem)
def test_full_graph_matches_handwritten(path):
    want = json.loads(path.read_text(encoding="utf-8"))
    _, graphs = graphs_of(p03.FIXTURE_DIR, Path(want["file_path"]).name, want["solc_version"])
    fs = by_key(graphs, want["contract"], want["function"])
    call_kinds = {n["id"]: n["call_kind"] for n in want["nodes"] if n["call_kind"]}
    got = to_graph(fs, sample_id=want["sample_id"], file_path=want["file_path"], solc_version=want["solc_version"],
                   call_kinds=call_kinds)
    assert {tuple(e) for e in got.pop("edges")} == {tuple(e) for e in want.pop("edges")}
    assert got == want
    assert validate_graph({**got, "edges": [list(e) for e in build_cfg(fs).edges]}) == []


@pytest.mark.parametrize("fx,version", list(g01.sbp_cases()))
def test_every_p02_function_gives_valid_graph(fx, version):
    """Hàm thật kiểu dữ liệu D-05/G-04 sẽ gặp: mọi hàm có thân cho đồ thị graph-v1 hợp lệ."""
    _, graphs = graphs_of(g01.SBP_DIR, fx["file"], version)
    assert graphs
    for fs in graphs:
        cfg = build_cfg(fs)
        record = to_graph(fs, cfg, sample_id=f"p02-x__{fs.contract}__{fs.function}__orig",
                          file_path=f"tests/fixtures/sbp/{fx['file']}", solc_version=version)
        assert cfg.exit_reachable and validate_graph(record) == [], (fs.contract, fs.function)


# ---------------------------------------------------------------------------
# 4. Đối chiếu với Slither (không cần cài Slither)
# ---------------------------------------------------------------------------

# Nút CFG mà Slither 0.11.6 dựng cho G03.loop (g03_while_break_continue.sol, solc 0.8.34): id, loại, start, length, sons.
G03_SLITHER = [
    (0, "ENTRYPOINT", 192, 228, [1]), (1, "VARIABLE", 202, 13, [2]), (2, "STARTLOOP", 225, 162, [3]),
    (3, "IFLOOP", 232, 5, [4, 12]), (4, "EXPRESSION", 253, 3, [5]), (5, "IF", 274, 6, [6, 7]),
    (6, "CONTINUE", 300, 8, [11]), (7, "ENDIF", 270, 53, [8]), (8, "IF", 340, 5, [9, 10]),
    (9, "BREAK", 347, 5, [12]), (10, "ENDIF", 336, 16, [11]), (11, "EXPRESSION", 366, 10, [3]),
    (12, "ENDLOOP", 225, 162, [13]), (13, "EXPRESSION", 396, 17, []),
]


def test_crosscheck_maps_slither_nodes_and_explains_continue():
    _, graphs = graphs_of(p03.FIXTURE_DIR, "g03_while_break_continue.sol", "0.8.34")
    fs = graphs[0]
    snodes = [cc.SNode(*row) for row in G03_SLITHER]
    mapping = cc.map_nodes(snodes, fs)
    assert mapping == {0: 0, 1: 1, 2: None, 3: 2, 4: 3, 5: 4, 6: 5, 7: None, 8: 6, 9: 7, 10: None, 11: 8,
                       12: None, 13: 9}
    check = cc.check_function("g03", fs, snodes)
    assert check.common == len(check.ours) - 1
    assert [(d.edge, d.side, d.category) for d in check.diffs] == [((5, 2), "nhóm", "continue"),
                                                                    ((5, 8), "Slither", "continue")]


def test_crosscheck_edge_rules():
    """Nút ảo được nối xuyên qua, nút cùng ánh xạ được gộp, vòng rỗng giữ cạnh tự lặp, đường cụt → EXIT."""
    snodes = [cc.SNode(0, "ENTRYPOINT", 0, 1, [1]), cc.SNode(1, "VARIABLE", 0, 1, [2]),
              cc.SNode(2, "STARTLOOP", 0, 1, [3]), cc.SNode(3, "IFLOOP", 0, 1, [3, 4]),
              cc.SNode(4, "ENDLOOP", 0, 1, [5]), cc.SNode(5, "EXPRESSION", 0, 1, [6]),
              cc.SNode(6, "ENDIF", 0, 1, [])]
    mapping = {0: 0, 1: 1, 2: None, 3: 1, 4: None, 5: 2, 6: None}
    assert cc.slither_edges(snodes, mapping, exit_id=3) == {(0, 1), (1, 1), (1, 2), (2, 3)}


def test_crosscheck_report_has_no_unexplained_difference():
    """Báo cáo đã ghi (docs/reports/cfg-crosscheck.md) giải thích mọi khác biệt trên mẫu."""
    text = cc.REPORT.read_text(encoding="utf-8")
    assert "| Cạnh khác nhau chưa giải thích | 0 |" in text
    section = text.split("## 2.")[1].split("## 3.")[0]
    assert "CHƯA GIẢI THÍCH" not in section
    categories = {line.split("`")[1] for line in section.splitlines() if line.startswith("| `")}
    assert categories and categories <= set(cc.EXPLANATIONS)
