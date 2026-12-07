"""Test xuất đồ thị và ghép nhãn (việc G-04).

Dữ liệu: 4 mẫu sample-v1 hợp lệ của S-01 (tests/fixtures/samples/valid/), cộng các mẫu làm hỏng có chủ đích.

1. Mọi mẫu hợp lệ ra đồ thị graph-v1 hợp lệ; nhãn 1 và call_kind rơi đúng nút theo stmt_src; nút ảo label = -1.
2. Mỗi lý do bỏ qua được ghi đúng (kể cả internal_error); bất biến "nhãn dương trong đồ thị = trong mẫu − của mẫu
   bị bỏ" luôn giữ.
3. Chạy cả tệp: theo luồng, gom theo contract_uid, nhiều tiến trình cho tệp ra giống từng byte với một tiến trình;
   lệnh check đọc lại tệp ra và bắt được đồ thị hỏng, thiếu, nhãn bị sửa.
4. Thống kê bằng histogram khớp module statistics; báo cáo Markdown; dòng lệnh.
5. Trình biên dịch mặc định là compile_for_export của D-02 và cho cùng đồ thị với bản biên dịch tệp đơn.

Chạy trong implement/: python -m pytest tests/test_graph_export.py
"""

from __future__ import annotations

import copy
import json
import random
import statistics
from collections import Counter
from pathlib import Path

import pytest

from sbpvd.graph import export as ex
from sbpvd.graph.validate import validate_jsonl

VALID = Path(__file__).parent / "fixtures" / "samples" / "valid"
SAMPLES = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(VALID.glob("*.json"))}
SOLCX = ex.compile_with_solcx


def counting_compiler():
    calls = []

    def compiler(path, version):
        calls.append((path, version))
        return SOLCX(path, version)
    return compiler, calls


def test_valid_samples_become_valid_graphs():
    compiler, calls = counting_compiler()
    result = ex.export(SAMPLES.values(), compiler)
    assert len(result.graphs) == 4 and result.skipped == []
    assert result.positives_in_samples == result.positives_in_graphs == 2
    assert len(calls) == len({(s["file_path"], s["solc_version"]) for s in SAMPLES.values()})  # nhớ đệm theo tệp
    by_id = {g["sample_id"]: g for g in result.graphs}
    for name, sample in SAMPLES.items():
        g = by_id[sample["sample_id"]]
        assert g["graph_id"] == sample["sample_id"] and g["function_src"] == sample["function_src"]
        assert (g["file_path"], g["contract"], g["function"]) == (sample["file_path"], sample["contract"], sample["function"])
        nodes = {n["src"]: n for n in g["nodes"] if not n["virtual"]}
        assert all(n["label"] == -1 for n in g["nodes"] if n["virtual"])
        for lab in sample["statement_labels"]:
            assert nodes[lab["stmt_src"]]["label"] == 1 and nodes[lab["stmt_src"]]["call_kind"] == lab["call_kind"]
        for call in sample["statement_calls"]:
            assert nodes[call["stmt_src"]]["call_kind"] == call["call_kind"]
        labelled = {lab["stmt_src"] for lab in sample["statement_labels"]}
        called = {c["stmt_src"] for c in sample["statement_calls"]}
        for src, n in nodes.items():
            assert n["label"] == int(src in labelled), (name, src)
            assert (n["call_kind"] is not None) == (src in called), (name, src)


def _spin_sample():
    """Mẫu neutral trỏ vào hàm spin của s08 (for(;;) không thoát được)."""
    from sbpvd.solidity.ast_loader import SolidityAst

    path = "tests/fixtures/solidity/s08_cfg_cases.sol"
    out, contents = SOLCX(path, "0.8.34")
    ast = SolidityAst(out, contents, "0.8.34")
    fn = next(f for f in ast.find_all("FunctionDefinition") if f.get("name") == "spin")
    s = copy.deepcopy(SAMPLES["neutral_no_sbp"])
    s.update(file_path=path, contract="S08", function="spin", function_src=fn["src"], statement_calls=[],
             sample_id="fx-s08__S08__spin__orig", contract_uid="fx-s08")
    return s


def _broken(name, **changes):
    s = copy.deepcopy(SAMPLES[name])
    for key, value in changes.items():
        if callable(value):
            value(s)
        else:
            s[key] = value
    return s


