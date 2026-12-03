"""Test D-04: gỡ SBP theo span byte, biên dịch lại, so AST (P-02 mục 3.3, 4.2)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sbpvd.data import sbp_detect as sd
from sbpvd.data import sbp_strip as st
from sbpvd.solidity.ast_loader import SolidityAst
from sbpvd.solidity.compile import compile_file

from test_sbp_detect import CASES, FIXTURE_DIR, fake_corpus


def groups_of(path: Path, version: str) -> tuple[list[dict], dict]:
    res = compile_file(path, version).raise_for_error()
    recs, _ = sd.analyze(SolidityAst(res.output, res.contents, res.version), [res.main],
                         extra={"unit_path": path.name, "solc_version": version})
    return st.plan_groups(recs), res.contents


@pytest.fixture(scope="module")
def cache(tmp_path_factory):
    return tmp_path_factory.mktemp("cache")


# ---------------------------------------------------------------------------
# 1. Fixture P-02
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("fx,version", CASES)
def test_fixture_variants_compile_and_differ_only_by_removed_nodes(fx, version, cache):
    path = FIXTURE_DIR / fx["file"]
    groups, contents = groups_of(path, version)
    stripped = {(f["contract"], f["function"]) for f in fx["functions"] if f["outcome"] == "stripped"}
    guarded = {(f["contract"], f["function"]) for g in groups for f in g["functions"]}
    assert stripped <= guarded
    for g in groups:
        rec = st.strip_group(g, base=FIXTURE_DIR, cache_dir=cache, out_dir=None)
        assert rec["status"] == "ok", rec["reason"]
        data = contents[rec["file"]]
        new = st.apply_removals(data, st.removal_spans(data, rec["removed_src"], rec["sbp_type"]))
        assert len(data) - len(new) == rec["removed_bytes"] > 0
        for f in rec["functions"]:
            start, length, _ = st.parse_src(f["function_src_variant"])
            text = new[start:start + length].decode("utf-8")
            assert text.startswith(("function", "fallback", "receive")) and text.rstrip().endswith("}")
            header = text.split("{", 1)[0]
            if rec["sbp_type"] == "R1a":
                assert not any(n in header.split() or f"{n}(" in header for n in f["names"])
            for s in f["removed_src"]:
                a, n, _ = st.parse_src(s)
                assert data[a:a + n] not in new[start:start + length] or rec["sbp_type"] == "R1a"


@pytest.mark.parametrize("fx,version", CASES)
def test_fixture_strip_matches_expected_lines(fx, version, cache):
    """Dòng bị xóa khớp trường `strip` của fixture: R1a xóa đúng chữ `remove`; R1b xóa đúng các dòng start–end."""
    groups, contents = groups_of(FIXTURE_DIR / fx["file"], version)
    by_fn = {(f["contract"], f["function"]): f for g in groups for f in g["functions"]}
    for fn in fx["functions"]:
        if fn["outcome"] != "stripped":
            continue
        got = by_fn[(fn["contract"], fn["function"])]
        data = contents[next(iter(contents))] if len(contents) == 1 else contents[fx["file"]]
        texts = [data[a:a + n].decode("utf-8") for a, n, _ in map(st.parse_src, got["removed_src"])]
        if len(fn["strip"]) == 1 and "remove" in fn["strip"][0]:
            assert texts == [fn["strip"][0]["remove"]]
        else:
            assert [t.splitlines()[0].strip() for t in texts] == [op["text"] for op in fn["strip"]]


# ---------------------------------------------------------------------------
# 2. Xóa byte và ánh xạ vị trí
# ---------------------------------------------------------------------------


def test_r1a_removes_spaces_but_not_newlines():
    data = b"function f() public\n        nonReentrant {"
    a = data.index(b"nonReentrant")
    spans = st.removal_spans(data, [f"{a}:12:0"], "R1a")
    assert st.apply_removals(data, spans) == b"function f() public\n {"
    data2 = b"function f() public  \tnonReentrant {"
    a2 = data2.index(b"nonReentrant")
    assert st.apply_removals(data2, st.removal_spans(data2, [f"{a2}:12:0"], "R1a")) == b"function f() public {"


def test_overlapping_or_out_of_file_spans_are_rejected():
    with pytest.raises(ValueError):
        st.removal_spans(b"abcdefgh", ["0:4:0", "2:4:0"], "R1b")
    with pytest.raises(ValueError):
        st.removal_spans(b"abc", ["2:5:0"], "R1b")


def test_map_offset_and_src():
    spans = [(10, 15), (30, 32)]
    assert [st.map_offset(o, spans) for o in (0, 10, 15, 20, 30, 32, 40)] == [0, 10, 10, 15, 25, 25, 33]
    assert st.map_src("5:40:0", spans) == "5:33:0"


# ---------------------------------------------------------------------------
# 3. Phát hiện biến thể hỏng
# ---------------------------------------------------------------------------

SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract C {
    uint x;
    uint y;
    function f() public { x = y + 1; y = 2; }
}
"""


