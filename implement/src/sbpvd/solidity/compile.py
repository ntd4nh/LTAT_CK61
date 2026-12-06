"""Bộ biên dịch Solidity dùng chung và biên dịch hàng loạt corpus (việc D-02).

API dùng chung
--------------
``compile_file(path, ...) -> CompileResult``: biên dịch một tệp ``.sol`` cùng mọi tệp nó ``import`` (tìm trong
thư mục gốc ``root``, mặc định là thư mục của tệp), qua standard JSON, chỉ lấy AST compact. Kết quả có:

- ``output``: đầu ra standard JSON của solc (``sources[tên].id`` và ``.ast``), đưa thẳng vào ``SolidityAst`` (G-01);
- ``contents``: ``{tên nguồn: byte}`` của **mọi** tệp đã đưa cho solc, cùng khóa với ``output["sources"]``;
- ``version``: phiên bản solc đã dùng; ``main``: tên nguồn của tệp chính;
- khi lỗi: ``status == "error"``, ``error_kind`` (một trong ``ERROR_KINDS``) và ``error`` (thông báo đầu tiên).

``result.raise_for_error()`` ném ``CompileError`` (có ``.kind``). Hai hàm bọc sẵn đúng chữ ký đang chờ ở G-04 và I-03:
``compile_for_export(file_path, version)`` và ``compile_for_demo(path)``.

Chọn phiên bản (khi không truyền ``version``)
--------------------------------------------
Phiên bản phải thỏa ``pragma solidity`` của **mọi** tệp trong đơn vị biên dịch và nằm trong danh sách
``compile.versions`` của ``configs/solc.yaml``. Thứ tự thử (tối đa ``max_attempts`` bản):

1. ``hint`` (phiên bản tác giả ``sbp_dataset`` ghi trong ``download_done.txt``) nếu thỏa;
2. bản mới nhất của phiên bản nhỏ (0.4, 0.5, …) **thấp nhất** thỏa pragma (mã cũ thường viết cho bản thấp);
3. bản mới nhất của phiên bản nhỏ **cao nhất** thỏa pragma (mã mới với pragma rộng kiểu ``>=0.4.24 <0.9.0``);
4. bản mới nhất của các phiên bản nhỏ còn lại, từ thấp đến cao;
5. bản cũ nhất thỏa pragma.

Chỉ thử bản tiếp theo khi lỗi có thể do phiên bản (cú pháp, kiểu, lỗi nội bộ của solc). Kết quả lỗi ghi lỗi của
bản thử **đầu tiên** cùng danh sách ``tried``.

Cache
-----
Khóa cache = sha256 của (phiên bản solc, cài đặt, {tên nguồn: sha256 nội dung}). Mỗi lần biên dịch (thành công hoặc
lỗi do mã nguồn) được lưu ở ``<cache_dir>/objects/<2 ký tự đầu>/<khóa>.json.gz``. Gặp lại cùng khóa thì đọc cache,
không gọi solc. Không lưu lỗi phụ thuộc máy (``timeout``, ``solc_not_installed``).

Biên dịch hàng loạt
-------------------
Chạy trong ``implement/``::

    python -m sbpvd.solidity.compile batch --install          # cả corpus theo data/manifest.csv
    python -m sbpvd.solidity.compile batch --only sbp_dataset --limit 200
    python -m sbpvd.solidity.compile file tests/fixtures/env/hello_v04.sol

Kết quả: ``data/compiled/objects/`` (cache), ``data/compiled/units.csv`` (mỗi đơn vị biên dịch một dòng),
``data/compiled/status.csv`` (mỗi tệp trong manifest một dòng: ``ok`` hoặc ``error`` kèm lý do),
``docs/reports/compile-stats.md`` (thống kê). ``data/`` không đưa lên Git.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import os
import posixpath
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Iterable, Mapping

ROOT = Path(__file__).resolve().parents[3]
CONFIG_PATH = ROOT / "configs" / "solc.yaml"
DATA_DIR = ROOT / "data"
CACHE_DIR = DATA_DIR / "compiled"
REPORT_PATH = ROOT / "docs" / "reports" / "compile-stats.md"

CACHE_FORMAT = 1
# Độ lồng tối đa của JSON đầu ra solc mà pipeline nhận. Cố định để kết quả không phụ thuộc phiên bản
# Python: Python 3.11 tự hỏng khi đọc JSON sâu ~1.000 tầng, còn 3.12+ đọc được sâu hơn nhiều nhưng các
# bước sau (G-01, G-02) vẫn duyệt AST bằng đệ quy. Biểu thức cộng n số hạng cho độ sâu n + 12.
MAX_OUTPUT_DEPTH = 1000
SETTINGS: dict[str, Any] = {"outputSelection": {"*": {"": ["ast"]}}}

ERROR_KINDS = {
    "unsupported_version": "pragma không khớp phiên bản solc nào được hỗ trợ (hoặc không đọc được pragma)",
    "missing_import": "tệp được import không có trong thư mục của hợp đồng",
    "syntax_error": "solc báo lỗi cú pháp (ParserError, SyntaxError, ScannerError, DocstringParsingError)",
    "type_error": "solc báo lỗi khai báo hoặc kiểu (DeclarationError, TypeError)",
    "version_mismatch": "solc từ chối vì pragma không khớp phiên bản đã chọn",
    "compiler_error": "lỗi khác của solc (lỗi nội bộ, không ra JSON, …)",
    "output_too_deep": "JSON đầu ra của solc lồng sâu hơn MAX_OUTPUT_DEPTH (ví dụ biểu thức cộng ~1.500 số hạng)",
    "encoding_error": "tệp không phải UTF-8 hợp lệ",
    "etherscan_json": "tệp .sol thực ra là JSON nhiều tệp (định dạng Etherscan), không phải mã Solidity",
    "not_solidity": "tệp không phải Solidity (có dòng bắt đầu bằng #, thường là Vyper)",
    "read_error": "không đọc được tệp",
    "timeout": "solc chạy quá thời gian cho phép",
    "solc_not_installed": "chưa cài phiên bản solc cần dùng",
}
# Lỗi có thể do chọn sai phiên bản: thử bản tiếp theo.
RETRYABLE = {"syntax_error", "type_error", "version_mismatch", "compiler_error"}
# Lỗi phụ thuộc máy: không lưu cache.
NOT_CACHED = {"timeout", "solc_not_installed"}

Version = tuple[int, int, int]


# ---------------------------------------------------------------------------
# Cấu hình
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CompileConfig:
    versions: tuple[str, ...]
    max_attempts: int = 4
    timeout_seconds: float = 120.0


@lru_cache(maxsize=None)
def load_config(path: Path = CONFIG_PATH) -> CompileConfig:
    import yaml

    data = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("compile") or {}
    versions = tuple(sorted({str(v) for v in data.get("versions") or []}, key=parse_version))
    if not versions:
        raise ValueError(f"{path}: thiếu danh sách compile.versions")
    return CompileConfig(versions, int(data.get("max_attempts", 4)), float(data.get("timeout_seconds", 120)))


def parse_version(v: str) -> Version:
    parts = [int(x) for x in v.strip().split(".")]
    if len(parts) != 3:
        raise ValueError(f"phiên bản không hợp lệ: {v!r}")
    return parts[0], parts[1], parts[2]


# ---------------------------------------------------------------------------
# Pragma
# ---------------------------------------------------------------------------

_COMMENT_OR_STRING = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|//[^\n]*|/\*.*?\*/', re.S)
_PRAGMA = re.compile(r"\bpragma\s+solidity\s+([^;]+);")
_IMPORT = re.compile(r"""\bimport\b[^;"']*?["']([^"']+)["'][^;]*;""")
_COND = re.compile(r"^(\^|~|>=|<=|>|<|=)?\s*v?(\d+|[xX*])(?:\.(\d+|[xX*]))?(?:\.(\d+|[xX*]))?$")


