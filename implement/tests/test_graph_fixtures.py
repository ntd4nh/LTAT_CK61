"""Kiểm tra bộ fixture đồ thị của P-03 (tests/fixtures/graph).

Test này KHÔNG kiểm tra mã G-02/G-03 (chưa có). Nó kiểm tra chính bộ fixture và đáp án viết tay:
  1. mỗi tệp .sol có đúng một tệp .expected.json; đủ số lượng và phủ đủ trường hợp (đặc tả P-03 mục 9);
  2. mỗi fixture biên dịch được với các phiên bản solc đã ghi;
  3. danh sách nút viết tay khớp ĐÚNG và ĐỦ với các câu lệnh lấy từ AST thật theo đặc tả mục 2;
  4. danh sách hàm và hàm bị bỏ qua phủ đủ mọi hàm trong AST;
  5. cạnh viết tay thỏa các bất biến ở đặc tả mục 3.2.

Bộ liệt kê câu lệnh ở đây chỉ dùng để kiểm chứng fixture, không thay cho G-02.
Chạy trong implement/: python -m pytest tests/test_graph_fixtures.py
"""

from __future__ import annotations

import json
from collections import Counter
from functools import lru_cache
from pathlib import Path

import pytest
import solcx

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "graph"
SOL_FILES = sorted(FIXTURE_DIR.glob("g*.sol"))
NAMES = [p.stem for p in SOL_FILES]

EDGE_TYPES = {"seq", "true", "false", "loop_back", "break", "continue", "return", "revert"}
CALL_KINDS = {"external-call", "low-level-call", "low-level-call-value", "delegatecall", "send", "transfer", "wrapper"}
REQUIRED_KINDS = {
    "ExpressionStatement", "VariableDeclarationStatement", "Return", "EmitStatement", "RevertStatement",
    "Throw", "Break", "Continue", "InlineAssembly", "IfStatement", "WhileStatement", "DoWhileStatement",
    "ForStatement", "TryStatement",
}
REQUIRED_COVERS = {
    "multiline", "unicode", "crlf", "nested-if", "for-in-if", "nested-loops", "break-continue", "return-mid",
    "dead-code", "unchecked", "standalone-block", "skipped-functions", "call-kind", "writes-state",
}
HEADERS = {"IfStatement", "WhileStatement", "DoWhileStatement", "ForStatement", "TryStatement"}


def load_expected(name: str) -> dict:
    return json.loads((FIXTURE_DIR / f"{name}.expected.json").read_text(encoding="utf-8"))


def norm(text: str) -> str:
    return " ".join(text.split())


# ---------------------------------------------------------------------------
# Biên dịch và duyệt AST
# ---------------------------------------------------------------------------

@lru_cache(maxsize=None)
def compile_ast(name: str, version: str) -> tuple[dict, bytes]:
    data = (FIXTURE_DIR / f"{name}.sol").read_bytes()
    missing = [v for v in [version] if v not in {str(x) for x in solcx.get_installed_solc_versions()}]
    assert not missing, f"Chưa cài solc {missing}. Chạy: python -m sbpvd.env_check --install"
    out = solcx.compile_standard(
        {"language": "Solidity", "sources": {f"{name}.sol": {"content": data.decode("utf-8")}},
         "settings": {"outputSelection": {"*": {"": ["ast"]}}}},
        solc_version=version,
    )
    errors = [e["formattedMessage"] for e in out.get("errors", []) if e["severity"] == "error"]
    assert not errors, errors
    return out["sources"][f"{name}.sol"]["ast"], data


def id_map(ast: dict) -> dict[int, dict]:
    found: dict[int, dict] = {}

    def walk(n):
        if isinstance(n, dict):
            if "id" in n and "nodeType" in n:
                found[n["id"]] = n
            for k, v in n.items():
                if k != "typeDescriptions":
                    walk(v)
        elif isinstance(n, list):
            for x in n:
                walk(x)

    walk(ast)
    return found


def span(src: str) -> tuple[int, int]:
    start, length, _ = (int(x) for x in src.split(":"))
    return start, length


def lines_of(data: bytes, start: int, length: int) -> tuple[int, int]:
    last = start + max(length, 1) - 1
    return data.count(b"\n", 0, start) + 1, data.count(b"\n", 0, last) + 1


