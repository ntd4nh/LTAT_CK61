"""Kiểm tra môi trường của dự án (việc P-05).

Chạy trong thư mục ``implement/``::

    python -m sbpvd.env_check --install     # cài solc còn thiếu rồi kiểm tra
    python -m sbpvd.env_check --inventory   # in thêm một dòng cấu hình máy

Hàm biên dịch ở đây chỉ dùng để kiểm tra môi trường. Bộ biên dịch hàng loạt
chính thức của dự án là ``sbpvd.solidity.compile`` (việc D-02, vai A).
"""

from __future__ import annotations

import argparse
import importlib
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "configs" / "solc.yaml"
FIXTURE_DIR = ROOT / "tests" / "fixtures" / "env"
MIN_PYTHON = (3, 10)
REQUIRED_PACKAGES = ["solcx", "yaml", "jsonschema"]


def load_config(path: Path = CONFIG_PATH) -> list[dict[str, str]]:
    """Đọc danh sách (phiên bản solc, tệp mẫu, tên hợp đồng) từ configs/solc.yaml."""
    import yaml

    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    entries = data.get("env_check") or []
    for e in entries:
        missing = {"version", "fixture", "contract"} - set(e)
        if missing:
            raise ValueError(f"{path}: mục {e} thiếu trường {sorted(missing)}")
    return entries


def missing_solc_versions(versions: list[str]) -> list[str]:
    """Trả về các phiên bản solc chưa được cài."""
    import solcx

    installed = {str(v) for v in solcx.get_installed_solc_versions()}
    return [v for v in versions if v not in installed]


def install_solc(version: str) -> None:
    import solcx

    solcx.install_solc(version)


def compile_fixture(entry: dict[str, str]) -> dict[str, Any]:
    """Biên dịch một tệp mẫu bằng đúng phiên bản solc, trả về AST compact (gốc SourceUnit)."""
    import solcx

    path = FIXTURE_DIR / entry["fixture"]
    source = path.read_text(encoding="utf-8")
    standard_input = {
        "language": "Solidity",
        "sources": {path.name: {"content": source}},
        "settings": {"outputSelection": {"*": {"": ["ast"]}}},
    }
    output = solcx.compile_standard(standard_input, solc_version=entry["version"])
    errors = [e for e in output.get("errors", []) if e.get("severity") == "error"]
    if errors:
        raise RuntimeError(f"solc {entry['version']} báo lỗi khi biên dịch {path.name}: {errors}")
    return output["sources"][path.name]["ast"]


def contract_names(ast: dict[str, Any]) -> set[str]:
    return {n.get("name") for n in ast.get("nodes", []) if n.get("nodeType") == "ContractDefinition"}


# --- Thông tin máy cho docs/compute-inventory.md -------------------------------------------


def _total_ram_gb() -> float | None:
    try:
        if sys.platform.startswith("win"):
            import ctypes

            class MemoryStatusEx(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MemoryStatusEx()
            status.dwLength = ctypes.sizeof(status)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
            return status.ullTotalPhys / 2**30
        if sys.platform == "darwin":
            out = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, check=True)
            return int(out.stdout.strip()) / 2**30
        with open("/proc/meminfo", encoding="utf-8") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) / 2**20
    except Exception:
        return None
    return None


def _cpu_name() -> str:
    if sys.platform.startswith("linux"):
        try:
            with open("/proc/cpuinfo", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("model name"):
                        return line.split(":", 1)[1].strip()
        except OSError:
            pass
    return platform.processor() or platform.machine()


def _gpus() -> str:
    try:
        torch = importlib.import_module("torch")
        if torch.cuda.is_available():
            names = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
            return "; ".join(names) + f" (torch {torch.__version__}, CUDA khả dụng)"
    except Exception:
        pass
    if shutil.which("nvidia-smi"):
        try:
            out = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                capture_output=True, text=True, timeout=20, check=True,
            )
            lines = [ln.strip() for ln in out.stdout.splitlines() if ln.strip()]
            if lines:
                return "; ".join(lines) + " (nvidia-smi)"
        except Exception:
            pass
    return "Không thấy GPU NVIDIA"


def inventory_row() -> str:
    ram = _total_ram_gb()
    ram_txt = f"{ram:.1f} GB" if ram else "không đọc được"
    os_txt = f"{platform.system()} {platform.release()}"
    return (
        f"| <vai> | {os_txt} | {platform.python_version()} | {_cpu_name()} ({os.cpu_count()} luồng) "
        f"| {ram_txt} | {_gpus()} | |"
    )


# --- Chạy kiểm tra -------------------------------------------------------------------------


def run_checks(install: bool) -> list[tuple[str, bool, str]]:
    results: list[tuple[str, bool, str]] = []

    ok_py = sys.version_info >= MIN_PYTHON
    results.append((
        f"Python >= {MIN_PYTHON[0]}.{MIN_PYTHON[1]}",
        ok_py,
        platform.python_version(),
    ))

    for name in REQUIRED_PACKAGES:
        try:
            importlib.import_module(name)
            results.append((f"Thư viện {name}", True, "import được"))
        except ImportError as exc:
            results.append((f"Thư viện {name}", False, f"{exc}. Chạy: pip install -r requirements-lock.txt"))
    if not all(ok for _, ok, _ in results):
        return results

    entries = load_config()
    for entry in entries:
        label = f"solc {entry['version']} biên dịch {entry['fixture']}"
        try:
            if missing_solc_versions([entry["version"]]):
                if not install:
                    results.append((label, False, "chưa cài solc. Chạy lại với --install"))
                    continue
                install_solc(entry["version"])
            ast = compile_fixture(entry)
            names = contract_names(ast)
            ok = ast.get("nodeType") == "SourceUnit" and entry["contract"] in names
            results.append((label, ok, f"AST gốc {ast.get('nodeType')}, hợp đồng {sorted(names)}"))
        except Exception as exc:  # báo lỗi rõ thay vì dừng giữa chừng
            results.append((label, False, str(exc)))
    return results


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        prog="python -m sbpvd.env_check",
        description="Kiểm tra môi trường của dự án (việc P-05).",
    )
    parser.add_argument("--install", action="store_true", help="Tự cài các phiên bản solc còn thiếu (cần Internet).")
    parser.add_argument("--inventory", action="store_true", help="In một dòng Markdown về cấu hình máy để dán vào docs/compute-inventory.md.")
    args = parser.parse_args(argv)

    results = run_checks(install=args.install)
    for name, ok, detail in results:
        print(f"[{'OK' if ok else 'LỖI'}] {name}: {detail}")
    all_ok = all(ok for _, ok, _ in results)
    print("Môi trường sẵn sàng." if all_ok else "Môi trường CHƯA sẵn sàng, xem các dòng [LỖI] ở trên.")

    if args.inventory:
        print("\nDòng cấu hình máy (dán vào docs/compute-inventory.md, sửa cột <vai>):")
        print(inventory_row())
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
