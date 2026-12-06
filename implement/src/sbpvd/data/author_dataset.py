"""Kiểm kê và đối chiếu bộ dữ liệu của tác giả (việc D-10; kế hoạch mục C, A.6; sổ căn cứ NTC-02…NTC-05, CXM-12).

Đầu vào là tệp nén ``sbp_dataset_src_6K.tar.gz`` đã tải và ghim sha256 ở D-01 (``configs/data.yaml``). Script chỉ
**đọc** tệp nén và các thư mục D-01 đã giải nén; không chạy mã nào trong đó. Mã Solidity chỉ được đưa cho solc để
lấy AST (D-02), giống mọi tệp khác của corpus.

Ba bước, mỗi bước ghi kết quả vào ``data/author/`` (không vào Git):

1. ``inventory``: đếm thẳng trong tệp nén — thư mục, loại tệp, ``total_sbp.json`` (nhãn SBP của tác giả cho từng
   hàm), ``download_done.txt`` và ``compile.json`` (tệp chính, phiên bản solc, trạng thái biên dịch của tác giả),
   phân bố loại nhãn và phiên bản solc.
2. ``resolve``: với mỗi thư mục có nhãn, biên dịch lại tệp chính bằng đúng phiên bản solc tác giả ghi (dùng cache
   D-02). ``function_id``/``expr_id`` của tác giả là id nút AST của solc nên tra được vị trí byte của hàm và của biểu
   thức mang nhãn. Với hàm có nhãn ``nonReentrant``, tìm thêm câu lệnh chứa mỗi biểu thức mang nhãn bằng
   ``enclosing_statement`` của G-02 (cùng định nghĩa câu lệnh với nhãn L1 của nhóm).
3. ``compare``: so với D-03 (``data/sbp_hits.jsonl``), D-04 (``data/variants/variants.jsonl``) và D-05
   (``data/samples/``), xếp mọi khác biệt vào các dạng lệch định nghĩa ở ``MISMATCH``; sinh
   ``docs/reports/author-dataset.md``.

Khóa nối hai bên là (thư mục, tệp định nghĩa hàm, byte đầu của hàm): byte đầu không đổi giữa các phiên bản solc và
không đổi khi D-04 gỡ khóa (phần bị xóa nằm sau byte đầu của hàm).

Dùng::

    python -m sbpvd.data.author_dataset all          # cả ba bước rồi sinh báo cáo
    python -m sbpvd.data.author_dataset inventory    # chỉ bước 1
    python -m sbpvd.data.author_dataset report       # sinh lại báo cáo từ data/author/*.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tarfile
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Iterator

ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw" / "sbp_dataset"
OUT_DIR = DATA_DIR / "author"
INVENTORY_PATH = OUT_DIR / "inventory.json"
RESOLVED_PATH = OUT_DIR / "author_functions.jsonl"
RESOLVE_RUN_PATH = OUT_DIR / "resolve_run.json"
COMPARE_PATH = OUT_DIR / "compare.json"
HITS_PATH = DATA_DIR / "sbp_hits.jsonl"
VARIANTS_PATH = DATA_DIR / "variants" / "variants.jsonl"
SAMPLES_PATH = DATA_DIR / "samples" / "sbp_dataset.jsonl"
EXCLUDED_PATH = DATA_DIR / "samples" / "excluded.jsonl"
REPORT_PATH = ROOT / "docs" / "reports" / "author-dataset.md"

SOURCE = "sbp_dataset"
LOCK_LABEL = "nonReentrant"
# Nhãn của tác giả gắn ở biểu thức lời gọi; đem so với câu lệnh L1 của nhóm.
CALL_LABELS = ("low-level call", "transaction order dependency")

# Các dạng lệch. Mỗi hàm hoặc mỗi câu lệnh khác nhau giữa hai bên rơi vào đúng một dạng.
MISMATCH: dict[str, str] = {
    # Hàm tác giả gán nonReentrant (phía tác giả → phía nhóm)
    "F0": "Khớp: nhóm cũng nhận SBP và có mẫu stripped",
    "F1": "Nhóm nhận SBP nhưng D-05 loại hàm (lý do theo P-02 mục 8)",
    "F2": "Nhóm thấy modifier nhưng D-03 từ chối (không phải khóa theo P-02 mục 3)",
    "F3": "Nhóm biên dịch được hàm nhưng D-03 không thấy SBP",
    "F4": "Tệp chứa hàm không biên dịch được ở D-02, hoặc biến thể D-04 hỏng",
    "F5": "Không dựng lại được vị trí của tác giả (tệp chính không biên dịch được, hoặc id không trỏ tới hàm)",
    # Hàm nhóm nhận SBP (phía nhóm → phía tác giả)
    "G1": "Thư mục không có nhãn của tác giả (không có total_sbp.json)",
    "G2": "Khóa viết trong thân hàm (R1b): tác giả không gán nonReentrant",
    "G3": "Modifier khóa không tên nonReentrant (R1a, tên khác)",
    "G4": "Modifier nonReentrant, tác giả không gán cho hàm này",
    # Vị trí nhãn trong hàm khớp F0
    "P1": "Tác giả đặt nhãn nonReentrant ở nút modifier (v_modifier), nhóm đặt ở câu lệnh có lời gọi ra ngoài",
    "S0": "Câu lệnh tác giả gán nhãn lời gọi cũng là câu lệnh nhãn 1 của nhóm",
    "S1": "Câu lệnh tác giả gán nhãn lời gọi, nhóm gán 0 (không coi là lời gọi ra ngoài)",
    "S2": "Biểu thức tác giả gán nhãn lời gọi nằm ngoài thân hàm (trong modifier), không có câu lệnh",
    "S3": "Câu lệnh nhãn 1 của nhóm, tác giả không gán nhãn lời gọi ở câu lệnh này",
}


# ---------------------------------------------------------------------------
# Tiện ích
# ---------------------------------------------------------------------------

def _source_config() -> dict[str, Any]:
    import yaml

    data = yaml.safe_load((ROOT / "configs" / "data.yaml").read_text(encoding="utf-8"))
    return next(s for s in data["sources"] if s["name"] == SOURCE)


def archive_path() -> Path:
    return DATA_DIR / "archives" / _source_config()["archive"]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _jsonl(path: Path) -> Iterator[dict[str, Any]]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def _write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _start_len(src: str) -> tuple[int, int]:
    a, b, _ = src.split(":")
    return int(a), int(b)


def _minor(ver: str) -> str:
    return ".".join(ver.split(".")[:2]) if ver else "?"


# ---------------------------------------------------------------------------
# Bước 1: kiểm kê
# ---------------------------------------------------------------------------

def inventory(archive: Path, expected_sha256: str | None = None) -> dict[str, Any]:
    """Đếm nội dung tệp nén. Chỉ đọc JSON nhỏ trong đó; không giải nén ra đĩa, không chạy gì."""
    sha = sha256_file(archive)
    if expected_sha256 and sha != expected_sha256:
        raise ValueError(f"sha256 tệp nén {sha} khác giá trị ghim {expected_sha256}")
    dirs: dict[str, Counter] = defaultdict(Counter)
    ext = Counter()
    meta_files = Counter()
    labels = Counter()
    label_functions = Counter()
    lib_api = Counter()
    sbp_per_fn = Counter()
    versions_done = Counter()
    versions_na = Counter()
    status_done = Counter()
    status_na = Counter()
    n_functions = 0
    contracts: set[tuple[str, str]] = set()
    lock_contracts: set[tuple[str, str]] = set()
    lock_dirs: set[str] = set()
    files_bytes = 0
    with tarfile.open(archive) as tar:
        for m in tar:
            parts = PurePosixPath(m.name).parts
            if len(parts) < 3 or not m.isfile():
                continue
            d, base = parts[1], parts[-1]
            e = base.rsplit(".", 1)[-1].lower() if "." in base else "(không đuôi)"
            ext[e] += 1
            dirs[d][e] += 1
            if e == "sol" or base == "main":         # tệp ``main`` không đuôi cũng là mã Solidity
                files_bytes += m.size
                dirs[d]["_solidity"] += 1
                if base == "main":
                    meta_files["main"] += 1
            if base in ("total_sbp.json", "download_done.txt", "compile.json"):
                meta_files[base] += 1
                obj = json.loads(tar.extractfile(m).read().decode("utf-8"))  # type: ignore[union-attr]
                if base == "download_done.txt":
                    status_done[obj.get("compile")] += 1
                    versions_done[_minor(obj.get("ver", ""))] += 1
                    dirs[d]["_done"] += 1
                elif base == "compile.json":
                    status_na[obj.get("compile")] += 1
                    versions_na[_minor(obj.get("ver", ""))] += 1
                    dirs[d]["_compile_json"] += 1
                else:
                    dirs[d]["_labels"] += 1
                    for f in obj.values():
                        n_functions += 1
                        contracts.add((d, f["contract_name"]))
                        kinds = set()
                        for s in f.get("function_sbp_infos", []):
                            li = s["lable_infos"]
                            labels[li["label"]] += 1
                            kinds.add(li["label"])
                            if li["label"] == LOCK_LABEL:
                                lib_api[f"{li['sbp_lib']}.{li['sbp_api']}"] += 1
                        for k in kinds:
                            label_functions[k] += 1
                        sbp_per_fn[min(len(f.get("function_sbp_infos", [])), 5)] += 1
                        if LOCK_LABEL in kinds:
                            lock_contracts.add((d, f["contract_name"]))
                            lock_dirs.add(d)
    with_sol = sum(1 for c in dirs.values() if c["_solidity"])
    return {
        "archive": archive.name, "sha256": sha, "bytes": archive.stat().st_size,
        "dirs": len(dirs), "dirs_with_solidity": with_sol,
        "dirs_with_labels": sum(1 for c in dirs.values() if c["_labels"]),
        "dirs_compile_json_only": sum(1 for c in dirs.values() if c["_compile_json"] and not c["_labels"]),
        "dirs_without_meta": sum(1 for c in dirs.values() if not (c["_labels"] or c["_done"] or c["_compile_json"])),
        "files_by_ext": dict(ext), "sol_bytes": files_bytes, "meta_files": dict(meta_files),
        "download_done_status": dict(status_done), "compile_json_status": dict(status_na),
        "solc_minor_labeled": dict(versions_done), "solc_minor_unlabeled": dict(versions_na),
        "functions": n_functions, "contracts": len(contracts),
        "labels": dict(labels), "label_functions": dict(label_functions),
        "sbp_per_function": {str(k): v for k, v in sorted(sbp_per_fn.items())},
        "lock_lib_api": dict(lib_api), "lock_dirs": len(lock_dirs), "lock_contracts": len(lock_contracts),
    }


# ---------------------------------------------------------------------------
# Bước 2: dựng lại vị trí nhãn của tác giả
# ---------------------------------------------------------------------------

def _index_nodes(output: dict[str, Any]) -> dict[int, tuple[str, str, str]]:
    """id → (nodeType, tên nguồn, src) cho mọi nút AST, duyệt không đệ quy."""
    paths = {int(e["id"]): name for name, e in output["sources"].items()}
    out: dict[int, tuple[str, str, str]] = {}
    stack: list[Any] = [e["ast"] for e in output["sources"].values()]
    while stack:
        n = stack.pop()
        if isinstance(n, dict):
            if "id" in n and "nodeType" in n and "src" in n:
                idx = int(n["src"].split(":")[2])
                out[n["id"]] = (n["nodeType"], paths.get(idx, "?"), n["src"])
            stack.extend(v for v in n.values() if isinstance(v, (dict, list)))
        elif isinstance(n, list):
            stack.extend(v for v in n if isinstance(v, (dict, list)))
    return out


def resolve_dir(d: str, raw_dir: Path = RAW_DIR, cache_dir: Path | None = None) -> dict[str, Any]:
    """Các hàm có nhãn của một thư mục, kèm vị trí byte (và câu lệnh với hàm nonReentrant)."""
    from sbpvd.solidity.compile import CACHE_DIR, compile_file

    base = raw_dir / d
    done = json.loads((base / "download_done.txt").read_text(encoding="utf-8"))
    total = json.loads((base / "total_sbp.json").read_text(encoding="utf-8"))
    head = {"dir": d, "main": done.get("name"), "solc": done.get("ver")}
    res = compile_file(base / done["name"], done["ver"], cache_dir=cache_dir or CACHE_DIR)
    if not res.ok:
        return {**head, "status": f"compile_error:{res.error_kind}", "functions": [
            {"key": k, "function": f["function_name"], "contract": f["contract_name"],
             "labels": sorted({s["lable_infos"]["label"] for s in f["function_sbp_infos"]}), "resolved": False}
            for k, f in total.items()]}
    ids = _index_nodes(res.output)
    ast = None
    functions = []
    for k, f in total.items():
        rec: dict[str, Any] = {"key": k, "function": f["function_name"], "contract": f["contract_name"],
                               "labels": sorted({s["lable_infos"]["label"] for s in f["function_sbp_infos"]})}
        fn = ids.get(f["function_id"])
        if not fn or fn[0] not in ("FunctionDefinition", "ModifierDefinition"):
            functions.append({**rec, "resolved": False, "why": "function_id không phải hàm"})
            continue
        start, length = _start_len(fn[2])
        rec.update(resolved=True, node_type=fn[0], file=fn[1], start=start, length=length)
        exprs = []
        for s in f["function_sbp_infos"]:
            li = s["lable_infos"]
            e = ids.get(s["expr_id"])
            exprs.append({"label": li["label"], "api": f"{li['sbp_lib']}.{li['sbp_api']}",
                          "node_type": e[0] if e else None, "file": e[1] if e else None,
                          "src": e[2] if e else None})
        rec["exprs"] = exprs
        if LOCK_LABEL in rec["labels"] and fn[0] == "FunctionDefinition":
            if ast is None:
                from sbpvd.solidity.ast_loader import SolidityAst

                ast = SolidityAst(res.output, res.contents, res.version)
            rec["statements"] = _statements(ast, f["contract_id"], f["function_id"], exprs)
        functions.append(rec)
    return {**head, "status": "ok", "sources": sorted(res.output["sources"]), "functions": functions}


def _statements(ast: Any, contract_id: int, function_id: int, exprs: list[dict[str, Any]]) -> dict[str, Any]:
    """Câu lệnh G-02 chứa mỗi biểu thức mang nhãn lời gọi; ``None`` nếu biểu thức ngoài thân hàm."""
    from sbpvd.graph.statements import Skipped, extract_function

    contract, fn = ast.node(contract_id), ast.node(function_id)
    if contract is None or fn is None:
        return {"error": "không tìm thấy nút hợp đồng hoặc hàm"}
    fs = extract_function(ast, contract, fn)
    if isinstance(fs, Skipped):
        return {"error": f"G-02 bỏ qua hàm: {fs.reason}"}
    out = []
    for e in exprs:
        if e["label"] not in CALL_LABELS or not e["src"]:
            continue
        node = fs.enclosing_statement(e["src"])
        out.append({"label": e["label"], "api": e["api"], "expr_src": e["src"],
                    "stmt_src": node.src if node else None})
    return {"calls": out, "n_statements": len(fs.nodes)}


def _resolve_worker(d: str, raw_dir: str, cache_dir: str | None) -> dict[str, Any]:
    try:
        return resolve_dir(d, Path(raw_dir), Path(cache_dir) if cache_dir else None)
    except Exception as exc:  # noqa: BLE001 - ghi lại, không dừng cả lô
        return {"dir": d, "status": f"exception:{type(exc).__name__}: {str(exc)[:200]}", "functions": []}


def labeled_dirs(raw_dir: Path = RAW_DIR) -> list[str]:
    return sorted(p.parent.name for p in raw_dir.glob("*/total_sbp.json"))


def run_resolve(raw_dir: Path = RAW_DIR, out_path: Path = RESOLVED_PATH, cache_dir: Path | None = None,
                workers: int | None = None) -> dict[str, Any]:
    dirs = labeled_dirs(raw_dir)
    t0 = time.time()
    results: list[dict[str, Any]] = []
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_resolve_worker, d, str(raw_dir), str(cache_dir) if cache_dir else None) for d in dirs]
        for i, fut in enumerate(as_completed(futs), 1):
            results.append(fut.result())
            if i % 500 == 0:
                print(f"  {i}/{len(dirs)} thư mục", file=sys.stderr)
    results.sort(key=lambda r: r["dir"])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    run = {"dirs": len(dirs), "seconds": round(time.time() - t0, 1),
           "status": dict(Counter(r["status"].split(":")[0] for r in results))}
    _write_json(out_path.with_name("resolve_run.json"), run)
    return run


# ---------------------------------------------------------------------------
# Bước 3: đối chiếu với D-03, D-04, D-05
# ---------------------------------------------------------------------------

Key = tuple[str, str, int]   # (thư mục, tệp định nghĩa hàm, byte đầu của hàm)


def _key_from_ref(source_ref: str, function_src: str) -> Key:
    d, _, file = source_ref.partition("/")
    return d, file, _start_len(function_src)[0]


def _key_from_local(local_path: str, function_src: str) -> Key:
    rel = PurePosixPath(local_path).relative_to("data/raw/sbp_dataset")
    return rel.parts[0], "/".join(rel.parts[1:]), _start_len(function_src)[0]


def load_ours(hits_path: Path = HITS_PATH, samples_path: Path = SAMPLES_PATH, excluded_path: Path = EXCLUDED_PATH,
              variants_path: Path = VARIANTS_PATH, status_path: Path | None = None) -> dict[str, Any]:
    """Kết quả của nhóm trên sbp_dataset, theo khóa hàm."""
    hits: dict[Key, dict[str, Any]] = {}
    for r in _jsonl(hits_path):
        if r.get("source_dataset") == SOURCE:
            hits[_key_from_local(r["local_path"], r["function_src"])] = r
    variants: dict[str, dict[str, Any]] = {}
    variant_status: dict[Key, str] = {}
    to_original: dict[tuple[str, str], str] = {}     # (tệp biến thể, function_src biến thể) → function_src gốc
    by_local: dict[tuple[str, str, str], str] = {}    # (source_ref, loại SBP, function_src biến thể) → gốc
    for r in _jsonl(variants_path):
        if r.get("source_dataset") != SOURCE:
            continue
        if r.get("variant_path"):
            variants[r["variant_path"]] = r
        for fn in r.get("functions", []):
            variant_status[_key_from_local(r["local_path"], fn["function_src"])] = r["status"]
            if r.get("variant_path") and fn.get("function_src_variant"):
                to_original[(r["variant_path"], fn["function_src_variant"])] = fn["function_src"]
                by_local[(r["source_ref"], r["sbp_type"], fn["function_src_variant"])] = fn["function_src"]
    stripped: dict[Key, dict[str, Any]] = {}
    seen: set[Key] = set()
    unmapped = 0
    for r in _jsonl(samples_path):
        src = r["function_src"]
        if r["variant"] == "stripped":
            # function_src của mẫu stripped theo tọa độ tệp biến thể; đổi về tệp gốc để nối với tác giả.
            src = to_original.get((r["file_path"], src))
            if src is None:
                unmapped += 1
                continue
        k = _key_from_ref(r["source_ref"], src)
        seen.add(k)
        if r["variant"] == "stripped":
            stripped[k] = r
    excluded: dict[Key, dict[str, Any]] = {}
    for r in _jsonl(excluded_path):
        if r.get("source_dataset") == SOURCE:
            # Hàm có SBP bị loại sau khi gỡ (ví dụ no_external_call) mang function_src của tệp biến thể.
            src = next((by_local[(r["source_ref"], t, r["function_src"])] for t in r.get("sbp_types") or []
                        if (r["source_ref"], t, r["function_src"]) in by_local), r["function_src"])
            k = _key_from_ref(r["source_ref"], src)
            excluded[k] = r
            seen.add(k)
    status_path = status_path or DATA_DIR / "compiled" / "status.csv"
    file_status: dict[tuple[str, str], str] = {}
    if status_path.exists():
        import csv

        with open(status_path, encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                if row["source_dataset"] == SOURCE:
                    d, _, file = row["source_ref"].partition("/")
                    file_status[(d, file)] = row["status"] if row["status"] == "ok" else row["error_kind"]
    return {"hits": hits, "stripped": stripped, "excluded": excluded, "seen": seen, "variants": variants,
            "variant_status": variant_status, "file_status": file_status, "stripped_unmapped": unmapped}


def _accepted(hit: dict[str, Any] | None) -> list[dict[str, Any]]:
    return [s for s in (hit or {}).get("sbp", []) if s.get("accepted")]


def _variant_spans(sample: dict[str, Any], ours: dict[str, Any], raw_base: Path) -> list[tuple[int, int]]:
    from sbpvd.data.sbp_strip import removal_spans

    v = ours["variants"][sample["file_path"]]
    data = (raw_base / v["local_path"]).read_bytes()
    return removal_spans(data, v["removed_src"], v["sbp_type"])


def compare(resolved: Iterable[dict[str, Any]], ours: dict[str, Any], base: Path = ROOT) -> dict[str, Any]:
    from sbpvd.data.sbp_strip import map_src

    fn_cat = Counter()
    fn_detail: dict[str, Counter] = defaultdict(Counter)
    author_lock: set[Key] = set()
    author_any: set[Key] = set()
    author_dirs: set[str] = set()
    author_files: set[tuple[str, str]] = set()
    examples: dict[str, list[str]] = defaultdict(list)
    lock_expr_types = Counter()
    stmt_cat = Counter()
    stmt_by_label: dict[str, Counter] = defaultdict(Counter)
    positives_per_fn = Counter()
    checks = Counter()
    resolve_status = Counter()

    def ex(cat: str, text: str) -> None:
        if len(examples[cat]) < 3:
            examples[cat].append(text)

    resolve_failures = Counter()
    for rd in resolved:
        resolve_status[rd["status"].split(":")[0]] += 1
        if rd["status"] != "ok":
            resolve_failures[f"{rd['status'].split(':', 1)[-1]} (solc {rd.get('solc')})"] += 1
        author_dirs.add(rd["dir"])
        for s in rd.get("sources", []):
            author_files.add((rd["dir"], s))
        for f in rd["functions"]:
            if f.get("resolved"):
                author_any.add((rd["dir"], f["file"], f["start"]))
            if LOCK_LABEL not in f["labels"]:
                continue
            if not f.get("resolved"):
                fn_cat["F5"] += 1
                fn_detail["F5"][rd["status"] if rd["status"] != "ok" else f.get("why", "?")] += 1
                continue
            k: Key = (rd["dir"], f["file"], f["start"])
            author_lock.add(k)
            for e in f["exprs"]:
                if e["label"] == LOCK_LABEL:
                    lock_expr_types[e["node_type"]] += 1
            hit = ours["hits"].get(k)
            acc = _accepted(hit)
            where = f"{rd['dir']}/{f['file']} {f['contract']}.{f['function']}"
            fstat = ours["file_status"].get((rd["dir"], f["file"]))
            if acc and k in ours["stripped"]:
                fn_cat["F0"] += 1
                fn_detail["F0"]["+".join(sorted({s["type"] for s in acc}))] += 1
                _compare_statements(rd["dir"], f, ours["stripped"][k], ours, base, map_src, stmt_cat,
                                    stmt_by_label, positives_per_fn, checks, ex, where)
            elif acc and k in ours["excluded"]:
                fn_cat["F1"] += 1
                fn_detail["F1"][ours["excluded"][k]["excluded_reason"]] += 1
                ex("F1", f"{where}: {ours['excluded'][k]['excluded_reason']}")
            elif acc:
                st = ours["variant_status"].get(k)
                fn_cat["F4"] += 1
                fn_detail["F4"][f"biến thể D-04: {st}" if st else "không có mẫu"] += 1
                ex("F4", f"{where}: biến thể {st}")
            elif hit:
                fn_cat["F2"] += 1
                reasons = sorted({str(s.get("reject_reason")) for s in hit.get("sbp", [])})
                fn_detail["F2"][";".join(reasons)] += 1
                ex("F2", f"{where}: {';'.join(reasons)}")
            elif fstat == "ok" or k in ours["seen"]:
                fn_cat["F3"] += 1
                fn_detail["F3"]["hàm không tên (constructor, fallback, receive)" if not f["function"]
                                else "hàm có tên"] += 1
                ex("F3", where)
            else:
                fn_cat["F4"] += 1
                fn_detail["F4"][f"D-02: {fstat or 'không có trong manifest'}"] += 1
                ex("F4", f"{where}: D-02 {fstat}")

    # Phía nhóm → phía tác giả
    our_cat = Counter()
    our_detail: dict[str, Counter] = defaultdict(Counter)
    our_total = 0
    for k, hit in ours["hits"].items():
        acc = _accepted(hit)
        if not acc:
            continue
        our_total += 1
        if k in author_lock:
            continue
        types = {s["type"] for s in acc}
        names = {s.get("name") for s in acc}
        where = f"{k[0]}/{k[1]} {hit['contract']}.{hit['function']}"
        if k[0] not in author_dirs:
            cat = "G1"
        elif "R1b" in types and "R1a" not in types:
            cat = "G2"
        elif LOCK_LABEL not in names:
            cat = "G3"
            our_detail["G3"][",".join(sorted(n for n in names if n))] += 1
        else:
            cat = "G4"
            if (k[0], k[1]) not in author_files:
                why = "tệp ngoài đơn vị biên dịch của tác giả"
            elif hit.get("contract_abstract"):
                why = "hợp đồng abstract (tác giả không xét)"
            else:
                why = "hợp đồng thường trong đơn vị biên dịch của tác giả"
            if k in author_any:
                why += ", tác giả có gán SBP khác cho hàm"
            our_detail["G4"][why] += 1
        our_cat[cat] += 1
        ex(cat, where)

    n_lock = sum(fn_cat.values())
    return {
        "resolve_status": dict(resolve_status),
        "resolve_failures": dict(resolve_failures.most_common()),
        "author_lock_functions": n_lock,
        "author_lock_resolved": len(author_lock),
        "function_categories": dict(fn_cat),
        "function_details": {c: dict(v.most_common()) for c, v in fn_detail.items()},
        "our_accepted_functions": our_total,
        "our_categories": dict(our_cat),
        "our_details": {c: dict(v.most_common()) for c, v in our_detail.items()},
        "lock_expr_node_types": dict(lock_expr_types),
        "our_positives_per_function": {str(k): v for k, v in sorted(positives_per_fn.items())},
        "statement_categories": dict(stmt_cat),
        "statement_by_label": {k: dict(v) for k, v in stmt_by_label.items()},
        "mapping_checks": dict(checks),
        "examples": {k: v for k, v in sorted(examples.items())},
    }


def _compare_statements(d: str, f: dict[str, Any], sample: dict[str, Any], ours: dict[str, Any], base: Path,
                        map_src, stmt_cat: Counter, stmt_by_label: dict[str, Counter], positives_per_fn: Counter,
                        checks: Counter, ex, where: str) -> None:
    """Dạng P1 và S0–S3 cho một hàm khớp F0. Vị trí của tác giả (tệp gốc) được đổi sang tệp biến thể."""
    stmt_cat["P1"] += 1
    pos = {_start_len(s["stmt_src"]) for s in sample["statement_labels"] if s["label"] == 1}
    positives_per_fn[min(len(pos), 4)] += 1
    st = f.get("statements") or {}
    if "error" in st or not st:
        stmt_cat["không so được (G-02 bỏ qua hàm ở bản của tác giả)"] += 1
        return
    spans = _variant_spans(sample, ours, base)
    original = (base / "data" / "raw" / SOURCE / d / f["file"]).read_bytes()
    variant = (base / sample["file_path"]).read_bytes()
    matched: set[tuple[int, int]] = set()
    for c in st["calls"]:
        if c["stmt_src"] is None:
            cat = "S2"
        else:
            v = _start_len(map_src(c["stmt_src"], spans))
            a, n = _start_len(c["stmt_src"])
            checks["khớp" if original[a:a + n] == variant[v[0]:v[0] + v[1]] else "lệch"] += 1
            if v in pos:
                cat = "S0"
                matched.add(v)
            else:
                cat = "S1"
                ex("S1", f"{where}: {c['label']} {c['api']} tại {c['stmt_src']}")
        stmt_cat[cat] += 1
        stmt_by_label[c["label"]][cat] += 1
    rest = len(pos - matched)
    stmt_cat["S3"] += rest
    if rest:
        ex("S3", f"{where}: {rest} câu lệnh")


# ---------------------------------------------------------------------------
# Báo cáo
# ---------------------------------------------------------------------------

def _pct(a: int, b: int) -> str:
    return f"{100 * a / b:.1f}%" if b else "—"


def _n(x: int) -> str:
    return f"{x:,}".replace(",", ".")


def _table(header: list[str], rows: list[list[Any]]) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return out


def render_report(inv: dict[str, Any], cmp: dict[str, Any] | None, run: dict[str, Any] | None = None) -> str:
    L: list[str] = []
    L += ["# Kiểm kê và đối chiếu bộ dữ liệu của tác giả (D-10)", "",
          "Sinh bằng `python -m sbpvd.data.author_dataset all` (hoặc `report` để sinh lại từ `data/author/`). "
          "Không sửa tay. Dữ liệu của tác giả không có giấy phép: báo cáo chỉ ghi số liệu tổng hợp và tên hàm làm ví "
          "dụ, không chép mã nguồn [NTC-02].", ""]
    L += ["## 1. Tệp nén chứa gì", "",
          f"- Tệp `{inv['archive']}`, {_n(inv['bytes'])} byte, sha256 `{inv['sha256']}` (khớp giá trị ghim ở "
          "`configs/data.yaml`).",
          f"- {_n(inv['dirs'])} thư mục có tệp, mỗi thư mục là một địa chỉ hợp đồng; {_n(inv['dirs_with_solidity'])} "
          f"thư mục có mã Solidity ({_n(inv['meta_files'].get('main', 0))} trong đó chỉ có tệp `main` không đuôi).",
          f"- **Có cả nhãn**, không chỉ mã nguồn: {_n(inv['dirs_with_labels'])} thư mục có `total_sbp.json` (SBP "
          "tác giả gán cho từng hàm, gắn với `expr_id` là id nút AST của solc) và `download_done.txt` (tệp chính, "
          "phiên bản solc, `compile: ok`).",
          f"- {_n(inv['dirs_compile_json_only'])} thư mục chỉ có `compile.json` với `compile: "
          f"{', '.join(inv['compile_json_status'])}`: không có nhãn, coi là tác giả chưa xử lý xong.",
          f"- Không có đồ thị, đặc trưng hay nhãn cấp câu lệnh dựng sẵn; các tệp `.json` duy nhất là ba loại trên.", ""]
    L += _table(["Loại tệp", "Số tệp"], [[k, _n(v)] for k, v in sorted(inv["files_by_ext"].items(),
                                                                       key=lambda x: -x[1])])
    L += ["", f"Tệp không đuôi tên là `main`, chứa mã Solidity; D-01 không giữ các tệp này (chỉ giữ `.sol`, "
          "`total_sbp.json`, `download_done.txt`).", ""]
    L += ["## 2. Số hợp đồng, phiên bản solc, loại SBP", "",
          f"- {_n(inv['functions'])} hàm có ít nhất một SBP, thuộc {_n(inv['contracts'])} hợp đồng "
          "(cặp thư mục, tên hợp đồng).",
          f"- Nhãn `nonReentrant`: {_n(inv['label_functions'].get(LOCK_LABEL, 0))} hàm, {_n(inv['lock_contracts'])} "
          f"hợp đồng, {_n(inv['lock_dirs'])} thư mục. Mọi nhãn này có `sbp_lib.sbp_api` là "
          f"{', '.join('`' + k + '`' for k in inv['lock_lib_api'])}: tác giả chỉ nhận modifier tên đúng "
          "`nonReentrant`.", ""]
    L += _table(["Loại SBP (`label`)", "Số nhãn", "Số hàm có"],
                [[k, _n(v), _n(inv["label_functions"].get(k, 0))]
                 for k, v in sorted(inv["labels"].items(), key=lambda x: -x[1])])
    L += [""]
    vers = sorted(set(inv["solc_minor_labeled"]) | set(inv["solc_minor_unlabeled"]))
    L += _table(["Phiên bản solc", "Thư mục có nhãn", "Thư mục không nhãn"],
                [[v, _n(inv["solc_minor_labeled"].get(v, 0)), _n(inv["solc_minor_unlabeled"].get(v, 0))]
                 for v in vers])
    L += [""]
    if not cmp:
        return "\n".join(L) + "\n"
    n = cmp["author_lock_functions"]
    fc = cmp["function_categories"]
    L += ["## 3. Cách đối chiếu", "",
          "- Biên dịch lại tệp chính của mỗi thư mục có nhãn bằng đúng phiên bản solc trong `download_done.txt` "
          "(cache D-02). `function_id`, `expr_id` của tác giả là id nút AST nên tra ra được vị trí byte.",
          "- Khóa nối với dữ liệu của nhóm: (thư mục, tệp định nghĩa hàm, byte đầu của hàm). Byte đầu không đổi giữa "
          "các phiên bản solc và không đổi khi D-04 gỡ khóa.",
          "- So ba tầng: (a) hàm tác giả gán `nonReentrant` ↔ hàm nhóm nhận SBP (D-03) và có mẫu stripped (D-05); "
          "(b) chiều ngược lại; (c) trong hàm khớp, vị trí nhãn: nút của tác giả ↔ câu lệnh nhãn 1 (L1) của nhóm. "
          "Ở tầng (c), biểu thức tác giả gán `low-level call` hoặc `transaction order dependency` được quy về câu "
          "lệnh chứa nó bằng `enclosing_statement` của G-02, rồi đổi vị trí sang tệp biến thể của D-04.",
          f"- Kết quả dựng lại: {', '.join(f'{k} {_n(v)}' for k, v in sorted(cmp['resolve_status'].items()))} "
          "thư mục" + (f" ({run['seconds']} giây)." if run else ".")
          + (" Thư mục không biên dịch được: " + "; ".join(f"{k}: {v}" for k, v in cmp["resolve_failures"].items())
             + ". `solc_not_installed` là các bản solc cũ hơn 0.4.24, ngoài dải D-02 hỗ trợ (`configs/solc.yaml`)."
             if cmp.get("resolve_failures") else ""), ""]
    L += ["## 4. Các dạng lệch", ""]
    L += _table(["Mã", "Dạng"], [[k, v] for k, v in MISMATCH.items()])
    L += ["", "## 5. Tầng hàm: tác giả gán `nonReentrant` → nhóm", "",
          f"Tổng {_n(n)} hàm. Nhóm cũng nhận SBP ở {_pct(fc.get('F0', 0) + fc.get('F1', 0), n)} (F0 + F1); "
          f"tỷ lệ trùng tới mức có mẫu stripped (F0) là {_pct(fc.get('F0', 0), n)}. Phần lớn chênh lệch là F1 "
          "`no_external_call`: hàm có `nonReentrant` nhưng không có lời gọi ra ngoài nào, nên L1 không có câu lệnh "
          "để gán nhãn 1 và P-02 mục 8 loại hàm.", ""]
    L += _table(["Dạng", "Số hàm", "Tỷ lệ", "Chi tiết"],
                [[c, _n(fc.get(c, 0)), _pct(fc.get(c, 0), n),
                  "; ".join(f"{k}: {_n(v)}" for k, v in list(cmp["function_details"].get(c, {}).items())[:6])]
                 for c in ("F0", "F1", "F2", "F3", "F4", "F5")])
    oc = cmp["our_categories"]
    m = cmp["our_accepted_functions"]
    L += ["", "## 6. Tầng hàm: nhóm nhận SBP → tác giả", "",
          f"Nhóm nhận SBP ở {_n(m)} hàm của `sbp_dataset` (D-03, sau khi nhận). "
          f"{_n(m - sum(oc.values()))} hàm trong đó cũng được tác giả gán `nonReentrant`.", ""]
    L += _table(["Dạng", "Số hàm", "Tỷ lệ", "Chi tiết"],
                [[c, _n(oc.get(c, 0)), _pct(oc.get(c, 0), m),
                  "; ".join(f"{k}: {_n(v)}" for k, v in list(cmp["our_details"].get(c, {}).items())[:6])]
                 for c in ("G1", "G2", "G3", "G4")])
    sc = cmp["statement_categories"]
    L += ["", "## 7. Tầng câu lệnh: vị trí nhãn trong các hàm khớp (F0)", "",
          f"- **P1 (khác biệt có hệ thống):** cả {_n(sc.get('P1', 0))} hàm. Nhãn `nonReentrant` của tác giả trỏ tới "
          f"nút {', '.join(f'`{k}` ({_n(v)})' for k, v in cmp['lock_expr_node_types'].items())}, tức nút "
          "`v_modifier` trong đồ thị của tác giả [NTC-04]; L1 của nhóm gán nhãn cho câu lệnh có lời gọi ra ngoài. "
          "Hai đơn vị nhãn khác nhau nên không so được số nhãn trực tiếp.",
          "- Số câu lệnh nhãn 1 của nhóm trong mỗi hàm khớp: "
          + ", ".join(f"{'≥4' if k == '4' else k}: {_n(v)}" for k, v in cmp["our_positives_per_function"].items())
          + ".", ""]
    rows = [[c, _n(sc.get(c, 0))] for c in ("S0", "S1", "S2", "S3")]
    rows += [[k, _n(v)] for k, v in sc.items() if k.startswith("không so")]
    L += _table(["Dạng", "Số câu lệnh"], rows)
    L += [""]
    L += _table(["Nhãn của tác giả", "S0", "S1", "S2"],
                [[k, _n(v.get("S0", 0)), _n(v.get("S1", 0)), _n(v.get("S2", 0))]
                 for k, v in sorted(cmp["statement_by_label"].items())])
    s01 = sc.get("S0", 0) + sc.get("S1", 0)
    mc = cmp.get("mapping_checks", {})
    L += ["", f"Kiểm tra phép đổi vị trí sang tệp biến thể: {_n(mc.get('khớp', 0))} câu lệnh có đoạn mã trùng "
          f"từng byte, {_n(mc.get('lệch', 0))} lệch."]
    L += ["", f"Trong các câu lệnh tác giả gán nhãn lời gọi, {_pct(sc.get('S0', 0), s01)} cũng là câu lệnh nhãn 1 "
          "của nhóm (S0 / (S0 + S1)).", ""]
    L += ["## 8. Ví dụ (tối đa 3 mỗi dạng)", ""]
    for c, items in cmp["examples"].items():
        L += [f"- **{c}:** " + "; ".join(f"`{x}`" for x in items)]
    L += ["", "## 9. Giới hạn của phép so", "",
          "- Tác giả gán `nonReentrant` theo tên modifier; nhóm nhận khóa theo hành vi (P-02 mục 3), nên hai bên "
          "không cùng định nghĩa SBP (G2, G3, F2).",
          "- Nhãn của tác giả là nhãn SBP (cơ chế bảo vệ có mặt), không phải nhãn lỗ hổng. L1 của nhóm là nhãn trên "
          "hàm đã gỡ khóa. So ở tầng câu lệnh chỉ cho biết hai bên có chỉ vào cùng câu lệnh rủi ro hay không.",
          "- Chỉ so được các thư mục tác giả biên dịch xong (có `total_sbp.json`); thư mục chỉ có `compile.json` "
          "nằm ngoài phép so (G1).",
          "- Tác giả chỉ gán nhãn các tệp trong đơn vị biên dịch của tệp chính; nhóm biên dịch mọi tệp `.sol` "
          "(D-02), nên nhóm có thể thấy hàm mà tác giả không xét (G4, \"tệp ngoài đơn vị biên dịch\").",
          "- Không biết tác giả lọc trùng thế nào; số trên là trước lọc trùng (D-06 chưa làm).", ""]
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m sbpvd.data.author_dataset", description=__doc__.split("\n")[0])
    ap.add_argument("step", choices=["inventory", "resolve", "compare", "report", "all"])
    ap.add_argument("--workers", type=int, default=None)
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if args.step in ("inventory", "all"):
        inv = inventory(archive_path(), _source_config().get("sha256"))
        _write_json(INVENTORY_PATH, inv)
        print(f"inventory: {inv['dirs']} thư mục, {inv['dirs_with_labels']} có nhãn, {inv['functions']} hàm")
    if args.step in ("resolve", "all"):
        run = run_resolve(workers=args.workers)
        print(f"resolve: {run}")
    if args.step in ("compare", "all"):
        cmp = compare(_jsonl(RESOLVED_PATH), load_ours())
        _write_json(COMPARE_PATH, cmp)
        print(f"compare: {cmp['function_categories']} / {cmp['our_categories']}")
    if args.step in ("report", "compare", "all"):
        inv = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
        cmp = json.loads(COMPARE_PATH.read_text(encoding="utf-8")) if COMPARE_PATH.exists() else None
        run = json.loads(RESOLVE_RUN_PATH.read_text(encoding="utf-8")) if RESOLVE_RUN_PATH.exists() else None
        REPORT_PATH.write_text(render_report(inv, cmp, run), encoding="utf-8", newline="\n")
        print(f"đã ghi {REPORT_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
