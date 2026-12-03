"""Test D-03: nhận diện SBP (R1a, R1b) và bộ nhận diện lời gọi ra ngoài dùng chung.

1. Đúng 100% với đáp án của bộ fixture P-02 (`guards`, `sbp`, `strip` trong expected_labels.json), trên mọi
   phiên bản solc ghi trong `compile_versions`.
2. Từng lý do từ chối và từng dạng được nhận, trên mã tự viết nhỏ.
3. `call_kind` khớp đáp án fixture theo cả hai chiều, và các ca "không tính là lời gọi ra ngoài".
4. Chạy hàng loạt trên corpus giả: mỗi tệp phân tích đúng một lần, kết quả ổn định từng byte, báo cáo và mẫu kiểm tra tay.

Chạy trong implement/: python -m pytest tests/test_sbp_detect.py
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import pytest

from sbpvd.data import sbp_detect as sd
from sbpvd.data.calls import CallDetector
from sbpvd.solidity.ast_loader import SolidityAst
from sbpvd.solidity.compile import compile_file

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "sbp"
EXPECTED = json.loads((FIXTURE_DIR / "expected_labels.json").read_text(encoding="utf-8"))
CASES = [pytest.param(fx, v, id=f"{fx['file']}@{v}") for fx in EXPECTED["fixtures"] for v in fx["compile_versions"]]


def load(path: Path | str, version: str) -> tuple[SolidityAst, str]:
    res = compile_file(path, version).raise_for_error()
    return SolidityAst(res.output, res.contents, res.version), res.main


def records_of(path: Path | str, version: str) -> tuple[SolidityAst, list[dict]]:
    ast, main = load(path, version)
    return ast, sd.analyze(ast, [main])[0]


def detect(tmp_path: Path, body: str, version: str = "0.8.34", name: str = "T.sol") -> list[dict]:
    pragma = "pragma solidity ^0.8.0;" if version.startswith("0.8") else f"pragma solidity {version};"
    path = tmp_path / name
    path.write_text(f"// SPDX-License-Identifier: MIT\n{pragma}\n{body}\n", encoding="utf-8")
    return records_of(path, version)[1]


def cands(records: list[dict], function: str | None = None) -> list[dict]:
    return [c for r in records if function in (None, r["function"]) for c in r["sbp"]]


def one(records: list[dict], function: str) -> dict:
    found = cands(records, function)
    assert len(found) == 1, found
    return found[0]


# ---------------------------------------------------------------------------
# 1. Bộ fixture P-02
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("fx,version", CASES)
def test_fixture_guards_match_expected(fx, version):
    """Mỗi modifier và khóa nội tuyến trong `guards` được nhận/từ chối đúng; không có ứng viên ngoài danh sách."""
    ast, recs = records_of(FIXTURE_DIR / fx["file"], version)
    r1a = {}
    for r in recs:
        for c in r["sbp"]:
            if c["type"] == "R1a":
                key = ("modifier", c["modifier_contract"], c["name"], c["modifier_line"])
                assert r1a.setdefault(key, c)["accepted"] == c["accepted"]
    r1b = {("inline", r["contract"], r["function"], c["line"]): c for r in recs for c in r["sbp"] if c["type"] == "R1b"}
    want = {}
    for g in fx.get("guards", []):
        key = (g["kind"], g["contract"], g["name"] if g["kind"] == "modifier" else g["function"], g["line"])
        want[key] = g
    assert set(r1a) | set(r1b) == set(want), fx["file"]
    for key, g in want.items():
        got = (r1a if key[0] == "modifier" else r1b)[key]
        assert got["accepted"] == g["accepted"], key
        if g["accepted"]:
            assert (got["pattern"], got["lock_var"]) == (g["pattern"], g["lock_var"]), key
            assert [h["function"] for h in got.get("helpers", [])] == g.get("helpers", []), key
        else:
            assert got["reject_reason"] == g["reject_reason"], key


@pytest.mark.parametrize("fx,version", CASES)
def test_fixture_function_sbp_and_strip_spans(fx, version):
    """Hàm có SBP được nhận đúng như `sbp`; hàm khác không có SBP nào được nhận; span gỡ khớp `strip`."""
    ast, recs = records_of(FIXTURE_DIR / fx["file"], version)
    got = {(r["contract"], r["function"]): [c for c in r["sbp"] if c["accepted"]] for r in recs}
    for fn in fx["functions"]:
        key = (fn["contract"], fn["function"])
        accepted = got.get(key, [])
        assert sorted((c["type"], c["name"], c["line"]) for c in accepted) == \
            sorted((s["type"], s["name"], s["line"]) for s in fn.get("sbp", [])), key
        if fn["outcome"] != "stripped":
            continue
        ops = fn["strip"]
        if accepted[0]["type"] == "R1a":
            (op,) = ops
            assert ast.text(accepted[0]["removed_src"]) == op["remove"]
            assert ast.span(accepted[0]["removed_src"]).start_line == op["line"]
        else:
            spans = [ast.span(s) for s in accepted[0]["removed_src"]]
            assert [(s.start_line, s.end_line) for s in spans] == [(op["start_line"], op["end_line"]) for op in ops]
            for s, op in zip(accepted[0]["removed_src"], ops):
                assert ast.text(s).splitlines()[0].strip() == op["text"]
            assert accepted[0]["external_call_inside"] is True


@pytest.mark.parametrize("fx,version", CASES)
def test_fixture_helpers_are_the_excluded_sbp_helper_functions(fx, version):
    ast, recs = records_of(FIXTURE_DIR / fx["file"], version)
    helpers = {(h["contract"], h["function"], ast.span(h["src"]).start_line)
               for c in cands(recs) if c["accepted"] for h in c.get("helpers", [])}
    want = {(f["contract"], f["function"], f["line"]) for f in fx["functions"] if f.get("excluded_reason") == "sbp_helper"}
    assert helpers == want


def test_universe_skips_constructor_library_interface(tmp_path):
    recs = detect(tmp_path, """
