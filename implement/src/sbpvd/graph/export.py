"""Xuất đồ thị cho mọi mẫu và ghép nhãn (việc G-04).

Với mỗi mẫu ``sample-v1`` (D-05): biên dịch tệp biến thể bằng đúng ``solc_version`` → nạp AST (G-01) → tìm hàm
theo ``contract`` và ``function_src`` → nút câu lệnh (G-02) → CFG (G-03) → ghép nhãn và ``call_kind`` theo
``stmt_src`` (= ``src`` của nút, P-02 mục 6.3) → kiểm tra ``graph-v1``. Mẫu không dựng được đồ thị được ghi vào
``skipped`` kèm lý do (không im lặng bỏ):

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
``invalid_graph``           Đồ thị không qua validator ``graph-v1`` (lỗi của G-02/G-03)
==========================  =====================================================================

Bất biến kiểm tra cuối: tổng nhãn dương trong đồ thị = tổng nhãn dương trong mẫu − nhãn của mẫu bị bỏ.

Biên dịch là việc của D-02 (``compile_file()``); ``export`` nhận hàm biên dịch qua tham số ``compiler``.
``compile_with_solcx`` chỉ là bản tạm cho tệp đơn (không có ``import``), dùng tới khi có D-02.

Dùng::

    python -m sbpvd.graph.export data/samples/*.jsonl --out data/graphs --report docs/reports/graph-stats.md
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

from sbpvd.data.validate import validate_sample
from sbpvd.graph.cfg import build_cfg, to_graph
from sbpvd.graph.statements import Skipped, extract_function
from sbpvd.graph.tree import depths
from sbpvd.graph.validate import ROOT, validate_graph
from sbpvd.solidity.ast_loader import AstLoadError, SolidityAst

Compiler = Callable[[str, str], tuple[dict, dict[str, bytes]]]
"""(file_path tính từ implement/, phiên bản solc) → (đầu ra standard JSON, {tên nguồn: byte})."""


def compile_with_solcx(file_path: str, version: str) -> tuple[dict, dict[str, bytes]]:
    """Bản tạm: biên dịch MỘT tệp bằng ``solcx.compile_standard`` (chỉ lấy AST). Thay bằng ``compile_file()`` của D-02."""
    import solcx

    data = (ROOT / file_path).read_bytes()
    out = solcx.compile_standard(
        {"language": "Solidity", "sources": {file_path: {"content": data.decode("utf-8")}},
         "settings": {"outputSelection": {"*": {"": ["ast"]}}}}, solc_version=version)
    return out, {file_path: data}


@dataclass
class ExportResult:
    graphs: list[dict] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)
    samples: int = 0
    positives_in_samples: int = 0

    @property
    def positives_in_graphs(self) -> int:
        return sum(n["label"] == 1 for g in self.graphs for n in g["nodes"])

    @property
    def positives_skipped(self) -> int:
        return sum(s["positives"] for s in self.skipped)

    def check_label_totals(self) -> None:
        """Bất biến của kế hoạch G-04: nhãn dương không mất ngoài các mẫu bị bỏ có lý do."""
        if self.positives_in_graphs != self.positives_in_samples - self.positives_skipped:
            raise AssertionError(f"nhãn dương: đồ thị {self.positives_in_graphs} ≠ mẫu {self.positives_in_samples} "
                                 f"− bị bỏ {self.positives_skipped}")


class _Cache:
    def __init__(self, compiler: Compiler):
        self.compiler = compiler
        self.asts: dict[tuple[str, str], SolidityAst | Exception] = {}

    def ast(self, file_path: str, version: str) -> SolidityAst:
        key = (file_path, version)
        if key not in self.asts:
            try:
                output, contents = self.compiler(file_path, version)
                self.asts[key] = SolidityAst(output, contents, version)
            except Exception as exc:  # lỗi biên dịch của solc, lỗi đọc JSON quá sâu, AstLoadError…
                self.asts[key] = exc
        value = self.asts[key]
        if isinstance(value, Exception):
            raise AstLoadError(f"{type(value).__name__}: {str(value).splitlines()[0] if str(value) else ''}")
        return value


def export_sample(sample: dict, cache: _Cache) -> tuple[dict | None, tuple[str, str] | None]:
    """Một mẫu → (đồ thị, None) hoặc (None, (lý do, chi tiết))."""
    issues = validate_sample(sample)
    if issues:
        return None, ("invalid_sample", str(issues[0]))
    try:
        ast = cache.ast(sample["file_path"], sample["solc_version"])
    except AstLoadError as exc:
        return None, ("compile_failed", str(exc))
    fn = next((f for f in ast.find_all("FunctionDefinition") if f["src"] == sample["function_src"]
               and (ast.enclosing(f, "ContractDefinition") or {}).get("name") == sample["contract"]), None)
    if fn is None:
        return None, ("function_not_found", f"{sample['contract']} @ {sample['function_src']}")
    fs = extract_function(ast, ast.enclosing(fn, "ContractDefinition"), fn)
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
    issues = validate_graph(record)
    if issues:
        return None, ("invalid_graph", str(issues[0]))
    return record, None


def export(samples: Iterable[dict], compiler: Compiler = compile_with_solcx) -> ExportResult:
    """Xuất đồ thị cho mọi mẫu; kiểm tra bất biến tổng nhãn dương trước khi trả về."""
    result = ExportResult()
    cache = _Cache(compiler)
    for sample in samples:
        result.samples += 1
        positives = len(sample.get("statement_labels") or [])
        result.positives_in_samples += positives
        record, skip = export_sample(sample, cache)
        if record is not None:
            result.graphs.append(record)
        else:
            reason, detail = skip
            result.skipped.append({"sample_id": sample.get("sample_id"), "reason": reason, "detail": detail,
                                   "positives": positives})
    result.check_label_totals()
    return result


# ---------------------------------------------------------------------------
# Thống kê và báo cáo
# ---------------------------------------------------------------------------

def stats(result: ExportResult) -> dict[str, Any]:
    """Số nút, số cạnh, độ sâu cây; tỷ lệ mẫu bị bỏ theo lý do."""
    nodes = [len(g["nodes"]) - 2 for g in result.graphs]
    edges = [len(g["edges"]) for g in result.graphs]
    tree_depths = [max(depths(n["ast"]["parent"])) for g in result.graphs for n in g["nodes"] if not n["virtual"]]
    tree_sizes = [len(n["ast"]["types"]) for g in result.graphs for n in g["nodes"] if not n["virtual"]]

    def summary(values: list[int]) -> dict[str, float]:
        if not values:
            return {}
        return {"min": min(values), "median": statistics.median(values), "mean": round(statistics.fmean(values), 2),
                "max": max(values)}

    reasons = Counter(s["reason"] for s in result.skipped)
    return {
        "samples": result.samples, "graphs": len(result.graphs), "skipped": len(result.skipped),
        "skipped_by_reason": {r: {"count": c, "rate": round(c / result.samples, 4)} for r, c in reasons.most_common()},
        "positives": {"samples": result.positives_in_samples, "graphs": result.positives_in_graphs,
                      "skipped": result.positives_skipped},
        "statement_nodes": summary(nodes), "edges": summary(edges), "tree_depth": summary(tree_depths),
        "tree_nodes": summary(tree_sizes),
        "truncated_nodes": sum(n["truncated"] for g in result.graphs for n in g["nodes"]),
        "graphs_with_assembly": sum(bool(g["unsupported"]) for g in result.graphs),
    }


def render_report(s: dict[str, Any], sources: list[str]) -> str:
    lines = ["# Thống kê đồ thị (G-04)", "",
             "Sinh tự động bằng `python -m sbpvd.graph.export`. Nguồn mẫu: " + ", ".join(f"`{p}`" for p in sources) + ".", "",
             "## 1. Tổng quan", "", "| Chỉ số | Giá trị |", "| --- | ---: |",
             f"| Mẫu đầu vào | {s['samples']} |", f"| Đồ thị xuất ra | {s['graphs']} |", f"| Mẫu bị bỏ | {s['skipped']} |",
             f"| Nhãn dương trong mẫu | {s['positives']['samples']} |",
             f"| Nhãn dương trong đồ thị | {s['positives']['graphs']} |",
             f"| Nhãn dương của mẫu bị bỏ | {s['positives']['skipped']} |",
             f"| Nút bị cắt cây | {s['truncated_nodes']} |", f"| Đồ thị có assembly | {s['graphs_with_assembly']} |",
             "", "## 2. Mẫu bị bỏ theo lý do", "", "| Lý do | Số mẫu | Tỷ lệ |", "| --- | ---: | ---: |"]
    for reason, v in s["skipped_by_reason"].items():
        lines.append(f"| `{reason}` | {v['count']} | {v['rate'] * 100:.2f}% |")
    if not s["skipped_by_reason"]:
        lines.append("| — | 0 | 0% |")
    lines += ["", "## 3. Kích thước đồ thị", "", "| Đại lượng | Nhỏ nhất | Trung vị | Trung bình | Lớn nhất |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for name, key in (("Nút câu lệnh mỗi đồ thị", "statement_nodes"), ("Cạnh mỗi đồ thị", "edges"),
                      ("Độ sâu cây AST con", "tree_depth"), ("Số nút cây AST con", "tree_nodes")):
        v = s[key] or {"min": "—", "median": "—", "mean": "—", "max": "—"}
        lines.append(f"| {name} | {v['min']} | {v['median']} | {v['mean']} | {v['max']} |")
    return "\n".join(lines) + "\n"


def _read_samples(paths: list[str]) -> list[dict]:
    out = []
    for p in paths:
        text = Path(p).read_text(encoding="utf-8")
        out += [json.loads(line) for line in text.splitlines() if line.strip()] if p.endswith(".jsonl") else [json.loads(text)]
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Xuất đồ thị graph-v1 cho các mẫu sample-v1 (G-04).")
    parser.add_argument("samples", nargs="+", help="tệp .jsonl (hoặc .json) mẫu sample-v1")
    parser.add_argument("--out", default="data/graphs", help="thư mục ra: graphs.jsonl, skipped.jsonl, stats.json")
    parser.add_argument("--report", help="ghi báo cáo Markdown (ví dụ docs/reports/graph-stats.md)")
    args = parser.parse_args(argv)
    result = export(_read_samples(args.samples))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "graphs.jsonl", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(g, ensure_ascii=False, separators=(",", ":")) + "\n" for g in result.graphs)
    with open(out / "skipped.jsonl", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(s, ensure_ascii=False) + "\n" for s in result.skipped)
    s = stats(result)
    (out / "stats.json").write_text(json.dumps(s, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.report:
        Path(args.report).write_text(render_report(s, args.samples), encoding="utf-8", newline="\n")
    print(f"{s['graphs']}/{s['samples']} mẫu ra đồ thị; bỏ {s['skipped']} ({dict(Counter(x['reason'] for x in result.skipped))}); "
          f"nhãn dương {s['positives']['graphs']}/{s['positives']['samples']} → {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
