"""Phân tích lỗi (E-05): phiếu phân loại nguyên nhân, kiểm tra phiếu, sinh ``docs/reports/error-analysis.md``.

Giao thức: ``docs/specs/error-analysis-protocol.md``. Chạy trong ``implement/`` sau khi ``run_full`` xong::

    python -m sbpvd.eval.error_analysis sheet     # phiếu từ runs/analysis/error-samples.jsonl (bước 9 của run_full)
    python -m sbpvd.eval.error_analysis check     # kiểm tra phiếu đã điền
    python -m sbpvd.eval.error_analysis report    # sinh báo cáo; thiếu đầu vào thì ghi "chưa chạy"

Phiếu CSV (``results/analysis/error-causes.csv``) không chứa mã nguồn nên lên Git được. Phiếu đọc kèm mã
(``runs/analysis/error-cards.md``) và báo cáo chỉ chép mã của mẫu SmartBugs-wild: ``sbp_dataset`` không có giấy phép.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import statistics
import sys
from pathlib import Path
from typing import Any

CAUSES = ("loi_anh_xa", "nhieu_nhan", "cau_truc", "thieu_ngu_canh", "loi_mo_hinh")
CAUSE_NAMES = {"loi_anh_xa": "Lỗi ánh xạ", "nhieu_nhan": "Nhiễu nhãn", "cau_truc": "Cấu trúc không hỗ trợ",
               "thieu_ngu_canh": "Thiếu ngữ cảnh ngoài hàm", "loi_mo_hinh": "Lỗi mô hình"}
GROUPS = (("ssgnn", "FP"), ("ssgnn", "FN"), ("b0b", "FP"), ("b0b", "FN"))
METHOD_NAMES = {"ssgnn": "SS-GNN", "b2": "B2", "b3": "B3", "b0a": "B0a", "b0b": "B0b", "b1": "B1 (Slither)"}
FILL_COLUMNS = ("cause", "khong_chac", "minh_hoa", "ghi_chu", "nguoi_phan_loai")
COLUMNS = ("item_id", "method", "kind", "run_id", "graph_id", "node_id", "source", "call_kind", "neutral_source",
           "auto_label", "manual_label", "audit_category", "score", "threshold") + FILL_COLUMNS
MAX_ILLUSTRATIONS = 4
ILLUSTRATION_MAX_LINES = 30

DEFAULT_SAMPLES = Path("runs/analysis/error-samples.jsonl")
DEFAULT_SHEET = Path("results/analysis/error-causes.csv")
DEFAULT_CARDS = Path("runs/analysis/error-cards.md")
DEFAULT_ANALYSIS = Path("results/analysis.json")
DEFAULT_REPORT = Path("docs/reports/error-analysis.md")


class ErrorAnalysisError(RuntimeError):
    pass


def source_dataset(sample_id: str) -> str:
    if sample_id.startswith("sbw-"):
        return "smartbugs_wild"
    if sample_id.startswith("sbp-"):
        return "sbp_dataset"
    return "khác"


def _key(r: dict[str, Any]) -> tuple[str, str, str, int]:
    return (r["method"], r["kind"], r["graph_id"], int(r["node_id"]))


def _group_index(method: str, kind: str) -> int:
    return GROUPS.index((method, kind)) if (method, kind) in GROUPS else len(GROUPS)


def load_samples(path: Path) -> list[dict[str, Any]]:
    """Mẫu lỗi của bước 9, sắp theo nhóm (SS-GNN FP, FN, B0b FP, FN) rồi (graph_id, node_id); gán mã ``E001…``."""
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    rows.sort(key=lambda r: (_group_index(r["method"], r["kind"]), r["graph_id"], int(r["node_id"])))
    for i, r in enumerate(rows, 1):
        r["item_id"] = f"E{i:03d}"
    return rows


def _fmt(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:.6f}"
    return str(v)


def sheet_rows(samples: list[dict[str, Any]]) -> list[dict[str, str]]:
    out = []
    for s in samples:
        row = {c: "" for c in COLUMNS}
        row.update({c: _fmt(s.get(c)) for c in COLUMNS if c not in FILL_COLUMNS and c != "source"})
        row["source"] = source_dataset(s["sample_id"])
        out.append(row)
    return out


def read_sheet(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in COLUMNS if c not in (reader.fieldnames or ())]
        if missing:
            raise ErrorAnalysisError(f"{path}: thiếu cột {missing}")
        return [{c: (r.get(c) or "").strip() for c in COLUMNS} for r in reader]


def _write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow(r)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(buf.getvalue(), encoding="utf-8", newline="")


def _code_block(code: str) -> str:
    return "```solidity\n" + (code.rstrip() or "// (không đọc được mã nguồn)") + "\n```"


def cards(samples: list[dict[str, Any]]) -> str:
    """Phiếu đọc cho người phân loại: mỗi mục kèm câu lệnh và mã của cả hàm (có mã nguồn, chỉ để trong runs/)."""
    L = ["# Phiếu đọc phân tích lỗi (E-05)", "",
         "Có mã nguồn của dữ liệu, kể cả `sbp_dataset`: **không đưa lên Git**. Tiêu chí: "
         "`docs/specs/error-analysis-protocol.md`. Điền kết quả vào `results/analysis/error-causes.csv`.", ""]
    for s in samples:
        sp = s.get("span") or {}
        L += [f"## {s['item_id']} · {METHOD_NAMES.get(s['method'], s['method'])} · {s['kind']}", "",
              f"- Hàm: `{s['contract']}.{s['function']}` · tệp `{s['file_path']}` · dòng {sp.get('start_line')}–"
              f"{sp.get('end_line')} · nguồn {source_dataset(s['sample_id'])}",
              f"- `call_kind`: {s.get('call_kind')} · `neutral_source`: {s.get('neutral_source')} · nhãn tự động "
              f"{s['auto_label']} · nhãn tay {s.get('manual_label') or '—'} (D-07: {s.get('audit_category') or '—'})",
              f"- Điểm {s['score']:.4f}, ngưỡng {s['threshold']:.4f}", "", "Câu lệnh:", "", _code_block(s.get("code", "")),
              ""]
        if s.get("function_code"):
            L += [f"Cả hàm (từ dòng {s.get('function_start_line')}):", "", _code_block(s["function_code"]), ""]
    return "\n".join(L) + "\n"


def make_sheet(samples_path: Path, sheet_path: Path, cards_path: Path, force: bool = False) -> int:
    samples = load_samples(samples_path)
    if sheet_path.exists() and not force:
        filled = [r for r in read_sheet(sheet_path) if any(r[c] for c in FILL_COLUMNS)]
        if filled:
            raise ErrorAnalysisError(f"{sheet_path} đã có {len(filled)} dòng được điền; dùng --force nếu muốn ghi đè")
    _write_csv(sheet_path, sheet_rows(samples))
    cards_path.parent.mkdir(parents=True, exist_ok=True)
    cards_path.write_text(cards(samples), encoding="utf-8", newline="\n")
    return len(samples)


def check_sheet(samples: list[dict[str, Any]], rows: list[dict[str, str]]) -> list[str]:
    """Danh sách lỗi của phiếu đã điền (rỗng là đạt)."""
    issues = []
    want = {_key(s): s["item_id"] for s in samples}
    got = {}
    for r in rows:
        try:
            got[_key(r)] = r["item_id"]
        except (KeyError, ValueError):
            issues.append(f"{r.get('item_id')}: thiếu hoặc sai method/kind/graph_id/node_id")
    if set(want) != set(got):
        issues.append(f"tập mục khác error-samples.jsonl: thiếu {len(set(want) - set(got))}, "
                      f"thừa {len(set(got) - set(want))}")
    for r in rows:
        i = r["item_id"]
        if r["cause"] not in CAUSES:
            issues.append(f"{i}: cause '{r['cause']}' không thuộc {', '.join(CAUSES)}")
        for c in ("khong_chac", "minh_hoa"):
            if r[c] not in ("", "x"):
                issues.append(f"{i}: {c} chỉ được để trống hoặc 'x'")
        for c in ("ghi_chu", "nguoi_phan_loai"):
            if not r[c]:
                issues.append(f"{i}: thiếu {c}")
    n_ill = sum(r["minh_hoa"] == "x" for r in rows)
    if n_ill > MAX_ILLUSTRATIONS:
        issues.append(f"{n_ill} mục minh_hoa, tối đa {MAX_ILLUSTRATIONS}")
    return issues


# ---------------------------------------------------------------------------
# Báo cáo
# ---------------------------------------------------------------------------

def _num(x: float | None, digits: int = 3) -> str:
    return "—" if x is None else f"{x:.{digits}f}".replace(".", ",")


def _pct(k: int, n: int) -> str:
    return "—" if not n else f"{100 * k / n:.1f}%".replace(".", ",")


def _cell(k: int, n: int) -> str:
    return f"{k} ({_pct(k, n)})" if n else "—"


def _audit_section(analysis: dict[str, Any] | None) -> list[str]:
    L = ["## 5. Chỉ số trên tập con đã kiểm tra tay (E5-audit)", ""]
    audit = (analysis or {}).get("audit") or {}
    if not audit:
        return L + ["(chưa chạy: cần `results/analysis.json` từ bước phân tích của `run_full`)", ""]
    L += ["Tập con là 150 câu lệnh test đã kiểm tra tay ở D-07 (75 nhãn 1, 75 nhãn 0 có lời gọi ra ngoài). Tập này "
          "phân tầng, không đại diện cho cả tập test, nên chỉ dùng để so cùng một dự đoán với hai loại nhãn: nhãn tự "
          "động và nhãn tay. Mục `loi_anh_xa` của D-07 không có nhãn tay và bị loại.", "",
          "| Phương pháp | Seed | Run | Số câu lệnh | F1 (nhãn tự động) | P (nhãn tay) | R (nhãn tay) | F1 (nhãn tay) |",
          "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    by_method: dict[str, list[tuple[float, float]]] = {}
    for key in sorted(audit, key=lambda k: (list(METHOD_NAMES).index(k.split(":")[0])
                                            if k.split(":")[0] in METHOD_NAMES else 99, k)):
        a = audit[key]
        method, _, seed = key.partition(":")
        if not a.get("nodes"):
            L.append(f"| {METHOD_NAMES.get(method, method)} | {seed or '—'} | `{a.get('run_id', '')}` | 0 | — | — | — | — |")
            continue
        au, ma = a["auto"], a["manual"]
        L.append(f"| {METHOD_NAMES.get(method, method)} | {seed or '—'} | `{a['run_id']}` | {a['nodes']} | "
                 f"{_num(au['f1'])} | {_num(ma['precision'])} | {_num(ma['recall'])} | {_num(ma['f1'])} |")
        if au["f1"] is not None and ma["f1"] is not None:
            by_method.setdefault(method, []).append((au["f1"], ma["f1"]))
    multi = {m: v for m, v in by_method.items() if len(v) > 1}
    if multi:
        L += ["", "Trung bình ± độ lệch chuẩn theo seed:", "",
              "| Phương pháp | Số seed | F1 (nhãn tự động) | F1 (nhãn tay) |", "| --- | ---: | ---: | ---: |"]
        for m, v in multi.items():
            auto, man = [x[0] for x in v], [x[1] for x in v]
            L.append(f"| {METHOD_NAMES.get(m, m)} | {len(v)} | {_num(statistics.mean(auto))} ± "
                     f"{_num(statistics.stdev(auto))} | {_num(statistics.mean(man))} ± {_num(statistics.stdev(man))} |")
    return L + [""]


def render(samples: list[dict[str, Any]] | None, rows: list[dict[str, str]] | None,
           analysis: dict[str, Any] | None) -> str:
    classified = bool(samples) and bool(rows) and all(r["cause"] for r in rows)
    L = ["# Phân tích cảnh báo nhầm và bỏ sót (E-05)", "",
         "Sinh bằng `python -m sbpvd.eval.error_analysis report`. Không sửa tay. Giao thức: "
         "`docs/specs/error-analysis-protocol.md`.", ""]
    if not classified:
        need = []
        if not samples:
            need.append("`run_full` chạy xong (bước 9 ghi `runs/analysis/error-samples.jsonl`)")
        need.append("phiếu `results/analysis/error-causes.csv` đã điền và qua `check`")
        L += [f"> **Chưa có kết quả.** Cần: {'; '.join(need)}.", ""]
    else:
        who = sorted({r["nguoi_phan_loai"] for r in rows})
        L += [f"**Người phân loại:** {', '.join(who)}."]
        if any("AI" in w for w in who):
            L += ["Người phân loại là tác tử AI, không phải chuyên gia: bảng dưới là đánh giá của một mô hình ngôn ngữ "
                  "theo giao thức viết trước khi có kết quả."]
        L += [""]

    # 1. Mẫu
    L += ["## 1. Mẫu", ""]
    if samples:
        L += ["Lấy trên test của `data-v1`, với run final trong registry: tối đa 30 FP (dự đoán 1, nhãn 0) và 30 FN "
              "(dự đoán 0, nhãn 1) mỗi phương pháp, ngẫu nhiên có seed sau khi sắp theo câu lệnh.", "",
              "| Phương pháp | Run | FP | FN |", "| --- | --- | ---: | ---: |"]
        for m in dict.fromkeys(g[0] for g in GROUPS):
            ms = [s for s in samples if s["method"] == m]
            runs = sorted({s["run_id"] for s in ms})
            L.append(f"| {METHOD_NAMES.get(m, m)} | {', '.join(f'`{r}`' for r in runs) or '—'} | "
                     f"{sum(s['kind'] == 'FP' for s in ms)} | {sum(s['kind'] == 'FN' for s in ms)} |")
        L += [""]
    else:
        L += ["(chưa chạy)", ""]

    # 2. Nguyên nhân
    L += ["## 2. Nguyên nhân", ""]
    if classified:
        by = {(r["method"], r["kind"]): [x for x in rows if (x["method"], x["kind"]) == (r["method"], r["kind"])]
              for r in rows}
        groups = [g for g in GROUPS if g in by]
        head = " | ".join(f"{METHOD_NAMES.get(m, m)} {k}" for m, k in groups)
        L += [f"| Nguyên nhân | {head} | Tổng |", "| --- | " + " | ".join("---:" for _ in groups) + " | ---: |"]
        for c in CAUSES:
            cells = [_cell(sum(x["cause"] == c for x in by[g]), len(by[g])) for g in groups]
            L.append(f"| {CAUSE_NAMES[c]} (`{c}`) | {' | '.join(cells)} | "
                     f"{_cell(sum(x['cause'] == c for x in rows), len(rows))} |")
        unsure = sum(r["khong_chac"] == "x" for r in rows)
        L += ["", f"Mục đánh dấu không chắc: {unsure}/{len(rows)}.", ""]

        # 3. Theo loại lời gọi
        L += ["## 3. Nguyên nhân theo loại lời gọi", "",
              "| `call_kind` | Số mẫu | " + " | ".join(f"`{c}`" for c in CAUSES) + " |",
              "| --- | ---: | " + " | ".join("---:" for _ in CAUSES) + " |"]
        kinds = sorted({r["call_kind"] or "(không có)" for r in rows})
        for k in kinds:
            sub = [r for r in rows if (r["call_kind"] or "(không có)") == k]
            L.append(f"| `{k}` | {len(sub)} | " + " | ".join(str(sum(r['cause'] == c for r in sub)) for c in CAUSES)
                     + " |")
        L += [""]

        # 4. Đối chiếu D-07
        L += ["## 4. Đối chiếu với kiểm tra nhãn (D-07)", ""]
        overlap = [r for r in rows if r["audit_category"]]
        if overlap:
            L += [f"{len(overlap)} mẫu nằm trong 150 câu lệnh đã kiểm tra tay ở D-07 (`docs/reports/label-audit.md`).",
                  "", "| Mục | Nhóm | Mã D-07 | Nhãn tay | Nguyên nhân |", "| --- | --- | --- | --- | --- |"]
            for r in overlap:
                L.append(f"| {r['item_id']} | {METHOD_NAMES.get(r['method'], r['method'])} {r['kind']} | "
                         f"`{r['audit_category']}` | {r['manual_label'] or '—'} | `{r['cause']}` |")
        else:
            L += ["Không mẫu nào nằm trong 150 câu lệnh đã kiểm tra tay ở D-07."]
        L += [""]
    else:
        L += ["(chưa chạy)", "", "## 3. Nguyên nhân theo loại lời gọi", "", "(chưa chạy)", "",
              "## 4. Đối chiếu với kiểm tra nhãn (D-07)", "", "(chưa chạy)", ""]

    # 5. E5-audit
    L += _audit_section(analysis)

    # 6. Ca minh họa
    L += ["## 6. Ca minh họa", ""]
    chosen = [r for r in (rows or []) if r["minh_hoa"] == "x"] if classified else []
    if chosen:
        by_key = {_key(s): s for s in samples or []}
        for r in chosen:
            s = by_key[_key(r)]
            sp = s.get("span") or {}
            L += [f"### {r['item_id']} · {METHOD_NAMES.get(r['method'], r['method'])} {r['kind']} · "
                  f"{CAUSE_NAMES[r['cause']]}", "",
                  f"- `{s['contract']}.{s['function']}`, dòng {sp.get('start_line')}, `call_kind` {s.get('call_kind')}, "
                  f"nhãn tự động {s['auto_label']}, điểm {_num(s['score'])} (ngưỡng {_num(s['threshold'])})",
                  f"- Căn cứ: {r['ghi_chu']}" + (" (không chắc)" if r["khong_chac"] == "x" else ""), ""]
            if r["source"] == "smartbugs_wild":
                code = s.get("function_code") or s.get("code") or ""
                lines = code.splitlines()
                if len(lines) > ILLUSTRATION_MAX_LINES:
                    code = s.get("code") or ""
                L += [_code_block(code), ""]
            else:
                L += ["Mã không chép vào báo cáo: mẫu thuộc `sbp_dataset`, bộ dữ liệu không có giấy phép.", ""]
    else:
        L += ["(chưa chọn)" if classified else "(chưa chạy)", ""]

    # 7. Hạn chế
    L += ["## 7. Hạn chế của phân tích", "",
          "- Mỗi nhóm chỉ có tối đa 30 mẫu: tỷ lệ theo nguyên nhân là ước lượng thô.",
          "- Một người phân loại, không đo độ đồng thuận; mã được định nghĩa trước khi có kết quả "
          "(`error-analysis-protocol.md`).",
          "- Mẫu lấy trên test chỉ để mô tả lỗi; không dùng để chọn ngưỡng, siêu tham số hay sửa mô hình.", ""]
    return "\n".join(L)


def report(samples_path: Path, sheet_path: Path, analysis_path: Path, out: Path) -> str:
    samples = load_samples(samples_path) if samples_path.exists() else None
    rows = read_sheet(sheet_path) if sheet_path.exists() else None
    if samples and rows and any(r["cause"] for r in rows):
        issues = check_sheet(samples, rows)
        if issues:
            raise ErrorAnalysisError("phiếu chưa đạt `check`: " + "; ".join(issues[:5]))
    analysis = json.loads(analysis_path.read_text(encoding="utf-8")) if analysis_path.exists() else None
    text = render(samples, rows, analysis)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")
    return text


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="python -m sbpvd.eval.error_analysis", description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("sheet", "check", "report"):
        sp = sub.add_parser(name)
        sp.add_argument("--samples", type=Path, default=DEFAULT_SAMPLES)
        sp.add_argument("--sheet", type=Path, default=DEFAULT_SHEET)
        if name == "sheet":
            sp.add_argument("--cards", type=Path, default=DEFAULT_CARDS)
            sp.add_argument("--force", action="store_true", help="ghi đè phiếu đã điền")
        if name == "report":
            sp.add_argument("--analysis", type=Path, default=DEFAULT_ANALYSIS)
            sp.add_argument("--out", type=Path, default=DEFAULT_REPORT)
    args = p.parse_args(argv)
    try:
        if args.cmd == "sheet":
            n = make_sheet(args.samples, args.sheet, args.cards, args.force)
            print(f"Đã ghi {args.sheet} ({n} mục) và {args.cards}")
        elif args.cmd == "check":
            issues = check_sheet(load_samples(args.samples), read_sheet(args.sheet))
            for i in issues:
                print(f"[LỖI] {i}")
            print(f"[{'OK' if not issues else 'LỖI'}] {args.sheet}: {len(issues)} lỗi")
            return 0 if not issues else 1
        else:
            report(args.samples, args.sheet, args.analysis, args.out)
            print(f"Đã ghi {args.out}")
    except (ErrorAnalysisError, OSError, ValueError) as exc:
        print(f"[LỖI] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
