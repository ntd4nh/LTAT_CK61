"""E-05: phiếu phân loại nguyên nhân, kiểm tra phiếu, báo cáo error-analysis.md (dữ liệu giả, không cần data/)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from sbpvd.eval import error_analysis as EA
from sbpvd.eval.analysis import _function_code, _snippet
from sbpvd.eval.graph_source import FunctionSource


def _sample(method, kind, gid, nid, *, sbw=True, audit=None, code="x.call{value: 1}(\"\");"):
    sid = ("sbw-" if sbw else "sbp-") + gid
    return {"method": method, "run_id": f"run-{method}", "kind": kind, "graph_id": sid, "node_id": nid,
            "sample_id": sid, "file_path": f"data/raw/{gid}.sol", "contract": "C", "function": "f",
            "span": {"start_line": 10, "start_col": 9, "end_line": 10, "end_col": 30}, "call_kind": "external-call",
            "neutral_source": "contract_without_sbp" if kind == "FP" else None,
            "auto_label": 0 if kind == "FP" else 1, "manual_label": (audit or {}).get("manual_label"),
            "audit_category": (audit or {}).get("category"), "score": 0.61 if kind == "FP" else 0.2,
            "threshold": 0.5, "code": code, "function_start_line": 8,
            "function_code": "function f() external {\n    " + code + "\n}", "cause": None}


SAMPLES = [
    _sample("b0b", "FN", "g4", 2),
    _sample("ssgnn", "FN", "g2", 1, sbw=False),
    _sample("ssgnn", "FP", "g1", 3, audit={"manual_label": "1", "category": "nghi_lo_hong"}),
    _sample("ssgnn", "FP", "g0", 5),
    _sample("b0b", "FP", "g3", 4),
]


def _write_samples(tmp: Path) -> Path:
    p = tmp / "runs" / "analysis" / "error-samples.jsonl"
    p.parent.mkdir(parents=True)
    p.write_text("".join(json.dumps(s) + "\n" for s in SAMPLES), encoding="utf-8")
    return p


def _fill(sheet: Path, causes: dict[str, str], illustrate=("E001", "E003"), who="AI (Claude Opus 5.5)") -> None:
    rows = EA.read_sheet(sheet)
    for r in rows:
        r["cause"] = causes.get(r["item_id"], "loi_mo_hinh")
        r["ghi_chu"] = f"căn cứ của {r['item_id']}, dòng 10"
        r["nguoi_phan_loai"] = who
        r["minh_hoa"] = "x" if r["item_id"] in illustrate else ""
    EA._write_csv(sheet, rows)


def test_sheet_orders_items_keeps_code_out_of_csv_and_refuses_overwrite(tmp_path):
    samples = _write_samples(tmp_path)
    sheet, cards = tmp_path / "results" / "error-causes.csv", tmp_path / "runs" / "analysis" / "cards.md"
    assert EA.make_sheet(samples, sheet, cards) == 5
    rows = EA.read_sheet(sheet)
    # SS-GNN FP, SS-GNN FN, B0b FP, B0b FN; trong nhóm theo (graph_id, node_id)
    assert [(r["item_id"], r["method"], r["kind"], r["graph_id"]) for r in rows] == [
        ("E001", "ssgnn", "FP", "sbw-g0"), ("E002", "ssgnn", "FP", "sbw-g1"), ("E003", "ssgnn", "FN", "sbp-g2"),
        ("E004", "b0b", "FP", "sbw-g3"), ("E005", "b0b", "FN", "sbw-g4")]
    assert rows[2]["source"] == "sbp_dataset" and rows[0]["source"] == "smartbugs_wild"
    assert rows[1]["audit_category"] == "nghi_lo_hong" and all(r["cause"] == "" for r in rows)
    text = sheet.read_text(encoding="utf-8")
    assert "call{value" not in text  # CSV không chứa mã nguồn
    card = cards.read_text(encoding="utf-8")
    assert "## E003 · SS-GNN · FN" in card and "function f() external" in card
    _fill(sheet, {})
    with pytest.raises(EA.ErrorAnalysisError, match="đã có 5 dòng"):
        EA.make_sheet(samples, sheet, cards)
    EA.make_sheet(samples, sheet, cards, force=True)
    assert all(r["cause"] == "" for r in EA.read_sheet(sheet))


def test_check_reports_every_kind_of_mistake(tmp_path):
    samples_path = _write_samples(tmp_path)
    sheet = tmp_path / "s.csv"
    EA.make_sheet(samples_path, sheet, tmp_path / "c.md")
    samples = EA.load_samples(samples_path)
    _fill(sheet, {"E001": "nhieu_nhan"})
    assert EA.check_sheet(samples, EA.read_sheet(sheet)) == []
    rows = EA.read_sheet(sheet)
    rows[0]["cause"] = "khac"
    rows[1]["ghi_chu"] = ""
    rows[2]["khong_chac"] = "co"
    for r in rows:
        r["minh_hoa"] = "x"
    issues = EA.check_sheet(samples, rows[:-1])
    text = "\n".join(issues)
    assert "E001: cause 'khac'" in text and "E002: thiếu ghi_chu" in text and "E003: khong_chac" in text
    assert "thiếu 1" in text and "4 mục minh_hoa" not in text and "minh_hoa, tối đa" not in text
    rows[-1]["minh_hoa"] = "x"
    assert any("5 mục minh_hoa" in i for i in EA.check_sheet(samples, rows))


def test_report_before_training_says_not_run(tmp_path):
    out = tmp_path / "error-analysis.md"
    text = EA.report(tmp_path / "none.jsonl", tmp_path / "none.csv", tmp_path / "none.json", out)
    assert "**Chưa có kết quả.**" in text and "## 7. Hạn chế" in text and text.count("(chưa chạy)") >= 5
    assert out.read_text(encoding="utf-8") == text


def test_report_tables_audit_metrics_and_license_safe_illustrations(tmp_path):
    samples_path = _write_samples(tmp_path)
    sheet = tmp_path / "s.csv"
    EA.make_sheet(samples_path, sheet, tmp_path / "c.md")
    _fill(sheet, {"E001": "thieu_ngu_canh", "E002": "nhieu_nhan", "E003": "thieu_ngu_canh"}, illustrate=("E001", "E003"))
    block = lambda f1a, f1m: {"tp": 1, "fp": 1, "fn": 1, "tn": 1, "precision": 0.5, "recall": 0.5, "f1": f1m,
                              "fpr": 0.5, "pr_auc": None, "support_pos": 2, "support_neg": 2}
    analysis = {"audit": {
        "ssgnn:0": {"run_id": "r0", "nodes": 148, "auto": block(0, 0.4) | {"f1": 0.4}, "manual": block(0, 0.2)},
        "ssgnn:1": {"run_id": "r1", "nodes": 148, "auto": block(0, 0.6) | {"f1": 0.6}, "manual": block(0, 0.4)},
        "b0b": {"run_id": "rb", "nodes": 148, "auto": block(0, 0.3) | {"f1": 0.3}, "manual": block(0, 0.1)}}}
    ap = tmp_path / "analysis.json"
    ap.write_text(json.dumps(analysis), encoding="utf-8")
    text = EA.report(samples_path, sheet, ap, tmp_path / "r.md")
    assert "Người phân loại là tác tử AI" in text and "**Chưa có kết quả.**" not in text
    # SS-GNN FP: 2 mẫu, 1 thiếu ngữ cảnh, 1 nhiễu nhãn
    row = next(ln for ln in text.splitlines() if ln.startswith("| Thiếu ngữ cảnh ngoài hàm"))
    assert row.startswith("| Thiếu ngữ cảnh ngoài hàm (`thieu_ngu_canh`) | 1 (50,0%) | 1 (100,0%) | 0 (0,0%) | 0 (0,0%) "
                          "| 2 (40,0%) |")
    assert "| E002 | SS-GNN FP | `nghi_lo_hong` | 1 | `nhieu_nhan` |" in text
    assert "| SS-GNN | 2 | 0,500 ± 0,141 | 0,300 ± 0,141 |" in text  # trung bình ± độ lệch chuẩn theo seed
    assert "| B0b | — | `rb` | 148 | 0,300 |" in text
    ill = text.split("## 6. Ca minh họa")[1].split("## 7.")[0]
    assert "### E001" in ill and "```solidity" in ill.split("### E003")[0]       # SmartBugs-wild: có mã
    assert "```solidity" not in ill.split("### E003")[1] and "không có giấy phép" in ill  # sbp_dataset: không chép mã


def test_report_refuses_a_half_filled_sheet(tmp_path):
    samples_path = _write_samples(tmp_path)
    sheet = tmp_path / "s.csv"
    EA.make_sheet(samples_path, sheet, tmp_path / "c.md")
    rows = EA.read_sheet(sheet)
    rows[0]["cause"] = "nhieu_nhan"
    EA._write_csv(sheet, rows)
    with pytest.raises(EA.ErrorAnalysisError, match="chưa đạt `check`"):
        EA.report(samples_path, sheet, tmp_path / "none.json", tmp_path / "r.md")


def test_function_code_reads_the_whole_function_by_byte_range(tmp_path):
    src = "pragma solidity ^0.8.0;\ncontract C {\n    function f() external {\n        a.call(\"\");\n    }\n}\n"
    path = tmp_path / "c.sol"
    path.write_bytes(src.encode("utf-8"))
    start = src.index("function f")
    length = src.index("}\n}") + 1 - start
    node = {"graph_id": "g", "file_path": "c.sol", "function_src": f"{start}:{length}:0"}
    line, code = _function_code(tmp_path, node, lambda g: FunctionSource("c.sol", True, path))
    assert line == 3 and code.splitlines()[0] == "function f() external {" and code.endswith("}")
    assert _function_code(tmp_path, {**node, "function_src": None}, lambda g: None) == (None, "")


def test_snippet_counts_lines_by_lf_like_the_span_even_with_cr_cr_lf(tmp_path):
    # Tệp thật có kiểu xuống dòng CR CR LF: span đếm dòng theo LF, nên đoạn mã phải đếm giống vậy (lỗi E001, E038)
    lines = ["pragma solidity ^0.8.0;", "contract C {", "    function f() external {", "        a.call(\"\");",
             "    }", "}"]
    data = "\r\r\n".join(lines).encode("utf-8") + b"\r\r\n"
    path = tmp_path / "c.sol"
    path.write_bytes(data)
    start = data.index(b"function f")
    length = data.index(b"}\r\r\n}") + 1 - start
    node = {"graph_id": "g", "file_path": "c.sol", "function_src": f"{start}:{length}:0"}
    resolver = lambda g: FunctionSource("c.sol", True, path)  # noqa: E731
    assert data[:data.index(b"a.call")].count(b"\n") + 1 == 4  # cách span tính dòng
    assert _snippet(tmp_path, node, {"start_line": 4, "end_line": 4}, resolver) == "        a.call(\"\");"
    line, code = _function_code(tmp_path, node, resolver)
    assert line == 3 and code.split("\n") == [x.lstrip() if i == 0 else x for i, x in enumerate(lines[2:5])]


def test_cli_check_exit_codes(tmp_path, capsys):
    samples_path = _write_samples(tmp_path)
    sheet = tmp_path / "s.csv"
    assert EA.main(["sheet", "--samples", str(samples_path), "--sheet", str(sheet), "--cards", str(tmp_path / "c.md")]) == 0
    assert EA.main(["check", "--samples", str(samples_path), "--sheet", str(sheet)]) == 1
    _fill(sheet, {})
    assert EA.main(["check", "--samples", str(samples_path), "--sheet", str(sheet)]) == 0
    assert "[OK]" in capsys.readouterr().out
    with open(sheet, encoding="utf-8", newline="") as f:
        assert list(csv.DictReader(f).fieldnames) == list(EA.COLUMNS)
