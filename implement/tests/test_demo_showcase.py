"""Test trang demo ``/demo`` (R-06, ``sbpvd.demo.showcase``): công cụ phát hiện chạy thật trên hợp đồng tình huống.

1. Bốn tình huống biên dịch được (solc 0.8.34 đã cài); câu lệnh gọi ra ngoài nằm đúng dòng kịch bản nói, kèm đúng
   loại lời gọi; ``flag`` tính theo ngưỡng được truyền vào (chấm bằng bộ chấm điểm GIẢ).
2. Dữ liệu của trang chỉ có mô hình và tình huống, không có ngưỡng hay số liệu đánh giá; lỗi biên dịch ghi vào kết quả.
3. Bản HTML tĩnh tự chứa; bản tĩnh trong repo khớp mã của bốn tình huống và kết quả kịch bản nói.
4. Máy chủ web: ``/demo``, ``/showcase.*``, ``GET /api/showcase``, ``POST /api/check`` (mã gốc, mã đã sửa, lỗi).
5. Với checkpoint final thật (không có thì bỏ qua): tình huống nào bị báo, dòng nào, đúng như kịch bản demo.

Chạy trong implement/: python -m pytest tests/test_demo_showcase.py
"""

from __future__ import annotations

import json
import shutil
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from sbpvd.demo import journey as J
from sbpvd.demo import showcase as S
from sbpvd.demo import webapp as W
from sbpvd.demo.pipeline import ROOT, DemoError, ExitCode, load_scorer

SAMPLES = ROOT / "demo" / "samples"
CALL_LINES = {"loi": {13: "low-level-call-value"}, "antoan": {}, "quylop": {52: "low-level-call-value"},
              "daugia": {30: "low-level-call-value", 39: "transfer"}}
EXPECTED = {"loi": [13], "antoan": [], "quylop": [52], "daugia": [30]}   # kết quả của checkpoint final (kịch bản)
EX = {e["id"]: e for e in S.EXAMPLES}
FAKE = {"loi": [13], "antoan": [], "quylop": [52], "daugia": [30]}  # bộ chấm giả chỉ báo câu lệnh có token `call`


def fake_scorer(graphs):
    """Điểm giả (không phải mô hình): câu lệnh có token ``call`` được 0,9, câu lệnh khác 0,1."""
    return {(g["graph_id"], n["id"]): (0.9 if "call" in n["ast"]["values"] else 0.1)
            for g in graphs for n in g["nodes"] if not n["virtual"]}


def without_lines(source: str, drop: set[int]) -> str:
    return "\n".join(line for i, line in enumerate(source.split("\n"), 1) if i not in drop)


# ---------------------------------------------------------------------------
# 1. Bốn tình huống
# ---------------------------------------------------------------------------

def test_examples_compile_and_call_lines():
    assert list(EX) == list(CALL_LINES)
    for ex in S.EXAMPLES:
        r = S.run_example(ex["source"], fake_scorer, threshold=0.5, filename=ex["file"])
        assert r["ok"] and r["solc_version"] == "0.8.34" and not r["skipped"], ex["id"]
        assert r["file"] == ex["file"] and f"contract {Path(ex['file']).stem} " in ex["source"], ex["id"]
        calls = {s["start_line"]: s["call"] for s in r["statements"] if s["call"]}
        assert calls == CALL_LINES[ex["id"]], ex["id"]
        assert S.flagged_lines(r) == sorted(s["start_line"] for s in r["statements"] if s["score"] == 0.9)
        assert all(ex[k] for k in ("title", "note", "about"))


def test_flag_follows_threshold():
    r = S.run_example(EX["loi"]["source"], fake_scorer, threshold=0.95)
    assert S.flagged_lines(r) == [] and len(r["statements"]) == 5
    assert S.flagged_lines(None) == []


def test_quylop_is_long_and_has_one_bug():
    r = S.run_example(EX["quylop"]["source"], fake_scorer, threshold=0.5, filename="QuyLop.sol")
    assert len(r["functions"]) == 7 and S.flagged_lines(r) == [52]
    assert EX["quylop"]["note"] == "Hợp đồng dài, 7 hàm"


# ---------------------------------------------------------------------------
# 2. Dữ liệu của trang
# ---------------------------------------------------------------------------

def test_build_showcase_has_no_metrics():
    d = S.build_showcase(run_id="r1", threshold=0.5, mock=False, scorer=fake_scorer)
    assert set(d) == {"model", "examples"} and d["model"] == {"run_id": "r1", "mock": False}
    assert [e["id"] for e in d["examples"]] == list(EX)
    assert {e["id"]: S.flagged_lines(e["result"]) for e in d["examples"]} == FAKE
    text = json.dumps(d, ensure_ascii=False)
    assert "threshold" not in text and "f1" not in text.lower()


def test_build_showcase_keeps_given_results_and_errors():
    def broken(_path):
        raise DemoError(ExitCode.COMPILE_ERROR, "lỗi biên dịch (giả)")
    d = S.build_showcase(run_id="r", threshold=0.5, mock=True, scorer=fake_scorer, compiler=broken,
                         results={"loi": {"ok": True, "statements": []}})
    res = {e["id"]: e["result"] for e in d["examples"]}
    assert res["loi"] == {"ok": True, "statements": []}
    assert res["antoan"] == {"ok": False, "code": int(ExitCode.COMPILE_ERROR), "message": "lỗi biên dịch (giả)"}
    assert S.build_showcase(run_id="r", threshold=0.5, mock=True, scorer=None)["examples"][0]["result"] is None


