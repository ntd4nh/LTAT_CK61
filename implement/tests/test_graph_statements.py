"""Test tách nút câu lệnh, cây AST con và enclosing_statement (việc G-02).

1. Mọi fixture P-03 × mọi phiên bản biên dịch được: danh sách hàm, hàm bị bỏ qua, danh sách nút (loại, dòng,
   đoạn mã), span, writes_state khớp expected.json; cây giống nhau giữa các phiên bản solc.
2. Khớp đúng từng trường với 4 đồ thị viết tay của S-02; ghép với cạnh của đáp án P-03 thì qua validator graph-v1.
3. Không định danh gốc nào lọt vào cây: đổi tên mọi định danh do người viết mã đặt thì cây không đổi;
   mọi token thuộc tập từ vựng hữu hạn của đặc tả mục 5.
4. enclosing_statement: lời gọi trong điều kiện if/while, đầu for, sau try, trong require… rơi đúng nút
   theo đáp án nhãn của P-02; phần đầu không chứa thân.
5. Cắt cây, writes_state các ca khó, hàm bị bỏ qua (too_many_nodes, unsupported_construct).

Chạy trong implement/: python -m pytest tests/test_graph_statements.py
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest

import test_ast_srcmap as g01
import test_graph_fixtures as p03
from sbpvd.graph import statements as st
from sbpvd.graph.tree import TRUNC, depths
from sbpvd.graph.validate import load_limits, validate_graph
from sbpvd.solidity.ast_loader import SolidityAst

SOL_DIR, SBP_DIR = g01.SOL_DIR, g01.SBP_DIR
GRAPH_V1 = sorted(g01.GRAPH_V1_DIR.glob("*.json"))


def extract(directory: Path, name: str, version: str, **kw):
    ast = g01.load(directory, [name], version)
    return ast, *st.extract_all(ast, **kw)


def by_key(graphs, contract, function):
    return next(f for f in graphs if (f.contract, f.function) == (contract, function))


# ---------------------------------------------------------------------------
# 1. Fixture P-03
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name,version", list(g01.p03_cases()))
def test_p03_nodes_spans_and_writes_state(name, version):
    ast, graphs, skipped = extract(p03.FIXTURE_DIR, f"{name}.sol", version)
    exp = p03.load_expected(name)
    assert {(f.contract, f.function) for f in graphs} == {(f["contract"], f["function"]) for f in exp["functions"]}
    assert {(s.contract, s.function, s.reason) for s in skipped} == {
        (s["contract"], s["function"], s["reason"]) for s in exp["skipped"]}
    for ef in exp["functions"]:
        fs = by_key(graphs, ef["contract"], ef["function"])
        assert [n.id for n in fs.nodes] == list(range(1, len(fs.nodes) + 1))
        got = [(n.kind, [n.span.start_line, n.span.end_line], p03.norm(ast.text(n.src))) for n in fs.nodes]
        want = [(n["kind"], n["lines"], p03.norm(n["text"])) for n in ef["nodes"][1:-1]]
        assert got == want, ef["function"]
        assert all(n.span == ast.span(n.src) for n in fs.nodes)
        assert [n.id for n in fs.nodes if n.writes_state] == ef["writes_state"], ef["function"]
        assert fs.unsupported == (["InlineAssembly"] if any(n["kind"] == "InlineAssembly" for n in ef["nodes"]) else [])


def test_trees_are_identical_across_solc_versions():
    """Cùng mã nguồn → cùng cây ở 0.4.24 … 0.8.34 (nhờ chuẩn hóa của G-01)."""
    cross = [n for n in p03.NAMES if set(p03.load_expected(n)["solc"]) == {"0.4.26", "0.8.34"}]
    assert len(cross) >= 10
    for name in cross:
        per_version = {}
        for v in g01.ALL_VERSIONS:
            _, graphs, _ = extract(p03.FIXTURE_DIR, f"{name}.sol", v)
            per_version[v] = [(f.contract, f.function, [(n.kind, n.ast, n.writes_state) for n in f.nodes]) for f in graphs]
        first = per_version["0.8.34"]
        for v, value in per_version.items():
            assert value == first, f"{name}: cây ở {v} khác 0.8.34"


# ---------------------------------------------------------------------------
# 2. Đồ thị viết tay S-02 và validator graph-v1
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", GRAPH_V1, ids=lambda p: p.stem)
def test_matches_handwritten_graph(path):
    g = json.loads(path.read_text(encoding="utf-8"))
    _, graphs, _ = extract(p03.FIXTURE_DIR, Path(g["file_path"]).name, g["solc_version"])
    fs = by_key(graphs, g["contract"], g["function"])
    assert fs.function_src == g["function_src"] and fs.unsupported == g["unsupported"]
    want = [{**n, "call_kind": None, "unreachable": False} for n in g["nodes"]]
    assert fs.graph_nodes() == want


@pytest.mark.parametrize("name,version", [c.values for c in g01.p03_cases() if c.values[1] in ("0.4.26", "0.8.34")])
def test_output_with_reference_edges_passes_graph_validator(name, version):
    """Nút của G-02 + cạnh, mã chết, call_kind của đáp án P-03 (thay cho G-03, D-05) → graph-v1 hợp lệ."""
    _, graphs, _ = extract(p03.FIXTURE_DIR, f"{name}.sol", version)
    for ef in p03.load_expected(name)["functions"]:
        fs = by_key(graphs, ef["contract"], ef["function"])
        nodes = fs.graph_nodes()
        for n in nodes[1:-1]:
            n["unreachable"] = n["id"] in ef["unreachable"]
            n["call_kind"] = ef["call_kind"].get(str(n["id"]))
        sid = f"p03-{name}__{fs.contract}__{fs.function}__orig"
        record = {"schema_version": "graph-v1", "graph_id": sid, "sample_id": sid,
                  "file_path": f"tests/fixtures/graph/{name}.sol", "solc_version": version, "contract": fs.contract,
                  "function": fs.function, "function_src": fs.function_src, "nodes": nodes, "edges": ef["edges"],
                  "unsupported": fs.unsupported}
        assert validate_graph(record) == [], (name, ef["function"])


# ---------------------------------------------------------------------------
# 3. Không lọt định danh gốc
# ---------------------------------------------------------------------------

DECLARATIONS = {"ContractDefinition", "FunctionDefinition", "ModifierDefinition", "EventDefinition",
                "ErrorDefinition", "StructDefinition", "EnumDefinition", "EnumValue", "VariableDeclaration",
                "UserDefinedValueTypeDefinition"}


def renamed_source(ast: SolidityAst, data: bytes) -> tuple[bytes, dict[str, str]]:
    """Đổi tên mọi định danh do người viết mã đặt (trừ tên giữ nguyên ở mục 5.2 và tên trùng thứ dựng sẵn)."""
    builtin = {n.get("name") or n.get("memberName") for n in ast.walk()
               if n["nodeType"] in ("Identifier", "MemberAccess") and ast.is_builtin(n)}
    names = {n["name"] for n in ast.walk() if n["nodeType"] in DECLARATIONS and n.get("name")}
    names -= st.load_keep_names() | builtin | {"value", "gas", "salt"}  # tên tùy chọn của {value: …}
    mapping = {n: f"{n}Zq" for n in names}
    pattern = re.compile(r"\b(" + "|".join(sorted(map(re.escape, names), key=len, reverse=True)) + r")\b")
    return pattern.sub(lambda m: mapping[m.group(1)], data.decode("utf-8")).encode("utf-8"), mapping


def rename_cases():
    for c in g01.p03_cases():
        if c.values[1] in ("0.4.26", "0.8.34"):
            yield pytest.param(p03.FIXTURE_DIR, f"{c.values[0]}.sol", c.values[1], id=f"{c.values[0]}@{c.values[1]}")
    for fx in g01.SBP["fixtures"]:
        for v in fx["compile_versions"]:
            yield pytest.param(SBP_DIR, fx["file"], v, id=f"{Path(fx['file']).stem}@{v}")
    for name, v in (("s01_legacy_calls.sol", "0.5.17"), ("s03_legacy_builtins_v04.sol", "0.4.26"),
                    ("s05_tabs_unicode_crlf.sol", "0.8.34"), ("s07_writes_state.sol", "0.8.34")):
        yield pytest.param(SOL_DIR, name, v, id=f"{Path(name).stem}@{v}")


@pytest.mark.parametrize("directory,name,version", list(rename_cases()))
def test_no_user_identifier_leaks_into_trees(directory, name, version, tmp_path):
    ast, graphs, _ = extract(directory, name, version)
    data, mapping = renamed_source(ast, (directory / name).read_bytes())
    assert mapping, "fixture phải có định danh để đổi tên"
    (tmp_path / name).write_bytes(data)
    _, renamed, _ = extract(tmp_path, name, version)
    assert len(renamed) == len(graphs)
    for a, b in zip(graphs, renamed):
        assert mapping.get(a.function, a.function) == b.function
        assert [(n.kind, n.ast, n.writes_state) for n in a.nodes] == [(n.kind, n.ast, n.writes_state) for n in b.nodes], a.function


# Tập token hữu hạn của đặc tả mục 5 (cộng tên dựng sẵn của Solidity 0.4–0.8 có trong fixture).
ROLE_TOKENS = {"STATE_VAR", "CONST", "PARAM", "LOCAL_VAR", "FIELD", "FUNC", "MODIFIER", "EVENT", "ERROR",
               "CONTRACT", "INTERFACE", "LIBRARY", "TYPE", "ENUM_VALUE", "IDENT"}
LITERALS = {"0", "1", "NUM", "true", "false", "EMPTY_STR", "STR", "HEX", "ADDR"}
TYPE_GROUPS = {"address", "address_payable", "uint", "int", "bytes", "bool", "string", "mapping", "array",
               "struct", "contract", "enum", "function", "tuple", "type", "magic", "literal", "other"}
OPERATORS = {"+", "-", "*", "/", "%", "**", "<", ">", "<=", ">=", "==", "!=", "&&", "||", "!", "~", "&", "|", "^",
             "<<", ">>", "=", "+=", "-=", "*=", "/=", "%=", "|=", "&=", "^=", "<<=", ">>=", "++", "--", "delete"}
OTHER = {"", "functionCall", "typeConversion", "structConstructorCall", "new", "ASM", TRUNC, "value", "gas",
         "gas,value", "salt"}
BUILTINS = {"msg", "block", "tx", "abi", "this", "super", "now", "require", "assert", "revert", "keccak256", "sha256",
            "ripemd160", "ecrecover", "addmod", "mulmod", "selfdestruct", "gasleft", "blockhash", "type", "sender",
            "data", "sig", "timestamp", "number", "coinbase", "difficulty", "prevrandao", "gaslimit", "chainid",
            "basefee", "origin", "gasprice", "balance", "code", "codehash", "call", "delegatecall", "staticcall",
            "callcode", "send", "push", "pop", "length", "encode", "encodePacked", "encodeWithSelector",
            "encodeWithSignature", "encodeCall", "decode", "selector", "name", "creationCode", "runtimeCode",
            "interfaceId", "min", "max", "wrap", "unwrap", "concat"}
VOCAB = ROLE_TOKENS | LITERALS | TYPE_GROUPS | OPERATORS | OTHER | BUILTINS


@pytest.mark.parametrize("directory,name,version", list(rename_cases()))
def test_tokens_come_from_finite_vocabulary(directory, name, version):
    _, graphs, _ = extract(directory, name, version)
    vocab = VOCAB | st.load_keep_names()
    unknown = {v for f in graphs for n in f.nodes for v in n.ast["values"]} - vocab
    assert not unknown, f"token ngoài từ vựng: {unknown}"


# ---------------------------------------------------------------------------
# 4. enclosing_statement
# ---------------------------------------------------------------------------

NODE_PART = {"statement": None, "if-header": "IfStatement", "while-header": "WhileStatement",
             "do-while-header": "DoWhileStatement", "for-header": "ForStatement", "try-header": "TryStatement"}


def anchored_node(ast, fs, start_line: int, end_line: int | None, anchor: str):
    """Nút mà đáp án P-02 chỉ tới: ``text`` của P-02 là đoạn neo ở đầu câu lệnh, trên dòng đầu
    (có thể kèm dấu ; mà src của solc không gồm, đặc tả P-03 mục 7). Với câu lệnh điều khiển, đoạn neo
    có thể gồm cả từ khóa (``if (ok) {``) nên chứa trọn src của nút phần đầu."""
    a = p03.norm(anchor).rstrip(";").rstrip()

    def match(n):
        text = p03.norm(ast.text(n.src))
        return text.startswith(a) or (n.is_header and text in a)

    found = [n for n in fs.nodes if n.span.start_line == start_line
             and (end_line is None or n.span.end_line == end_line) and match(n)]
    assert len(found) == 1, (fs.function, start_line, anchor, found)
    return found[0]


@pytest.mark.parametrize("fx,version", list(g01.sbp_cases()))
def test_enclosing_statement_follows_p02_labels(fx, version):
    ast = g01.load(SBP_DIR, [fx["file"]], version)
    checked = 0
    for f in fx["functions"]:
        if not f.get("positives") and not f.get("zero_checks"):
            continue
        fn = g01.function(ast, f["contract"], f["function"])
        fs = st.function_statements(ast, fn)
        for pos in f.get("positives", []):
            node = anchored_node(ast, fs, pos["start_line"], pos["end_line"], pos["text"])
            want = NODE_PART[pos["node_part"]]
            assert node.kind == want if want else not node.is_header, (f["function"], pos, node.kind)
            calls = [c for c in ast.find_all("FunctionCall", fn["body"]) if node.contains(c["src"])]
            assert calls, (f["function"], pos)
            for c in calls:
                assert st.enclosing_statement(ast, c["src"]) is node, (f["function"], pos, ast.text(c))  # như D-05 gọi
                checked += 1
            assert st.enclosing_statement(ast, node.src) is node  # stmt_src của sample-v1 tra ngược ra đúng nút
        for zero in f.get("zero_checks", []):
            node = anchored_node(ast, fs, zero["line"], None, zero["text"])
            for c in ast.find_all("FunctionCall", fn["body"]):
                if node.contains(c["src"]):
                    assert st.enclosing_statement(ast, c["src"]) is node, (f["function"], zero)
                    checked += 1
    for mod in ast.find_all("ModifierDefinition"):  # lời gọi trong modifier không thuộc nút nào
        for c in ast.find_all("FunctionCall", mod["body"]):
            assert st.enclosing_statement(ast, c["src"]) is None
    assert checked or not any(f.get("positives") for f in fx["functions"])


@pytest.mark.parametrize("name", ["g02_if_else", "g05_for_loops", "g09_try_catch", "g13_nested_loops", "g16_empty_blocks"])
def test_enclosing_statement_regions(name):
    version = p03.load_expected(name)["solc"][-1]
    ast, graphs, _ = extract(p03.FIXTURE_DIR, f"{name}.sol", version)
    for fs in graphs:
        for node in fs.nodes:
            roots = st._Builder.header_parts(node.stmt) if node.is_header else [node.stmt]
            for part in roots:
                for n in ast.walk(part):  # mọi nút AST trong phần của nút → chính nút đó
                    assert fs.enclosing_statement(n["src"]) is node, (fs.function, node.id, n["nodeType"])
            if node.is_header:  # cả câu lệnh điều khiển (gồm thân) không thuộc riêng nút nào
                assert fs.enclosing_statement(node.stmt["src"]) is None
        assert fs.enclosing_statement(fs.definition["body"]["src"]) is None
        assert fs.enclosing_statement(fs.definition["src"]) is None


# ---------------------------------------------------------------------------
# 5. Cắt cây, writes_state, hàm bị bỏ qua
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("version", ["0.5.17", "0.8.34"])
def test_big_trees_are_truncated(version):
    limits = load_limits()
    _, graphs, _ = extract(SOL_DIR, "s06_big_expression.sol", version)
    deep, wide, small, ret = graphs[0].nodes
    d = depths(deep.ast["parent"])
    assert deep.truncated and TRUNC in deep.ast["types"]
    assert all(d[i] == limits["max_tree_depth"] + 1 for i, t in enumerate(deep.ast["types"]) if t == TRUNC)
    assert max(d) == limits["max_tree_depth"] + 1
    assert wide.truncated and len(wide.ast["types"]) == limits["max_tree_nodes"] and TRUNC not in wide.ast["types"]
    assert not small.truncated and not ret.truncated


S07_WRITES = {"cases": [1, 5, 9, 12], "_bump": [1]}


@pytest.mark.parametrize("version", ["0.6.12", "0.7.6", "0.8.34"])
def test_writes_state_hard_cases(version):
    _, graphs, _ = extract(SOL_DIR, "s07_writes_state.sol", version)
    assert {f.function: [n.id for n in f.nodes if n.writes_state] for f in graphs} == S07_WRITES
    cases = by_key(graphs, "S07", "cases")
    assert len(cases.nodes) == 13
    new_tree = cases.node(6).ast  # Pos memory m = Pos(x, new uint256[](0))
    assert ("NewExpression", "new") in zip(new_tree["types"], new_tree["values"])
    assert ("ElementaryTypeName", "uint") in zip(new_tree["types"], new_tree["values"])
    assert ("Identifier", "TYPE") in zip(new_tree["types"], new_tree["values"])


def test_skip_reasons():
    ast, graphs, _ = extract(p03.FIXTURE_DIR, "g01_seq_basic.sol", "0.8.34")
    fn = graphs[0].definition
    contract = ast.contract("G01")
    small = {**load_limits(), "max_statements": 3}
    skipped = st.extract_function(ast, contract, fn, limits=small)
    assert isinstance(skipped, st.Skipped) and skipped.reason == "too_many_nodes"
    weird = copy.deepcopy(fn)
    weird["body"]["statements"].append({"nodeType": "PlaceholderStatement", "src": "0:1:0", "id": 10**9})
    skipped = st.extract_function(ast, contract, weird)
    assert skipped.reason == "unsupported_construct" and skipped.detail == "PlaceholderStatement"
