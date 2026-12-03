"""Test D-05: luật nhãn L1, neutral, ca bị loại, xuất sample-v1 (P-02 mục 5–8, 13)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from sbpvd.data import label as lb
from sbpvd.data import sbp_detect as sd
from sbpvd.data import sbp_strip as st
from sbpvd.data.validate import validate_records, validate_sample
from sbpvd.solidity.ast_loader import SolidityAst
from sbpvd.solidity.compile import compile_file

from test_sbp_detect import CASES, FIXTURE_DIR, fake_corpus


@pytest.fixture(scope="module")
def work(tmp_path_factory):
    return tmp_path_factory.mktemp("label")


def label_fixture(fx: dict, version: str, work: Path):
    base = work / version / fx["file"].split(".")[0]
    base.mkdir(parents=True, exist_ok=True)
    data = (FIXTURE_DIR / fx["file"]).read_bytes()
    (base / fx["file"]).write_bytes(data)
    res = compile_file(base / fx["file"], version, cache_dir=work / "cache").raise_for_error()
    recs, _ = sd.analyze(SolidityAst(res.output, res.contents, res.version), [res.main],
                         extra={"unit_path": fx["file"], "solc_version": version})
    variants = [st.strip_group(g, base=base, cache_dir=work / "cache", out_dir=base / "data" / "variants")
                for g in st.plan_groups(recs)]
    row = {"contract_uid": "fx-" + fx["file"][:3], "source_dataset": "p02-fixture", "source_ref": fx["file"],
           "local_path": fx["file"], "sha256": hashlib.sha256(data).hexdigest()}
    compiler = lb.make_compiler(base, work / "cache", variants)
    samples, excluded = lb.label_unit(fx["file"], version, [row], variants, compiler, base)
    label_fixture.variants = {v["variant_path"]: (v, data) for v in variants}
    return samples, excluded, compiler


def line_of(data: bytes, offset: int) -> int:
    return data[:offset].count(b"\n") + 1


@pytest.mark.parametrize("fx,version", CASES)
def test_fixture_labels_match_expected(fx, version, work):
    samples, excluded, compiler = label_fixture(fx, version, work)
    by_fn = {(s["contract"], s["function"]): s for s in samples}
    ex_fn = {(e["contract"], e["function"]): e for e in excluded}
    assert len(by_fn) == len(samples) and not set(by_fn) & set(ex_fn)
    expected_keys = set()
    for fn in fx["functions"]:
        key = (fn["contract"], fn["function"])
        if fn["outcome"] == "not_sample":
            assert key not in by_fn and key not in ex_fn, key
            continue
        expected_keys.add(key)
        if fn["outcome"] == "excluded":
            assert ex_fn[key]["excluded_reason"] == fn["excluded_reason"], key
            continue
        s = by_fn[key]
        if fn["outcome"] == "neutral":
            assert (s["variant"], s["neutral_source"], s["statement_labels"]) == \
                ("original_unguarded", fn["neutral_source"], []), key
            assert s["sample_id"].endswith("__orig")
            continue
        assert s["variant"] == "stripped" and s["sample_id"].endswith("__" + fn["variant"]), key
        output, contents = compiler(s["file_path"], version)
        data = next(contents[n] for n in contents if output["sources"][n]["id"] == int(s["function_src"].split(":")[2]))
        var, orig = label_fixture.variants[s["file_path"]]
        spans = st.removal_spans(orig, var["removed_src"], var["sbp_type"])

        def to_orig(off: int) -> int:                           # vị trí trong biến thể → vị trí trong tệp gốc
            for a, b in spans:
                if a <= off:
                    off += b - a
            return off

        got = []
        for lab in s["statement_labels"]:
            a, n, _ = (int(x) for x in lab["stmt_src"].split(":"))
            got.append((line_of(orig, to_orig(a)), line_of(orig, to_orig(a + n - 1)), lab["call_kind"],
                        data[a:a + n].decode("utf-8")))
        want = fn["positives"]
        assert [(g[0], g[1], g[2]) for g in got] == [(p["start_line"], p["end_line"], p["call_kind"]) for p in want], key
        for g, p in zip(got, want):
            assert p["text"].rstrip(";") in g[3], (key, g[3], p["text"])
        labelled_lines = {ln for g in got for ln in range(g[0], g[1] + 1)}
        for z in fn.get("zero_checks", []):
            assert z["line"] not in labelled_lines or z.get("node_part") == "header", (key, z)
    assert set(by_fn) | set(ex_fn) == expected_keys
    for s in samples:
        assert validate_sample(s) == [], (s["sample_id"], validate_sample(s))


@pytest.mark.parametrize("fx,version", CASES)
def test_each_positive_maps_to_exactly_one_node(fx, version, work):
    samples, _, compiler = label_fixture(fx, version, work)
    check = lb.check_samples(samples, compiler)
    assert check["samples"] == len(samples)
    assert check.get("positive_bad_node", 0) == check.get("call_bad_node", 0) == 0
    assert check.get("neutral_with_positive", 0) == check.get("function_not_found", 0) == 0
    assert check.get("positive_one_node", 0) == sum(len(s["statement_labels"]) for s in samples)


def test_neutral_statement_calls_are_recorded(work):
    fx = next(f for f in json.loads((FIXTURE_DIR / "expected_labels.json").read_text(encoding="utf-8"))["fixtures"]
              if f["file"].startswith("f12"))
    samples, _, _ = label_fixture(fx, "0.8.34", work)
    release = next(s for s in samples if s["function"] == "release")
    assert release["statement_labels"] == [] and [c["call_kind"] for c in release["statement_calls"]] == ["external-call"]


# ---------------------------------------------------------------------------
# Ca bị loại không có trong fixture
# ---------------------------------------------------------------------------

def label_source(tmp_path: Path, body: str, version: str = "0.8.34"):
    path = tmp_path / "T.sol"
    path.write_bytes(f"// SPDX-License-Identifier: MIT\npragma solidity ^0.8.0;\n{body}\n".encode())
    fx = {"file": "T.sol"}
    res = compile_file(path, version).raise_for_error()
    recs, _ = sd.analyze(SolidityAst(res.output, res.contents, res.version), [res.main],
                         extra={"unit_path": "T.sol", "solc_version": version})
    variants = [st.strip_group(g, base=tmp_path, cache_dir=tmp_path / "c", out_dir=tmp_path / "v")
                for g in st.plan_groups(recs)]
    row = {"contract_uid": "t", "source_dataset": "test", "source_ref": "T.sol", "local_path": "T.sol", "sha256": "0" * 64}
    return lb.label_unit(fx["file"], version, [row], variants, lb.make_compiler(tmp_path, tmp_path / "c", variants),
                         tmp_path)


GUARD = """
    bool private locked;
    modifier nonReentrant() { require(!locked); locked = true; _; locked = false; }
