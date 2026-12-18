"""Giao diện web cho demo (việc X-06): bọc đúng chuỗi xử lý của demo CLI (I-03) trong một trang một màn hình.

    python -m sbpvd.demo.webapp [--checkpoint PATH] [--device cpu|cuda] [--host 127.0.0.1] [--port 8765] [--no-browser]

- Máy chủ dùng thư viện chuẩn (``ThreadingHTTPServer``), chạy offline, chỉ nghe trên ``127.0.0.1``. Kế hoạch gợi ý
  Streamlit hoặc Gradio, nhưng máy không có hai thư viện này và đồ án không thêm phụ thuộc [ĐX].
- Mô hình nạp **một lần** lúc khởi động bằng ``load_scorer`` của I-03. Mỗi lần phân tích gọi ``analyze`` với ngưỡng
  0 để lấy điểm của mọi câu lệnh; ngưỡng được áp ở trình duyệt, nên kéo thanh ngưỡng không gọi lại máy chủ.
- Số liệu trên tập test chỉ **đọc** từ ``results/registry.csv`` và ``results/bootstrap.json``; không ghi gì vào
  ``results/``, ``data/``, ``runs/``.
- Mẫu 5 là dữ liệu của tác giả: chỉ bật khi máy có ``data/`` đúng sha256 (``expected.samples``); mã của nó không được
  chép vào bất kỳ tệp nào.

API: ``GET /api/info``, ``GET /api/sample/<id>``, ``POST /api/analyze`` (JSON ``{"source", "filename", "sample"}``).

Trang demo ``/demo`` (R-06, ``sbpvd.demo.showcase``): ``GET /api/showcase`` (bốn hợp đồng tình huống, đã kiểm tra
sẵn lúc khởi động) và ``POST /api/check`` (JSON ``{"source", "filename"}``: kiểm tra một hợp đồng, mỗi câu lệnh kèm
``flag`` theo ngưỡng của checkpoint và loại lời gọi ra ngoài). Đây là trang mở mặc định khi khởi động.

Trang toàn trình ``/toan-trinh`` (R-06, ``sbpvd.demo.journey``, trang phụ khi hỏi đáp): ``GET /api/overview`` (số
liệu đọc từ repo) và ``GET /api/journey/<id>`` (mẫu d1–d4 chạy qua dữ liệu, đồ thị và mọi checkpoint final).
Lúc khởi động, máy chủ chạy sẵn hai trang này ở luồng nền để mở ra là có ngay.
"""

from __future__ import annotations

import argparse
import csv
import errno
import json
import re
import statistics
import sys
import tempfile
import threading
import time
import traceback
import warnings
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

from sbpvd.demo import journey as J
from sbpvd.demo import showcase as S
from sbpvd.demo.pipeline import (ROOT, Checkpoint, DemoError, ExitCode, Scorer, analyze, compile_with_d02, load_ensemble,
                                 load_scorer)

STATIC = Path(__file__).with_name("web_static")
MAX_BODY = 1024 * 1024                     # 1 MB
DISCARD_LIMIT = 16 * MAX_BODY              # thân quá lớn: đọc bỏ tới mức này rồi trả 413, quá nữa thì đóng kết nối
PORT_TRIES = 11                            # 8765 … 8775

SAMPLE_INFO = (  # (id, tên tệp trong demo/samples, tiêu đề, một dòng giải thích)
    ("d1", "d1_classic_reentrancy.sol", "Reentrancy kinh điển", "Gửi tiền trước, trừ số dư sau"),
    ("d2", "d2_checks_effects_interactions.sol", "Đã sửa đúng thứ tự",
     "Trừ số dư trước khi gửi tiền (checks-effects-interactions)"),
    ("d3", "d3_nonreentrant_guard.sol", "Có khóa nonReentrant", "Hàm đã được khóa bằng modifier"),
    ("d4", "d4_multiline_unicode.sol", "Câu lệnh nhiều dòng",
     "Gọi token.transfer rồi xóa nợ, có chú thích tiếng Việt và emoji"),
    ("d5", "d5_test_contract.json", "Hợp đồng thật trong tập test",
     "KaliShareManager, khóa đã được gỡ, có 2 câu lệnh nhãn 1"),
)
D5_MISSING = "Cần thư mục data/ của nhóm"