class PragmaError(ValueError):
    pass


def strip_comments(text: str) -> str:
    """Bỏ chú thích và nội dung chuỗi (để pragma/import trong chú thích không bị tính)."""
    return _COMMENT_OR_STRING.sub(lambda m: m.group(0) if m.group(0)[0] in "\"'" else " ", text)


def normalize_pragma(expr: str) -> str:
    """Bỏ dấu nháy và khoảng trắng chen giữa số như solc (``"0.4.20"`` → ``0.4.20``, ``^ 0.4 .2`` → ``^0.4.2``)."""
    expr = re.sub(r"[\"']", "", expr)
    expr = re.sub(r"\s*\.\s*", ".", expr)
    return re.sub(r"\s+", " ", expr).strip()


def find_pragmas(text: str, *, stripped: bool = False) -> list[str]:
    """Mọi biểu thức ``pragma solidity …;`` trong tệp (bỏ qua chú thích)."""
    return [normalize_pragma(m.group(1)) for m in _PRAGMA.finditer(text if stripped else strip_comments(text))]


def find_imports(text: str, *, stripped: bool = False) -> list[str]:
    return [m.group(1) for m in _IMPORT.finditer(text if stripped else strip_comments(text))]


def _partial(m: re.Match) -> list[int | None]:
    out: list[int | None] = []
    for g in m.groups()[1:]:
        if g is None or g in "xX*":
            break
        out.append(int(g))
    return out


Pred = Callable[[Version], bool]


def _cond_preds(token: str) -> list[Pred]:
    m = _COND.match(token)
    if not m:
        raise PragmaError(f"không đọc được điều kiện {token!r}")
    op = m.group(1) or "="
    p = _partial(m)
    if not p:                                    # "*" hoặc "x": mọi phiên bản
        return []
    n = len(p)
    lo = tuple(p + [0] * (3 - n))

    def upper_of_prefix(k: int) -> Version:     # phiên bản nhỏ nhất lớn hơn mọi bản có cùng k thành phần đầu
        q = list(p[:k]) + [0] * (3 - k)
        q[k - 1] += 1
        return tuple(q)  # type: ignore[return-value]

    if op == "=":
        return [lambda v: v >= lo] + ([lambda v: v < upper_of_prefix(n)] if n < 3 else [lambda v: v == lo])
    if op == "^":
        # ^0.4.18 → [0.4.18, 0.5.0); ^1.2 → [1.2.0, 2.0.0); ^0.0.3 → [0.0.3, 0.0.4)
        k = next((i for i, x in enumerate(p) if x != 0), n - 1)   # thành phần khác 0 đầu tiên
        hi = upper_of_prefix(k + 1)
        return [lambda v: v >= lo, lambda v: v < hi]
    if op == "~":
        hi = upper_of_prefix(2 if n >= 2 else 1)
        return [lambda v: v >= lo, lambda v: v < hi]
    if op == ">=":
        return [lambda v: v >= lo]
    if op == "<":
        return [lambda v: v < lo]
    if op == ">":
        return [lambda v: v > lo] if n == 3 else [lambda v: v >= upper_of_prefix(n)]
    if op == "<=":
        return [lambda v: v <= lo] if n == 3 else [lambda v: v < upper_of_prefix(n)]
    raise PragmaError(op)  # pragma: no cover


def parse_pragma(expr: str) -> list[list[Pred]]:
    """Biểu thức pragma → danh sách phương án (``||``), mỗi phương án là danh sách điều kiện (AND)."""
    alternatives = []
    for alt in expr.split("||"):
        alt = re.sub(r"(\^|~|>=|<=|>|<|=)\s+", r"\1", alt.strip())
        alt = re.sub(r"(?<=[\w*])(?=\^|~|>=|<=|>|<|=)", " ", alt)    # ">=0.4.22<0.6.0" → ">=0.4.22 <0.6.0"
        if not alt:
            raise PragmaError(f"pragma rỗng: {expr!r}")
        hyphen = re.fullmatch(r"(\S+)\s+-\s+(\S+)", alt)
        tokens = [">=" + hyphen.group(1), "<=" + hyphen.group(2)] if hyphen else alt.split()
        preds: list[Pred] = []
        for t in tokens:
            preds += _cond_preds(t)
        alternatives.append(preds)
    return alternatives


def satisfies(version: str | Version, pragmas: Iterable[str]) -> bool:
    v = parse_version(version) if isinstance(version, str) else version
    return all(any(all(p(v) for p in alt) for alt in parse_pragma(expr)) for expr in pragmas)


def select_candidates(pragmas: Iterable[str], versions: Iterable[str], *, hint: str | None = None,
                      max_attempts: int = 4) -> list[str]:
    """Thứ tự phiên bản sẽ thử (xem docstring của module). Rỗng nếu không bản nào thỏa. Có thể ném ``PragmaError``."""
    pragmas = list(pragmas)
    for expr in pragmas:
        parse_pragma(expr)                       # báo lỗi pragma sớm
    ok = sorted((v for v in versions if satisfies(v, pragmas)), key=parse_version)
    if not ok:
        return []
    order: list[str] = []
    if hint and hint in ok:
        order.append(hint)
    newest_per_minor: dict[tuple[int, int], str] = {}
    for v in ok:
        newest_per_minor[parse_version(v)[:2]] = v
    minors = sorted(newest_per_minor)
    order += [newest_per_minor[minors[0]], newest_per_minor[minors[-1]]]
    order += [newest_per_minor[k] for k in minors[1:-1]]
    order.append(ok[0])
    seen: list[str] = []
    for v in order:
        if v not in seen:
            seen.append(v)
    return seen[:max_attempts]