"""


def test_assembly_external_call_is_excluded(tmp_path):
    samples, excluded = label_source(tmp_path, "contract C {" + GUARD + """
    function f(address t) public nonReentrant { assembly { let ok := call(gas(), t, 0, 0, 0, 0, 0) } }
    function g(address t) public { assembly { let ok := call(gas(), t, 0, 0, 0, 0, 0) } }
    function h() public view returns (uint r) { assembly { r := sload(0) } }
}""")
    assert {(e["function"], e["excluded_reason"]) for e in excluded} == {("f", "assembly_external_call"),
                                                                         ("g", "assembly_external_call")}
    assert [s["function"] for s in samples] == ["h"]


def test_two_lock_modifiers_are_multiple_sbp_kinds(tmp_path):
    _, excluded = label_source(tmp_path, "interface I { function p() external; }\ncontract C {" + GUARD + """
    bool private locked2;
    modifier lock2() { require(!locked2); locked2 = true; _; locked2 = false; }
    function f(I i) public nonReentrant lock2 { i.p(); }
}""")
    assert [(e["function"], e["excluded_reason"]) for e in excluded] == [("f", "multiple_sbp_kinds")]


def test_overloaded_functions_get_offset_suffix(tmp_path):
    samples, _ = label_source(tmp_path, "interface I { function p() external; }\ncontract C {" + GUARD + """
    function f(I i) public nonReentrant { i.p(); }
    function f(I i, uint x) public { i.p(); x; }
}""")
    ids = sorted(s["sample_id"] for s in samples)
    assert all("__f@" in i for i in ids) and len(set(ids)) == 2
    assert validate_records(enumerate(samples)) == []


def test_dedupe_sample_ids():
    a = {"sample_id": "u__C__f__orig", "function_src": "10:5:0", "contract_uid": "u", "source_dataset": "d",
         "source_ref": "a.sol", "contract": "C", "function": "f", "file_path": "a.sol", "sbp": []}
    b = {**a, "function_src": "20:5:1", "source_ref": "b.sol", "file_path": "b.sol"}
    c = {**a, "source_ref": "c.sol", "file_path": "c.sol"}
    kept, dropped = lb.dedupe_sample_ids([a, b, c])
    assert [k["sample_id"] for k in kept] == ["u__C__f@10__orig", "u__C__f@20__orig"]
    assert [d["excluded_reason"] for d in dropped] == ["duplicate_sample_id"]


# ---------------------------------------------------------------------------
# Chạy hàng loạt
# ---------------------------------------------------------------------------

def test_batch_on_fake_corpus(tmp_path):
    status = fake_corpus(tmp_path)
    cache = tmp_path / "cache"
    sd.run_batch(status_path=status, base=tmp_path, cache_dir=cache, workers=2, hits_path=tmp_path / "h.jsonl",
                 run_path=tmp_path / "r.json", log=lambda *_: None)
    st.run_batch(hits_path=tmp_path / "h.jsonl", variants_path=tmp_path / "v.jsonl", run_path=tmp_path / "vr.json",
                 out_dir=tmp_path / "data" / "variants", base=tmp_path, cache_dir=cache, workers=2, log=lambda *_: None)
    kw = dict(status_path=status, variants_path=tmp_path / "v.jsonl", base=tmp_path, cache_dir=cache, workers=2,
              log=lambda *_: None)
    run1 = lb.run_batch(out_dir=tmp_path / "s1", **kw)
    run2 = lb.run_batch(out_dir=tmp_path / "s2", **kw)
    for name in ("sbp_dataset.jsonl", "smartbugs_wild.jsonl", "excluded.jsonl"):
        assert (tmp_path / "s1" / name).read_bytes() == (tmp_path / "s2" / name).read_bytes(), name
    assert run1["errors"] == [] and run1["units"] == 2
    samples = [s for p in lb.sample_files(tmp_path / "s1") for s in lb.read_jsonl(p)]
    for p in lb.sample_files(tmp_path / "s1"):
        from sbpvd.data.validate import validate_jsonl
        assert validate_jsonl(p) == []
    got = sorted((s["source_ref"], s["contract"], s["function"], s["variant"], s["neutral_source"]) for s in samples)
    assert got == [
        ("f07_r1b_inline_lock.sol", "Pool", "exit", "stripped", None),
        ("f07_r1b_inline_lock.sol", "Pool", "join", "original_unguarded", "unguarded_in_sbp_contract"),
        ("p1/Bank.sol", "Bank", "pay", "stripped", None)]
    bank = next(s for s in samples if s["function"] == "pay")
    assert bank["file_path"].startswith("data/variants/files/") and bank["sample_id"] == "sbp-p1__Bank__pay__strip-R1a"
    compiler = lb.make_compiler(tmp_path, cache, st.read_variants(tmp_path / "v.jsonl"))
    check = lb.check_samples(samples, compiler)
    assert check["positive_one_node"] == 2 and check.get("positive_bad_node", 0) == 0
    report = lb.render_report(samples, lb.read_jsonl(tmp_path / "s1" / "excluded.jsonl"), run1, dict(check))
    assert "| **Tổng** | 3 | 2 | 1 | 1 | 1 | 2 |" in report


def test_compile_for_export_resolves_variant_paths(tmp_path, monkeypatch):
    """G-04 dùng compile_for_export: đường dẫn tệp biến thể phải biên dịch qua đơn vị gốc."""
    from sbpvd.solidity import compile as cp

    monkeypatch.setattr(cp, "ROOT", tmp_path)
    monkeypatch.setattr(cp, "CACHE_DIR", tmp_path / "cache")
    status = fake_corpus(tmp_path)
    sd.run_batch(status_path=status, base=tmp_path, cache_dir=tmp_path / "cache", workers=1,
                 hits_path=tmp_path / "h.jsonl", run_path=tmp_path / "r.json", log=lambda *_: None)
    st.run_batch(hits_path=tmp_path / "h.jsonl", variants_path=tmp_path / "v.jsonl", run_path=tmp_path / "vr.json",
                 out_dir=tmp_path / "data" / "variants", base=tmp_path, cache_dir=tmp_path / "cache", workers=1,
                 log=lambda *_: None)
    bank = next(v for v in st.read_variants(tmp_path / "v.jsonl") if v["file"] == "Bank.sol")
    monkeypatch.setattr(st, "VARIANTS_PATH", tmp_path / "v.jsonl")
    st._variant_index.cache_clear()
    monkeypatch.setattr(st, "variant_for_path",
                        lambda fp, path=tmp_path / "v.jsonl": st._variant_index(path).get(fp))
    output, contents = cp.compile_for_export(bank["variant_path"], bank["solc_version"])
    assert b"nonReentrant {" not in contents["Bank.sol"] and "@openzeppelin/contracts/security/ReentrancyGuard.sol" in contents


def test_d05_added_wrappers_make_guarded_functions_samples(tmp_path):
    """Hàm bọc bổ sung ở D-05 (configs/data.yaml): ERC721A._safeMint, UniERC20.uniTransfer, …"""
    samples, excluded = label_source(tmp_path, """
