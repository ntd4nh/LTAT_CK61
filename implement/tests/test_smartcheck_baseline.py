"""Test baseline SmartCheck (X-08, ``docs/specs/smartcheck-protocol.md``): bộ đọc đầu ra trên đầu ra ghi sẵn của cả
hai phiên bản, quy tắc lỗi, tách đầu ra theo tệp khi chạy cả thư mục, ánh xạ dòng vào nút (đáp án viết tay) và vòng
chạy có cache, theo lô. Không cần Java, SmartCheck hay dữ liệu thật."""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

import pytest

from sbpvd.eval import smartcheck_baseline as SC
from sbpvd.eval.validate import validate_prediction

FIX = Path(__file__).parent / "fixtures" / "smartcheck"


def _lines(findings, rule):
    return sorted(f["line"] for f in findings if f["rule_id"] == rule)


@pytest.mark.parametrize("name", ["7b02010-a_v04.out.txt", "npm-2.0.1-a_v04.out.txt"])
def test_both_output_formats_give_the_same_call_findings(name):
    findings = SC.parse_output((FIX / name).read_text(encoding="utf-8"))
    # a_v04.sol: dòng 6 call.value() không kiểm tra; dòng 10 nằm trong require nên không bị bắt; 11 send; 13 delegatecall
    assert _lines(findings, "SOLIDITY_UNCHECKED_CALL") == [6, 11, 13]
    assert _lines(findings, "SOLIDITY_CALL_WITHOUT_DATA") == [6, 10]
    assert _lines(findings, "SOLIDITY_SEND") == [12]
    assert all(isinstance(f["column"], int) and f["pattern_id"] for f in findings)
    assert SC.hit_lines(findings, SC.B4_RULES) == {6, 11, 13}
    assert SC.hit_lines(findings, SC.B4E_RULES) == {6, 10, 11, 12, 13}


def test_table_row_keeps_rule_ids_with_underscores():
    row = "   4:4     severity:1   Prefer external to public visibility level   SOLIDITY_UNUSED_FUNCTION_SHOULD_BE_EXTERNAL_73ufc1   "
    (f,) = SC.parse_output(row)
    assert (f["rule_id"], f["pattern_id"], f["line"], f["column"], f["severity"]) == (
        "SOLIDITY_UNUSED_FUNCTION_SHOULD_BE_EXTERNAL", "73ufc1", 4, 4, 1)


def test_failure_rules():
    out = (FIX / "npm-2.0.1-d_syntax.stdout.txt").read_text(encoding="utf-8")
    err = (FIX / "npm-2.0.1-d_syntax.stderr.txt").read_text(encoding="utf-8")
    with pytest.raises(SC.SmartCheckFailure) as exc:
        SC.check_output(0, out, err)
    assert exc.value.kind == "syntax"
    with pytest.raises(SC.SmartCheckFailure) as exc:
        SC.check_output(1, "", "Exception in thread \"main\" java.lang.IllegalArgumentException")
    assert exc.value.kind == "exit"
    # 7b02010 không in lỗi cú pháp: tệp thiếu "}" vẫn được coi là chạy được (giới hạn đã ghi trong báo cáo X-08)
    res = SC.check_output(0, (FIX / "7b02010-d_syntax.out.txt").read_text(encoding="utf-8"), "")
    assert _lines(res.findings, "SOLIDITY_UNCHECKED_CALL") == [6, 10]
    assert SC.SYNTAX_REPORTED == {"7b02010": False, "npm-2.0.1": True}


def test_split_by_file_in_directory_mode():
    a, b, c = (hashlib.sha256(x).hexdigest() for x in (b"a", b"b", b"c"))
    rows = (FIX / "7b02010-a_v04.out.txt").read_text(encoding="utf-8").splitlines()[1:]
    out = "\n".join([f"C:\\Temp\\b4-x\\{a}.sol", *rows[:3], f"C:\\Temp\\b4-x\\{c}.sol", rows[5], "", "✖ 4 problems"])
    parts = SC.split_by_file(out)
    assert set(parts) == {a, c}  # b không có cảnh báo nên không có dòng đường dẫn
    assert len(SC.parse_output(parts[a])) == 3 and _lines(SC.parse_output(parts[c]), "SOLIDITY_UNCHECKED_CALL") == [6]
    assert SC.parse_output(parts.get(b, "")) == []


def _node(i, start, end):
    return {"id": i, "virtual": False, "span": {"start_line": start, "start_col": 1, "end_line": end, "end_col": 2}}


