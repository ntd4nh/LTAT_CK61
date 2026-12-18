"""Chuỗi xử lý của demo (việc I-03): tệp .sol → biên dịch (D-02) → đồ thị (G-02, G-03, ``call_kind`` như D-05) →
điểm (M-04) → câu lệnh nghi ngờ.

- ``compiler(path) -> (đầu ra standard JSON, {tên nguồn: byte}, phiên bản solc)``: mặc định ``compile_with_d02``
  (``compile_for_demo`` của D-02: chọn solc theo ``pragma``, giải ``import`` như khi dựng dữ liệu, tự cài solc còn
  thiếu). Chỉ hàm của **tệp được đưa vào** mới được phân tích, không phân tích tệp được import.
- ``call_kind`` của mọi câu lệnh tính bằng đúng hàm D-05 dùng khi dựng ``data-v1`` (``CallDetector``,
  ``statement_calls``). Mô hình theo bài báo đọc trường này để phân biệt ``External``/``Internal FunctionCall``
  (``features/stmt_types.py``); thiếu nó thì lúc demo mọi lời gọi ra ngoài thành ``Internal FunctionCall``, khác
  lúc huấn luyện.
- ``scorer(graphs) -> {(graph_id, node_id): điểm}``: ``load_scorer(checkpoint)`` nạp checkpoint ``checkpoint-v1``
  (M-03) và chấm điểm bằng đúng hàm của M-04; ngưỡng mặc định là τ lưu trong checkpoint.
- Không đưa ``--checkpoint`` thì dùng ``default_checkpoint()``: checkpoint final do ``run_full`` ghi ở
  ``results/final-checkpoint.json``; chưa có thì dùng checkpoint mock của I-01 (``runs/smoke-mock/checkpoint.pt``) và
  in cảnh báo rằng điểm không có ý nghĩa.

Mỗi loại lỗi có mã thoát riêng (``ExitCode``) và thông báo bằng tiếng Việt.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import IntEnum
from pathlib import Path
from typing import Callable

from sbpvd.data.calls import CallDetector
from sbpvd.data.label import statement_calls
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


ROOT = Path(__file__).resolve().parents[3]
FINAL_POINTER = ROOT / "results" / "final-checkpoint.json"
ENSEMBLE_POINTER = ROOT / "results" / "x09" / "ensemble.json"  # bộ gộp 3 mô hình của X-09 (không phải mặc định)
MOCK_CHECKPOINT = ROOT / "runs" / "smoke-mock" / "checkpoint.pt"


PRAGMA = re.compile(rb"pragma\s+solidity\s+([^;]+);")


def compile_by_pragma(path: Path) -> tuple[dict, dict[str, bytes], str]:
    """Bản tạm cũ, không còn là mặc định (giữ cho test D-02 so sánh với ``compile_for_demo``): chọn phiên bản mới nhất trong ``configs/solc.yaml`` thỏa ``pragma``, rồi biên dịch."""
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


def compile_with_d02(path: Path) -> tuple[dict, dict[str, bytes], str]:
    """Biên dịch bằng D-02 (``compile_for_demo``). Lỗi → ``DemoError`` với mã thoát riêng."""
    from sbpvd.solidity.compile import CompileError, compile_for_demo

    try:
        return compile_for_demo(path)
    except CompileError as exc:
        if exc.kind == "unsupported_version":
            raise DemoError(ExitCode.UNSUPPORTED_VERSION, f"phiên bản solc không hỗ trợ: {exc.message}") from None
        raise DemoError(ExitCode.COMPILE_ERROR, f"lỗi biên dịch ({exc.kind}): {exc.message}") from None
    except Exception as exc:  # noqa: BLE001 - ví dụ không tải được solc còn thiếu
        raise DemoError(ExitCode.COMPILE_ERROR, f"lỗi biên dịch: {type(exc).__name__}: {exc}") from None


@dataclass
class Checkpoint:
    path: Path
    scorer: "Scorer"
    threshold: float
    run_id: str
    is_mock: bool
    n_params: int = 0          # số tham số học được của mô hình (in ở nhật ký mô hình của máy chủ demo)


def default_checkpoint(pointer: Path = FINAL_POINTER, mock: Path = MOCK_CHECKPOINT) -> tuple[Path | None, bool]:
    """(checkpoint mặc định, có phải mock không): checkpoint final của ``run_full`` nếu có, không thì mock của I-01."""
    if pointer.exists():
        import json

        path = Path(json.loads(pointer.read_text(encoding="utf-8"))["checkpoint_path"])
        path = path if path.is_absolute() else ROOT / path
        if path.exists():
            return path, False
    return (mock, True) if mock.exists() else (None, False)


def load_scorer(checkpoint: str | Path | None, *, device: str = "cpu") -> Checkpoint:
    """Nạp checkpoint (M-03) → bộ chấm điểm dùng đúng hàm của M-04, và τ đã chọn trên validation."""
    is_mock = False
    if checkpoint is None:
        path, is_mock = default_checkpoint()
        if path is None:
            raise DemoError(ExitCode.NO_SCORER, "chưa có checkpoint: chưa có checkpoint final (results/final-checkpoint."
                                                 "json) hay checkpoint mock (python -m sbpvd.scripts.smoke_mock); "
                                                 "xem docs/demo-guide.md")
    else:
        path = Path(checkpoint)
    if not path.exists():
        raise DemoError(ExitCode.NO_SCORER, f"không thấy checkpoint {path} (M-04); xem docs/demo-guide.md")
    try:
        from sbpvd.train import predict as P
        from sbpvd.train import train as TR

        model, vocabs, meta = TR.load_checkpoint(path, device=device)
    except Exception as exc:  # noqa: BLE001 - checkpoint hỏng, sai định dạng, thiếu torch
        raise DemoError(ExitCode.NO_SCORER, f"không nạp được checkpoint {path} (M-04): {exc}") from None

    def scorer(graphs: list[dict]) -> dict[tuple[str, int], float]:
        try:
            return {(r["graph_id"], r["node_id"]): r["score"]
                    for r in P.iter_predictions(model, vocabs, meta, graphs, device=device)}
        except P.PredictError as exc:
            raise DemoError(ExitCode.NO_SCORER, f"bộ dự đoán M-04 báo lỗi: {exc}") from None

    run_id = str(meta["run_id"])
    is_mock = is_mock or run_id.startswith("smoke-mock")  # checkpoint của smoke_mock (I-01) học trên đồ thị giả
    n_params = sum(p.numel() for p in model.parameters())
    return Checkpoint(path, scorer, float(meta["threshold"]), run_id, is_mock, n_params)


def load_ensemble(pointer: Path = ENSEMBLE_POINTER, *, device: str = "cpu") -> Checkpoint:
    """Bộ gộp ba mô hình của X-09 (``run_full --x09``): cùng luật đa số 2/3 và cùng τ_i với lần chấm trên test."""
    import hashlib
    import json

    from sbpvd.eval import ensemble as N

    if not pointer.exists():
        raise DemoError(ExitCode.NO_SCORER, f"không thấy {pointer} (chạy python -m sbpvd.scripts.run_full --x09)")
    doc = json.loads(pointer.read_text(encoding="utf-8"))
    members = []
    for m in doc["members"]:
        path = Path(m["checkpoint_path"])
        ckpt = load_scorer(path if path.is_absolute() else ROOT / path, device=device)
        if hashlib.sha256(ckpt.path.read_bytes()).hexdigest() != m["checkpoint_sha256"]:
            raise DemoError(ExitCode.NO_SCORER, f"{ckpt.path} khác checkpoint ghi trong {pointer.name}")
        members.append((ckpt, float(m["threshold"])))

    def scorer(graphs: list[dict]) -> dict[tuple[str, int], float]:
        per_model = [c.scorer(graphs) for c, _ in members]
        return {key: N.combine([s[key] for s in per_model], [t for _, t in members])[0] for key in per_model[0]}

    return Checkpoint(pointer, scorer, N.THRESHOLD, str(doc["run_id"]), any(c.is_mock for c, _ in members),
                      sum(c.n_params for c, _ in members))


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
    model: dict = field(default_factory=dict)       # {"run_id", "mock"} của checkpoint đã dùng

    def as_json(self) -> dict:
        return {"file": self.file, "solc_version": self.solc_version, "threshold": self.threshold,
                "model": self.model, "functions": self.functions, "skipped": self.skipped,
                "findings": [f.__dict__ for f in self.findings]}


def demo_call_kinds(ast: SolidityAst, fs, det: CallDetector) -> dict[int, str]:
    """``call_kind`` theo id nút, tính như D-05 (``statement_calls``) rồi ghép theo ``src`` như G-04."""
    node_of_src = {n.src: n.id for n in fs.nodes}
    return {node_of_src[c["stmt_src"]]: c["call_kind"] for c in statement_calls(ast, fs, fs.definition, det)
            if c["stmt_src"] in node_of_src}


def analyze(path: str | Path, *, compiler: Compiler = compile_with_d02, scorer: Scorer, threshold: float = 0.5) -> DemoReport:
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
    main = path.name                                           # chỉ phân tích hàm của tệp được đưa vào
    statements = [fs for fs in statements if ast.file_path(fs.function_src) == main]
    skipped = [s for s in skipped if ast.file_path(s.function_src) == main]
    if not statements:
        raise DemoError(ExitCode.NO_FUNCTIONS, "tệp không có hàm nào có thân để phân tích (chỉ có interface, "
                                                "hàm trừu tượng hoặc hàm rỗng)")
    graphs, by_id = [], {}
    det = CallDetector(ast)
    for fs in statements:
        gid = f"demo__{fs.contract}__{fs.function}@{fs.function_src.split(':')[0]}__orig"
        g = to_graph(fs, build_cfg(fs), sample_id=gid, file_path=path.name, solc_version=version,
                     call_kinds=demo_call_kinds(ast, fs, det))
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
