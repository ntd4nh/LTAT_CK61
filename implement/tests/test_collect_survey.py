"""Test cho D-01: tải và lập manifest (collect), khảo sát nhanh (survey).

Không cần mạng: tệp nén được dựng tại chỗ trong thư mục tạm, URL trỏ tới file://.
Phần survey được hiệu chỉnh trên 17 fixture của P-02 (đáp án ở expected_labels.json).
"""

from __future__ import annotations

import hashlib
import io
import json
import tarfile
from pathlib import Path

import pytest

from sbpvd.data import collect as c
from sbpvd.data import survey as s

IMPL = Path(__file__).resolve().parents[1]
SBP_FIX = IMPL / "tests" / "fixtures" / "sbp"
EXPECTED = json.loads((SBP_FIX / "expected_labels.json").read_text(encoding="utf-8"))

SOL_A = b"// SPDX-License-Identifier: MIT\n/* pragma solidity 0.1.0; */\npragma solidity ^0.6.10;\ncontract A {}\n"
SOL_B = b"pragma solidity >=0.4.24 <0.9.0;\nimport \"A.sol\";\ncontract B {}\n"


def make_tar(path: Path, members: dict[str, bytes], links: dict[str, str] | None = None) -> str:
    with tarfile.open(path, "w:gz") as tar:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mtime = 0
            tar.addfile(info, io.BytesIO(data))
        for name, target in (links or {}).items():
            info = tarfile.TarInfo(name)
            info.type = tarfile.SYMTYPE
            info.linkname = target
            tar.addfile(info)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(tmp: Path, name: str, layout: str, root: str, members: dict[str, bytes], **kw) -> c.Source:
    archive = tmp / f"{name}.tar.gz"
    digest = make_tar(archive, members, kw.pop("links", None))
    return c.Source(name=name, uid_prefix=name[:3], url=archive.as_uri(), archive=f"{name}.tar.gz",
                    sha256=kw.pop("sha256", digest), root=root, layout=layout,
                    keep=kw.pop("keep", [".sol", "download_done.txt"]), license=kw.pop("license", "none"))


@pytest.fixture
def two_sources(tmp_path):
    proj = source(tmp_path, "projset", "project_dirs", "top", {
        "top/0xAbC/A.sol": SOL_A,
        "top/0xAbC/B.sol": SOL_B,
        "top/0xAbC/download_done.txt": b'{"name": "B.sol", "ver": "0.6.10"}',
        "top/0xAbC/readme.md": b"bo qua",
        "top/0xdef/A.sol": SOL_A,
        "top/0xdef/sub/deep.sol": SOL_A,          # sai độ sâu
        "top/../evil.sol": SOL_A,                  # đường dẫn không an toàn
        "other/x.sol": SOL_A,                      # ngoài thư mục gốc
    }, links={"top/0xdef/link.sol": "/etc/passwd"})
    flat = source(tmp_path, "flatset", "flat_files", "repo/contracts",
                  {"repo/contracts/0xF1.sol": SOL_B, "repo/README.md": b"x"}, license="Apache-2.0")
    return [proj, flat]


# ---------------------------------------------------------------------------
# collect
# ---------------------------------------------------------------------------

def test_collect_builds_complete_manifest(tmp_path, two_sources):
    rows, stats = c.collect(two_sources, tmp_path / "data")
    assert c.check_manifest(rows) == []
    by_ref = {(r["source_dataset"], r["source_ref"]): r for r in rows}
    assert set(by_ref) == {("projset", "0xAbC/A.sol"), ("projset", "0xAbC/B.sol"),
                           ("projset", "0xdef/A.sol"), ("flatset", "0xF1.sol")}
    a = by_ref[("projset", "0xAbC/A.sol")]
    assert a["contract_uid"] == "pro-0xabc"
    assert a["sha256"] == hashlib.sha256(SOL_A).hexdigest()
    assert a["pragma"] == "^0.6.10", "pragma trong chú thích phải bị bỏ qua"
    assert a["spdx"] == "MIT"
    assert (a["solc_hint"], a["is_main"]) == ("0.6.10", "0")
    assert by_ref[("projset", "0xAbC/B.sol")]["is_main"] == "1"
    assert by_ref[("projset", "0xdef/A.sol")]["is_main"] == ""
    assert by_ref[("flatset", "0xF1.sol")]["contract_uid"] == "fla-0xf1"
    assert by_ref[("flatset", "0xF1.sol")]["license"] == "Apache-2.0"
    skipped = stats["projset"].skipped
    assert skipped["đường dẫn không an toàn"] == 1
    assert skipped["không phải tệp thường (link, thiết bị)"] == 1
    assert skipped["sai độ sâu thư mục so với layout"] == 1
    assert not (tmp_path / "evil.sol").exists() and not (tmp_path / "data" / "evil.sol").exists()


