"""Tải corpus hợp đồng và lập manifest (việc D-01).

Chạy trong ``implement/``::

    python -m sbpvd.data.collect                 # tải mọi nguồn trong configs/data.yaml, ghi data/manifest.csv
    python -m sbpvd.data.collect --only sbp_dataset
    python -m sbpvd.data.collect --verify        # băm lại từng tệp, so với data/manifest.csv

Quy tắc:
- Tệp nén được ghim bằng sha256 trong cấu hình; lệch là dừng (để chạy lại ra đúng manifest).
- Chỉ giải nén tệp thường có đuôi trong ``keep``; bỏ qua link, đường dẫn tuyệt đối, ``..``.
- Manifest sắp xếp cố định, xuống dòng LF, UTF-8: cùng tệp nén thì cùng manifest đến từng byte.
- ``data/`` không đưa lên Git. Dữ liệu ``sbp_dataset`` không có giấy phép: không phát hành lại.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import http.client
import io
import json
import re
import shutil
import sys
import tarfile
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[3]
CONFIG_PATH = ROOT / "configs" / "data.yaml"
DATA_DIR = ROOT / "data"

MANIFEST_COLUMNS = [
    "contract_uid", "source_dataset", "source_ref", "local_path", "sha256", "n_bytes",
    "license", "spdx", "pragma", "solc_hint", "is_main",
]
USER_AGENT = "sbpvd-collect/0.1"
_CHUNK = 1 << 20


@dataclass
class Source:
    name: str
    uid_prefix: str
    url: str
    archive: str
    sha256: str | None
    root: str
    layout: str
    keep: list[str]
    license: str
    homepage: str = ""

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Source":
        if d.get("layout") not in ("project_dirs", "flat_files"):
            raise ValueError(f"{d.get('name')}: layout phải là project_dirs hoặc flat_files")
        return cls(**{k: d.get(k) for k in cls.__dataclass_fields__ if k in d})


@dataclass
class Extracted:
    """Kết quả giải nén một nguồn."""

    files: list[str] = field(default_factory=list)       # đường dẫn tương đối trong thư mục nguồn
    skipped: dict[str, int] = field(default_factory=dict)  # lý do bỏ qua → số mục


def load_sources(path: Path = CONFIG_PATH) -> list[Source]:
    import yaml

    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [Source.from_dict(d) for d in data["sources"]]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(_CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Tải và giải nén
# ---------------------------------------------------------------------------

def _fetch(src: Source, target: Path, attempts: int = 5, stall_seconds: int = 120) -> None:
    """Tải về ``target``. Kết nối đứng quá ``stall_seconds`` hoặc bị ngắt thì tải lại từ đầu
    (codeload của GitHub không hỗ trợ tải tiếp)."""
    tmp = target.with_suffix(target.suffix + ".part")
    req = urllib.request.Request(src.url, headers={"User-Agent": USER_AGENT})
    last: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(req, timeout=stall_seconds) as resp, open(tmp, "wb") as out:
                if resp.headers.get("Content-Type", "").startswith("text/html"):
                    raise RuntimeError(f"{src.name}: máy chủ trả về trang HTML thay vì tệp nén ({src.url})")
                shutil.copyfileobj(resp, out, _CHUNK)
            tmp.replace(target)
            return
        except RuntimeError:
            raise
        except (OSError, http.client.HTTPException) as exc:   # URLError, timeout, bị ngắt, IncompleteRead
            last = exc
            print(f"[THỬ LẠI] {src.name}: lần {attempt}/{attempts} lỗi: {exc}")
    raise RuntimeError(f"{src.name}: tải thất bại sau {attempts} lần: {last}")


def download(src: Source, dest_dir: Path) -> Path:
    """Tải tệp nén (dùng lại nếu đã có), kiểm tra sha256 đã ghim."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = dest_dir / src.archive
    if not target.exists():
        _fetch(src, target)
    digest = sha256_file(target)
    if src.sha256 is None:
        print(f"[CẢNH BÁO] {src.name}: chưa ghim sha256. Ghi vào configs/data.yaml: sha256: {digest}")
    elif digest != src.sha256:
        raise RuntimeError(
            f"{src.name}: sha256 của {target.name} là {digest}, khác giá trị đã ghim {src.sha256}. "
            "Nguồn đã thay đổi: không tạo manifest mới cho tới khi nhóm quyết định."
        )
    return target


