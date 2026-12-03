"""Test lớp nạp AST, chuẩn hóa phiên bản và ánh xạ vị trí (việc G-01).

1. srcmap trên dữ liệu tự tạo: CRLF, tab, ký tự nhiều byte đứng trước trên cùng dòng, nhiều dòng, src lỗi.
2. Mọi fixture P-03 × mọi phiên bản biên dịch được (0.4.24 … 0.8.34): đoạn mã trích theo src trùng đáp án,
   dòng trùng đáp án, cột trùng cách tính độc lập bằng chuỗi.
3. Fixture s05 (CRLF + tab + chú thích Unicode trước câu lệnh trên cùng dòng) ở 6 phiên bản: đúng từng cột.
4. Chuẩn hóa: cú pháp cũ và mới cho cùng hình dạng AST; src của câu lệnh không đổi; cây khớp đồ thị viết tay S-02.
5. Dự án nhiều tệp: chỉ số tệp, tra khai báo khác tệp, CRLF ở tệp được import.
6. API đủ cho D-03 (agent thử thay A): giải modifier (kế thừa, qua hàm trợ giúp), biến khóa, dòng — trên mọi
   fixture P-02 và mọi phiên bản đã ghi.

Chạy trong implement/: python -m pytest tests/test_ast_srcmap.py
"""

from __future__ import annotations

import copy
import json
from functools import lru_cache
from pathlib import Path

import pytest
import solcx

import test_graph_fixtures as p03
from sbpvd import env_check
from sbpvd.solidity.ast_loader import NORMALIZED, AstLoadError, SolidityAst, type_group
from sbpvd.solidity.srcmap import SourceMap, SourceText, Span, Src, SrcError

TESTS = Path(__file__).parent
SOL_DIR = TESTS / "fixtures" / "solidity"
SBP_DIR = TESTS / "fixtures" / "sbp"
GRAPH_V1_DIR = TESTS / "fixtures" / "graph_v1" / "valid"
ALL_VERSIONS = ("0.4.24", "0.4.26", "0.5.17", "0.6.12", "0.7.6", "0.8.34")  # một bản cho mỗi phiên bản nhỏ


@lru_cache(maxsize=None)
def _compile(directory: str, names: tuple[str, ...], version: str) -> tuple[dict, dict[str, bytes]]:
    installed = {str(v) for v in solcx.get_installed_solc_versions()}
    assert version in installed, f"Chưa cài solc {version}. Chạy: python -m sbpvd.env_check --install"
    contents = {n: (Path(directory) / n).read_bytes() for n in names}
    out = solcx.compile_standard(
        {"language": "Solidity", "sources": {n: {"content": c.decode("utf-8")} for n, c in contents.items()},
         "settings": {"outputSelection": {"*": {"": ["ast"]}}}},
        solc_version=version)
    return out, contents


def load(directory: Path, names: list[str], version: str, normalize: bool = True) -> SolidityAst:
    out, contents = _compile(str(directory), tuple(names), version)
    return SolidityAst(copy.deepcopy(out), contents, version, normalize=normalize)


def function(ast: SolidityAst, contract: str, name: str) -> dict:
    return next(f for f in ast.functions(ast.contract(contract)) if ast.function_name(f) == name)


def ids_of(ast: SolidityAst) -> dict[int, dict]:
    return {n["id"]: n for n in ast.walk() if "id" in n}


def statement_nodes(ast: SolidityAst, fn: dict) -> list[dict]:
    """Nút câu lệnh theo P-03 mục 2 (bộ liệt kê tham chiếu trong test của P-03)."""
    return p03.enumerate_nodes(fn["body"], ids_of(ast))


def oracle_span(raw: bytes, start: int, length: int) -> dict[str, int]:
    """Dòng–cột tính bằng chuỗi đã giải mã (không dùng bảng dòng của srcmap)."""
    before = raw[:start].decode("utf-8")
    upto = raw[:start + length].decode("utf-8")
    return {"start_line": before.count("\n") + 1, "start_col": len(before) - before.rfind("\n"),
            "end_line": upto.count("\n") + 1, "end_col": len(upto) - (upto.rfind("\n") + 1)}


