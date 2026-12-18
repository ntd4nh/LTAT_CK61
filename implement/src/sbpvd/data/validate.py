"""Validator cho schema ``sample-v1`` (việc S-01) và ``sample-v2`` (X-04, tràn số nguyên).

Kiểm tra hai lớp:

1. Cấu trúc theo ``schemas/sample.schema.json`` (v1) hoặc ``schemas/sample-v2.schema.json`` (v2), chọn theo
   ``schema_version`` của bản ghi (JSON Schema 2020-12).
2. Luật liên trường mà JSON Schema không diễn đạt gọn được: luật L1 của P-02 (``docs/specs/sbp-label-spec.md``) cho
   v1, ví dụ "nhãn 1 khi và chỉ khi câu lệnh có lời gọi ra ngoài"; luật L2 của ``overflow-label-spec.md`` (mục 6, 7.1)
   cho v2: câu lệnh nhãn 1 phải có trong ``statement_arith`` và chứa đúng các phép đã gỡ.

Mỗi lỗi là một ``Issue`` có ``path`` chỉ đúng trường sai, ví dụ ``statement_labels[0].call_kind``.

Dùng trong mã::

    from sbpvd.data.validate import validate_sample, validate_jsonl
    issues = validate_sample(record)          # [] nếu hợp lệ

Dùng từ dòng lệnh (trong ``implement/``)::

    python -m sbpvd.data.validate data/samples/*.jsonl
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[3]
SCHEMA_PATH = ROOT / "schemas" / "sample.schema.json"
SCHEMA_V2_PATH = ROOT / "schemas" / "sample-v2.schema.json"
SCHEMA_VERSION = "sample-v1"
SCHEMA_VERSIONS = {"sample-v1": SCHEMA_PATH, "sample-v2": SCHEMA_V2_PATH}

VARIANT_TAG = {"R1a": "strip-R1a", "R1b": "strip-R1b"}
R1A_PATTERNS = {"flag", "counter", "flag-via-helpers"}


@dataclass(frozen=True)
class Issue:
    """Một lỗi: ``path`` là đường dẫn tới trường sai (rỗng nếu lỗi ở cả bản ghi)."""

    path: str
    message: str
    line: int | None = None

    def __str__(self) -> str:
        where = f"dòng {self.line}: " if self.line is not None else ""
        return f"{where}{self.path or '<bản ghi>'}: {self.message}"


@lru_cache(maxsize=2)
def _validator(version: str = SCHEMA_VERSION):
    import jsonschema

    schema = json.loads(SCHEMA_VERSIONS[version].read_text(encoding="utf-8"))
    cls = jsonschema.validators.validator_for(schema)
    cls.check_schema(schema)
    return cls(schema)


def _join(parts: Iterable[Any]) -> str:
    out = ""
    for p in parts:
        out += f"[{p}]" if isinstance(p, int) else (f".{p}" if out else str(p))
    return out


def _version(record: Any) -> str:
    v = record.get("schema_version") if isinstance(record, dict) else None
    return v if v in SCHEMA_VERSIONS else SCHEMA_VERSION


def _schema_issues(record: Any) -> list[Issue]:
    issues = []
    version = _version(record)
    for err in _validator(version).iter_errors(record):
        parts = list(err.absolute_path)
        if err.validator == "required":
            missing = re.match(r"'([^']+)' is a required property", err.message)
            if missing:
                parts.append(missing.group(1))
            msg = "thiếu trường bắt buộc"
        elif err.validator == "additionalProperties":
            known = set(err.schema.get("properties", {}))
            extra = sorted(k for k in err.instance if k not in known)
            for name in extra:
                issues.append(Issue(_join(parts + [name]), f"trường không có trong {version}"))
            continue
        else:
            msg = err.message
        issues.append(Issue(_join(parts), msg))
    return sorted(set(issues), key=lambda i: (i.path, i.message))


def _parse_src(src: str) -> tuple[int, int, int]:
    start, length, file_index = (int(x) for x in src.split(":"))
    return start, length, file_index


def _semantic_issues(r: dict[str, Any]) -> list[Issue]:
    """Luật liên trường. Chỉ gọi khi bản ghi đã đúng cấu trúc."""
    issues: list[Issue] = []
    add = lambda path, msg: issues.append(Issue(path, msg))  # noqa: E731

    variant, sbp = r["variant"], r["sbp"]
    labels, calls = r["statement_labels"], r["statement_calls"]

    # 1. Biến thể, SBP và neutral phải nhất quán (P-02 mục 5, 7, 8).
    if variant == "stripped":
        if not sbp:
            add("sbp", "mẫu stripped phải ghi ít nhất một SBP đã gỡ")
        if r["neutral_source"] is not None:
            add("neutral_source", "mẫu stripped phải có neutral_source = null")
        if not labels:
            add("statement_labels", "mẫu stripped phải có ≥1 nhãn 1 (không có thì loại với lý do no_external_call)")
    else:
        if sbp:
            add("sbp", "mẫu original_unguarded không được có SBP")
        if r["neutral_source"] is None:
            add("neutral_source", "mẫu original_unguarded phải ghi neutral_source")
        if labels:
            add("statement_labels", "mẫu neutral không được có nhãn 1")

    # 2. Mỗi SBP đúng dạng theo loại; một mẫu chỉ một loại SBP (multiple_sbp_kinds bị loại).
    kinds = {s["type"] for s in sbp}
    if len(kinds) > 1:
        add("sbp", "một mẫu chỉ được có một loại SBP (P-02 mục 8, multiple_sbp_kinds)")
    for i, s in enumerate(sbp):
        if s["type"] == "R1a":
            if not isinstance(s["removed_src"], str):
                add(f"sbp[{i}].removed_src", "R1a gỡ một ModifierInvocation: removed_src phải là một src")
            if s["pattern"] not in R1A_PATTERNS:
                add(f"sbp[{i}].pattern", f"R1a chỉ nhận {sorted(R1A_PATTERNS)}")
        else:
            if not isinstance(s["removed_src"], list):
                add(f"sbp[{i}].removed_src", "R1b gỡ 3 câu lệnh CHECK, SET, RESET: removed_src phải là mảng 3 src")
            if s["pattern"] != "flag":
                add(f"sbp[{i}].pattern", "R1b chỉ có dạng flag")

    # 3. sample_id khớp các trường khác.
    if len(kinds) == 1:
        tag = VARIANT_TAG[next(iter(kinds))]
    else:
        tag = "orig" if variant == "original_unguarded" else None
    if tag:
        start = r["function_src"].split(":")[0]
        base = f"{r['contract_uid']}__{r['contract']}__{r['function']}"
        if r["sample_id"] not in (f"{base}__{tag}", f"{base}@{start}__{tag}"):
            add("sample_id", f"phải là {base}__{tag} (hoặc {base}@{start}__{tag} nếu hàm nạp chồng)")

    # 4. Mọi stmt_src nằm trong function_src, cùng tệp, không trùng.
    f_start, f_len, f_file = _parse_src(r["function_src"])
    for field, items in (("statement_labels", labels), ("statement_calls", calls)):
        seen: set[str] = set()
        for i, item in enumerate(items):
            src = item["stmt_src"]
            start, length, file_index = _parse_src(src)
            path = f"{field}[{i}].stmt_src"
            if src in seen:
                add(path, f"stmt_src {src} bị lặp")
            seen.add(src)
            if file_index != f_file or start < f_start or start + length > f_start + f_len:
                add(path, f"stmt_src {src} nằm ngoài function_src {r['function_src']}")

    # 5. Luật L1: nhãn 1 khi và chỉ khi câu lệnh có lời gọi ra ngoài (trong mẫu stripped).
    call_kind_of = {c["stmt_src"]: c["call_kind"] for c in calls}
    for i, lab in enumerate(labels):
        kind = call_kind_of.get(lab["stmt_src"])
        if kind is None:
            add(f"statement_labels[{i}].stmt_src", "câu lệnh nhãn 1 phải có trong statement_calls")
        elif kind != lab["call_kind"]:
            add(f"statement_labels[{i}].call_kind", f"khác call_kind trong statement_calls ({kind})")
    if variant == "stripped":
        labelled = {lab["stmt_src"] for lab in labels}
        for i, c in enumerate(calls):
            if c["stmt_src"] not in labelled:
                add(f"statement_calls[{i}].stmt_src", "mẫu stripped: câu lệnh có lời gọi ra ngoài phải mang nhãn 1 (L1)")

    return issues


def _stmt_span_issues(r: dict[str, Any], fields: Iterable[str]) -> list[Issue]:
    """Mọi stmt_src nằm trong function_src, cùng tệp, không trùng trong cùng một trường."""
    issues: list[Issue] = []
    f_start, f_len, f_file = _parse_src(r["function_src"])
    for field in fields:
        seen: set[str] = set()
        for i, item in enumerate(r[field]):
            src = item["stmt_src"]
            start, length, file_index = _parse_src(src)
            path = f"{field}[{i}].stmt_src"
            if src in seen:
                issues.append(Issue(path, f"stmt_src {src} bị lặp"))
            seen.add(src)
            if file_index != f_file or start < f_start or start + length > f_start + f_len:
                issues.append(Issue(path, f"stmt_src {src} nằm ngoài function_src {r['function_src']}"))
    return issues


def _semantic_issues_v2(r: dict[str, Any]) -> list[Issue]:
    """Luật liên trường của sample-v2 (overflow-label-spec.md mục 5–7). Chỉ gọi khi bản ghi đã đúng cấu trúc."""
    issues: list[Issue] = []
    add = lambda path, msg: issues.append(Issue(path, msg))  # noqa: E731

    variant, sbp, labels = r["variant"], r["sbp"], r["statement_labels"]
    if variant == "stripped":
        if not sbp:
            add("sbp", "mẫu stripped phải ghi ít nhất một lời gọi R2 đã thay")
        if r["neutral_source"] is not None:
            add("neutral_source", "mẫu stripped phải có neutral_source = null")
        if not labels:
            add("statement_labels", "mẫu stripped phải có ≥1 nhãn 1 (luật L2)")
    else:
        if sbp:
            add("sbp", "mẫu original_unguarded không được có lời gọi R2")
        if r["neutral_source"] is None:
            add("neutral_source", "mẫu original_unguarded phải ghi neutral_source")
        if labels:
            add("statement_labels", "mẫu neutral không được có nhãn 1")

    tag = "strip-R2" if variant == "stripped" else "orig"
    start = r["function_src"].split(":")[0]
    base = f"{r['contract_uid']}__{r['contract']}__{r['function']}"
    if r["sample_id"] not in (f"{base}__{tag}", f"{base}@{start}__{tag}"):
        add("sample_id", f"phải là {base}__{tag} (hoặc {base}@{start}__{tag} nếu hàm nạp chồng)")

    issues += _stmt_span_issues(r, ("statement_labels", "statement_arith", "statement_calls"))

    arith = {a["stmt_src"]: set(a["ops"]) for a in r["statement_arith"]}
    kind_of = {c["stmt_src"]: c["call_kind"] for c in r["statement_calls"]}
    for i, lab in enumerate(labels):
        ops = arith.get(lab["stmt_src"])
        if ops is None:
            add(f"statement_labels[{i}].stmt_src", "câu lệnh nhãn 1 phải có trong statement_arith (luật L2)")
        elif not set(lab["ops"]) <= ops:
            add(f"statement_labels[{i}].ops", f"phép đã gỡ phải nằm trong statement_arith ({sorted(ops)})")
        if lab["call_kind"] != kind_of.get(lab["stmt_src"]):
            add(f"statement_labels[{i}].call_kind", f"khác call_kind trong statement_calls ({kind_of.get(lab['stmt_src'])})")
    return issues


def validate_sample(record: Any) -> list[Issue]:
    """Trả về danh sách lỗi của một bản ghi (sample-v1 hoặc sample-v2); rỗng nghĩa là hợp lệ."""
    issues = _schema_issues(record)
    if issues:
        return issues
    if record["schema_version"] == "sample-v2":
        return _semantic_issues_v2(record)
    return _semantic_issues(record)


def validate_records(records: Iterable[tuple[int, Any]]) -> list[Issue]:
    """Kiểm tra nhiều bản ghi (số dòng, bản ghi); thêm kiểm tra sample_id không trùng."""
    issues: list[Issue] = []
    first_line: dict[str, int] = {}
    for line, rec in records:
        issues += [Issue(i.path, i.message, line) for i in validate_sample(rec)]
        sid = rec.get("sample_id") if isinstance(rec, dict) else None
        if isinstance(sid, str):
            if sid in first_line:
                issues.append(Issue("sample_id", f"trùng với dòng {first_line[sid]}", line))
            else:
                first_line[sid] = line
    return issues


def validate_jsonl(path: str | Path) -> list[Issue]:
    """Kiểm tra một tệp JSONL, mỗi dòng một bản ghi sample-v1 hoặc sample-v2."""
    records: list[tuple[int, Any]] = []
    issues: list[Issue] = []
    with open(path, encoding="utf-8") as f:
        for line_no, text in enumerate(f, start=1):
            if not text.strip():
                continue
            try:
                records.append((line_no, json.loads(text)))
            except json.JSONDecodeError as exc:
                issues.append(Issue("", f"không đọc được JSON: {exc.msg}", line_no))
    return issues + validate_records(records)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):                     # Windows: tránh lỗi cp1252 khi in tiếng Việt
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Kiểm tra tệp samples theo schema sample-v1 hoặc sample-v2.")
    parser.add_argument("files", nargs="+", help="Tệp .jsonl (mỗi dòng một mẫu) hoặc .json (một mẫu)")
    args = parser.parse_args(argv)

    total_bad = 0
    for name in args.files:
        if name.endswith(".jsonl"):
            issues = validate_jsonl(name)
            count = sum(1 for t in open(name, encoding="utf-8") if t.strip())
        else:
            issues = validate_sample(json.loads(Path(name).read_text(encoding="utf-8")))
            count = 1
        bad_lines = {i.line for i in issues}
        total_bad += len(issues)
        status = "OK" if not issues else "LỖI"
        print(f"[{status}] {name}: {count} bản ghi, {len(issues)} lỗi ở {len(bad_lines)} bản ghi")
        for issue in issues:
            print(f"    {issue}")
    return 0 if total_bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
