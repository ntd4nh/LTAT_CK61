"""Trang demo ``/demo`` (R-06): công cụ phát hiện của nhóm chạy thật trên các hợp đồng tình huống.

    python -m sbpvd.demo.showcase [--json] [--snapshot] [--out PATH] [--checkpoint PATH] [--device cpu|cuda]

- Trang cho xem kết quả nhóm làm được: đưa vào một hợp đồng Solidity, mô hình SS-GNN đã huấn luyện chỉ ra câu lệnh
  có nguy cơ reentrancy. Cách làm, số liệu đánh giá và giới hạn trình bày ở slide; trang không hiện điểm hay ngưỡng.
- Bốn tình huống mẫu là hợp đồng do nhóm tự viết, nên công khai được; không dùng mã nào của tác giả.
- Mỗi lần kiểm tra chạy đúng chuỗi xử lý của công cụ phát hiện (``pipeline.analyze``) với ngưỡng của checkpoint, và
  ghi thêm loại lời gọi ra ngoài của từng câu lệnh (``call_kind``, tính như D-05) để trang nói câu lệnh đó làm gì.
- Không ghi gì vào ``results/``, ``data/``, ``runs/`` (trừ ``--snapshot``).
- ``--snapshot`` ghi ``results/demo/demo-mo-hinh.html``: một tệp HTML tự chứa, kết quả bốn tình huống mẫu đã chạy sẵn.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
import warnings
from pathlib import Path
from typing import Any, Callable

from sbpvd.demo.pipeline import ROOT, DemoError, Scorer, analyze, compile_with_d02, load_scorer

STATIC = Path(__file__).with_name("web_static")
SNAPSHOT_OUT = ROOT / "results" / "demo" / "demo-mo-hinh.html"

_HEAD = "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.0;\n\n"

EXAMPLES: tuple[dict[str, str], ...] = (
    {"id": "loi", "title": "Két heo đất", "note": "Hàm rút tiền viết sai thứ tự", "file": "HeoDat.sol",
     "about": "Ai cũng gửi tiền vào két và rút phần của mình ra. Hàm rutTien gửi tiền trước, trừ số dư sau.",
     "source": _HEAD + """contract HeoDat {
    mapping(address => uint256) public soDu;

    function guiTien() external payable {
        soDu[msg.sender] += msg.value;
    }

    function rutTien() external {
        uint256 tien = soDu[msg.sender];
        (bool ok, ) = msg.sender.call{value: tien}("");
        require(ok);
        soDu[msg.sender] = 0;
    }
}
""",
     "fix": _HEAD + """contract HeoDat {
    mapping(address => uint256) public soDu;

    function guiTien() external payable {
        soDu[msg.sender] += msg.value;
    }

    function rutTien() external {
        uint256 tien = soDu[msg.sender];
        soDu[msg.sender] = 0;
        (bool ok, ) = msg.sender.call{value: tien}("");
        require(ok);
    }
}
"""},
    {"id": "antoan", "title": "Két heo đất an toàn", "note": "Chỉ chuyển tiền trong sổ", "file": "HeoDat.sol",
     "about": "Két không gửi tiền ra ngoài: hàm chuyenSo chỉ chuyển số dư giữa hai người trong sổ của hợp đồng.",
     "source": _HEAD + """contract HeoDat {
    mapping(address => uint256) public soDu;

    function guiTien() external payable {
        soDu[msg.sender] += msg.value;
    }

    function chuyenSo(address nguoiNhan, uint256 tien) external {
        require(soDu[msg.sender] >= tien, "khong du");
        soDu[msg.sender] -= tien;
        soDu[nguoiNhan] += tien;
    }
}
"""},
    {"id": "khaosat", "title": "Khảo sát có thưởng", "note": "Mỗi người chỉ được thưởng một lần", "file": "KhaoSat.sol",
     "about": "Ai trả lời khảo sát thì được thưởng 0,01 ETH, mỗi người một lần. Hàm traLoi trả thưởng trước, "
              "đánh dấu \"đã trả lời\" sau.",
     "source": _HEAD + """contract KhaoSat {
    uint256 public tienThuong = 0.01 ether;
    mapping(address => bool) public daTraLoi;
    mapping(address => uint256) public cauTraLoi;

    constructor() payable {
        require(msg.value > 0, "can nap quy thuong");
    }

    function traLoi(uint256 luaChon) external {
        require(!daTraLoi[msg.sender], "moi nguoi mot lan");
        require(luaChon >= 1 && luaChon <= 4, "lua chon sai");
        cauTraLoi[msg.sender] = luaChon;
        (bool ok, ) = payable(msg.sender).call{value: tienThuong}("");
        require(ok, "tra thuong that bai");
        daTraLoi[msg.sender] = true;
    }
}
"""},
    {"id": "diemdanh", "title": "Điểm danh lớp học", "note": "Gọi ra ngoài nhưng không gửi tiền", "file": "LopHoc.sol",
     "about": "Lớp học ghi điểm danh vào một cuốn sổ do hợp đồng khác giữ. Hàm diemDanh cộng số lần của mình rồi "
              "gọi sang sổ đó để ghi nhận — có một lời gọi ra ngoài, nhưng không gửi một đồng tiền nào.",
     "source": _HEAD + """interface ISoDiemDanh {
    function ghiNhan(address nguoi) external;
}

