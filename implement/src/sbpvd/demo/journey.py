"""Demo toàn trình: một hợp đồng đi qua mọi phần nhóm đã làm, từ dữ liệu tới kết quả (R-06, mở rộng X-06).

    python -m sbpvd.demo.journey [--sample d3] [--json]          # in kết quả các bước của một mẫu
    python -m sbpvd.demo.journey --snapshot [--out PATH]         # bản HTML tĩnh dự phòng (mặc định results/demo/toan-trinh.html)

Trang ``/toan-trinh`` của giao diện web (``python -m sbpvd.demo.webapp``) gọi ``build_journey`` và ``overview``.

- **Dữ liệu** chạy đúng mã đã dựng ``data-v1`` trên một tệp, trong thư mục tạm: biên dịch (D-02, ``compile_file``),
  nhận SBP (D-03, ``sbp_detect.analyze``), gỡ SBP rồi biên dịch lại và so AST (D-04, ``strip_group``), gán nhãn theo
  luật L1 (D-05, ``label_unit``), xuất đồ thị (G-04, ``export_sample``). Không đọc hay ghi ``data/``.
- **Đồ thị và điểm** lấy từ mã gốc như công cụ phát hiện (``pipeline.analyze``: G-02, G-03, ``call_kind`` của D-05).
  Nhãn của bước dữ liệu được gắn vào nút cùng id (thân hàm của biến thể đã gỡ khóa giống hệt mã gốc).
- **Mô hình**: checkpoint final (seed 0) của mọi phương pháp học có trong ``results/registry.csv`` và còn trên máy
  (SS-GNN, B2, B3, bốn lớp GNN của X-01) cùng chấm một hàm. Checkpoint nào không có thì bỏ qua.
- **Số liệu tổng** (``overview``) chỉ đọc từ các tệp sinh tự động đã có trong repo: ``docs/reports/*-stats.md``,
  ``results/data-stats.json``, ``results/registry.csv``, ``results/bootstrap.json``, ``results/x01/bootstrap.json``,
  ``results/analysis/error-causes.csv``, ``results/verify.json``, ``results/tolerance-gpu.json``,
  ``results/reproduce/*.json``, ``../plan/trang-thai-cong-viec.md``. Không có tệp nào thì phần đó để trống.
- Mẫu 5 (dữ liệu của tác giả) không bao giờ đi vào trang này hay bản tĩnh.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import tempfile
import threading
import warnings
from collections import Counter
from pathlib import Path
from typing import Any

from sbpvd.demo.pipeline import ROOT, Checkpoint, DemoError, ExitCode, analyze, compile_with_d02

STATIC = Path(__file__).with_name("web_static")
SNAPSHOT_OUT = ROOT / "results" / "demo" / "toan-trinh.html"
JOURNEY_SAMPLES = ("d3", "d1", "d2", "d4")       # mẫu do nhóm viết; d3 có khóa nên đi qua đủ bước dữ liệu

MODEL_ORDER = ("ssgnn", "b2", "b3", "rq3-gcn", "rq3-ggnn", "rq3-gat", "rq3-gatv2")
MODEL_LABELS = {
    "ssgnn": ("SS-GNN", "Tree-LSTM + attention theo loại câu lệnh"),
    "b2": ("B2", "bỏ Tree-LSTM"),
    "b3": ("B3", "bỏ học trên đồ thị"),
    "rq3-gcn": ("GCN", "X-01: thay lớp GNN"),
    "rq3-ggnn": ("GGNN", "X-01: thay lớp GNN"),
    "rq3-gat": ("GAT", "X-01: thay lớp GNN"),
    "rq3-gatv2": ("GATv2", "X-01: thay lớp GNN"),
}
CAUSE_LABELS = {"thieu_ngu_canh": "Thiếu ngữ cảnh", "nhieu_nhan": "Nhiễu nhãn", "loi_mo_hinh": "Lỗi mô hình"}
QUESTIONS = {  # other → (câu hỏi, điều được kiểm tra)
    "b2": ("Q1", "Tree-LSTM có giúp không?"),
    "b3": ("Q2", "Ngữ cảnh đồ thị có giúp không?"),
    "b0a": ("Q3", "Có hơn luật “báo mọi lời gọi” không?"),
    "b0b": ("Q3", "Có hơn luật “gọi rồi ghi trạng thái” không?"),
    "b1": ("Q4", "Có hơn Slither không?"),
}


# ---------------------------------------------------------------------------
# Mô hình: checkpoint final của mọi phương pháp học
# ---------------------------------------------------------------------------

def final_checkpoints(root: Path = ROOT) -> list[dict[str, Any]]:
    """[{method, run_id, path}] theo ``MODEL_ORDER``: dòng test, final, seed 0 của registry, checkpoint còn trên máy."""
    path = root / "results" / "registry.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh)
                if r.get("split") == "test" and r.get("final") == "true" and r.get("valid") == "true"
                and r.get("seed") == "0" and r.get("checkpoint_path")]
    by_method = {r["method"]: r for r in rows}
    out = []
    for m in MODEL_ORDER:
        r = by_method.get(m)
        if r is None:
            continue
        ck = Path(r["checkpoint_path"])
        ck = ck if ck.is_absolute() else root / ck
        if ck.exists():
            out.append({"method": m, "run_id": r.get("run_id", ""), "path": ck})
    return out


class ModelBank:
    """Các mô hình đã nạp, theo ``MODEL_ORDER``. Nạp một lần (``ensure``); thiếu checkpoint nào thì bỏ qua."""

    def __init__(self, root: Path = ROOT, device: str = "cpu", primary: Checkpoint | None = None):
        self.root, self.device, self.primary = root, device, primary
        self.models: list[dict[str, Any]] = []
        self.errors: list[str] = []
        self._loaded = False
        self._lock = threading.Lock()

    def ensure(self) -> list[dict[str, Any]]:
        with self._lock:
            if not self._loaded:
                self._load()
                self._loaded = True
        return self.models

    def _load(self) -> None:
        from sbpvd.models.ssgnn import count_parameters
        from sbpvd.train import predict as P
        from sbpvd.train import train as TR

        for entry in final_checkpoints(self.root):
            try:
                model, vocabs, meta = TR.load_checkpoint(entry["path"], device=self.device)
            except Exception as exc:  # noqa: BLE001 - checkpoint hỏng hay khác phiên bản: bỏ qua, ghi lại
                self.errors.append(f"{entry['method']}: {type(exc).__name__}: {exc}"[:200])
                continue

            def scorer(graphs: list[dict], model=model, vocabs=vocabs, meta=meta) -> dict[tuple[str, int], float]:
                return {(r["graph_id"], r["node_id"]): r["score"]
                        for r in P.iter_predictions(model, vocabs, meta, graphs, device=self.device)}

            cfg = meta.get("config", {}).get("model", {})
            label, note = MODEL_LABELS.get(entry["method"], (entry["method"], ""))
            self.models.append({
                "method": entry["method"], "label": label, "note": note, "run_id": str(meta.get("run_id", "")),
                "threshold": float(meta["threshold"]), "params": int(count_parameters(model).get("total", 0)),
                "config": {k: cfg.get(k) for k in ("d_h", "num_layers", "heads", "dropout", "gnn_type", "variant")},
                "lr": meta.get("config", {}).get("train", {}).get("lr"),
                "scorer": scorer})
        if not self.models and self.primary is not None:   # không có registry: vẫn chấm bằng mô hình của demo
            self.models.append({"method": "ssgnn", "label": "SS-GNN", "note": MODEL_LABELS["ssgnn"][1],
                                "run_id": self.primary.run_id, "threshold": self.primary.threshold, "params": None,
                                "config": {}, "lr": None, "scorer": self.primary.scorer})


# ---------------------------------------------------------------------------
# Bước dữ liệu: chạy đúng D-02 → D-03 → D-04 → D-05 → G-04 trên một tệp
# ---------------------------------------------------------------------------

def _line_of(data: bytes, offset: int) -> int:
    return data.count(b"\n", 0, offset) + 1


def _clean_name(name: str) -> str:
    base = re.sub(r"[^A-Za-z0-9_.-]", "", re.split(r"[\\/]", name or "")[-1]).lstrip(".")[:80] or "contract.sol"
    return base if base.lower().endswith(".sol") else base + ".sol"


def run_data_steps(source: bytes, filename: str) -> dict[str, Any]:
    """Nhận SBP, gỡ, kiểm chứng, gán nhãn, xuất đồ thị cho một tệp tự chứa (không import tệp khác)."""
    from sbpvd.data.label import label_unit, make_compiler
    from sbpvd.data.sbp_detect import analyze as detect
    from sbpvd.data.sbp_strip import apply_removals, plan_groups, removal_spans, strip_group
    from sbpvd.graph.export import _AstCache, export_sample
    from sbpvd.solidity.ast_loader import SolidityAst
    from sbpvd.solidity.compile import compile_file

    name = _clean_name(filename)
    sha = hashlib.sha256(source).hexdigest()
    with tempfile.TemporaryDirectory(prefix="sbpvd-journey-") as tmp:
        base = Path(tmp)
        cache = base / "cache"
        (base / name).write_bytes(source)
        res = compile_file(base / name, cache_dir=cache, install=True)
        if not res.ok:
            raise DemoError(ExitCode.COMPILE_ERROR, f"lỗi biên dịch ({res.error_kind}): {res.error}"[:300])
        ast = SolidityAst(res.output, res.contents, res.version)
        meta = {"unit_path": name, "solc_version": res.version, "source_dataset": "demo", "contract_uid": "demo",
                "source_ref": name, "local_path": name, "sha256": sha}
        records, counts = detect(ast, [res.main], extra=meta)
        hits = []
        for r in records:
            for c in r["sbp"]:
                hits.append({"contract": r["contract"], "function": r["function"], "type": c["type"],
                             "name": c.get("name"), "pattern": c.get("pattern"), "accepted": bool(c["accepted"]),
                             "reject_reason": c.get("reject_reason"), "line": c.get("line"),
                             "modifier_line": c.get("modifier_line"), "lock_var": c.get("lock_var")})
        variants = [strip_group(g, base=base, cache_dir=cache, out_dir=base / "variants") for g in plan_groups(records)]
        data = res.contents[res.main]
        variant_view = []
        for v in variants:
            item = {"variant": v["variant"], "sbp_type": v["sbp_type"], "status": v["status"], "reason": v["reason"],
                    "removed_bytes": v["removed_bytes"],
                    "functions": [{"contract": f["contract"], "function": f["function"], "names": f["names"]}
                                  for f in v["functions"]],
                    "removed": [], "source": None}
            if v["file"] == res.main and v["status"] in ("ok", "ast_diff_mismatch"):
                spans = removal_spans(data, v["removed_src"], v["sbp_type"])
                item["removed"] = [{"line": _line_of(data, a), "text": data[a:b].decode("utf-8", "replace")}
                                   for a, b in spans]
                item["source"] = apply_removals(data, spans).decode("utf-8", "replace")
            variant_view.append(item)
        files = [{"local_path": name, "contract_uid": "demo", "source_dataset": "demo", "source_ref": name,
                  "sha256": sha}]
        compiler = make_compiler(base=base, cache_dir=cache, variants=variants)
        samples, excluded = label_unit(name, res.version, files, variants, compiler, base=base)
        orig_src = {}                                 # src của hàm trong biến thể → src trong mã gốc
        for v in variants:
            for f in v["functions"]:
                if f.get("function_src_variant"):
                    orig_src[f["function_src_variant"]] = f["function_src"]
        astc = _AstCache(compiler)
        sample_view, graph_labels = [], {}
        for s in samples:
            graph, skip = export_sample(s, astc)
            labels = {n["id"]: n["label"] for n in (graph or {}).get("nodes", []) if not n["virtual"]}
            src = orig_src.get(s["function_src"], s["function_src"]) if s["variant"] == "stripped" else s["function_src"]
            graph_labels[(s["contract"], src)] = {"labels": labels, "kinds": [n["kind"] for n in graph["nodes"]]
                                                  if graph else []}
            sample_view.append({"sample_id": s["sample_id"].replace("demo__", "", 1), "variant": s["variant"],
                                "contract": s["contract"], "function": s["function"],
                                "neutral_source": s["neutral_source"], "sbp": [x["name"] for x in s["sbp"]],
                                "positives": sum(1 for x in s["statement_labels"] if x["label"] == 1),
                                "calls": len(s["statement_calls"]), "graph_ok": graph is not None,
                                "graph_skip": skip[0] if skip else None})
        return {"solc_version": res.version, "counts": counts, "hits": hits, "variants": variant_view,
                "samples": sample_view,
                "excluded": [{"contract": e["contract"], "function": e["function"], "reason": e["excluded_reason"],
                              "detail": e.get("detail") or ""} for e in excluded],
                "_labels": graph_labels}


# ---------------------------------------------------------------------------
# Đồ thị và điểm trên mã gốc
# ---------------------------------------------------------------------------

def _graph_view(g: dict[str, Any], text_of) -> dict[str, Any]:
    from sbpvd.features.stmt_types import STMT_TYPES, loop_blocks, statement_type_ids

    type_ids = statement_type_ids(g["nodes"])
    nodes = []
    for n, tid in zip(g["nodes"], type_ids):
        item = {"id": n["id"], "kind": n["kind"], "virtual": n["virtual"], "stmt_type": STMT_TYPES[tid]}
        if not n["virtual"]:
            item.update(span=n["span"], code=" ".join(text_of(n["src"]).split()), call_kind=n["call_kind"],
                        writes_state=n["writes_state"], unreachable=n["unreachable"], truncated=n["truncated"],
                        ast=n["ast"])
        nodes.append(item)
    return {"nodes": nodes, "edges": g["edges"], "loops": loop_blocks(g["nodes"], g["edges"])}


def build_journey(source: bytes, filename: str, bank: ModelBank | None = None, *, compiler=compile_with_d02,
                  with_data: bool = True) -> dict[str, Any]:
    """Kết quả mọi bước chạy trực tiếp cho một tệp: dữ liệu, đồ thị, điểm của từng mô hình."""
    from sbpvd.solidity.ast_loader import SolidityAst

    models = bank.ensure() if bank is not None else []
    if not models:
        raise DemoError(ExitCode.NO_SCORER, "không có mô hình nào để chấm điểm (thiếu checkpoint final)")
    data_steps = run_data_steps(source, filename) if with_data else None
    graphs_by_fn: dict[tuple[str, str], dict[str, Any]] = {}
    captured: list[dict] = []

    def capture(graphs: list[dict]) -> dict[tuple[str, int], float]:
        captured.extend(graphs)
        return {(g["graph_id"], n["id"]): 0.0 for g in graphs for n in g["nodes"]}

    compiled: list[tuple[dict, dict[str, bytes], str]] = []

    def keep(p: Path) -> tuple[dict, dict[str, bytes], str]:
        compiled.append(compiler(p))
        return compiled[-1]

    with tempfile.TemporaryDirectory(prefix="sbpvd-journey-") as tmp:
        path = Path(tmp) / _clean_name(filename)
        path.write_bytes(source)
        report = analyze(path, compiler=keep, scorer=capture, threshold=0.0)
    output, contents, version = compiled[-1]
    ast = SolidityAst(output, contents, version)
    scores = {m["method"]: m["scorer"](captured) for m in models}
    labels = (data_steps or {}).pop("_labels", {}) if data_steps else {}
    functions = []
    for g in captured:
        view = _graph_view(g, ast.text)
        key = (g["contract"], g["function_src"])
        lab = labels.get(key)
        aligned = lab is not None and lab["kinds"] == [n["kind"] for n in g["nodes"]]
        for n in view["nodes"]:
            if n["virtual"]:
                continue
            n["label"] = lab["labels"].get(n["id"], 0) if aligned else None
            n["scores"] = {m: round(float(scores[m][(g["graph_id"], n["id"])]), 4) for m in scores}
        functions.append({"contract": g["contract"], "function": g["function"],
                          "sample": "có nhãn" if aligned else None, **view})
        graphs_by_fn[key] = view
    order = sorted(range(len(functions)), key=lambda i: min((n["span"]["start_line"] for n in functions[i]["nodes"]
                                                             if not n["virtual"]), default=0))
    return {"file": report.file, "solc_version": report.solc_version, "source": contents[report.file].decode("utf-8", "replace"),
            "models": [{k: v for k, v in m.items() if k != "scorer"} for m in models],
            "data": data_steps, "functions": [functions[i] for i in order], "skipped": report.skipped}


# ---------------------------------------------------------------------------
# Số liệu tổng: chỉ đọc tệp sinh tự động
# ---------------------------------------------------------------------------

def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _int(text: str) -> int | None:
    m = re.match(r"\s*([\d.,]+)", text or "")
    if not m:
        return None
    digits = re.sub(r"[.,]", "", m.group(1))
    return int(digits) if digits.isdigit() else None


def total_row(path: Path) -> list[tuple[str, str]] | None:
    """Cặp (tiêu đề cột, giá trị) của dòng ``**Tổng**`` đầu tiên trong một bảng Markdown."""
    if not path.exists():
        return None
    header: list[str] | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            header = None
            continue
        cells = _cells(line)
        if header is None:
            header = cells
        elif cells and cells[0] == "**Tổng**":
            return list(zip(header, cells))
    return None


def _pick(pairs: list[tuple[str, str]] | None, name: str, nth: int = 0) -> int | None:
    found = [v for k, v in (pairs or []) if k == name]
    return _int(found[nth]) if len(found) > nth else None


def _kv(path: Path, key: str) -> int | None:
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = _cells(line) if line.startswith("|") else []
        if len(cells) >= 2 and cells[0] == key:
            return _int(cells[1])
    return None


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _vi(n: Any) -> str:
    return f"{n:,}".replace(",", ".") if isinstance(n, int) else "?"


def data_funnel(root: Path = ROOT) -> dict[str, Any]:
    rep = root / "docs" / "reports"
    comp, det = total_row(rep / "compile-stats.md"), total_row(rep / "sbp-detect-stats.md")
    strip, lab = total_row(rep / "sbp-strip-stats.md"), total_row(rep / "label-stats.md")
    stats = _json(root / "results" / "data-stats.json") or {}
    counts = stats.get("counts", {})
    steps = [
        {"code": "D-01", "label": "Tệp nguồn thu thập", "value": _pick(comp, "Tệp"),
         "note": "hai nguồn: sbp_dataset và smartbugs_wild"},
        {"code": "D-02", "label": "Tệp biên dịch được", "value": _pick(comp, "Tệp ok"), "note": "chọn solc theo pragma"},
        {"code": "D-03", "label": "Hàm được xét", "value": _pick(det, "Hàm được xét"), "note": "tìm khóa SBP"},
        {"code": "D-03", "label": "Hàm có khóa SBP được nhận", "value": _pick(det, "Hàm có SBP được nhận"),
         "note": f"R1a {_vi(_pick(det, 'Có R1a'))} · R1b {_vi(_pick(det, 'Có R1b'))}"},
        {"code": "D-04", "label": "Biến thể gỡ khóa hợp lệ", "value": _pick(strip, "ok"),
         "note": f"trên {_vi(_pick(strip, 'Biến thể'))} biến thể: biên dịch lại và so AST"},
        {"code": "D-05", "label": "Mẫu hàm có nhãn", "value": _pick(lab, "Mẫu"),
         "note": f"{_vi(_pick(lab, 'Nhãn 1'))} câu lệnh nhãn 1"},
        {"code": "G-04", "label": "Đồ thị graph-v1", "value": _kv(rep / "graph-stats.md", "Đồ thị xuất ra"),
         "note": "0 lỗi validator"},
        {"code": "D-06", "label": "Sau lọc trùng (data-v1)", "value": counts.get("samples_kept"),
         "note": f"{_vi(counts.get('contracts_kept'))} hợp đồng, {_vi(counts.get('groups'))} nhóm"},
    ]
    splits = {k: {kk: v.get(kk) for kk in ("graphs", "contracts", "statements", "positives")}
              for k, v in (stats.get("splits") or {}).items()}
    audit = stats.get("audit") or {}
    return {"steps": [s for s in steps if s["value"] is not None], "splits": splits, "audit": audit,
            "tag": stats.get("tag"), "manifest_sha256": stats.get("manifest_sha256")}


def error_causes(root: Path = ROOT) -> dict[str, Any] | None:
    path = root / "results" / "analysis" / "error-causes.csv"
    if not path.exists():
        return None
    with path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    total = Counter(r["cause"] for r in rows if r.get("cause"))
    by = Counter((r["method"], r["kind"], r["cause"]) for r in rows if r.get("cause"))
    methods = sorted({r["method"] for r in rows}, key=lambda m: MODEL_ORDER.index(m) if m in MODEL_ORDER else 99)
    return {"n": len(rows), "graders": sorted({r.get("nguoi_phan_loai", "") for r in rows} - {""}),
            "causes": [{"cause": c, "label": CAUSE_LABELS.get(c, c), "n": total[c]}
                       for c in CAUSE_LABELS if total[c]],
            "by": [{"method": m, "kind": k, "cause": c, "n": by[(m, k, c)]}
                   for m in methods for k in ("FP", "FN") for c in CAUSE_LABELS if by[(m, k, c)]]}


def reproducibility(root: Path = ROOT) -> dict[str, Any]:
    verify = _json(root / "results" / "verify.json")
    tol = _json(root / "results" / "tolerance-gpu.json") or {}
    rep = _json(root / "results" / "reproduce" / "main-ssgnn-s1-5bb645af.json") or {}
    return {"verify": verify,
            "tolerance": {k: tol.get(k) for k in ("run_id", "k", "device", "gpu", "tolerance", "mean", "registry")}
            if tol else None,
            "reproduce": {k: rep.get(k) for k in ("run_id", "device", "split", "verdict", "compare", "best_epoch")}
            if rep else None}


def task_map(root: Path = ROOT) -> list[dict[str, str]]:
    """Mọi việc trong bảng trạng thái (``plan/trang-thai-cong-viec.md``): mã, tên, trạng thái."""
    path = root.parent / "plan" / "trang-thai-cong-viec.md"
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = _cells(line) if line.startswith("|") else []
        if len(cells) >= 5 and re.fullmatch(r"[A-Z]-\d{2}", cells[0]):
            status = next((c for c in cells if re.search(r"✅|🟩|🟦|⬜", c)), "")
            out.append({"code": cells[0], "name": cells[1], "status": status.split("(")[0].strip()})
    return out


def overview(root: Path = ROOT) -> dict[str, Any]:
    from sbpvd.demo import webapp

    boot = webapp.read_bootstrap(root) or []
    for b in boot:
        q = QUESTIONS.get(b["other"])
        b["question"], b["asks"] = (q if q else ("", ""))
    x01 = _json(root / "results" / "x01" / "bootstrap.json") or []
    x01 = [{"base": r["base"], "other": r["other"], "label": MODEL_LABELS.get(r["other"], (r["other"],))[0],
            "base_label": MODEL_LABELS.get(r["base"], (r["base"],))[0], "mean": round(r["mean"], 4),
            "low": round(r["low"], 4), "high": round(r["high"], 4), "changes": r.get("changes", "")}
           for r in x01 if all(isinstance(r.get(k), (int, float)) for k in ("mean", "low", "high"))]
    return {"funnel": data_funnel(root), "metrics": webapp.read_metrics(root), "bootstrap": boot, "x01": x01,
            "errors": error_causes(root), "repro": reproducibility(root), "tasks": task_map(root)}


# ---------------------------------------------------------------------------
# Bản HTML tĩnh dự phòng
# ---------------------------------------------------------------------------

def sample_source(sid: str, root: Path = ROOT) -> tuple[str, bytes]:
    from sbpvd.demo.webapp import find_samples

    s = find_samples(root).get(sid)
    if sid not in JOURNEY_SAMPLES or not s or s["path"] is None:
        raise DemoError(ExitCode.FILE_NOT_FOUND, f"không có mẫu {sid} cho trang toàn trình")
    return s["file"], s["path"].read_bytes()


def snapshot_html(journeys: dict[str, dict], info: dict[str, Any]) -> str:
    """Một tệp HTML tự chứa: CSS, JS của trang toàn trình và dữ liệu đã chạy sẵn."""
    html = (STATIC / "journey.html").read_text(encoding="utf-8")
    css = (STATIC / "journey.css").read_text(encoding="utf-8")
    js = (STATIC / "journey.js").read_text(encoding="utf-8")
    payload = json.dumps({"journeys": journeys, "overview": info}, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("</", "<\\/")
    html = html.replace('<link rel="stylesheet" href="/journey.css">', f"<style>\n{css}\n</style>")
    html = html.replace('<script src="/journey.js"></script>',
                        f"<script>window.SNAPSHOT = {payload};</script>\n<script>\n{js}\n</script>")
    return html


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass
    warnings.filterwarnings("ignore", category=FutureWarning)
    ap = argparse.ArgumentParser(prog="python -m sbpvd.demo.journey", description="Demo toàn trình (R-06).")
    ap.add_argument("--sample", default="d3", choices=JOURNEY_SAMPLES)
    ap.add_argument("--json", action="store_true", help="in toàn bộ kết quả dạng JSON")
    ap.add_argument("--snapshot", action="store_true", help="ghi bản HTML tĩnh cho mọi mẫu của trang")
    ap.add_argument("--out", type=Path, default=SNAPSHOT_OUT)
    ap.add_argument("--device", default="cpu")
    args = ap.parse_args(argv)
    bank = ModelBank(device=args.device)
    try:
        if args.snapshot:
            journeys = {}
            for sid in JOURNEY_SAMPLES:
                fname, data = sample_source(sid)
                journeys[sid] = build_journey(data, fname, bank)
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(snapshot_html(journeys, overview()), encoding="utf-8", newline="\n")
            print(f"[OK ] {args.out.relative_to(ROOT).as_posix() if args.out.is_relative_to(ROOT) else args.out}"
                  f" · {len(journeys)} mẫu · {len(bank.models)} mô hình")
            return 0
        fname, data = sample_source(args.sample)
        j = build_journey(data, fname, bank)
    except DemoError as exc:
        print(f"[LỖI {int(exc.code)}] {exc.message}", file=sys.stderr)
        return int(exc.code)
    if args.json:
        print(json.dumps(j, ensure_ascii=False, indent=1))
        return 0
    d = j["data"]
    print(f"{j['file']} · solc {j['solc_version']} · {len(j['models'])} mô hình")
    for h in d["hits"]:
        print(f"  SBP {h['type']} {h['name']} ({h['contract']}.{h['function']}, dòng {h['line']}): "
              f"{'nhận' if h['accepted'] else 'từ chối: ' + str(h['reject_reason'])}")
    for v in d["variants"]:
        print(f"  biến thể {v['variant']}: {v['status']}" + (f" ({v['reason']})" if v["reason"] else ""))
    for s in d["samples"]:
        print(f"  mẫu {s['sample_id']}: {s['variant']}, {s['positives']} câu lệnh nhãn 1")
    for e in d["excluded"]:
        print(f"  loại {e['contract']}.{e['function']}: {e['reason']}")
    for f in j["functions"]:
        print(f"  {f['contract']}.{f['function']}:")
        for n in f["nodes"]:
            if n["virtual"]:
                continue
            sc = " ".join(f"{m}={n['scores'][m]:.3f}" for m in n["scores"])
            print(f"    dòng {n['span']['start_line']:>3} [{n['stmt_type']}] nhãn={n['label']} {sc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
