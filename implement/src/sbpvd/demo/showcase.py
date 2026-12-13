"""Trang demo ``/demo`` (R-06): công cụ phát hiện của nhóm chạy thật trên các hợp đồng tình huống.

    python -m sbpvd.demo.showcase [--json] [--snapshot] [--out PATH] [--checkpoint PATH] [--device cpu|cuda]

- Trang cho xem kết quả nhóm làm được: đưa vào một hợp đồng Solidity, mô hình SS-GNN đã huấn luyện chỉ ra câu lệnh
  có nguy cơ reentrancy. Cách làm, số liệu đánh giá và giới hạn trình bày ở slide; trang không hiện điểm hay ngưỡng.
- Bốn tình huống là hợp đồng do nhóm tự viết, nên công khai được; không dùng mã nào của tác giả.
- Mỗi lần kiểm tra chạy đúng chuỗi xử lý của công cụ phát hiện (``pipeline.analyze``) với ngưỡng của checkpoint, và
  ghi thêm loại lời gọi ra ngoài của từng câu lệnh (``call_kind``, tính như D-05) để trang nói câu lệnh đó làm gì.
- Không ghi gì vào ``results/``, ``data/``, ``runs/`` (trừ ``--snapshot``).
- ``--snapshot`` ghi ``results/demo/demo-mo-hinh.html``: một tệp HTML tự chứa, kết quả bốn tình huống đã chạy sẵn.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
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
    {"id": "quylop", "title": "Quỹ lớp", "note": "Hợp đồng dài, 7 hàm", "file": "QuyLop.sol",
     "about": "Cả lớp đóng quỹ, thủ quỹ quản lý, mỗi người rút lại được phần mình đã đóng. Một trong bảy hàm có lỗi.",
     "source": _HEAD + """contract QuyLop {
    address public thuQuy;
    bool public dangMo = true;
    uint256 public tongQuy;
    mapping(address => uint256) public daDong;

    event DongTien(address nguoi, uint256 tien);
    event RutTien(address nguoi, uint256 tien);

    modifier chiThuQuy() {
        require(msg.sender == thuQuy, "khong phai thu quy");
        _;
    }

    constructor() {
        thuQuy = msg.sender;
    }

    function dongTien() external payable {
        require(dangMo, "quy da dong");
        require(msg.value > 0, "chua gui tien");
        daDong[msg.sender] += msg.value;
        tongQuy += msg.value;
        emit DongTien(msg.sender, msg.value);
    }

    function xemDaDong(address nguoi) external view returns (uint256) {
        return daDong[nguoi];
    }

    function chuyenPhan(address nguoiNhan, uint256 tien) external {
        require(daDong[msg.sender] >= tien, "khong du");
        daDong[msg.sender] -= tien;
        daDong[nguoiNhan] += tien;
    }

    function doiThuQuy(address moi) external chiThuQuy {
        require(moi != address(0), "dia chi rong");
        thuQuy = moi;
    }

    function dongQuy() external chiThuQuy {
        dangMo = false;
    }

    function rutPhanMinh() external {
        uint256 tien = daDong[msg.sender];
        require(tien > 0, "khong co tien");
        (bool ok, ) = msg.sender.call{value: tien}("");
        require(ok, "gui that bai");
        daDong[msg.sender] = 0;
        tongQuy -= tien;
        emit RutTien(msg.sender, tien);
    }
}
"""},
    {"id": "daugia", "title": "Đấu giá", "note": "Hai chỗ gửi tiền ra ngoài", "file": "DauGia.sol",
     "about": "Người trả giá cao hơn thay người trước; người bị vượt giá rút lại tiền của mình. "
              "Hai hàm gửi tiền ra ngoài: rutTienCho và ketThuc.",
     "source": _HEAD + """contract DauGia {
    address public nguoiBan;
    address public nguoiDatCao;
    uint256 public giaCao;
    uint256 public hetHan;
    bool public daKetThuc;
    mapping(address => uint256) public tienCho;

    constructor(uint256 thoiGian) {
        nguoiBan = msg.sender;
        hetHan = block.timestamp + thoiGian;
    }

    function datGia() external payable {
        require(block.timestamp < hetHan, "da het han");
        require(msg.value > giaCao, "gia thap");
        if (nguoiDatCao != address(0)) {
            tienCho[nguoiDatCao] += giaCao;
        }
        nguoiDatCao = msg.sender;
        giaCao = msg.value;
    }

    function rutTienCho() external {
        uint256 tien = tienCho[msg.sender];
        require(tien > 0, "khong co tien");
        (bool ok, ) = msg.sender.call{value: tien}("");
        require(ok, "gui that bai");
        tienCho[msg.sender] = 0;
    }

    function ketThuc() external {
        require(block.timestamp >= hetHan, "chua het han");
        require(!daKetThuc, "da ket thuc");
        daKetThuc = true;
        payable(nguoiBan).transfer(giaCao);
    }
}
"""},
)


# ---------------------------------------------------------------------------
# Kiểm tra một hợp đồng: cùng chuỗi xử lý với công cụ phát hiện, kèm loại lời gọi ra ngoài của từng câu lệnh
# ---------------------------------------------------------------------------

def run_example(source: str, scorer: Scorer, *, threshold: float, filename: str = "HeoDat.sol",
                compiler: Callable = compile_with_d02) -> dict[str, Any]:
    """Mọi câu lệnh có thân hàm, mỗi câu kèm ``flag`` (điểm ≥ ngưỡng) và ``call`` (``call_kind`` hoặc None).

    ``filename`` phải là tên tệp đã làm sạch (chỉ tên, đuôi ``.sol``); máy chủ web làm sạch trước khi gọi.
    """
    calls: dict[tuple[str, str, int, int], str | None] = {}

    def scoring(graphs: list[dict]) -> dict:
        for g in graphs:
            for n in g["nodes"]:
                if not n["virtual"]:
                    sp = n["span"]
                    calls[(g["contract"], g["function"], sp["start_line"], sp["start_col"])] = n.get("call_kind")
        return scorer(graphs)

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
                                     description="Kết quả bốn tình huống của trang demo; --snapshot ghi bản HTML tĩnh.")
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
