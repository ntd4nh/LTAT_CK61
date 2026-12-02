"""Kiểm tra môi trường (việc P-05): biên dịch tệp mẫu bằng 2 phiên bản solc đã ghim.

Nếu chưa cài solc, chạy trước: python -m sbpvd.env_check --install
Đặt biến môi trường SBPVD_SKIP_SOLC=1 để bỏ qua (chỉ khi máy không có Internet).
"""

import os

import pytest

from sbpvd import env_check

SKIP_SOLC = os.environ.get("SBPVD_SKIP_SOLC") == "1"
ENTRIES = env_check.load_config()


def test_config_covers_old_and_new_solc():
    versions = [e["version"] for e in ENTRIES]
    assert any(v.startswith("0.4.") for v in versions), versions
    assert any(v.startswith("0.8.") for v in versions), versions


@pytest.mark.skipif(SKIP_SOLC, reason="SBPVD_SKIP_SOLC=1")
@pytest.mark.parametrize("entry", ENTRIES, ids=[e["version"] for e in ENTRIES])
def test_compile_fixture_with_pinned_solc(entry):
    missing = env_check.missing_solc_versions([entry["version"]])
    assert not missing, f"Chưa cài solc {missing}. Chạy: python -m sbpvd.env_check --install"
    ast = env_check.compile_fixture(entry)
    assert ast["nodeType"] == "SourceUnit"
    assert entry["contract"] in env_check.contract_names(ast)


def test_env_check_command_succeeds():
    if SKIP_SOLC:
        pytest.skip("SBPVD_SKIP_SOLC=1")
    assert env_check.main([]) == 0
