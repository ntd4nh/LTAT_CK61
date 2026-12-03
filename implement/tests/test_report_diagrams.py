"""Sơ đồ trong báo cáo R-02 khớp đầu ra của bộ dựng đồ thị (tiêu chí R-02: "Sơ đồ khớp đầu ra G-04 của fixture").

Nguồn của sơ đồ là các đồ thị trong tests/fixtures/graph_v1/valid/, mà test_graph_cfg.py đã xác nhận trùng đúng từng
trường với đầu ra G-02 + G-03 (to_graph). Test này kiểm tra:
1. sinh lại sơ đồ từ các đồ thị đó cho đúng các tệp report/diagrams/*.mmd;
2. khối mermaid trong report/03-bieu-dien-ma-demo.md trùng các tệp sơ đồ.

Chạy trong implement/: python -m pytest tests/test_report_diagrams.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from sbpvd.graph.diagram import cfg_mermaid, tree_mermaid
from sbpvd.graph.validate import ROOT
from sbpvd.solidity.srcmap import SourceText

GRAPHS = ROOT / "tests" / "fixtures" / "graph_v1" / "valid"
DIAGRAMS = ROOT / "report" / "diagrams"
REPORT = ROOT / "report" / "03-bieu-dien-ma-demo.md"
SPECS = {  # tệp sơ đồ → (đồ thị nguồn, "cfg" hoặc id nút)
    "g03-loop-cfg.mmd": ("g03_while_break_continue__loop.json", "cfg"),
    "g14-node4-ast.mmd": ("g14_calls_and_state__settle.json", 4),
    "g08-node3-ast-v04.mmd": ("g08_v04_legacy__pay.json", 3),
}


def regenerate(graph_file: str, what) -> str:
    g = json.loads((GRAPHS / graph_file).read_text(encoding="utf-8"))
    if what == "cfg":
        return cfg_mermaid(g, SourceText((ROOT / g["file_path"]).read_bytes()))
    return tree_mermaid(next(n for n in g["nodes"] if n["id"] == what))


def norm(text: str) -> str:
    return text.replace("\r\n", "\n").strip()


def test_diagram_files_match_graph_output():
    for name, (graph_file, what) in SPECS.items():
        assert norm((DIAGRAMS / name).read_text(encoding="utf-8")) == norm(regenerate(graph_file, what)), name


def test_report_embeds_current_diagrams():
    blocks = [norm(b) for b in re.findall(r"```mermaid\n(.*?)```", REPORT.read_text(encoding="utf-8").replace("\r\n", "\n"), re.S)]
    files = {norm((DIAGRAMS / name).read_text(encoding="utf-8")) for name in SPECS}
    assert len(blocks) == len(SPECS) and set(blocks) == files
