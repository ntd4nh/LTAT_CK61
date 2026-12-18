"""Test chuỗi dữ liệu tràn số của X-04 (``docs/specs/overflow-label-spec.md`` mục 3–8, 13).

1. Nhận R2 theo hành vi (mục 3): OpenZeppelin 1.x/2.x/3.x, DSMath, gán trong điều kiện (0.7), hàm bọc chuyển tiếp;
   từ chối không kiểm tra, có dấu, sai thứ tự, public, thừa câu lệnh. Ba dạng gọi.
2. Gỡ R2 (mục 4): đúng văn bản mong đợi (ví dụ mục 4.3, ngoặc tối thiểu, ép kiểu, thông báo), biến thể biên dịch được
   và AST chỉ khác ở phép đã thay; bộ so AST bắt được bản gỡ thiếu ngoặc.
3. Nhãn L2 và ``sample-v2`` (mục 5–7): bảng nhãn của mục 4.3, ca bị loại (mục 8), validator bắt mẫu sai.
4. Xuất ``graph-v2`` với ``vulnerability = integer-overflow``: nhãn 1 chỉ ở nút có ``arith_ops``.

Cần solc 0.4.26, 0.5.17, 0.6.12, 0.7.6 (``python -m sbpvd.env_check --install``).
Chạy trong implement/: python -m pytest tests/test_safemath.py
"""

from __future__ import annotations

import copy
from functools import lru_cache
from pathlib import Path

import pytest

from sbpvd.data import safemath_strip as S
from sbpvd.data.label_io import label_file, make_compiler
from sbpvd.data.safemath_detect import R2Detector, describe
from sbpvd.data.validate import validate_sample
from sbpvd.solidity.ast_loader import SolidityAst
from sbpvd.solidity.compile import compile_file

FIX = Path(__file__).parent / "fixtures" / "overflow"
FILES = {"oz1": ("r2_oz1_v04.sol", "0.4.26"), "oz3": ("r2_oz3_v06.sol", "0.6.12"),
         "cases": ("strip_cases_v05.sol", "0.5.17"), "v07": ("r2_assign_v07.sol", "0.7.6")}


@lru_cache(maxsize=None)
def _compiled(key: str):
    name, version = FILES[key]
    try:
        res = compile_file(FIX / name, version)
    except Exception as exc:                                    # noqa: BLE001
        pytest.skip(f"không biên dịch được {name} bằng solc {version}: {exc}")
    if not res.ok:
        if res.error_kind in ("solc_missing", "unsupported_version"):
            pytest.skip(f"chưa cài solc {version}: python -m sbpvd.env_check --install")
        raise AssertionError(f"{name}: {res.error_kind}: {res.error}")
    return res


@lru_cache(maxsize=None)
def _strip(key: str):
    res = _compiled(key)
    rec = S.strip_file(res.output, res.contents, res.version, res.main,
                       lambda new: compile_file(FIX / FILES[key][0], res.version, overrides={res.main: new}))
    return rec


def _described(key: str):
    res = _compiled(key)                                       # SolidityAst chuẩn hóa sửa cây tại chỗ: chép trước
    return describe(SolidityAst(copy.deepcopy(res.output), res.contents, res.version), [res.main])


# ---------------------------------------------------------------------------
# 1. Nhận R2
# ---------------------------------------------------------------------------

R2_EXPECTED = {
    "oz1": {("SafeMath", "mul"): "c/a==b+zero", ("SafeMath", "sub"): "a>=b", ("SafeMath", "add"): "c>=a",
            ("SafeMathOld", "safeMul"): "c/a==b+zero", ("SafeMathOld", "safeSub"): "a>=b",
            ("SafeMathOld", "safeAdd"): "c>=a&&c>=b"},
    "oz3": {("SafeMath", "add"): "c>=a", ("SafeMath", "mul"): "c/a==b+zero", ("DSMath", "add"): "c>=a",
            ("DSMath", "sub"): "c<=a", ("DSMath", "mul"): "c/b==a+zero",
            ("Rejected", "add"): "no_overflow_check", ("Rejected", "sub"): "operand_order",
            ("Rejected", "mul"): "signed_type", ("Rejected", "plus"): "not_internal",
            ("Rejected", "times"): "extra_statements", ("Pool", "add"): "not_internal"},
    "v07": {("AssignMath", "add"): "c>=a", ("AssignMath", "sub"): "c<=a", ("Base", "plus"): "c>=a"},
}