contract LopHoc {
    ISoDiemDanh public so;
    mapping(address => uint256) public soLan;

    constructor(ISoDiemDanh _so) {
        so = _so;
    }

    function diemDanh() external {
        soLan[msg.sender] += 1;
        so.ghiNhan(msg.sender);
    }
}
"""},
)


# ---------------------------------------------------------------------------
# Kiểm tra một hợp đồng: cùng chuỗi xử lý với công cụ phát hiện, kèm loại lời gọi ra ngoài của từng câu lệnh
# ---------------------------------------------------------------------------

def run_example(source: str, scorer: Scorer, *, threshold: float, filename: str = "HeoDat.sol",
                compiler: Callable = compile_with_d02, trace: dict[str, Any] | None = None) -> dict[str, Any]:
    """Mọi câu lệnh có thân hàm, mỗi câu kèm ``flag`` (điểm ≥ ngưỡng) và ``call`` (``call_kind`` hoặc None).

    ``filename`` phải là tên tệp đã làm sạch (chỉ tên, đuôi ``.sol``); máy chủ web làm sạch trước khi gọi.
    ``trace``: nếu truyền một dict, ghi thêm vào đó cỡ đồ thị, thời gian chạy mô hình và kết quả của hai luật B0a, B0b
    (``sbpvd.eval.heuristic_baseline``) trên cùng đồ thị, cho nhật ký mô hình của máy chủ. Kết quả trả về không đổi.
    """
    calls: dict[tuple[str, str, int, int], str | None] = {}

    def scoring(graphs: list[dict]) -> dict:
        for g in graphs:
            for n in g["nodes"]:
                if not n["virtual"]:
                    sp = n["span"]
                    calls[(g["contract"], g["function"], sp["start_line"], sp["start_col"])] = n.get("call_kind")
        if trace is None:
            return scorer(graphs)
        from sbpvd.eval.heuristic_baseline import node_scores

        rules = trace.setdefault("rules", {})
        for g in graphs:
            b0a, b0b = node_scores(g, "b0a"), node_scores(g, "b0b")
            for n in g["nodes"]:
                if not n["virtual"]:
                    sp = n["span"]
                    rules[(g["contract"], g["function"], sp["start_line"], sp["start_col"])] = (b0a[n["id"]], b0b[n["id"]])
        trace["graphs"] = len(graphs)
        trace["statements"] = sum(not n["virtual"] for g in graphs for n in g["nodes"])
        trace["virtual"] = sum(bool(n["virtual"]) for g in graphs for n in g["nodes"])
        trace["edges"] = sum(len(g["edges"]) for g in graphs)
        trace["ast_nodes"] = sum(len(n["ast"]["types"]) for g in graphs for n in g["nodes"])
        t0 = time.perf_counter()
        out = scorer(graphs)
        trace["model_s"] = time.perf_counter() - t0
        raw = trace.setdefault("raw", {})                # điểm gốc, chưa làm tròn như trong báo cáo
        for g in graphs:
            for n in g["nodes"]:
                if not n["virtual"]:
                    sp = n["span"]
                    raw[(g["contract"], g["function"], sp["start_line"], sp["start_col"])] = float(
                        out[(g["sample_id"], n["id"])])
        return out

    with tempfile.TemporaryDirectory(prefix="sbpvd-showcase-") as tmp:
        path = Path(tmp) / filename
        path.write_text(source, encoding="utf-8", newline="\n")
        report = analyze(path, compiler=compiler, scorer=scoring, threshold=0.0)
    statements = []
    for f in report.findings:
        s = dict(f.__dict__)
        s["flag"] = f.score >= threshold
        s["call"] = calls.get((f.contract, f.function, f.start_line, f.start_col))
        statements.append(s)
    return {"ok": True, "file": report.file, "solc_version": report.solc_version,
            "functions": [{"contract": f["contract"], "function": f["function"], "statements": f["statements"]}
                          for f in report.functions],
            "skipped": report.skipped, "statements": statements}


LOG_ROWS = 30                 # nhật ký in tối đa bấy nhiêu câu lệnh, điểm cao trước


def _vn(x: float, nd: int) -> str:
    """Số kiểu Việt Nam: dấu phẩy thập phân."""
    return f"{x:.{nd}f}".replace(".", ",")


def _score(x: float) -> str:
    """Điểm cho nhật ký: 4 chữ số thập phân; điểm rất nhỏ viết dạng khoa học để vẫn thấy nó là số liên tục, khác 0."""
    return _vn(x, 4) if x >= 1e-3 or x == 0 else f"{x:.1e}".replace(".", ",")


def format_model_log(result: dict[str, Any], trace: dict[str, Any], *, filename: str, model: dict[str, Any],
                     threshold: float, total_s: float, when: str = "") -> str:
    """Nhật ký một lần bấm Kiểm tra, in ra cửa sổ dòng lệnh của máy chủ (không hiện trên trang ``/demo``).

    Ghi từng bước (biên dịch, dựng đồ thị, chạy mô hình), điểm liên tục của từng câu lệnh, và bên cạnh là kết quả của
    hai luật if-else B0a, B0b chạy trên cùng đồ thị, để thấy mô hình không làm theo một luật cố định nào.
    """
    raw, rules = trace.get("raw", {}), trace.get("rules", {})

    def key(s: dict) -> tuple:
        return s["contract"], s["function"], s["start_line"], s["start_col"]

    def score(s: dict) -> float:
        return raw.get(key(s), s["score"])           # điểm gốc của mô hình; thiếu thì lấy điểm đã làm tròn

    ss = sorted(result.get("statements", []), key=lambda s: (-score(s), s["start_line"]))
    many = len({s["contract"] for s in ss}) > 1
    model_s = float(trace.get("model_s", 0.0))
    params = int(model.get("params") or 0)
    head = f"━━ Kiểm tra {filename}" + (f" · {when}" if when else "") + " "
    lines = [head + "━" * max(4, 96 - len(head)),
             f" 1. Biên dịch, dựng đồ thị: solc {result.get('solc_version', '?')} · {trace.get('graphs', 0)} hàm"
             f" → {trace.get('graphs', 0)} đồ thị · {trace.get('statements', 0)} câu lệnh + {trace.get('virtual', 0)}"
             f" nút ảo · {trace.get('edges', 0)} cạnh CFG · {trace.get('ast_nodes', 0)} nút AST"
             f" · {_vn(max(total_s - model_s, 0.0), 2)} s",
             f" 2. Mô hình SS-GNN: {model.get('run_id', '?')}"
             + (f" · {params:,} tham số học được".replace(",", ".") if params else "")
             + f" · {model.get('device', 'CPU')} · {_vn(model_s, 2)} s",
             f" 3. Điểm từng câu lệnh, cao xuống thấp (mô hình báo khi điểm ≥ {_vn(threshold, 4)};"
             " B0a, B0b là hai luật if-else đem so):",
             f"    {'Điểm':>7}  {'Mô hình':<7}  {'B0a':<3}  {'B0b':<3}  {'Dòng':>4}  {'Hàm':<18}  Câu lệnh"]
    for s in ss[:LOG_ROWS]:
        a, b = rules.get(key(s), (0, 0))
        fn = (f"{s['contract']}.{s['function']}" if many else s["function"])[:18]
        code = " ".join(str(s["code"]).split())
        code = code if len(code) <= 60 else code[:59] + "…"
        lines.append(f"    {_score(score(s)):>7}  {'BÁO' if s['flag'] else '·':<7}  {'báo' if a else '·':<3}"
                     f"  {'báo' if b else '·':<3}  {s['start_line']:>4}  {fn:<18}  {code}")
    if len(ss) > LOG_ROWS:
        lines.append(f"    … còn {len(ss) - LOG_ROWS} câu lệnh điểm thấp hơn")
    n_model = sum(bool(s["flag"]) for s in ss)
    n_a = sum(v[0] for v in rules.values())
    n_b = sum(v[1] for v in rules.values())
    lines.append(f" → Mô hình báo {n_model} câu lệnh. Luật B0a (mọi lời gọi ra ngoài) sẽ báo {n_a};"
                 f" luật B0b (gọi rồi ghi trạng thái) sẽ báo {n_b}.")
    return "\n".join(lines)


def flagged_lines(result: dict[str, Any] | None) -> list[int]:
    """Dòng đầu của các câu lệnh bị báo; [] nếu không có kết quả."""
    return [s["start_line"] for s in (result or {}).get("statements", []) if s.get("flag")]


def build_showcase(*, run_id: str, threshold: float, mock: bool, scorer: Scorer | None,
                   compiler: Callable = compile_with_d02, results: dict[str, dict] | None = None) -> dict[str, Any]:
    """Toàn bộ dữ liệu của trang. ``results``: kết quả đã có (id → kết quả); thiếu thì chạy bằng ``scorer``."""
    results = dict(results or {})
    examples = []
    for ex in EXAMPLES:
        if ex["id"] not in results and scorer is not None:
            try:
                results[ex["id"]] = run_example(ex["source"], scorer, threshold=threshold, filename=ex["file"],
                                                compiler=compiler)
            except DemoError as exc:
                results[ex["id"]] = {"ok": False, "code": int(exc.code), "message": exc.message}
        examples.append({**ex, "result": results.get(ex["id"])})
    return {"model": {"run_id": run_id, "mock": mock}, "examples": examples}


# ---------------------------------------------------------------------------
# Bản HTML tĩnh dự phòng
# ---------------------------------------------------------------------------

def snapshot_html(data: dict[str, Any]) -> str:
    html = (STATIC / "showcase.html").read_text(encoding="utf-8")
    css = (STATIC / "showcase.css").read_text(encoding="utf-8")
    js = (STATIC / "showcase.js").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = html.replace('<link rel="stylesheet" href="/showcase.css">', f"<style>\n{css}\n</style>")
    html = html.replace('<script src="/showcase.js"></script>',
                        f"<script>window.SNAPSHOT = {payload};</script>\n<script>\n{js}\n</script>")
    return html


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass
    warnings.filterwarnings("ignore", category=FutureWarning)
    parser = argparse.ArgumentParser(prog="python -m sbpvd.demo.showcase",
                                     description="Kết quả bốn tình huống mẫu của trang demo; --snapshot ghi bản HTML tĩnh.")
    parser.add_argument("--checkpoint", help="checkpoint (mặc định: checkpoint final của run_full)")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--json", action="store_true", help="in toàn bộ dữ liệu dạng JSON")
    parser.add_argument("--snapshot", action="store_true", help=f"ghi bản tĩnh ({_rel(SNAPSHOT_OUT)})")
    parser.add_argument("--out", type=Path, help="đường dẫn bản tĩnh")
    args = parser.parse_args(argv)
    try:
        ckpt = load_scorer(args.checkpoint, device=args.device)
    except DemoError as exc:
        print(f"[LỖI {int(exc.code)}] {exc.message}", file=sys.stderr)
        return int(exc.code)
    if ckpt.is_mock and args.snapshot:
        print("[LỖI] checkpoint thử nghiệm: không ghi bản tĩnh (điểm không có ý nghĩa)", file=sys.stderr)
        return 2
    data = build_showcase(run_id=ckpt.run_id, threshold=ckpt.threshold, mock=ckpt.is_mock, scorer=ckpt.scorer)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=1))
    if args.snapshot or args.out:
        out = args.out or SNAPSHOT_OUT
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(snapshot_html(data), encoding="utf-8", newline="\n")
        print(f"[OK] {_rel(out)} ({out.stat().st_size // 1024} KB)")
    if not (args.json or args.snapshot or args.out):
        for ex in data["examples"]:
            r = ex["result"] or {}
            if not r.get("ok", True):
                print(f"{ex['title']}: lỗi: {r.get('message')}")
                continue
            hits = [s for s in r.get("statements", []) if s["flag"]]
            print(f"{ex['title']}: " + (", ".join(f"dòng {s['start_line']} ({s['score']:.3f})" for s in hits)
                                        if hits else "không báo câu lệnh nào"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