def _shift_label(s):  # vẫn nằm trong hàm nên qua validator sample-v1, nhưng không trùng src của nút nào
    for item in s["statement_labels"] + s["statement_calls"]:
        item["stmt_src"] = "1347:33:0"


def _drop_field(s):
    del s["function_src"]


def test_each_skip_reason_is_recorded_and_label_totals_hold(monkeypatch):
    fs = SAMPLES["r1a_stripped"]["function_src"].split(":")
    wrong_fn = f"{int(fs[0]) - 1}:{int(fs[1]) + 1}:0"

    def compiler(path, version):
        if "f12" in path:
            raise RuntimeError("ParserError: giả lập lỗi biên dịch")
        return SOLCX(path, version)

    real_extract = ex.extract_function

    def crashing_extract(ast, contract, fn):  # giả lập lỗi mã ở G-02 cho đúng một hàm
        if fn.get("name") == "deposit":
            raise KeyError("giả lập lỗi G-02")
        return real_extract(ast, contract, fn)

    monkeypatch.setattr(ex, "extract_function", crashing_extract)
    cases = [
        (_broken("r1a_stripped", function_src=wrong_fn), "function_not_found", 1),
        (_broken("r1a_stripped", statement_labels=_shift_label), "label_mismatch", 1),
        (_broken("neutral_unguarded", sample_id=_drop_field), "invalid_sample", 0),
        (SAMPLES["neutral_no_sbp"], "compile_failed", 0),
        (_spin_sample(), "exit_unreachable", 0),
        (SAMPLES["neutral_unguarded"], "internal_error", 0),
    ]
    samples = [c[0] for c in cases] + [SAMPLES["r1b_stripped"]]
    result = ex.export(samples, compiler)
    assert [(s["reason"], s["positives"]) for s in result.skipped] == [(r, p) for _, r, p in cases]
    assert [g["sample_id"] for g in result.graphs] == [SAMPLES["r1b_stripped"]["sample_id"]]
    assert result.positives_in_samples == 3 and result.positives_in_graphs == 1 and result.positives_skipped == 2
    assert "ParserError" in result.skipped[3]["detail"] and "KeyError" in result.skipped[5]["detail"]
    assert result.stats.skipped == Counter(r for _, r, _ in cases)
    assert result.stats.by_variant["stripped"] == Counter(samples=3, positives_samples=3, skipped=2, positives_skipped=2,
                                                          graphs=1, positives_graphs=1)


def test_label_total_check_catches_lost_labels():
    result = ex.export([SAMPLES["r1a_stripped"]], SOLCX)
    result.graphs[0]["nodes"] = [{**n, "label": 0} if n["label"] == 1 else n for n in result.graphs[0]["nodes"]]
    with pytest.raises(AssertionError, match="nhãn dương"):
        result.check_label_totals()
    stats = ex.Stats(samples=2, positives_samples=3, graphs=1, positives_graphs=1, positives_skipped=1,
                     skipped=Counter(compile_failed=1))
    with pytest.raises(AssertionError, match="nhãn dương"):
        stats.check_label_totals()


def test_summary_matches_statistics():
    rng = random.Random(1)
    for _ in range(200):
        values = [rng.randint(0, 30) for _ in range(rng.randint(1, 60))]
        s = ex.summary(Counter(values))
        assert s == {"min": min(values), "median": statistics.median(values),
                     "mean": round(statistics.fmean(values), 2), "max": max(values)}
    assert ex.summary(Counter()) == {}


# ---------------------------------------------------------------------------
# Chạy cả tệp
# ---------------------------------------------------------------------------

def _samples_file(path: Path) -> list[dict]:
    """Thứ tự như D-05 ghi: theo contract_uid (fx-f01 có hai mẫu liền nhau), thêm mẫu bị bỏ."""
    rows = [SAMPLES["neutral_unguarded"], SAMPLES["r1a_stripped"], SAMPLES["r1b_stripped"], SAMPLES["neutral_no_sbp"],
            _spin_sample(), _broken("r1a_stripped", statement_labels=_shift_label,
                                    sample_id="fx-f01b__Vault__withdraw__strip-R1a", contract_uid="fx-f01b")]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return rows