METHODS = {  # method → (nhãn, nhóm)
    "ssgnn": ("SS-GNN (mô hình của nhóm)", "Mô hình học"),
    "b2": ("B2: bỏ Tree-LSTM", "Mô hình học"),
    "b3": ("B3: không học trên đồ thị", "Mô hình học"),
    "b0a": ("B0a: báo mọi lời gọi ra ngoài", "Luật và công cụ"),
    "b0b": ("B0b: gọi rồi ghi trạng thái", "Luật và công cụ"),
    "b1": ("B1: Slither", "Luật và công cụ"),
    "rq3-gcn": ("GCN", "Kịch bản RQ3 (X-01)"),
    "rq3-ggnn": ("GGNN", "Kịch bản RQ3 (X-01)"),
    "rq3-gat": ("GAT", "Kịch bản RQ3 (X-01)"),
    "rq3-gatv2": ("GATv2", "Kịch bản RQ3 (X-01)"),
}
METRIC_COLUMNS = (("precision", "statement_precision"), ("recall", "statement_recall"), ("f1", "statement_f1"),
                  ("pr_auc", "statement_pr_auc"))
ERROR_KINDS = {ExitCode.UNSUPPORTED_VERSION: "unsupported_version", ExitCode.COMPILE_ERROR: "compile_error",
               ExitCode.NO_FUNCTIONS: "no_functions", ExitCode.FILE_NOT_FOUND: "bad_request"}
SAFE_NAME = re.compile(r"[^A-Za-z0-9_.-]")


# ---------------------------------------------------------------------------
# Dữ liệu cho giao diện: mẫu, số liệu trên tập test, bootstrap
# ---------------------------------------------------------------------------

def find_samples(root: Path = ROOT) -> dict[str, dict[str, Any]]:
    """{id: {"id", "title", "note", "file", "available", "path"}}; ``path`` là None khi mẫu không có trên máy."""
    from sbpvd.demo.expected import samples as available_samples

    found = {name: path for name, path, _ in available_samples(root)}
    out = {}
    for sid, fname, title, note in SAMPLE_INFO:
        stem = Path(fname).stem
        path = found.get(stem)
        if sid == "d5":
            pointer = root / "demo" / "samples" / fname
            shown = Path(json.loads(pointer.read_text(encoding="utf-8"))["path"]).name if pointer.exists() else fname
        else:
            shown = fname
        out[sid] = {"id": sid, "title": title, "note": note, "file": shown, "available": path is not None,
                    "path": path}
        if sid == "d5" and path is None:
            out[sid]["note"] = f"{note}. {D5_MISSING}"
    return out


def _number(text: str | None) -> float | None:
    try:
        return float(text) if text not in (None, "") else None
    except ValueError:
        return None


def _summary(values: list[float]) -> dict[str, float | None] | None:
    if not values:
        return None
    return {"mean": round(statistics.fmean(values), 4),
            "sd": round(statistics.stdev(values), 4) if len(values) > 1 else None}


def read_metrics(root: Path = ROOT) -> list[dict[str, Any]] | None:
    """Trung bình, độ lệch chuẩn mẫu của P/R/F1/PR-AUC mức câu lệnh trên test, theo ``method`` (dòng final, hợp lệ)."""
    path = root / "results" / "registry.csv"
    if not path.exists():
        return None
    with path.open(encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh)
                if r.get("split") == "test" and r.get("final") == "true" and r.get("valid") == "true"]
    groups: dict[str, list[dict[str, str]]] = {}
    for r in rows:
        groups.setdefault(r.get("method") or "?", []).append(r)
    order = list(METHODS)
    out = []
    for method in sorted(groups, key=lambda m: (order.index(m) if m in order else len(order), m)):
        label, group = METHODS.get(method, (method, "Khác"))
        item: dict[str, Any] = {"method": method, "label": label, "group": group, "n": len(groups[method])}
        for key, column in METRIC_COLUMNS:
            item[key] = _summary([v for v in (_number(r.get(column)) for r in groups[method]) if v is not None])
        out.append(item)
    return out


def verdict(low: float, high: float) -> str:
    return "SS-GNN tốt hơn" if low > 0 else "SS-GNN kém hơn" if high < 0 else "chưa đủ bằng chứng"


