"""Test máy chủ của giao diện web demo (việc X-06).

Máy chủ chạy trong một luồng nền với bộ chấm điểm GIẢ (như ``tests/test_demo.py``): câu lệnh có token ``call``
hoặc ``transfer`` được 0,9 điểm, câu lệnh khác 0,1. Cần solc 0.8.34 đã cài.

1. Trang và tệp tĩnh; ``/api/info``; ``/api/sample/<id>``.
2. ``/api/analyze``: điểm của mọi câu lệnh (ngưỡng 0), câu lệnh nhiều dòng, hàm bị bỏ qua.
3. Lỗi: phiên bản không hỗ trợ, lỗi biên dịch, không có hàm, JSON hỏng, thân quá 1 MB, tên tệp có đường dẫn.
4. Số liệu trên tập test đọc từ ``registry.csv`` và ``bootstrap.json`` giả.
5. Tiêu chí X-06, với checkpoint final thật (không có thì bỏ qua): 5 mẫu demo qua máy chủ web cho cùng kết quả
   với CLI (``results/demo/`` do ``run_full`` ghi).

Chạy trong implement/: python -m pytest tests/test_demo_webapp.py
"""

from __future__ import annotations

import json
import shutil
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from sbpvd.demo import webapp as W
from sbpvd.demo.pipeline import ROOT, ExitCode

SAMPLES = ROOT / "demo" / "samples"


def fake_scorer(graphs):
    """Điểm giả (không phải mô hình): chỉ để thử máy chủ."""
    return {(g["graph_id"], n["id"]): (0.9 if {"call", "transfer"} & set(n["ast"]["values"]) else 0.1)
            for g in graphs for n in g["nodes"] if not n["virtual"]}


def start(root: Path = ROOT):
    server = W.make_server("127.0.0.1", 0, scorer=fake_scorer, threshold=0.5,
                           model={"run_id": "test", "mock": False, "checkpoint": "x.pt", "device": "CPU"}, root=root)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


@pytest.fixture(scope="module")
def base():
    server, url = start()
    yield url
    server.shutdown()
    server.server_close()


def get(url: str) -> tuple[int, dict[str, str], bytes]:
    try:
        with urllib.request.urlopen(url, timeout=60) as res:
            return res.status, dict(res.headers), res.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


