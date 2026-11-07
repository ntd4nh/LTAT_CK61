"""Kiểm tra khung repo (việc P-05): gói import được, .gitignore đúng, có registry."""

import importlib
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SUBPACKAGES = ["solidity", "data", "graph", "features", "models", "train", "eval", "demo", "scripts"]


@pytest.mark.parametrize("name", SUBPACKAGES)
def test_subpackage_importable(name):
    importlib.import_module(f"sbpvd.{name}")


def test_gitignore_excludes_data_and_runs_only_at_top_level():
    lines = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "/data/" in lines and "/runs/" in lines


def _git_ignored(rel_path: str) -> bool | None:
    try:
        result = subprocess.run(
            ["git", "check-ignore", "-q", rel_path], cwd=ROOT, capture_output=True, timeout=20
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode not in (0, 1):  # 128: không nằm trong kho Git
        return None
    return result.returncode == 0


def test_git_ignores_data_but_not_source_package():
    if _git_ignored("data/x.jsonl") is None:
        pytest.skip("Không chạy được git check-ignore")
    assert _git_ignored("data/x.jsonl") is True
    assert _git_ignored("runs/r1/checkpoint.pt") is True
    assert _git_ignored("src/sbpvd/data/label.py") is False


def test_registry_has_header():
    header = (ROOT / "results" / "registry.csv").read_text(encoding="utf-8").splitlines()[0].split(",")
    assert header[:2] == ["run_id", "commit"]
