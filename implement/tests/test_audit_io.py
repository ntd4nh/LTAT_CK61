"""Chấm tay nhãn tràn số của X-04 (sbpvd.data.audit_io): lấy mẫu, phiếu, kiểm tra lượt chấm, tổng hợp."""

import json
from pathlib import Path

import pytest

from sbpvd.data import audit as A
from sbpvd.data import audit_io as AIO

RAW = """pragma solidity ^0.5.0;
contract T {
    uint total;
    function plain(uint a, uint b) public {
        total = a + b;
        total = total * 2;
    }
}
"""
STRIPPED = """pragma solidity ^0.5.0;
contract S {
    uint total;
    function add(uint a) public {
        total = (total + a);
    }
}
"""


def _span(text: str, line: int) -> dict:
    return {"start_line": line, "start_col": 1, "end_line": line, "end_col": 2}


def _fn_src(text: str, name: str, index: int) -> str:
    data = text.encode("utf-8")
    start = data.index(f"function {name}".encode())
    end = data.index(b"\n    }\n", start) + len(b"\n    }")
    return f"{start}:{end - start}:{index}"


def _world(tmp_path: Path) -> tuple[Path, Path, list[Path]]:
    base = tmp_path
    raw = base / "data" / "raw" / "sbp_dataset" / "0xabc" / "T.sol"
    raw.parent.mkdir(parents=True)
    raw.write_text(RAW, encoding="utf-8")
    var = base / "data" / "io" / "variants" / "files" / "v1" / "S.sol"
    var.parent.mkdir(parents=True)
    var.write_text(STRIPPED, encoding="utf-8")
    node = lambda i, label, ops, line: {"id": i, "virtual": False, "label": label, "arith_ops": ops,  # noqa: E731
                                        "kind": "ExpressionStatement", "span": _span("", line)}
    ends = [{"id": 0, "virtual": True, "label": 0, "arith_ops": [], "kind": "ENTRY", "span": None}]
    g_orig = {"schema_version": "graph-v2", "vulnerability": "integer-overflow", "graph_id": "g-orig",
              "sample_id": "s-orig", "file_path": "data/raw/sbp_dataset/0xmain/Main.sol", "solc_version": "0.5.17",
              "contract": "T", "function": "plain", "function_src": _fn_src(RAW, "plain", 1),
              "nodes": ends + [node(1, 0, ["+"], 5), node(2, 0, ["*"], 6)], "edges": []}
    g_strip = {"schema_version": "graph-v2", "vulnerability": "integer-overflow", "graph_id": "g-strip",
               "sample_id": "s-strip", "file_path": "data/io/variants/files/v1/S.sol", "solc_version": "0.5.17",
               "contract": "S", "function": "add", "function_src": _fn_src(STRIPPED, "add", 0),
               "nodes": ends + [node(1, 1, ["+"], 5)], "edges": []}
    graphs = base / "test.jsonl"
    graphs.write_text("".join(json.dumps(g) + "\n" for g in (g_orig, g_strip)), encoding="utf-8")
    samples = base / "samples.jsonl"
    samples.write_text(
        json.dumps({"sample_id": "s-orig", "variant": "original_unguarded", "source_dataset": "sbp_dataset",
                    "source_ref": "0xabc/T.sol", "neutral_source": "contract_without_safemath", "sbp": []}) + "\n"
        + json.dumps({"sample_id": "s-strip", "variant": "stripped", "source_dataset": "sbp_dataset",
                      "source_ref": "0xabc/S.sol", "neutral_source": None,
                      "sbp": [{"type": "R2", "name": "SafeMath.add", "pattern": "add"}]}) + "\n", encoding="utf-8")
    return base, graphs, [samples]


def test_strata_follow_label_and_arith_ops():
    assert AIO.stratum_of({"virtual": False, "label": 1, "arith_ops": ["+"]}) == "duong"
    assert AIO.stratum_of({"virtual": False, "label": 0, "arith_ops": ["-"]}) == "ung_vien"
    assert AIO.stratum_of({"virtual": False, "label": 0, "arith_ops": []}) is None
    assert AIO.stratum_of({"virtual": True, "label": 0, "arith_ops": []}) is None
    with pytest.raises(A.AuditError, match="tràn số"):
        AIO.candidates([{"graph_id": "x", "vulnerability": None, "nodes": []}])


def test_sample_writes_sheets_from_the_file_that_holds_the_function(tmp_path):
    base, graphs, samples = _world(tmp_path)
    out = tmp_path / "audit-io"
    info = AIO.run_sample(graphs, out, n=1, seed=3, sample_files=samples, base=base)
    assert info["population"] == {"duong": 1, "ung_vien": 2} and info["strata_in_items"] == {"duong": 1, "ung_vien": 1}
    items = {it["stratum"]: it for it in A.read_csv(out / "items.csv")}
    assert items["duong"]["code_file"] == "data/io/variants/files/v1/S.sol"
    assert items["duong"]["original_file"] == "data/raw/sbp_dataset/0xabc/S.sol"
    # mẫu gốc: file_path là tệp chính của đơn vị, hàm nằm ở tệp source_ref
    assert items["ung_vien"]["code_file"] == "data/raw/sbp_dataset/0xabc/T.sol"
    strip_sheet = (out / "sheets" / f"{items['duong']['item_id']}.md").read_text(encoding="utf-8")
    assert ">>     5 |         total = (total + a);" in strip_sheet and "`SafeMath.add` × 1" in strip_sheet
    orig_sheet = (out / "sheets" / f"{items['ung_vien']['item_id']}.md").read_text(encoding="utf-8")
    marked = [line for line in orig_sheet.splitlines() if line.startswith(">>")]
    assert len(marked) == 1 and ("total = a + b;" in marked[0] or "total = total * 2;" in marked[0])
    assert [r["item_id"] for r in A.read_csv(out / "audit_template.csv")] == sorted(items[s]["item_id"] for s in items)
    again = tmp_path / "again"
    AIO.run_sample(graphs, again, n=1, seed=3, sample_files=samples, base=base)
    assert (again / "items.csv").read_bytes() == (out / "items.csv").read_bytes()  # seed cố định → cùng mẫu