contract ERC721A { function _safeMint(address to, uint256 n) internal { to; n; } }
library UniERC20 { function uniTransfer(address t, address to, uint256 x) internal { t; to; x; } }
contract C is ERC721A {""" + GUARD + """
    using UniERC20 for address;
    function mint(uint256 n) public nonReentrant { _safeMint(msg.sender, n); }
    function pay(address t, uint256 x) public nonReentrant { t.uniTransfer(msg.sender, x); }
}""")
    assert [(e["contract"], e["function"], e["excluded_reason"]) for e in excluded] == [
        ("ERC721A", "_safeMint", "reachable_from_guarded")]
    got = {s["function"]: [l["call_kind"] for l in s["statement_labels"]] for s in samples}
    assert got == {"mint": ["wrapper"], "pay": ["wrapper"]}


def test_function_named_constructor_on_04_is_excluded(tmp_path):
    path = tmp_path / "T.sol"
    path.write_bytes(b"pragma solidity 0.4.26;\ncontract C { address o; function constructor() public { o = msg.sender; }"
                     b" function f() public { o = 0; } }\n")
    res = compile_file(path, "0.4.26").raise_for_error()
    row = {"contract_uid": "t", "source_dataset": "test", "source_ref": "T.sol", "local_path": "T.sol", "sha256": "0" * 64}
    samples, excluded = lb.label_unit("T.sol", "0.4.26", [row], [], lb.make_compiler(tmp_path, tmp_path / "c"), tmp_path)
    assert [s["function"] for s in samples] == ["f"]
    assert [(e["function"], e["excluded_reason"]) for e in excluded] == [("constructor", "function_named_constructor")]
