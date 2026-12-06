"""Test D-10: kiểm kê tệp nén của tác giả, dựng lại vị trí nhãn, xếp dạng lệch.

Dùng tệp nén và thư mục giả (không cần dữ liệu thật). Bước dựng lại biên dịch một hợp đồng nhỏ bằng solc 0.8.34.
"""

from __future__ import annotations

import io
import json
import tarfile
import pytest

from sbpvd.data import author_dataset as A
from sbpvd.data.sbp_strip import apply_removals, removal_spans
from sbpvd.solidity.compile import compile_file

SOL = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IT { function transfer(address to, uint v) external returns (bool); }
contract Guard {
    uint private _status = 1;
    modifier nonReentrant() { require(_status == 1); _status = 2; _; _status = 1; }
}
contract Vault is Guard {
    IT t;
    mapping(address => uint) bal;
    function withdraw(uint v) external nonReentrant {
        bal[msg.sender] -= v;
        t.transfer(msg.sender, v);
        (bool ok, ) = msg.sender.call{value: v}("");
        require(ok);
    }
    function plain() external { t.transfer(msg.sender, 1); }
}
"""


# ---------------------------------------------------------------------------
# Kiểm kê
# ---------------------------------------------------------------------------

def _tar(path, files):
    with tarfile.open(path, "w:gz") as tar:
        for name, data in files.items():
            b = data.encode() if isinstance(data, str) else data
            ti = tarfile.TarInfo(name)
            ti.size = len(b)
            tar.addfile(ti, io.BytesIO(b))


def _fn(contract, name, labels):
    return {"sol_file_path": "A.sol", "contract_name": contract, "contract_id": 1, "function_name": name,
            "function_id": 2, "function_sbp_infos": [
                {"expr_id": 3, "lable_infos": {"label": l, "sbp_lib": l if l == "nonReentrant" else "X",
                                               "sbp_api": l if l == "nonReentrant" else "y"}} for l in labels]}


def test_inventory_counts_labels_versions_and_unlabeled_dirs(tmp_path):
    r = "sbp_dataset_src_6K"
    total = {"A-f-2": _fn("A", "f", ["nonReentrant", "low-level call"]), "A-g-5": _fn("A", "g", ["SafeMath"] * 3),
             "B-h-9": _fn("B", "h", ["onlyOwner"])}
    _tar(tmp_path / "a.tar.gz", {
        f"{r}/0x1/A.sol": "contract A {}", f"{r}/0x1/total_sbp.json": json.dumps(total),
        f"{r}/0x1/download_done.txt": json.dumps({"name": "A.sol", "ver": "0.8.12", "compile": "ok"}),
        f"{r}/0x2/main": "contract M {}",
        f"{r}/0x2/compile.json": json.dumps({"name": "M.sol", "ver": "0.6.12", "compile": "NA"}),
        f"{r}/0x3/README": "x",
    })
    inv = A.inventory(tmp_path / "a.tar.gz")
    assert inv["dirs"] == 3 and inv["dirs_with_solidity"] == 2 and inv["dirs_with_labels"] == 1
    assert inv["dirs_compile_json_only"] == 1 and inv["dirs_without_meta"] == 1
    assert inv["functions"] == 3 and inv["contracts"] == 2
    assert inv["labels"] == {"nonReentrant": 1, "low-level call": 1, "SafeMath": 3, "onlyOwner": 1}
    assert inv["label_functions"]["SafeMath"] == 1 and inv["sbp_per_function"] == {"1": 1, "2": 1, "3": 1}
    assert inv["lock_lib_api"] == {"nonReentrant.nonReentrant": 1} and inv["lock_dirs"] == 1
    assert inv["solc_minor_labeled"] == {"0.8": 1} and inv["solc_minor_unlabeled"] == {"0.6": 1}
    assert inv["files_by_ext"]["(không đuôi)"] == 2
    with pytest.raises(ValueError, match="sha256"):
        A.inventory(tmp_path / "a.tar.gz", expected_sha256="0" * 64)


# ---------------------------------------------------------------------------
# Dựng lại vị trí nhãn
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def author_dir(tmp_path_factory):
    """Thư mục giả của tác giả: V.sol + total_sbp.json với id lấy từ AST thật (solc 0.8.34)."""
    base = tmp_path_factory.mktemp("raw")
    d = base / "data" / "raw" / "sbp_dataset" / "0xabc"
    d.mkdir(parents=True)
    (d / "V.sol").write_bytes(SOL.encode())
    res = compile_file(d / "V.sol", "0.8.34")
    assert res.ok, res.error
    text = SOL.encode()
    idx = A._index_nodes(res.output)

    def find(node_type, snippet):
        for i, (t, _, src) in idx.items():
            a, n = A._start_len(src)
            if t == node_type and text[a:a + n].decode().startswith(snippet):
                return i, src
        raise AssertionError(snippet)

    vault = find("ContractDefinition", "contract Vault")[0]
    withdraw, wsrc = find("FunctionDefinition", "function withdraw")
    plain = find("FunctionDefinition", "function plain")[0]
    mod, msrc = find("ModifierInvocation", "nonReentrant")
    tcall, tsrc = find("FunctionCall", "t.transfer(msg.sender, v)")
    ccall, csrc = find("FunctionCall", 'msg.sender.call{value: v}("")')
    req = find("FunctionCall", "require(_status")[0]           # biểu thức trong thân modifier
    total = {
        "Vault-withdraw": {"sol_file_path": "V.sol", "contract_name": "Vault", "contract_id": vault,
                           "function_name": "withdraw", "function_id": withdraw, "function_sbp_infos": [
                               {"expr_id": mod, "lable_infos": {"label": "nonReentrant", "sbp_lib": "nonReentrant",
                                                                "sbp_api": "nonReentrant"}},
                               {"expr_id": tcall, "lable_infos": {"label": "transaction order dependency",
                                                                  "sbp_lib": "IT", "sbp_api": "transfer"}},
                               {"expr_id": req, "lable_infos": {"label": "low-level call", "sbp_lib": "X",
                                                                "sbp_api": "y"}}]},
        "Vault-plain": {"sol_file_path": "V.sol", "contract_name": "Vault", "contract_id": vault,
                        "function_name": "plain", "function_id": plain, "function_sbp_infos": [
                            {"expr_id": tcall, "lable_infos": {"label": "low-level call", "sbp_lib": "IT",
                                                               "sbp_api": "transfer"}}]},
        "Vault-bad": {"sol_file_path": "V.sol", "contract_name": "Vault", "contract_id": vault,
                      "function_name": "bad", "function_id": tcall, "function_sbp_infos": [
                          {"expr_id": mod, "lable_infos": {"label": "nonReentrant", "sbp_lib": "nonReentrant",
                                                           "sbp_api": "nonReentrant"}}]},
    }
    (d / "total_sbp.json").write_text(json.dumps(total))
    (d / "download_done.txt").write_text(json.dumps({"name": "V.sol", "ver": "0.8.34", "compile": "ok"}))
    return {"base": base, "raw": base / "data" / "raw" / "sbp_dataset", "wsrc": wsrc, "msrc": msrc,
            "tsrc": tsrc, "csrc": csrc}


def test_resolve_dir_finds_function_and_statements(author_dir):
    r = A.resolve_dir("0xabc", author_dir["raw"])
    assert r["status"] == "ok" and r["sources"] == ["V.sol"]
    fs = {f["key"]: f for f in r["functions"]}
    w = fs["Vault-withdraw"]
    assert w["resolved"] and w["file"] == "V.sol" and w["start"] == A._start_len(author_dir["wsrc"])[0]
    assert [e["node_type"] for e in w["exprs"]] == ["ModifierInvocation", "FunctionCall", "FunctionCall"]
    calls = {c["label"]: c["stmt_src"] for c in w["statements"]["calls"]}
    # Lời gọi transfer là cả câu lệnh biểu thức; require trong thân modifier không thuộc câu lệnh nào của hàm.
    t_start, t_len = A._start_len(author_dir["tsrc"])
    s_start, s_len = A._start_len(calls["transaction order dependency"])
    assert s_start == t_start and s_len in (t_len, t_len + 1)    # câu lệnh biểu thức (có thể kèm dấu ';')
    assert calls["low-level call"] is None
    assert "statements" not in fs["Vault-plain"]          # chỉ dựng câu lệnh cho hàm nonReentrant
    assert fs["Vault-bad"]["resolved"] is False


def test_resolve_dir_reports_compile_error(tmp_path):
    d = tmp_path / "0xbad"
    d.mkdir()
    (d / "X.sol").write_text("pragma solidity ^0.8.0; contract X { function f( }")
    (d / "total_sbp.json").write_text(json.dumps({"X-f-1": _fn("X", "f", ["nonReentrant"])}))
    (d / "download_done.txt").write_text(json.dumps({"name": "X.sol", "ver": "0.8.34", "compile": "ok"}))
    r = A.resolve_dir("0xbad", tmp_path)
    assert r["status"].startswith("compile_error:") and r["functions"][0]["resolved"] is False


# ---------------------------------------------------------------------------
# Đối chiếu
# ---------------------------------------------------------------------------

def _ours(author_dir, *, positives, hit_types=("R1a",), accepted=True, excluded=None, stripped=True):
    """Kết quả giả của nhóm cho hàm withdraw, với biến thể gỡ nonReentrant thật trên đĩa."""
    base = author_dir["base"]
    local = "data/raw/sbp_dataset/0xabc/V.sol"
    data = (base / local).read_bytes()
    spans = removal_spans(data, [author_dir["msrc"]], "R1a")
    vpath = "data/variants/files/v1/V.sol"
    (base / vpath).parent.mkdir(parents=True, exist_ok=True)
    (base / vpath).write_bytes(apply_removals(data, spans))
    wstart = A._start_len(author_dir["wsrc"])[0]
    key = ("0xabc", "V.sol", wstart)
    hit = {"local_path": local, "function_src": author_dir["wsrc"], "contract": "Vault", "function": "withdraw",
           "sbp": [{"type": t, "name": "nonReentrant", "accepted": accepted, "reject_reason": None if accepted
                    else "not_a_lock"} for t in hit_types]}
    sample = {"file_path": vpath, "variant": "stripped", "source_ref": "0xabc/V.sol",
              "function_src": f"{wstart}:1:0",
              "statement_labels": [{"stmt_src": s, "label": 1} for s in positives]}
    variant = {"variant_path": vpath, "local_path": local, "removed_src": [author_dir["msrc"]], "sbp_type": "R1a",
               "status": "ok"}
    return {"hits": {key: hit}, "stripped": {key: sample} if stripped and not excluded else {},
            "excluded": {key: {"excluded_reason": excluded}} if excluded else {}, "seen": {key},
            "variants": {vpath: variant}, "variant_status": {key: "ok"}, "file_status": {("0xabc", "V.sol"): "ok"}}


def _transfer_stmt(author_dir):
    w = next(f for f in A.resolve_dir("0xabc", author_dir["raw"])["functions"] if f["key"] == "Vault-withdraw")
    return next(c["stmt_src"] for c in w["statements"]["calls"] if c["stmt_src"])


def _variant_src(author_dir, src, extra=0):
    """Vị trí ``src`` (tệp gốc) trong tệp biến thể, cộng ``extra`` byte độ dài."""
    from sbpvd.data.sbp_strip import map_src

    data = (author_dir["raw"] / "0xabc" / "V.sol").read_bytes()
    spans = removal_spans(data, [author_dir["msrc"]], "R1a")
    a, n = A._start_len(map_src(src, spans))
    return f"{a}:{n + extra}:0"


def test_compare_match_positions_and_mapping(author_dir):
    resolved = [A.resolve_dir("0xabc", author_dir["raw"])]
    # Nhóm gán nhãn 1 cho câu lệnh transfer (trùng tác giả) và câu lệnh .call (tác giả không gán nhãn ở đó).
    pos = [_variant_src(author_dir, _transfer_stmt(author_dir)), _variant_src(author_dir, author_dir["csrc"])]
    cmp = A.compare(resolved, _ours(author_dir, positives=pos), base=author_dir["base"])
    assert cmp["function_categories"] == {"F0": 1, "F5": 1}       # Vault-bad: id không trỏ tới hàm
    assert cmp["lock_expr_node_types"] == {"ModifierInvocation": 1}
    sc = cmp["statement_categories"]
    assert sc["P1"] == 1 and sc["S0"] == 1 and sc["S2"] == 1 and sc["S3"] == 1 and "S1" not in sc
    assert cmp["mapping_checks"] == {"khớp": 1}
    assert cmp["our_positives_per_function"] == {"2": 1}
    assert cmp["our_categories"] == {}


def test_compare_s1_when_group_labels_other_statement(author_dir):
    resolved = [A.resolve_dir("0xabc", author_dir["raw"])]
    cmp = A.compare(resolved, _ours(author_dir, positives=[_variant_src(author_dir, author_dir["csrc"])]),
                    base=author_dir["base"])
    assert cmp["statement_categories"]["S1"] == 1 and cmp["statement_by_label"]["transaction order dependency"] == {
        "S1": 1}


@pytest.mark.parametrize("kw, cat", [
    ({"excluded": "no_external_call"}, "F1"),
    ({"accepted": False}, "F2"),
    ({"stripped": False}, "F4"),
])
def test_compare_function_categories(author_dir, kw, cat):
    resolved = [A.resolve_dir("0xabc", author_dir["raw"])]
    cmp = A.compare(resolved, _ours(author_dir, positives=[], **kw), base=author_dir["base"])
    assert cmp["function_categories"][cat] == 1 and "F0" not in cmp["function_categories"]


def test_compare_f3_when_group_sees_no_sbp(author_dir):
    resolved = [A.resolve_dir("0xabc", author_dir["raw"])]
    ours = _ours(author_dir, positives=[])
    ours["hits"] = {}
    assert A.compare(resolved, ours, base=author_dir["base"])["function_categories"]["F3"] == 1


def test_compare_group_only_categories(author_dir):
    resolved = [A.resolve_dir("0xabc", author_dir["raw"])]
    ours = _ours(author_dir, positives=[])

    def hit(d, start, types, name):
        return (d, "V.sol", start), {"local_path": f"data/raw/sbp_dataset/{d}/V.sol", "contract": "C",
                                     "function": "f", "sbp": [{"type": t, "name": name, "accepted": True}
                                                              for t in types]}
    for k, v in (hit("0xother", 1, ["R1a"], "nonReentrant"), hit("0xabc", 2, ["R1b"], "_locked"),
                 hit("0xabc", 3, ["R1a"], "lock"), hit("0xabc", 4, ["R1a"], "nonReentrant")):
        ours["hits"][k] = v
    cmp = A.compare(resolved, ours, base=author_dir["base"])
    assert cmp["our_categories"] == {"G1": 1, "G2": 1, "G3": 1, "G4": 1}
    assert cmp["our_accepted_functions"] == 5
    assert cmp["our_details"]["G3"] == {"lock": 1}
    assert cmp["our_details"]["G4"] == {"hợp đồng thường trong đơn vị biên dịch của tác giả": 1}


def test_render_report_lists_every_mismatch_kind(author_dir):
    inv = {"archive": "a.tar.gz", "bytes": 10, "sha256": "x", "dirs": 1, "dirs_with_solidity": 1, "meta_files": {},
           "dirs_with_labels": 1, "dirs_compile_json_only": 0, "compile_json_status": {}, "files_by_ext": {"sol": 1},
           "functions": 1, "contracts": 1, "label_functions": {"nonReentrant": 1}, "lock_contracts": 1,
           "lock_dirs": 1, "lock_lib_api": {"nonReentrant.nonReentrant": 1}, "labels": {"nonReentrant": 1},
           "solc_minor_labeled": {"0.8": 1}, "solc_minor_unlabeled": {}}
    resolved = [A.resolve_dir("0xabc", author_dir["raw"])]
    pos = [_variant_src(author_dir, _transfer_stmt(author_dir))]
    cmp = A.compare(resolved, _ours(author_dir, positives=pos), base=author_dir["base"])
    text = A.render_report(inv, json.loads(json.dumps(cmp)))
    for code in A.MISMATCH:
        assert f"| {code} |" in text
    assert "## 9. Giới hạn" in text and "S0 / (S0 + S1)" in text
    assert "## 3." not in A.render_report(inv, None)
