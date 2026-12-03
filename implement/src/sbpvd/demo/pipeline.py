"""Chuỗi xử lý của demo (việc I-03): tệp .sol → biên dịch → đồ thị (G-02, G-03) → điểm (M-04) → câu lệnh nghi ngờ.

Hai phần chưa có được truyền vào dưới dạng tham số:

- ``compiler(path) -> (đầu ra standard JSON, {tên nguồn: byte}, phiên bản solc)``: chọn solc theo ``pragma`` và
  biên dịch. ``compile_by_pragma`` là bản tạm (chọn trong các phiên bản ở ``configs/solc.yaml``), thay bằng D-02.
- ``scorer(graphs) -> {(graph_id, node_id): điểm}``: mô hình đã huấn luyện (M-04, checkpoint của I-01/E-04).
  ``load_scorer`` hiện báo lỗi ``NO_SCORER`` cho tới khi có M-04.

Mỗi loại lỗi có mã thoát riêng (``ExitCode``) và thông báo bằng tiếng Việt.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import IntEnum
from pathlib import Path
from typing import Callable

from sbpvd.graph.cfg import build_cfg, to_graph
from sbpvd.graph.statements import extract_all
from sbpvd.solidity.ast_loader import AstLoadError, SolidityAst

Compiler = Callable[[Path], tuple[dict, dict[str, bytes], str]]
Scorer = Callable[[list[dict]], dict[tuple[str, int], float]]


class ExitCode(IntEnum):
    OK = 0
    USAGE = 2
    FILE_NOT_FOUND = 3
    UNSUPPORTED_VERSION = 4
    COMPILE_ERROR = 5
    NO_FUNCTIONS = 6
    NO_SCORER = 7


class DemoError(Exception):
    def __init__(self, code: ExitCode, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


PRAGMA = re.compile(rb"pragma\s+solidity\s+([^;]+);")


def compile_by_pragma(path: Path) -> tuple[dict, dict[str, bytes], str]:
    """Bản tạm (thay bằng D-02): chọn phiên bản mới nhất trong ``configs/solc.yaml`` thỏa ``pragma``, rồi biên dịch."""
    import solcx
    from solcx.install import select_pragma_version

    from sbpvd import env_check

    data = path.read_bytes()
    match = PRAGMA.search(data)
    if not match:
        raise DemoError(ExitCode.UNSUPPORTED_VERSION, "tệp không có dòng `pragma solidity …;` nên không chọn được phiên bản solc")
    pragma = match.group(1).decode("utf-8", errors="replace").strip()
    supported = sorted({e["version"] for e in env_check.load_config()}, key=lambda v: tuple(map(int, v.split("."))))
    try:
        version = select_pragma_version(pragma, supported)
    except Exception:
        version = None
    if version is None:
        raise DemoError(ExitCode.UNSUPPORTED_VERSION,
                        f"pragma `{pragma}` không khớp phiên bản solc nào được hỗ trợ ({', '.join(supported)})")
    version = str(version)
    try:
        out = solcx.compile_standard({"language": "Solidity", "sources": {path.name: {"content": data.decode("utf-8")}},
                                      "settings": {"outputSelection": {"*": {"": ["ast"]}}}}, solc_version=version)
    except solcx.exceptions.SolcError as exc:
        first = next((line for line in str(exc).splitlines() if "Error" in line), str(exc).splitlines()[0])
        raise DemoError(ExitCode.COMPILE_ERROR, f"solc {version} báo lỗi biên dịch: {first.strip()}") from None
    return out, {path.name: data}, version


def load_scorer(checkpoint: str | None) -> Scorer:
    """Nạp mô hình từ checkpoint (M-04). Chưa có M-04 nên luôn báo ``NO_SCORER``."""
    raise DemoError(ExitCode.NO_SCORER, "chưa có bộ dự đoán của M-04 (cần checkpoint của I-01 hoặc E-04); "
                                         "xem docs/demo-guide.md")


@dataclass
class Finding:
    contract: str
    function: str
    start_line: int
    start_col: int
    end_line: int
    end_col: int
    code: str
    score: float
    kind: str


@dataclass
class DemoReport:
    file: str
    solc_version: str
    threshold: float
    functions: list[dict] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)
    source: bytes = b""

    def as_json(self) -> dict:
        return {"file": self.file, "solc_version": self.solc_version, "threshold": self.threshold,
                "functions": self.functions, "skipped": self.skipped,
                "findings": [f.__dict__ for f in self.findings]}


def analyze(path: str | Path, *, compiler: Compiler = compile_by_pragma, scorer: Scorer, threshold: float = 0.5) -> DemoReport:
    """Phân tích một tệp: mọi hàm có thân thành đồ thị, chấm điểm từng câu lệnh, giữ câu lệnh có điểm ≥ ngưỡng."""
    path = Path(path)
    if not path.is_file():
        raise DemoError(ExitCode.FILE_NOT_FOUND, f"không tìm thấy tệp {path}")
    output, contents, version = compiler(path)
    try:
        ast = SolidityAst(output, contents, version)
    except AstLoadError as exc:
        raise DemoError(ExitCode.COMPILE_ERROR, str(exc).splitlines()[0]) from None
    statements, skipped = extract_all(ast)
    if not statements:
        raise DemoError(ExitCode.NO_FUNCTIONS, "tệp không có hàm nào có thân để phân tích (chỉ có interface, "
                                                "hàm trừu tượng hoặc hàm rỗng)")
    graphs, by_id = [], {}
    for fs in statements:
        gid = f"demo__{fs.contract}__{fs.function}@{fs.function_src.split(':')[0]}__orig"
        g = to_graph(fs, build_cfg(fs), sample_id=gid, file_path=path.name, solc_version=version)
        graphs.append(g)
        by_id[gid] = (fs, g)
    scores = scorer(graphs)
    report = DemoReport(path.name, version, threshold, source=contents[path.name],
                        skipped=[{"contract": s.contract, "function": s.function, "reason": s.reason} for s in skipped])
    for gid, (fs, g) in by_id.items():
        flagged = 0
        for n in g["nodes"]:
            if n["virtual"]:
                continue
            score = float(scores[(gid, n["id"])])
            if score >= threshold:
                flagged += 1
                sp = n["span"]
                report.findings.append(Finding(fs.contract, fs.function, sp["start_line"], sp["start_col"], sp["end_line"],
                                               sp["end_col"], " ".join(ast.text(n["src"]).split()), round(score, 4), n["kind"]))
        report.functions.append({"contract": fs.contract, "function": fs.function, "statements": len(fs.nodes),
                                 "flagged": flagged})
    report.findings.sort(key=lambda f: (f.start_line, f.start_col))
    return report