@pytest.mark.parametrize("key", sorted(R2_EXPECTED))
def test_r2_verdicts(key):
    got = {}
    for r in _described(key)["r2"]:
        got.setdefault((r["contract"], r["function"]), set()).add(r["check"] if r["accepted"] else r["reject_reason"])
    for k, want in R2_EXPECTED[key].items():
        assert want in got[k], (k, got[k])
    assert "div" not in {f for _, f in got}                     # div không phải R2, tên không khớp mẫu
    if key == "oz3":                                            # sub(a, b) chuyển tiếp sang sub(a, b, msg)
        assert got[("SafeMath", "sub")] == {"delegate:a>=b", "a>=b"}


def test_r2_call_forms():
    calls = [(c["function"], c["name"], c["form"], c["accepted"]) for c in _described("oz1")["calls"]]
    assert ("buy", "SafeMath.add", "static", True) in calls
    assert ("transfer", "SafeMath.sub", "bound", True) in calls
    assert ("legacy", "SafeMathOld.safeMul", "internal", True) in calls
    oz3 = {(c["function"], c["name"]): (c["accepted"], c["message"]) for c in _described("oz3")["calls"]}
    assert oz3[("unsafe", "Rejected.add")] == (False, None)
    assert oz3[("message", "SafeMath.sub")] == (True, "nonliteral")
    assert oz3[("withdraw", "SafeMath.sub")] == (True, "literal")


def test_name_is_not_a_criterion():
    """Tên ``plus`` có kiểm tra đúng mẫu vẫn được nhận; tên ``add`` không kiểm tra bị từ chối (mục 3)."""
    v07 = {(r["contract"], r["function"]): r["accepted"] for r in _described("v07")["r2"]}
    oz3 = {(r["contract"], r["function"]): r["accepted"] for r in _described("oz3")["r2"]}
    assert v07[("Base", "plus")] is True and oz3[("Rejected", "add")] is False


# ---------------------------------------------------------------------------
# 2. Gỡ R2
# ---------------------------------------------------------------------------

STRIP_EXPECTED = {
    "oz1": ["balances[msg.sender] = balances[msg.sender] - value;", "balances[to] = balances[to] + value;",
            "uint256 cost = n * price;", "totalSupply = totalSupply + n;", "balances[msg.sender] += n;",
            "uint256 fee = (cost * 3).div(100);", "balances[address(this)] = balances[address(this)] + fee;",
            "return a + b - b * c;"],
    "oz3": ["uint256 minted = (amount * rate).div(1e18);", "shares[msg.sender] = shares[msg.sender] - amount;",
            "return (a - (b + c)) * 2;", "return Rejected.add(a, b);", "return a.sub(b, why);",
            "return reserve * x - y;"],
    "cases": ["uint256 r1 = x - (a + b);", "uint256 r2 = x + (a + b);", "uint256 r3 = (a + b) * c;",
              "uint256 r4 = c * (a + b);", "uint256 r5 = a + b - c;", "uint256 r6 = arr[a + b];",
              "uint256 r7 = ~(a + b);", "uint256 r8 = (a * b) ** 2;", "uint256 r9 = a + b << 1;", "(a + b));",
              "uint256 s1 = (x + y) * c;", "uint256 s2 = a + (f ? x : y);", "uint256 s3 = a - (b - c);",
              "uint256 s4 = a + b * c;", "uint256 s5 = a + b + c;", "uint256 s6 = a + (b + c);",
              "uint256 s7 = f ? a + b : c;", "uint256 t1 = uint256(1) + x;", "uint256 t2 = uint256(small) * x;",
              "return t1 - t2;", "i = i + 1", "total += i * 2;", "if (total + n > limit)",
              "emit Moved(total - limit);", "arr.push(total.div(2) * 3);"],
    "v07": ["supply = supply + amount;", "count = count + 1;", "supply = supply - amount;",
            "count = uint256(tiny) + count;", "require((c = a + b) >= a, \"add\");"],
}


