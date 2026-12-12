"""Test trang toàn trình của demo (R-06, ``sbpvd.demo.journey``).

1. Đọc số liệu: dòng ``**Tổng**`` của báo cáo Markdown, bảng khóa–giá trị, bảng trạng thái việc, phân loại lỗi E-05,
   checkpoint final trong registry (tệp giả trong thư mục tạm).
2. Bản HTML tĩnh: nhúng CSS, JS và dữ liệu; không để chuỗi ``</script>`` trong dữ liệu đóng thẻ sớm.
3. Bước dữ liệu trên mẫu 3 chạy đúng D-03 → D-04 → D-05 → G-04: nhận khóa ``nonReentrant``, gỡ, so AST, gán nhãn
   (cần solc 0.8.34 đã cài, như ``tests/test_demo.py``).
4. ``build_journey`` với bộ chấm điểm GIẢ, và các đường dẫn ``/toan-trinh``, ``/api/overview``, ``/api/journey/<id>``
   của máy chủ web (thư mục gốc tạm, không có checkpoint thật).
5. Với checkpoint final thật (không có thì bỏ qua): điểm SS-GNN của mẫu 3 khớp ``results/demo/`` do ``run_full`` ghi.

Chạy trong implement/: python -m pytest tests/test_demo_journey.py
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
from sbpvd.demo import webapp as W
from sbpvd.demo.pipeline import ROOT, Checkpoint

SAMPLES = ROOT / "demo" / "samples"
D3 = SAMPLES / "d3_nonreentrant_guard.sol"


def fake_scorer(graphs):
    """Điểm giả (không phải mô hình): câu lệnh có token ``call`` được 0,9, câu lệnh khác 0,1."""
    return {(g["graph_id"], n["id"]): (0.9 if "call" in n["ast"]["values"] else 0.1)
            for g in graphs for n in g["nodes"] if not n["virtual"]}


def fake_bank(root: Path) -> J.ModelBank:
    return J.ModelBank(root, primary=Checkpoint(Path("x.pt"), fake_scorer, 0.5, "test", False))


# ---------------------------------------------------------------------------
# 1. Đọc số liệu
# ---------------------------------------------------------------------------

def test_total_row_and_key_value(tmp_path):
    md = tmp_path / "r.md"
    md.write_text("Văn bản\n\n| Nguồn | Tệp | Tệp ok | Tỷ lệ | Tệp |\n| --- | --- | --- | --- | --- |\n"
                  "| a | 1 | 1 | 100% | 7 |\n| **Tổng** | 1.234 | 1200 | 97.3% | 9 |\n\n"
                  "| Chỉ số | Giá trị |\n| --- | --- |\n| Đồ thị xuất ra | 1.101.072 (100,00%) |\n", encoding="utf-8")
    pairs = J.total_row(md)
    assert J._pick(pairs, "Tệp") == 1234 and J._pick(pairs, "Tệp ok") == 1200
    assert J._pick(pairs, "Tệp", nth=1) == 9 and J._pick(pairs, "Không có") is None
    assert J._kv(md, "Đồ thị xuất ra") == 1101072 and J._kv(md, "Khác") is None
    assert J.total_row(tmp_path / "khong-co.md") is None


def test_funnel_from_repo_reports():
    """Mọi bước của phễu dữ liệu đọc được từ báo cáo sinh tự động đã có trong repo, theo đúng thứ tự việc."""
    f = J.data_funnel(ROOT)
    assert [s["code"] for s in f["steps"]] == ["D-01", "D-02", "D-03", "D-03", "D-04", "D-05", "G-04", "D-06"]
    assert all(isinstance(s["value"], int) and s["value"] > 0 for s in f["steps"])
    assert set(f["splits"]) == {"train", "val", "test"}


def test_task_map(tmp_path):
    (tmp_path / "plan").mkdir()
    (tmp_path / "plan" / "trang-thai-cong-viec.md").write_text(
        "| Mã | Việc | Cần xong trước | Đợt | Trạng thái | Báo cáo |\n| --- | --- | --- | --- | --- | --- |\n"
        "| D-01 | Thu thập | — | 1 | ✅ Xong | [D-01](x) |\n| R-06 | Ghép slide | R-01 | 10 | 🟩 Sẵn sàng | x |\n"
        "| 12 | D-01 | ghi chú nhật ký | Danh | x | y |\n", encoding="utf-8")
    got = J.task_map(tmp_path / "implement")
    assert got == [{"code": "D-01", "name": "Thu thập", "status": "✅ Xong"},
                   {"code": "R-06", "name": "Ghép slide", "status": "🟩 Sẵn sàng"}]


def test_error_causes(tmp_path):
    p = tmp_path / "results" / "analysis"
    p.mkdir(parents=True)
    (p / "error-causes.csv").write_text(
        "item_id,method,kind,cause,nguoi_phan_loai\nE1,ssgnn,FP,thieu_ngu_canh,AI\nE2,ssgnn,FN,nhieu_nhan,AI\n"
        "E3,b0b,FP,thieu_ngu_canh,AI\n", encoding="utf-8")
    got = J.error_causes(tmp_path)
    assert got["n"] == 3 and got["graders"] == ["AI"]
    assert [(c["cause"], c["n"]) for c in got["causes"]] == [("thieu_ngu_canh", 2), ("nhieu_nhan", 1)]
    assert {"method": "ssgnn", "kind": "FN", "cause": "nhieu_nhan", "n": 1} in got["by"]
    assert J.error_causes(tmp_path / "khong-co") is None


def test_final_checkpoints(tmp_path):
    (tmp_path / "results").mkdir()
    (tmp_path / "runs" / "a").mkdir(parents=True)
    (tmp_path / "runs" / "a" / "checkpoint.pt").write_bytes(b"x")
    cols = "run_id,method,split,final,valid,seed,checkpoint_path\n"
    rows = ["ra,ssgnn,test,true,true,0,runs/a/checkpoint.pt",      # lấy
            "rb,b2,test,true,true,0,runs/b/checkpoint.pt",         # checkpoint không có trên máy: bỏ
            "rc,b3,test,true,true,1,runs/a/checkpoint.pt",         # seed khác 0: bỏ
            "rd,b3,val,false,true,0,runs/a/checkpoint.pt"]         # không phải dòng test final: bỏ
    (tmp_path / "results" / "registry.csv").write_text(cols + "\n".join(rows) + "\n", encoding="utf-8")
    got = J.final_checkpoints(tmp_path)
    assert [(e["method"], e["run_id"]) for e in got] == [("ssgnn", "ra")]
    assert J.final_checkpoints(tmp_path / "khong-co") == []


# ---------------------------------------------------------------------------
# 2. Bản HTML tĩnh
# ---------------------------------------------------------------------------

def test_snapshot_html_is_self_contained():
    html = J.snapshot_html({"d3": {"source": "x</script><b>y"}}, {"funnel": {}})
    assert "window.SNAPSHOT = " in html and "<style>" in html
    assert '<link rel="stylesheet" href="/journey.css">' not in html and 'src="/journey.js"' not in html
    assert "x</script><b>y" not in html and "x<\\/script><b>y" in html


# ---------------------------------------------------------------------------
# 3. Bước dữ liệu trên mẫu 3
# ---------------------------------------------------------------------------

def test_data_steps_on_guarded_sample():
    d = J.run_data_steps(D3.read_bytes(), D3.name)
    assert d["solc_version"] == "0.8.34"
    hits = [h for h in d["hits"] if h["accepted"]]
    assert [(h["type"], h["name"], h["function"]) for h in hits] == [("R1a", "nonReentrant", "withdraw")]
    (v,) = d["variants"]
    assert v["status"] == "ok" and [r["text"].strip() for r in v["removed"]] == ["nonReentrant"]
    assert "function withdraw(uint256 amount) external {" in v["source"]
    by_fn = {s["function"]: s for s in d["samples"]}
    assert by_fn["withdraw"]["variant"] == "stripped" and by_fn["withdraw"]["positives"] == 1
    assert by_fn["deposit"]["variant"] == "original_unguarded" and by_fn["deposit"]["positives"] == 0
    assert all(s["graph_ok"] for s in d["samples"])


def test_build_journey_with_fake_scorer(tmp_path):
    j = J.build_journey(D3.read_bytes(), D3.name, fake_bank(tmp_path))
    assert [m["method"] for m in j["models"]] == ["ssgnn"] and "scorer" not in j["models"][0]
    fns = {f["function"]: f for f in j["functions"]}
    assert list(fns) == ["deposit", "withdraw"]
    real = [n for n in fns["withdraw"]["nodes"] if not n["virtual"]]
    labelled = [n["span"]["start_line"] for n in real if n["label"] == 1]
    assert labelled == [23]                                   # nhãn của D-05 gắn đúng nút trên đồ thị mã gốc
    assert {n["span"]["start_line"]: n["scores"]["ssgnn"] for n in real}[23] == 0.9
    assert all(n["stmt_type"] and n["ast"]["types"] for n in real)
    assert fns["withdraw"]["nodes"][0]["kind"] == "ENTRY" and "_labels" not in j["data"]


# ---------------------------------------------------------------------------
# 4. Máy chủ web
# ---------------------------------------------------------------------------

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


def test_journey_page_and_static(base):
    for path, ctype in (("/toan-trinh", "text/html"), ("/journey.css", "text/css"), ("/journey.js", "text/javascript")):
        status, headers, body = get(base + path)
        assert status == 200 and headers["Content-Type"].startswith(ctype) and body, path


def test_overview_route(base):
    status, _, body = get(base + "/api/overview")
    data = json.loads(body)
    assert status == 200
    assert set(data) == {"funnel", "metrics", "bootstrap", "x01", "errors", "repro", "tasks"}


def test_journey_route(base):
    status, _, body = get(base + "/api/journey/d3")
    j = json.loads(body)
    assert status == 200 and j["file"] == D3.name and j["models"][0]["run_id"] == "test"
    assert j["data"]["variants"][0]["status"] == "ok"
    for sid in ("d5", "zz"):                                  # mẫu của tác giả và mẫu không có: không phục vụ
        status, _, body = get(base + f"/api/journey/{sid}")
        assert status == 404 and json.loads(body)["kind"] == "not_found", sid


# ---------------------------------------------------------------------------
# 5. Với checkpoint final thật
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not J.final_checkpoints(ROOT), reason="cần checkpoint final (ngoài Git) trong runs/")
def test_real_checkpoints_match_demo_outputs():
    j = J.build_journey(D3.read_bytes(), D3.name, J.ModelBank(ROOT))
    assert j["models"][0]["method"] == "ssgnn"
    want = json.loads((ROOT / "results" / "demo" / "d3_nonreentrant_guard.json").read_text(encoding="utf-8"))
    got = [(f["function"], n["span"]["start_line"], round(n["scores"]["ssgnn"], 4))
           for f in j["functions"] for n in f["nodes"] if not n["virtual"]
           and n["scores"]["ssgnn"] >= j["models"][0]["threshold"]]
    assert got == [(w["function"], w["start_line"], w["score"]) for w in want["findings"]]