def post(url: str, payload, *, raw: bytes | None = None) -> tuple[int, dict]:
    body = raw if raw is not None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url + "/api/analyze", data=body, method="POST",
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=120) as res:
            return res.status, json.loads(res.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def analyze_source(base: str, source: str, filename: str = "x.sol", sample: str | None = None):
    return post(base, {"source": source, "filename": filename, "sample": sample})


def test_page_and_static_files(base):
    status, headers, body = get(base + "/")
    assert status == 200 and headers["Content-Type"].startswith("text/html")
    assert "Phát hiện reentrancy ở cấp câu lệnh" in body.decode("utf-8")
    for path, ctype in (("/app.js", "text/javascript"), ("/app.css", "text/css")):
        status, headers, body = get(base + path)
        assert status == 200 and headers["Content-Type"] == f"{ctype}; charset=utf-8" and body
    page = (W.STATIC / "index.html").read_text(encoding="utf-8") + (W.STATIC / "app.js").read_text(encoding="utf-8") \
        + (W.STATIC / "app.css").read_text(encoding="utf-8")
    assert "http://" not in page and "https://" not in page   # chạy offline: không tải gì từ mạng
    assert get(base + "/khong-co")[0] == 404


def test_info_lists_model_samples_and_metrics(base):
    status, headers, body = get(base + "/api/info")
    info = json.loads(body.decode("utf-8"))
    assert status == 200 and headers["Cache-Control"] == "no-store"
    assert set(info) == {"model", "samples", "metrics", "bootstrap"}
    assert info["model"]["run_id"] == "test" and info["model"]["threshold"] == 0.5
    samples = {s["id"]: s for s in info["samples"]}
    assert list(samples) == ["d1", "d2", "d3", "d4", "d5"]
    assert all(samples[k]["available"] for k in ("d1", "d2", "d3", "d4"))
    assert all("path" not in s for s in info["samples"])     # không lộ đường dẫn trên máy
    if not samples["d5"]["available"]:
        assert "data/" in samples["d5"]["note"]


def test_sample_returns_source_or_404(base):
    status, _, body = get(base + "/api/sample/d1")
    data = json.loads(body.decode("utf-8"))
    assert status == 200 and data["file"] == "d1_classic_reentrancy.sol"
    assert data["source"] == (SAMPLES / "d1_classic_reentrancy.sol").read_bytes().decode("utf-8")
    assert get(base + "/api/sample/zz")[0] == 404


def test_analyze_returns_every_statement(base):
    source = (SAMPLES / "d1_classic_reentrancy.sol").read_text(encoding="utf-8")
    status, data = analyze_source(base, source, "d1_classic_reentrancy.sol", "d1")
    assert status == 200 and data["ok"] and data["solc_version"] == "0.8.34"
    assert data["threshold"] == 0.5 and data["model"] == {"run_id": "test", "mock": False}
    assert [f["function"] for f in data["functions"]] == ["deposit", "withdraw"]
    assert all("flagged" not in f for f in data["functions"])
    by_line = {s["start_line"]: s["score"] for s in data["statements"]}
    assert by_line[14] == 0.9 and all(v == 0.1 for k, v in by_line.items() if k != 14)
    assert len(data["statements"]) == sum(f["statements"] for f in data["functions"])  # ngưỡng 0: mọi câu lệnh


def test_analyze_edited_code_uses_a_temporary_copy(base):
    source = (SAMPLES / "d1_classic_reentrancy.sol").read_text(encoding="utf-8").replace(
        '(bool ok, ) = msg.sender.call{value: amount}("");\n        require(ok, "send failed");',
        "payable(msg.sender).transfer(amount);")
    status, data = analyze_source(base, source, "d1_classic_reentrancy.sol", "d1")
    assert status == 200 and data["file"] == "d1_classic_reentrancy.sol"
    assert any("transfer(amount)" in s["code"] for s in data["statements"])


def test_multiline_statement_and_skipped_function(base):
    source = (SAMPLES / "d4_multiline_unicode.sol").read_text(encoding="utf-8")
    status, data = analyze_source(base, source, "d4_multiline_unicode.sol", "d4")
    assert status == 200
    multi = [s for s in data["statements"] if s["start_line"] == 20]
    assert multi and multi[0]["end_line"] == 23
    assert {"contract": "IToken", "function": "transfer", "reason": "no_body"} in data["skipped"]


@pytest.mark.parametrize("source, code, kind", [
    ("pragma solidity ^0.3.0;\ncontract A { function f() public {} }\n", ExitCode.UNSUPPORTED_VERSION,
     "unsupported_version"),
    ("pragma solidity ^0.8.0;\ncontract A { function f() public { uint x = ; } }\n", ExitCode.COMPILE_ERROR,
     "compile_error"),
    ("pragma solidity ^0.8.0;\ninterface I { function f() external; }\n", ExitCode.NO_FUNCTIONS, "no_functions"),
])
def test_user_errors_are_400_with_exit_code(base, source, code, kind):
    status, data = analyze_source(base, source)
    assert status == 400 and data == {"ok": False, "code": int(code), "kind": kind, "message": data["message"]}
    assert data["message"] and "Traceback" not in data["message"]


def test_bad_json_too_large_and_unsafe_filename(base, tmp_path, monkeypatch):
    status, data = post(base, None, raw=b"{khong phai json")
    assert status == 400 and data["kind"] == "bad_request"
    status, data = post(base, None, raw=b'"chuoi"')
    assert status == 400 and data["kind"] == "bad_request"
    status, data = post(base, {"source": "x" * (W.MAX_BODY + 10)})
    assert status == 413 and data["kind"] == "too_large"

    made: list[Path] = []
    real_tmp = W.tempfile.TemporaryDirectory

    class Recording(real_tmp):  # ghi lại thư mục tạm để kiểm tra tệp nằm trong đó
        def __enter__(self):
            made.append(Path(super().__enter__()))
            return str(made[-1])

    monkeypatch.setattr(W.tempfile, "TemporaryDirectory", Recording)
    outside = tmp_path / "evil.sol"
    source = (SAMPLES / "d1_classic_reentrancy.sol").read_text(encoding="utf-8")
    status, data = analyze_source(base, source, "../../evil.sol")
    assert status == 200 and data["file"] == "evil.sol"
    assert made and not outside.exists() and not (ROOT / "evil.sol").exists() and not (ROOT.parent / "evil.sol").exists()
    assert not made[-1].exists()   # thư mục tạm đã được xóa


def test_clean_filename():
    assert W.clean_filename("../../evil.sol") == "evil.sol"
    assert W.clean_filename("C:\\x\\My Bank.sol") == "MyBank.sol"
    assert W.clean_filename("contract") == "contract.sol"
    assert W.clean_filename("") == W.clean_filename(None) == W.clean_filename("...") == "contract.sol"
    assert len(W.clean_filename("a" * 200 + ".sol")) <= 80 and W.clean_filename("a" * 200).endswith(".sol")


def test_metrics_and_bootstrap_from_results(tmp_path):
    shutil.copytree(ROOT / "demo" / "samples", tmp_path / "demo" / "samples")
    server, url = start(tmp_path)
    try:
        info = json.loads(get(url + "/api/info")[2].decode("utf-8"))
        assert info["metrics"] is None and info["bootstrap"] is None   # thiếu tệp: ẩn biểu đồ, không lỗi
    finally:
        server.shutdown()
        server.server_close()

    (tmp_path / "results").mkdir()
    header = "run_id,method,seed,split,final,valid,statement_precision,statement_recall,statement_f1,statement_pr_auc\n"
    rows = ["a,ssgnn,0,test,true,true,0.4,0.5,0.5,0.4", "b,ssgnn,1,test,true,true,0.6,0.7,0.6,0.5",
            "c,ssgnn,2,test,true,true,0.5,0.6,0.7,0.6", "d,ssgnn,0,val,true,true,0.9,0.9,0.9,0.9",
            "e,ssgnn,3,test,true,false,0.9,0.9,0.9,0.9", "f,ssgnn,4,test,false,true,0.9,0.9,0.9,0.9",
            "g,b1,,test,true,true,0.1,0.2,0.15,", "h,rq3-gcn,0,test,true,true,0.3,0.3,0.3,0.2",
            "i,lạ,0,test,true,true,0.2,0.2,0.2,"]
    (tmp_path / "results" / "registry.csv").write_text(header + "\n".join(rows) + "\n", encoding="utf-8")
    (tmp_path / "results" / "bootstrap.json").write_text(json.dumps([
        {"base": "ssgnn", "other": "b2", "mean": 0.01, "low": -0.05, "high": 0.08, "subset": "toàn bộ test"},
        {"base": "ssgnn", "other": "b3", "mean": 0.09, "low": 0.008, "high": 0.16, "subset": "toàn bộ test"},
        {"base": "ssgnn", "other": "b0a", "mean": -0.2, "low": -0.3, "high": -0.1, "subset": "toàn bộ test"},
        {"base": "b2", "other": "b3", "mean": 0.0, "low": 0.0, "high": 0.0}]), encoding="utf-8")
    server, url = start(tmp_path)
    try:
        info = json.loads(get(url + "/api/info")[2].decode("utf-8"))
    finally:
        server.shutdown()
        server.server_close()
    metrics = {m["method"]: m for m in info["metrics"]}
    assert list(metrics) == ["ssgnn", "b1", "rq3-gcn", "lạ"]
    ss = metrics["ssgnn"]
    assert ss["n"] == 3 and ss["label"] == "SS-GNN (mô hình của nhóm)" and ss["group"] == "Mô hình học"
    assert ss["f1"] == {"mean": 0.6, "sd": 0.1} and ss["precision"] == {"mean": 0.5, "sd": 0.1}
    assert metrics["b1"]["n"] == 1 and metrics["b1"]["f1"] == {"mean": 0.15, "sd": None} and metrics["b1"]["pr_auc"] is None
    assert metrics["rq3-gcn"]["group"] == "Kịch bản RQ3 (X-01)" and metrics["lạ"]["group"] == "Khác"
    verdicts = {b["other"]: b["verdict"] for b in info["bootstrap"]}
    assert verdicts == {"b2": "chưa đủ bằng chứng", "b3": "SS-GNN tốt hơn", "b0a": "SS-GNN kém hơn"}


def test_real_results_match_report():
    """Số liệu đọc từ ``results/`` của repo khớp bảng kết quả chính (báo cáo phần 4)."""
    metrics = W.read_metrics(ROOT)
    if metrics is None:
        pytest.skip("chưa có results/registry.csv")
    f1 = {m["method"]: m["f1"]["mean"] for m in metrics}
    want = {"ssgnn": 0.5166, "b2": 0.504, "b3": 0.4296, "b0a": 0.1963, "b0b": 0.1754, "b1": 0.1109}
    assert all(abs(f1[k] - v) < 6e-4 for k, v in want.items()), f1
    boot = {b["other"]: b["verdict"] for b in W.read_bootstrap(ROOT)}
    assert boot["b2"] == "chưa đủ bằng chứng" and boot["b3"] == "SS-GNN tốt hơn"


def test_five_samples_match_cli_with_final_checkpoint():
    """Tiêu chí X-06: 5 mẫu demo qua ``DemoApp.analyze`` (đường của trang web) cho đúng các câu lệnh vượt τ, cùng vị trí
    và điểm, như đầu ra CLI ở ``results/demo/``. Cần checkpoint final trong ``runs/`` (ngoài Git)."""
    from sbpvd.demo.pipeline import DemoError, load_scorer
    try:
        ck = load_scorer(None, device="cpu")
    except DemoError as exc:
        pytest.skip(f"chưa có checkpoint final: {exc.message}")
    if ck.is_mock:
        pytest.skip("chỉ có checkpoint thử nghiệm")
    app = W.DemoApp(scorer=ck.scorer, threshold=ck.threshold, model={"run_id": ck.run_id})
    sources = {sid: app.sample(sid) for sid in app.samples}
    if len(sources) != 5 or any(s is None for s in sources.values()):
        pytest.skip("thiếu mã nguồn của mẫu (mẫu d5 lấy từ dữ liệu test, ngoài Git)")
    keys = ("contract", "function", "start_line", "start_col", "end_line", "end_col")

    def key(f):
        return (*(f[k] for k in keys), round(f["score"], 9))

    for sid, s in app.samples.items():
        cli = json.loads(next((ROOT / "results" / "demo").glob(f"{sid}_*.json")).read_text(encoding="utf-8"))
        web = app.analyze({"source": sources[sid]["source"], "sample": sid, "filename": s["file"]})
        assert cli["threshold"] == pytest.approx(ck.threshold, abs=1e-12)
        flagged = sorted(key(f) for f in web["statements"] if f["score"] >= ck.threshold)
        assert flagged == sorted(key(f) for f in cli["findings"]), sid
