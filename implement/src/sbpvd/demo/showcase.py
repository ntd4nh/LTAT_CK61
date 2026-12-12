"""Trang demo mô hình (R-06): nhóm huấn luyện ra mô hình gì, nó làm được gì, tốt đến đâu, chưa làm được gì.

    python -m sbpvd.demo.showcase [--json] [--snapshot] [--out PATH] [--checkpoint PATH] [--device cpu|cuda]

- Trang ``/demo`` của giao diện web (``sbpvd.demo.webapp``), bốn bước, dùng cho phần demo khi trình bày.
- Năm ví dụ là hợp đồng ``HeoDat`` do nhóm tự viết, nên công khai được; không dùng mã nào của tác giả.
- Thẻ mô hình đọc từ thư mục run của checkpoint (``summary.json``, ``train_log.jsonl``, ``metrics-test.json``;
  thư mục ``runs/`` nằm ngoài Git) và từ tệp trong repo (``configs/experiments/<method>.yaml``,
  ``results/registry.csv``, ``results/bootstrap.json``, ``results/data-stats.json``,
  ``results/analysis/error-causes.csv``, ``results/tolerance-gpu.json``). Thiếu tệp nào thì trường đó là None và
  trang ghi là không có trên máy này. Không ghi gì vào ``results/``, ``data/``, ``runs/`` (trừ ``--snapshot``).
- ``--snapshot`` ghi ``results/demo/demo-mo-hinh.html``: một tệp HTML tự chứa, kết quả năm ví dụ đã chạy sẵn.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import warnings
from pathlib import Path
from typing import Any, Callable

import yaml

from sbpvd.demo import journey as J
from sbpvd.demo.pipeline import ROOT, DemoError, Scorer, analyze, compile_with_d02, load_scorer

STATIC = Path(__file__).with_name("web_static")
SNAPSHOT_OUT = ROOT / "results" / "demo" / "demo-mo-hinh.html"
COMPARE = ("ssgnn", "b2", "b3", "b0a", "b0b", "b1")
COMPARE_LABELS = {  # tên dễ hiểu cho người xem không chuyên
    "ssgnn": "Mô hình của nhóm (SS-GNN)",
    "b2": "Bỏ phần đọc cú pháp (B2)",
    "b3": "Bỏ phần đọc đồ thị (B3)",
    "b0a": "Luật: báo mọi lời gọi ra ngoài",
    "b0b": "Luật: gọi ra ngoài rồi ghi sổ",
    "b1": "Slither (công cụ có sẵn)",
}

_HEAD = "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.0;\n\n"
_GUI_TIEN = """    mapping(address => uint256) public soDu;

    function guiTien() external payable {
        soDu[msg.sender] += msg.value;
    }