def test_rel_path_hides_machine_specific_prefix(tmp_path):
    assert ex.rel_path(ex.ROOT / "data" / "samples" / "sbp_dataset.jsonl") == "data/samples/sbp_dataset.jsonl"
    assert ex.rel_path(tmp_path / "x.jsonl") == (tmp_path / "x.jsonl").resolve().as_posix()  # ngoài implement/: giữ nguyên


def test_iter_groups_and_default_files(tmp_path):
    rows = _samples_file(tmp_path / "a.jsonl")
    groups = list(ex.iter_groups(tmp_path / "a.jsonl"))
    assert [[s["sample_id"] for s in g] for g in groups] == [[r["sample_id"] for r in rows[:2]]] + \
        [[r["sample_id"]] for r in rows[2:]]
    assert len(list(ex.iter_groups(tmp_path / "a.jsonl", limit=2))) == 2
    for name in ("sbp_dataset.jsonl", "smartbugs_wild.jsonl", "excluded.jsonl", "run.json"):
        (tmp_path / name).write_text("", encoding="utf-8")
    assert [p.name for p in ex.default_sample_files(tmp_path)] == ["a.jsonl", "sbp_dataset.jsonl", "smartbugs_wild.jsonl"]


def test_parallel_run_equals_sequential_and_check_passes(tmp_path):
    rows = _samples_file(tmp_path / "src.jsonl")
    small = tmp_path / "second.jsonl"
    small.write_text(json.dumps({**SAMPLES["r1b_stripped"], "sample_id": "fx-f07b__Pool__exit__strip-R1b",
                                 "contract_uid": "fx-f07b"}) + "\n", encoding="utf-8")  # sample_id không trùng tệp kia
    outputs = {}
    for workers in (1, 2):
        out = tmp_path / f"out{workers}"
        stats = ex.run_export([tmp_path / "src.jsonl", small], out, workers=workers, compiler=SOLCX, log=lambda _: None)
        outputs[workers] = {p.relative_to(out).as_posix(): p.read_bytes() for p in sorted(out.rglob("*.jsonl"))}
        assert stats["samples"] == 7 and stats["graphs"] == 5 and stats["skipped"] == 2
        assert stats["positives"] == {"samples": 4, "graphs": 3, "skipped": 1}
        assert stats["by_source"]["src"]["graphs"] == 4 and stats["by_source"]["second"]["graphs"] == 1
        assert stats["groups"] == 6 and stats["ast_loads"] == 7  # fx-f01 nạp 2 tệp; nhóm fx-f01b nạp lại tệp của nó
        assert not list(out.rglob("*.tmp"))
        check = ex.run_check([tmp_path / "src.jsonl", small], out, workers=workers, log=lambda _: None)
        assert check["ok"] and check["validator_issues"] == 0 and check["labels_match"]
    assert outputs[1] == outputs[2]
    assert set(outputs[1]) == {"src.jsonl", "second.jsonl", "meta/skipped.jsonl"}
    graphs = [json.loads(x) for x in outputs[1]["src.jsonl"].decode("utf-8").splitlines()]
    assert [g["sample_id"] for g in graphs] == [r["sample_id"] for r in rows[:4]]  # đúng thứ tự mẫu
    assert validate_jsonl(tmp_path / "out1" / "src.jsonl") == []
    skipped = [json.loads(x) for x in outputs[1]["meta/skipped.jsonl"].decode("utf-8").splitlines()]
    assert [(s["sample_id"], s["reason"], s["positives"]) for s in skipped] == [
        (rows[4]["sample_id"], "exit_unreachable", 0), (rows[5]["sample_id"], "label_mismatch", 1)]


