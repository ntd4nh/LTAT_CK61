"""Test cho kiểm tra nhãn bằng tay (D-07, D-09): lấy mẫu, kiểm tra lượt chấm, khóa, số liệu, ràng buộc không rò rỉ."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from sbpvd.data import audit as A

ROOT = Path(__file__).resolve().parents[1]


def _graph(gid: str, labels: list[tuple[int, str | None]], file_path: str = "src.sol") -> dict:
    nodes = [{"id": 0, "kind": "ENTRY", "virtual": True, "span": None, "label": 0, "call_kind": None}]
    for i, (label, kind) in enumerate(labels, start=1):
        nodes.append({"id": i, "kind": "ExpressionStatement", "virtual": False, "label": label, "call_kind": kind,
                      "span": {"start_line": i + 1, "end_line": i + 1}})
    return {"graph_id": gid, "sample_id": gid, "file_path": file_path, "solc_version": "0.8.34", "contract": "C",
            "function": f"f_{gid}", "function_src": "0:60:0", "nodes": nodes, "edges": []}


def test_strata_and_draw_are_deterministic():
    graphs = [_graph(f"g{i}", [(1, "external-call"), (0, "send"), (0, None)]) for i in range(10)]
    cands = A.candidates(graphs)
    assert len(cands["duong"]) == 10 and len(cands["neutral"]) == 10  # câu lệnh nhãn 0 không có lời gọi bị bỏ
    a, b = A.draw(cands, 4, seed=1), A.draw(cands, 4, seed=1)
    assert a == b and sum(s == "duong" for s, *_ in a) == 4 and len(set(a)) == 8
    assert A.draw(cands, 4, seed=2) != a
    with pytest.raises(A.AuditError):
        A.draw(cands, 11)


def _items(n: int = 4) -> list[dict]:
    return [{"item_id": f"A{i:03d}", "stratum": "duong" if i % 2 else "neutral"} for i in range(1, n + 1)]


def _rows(codes: list[str], who: str = "AI-1", conf: str = "chac") -> list[dict]:
    return [{"item_id": f"A{i:03d}", "ket_qua": c, "do_tin_cay": conf, "ghi_chu": "" if conf == "chac" else "lý do",
             "nguoi_cham": who} for i, c in enumerate(codes, start=1)]


def test_check_audit_catches_protocol_violations():
    items = _items()
    ok = _rows(["dung", "dung", "khong_khai_thac", "nghi_lo_hong"])
    assert A.check_audit(ok, items) == []
    bad = _rows(["dung", "khong_khai_thac", "nghi_lo_hong", "dung"])  # A002 neutral, A003 duong: mã sai tầng
    issues = A.check_audit(bad, items)
    assert any("A002" in i for i in issues) and any("A003" in i for i in issues)
    missing = ok[:3]
    assert any("A004: chưa chấm" in i for i in A.check_audit(missing, items))
    unsure = _rows(["dung"] * 4, conf="khong_chac")
    unsure[0]["ghi_chu"] = ""
    assert A.check_audit(unsure, items) == ["A001: không chắc nhưng thiếu ghi_chu"]
    nobody = _rows(["dung"] * 4, who="")
    assert len(A.check_audit(nobody, items)) == 4


def test_lock_detects_changes_after_locking(tmp_path):
    p = tmp_path / "audit_1.csv"
    A.write_csv(p, _rows(["dung"] * 4), A.AUDIT_COLUMNS)
    lock = A.make_lock(p)
    A.verify_lock(p, lock)
    A.write_csv(p, _rows(["dung", "dung", "dung", "nghi_lo_hong"]), A.AUDIT_COLUMNS)
    with pytest.raises(A.AuditError, match="bị sửa"):
        A.verify_lock(p, lock)


def test_wilson_and_kappa_known_values():
    lo, hi = A.wilson(0, 10)
    assert lo == 0 and math.isclose(hi, 0.2775, abs_tol=1e-4)
    lo, hi = A.wilson(75, 75)
    assert hi == 1 and math.isclose(lo, 0.9513, abs_tol=1e-4)
    # Ví dụ chuẩn: 50 mục, p_o = 0,7, p_e = 0,5 → κ = 0,4
    a = ["y"] * 25 + ["n"] * 25
    b = ["y"] * 20 + ["n"] * 5 + ["y"] * 10 + ["n"] * 15
    assert math.isclose(A.cohen_kappa(a, b), (0.7 - 0.5) / 0.5)
    assert A.cohen_kappa(["dung"] * 5, ["dung"] * 5) is None  # p_e = 1: không xác định
    assert A.cohen_kappa(["a", "b"], ["a", "b"]) == 1.0


def test_manual_label_mapping():
    assert A.manual_label("duong", "dung") == 1
    assert A.manual_label("duong", "khong_khai_thac") == 0 and A.manual_label("duong", "khong_lien_quan") == 0
    assert A.manual_label("neutral", "dung") == 0 and A.manual_label("neutral", "nghi_lo_hong") == 1
    assert A.manual_label("duong", "loi_anh_xa") is None and A.manual_label("neutral", "loi_anh_xa") is None


def test_end_to_end_sample_lock_agree_report(tmp_path):
    src = "contract C {\n  function f() public {\n    a.call();\n    b.send(1);\n    x = 1;\n  }\n}\n"
    (tmp_path / "src.sol").write_text(src, encoding="utf-8")
    graphs = [_graph(f"g{i}", [(1, "external-call"), (0, "send"), (0, None)]) for i in range(6)]
    gpath = tmp_path / "test.jsonl"
    gpath.write_text("".join(json.dumps(g) + "\n" for g in graphs), encoding="utf-8")
    samples = tmp_path / "samples.jsonl"
    samples.write_text("".join(json.dumps({"sample_id": g["sample_id"], "variant": "stripped",
                                           "neutral_source": None, "sbp": []}) + "\n" for g in graphs),
                       encoding="utf-8")
    out = tmp_path / "audit"
    info = A.run_sample(gpath, out, n=3, seed=5, sample_files=[samples], base=tmp_path)
    assert info["population"] == {"duong": 6, "neutral": 6}
    items = A.read_csv(out / "items.csv")
    assert len(items) == 6 and (out / "sheets" / "A001.md").exists()
    sheet = (out / "sheets" / "A001.md").read_text(encoding="utf-8")
    assert ">>" in sheet and "Nhãn tự động" in sheet and "dự đoán" not in sheet

    def codes(flip: bool) -> list[dict]:
        rows = []
        for it in items:
            code = "dung"
            if flip and it["stratum"] == "neutral" and not rows:
                code = "nghi_lo_hong"
            rows.append({"item_id": it["item_id"], "ket_qua": code, "do_tin_cay": "chac", "ghi_chu": "",
                         "nguoi_cham": "AI-2" if flip else "AI-1"})
        return rows

    A.write_csv(out / "audit_1.csv", codes(False), A.AUDIT_COLUMNS)
    (out / "audit_1.lock.json").write_text(json.dumps(A.make_lock(out / "audit_1.csv")), encoding="utf-8")
    A.write_csv(out / "audit_2.csv", codes(True), A.AUDIT_COLUMNS)
    dis = A.disagreements(A.read_csv(out / "audit_1.csv"), A.read_csv(out / "audit_2.csv"), items)
    with pytest.raises(A.AuditError, match="chưa phân xử"):
        A.run_report(out, tmp_path / "label-audit.csv", tmp_path / "label-audit.md")
    A.write_csv(out / "adjudication.csv", [{"item_id": d["item_id"], "ket_qua": "dung", "ly_do": "CEI",
                                            "nguoi_phan_xu": "AI-3"} for d in dis], A.ADJ_COLUMNS)
    summary = A.run_report(out, tmp_path / "label-audit.csv", tmp_path / "label-audit.md")
    assert summary["strata"]["duong"]["rate"] == 1.0 and summary["disagreements"] == len(dis)
    final = A.read_csv(tmp_path / "label-audit.csv")
    assert {r["manual_label"] for r in final if r["stratum"] == "duong"} == {"1"}
    assert "tác tử AI" in (tmp_path / "label-audit.md").read_text(encoding="utf-8")


def test_sheet_reads_function_from_imported_file(tmp_path):
    """Hàm nằm trong tệp được import (A056, A116 của lần lấy mẫu đầu): phiếu phải hiện mã của tệp chứa hàm, vì
    ``span`` tính trên tệp đó chứ không phải ``file_path`` (tệp chính của đơn vị)."""
    lib = "pragma solidity ^0.8.0;\ncontract Lib {\n  uint x;\n  function pay() public {\n    a.call();\n  }\n}\n"
    unit = tmp_path / "u"
    unit.mkdir()
    (unit / "Lib.sol").write_text(lib, encoding="utf-8")
    (unit / "Main.sol").write_text('pragma solidity ^0.8.0;\nimport "./Lib.sol";\ncontract Main is Lib {\n'
                                   '  function g() public {\n    x = 1;\n  }\n}\n', encoding="utf-8")
    start = lib.index("function pay")
    graph = _graph("g", [(0, "low-level-call")], file_path="u/Main.sol")
    graph["function_src"] = f"{start}:{lib.index('  }') + 3 - start}:0"   # chỉ số 0 = Lib.sol (sắp theo tên)
    item = {"item_id": "A001", "stratum": "neutral", "file_path": "u/Main.sol", "solc_version": "0.8.34",
            "contract": "Lib", "function": "pay", "start_line": 5, "end_line": 5, "node_kind": "ExpressionStatement",
            "auto_label": 0, "call_kind": "low-level-call", "variant": "original_unguarded", "neutral_source": "",
            "sbp": "", "original_file": ""}
    text = A.sheet(item, graph, base=tmp_path)
    assert ">>     5 |     a.call();" in text and "x = 1" not in text
    assert "tệp được import `Lib.sol` (`u/Lib.sol`)" in text


def test_training_code_never_reads_audit_results():
    """Kết quả kiểm tra nhãn không được dùng để chọn siêu tham số hay ngưỡng (giao thức mục 6)."""
    for path in (ROOT / "src" / "sbpvd" / "train").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "audit" not in text.lower(), path