def read_bootstrap(root: Path = ROOT) -> list[dict[str, Any]] | None:
    """Chênh lệch F1 (SS-GNN − phương pháp khác) với khoảng bootstrap 95% từ ``results/bootstrap.json``."""
    path = root / "results" / "bootstrap.json"
    if not path.exists():
        return None
    try:
        records = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    out = []
    for r in records if isinstance(records, list) else []:
        if r.get("base") != "ssgnn" or not all(isinstance(r.get(k), (int, float)) for k in ("mean", "low", "high")):
            continue
        out.append({"other": r.get("other"), "label": METHODS.get(r.get("other"), (r.get("other"), ""))[0],
                    "mean": round(r["mean"], 4), "low": round(r["low"], 4), "high": round(r["high"], 4),
                    "subset": r.get("subset") or "", "verdict": verdict(r["low"], r["high"])})
    return out


def clean_filename(name: Any) -> str:
    """Chỉ lấy tên tệp, chỉ giữ ``[A-Za-z0-9_.-]``, tối đa 80 ký tự, luôn có đuôi ``.sol``."""
    base = re.split(r"[\\/]", name)[-1] if isinstance(name, str) else ""
    base = SAFE_NAME.sub("", base).lstrip(".")[:80]
    if not base or base.lower() == ".sol":
        return "contract.sol"
    if not base.lower().endswith(".sol"):
        base = base[:76] + ".sol"
    return base


# ---------------------------------------------------------------------------
# Máy chủ
# ---------------------------------------------------------------------------