interface I { function f() external; }
library L { function g(uint x) internal pure returns (uint) { return x; } }
contract C {
    bool private locked;
    modifier nonReentrant() { require(!locked); locked = true; _; locked = false; }
    constructor() nonReentrant {}
    function h() external nonReentrant {}
}""")
    assert [(r["contract"], r["function"]) for r in recs] == [("C", "h")]


# ---------------------------------------------------------------------------
# 2. Từng dạng được nhận và từng lý do từ chối
# ---------------------------------------------------------------------------

GUARD_CONTRACT = """
interface IERC20 {{ function transfer(address to, uint256 amount) external returns (bool); }}
contract C {{
    IERC20 public token;
{state}
    modifier {name}() {{
{body}
    }}
    function f() external {name} {{ token.transfer(msg.sender, 1); }}
}}"""


def modifier_case(tmp_path, state: str, body: str, name: str = "nonReentrant", version: str = "0.8.34") -> dict:
    src = GUARD_CONTRACT.format(state=state, body=body, name=name)
    return one(detect(tmp_path, src, version), "f")


@pytest.mark.parametrize("state,body,pattern,lock", [
    # OpenZeppelin 3.x: cờ bool ngược nghĩa (true = chưa vào)
    ("    bool private _notEntered = true;",
     "require(_notEntered, \"r\"); _notEntered = false; _; _notEntered = true;", "flag", "_notEntered"),
    # hằng khóa là biến constant; kiểm tra bằng if … revert lỗi tùy chọn
    ("    uint256 private constant NOT_ENTERED = 1; uint256 private constant ENTERED = 2;\n"
     "    uint256 private _status = NOT_ENTERED; error Reentrant();",
     "if (_status == ENTERED) { revert Reentrant(); } _status = ENTERED; _; _status = NOT_ENTERED;", "flag", "_status"),
    # có thêm câu lệnh khác (kiểm tra quyền) vẫn nhận; tên modifier không quan trọng
    ("    bool private mutex; address public owner;",
     "require(msg.sender == owner); require(!mutex); mutex = true; _; mutex = false;", "flag", "mutex"),
    # bộ đếm với ++v và v = v + 1
    ("    uint256 private counter;",
     "++counter; uint256 local = counter; _; require(counter == local);", "counter", "counter"),
    ("    uint256 private counter;",
     "counter = counter + 1; uint256 local = counter; _; assert(local == counter);", "counter", "counter"),
])
def test_r1a_accepted_forms(tmp_path, state, body, pattern, lock):
    c = modifier_case(tmp_path, state, body, name="guarded")
    assert (c["accepted"], c["pattern"], c["lock_var"]) == (True, pattern, lock)


def test_r1a_openzeppelin_5_helpers_with_custom_error(tmp_path):
    c = modifier_case(tmp_path, """    uint256 private constant NOT_ENTERED = 1;
    uint256 private constant ENTERED = 2;
    uint256 private _status = NOT_ENTERED;
    error ReentrancyGuardReentrantCall();
    function _nonReentrantBefore() private {
        if (_status == ENTERED) { revert ReentrancyGuardReentrantCall(); }
        _status = ENTERED;
    }
    function _nonReentrantAfter() private { _status = NOT_ENTERED; }""",
        "_nonReentrantBefore(); _; _nonReentrantAfter();")
    assert (c["accepted"], c["pattern"]) == (True, "flag-via-helpers")
    assert [h["function"] for h in c["helpers"]] == ["_nonReentrantBefore", "_nonReentrantAfter"]


def test_r1a_helper_depth_limit(tmp_path):
    state = """    bool private locked;
    function _a() private { _b(); }
    function _b() private { _c(); }
    function _c() private { require(!locked); locked = true; }
    function _unlock() private { locked = false; }"""
    c = modifier_case(tmp_path, state, "_a(); _; _unlock();")
    assert (c["accepted"], c["reject_reason"]) == (False, "no_lock_pattern")  # _c ở cấp 3: không được thay


@pytest.mark.parametrize("state,body,reason", [
    ("    bool private locked;", "require(!locked); locked = true; _; locked = false; _;", "placeholder_count"),
    ("    bool private locked;", "if (!locked) { locked = true; _; locked = false; }", "placeholder_count"),
    ("    bool private locked;", "locked = true; _; locked = false;", "no_lock_check"),
    ("    bool private locked;", "require(!locked); locked = true; _;", "lock_not_released"),
    ("    bool private locked;", "require(locked); locked = true; _; locked = false;", "check_does_not_block"),
    ("    mapping(address => bool) private busy;",
     "require(!busy[msg.sender]); busy[msg.sender] = true; _; busy[msg.sender] = false;", "lock_var_not_state"),
    ("    bool private constant locked = false;", "require(!locked); _;", "no_lock_pattern"),
    ("", "assembly { if tload(0) { revert(0, 0) } tstore(0, 1) } _; assembly { tstore(0, 0) }", "assembly_lock"),
    ("    address public owner;", "require(msg.sender == owner); _;", "no_lock_pattern"),
])
def test_r1a_reject_reasons(tmp_path, state, body, reason):
    c = modifier_case(tmp_path, state, body)
    assert (c["accepted"], c["reject_reason"]) == (False, reason)


def test_r1a_lock_like_name_is_not_enough_and_plain_modifiers_are_not_recorded(tmp_path):
    recs = detect(tmp_path, """