def fn_name(fn: dict) -> str:
    kind = fn.get("kind")
    if kind in ("constructor", "receive", "fallback"):
        return kind
    if fn.get("isConstructor"):
        return "constructor"
    return fn["name"] or "fallback"


def functions_in(ast: dict) -> list[tuple[str, str, dict]]:
    out = []
    for c in ast["nodes"]:
        if c.get("nodeType") == "ContractDefinition":
            for n in c["nodes"]:
                if n.get("nodeType") == "FunctionDefinition":
                    out.append((c["name"], fn_name(n), n))
    return out


def is_builtin(ref, ids: dict) -> bool:
    return ref is None or ref < 0 or ref not in ids


def header_src(stmt: dict) -> str:
    """src của nút phần đầu theo đặc tả mục 2.1."""
    t = stmt["nodeType"]
    if t in ("IfStatement", "WhileStatement", "DoWhileStatement"):
        return stmt["condition"]["src"]
    if t == "TryStatement":
        return stmt["externalCall"]["src"]
    for field in ("condition", "initializationExpression", "loopExpression"):  # ForStatement
        if stmt.get(field):
            return stmt[field]["src"]
    start, _ = span(stmt["src"])
    return f"{start}:3:0"


def enumerate_nodes(body: dict, ids: dict) -> list[dict]:
    """Liệt kê nút câu lệnh của một thân hàm theo đặc tả mục 2, sắp theo byte đầu."""
    nodes: list[dict] = []

    def add(kind, src, stmt, **meta):
        start, length = span(src)
        nodes.append({"kind": kind, "start": start, "length": length, "stmt": stmt, **meta})

    def visit(s):
        t = s["nodeType"]
        if t in ("Block", "UncheckedBlock"):
            for x in s["statements"]:
                visit(x)
        elif t == "IfStatement":
            add(t, header_src(s), s)
            visit(s["trueBody"])
            if s.get("falseBody"):
                visit(s["falseBody"])
        elif t in ("WhileStatement", "DoWhileStatement"):
            add(t, header_src(s), s)
            visit(s["body"])
        elif t == "ForStatement":
            add(t, header_src(s), s, has_condition=bool(s.get("condition")))
            visit(s["body"])
        elif t == "TryStatement":
            add(t, header_src(s), s, catches=len(s["clauses"]) - 1)
            for clause in s["clauses"]:
                visit(clause["block"])
        elif t == "ExpressionStatement":
            e = s["expression"]
            callee = e.get("expression") if e["nodeType"] == "FunctionCall" else None
            ref = callee.get("referencedDeclaration") if callee and callee["nodeType"] == "Identifier" else None
            if ref is not None and not is_builtin(ref, ids) and ids[ref]["nodeType"] == "EventDefinition":
                add("EmitStatement", s["src"], s)
            elif callee and callee["nodeType"] == "Identifier" and callee["name"] == "revert" and is_builtin(ref, ids):
                add(t, s["src"], s, revert_call=True)
            else:
                add(t, s["src"], s)
        else:
            add(t, s["src"], s)

    visit(body)
    return sorted(nodes, key=lambda n: n["start"])


# ---------------------------------------------------------------------------
# Tham số cho pytest
# ---------------------------------------------------------------------------

def version_cases():
    cases = []
    for name in NAMES:
        exp_path = FIXTURE_DIR / f"{name}.expected.json"
        if exp_path.exists():
            for v in load_expected(name)["solc"]:
                cases.append(pytest.param(name, v, id=f"{name}@{v}"))
    return cases


# ---------------------------------------------------------------------------
# 1. Đủ tệp và phủ đủ trường hợp
# ---------------------------------------------------------------------------

def test_fixture_files_are_paired_and_enough():
    expected_files = sorted(p.name.replace(".expected.json", "") for p in FIXTURE_DIR.glob("g*.expected.json"))
    assert expected_files == NAMES
    assert len(NAMES) >= 15
    for name in NAMES:
        assert load_expected(name)["file"] == f"{name}.sol"