def test_check_catches_tampered_output(tmp_path):
    _samples_file(tmp_path / "src.jsonl")
    out = tmp_path / "out"
    ex.run_export([tmp_path / "src.jsonl"], out, compiler=SOLCX, log=lambda _: None)
    gpath = out / "src.jsonl"
    original = gpath.read_text(encoding="utf-8").splitlines(keepends=True)

    def check_with(lines):
        gpath.write_text("".join(lines), encoding="utf-8")
        return ex.run_check([tmp_path / "src.jsonl"], out, log=lambda _: None)

    def relabel(line):  # đổi nhãn dương thành 0
        g = json.loads(line)
        g["nodes"] = [{**n, "label": 0} if n["label"] == 1 else n for n in g["nodes"]]
        return json.dumps(g) + "\n"

    def no_edges(line):
        return json.dumps({**json.loads(line), "edges": []}) + "\n"

    stripped = next(i for i, x in enumerate(original) if "strip-R1a" in x)
    cases = {
        "nhãn bị sửa": original[:stripped] + [relabel(original[stripped])] + original[stripped + 1:],
        "thiếu đồ thị": original[1:],
        "đồ thị hỏng": [no_edges(original[0])] + original[1:],
        "trùng đồ thị": original + original[:1],
    }
    found = {name: check_with(lines) for name, lines in cases.items()}
    assert all(not r["ok"] for r in found.values())
    assert not found["nhãn bị sửa"]["labels_match"] and found["thiếu đồ thị"]["missing"] == 1
    assert found["đồ thị hỏng"]["validator_issues"] == 1 and found["trùng đồ thị"]["duplicate_graphs"] == 1
    assert check_with(original)["ok"]


def test_cli_run_check_report_and_limit(tmp_path, capsys):
    _samples_file(tmp_path / "src.jsonl")
    (tmp_path / "excluded.jsonl").write_text(  # hàm bị loại ở D-05, nằm cạnh tệp mẫu như data/samples/
        "".join(json.dumps({"excluded_reason": r}) + "\n" for r in ["empty_body"] * 3 + ["no_external_call"]),
        encoding="utf-8")
    out, report = tmp_path / "graphs", tmp_path / "graph-stats.md"
    base = [str(tmp_path / "src.jsonl"), "--out", str(out), "--workers", "1"]
    assert ex.main(["run", *base, "--compiler", "solcx", "--report", str(report)]) == 0
    assert json.loads((out / "meta" / "check.json").read_text(encoding="utf-8"))["ok"]
    text = report.read_text(encoding="utf-8")
    assert "| `exit_unreachable` | 1 | 16,67% | 0 |" in text and "| `label_mismatch` | 1 | 16,67% | 1 |" in text
    assert "**0 lỗi validator `graph-v1`**" in text and "**khớp**" in text and "Độ sâu cây AST con" in text
    # mục 5: 4 hàm bị loại ở D-05 trên 6 + 4 = 10 hàm đã xét; empty_body là lý do của G-02 (★)
    assert "| `empty_body` ★ | 3 | 30,00% |" in text and "| `no_external_call` | 1 | 10,00% |" in text
    assert "| **Tổng bị loại hoặc bỏ (D-05 + G-04)** | **6** | **60,00%** |" in text
    assert "[OK] 4/6 mẫu ra đồ thị" in capsys.readouterr().out
    first = (out / "src.jsonl").read_bytes()
    assert ex.main(["check", *base]) == 0 and json.loads((out / "meta" / "check.json").read_text(encoding="utf-8"))["ok"]
    assert ex.main(["run", *base, "--compiler", "solcx"]) == 0 and (out / "src.jsonl").read_bytes() == first  # tất định
    limited = tmp_path / "limited"
    assert ex.main(["run", str(tmp_path / "src.jsonl"), "--out", str(limited), "--workers", "1", "--compiler", "solcx",
                    "--limit", "1", "--report", str(tmp_path / "no.md")]) == 0
    assert len((limited / "src.jsonl").read_text(encoding="utf-8").splitlines()) == 2 and not (tmp_path / "no.md").exists()
    (out / "src.jsonl").write_text("", encoding="utf-8")  # mất hết đồ thị → check báo lỗi
    assert ex.main(["check", *base]) == 1


def test_default_compiler_is_d02_compile_for_export(tmp_path, monkeypatch):
    """Không truyền compiler thì dùng compile_for_export của D-02 (cache trỏ sang thư mục tạm), ra cùng đồ thị."""
    from sbpvd.solidity import compile as C

    monkeypatch.setattr(C, "CACHE_DIR", tmp_path / "compiled")
    assert ex.default_compiler() is C.compile_for_export
    by_d02 = ex.export(SAMPLES.values())
    by_solcx = ex.export(SAMPLES.values(), SOLCX)
    assert by_d02.graphs == by_solcx.graphs and by_d02.skipped == []
    assert any((tmp_path / "compiled").rglob("*"))  # đã đi qua cache của D-02