contract C {
    address public owner;
    modifier onlyOwner() { require(msg.sender == owner); _; }
    modifier noReentrancy() { require(msg.sender == owner); _; }
    function a() external onlyOwner {}
    function b() external noReentrancy {}
}""")
    assert cands(recs, "a") == []
    c = one(recs, "b")
    assert (c["accepted"], c["reject_reason"]) == (False, "no_lock_pattern")


def test_r1a_override_in_most_derived_contract_wins(tmp_path):
    recs = detect(tmp_path, """
contract Guard {
    bool private locked;
    modifier nonReentrant() virtual { require(!locked); locked = true; _; locked = false; }
}
contract Base is Guard {
    function f() external nonReentrant {}
}
contract Final is Base {
    modifier nonReentrant() override { _; }
}""")
    c = one(recs, "f")
    assert (c["accepted"], c["reject_reason"], c.get("overridden")) == (False, "no_lock_pattern", True)


def test_r1a_inherited_from_other_file(tmp_path):
    (tmp_path / "Guard.sol").write_text("""// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
abstract contract Guard {
    uint256 private _status = 1;
    modifier nonReentrant() { require(_status != 2, "r"); _status = 2; _; _status = 1; }
}""", encoding="utf-8")
    recs = detect(tmp_path, 'import "./Guard.sol";\ncontract V is Guard { function f() external nonReentrant {} }')
    c = one(recs, "f")
    assert (c["accepted"], c["modifier_contract"], c["modifier_file"]) == (True, "Guard", "Guard.sol")


INLINE = """
interface IERC20 {{ function transfer(address to, uint256 amount) external returns (bool);
                   function balanceOf(address a) external view returns (uint256); }}
