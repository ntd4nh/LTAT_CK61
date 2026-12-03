"""Kiểm tra bộ fixture SBP của P-02 (tests/fixtures/sbp).

Test này kiểm tra chính bộ fixture; mã D-03 được kiểm tra trên cùng bộ fixture ở tests/test_sbp_detect.py:
  1. expected_labels.json khớp với các tệp .sol (đủ tệp, đoạn mã nằm đúng dòng);
  2. mỗi fixture biên dịch được với các phiên bản solc đã ghi;
  3. dòng của hàm, modifier và câu lệnh nhãn 1 khớp đúng nút AST thật của solc;
  4. danh sách hàm trong expected là đầy đủ (mọi hàm có thân đều được phân loại);
  5. biến thể sau khi gỡ SBP theo mục "strip" vẫn biên dịch được.

Phần 2–5 cần các phiên bản solc ghi trong `compile_versions`. Mọi phiên bản đó phải có trong
configs/solc.yaml để `python -m sbpvd.env_check --install` tự cài; thiếu solc thì test báo lỗi
kèm lệnh cài (không skip). Đặc tả: docs/specs/sbp-label-spec.md.
Chạy trong implement/: python -m pytest tests/test_sbp_fixtures.py -v
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import solcx

from sbpvd import env_check

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "sbp"
EXPECTED = json.loads((FIXTURE_DIR / "expected_labels.json").read_text(encoding="utf-8"))
FIXTURES = EXPECTED["fixtures"]
FIXTURE_IDS = [f["file"] for f in FIXTURES]

STATEMENT_TYPES = {
    "VariableDeclarationStatement", "ExpressionStatement", "Return", "EmitStatement",
    "IfStatement", "WhileStatement", "DoWhileStatement", "ForStatement", "TryStatement",
    "Throw", "RevertStatement", "InlineAssembly", "Break", "Continue", "Block", "UncheckedBlock",
}
HEADER_FIELD = {
    "if-header": ("IfStatement", "condition"),
    "while-header": ("WhileStatement", "condition"),
    "do-while-header": ("DoWhileStatement", "condition"),
    "for-header": ("ForStatement", "condition"),
    "try-header": ("TryStatement", "externalCall"),
}
REQUIRED_COVERAGE = {
    "R1a", "R1b", "R1a-reject", "R1b-reject-no-check", "name-without-lock",
    "call-in-if-condition", "call-in-require", "multiline-statement", "unicode-comment",
    "neutral-no-sbp", "neutral-unguarded",
}
CALL_KINDS = {"external-call", "low-level-call", "low-level-call-value", "delegatecall", "send", "transfer", "wrapper"}


# ---------------------------------------------------------------------------
# Tiện ích
# ---------------------------------------------------------------------------

def read_bytes(name: str) -> bytes:
    return (FIXTURE_DIR / name).read_bytes()


def source_lines(name: str) -> list[str]:
    return read_bytes(name).decode("utf-8").splitlines()


def src_to_lines(src: str, data: bytes) -> tuple[int, int]:
    """Đổi "start:length:file" (đơn vị byte UTF-8) sang (dòng đầu, dòng cuối), đánh số từ 1."""
    start, length, _ = (int(x) for x in src.split(":"))
    end = start + max(length, 1) - 1
    return data[:start].count(b"\n") + 1, data[:end].count(b"\n") + 1


def walk(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from walk(value)
    elif isinstance(node, list):
        for item in node:
            yield from walk(item)


def function_name(fn: dict) -> str:
    kind = fn.get("kind")
    if kind in ("constructor", "receive", "fallback"):
        return kind
    if fn.get("isConstructor"):  # solc 0.4.x
        return "constructor"
    if fn.get("name") == "" and kind is None:  # fallback ở 0.4.x
        return "fallback"
    return fn["name"]


def apply_strip(text: str, functions: list[dict]) -> str:
    """Gỡ SBP trên văn bản theo mục "strip" — cài đặt tham chiếu tối giản, chỉ dùng cho fixture."""
    lines = text.split("\n")
    drop: set[int] = set()
    for fn in functions:
        for op in fn.get("strip", []):
            if op["remove"] == "statement":
                drop.update(range(op["start_line"], op["end_line"] + 1))
            else:
                idx = op["line"] - 1
                pattern = r"\s+" + re.escape(op["remove"]) + r"(\s*\(\s*\))?(?=[\s{])"
                new, n = re.subn(pattern, "", lines[idx], count=1)
                assert n == 1, f"không tìm thấy modifier {op['remove']} ở dòng {op['line']}"
                lines[idx] = new
    return "\n".join(line for i, line in enumerate(lines, start=1) if i not in drop)


def solc_ast(name: str, content: str, version: str) -> dict:
    missing = env_check.missing_solc_versions([version])
    assert not missing, f"Chưa cài solc {missing}. Chạy: python -m sbpvd.env_check --install"
    out = solcx.compile_standard(
        {
            "language": "Solidity",
            "sources": {name: {"content": content}},
            "settings": {"outputSelection": {"*": {"": ["ast"]}}},
        },
        solc_version=version,
    )
    errors = [e["formattedMessage"] for e in out.get("errors", []) if e["severity"] == "error"]
    assert not errors, "\n".join(errors)
    return out["sources"][name]["ast"]


def collect_functions(ast: dict) -> dict[tuple[str, str], dict]:
    result = {}
    for contract in ast["nodes"]:
        if contract.get("nodeType") != "ContractDefinition" or contract.get("contractKind") == "interface":
            continue
        for node in contract["nodes"]:
            if node.get("nodeType") == "FunctionDefinition" and node.get("body"):
                result[(contract["name"], function_name(node))] = node
    return result


def compile_cases(only_with_strip: bool = False):
    for fx in FIXTURES:
        if only_with_strip and not any(fn.get("strip") for fn in fx["functions"]):
            continue  # F03, F12: không có hàm cần gỡ SBP
        for version in fx["compile_versions"]:
            yield pytest.param(fx, version, id=f"{fx['file']}@{version}")


# ---------------------------------------------------------------------------
# 1. Kiểm tra tĩnh (không cần solc)
# ---------------------------------------------------------------------------

def test_every_sol_file_has_expectations():
    on_disk = {p.name for p in FIXTURE_DIR.glob("*.sol")}
    assert on_disk == set(FIXTURE_IDS)
    assert len(on_disk) >= 12, "P-02 yêu cầu ≥12 fixture"


def test_required_cases_are_covered():
    covered = {tag for fx in FIXTURES for tag in fx["covers"]}
    assert REQUIRED_COVERAGE <= covered, f"thiếu: {REQUIRED_COVERAGE - covered}"
    outcomes = {fn["outcome"] for fx in FIXTURES for fn in fx["functions"]}
    assert {"stripped", "neutral", "excluded", "not_sample"} <= outcomes


def test_two_versions_or_reason():
    for fx in FIXTURES:
        versions = fx["compile_versions"]
        assert len(versions) >= 2, fx["file"]
        has_04 = any(v.startswith("0.4.") for v in versions)
        has_08 = any(v.startswith("0.8.") for v in versions)
        assert (has_04 and has_08) or fx.get("version_note"), f"{fx['file']}: cần 0.4.x và 0.8.x hoặc lý do"


def test_fixture_versions_are_installed_by_env_check():
    """Người clone mới chỉ chạy `env_check --install`; phiên bản nào fixture dùng cũng phải có trong solc.yaml."""
    used = {v for fx in FIXTURES for v in fx["compile_versions"]}
    configured = {e["version"] for e in env_check.load_config()}
    assert used <= configured, f"thêm vào configs/solc.yaml: {sorted(used - configured)}"


@pytest.mark.parametrize("fx", FIXTURES, ids=FIXTURE_IDS)
def test_text_anchors_match_lines(fx):
    lines = source_lines(fx["file"])
    for fn in fx["functions"]:
        for pos in fn.get("positives", []):
            assert pos["text"] in lines[pos["start_line"] - 1], (fn["function"], pos)
            assert pos["call_kind"] in CALL_KINDS
        for chk in fn.get("zero_checks", []):
            assert chk["text"] in lines[chk["line"] - 1], (fn["function"], chk)
        for op in fn.get("strip", []):
            if op["remove"] == "statement":
                assert op["text"] in lines[op["start_line"] - 1], (fn["function"], op)
            else:
                assert op["remove"] in lines[op["line"] - 1], (fn["function"], op)
        if fn["outcome"] == "stripped":
            assert fn.get("positives"), f"{fn['function']}: hàm stripped phải có ≥1 nhãn 1"
        else:
            assert not fn.get("positives"), f"{fn['function']}: hàm {fn['outcome']} không được có nhãn 1"


# ---------------------------------------------------------------------------
# 2–4. Đối chiếu với AST thật của solc
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("fx,version", list(compile_cases()))
def test_fixture_matches_solc_ast(fx, version):
    data = read_bytes(fx["file"])
    ast = solc_ast(fx["file"], data.decode("utf-8"), version)
    functions = collect_functions(ast)

    expected_keys = {(fn["contract"], fn["function"]) for fn in fx["functions"]}
    assert set(functions) == expected_keys, "danh sách hàm trong expected_labels.json chưa đầy đủ hoặc thừa"

    modifiers = {
        (c["name"], n["name"]): n
        for c in ast["nodes"] if c.get("nodeType") == "ContractDefinition"
        for n in c["nodes"] if n.get("nodeType") == "ModifierDefinition"
    }
    for guard in fx["guards"]:
        if guard["kind"] == "modifier":
            node = modifiers[(guard["contract"], guard["name"])]
            assert src_to_lines(node["src"], data)[0] == guard["line"], guard

    for fn in fx["functions"]:
        node = functions[(fn["contract"], fn["function"])]
        assert src_to_lines(node["src"], data)[0] == fn["line"], fn["function"]

        invoked = {m["modifierName"]["name"] for m in node.get("modifiers", [])}
        for sbp in fn.get("sbp", []):
            if sbp["type"] == "R1a":
                assert sbp["name"] in invoked, (fn["function"], sbp)

        body_nodes = list(walk(node["body"]))
        for pos in fn.get("positives", []):
            want = (pos["start_line"], pos["end_line"])
            if pos["node_part"] == "statement":
                spans = {src_to_lines(n["src"], data) for n in body_nodes if n.get("nodeType") in STATEMENT_TYPES}
            else:
                node_type, field = HEADER_FIELD[pos["node_part"]]
                spans = {src_to_lines(n[field]["src"], data) for n in body_nodes if n.get("nodeType") == node_type}
            assert want in spans, f"{fn['function']}: không có nút {pos['node_part']} trải dòng {want}"


# ---------------------------------------------------------------------------
# 5. Biến thể sau khi gỡ SBP vẫn biên dịch được
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("fx,version", list(compile_cases(only_with_strip=True)))
def test_stripped_variant_compiles(fx, version):
    stripped_fns = [fn for fn in fx["functions"] if fn.get("strip")]
    original = read_bytes(fx["file"]).decode("utf-8")
    variant = apply_strip(original, stripped_fns)
    ast = solc_ast(fx["file"], variant, version)
    functions = collect_functions(ast)
    for fn in stripped_fns:
        node = functions[(fn["contract"], fn["function"])]
        invoked = {m["modifierName"]["name"] for m in node.get("modifiers", [])}
        removed = {op["remove"] for op in fn["strip"] if op["remove"] != "statement"}
        assert not (invoked & removed), f"{fn['function']}: modifier chưa được gỡ"
        for pos in fn["positives"]:
            assert pos["text"] in variant, f"{fn['function']}: câu lệnh nhãn 1 bị mất sau khi gỡ"
