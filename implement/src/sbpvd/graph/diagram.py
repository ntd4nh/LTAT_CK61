"""Sơ đồ Mermaid từ đồ thị ``graph-v1`` (cho báo cáo R-02): CFG cấp câu lệnh và cây AST con của một nút.

Sơ đồ được **sinh từ đồ thị thật**, không vẽ tay, nên luôn khớp đầu ra của G-02/G-03/G-04.

Dùng (trong ``implement/``)::

    python -m sbpvd.graph.diagram tests/fixtures/graph_v1/valid/g03_while_break_continue__loop.json --cfg
    python -m sbpvd.graph.diagram tests/fixtures/graph_v1/valid/g14_calls_and_state__settle.json --tree 4
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from sbpvd.graph.validate import ROOT
from sbpvd.solidity.srcmap import SourceText

EDGE_STYLE = {"seq": "-->", "true": "-->", "false": "-.->", "loop_back": "==>", "break": "-.->", "continue": "-.->",
              "return": "-->", "revert": "-.->"}


def _escape(text: str) -> str:
    return text.replace('"', "#quot;").replace("<", "#lt;").replace(">", "#gt;")


def _code(text: str, limit: int = 48) -> str:
    one_line = " ".join(text.split())
    return one_line if len(one_line) <= limit else one_line[: limit - 1] + "…"


def cfg_mermaid(graph: dict, source: SourceText) -> str:
    """CFG của hàm: mỗi nút ghi id, loại và đoạn mã của ``src``; mỗi cạnh ghi loại cạnh."""
    lines = ["flowchart TD"]
    for n in graph["nodes"]:
        if n["virtual"]:
            lines.append(f'    n{n["id"]}(["{n["kind"]}"])')
        else:
            label = f'{n["id"]} · {n["kind"]}<br/>{_escape(_code(source.text(n["src"])))}'
            shape = ('{{"', '"}}') if n["kind"] in ("IfStatement", "WhileStatement", "DoWhileStatement", "ForStatement",
                                                    "TryStatement") else ('["', '"]')
            lines.append(f'    n{n["id"]}{shape[0]}{label}{shape[1]}')
    for s, d, kind in graph["edges"]:
        lines.append(f'    n{s} {EDGE_STYLE[kind]}|{kind}| n{d}')
    return "\n".join(lines) + "\n"


def tree_mermaid(node: dict) -> str:
    """Cây AST con của một nút: mỗi nút cây ghi ``nodeType`` và token đã chuẩn hóa."""
    t, v, p = node["ast"]["types"], node["ast"]["values"], node["ast"]["parent"]
    lines = ["flowchart TD"]
    for i, (typ, val) in enumerate(zip(t, v)):
        label = f"{typ}<br/><b>{_escape(val)}</b>" if val else typ
        lines.append(f'    t{i}["{label}"]')
    for i, parent in enumerate(p):
        if parent >= 0:
            lines.append(f"    t{parent} --> t{i}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sinh sơ đồ Mermaid từ một đồ thị graph-v1 (tệp .json).")
    parser.add_argument("graph", help="tệp .json chứa một đồ thị graph-v1")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--cfg", action="store_true", help="sơ đồ CFG của hàm")
    group.add_argument("--tree", type=int, metavar="ID", help="cây AST con của nút có id này")
    args = parser.parse_args(argv)
    graph = json.loads(Path(args.graph).read_text(encoding="utf-8"))
    if args.cfg:
        text = cfg_mermaid(graph, SourceText((ROOT / graph["file_path"]).read_bytes()))
    else:
        text = tree_mermaid(next(n for n in graph["nodes"] if n["id"] == args.tree))
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