contract C {{
    IERC20 public token;
    bool private locked;
    uint256 private mutex;
    mapping(address => bool) private busy;
    bool private done;
    event E();
    function f(uint256 x) external returns (uint256) {{
{body}
    }}
}}"""


def inline_case(tmp_path, body: str, version: str = "0.8.34") -> list[dict]:
    return cands(detect(tmp_path, INLINE.format(body=body), version), "f")


def test_r1b_accepted_with_trailing_emit_and_return(tmp_path):
    (c,) = inline_case(tmp_path, """
        if (locked) revert("busy");
        locked = true;
        uint256 before = token.balanceOf(address(this));
        token.transfer(msg.sender, x);
        locked = false;
        emit E();
        return before;""")
    assert (c["accepted"], c["pattern"], c["lock_var"], c["external_call_inside"]) == (True, "flag", "locked", True)
    assert len(c["removed_src"]) == 3


def test_r1b_without_external_call_is_still_accepted(tmp_path):
    (c,) = inline_case(tmp_path, "require(mutex == 0); mutex = 1; x += 1; mutex = 0; return x;")
    assert (c["accepted"], c["external_call_inside"]) == (True, False)


def test_r1b_throw_on_solc_04(tmp_path):
    path = tmp_path / "Old.sol"
    path.write_text("""pragma solidity 0.4.26;
contract Token { function transfer(address to, uint a) public returns (bool); }
contract C {
    Token t;
    bool locked;
    function f(uint x) public {
        if (locked) throw;
        locked = true;
        t.transfer(msg.sender, x);
        locked = false;
    }
}
""", encoding="utf-8")
    (c,) = cands(records_of(path, "0.4.26")[1], "f")
    assert (c["accepted"], c["pattern"], c["external_call_inside"]) == (True, "flag", True)


@pytest.mark.parametrize("body,reason", [
    ("mutex = 1; token.transfer(msg.sender, x); mutex = 0; return x;", "no_lock_check"),
    ("require(!locked); locked = true; token.transfer(msg.sender, x); locked = false; x += 1; return x;",
     "reset_not_last"),
    ("token.transfer(msg.sender, 1); require(!locked); locked = true; token.transfer(msg.sender, x); "
     "locked = false; return x;", "call_before_lock"),
    ("require(locked); locked = true; token.transfer(msg.sender, x); locked = false; return x;",
     "check_does_not_block"),
    ("if (x > 0) { require(!locked); locked = true; token.transfer(msg.sender, x); locked = false; } return x;",
     "nested_lock"),
    ("require(!locked); locked = true; token.transfer(msg.sender, x); if (x > 1) { locked = false; } return x;",
     "nested_lock"),
    ("require(!locked); locked = true; token.transfer(msg.sender, x); return x;", "lock_not_released"),
    ("require(!busy[msg.sender]); busy[msg.sender] = true; token.transfer(msg.sender, x); busy[msg.sender] = false; "
     "return x;", "lock_var_not_state"),
])
def test_r1b_reject_reasons(tmp_path, body, reason):
    (c,) = inline_case(tmp_path, body)
    assert (c["accepted"], c["reject_reason"]) == (False, reason)


def test_r1b_one_shot_flag_without_lock_name_is_not_recorded(tmp_path):
    assert inline_case(tmp_path, "require(!done); done = true; token.transfer(msg.sender, x); return x;") == []


# ---------------------------------------------------------------------------
# 3. Bộ nhận diện lời gọi ra ngoài (P-02 mục 6.1)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("fx,version", CASES)
def test_call_kind_matches_fixture_positives_both_ways(fx, version):
    ast, main = load(FIXTURE_DIR / fx["file"], version)
    det = CallDetector(ast)
    fns = {(ast.enclosing(f, "ContractDefinition")["name"], ast.function_name(f)): f
           for f in ast.find_all("FunctionDefinition")}
    for fn in fx["functions"]:
        if fn["outcome"] != "stripped":
            continue
        calls = [(ast.span(c).start_line, k) for c, k in det.calls(fns[(fn["contract"], fn["function"])]["body"])]
        for p in fn["positives"]:
            inside = [k for line, k in calls if p["start_line"] <= line <= p["end_line"]]
            assert inside and inside[0] == p["call_kind"], (fn["function"], p)
        spans = [(p["start_line"], p["end_line"]) for p in fn["positives"]]
        assert all(any(a <= line <= b for a, b in spans) for line, _ in calls), fn["function"]


def test_call_kind_edge_cases(tmp_path):
    path = tmp_path / "Calls.sol"
    path.write_text("""// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IERC20 { function transfer(address to, uint256 a) external returns (bool);
                   function balanceOf(address a) external view returns (uint256); }