def test_configured_solc_covers_every_minor_version():
    configured = {e["version"] for e in env_check.load_config()}
    assert set(ALL_VERSIONS) <= configured, f"thêm vào configs/solc.yaml: {sorted(set(ALL_VERSIONS) - configured)}"


# ---------------------------------------------------------------------------
# 1. srcmap trên dữ liệu tự tạo
# ---------------------------------------------------------------------------

def test_srcmap_ascii_lf():
    t = SourceText(b"ab\ncd = 1;\n")
    assert t.span("3:6:0") == Span(2, 1, 2, 6)
    assert t.text("3:6:0") == "cd = 1"
    assert t.span("3:6:0").as_dict() == {"start_line": 2, "start_col": 1, "end_line": 2, "end_col": 6}


def test_srcmap_multibyte_characters_before_statement_on_same_line():
    data = "/*🙂ă*/x = 1;\n".encode("utf-8")  # 🙂 = 4 byte, ă = 2 byte
    start = data.index(b"x")
    assert start == 10
    t = SourceText(data)
    assert t.span(f"{start}:5:0") == Span(1, 7, 1, 11)  # / * 🙂 ă * / là 6 ký tự
    assert t.text(f"{start}:5:0") == "x = 1"
    tail = "ă🙂".encode("utf-8")
    t2 = SourceText(b"y = " + tail + b";")  # ký tự cuối của src là ký tự nhiều byte
    assert t2.span(f"4:{len(tail)}:0") == Span(1, 5, 1, 6)


def test_srcmap_crlf_and_tabs():
    data = b"a\r\n\tb = 1;\r\n\tc =\r\n\t\t2;\r\n"
    t = SourceText(data)
    b = data.index(b"b")
    assert t.span(f"{b}:5:0") == Span(2, 2, 2, 6)  # tab là một cột
    c = data.index(b"c")
    end = data.index(b"2") + 1
    src = f"{c}:{end - c}:0"
    assert t.span(src) == Span(3, 2, 4, 3)  # cột cuối không tính \r
    assert t.text(src) == "c =\r\n\t\t2"
    assert t.line_text(3) == "\tc =" and t.lines(src) == ["\tc =", "\t\t2;"]
    assert t.line_count == 5


def test_srcmap_zero_length_and_contains():
    t = SourceText(b"abc")
    assert t.span("1:0:0") == Span(1, 2, 1, 2)
    outer = Src.parse("10:20:0")
    assert outer.contains("12:3:0") and outer.contains("10:20:0")
    assert not outer.contains("12:30:0") and not outer.contains("12:3:1")
    assert str(outer) == "10:20:0" and outer.end == 30


def test_srcmap_rejects_bad_src():
    t = SourceText("ă=1;".encode("utf-8"), path="x.sol")
    with pytest.raises(SrcError, match="giữa một ký tự"):
        t.span("1:2:0")
    with pytest.raises(SrcError, match="vượt quá"):
        t.span("0:99:0")
    for bad in ("1:2", "a:b:c", "-1:2:0"):
        with pytest.raises(SrcError):
            Src.parse(bad)
    with pytest.raises(SrcError, match="số 3"):
        SourceMap({0: SourceText(b"x")}).span("0:1:3")
    with pytest.raises(SrcError):
        t.line_text(9)


# ---------------------------------------------------------------------------
# 2. Fixture P-03 ở mọi phiên bản
# ---------------------------------------------------------------------------

def p03_cases():
    for name in p03.NAMES:
        versions = set(p03.load_expected(name)["solc"])
        if versions == {"0.4.26", "0.8.34"}:  # cú pháp chung: thử mọi phiên bản nhỏ
            versions = set(ALL_VERSIONS)
        elif versions == {"0.4.26"}:
            versions.add("0.4.24")
        for v in sorted(versions):
            yield pytest.param(name, v, id=f"{name}@{v}")


