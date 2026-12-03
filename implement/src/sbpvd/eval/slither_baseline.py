"""Baseline B1: Slither (việc E-03). Định nghĩa: đặc tả P-04 mục 3.2.

- Chạy các detector ``reentrancy-eth`` và ``reentrancy-no-eth`` của Slither trên từng tệp với **đúng** phiên bản solc
  của đồ thị. Bản mở rộng (chỉ báo cáo phụ) thêm ``reentrancy-benign`` và ``reentrancy-events``.
- Một nút câu lệnh có ``p(v) = 1`` nếu khoảng dòng ``span`` của nó giao với **dòng của lời gọi ra ngoài** trong một
  cảnh báo (phần tử ``node`` có ``underlying_type`` là ``external_calls``/``external_calls_sending_eth``), ngược lại 0.
- Tệp làm Slither lỗi được ghi lại và **loại khỏi phép so sánh** (không có dự đoán), kèm thông báo lỗi.
- Đầu ra: ``prediction-v1`` (P-04 mục 8.2), ``method = "b1"``, ``seed = null``, ``threshold = 0.5`` (danh nghĩa);
  cùng ``meta.json`` (phiên bản Slither, detector) và ``failures.jsonl``.

Phần ánh xạ (``call_lines``, ``predict``) không cần Slither nên test được trên kết quả ghi sẵn; chỉ ``run_slither``
cần nhóm thư viện ``eval`` (``pip install -e ".[eval]"``).

Dùng::

    python -m sbpvd.eval.slither_baseline data/graphs/test.jsonl --out runs/slither-test --run-id slither-test
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

from sbpvd.graph.validate import ROOT

B1_CHECKS = ("reentrancy-eth", "reentrancy-no-eth")
EXTENDED_CHECKS = B1_CHECKS + ("reentrancy-benign", "reentrancy-events")
CALL_TYPES = frozenset({"external_calls", "external_calls_sending_eth"})

Runner = Callable[[str, str, tuple[str, ...]], list[dict]]
"""(file_path tính từ implement/, phiên bản solc, các detector) → danh sách kết quả JSON của Slither."""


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


def predict(graphs: Iterable[dict], lines_by_file: dict[str, set[int]], *, run_id: str) -> list[dict]:
    """Dự đoán ``prediction-v1`` của B1 cho mọi nút câu lệnh của các đồ thị có tệp trong ``lines_by_file``."""
    rows = []
    for g in graphs:
        if g["file_path"] not in lines_by_file:
            continue  # tệp làm Slither lỗi: loại khỏi phép so sánh
        lines = lines_by_file[g["file_path"]]
        for n in g["nodes"]:
            if n["virtual"]:
                continue
            span = n["span"]
            hit = int(any(line in lines for line in range(span["start_line"], span["end_line"] + 1)))
            rows.append({"run_id": run_id, "method": "b1", "seed": None, "graph_id": g["graph_id"], "node_id": n["id"],
                         "file_path": g["file_path"], "contract": g["contract"], "span": span,
                         "score": float(hit), "pred": hit, "threshold": 0.5})
    return rows


def run_slither(file_path: str, version: str, checks: tuple[str, ...]) -> list[dict]:
    """Chạy Slither trên một tệp bằng đúng phiên bản solc đã cài qua ``solcx`` (cần nhóm ``eval``)."""
    import solcx
    from slither import Slither
    from slither.detectors.reentrancy.reentrancy_benign import ReentrancyBenign
    from slither.detectors.reentrancy.reentrancy_eth import ReentrancyEth
    from slither.detectors.reentrancy.reentrancy_events import ReentrancyEvent
    from slither.detectors.reentrancy.reentrancy_read_before_write import ReentrancyReadBeforeWritten

    detectors = {"reentrancy-eth": ReentrancyEth, "reentrancy-no-eth": ReentrancyReadBeforeWritten,
                 "reentrancy-benign": ReentrancyBenign, "reentrancy-events": ReentrancyEvent}
    logging.disable(logging.CRITICAL)
    sl = Slither(os.path.relpath(ROOT / file_path), solc=str(solcx.install.get_executable(version)))
    for check in checks:
        sl.register_detector(detectors[check])
    return [r for per_detector in sl.run_detectors() for r in per_detector]


@dataclass
class BaselineResult:
    predictions: list[dict] = field(default_factory=list)
    failures: list[dict] = field(default_factory=list)
    files: int = 0

    @property
    def success_rate(self) -> float:
        return 1 - len(self.failures) / self.files if self.files else 0.0


def run(graphs: list[dict], *, run_id: str, checks: tuple[str, ...] = B1_CHECKS,
        runner: Runner | None = None) -> BaselineResult:
    """Chạy Slither một lần cho mỗi (tệp, phiên bản), ánh xạ cảnh báo về nút, ghi tệp lỗi."""
    runner = runner or run_slither
    by_file: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for g in graphs:
        by_file[(g["file_path"], g["solc_version"])].append(g)
    result = BaselineResult(files=len(by_file))
    lines_by_file: dict[str, set[int]] = {}
    for (file_path, version), _ in sorted(by_file.items()):
        try:
            results = runner(file_path, version, checks)
        except Exception as exc:  # Slither hoặc crytic-compile không chạy được trên tệp này
            msg = str(exc).strip().splitlines()
            result.failures.append({"file_path": file_path, "solc_version": version,
                                    "error": f"{type(exc).__name__}: {msg[0] if msg else ''}"})
            continue
        lines_by_file[file_path] = call_lines(results, file_path, checks)
    result.predictions = predict(graphs, lines_by_file, run_id=run_id)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Baseline B1: dự đoán của Slither cho các đồ thị graph-v1.")
    parser.add_argument("graphs", nargs="+", help="tệp .jsonl đồ thị (ví dụ của tập test)")
    parser.add_argument("--out", required=True, help="thư mục ra, ví dụ runs/slither-test")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--extended", action="store_true", help="thêm reentrancy-benign, reentrancy-events (báo cáo phụ)")
    args = parser.parse_args(argv)
    try:
        import importlib.metadata as md
        version = md.version("slither-analyzer")
    except Exception:
        print("Chưa cài Slither. Chạy: pip install -e \".[eval]\"", file=sys.stderr)
        return 2
    graphs = [json.loads(line) for p in args.graphs for line in Path(p).read_text(encoding="utf-8").splitlines() if line.strip()]
    checks = EXTENDED_CHECKS if args.extended else B1_CHECKS
    result = run(graphs, run_id=args.run_id, checks=checks)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "predictions.jsonl", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in result.predictions)
    with open(out / "failures.jsonl", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in result.failures)
    meta: dict[str, Any] = {"run_id": args.run_id, "method": "b1", "slither_version": version, "checks": list(checks),
                            "files": result.files, "failed_files": len(result.failures),
                            "success_rate": round(result.success_rate, 4)}
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Slither {version}: chạy được {result.files - len(result.failures)}/{result.files} tệp; "
          f"{len(result.predictions)} dự đoán, {sum(r['pred'] for r in result.predictions)} nút bị báo → {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