library Address { function functionCall(address t, bytes memory d) internal returns (bytes memory) {
    (bool ok, bytes memory r) = t.call(d); require(ok); return r; } }
contract Child { uint256 public value; function poke() external {} }
contract ERC721 { function _safeMint(address to, uint256 id) internal {} }
contract C is ERC721 {
    using Address for address;
    IERC20 public token; Child public child;
    function touch() public {}
    function f(address a, address payable p, bytes memory d) external {
        token.transfer(a, 1);                    // 14 external-call
        token.balanceOf(a);                      // 15 view
        child.value();                           // 16 getter
        this.touch();                            // 17 this
        a.staticcall(d);                         // 18 staticcall
        new Child();                             // 19 new
        keccak256(d);                            // 20 builtin
        a.functionCall(d);                       // 21 wrapper (using for)
        Address.functionCall(a, d);              // 22 wrapper (trực tiếp)
        _safeMint(a, 1);                         // 23 wrapper (hàm nội bộ của ERC721)
        a.call{value: 1, gas: 5000}(d);          // 24 low-level-call-value
        a.call{gas: 5000}(d);                    // 25 low-level-call
        a.delegatecall(d);                       // 26 delegatecall
        p.send(1); p.transfer(1);                // 27 send, transfer
        child.poke{gas: 1000}();                 // 28 external-call
    }
}
""", encoding="utf-8")
    ast, _ = load(path, "0.8.34")
    det = CallDetector(ast)
    fn = next(f for f in ast.find_all("FunctionDefinition") if f.get("name") == "f")
    got = [(ast.span(c).start_line, k) for c, k in det.calls(fn["body"])]
    assert got == [(14, "external-call"), (21, "wrapper"), (22, "wrapper"), (23, "wrapper"),
                   (24, "low-level-call-value"), (25, "low-level-call"), (26, "delegatecall"),
                   (27, "send"), (27, "transfer"), (28, "external-call")]
    stmt = fn["body"]["statements"][13]
    assert det.statement_kind(stmt) == ("send", 1)


def test_call_kind_legacy_04_syntax(tmp_path):
    path = tmp_path / "Old.sol"
    path.write_text("""pragma solidity 0.4.26;