def _rows(items, code_of, rater="Người A", conf="chac", note=""):
    return [{"item_id": it["item_id"], "ket_qua": code_of(it), "do_tin_cay": conf, "ghi_chu": note,
             "nguoi_cham": rater} for it in items]


def test_check_rejects_missing_items_bad_codes_and_unexplained_doubt():
    items = [{"item_id": "T001", "stratum": "duong"}, {"item_id": "T002", "stratum": "ung_vien"}]
    good = _rows(items, lambda it: "co_the_tran")
    assert AIO.check_audit(good, items) == []
    assert any("chưa chấm" in x for x in AIO.check_audit(good[:1], items))
    bad = [{**good[0], "ket_qua": "dung"}, {**good[1], "do_tin_cay": "khong_chac"}]
    issues = AIO.check_audit(bad, items)
    assert any("ket_qua 'dung'" in x for x in issues) and any("thiếu ghi_chu" in x for x in issues)
    assert any("thiếu nguoi_cham" in x for x in AIO.check_audit([{**good[0], "nguoi_cham": ""}, good[1]], items))


def test_report_uses_agreement_then_adjudication_and_refuses_edited_round_one(tmp_path):
    d = tmp_path / "audit-io"
    d.mkdir()
    items = [{"item_id": f"T{i:03d}", "stratum": "duong" if i % 2 else "ung_vien", "graph_id": f"g{i}",
              "node_id": "1", "auto_label": "1" if i % 2 else "0"} for i in range(1, 5)]
    A.write_csv(d / "items.csv", items, AIO.ITEM_COLUMNS)
    (d / "sample.json").write_text(json.dumps({"seed": 1, "n_per_stratum": 2, "population": {"duong": 9, "ung_vien": 9},
                                               "graphs": "test.jsonl", "graphs_sha256": "0" * 64}), encoding="utf-8")
    a1 = _rows(items, lambda it: "co_the_tran" if it["stratum"] == "duong" else "da_kiem_tra_truoc")
    a2 = [dict(r, nguoi_cham="Người B") for r in a1]
    a2[0]["ket_qua"] = "khong_ro"
    A.write_csv(d / "audit_1.csv", a1, A.AUDIT_COLUMNS)
    A.write_csv(d / "audit_2.csv", a2, A.AUDIT_COLUMNS)
    assert AIO.main(["lock", str(d / "audit_1.csv")]) == 0
    with pytest.raises(A.AuditError, match="phân xử|adjudication"):
        AIO.run_report(d, tmp_path / "audit.json", tmp_path / "r.md")
    A.write_csv(d / "adjudication.csv", [{"item_id": "T001", "ket_qua": "co_the_tran", "ly_do": "không có kiểm tra",
                                          "nguoi_phan_xu": "Người C"}], A.ADJ_COLUMNS)
    s = AIO.run_report(d, tmp_path / "audit.json", tmp_path / "r.md")
    assert s["strata"]["duong"]["counts"]["co_the_tran"] == 2 and s["strata"]["ung_vien"]["counts"]["da_kiem_tra_truoc"] == 2
    assert s["agreement"] == 0.75 and s["raters"] == ["Người A", "Người B"]
    assert s["disagreements"] == 1 and s["adjudicators"] == ["Người C"]
    md = (tmp_path / "r.md").read_text(encoding="utf-8")
    assert "Người A, Người B; phân xử: Người C" in md and "tác tử AI" not in md
    final = {r["item_id"]: r for r in A.read_csv(d / "audit_final.csv")}
    assert final["T001"]["cach"] == "phan_xu" and final["T002"]["cach"] == "trung"
    A.write_csv(d / "audit_1.csv", a2, A.AUDIT_COLUMNS)  # sửa lượt 1 sau khi khóa
    with pytest.raises(A.AuditError, match="bị sửa"):
        AIO.run_report(d, tmp_path / "audit.json", tmp_path / "r.md")


def test_report_says_when_raters_are_ai_agents():
    """audit-protocol.md mục 6: người chấm là tác tử AI thì báo cáo ghi rõ và không gọi là chấm tay."""
    info = {"seed": 1, "n_per_stratum": 2, "population": {"duong": 9, "ung_vien": 9}, "graphs": "test.jsonl",
            "graphs_sha256": "0" * 64}
    base = {"strata": {s: {"n": 0, "wilson": {c: [0.0, 0.0] for c in AIO.CODES}} for s in AIO.STRATA}, "kappa_4_codes": 1.0, "agreement": 1.0, "disagreements": 0,
            "audit_1_sha256": "f" * 64}
    md = AIO.report_md({**base, "raters": ["AI-1 (Claude Opus 5.5)", "AI-2 (Claude Opus 5.5)"],
                        "adjudicators": ["AI-3 (Claude Opus 5.5)"]}, info)
    assert md.startswith("# Kiểm tra nhãn tràn số (X-04)") and "Người chấm là tác tử AI" in md and "Chấm tay" not in md
    md = AIO.report_md({**base, "raters": ["AI-1 (Claude Opus 5.5)", "Người B"], "adjudicators": []}, info)
    assert "tác tử AI" not in md and "không cần" in md
