"""Baseline B4, B4e: SmartCheck (việc X-08). Giao thức: ``docs/specs/smartcheck-protocol.md``.

- SmartCheck không có luật reentrancy. B4 dùng luật gần nhất ``SOLIDITY_UNCHECKED_CALL`` (bản chính); B4e thêm
  ``SOLIDITY_CALL_WITHOUT_DATA`` và ``SOLIDITY_SEND`` (chỉ báo cáo phụ). Tập luật chốt trước khi chạy (mục 4).
- **Tệp được phân tích** là tệp chứa hàm của đồ thị (``eval/graph_source.py``, dùng chung với B1), với đúng các byte
  đã đưa cho solc. SmartCheck chỉ đọc mã nguồn (ANTLR + XPath) nên chạy trên từng tệp riêng lẻ.
- Một nút câu lệnh có ``ŷ(v) = 1`` khi có cảnh báo thuộc tập luật của phương pháp, ở đúng tệp chứa hàm, có ``line``
  nằm trong ``[span.start_line, span.end_line]`` của nút (mục 4, quy tắc 2–4). Điểm 0/1, ngưỡng 0,5 danh nghĩa.
- **Tệp lỗi** (mã thoát khác 0, quá thời gian, hoặc có thông báo lỗi cú pháp của ANTLR) được ghi vào
  ``failures.jsonl`` và mọi đồ thị có hàm trong tệp đó bị **loại khỏi phép so** (mục 5), như B1.
  **Khác đặc tả đã ghi trong báo cáo X-08:** bản ``7b02010`` gỡ bộ báo lỗi của ANTLR nên không in lỗi cú pháp nào, và
  mã thoát luôn là 0 (kể cả tệp rác). Với bản này chỉ "quá thời gian" và "mã thoát khác 0" là lỗi; bản npm 2.0.1 vẫn
  in lỗi cú pháp ra stderr nên áp dụng đủ ba quy tắc.

**Hai định dạng đầu ra.** ``7b02010`` in mỗi tệp một dòng đường dẫn rồi mỗi cảnh báo một dòng bảng
``<dòng>:<cột>  severity:<n>  <tên luật>  <RuleId>_<patternId>``; tệp không có cảnh báo không in gì. npm 2.0.1 in mỗi
cảnh báo một khối ``ruleId:``, ``patternId:``, ``severity:``, ``line:``, ``column:``, ``content:``.
**Chạy theo lô.** Bản ``7b02010`` chạy một lần trên cả một thư mục (``-p <thư mục>``, mỗi tệp tên ``<sha256>.sol``)
rồi tách kết quả theo dòng đường dẫn; lô quá thời gian thì chạy lại từng tệp. Bản npm chạy từng tệp, vì lỗi cú pháp in
ra stderr không tách được theo tệp khi chạy cả thư mục.

Đầu ra (``prediction-v2``): ``predictions-b4.jsonl``, ``predictions-b4e.jsonl`` (``seed = null``), cùng
``failures.jsonl``, ``findings.jsonl`` (mọi cảnh báo của mọi luật, để kiểm tra tay) và ``meta.json`` (phiên bản, cách
chạy, sha256 tệp luật thực dùng, danh sách ``RuleId``, tỷ lệ chạy được theo phiên bản solc nhỏ).

**Hai phiên bản** (mục 2): ``7b02010`` là bản chính, dựng từ commit ``7b02010c…`` của ``smartdec/smartcheck``;
``npm-2.0.1`` là jar trong gói npm ``@smartdec/smartcheck@2.0.1`` (bộ luật SmartBugs dùng), chỉ để đối chiếu. Trước khi
chạy, sha256 của ``solidity-rules.xml`` trong jar phải trùng giá trị ghi ở mục 2; không trùng thì dừng.

SmartCheck theo GPL-3.0: repo chỉ gọi nó như chương trình ngoài, không chép mã hay tệp luật. Cách dựng jar và JDK 8
ghi ở ``docs/reproduce.md`` (mục X-08). Đường dẫn công cụ: ``--tools-dir`` hoặc biến môi trường
``SBPVD_SMARTCHECK_DIR`` (thư mục có ``smartcheck-7b02010.jar``, ``smartcheck-npm-2.0.1.jar`` và JDK 8 ở ``jdk8/``).

Phần đọc đầu ra (``parse_output``) và ánh xạ (``iter_predict``) không cần Java nên test được trên đầu ra ghi sẵn.

Dùng (trong ``implement/``)::

    python -m sbpvd.eval.smartcheck_baseline data/splits/test.jsonl --out runs/smartcheck-test \\
        --run-id smartcheck-test --version 7b02010
    python -m sbpvd.eval.smartcheck_baseline data/splits/test.jsonl --out runs/smartcheck-npm-test \\
        --run-id smartcheck-npm-test --version npm-2.0.1

Lệnh này không tính chỉ số. Chỉ số trên test chỉ được tính trong ``sbpvd.scripts.run_full --x08``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator

from sbpvd.graph.validate import ROOT

B4_RULES = ("SOLIDITY_UNCHECKED_CALL",)
B4E_RULES = B4_RULES + ("SOLIDITY_CALL_WITHOUT_DATA", "SOLIDITY_SEND")
METHOD_RULES = {"b4": B4_RULES, "b4e": B4E_RULES}
VERSIONS = {
    "7b02010": {"jar": "smartcheck-7b02010.jar",
                "label": "smartdec/smartcheck commit 7b02010c4b4de20297c6daff5490dd374a796d55 (bản cuối trên GitHub)",
                "rules_sha256": "e22b741811eba41f2fec45d64cc759a577412d0c19e7bbf4926ddc463f47bb1f"},
    "npm-2.0.1": {"jar": "smartcheck-npm-2.0.1.jar",
                  "label": "@smartdec/smartcheck@2.0.1 (gói npm, bộ luật SmartBugs dùng)",
                  "rules_sha256": "f45f0da9cdc1b270a462ec1a76a7efeaec761f71ee166da81df34d5538d7f6a9"},
}
DEFAULT_TIMEOUT = 120.0
RULES_MEMBER = "solidity-rules.xml"
SYNTAX_ERROR = re.compile(r"\bline \d+:\d+ (?:mismatched input|no viable alternative|extraneous input|missing |"
                          r"token recognition error)")
FIELD = re.compile(r"(ruleId|patternId|severity|line|column)\s*:\s*(.*?)\s*$")
TABLE_ROW = re.compile(r"^\s+(\d+):(\d+)\s+severity:(\d+)\s+(?:.*?\s+)?(SOLIDITY_[A-Z0-9_]+?)_([A-Za-z0-9]+)\s*$")
HEADER = re.compile(r"^(?:.*[\\/])?([0-9a-f]{64})\.sol\s*$")
BATCH_SIZE = {"7b02010": 100, "npm-2.0.1": 1}   # npm: từng tệp, để gán lỗi cú pháp (stderr) đúng tệp
SYNTAX_REPORTED = {"7b02010": False, "npm-2.0.1": True}

Runner = Callable[[dict[str, bytes]], dict[str, "SmartCheckOutput | SmartCheckFailure"]]
"""{sha256: nội dung .sol} của một lô → {sha256: kết quả hoặc lỗi của SmartCheck trên tệp đó}."""


class SmartCheckFailure(RuntimeError):
    """SmartCheck không phân tích được một tệp: mã thoát khác 0, quá thời gian, hoặc lỗi cú pháp ANTLR."""

    def __init__(self, kind: str, message: str):
        super().__init__(f"{kind}: {message}")
        self.kind = kind
        self.message = message


@dataclass(frozen=True)
class SmartCheckOutput:
    findings: tuple[dict, ...]   # mỗi cảnh báo: rule_id, pattern_id, severity, line, column


# ---------------------------------------------------------------------------
# Đọc đầu ra
# ---------------------------------------------------------------------------

def syntax_errors(text: str) -> list[str]:
    """Các dòng báo lỗi cú pháp của ANTLR (``line 3:4 mismatched input …``)."""
    return [ln.strip() for ln in text.splitlines() if SYNTAX_ERROR.search(ln)]


def parse_output(text: str) -> list[dict]:
    """Cảnh báo trong đầu ra của SmartCheck trên một tệp, cho cả hai định dạng: dòng bảng của ``7b02010`` và khối
    ``ruleId:``/``patternId:``/``severity:``/``line:``/``column:`` của npm 2.0.1 (cách đọc khối giống
    ``tools/smartcheck/parser.py`` của SmartBugs; khối đầu của npm dính sau URI của tệp luật nên tìm ``ruleId:`` ở bất
    kỳ đâu trong dòng)."""
    out: list[dict] = []
    cur: dict | None = None
    for ln in text.splitlines():
        row = TABLE_ROW.match(ln)
        if row:
            line, col, sev, rule, pattern = row.groups()
            out.append({"rule_id": rule, "pattern_id": pattern, "severity": int(sev), "line": int(line),
                        "column": int(col)})
            continue
        m = FIELD.search(ln) if "ruleId:" in ln else FIELD.match(ln.strip())
        if not m:
            continue
        key, value = m.groups()
        if key == "ruleId":
            if cur is not None:
                out.append(cur)
            cur = {"rule_id": value, "pattern_id": None, "severity": None, "line": None, "column": None}
        elif cur is not None:
            name = {"patternId": "pattern_id"}.get(key, key)
            cur[name] = int(value) if name in ("severity", "line", "column") and value.lstrip("-").isdigit() else value
    if cur is not None:
        out.append(cur)
    return [f for f in out if isinstance(f["line"], int)]


def check_output(returncode: int, stdout: str, stderr: str) -> SmartCheckOutput:
    """Áp quy tắc lỗi của mục 5 lên một lần chạy trên một tệp; trả về cảnh báo nếu tệp chạy được."""
    if returncode != 0:
        lines = [ln for ln in (stderr or stdout).strip().splitlines() if ln.strip()]
        raise SmartCheckFailure("exit", f"mã thoát {returncode}: {(lines[-1] if lines else '')[:300]}")
    errs = syntax_errors(stdout + "\n" + stderr)
    if errs:
        raise SmartCheckFailure("syntax", f"{len(errs)} lỗi cú pháp ANTLR, đầu tiên: {errs[0][:300]}")
    return SmartCheckOutput(tuple(parse_output(stdout)))


def split_by_file(stdout: str) -> dict[str, str]:
    """Tách đầu ra của một lần chạy trên cả thư mục thành {sha256 của tệp: phần đầu ra của tệp đó}. Tệp ``7b02010``
    không in dòng đường dẫn nào là tệp không có cảnh báo."""
    parts: dict[str, list[str]] = {}
    cur: list[str] | None = None
    for ln in stdout.splitlines():
        m = HEADER.match(ln)
        if m:
            cur = parts.setdefault(m.group(1), [])
            continue
        if cur is not None:
            cur.append(ln)
    return {k: "\n".join(v) for k, v in parts.items()}


def hit_lines(findings: Iterable[dict], rules: Iterable[str]) -> set[int]:
    wanted = set(rules)
    return {f["line"] for f in findings if f["rule_id"] in wanted}


# ---------------------------------------------------------------------------
# Ánh xạ vào nút câu lệnh
# ---------------------------------------------------------------------------

def iter_predict(graphs: Iterable[dict], lines_of: Callable[[dict], set[int] | None], *, run_id: str, method: str
                 ) -> Iterator[dict]:
    """Dòng ``prediction-v2`` cho mọi nút câu lệnh của các đồ thị có tệp chứa hàm chạy được.

    ``lines_of(graph)`` trả về tập dòng có cảnh báo thuộc tập luật của ``method`` trong tệp chứa hàm của đồ thị, hoặc
    ``None`` nếu tệp đó làm SmartCheck lỗi (đồ thị bị loại khỏi phép so)."""
    if method not in METHOD_RULES:
        raise ValueError(f"method {method!r} không thuộc {sorted(METHOD_RULES)}")
    for g in graphs:
        lines = lines_of(g)
        if lines is None:
            continue
        for n in g["nodes"]:
            if n["virtual"]:
                continue
            span = n["span"]
            hit = int(any(line in lines for line in range(span["start_line"], span["end_line"] + 1)))
            yield {"schema_version": "prediction-v2", "run_id": run_id, "method": method, "seed": None,
                   "graph_id": g["graph_id"], "node_id": n["id"], "file_path": g["file_path"],
                   "contract": g["contract"], "span": span, "score": float(hit), "pred": hit, "threshold": 0.5}


# ---------------------------------------------------------------------------
# Chạy SmartCheck
# ---------------------------------------------------------------------------

def rules_sha256(jar: Path) -> tuple[str, list[str]]:
    """(sha256 của ``solidity-rules.xml`` trong jar, các ``RuleId`` của tệp luật đó, theo thứ tự xuất hiện)."""
    with zipfile.ZipFile(jar) as z:
        names = [n for n in z.namelist() if n.rsplit("/", 1)[-1] == RULES_MEMBER]
        if len(names) != 1:
            raise SmartCheckFailure("setup", f"{jar.name}: cần đúng một {RULES_MEMBER}, thấy {len(names)}")
        data = z.read(names[0])
    ids = list(dict.fromkeys(re.findall(rb"<RuleId>\s*([A-Z0-9_]+)\s*</RuleId>", data)))
    return hashlib.sha256(data).hexdigest(), [i.decode("ascii") for i in ids]


def find_java(tools_dir: Path) -> Path:
    exe = "java.exe" if os.name == "nt" else "java"
    for cand in sorted((tools_dir / "jdk8").glob(f"**/bin/{exe}")):
        return cand
    raise SmartCheckFailure("setup", f"không thấy JDK 8 ở {tools_dir / 'jdk8'} (xem docs/reproduce.md, mục X-08)")


def java_version(java: Path) -> str:
    proc = subprocess.run([str(java), "-version"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    first = (proc.stderr or proc.stdout).strip().splitlines()
    return first[0] if first else "?"


def _kill_tree(proc: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.kill()


def command(java: Path, jar: Path, target: Path) -> list[str]:
    """Lệnh chạy SmartCheck trên một tệp (``-p``, như lệnh ``smartcheck -p`` của gói npm mà SmartBugs gọi)."""
    return [str(java), "-Dfile.encoding=UTF-8", "-jar", str(jar), "-p", str(target)]


def _run(cmd: list[str], cwd: str, timeout: float) -> tuple[int, str, str]:
    proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                            errors="replace")
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        proc.communicate()
        raise SmartCheckFailure("timeout", f"quá {timeout:g} giây") from None
    return proc.returncode, out, err


def run_smartcheck(contents: dict[str, bytes], *, java: Path, jar: Path, timeout: float = DEFAULT_TIMEOUT,
                   tmp_dir: str | Path | None = None) -> dict[str, "SmartCheckOutput | SmartCheckFailure"]:
    """Chạy SmartCheck trên một lô tệp ``{sha256: nội dung}``, mỗi tệp ghi thành ``<sha256>.sol`` trong một thư mục
    tạm. Một tệp: chạy ``-p <tệp>``. Nhiều tệp: chạy ``-p <thư mục>`` một lần, giới hạn ``timeout + 2 giây × số tệp``;
    lô quá thời gian hoặc thoát mã khác 0 thì chạy lại từng tệp với giới hạn ``timeout``."""
    with tempfile.TemporaryDirectory(prefix="b4-", dir=tmp_dir) as tmp:
        for digest, data in contents.items():
            (Path(tmp) / f"{digest}.sol").write_bytes(data)
        if len(contents) == 1:
            (digest,) = contents
            try:
                return {digest: check_output(*_run(command(java, jar, Path(tmp) / f"{digest}.sol"), tmp, timeout))}
            except SmartCheckFailure as exc:
                return {digest: exc}
        try:
            code, out, err = _run(command(java, jar, Path(tmp)), tmp, timeout + 2.0 * len(contents))
        except SmartCheckFailure:
            code, out, err = -1, "", ""
        if code != 0:
            res: dict[str, Any] = {}
            for digest in contents:
                try:
                    res[digest] = check_output(*_run(command(java, jar, Path(tmp) / f"{digest}.sol"), tmp, timeout))
                except SmartCheckFailure as exc:
                    res[digest] = exc
            return res
        parts = split_by_file(out)
        unknown = set(parts) - set(contents)
        if unknown:
            raise SmartCheckFailure("parse", f"đầu ra có tệp lạ {sorted(unknown)[:2]}")
        return {digest: SmartCheckOutput(tuple(parse_output(parts.get(digest, "")))) for digest in contents}


# ---------------------------------------------------------------------------
# Chạy trên nhiều đồ thị
# ---------------------------------------------------------------------------

def solc_minor(version: str) -> str:
    return ".".join(version.split(".")[:2])


@dataclass
class Source:
    """Một tệp chứa hàm (theo sha256 nội dung): các đồ thị có hàm trong nó."""
    digest: str
    path: Path
    graphs: int = 0
    solc: Counter = field(default_factory=Counter)


@dataclass
class BaselineResult:
    sources: dict[str, Source] = field(default_factory=dict)        # sha256 nội dung → tệp
    graph_source: dict[str, str] = field(default_factory=dict)      # graph_id → sha256 tệp chứa hàm
    outcomes: dict[str, Any] = field(default_factory=dict)          # sha256 → SmartCheckOutput | SmartCheckFailure
    resolve_failed: dict[str, str] = field(default_factory=dict)    # graph_id → lý do không tìm được tệp chứa hàm
    seconds: float = 0.0

    def lines_of(self, rules: Iterable[str]) -> Callable[[dict], set[int] | None]:
        rules = tuple(rules)

        def f(g: dict) -> set[int] | None:
            digest = self.graph_source.get(g["graph_id"])
            res = self.outcomes.get(digest) if digest else None
            return hit_lines(res.findings, rules) if isinstance(res, SmartCheckOutput) else None
        return f

    def failures(self) -> list[dict]:
        out = []
        for digest, res in sorted(self.outcomes.items()):
            if isinstance(res, SmartCheckFailure):
                src = self.sources[digest]
                out.append({"source": _rel(src.path), "sha256": digest, "graphs": src.graphs,
                            "solc_versions": dict(sorted(src.solc.items())), "kind": res.kind,
                            "error": res.message[:300]})
        return out


def _rel(p: Path) -> str:
    for a, b in ((Path(p), ROOT), (Path(p).resolve(), ROOT.resolve())):
        try:
            return a.relative_to(b).as_posix()
        except ValueError:
            pass
    return Path(p).as_posix()


def collect_sources(graphs: Iterable[dict], resolver=None) -> BaselineResult:
    """Tìm tệp chứa hàm của từng đồ thị và gom theo sha256 nội dung (tệp trùng nội dung chỉ chạy một lần)."""
    from sbpvd.eval.graph_source import SourceResolver

    resolver = resolver or SourceResolver()
    result = BaselineResult()
    digest_of_path: dict[Path, str] = {}
    for g in graphs:
        try:
            src = resolver(g)
        except Exception as exc:  # noqa: BLE001 - D-02 không dựng lại được đơn vị biên dịch: loại đồ thị, ghi lý do
            result.resolve_failed[g["graph_id"]] = f"{type(exc).__name__}: {str(exc)[:200]}"
            continue
        if src.path not in digest_of_path:
            digest_of_path[src.path] = hashlib.sha256(src.path.read_bytes()).hexdigest()
        digest = digest_of_path[src.path]
        s = result.sources.setdefault(digest, Source(digest, src.path))
        s.graphs += 1
        s.solc[g["solc_version"]] += 1
        result.graph_source[g["graph_id"]] = digest
    return result


def run(graphs: Iterable[dict], *, runner: Runner, cache_key: Callable[[str], str] | None = None,
        cache_dir: str | Path | None = None, workers: int = 1, batch_size: int = 1, resolver=None,
        progress: Callable[[int, int, int, float], None] | None = None) -> BaselineResult:
    """Chạy ``runner`` một lần cho mỗi nội dung tệp chứa hàm (theo lô ``batch_size`` tệp); lưu kết quả từng tệp vào
    ``cache_dir`` nếu có."""
    started = time.perf_counter()
    result = collect_sources(graphs, resolver)
    cache = Path(cache_dir) if cache_dir is not None else None
    todo = sorted(result.sources)

    def cache_path(digest: str) -> Path | None:
        if cache is None or cache_key is None:
            return None
        key = cache_key(digest)
        return cache / key[:2] / f"{key}.json"

    def from_cache(digest: str) -> Any:
        path = cache_path(digest)
        if path is None or not path.exists():
            return None
        rec = json.loads(path.read_text(encoding="utf-8"))
        return SmartCheckOutput(tuple(rec["findings"])) if rec["ok"] else SmartCheckFailure(rec["kind"], rec["error"])

    def save(digest: str, res: Any) -> None:
        path = cache_path(digest)
        if path is None:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        rec = ({"ok": True, "findings": list(res.findings)} if isinstance(res, SmartCheckOutput)
               else {"ok": False, "kind": res.kind, "error": res.message})
        tmp = path.with_name(path.name + f".{os.getpid()}.{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)

    done = failed = 0
    pending: list[str] = []
    for d in todo:
        res = from_cache(d)
        if res is None:
            pending.append(d)
        else:
            result.outcomes[d] = res
            done += 1
            failed += isinstance(res, SmartCheckFailure)
    batches = [pending[i:i + max(1, batch_size)] for i in range(0, len(pending), max(1, batch_size))]

    def attempt(batch: list[str]) -> dict[str, Any]:
        try:
            out = runner({d: result.sources[d].path.read_bytes() for d in batch})
        except SmartCheckFailure as exc:  # lỗi của cả lô (ví dụ đầu ra không đọc được): ghi cho từng tệp
            out = {d: exc for d in batch}
        for d in batch:
            save(d, out[d])
        return out

    def record(out: dict[str, Any]) -> None:
        nonlocal done, failed
        for d, res in out.items():
            result.outcomes[d] = res
            done += 1
            failed += isinstance(res, SmartCheckFailure)
        if progress is not None:
            progress(done, len(todo), failed, time.perf_counter() - started)

    if workers <= 1:
        for b in batches:
            record(attempt(b))
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for fut in as_completed([pool.submit(attempt, b) for b in batches]):
                record(fut.result())
    result.seconds = round(time.perf_counter() - started, 1)
    return result


def iter_graphs(paths: Iterable[str | Path]) -> Iterator[dict]:
    for p in paths:
        with open(p, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    yield json.loads(line)


def coverage(graphs: Iterable[dict], result: BaselineResult) -> dict[str, dict[str, int]]:
    """Số đồ thị và số tệp chứa hàm chạy được theo phiên bản solc nhỏ (mục 5)."""
    table: dict[str, dict[str, int]] = defaultdict(lambda: {"graphs": 0, "graphs_ok": 0})
    for g in graphs:
        row = table[solc_minor(g["solc_version"])]
        row["graphs"] += 1
        digest = result.graph_source.get(g["graph_id"])
        row["graphs_ok"] += int(digest is not None and isinstance(result.outcomes.get(digest), SmartCheckOutput))
    files: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "files_ok": 0})
    for digest, src in result.sources.items():
        for minor in {solc_minor(v) for v in src.solc}:
            files[minor]["files"] += 1
            files[minor]["files_ok"] += int(isinstance(result.outcomes.get(digest), SmartCheckOutput))
    return {m: {**table[m], **files.get(m, {"files": 0, "files_ok": 0})} for m in sorted(table)}


def write_outputs(paths: list[Path], result: BaselineResult, out: Path, *, run_id: str,
                  meta_extra: dict[str, Any]) -> dict[str, Any]:
    """Ghi ``predictions-b4.jsonl``, ``predictions-b4e.jsonl`` (qua validator ``prediction-v2``),
    ``failures.jsonl``, ``findings.jsonl``, ``meta.json``. Trả về ``meta``."""
    from sbpvd.eval.validate import validate_predictions_jsonl

    out.mkdir(parents=True, exist_ok=True)
    counts: dict[str, dict[str, int]] = {}
    for method, rules in METHOD_RULES.items():
        pred_path = out / f"predictions-{method}.jsonl"
        tmp = pred_path.with_name(pred_path.name + ".tmp")
        n_rows = flagged = expected = 0
        lines_of = result.lines_of(rules)
        try:
            with open(tmp, "w", encoding="utf-8", newline="\n") as f:
                for g in iter_graphs(paths):
                    if lines_of(g) is not None:
                        expected += sum(1 for n in g["nodes"] if not n["virtual"])
                    for row in iter_predict([g], lines_of, run_id=f"{run_id}-{method}", method=method):
                        f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
                        n_rows += 1
                        flagged += row["pred"]
            issues = validate_predictions_jsonl(tmp, None)
            if issues or n_rows != expected:
                raise ValueError(f"dự đoán {method} không hợp lệ: {n_rows} dòng / {expected} nút; "
                                 f"{[str(i) for i in issues[:3]]}")
            os.replace(tmp, pred_path)
        finally:
            if tmp.exists():
                tmp.unlink()
        counts[method] = {"predictions": n_rows, "flagged_nodes": flagged}
    failures = result.failures()
    with open(out / "failures.jsonl", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in failures)
        f.writelines(json.dumps({"graph_id": gid, "kind": "resolve", "error": why}, ensure_ascii=False) + "\n"
                     for gid, why in sorted(result.resolve_failed.items()))
    rule_counts: Counter = Counter()
    with open(out / "findings.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for digest, res in sorted(result.outcomes.items()):
            if isinstance(res, SmartCheckOutput):
                rule_counts.update(x["rule_id"] for x in res.findings)
                if res.findings:
                    f.write(json.dumps({"source": _rel(result.sources[digest].path), "sha256": digest,
                                        "findings": list(res.findings)}, ensure_ascii=False) + "\n")
    graphs = list(iter_graphs(paths))
    cov = coverage(graphs, result)
    ok_graphs = sum(v["graphs_ok"] for v in cov.values())
    ok_files = sum(isinstance(r, SmartCheckOutput) for r in result.outcomes.values())
    meta: dict[str, Any] = {
        "run_id": run_id, "methods": {m: {"run_id": f"{run_id}-{m}", "rules": list(r), **counts[m]}
                                      for m, r in METHOD_RULES.items()},
        "graphs": [Path(p).name for p in paths], "graph_count": len(graphs), "graphs_ok": ok_graphs,
        "graph_success_rate": round(ok_graphs / len(graphs), 4) if graphs else 0.0,
        "files": len(result.sources), "files_ok": ok_files,
        "success_rate": round(ok_files / len(result.sources), 4) if result.sources else 0.0,
        "graphs_resolve_failed": len(result.resolve_failed),
        "failure_kinds": dict(sorted(Counter(r["kind"] for r in failures).items())),
        "coverage_by_solc_minor": cov, "findings_by_rule": dict(sorted(rule_counts.items())),
        "seconds": result.seconds, **meta_extra}
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return meta


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Baseline B4, B4e: dự đoán của SmartCheck cho các đồ thị (X-08).")
    parser.add_argument("graphs", nargs="+", help="tệp .jsonl đồ thị (ví dụ data/splits/test.jsonl)")
    parser.add_argument("--out", required=True, help="thư mục ra, ví dụ runs/smartcheck-test")
    parser.add_argument("--run-id", required=True, help="tiền tố run_id; B4, B4e thêm đuôi -b4, -b4e")
    parser.add_argument("--version", choices=sorted(VERSIONS), default="7b02010",
                        help="7b02010: bản chính; npm-2.0.1: bản phụ (smartcheck-protocol.md mục 2)")
    parser.add_argument("--tools-dir", default=os.environ.get("SBPVD_SMARTCHECK_DIR", ""),
                        help="thư mục có các jar và JDK 8 (mặc định: biến môi trường SBPVD_SMARTCHECK_DIR)")
    parser.add_argument("--java", help="đường dẫn java của JDK 8 (mặc định: tìm trong <tools-dir>/jdk8)")
    parser.add_argument("--jar", help="đường dẫn jar (mặc định: <tools-dir>/<tên jar của phiên bản>)")
    parser.add_argument("--workers", type=int, default=max(1, min(4, (os.cpu_count() or 2) // 2)))
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="giây tối đa cho một tệp")
    parser.add_argument("--batch-size", type=int, default=0,
                        help="số tệp mỗi lần gọi SmartCheck (mặc định: 100 với 7b02010, 1 với npm-2.0.1)")
    parser.add_argument("--no-cache", action="store_true")
    args = parser.parse_args(argv)
    version = VERSIONS[args.version]
    tools = Path(args.tools_dir) if args.tools_dir else None
    try:
        if (args.java is None or args.jar is None) and tools is None:
            raise SmartCheckFailure("setup", "cần --tools-dir hoặc biến môi trường SBPVD_SMARTCHECK_DIR")
        java = Path(args.java) if args.java else find_java(tools)
        jar = Path(args.jar) if args.jar else tools / version["jar"]
        if not jar.is_file():
            raise SmartCheckFailure("setup", f"không thấy {jar}")
        rules_sha, rule_ids = rules_sha256(jar)
        if rules_sha != version["rules_sha256"]:
            raise SmartCheckFailure("setup", f"sha256 tệp luật trong {jar.name} là {rules_sha}, khác giá trị đã ghim "
                                             f"{version['rules_sha256']} (smartcheck-protocol.md mục 2, 7)")
    except SmartCheckFailure as exc:
        print(f"[LỖI] {exc.message}", file=sys.stderr)
        return 2
    jversion = java_version(java)
    resolve = lambda p: Path(p) if Path(p).is_absolute() else ROOT / p  # noqa: E731
    paths = [resolve(p) for p in args.graphs]
    out = resolve(args.out)
    jar_sha = hashlib.sha256(jar.read_bytes()).hexdigest()

    def runner(contents: dict[str, bytes]) -> dict[str, Any]:
        return run_smartcheck(contents, java=java, jar=jar, timeout=args.timeout)

    def cache_key(digest: str) -> str:
        payload = json.dumps([digest, args.version, rules_sha, jar_sha, args.timeout], separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    last = [0.0]

    def progress(done: int, total: int, failed: int, elapsed: float) -> None:
        if done == total or elapsed - last[0] >= 30:
            last[0] = elapsed
            eta = elapsed / done * (total - done) if done else 0
            print(f"  {done}/{total} tệp, {failed} lỗi, {elapsed / 60:.1f} phút, còn khoảng {eta / 60:.1f} phút",
                  flush=True)

    try:
        result = run(iter_graphs(paths), runner=runner, cache_key=cache_key,
                     cache_dir=None if args.no_cache else out / "cache", workers=args.workers,
                     batch_size=args.batch_size or BATCH_SIZE[args.version], progress=progress)
        meta = write_outputs(paths, result, out, run_id=args.run_id, meta_extra={
            "version": args.version, "version_label": version["label"], "jar": jar.name, "jar_sha256": jar_sha,
            "rules_sha256": rules_sha, "rule_ids": rule_ids, "rule_count": len(rule_ids), "java": jversion,
            "command": " ".join(command(Path("java"), Path(jar.name), Path("<tệp hoặc thư mục>"))),
            "timeout": args.timeout, "workers": args.workers,
            "batch_size": args.batch_size or BATCH_SIZE[args.version],
            "syntax_errors_reported": SYNTAX_REPORTED[args.version]})
    except (ValueError, OSError) as exc:
        print(f"[LỖI] {exc}", file=sys.stderr)
        return 1
    print(f"SmartCheck {args.version}: chạy được {meta['files_ok']}/{meta['files']} tệp chứa hàm, "
          f"{meta['graphs_ok']}/{meta['graph_count']} đồ thị; B4 báo {meta['methods']['b4']['flagged_nodes']} nút, "
          f"B4e báo {meta['methods']['b4e']['flagged_nodes']} nút → {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