contract Token { function transfer(address to, uint a) public returns (bool); }
contract C {
    Token t;
    function f(address a) public {
        a.call.value(1)();                       // 6
        a.call.gas(100)();                       // 7
        a.callcode(bytes4(0));                   // 8
        t.call.value(1)();                       // 9 thành viên address gọi trên biến kiểu hợp đồng
        t.transfer(a, 1);                        // 10 hàm của hợp đồng
        a.transfer(1);                           // 11 address
    }
}
""", encoding="utf-8")
    ast, _ = load(path, "0.4.26")
    det = CallDetector(ast)
    fn = next(f for f in ast.find_all("FunctionDefinition") if f.get("name") == "f")
    assert [(ast.span(c).start_line, k) for c, k in det.calls(fn["body"])] == [
        (6, "low-level-call-value"), (7, "low-level-call"), (8, "delegatecall"), (9, "low-level-call-value"),
        (10, "external-call"), (11, "transfer")]


# ---------------------------------------------------------------------------
# 4. Chạy hàng loạt trên corpus giả
# ---------------------------------------------------------------------------

STATUS_COLUMNS = ["contract_uid", "source_dataset", "source_ref", "local_path", "sha256", "status",
                  "unit_path", "solc_version", "error_kind", "error", "key"]


def fake_corpus(tmp_path: Path) -> Path:
    """Dự án 2 tệp (hợp đồng kế thừa khóa ở tệp khác) + 2 tệp phẳng (một tệp lỗi biên dịch được bỏ qua)."""
    proj = tmp_path / "data" / "raw" / "sbp_dataset" / "p1"
    flat = tmp_path / "data" / "raw" / "smartbugs_wild"
    proj.mkdir(parents=True)
    flat.mkdir(parents=True)
    (proj / "ReentrancyGuard.sol").write_bytes((FIXTURE_DIR / "f06_r1a_inherited_guard.sol").read_bytes()
                                               .split(b"contract Bank")[0])
    (proj / "Bank.sol").write_text("""// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