def _group(tmp_path: Path, needle: str, kind: str = "R1b", length: int | None = None) -> dict:
    (tmp_path / "C.sol").write_bytes(SRC.encode())
    data = SRC.encode()
    a = data.index(needle.encode())
    fn = data.index(b"function f")
    return {"unit_path": "C.sol", "solc_version": "0.8.34", "file": "C.sol", "type": kind, "meta": {},
            "functions": [{"contract": "C", "function": "f", "function_src": f"{fn}:{data.index(b'}', fn) + 1 - fn}:0",
                           "name": "lock", "removed_src": [f"{a}:{length or len(needle)}:0"]}]}


def test_statement_removal_is_ok(tmp_path):
    rec = st.strip_group(_group(tmp_path, "y = 2;"), base=tmp_path, cache_dir=tmp_path / "c", out_dir=None)
    assert rec["status"] == "ok", rec["reason"]


def test_partial_expression_removal_is_ast_diff_mismatch(tmp_path):
    rec = st.strip_group(_group(tmp_path, " + 1"), base=tmp_path, cache_dir=tmp_path / "c", out_dir=None)
    assert rec["status"] == "ast_diff_mismatch" and "nút bị xóa" in rec["reason"]


def test_wrong_node_kind_is_ast_diff_mismatch(tmp_path):
    """Xóa một câu lệnh nhưng khai báo là R1a: chỉ được mất ModifierInvocation."""
    rec = st.strip_group(_group(tmp_path, "y = 2;", kind="R1a"), base=tmp_path, cache_dir=tmp_path / "c", out_dir=None)
    assert rec["status"] == "ast_diff_mismatch"


def test_broken_variant_is_strip_compile_failed(tmp_path):
    rec = st.strip_group(_group(tmp_path, "{ x", length=1), base=tmp_path, cache_dir=tmp_path / "c", out_dir=None)
    assert rec["status"] == "strip_compile_failed" and rec["reason"].startswith("syntax_error")


# ---------------------------------------------------------------------------
# 4. Chạy hàng loạt
# ---------------------------------------------------------------------------


def test_batch_on_fake_corpus(tmp_path):
    status = fake_corpus(tmp_path)
    cache = tmp_path / "cache"
    sd.run_batch(status_path=status, base=tmp_path, cache_dir=cache, workers=2, hits_path=tmp_path / "h.jsonl",
                 run_path=tmp_path / "r.json", log=lambda *_: None)
    kw = dict(hits_path=tmp_path / "h.jsonl", out_dir=tmp_path / "variants", base=tmp_path, cache_dir=cache,
              workers=2, log=lambda *_: None)
    run1 = st.run_batch(variants_path=tmp_path / "v1.jsonl", run_path=tmp_path / "r1.json", **kw)
    run2 = st.run_batch(variants_path=tmp_path / "v2.jsonl", run_path=tmp_path / "r2.json", **kw)
    assert (tmp_path / "v1.jsonl").read_bytes() == (tmp_path / "v2.jsonl").read_bytes()
    assert run1["counts"] == run2["counts"] == {"R1a:ok": 1, "R1b:ok": 1}
    recs = st.read_variants(tmp_path / "v1.jsonl")
    assert [(r["source_ref"], r["variant"], [f["function"] for f in r["functions"]]) for r in recs] == [
        ("p1/Bank.sol", "strip-R1a", ["pay"]), ("f07_r1b_inline_lock.sol", "strip-R1b", ["exit"])]
    bank = recs[0]
    assert bank["file"] == "Bank.sol" and bank["schema_version"] == "sbp-variant-v1"
    assert b"nonReentrant" not in (tmp_path / bank["variant_path"]).read_bytes()
    res = st.compile_variant(bank, base=tmp_path, cache_dir=cache)
    assert res.ok and res.key == bank["variant_compile_key"] and res.solc_runs == 0
    report = st.render_report(recs, run1)
    assert "| **Tổng** | 2 | 2 | 0 | 0 | 0 | 100.0% | 2 | 2 |" in report


def test_cli_file(capsys):
    assert st.main(["file", str(FIXTURE_DIR / "f07_r1b_inline_lock.sol"), "--version", "0.8.34"]) == 0
    out = capsys.readouterr().out
    assert "== strip-R1b: ok" in out and "Pool.exit: gỡ locked" in out and "locked = true" not in out