# ---------------------------------------------------------------------------
# Đơn vị biên dịch: tệp chính + các tệp được import
# ---------------------------------------------------------------------------

class CompileError(Exception):
    def __init__(self, kind: str, message: str, result: "CompileResult | None" = None):
        super().__init__(f"{kind}: {message}")
        self.kind = kind
        self.message = message
        self.result = result
        self.unit: Unit | None = None           # các tệp đã đọc được khi lỗi xảy ra lúc giải import


@dataclass
class Unit:
    root: Path
    main: str                                   # tên nguồn của tệp chính (tương đối với root, dấu "/")
    sources: dict[str, bytes]                   # mọi tệp sẽ đưa cho solc
    pragmas: dict[str, list[str]]               # tên nguồn → các pragma của tệp đó
    imports: dict[str, list[str]]               # tên nguồn → tên nguồn được import (đã giải)


def resolve_import(importer: str, target: str) -> str:
    """Tên nguồn mà solc dùng cho ``import target`` trong ``importer`` (``./``, ``../`` tính từ thư mục của importer)."""
    if target.startswith("./") or target.startswith("../"):
        return posixpath.normpath(posixpath.join(posixpath.dirname(importer), target))
    return posixpath.normpath(target)


def _source_name(path: Path, root: Path) -> str:
    return PurePosixPath(path.resolve().relative_to(root.resolve())).as_posix()


def _not_solidity(raw: str, stripped: str) -> tuple[str, str] | None:
    """(loại lỗi, chi tiết) nếu tệp rõ ràng không phải mã Solidity."""
    head = raw.lstrip("﻿ \t\r\n")
    if head.startswith("{"):
        try:
            if isinstance(json.loads(head[1:-1] if head.startswith("{{") else head), dict):
                return "etherscan_json", "nội dung là JSON nhiều tệp (Etherscan), không phải mã Solidity"
        except (ValueError, RecursionError):
            pass
    if re.search(r"(?m)^[ \t]*#", stripped):
        return "not_solidity", "có dòng bắt đầu bằng # (thường là mã Vyper)"
    return None