def test_rerun_gives_identical_manifest(tmp_path, two_sources):
    rows1, _ = c.collect(two_sources, tmp_path / "d1")
    rows2, _ = c.collect(list(reversed(two_sources)), tmp_path / "d2")
    h1 = c.write_manifest(rows1, tmp_path / "m1.csv")
    h2 = c.write_manifest(rows2, tmp_path / "m2.csv")
    assert h1 == h2
    assert b"\r\n" not in (tmp_path / "m1.csv").read_bytes()


def test_archive_hash_mismatch_stops(tmp_path, two_sources):
    two_sources[0].sha256 = "0" * 64
    with pytest.raises(RuntimeError, match="khác giá trị đã ghim"):
        c.collect(two_sources[:1], tmp_path / "data")


def test_download_retries_after_connection_drop(tmp_path, two_sources, monkeypatch):
    real = c.urllib.request.urlopen
    calls = {"n": 0}

    def flaky(req, timeout):
        calls["n"] += 1
        if calls["n"] == 1:
            raise ConnectionResetError("bị ngắt")
        return real(req, timeout=timeout)

    monkeypatch.setattr(c.urllib.request, "urlopen", flaky)
    path = c.download(two_sources[1], tmp_path / "arch")
    assert calls["n"] == 2 and c.sha256_file(path) == two_sources[1].sha256


def test_download_gives_up_with_clear_error(tmp_path, two_sources, monkeypatch):
    def broken(req, timeout):
        raise TimeoutError("đứng")

    monkeypatch.setattr(c.urllib.request, "urlopen", broken)
    with pytest.raises(RuntimeError, match="tải thất bại sau 5 lần"):
        c.download(two_sources[1], tmp_path / "arch")


def test_verify_detects_changed_file(tmp_path, two_sources):
    data = tmp_path / "data"
    rows, _ = c.collect(two_sources, data)
    c.write_manifest(rows, data / "manifest.csv")
    assert c.main(["--data-dir", str(data), "--verify"]) == 0
    (data / "raw" / "flatset" / "0xF1.sol").write_bytes(b"sua")
    assert c.verify_files(c.read_manifest(data / "manifest.csv"), tmp_path) == ["lệch sha256 data/raw/flatset/0xF1.sol"]


def test_check_manifest_rejects_missing_hash_or_source():
    rows = [{"contract_uid": "x", "source_dataset": "", "source_ref": "a.sol", "sha256": "", "license": "none"}]
    assert c.check_manifest(rows) == ["dòng 2: thiếu source_dataset", "dòng 2: thiếu sha256"]


def test_config_sources_are_pinned():
    sources = c.load_sources()
    assert {x.name for x in sources} >= {"sbp_dataset", "smartbugs_wild"}
    for x in sources:
        assert x.sha256 and len(x.sha256) == 64, f"{x.name}: phải ghim sha256 của tệp nén"
        assert x.license


# ---------------------------------------------------------------------------
# survey: hiệu chỉnh trên fixture P-02
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("fx", EXPECTED["fixtures"], ids=[f["file"] for f in EXPECTED["fixtures"]])
def test_survey_matches_p02_fixture(fx):
    scan = s.scan_project("x", [(SBP_FIX / fx["file"]).read_text(encoding="utf-8")])
    want_mods = {g["name"] for g in fx["guards"] if g["kind"] == "modifier" and g["accepted"]}
    assert set(scan.lock_modifiers) == want_mods
    guards = {(f.contract, f.name): f.guard for f in scan.functions}
    for fn in fx["functions"]:
        if fn["outcome"] in ("stripped", "neutral"):
            want = fn["sbp"][0]["type"] if fn.get("sbp") else ""
            assert guards[(fn["contract"], fn["function"])] == want, fn["function"]


def test_survey_counts_calls_two_levels():
    body = """
        require(x > 0);
        msg.sender.call{value: a}("");
        token.transfer(to, a);
        IERC20(t).transferFrom(a, b, c);
        total = total.add(a);
        SafeMath.mul(a, b);
        payable(to).transfer(a);
    """
    assert s.call_statements(body) == (2, 4)


def test_survey_estimate_dedups_functions():
    f = lambda uid, guard, h, calls=1: s.FunctionRecord(uid, "C", "f", guard, calls, calls, h)  # noqa: E731
    est = s.estimate([f("u1", "R1a", "h1"), f("u2", "R1a", "h1"), f("u2", "R1b", "h2"),
                      f("u1", "", "h3"), f("u2", "", "h3"), f("u3", "", "h4"), f("u3", "R1a", "h5", 0)])
    e = est["strict"]
    assert (e["stripped_functions"], e["distinct_contracts"], e["positive_statements"]) == (2, 2, 2)
    assert e["neutral_functions"] == 2 and e["neutral_ratio"] == 1.0