def _variant_text(key: str) -> str:
    plans_rec = _strip(key)
    assert plans_rec["status"] == "ok", plans_rec["reason"]
    return _render(key).decode("utf-8")


@lru_cache(maxsize=None)
def _render(key: str) -> bytes:
    res = _compiled(key)
    ast = SolidityAst(copy.deepcopy(res.output), res.contents, res.version, normalize=False)
    todo, _ = S.replaceable_calls(ast, R2Detector(ast), res.main)
    plans = S.make_plans(ast, todo)
    return S.Renderer(ast, res.contents[res.main], plans).render_file(ast.units[res.main])


@pytest.mark.parametrize("key", sorted(STRIP_EXPECTED))
def test_strip_text_and_ast(key):
    text = _variant_text(key)
    for line in STRIP_EXPECTED[key]:
        assert line in text, line
    rec = _strip(key)
    assert all(r["binop_src_variant"] for r in rec["replaced"])


def test_strip_counts_and_skips():
    oz1, oz3, cases = _strip("oz1"), _strip("oz3"), _strip("cases")
    assert len(oz1["replaced"]) == 9 and oz1["skipped_calls"] == []
    assert sorted(c["skip"] for c in oz3["skipped_calls"]) == ["inside_r2_function", "message_not_literal", "rejected"]
    assert sum(r["cast"] for r in cases["replaced"]) == 2
    assert {r["form"] for r in oz1["replaced"]} == {"bound", "static", "internal"}


def test_ast_check_catches_missing_parentheses(monkeypatch):
    """Bản gỡ bỏ ngoặc ở vế phải (``x - a + b``) đổi cây AST: phải bị bắt (``ast_diff_mismatch``)."""
    monkeypatch.setattr(S.Renderer, "_context_wrap", lambda self, call: False)
    res = _compiled("cases")
    rec = S.strip_file(res.output, res.contents, res.version, res.main,
                       lambda new: compile_file(FIX / FILES["cases"][0], res.version, overrides={res.main: new}))
    assert rec["status"] == "ast_diff_mismatch", rec["status"]


def test_ast_check_requires_every_replacement():
    res = _compiled("oz1")
    ast = SolidityAst(copy.deepcopy(res.output), res.contents, res.version, normalize=False)
    todo, _ = S.replaceable_calls(ast, R2Detector(ast), res.main)
    plans = S.make_plans(ast, todo)
    S.Renderer(ast, res.contents[res.main], plans).render_file(ast.units[res.main])
    found, diff = S.ast_match(res.output, res.output, res.main, plans)   # AST không đổi: lời gọi chưa thành phép tính
    assert found is None and "BinaryOperation" in diff


# ---------------------------------------------------------------------------
# 3. Nhãn L2 và sample-v2
# ---------------------------------------------------------------------------

@lru_cache(maxsize=None)
def _labelled(key: str):
    _compiled(key)
    name, version = FILES[key]
    return label_file(FIX / name, version)


def _by_fn(samples):
    return {s["function"]: s for s in samples}


def test_labels_match_spec_example():
    """Bảng của mục 4.3: transfer có nhãn ở nút 2, 3; buy ở nút 1, 3, 5, 6; nút 4 (``+=`` có sẵn) nhãn 0."""
    samples, _ = _labelled("oz1")
    s = _by_fn(samples)
    text = (FIX / "r2_oz1_v04.sol").read_bytes()
    for fn, want_ops, cand in (("transfer", [["-"], ["+"]], 2), ("buy", [["*"], ["+"], ["*"], ["+"]], 5)):
        assert s[fn]["variant"] == "stripped"
        assert [lab["ops"] for lab in s[fn]["statement_labels"]] == want_ops
        assert len(s[fn]["statement_arith"]) == cand
    labelled = {lab["stmt_src"] for lab in s["buy"]["statement_labels"]}
    unlabelled = [a for a in s["buy"]["statement_arith"] if a["stmt_src"] not in labelled]
    assert len(unlabelled) == 1 and unlabelled[0]["ops"] == ["+"]
    assert s["plain"]["variant"] == "original_unguarded"
    assert s["plain"]["neutral_source"] == "unguarded_in_safemath_contract"
    assert s["buy"]["sample_id"] == "fixture__Token__buy__strip-R2"
    assert {x["form"] for x in s["buy"]["sbp"]} == {"bound", "static"}
    assert text  # tệp gốc không bị sửa