# ---------------------------------------------------------------------------
# 3. Bản tĩnh
# ---------------------------------------------------------------------------

def test_snapshot_html_is_self_contained():
    html = S.snapshot_html({"model": {"run_id": "x</script><b>y"}})
    assert "window.SNAPSHOT = " in html and "<style>" in html
    assert 'href="/showcase.css"' not in html and 'src="/showcase.js"' not in html
    assert "x</script><b>y" not in html and "x<\\/script><b>y" in html


def test_snapshot_in_repo_matches_examples():
    """Bản tĩnh đã sinh (results/demo/demo-mo-hinh.html) cùng mã với bốn tình huống và đúng kết quả kịch bản nói."""
    html = S.SNAPSHOT_OUT.read_text(encoding="utf-8")
    start = html.index("window.SNAPSHOT = ") + len("window.SNAPSHOT = ")
    snap = json.loads(html[start:html.index(";</script>", start)].replace("<\\/", "</"))
    assert snap["model"]["mock"] is False
    assert [(e["id"], e["source"], e["file"]) for e in snap["examples"]] == [
        (e["id"], e["source"], e["file"]) for e in S.EXAMPLES]
    assert {e["id"]: S.flagged_lines(e["result"]) for e in snap["examples"]} == EXPECTED
    assert (S.STATIC / "showcase.js").read_text(encoding="utf-8") in html


# ---------------------------------------------------------------------------
# 4. Máy chủ web
# ---------------------------------------------------------------------------

def get(url: str) -> tuple[int, dict[str, str], bytes]:
    try:
        with urllib.request.urlopen(url, timeout=120) as res:
            return res.status, dict(res.headers), res.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


def post(url: str, payload: dict) -> tuple[int, dict]:
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as res:
            return res.status, json.loads(res.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    root = tmp_path_factory.mktemp("root")
    shutil.copytree(SAMPLES, root / "demo" / "samples")
    server = W.make_server("127.0.0.1", 0, scorer=fake_scorer, threshold=0.5,
                           model={"run_id": "test", "mock": False, "checkpoint": "x.pt", "device": "CPU"}, root=root)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def test_showcase_page_and_static(base):
    for path, ctype in (("/demo", "text/html"), ("/showcase.css", "text/css"), ("/showcase.js", "text/javascript")):
        status, headers, body = get(base + path)
        assert status == 200 and headers["Content-Type"].startswith(ctype) and body, path


def test_showcase_route(base):
    status, _, body = get(base + "/api/showcase")
    d = json.loads(body)
    assert status == 200 and set(d) == {"model", "examples"}
    assert d["model"] == {"run_id": "test", "mock": False, "device": "CPU"}
    assert {e["id"]: S.flagged_lines(e["result"]) for e in d["examples"]} == FAKE


def test_check_route(base):
    src = EX["loi"]["source"]
    status, r = post(base + "/api/check", {"source": src, "filename": "HeoDat.sol"})
    assert status == 200 and r["ok"] and S.flagged_lines(r) == [13]
    assert [s["call"] for s in r["statements"] if s["flag"]] == ["low-level-call-value"]
    status, r = post(base + "/api/check", {"source": without_lines(src, {13, 14}), "filename": "HeoDat.sol"})
    assert status == 200 and S.flagged_lines(r) == [] and len(r["statements"]) == 3     # kịch bản: xóa dòng 13–14
    status, r = post(base + "/api/check", {"source": src, "filename": "../../x y.sol"})
    assert status == 200 and r["file"] == "xy.sol"


@pytest.mark.parametrize("source, code, kind", [
    ("   ", ExitCode.USAGE, "bad_request"),
    (EX["loi"]["source"].replace("soDu[msg.sender] = 0;", "soDu[msg.sender] = 0"), ExitCode.COMPILE_ERROR,
     "compile_error"),
])
def test_check_errors(base, source, code, kind):
    status, r = post(base + "/api/check", {"source": source})
    assert status == 400 and r["ok"] is False and r["code"] == int(code) and r["kind"] == kind and r["message"]


def test_unknown_post_is_404(base):
    assert post(base + "/api/khong-co", {"source": "x"})[0] == 404


# ---------------------------------------------------------------------------
# 5. Với checkpoint final thật
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not J.final_checkpoints(ROOT), reason="cần checkpoint final (ngoài Git) trong runs/")
def test_real_checkpoint_matches_script():
    """Kịch bản demo nói: tình huống 1 báo dòng 13, 3 báo dòng 52, 4 báo dòng 30 (không báo dòng transfer 39),
    2 không báo gì; ở tình huống 1, xóa dòng 13–14 thì không còn câu lệnh nào bị báo."""
    ckpt = load_scorer(None)
    if ckpt.is_mock:
        pytest.skip("không có checkpoint final")
    d = S.build_showcase(run_id=ckpt.run_id, threshold=ckpt.threshold, mock=False, scorer=ckpt.scorer)
    assert {e["id"]: S.flagged_lines(e["result"]) for e in d["examples"]} == EXPECTED
    edited = S.run_example(without_lines(EX["loi"]["source"], {13, 14}), ckpt.scorer, threshold=ckpt.threshold)
    assert S.flagged_lines(edited) == []
