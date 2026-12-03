"""Đối chiếu CFG của nhóm (G-03) với CFG của Slither trên một mẫu hàm (việc G-03).

Chỉ để **phát hiện sai khác**, không yêu cầu trùng khớp: định nghĩa nút của hai bên khác nhau.

Cách so:

1. Mỗi nút Slither được ánh xạ về một nút câu lệnh của nhóm qua ``src``: nút ``ENTRYPOINT`` → ENTRY (0);
   nút ảo (``STARTLOOP``, ``ENDLOOP``, ``ENDIF``, ``ENDASSEMBLY``…) → không ánh xạ; nút khác → nút có vùng
   chứa ``src`` (``enclosing_statement`` của G-02), hoặc nút có câu lệnh trùng ``src``; không có thì coi như ảo
   (ví dụ mệnh đề ``catch``, nút ``RETURN`` ngầm của biến trả về có tên).
2. Cạnh Slither được nối xuyên qua nút ảo; các nút Slither cùng ánh xạ về một nút của nhóm (ví dụ phần khởi tạo,
   điều kiện và cập nhật của ``for``) được gộp. Nút không còn đường đi tiếp → cạnh tới EXIT.
3. So hai tập cạnh **không xét loại cạnh**; mỗi cạnh chỉ một bên có được xếp vào một nhóm có giải thích.
   Cạnh không giải thích được là dấu hiệu lỗi cần xem lại.

Chạy (cần nhóm thư viện ``eval``: ``pip install -e ".[eval]"``), trong ``implement/``::

    python -m sbpvd.graph.cfg_crosscheck        # ghi docs/reports/cfg-crosscheck.md
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from sbpvd.graph.cfg import build_cfg
from sbpvd.graph.statements import FunctionStatements, extract_all
from sbpvd.solidity.srcmap import Src

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / "docs" / "reports" / "cfg-crosscheck.md"
VIRTUAL_TYPES = {"STARTLOOP", "ENDLOOP", "ENDIF", "ENDASSEMBLY", "OTHER_ENTRYPOINT", "PLACEHOLDER"}

EXPLANATIONS = {
    "revert": "Slither không coi `revert(...)`/`revert Lỗi(...)` là lệnh kết thúc hàm nên nối tiếp sang câu lệnh "
              "sau; đặc tả P-03 mục 3.1 cho một cạnh `revert` tới EXIT (giống `throw`, mà Slither cũng cho kết thúc).",
    "continue": "Slither nối `continue` trong `while`/`do-while` tới câu lệnh cuối của thân vòng lặp (nên câu lệnh đó "
                "vẫn chạy sau `continue`); theo ngữ nghĩa Solidity, `continue` bỏ phần còn lại của thân và kiểm tra lại "
                "điều kiện, như đặc tả mục 3.1 (cạnh `continue` về phần đầu). Với `for`, Slither nối tới phần cập nhật, "
                "trùng với nhóm.",
    "try-skip": "Slither thêm cạnh từ `try` thẳng tới câu lệnh sau `try/catch`; đặc tả mục 3.2 chỉ cho cạnh vào "
                "khối thành công (`true`) và từng `catch` (`false`), khối rỗng mới đi thẳng tới nút kế.",
    "no-slither-node": "Nút này của nhóm không có nút Slither tương ứng (ví dụ phần đầu `for(;;)` không có phần nào): "
                       "Slither nối thẳng qua nó, nhóm giữ nút theo đặc tả mục 2.1.",
    "assembly": "Slither phân tích luồng bên trong `assembly`; nhóm coi cả khối là một nút mờ (đặc tả mục 8).",
}


@dataclass
class SNode:
    """Dạng tối thiểu của một nút CFG Slither (để test không cần cài Slither)."""

    id: int
    type: str
    start: int | None
    length: int | None
    sons: list[int] = field(default_factory=list)


def from_slither(function) -> list[SNode]:
    """Chuyển ``slither.core.declarations.Function`` sang danh sách ``SNode``."""
    out = []
    for n in function.nodes:
        sm = n.source_mapping
        out.append(SNode(n.node_id, n.type.name, sm.start if sm else None, sm.length if sm else None,
                         [s.node_id for s in n.sons]))
    return out


def map_nodes(snodes: Iterable[SNode], fs: FunctionStatements) -> dict[int, int | None]:
    """id nút Slither → id nút của nhóm (0 = ENTRY), hoặc ``None`` nếu là nút ảo / không ánh xạ được."""
    file_index = Src.parse(fs.function_src).file_index
    whole = {n.stmt["src"]: n.id for n in fs.nodes}
    out: dict[int, int | None] = {}
    for s in snodes:
        if s.type == "ENTRYPOINT":
            out[s.id] = 0
        elif s.type in VIRTUAL_TYPES or s.start is None:
            out[s.id] = None
        else:
            src = Src(s.start, s.length, file_index)
            node = fs.enclosing_statement(src)
            out[s.id] = node.id if node is not None else whole.get(str(src))
    return out


def slither_edges(snodes: list[SNode], mapping: dict[int, int | None], exit_id: int) -> set[tuple[int, int]]:
    """Cạnh Slither sau khi ánh xạ: nối xuyên nút ảo, gộp nút cùng ánh xạ, đường cụt → EXIT."""
    by_id = {s.id: s for s in snodes}
    edges: set[tuple[int, int]] = set()
    for s in snodes:
        a = mapping[s.id]
        if a is None:
            continue
        dead_end = not s.sons
        stack, seen = list(s.sons), set()
        while stack:
            sid = stack.pop()
            if sid in seen:
                continue
            seen.add(sid)
            if sid == s.id:
                edges.add((a, a))  # vòng lặp có thân rỗng
                continue
            b = mapping[sid]
            if b is None:
                stack.extend(by_id[sid].sons)
                dead_end = dead_end or not by_id[sid].sons
            elif b != a:
                edges.add((a, b))
        if dead_end:
            edges.add((a, exit_id))
    return edges


@dataclass
class Diff:
    edge: tuple[int, int]
    side: str  # "nhóm" (chỉ nhóm có) | "Slither" (chỉ Slither có)
    category: str | None


@dataclass
class FunctionCheck:
    label: str
    ours: set[tuple[int, int]]
    theirs: set[tuple[int, int]]
    diffs: list[Diff]
    unmapped: Counter

    @property
    def common(self) -> int:
        return len(self.ours & self.theirs)


def _loop_of(fs: FunctionStatements, node_id: int) -> int | None:
    """Vòng lặp gần nhất chứa nút (id phần đầu), theo src của câu lệnh vòng lặp."""
    target = Src.parse(fs.node(node_id).stmt["src"])
    loops = [n for n in fs.nodes if n.kind in ("WhileStatement", "ForStatement", "DoWhileStatement")
             and n.id != node_id and Src.parse(n.stmt["src"]).contains(target)]
    return min(loops, key=lambda n: Src.parse(n.stmt["src"]).length).id if loops else None


def classify(fs: FunctionStatements, ours: set, theirs: set, mapped: set[int]) -> list[Diff]:
    exit_id = fs.exit_id
    kind = {n.id: n.kind for n in fs.nodes}

    def is_revert(i: int) -> bool:
        if kind.get(i) == "RevertStatement":
            return True
        stmt = fs.node(i).stmt if 1 <= i < exit_id else {}
        call = stmt.get("expression") or {}
        return kind.get(i) == "ExpressionStatement" and call.get("nodeType") == "FunctionCall" \
            and call["expression"].get("name") == "revert"

    our_out = {}
    for s, d in ours:
        our_out.setdefault(s, set()).add(d)

    def category(edge, side) -> str | None:
        a, b = edge
        if is_revert(a):
            return "revert"
        if kind.get(a) == "Continue" and kind.get(_loop_of(fs, a)) in ("WhileStatement", "DoWhileStatement"):
            return "continue"
        if side == "Slither" and kind.get(a) == "TryStatement":
            return "try-skip"
        if kind.get(a) == "InlineAssembly":
            return "assembly"
        unmapped_ours = {i for i in range(1, exit_id) if i not in mapped}
        if side == "nhóm" and (a in unmapped_ours or b in unmapped_ours):
            return "no-slither-node"
        if side == "Slither" and any(h in unmapped_ours and b in our_out.get(h, ()) for h in our_out.get(a, ())):
            return "no-slither-node"  # Slither nối a → b, nhóm đi a → h → b qua nút h không có ở Slither
        return None

    diffs = [Diff(e, "nhóm", category(e, "nhóm")) for e in sorted(ours - theirs)]
    diffs += [Diff(e, "Slither", category(e, "Slither")) for e in sorted(theirs - ours)]
    return diffs


def check_function(label: str, fs: FunctionStatements, snodes: list[SNode]) -> FunctionCheck:
    mapping = map_nodes(snodes, fs)
    theirs = slither_edges(snodes, mapping, fs.exit_id)
    ours = {(s, d) for s, d, _ in build_cfg(fs).edges}
    body = Src.parse(fs.definition["body"]["src"])
    unmapped = Counter(
        (s.type, "trong thân hàm" if s.start is not None and body.contains(Src(s.start, s.length, body.file_index))
         else "ngoài thân hàm") for s in snodes if mapping[s.id] is None and s.type not in VIRTUAL_TYPES)
    mapped = {v for v in mapping.values() if v is not None}
    return FunctionCheck(label, ours, theirs, classify(fs, ours, theirs, mapped), unmapped)


# ---------------------------------------------------------------------------
# Chạy trên mẫu và ghi báo cáo
# ---------------------------------------------------------------------------

def sample() -> list[tuple[Path, str]]:
    """Mẫu đối chiếu: mọi fixture đồ thị P-03 (mọi phiên bản đã ghi), fixture CFG s08, fixture SBP P-02."""
    tests = ROOT / "tests" / "fixtures"
    out = []
    for exp in sorted((tests / "graph").glob("g*.expected.json")):
        data = json.loads(exp.read_text(encoding="utf-8"))
        out += [(tests / "graph" / data["file"], v) for v in data["solc"]]
    out.append((tests / "solidity" / "s08_cfg_cases.sol", "0.8.34"))
    sbp = json.loads((tests / "sbp" / "expected_labels.json").read_text(encoding="utf-8"))
    out += [(tests / "sbp" / fx["file"], fx["compile_versions"][-1]) for fx in sbp["fixtures"]]
    return out


def run(files: list[tuple[Path, str]]) -> list[FunctionCheck]:
    import solcx
    from slither import Slither

    from sbpvd.solidity.ast_loader import SolidityAst

    logging.disable(logging.CRITICAL)
    checks = []
    for path, version in files:
        data = path.read_bytes()
        out = solcx.compile_standard(
            {"language": "Solidity", "sources": {path.name: {"content": data.decode("utf-8")}},
             "settings": {"outputSelection": {"*": {"": ["ast"]}}}}, solc_version=version)
        graphs, _ = extract_all(SolidityAst(out, {path.name: data}, version))
        sl = Slither(str(path), solc=str(solcx.install.get_executable(version)))
        by_src = {}
        for c in sl.contracts:
            for f in c.functions_declared:
                sm = f.source_mapping
                by_src[(c.name, sm.start)] = f
        for fs in graphs:
            f = by_src.get((fs.contract, Src.parse(fs.function_src).start))
            if f is None:
                raise RuntimeError(f"không thấy hàm {fs.contract}.{fs.function} trong Slither ({path.name})")
            checks.append(check_function(f"{path.stem}@{version} {fs.contract}.{fs.function}", fs, from_slither(f)))
    return checks


def render(checks: list[FunctionCheck], slither_version: str) -> str:
    diffs = [(c, d) for c in checks for d in c.diffs]
    by_cat = Counter(d.category or "CHƯA GIẢI THÍCH" for _, d in diffs)
    lines = [
        "# Đối chiếu CFG của nhóm với CFG của Slither (G-03)",
        "",
        "Sinh tự động bằng `python -m sbpvd.graph.cfg_crosscheck` (cần `pip install -e \".[eval]\"`). "
        f"Slither {slither_version}. Cách so ghi ở đầu tệp `src/sbpvd/graph/cfg_crosscheck.py`: ánh xạ nút Slither "
        "về nút câu lệnh của nhóm qua `src`, nối xuyên nút ảo của Slither, so cạnh **không xét loại cạnh**.",
        "",
        "Mục đích là phát hiện sai khác, không yêu cầu trùng khớp (kế hoạch, việc G-03).",
        "",
        "## 1. Tổng hợp",
        "",
        "| Chỉ số | Giá trị |",
        "| --- | ---: |",
        f"| Hàm trong mẫu | {len(checks)} |",
        f"| Cạnh của nhóm (không xét loại) | {sum(len(c.ours) for c in checks)} |",
        f"| Cạnh của Slither sau ánh xạ | {sum(len(c.theirs) for c in checks)} |",
        f"| Cạnh trùng | {sum(c.common for c in checks)} |",
        f"| Hàm trùng hoàn toàn | {sum(not c.diffs for c in checks)} |",
        f"| Cạnh khác nhau | {len(diffs)} |",
        f"| Cạnh khác nhau chưa giải thích | {by_cat.get('CHƯA GIẢI THÍCH', 0)} |",
        "",
        "## 2. Khác biệt theo nhóm nguyên nhân",
        "",
        "| Nhóm | Số cạnh | Giải thích |",
        "| --- | ---: | --- |",
    ]
    for cat, count in sorted(by_cat.items(), key=lambda kv: -kv[1]):
        lines.append(f"| `{cat}` | {count} | {EXPLANATIONS.get(cat, 'Cần xem lại: có thể là lỗi của G-03.')} |")
    if not by_cat:
        lines.append("| — | 0 | Không có khác biệt |")
    unmapped = Counter()
    for c in checks:
        unmapped.update(c.unmapped)
    lines += ["", "**Nút Slither không ánh xạ được** (coi như nút ảo, nối xuyên qua): " +
              (", ".join(f"`{t}` {where} × {n}" for (t, where), n in sorted(unmapped.items())) or "không có") + ". "
              "Nút ngoài thân hàm là lời gọi modifier hay hàm dựng của lớp cha ở đầu hàm (đặc tả mục 1 không đưa modifier "
              "vào đồ thị) và nút `RETURN` ngầm của biến trả về có tên; nút `CATCH` là cả mệnh đề `catch`/`returns`, "
              "không thuộc riêng nút nào của nhóm (thân của nó là các nút riêng).",
              "", "## 3. Chi tiết từng hàm có khác biệt", "",
              "Cạnh ghi theo id nút của nhóm (0 = ENTRY; id lớn nhất = EXIT). \"Chỉ nhóm\" là cạnh nhóm có mà Slither "
              "không có, và ngược lại.", "",
              "| Hàm | Chỉ nhóm | Chỉ Slither | Nhóm nguyên nhân |", "| --- | --- | --- | --- |"]
    for c in checks:
        if not c.diffs:
            continue
        mine = ", ".join(f"{a}→{b}" for (a, b) in (d.edge for d in c.diffs if d.side == "nhóm")) or "—"
        theirs = ", ".join(f"{a}→{b}" for (a, b) in (d.edge for d in c.diffs if d.side == "Slither")) or "—"
        cats = ", ".join(sorted({d.category or "CHƯA GIẢI THÍCH" for d in c.diffs}))
        lines.append(f"| {c.label} | {mine} | {theirs} | {cats} |")
    lines += ["", "## 4. Hàm trùng hoàn toàn", "", ", ".join(c.label for c in checks if not c.diffs) or "Không có.", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Đối chiếu CFG của G-03 với CFG của Slither, ghi báo cáo.")
    parser.add_argument("--out", default=str(REPORT), help="tệp báo cáo (mặc định docs/reports/cfg-crosscheck.md)")
    args = parser.parse_args(argv)
    try:
        import importlib.metadata as md
        version = md.version("slither-analyzer")
    except Exception:  # pragma: no cover
        print("Chưa cài Slither. Chạy: pip install -e \".[eval]\"", file=sys.stderr)
        return 2
    checks = run(sample())
    Path(args.out).write_text(render(checks, version), encoding="utf-8", newline="\n")
    unexplained = sum(1 for c in checks for d in c.diffs if d.category is None)
    print(f"{len(checks)} hàm; {sum(len(c.diffs) for c in checks)} cạnh khác nhau; {unexplained} chưa giải thích → {args.out}")
    return 1 if unexplained else 0


if __name__ == "__main__":
    sys.exit(main())
