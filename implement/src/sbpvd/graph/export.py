"""Xuất đồ thị cho mọi mẫu và ghép nhãn (việc G-04).

Với mỗi mẫu ``sample-v1`` (D-05): biên dịch tệp của mẫu bằng đúng ``solc_version`` (``compile_for_export`` của
D-02; tệp biến thể D-04 được biên dịch trong đơn vị gốc của nó) → nạp AST (G-01) → tìm hàm theo ``contract`` và
``function_src`` → nút câu lệnh (G-02) → CFG (G-03) → ghép nhãn và ``call_kind`` theo ``stmt_src`` (= ``src`` của
nút, P-02 mục 6.3) → kiểm tra ``graph-v1``. Mẫu không dựng được đồ thị được ghi vào ``skipped`` kèm lý do (không
im lặng bỏ):

==========================  =====================================================================
Lý do                       Khi nào
==========================  =====================================================================
``invalid_sample``          Mẫu không qua validator ``sample-v1``
``compile_failed``          Biên dịch hoặc nạp AST lỗi
``function_not_found``      Không có hàm ``contract`` với đúng ``function_src``
``no_body`` …               Lý do bỏ qua của G-02: ``no_body``, ``empty_body``, ``too_many_nodes``,
                            ``unsupported_construct``
``exit_unreachable``        CFG không đến được EXIT (đặc tả P-03 mục 3.3)
``label_mismatch``          ``stmt_src`` của nhãn hoặc của ``statement_calls`` không trùng ``src`` của nút nào
``invalid_graph``           Đồ thị không qua validator ``graph-v1`` (lỗi của G-02/G-03; mong đợi 0)
``internal_error``          Ngoại lệ không lường trước khi dựng đồ thị (lỗi mã; mong đợi 0)
==========================  =====================================================================

Bất biến kiểm tra cuối: tổng nhãn dương trong đồ thị = tổng nhãn dương trong mẫu − nhãn của mẫu bị bỏ.

Chạy trên dữ liệu thật (``data/samples`` khoảng 870 MB, 1,1 triệu mẫu):

- đọc mẫu theo luồng và gom các mẫu **liền nhau** cùng ``contract_uid`` thành một nhóm (D-05 ghi mẫu theo
  (nguồn, ``contract_uid``, ``sample_id``), nên mọi mẫu của một đơn vị biên dịch và các biến thể của nó nằm liền
  nhau); mỗi nhóm nạp AST một lần cho mỗi (tệp, phiên bản) rồi bỏ khi xong nhóm;
- chia nhóm cho nhiều tiến trình, nhận kết quả theo đúng thứ tự nhóm, nên tệp ra giống hệt nhau với mọi số
  tiến trình;
- thống kê tính dần bằng histogram, không giữ đồ thị trong RAM.

Tệp ra trong ``--out`` (mặc định ``data/graphs``):

- ``<tên tệp mẫu>.jsonl``: đồ thị ``graph-v1``, cùng thứ tự với mẫu (ví dụ ``sbp_dataset.jsonl``,
  ``smartbugs_wild.jsonl``). ``data/graphs/*.jsonl`` chỉ gồm đồ thị;
- ``meta/skipped.jsonl``: mỗi mẫu bị bỏ một dòng (``sample_id``, ``reason``, ``detail``, ``positives``…);
- ``meta/stats.json``: thống kê (cũng là nguồn của ``docs/reports/graph-stats.md``).

Dùng (trong ``implement/``)::

    python -m sbpvd.graph.export run --workers 8 --report docs/reports/graph-stats.md   # mặc định data/samples/*.jsonl
    python -m sbpvd.graph.export check --workers 8      # đọc lại tệp ra: validator 100% đồ thị, đối chiếu nhãn với mẫu
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter
from concurrent.futures import Executor, ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, Mapping

from sbpvd.data.validate import validate_sample
from sbpvd.graph.cfg import build_cfg, to_graph
from sbpvd.graph.defuse import graph_v2
from sbpvd.graph.statements import Skipped, extract_function
from sbpvd.graph.tree import depths
from sbpvd.graph.validate import ROOT, validate_graph
from sbpvd.solidity.ast_loader import AstLoadError, SolidityAst

Compiler = Callable[[str, str], tuple[dict, dict[str, bytes]]]
"""(file_path tính từ implement/, phiên bản solc) → (đầu ra standard JSON, {tên nguồn: byte})."""

SAMPLES_DIR = ROOT / "data" / "samples"
GRAPHS_DIR = ROOT / "data" / "graphs"
META = "meta"
HIST_KEYS = ("statement_nodes", "edges", "tree_depth", "tree_nodes")


def compile_with_solcx(file_path: str, version: str) -> tuple[dict, dict[str, bytes]]:
    """Biên dịch MỘT tệp không có ``import`` bằng ``solcx.compile_standard`` (chỉ lấy AST). Dùng cho fixture trong
    test; dữ liệu thật dùng ``compile_for_export`` của D-02 (mặc định)."""
    import solcx

    data = (ROOT / file_path).read_bytes()
    out = solcx.compile_standard(
        {"language": "Solidity", "sources": {file_path: {"content": data.decode("utf-8")}},
         "settings": {"outputSelection": {"*": {"": ["ast"]}}}}, solc_version=version)
    return out, {file_path: data}


def default_compiler() -> Compiler:
    from sbpvd.solidity.compile import compile_for_export

    return compile_for_export


# ---------------------------------------------------------------------------
# Thống kê tính dần
# ---------------------------------------------------------------------------

@dataclass
class Stats:
    """Số đếm và histogram; cộng được (``merge``) giữa các nhóm và các tiến trình."""

    samples: int = 0
    graphs: int = 0
    positives_samples: int = 0
    positives_graphs: int = 0
    positives_skipped: int = 0
    skipped: Counter = field(default_factory=Counter)             # lý do → số mẫu
    skipped_positives: Counter = field(default_factory=Counter)   # lý do → số nhãn dương mất theo
    by_variant: dict[str, Counter] = field(default_factory=dict)  # variant → {samples, graphs, skipped, positives…}
    hist: dict[str, Counter] = field(default_factory=lambda: {k: Counter() for k in HIST_KEYS})
    truncated_nodes: int = 0
    graphs_with_assembly: int = 0
    candidate_nodes: int = 0

    def _variant(self, variant: str | None) -> Counter:
        return self.by_variant.setdefault(variant or "?", Counter())

    def add_sample(self, sample: Mapping[str, Any]) -> int:
        positives = len(sample.get("statement_labels") or [])
        self.samples += 1
        self.positives_samples += positives
        v = self._variant(sample.get("variant"))
        v["samples"] += 1
        v["positives_samples"] += positives
        return positives

    def add_graph(self, g: Mapping[str, Any], variant: str | None) -> None:
        stmt = [n for n in g["nodes"] if not n["virtual"]]
        pos = sum(n["label"] == 1 for n in stmt)
        self.graphs += 1
        self.positives_graphs += pos
        v = self._variant(variant)
        v["graphs"] += 1
        v["positives_graphs"] += pos
        self.hist["statement_nodes"][len(stmt)] += 1
        self.hist["edges"][len(g["edges"])] += 1
        for n in stmt:
            self.hist["tree_depth"][max(depths(n["ast"]["parent"]))] += 1
            self.hist["tree_nodes"][len(n["ast"]["types"])] += 1
        self.truncated_nodes += sum(bool(n["truncated"]) for n in stmt)
        self.candidate_nodes += sum(n["call_kind"] is not None for n in stmt)
        self.graphs_with_assembly += bool(g["unsupported"])

    def add_skip(self, reason: str, positives: int, variant: str | None) -> None:
        self.skipped[reason] += 1
        self.skipped_positives[reason] += positives
        self.positives_skipped += positives
        v = self._variant(variant)
        v["skipped"] += 1
        v["positives_skipped"] += positives

    def merge(self, other: "Stats") -> None:
        for name in ("samples", "graphs", "positives_samples", "positives_graphs", "positives_skipped",
                     "truncated_nodes", "graphs_with_assembly", "candidate_nodes"):
            setattr(self, name, getattr(self, name) + getattr(other, name))
        self.skipped.update(other.skipped)
        self.skipped_positives.update(other.skipped_positives)
        for k, c in other.by_variant.items():
            self._variant(k).update(c)
        for k in HIST_KEYS:
            self.hist[k].update(other.hist[k])

    def check_label_totals(self) -> None:
        """Bất biến của kế hoạch G-04: nhãn dương không mất ngoài các mẫu bị bỏ có lý do."""
        if self.positives_graphs != self.positives_samples - self.positives_skipped:
            raise AssertionError(f"nhãn dương: đồ thị {self.positives_graphs} ≠ mẫu {self.positives_samples} "
                                 f"− bị bỏ {self.positives_skipped}")
        if self.graphs + sum(self.skipped.values()) != self.samples:
            raise AssertionError(f"số mẫu: đồ thị {self.graphs} + bị bỏ {sum(self.skipped.values())} ≠ mẫu {self.samples}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "samples": self.samples, "graphs": self.graphs, "skipped": sum(self.skipped.values()),
            "skipped_by_reason": {r: {"count": c, "rate": round(c / self.samples, 6) if self.samples else 0.0,
                                      "positives": self.skipped_positives[r]}
                                  for r, c in sorted(self.skipped.items(), key=lambda x: (-x[1], x[0]))},
            "positives": {"samples": self.positives_samples, "graphs": self.positives_graphs,
                          "skipped": self.positives_skipped},
            "by_variant": {k: dict(sorted(c.items())) for k, c in sorted(self.by_variant.items())},
            **{k: summary(self.hist[k]) for k in HIST_KEYS},
            "truncated_nodes": self.truncated_nodes, "graphs_with_assembly": self.graphs_with_assembly,
            "candidate_nodes": self.candidate_nodes,
        }


def summary(hist: Mapping[int, int]) -> dict[str, float]:
    """min, trung vị, trung bình (2 chữ số), max từ histogram {giá trị: số lần}; trung vị như ``statistics.median``."""
    n = sum(hist.values())
    if not n:
        return {}
    keys = sorted(hist)

    def nth(i: int) -> int:                                     # phần tử thứ i (từ 0) của dãy đã sắp
        seen = 0
        for k in keys:
            seen += hist[k]
            if i < seen:
                return k
        raise IndexError(i)

    lo, hi = nth((n - 1) // 2), nth(n // 2)
    median = lo if lo == hi else (lo + hi) / 2
    return {"min": keys[0], "median": median, "mean": round(sum(k * c for k, c in hist.items()) / n, 2),
            "max": keys[-1]}


# ---------------------------------------------------------------------------
# Một mẫu
# ---------------------------------------------------------------------------

class _AstCache:
    """AST theo (tệp, phiên bản), kèm chỉ mục hàm theo (tên hợp đồng, ``src``). Lỗi cũng được nhớ."""

    def __init__(self, compiler: Compiler):
        self.compiler = compiler
        self.entries: dict[tuple[str, str], Any] = {}
        self.loads = 0

    def get(self, file_path: str, version: str) -> tuple[SolidityAst, dict[tuple[str, str], tuple[dict, dict]]]:
        key = (file_path, version)
        if key not in self.entries:
            self.loads += 1
            try:
                output, contents = self.compiler(file_path, version)
                ast = SolidityAst(output, contents, version)
                index = {}
                for fn in ast.find_all("FunctionDefinition"):
                    contract = ast.enclosing(fn, "ContractDefinition")
                    if contract is not None:
                        index[(contract.get("name"), fn["src"])] = (fn, contract)
                self.entries[key] = (ast, index)
            except Exception as exc:  # lỗi biên dịch của solc, JSON quá sâu, AstLoadError…
                self.entries[key] = exc
        value = self.entries[key]
        if isinstance(value, Exception):
            first = str(value).splitlines()[0] if str(value) else ""
            raise AstLoadError(f"{type(value).__name__}: {first}"[:300])
        return value


def export_sample(sample: dict, cache: _AstCache, schema: str = "graph-v1") -> tuple[dict | None, tuple[str, str] | None]:
    """Một mẫu → (đồ thị, None) hoặc (None, (lý do, chi tiết)).

    ``schema = "graph-v2"`` (X-05, X-04): thêm ``vulnerability`` (lấy từ mẫu, mặc định ``reentrancy``), cạnh def-use
    ``data_edges`` và ``arith_ops`` của nút (``graph.defuse``); mọi trường của ``graph-v1`` giữ nguyên."""
    issues = validate_sample(sample)
    if issues:
        return None, ("invalid_sample", str(issues[0]))
    try:
        ast, functions = cache.get(sample["file_path"], sample["solc_version"])
    except AstLoadError as exc:
        return None, ("compile_failed", str(exc))
    found = functions.get((sample["contract"], sample["function_src"]))
    if found is None:
        return None, ("function_not_found", f"{sample['contract']} @ {sample['function_src']}")
    fn, contract = found
    fs = extract_function(ast, contract, fn)
    if isinstance(fs, Skipped):
        return None, (fs.reason, fs.detail)
    cfg = build_cfg(fs)
    if not cfg.exit_reachable:
        return None, ("exit_unreachable", "")
    node_of_src = {n.src: n.id for n in fs.nodes}
    labels, call_kinds = {}, {}
    for field_name, target, value in (("statement_labels", labels, "label"), ("statement_calls", call_kinds, "call_kind")):
        for item in sample[field_name]:
            node_id = node_of_src.get(item["stmt_src"])
            if node_id is None:
                return None, ("label_mismatch", f"{field_name}: stmt_src {item['stmt_src']} không là src của nút nào")
            target[node_id] = item[value]
    record = to_graph(fs, cfg, sample_id=sample["sample_id"], graph_id=sample["sample_id"],
                      file_path=sample["file_path"], solc_version=sample["solc_version"],
                      labels=labels, call_kinds=call_kinds)
    if schema == "graph-v2":
        record = graph_v2(record, fs, cfg, sample.get("vulnerability", "reentrancy"))
    elif schema != "graph-v1":
        raise ValueError(f"schema {schema!r} không thuộc graph-v1, graph-v2")
    issues = validate_graph(record)
    if issues:
        return None, ("invalid_graph", str(issues[0]))
    return record, None


def _export_safe(sample: dict, cache: _AstCache, schema: str = "graph-v1") -> tuple[dict | None, tuple[str, str] | None]:
    try:
        return export_sample(sample, cache, schema)
    except Exception as exc:                                     # noqa: BLE001 — một mẫu lỗi không làm hỏng cả lần chạy
        return None, ("internal_error", f"{type(exc).__name__}: {exc}"[:300])


def _skip_record(sample: dict, reason: str, detail: str, positives: int) -> dict:
    return {"sample_id": sample.get("sample_id"), "contract_uid": sample.get("contract_uid"),
            "variant": sample.get("variant"), "file_path": sample.get("file_path"), "reason": reason,
            "detail": detail, "positives": positives}


@dataclass
class GroupResult:
    lines: list[str]
    skipped: list[dict]
    stats: Stats
    ast_loads: int


def export_group(samples: Iterable[dict], compiler: Compiler, schema: str = "graph-v1") -> GroupResult:
    """Một nhóm mẫu (thường cùng ``contract_uid``) với một bộ nhớ đệm AST riêng, bỏ khi xong nhóm."""
    cache = _AstCache(compiler)
    stats, lines, skipped = Stats(), [], []
    for sample in samples:
        positives = stats.add_sample(sample)
        record, skip = _export_safe(sample, cache, schema)
        if record is not None:
            stats.add_graph(record, sample.get("variant"))
            lines.append(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
        else:
            reason, detail = skip
            stats.add_skip(reason, positives, sample.get("variant"))
            skipped.append(_skip_record(sample, reason, detail, positives))
    return GroupResult(lines, skipped, stats, cache.loads)


# ---------------------------------------------------------------------------
# API trong bộ nhớ (test, lát nhỏ)
# ---------------------------------------------------------------------------

@dataclass
class ExportResult:
    graphs: list[dict] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)
    stats: Stats = field(default_factory=Stats)

    @property
    def samples(self) -> int:
        return self.stats.samples

    @property
    def positives_in_samples(self) -> int:
        return self.stats.positives_samples

    @property
    def positives_in_graphs(self) -> int:
        return sum(n["label"] == 1 for g in self.graphs for n in g["nodes"])

    @property
    def positives_skipped(self) -> int:
        return sum(s["positives"] for s in self.skipped)

    def check_label_totals(self) -> None:
        """Đếm lại từ chính các đồ thị (không tin số đếm dọc đường)."""
        if self.positives_in_graphs != self.positives_in_samples - self.positives_skipped:
            raise AssertionError(f"nhãn dương: đồ thị {self.positives_in_graphs} ≠ mẫu {self.positives_in_samples} "
                                 f"− bị bỏ {self.positives_skipped}")


def export(samples: Iterable[dict], compiler: Compiler | None = None) -> ExportResult:
    """Xuất đồ thị cho các mẫu (giữ trong bộ nhớ); kiểm tra bất biến tổng nhãn dương trước khi trả về."""
    res = export_group(samples, compiler or default_compiler())
    result = ExportResult([json.loads(line) for line in res.lines], res.skipped, res.stats)
    result.stats.check_label_totals()
    result.check_label_totals()
    return result


# ---------------------------------------------------------------------------
# Chạy cả tệp mẫu: theo luồng, nhiều tiến trình, giữ thứ tự
# ---------------------------------------------------------------------------

def iter_groups(path: str | Path, limit: int | None = None) -> Iterator[list[dict]]:
    """Các nhóm mẫu liền nhau cùng ``contract_uid`` của một tệp ``.jsonl`` (đọc theo luồng)."""
    group: list[dict] = []
    key: Any = None
    count = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            sample = json.loads(line)
            k = sample.get("contract_uid") if isinstance(sample, dict) else None
            if group and k != key:
                yield group
                count += 1
                if limit is not None and count >= limit:
                    return
                group = []
            key = k
            group.append(sample)
    if group:
        yield group


_WORKER: dict[str, Any] = {}


def _init_worker(compiler: Compiler, schema: str = "graph-v1") -> None:
    _WORKER["compiler"] = compiler
    _WORKER["schema"] = schema


def _run_group(group: list[dict]) -> GroupResult:
    return export_group(group, _WORKER["compiler"], _WORKER.get("schema", "graph-v1"))


def _ordered(pool: Executor | None, groups: Iterator[list[dict]], inflight: int,
             compiler: Compiler, schema: str = "graph-v1") -> Iterator[GroupResult]:
    """Kết quả theo đúng thứ tự nhóm; tối đa ``inflight`` nhóm đang chờ để RAM không phình."""
    if pool is None:
        for g in groups:
            yield export_group(g, compiler, schema)
        return
    pending: dict[int, Any] = {}
    numbered = enumerate(groups)
    head = 0

    def fill() -> None:
        while len(pending) < inflight:
            nxt = next(numbered, None)
            if nxt is None:
                return
            pending[nxt[0]] = pool.submit(_run_group, nxt[1])

    fill()
    while pending:
        result = pending.pop(head).result()
        head += 1
        fill()
        yield result


def rel_path(p: str | Path) -> str:
    """Đường dẫn tính từ ``implement/`` nếu nằm trong đó (để báo cáo không chứa đường dẫn riêng của từng máy)."""
    p = Path(p).resolve()
    try:
        return p.relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def upstream_excluded(sample_files: list[Path]) -> dict[str, Any] | None:
    """Hàm bị loại TRƯỚC G-04: ``excluded.jsonl`` của D-05 nằm cạnh tệp mẫu (P-02 mục 8). None nếu không có."""
    if not sample_files:
        return None
    path = Path(sample_files[0]).parent / "excluded.jsonl"
    if not path.exists():
        return None
    reasons: Counter = Counter()
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                reasons[json.loads(line).get("excluded_reason")] += 1
    return {"path": rel_path(path), "total": sum(reasons.values()),
            "by_reason": dict(sorted(reasons.items(), key=lambda x: (-x[1], str(x[0]))))}


def default_sample_files(samples_dir: Path = SAMPLES_DIR) -> list[Path]:
    """``data/samples/*.jsonl`` của D-05, trừ ``excluded.jsonl`` (hàm bị loại, không phải mẫu)."""
    return sorted(p for p in samples_dir.glob("*.jsonl") if p.name != "excluded.jsonl")


def run_export(sample_files: list[Path], out_dir: Path = GRAPHS_DIR, *, workers: int = 1,
               compiler: Compiler | None = None, limit: int | None = None,
               log: Callable[[str], None] = print, schema: str = "graph-v1") -> dict[str, Any]:
    """Xuất đồ thị cho các tệp mẫu; ghi ``<tên>.jsonl``, ``meta/skipped.jsonl``, ``meta/stats.json``.
    ``schema = "graph-v2"``: dùng cho mẫu ``sample-v2`` của X-04 (``data.label_io graphs``).

    Ghi vào tệp tạm rồi mới đổi tên; kiểm tra bất biến nhãn trước khi đổi tên. ``limit``: số nhóm đầu của mỗi tệp
    (chạy thử)."""
    compiler = compiler or default_compiler()
    t0 = time.time()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / META).mkdir(exist_ok=True)
    names = [Path(p).stem for p in sample_files]
    if len(set(names)) != len(names):
        raise ValueError(f"hai tệp mẫu trùng tên, tệp đồ thị sẽ ghi đè nhau: {names}")
    total, per_file, loads, groups_done = Stats(), {}, 0, 0
    pool = ProcessPoolExecutor(max_workers=workers, initializer=_init_worker, initargs=(compiler, schema)) \
        if workers > 1 else None
    tmp_skipped = out_dir / META / "skipped.jsonl.tmp"
    tmp_graphs: list[tuple[Path, Path]] = []
    try:
        with open(tmp_skipped, "w", encoding="utf-8", newline="\n") as sk:
            for path, name in zip(sample_files, names):
                final = out_dir / f"{name}.jsonl"
                tmp = out_dir / f"{name}.jsonl.tmp"
                tmp_graphs.append((tmp, final))
                stats = Stats()
                with open(tmp, "w", encoding="utf-8", newline="\n") as gf:
                    for res in _ordered(pool, iter_groups(path, limit), max(1, workers) * 8, compiler, schema):
                        gf.writelines(res.lines)
                        sk.writelines(json.dumps(s, ensure_ascii=False) + "\n" for s in res.skipped)
                        stats.merge(res.stats)
                        loads += res.ast_loads
                        groups_done += 1
                        if groups_done % 2000 == 0:
                            log(f"[..] {name}: {stats.samples} mẫu, {stats.graphs} đồ thị, "
                                f"{sum(stats.skipped.values())} bỏ; {time.time() - t0:.0f} giây")
                stats.check_label_totals()
                per_file[name] = stats.to_dict()
                total.merge(stats)
    finally:
        if pool is not None:
            pool.shutdown(cancel_futures=True)
    total.check_label_totals()
    for tmp, final in tmp_graphs:
        os.replace(tmp, final)
    os.replace(tmp_skipped, out_dir / META / "skipped.jsonl")
    result = {**total.to_dict(), "sources": {n: rel_path(p) for n, p in zip(names, sample_files)},
              "by_source": {n: {k: s[k] for k in ("samples", "graphs", "skipped", "positives")} for n, s in per_file.items()},
              "groups": groups_done, "ast_loads": loads, "limit": limit, "schema": schema}
    (out_dir / META / "stats.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n",
                                                encoding="utf-8", newline="\n")
    log(f"[OK] {total.graphs}/{total.samples} mẫu ra đồ thị; bỏ {sum(total.skipped.values())} "
        f"({dict(total.skipped.most_common())}); nhãn dương {total.positives_graphs}/{total.positives_samples} "
        f"(bỏ {total.positives_skipped}); {time.time() - t0:.0f} giây → {out_dir}")
    return result


# ---------------------------------------------------------------------------
# Kiểm tra độc lập trên tệp ra
# ---------------------------------------------------------------------------

def _check_chunk(lines: list[str]) -> tuple[int, int, list[str], list[str]]:
    """(số đồ thị, số nhãn dương, các sample_id, lỗi validator) của một đoạn tệp đồ thị."""
    errors, ids, pos = [], [], 0
    for line in lines:
        g = json.loads(line)
        issues = validate_graph(g)
        if issues:
            errors.append(f"{g.get('graph_id')}: {issues[0]}")
        ids.append(g.get("sample_id"))
        pos += sum(n.get("label") == 1 for n in g.get("nodes", []))
    return len(lines), pos, ids, errors


def _chunks(path: Path, size: int = 500) -> Iterator[list[str]]:
    buf: list[str] = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                buf.append(line)
                if len(buf) >= size:
                    yield buf
                    buf = []
    if buf:
        yield buf


def run_check(sample_files: list[Path], out_dir: Path = GRAPHS_DIR, *, workers: int = 1,
              log: Callable[[str], None] = print) -> dict[str, Any]:
    """Đọc lại tệp ra, không dùng số đếm của lần xuất: mọi đồ thị qua validator ``graph-v1``; mỗi mẫu có đúng một
    đồ thị hoặc một dòng ``skipped``; tổng nhãn dương: đồ thị = mẫu − mẫu bị bỏ; nhãn của từng mẫu đi vào đồ thị
    đầy đủ."""
    t0 = time.time()
    skipped = {}
    for line in (out_dir / META / "skipped.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            s = json.loads(line)
            skipped[s["sample_id"]] = s
    graph_count = graph_pos = 0
    errors: list[str] = []
    graph_ids: set[str] = set()
    dup_graphs = 0
    pool = ProcessPoolExecutor(max_workers=workers) if workers > 1 else None
    try:
        for path in sample_files:
            gpath = out_dir / f"{Path(path).stem}.jsonl"
            chunks = _chunks(gpath)
            results = pool.map(_check_chunk, chunks, chunksize=4) if pool else map(_check_chunk, chunks)
            for n, pos, ids, errs in results:
                graph_count += n
                graph_pos += pos
                errors += errs
                for i in ids:
                    dup_graphs += i in graph_ids
                    graph_ids.add(i)
    finally:
        if pool is not None:
            pool.shutdown()
    sample_count = sample_pos = skipped_pos = missing = both = 0
    for path in sample_files:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                s = json.loads(line)
                sid, pos = s.get("sample_id"), len(s.get("statement_labels") or [])
                sample_count += 1
                sample_pos += pos
                in_g, in_s = sid in graph_ids, sid in skipped
                both += in_g and in_s
                missing += not in_g and not in_s
                if in_s:
                    skipped_pos += pos
    report = {"graphs": graph_count, "validator_issues": len(errors), "validator_examples": errors[:10],
              "samples": sample_count, "skipped": len(skipped), "missing": missing, "in_both": both,
              "duplicate_graphs": dup_graphs,
              "positives": {"samples": sample_pos, "graphs": graph_pos, "skipped": skipped_pos},
              "labels_match": graph_pos == sample_pos - skipped_pos, "seconds": round(time.time() - t0, 1)}
    report["ok"] = (not errors and not missing and not both and not dup_graphs and report["labels_match"]
                    and graph_count + len(skipped) == sample_count)
    log(f"[{'OK' if report['ok'] else 'LỖI'}] {graph_count} đồ thị, {len(errors)} lỗi validator; {sample_count} mẫu "
        f"= {graph_count} đồ thị + {len(skipped)} bỏ (thiếu {missing}, trùng {both + dup_graphs}); nhãn dương "
        f"{graph_pos} = {sample_pos} − {skipped_pos}: {'khớp' if report['labels_match'] else 'KHÔNG khớp'}; "
        f"{report['seconds']} giây")
    return report


# ---------------------------------------------------------------------------
# Báo cáo
# ---------------------------------------------------------------------------

def _pct(a: int, b: int) -> str:
    return f"{100 * a / b:.2f}%".replace(".", ",") if b else "—"


def _num(x: Any) -> str:
    if isinstance(x, float):
        return f"{x:,.2f}".replace(",", " ").replace(".", ",")
    if isinstance(x, int):
        return f"{x:,}".replace(",", ".")
    return str(x)


G02_REASONS = frozenset({"no_body", "empty_body", "too_many_nodes", "unsupported_construct"})


def render_report(s: dict[str, Any], check: dict[str, Any] | None = None,
                  excluded: dict[str, Any] | None = None) -> str:
    lines = ["# Thống kê đồ thị (G-04)", "",
             "Sinh tự động bằng `python -m sbpvd.graph.export run --report docs/reports/graph-stats.md`. "
             "Nguồn mẫu (D-05): " + ", ".join(f"`{rel_path(p)}`" for p in s["sources"].values()) + ". "
             "Đồ thị ở `data/graphs/<nguồn>.jsonl`, mẫu bị bỏ ở `data/graphs/meta/skipped.jsonl` (không đưa lên Git).", "",
             "## 1. Tổng quan", "", "| Chỉ số | Giá trị |", "| --- | ---: |",
             f"| Mẫu đầu vào | {_num(s['samples'])} |", f"| Đồ thị xuất ra | {_num(s['graphs'])} ({_pct(s['graphs'], s['samples'])}) |",
             f"| Mẫu bị bỏ | {_num(s['skipped'])} ({_pct(s['skipped'], s['samples'])}) |",
             f"| Nhãn dương trong mẫu | {_num(s['positives']['samples'])} |",
             f"| Nhãn dương trong đồ thị | {_num(s['positives']['graphs'])} |",
             f"| Nhãn dương của mẫu bị bỏ | {_num(s['positives']['skipped'])} |",
             f"| Nút câu lệnh có `call_kind` (tập ứng viên) | {_num(s['candidate_nodes'])} |",
             f"| Nút bị cắt cây | {_num(s['truncated_nodes'])} |", f"| Đồ thị có assembly | {_num(s['graphs_with_assembly'])} |"]
    if check is not None:
        lines += ["", "Kiểm tra độc lập (`python -m sbpvd.graph.export check`, đọc lại tệp ra): "
                  f"{_num(check['graphs'])} đồ thị, **{check['validator_issues']} lỗi validator `graph-v1`**; "
                  f"mẫu = đồ thị + bỏ ({_num(check['samples'])} = {_num(check['graphs'])} + {_num(check['skipped'])}, "
                  f"thiếu {check['missing']}, trùng {check['in_both'] + check['duplicate_graphs']}); nhãn dương "
                  f"{_num(check['positives']['graphs'])} = {_num(check['positives']['samples'])} − "
                  f"{_num(check['positives']['skipped'])}: **{'khớp' if check['labels_match'] else 'KHÔNG khớp'}**."]
    lines += ["", "## 2. Theo nguồn", "", "| Nguồn | Mẫu | Đồ thị | Bỏ | Nhãn dương (mẫu → đồ thị) |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for name, v in s["by_source"].items():
        lines.append(f"| `{name}` | {_num(v['samples'])} | {_num(v['graphs'])} | {_num(v['skipped'])} | "
                     f"{_num(v['positives']['samples'])} → {_num(v['positives']['graphs'])} |")
    lines += ["", "## 3. Theo loại mẫu", "", "| `variant` | Mẫu | Đồ thị | Bỏ | Tỷ lệ bỏ | Nhãn dương (mẫu → đồ thị) |",
              "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for name, v in s["by_variant"].items():
        lines.append(f"| `{name}` | {_num(v.get('samples', 0))} | {_num(v.get('graphs', 0))} | {_num(v.get('skipped', 0))} | "
                     f"{_pct(v.get('skipped', 0), v.get('samples', 0))} | {_num(v.get('positives_samples', 0))} → "
                     f"{_num(v.get('positives_graphs', 0))} |")
    lines += ["", "## 4. Mẫu bị bỏ ở G-04 theo lý do", "", "| Lý do | Số mẫu | Tỷ lệ trên mọi mẫu | Nhãn dương mất theo |",
              "| --- | ---: | ---: | ---: |"]
    for reason, v in s["skipped_by_reason"].items():
        lines.append(f"| `{reason}` | {_num(v['count'])} | {_pct(v['count'], s['samples'])} | {_num(v['positives'])} |")
    if not s["skipped_by_reason"]:
        lines.append("| — | 0 | 0% | 0 |")
    if excluded is not None:
        considered = s["samples"] + excluded["total"]
        lines += ["", "## 5. Hàm bị loại trước G-04 (D-05) theo lý do", "",
                  f"D-05 loại hàm trước khi xuất mẫu (P-02 mục 8; tệp `{excluded['path']}`). Lý do đánh dấu ★ là của "
                  "G-02, vì D-05 gọi chính bộ tách câu lệnh của G-02. Tỷ lệ tính trên mọi hàm đã xét = mẫu + hàm bị "
                  f"loại = {_num(considered)}.", "",
                  "| Lý do | Số hàm | Tỷ lệ trên mọi hàm đã xét |", "| --- | ---: | ---: |"]
        for reason, c in excluded["by_reason"].items():
            star = " ★" if reason in G02_REASONS else ""
            lines.append(f"| `{reason}`{star} | {_num(c)} | {_pct(c, considered)} |")
        dropped = excluded["total"] + s["skipped"]
        lines.append(f"| **Tổng bị loại hoặc bỏ (D-05 + G-04)** | **{_num(dropped)}** | **{_pct(dropped, considered)}** |")
    lines += ["", f"## {6 if excluded is not None else 5}. Kích thước đồ thị", "", "| Đại lượng | Nhỏ nhất | Trung vị | Trung bình | Lớn nhất |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for name, key in (("Nút câu lệnh mỗi đồ thị", "statement_nodes"), ("Cạnh mỗi đồ thị", "edges"),
                      ("Độ sâu cây AST con", "tree_depth"), ("Số nút cây AST con", "tree_nodes")):
        v = s[key] or {"min": "—", "median": "—", "mean": "—", "max": "—"}
        lines.append(f"| {name} | {_num(v['min'])} | {_num(v['median'])} | {_num(v['mean'])} | {_num(v['max'])} |")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Dòng lệnh
# ---------------------------------------------------------------------------

def _path(p: str | Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else Path.cwd() / p


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Xuất đồ thị graph-v1 cho các mẫu sample-v1 (G-04).")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name, text in (("run", "xuất đồ thị"), ("check", "đọc lại tệp ra và kiểm tra")):
        p = sub.add_parser(name, help=text)
        p.add_argument("samples", nargs="*", help="tệp .jsonl sample-v1 (mặc định data/samples/*.jsonl trừ excluded.jsonl)")
        p.add_argument("--out", default=str(GRAPHS_DIR), help="thư mục đồ thị (mặc định data/graphs)")
        p.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
        p.add_argument("--report", help="ghi báo cáo Markdown (ví dụ docs/reports/graph-stats.md)")
    run = sub.choices["run"]
    run.add_argument("--compiler", choices=("export", "solcx"), default="export",
                     help="export: compile_for_export của D-02 (mặc định); solcx: tệp đơn, chỉ cho fixture")
    run.add_argument("--limit", type=int, help="chỉ lấy N nhóm (contract_uid) đầu của mỗi tệp; không ghi báo cáo")
    args = parser.parse_args(argv)
    files = [_path(p) for p in args.samples] or default_sample_files()
    if not files:
        print(f"[LỖI] không có tệp mẫu (chạy D-05 trước: python -m sbpvd.data.label batch)", file=sys.stderr)
        return 1
    out = _path(args.out)
    if args.cmd == "run":
        compiler = compile_with_solcx if args.compiler == "solcx" else default_compiler()
        run_export(files, out, workers=args.workers, compiler=compiler, limit=args.limit)
        if args.limit is not None:  # lát thử: không kiểm tra phủ đủ mẫu, không ghi báo cáo
            return 0
    check = run_check(files, out, workers=args.workers)
    (out / META / "check.json").write_text(json.dumps(check, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if args.report:
        stats = json.loads((out / META / "stats.json").read_text(encoding="utf-8"))
        Path(args.report).write_text(render_report(stats, check, upstream_excluded(files)), encoding="utf-8",
                                     newline="\n")
    return 0 if check["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