contract Bank is ReentrancyGuard {
    function pay(IPayer p) public nonReentrant { p.pay(msg.sender, 1); }
}
""", encoding="utf-8")
    for name in ("f07_r1b_inline_lock.sol", "f12_neutral_no_sbp.sol"):
        (flat / name).write_bytes((FIXTURE_DIR / name).read_bytes())
    rows = []
    for ds, uid, local, unit, status in (
            ("sbp_dataset", "sbp-p1", "data/raw/sbp_dataset/p1/Bank.sol", "data/raw/sbp_dataset/p1/Bank.sol", "ok"),
            ("sbp_dataset", "sbp-p1", "data/raw/sbp_dataset/p1/ReentrancyGuard.sol", "data/raw/sbp_dataset/p1/Bank.sol", "ok"),
            ("smartbugs_wild", "sbw-a", "data/raw/smartbugs_wild/f07_r1b_inline_lock.sol",
             "data/raw/smartbugs_wild/f07_r1b_inline_lock.sol", "ok"),
            ("smartbugs_wild", "sbw-b", "data/raw/smartbugs_wild/f12_neutral_no_sbp.sol", "", "error")):
        rows.append({"contract_uid": uid, "source_dataset": ds, "source_ref": local.split("/", 3)[3], "local_path": local,
                     "sha256": hashlib.sha256((tmp_path / local).read_bytes()).hexdigest(), "status": status, "unit_path": unit,
                     "solc_version": "0.8.34" if status == "ok" else "", "error_kind": "", "error": "", "key": "k"})
    status = tmp_path / "status.csv"
    with status.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=STATUS_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return status


def test_batch_on_fake_corpus_is_stable_and_assigns_each_file_once(tmp_path):
    status = fake_corpus(tmp_path)
    kw = dict(status_path=status, base=tmp_path, cache_dir=tmp_path / "cache", workers=2, log=lambda *_: None)
    run1 = sd.run_batch(hits_path=tmp_path / "h1.jsonl", run_path=tmp_path / "r1.json", **kw)
    run2 = sd.run_batch(hits_path=tmp_path / "h2.jsonl", run_path=tmp_path / "r2.json", **kw)
    assert (tmp_path / "h1.jsonl").read_bytes() == (tmp_path / "h2.jsonl").read_bytes()
    assert run1["errors"] == [] and run1["units"] == 2 and run2["solc_runs"] == 0
    recs = sd.read_hits(tmp_path / "h1.jsonl")
    assert [(r["source_ref"], r["contract"], r["function"]) for r in recs] == [
        ("p1/Bank.sol", "Bank", "pay"), ("f07_r1b_inline_lock.sol", "Pool", "exit")]
    bank = recs[0]
    assert bank["sbp"][0]["accepted"] and bank["sbp"][0]["modifier_file"] == "@openzeppelin/contracts/security/ReentrancyGuard.sol"
    assert bank["local_path"] == "data/raw/sbp_dataset/p1/Bank.sol" and bank["unit_path"] == bank["local_path"]
    assert run1["counts"]["files"] == 3 and run1["counts"]["functions:smartbugs_wild"] == 2
    report = sd.render_report(recs, run1)
    assert "| **Tổng** | 3 | 3 | 2 | 2 | 66.7% | 1 | 1 | 0 |" in report
    a, r = sd.audit_sample(recs, n=30, seed=0)
    assert len(a) == 2 and r == []
    assert sd.render_audit(a, r, 0) == sd.render_audit(*sd.audit_sample(recs, n=30, seed=0), 0)


def test_cli_file(capsys):
    assert sd.main(["file", str(FIXTURE_DIR / "f04_r1a_helper_functions.sol"), "--version", "0.8.34"]) == 0
    out = capsys.readouterr().out
    assert "Swapper.swap" in out and "NHẬN (flag-via-helpers, khóa _status, trợ giúp _nonReentrantBefore" in out


def test_r1a_counter_dydx_variant(tmp_path):
    c = modifier_case(tmp_path, "    uint256 private _guardCounter;",
                      "uint256 localCounter = _guardCounter + 1; _guardCounter = localCounter; _; "
                      "require(_guardCounter == localCounter, \"r\");")
    assert (c["accepted"], c["pattern"], c["lock_var"]) == (True, "counter", "_guardCounter")


def test_builtins_never_resolve_to_normalized_nodes():
    """solc 0.4.x: id dương của hàm dựng sẵn có thể trùng id mới do G-01 cấp khi chuẩn hóa (`now` → `block.timestamp`)."""
    from sbpvd.data.calls import declaration
    for fx in EXPECTED["fixtures"]:
        for version in fx["compile_versions"]:
            ast, _ = load(FIXTURE_DIR / fx["file"], version)
            for n in ast.find_all("Identifier"):
                if n.get("name") in ("require", "assert", "revert", "now", "msg", "block", "keccak256"):
                    assert declaration(ast, n) is None, (fx["file"], version, n["name"])


def test_counter_guard_on_solc_04_with_now(tmp_path):
    """Hồi quy: mẫu OpenZeppelin 2.x trên 0.4.x, trong tệp có `now`, từng bị từ chối do trùng id."""
    uses = "\n".join(f"    function t{i}() public view returns (uint) {{ return now + {i}; }}" for i in range(40))
    path = tmp_path / "Old.sol"
    path.write_text(f"""pragma solidity 0.4.26;
contract Token {{ function transfer(address to, uint a) public returns (bool); }}
contract C {{
    Token t;
    uint256 private _guardCounter = 1;
{uses}
    modifier nonReentrant() {{
        _guardCounter += 1;
        uint256 localCounter = _guardCounter;
        _;
        require(localCounter == _guardCounter);
    }}
    function f(uint x) public nonReentrant {{ t.transfer(msg.sender, x); }}
}}
""", encoding="utf-8")
    (c,) = cands(records_of(path, "0.4.26")[1], "f")
    assert (c["accepted"], c["pattern"]) == (True, "counter")


def test_r1a_delete_releases_lock(tmp_path):
    c = modifier_case(tmp_path, "    bool private __reMutex;",
                      "require(!__reMutex); __reMutex = true; _; delete __reMutex;")
    assert (c["accepted"], c["pattern"], c["lock_var"]) == (True, "flag", "__reMutex")