def _graph(gid, nodes):
    virtual = {"virtual": True, "span": None}
    return {"graph_id": gid, "file_path": "x.sol", "contract": "C",
            "nodes": [{"id": 0, **virtual}, *nodes, {"id": len(nodes) + 1, **virtual}]}


def test_line_mapping_matches_hand_answers():
    g = _graph("g1", [_node(1, 5, 5), _node(2, 6, 6), _node(3, 6, 6), _node(4, 7, 9), _node(5, 10, 10)])
    lines = {6, 8}  # hai câu lệnh chung dòng 6 cùng nhận cảnh báo; câu lệnh 7–9 chứa dòng 8
    rows = list(SC.iter_predict([g, _graph("g2", [_node(1, 6, 6)])],
                                lambda gr: lines if gr["graph_id"] == "g1" else None, run_id="r-b4", method="b4"))
    assert [(r["graph_id"], r["node_id"], r["pred"]) for r in rows] == [
        ("g1", 1, 0), ("g1", 2, 1), ("g1", 3, 1), ("g1", 4, 1), ("g1", 5, 0)]  # g2: tệp lỗi, bị loại
    assert all(validate_prediction(r) == [] and r["schema_version"] == "prediction-v2" for r in rows)
    with pytest.raises(ValueError):
        list(SC.iter_predict([g], lambda gr: set(), run_id="r", method="b1"))


class _Src:
    def __init__(self, path):
        self.path, self.is_main, self.name = path, True, path.name


def test_run_batches_caches_and_excludes_failures(tmp_path):
    files = {}
    for name, text in (("ok.sol", "contract A {}"), ("dup.sol", "contract A {}"), ("bad.sol", "garbage")):
        files[name] = tmp_path / name
        files[name].write_text(text, encoding="utf-8")
    graphs = [{"graph_id": f"g-{n}", "file_path": n, "solc_version": "0.4.26", "contract": "A", "function_src": "0:1:0",
               "nodes": []} for n in files]
    calls = []

    def runner(contents):
        calls.append(sorted(contents))
        out = {}
        for d, data in contents.items():
            out[d] = (SC.SmartCheckFailure("timeout", "quá 120 giây") if data == b"garbage" else
                      SC.SmartCheckOutput(({"rule_id": "SOLIDITY_UNCHECKED_CALL", "pattern_id": "f39eed",
                                            "severity": 3, "line": 1, "column": 0},)))
        return out

    resolver = lambda g: _Src(files[g["file_path"]])  # noqa: E731
    key = lambda d: hashlib.sha256(d.encode()).hexdigest()  # noqa: E731
    res = SC.run(graphs, runner=runner, cache_key=key, cache_dir=tmp_path / "cache", batch_size=10, resolver=resolver)
    assert len(res.sources) == 2 and len(calls) == 1 and len(calls[0]) == 2  # ok.sol và dup.sol cùng nội dung
    lines_of = res.lines_of(SC.B4_RULES)
    assert lines_of(graphs[0]) == {1} and lines_of(graphs[1]) == {1} and lines_of(graphs[2]) is None
    assert [f["kind"] for f in res.failures()] == ["timeout"]
    again = SC.run(graphs, runner=runner, cache_key=key, cache_dir=tmp_path / "cache", batch_size=10, resolver=resolver)
    assert len(calls) == 1 and again.failures() == res.failures()  # lần hai đọc hết từ cache


def test_rules_sha256_reads_the_rules_file_inside_the_jar(tmp_path):
    rules = b"<Rules><Rule><RuleId>SOLIDITY_A</RuleId></Rule><Rule><RuleId> SOLIDITY_B </RuleId></Rule></Rules>"
    jar = tmp_path / "x.jar"
    with zipfile.ZipFile(jar, "w") as z:
        z.writestr("solidity-rules.xml", rules)
        z.writestr("other.txt", "x")
    assert SC.rules_sha256(jar) == (hashlib.sha256(rules).hexdigest(), ["SOLIDITY_A", "SOLIDITY_B"])
    assert set(SC.VERSIONS) == {"7b02010", "npm-2.0.1"}
    assert json.dumps(SC.METHOD_RULES) == json.dumps({"b4": ["SOLIDITY_UNCHECKED_CALL"], "b4e": [
        "SOLIDITY_UNCHECKED_CALL", "SOLIDITY_CALL_WITHOUT_DATA", "SOLIDITY_SEND"]})