@pytest.mark.parametrize("name,version", list(p03_cases()))
def test_p03_statement_text_and_span(name, version):
    ast = load(p03.FIXTURE_DIR, [f"{name}.sol"], version)
    raw = (p03.FIXTURE_DIR / f"{name}.sol").read_bytes()
    checked = 0
    for exp_fn in p03.load_expected(name)["functions"]:
        fn = function(ast, exp_fn["contract"], exp_fn["function"])
        actual = statement_nodes(ast, fn)
        expected = exp_fn["nodes"][1:-1]
        assert [a["kind"] for a in actual] == [e["kind"] for e in expected]
        for a, e in zip(actual, expected):
            src = f"{a['start']}:{a['length']}:0"
            span = ast.span(src)
            assert p03.norm(ast.text(src)) == p03.norm(e["text"]), (name, version, e)
            assert [span.start_line, span.end_line] == e["lines"], (name, version, e)
            assert span.as_dict() == oracle_span(raw, a["start"], a["length"]), (name, version, e)
            checked += 1
    assert checked > 0


def test_s05_crlf_tabs_unicode_columns():
    exp = json.loads((SOL_DIR / "s05_tabs_unicode_crlf.expected.json").read_text(encoding="utf-8"))
    raw = (SOL_DIR / exp["file"]).read_bytes()
    assert b"\r\n" in raw and b"\t" in raw and "🚀".encode() in raw
    assert tuple(exp["solc"]) == ALL_VERSIONS
    for version in exp["solc"]:
        ast = load(SOL_DIR, [exp["file"]], version)
        actual = statement_nodes(ast, function(ast, exp["contract"], exp["function"]))
        assert len(actual) == len(exp["nodes"]), version
        for a, e in zip(actual, exp["nodes"]):
            src = f"{a['start']}:{a['length']}:0"
            assert a["kind"] == e["kind"], version
            assert ast.text(src) == e["text"], (version, e)
            assert ast.span(src).as_dict() == e["span"], (version, e)
        multi = f"{actual[4]['start']}:{actual[4]['length']}:0"
        assert ast.sources.lines(multi) == ["\t\tpaid[msg.sender] =", "\t\t\tpaid[msg.sender] + /* ✓ */ 1;"]


# ---------------------------------------------------------------------------
# 3. Chuẩn hóa phiên bản
# ---------------------------------------------------------------------------

SHAPE_KEYS = ("memberName", "names", "operator", "kind", "name", "value")


def shape(ast: SolidityAst, node: dict) -> list[tuple]:
    """Hình dạng cây con: (độ sâu, nodeType, thuộc tính chính); bỏ cây typeName như đặc tả P-03 mục 4."""
    out = []

    def go(n, depth):
        attrs = tuple((k, json.dumps(n[k])) for k in SHAPE_KEYS if k in n and n["nodeType"] != "VariableDeclaration")
        out.append((depth, n["nodeType"], attrs))
        for c in ast.children(n):
            if n["nodeType"] in ("VariableDeclaration", "ElementaryTypeNameExpression") and c is n.get("typeName"):
                continue
            go(c, depth + 1)
    go(node, 0)
    return out


PAIRS = [
    ("s01_legacy_calls.sol", ("0.5.17", "0.6.12"), "s02_modern_calls.sol", ("0.6.12", "0.7.6", "0.8.34"),
     "Calls", "pay", None),
    ("s03_legacy_builtins_v04.sol", ("0.4.24", "0.4.26"), "s04_modern_builtins.sol",
     ("0.5.17", "0.6.12", "0.7.6", "0.8.34"), "Builtins", "run", 4),
]


def pair_cases():
    for legacy, lvs, modern, mvs, contract, fn, throw_index in PAIRS:
        for lv in lvs:
            for mv in mvs:
                yield pytest.param(legacy, lv, modern, mv, contract, fn, throw_index, id=f"{legacy}@{lv}~{modern}@{mv}")


@pytest.mark.parametrize("legacy,lv,modern,mv,contract,fn,throw_index", list(pair_cases()))
def test_legacy_syntax_normalizes_to_modern_shape(legacy, lv, modern, mv, contract, fn, throw_index):
    old = load(SOL_DIR, [legacy], lv)
    new = load(SOL_DIR, [modern], mv)
    old_body = function(old, contract, fn)["body"]["statements"]
    new_body = function(new, contract, fn)["body"]["statements"]
    assert len(old_body) == len(new_body)
    for i, (a, b) in enumerate(zip(old_body, new_body)):
        if i == throw_index:  # throw giữ nguyên (đặc tả P-03 mục 5.3); G-03 cho cạnh revert như revert()
            assert a["trueBody"]["nodeType"] == "Throw"
            continue
        assert shape(old, a) == shape(new, b), f"câu lệnh {i}: {old.text(a)!r} ≠ {new.text(b)!r}"
    raw = load(SOL_DIR, [legacy], lv, normalize=False)
    raw_body = function(raw, contract, fn)["body"]["statements"]
    assert any(shape(raw, a) != shape(new, b) for a, b in zip(raw_body, new_body))  # không chuẩn hóa thì khác


