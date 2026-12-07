"""Baseline B1: Slither (việc E-03). Định nghĩa: đặc tả P-04 mục 3.2.

- Chạy các detector ``reentrancy-eth`` và ``reentrancy-no-eth`` của Slither trên từng tệp với **đúng** phiên bản solc
  của đồ thị. Bản mở rộng (chỉ báo cáo phụ) thêm ``reentrancy-benign`` và ``reentrancy-events``.
- Một nút câu lệnh có ``p(v) = 1`` nếu khoảng dòng ``span`` của nó giao với **dòng của lời gọi ra ngoài** trong một
  cảnh báo (phần tử ``node`` có ``underlying_type`` là ``external_calls``/``external_calls_sending_eth``), ngược lại 0.
- Tệp làm Slither lỗi được ghi lại và **loại khỏi phép so sánh** (không có dự đoán), kèm thông báo lỗi.
- Đầu ra: ``prediction-v1`` (P-04 mục 8.2), ``method = "b1"``, ``seed = null``, ``threshold = 0.5`` (danh nghĩa);
  cùng ``meta.json`` (phiên bản Slither, detector, tỷ lệ chạy được), ``failures.jsonl`` và ``alerts.jsonl``.

**Biên dịch đúng như G-04.** Slither không chạy thẳng trên ``file_path`` của đồ thị: tệp biến thể của D-04
(``data/variants/files/…``) import các tệp cùng dự án không nằm cạnh nó, còn tệp gốc có thể import kiểu
``@openzeppelin/…`` mà D-02 tìm theo tên tệp. Bộ chạy dựng lại đúng đơn vị biên dịch của D-02
(``resolve_unit``, kể cả ``overrides`` của biến thể) vào một thư mục tạm, rồi chạy Slither trên tệp chính của đơn vị
đó, trong một tiến trình con có giới hạn thời gian (``--timeout``). Cảnh báo ở tệp khác của đơn vị không được tính
cho ``file_path``.

**Chạy song song, chạy tiếp được.** ``--workers`` tiến trình con chạy cùng lúc. Kết quả từng tệp được lưu vào
``<out>/cache/`` theo khóa (tệp, sha256 nội dung, phiên bản solc, detector, phiên bản Slither); chạy lại thì dùng lại.
Lỗi do máy thiếu bộ nhớ không được lưu và được chạy lại một lần ở cuối, tuần tự.

Phần ánh xạ (``call_lines``, ``predict``) không cần Slither nên test được trên kết quả ghi sẵn; chỉ ``run_slither``
cần nhóm thư viện ``eval`` (``pip install -e ".[eval]"``).

Dùng (trong ``implement/``)::

    python -m sbpvd.eval.slither_baseline data/splits/test.jsonl --out runs/slither-test --run-id slither-test
    python -m sbpvd.eval.slither_baseline data/splits/test.jsonl --out runs/slither-test --run-id slither-test --workers 4

Lệnh này không tính chỉ số. Chỉ số của B1 trên test chỉ được tính trong ``sbpvd.scripts.run_full`` (P-04 mục 5.2),
trên các đồ thị có tệp Slither chạy được.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import logging
import os
import posixpath
import signal
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Iterable, Iterator

from sbpvd.graph.validate import ROOT

B1_CHECKS = ("reentrancy-eth", "reentrancy-no-eth")
EXTENDED_CHECKS = B1_CHECKS + ("reentrancy-benign", "reentrancy-events")
CALL_TYPES = frozenset({"external_calls", "external_calls_sending_eth"})
DEFAULT_TIMEOUT = 600.0
MARKER = "@@B1-RESULTS@@"
TRANSIENT = ("MemoryError", "WinError 1455", "paging file", "Cannot allocate memory")
OTHER_FILE = "unit:"   # tiền tố cho tệp khác trong đơn vị biên dịch: không bao giờ khớp file_path của đồ thị

Runner = Callable[[str, str, tuple[str, ...]], list[dict]]
"""(file_path tính từ implement/, phiên bản solc, các detector) → danh sách kết quả JSON của Slither."""


class SlitherFailure(RuntimeError):
    """Slither (hoặc crytic-compile, solc) không chạy được trên một tệp."""


def _same_file(reported: str, file_path: str) -> bool:
    a = reported.replace("\\", "/").lower()
    b = file_path.replace("\\", "/").lower()
    return a == b or a.endswith("/" + b) or b.endswith("/" + a)


def call_lines(results: Iterable[dict], file_path: str, checks: Iterable[str] = B1_CHECKS) -> set[int]:
    """Dòng (trong ``file_path``) của các lời gọi ra ngoài được nêu trong cảnh báo thuộc ``checks``."""
    wanted = set(checks)
    lines: set[int] = set()
    for r in results:
        if r.get("check") not in wanted:
            continue
        for e in r.get("elements", []):
            if e.get("type") != "node" or (e.get("additional_fields") or {}).get("underlying_type") not in CALL_TYPES:
                continue
            sm = e.get("source_mapping") or {}
            reported = sm.get("filename_relative") or sm.get("filename_absolute") or ""
            if _same_file(reported, file_path):
                lines.update(sm.get("lines") or [])
    return lines


def other_call_lines(results: Iterable[dict], checks: Iterable[str] = B1_CHECKS) -> dict[str, set[int]]:
    """{tên nguồn: dòng lời gọi} cho các tệp khác của đơn vị (tên ``unit:<tên nguồn>`` sau ``relabel``)."""
    results = list(results)
    names = {(e.get("source_mapping") or {}).get("filename_relative", "")[len(OTHER_FILE):]
             for r in results for e in r.get("elements", [])
             if ((e.get("source_mapping") or {}).get("filename_relative") or "").startswith(OTHER_FILE)}
    out = {name: call_lines(results, OTHER_FILE + name, checks) for name in sorted(names)}
    return {name: lines for name, lines in out.items() if lines}


def iter_predict(graphs: Iterable[dict], lines_by_file: dict[str, set[int]], *, run_id: str,
                 other_lines: dict[str, dict[str, set[int]]] | None = None, resolver=None) -> Iterator[dict]:
    """Dự đoán ``prediction-v1`` của B1 cho mọi nút câu lệnh của các đồ thị có tệp trong ``lines_by_file``.

    ``span`` của nút tính trên **tệp chứa hàm**, có thể là một tệp được import chứ không phải ``file_path``
    (``graph_source``). Khi đó nút được so với dòng lời gọi của đúng tệp đó (``other_lines[file_path][tên nguồn]``),
    không so với dòng của ``file_path``.

    Gọi không có ``other_lines`` và ``resolver`` (cách gọi cũ) thì coi mọi hàm nằm trong ``file_path``: chỉ đúng với
    đồ thị một tệp như fixture hay đồ thị giả. ``run`` và dòng lệnh luôn truyền ``other_lines`` nên luôn tìm tệp chứa hàm."""
    from sbpvd.eval.graph_source import SourceResolver

    resolve = other_lines is not None or resolver is not None
    resolver = resolver or (SourceResolver() if resolve else None)
    other_lines = other_lines or {}
    for g in graphs:
        if g["file_path"] not in lines_by_file:
            continue  # tệp làm Slither lỗi: loại khỏi phép so sánh
        src = resolver(g) if resolver is not None else None
        if src is None or src.is_main:
            lines = lines_by_file[g["file_path"]]
        else:
            lines = other_lines.get(g["file_path"], {}).get(src.name, set())
        for n in g["nodes"]:
            if n["virtual"]:
                continue
            span = n["span"]
            hit = int(any(line in lines for line in range(span["start_line"], span["end_line"] + 1)))
            yield {"run_id": run_id, "method": "b1", "seed": None, "graph_id": g["graph_id"], "node_id": n["id"],
                   "file_path": g["file_path"], "contract": g["contract"], "span": span,
                   "score": float(hit), "pred": hit, "threshold": 0.5}


def predict(graphs: Iterable[dict], lines_by_file: dict[str, set[int]], *, run_id: str,
            other_lines: dict[str, dict[str, set[int]]] | None = None, resolver=None) -> list[dict]:
    return list(iter_predict(graphs, lines_by_file, run_id=run_id, other_lines=other_lines, resolver=resolver))


# ---------------------------------------------------------------------------
# Dựng lại đơn vị biên dịch của D-02 và chạy Slither trong tiến trình con
# ---------------------------------------------------------------------------

def build_unit(file_path: str, base: Path = ROOT):
    """(``Unit`` của D-02, tên nguồn của ``file_path`` trong đơn vị): biên dịch y như ``compile_for_export`` (G-04)."""
    from sbpvd.data.sbp_strip import variant_for_path
    from sbpvd.solidity.compile import CompileError, resolve_unit

    variant = variant_for_path(file_path)
    try:
        if variant is not None:
            unit = resolve_unit(base / variant["unit_path"], overrides={variant["file"]: (base / file_path).read_bytes()})
            return unit, variant["file"]
        unit = resolve_unit(base / file_path)
        return unit, unit.main
    except CompileError as exc:
        raise SlitherFailure(f"D-02 không dựng được đơn vị biên dịch ({exc.kind}): {exc.message}") from None


def materialize(unit, dest: Path) -> Path:
    """Ghi mọi tệp của đơn vị vào ``dest`` theo tên nguồn; trả về thư mục gốc (tên ``../x`` vẫn nằm trong ``dest``)."""
    depth = 0
    for name in unit.sources:
        parts = PurePosixPath(posixpath.normpath(name)).parts
        if parts and parts[0] == "/":
            raise SlitherFailure(f"tên nguồn tuyệt đối {name!r}")
        depth = max(depth, sum(1 for p in parts if p == ".."))
    root = dest.joinpath(*(["r"] * depth)) if depth else dest
    for name, data in unit.sources.items():
        target = (root / posixpath.normpath(name)).resolve()
        if dest.resolve() not in target.parents:
            raise SlitherFailure(f"tên nguồn {name!r} ra ngoài thư mục tạm")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return root


def _kill_tree(proc: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            proc.kill()


def _call_one(root: Path, main: str, solc: str, checks: tuple[str, ...], timeout: float) -> list[dict]:
    cmd = [sys.executable, "-P", "-m", "sbpvd.eval.slither_baseline", "_one", main, "--solc", solc, "--checks", *checks]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    kwargs: dict[str, Any] = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else \
        {"start_new_session": True}
    proc = subprocess.Popen(cmd, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, text=True,
                            encoding="utf-8", errors="replace", **kwargs)
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        proc.communicate()
        raise SlitherFailure(f"timeout: Slither chạy quá {timeout:g} giây") from None
    for line in reversed(out.splitlines()):
        if line.startswith(MARKER):
            return json.loads(line[len(MARKER):])
    lines = [ln for ln in (err or out).strip().splitlines() if ln.strip()]
    tail = lines[-1] if lines else f"thoát mã {proc.returncode}, không có kết quả"
    raise SlitherFailure(tail[:300])


def relabel(results: list[dict], target: str, file_path: str) -> list[dict]:
    """Đổi tên tệp trong kết quả: tệp đích → ``file_path`` của đồ thị; tệp khác của đơn vị → ``unit:<tên nguồn>``."""
    want = posixpath.normpath(target)
    for r in results:
        for e in r.get("elements", []):
            sm = e.get("source_mapping") or {}
            name = posixpath.normpath((sm.get("filename_relative") or "").replace("\\", "/"))
            sm["filename_relative"] = file_path if name == want else OTHER_FILE + name
    return results


def solc_path(version: str) -> str:
    from sbpvd.solidity.compile import SolcNotInstalled, solc_executable

    try:
        return str(solc_executable(version))
    except SolcNotInstalled:
        raise SlitherFailure(f"chưa cài solc {version}: python -m sbpvd.solidity.compile batch --install") from None


def run_slither(file_path: str, version: str, checks: tuple[str, ...], *, timeout: float = DEFAULT_TIMEOUT,
                tmp_dir: str | Path | None = None) -> list[dict]:
    """Chạy Slither trên đúng đơn vị biên dịch mà G-04 dùng cho ``file_path`` (cần nhóm ``eval``)."""
    unit, target = build_unit(file_path)
    solc = solc_path(version)
    with tempfile.TemporaryDirectory(prefix="b1-", dir=tmp_dir) as tmp:
        root = materialize(unit, Path(tmp))
        results = _call_one(root, unit.main, solc, tuple(checks), timeout)
    return relabel(results, target, file_path)


def _trim(r: dict) -> dict:
    """Chỉ giữ các trường cần cho ánh xạ và cho việc kiểm tra tay."""
    elements = []
    for e in r.get("elements", []):
        sm = e.get("source_mapping") or {}
        elements.append({"type": e.get("type"), "name": e.get("name"),
                         "additional_fields": {"underlying_type": (e.get("additional_fields") or {}).get("underlying_type")},
                         "source_mapping": {"filename_relative": sm.get("filename_relative"), "lines": sm.get("lines")}})
    return {"check": r.get("check"), "impact": r.get("impact"), "confidence": r.get("confidence"),
            "description": (r.get("description") or "").strip()[:600], "elements": elements}


def _one(argv: list[str]) -> int:
    """Tiến trình con: chạy Slither trên ``main`` (tính từ thư mục hiện tại), in kết quả rút gọn sau ``MARKER``."""
    p = argparse.ArgumentParser(prog="slither_baseline _one")
    p.add_argument("main")
    p.add_argument("--solc", required=True)
    p.add_argument("--checks", nargs="+", required=True)
    args = p.parse_args(argv)
    from slither import Slither
    from slither.detectors.reentrancy.reentrancy_benign import ReentrancyBenign
    from slither.detectors.reentrancy.reentrancy_eth import ReentrancyEth
    from slither.detectors.reentrancy.reentrancy_events import ReentrancyEvent
    from slither.detectors.reentrancy.reentrancy_read_before_write import ReentrancyReadBeforeWritten

    detectors = {"reentrancy-eth": ReentrancyEth, "reentrancy-no-eth": ReentrancyReadBeforeWritten,
                 "reentrancy-benign": ReentrancyBenign, "reentrancy-events": ReentrancyEvent}
    logging.disable(logging.CRITICAL)
    try:
        sl = Slither(args.main, solc=args.solc)
        for check in args.checks:
            sl.register_detector(detectors[check])
        n_contracts = len(sl.contracts)
        results = [_trim(r) for per_detector in sl.run_detectors() for r in per_detector]
    except Exception as exc:  # noqa: BLE001 - báo lỗi cho tiến trình cha bằng dòng cuối của stderr
        msg = str(exc).strip().splitlines()
        print(f"{type(exc).__name__}: {msg[0] if msg else ''}"[:300], file=sys.stderr)
        return 1
    if n_contracts == 0:
        print("NoContracts: Slither không đọc được hợp đồng nào trong đơn vị biên dịch", file=sys.stderr)
        return 1
    print(MARKER + json.dumps(results, ensure_ascii=False))
    return 0


# ---------------------------------------------------------------------------
# Chạy trên nhiều tệp
# ---------------------------------------------------------------------------

@dataclass
class BaselineResult:
    predictions: list[dict] = field(default_factory=list)
    failures: list[dict] = field(default_factory=list)
    files: int = 0
    lines_by_file: dict[str, set[int]] = field(default_factory=dict)
    other_lines: dict[str, dict[str, set[int]]] = field(default_factory=dict)   # file_path → {tệp khác: dòng}
    alerts: list[dict] = field(default_factory=list)
    seconds: float = 0.0

    @property
    def success_rate(self) -> float:
        return 1 - len(self.failures) / self.files if self.files else 0.0


def slither_version() -> str:
    import importlib.metadata as md

    return md.version("slither-analyzer")


def _cache_key(file_path: str, version: str, checks: tuple[str, ...], tool: str) -> str:
    digest = hashlib.sha256((ROOT / file_path).read_bytes()).hexdigest() if (ROOT / file_path).is_file() else "-"
    payload = json.dumps([file_path, digest, version, sorted(checks), tool], separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _alerts(results: list[dict], file_path: str, checks: Iterable[str]) -> list[dict]:
    """Cảnh báo có ít nhất một dòng lời gọi trong ``file_path`` (dùng cho việc kiểm tra tay)."""
    out = []
    for r in results:
        lines = call_lines([r], file_path, checks)
        if lines:
            out.append({"file_path": file_path, "check": r.get("check"), "call_lines": sorted(lines),
                        "description": (r.get("description") or "")[:600]})
    return out


def run(graphs: Iterable[dict], *, run_id: str, checks: tuple[str, ...] = B1_CHECKS, runner: Runner | None = None,
        workers: int = 1, cache_dir: str | Path | None = None, retry_failed: bool = False, predict_rows: bool = True,
        progress: Callable[[int, int, int, float], None] | None = None) -> BaselineResult:
    """Chạy Slither một lần cho mỗi (tệp, phiên bản), ánh xạ cảnh báo về nút, ghi tệp lỗi.

    ``runner`` mặc định là ``run_slither`` (tiến trình con, có timeout). ``workers`` > 1 chạy song song.
    ``cache_dir``: lưu và dùng lại kết quả từng tệp. ``predict_rows=False``: không giữ dự đoán trong bộ nhớ
    (lệnh dòng lệnh ghi dự đoán theo luồng)."""
    started = time.perf_counter()
    graphs = list(graphs) if predict_rows else graphs
    by_file: dict[tuple[str, str], int] = defaultdict(int)
    for g in graphs:
        by_file[(g["file_path"], g["solc_version"])] += 1
    tasks = sorted(by_file)
    result = BaselineResult(files=len(tasks))
    run_one = runner or run_slither
    cache = Path(cache_dir) if cache_dir is not None else None
    tool = slither_version() if cache is not None else ""

    def attempt(task: tuple[str, str]) -> tuple[tuple[str, str], bool, Any, bool]:
        file_path, version = task
        path = None
        if cache is not None:
            key = _cache_key(file_path, version, checks, tool)
            path = cache / key[:2] / f"{key}.json"
            if path.exists():
                rec = json.loads(path.read_text(encoding="utf-8"))
                if rec["ok"] or not retry_failed:
                    return task, rec["ok"], rec["results"] if rec["ok"] else rec["error"], False
        try:
            res = run_one(file_path, version, checks)
            ok, payload = True, res
        except Exception as exc:  # noqa: BLE001 - Slither hoặc crytic-compile không chạy được trên tệp này
            msg = str(exc).strip().splitlines()
            ok, payload = False, f"{type(exc).__name__}: {msg[0] if msg else ''}"
        transient = not ok and any(t in payload for t in TRANSIENT)
        if path is not None and not transient:
            path.parent.mkdir(parents=True, exist_ok=True)
            rec = {"ok": ok, "file_path": file_path, "solc_version": version, "checks": list(checks),
                   "slither_version": tool, ("results" if ok else "error"): payload}
            tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, path)
        return task, ok, payload, transient

    outcomes: dict[tuple[str, str], tuple[bool, Any]] = {}
    transient: list[tuple[str, str]] = []
    done = failed = 0

    def record(item: tuple[tuple[str, str], bool, Any, bool]) -> None:
        nonlocal done, failed
        task, ok, payload, is_transient = item
        done += 1
        if is_transient:
            transient.append(task)
        else:
            outcomes[task] = (ok, payload)
            failed += not ok
        if progress is not None:
            progress(done, len(tasks), failed, time.perf_counter() - started)

    if workers <= 1:
        for task in tasks:
            record(attempt(task))
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for fut in as_completed([pool.submit(attempt, t) for t in tasks]):
                record(fut.result())
    for task in transient:  # thiếu bộ nhớ khi chạy song song: chạy lại một lần, tuần tự
        item = attempt(task)
        outcomes[task] = (item[1], item[2])
    for (file_path, version) in tasks:
        ok, payload = outcomes[(file_path, version)]
        if ok:
            result.lines_by_file[file_path] = call_lines(payload, file_path, checks)
            if other := other_call_lines(payload, checks):
                result.other_lines[file_path] = other
            result.alerts.extend(_alerts(payload, file_path, checks))
        else:
            result.failures.append({"file_path": file_path, "solc_version": version, "error": payload})
    if predict_rows:
        result.predictions = predict(graphs, result.lines_by_file, run_id=run_id, other_lines=result.other_lines)
    result.seconds = round(time.perf_counter() - started, 1)
    return result


def iter_graphs(paths: Iterable[str | Path]) -> Iterator[dict]:
    for p in paths:
        with open(p, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    yield json.loads(line)


def _slim(paths: list[Path]) -> list[dict]:
    """Chỉ (file_path, solc_version) của từng đồ thị: đủ để lập danh sách việc mà không giữ cả đồ thị."""
    return [{"file_path": g["file_path"], "solc_version": g["solc_version"]} for g in iter_graphs(paths)]


def failure_kind(error: str) -> str:
    """Loại lỗi để thống kê: ``timeout``, ``InvalidCompilation``, ``SlitherFailure``…"""
    return error.removeprefix("SlitherFailure: ").split(":", 1)[0].strip()[:60]


def write_outputs(paths: list[Path], result: BaselineResult, out: Path, *, run_id: str, checks: tuple[str, ...],
                  meta_extra: dict[str, Any]) -> dict[str, Any]:
    """Ghi ``predictions.jsonl`` (qua validator ``prediction-v1``), ``failures.jsonl``, ``alerts.jsonl``,
    ``meta.json``. Trả về ``meta``."""
    from sbpvd.eval.validate import validate_predictions_jsonl

    out.mkdir(parents=True, exist_ok=True)
    pred_path = out / "predictions.jsonl"
    tmp = pred_path.with_name(pred_path.name + ".tmp")
    from sbpvd.eval.graph_source import SourceResolver

    resolver = SourceResolver()
    n_rows = flagged = expected = imported = 0
    contracts_all: set[tuple[str, str]] = set()
    contracts_ok: set[tuple[str, str]] = set()
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            for g in iter_graphs(paths):
                contracts_all.add((g["file_path"], g["contract"]))
                if g["file_path"] in result.lines_by_file:
                    contracts_ok.add((g["file_path"], g["contract"]))
                    expected += sum(1 for n in g["nodes"] if not n["virtual"])
                    imported += not resolver(g).is_main
                for row in iter_predict([g], result.lines_by_file, run_id=run_id, other_lines=result.other_lines,
                                        resolver=resolver):
                    f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
                    n_rows += 1
                    flagged += row["pred"]
        issues = validate_predictions_jsonl(tmp, None)
        if issues or n_rows != expected:
            raise ValueError(f"dự đoán B1 không hợp lệ: {n_rows} dòng / {expected} nút; {[str(i) for i in issues[:3]]}")
        os.replace(tmp, pred_path)
    finally:
        if tmp.exists():
            tmp.unlink()
    with open(out / "failures.jsonl", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in result.failures)
    with open(out / "alerts.jsonl", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in result.alerts)
    kinds = Counter(failure_kind(r["error"]) for r in result.failures)
    meta: dict[str, Any] = {
        "run_id": run_id, "method": "b1", "checks": list(checks), "graphs": [Path(p).name for p in paths],
        "files": result.files, "failed_files": len(result.failures), "success_rate": round(result.success_rate, 4),
        "contracts": len(contracts_all), "contracts_ok": len(contracts_ok),
        "contract_success_rate": round(len(contracts_ok) / len(contracts_all), 4) if contracts_all else 0.0,
        "predictions": n_rows, "flagged_nodes": flagged, "alerts": len(result.alerts),
        "graphs_in_imported_file": imported,
        "failure_kinds": dict(sorted(kinds.items())), "seconds": result.seconds, **meta_extra}
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return meta


def main(argv: list[str] | None = None) -> int:
    if argv and argv[0] == "_one":
        return _one(argv[1:])
    if argv is None and len(sys.argv) > 1 and sys.argv[1] == "_one":
        return _one(sys.argv[2:])
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Baseline B1: dự đoán của Slither cho các đồ thị graph-v1 (E-03).")
    parser.add_argument("graphs", nargs="+", help="tệp .jsonl đồ thị (ví dụ data/splits/test.jsonl)")
    parser.add_argument("--out", required=True, help="thư mục ra, ví dụ runs/slither-test")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--extended", action="store_true", help="thêm reentrancy-benign, reentrancy-events (báo cáo phụ)")
    parser.add_argument("--workers", type=int, default=max(1, min(4, (os.cpu_count() or 2) // 4)),
                        help="số tiến trình Slither chạy cùng lúc (0 hoặc 1: tuần tự)")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="giây tối đa cho một tệp")
    parser.add_argument("--retry-failed", action="store_true", help="chạy lại các tệp đã lỗi trong cache")
    parser.add_argument("--no-cache", action="store_true")
    args = parser.parse_args(argv)
    try:
        version = slither_version()
    except Exception:
        print("Chưa cài Slither. Chạy: pip install -e \".[eval]\"", file=sys.stderr)
        return 2
    resolve = lambda p: Path(p) if Path(p).is_absolute() else ROOT / p  # noqa: E731
    paths = [resolve(p) for p in args.graphs]
    out = resolve(args.out)
    checks = EXTENDED_CHECKS if args.extended else B1_CHECKS

    def progress(done: int, total: int, failed: int, elapsed: float) -> None:
        if done == total or done % 25 == 0:
            eta = elapsed / done * (total - done) if done else 0
            print(f"  {done}/{total} tệp, {failed} lỗi, {elapsed / 60:.1f} phút, còn khoảng {eta / 60:.1f} phút",
                  flush=True)

    runner: Runner = run_slither
    if getattr(runner, "__name__", "") == "run_slither" and runner.__module__ == __name__:  # test có thể thay hàm này
        runner = functools.partial(run_slither, timeout=args.timeout)
    try:
        result = run(_slim(paths), run_id=args.run_id, checks=checks, runner=runner, workers=args.workers,
                     cache_dir=None if args.no_cache else out / "cache", retry_failed=args.retry_failed,
                     predict_rows=False, progress=progress)
        meta = write_outputs(paths, result, out, run_id=args.run_id, checks=checks,
                             meta_extra={"slither_version": version, "timeout": args.timeout,
                                         "workers": args.workers})
    except (ValueError, OSError) as exc:
        print(f"[LỖI] {exc}", file=sys.stderr)
        return 1
    print(f"Slither {version}: chạy được {result.files - len(result.failures)}/{result.files} tệp "
          f"({meta['contracts_ok']}/{meta['contracts']} hợp đồng); {meta['predictions']} dự đoán, "
          f"{meta['flagged_nodes']} nút bị báo → {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
