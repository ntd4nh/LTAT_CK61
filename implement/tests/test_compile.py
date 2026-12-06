"""Test bộ biên dịch dùng chung và biên dịch hàng loạt (việc D-02).

1. Pragma: đọc đúng các dạng ``^ ~ >= > < <= =``, ``||``, khoảng ``a - b``, ``0.4.x``, dấu nháy, khoảng trắng chen số;
   thứ tự phiên bản thử (hint → thấp nhất → cao nhất → còn lại → cũ nhất), giới hạn số lần thử.
2. Fixture 0.4.x … 0.8.x được biên dịch bằng đúng phiên bản (chọn tự động theo pragma, và khi truyền ``version``).
3. Dự án nhiều tệp: import tương đối, import tên phẳng, import kiểu ``@openzeppelin/...`` (dự phòng theo tên tệp),
   ``overrides``; ``contents`` cùng khóa với ``output["sources"]`` và nạp được vào ``SolidityAst`` (G-01).
4. Mọi loại lỗi: import thiếu, pragma không hỗ trợ, cú pháp, kiểu, AST quá sâu, timeout, solc chưa cài, UTF-8 sai.
5. Cache: lần hai không gọi solc; đổi nội dung thì biên dịch lại; không lưu lỗi phụ thuộc máy.
6. Hàng loạt: mọi tệp có trạng thái và lý do; chạy lần hai lấy toàn bộ từ cache, ra đúng từng byte; báo cáo.
7. Hai hàm bọc cho G-04 (``export``) và I-03 (``analyze``) chạy được với mã của B mà không cần sửa gì.

Chạy trong implement/: python -m pytest tests/test_compile.py
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import solcx

from sbpvd import env_check
from sbpvd.solidity import compile as C
from sbpvd.solidity.ast_loader import SolidityAst

TESTS = Path(__file__).parent
ROOT = TESTS.parent
ENV_DIR = TESTS / "fixtures" / "env"
SBP_DIR = TESTS / "fixtures" / "sbp"
SOL_DIR = TESTS / "fixtures" / "solidity"
# Chỉ dùng các phiên bản env_check cài sẵn, để test không phụ thuộc mạng.
TEST_VERSIONS = tuple(sorted({e["version"] for e in env_check.load_config()}, key=C.parse_version))
CFG = C.CompileConfig(versions=TEST_VERSIONS, max_attempts=4, timeout_seconds=120)


@pytest.fixture(scope="module", autouse=True)
def _solc_installed():
    installed = {str(v) for v in solcx.get_installed_solc_versions()}
    missing = [v for v in TEST_VERSIONS if v not in installed]
    assert not missing, f"Chưa cài solc {missing}. Chạy: python -m sbpvd.env_check --install"


def never_run(version, standard_input, timeout):
    raise AssertionError("không được gọi solc")


class Counting:
    def __init__(self, inner=C.run_solc):
        self.inner, self.calls = inner, []

    def __call__(self, version, standard_input, timeout):
        self.calls.append(version)
        return self.inner(version, standard_input, timeout)


def write(d: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        p = d / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))
    return d


# ---------------------------------------------------------------------------
# 1. Pragma và thứ tự phiên bản
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("expr, yes, no", [
    ("^0.4.24", ["0.4.24", "0.4.26"], ["0.4.23", "0.5.0"]),
    ("^0.8.0", ["0.8.0", "0.8.34"], ["0.7.6", "0.9.0"]),
    ("^0.4", ["0.4.0", "0.4.26"], ["0.5.0"]),
    ("^1.2.3", ["1.2.3", "1.9.0"], ["2.0.0", "1.2.2"]),
    ("~0.5.1", ["0.5.1", "0.5.17"], ["0.5.0", "0.6.0"]),
    (">=0.4.22 <0.6.0", ["0.4.22", "0.5.17"], ["0.4.21", "0.6.0"]),
    (">0.4.24 <=0.5", ["0.4.25", "0.5.17"], ["0.4.24", "0.6.0"]),
    (">0.4", ["0.5.0"], ["0.4.26"]),
    ("0.4.24", ["0.4.24"], ["0.4.25"]),
    ("=0.6.12", ["0.6.12"], ["0.6.11"]),
    ("0.4", ["0.4.0", "0.4.26"], ["0.5.0"]),
    ("0.4.x", ["0.4.26"], ["0.5.0"]),
    ("*", ["0.4.0", "0.8.34"], []),
    ("0.4.24 - 0.5.2", ["0.4.24", "0.5.2"], ["0.5.3", "0.4.23"]),
    (">=0.6.0 <0.8.0 || ^0.8.10", ["0.6.0", "0.7.6", "0.8.10"], ["0.8.9", "0.5.17"]),
    (">= 0.4.22 < 0.8.0", ["0.7.6"], ["0.8.0"]),
    (">=0.4.22<0.6.0", ["0.5.17"], ["0.6.0", "0.4.21"]),       # không có dấu cách: solc vẫn nhận
])
def test_pragma_ranges(expr, yes, no):
    for v in yes:
        assert C.satisfies(v, [expr]), (expr, v)
    for v in no:
        assert not C.satisfies(v, [expr]), (expr, v)


def test_all_pragmas_of_a_unit_must_hold():
    assert C.satisfies("0.6.12", ["^0.6.0", ">=0.6.2 <0.8.0"])
    assert not C.satisfies("0.7.6", ["^0.6.0", ">=0.6.2 <0.8.0"])


def test_normalize_pragma_like_solc():
    assert C.normalize_pragma('"0.4.20"') == "0.4.20"
    assert C.normalize_pragma("^ 0.4 .2") == "^ 0.4.2"
    assert C.satisfies("0.4.26", [C.normalize_pragma("^ 0.4 .2")])
    assert C.find_pragmas('// pragma solidity ^0.5.0;\n/* pragma solidity 0.6.0; */ pragma solidity ^0.4.24;') == \
        ["^0.4.24"]


def test_bad_pragma_raises():
    with pytest.raises(C.PragmaError):
        C.select_candidates(["abc"], TEST_VERSIONS)


ALL = C.load_config().versions


def test_candidate_order():
    assert C.select_candidates(["^0.4.24"], ALL) == ["0.4.26", "0.4.24"]
    assert C.select_candidates(["^0.8.0"], ALL) == ["0.8.34", "0.8.0"]
    # pragma rộng: thấp nhất, cao nhất, rồi các bản giữa (tối đa 4)
    assert C.select_candidates([">=0.4.24 <0.9.0"], ALL) == ["0.4.26", "0.8.34", "0.5.17", "0.6.12"]
    assert C.select_candidates([">=0.4.24 <0.9.0"], ALL, max_attempts=6) == \
        ["0.4.26", "0.8.34", "0.5.17", "0.6.12", "0.7.6", "0.4.24"]
    # hint đứng đầu khi thỏa pragma, bị bỏ khi không thỏa
    assert C.select_candidates(["^0.6.0"], ALL, hint="0.6.10") == ["0.6.10", "0.6.12", "0.6.0"]
    assert C.select_candidates(["^0.6.0"], ALL, hint="0.7.6") == ["0.6.12", "0.6.0"]
    # không có pragma: mọi phiên bản đều thỏa
    assert C.select_candidates([], ALL)[:2] == ["0.4.26", "0.8.34"]
    # dưới 0.4.24: không hỗ trợ
    assert C.select_candidates(["0.4.18"], ALL) == []
    assert C.select_candidates(["^0.4.11", "^0.4.0"], ALL) == ["0.4.26", "0.4.24"]


def test_config_range_matches_plan():
    cfg = C.load_config()
    assert cfg.versions[0] == "0.4.24" and cfg.versions[-1] == "0.8.34"
    assert set(TEST_VERSIONS) <= set(cfg.versions)   # các bản env_check cài đều được phép


# ---------------------------------------------------------------------------
# 2. Đúng phiên bản trên fixture
# ---------------------------------------------------------------------------

ENV_EXPECT = {"hello_v04.sol": ("0.4.26", "HelloV04"), "hello_v05.sol": ("0.5.17", "HelloV05"),
              "hello_v06.sol": ("0.6.12", "HelloV06"), "hello_v07.sol": ("0.7.6", "HelloV07"),
              "hello_v08.sol": ("0.8.34", "HelloV08")}


@pytest.mark.parametrize("name", sorted(ENV_EXPECT))
def test_env_fixture_compiled_with_matching_version(name):
    version, contract = ENV_EXPECT[name]
    res = C.compile_file(ENV_DIR / name, config=CFG)
    assert res.ok and res.version == version and res.tried == [version]
    assert set(res.contents) == set(res.output["sources"]) == {name}
    assert res.contents[name] == (ENV_DIR / name).read_bytes()
    ast = SolidityAst(res.output, res.contents, res.version)
    assert ast.contract(contract)["name"] == contract


@pytest.mark.parametrize("version", ["0.4.24", "0.4.26", "0.8.34"])
def test_explicit_version_is_used_as_given(version):
    res = C.compile_file(SBP_DIR / "f01_r1a_oz_status.sol", version, config=CFG)
    assert res.ok and res.version == version and res.tried == [version]


def test_every_fixture_compiles_with_a_version_satisfying_its_pragma():
    paths = sorted(SBP_DIR.glob("*.sol")) + sorted(SOL_DIR.glob("*.sol")) + sorted(ENV_DIR.glob("*.sol"))
    seen_minors = set()
    for p in paths:
        res = C.compile_file(p, config=CFG)
        assert res.ok, (p.name, res.error_kind, res.error, res.tried)
        assert C.satisfies(res.version, C.find_pragmas(p.read_text(encoding="utf-8"))), (p.name, res.version)
        seen_minors.add(res.version.rsplit(".", 1)[0])
    assert {"0.4", "0.8"} <= seen_minors


def test_wide_pragma_with_modern_code_reaches_08_on_second_try(tmp_path):
    f = write(tmp_path, {"M.sol": "pragma solidity >=0.4.24 <0.9.0;\n"
                                  "contract M { function f(uint a) public pure returns (uint) { unchecked { return a + 1; } } }\n"})
    res = C.compile_file(f / "M.sol", config=CFG)
    assert res.ok and res.version == "0.8.34" and res.tried == ["0.4.26", "0.8.34"]


# ---------------------------------------------------------------------------
# 3. Dự án nhiều tệp
# ---------------------------------------------------------------------------

def test_relative_import_fixture_loads_in_solidity_ast():
    res = C.compile_file(SOL_DIR / "multi" / "main.sol", config=CFG)
    assert res.ok and res.main == "main.sol"
    assert set(res.contents) == set(res.output["sources"]) == {"main.sol", "lib.sol"}
    ast = SolidityAst(res.output, res.contents, res.version)
    assert set(ast.paths.values()) == {"main.sol", "lib.sol"}


FLAT_PROJECT = {
    "Main.sol": 'pragma solidity ^0.6.0;\nimport "Lib.sol";\nimport "@openzeppelin/contracts/math/SafeMath.sol";\n'
                "contract Main is Lib { using SafeMath for uint; function f(uint a) public pure returns (uint) "
                "{ return g(a).add(1); } }\n",
    "Lib.sol": 'pragma solidity >=0.6.2 <0.8.0;\nimport "./sub/../Base.sol";\n'
               "contract Lib is Base { function g(uint a) internal pure returns (uint) { return h(a); } }\n",
    "Base.sol": "pragma solidity ^0.6.0;\ncontract Base { function h(uint a) internal pure returns (uint) { return a; } }\n",
    "SafeMath.sol": "pragma solidity ^0.6.0;\nlibrary SafeMath { function add(uint a, uint b) internal pure returns (uint) "
                    "{ return a + b; } }\n",
    "Unused.sol": "pragma solidity ^0.6.0;\ncontract Unused {}\n",
}


def test_flat_project_imports_and_basename_fallback(tmp_path):
    write(tmp_path, FLAT_PROJECT)
    res = C.compile_file(tmp_path / "Main.sol", hint="0.6.12", config=CFG)
    assert res.ok and res.version == "0.6.12", (res.error_kind, res.error)
    assert set(res.contents) == set(res.output["sources"]) == \
        {"Main.sol", "Lib.sol", "Base.sol", "@openzeppelin/contracts/math/SafeMath.sol"}
    assert res.contents["@openzeppelin/contracts/math/SafeMath.sol"] == (tmp_path / "SafeMath.sol").read_bytes()
    assert res.pragmas["Lib.sol"] == [">=0.6.2 <0.8.0"]
    SolidityAst(res.output, res.contents, res.version)


def test_overrides_replace_file_content(tmp_path):
    write(tmp_path, FLAT_PROJECT)
    new_base = b"pragma solidity ^0.6.0;\ncontract Base { function h(uint a) internal pure returns (uint) { return a * 2; } }\n"
    res = C.compile_file(tmp_path / "Main.sol", config=CFG, overrides={"Base.sol": new_base})
    assert res.ok and res.contents["Base.sol"] == new_base
    plain = C.compile_file(tmp_path / "Main.sol", config=CFG)
    assert plain.key != res.key


def test_root_can_be_above_the_file(tmp_path):
    write(tmp_path, {"contracts/A.sol": 'pragma solidity ^0.8.0;\nimport "lib/B.sol";\ncontract A is B {}\n',
                     "lib/B.sol": "pragma solidity ^0.8.0;\ncontract B {}\n"})
    res = C.compile_file(tmp_path / "contracts" / "A.sol", root=tmp_path, config=CFG)
    assert res.ok and res.main == "contracts/A.sol" and set(res.contents) == {"contracts/A.sol", "lib/B.sol"}


# ---------------------------------------------------------------------------
# 4. Loại lỗi
# ---------------------------------------------------------------------------

def test_missing_import_is_reported_without_calling_solc(tmp_path):
    write(tmp_path, {"A.sol": 'pragma solidity ^0.8.0;\nimport "Gone.sol";\ncontract A {}\n'})
    res = C.compile_file(tmp_path / "A.sol", config=CFG, runner=never_run)
    assert res.status == "error" and res.error_kind == "missing_import" and "Gone.sol" in res.error
    with pytest.raises(C.CompileError) as e:
        res.raise_for_error()
    assert e.value.kind == "missing_import"


@pytest.mark.parametrize("pragma, detail", [("0.4.17", "không phiên bản nào"), ("^0.3.0", "không phiên bản nào"),
                                            ("banana", "không đọc được pragma")])
def test_unsupported_version(tmp_path, pragma, detail):
    write(tmp_path, {"A.sol": f"pragma solidity {pragma};\ncontract A {{}}\n"})
    res = C.compile_file(tmp_path / "A.sol", config=CFG, runner=never_run)
    assert res.error_kind == "unsupported_version" and detail in res.error and res.tried == []


def test_syntax_error_tries_other_versions_then_reports_first(tmp_path):
    write(tmp_path, {"A.sol": "pragma solidity >=0.4.24 <0.9.0;\ncontract A { function f() public { uint x = ; } }\n"})
    res = C.compile_file(tmp_path / "A.sol", config=CFG)
    assert res.error_kind == "syntax_error" and res.version == "0.4.26"
    assert res.tried == ["0.4.26", "0.8.34", "0.5.17", "0.6.12"] and res.solc_runs == 4
    assert "ParserError" in res.error


def test_type_error(tmp_path):
    write(tmp_path, {"A.sol": "pragma solidity ^0.8.0;\ncontract A { function f() public pure returns (uint) "
                              "{ return undefinedName; } }\n"})
    res = C.compile_file(tmp_path / "A.sol", config=CFG)
    assert res.error_kind == "type_error" and "DeclarationError" in res.error


def test_deep_expression_becomes_output_too_deep(tmp_path):
    """Biểu thức ~1.500 số hạng: JSON của solc quá sâu (G-02 phát hiện). Phải ghi lỗi, không làm dừng cả lô."""
    expr = " + ".join(["a"] * 1500)
    write(tmp_path, {"D.sol": f"pragma solidity ^0.8.0;\ncontract D {{ function f(uint a) public pure returns (uint) "
                              f"{{ return {expr}; }} }}\n"})
    res = C.compile_file(tmp_path / "D.sol", config=CFG)
    assert res.error_kind == "output_too_deep" and res.tried == ["0.8.34"]


def test_deep_expression_too_deep_even_when_json_can_read_it(tmp_path):
    """Giả lập Python 3.12+ (json đọc được JSON rất sâu) bằng cách nâng giới hạn đệ quy: vẫn phải là output_too_deep."""
    import sys
    old = sys.getrecursionlimit()
    sys.setrecursionlimit(20_000)
    try:
        expr = " + ".join(["a"] * 1500)
        write(tmp_path, {"D.sol": f"pragma solidity ^0.8.0;\ncontract D {{ function f(uint a) public pure "
                                  f"returns (uint) {{ return {expr}; }} }}\n"})
        res = C.compile_file(tmp_path / "D.sol", config=CFG)
    finally:
        sys.setrecursionlimit(old)
    assert res.error_kind == "output_too_deep" and res.tried == ["0.8.34"]


def _nested_output(depth):
    """JSON giống đầu ra solc, có độ lồng đúng `depth` (sources + 1 dict nguồn + chuỗi list lồng nhau)."""
    return '{"sources": {"D.sol": ' + "[" * (depth - 2) + "]" * (depth - 2) + "}}"


@pytest.mark.parametrize("depth, kind", [(500, None), (C.MAX_OUTPUT_DEPTH + 1, "output_too_deep"),
                                         (3000, "output_too_deep")])
def test_output_depth_limit_does_not_depend_on_python(tmp_path, depth, kind):
    """Ngưỡng độ sâu cố định: cùng kết quả trên Python 3.11 (json tự hỏng) và 3.12+ (json đọc được)."""
    write(tmp_path, {"D.sol": "pragma solidity ^0.8.0;\ncontract D {}\n"})
    runner = lambda version, standard_input, timeout: _nested_output(depth)
    res = C.compile_file(tmp_path / "D.sol", config=CFG, runner=runner)
    assert res.error_kind == kind and res.tried == ["0.8.34"]


def test_json_depth_is_iterative_and_stops_early():
    deep = []
    for _ in range(50_000):
        deep = [deep]
    assert C.json_depth(deep) == 50_001
    assert C.json_depth(deep, limit=10) == 11
    assert C.json_depth({"a": [1, {"b": "x"}], "c": 2}) == 3
    assert C.json_depth("x") == 0 and C.json_depth({}) == 1
    assert C.json_depth(json.loads(_nested_output(700))) == 700


def test_missing_import_in_dependency_keeps_files_read(tmp_path):
    write(tmp_path, {"A.sol": 'pragma solidity ^0.8.0;\nimport "B.sol";\ncontract A is B {}\n',
                     "B.sol": 'pragma solidity ^0.8.0;\nimport "C.sol";\ncontract B {}\n'})
    res = C.compile_file(tmp_path / "A.sol", config=CFG, runner=never_run)
    assert res.error_kind == "missing_import" and '"C.sol"' in res.error and set(res.contents) == {"A.sol", "B.sol"}


@pytest.mark.parametrize("text, kind", [
    ('{"A.sol": {"content": "pragma solidity ^0.8.0; contract A {}"}}', "etherscan_json"),
    ('{{"language": "Solidity", "sources": {"A.sol": {"content": "contract A {}"}}}}', "etherscan_json"),
    ("# @version 0.2.4\nowner: public(address)\n", "not_solidity"),
])
def test_files_that_are_not_solidity(tmp_path, text, kind):
    (tmp_path / "X.sol").write_text(text, encoding="utf-8")
    res = C.compile_file(tmp_path / "X.sol", config=CFG, runner=never_run)
    assert res.error_kind == kind


def test_invalid_utf8(tmp_path):
    (tmp_path / "A.sol").write_bytes(b"pragma solidity ^0.8.0;\n// \xff\xfe\ncontract A {}\n")
    res = C.compile_file(tmp_path / "A.sol", config=CFG, runner=never_run)
    assert res.error_kind == "encoding_error"


def test_missing_file_is_read_error(tmp_path):
    res = C.compile_file(tmp_path / "nope.sol", config=CFG, runner=never_run)
    assert res.error_kind == "read_error"


def test_timeout_and_missing_solc_are_not_cached(tmp_path):
    write(tmp_path, {"A.sol": "pragma solidity ^0.8.0;\ncontract A {}\n"})

    def slow(version, standard_input, timeout):
        raise subprocess.TimeoutExpired("solc", timeout)

    def absent(version, standard_input, timeout):
        raise C.SolcNotInstalled(version)

    cache = tmp_path / "cache"
    for runner, kind in ((slow, "timeout"), (absent, "solc_not_installed")):
        res = C.compile_file(tmp_path / "A.sol", config=CFG, runner=runner, cache_dir=cache)
        assert res.error_kind == kind
    assert not (cache / "objects").exists()


@pytest.mark.parametrize("err, kind", [
    ({"severity": "error", "type": "ParserError", "message": "Expected ';'"}, "syntax_error"),
    ({"severity": "error", "type": "SyntaxError", "message": "Source file requires different compiler version"},
     "version_mismatch"),
    ({"severity": "error", "type": "ParserError", "message": 'Source "X.sol" not found: File not supplied initially.'},
     "missing_import"),
    ({"severity": "error", "type": "DeclarationError", "message": "Undeclared identifier."}, "type_error"),
    ({"severity": "error", "type": "InternalCompilerError", "message": "boom"}, "compiler_error"),
])
def test_classify_errors(err, kind):
    assert C.classify_errors([{"severity": "warning", "type": "Warning", "message": "w"}, err])[0] == kind
    assert C.classify_errors([{"severity": "warning", "type": "Warning", "message": "w"}]) is None


# ---------------------------------------------------------------------------
# 5. Cache
# ---------------------------------------------------------------------------

def test_cache_second_call_does_not_run_solc(tmp_path):
    write(tmp_path, FLAT_PROJECT)
    cache = tmp_path / "cache"
    first_runner = Counting()
    a = C.compile_file(tmp_path / "Main.sol", config=CFG, cache_dir=cache, runner=first_runner)
    assert a.ok and not a.from_cache and a.solc_runs == 1 and first_runner.calls == ["0.6.12"]
    b = C.compile_file(tmp_path / "Main.sol", config=CFG, cache_dir=cache, runner=never_run)
    assert b.ok and b.from_cache and b.solc_runs == 0 and b.output == a.output and b.key == a.key
    assert b.contents == a.contents and b.version == a.version
    assert C.load_cached(a.key, cache)["output"] == a.output
    # lỗi do mã nguồn cũng được cache
    write(tmp_path, {"Bad.sol": "pragma solidity ^0.8.0;\ncontract B { uint x = ; }\n"})
    C.compile_file(tmp_path / "Bad.sol", config=CFG, cache_dir=cache)
    again = C.compile_file(tmp_path / "Bad.sol", config=CFG, cache_dir=cache, runner=never_run)
    assert again.error_kind == "syntax_error" and again.solc_runs == 0
    # đổi một byte ở tệp được import → khóa mới, biên dịch lại
    (tmp_path / "Base.sol").write_bytes((tmp_path / "Base.sol").read_bytes() + b"\n")
    runner = Counting()
    c = C.compile_file(tmp_path / "Main.sol", config=CFG, cache_dir=cache, runner=runner)
    assert c.ok and c.key != a.key and runner.calls == ["0.6.12"]


def test_cache_key_depends_on_version_and_content():
    k = C.cache_key("0.8.34", {"A.sol": b"x"})
    assert k == C.cache_key("0.8.34", {"A.sol": b"x"})
    assert k != C.cache_key("0.8.33", {"A.sol": b"x"})
    assert k != C.cache_key("0.8.34", {"A.sol": b"y"})
    assert k != C.cache_key("0.8.34", {"B.sol": b"x"})


# ---------------------------------------------------------------------------
# 6. Hàng loạt
# ---------------------------------------------------------------------------

def _fake_corpus(base: Path) -> list[dict[str, str]]:
    proj = base / "data" / "raw" / "projsrc" / "p1"
    write(proj, FLAT_PROJECT)
    write(proj, {"Broken.sol": 'pragma solidity ^0.6.0;\nimport "Missing.sol";\ncontract Broken {}\n'})
    write(base / "data" / "raw" / "projsrc" / "p2", {"Only.sol": "pragma solidity ^0.4.24;\ncontract Only {}\n"})
    write(base / "data" / "raw" / "projsrc" / "p3", {   # tệp được import có import thiếu: cả hai mang lý do thật
        "Root.sol": 'pragma solidity ^0.8.0;\nimport "Dep.sol";\ncontract Root is Dep {}\n',
        "Dep.sol": 'pragma solidity ^0.8.0;\nimport "Gone.sol";\ncontract Dep {}\n'})
    flat = base / "data" / "raw" / "flatsrc"
    write(flat, {"a.sol": "pragma solidity ^0.8.0;\ncontract A {}\n",
                 "b.sol": "pragma solidity 0.4.17;\ncontract B {}\n",
                 "c.sol": "pragma solidity ^0.5.0;\ncontract C { uint x = ; }\n",
                 "e.sol": '{"A.sol": {"content": "pragma solidity ^0.8.0; contract A {}"}}',
                 "f.sol": "# @title Vyper\nowner: public(address)\n"})
    rows = []
    for p in sorted((base / "data" / "raw").rglob("*.sol")):
        rel = p.relative_to(base).as_posix()
        src = rel.split("/")[2]
        uid = f"{src}-{rel.split('/')[3] if src == 'projsrc' else p.stem}"
        rows.append({"contract_uid": uid, "source_dataset": src, "source_ref": rel.split("/", 3)[3], "local_path": rel,
                     "sha256": C.hashlib.sha256(p.read_bytes()).hexdigest(),
                     "solc_hint": "0.6.12" if uid == "projsrc-p1" else "",
                     "is_main": "1" if p.name == "Main.sol" else ("0" if uid == "projsrc-p1" else "")})
    return rows


LAYOUTS = {"projsrc": "project_dirs", "flatsrc": "flat_files"}


def test_plan_tasks_picks_roots(tmp_path):
    rows = _fake_corpus(tmp_path)
    tasks, graphs = C.plan_tasks(rows, tmp_path, LAYOUTS)
    roots = [(t.contract_uid, Path(t.path).name, t.hint) for t in tasks]
    assert roots == [("flatsrc-a", "a.sol", ""), ("flatsrc-b", "b.sol", ""), ("flatsrc-c", "c.sol", ""),
                     ("flatsrc-e", "e.sol", ""), ("flatsrc-f", "f.sol", ""),
                     ("projsrc-p1", "Main.sol", "0.6.12"), ("projsrc-p1", "Broken.sol", "0.6.12"),
                     ("projsrc-p1", "Unused.sol", "0.6.12"), ("projsrc-p2", "Only.sol", ""),
                     ("projsrc-p3", "Root.sol", "")]
    assert graphs[("projsrc", "projsrc-p1")]["Main.sol"] == ["Lib.sol", "SafeMath.sol"]


def test_import_cycle_without_root_still_compiled(tmp_path):
    proj = tmp_path / "data" / "raw" / "projsrc" / "cyc"
    write(proj, {"X.sol": 'pragma solidity ^0.8.0;\nimport "Y.sol";\ncontract X {}\n',
                 "Y.sol": 'pragma solidity ^0.8.0;\nimport "X.sol";\ncontract Y {}\n'})
    rows = [{"contract_uid": "projsrc-cyc", "source_dataset": "projsrc", "source_ref": f"cyc/{n}",
             "local_path": f"data/raw/projsrc/cyc/{n}", "sha256": "0" * 64, "solc_hint": "", "is_main": ""}
            for n in ("X.sol", "Y.sol")]
    tasks, _ = C.plan_tasks(rows, tmp_path, LAYOUTS)
    assert [Path(t.path).name for t in tasks] == ["X.sol"]
    run = C.run_batch(rows, base=tmp_path, cache_dir=tmp_path / "c", config=CFG, workers=1, layouts=LAYOUTS,
                      progress=False)
    statuses = C.read_csv(tmp_path / "c" / "status.csv")
    assert [s["status"] for s in statuses] == ["ok", "ok"] and run["units"] == 1


def test_batch_every_file_has_status_and_second_run_uses_cache(tmp_path):
    rows = _fake_corpus(tmp_path)
    cache = tmp_path / "data" / "compiled"
    run1 = C.run_batch(rows, base=tmp_path, cache_dir=cache, config=CFG, workers=2, layouts=LAYOUTS, progress=False)
    status_bytes = (cache / "status.csv").read_bytes()
    units_bytes = (cache / "units.csv").read_bytes()
    statuses = {s["local_path"].split("/", 3)[3]: s for s in C.read_csv(cache / "status.csv")}
    assert len(statuses) == len(rows) == 14
    expect = {
        "p1/Main.sol": ("ok", ""), "p1/Lib.sol": ("ok", ""), "p1/Base.sol": ("ok", ""),
        "p1/SafeMath.sol": ("ok", ""), "p1/Unused.sol": ("ok", ""), "p1/Broken.sol": ("error", "missing_import"),
        "p2/Only.sol": ("ok", ""), "a.sol": ("ok", ""), "b.sol": ("error", "unsupported_version"),
        "c.sol": ("error", "syntax_error"), "e.sol": ("error", "etherscan_json"), "f.sol": ("error", "not_solidity"),
        "p3/Root.sol": ("error", "missing_import"), "p3/Dep.sol": ("error", "missing_import"),
    }
    assert {k: (s["status"], s["error_kind"]) for k, s in statuses.items()} == expect
    assert all(s["error"] for s in statuses.values() if s["status"] == "error")
    assert statuses["p1/Lib.sol"]["unit_path"].endswith("p1/Main.sol")       # tệp được import lấy kết quả của tệp gốc
    assert statuses["p1/Main.sol"]["solc_version"] == "0.6.12"
    assert statuses["p2/Only.sol"]["solc_version"] == "0.4.26"
    assert statuses["a.sol"]["solc_version"] == "0.8.34"
    assert all(C.load_cached(s["key"], cache)["status"] == "ok" for s in statuses.values() if s["status"] == "ok")
    assert run1["solc_runs"] > 0

    run2 = C.run_batch(rows, base=tmp_path, cache_dir=cache, config=CFG, workers=2, layouts=LAYOUTS, progress=False)
    assert run2["solc_runs"] == 0                                          # không biên dịch lại
    assert (cache / "status.csv").read_bytes() == status_bytes             # tất định
    assert (cache / "units.csv").read_bytes() == units_bytes

    report = C.render_report(C.read_csv(cache / "units.csv"), C.read_csv(cache / "status.csv"), CFG, "abc")
    for heading in ("## 1. Tổng quan theo nguồn", "## 2. Tỷ lệ biên dịch theo phiên bản", "## 3. Lỗi theo loại",
                    "## 4. Tệp sau khi gộp theo đơn vị"):
        assert heading in report
    assert "| `missing_import` |" in report and "| `unsupported_version` |" in report and "| 0.6 |" in report
    assert "trong đó 1 có pragma chỉ cho phép bản cũ hơn 0.4.24" in report and "| `0.4.17` | 1 |" in report
    assert "not_compiled" not in report


def test_batch_refuses_when_solc_missing(tmp_path, monkeypatch):
    rows = _fake_corpus(tmp_path)
    cfg = C.CompileConfig(versions=TEST_VERSIONS + ("0.8.0",))
    monkeypatch.setattr(C, "_installed", lambda: set(TEST_VERSIONS))     # giả lập máy chưa cài 0.8.0
    with pytest.raises(SystemExit, match="0.8.0"):
        C.run_batch(rows, base=tmp_path, cache_dir=tmp_path / "c", config=cfg, workers=1, layouts=LAYOUTS,
                    progress=False)


def test_install_retries_on_network_error(monkeypatch):
    calls = []

    def flaky(version):
        calls.append(version)
        if len(calls) < 3:
            raise ConnectionError("timed out")

    monkeypatch.setattr(solcx, "get_installed_solc_versions", lambda: [])
    monkeypatch.setattr(solcx, "install_solc", flaky)
    monkeypatch.setattr(C.time, "sleep", lambda s: None)
    assert C.install_versions(["0.8.14"]) == ["0.8.14"] and calls == ["0.8.14"] * 3
    calls.clear()
    monkeypatch.setattr(solcx, "install_solc", lambda v: (_ for _ in ()).throw(ConnectionError("down")))
    with pytest.raises(ConnectionError):
        C.install_versions(["0.8.14"], attempts=2)


def test_cli_file_command(capsys):
    assert C.main(["file", str(ENV_DIR / "hello_v08.sol")]) == 0
    assert "solc 0.8.34" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# 7. Hàm bọc cho G-04 và I-03
# ---------------------------------------------------------------------------

def test_compile_for_export_works_with_g04_export(tmp_path, monkeypatch):
    from sbpvd.graph import export as ex

    monkeypatch.setattr(C, "CACHE_DIR", tmp_path / "cache")
    valid = TESTS / "fixtures" / "samples" / "valid"
    samples = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(valid.glob("*.json"))]
    ours = ex.export(samples, C.compile_for_export)
    theirs = ex.export(samples, ex.compile_with_solcx)
    assert ours.skipped == theirs.skipped == []

    def strip(g):   # tên nguồn khác nhau (đường dẫn đầy đủ / tên tệp) là chấp nhận được; phần còn lại phải trùng
        return {k: v for k, v in g.items() if k not in ("file_path",)}
    assert [strip(g) for g in ours.graphs] == [strip(g) for g in theirs.graphs]
    assert [g["file_path"] for g in ours.graphs] == [g["file_path"] for g in theirs.graphs]
    with pytest.raises(C.CompileError):
        C.compile_for_export("tests/fixtures/sbp/f17_v04_legacy_calls.sol", "0.8.34")


def test_compile_for_demo_works_with_i03_analyze():
    from sbpvd.demo.pipeline import analyze, compile_by_pragma

    sample = ROOT / "demo" / "samples" / "d1_classic_reentrancy.sol"

    def scorer(graphs):
        return {(g["graph_id"], n["id"]): 0.9 for g in graphs for n in g["nodes"] if not n["virtual"]}

    ours = analyze(sample, compiler=lambda p: C.compile_for_demo(p, install=False), scorer=scorer)
    theirs = analyze(sample, compiler=compile_by_pragma, scorer=scorer)
    assert ours.as_json() == theirs.as_json() and ours.solc_version == "0.8.34"


def test_compile_for_demo_error_kinds(tmp_path):
    write(tmp_path, {"old.sol": "pragma solidity 0.4.17;\ncontract A {}\n",
                     "bad.sol": "pragma solidity ^0.8.0;\ncontract A { uint x = ; }\n"})
    with pytest.raises(C.CompileError) as e:
        C.compile_for_demo(tmp_path / "old.sol", install=False)
    assert e.value.kind == "unsupported_version"
    with pytest.raises(C.CompileError) as e:
        C.compile_for_demo(tmp_path / "bad.sol", install=False)
    assert e.value.kind == "syntax_error"