def test_normalization_log_and_new_nodes():
    ast = load(SOL_DIR, ["s01_legacy_calls.sol"], "0.5.17")
    assert [n.reason for n in ast.normalizations] == ["legacy-call-options"] * 4 + ["now"]
    raw_ids = {n["id"] for n in load(SOL_DIR, ["s01_legacy_calls.sol"], "0.5.17", normalize=False).walk() if "id" in n}
    created = [n for n in ast.walk() if NORMALIZED in n]
    assert {n["nodeType"] for n in created} == {"FunctionCallOptions", "MemberAccess", "Identifier"}
    for n in created:
        assert n["id"] > max(raw_ids) and ast.node(n["id"]) is n
        parent = ast.parent(n)
        assert parent is not None and ast.src(parent).contains(n["src"])
        assert all(ast.parent(c) is n and ast.src(n).contains(c["src"]) for c in ast.children(n))
    ids = [n["id"] for n in ast.walk() if "id" in n]
    assert len(ids) == len(set(ids))
    legacy = load(SOL_DIR, ["s03_legacy_builtins_v04.sol"], "0.4.26")
    reasons = {n.reason for n in legacy.normalizations}
    assert {"sha3", "block.blockhash", "msg.gas", "event-without-emit", "suicide", "function-kind"} <= reasons


@pytest.mark.parametrize("name,version", [("g08_v04_legacy", "0.4.26"), ("g08_v04_legacy", "0.4.24"),
                                          ("g01_seq_basic", "0.5.17"), ("g11_multiline_unicode", "0.6.12"),
                                          ("g16_empty_blocks", "0.7.6"), ("g14_calls_and_state", "0.8.34")])
def test_normalization_keeps_statement_src(name, version):
    norm = load(p03.FIXTURE_DIR, [f"{name}.sol"], version)
    raw = load(p03.FIXTURE_DIR, [f"{name}.sol"], version, normalize=False)
    for c in norm.contracts():
        for fn in norm.functions(c):
            if not fn.get("body"):
                continue
            raw_fn = raw.node(fn["id"])
            got = [(a["kind"], a["start"], a["length"]) for a in statement_nodes(norm, fn)]
            want = [(a["kind"], a["start"], a["length"]) for a in statement_nodes(raw, raw_fn)]
            assert got == want


def _graph_tree(ast: SolidityAst, kind: str, stmt: dict) -> dict:
    """Cây types/parent của nút câu lệnh dựng từ AST đã chuẩn hóa (đặc tả P-03 mục 2.1, 4)."""
    types, parent = [], []

    def go(n, p):
        i = len(types)
        types.append(n["nodeType"])
        parent.append(p)
        for c in ast.children(n):
            if n["nodeType"] in ("VariableDeclaration", "ElementaryTypeNameExpression") and c is n.get("typeName"):
                continue
            go(c, i)

    if kind in p03.HEADERS:
        types.append(kind)
        parent.append(-1)
        parts = ([stmt["externalCall"]] if kind == "TryStatement" else
                 [stmt[k] for k in ("initializationExpression", "condition", "loopExpression") if stmt.get(k)]
                 if kind == "ForStatement" else [stmt["condition"]])
        for part in parts:
            go(part, 0)
    elif kind in ("Break", "Continue", "Throw", "InlineAssembly"):
        types, parent = [kind], [-1]
    else:
        go(stmt, -1)
    return {"types": types, "parent": parent}