def _safe_relpath(member_name: str, root: str) -> str | None:
    """Đường dẫn tương đối dưới ``root``; None nếu nằm ngoài root hoặc không an toàn."""
    p = PurePosixPath(member_name)
    if p.is_absolute() or ".." in p.parts or re.match(r"^[A-Za-z]:", member_name):
        return None
    root_parts = PurePosixPath(root).parts
    if p.parts[: len(root_parts)] != root_parts or len(p.parts) == len(root_parts):
        return None
    return str(PurePosixPath(*p.parts[len(root_parts):]))


def extract(src: Source, archive: Path, dest: Path) -> Extracted:
    """Giải nén các tệp cần giữ vào ``dest`` (xóa nội dung cũ trước)."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    result = Extracted()

    def skip(reason: str) -> None:
        result.skipped[reason] = result.skipped.get(reason, 0) + 1

    with tarfile.open(archive, "r:*") as tar:
        for m in tar:
            if m.isdir():
                continue
            if not m.isreg():
                skip("không phải tệp thường (link, thiết bị)")
                continue
            rel = _safe_relpath(m.name, src.root)
            if rel is None:
                if ".." in PurePosixPath(m.name).parts or PurePosixPath(m.name).is_absolute():
                    skip("đường dẫn không an toàn")
                else:
                    skip("nằm ngoài thư mục gốc của nguồn")
                continue
            if not any(rel.endswith(k) for k in src.keep):
                skip("đuôi tệp không cần")
                continue
            depth = len(PurePosixPath(rel).parts)
            if (src.layout == "project_dirs" and depth != 2) or (src.layout == "flat_files" and depth != 1):
                skip("sai độ sâu thư mục so với layout")
                continue
            out = dest / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(m) as f_in, open(out, "wb") as f_out:  # type: ignore[union-attr]
                shutil.copyfileobj(f_in, f_out, _CHUNK)
            result.files.append(rel)
    result.files.sort()
    return result


# ---------------------------------------------------------------------------
# Manifest
# ---------------------------------------------------------------------------

_COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)
_PRAGMA = re.compile(r"pragma\s+solidity\s+([^;]+);")
_SPDX = re.compile(r"SPDX-License-Identifier:\s*([^\s*]+)")


def read_text(path: Path) -> str:
    return path.read_bytes().decode("utf-8", errors="replace")


def parse_pragma(text: str) -> str:
    m = _PRAGMA.search(_COMMENT.sub(" ", text))
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""


def parse_spdx(text: str) -> str:
    m = _SPDX.search(text)
    return m.group(1).strip() if m else ""


def contract_uid(src: Source, rel: str) -> str:
    key = PurePosixPath(rel).parts[0] if src.layout == "project_dirs" else PurePosixPath(rel).stem
    return f"{src.uid_prefix}-{re.sub(r'[^A-Za-z0-9_.-]', '_', key).lower()}"


def _project_hints(src_dir: Path, project: str) -> tuple[str, str]:
    """(tệp chính, phiên bản solc) từ download_done.txt của sbp_dataset; rỗng nếu không có."""
    p = src_dir / project / "download_done.txt"
    if not p.exists():
        return "", ""
    try:
        d = json.loads(read_text(p))
        return str(d.get("name", "")), str(d.get("ver", ""))
    except (json.JSONDecodeError, AttributeError):
        return "", ""


def manifest_rows(src: Source, src_dir: Path, files: Iterable[str]) -> list[dict[str, str]]:
    rows = []
    hints: dict[str, tuple[str, str]] = {}
    for rel in files:
        if not rel.endswith(".sol"):
            continue
        path = src_dir / rel
        text = read_text(path)
        main, ver = "", ""
        if src.layout == "project_dirs":
            project = PurePosixPath(rel).parts[0]
            if project not in hints:
                hints[project] = _project_hints(src_dir, project)
            main, ver = hints[project]
        rows.append({
            "contract_uid": contract_uid(src, rel),
            "source_dataset": src.name,
            "source_ref": rel,
            "local_path": str(PurePosixPath("data", "raw", src.name, rel)),
            "sha256": sha256_file(path),
            "n_bytes": str(path.stat().st_size),
            "license": src.license,
            "spdx": parse_spdx(text),
            "pragma": parse_pragma(text),
            "solc_hint": ver,
            "is_main": ("1" if main and PurePosixPath(rel).name == main else ("0" if main else "")),
        })
    return rows


def write_manifest(rows: list[dict[str, str]], path: Path) -> str:
    """Ghi manifest đã sắp xếp; trả về sha256 của tệp."""
    rows = sorted(rows, key=lambda r: (r["source_dataset"], r["contract_uid"], r["source_ref"]))
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=MANIFEST_COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    data = buf.getvalue().encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def read_manifest(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def check_manifest(rows: list[dict[str, str]]) -> list[str]:
    """Lỗi của manifest: thiếu sha256 hoặc nguồn, trùng khóa."""
    errors, seen = [], set()
    for i, r in enumerate(rows, start=2):  # dòng 1 là tiêu đề
        for col in ("contract_uid", "source_dataset", "source_ref", "sha256", "license"):
            if not r.get(col):
                errors.append(f"dòng {i}: thiếu {col}")
        if r.get("sha256") and not re.fullmatch(r"[0-9a-f]{64}", r["sha256"]):
            errors.append(f"dòng {i}: sha256 sai dạng")
        key = (r.get("source_dataset"), r.get("source_ref"))
        if key in seen:
            errors.append(f"dòng {i}: trùng {key}")
        seen.add(key)
    return errors


def verify_files(rows: list[dict[str, str]], base: Path = ROOT) -> list[str]:
    """Băm lại từng tệp trong manifest; trả về danh sách tệp thiếu hoặc lệch."""
    bad = []
    for r in rows:
        p = base / r["local_path"]
        if not p.exists():
            bad.append(f"thiếu {r['local_path']}")
        elif sha256_file(p) != r["sha256"]:
            bad.append(f"lệch sha256 {r['local_path']}")
    return bad


# ---------------------------------------------------------------------------
# Lệnh
# ---------------------------------------------------------------------------

def collect(sources: list[Source], data_dir: Path = DATA_DIR) -> tuple[list[dict[str, str]], dict[str, Extracted]]:
    rows: list[dict[str, str]] = []
    stats: dict[str, Extracted] = {}
    for src in sources:
        archive = download(src, data_dir / "archives")
        src_dir = data_dir / "raw" / src.name
        ex = extract(src, archive, src_dir)
        stats[src.name] = ex
        rows += manifest_rows(src, src_dir, ex.files)
        print(f"[OK] {src.name}: {len(ex.files)} tệp giữ lại; bỏ qua {ex.skipped or 'không'}")
    return rows, stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Tải corpus và lập data/manifest.csv (D-01).")
    ap.add_argument("--config", type=Path, default=CONFIG_PATH)
    ap.add_argument("--data-dir", type=Path, default=DATA_DIR)
    ap.add_argument("--only", nargs="*", help="Chỉ xử lý các nguồn này")
    ap.add_argument("--verify", action="store_true", help="Chỉ băm lại tệp theo manifest hiện có")
    args = ap.parse_args(argv)

    manifest_path = args.data_dir / "manifest.csv"
    if args.verify:
        rows = read_manifest(manifest_path)
        problems = check_manifest(rows) + verify_files(rows, args.data_dir.parent)
        for p in problems[:50]:
            print(f"    {p}")
        print(f"[{'OK' if not problems else 'LỖI'}] {len(rows)} dòng, {len(problems)} vấn đề")
        return 0 if not problems else 1

    sources = load_sources(args.config)
    if args.only:
        sources = [s for s in sources if s.name in args.only]
    rows, _ = collect(sources, args.data_dir)
    errors = check_manifest(rows)
    if errors:
        for e in errors[:50]:
            print(f"    {e}")
        print(f"[LỖI] manifest có {len(errors)} lỗi, không ghi")
        return 1
    if args.only:
        print(f"[OK] {len(rows)} tệp .sol từ {args.only}; không ghi manifest khi dùng --only (manifest phải đủ mọi nguồn)")
        return 0
    digest = write_manifest(rows, manifest_path)
    print(f"[OK] {manifest_path}: {len(rows)} tệp .sol, sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
