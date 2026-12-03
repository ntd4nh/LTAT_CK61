"""Test schema graph-v1 và validator (việc S-02).

1. Schema khớp đặc tả P-03 và khớp sample-v1 ở các trường dùng để nối (call_kind, sample_id).
2. Các đồ thị viết tay trong tests/fixtures/graph_v1/valid/ hợp lệ, và khớp AST thật:
   nút, src, span, cây AST con (types/values/parent theo đặc tả mục 4, 5, kể cả chuẩn hóa 0.4.x
   ở mục 5.3), cạnh, call_kind, writes_state khớp đáp án fixture P-03.
3. Validator từ chối từng kiểu sai và chỉ ra ĐÚNG đường dẫn trường lỗi.
4. JSONL: báo số dòng, graph_id trùng, dòng hỏng; CLI trả mã thoát đúng.

Chạy trong implement/: python -m pytest tests/test_graph_schema.py
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

import test_graph_fixtures as p03
from sbpvd.graph import validate as gv
from sbpvd.graph.tree import TreeNode, flatten, truncate

ROOT = Path(__file__).resolve().parents[1]
VALID_DIR = Path(__file__).parent / "fixtures" / "graph_v1" / "valid"
VALID_FILES = sorted(VALID_DIR.glob("*.json"))
GRAPH_SCHEMA = json.loads((ROOT / "schemas" / "graph.schema.json").read_text(encoding="utf-8"))
SAMPLE_SCHEMA = json.loads((ROOT / "schemas" / "sample.schema.json").read_text(encoding="utf-8"))

STATEMENT_KINDS = {  # đặc tả P-03 mục 2.1 (các loại thành nút)
    "ExpressionStatement", "VariableDeclarationStatement", "Return", "EmitStatement", "RevertStatement",
    "Throw", "Break", "Continue", "InlineAssembly", "IfStatement", "WhileStatement", "DoWhileStatement",
    "ForStatement", "TryStatement",
}
# Đặc tả P-03 mục 5.2: hàm bọc của P-02 mục 6.2 và tên chuẩn ERC20/ERC721 được giữ nguyên.
KEEP_NAMES = {
    "sendValue", "functionCall", "functionCallWithValue", "functionDelegateCall", "safeTransfer",
    "safeTransferFrom", "safeApprove", "safeIncreaseAllowance", "safeDecreaseAllowance", "forceApprove",
    "safeTransferETH", "_safeMint", "_safeTransfer", "transfer", "transferFrom", "approve", "balanceOf",
    "allowance", "totalSupply", "ownerOf",
}
ROLE_TOKENS = {"STATE_VAR", "CONST", "PARAM", "LOCAL_VAR", "FIELD", "FUNC", "MODIFIER", "EVENT", "ERROR",
               "CONTRACT", "INTERFACE", "LIBRARY", "TYPE", "ENUM_VALUE", "IDENT"}


def load(name: str) -> dict:
    return json.loads((VALID_DIR / name).read_text(encoding="utf-8"))


def paths(issues) -> set[str]:
    return {i.path for i in issues}


# ---------------------------------------------------------------------------
# 1. Schema khớp đặc tả và khớp sample-v1
# ---------------------------------------------------------------------------

def test_schema_enums_match_specs():
    node = GRAPH_SCHEMA["$defs"]["node"]["properties"]
    assert set(node["kind"]["enum"]) == STATEMENT_KINDS | {"ENTRY", "EXIT"}
    edge_types = set(GRAPH_SCHEMA["$defs"]["edge"]["prefixItems"][2]["enum"])
    assert edge_types == p03.EDGE_TYPES
    assert set(node["call_kind"]["enum"]) == set(SAMPLE_SCHEMA["$defs"]["call_kind"]["enum"]) | {None}
    # sample_id là khóa nối với sample-v1: cùng quy ước.
    assert GRAPH_SCHEMA["properties"]["sample_id"]["pattern"] == SAMPLE_SCHEMA["properties"]["sample_id"]["pattern"]
    assert GRAPH_SCHEMA["properties"]["file_path"]["pattern"] == SAMPLE_SCHEMA["properties"]["file_path"]["pattern"]
    # Mọi trường của đặc tả P-03 mục 6 và P-04 mục 8.1 đều bắt buộc.
    assert set(GRAPH_SCHEMA["required"]) == {
        "schema_version", "graph_id", "sample_id", "file_path", "solc_version", "contract", "function",
        "function_src", "nodes", "edges", "unsupported"}
    assert set(GRAPH_SCHEMA["$defs"]["node"]["required"]) == {
        "id", "kind", "virtual", "src", "span", "label", "call_kind", "writes_state", "unreachable",
        "truncated", "ast"}


def test_limits_come_from_config():
    assert gv.load_limits() == {"max_statements": 500, "max_tree_nodes": 256, "max_tree_depth": 32}


# ---------------------------------------------------------------------------
# 2. Đồ thị viết tay: hợp lệ và khớp AST thật
# ---------------------------------------------------------------------------

def test_handwritten_graphs_cover_plan():
    graphs = [load(p.name) for p in VALID_FILES]
    assert len(graphs) >= 3  # kế hoạch S-02: 3 đồ thị viết tay từ fixture P-03
    assert {g["solc_version"] for g in graphs} == {"0.4.26", "0.8.34"}
    kinds = {n["kind"] for g in graphs for n in g["nodes"]}
    assert {"IfStatement", "WhileStatement", "Break", "Continue", "Throw", "EmitStatement", "Return"} <= kinds
    assert {n["call_kind"] for g in graphs for n in g["nodes"]} >= {
        "external-call", "low-level-call-value", "delegatecall", "send", "transfer"}
    assert any(n["writes_state"] for g in graphs for n in g["nodes"])


@pytest.mark.parametrize("path", VALID_FILES, ids=lambda p: p.stem)
def test_handwritten_graph_is_valid(path):
    assert gv.validate_graph(load(path.name)) == []


def _span(data: bytes, src: str) -> dict[str, int]:
    """Đặc tả mục 7, tính độc lập với mã của mock và G-02."""
    start, length, _ = (int(x) for x in src.split(":"))
    end = start + length
    first = data[: start].split(b"\n")[-1]
    last = data[: end].split(b"\n")[-1]
    return {"start_line": data.count(b"\n", 0, start) + 1, "start_col": len(first.decode("utf-8")) + 1,
            "end_line": data.count(b"\n", 0, end - 1) + 1, "end_col": len(last.decode("utf-8"))}


def _type_group(type_string: str) -> str:
    ts = type_string
    for suffix in (" storage ref", " storage pointer", " memory", " calldata"):
        ts = ts.removesuffix(suffix)
    if ts.startswith("mapping("):
        return "mapping"
    if ts.endswith("]"):
        return "array"
    if ts in ("address", "address payable"):
        return ts.replace(" ", "_")
    for prefix, group in (("struct ", "struct"), ("contract ", "contract"), ("enum ", "enum"), ("uint", "uint"),
                          ("int", "int"), ("bytes", "bytes"), ("bool", "bool"), ("string", "string")):
        if ts.startswith(prefix):
            return group
    raise AssertionError(f"chưa có nhóm kiểu cho {type_string}")


class Expected:
    """Dựng cây mong đợi (types, values, parent) của một câu lệnh từ AST thật, theo đặc tả mục 4, 5."""

    def __init__(self, ids: dict, fn: dict):
        self.ids = ids
        self.params = {p["id"] for p in fn["parameters"]["parameters"]}

    def role(self, decl: dict) -> str:
        t = decl["nodeType"]
        if t == "VariableDeclaration":
            if decl.get("stateVariable"):
                return "CONST" if decl.get("constant") or decl.get("mutability") in ("constant", "immutable") else "STATE_VAR"
            if self.ids.get(decl.get("scope"), {}).get("nodeType") == "StructDefinition":
                return "FIELD"
            return "PARAM" if decl["id"] in self.params else "LOCAL_VAR"
        if t == "ContractDefinition":
            return decl["contractKind"].upper()
        return {"FunctionDefinition": "FUNC", "ModifierDefinition": "MODIFIER", "EventDefinition": "EVENT",
                "ErrorDefinition": "ERROR", "StructDefinition": "TYPE", "EnumDefinition": "TYPE",
                "EnumValue": "ENUM_VALUE"}.get(t, "IDENT")

    def builtin(self, n: dict) -> bool:
        return p03.is_builtin(n.get("referencedDeclaration"), self.ids)

    def value(self, n: dict) -> str:
        t = n["nodeType"]
        if t == "Identifier":
            return n["name"] if self.builtin(n) else self.role(self.ids[n["referencedDeclaration"]])
        if t == "MemberAccess":
            if self.builtin(n) or n["memberName"] in KEEP_NAMES:
                return n["memberName"]
            return self.role(self.ids[n["referencedDeclaration"]])
        if t == "FunctionCall":
            return n["kind"]
        if t == "FunctionCallOptions":
            return ",".join(sorted(n["names"]))
        if t in ("BinaryOperation", "UnaryOperation", "Assignment"):
            return n["operator"]
        if t == "Literal":
            if n["kind"] == "number":
                return n["value"] if n["value"] in ("0", "1") else "NUM"
            if n["kind"] == "bool":
                return n["value"]
            return "EMPTY_STR" if n["value"] == "" else "STR"
        if t == "ElementaryTypeNameExpression":
            tn = n["typeName"]
            return _type_group(tn if isinstance(tn, str) else tn["name"])
        if t == "VariableDeclaration":
            return _type_group(n["typeDescriptions"]["typeString"])
        return ""

    def kids(self, n: dict) -> list[dict]:
        out = []
        for key, v in n.items():
            if key in ("typeDescriptions", "documentation") or (
                    key == "typeName" and n["nodeType"] in ("VariableDeclaration", "ElementaryTypeNameExpression")):
                continue
            items = v if isinstance(v, list) else [v]
            out += [x for x in items if isinstance(x, dict) and "nodeType" in x]
        return sorted(out, key=lambda x: int(x["src"].split(":")[0]))

    def tree(self, n: dict) -> TreeNode:
        t = n["nodeType"]
        # Mục 5.3: `now` → block.timestamp
        if t == "Identifier" and n["name"] == "now" and self.builtin(n):
            return TreeNode("MemberAccess", "timestamp", [TreeNode("Identifier", "block")])
        # Mục 5.3: x.call.value(v)(args) → FunctionCall → FunctionCallOptions{value} → MemberAccess call
        callee = n.get("expression") if t == "FunctionCall" else None
        if callee and callee["nodeType"] == "FunctionCall" and callee["expression"]["nodeType"] == "MemberAccess" \
                and callee["expression"]["memberName"] in ("value", "gas") and self.builtin(callee["expression"]):
            option = callee["expression"]
            parts = sorted([option["expression"], callee["arguments"][0]], key=lambda x: int(x["src"].split(":")[0]))
            options = TreeNode("FunctionCallOptions", option["memberName"], [self.tree(x) for x in parts])
            return TreeNode("FunctionCall", n["kind"], [options] + [self.tree(a) for a in self.kids(n) if a is not callee])
        return TreeNode(t, self.value(n), [self.tree(c) for c in self.kids(n)])

    def statement(self, kind: str, stmt: dict) -> dict:
        if kind in ("Break", "Continue", "Throw"):
            return flatten(TreeNode(kind))
        if kind == "EmitStatement" and stmt["nodeType"] == "ExpressionStatement":  # sự kiện không emit (0.4.x)
            return flatten(TreeNode("EmitStatement", "", [self.tree(stmt["expression"])]))
        if kind in p03.HEADERS:
            if kind == "TryStatement":
                parts = [stmt["externalCall"]]
            elif kind == "ForStatement":
                parts = [stmt[k] for k in ("initializationExpression", "condition", "loopExpression") if stmt.get(k)]
            else:
                parts = [stmt["condition"]]
            return flatten(TreeNode(kind, "", [self.tree(x) for x in parts]))
        return flatten(self.tree(stmt))


def _declared_names(ast: dict) -> set[str]:
    names = set()
    for n in p03.id_map(ast).values():
        if n["nodeType"] in ("ContractDefinition", "FunctionDefinition", "ModifierDefinition", "EventDefinition",
                             "ErrorDefinition", "StructDefinition", "EnumDefinition", "EnumValue",
                             "VariableDeclaration") and n.get("name"):
            names.add(n["name"])
    return names


@pytest.mark.parametrize("path", VALID_FILES, ids=lambda p: p.stem)
def test_handwritten_graph_matches_real_ast(path):
    g = load(path.name)
    name = Path(g["file_path"]).stem
    assert g["file_path"] == f"tests/fixtures/graph/{name}.sol"
    ast, data = p03.compile_ast(name, g["solc_version"])
    ids = p03.id_map(ast)
    fns = {(c, f): n for c, f, n in p03.functions_in(ast)}
    fn = fns[(g["contract"], g["function"])]
    assert g["function_src"] == fn["src"]

    exp = p03.load_expected(name)
    assert g["solc_version"] in exp["solc"]
    exp_fn = next(f for f in exp["functions"] if (f["contract"], f["function"]) == (g["contract"], g["function"]))
    stmt_nodes = g["nodes"][1:-1]
    actual = p03.enumerate_nodes(fn["body"], ids)
    assert len(stmt_nodes) == len(actual) == len(exp_fn["nodes"]) - 2

    builder = Expected(ids, fn)
    for node, a in zip(stmt_nodes, actual):
        where = f"{path.stem} nút {node['id']}"
        assert node["kind"] == a["kind"], where
        assert node["src"] == f"{a['start']}:{a['length']}:0", where
        assert node["span"] == _span(data, node["src"]), where
        assert node["ast"] == builder.statement(a["kind"], a["stmt"]), where
        assert node["label"] == 0 and not node["truncated"], where  # fixture P-03 không có SBP
    assert [list(e) for e in g["edges"]] == exp_fn["edges"]
    assert {str(n["id"]): n["call_kind"] for n in stmt_nodes if n["call_kind"]} == exp_fn["call_kind"]
    assert [n["id"] for n in stmt_nodes if n["writes_state"]] == exp_fn["writes_state"]
    assert [n["id"] for n in stmt_nodes if n["unreachable"]] == exp_fn["unreachable"]

    # Không định danh nào do người viết mã đặt lọt vào cây (trừ tên chuẩn được giữ, mục 5.2).
    leaked = {v for n in stmt_nodes for v in n["ast"]["values"]} & (_declared_names(ast) - KEEP_NAMES)
    assert not leaked, f"{path.stem}: lọt tên gốc {leaked}"
    roles = {v for n in stmt_nodes for t, v in zip(n["ast"]["types"], n["ast"]["values"]) if t == "Identifier"}
    assert roles - ROLE_TOKENS <= {"msg", "block", "this", "require", "now", "tx"}, roles


# ---------------------------------------------------------------------------
# 3. Validator từ chối từng kiểu sai, chỉ ra đúng trường
# ---------------------------------------------------------------------------

def _set(path: str, value):
    """Đổi giá trị theo đường dẫn kiểu nodes[3].ast.parent[2]."""
    def mutate(g):
        keys = [int(k) if k.isdigit() else k for k in path.replace("[", ".").replace("]", "").split(".")]
        target = g
        for k in keys[:-1]:
            target = target[k]
        target[keys[-1]] = value
    return mutate


def _append_edge(edge):
    return lambda g: g["edges"].append(edge)


def _deep_tree(depth: int) -> TreeNode:
    chain = TreeNode("Identifier", "PARAM")
    for _ in range(depth):
        chain = TreeNode("BinaryOperation", "+", [chain, TreeNode("Literal", "1")])
    return TreeNode("VariableDeclarationStatement", "", [TreeNode("VariableDeclaration", "uint"), chain])


def _replace_tree(node_id: int, ast: dict, truncated: bool):
    def mutate(g):
        g["nodes"][node_id]["ast"] = ast
        g["nodes"][node_id]["truncated"] = truncated
    return mutate


def _edge_index(g, edge) -> int:
    return [list(e) for e in g["edges"]].index(list(edge))


def _retarget(edge, new_target):
    def mutate(g):
        g["edges"][_edge_index(g, edge)] = [edge[0], new_target, edge[2]]
    return mutate


def _remove_edge(edge):
    return lambda g: g["edges"].pop(_edge_index(g, edge))


def _del(path_parts):
    def mutate(g):
        target = g
        for k in path_parts[:-1]:
            target = target[k]
        del target[path_parts[-1]]
    return mutate


def _swap_src(a: int, b: int):
    def mutate(g):
        na, nb = g["nodes"][a], g["nodes"][b]
        na["src"], nb["src"] = nb["src"], na["src"]
    return mutate


def _revert_call_with_seq(g):
    g["nodes"][2]["ast"] = {"types": ["ExpressionStatement", "FunctionCall", "Identifier", "Literal"],
                            "values": ["", "functionCall", "revert", "STR"], "parent": [-1, 0, 1, 1]}
    g["nodes"][2]["writes_state"] = False


def _header_with_body(g):
    ast = g["nodes"][2]["ast"]
    ast["types"].append("ExpressionStatement")
    ast["values"].append("")
    ast["parent"].append(0)


G01, G03, G14 = "g01_seq_basic__add.json", "g03_while_break_continue__loop.json", "g14_calls_and_state__settle.json"
_deep_flat, _deep_cut = truncate(_deep_tree(40), 256, 32)
_wide = TreeNode("VariableDeclarationStatement", "", [TreeNode("VariableDeclaration", "uint")] +
                 [TreeNode("BinaryOperation", "+", [TreeNode("Literal", "1"), TreeNode("Literal", "0")]) for _ in range(100)])

# (tên, tệp gốc, cách làm sai, các đường dẫn validator phải báo — đúng và đủ)
MUTATIONS = [
    ("entry_label_0", G14, _set("nodes[0].label", 0), {"nodes[0].label"}),
    ("exit_label_1", G14, _set("nodes[15].label", 1), {"nodes[15].label"}),
    ("statement_label_minus_1", G14, _set("nodes[3].label", -1), {"nodes[3].label"}),
    ("label_1_without_call", G14, _set("nodes[3].label", 1), {"nodes[3].label"}),
    ("virtual_src_set", G14, _set("nodes[0].src", "1:1:0"), {"nodes[0].src"}),
    ("virtual_in_middle", G14, _set("nodes[3].virtual", True), {"nodes[3].virtual"}),
    ("exit_kind_wrong", G14, _set("nodes[15].kind", "ExpressionStatement"), {"nodes[15].kind"}),
    ("id_not_contiguous", G14, _set("nodes[5].id", 50), {"nodes[5].id"}),
    ("edge_target_missing", G14, _append_edge([14, 99, "seq"]), {"edges[16][1]"}),
    ("edge_source_missing", G14, _append_edge([99, 1, "seq"]), {"edges[16][0]"}),
    ("edge_duplicate", G14, _append_edge([1, 2, "seq"]), {"edges[16]"}),
    ("edge_into_entry", G14, _append_edge([3, 0, "seq"]), {"edges[16]", "nodes[3]"}),
    ("edge_out_of_exit", G14, _append_edge([15, 1, "seq"]), {"edges[16]"}),
    ("entry_to_wrong_node", G14, _set("edges[0]", [0, 2, "seq"]), {"nodes[0]", "nodes[1].unreachable"}),
    ("if_missing_false", G14, _remove_edge([6, 8, "false"]), {"nodes[6]"}),
    ("unreachable_flag_wrong", G03, _set("nodes[3].unreachable", True), {"nodes[3].unreachable"}),
    ("break_as_seq", G03, _set("edges[10]", [7, 9, "seq"]), {"nodes[7]"}),
    ("continue_wrong_target", G03, _retarget([5, 2, "continue"], 3), {"edges[7][1]"}),
    ("return_not_to_exit", G01, _retarget([4, 5, "return"], 3), {"edges[4][1]", "edges"}),
    ("revert_call_with_seq", G01, _revert_call_with_seq, {"nodes[2]"}),
    ("parent_out_of_range", G14, _set("nodes[4].ast.parent[3]", 10), {"nodes[4].ast.parent"}),
    ("parent_points_forward", G14, _set("nodes[4].ast.parent[2]", 5), {"nodes[4].ast.parent"}),
    ("two_roots", G14, _set("nodes[4].ast.parent[1]", -1), {"nodes[4].ast.parent"}),
    ("not_preorder", G14, _set("nodes[1].ast.parent[6]", 3), {"nodes[1].ast.parent"}),
    ("arrays_length_mismatch", G14, lambda g: g["nodes"][2]["ast"]["values"].pop(), {"nodes[2].ast"}),
    ("root_is_not_statement", G14, _set("nodes[2].ast.types[0]", "ExpressionStatement"), {"nodes[2].ast.types[0]"}),
    ("header_keeps_body", G03, _header_with_body, {"nodes[2].ast"}),
    ("trunc_without_flag", G14, _replace_tree(13, _deep_flat, False), {"nodes[13].truncated"}),
    ("too_deep_not_cut", G14, _replace_tree(13, flatten(_deep_tree(40)), False), {"nodes[13].ast"}),
    ("too_many_tree_nodes", G14, _replace_tree(13, flatten(_wide), False), {"nodes[13].ast"}),
    ("src_outside_function", G14, _set("nodes[1].src", "1:5:0"), {"nodes[1].src"}),
    ("src_out_of_order", G14, _swap_src(1, 2), {"nodes[2].src"}),
    ("span_reversed", G14, _set("nodes[1].span.end_line", 16), {"nodes[1].span"}),
    ("unsupported_without_assembly", G14, _set("unsupported", ["InlineAssembly"]), {"unsupported"}),
    ("sample_id_other_function", G14, _set("sample_id", "p03-g14_calls_and_state__G14__other__orig"), {"sample_id"}),
    # Lỗi cấu trúc (lớp schema)
    ("missing_field", G14, _del(["nodes", 2, "writes_state"]), {"nodes[2].writes_state"}),
    ("unknown_field", G14, _set("nodes[2].lable", 0), {"nodes[2].lable"}),
    ("bad_edge_type", G14, _set("edges[1][2]", "jump"), {"edges[1][2]"}),
    ("bad_call_kind", G14, _set("nodes[4].call_kind", "call"), {"nodes[4].call_kind"}),
    ("label_out_of_range", G14, _set("nodes[4].label", 2), {"nodes[4].label"}),
    ("wrong_schema_version", G14, _set("schema_version", "graph-v2"), {"schema_version"}),
    ("edge_too_short", G14, _set("edges[3]", [3, 4]), {"edges[3]"}),
]


def test_mutation_bases_are_valid():
    assert _deep_cut and "TRUNC" in _deep_flat["types"]
    for name in {G01, G03, G14}:
        assert gv.validate_graph(load(name)) == []


@pytest.mark.parametrize("name,base,mutate,expected", MUTATIONS, ids=[m[0] for m in MUTATIONS])
def test_invalid_graph_reports_exact_fields(name, base, mutate, expected):
    g = copy.deepcopy(load(base))
    mutate(g)
    issues = gv.validate_graph(g)
    assert paths(issues) == expected, "\n".join(map(str, issues))


def test_too_many_statements_uses_config_limit():
    limits = {**gv.load_limits(), "max_statements": 3}
    issues = gv.validate_graph(load(G01), limits)
    assert paths(issues) == {"nodes"}
    assert "too_many_nodes" in issues[0].message


def test_truncated_by_size_is_valid():
    g = load(G14)
    cut, flag = truncate(_wide, 256, 32)
    assert flag and len(cut["types"]) == 256 and "TRUNC" not in cut["types"]
    _replace_tree(13, cut, True)(g)
    assert gv.validate_graph(g) == []


# ---------------------------------------------------------------------------
# 4. JSONL và CLI
# ---------------------------------------------------------------------------

def test_jsonl_reports_line_numbers_duplicates_and_broken_json(tmp_path):
    good, other = load(G01), load(G03)
    bad = copy.deepcopy(other)
    bad["nodes"][0]["label"] = 0
    f = tmp_path / "graphs.jsonl"
    f.write_text("\n".join([json.dumps(good), json.dumps(bad), "{không phải json", "", json.dumps(good)]) + "\n",
                 encoding="utf-8")
    issues = gv.validate_jsonl(f)
    assert {(i.line, i.path) for i in issues} == {(2, "nodes[0].label"), (3, ""), (5, "graph_id")}
    assert "trùng với dòng 1" in next(i.message for i in issues if i.line == 5)


def test_cli_exit_codes(tmp_path, capsys):
    assert gv.main([str(p) for p in VALID_FILES]) == 0
    bad = load(G14)
    bad["nodes"][0]["label"] = 0
    f = tmp_path / "bad.json"
    f.write_text(json.dumps(bad), encoding="utf-8")
    assert gv.main([str(f)]) == 1
    out = capsys.readouterr().out
    assert "[LỖI]" in out and "nodes[0].label" in out