@pytest.mark.parametrize("path", sorted(GRAPH_V1_DIR.glob("*.json")), ids=lambda p: p.stem)
def test_normalized_ast_matches_handwritten_graph_trees(path):
    g = json.loads(path.read_text(encoding="utf-8"))
    name = Path(g["file_path"]).stem
    ast = load(p03.FIXTURE_DIR, [f"{name}.sol"], g["solc_version"])
    fn = function(ast, g["contract"], g["function"])
    for node, a in zip(g["nodes"][1:-1], statement_nodes(ast, fn)):
        assert _graph_tree(ast, a["kind"], a["stmt"]) == {k: node["ast"][k] for k in ("types", "parent")}, node["id"]


# ---------------------------------------------------------------------------
# 4. API: tra cứu, kiểu, tên hàm, nhiều tệp, lỗi
# ---------------------------------------------------------------------------

def test_builtins_and_declarations_across_versions():
    old = load(p03.FIXTURE_DIR, ["g08_v04_legacy.sol"], "0.4.26")
    msg = next(n for n in old.walk() if n["nodeType"] == "Identifier" and n["name"] == "msg")
    assert msg["referencedDeclaration"] > 0 and old.is_builtin(msg) and old.declaration(msg) is None
    new = load(p03.FIXTURE_DIR, ["g14_calls_and_state.sol"], "0.8.34")
    fn = function(new, "G14", "settle")
    idents = {n["name"]: n for n in new.walk(fn["body"]) if n["nodeType"] == "Identifier"}
    assert new.declaration(idents["history"])["stateVariable"] is True
    groups = {k: new.type_group(idents[k]) for k in ("token", "to", "impl", "accounts", "history", "acc", "ok", "amt")}
    assert groups == {"token": "contract", "to": "address_payable", "impl": "address", "accounts": "mapping",
                      "history": "array", "acc": "struct", "ok": "bool", "amt": "uint"}
    assert new.type_group(idents["this"]) == "contract" and new.is_builtin(idents["require"])
    calls = {new.text(c): new.called_function(c) for c in new.find_all("FunctionCall", fn["body"])}
    assert calls["token.balanceOf(address(this))"]["name"] == "balanceOf"
    assert calls["address(this)"] is None and calls['require(ok, "send failed")'] is None
    stmt = fn["body"]["statements"][3]
    assert new.enclosing(stmt, "FunctionDefinition") is fn
    assert [a["nodeType"] for a in new.ancestors(stmt)][:3] == ["Block", "FunctionDefinition", "ContractDefinition"]
    assert type_group("uint256[] storage ref") == "array" and type_group("int_const 1") == "literal"
    assert type_group("tuple(bool,bytes memory)") == "tuple" and type_group(None) == "other"


def test_function_names_and_kinds():
    new = load(p03.FIXTURE_DIR, ["g15_function_kinds.sol"], "0.8.34")
    names = {new.function_name(f) for c in new.contracts() for f in new.functions(c)}
    assert {"constructor", "receive", "fallback"} <= names
    old = load(SOL_DIR, ["s03_legacy_builtins_v04.sol"], "0.4.24")
    fns = old.functions(old.contract("Builtins"))
    assert sorted((old.function_name(f), f["kind"]) for f in fns) == [
        ("constructor", "constructor"), ("fallback", "fallback"), ("run", "function")]


@pytest.mark.parametrize("version", ["0.6.12", "0.7.6", "0.8.34"])
def test_multi_file_project(version):
    ast = load(SOL_DIR, ["multi/main.sol", "multi/lib.sol"], version)
    vault = ast.contract("Vault")
    assert [c["name"] for c in ast.bases(vault)] == ["Vault", "Guard"]
    fn = ast.functions(vault)[0]
    [(inv, mod)] = ast.modifier_invocations(fn)
    assert ast.file_path(inv) == "multi/main.sol" and ast.file_path(mod) == "multi/lib.sol"
    assert ast.span(inv).start_line == 10 and ast.text(inv) == "nonReentrant"
    assert ast.span(mod).start_line == 8 and ast.text(mod).startswith("modifier nonReentrant() {\r\n")
    assert ast.lookup(vault, "nonReentrant", "ModifierDefinition") is mod
    lock = next(n for n in ast.walk(mod["body"]) if n["nodeType"] == "Identifier" and n["name"] == "locked")
    decl = ast.declaration(lock)
    assert decl["stateVariable"] and ast.file_path(decl) == "multi/lib.sol"
    assert ast.enclosing(lock, "ContractDefinition")["name"] == "Guard"
    assert ast.source("multi/lib.sol").line_text(9) == '        require(!locked, "reentrant");'
    assert ast.span(lock).as_dict() == {"start_line": 9, "start_col": 18, "end_line": 9, "end_col": 23}
    assert len(ast.state_variables(vault)) == 2 and len(ast.state_variables(vault, inherited=False)) == 1