def test_coverage_of_statement_kinds_and_cases():
    kinds, covers = set(), set()
    multiline = False
    for name in NAMES:
        exp = load_expected(name)
        covers |= set(exp["covers"])
        for f in exp["functions"]:
            for n in f["nodes"]:
                kinds.add(n["kind"])
                if "lines" in n and n["lines"][0] != n["lines"][1]:
                    multiline = True
        if exp["skipped"]:
            covers.add("skipped-functions")
        if any(f["call_kind"] for f in exp["functions"]):
            covers.add("call-kind")
        if any(f["writes_state"] for f in exp["functions"]):
            covers.add("writes-state")
        if any(f["unreachable"] for f in exp["functions"]):
            covers.add("dead-code")
    data = {name: (FIXTURE_DIR / f"{name}.sol").read_bytes() for name in NAMES}
    assert any(b"\r\n" in d for d in data.values()), "Thiếu fixture dùng CRLF"
    assert any(any(ch > 127 for ch in d) for d in data.values()), "Thiếu fixture có ký tự Unicode"
    assert multiline, "Thiếu nút trải nhiều dòng"
    assert not REQUIRED_KINDS - kinds, f"Thiếu loại nút: {REQUIRED_KINDS - kinds}"
    assert not REQUIRED_COVERS - covers, f"Thiếu trường hợp: {REQUIRED_COVERS - covers}"


# ---------------------------------------------------------------------------
# 2–4. Biên dịch, khớp nút với AST, đủ hàm
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name,version", version_cases())
def test_nodes_match_ast_exactly(name, version):
    ast, data = compile_ast(name, version)
    ids = id_map(ast)
    fns = {(c, f): n for c, f, n in functions_in(ast)}
    for exp_fn in load_expected(name)["functions"]:
        key = (exp_fn["contract"], exp_fn["function"])
        assert key in fns, f"Không thấy hàm {key} trong AST"
        actual = enumerate_nodes(fns[key]["body"], ids)
        stmt_nodes = exp_fn["nodes"][1:-1]
        assert exp_fn["nodes"][0] == {"id": 0, "kind": "ENTRY"}
        assert exp_fn["nodes"][-1] == {"id": len(stmt_nodes) + 1, "kind": "EXIT"}
        assert [n["id"] for n in stmt_nodes] == list(range(1, len(stmt_nodes) + 1))
        got = [(a["kind"], list(lines_of(data, a["start"], a["length"])),
                norm(data[a["start"]:a["start"] + a["length"]].decode("utf-8"))) for a in actual]
        want = [(n["kind"], n["lines"], norm(n["text"])) for n in stmt_nodes]
        assert got == want, f"{key}: nút từ AST khác đáp án.\nAST:     {got}\nĐáp án: {want}"


@pytest.mark.parametrize("name,version", version_cases())
def test_functions_and_skips_are_complete(name, version):
    ast, _ = compile_ast(name, version)
    exp = load_expected(name)
    graphed = {(f["contract"], f["function"]) for f in exp["functions"]}
    skipped = {(s["contract"], s["function"]): s["reason"] for s in exp["skipped"]}
    assert not graphed & set(skipped)
    for c, f, n in functions_in(ast):
        body = n.get("body")
        reason = "no_body" if not body else ("empty_body" if not body["statements"] else None)
        if reason:
            assert skipped.get((c, f)) == reason, f"{(c, f)} phải bị bỏ qua với lý do {reason}"
        else:
            assert (c, f) in graphed, f"Thiếu đáp án cho hàm {(c, f)}"
    assert len(graphed) + len(skipped) == len(functions_in(ast))