class DemoApp:
    """Trạng thái dùng chung của máy chủ: mô hình, bộ biên dịch, mẫu, số liệu (đọc một lần lúc khởi động)."""

    def __init__(self, *, scorer: Scorer, threshold: float, model: dict, compiler: Callable = compile_with_d02,
                 root: Path = ROOT, verbose: bool = False):
        self.scorer, self.threshold, self.compiler, self.root, self.verbose = scorer, threshold, compiler, root, verbose
        self.model = {"run_id": model.get("run_id", "?"), "mock": bool(model.get("mock")), "threshold": threshold,
                      "checkpoint": model.get("checkpoint", ""), "device": model.get("device", "cpu"),
                      "params": int(model.get("params") or 0)}
        self.samples = find_samples(root)
        self.metrics = read_metrics(root)
        self.bootstrap = read_bootstrap(root)
        self.lock = threading.Lock()                 # torch và solc không chạy song song
        primary = Checkpoint(Path(self.model["checkpoint"] or "."), scorer, threshold, self.model["run_id"],
                             self.model["mock"])
        self.bank = J.ModelBank(root, device="cuda" if self.model["device"] == "GPU" else "cpu", primary=primary)
        self.journeys: dict[str, dict[str, Any]] = {}
        self._overview: dict[str, Any] | None = None
        self._showcase: dict[str, Any] | None = None

    def info(self) -> dict[str, Any]:
        return {"model": self.model,
                "samples": [{k: v for k, v in s.items() if k != "path"} for s in self.samples.values()],
                "metrics": self.metrics, "bootstrap": self.bootstrap}

    def sample(self, sid: str) -> dict[str, Any] | None:
        s = self.samples.get(sid)
        if not s or s["path"] is None:
            return None
        return {"id": sid, "file": s["file"], "source": s["path"].read_bytes().decode("utf-8", errors="replace")}

    def overview(self) -> dict[str, Any]:
        if self._overview is None:
            self._overview = J.overview(self.root)
        return self._overview

    def showcase(self) -> dict[str, Any]:
        """Dữ liệu trang demo; bốn tình huống mẫu kiểm tra một lần rồi nhớ."""
        with self.lock:
            if self._showcase is None:
                data = S.build_showcase(run_id=self.model["run_id"], threshold=self.threshold,
                                        mock=self.model["mock"], scorer=self.scorer, compiler=self.compiler)
                data["model"]["device"] = self.model["device"]
                self._showcase = data
            return self._showcase

    def check(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Kiểm tra một hợp đồng cho trang demo (``POST /api/check``)."""
        source = payload.get("source")
        if not isinstance(source, str) or not source.strip():
            raise DemoError(ExitCode.USAGE, "chưa có mã Solidity để kiểm tra")
        filename = clean_filename(payload.get("filename"))
        trace: dict[str, Any] | None = {} if self.verbose else None
        with self.lock:
            t0 = time.perf_counter()
            result = S.run_example(source, self.scorer, threshold=self.threshold, filename=filename,
                                   compiler=self.compiler, trace=trace)
            if trace is not None:                    # nhật ký mô hình: chỉ in ra cửa sổ dòng lệnh, trang không đổi
                try:
                    print(S.format_model_log(result, trace, filename=filename, model=self.model,
                                             threshold=self.threshold, total_s=time.perf_counter() - t0,
                                             when=time.strftime("%H:%M:%S")), flush=True)
                except Exception as exc:             # nhật ký hỏng không được làm hỏng kết quả trả về trang
                    print(f"[web] không in được nhật ký mô hình: {exc}", file=sys.stderr, flush=True)
            return result

    def journey(self, sid: str) -> dict[str, Any] | None:
        """Kết quả trang toàn trình của một mẫu (d1–d4); None nếu không có mẫu. Tính một lần rồi nhớ."""
        s = self.samples.get(sid)
        if sid not in J.JOURNEY_SAMPLES or not s or s["path"] is None:
            return None
        with self.lock:
            if sid not in self.journeys:
                self.journeys[sid] = J.build_journey(s["path"].read_bytes(), s["file"], self.bank,
                                                     compiler=self.compiler)
            return self.journeys[sid]

    def analyze(self, payload: dict[str, Any]) -> dict[str, Any]:
        source = payload.get("source")
        if not isinstance(source, str):
            raise DemoError(ExitCode.USAGE, "thiếu trường `source` (mã Solidity dạng chuỗi)")
        data = source.encode("utf-8")
        s = self.samples.get(payload.get("sample")) if isinstance(payload.get("sample"), str) else None
        original = s["path"] if s and s["path"] is not None and s["path"].read_bytes() == data else None
        with tempfile.TemporaryDirectory(prefix="sbpvd-web-") as tmp:
            if original is not None:                 # mã chưa sửa: phân tích chính tệp gốc (có thể cần tệp cạnh nó)
                path = original
            else:
                path = Path(tmp) / clean_filename(payload.get("filename"))
                path.write_bytes(data)
            with self.lock:
                start = time.perf_counter()
                report = analyze(path, compiler=self.compiler, scorer=self.scorer, threshold=0.0)
                seconds = time.perf_counter() - start
        return {"ok": True, "file": report.file, "solc_version": report.solc_version, "seconds": round(seconds, 2),
                "threshold": self.threshold, "model": {"run_id": self.model["run_id"], "mock": self.model["mock"]},
                "functions": [{"contract": f["contract"], "function": f["function"], "statements": f["statements"]}
                              for f in report.functions],
                "skipped": report.skipped,
                "statements": [dict(f.__dict__) for f in report.findings]}


class Handler(BaseHTTPRequestHandler):
    server_version = "sbpvd-demo"
    sys_version = ""
    STATIC_FILES = {"/": ("index.html", "text/html; charset=utf-8"),
                    "/index.html": ("index.html", "text/html; charset=utf-8"),
                    "/app.css": ("app.css", "text/css; charset=utf-8"),
                    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                    "/demo": ("showcase.html", "text/html; charset=utf-8"),
                    "/showcase.css": ("showcase.css", "text/css; charset=utf-8"),
                    "/showcase.js": ("showcase.js", "text/javascript; charset=utf-8"),
                    "/toan-trinh": ("journey.html", "text/html; charset=utf-8"),
                    "/journey.css": ("journey.css", "text/css; charset=utf-8"),
                    "/journey.js": ("journey.js", "text/javascript; charset=utf-8")}

    @property
    def app(self) -> DemoApp:
        return self.server.app  # type: ignore[attr-defined]

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - tên tham số của lớp cha
        if self.app.verbose:
            sys.stderr.write(f"[web] {self.command} {self.path} → {args[1] if len(args) > 1 else ''}\n")

    # --- trả lời ---------------------------------------------------------------
    def _send(self, status: int, body: bytes, content_type: str, *, close: bool = False) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if close:
            self.send_header("Connection", "close")
            self.close_connection = True
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: int, data: Any, **kw: Any) -> None:
        self._send(status, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", **kw)

    def _error(self, status: int, code: int, kind: str, message: str, **kw: Any) -> None:
        self._json(status, {"ok": False, "code": int(code), "kind": kind, "message": message}, **kw)

    # --- GET ---------------------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802 - tên do BaseHTTPRequestHandler đặt
        path = urlsplit(self.path).path
        if path in self.STATIC_FILES:
            name, ctype = self.STATIC_FILES[path]
            self._send(HTTPStatus.OK, (STATIC / name).read_bytes(), ctype)
        elif path == "/api/info":
            self._json(HTTPStatus.OK, self.app.info())
        elif path == "/api/showcase":
            self._showcase()
        elif path == "/api/overview":
            self._json(HTTPStatus.OK, self.app.overview())
        elif path.startswith("/api/journey/"):
            self._journey(path.rsplit("/", 1)[-1])
        elif path.startswith("/api/sample/"):
            sample = self.app.sample(path.rsplit("/", 1)[-1])
            if sample is None:
                self._error(HTTPStatus.NOT_FOUND, ExitCode.FILE_NOT_FOUND, "not_found", "không có mẫu này trên máy")
            else:
                self._json(HTTPStatus.OK, sample)
        else:
            self._error(HTTPStatus.NOT_FOUND, ExitCode.FILE_NOT_FOUND, "not_found", "không có đường dẫn này")

    def _showcase(self) -> None:
        try:
            self._json(HTTPStatus.OK, self.app.showcase())
        except Exception:  # noqa: BLE001 - lỗi ngoài dự kiến: ghi ra console, không lộ traceback cho trình duyệt
            traceback.print_exc()
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, 1, "internal",
                        "lỗi ngoài dự kiến khi dựng trang demo; xem cửa sổ dòng lệnh đang chạy máy chủ")

    def _journey(self, sid: str) -> None:
        try:
            data = self.app.journey(sid)
        except DemoError as exc:
            status = HTTPStatus.INTERNAL_SERVER_ERROR if exc.code == ExitCode.NO_SCORER else HTTPStatus.BAD_REQUEST
            self._error(status, exc.code, ERROR_KINDS.get(exc.code, "internal"), exc.message)
            return
        except Exception:  # noqa: BLE001 - lỗi ngoài dự kiến: ghi ra console, không lộ traceback cho trình duyệt
            traceback.print_exc()
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, 1, "internal",
                        "lỗi ngoài dự kiến khi chạy trang toàn trình; xem cửa sổ dòng lệnh đang chạy máy chủ")
            return
        if data is None:
            self._error(HTTPStatus.NOT_FOUND, ExitCode.FILE_NOT_FOUND, "not_found", "không có mẫu này cho trang toàn trình")
        else:
            self._json(HTTPStatus.OK, data)

    def do_HEAD(self) -> None:  # noqa: N802
        self.do_GET()

    # --- POST --------------------------------------------------------------------
    def do_POST(self) -> None:  # noqa: N802
        route = {"/api/analyze": self.app.analyze, "/api/check": self.app.check}.get(urlsplit(self.path).path)
        if route is None:
            self._error(HTTPStatus.NOT_FOUND, ExitCode.FILE_NOT_FOUND, "not_found", "không có đường dẫn này")
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0:
            self._error(HTTPStatus.BAD_REQUEST, ExitCode.USAGE, "bad_request", "thiếu hoặc sai Content-Length",
                        close=True)
            return
        if length > MAX_BODY:
            if length <= DISCARD_LIMIT:              # đọc bỏ để trình duyệt nhận được câu trả lời 413
                remaining = length
                while remaining > 0:
                    chunk = self.rfile.read(min(remaining, 65536))
                    if not chunk:
                        break
                    remaining -= len(chunk)
            self._error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, ExitCode.USAGE, "too_large",
                        "mã quá lớn: tối đa 1 MB", close=True)
            return
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("không phải đối tượng JSON")
        except (UnicodeDecodeError, ValueError):
            self._error(HTTPStatus.BAD_REQUEST, ExitCode.USAGE, "bad_request", "yêu cầu không phải JSON hợp lệ")
            return
        try:
            self._json(HTTPStatus.OK, route(payload))
        except DemoError as exc:
            if exc.code == ExitCode.NO_SCORER:
                self._error(HTTPStatus.INTERNAL_SERVER_ERROR, exc.code, "internal", exc.message)
            else:
                self._error(HTTPStatus.BAD_REQUEST, exc.code, ERROR_KINDS.get(exc.code, "bad_request"), exc.message)
        except Exception:  # noqa: BLE001 - lỗi ngoài dự kiến: ghi ra console, không lộ traceback cho trình duyệt
            traceback.print_exc()
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, 1, "internal",
                        "lỗi ngoài dự kiến khi phân tích; xem cửa sổ dòng lệnh đang chạy máy chủ")


def make_server(host: str, port: int, *, scorer: Scorer, threshold: float, model: dict,
                compiler: Callable = compile_with_d02, root: Path = ROOT, verbose: bool = False) -> ThreadingHTTPServer:
    """Dựng máy chủ (chưa chạy). ``port=0`` để hệ điều hành chọn cổng trống (dùng trong test)."""
    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    server.app = DemoApp(scorer=scorer, threshold=threshold, model=model, compiler=compiler, root=root,  # type: ignore[attr-defined]
                         verbose=verbose)
    return server


def _bind(host: str, port: int, **kw: Any) -> ThreadingHTTPServer:
    """Cổng bận thì thử tiếp tới ``port + 10``."""
    last: OSError | None = None
    for p in range(port, port + PORT_TRIES):
        try:
            return make_server(host, p, **kw)
        except OSError as exc:
            if exc.errno not in (errno.EADDRINUSE, errno.EACCES, 10048, 10013):
                raise
            last = exc
    raise OSError(f"các cổng {port}–{port + PORT_TRIES - 1} đều bận: {last}")


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # console Windows mặc định cp1252: in tiếng Việt sẽ lỗi
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass
    warnings.filterwarnings("ignore", category=FutureWarning)  # torch.jit.script
    parser = argparse.ArgumentParser(prog="python -m sbpvd.demo.webapp",
                                     description="Giao diện web cho demo phát hiện reentrancy ở cấp câu lệnh.")
    parser.add_argument("--checkpoint", help="checkpoint của mô hình (mặc định: checkpoint final của run_full)")
    parser.add_argument("--ensemble", action="store_true",
                        help="dùng bộ gộp 3 mô hình của X-09 (đa số 2/3) thay cho một checkpoint")
    parser.add_argument("--device", default="cpu", help="cpu | cuda")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true", help="không tự mở trình duyệt")
    args = parser.parse_args(argv)
    if args.ensemble and args.checkpoint:
        parser.error("--ensemble và --checkpoint: chỉ dùng một")
    print("Đang nạp mô hình…", flush=True)
    try:
        ckpt = load_ensemble(device=args.device) if args.ensemble else load_scorer(args.checkpoint, device=args.device)
    except DemoError as exc:
        print(f"[LỖI {int(exc.code)}] {exc.message}", file=sys.stderr)
        return int(exc.code)
    device = "GPU" if args.device.startswith("cuda") else "CPU"
    model = {"run_id": ckpt.run_id, "mock": ckpt.is_mock, "checkpoint": _rel(ckpt.path), "device": device,
             "params": ckpt.n_params}
    try:
        server = _bind(args.host, args.port, scorer=ckpt.scorer, threshold=ckpt.threshold, model=model, verbose=True)
    except OSError as exc:
        print(f"[LỖI] không mở được máy chủ: {exc}", file=sys.stderr)
        return 1
    host, port = server.server_address[:2]
    url = f"http://{host}:{port}"
    print(f"Đang chạy tại {url} — Ctrl+C để dừng")
    print(f"Trang demo: {url}/demo · công cụ phát hiện: {url}/ · trang toàn trình: {url}/toan-trinh")
    print(f"Mô hình {ckpt.run_id} · τ = {ckpt.threshold:.4f} · {device}"
          + (" · CHECKPOINT THỬ NGHIỆM (điểm không có ý nghĩa)" if ckpt.is_mock else ""), flush=True)
    def warm() -> None:                      # chấm sẵn ví dụ của trang demo, rồi mẫu 3 của trang toàn trình
        try:
            server.app.showcase()  # type: ignore[attr-defined]
            print(f"Trang demo sẵn sàng: {url}/demo", flush=True)
        except Exception as exc:  # noqa: BLE001 - không chặn công cụ phát hiện
            print(f"[CẢNH BÁO] chưa chạy sẵn được trang demo: {exc}", file=sys.stderr, flush=True)
        try:
            server.app.journey("d3")  # type: ignore[attr-defined]
            print(f"Trang toàn trình sẵn sàng ({len(server.app.bank.models)} mô hình).", flush=True)  # type: ignore[attr-defined]
        except Exception as exc:  # noqa: BLE001 - không chặn công cụ phát hiện
            print(f"[CẢNH BÁO] chưa chạy sẵn được trang toàn trình: {exc}", file=sys.stderr, flush=True)

    threading.Thread(target=warm, daemon=True).start()
    if not args.no_browser:
        webbrowser.open(f"{url}/demo")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Đã dừng.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
