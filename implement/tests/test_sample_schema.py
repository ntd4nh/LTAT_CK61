"""Test cho schema sample-v1 và validator (việc S-01).

1. Schema hợp lệ theo JSON Schema 2020-12.
2. Mẫu hợp lệ viết tay (R1a, R1b, neutral) qua validator.
3. Mẫu sai bị từ chối, và validator chỉ ra ĐÚNG các trường lỗi ghi trong invalid/expected.json.
4. Tệp JSONL: báo số dòng, bắt sample_id trùng và dòng JSON hỏng; lệnh CLI trả mã thoát đúng.
5. Đủ trường để ghép nhãn vào nút: biên dịch tệp biến thể bằng đúng solc_version của mẫu,
   mọi stmt_src trùng src của một nút câu lệnh theo P-03 mục 2.1, removed_src trùng phần đã gỡ.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
import solcx

from sbpvd import env_check
from sbpvd.data import validate as v

IMPL = Path(__file__).resolve().parents[1]
FIX = IMPL / "tests" / "fixtures" / "samples"
VALID = sorted((FIX / "valid").glob("*.json"))
EXPECTED_INVALID = json.loads((FIX / "invalid" / "expected.json").read_text(encoding="utf-8"))


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# 1–3. Schema, mẫu hợp lệ, mẫu sai
# ---------------------------------------------------------------------------

def test_schema_is_valid_draft_2020_12():
    import jsonschema

    schema = load(v.SCHEMA_PATH)
    assert schema["$schema"].endswith("2020-12/schema")
    jsonschema.Draft202012Validator.check_schema(schema)
    assert schema["properties"]["schema_version"]["const"] == v.SCHEMA_VERSION


def test_fixtures_cover_plan_requirements():
    """Kế hoạch: ≥3 mẫu hợp lệ (sau khi gỡ R1a, sau khi gỡ R1b, neutral) và ≥3 mẫu sai."""
    samples = [load(p) for p in VALID]
    kinds = {s["sbp"][0]["type"] if s["sbp"] else s["variant"] for s in samples}
    assert {"R1a", "R1b", "original_unguarded"} <= kinds
    assert {s["neutral_source"] for s in samples} >= {"unguarded_in_sbp_contract", "contract_without_sbp"}
    assert len(EXPECTED_INVALID) >= 3
    on_disk = {p.stem for p in (FIX / "invalid").glob("*.json")} - {"expected"}
    assert on_disk == set(EXPECTED_INVALID)


@pytest.mark.parametrize("path", VALID, ids=[p.stem for p in VALID])
def test_valid_sample_passes(path):
    assert v.validate_sample(load(path)) == []


@pytest.mark.parametrize("name", sorted(EXPECTED_INVALID))
def test_invalid_sample_reports_exact_fields(name):
    issues = v.validate_sample(load(FIX / "invalid" / f"{name}.json"))
    assert issues, f"{name}: validator phải từ chối"
    assert {i.path for i in issues} == set(EXPECTED_INVALID[name]["paths"]), [str(i) for i in issues]


def test_non_object_record_is_rejected():
    assert [i.path for i in v.validate_sample([1, 2])] == [""]


# ---------------------------------------------------------------------------
# 4. Tệp JSONL và lệnh CLI
# ---------------------------------------------------------------------------

def write_jsonl(path: Path, lines: list[str]) -> Path:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_jsonl_reports_line_numbers_duplicates_and_broken_json(tmp_path):
    good = [json.dumps(load(p)) for p in VALID]
    bad_rec = load(FIX / "invalid" / "missing_call_kind.json")
    bad_rec["contract_uid"] = "fx-other"  # tránh trùng sample_id với dòng 1
    bad_rec["sample_id"] = bad_rec["sample_id"].replace("fx-f01", "fx-other")
    bad = json.dumps(bad_rec)
    f = write_jsonl(tmp_path / "s.jsonl", good + [good[0], "{không phải json", bad])
    issues = v.validate_jsonl(f)
    n = len(good)
    assert {(i.line, i.path) for i in issues} == {
        (n + 1, "sample_id"),                         # trùng với dòng 1
        (n + 2, ""),                                  # JSON hỏng
        (n + 3, "statement_labels[0].call_kind"),     # thiếu call_kind
    }


def test_cli_exit_codes(tmp_path, capsys):
    ok = write_jsonl(tmp_path / "ok.jsonl", [json.dumps(load(p)) for p in VALID])
    assert v.main([str(ok)]) == 0
    bad = FIX / "invalid" / "neutral_with_positive.json"
    assert v.main([str(ok), str(bad)]) == 1
    out = capsys.readouterr().out
    assert "[OK]" in out and "[LỖI]" in out and "statement_labels" in out


# ---------------------------------------------------------------------------
# 5. Đủ trường để ghép nhãn vào nút (thay cho bước "B xác nhận")
# ---------------------------------------------------------------------------

STATEMENT_NODES = {
    "ExpressionStatement", "VariableDeclarationStatement", "Return", "EmitStatement",
    "RevertStatement", "Throw", "Break", "Continue", "InlineAssembly", "PlaceholderStatement",
}


def compile_ast(name: str, text: str, version: str) -> dict:
    missing = env_check.missing_solc_versions([version])
    assert not missing, f"Chưa cài solc {missing}. Chạy: python -m sbpvd.env_check --install"
    out = solcx.compile_standard(
        {"language": "Solidity", "sources": {name: {"content": text}},
         "settings": {"outputSelection": {"*": {"": ["ast"]}}}},
        solc_version=version,
    )
    errors = [e["formattedMessage"] for e in out.get("errors", []) if e["severity"] == "error"]
    assert not errors, errors
    return out["sources"][name]["ast"]


def walk(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from walk(value)
    elif isinstance(node, list):
        for item in node:
            yield from walk(item)


def p03_node_srcs(body: dict) -> set[str]:
    """src của các nút câu lệnh theo P-03 mục 2.1 (nút điều khiển chỉ lấy phần đầu)."""
    srcs = set()
    for n in walk(body):
        kind = n.get("nodeType")
        if kind in STATEMENT_NODES:
            srcs.add(n["src"])
        elif kind in ("IfStatement", "WhileStatement", "DoWhileStatement"):
            srcs.add(n["condition"]["src"])
        elif kind == "ForStatement":
            head = n.get("condition") or n.get("initializationExpression") or n.get("loopExpression")
            if head:
                srcs.add(head["src"])
        elif kind == "TryStatement":
            srcs.add(n["externalCall"]["src"])
    return srcs


def find_function(ast: dict, contract: str, src: str) -> dict:
    for c in ast["nodes"]:
        if c.get("nodeType") == "ContractDefinition" and c["name"] == contract:
            for n in c["nodes"]:
                if n.get("nodeType") == "FunctionDefinition" and n["src"] == src:
                    return n
    raise AssertionError(f"không có hàm nào trong {contract} có src {src}")


@pytest.mark.parametrize("path", VALID, ids=[p.stem for p in VALID])
def test_sample_maps_onto_real_statement_nodes(path):
    s = load(path)
    variant_file = IMPL / s["file_path"]
    source_file = IMPL / s["source_ref"]
    assert hashlib.sha256(source_file.read_bytes()).hexdigest() == s["source_sha256"]

    ast = compile_ast(variant_file.name, variant_file.read_bytes().decode("utf-8"), s["solc_version"])
    fn = find_function(ast, s["contract"], s["function_src"])
    assert fn["name"] == s["function"]
    nodes = p03_node_srcs(fn["body"])
    for field in ("statement_labels", "statement_calls"):
        for item in s[field]:
            assert item["stmt_src"] in nodes, f"{field}: {item['stmt_src']} không phải nút câu lệnh"

    if s["variant"] != "stripped":
        assert s["file_path"] == s["source_ref"], "mẫu neutral dùng chính tệp gốc"
        return
    original = compile_ast(source_file.name, source_file.read_bytes().decode("utf-8"), s["solc_version"])
    sbp = s["sbp"][0]
    if sbp["type"] == "R1a":
        invocations = {m["src"]: m["modifierName"]["name"] for m in walk(original) if m.get("nodeType") == "ModifierInvocation"}
        assert invocations.get(sbp["removed_src"]) == sbp["name"]
        assert sbp["name"] not in {m["modifierName"]["name"] for m in fn.get("modifiers", [])}
    else:
        orig_fn = next(f for f in walk(original)
                       if f.get("nodeType") == "FunctionDefinition" and f.get("name") == s["function"])
        top_level = [st["src"] for st in orig_fn["body"]["statements"]]
        assert set(sbp["removed_src"]) <= set(top_level), "R1b gỡ 3 câu lệnh cấp cao nhất"
        assert len(fn["body"]["statements"]) == len(top_level) - 3