def test_load_errors():
    out, contents = _compile(str(SOL_DIR), ("s02_modern_calls.sol",), "0.8.34")
    with pytest.raises(AstLoadError, match="thiếu nội dung"):
        SolidityAst(copy.deepcopy(out), {}, "0.8.34")
    broken = copy.deepcopy(out)
    broken["errors"] = [{"severity": "error", "formattedMessage": "ParserError: x"}]
    with pytest.raises(AstLoadError, match="ParserError"):
        SolidityAst(broken, contents)
    legacy = {"sources": {"a.sol": {"id": 0, "legacyAST": {"name": "SourceUnit"}}}}
    with pytest.raises(AstLoadError, match="AST compact"):
        SolidityAst(legacy, {"a.sol": b""})


# ---------------------------------------------------------------------------
# 5. API đủ cho D-03: bản nháp của A trên fixture P-02
# ---------------------------------------------------------------------------

SBP = json.loads((SBP_DIR / "expected_labels.json").read_text(encoding="utf-8"))


def written_state_vars(ast: SolidityAst, root: dict, depth: int = 2) -> set[str]:
    """Biến trạng thái bị ghi trong ``root``, theo cả lời gọi hàm nội bộ (tối đa ``depth`` cấp)."""
    names: set[str] = set()
    for n in ast.walk(root):
        t = n["nodeType"]
        if t == "Assignment":
            target = n["leftHandSide"]
        elif t == "UnaryOperation" and n["operator"] in ("++", "--", "delete"):
            target = n["subExpression"]
        elif t == "FunctionCall" and depth > 0:
            decl = ast.called_function(n)
            if decl and decl["nodeType"] == "FunctionDefinition" and decl.get("body"):
                names |= written_state_vars(ast, decl["body"], depth - 1)
            continue
        else:
            continue
        while target["nodeType"] in ("IndexAccess", "MemberAccess"):
            target = target.get("baseExpression") or target["expression"]
        decl = ast.declaration(target) if target["nodeType"] == "Identifier" else None
        if decl and decl["nodeType"] == "VariableDeclaration" and decl.get("stateVariable"):
            names.add(decl["name"])
    return names


def sbp_cases():
    for fx in SBP["fixtures"]:
        for v in fx["compile_versions"]:
            yield pytest.param(fx, v, id=f"{Path(fx['file']).stem}@{v}")


@pytest.mark.parametrize("fx,version", list(sbp_cases()))
def test_api_is_enough_for_d03(fx, version):
    ast = load(SBP_DIR, [fx["file"]], version)
    for g in fx.get("guards", []):
        contract = ast.contract(g["contract"])
        if g["kind"] == "modifier":
            mod = ast.lookup(contract, g["name"], "ModifierDefinition")
            assert mod is not None and ast.span(mod).start_line == g["line"], g
            if g["accepted"]:
                assert g["lock_var"] in written_state_vars(ast, mod["body"]), g
        elif g["accepted"]:  # R1b: câu lệnh khóa nằm đúng dòng, đọc đúng biến trạng thái
            fn = function(ast, g["contract"], g["function"])
            reads = {ast.declaration(n)["name"] for n in ast.walk(fn["body"])
                     if n["nodeType"] == "Identifier" and ast.span(n).start_line == g["line"]
                     and ast.declaration(n) and ast.declaration(n).get("stateVariable")}
            assert g["lock_var"] in reads, g
    for f in fx["functions"]:
        r1a = {(s["name"], s["line"]) for s in f.get("sbp", []) if s["type"] == "R1a"}
        if not r1a:
            continue
        fn = function(ast, f["contract"], f["function"])
        got = {(mod["name"], ast.span(inv).start_line) for inv, mod in ast.modifier_invocations(fn)}
        assert r1a <= got, (f["function"], got)