def test_excluded_reasons():
    _, ex1 = _labelled("oz1")
    _, ex3 = _labelled("oz3")
    assert {(e["function"], e["excluded_reason"]) for e in ex1} == {
        ("safeMul", "sbp_helper"), ("safeSub", "sbp_helper"), ("safeAdd", "sbp_helper")}
    assert {(e["function"], e["excluded_reason"]) for e in ex3} == {
        ("unsafe", "unrecognized_safe_call"), ("message", "message_not_literal")}


@pytest.mark.parametrize("key", sorted(FILES))
def test_every_sample_validates(key):
    samples, _ = _labelled(key)
    assert samples
    for s in samples:
        assert validate_sample(s) == [], s["sample_id"]
        assert s["schema_version"] == "sample-v2" and s["vulnerability"] == "integer-overflow"


def test_sample_v2_validator_rejects_bad_records():
    samples, _ = _labelled("oz1")
    good = _by_fn(samples)["buy"]
    neutral = _by_fn(samples)["plain"]
    bad = copy.deepcopy(good)
    bad["statement_labels"][0]["stmt_src"] = "0:1:0"
    assert any("statement_arith" in i.message or "function_src" in i.message for i in validate_sample(bad))
    bad = copy.deepcopy(good)
    bad["statement_labels"][0]["ops"] = ["-"]
    assert "statement_labels[0].ops" in {i.path for i in validate_sample(bad)}
    bad = copy.deepcopy(good)
    bad["sample_id"] = bad["sample_id"].replace("strip-R2", "orig")
    assert "sample_id" in {i.path for i in validate_sample(bad)}
    bad = copy.deepcopy(neutral)
    bad["statement_labels"] = copy.deepcopy(good["statement_labels"])
    assert "statement_labels" in {i.path for i in validate_sample(bad)}
    bad = copy.deepcopy(good)
    bad["solc_version"] = "0.8.34"
    assert "solc_version" in {i.path for i in validate_sample(bad)}
    bad = copy.deepcopy(good)
    bad["sbp"][0]["type"] = "R1a"
    assert validate_sample(bad)


# ---------------------------------------------------------------------------
# 4. graph-v2
# ---------------------------------------------------------------------------

def test_export_graph_v2_integer_overflow(tmp_path):
    from sbpvd.graph.export import _AstCache, export_sample

    samples, _ = _labelled("oz1")
    s = _by_fn(samples)
    # label_file biên dịch trong thư mục tạm của nó: dựng lại compiler cùng gốc đó qua đường dẫn tuyệt đối
    import sbpvd.data.label_io as L

    name, version = FILES["oz1"]
    unit = tmp_path / name
    unit.write_bytes((FIX / name).read_bytes())
    res = compile_file(unit, version)
    rec = S.strip_file(res.output, res.contents, res.version, res.main,
                       lambda new: compile_file(unit, version, overrides={res.main: new}))
    vpath = tmp_path / "v" / name
    vpath.parent.mkdir()
    vpath.write_bytes(_render("oz1"))
    var = {**rec, "unit_path": name, "file": res.main, "variant_path": f"v/{name}"}
    cache = _AstCache(make_compiler(tmp_path, None, [var]))
    for fn in ("buy", "plain"):
        sample = {**s[fn], "file_path": f"v/{name}" if s[fn]["variant"] == "stripped" else name}
        graph, skip = export_sample(sample, cache, "graph-v2")
        assert skip is None, skip
        assert graph["schema_version"] == "graph-v2" and graph["vulnerability"] == "integer-overflow"
        pos = [n for n in graph["nodes"] if n["label"] == 1]
        assert len(pos) == len(sample["statement_labels"]) and all(n["arith_ops"] for n in pos)
        cand = [n for n in graph["nodes"] if n["arith_ops"]]
        assert len(cand) == len(sample["statement_arith"])
    assert L.VULNERABILITY == "integer-overflow"