def _decode(name: str, data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CompileError("encoding_error", f"{name}: {exc}") from None


def resolve_unit(path: Path | str, root: Path | str | None = None,
                 overrides: Mapping[str, bytes] | None = None) -> Unit:
    """Đọc tệp chính và (đệ quy) mọi tệp được import trong ``root``. ``overrides``: {tên nguồn: byte} thay nội dung
    trên đĩa (dùng cho biến thể của D-04 mà không phải chép cả dự án)."""
    path = Path(path)
    root = Path(root) if root is not None else path.parent
    overrides = dict(overrides or {})
    try:
        main = _source_name(path, root)
    except ValueError:
        raise CompileError("read_error", f"{path} không nằm trong {root}") from None
    sources: dict[str, bytes] = {}
    pragmas: dict[str, list[str]] = {}
    imports: dict[str, list[str]] = {}
    errors: list[CompileError] = []             # đọc hết những gì đọc được, rồi mới báo lỗi đầu tiên
    missing: set[str] = set()
    todo = [(main, None)]
    while todo:
        name, importer = todo.pop()
        if name in sources or name in missing:
            continue
        if name in overrides:
            data = overrides[name]
        else:
            f = root / name
            if not f.is_file() and importer is not None and (root / posixpath.basename(name)).is_file():
                # sbp_dataset gom mọi tệp vào một thư mục phẳng; import kiểu "@openzeppelin/.../X.sol" vẫn giữ
                # đường dẫn cũ. Dùng tệp cùng tên trong root, giữ tên nguồn mà solc chờ.
                f = root / posixpath.basename(name)
            if not f.is_file():
                if importer is None:
                    raise CompileError("read_error", f"không có tệp {f}")
                missing.add(name)
                errors.append(CompileError(
                    "missing_import", f'{importer} import "{name}" nhưng không có {name} trong {root.name}/'))
                continue
            try:
                data = f.read_bytes()
            except OSError as exc:
                if importer is None:
                    raise CompileError("read_error", f"{name}: {exc}") from None
                missing.add(name)
                errors.append(CompileError("read_error", f"{name}: {exc}"))
                continue
        sources[name] = data
        pragmas[name], imports[name] = [], []
        try:
            raw = _decode(name, data)
        except CompileError as exc:
            errors.append(exc)
            continue
        text = strip_comments(raw)
        bad = _not_solidity(raw, text)
        if bad:
            errors.append(CompileError(bad[0], f"{name}: {bad[1]}"))
            continue
        pragmas[name] = find_pragmas(text, stripped=True)
        for target in find_imports(text, stripped=True):
            dep = resolve_import(name, target)
            imports[name].append(dep)
            todo.append((dep, name))
    unit = Unit(root, main, dict(sorted(sources.items())), pragmas, imports)
    if errors:
        errors[0].unit = unit
        raise errors[0]
    return unit


# ---------------------------------------------------------------------------
# Biên dịch một lần với một phiên bản
# ---------------------------------------------------------------------------

@dataclass
class CompileResult:
    status: str                                 # "ok" | "error"
    main: str
    version: str | None
    output: dict | None = None
    contents: dict[str, bytes] = field(default_factory=dict)
    error_kind: str | None = None
    error: str | None = None
    tried: list[str] = field(default_factory=list)
    key: str | None = None                      # khóa cache của lần biên dịch cho ra kết quả này
    from_cache: bool = False
    solc_runs: int = 0                          # số lần thực sự gọi solc (0 nếu toàn bộ lấy từ cache)
    pragmas: dict[str, list[str]] = field(default_factory=dict)   # tên nguồn → pragma của tệp đó

    @property
    def ok(self) -> bool:
        return self.status == "ok"

    def raise_for_error(self) -> "CompileResult":
        if not self.ok:
            raise CompileError(self.error_kind or "compiler_error", self.error or "", self)
        return self


Runner = Callable[[str, str, float], str]
"""(phiên bản, standard JSON đầu vào, timeout giây) → stdout của ``solc --standard-json``."""


class SolcNotInstalled(Exception):
    pass


def solc_executable(version: str) -> Path:
    import solcx
    from solcx.exceptions import SolcNotInstalled as _NotInstalled

    try:
        return Path(solcx.install.get_executable(version))
    except _NotInstalled:
        raise SolcNotInstalled(version) from None


def run_solc(version: str, standard_input: str, timeout: float) -> str:
    """Gọi ``solc --standard-json`` trong một thư mục rỗng (solc không đọc được tệp nào ngoài nội dung đã đưa)."""
    exe = solc_executable(version)
    with tempfile.TemporaryDirectory(prefix="sbpvd-solc-") as cwd:
        proc = subprocess.run([str(exe), "--standard-json"], input=standard_input.encode("utf-8"),
                              capture_output=True, timeout=timeout, cwd=cwd)
    out = proc.stdout.decode("utf-8", errors="replace")
    if not out.strip():
        raise RuntimeError(f"solc {version} không in ra JSON (mã thoát {proc.returncode}): "
                           f"{proc.stderr.decode('utf-8', errors='replace').strip()[:300]}")
    return out


def cache_key(version: str, sources: Mapping[str, bytes]) -> str:
    payload = {"format": CACHE_FORMAT, "solc": version, "settings": SETTINGS,
               "sources": {n: hashlib.sha256(b).hexdigest() for n, b in sorted(sources.items())}}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _cache_path(cache_dir: Path, key: str) -> Path:
    return cache_dir / "objects" / key[:2] / f"{key}.json.gz"


def _cache_read(cache_dir: Path, key: str) -> dict | None:
    p = _cache_path(cache_dir, key)
    if not p.exists():
        return None
    try:
        with gzip.open(p, "rb") as f:
            return json.loads(f.read().decode("utf-8"))
    except RecursionError:
        return None
    except (OSError, ValueError, EOFError):
        return None                             # tệp hỏng: biên dịch lại


def _cache_write(cache_dir: Path, key: str, record: dict) -> None:
    p = _cache_path(cache_dir, key)
    p.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(record, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    tmp = p.with_name(f"{p.name}.{os.getpid()}.tmp")
    with open(tmp, "wb") as f, gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as gz:
        gz.write(raw)
    os.replace(tmp, p)


_NOT_FOUND = re.compile(r'Source "[^"]*" not found|File not found|File import callback not supported')


def classify_errors(errors: list[dict]) -> tuple[str, str] | None:
    """(loại lỗi, thông báo) từ danh sách ``errors`` của solc; None nếu không có lỗi mức ``error``."""
    bad = [e for e in errors if e.get("severity") == "error"]
    if not bad:
        return None
    e = bad[0]
    etype = e.get("type", "")
    msg = (e.get("message") or e.get("formattedMessage") or "").strip()
    text = f"{etype}: {msg.splitlines()[0] if msg else ''}"[:300]
    loc = e.get("sourceLocation") or {}
    if loc.get("file"):
        text = f"{loc['file']}: {text}"[:300]
    if "requires different compiler version" in msg:
        return "version_mismatch", text
    if _NOT_FOUND.search(msg):
        return "missing_import", text
    if etype in ("ParserError", "SyntaxError", "ScannerError", "DocstringParsingError"):
        return "syntax_error", text
    if etype in ("DeclarationError", "TypeError"):
        return "type_error", text
    return "compiler_error", text


def json_depth(obj: Any, limit: int | None = None) -> int:
    """Độ lồng của dict/list (giá trị đơn = 0), tính không đệ quy. Dừng sớm khi vượt `limit`."""
    best = 0
    stack: list[tuple[Any, int]] = [(obj, 1)]
    while stack:
        node, d = stack.pop()
        if not isinstance(node, (dict, list)):
            continue
        if d > best:
            best = d
            if limit is not None and best > limit:
                return best
        stack.extend((v, d + 1) for v in (node.values() if isinstance(node, dict) else node))
    return best


def _compile_once(unit: Unit, version: str, cache_dir: Path | None, timeout: float,
                  runner: Runner) -> CompileResult:
    key = cache_key(version, unit.sources)
    base = dict(main=unit.main, version=version, contents=unit.sources, key=key, tried=[version])
    if cache_dir is not None:
        rec = _cache_read(cache_dir, key)
        if rec is not None and rec.get("format") == CACHE_FORMAT:
            return CompileResult(status=rec["status"], output=rec.get("output"), error_kind=rec.get("error_kind"),
                                 error=rec.get("error"), from_cache=True, **base)
    standard_input = json.dumps({
        "language": "Solidity",
        "sources": {n: {"content": b.decode("utf-8")} for n, b in unit.sources.items()},
        "settings": SETTINGS,
    }, ensure_ascii=False)
    output: dict | None = None
    try:
        stdout = runner(version, standard_input, timeout)
        output = json.loads(stdout)
        depth = json_depth(output, limit=MAX_OUTPUT_DEPTH)
        if depth > MAX_OUTPUT_DEPTH:
            raise RecursionError(f"độ sâu > {MAX_OUTPUT_DEPTH}")
        problem = classify_errors(output.get("errors") or [])
        if problem is None and not output.get("sources"):
            problem = ("compiler_error", "đầu ra của solc không có 'sources'")
    except SolcNotInstalled:
        problem = ("solc_not_installed", f"chưa cài solc {version}: python -m sbpvd.solidity.compile batch --install")
    except subprocess.TimeoutExpired:
        problem = ("timeout", f"solc {version} chạy quá {timeout:g} giây")
    except RecursionError:
        problem = ("output_too_deep", f"AST do solc {version} sinh ra lồng quá sâu để đọc JSON")
    except (ValueError, RuntimeError, OSError) as exc:
        problem = ("compiler_error", f"{type(exc).__name__}: {str(exc).splitlines()[0] if str(exc) else ''}"[:300])
    if problem is None:
        result = CompileResult(status="ok", output=output, solc_runs=1, **base)
    else:
        result = CompileResult(status="error", error_kind=problem[0], error=problem[1], solc_runs=1, **base)
    if cache_dir is not None and result.error_kind not in NOT_CACHED:
        _cache_write(cache_dir, key, {"format": CACHE_FORMAT, "key": key, "solc": version, "main": unit.main,
                                      "sources": {n: hashlib.sha256(b).hexdigest() for n, b in unit.sources.items()},
                                      "status": result.status, "error_kind": result.error_kind,
                                      "error": result.error, "output": result.output})
    return result


# ---------------------------------------------------------------------------
# API dùng chung
# ---------------------------------------------------------------------------

def install_versions(versions: Iterable[str], attempts: int = 5) -> list[str]:
    """Cài các phiên bản solc còn thiếu; trả về danh sách vừa cài. Mạng lỗi thì thử lại (tối đa ``attempts`` lần)."""
    import solcx

    installed = {str(v) for v in solcx.get_installed_solc_versions()}
    new = [v for v in sorted(set(versions), key=parse_version) if v not in installed]
    for v in new:
        for attempt in range(1, attempts + 1):
            print(f"[CÀI] solc {v}" + (f" (lần {attempt})" if attempt > 1 else ""), flush=True)
            try:
                solcx.install_solc(v)
                break
            except Exception as exc:           # requests.ConnectTimeout, ConnectionError, …
                if attempt == attempts:
                    raise
                print(f"[THỬ LẠI] solc {v}: {type(exc).__name__}", flush=True)
                time.sleep(5 * attempt)
    return new


def compile_file(path: Path | str, version: str | None = None, *, hint: str | None = None,
                 root: Path | str | None = None, overrides: Mapping[str, bytes] | None = None,
                 cache_dir: Path | str | None = None, config: CompileConfig | None = None,
                 install: bool = False, runner: Runner = run_solc) -> CompileResult:
    """Biên dịch ``path`` cùng các tệp nó import. Không ném lỗi do mã nguồn: xem ``status``/``error_kind``.

    - ``version``: dùng đúng phiên bản này (không tự chọn, không thử bản khác).
    - ``hint``: phiên bản ưu tiên thử trước nếu thỏa pragma (``solc_hint`` của manifest).
    - ``root``: thư mục tìm tệp được import và tính tên nguồn; mặc định là thư mục của ``path``.
    - ``overrides``: {tên nguồn: byte} thay nội dung trên đĩa.
    - ``cache_dir``: thư mục cache (ví dụ ``CACHE_DIR``); None = không dùng cache.
    - ``install``: tự cài phiên bản solc còn thiếu (cần Internet).
    """
    config = config or load_config()
    path = Path(path)
    cache_dir = Path(cache_dir) if cache_dir is not None else None
    try:
        unit = resolve_unit(path, root, overrides)
    except CompileError as exc:
        part = exc.unit
        return CompileResult(status="error", main=part.main if part else path.name, version=version,
                             contents=part.sources if part else {}, pragmas=part.pragmas if part else {},
                             error_kind=exc.kind, error=exc.message)
    if version is not None:
        candidates = [version]
    else:
        all_pragmas = [p for ps in unit.pragmas.values() for p in ps]
        try:
            candidates = select_candidates(all_pragmas, config.versions, hint=hint, max_attempts=config.max_attempts)
        except PragmaError as exc:
            return CompileResult(status="error", main=unit.main, version=None, contents=unit.sources,
                                 pragmas=unit.pragmas, error_kind="unsupported_version",
                                 error=f"không đọc được pragma: {exc}")
        if not candidates:
            shown = "; ".join(f"{n}: {', '.join(ps)}" for n, ps in unit.pragmas.items() if ps)
            return CompileResult(status="error", main=unit.main, version=None, contents=unit.sources,
                                 pragmas=unit.pragmas, error_kind="unsupported_version",
                                 error=f"không phiên bản nào trong {config.versions[0]}…{config.versions[-1]} thỏa "
                                       f"pragma ({shown})"[:300])
    if install:
        install_versions(candidates)
    first: CompileResult | None = None
    runs = 0
    tried: list[str] = []
    for v in candidates:
        res = _compile_once(unit, v, cache_dir, config.timeout_seconds, runner)
        runs += res.solc_runs
        tried.append(v)
        if res.ok:
            res.tried, res.solc_runs, res.pragmas = tried, runs, unit.pragmas
            return res
        first = first or res
        if res.error_kind not in RETRYABLE:
            break
    assert first is not None
    first.tried, first.solc_runs, first.pragmas = tried, runs, unit.pragmas
    return first


def compile_for_export(file_path: str, version: str) -> tuple[dict, dict[str, bytes]]:
    """Chữ ký ``Compiler`` của G-04 (``sbpvd.graph.export``): đường dẫn tính từ ``implement/`` + phiên bản → (đầu ra
    standard JSON, {tên nguồn: byte}). Dùng cache ``data/compiled``. Lỗi → ``CompileError``."""
    from sbpvd.data.sbp_strip import variant_for_path

    variant = variant_for_path(file_path)                       # tệp biến thể của D-04: biên dịch qua đơn vị gốc
    if variant is not None:
        overrides = {variant["file"]: (ROOT / file_path).read_bytes()}
        res = compile_file(ROOT / variant["unit_path"], version, overrides=overrides, cache_dir=CACHE_DIR)
    else:
        res = compile_file(ROOT / file_path, version, cache_dir=CACHE_DIR)
    res.raise_for_error()
    return res.output, res.contents  # type: ignore[return-value]


def compile_for_demo(path: Path | str, *, install: bool = True) -> tuple[dict, dict[str, bytes], str]:
    """Chữ ký ``Compiler`` của I-03 (``sbpvd.demo.pipeline``): tự chọn phiên bản theo pragma → (đầu ra, nội dung,
    phiên bản). Lỗi → ``CompileError``; ``kind == "unsupported_version"`` ứng với mã thoát UNSUPPORTED_VERSION."""
    res = compile_file(path, install=install).raise_for_error()
    return res.output, res.contents, res.version  # type: ignore[return-value]


def load_cached(key: str, cache_dir: Path | str = CACHE_DIR) -> dict | None:
    """Bản ghi cache theo khóa (cột ``key`` của ``status.csv``/``units.csv``): có ``output`` khi ``status == ok``."""
    return _cache_read(Path(cache_dir), key)


# ---------------------------------------------------------------------------
# Biên dịch hàng loạt
# ---------------------------------------------------------------------------

UNIT_COLUMNS = ["source_dataset", "contract_uid", "unit_path", "n_sources", "pragmas", "hint", "status",
                "solc_version", "error_kind", "error", "tried", "key"]
STATUS_COLUMNS = ["contract_uid", "source_dataset", "source_ref", "local_path", "sha256", "status",
                  "unit_path", "solc_version", "error_kind", "error", "key"]


@dataclass
class Task:
    source_dataset: str
    contract_uid: str
    path: str                                   # local_path của tệp gốc (tính từ implement/)
    root: str                                   # thư mục gốc của dự án (tính từ implement/)
    hint: str


def _layouts(data_config: Path | None = None) -> dict[str, str]:
    from sbpvd.data.collect import CONFIG_PATH as DATA_CONFIG, load_sources

    return {s.name: s.layout for s in load_sources(data_config or DATA_CONFIG)}


def plan_tasks(rows: list[dict[str, str]], base: Path = ROOT,
               layouts: Mapping[str, str] | None = None) -> tuple[list[Task], dict[tuple[str, str], dict]]:
    """Chọn tệp gốc cần biên dịch.

    - ``flat_files``: mỗi tệp là một đơn vị.
    - ``project_dirs``: trong mỗi dự án, tệp gốc là tệp không bị tệp nào khác import (tệp chính ``is_main`` luôn là
      gốc nếu nó không bị import); tệp không thuộc bao đóng của gốc nào (import vòng) cũng thành gốc.

    Trả về (danh sách việc, {(nguồn, uid): {tên nguồn: [tên nguồn import]}}).
    """
    layouts = dict(layouts or _layouts())
    groups: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for r in rows:
        groups[(r["source_dataset"], r["contract_uid"])].append(r)
    tasks: list[Task] = []
    graphs: dict[tuple[str, str], dict] = {}
    for (src, uid), members in sorted(groups.items()):
        members = sorted(members, key=lambda r: r["local_path"])
        if layouts.get(src, "flat_files") != "project_dirs":
            for r in members:
                root = PurePosixPath(r["local_path"]).parent.as_posix()
                tasks.append(Task(src, uid, r["local_path"], root, r.get("solc_hint", "")))
            continue
        root = PurePosixPath(members[0]["local_path"]).parent.as_posix()
        names = {PurePosixPath(r["local_path"]).name: r for r in members}
        graph: dict[str, list[str]] = {}
        for name in names:
            try:
                text = (base / root / name).read_bytes().decode("utf-8", errors="replace")
            except OSError:
                text = ""
            deps = [resolve_import(name, t) for t in find_imports(text)]
            graph[name] = [d if d in names else posixpath.basename(d) for d in deps]   # như dự phòng của resolve_unit
        graphs[(src, uid)] = graph
        imported = {d for deps in graph.values() for d in deps}
        mains = [n for n, r in names.items() if r.get("is_main") == "1"]
        roots = [n for n in mains if n not in imported] + sorted(n for n in names if n not in imported and n not in mains)
        covered = _closure(graph, roots)
        for n in sorted(names):
            if n not in covered:
                roots.append(n)
                covered |= _closure(graph, [n])
        hint = next((r.get("solc_hint", "") for r in members if r.get("solc_hint")), "")
        for n in roots:
            tasks.append(Task(src, uid, names[n]["local_path"], root, hint))
    return tasks, graphs


def _closure(graph: Mapping[str, list[str]], starts: Iterable[str]) -> set[str]:
    seen: set[str] = set()
    todo = list(starts)
    while todo:
        n = todo.pop()
        if n in seen:
            continue
        seen.add(n)
        todo += graph.get(n, [])
    return seen


def _run_task(task: Task, base: str, cache_dir: str, config: CompileConfig) -> dict[str, Any]:
    res = compile_file(Path(base) / task.path, hint=task.hint or None, root=Path(base) / task.root,
                       cache_dir=cache_dir, config=config)
    unit_pragmas = sorted({p for ps in res.pragmas.values() for p in ps})
    return {
        "source_dataset": task.source_dataset, "contract_uid": task.contract_uid, "unit_path": task.path,
        "n_sources": str(len(res.contents)), "pragmas": " | ".join(unit_pragmas), "hint": task.hint,
        "status": res.status, "solc_version": res.version or "", "error_kind": res.error_kind or "",
        "error": (res.error or "").replace("\n", " "), "tried": " ".join(res.tried), "key": res.key or "",
        # tên tệp thật trên đĩa (tên nguồn kiểu "@x/y/Z.sol" đã dùng dự phòng theo tên tệp → "Z.sol")
        # luôn có tệp gốc, kể cả khi lỗi trước lúc đọc xong các tệp import (contents rỗng)
        "_sources": sorted({n if (Path(base) / task.root / n).is_file() else posixpath.basename(n)
                            for n in res.contents}
                           | {PurePosixPath(task.path).relative_to(PurePosixPath(task.root)).as_posix()}),
        "_runs": res.solc_runs, "_cached": res.from_cache,
    }


def _task_candidates(task: Task, base: str, config: CompileConfig) -> list[str]:
    """Các phiên bản có thể được thử cho một việc (để cài trước khi biên dịch song song)."""
    try:
        unit = resolve_unit(Path(base) / task.path, Path(base) / task.root)
        return select_candidates([p for ps in unit.pragmas.values() for p in ps], config.versions,
                                 hint=task.hint or None, max_attempts=config.max_attempts)
    except (CompileError, PragmaError):
        return []


def file_statuses(rows: list[dict[str, str]], units: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Trạng thái từng tệp của manifest từ kết quả các đơn vị chứa nó.

    Ưu tiên: đơn vị ``ok`` mà tệp là gốc → đơn vị ``ok`` khác (theo thứ tự đường dẫn) → lỗi của đơn vị mà tệp là gốc
    → lỗi của đơn vị đầu tiên chứa nó. Tệp không thuộc đơn vị nào: ``error`` / ``not_compiled``."""
    by_file: dict[tuple[str, str], list[tuple[str, dict]]] = defaultdict(list)
    for u in sorted(units, key=lambda u: u["unit_path"]):
        root = PurePosixPath(u["unit_path"]).parent
        for name in u["_sources"]:
            by_file[(u["source_dataset"], (root / name).as_posix())].append((name, u))
    out = []
    for r in rows:
        cands = by_file.get((r["source_dataset"], r["local_path"]), [])
        own = [u for _, u in cands if u["unit_path"] == r["local_path"]]
        oks = [u for _, u in cands if u["status"] == "ok"]
        pick = next((u for u in own if u["status"] == "ok"), None) or (oks[0] if oks else None) \
            or (own[0] if own else None) or (cands[0][1] if cands else None)
        row = {k: r[k] for k in ("contract_uid", "source_dataset", "source_ref", "local_path", "sha256")}
        if pick is None:
            row.update(status="error", unit_path="", solc_version="", error_kind="not_compiled",
                       error="không thuộc đơn vị biên dịch nào", key="")
        else:
            row.update({k: pick[k] for k in ("status", "unit_path", "solc_version", "error_kind", "error", "key")})
        out.append(row)
    return sorted(out, key=lambda r: (r["source_dataset"], r["contract_uid"], r["source_ref"]))


def _write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=columns, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(buf.getvalue().encode("utf-8"))


def read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def run_batch(rows: list[dict[str, str]], *, base: Path = ROOT, cache_dir: Path = CACHE_DIR,
              config: CompileConfig | None = None, workers: int = 0, install: bool = False,
              layouts: Mapping[str, str] | None = None, progress: bool = True) -> dict[str, Any]:
    """Biên dịch mọi đơn vị, ghi ``units.csv`` và ``status.csv`` vào ``cache_dir``. Trả về số liệu của lần chạy."""
    config = config or load_config()
    started = time.time()
    tasks, _ = plan_tasks(rows, base, layouts)
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    units: list[dict[str, Any]] = []
    ex = ProcessPoolExecutor(max_workers=workers) if workers > 1 else None
    try:
        def pmap(fn: Callable, *args: Any) -> Iterable[Any]:
            if ex is None:
                return (fn(t, *args) for t in tasks)
            return ex.map(fn, tasks, *[[a] * len(tasks) for a in args], chunksize=32)

        need = {v for cands in pmap(_task_candidates, str(base), config) for v in cands}
        if install:
            install_versions(need)
        else:
            missing = sorted(need - _installed(), key=parse_version)
            if missing:
                raise SystemExit(f"[LỖI] chưa cài solc {', '.join(missing)}. Chạy lại với --install")
        if progress:
            print(f"[..] {len(tasks)} đơn vị, {len(need)} phiên bản solc, {workers} tiến trình", flush=True)
        if ex is None:
            for i, t in enumerate(tasks, 1):
                units.append(_run_task(t, str(base), str(cache_dir), config))
                _progress(progress, i, len(tasks), started)
        else:
            futures = [ex.submit(_run_task, t, str(base), str(cache_dir), config) for t in tasks]
            for i, fut in enumerate(as_completed(futures), 1):
                units.append(fut.result())
                _progress(progress, i, len(tasks), started)
    finally:
        if ex is not None:
            ex.shutdown()
    units.sort(key=lambda u: (u["source_dataset"], u["contract_uid"], u["unit_path"]))
    statuses = file_statuses(rows, units)
    _write_csv(cache_dir / "units.csv", units, UNIT_COLUMNS)
    _write_csv(cache_dir / "status.csv", statuses, STATUS_COLUMNS)
    run = {"units": len(units), "files": len(statuses), "solc_runs": sum(u["_runs"] for u in units),
           "units_from_cache_only": sum(1 for u in units if u["_runs"] == 0),
           "seconds": round(time.time() - started, 1), "workers": workers}
    (cache_dir / "last_run.json").write_text(json.dumps(run, indent=2), encoding="utf-8")
    return run


def _installed() -> set[str]:
    import solcx

    return {str(v) for v in solcx.get_installed_solc_versions()}


def _progress(enabled: bool, i: int, n: int, started: float) -> None:
    if enabled and (i % 500 == 0 or i == n):
        print(f"    {i}/{n} đơn vị, {time.time() - started:.0f} giây", flush=True)


# ---------------------------------------------------------------------------
# Báo cáo
# ---------------------------------------------------------------------------

def _pct(a: int, b: int) -> str:
    return f"{100 * a / b:.1f}%" if b else "—"


def _minor(v: str) -> str:
    return ".".join(v.split(".")[:2]) if v else ""


def render_report(units: list[dict[str, str]], statuses: list[dict[str, str]], config: CompileConfig,
                  manifest_sha: str = "") -> str:
    sources = sorted({u["source_dataset"] for u in units} | {s["source_dataset"] for s in statuses})
    L = ["# Thống kê biên dịch corpus (D-02)", "",
         "Sinh bởi `python -m sbpvd.solidity.compile batch` (chạy lại `... report` để sinh lại từ "
         "`data/compiled/units.csv` và `status.csv`). Không sửa tay.", ""]
    if manifest_sha:
        L += [f"- Manifest: `data/manifest.csv`, sha256 `{manifest_sha}`"]
    L += [f"- Phiên bản solc được phép: {config.versions[0]} … {config.versions[-1]} ({len(config.versions)} bản), "
          f"thử tối đa {config.max_attempts} bản cho mỗi đơn vị, timeout {config.timeout_seconds:g} giây", ""]

    L += ["## 1. Tổng quan theo nguồn", "",
          "Đơn vị biên dịch = một tệp gốc cùng các tệp nó import. Tệp = một dòng của manifest.", "",
          "| Nguồn | Đơn vị | Đơn vị ok | Tỷ lệ | Tệp | Tệp ok | Tỷ lệ |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for src in sources + ["Tổng"]:
        us = [u for u in units if src in ("Tổng", u["source_dataset"])]
        fs = [s for s in statuses if src in ("Tổng", s["source_dataset"])]
        uo, fo = sum(u["status"] == "ok" for u in us), sum(s["status"] == "ok" for s in fs)
        name = f"**{src}**" if src == "Tổng" else f"`{src}`"
        L.append(f"| {name} | {len(us)} | {uo} | {_pct(uo, len(us))} | {len(fs)} | {fo} | {_pct(fo, len(fs))} |")

    L += ["", "## 2. Tỷ lệ biên dịch theo phiên bản", "",
          "Đơn vị ok: theo phiên bản đã dùng. Đơn vị lỗi: theo phiên bản thử đầu tiên (cột `tried`). Đơn vị lỗi trước "
          "khi gọi solc (`unsupported_version`, `etherscan_json`, `missing_import`, `not_solidity`, …) ghi ở dòng "
          "cuối.", "",
          "| Phiên bản nhỏ | Đơn vị | Ok | Tỷ lệ ok | Lỗi |", "| --- | ---: | ---: | ---: | ---: |"]
    by_minor: dict[str, Counter] = defaultdict(Counter)
    for u in units:
        v = u["solc_version"] or (u["tried"].split()[0] if u["tried"] else "")
        by_minor[_minor(v) or "(chưa gọi solc)"][u["status"]] += 1
    for m in sorted(by_minor, key=lambda m: (m.startswith("("), tuple(int(x) for x in m.split(".")) if m[0].isdigit() else ())):
        c = by_minor[m]
        n = c["ok"] + c["error"]
        L.append(f"| {m} | {n} | {c['ok']} | {_pct(c['ok'], n)} | {c['error']} |")

    L += ["", "Phiên bản cụ thể của các đơn vị ok (10 bản dùng nhiều nhất):", "",
          "| Phiên bản | Đơn vị ok |", "| --- | ---: |"]
    for v, n in Counter(u["solc_version"] for u in units if u["status"] == "ok").most_common(10):
        L.append(f"| {v} | {n} |")

    attempts = Counter((len(u["tried"].split()) if u["tried"] else 0, u["status"]) for u in units)
    L += ["", "Số phiên bản phải thử:", "", "| Số bản đã thử | Ok | Lỗi |", "| ---: | ---: | ---: |"]
    for k in sorted({k for k, _ in attempts}):
        L.append(f"| {k} | {attempts[(k, 'ok')]} | {attempts[(k, 'error')]} |")
    hinted = [u for u in units if u["hint"]]
    if hinted:
        same = sum(1 for u in hinted if u["status"] == "ok" and u["solc_version"] == u["hint"])
        L += ["", f"Đơn vị có `solc_hint` (phiên bản tác giả ghi): {len(hinted)}; biên dịch được bằng đúng bản đó: "
                  f"{same} ({_pct(same, len(hinted))})."]

    L += ["", "## 3. Lỗi theo loại", "", "| Loại | Ý nghĩa | " + " | ".join(f"`{s}`" for s in sources) + " | Tổng |",
          "| --- | --- | " + " | ".join("---:" for _ in sources) + " | ---: |"]
    kinds = Counter((u["error_kind"], u["source_dataset"]) for u in units if u["status"] != "ok")
    for k in sorted({k for k, _ in kinds}, key=lambda k: -sum(n for (kk, _), n in kinds.items() if kk == k)):
        cells = [str(kinds[(k, s)]) for s in sources]
        L.append(f"| `{k}` | {ERROR_KINDS.get(k, '')} | " + " | ".join(cells) + f" | {sum(kinds[(k, s)] for s in sources)} |")
    if not kinds:
        L.append("| — | không có lỗi | " + " | ".join("0" for _ in sources) + " | 0 |")

    L += ["", "Thông báo lỗi gặp nhiều nhất (bỏ tên tệp và số):", "", "| Loại | Thông báo | Số đơn vị |",
          "| --- | --- | ---: |"]
    msgs = Counter((u["error_kind"], _generic(u["error"])) for u in units if u["status"] != "ok")
    for (k, m), n in msgs.most_common(15):
        m = m.replace("|", r"\|")
        L.append(f"| `{k}` | {m} | {n} |")

    unsupported = [u for u in units if u["error_kind"] == "unsupported_version"]
    if unsupported:
        old = sum(1 for u in unsupported if u["pragmas"] and _only_older(u["pragmas"].split(" | "), config))
        L += ["", f"`unsupported_version`: {len(unsupported)} đơn vị, trong đó {old} có pragma chỉ cho phép bản cũ hơn "
                  f"{config.versions[0]}. Pragma gặp nhiều nhất:", "", "| Pragma của đơn vị | Số đơn vị |",
              "| --- | ---: |"]
        for p, n in Counter(u["pragmas"] or "(không có)" for u in unsupported).most_common(10):
            L.append(f"| `{p[:80]}` | {n} |")
    no_pragma = Counter(u["error_kind"] for u in units if u["status"] != "ok" and not u["pragmas"])
    if no_pragma:
        L += ["", "Đơn vị lỗi mà không tệp nào có `pragma solidity` (thường là mã viết cho solc trước 0.4, hoặc không "
                  "phải Solidity): " + ", ".join(f"`{k}` {n}" for k, n in no_pragma.most_common()) + "."]

    L += ["", "## 4. Tệp sau khi gộp theo đơn vị", "",
          "Tệp được import thuộc nhiều đơn vị; tệp `ok` nếu ít nhất một đơn vị chứa nó biên dịch được.", "",
          "| Trạng thái | Loại lỗi | Số tệp |", "| --- | --- | ---: |"]
    for (st, k), n in sorted(Counter((s["status"], s["error_kind"]) for s in statuses).items()):
        L.append(f"| {st} | {k or '—'} | {n} |")
    L.append("")
    return "\n".join(L)


def _only_older(pragmas: list[str], config: CompileConfig) -> bool:
    """Pragma của đơn vị thỏa được bởi một bản solc cũ hơn bản nhỏ nhất được phép (ví dụ ``0.4.18``)."""
    lowest = parse_version(config.versions[0])
    older = [(0, m, p) for m in range(1, lowest[1] + 1) for p in range(0, 30) if (0, m, p) < lowest]
    try:
        return any(satisfies(v, pragmas) for v in older)
    except PragmaError:
        return False


def _generic(msg: str) -> str:
    msg = re.sub(r"^\S+\.sol: ", "", msg or "")
    msg = re.sub(r"thỏa pragma \(.*\)$", "thỏa pragma (…)", msg)
    msg = re.sub(r"(không đọc được điều kiện ).*$", r"\1…", msg)
    msg = re.sub(r'"[^"]*"', '"…"', msg)
    msg = re.sub(r"\d+(\.\d+)*", "N", msg)
    return msg[:120]


# ---------------------------------------------------------------------------
# Lệnh
# ---------------------------------------------------------------------------

def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else ""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Biên dịch Solidity (D-02).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("batch", help="Biên dịch corpus theo data/manifest.csv")
    b.add_argument("--manifest", type=Path, default=DATA_DIR / "manifest.csv")
    b.add_argument("--cache-dir", type=Path, default=CACHE_DIR)
    b.add_argument("--report", type=Path, default=REPORT_PATH)
    b.add_argument("--only", nargs="*", help="Chỉ các nguồn này (source_dataset)")
    b.add_argument("--limit", type=int, default=0, help="Chỉ lấy N dự án/tệp đầu tiên của mỗi nguồn (thử nhanh)")
    b.add_argument("--workers", type=int, default=0, help="Số tiến trình (mặc định: số CPU − 1)")
    b.add_argument("--install", action="store_true", help="Tự cài phiên bản solc còn thiếu")
    r = sub.add_parser("report", help="Sinh lại báo cáo từ units.csv và status.csv")
    r.add_argument("--manifest", type=Path, default=DATA_DIR / "manifest.csv")
    r.add_argument("--cache-dir", type=Path, default=CACHE_DIR)
    r.add_argument("--report", type=Path, default=REPORT_PATH)
    f = sub.add_parser("file", help="Biên dịch một tệp và in kết quả")
    f.add_argument("path", type=Path)
    f.add_argument("--version")
    f.add_argument("--root", type=Path)
    f.add_argument("--install", action="store_true")
    args = ap.parse_args(argv)
    config = load_config()

    if args.cmd == "file":
        res = compile_file(args.path, args.version, root=args.root, install=args.install, cache_dir=None)
        if res.ok:
            print(f"[OK] {res.main}: solc {res.version}, {len(res.contents)} tệp nguồn ({', '.join(res.contents)}), "
                  f"đã thử {' '.join(res.tried)}")
            return 0
        print(f"[LỖI] {res.main}: {res.error_kind}: {res.error} (đã thử: {' '.join(res.tried) or 'không'})")
        return 1

    from sbpvd.data.collect import read_manifest

    rows = read_manifest(args.manifest)
    if args.cmd == "batch":
        if args.only:
            rows = [r for r in rows if r["source_dataset"] in args.only]
        if args.limit:
            keep: dict[str, list[str]] = defaultdict(list)
            for uid_src in sorted({(r["source_dataset"], r["contract_uid"]) for r in rows}):
                if len(keep[uid_src[0]]) < args.limit:
                    keep[uid_src[0]].append(uid_src[1])
            chosen = {(s, u) for s, us in keep.items() for u in us}
            rows = [r for r in rows if (r["source_dataset"], r["contract_uid"]) in chosen]
        print(f"[..] {len(rows)} tệp; cache: {args.cache_dir}")
        run = run_batch(rows, cache_dir=args.cache_dir, workers=args.workers, install=args.install, config=config)
        print(f"[OK] {run['units']} đơn vị, {run['files']} tệp; gọi solc {run['solc_runs']} lần; "
              f"{run['units_from_cache_only']} đơn vị lấy hoàn toàn từ cache; {run['seconds']} giây")
        if args.only or args.limit:
            print("[!!] Chạy một phần: không ghi báo cáo (báo cáo phải phủ cả manifest)")
            return 0
    units = read_csv(args.cache_dir / "units.csv")
    statuses = read_csv(args.cache_dir / "status.csv")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(render_report(units, statuses, config, _sha256_file(args.manifest)), encoding="utf-8",
                           newline="\n")
    print(f"[OK] {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