"""

EXAMPLES: tuple[dict[str, str], ...] = (
    {"id": "loi", "title": "Rút tiền có lỗi", "note": "Gửi tiền ra trước, gạch sổ sau",
     "see": "Mô hình chỉ đúng dòng gửi tiền ra ngoài; các câu lệnh khác gần 0.",
     "source": _HEAD + "contract HeoDat {\n" + _GUI_TIEN + """
    function rutTien() external {
        uint256 tien = soDu[msg.sender];
        (bool ok, ) = msg.sender.call{value: tien}("");
        require(ok);
        soDu[msg.sender] = 0;
    }
}
"""},
    {"id": "binhthuong", "title": "Không gửi tiền ra ngoài", "note": "Chỉ chuyển số dư trong sổ của hợp đồng",
     "see": "Không có lời gọi ra ngoài thì mô hình không báo câu lệnh nào.",
     "source": _HEAD + "contract HeoDat {\n" + _GUI_TIEN + """
    function chuyenSo(address nguoiNhan, uint256 tien) external {
        require(soDu[msg.sender] >= tien, "khong du");
        soDu[msg.sender] -= tien;
        soDu[nguoiNhan] += tien;
    }
}
"""},
    {"id": "dasua", "title": "Đã sửa thứ tự", "note": "Gạch sổ trước, gửi tiền sau: cách viết an toàn",
     "see": "Đã sửa đúng mà vẫn bị báo: mô hình chưa phân biệt thứ tự trước sau.",
     "source": _HEAD + "contract HeoDat {\n" + _GUI_TIEN + """
    function rutTien() external {
        uint256 tien = soDu[msg.sender];
        soDu[msg.sender] = 0;
        (bool ok, ) = msg.sender.call{value: tien}("");
        require(ok);
    }
}
"""},
    {"id": "cokhoa", "title": "Đã có khóa", "note": "Hàm rút tiền có khóa nonReentrant",
     "see": "Đã khóa mà vẫn bị báo: mô hình chỉ đọc thân hàm, không thấy khóa đặt ở modifier.",
     "source": _HEAD + """contract HeoDat {
    mapping(address => uint256) public soDu;
    bool private dangKhoa;

    modifier nonReentrant() {
        require(!dangKhoa);
        dangKhoa = true;
        _;
        dangKhoa = false;
    }

    function guiTien() external payable {
        soDu[msg.sender] += msg.value;
    }

    function rutTien() external nonReentrant {
        uint256 tien = soDu[msg.sender];
        (bool ok, ) = msg.sender.call{value: tien}("");
        require(ok);
        soDu[msg.sender] = 0;
    }
}
"""},
    {"id": "hamphu", "title": "Gửi tiền qua hàm phụ", "note": "Có lỗi, nhưng lời gọi nằm trong một hàm khác",
     "see": "Có lỗi mà không bị báo: mô hình chấm từng hàm riêng, nên dòng gọi guiRa trong rutTien gần 0; "
            "lời gọi bên trong guiRa cũng nằm dưới ngưỡng.",
     "source": _HEAD + "contract HeoDat {\n" + _GUI_TIEN + """
    function rutTien() external {
        uint256 tien = soDu[msg.sender];
        guiRa(msg.sender, tien);
        soDu[msg.sender] = 0;
    }

    function guiRa(address nguoiNhan, uint256 tien) internal {
        (bool ok, ) = nguoiNhan.call{value: tien}("");
        require(ok);
    }
}
"""},
)


# ---------------------------------------------------------------------------
# Chạy một ví dụ: cùng chuỗi xử lý với công cụ phát hiện, ngưỡng 0 để lấy điểm mọi câu lệnh
# ---------------------------------------------------------------------------

def run_example(source: str, scorer: Scorer, *, filename: str = "HeoDat.sol",
                compiler: Callable = compile_with_d02) -> dict[str, Any]:
    """Cùng dạng với ``POST /api/analyze`` (không có trường ``model``, ``seconds``)."""
    with tempfile.TemporaryDirectory(prefix="sbpvd-showcase-") as tmp:
        path = Path(tmp) / filename
        path.write_text(source, encoding="utf-8", newline="\n")
        report = analyze(path, compiler=compiler, scorer=scorer, threshold=0.0)
    return {"ok": True, "file": report.file, "solc_version": report.solc_version,
            "functions": [{"contract": f["contract"], "function": f["function"], "statements": f["statements"]}
                          for f in report.functions],
            "skipped": report.skipped, "statements": [dict(f.__dict__) for f in report.findings]}


# ---------------------------------------------------------------------------
# Thẻ mô hình: đọc tệp có sẵn, không chạy lại gì
# ---------------------------------------------------------------------------

def _run_dir(checkpoint: str | Path, root: Path) -> Path:
    """Thư mục run chứa checkpoint; checkpoint rỗng (mock) thì trả về một thư mục không tồn tại."""
    p = Path(checkpoint or "")
    if str(p) in ("", "."):
        return root / ".khong-co-run"
    return (p if p.is_absolute() else root / p).parent


def _train_log(path: Path) -> list[dict[str, Any]]:
    out = []
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict) and isinstance(r.get("epoch"), int):
            out.append({k: (round(r[k], 5) if isinstance(r.get(k), float) else r.get(k))
                        for k in ("epoch", "train_loss", "val_loss", "val_f1", "seconds")})
    return out


def model_card(root: Path, checkpoint: str | Path, run_id: str, threshold: float) -> dict[str, Any]:
    run_dir = _run_dir(checkpoint, root)
    summary = J._json(run_dir / "summary.json") or {}
    method = summary.get("method") or "ssgnn"
    cfg_path = root / "configs" / "experiments" / f"{method}.yaml"
    try:
        cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
    except (OSError, yaml.YAMLError):
        cfg = {}
    cfg = cfg if isinstance(cfg, dict) and cfg.get("selected_from") == run_id else {}
    model_cfg = (cfg.get("config") or {}).get("model") or {}
    log = _train_log(run_dir / "train_log.jsonl")
    data = summary.get("data") or {}
    tol = J._json(root / "results" / "tolerance-gpu.json") or {}
    return {
        "run_id": run_id, "method": method, "seed": summary.get("seed"), "threshold": threshold,
        "params": cfg.get("params"), "candidates": cfg.get("candidates"),
        "d_h": model_cfg.get("d_h"), "num_layers": model_cfg.get("num_layers"), "heads": model_cfg.get("heads"),
        "train_graphs": data.get("train_graphs"), "val_graphs": data.get("val_graphs"),
        "train_positives": data.get("train_positives"),
        "best_epoch": summary.get("best_epoch"), "epochs_run": summary.get("epochs_run"),
        "val_f1": (summary.get("val") or {}).get("f1"),
        "train_seconds": round(sum(r["seconds"] for r in log if isinstance(r.get("seconds"), (int, float))), 1)
        if log else None,
        "gpu": tol.get("gpu_official") if tol.get("device_official") == "cuda" else None,
        "log": log,
    }


def heldout_counts(root: Path, checkpoint: str | Path) -> dict[str, Any] | None:
    """Đếm trên tập test của đúng checkpoint đang chạy (``metrics-test.json`` trong thư mục run)."""
    m = J._json(_run_dir(checkpoint, root) / "metrics-test.json")
    if not isinstance(m, dict) or not isinstance(m.get("statement"), dict):
        return None
    st, cand = m["statement"], m.get("statement_candidates") or {}
    splits = ((J._json(root / "results" / "data-stats.json") or {}).get("splits") or {}).get("test") or {}
    out = {k: st.get(k) for k in ("tp", "fp", "fn", "tn", "precision", "recall", "f1")}
    out.update({"seed": m.get("seed"), "flagged": (st.get("tp") or 0) + (st.get("fp") or 0),
                "positives": st.get("support_pos"),
                "statements": (st.get("support_pos") or 0) + (st.get("support_neg") or 0),
                "candidates": sum(cand.get(k) or 0 for k in ("tp", "fp", "fn", "tn")) or None,
                "graphs": splits.get("graphs"), "contracts": splits.get("contracts")})
    return out


def comparison(root: Path) -> dict[str, Any]:
    from sbpvd.demo import webapp

    rows = {r["method"]: r for r in webapp.read_metrics(root) or []}
    metrics = [{"method": m, "label": COMPARE_LABELS[m], "n": rows[m]["n"],
                **{k: (rows[m].get(k) or {}).get("mean") for k in ("precision", "recall", "f1")}}
               for m in COMPARE if m in rows]
    boot = [{k: b[k] for k in ("other", "mean", "low", "high", "verdict", "subset")} | {"label": COMPARE_LABELS[b["other"]]}
            for b in webapp.read_bootstrap(root) or [] if b["other"] in COMPARE]
    return {"metrics": metrics, "bootstrap": boot}


def limits(root: Path) -> dict[str, Any]:
    audit = (J._json(root / "results" / "data-stats.json") or {}).get("audit") or {}
    pos = audit.get("duong") or {}
    errors = J.error_causes(root) or {}
    causes = {c["cause"]: c["n"] for c in errors.get("causes", [])}
    return {"audit": {"n": pos.get("n"), "exploitable": pos.get("dung")} if pos else None,
            "errors": {"n": errors.get("n"), "context": causes.get("thieu_ngu_canh"),
                       "graders": errors.get("graders", [])} if errors else None}


def data_story(root: Path) -> dict[str, Any]:
    steps = {s["label"]: s["value"] for s in J.data_funnel(root)["steps"]}
    return {"functions": steps.get("Mẫu hàm có nhãn"), "locked": steps.get("Hàm có khóa SBP được nhận"),
            "dedup": steps.get("Sau lọc trùng (data-v1)")}


def build_showcase(root: Path, *, checkpoint: str | Path, run_id: str, threshold: float, mock: bool,
                   scorer: Scorer | None, compiler: Callable = compile_with_d02,
                   results: dict[str, dict] | None = None) -> dict[str, Any]:
    """Toàn bộ dữ liệu của trang. ``results``: kết quả ví dụ đã có (id → kết quả); thiếu thì chạy bằng ``scorer``."""
    results = dict(results or {})
    examples = []
    for ex in EXAMPLES:
        if ex["id"] not in results and scorer is not None:
            try:
                results[ex["id"]] = run_example(ex["source"], scorer, compiler=compiler)
            except DemoError as exc:
                results[ex["id"]] = {"ok": False, "code": int(exc.code), "message": exc.message}
        examples.append({**ex, "file": "HeoDat.sol", "result": results.get(ex["id"])})
    return {"model": model_card(root, checkpoint, run_id, threshold) | {"mock": mock},
            "data": data_story(root), "test": heldout_counts(root, checkpoint), "compare": comparison(root),
            "limits": limits(root), "examples": examples}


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
                                     description="Dữ liệu của trang demo mô hình; --snapshot ghi bản HTML tĩnh.")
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
    data = build_showcase(ROOT, checkpoint=_rel(ckpt.path), run_id=ckpt.run_id, threshold=ckpt.threshold,
                          mock=ckpt.is_mock, scorer=ckpt.scorer)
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
            hits = [s for s in r.get("statements", []) if s["score"] >= ckpt.threshold]
            print(f"{ex['title']}: " + (", ".join(f"dòng {s['start_line']} ({s['score']:.3f})" for s in hits)
                                        if hits else "không báo câu lệnh nào"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
