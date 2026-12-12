"""Test trang demo mô hình (R-06, ``sbpvd.demo.showcase``).

1. Thẻ mô hình và số đếm trên test đọc từ thư mục run giả (``summary.json``, ``train_log.jsonl``,
   ``metrics-test.json``) và cấu hình final giả; không làm lộ đường dẫn checkpoint tuyệt đối.
2. So sánh, giới hạn, câu chuyện dữ liệu đọc được từ tệp đã có trong repo.
3. Năm ví dụ ``HeoDat`` biên dịch được (solc 0.8.34 đã cài) và câu lệnh gọi ra ngoài nằm đúng dòng mà kịch bản nói
   (chấm bằng bộ chấm điểm GIẢ).
4. Bản HTML tĩnh tự chứa; các đường dẫn ``/demo``, ``/showcase.*``, ``/api/showcase`` của máy chủ web.
5. Với checkpoint final thật (không có thì bỏ qua): ví dụ nào bị báo, ví dụ nào không, đúng như kịch bản demo.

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
from sbpvd.demo.pipeline import ROOT, load_scorer

SAMPLES = ROOT / "demo" / "samples"
CALL_LINE = {"loi": [13], "binhthuong": [], "dasua": [14], "cokhoa": [21], "hamphu": [18]}


def fake_scorer(graphs):
    """Điểm giả (không phải mô hình): câu lệnh có token ``call`` được 0,9, câu lệnh khác 0,1."""
    return {(g["graph_id"], n["id"]): (0.9 if "call" in n["ast"]["values"] else 0.1)
            for g in graphs for n in g["nodes"] if not n["virtual"]}


def fake_run(root: Path, run_id: str = "tune-ssgnn-09-abc") -> Path:
    run = root / "runs" / run_id
    run.mkdir(parents=True)
    (run / "checkpoint.pt").write_bytes(b"x")
    (run / "summary.json").write_text(json.dumps({
        "run_id": run_id, "method": "ssgnn", "seed": 0, "best_epoch": 2, "epochs_run": 3,
        "val": {"f1": 0.6}, "checkpoint_path": "C:/Users/ai-do/runs/checkpoint.pt",
        "data": {"train_graphs": 100, "val_graphs": 20, "train_positives": 7}}), encoding="utf-8")
    (run / "train_log.jsonl").write_text("\n".join(json.dumps(r) for r in (
        {"epoch": 1, "train_loss": 0.5, "val_loss": 0.3, "val_f1": 0.2, "seconds": 10.0},
        {"epoch": 2, "train_loss": 0.2, "val_loss": 0.25, "val_f1": 0.6, "seconds": 11.0},
        {"epoch": 3, "train_loss": 0.1, "val_loss": 0.4, "val_f1": 0.5, "seconds": 12.5})) + "\nkhông phải json\n",
        encoding="utf-8")
    (run / "metrics-test.json").write_text(json.dumps({
        "seed": 0, "statement": {"tp": 3, "fp": 2, "fn": 4, "tn": 91, "precision": 0.6, "recall": 3 / 7, "f1": 0.5,
                                 "support_pos": 7, "support_neg": 93},
        "statement_candidates": {"tp": 3, "fp": 1, "fn": 4, "tn": 12}}), encoding="utf-8")
    (root / "configs" / "experiments").mkdir(parents=True)
    (root / "configs" / "experiments" / "ssgnn.yaml").write_text(
        f"final: true\nselected_from: {run_id}\nparams: 1234\ncandidates: 5\n"
        "config:\n  model:\n    d_h: 16\n    num_layers: 2\n    heads: 4\n", encoding="utf-8")
    (root / "results").mkdir(parents=True)
    (root / "results" / "tolerance-gpu.json").write_text(
        json.dumps({"device_official": "cuda", "gpu_official": "NVIDIA GeForce RTX 5060 Laptop GPU"}), encoding="utf-8")
    return run / "checkpoint.pt"


# ---------------------------------------------------------------------------
# 1. Thẻ mô hình, số đếm trên test
# ---------------------------------------------------------------------------

def test_model_card_from_run_dir(tmp_path):
    ckpt = fake_run(tmp_path)
    m = S.model_card(tmp_path, "runs/tune-ssgnn-09-abc/checkpoint.pt", "tune-ssgnn-09-abc", 0.9)
    assert (m["params"], m["candidates"], m["d_h"], m["num_layers"], m["heads"]) == (1234, 5, 16, 2, 4)
    assert (m["train_graphs"], m["train_positives"], m["best_epoch"], m["epochs_run"]) == (100, 7, 2, 3)
    assert m["train_seconds"] == 33.5 and [r["epoch"] for r in m["log"]] == [1, 2, 3]
    assert m["gpu"] == "NVIDIA GeForce RTX 5060 Laptop GPU" and m["threshold"] == 0.9
    assert "ai-do" not in json.dumps(m)                       # không chép đường dẫn checkpoint tuyệt đối ra trang
    assert S.model_card(tmp_path, ckpt, "tune-ssgnn-09-abc", 0.9)["params"] == 1234     # đường dẫn tuyệt đối cũng được
    other = S.model_card(tmp_path, ckpt, "run-khac", 0.9)     # cấu hình final không phải của run này: bỏ
    assert other["params"] is None and other["train_graphs"] == 100
    empty = S.model_card(tmp_path, "", "mock", 0.5)           # checkpoint thử nghiệm: không đọc thư mục nào
    assert empty["log"] == [] and empty["train_graphs"] is None


def test_heldout_counts(tmp_path):
    fake_run(tmp_path)
    t = S.heldout_counts(tmp_path, "runs/tune-ssgnn-09-abc/checkpoint.pt")
    assert (t["flagged"], t["tp"], t["fn"], t["positives"], t["statements"], t["candidates"]) == (5, 3, 4, 7, 100, 20)
    assert S.heldout_counts(tmp_path, "runs/khong-co/checkpoint.pt") is None


# ---------------------------------------------------------------------------
# 2. Số liệu đọc từ repo
# ---------------------------------------------------------------------------

def test_repo_numbers():
    c = S.comparison(ROOT)
    assert [m["method"] for m in c["metrics"]] == list(S.COMPARE)
    assert all(0 < m["f1"] < 1 and m["label"] == S.COMPARE_LABELS[m["method"]] for m in c["metrics"])
    assert {b["other"] for b in c["bootstrap"]} <= set(S.COMPARE) and c["bootstrap"]
    lim = S.limits(ROOT)
    assert lim["audit"]["n"] > 0 and 0 <= lim["audit"]["exploitable"] <= lim["audit"]["n"]
    assert 0 < lim["errors"]["context"] <= lim["errors"]["n"]
    d = S.data_story(ROOT)
    assert d["functions"] > d["dedup"] > d["locked"] > 0


# ---------------------------------------------------------------------------
# 3. Năm ví dụ
# ---------------------------------------------------------------------------

def test_examples_compile_and_call_lines():
    assert [e["id"] for e in S.EXAMPLES] == list(CALL_LINE)
    for ex in S.EXAMPLES:
        r = S.run_example(ex["source"], fake_scorer)
        assert r["ok"] and r["solc_version"] == "0.8.34" and not r["skipped"], ex["id"]
        calls = sorted(s["start_line"] for s in r["statements"] if s["score"] == 0.9)
        assert calls == CALL_LINE[ex["id"]], ex["id"]
        assert ex["see"] and ex["note"] and "HeoDat" in ex["source"]


# ---------------------------------------------------------------------------
# 4. Bản tĩnh, máy chủ web
# ---------------------------------------------------------------------------

def test_snapshot_html_is_self_contained():
    html = S.snapshot_html({"model": {"run_id": "x</script><b>y"}})
    assert "window.SNAPSHOT = " in html and "<style>" in html
    assert 'href="/showcase.css"' not in html and 'src="/showcase.js"' not in html
    assert "x</script><b>y" not in html and "x<\\/script><b>y" in html


def get(url: str) -> tuple[int, dict[str, str], bytes]:
    try:
        with urllib.request.urlopen(url, timeout=120) as res:
            return res.status, dict(res.headers), res.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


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
    assert status == 200 and set(d) == {"model", "data", "test", "compare", "limits", "examples"}
    assert d["model"]["run_id"] == "test" and d["model"]["device"] == "CPU" and d["test"] is None
    ex = {e["id"]: e for e in d["examples"]}
    assert list(ex) == list(CALL_LINE)
    hits = sorted(s["start_line"] for s in ex["loi"]["result"]["statements"] if s["score"] >= 0.5)
    assert hits == [13]


# ---------------------------------------------------------------------------
# 5. Với checkpoint final thật
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not J.final_checkpoints(ROOT), reason="cần checkpoint final (ngoài Git) trong runs/")
def test_real_checkpoint_matches_script():
    """Kịch bản demo nói: ví dụ 1, 3, 4 bị báo đúng dòng gửi tiền; ví dụ 2 và 5 không bị báo."""
    ckpt = load_scorer(None)
    if ckpt.is_mock:
        pytest.skip("không có checkpoint final")
    d = S.build_showcase(ROOT, checkpoint=ckpt.path, run_id=ckpt.run_id, threshold=ckpt.threshold, mock=False,
                         scorer=ckpt.scorer)
    flagged = {e["id"]: [s["start_line"] for s in e["result"]["statements"] if s["score"] >= ckpt.threshold]
               for e in d["examples"]}
    assert flagged == {"loi": [13], "binhthuong": [], "dasua": [14], "cokhoa": [21], "hamphu": []}
    assert d["model"]["params"] and d["model"]["log"] and d["test"]["flagged"] == d["test"]["tp"] + d["test"]["fp"]