# ---------------------------------------------------------------------------
# 5. Bất biến của cạnh và giá trị chú thích
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", NAMES)
def test_edges_satisfy_invariants(name):
    exp = load_expected(name)
    ast, _ = compile_ast(name, exp["solc"][0])
    ids = id_map(ast)
    fns = {(c, f): n for c, f, n in functions_in(ast)}
    for exp_fn in exp["functions"]:
        key = (exp_fn["contract"], exp_fn["function"])
        meta = enumerate_nodes(fns[key]["body"], ids)
        n_stmt = len(meta)
        exit_id = n_stmt + 1
        kind = {0: "ENTRY", exit_id: "EXIT", **{i + 1: m["kind"] for i, m in enumerate(meta)}}
        edges = [tuple(e) for e in exp_fn["edges"]]
        assert len(edges) == len(set(edges)), f"{key}: cạnh trùng"
        out = {i: [] for i in kind}
        incoming = {i: [] for i in kind}
        for s, d, t in edges:
            assert s in kind and d in kind, f"{key}: cạnh {s}->{d} trỏ tới nút không tồn tại"
            assert t in EDGE_TYPES, f"{key}: loại cạnh lạ {t}"
            out[s].append((d, t))
            incoming[d].append((s, t))
        assert not incoming[0], f"{key}: ENTRY có cạnh đi vào"
        assert not out[exit_id], f"{key}: EXIT có cạnh đi ra"
        assert [t for _, t in out[0]] == ["seq"], f"{key}: ENTRY phải có đúng một cạnh seq"
        for i in range(1, exit_id):
            m = meta[i - 1]
            types = Counter(t for _, t in out[i])
            k = m["kind"]
            if k == "IfStatement" or k == "WhileStatement":
                assert types == Counter({"true": 1, "false": 1}), (key, i, types)
            elif k == "ForStatement":
                want = Counter({"true": 1, "false": 1}) if m["has_condition"] else Counter({"true": 1})
                assert types == want, (key, i, types)
            elif k == "DoWhileStatement":
                assert types == Counter({"loop_back": 1, "false": 1}), (key, i, types)
            elif k == "TryStatement":
                assert types == Counter({"true": 1, "false": m["catches"]}), (key, i, types)
            elif k == "Break":
                assert types == Counter({"break": 1}), (key, i, types)
            elif k == "Continue":
                assert types == Counter({"continue": 1}), (key, i, types)
                assert kind[out[i][0][0]] in ("WhileStatement", "ForStatement", "DoWhileStatement")
            elif k == "Return":
                assert out[i] == [(exit_id, "return")], (key, i, out[i])
            elif k in ("Throw", "RevertStatement") or m.get("revert_call"):
                assert out[i] == [(exit_id, "revert")], (key, i, out[i])
            else:
                assert len(out[i]) == 1 and out[i][0][1] in ("seq", "loop_back"), (key, i, out[i])
            for d, t in out[i]:
                if t == "loop_back" and k != "DoWhileStatement":
                    assert kind[d] in ("WhileStatement", "ForStatement"), (key, i, d)
                if t in ("return", "revert"):
                    assert d == exit_id
        # Đích của break, continue, loop_back theo vòng lặp gần nhất (đặc tả mục 3.1, 3.2).
        loops = [(i + 1, *span(m["stmt"]["src"])) for i, m in enumerate(meta)
                 if m["kind"] in ("WhileStatement", "ForStatement", "DoWhileStatement")]

        def start_of(node_id):
            return meta[node_id - 1]["start"] if 1 <= node_id <= n_stmt else float("inf")

        def innermost_loop(pos):
            inside = [(length, hid, st) for hid, st, length in loops if st <= pos < st + length]
            return min(inside) if inside else None

        for i in range(1, exit_id):
            k = meta[i - 1]["kind"]
            for d, t in out[i]:
                if t not in ("break", "continue") and not (t == "loop_back" and k != "DoWhileStatement"):
                    continue
                loop = innermost_loop(meta[i - 1]["start"])
                assert loop, f"{key}: nút {i} có cạnh {t} nhưng không nằm trong vòng lặp"
                length, hid, st = loop
                if t in ("continue", "loop_back"):
                    assert d == hid, f"{key}: {t} từ nút {i} phải về phần đầu vòng lặp {hid}, không phải {d}"
                else:
                    assert d != hid and not (st <= start_of(d) < st + length), \
                        f"{key}: break từ nút {i} phải ra ngoài vòng lặp {hid}, không phải {d}"

        seen, stack = {0}, [0]
        while stack:
            for d, _ in out[stack.pop()]:
                if d not in seen:
                    seen.add(d)
                    stack.append(d)
        assert exit_id in seen, f"{key}: EXIT không đến được"
        unreachable = {i for i in range(1, exit_id) if i not in seen}
        assert unreachable == set(exp_fn["unreachable"]), f"{key}: nút không đến được {unreachable}"


@pytest.mark.parametrize("name", NAMES)
def test_call_kind_and_writes_state_values(name):
    for exp_fn in load_expected(name)["functions"]:
        n_stmt = len(exp_fn["nodes"]) - 2
        for node_id, ck in exp_fn["call_kind"].items():
            assert 1 <= int(node_id) <= n_stmt and ck in CALL_KINDS, (name, node_id, ck)
        for node_id in exp_fn["writes_state"]:
            assert 1 <= node_id <= n_stmt, (name, node_id)
