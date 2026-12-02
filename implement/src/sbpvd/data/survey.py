"""Khảo sát nhanh corpus bằng tìm kiếm văn bản (việc D-01).

Mục đích: ước lượng corpus có đạt ngưỡng dữ liệu của P-02 (mục 9) hay không, **trước** khi có
bộ biên dịch (D-02) và bộ nhận diện SBP trên AST (D-03). Đây là ước lượng: không có thông tin
kiểu, nên lời gọi ra ngoài được đếm theo hai mức (chắc chắn / rộng), và D-03 sẽ cho số thật.

Chạy trong ``implement/``::

    python -m sbpvd.data.survey      # đọc data/manifest.csv, ghi docs/reports/corpus-survey.md và data/survey.json

Mẫu nhận diện (theo đặc tả P-02, mục 3.1 và 4.1):
- R1a, modifier có đúng một ``_;`` và:
  - cờ: trước ``_`` có CHECK(v) rồi SET(v), sau ``_`` có RESET(v);
  - bộ đếm: trước ``_`` có INC(v) và ``x = v``, sau ``_`` có ``require(x == v)``;
  - qua hàm trợ giúp: các câu lệnh ``f();`` trước/sau ``_`` được thay bằng thân hàm ``f`` (tối đa 2 cấp).
- R1b, trong thân hàm: CHECK(v) → SET(v) → … → RESET(v), cùng biến v.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Iterator

from sbpvd.data.collect import DATA_DIR, ROOT, read_manifest, read_text

REPORT_PATH = ROOT / "docs" / "reports" / "corpus-survey.md"

# Ngưỡng của P-02 mục 9 (đo sau lọc trùng hàm).
THRESHOLDS = {
    "stripped_functions": 300,
    "distinct_contracts": 100,
    "positive_statements": 400,
    "neutral_ratio": 3.0,
}

# ---------------------------------------------------------------------------
# Tách khối mã
# ---------------------------------------------------------------------------

_STRING_OR_COMMENT = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|//[^\n]*|/\*.*?\*/', re.S)


def strip_comments(text: str) -> str:
    """Bỏ chú thích, giữ nguyên chuỗi."""
    return _STRING_OR_COMMENT.sub(lambda m: m.group(0) if m.group(0)[0] in "\"'" else " ", text)


def _blank_strings(text: str) -> str:
    """Thay nội dung chuỗi bằng khoảng trắng cùng độ dài (để đếm ngoặc không bị lệch)."""
    return _STRING_OR_COMMENT.sub(lambda m: m.group(0)[0] + " " * (len(m.group(0)) - 2) + m.group(0)[-1]
                                  if m.group(0)[0] in "\"'" else " " * len(m.group(0)), text)


def match_brace(masked: str, open_idx: int) -> int:
    """Chỉ số của ``}`` khớp với ``{`` ở open_idx; -1 nếu không khớp."""
    depth = 0
    for i in range(open_idx, len(masked)):
        c = masked[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
    return -1


@dataclass
class Unit:
    kind: str          # contract | library | interface
    name: str
    body: str          # văn bản bên trong { }, đã bỏ chú thích


@dataclass
class Callable:
    kind: str          # function | modifier | constructor | fallback | receive
    name: str
    header: str        # phần giữa tên và {
    body: str
    contract: Unit


_UNIT = re.compile(r"\b(abstract\s+contract|contract|library|interface)\s+([A-Za-z_$][\w$]*)[^{;]*\{")
_CALLABLE = re.compile(
    r"\b(function\s+([A-Za-z_$][\w$]*)|function(?=\s*\()|modifier\s+([A-Za-z_$][\w$]*)|constructor|fallback|receive)\s*"
)


def units(text: str) -> Iterator[Unit]:
    clean = strip_comments(text)
    masked = _blank_strings(clean)
    pos = 0
    while True:
        m = _UNIT.search(masked, pos)
        if not m:
            return
        end = match_brace(masked, m.end() - 1)
        if end < 0:
            return
        kind = "contract" if "contract" in m.group(1) else m.group(1)
        yield Unit(kind, m.group(2), clean[m.end():end])
        pos = end + 1


def callables(unit: Unit) -> Iterator[Callable]:
    masked = _blank_strings(unit.body)
    pos = 0
    while True:
        m = _CALLABLE.search(masked, pos)
        if not m:
            return
        # Chỉ lấy định nghĩa ở mức trực tiếp trong hợp đồng.
        if masked[:m.start()].count("{") != masked[:m.start()].count("}"):
            pos = m.end()
            continue
        head_word = m.group(1).split()[0]
        if head_word == "function":
            kind, name = ("function", m.group(2)) if m.group(2) else ("fallback", "fallback")
        elif head_word == "modifier":
            kind, name = "modifier", m.group(3)
        else:
            kind = name = head_word
        brace = masked.find("{", m.end())
        semi = masked.find(";", m.end())
        if brace < 0 or (0 <= semi < brace):      # không có thân
            pos = (semi + 1) if semi >= 0 else len(masked)
            continue
        end = match_brace(masked, brace)
        if end < 0:
            return
        yield Callable(kind, name, unit.body[m.end():brace], unit.body[brace + 1:end], unit)
        pos = end + 1


# ---------------------------------------------------------------------------
# Mẫu khóa (P-02 mục 2, 3.1, 4.1)
# ---------------------------------------------------------------------------

ID = r"[A-Za-z_$][\w$]*"
_CHECK = [
    re.compile(rf"\b(?:require|assert)\s*\(\s*!?\s*({ID})\s*(?:[=!]=\s*[\w$.]+\s*)?[,)]"),
    re.compile(rf"\b(?:require|assert)\s*\(\s*[\w$.]+\s*[=!]=\s*({ID})\s*[,)]"),
    re.compile(rf"\bif\s*\(\s*!?\s*({ID})\s*(?:[=!]=\s*[\w$.]+\s*)?\)\s*\{{?\s*(?:revert|throw)"),
]
_SET = re.compile(rf"(?<![\w$.])({ID})\s*=(?!=)\s*([\w$.]+)\s*;")
_INC = re.compile(rf"(?<![\w$.])({ID})\s*(?:\+\+|\+=\s*1\s*;)|\+\+\s*({ID})|(?<![\w$.])({ID})\s*=\s*\3\s*\+\s*1")
_COPY = re.compile(rf"\b(?:uint\d*|int\d*)\s+({ID})\s*=\s*({ID})\s*;")
_EQ_CHECK = re.compile(rf"\brequire\s*\(\s*({ID})\s*==\s*({ID})\s*[,)]")
_HELPER_CALL = re.compile(rf"(?:^|[;{{}}])\s*({ID})\s*\(\s*\)\s*;")


def checks(code: str) -> list[tuple[int, str]]:
    return sorted((m.start(), m.group(1)) for p in _CHECK for m in p.finditer(code))


def sets(code: str) -> list[tuple[int, str, str]]:
    return [(m.start(), m.group(1), m.group(2)) for m in _SET.finditer(code)]


def flag_lock(pre: str, post: str) -> str | None:
    """Biến khóa nếu PRE có CHECK(v) rồi SET(v) và POST có RESET(v) với giá trị khác."""
    for c_pos, var in checks(pre):
        set_vals = [val for pos, v, val in sets(pre) if v == var and pos > c_pos]
        reset_vals = [val for _, v, val in sets(post) if v == var]
        if set_vals and any(r != set_vals[-1] for r in reset_vals):
            return var
    return None


def counter_lock(pre: str, post: str) -> str | None:
    inc_vars = {g for m in _INC.finditer(pre) for g in m.groups() if g}
    for m in _COPY.finditer(pre):
        local, var = m.group(1), m.group(2)
        if var in inc_vars and any({a, b} == {local, var} for a, b in _EQ_CHECK.findall(post)):
            return var
    return None


def expand_helpers(code: str, funcs: dict[str, str], depth: int = 2) -> str:
    """Thay câu lệnh ``f();`` bằng thân f (hàm nội bộ không đối số), tối đa ``depth`` cấp."""
    for _ in range(depth):
        new = _HELPER_CALL.sub(lambda m: f" {{ {funcs[m.group(1)]} }} " if m.group(1) in funcs else m.group(0), code)
        if new == code:
            break
        code = new
    return code


def lock_modifier_pattern(body: str, funcs: dict[str, str]) -> str | None:
    """Dạng khóa của thân modifier: flag, counter, flag-via-helpers hoặc None."""
    masked = _blank_strings(body)
    if masked.count("_;") != 1:
        return None
    i = masked.index("_;")
    pre, post = body[:i], body[i + 2:]
    if flag_lock(pre, post):
        return "flag"
    if counter_lock(pre, post):
        return "counter"
    pre2, post2 = expand_helpers(pre, funcs), expand_helpers(post, funcs)
    if (pre2, post2) != (pre, post) and (flag_lock(pre2, post2) or counter_lock(pre2, post2)):
        return "flag-via-helpers"
    return None


def inline_lock(body: str, state_vars: set[str]) -> str | None:
    """R1b: CHECK(v) → SET(v) → RESET(v) trong thân hàm, v là biến trạng thái."""
    for c_pos, var in checks(body):
        if var not in state_vars:
            continue
        after = [(pos, val) for pos, v, val in sets(body) if v == var and pos > c_pos]
        if len(after) >= 2 and after[0][1] != after[-1][1]:
            return var
    return None


_STATE_VAR = re.compile(rf"^\s*(?:bool|uint\d*|int\d*)\s+(?:(?:private|internal|public|constant|immutable)\s+)*({ID})\s*(?:=[^;]*)?;", re.M)


def state_vars(unit: Unit) -> set[str]:
    masked = _blank_strings(unit.body)
    depth_zero = []
    depth = 0
    for line in masked.splitlines():
        if depth == 0:
            depth_zero.append(line)
        depth += line.count("{") - line.count("}")
    return {m.group(1) for m in _STATE_VAR.finditer("\n".join(depth_zero)) if "constant" not in m.group(0)}


# ---------------------------------------------------------------------------
# Lời gọi ra ngoài (P-02 mục 6.1), theo văn bản
# ---------------------------------------------------------------------------

STRICT_CALLS = re.compile(
    r"\.\s*(?:call|delegatecall|callcode)\s*(?:\{|\(|\.\s*value\s*\(|\.\s*gas\s*\()"
    r"|\.\s*(?:send|transfer)\s*\(\s*[^,()]*(?:\([^()]*\))?[^,()]*\)"      # 1 đối số: ETH send/transfer
    r"|\.\s*(?:sendValue|functionCall|functionCallWithValue|functionDelegateCall|safeTransfer|safeTransferFrom"
    r"|safeApprove|safeIncreaseAllowance|safeDecreaseAllowance|forceApprove|safeTransferETH)\s*\("
    r"|\b_safe(?:Mint|Transfer)\s*\("
)
_MEMBER_CALL = re.compile(rf"(?<![\w$])({ID})\s*(\([^()]*\))?\s*\.\s*({ID})\s*(?:\{{[^{{}}]*\}}\s*)?\(")
_NOT_EXTERNAL_BASE = {"msg", "block", "tx", "abi", "this", "super", "type", "string", "bytes", "address"}
_LIB_MEMBERS = {
    "add", "sub", "mul", "div", "mod", "max", "min", "average", "sqrt", "toString", "toHexString",
    "length", "push", "pop", "concat", "encode", "encodePacked", "encodeWithSelector", "encodeWithSignature",
    "decode", "recover", "toEthSignedMessageHash", "contains", "at", "set", "get", "remove", "values",
    "current", "increment", "decrement", "reset", "isContract", "tryAdd", "trySub", "tryMul", "tryDiv",
    "toUint128", "toUint64", "toUint32", "toInt256", "toUint256", "mulDiv", "verifyCallResult",
}


def _looks_external(base: str, cast: str, member: str) -> bool:
    """x.f(...) hoặc I(x).f(...) có vẻ là lời gọi sang hợp đồng khác (mức rộng)."""
    if base in _NOT_EXTERNAL_BASE or base == "payable" or member in _LIB_MEMBERS:
        return False
    if cast:                      # I(x).f(...): ép kiểu sang interface/contract
        return True
    return not base[0].isupper()  # Lib.f(...) viết hoa không ép kiểu: coi là thư viện


def statements(body: str) -> list[str]:
    """Tách thân hàm thành các đoạn kết thúc bằng ; hoặc mở/đóng khối (xấp xỉ câu lệnh)."""
    masked = _blank_strings(body)
    out, start = [], 0
    for i, c in enumerate(masked):
        if c in ";{}":
            seg = body[start:i + 1].strip()
            if seg.strip(";{} \n\t"):
                out.append(seg)
            start = i + 1
    return out


def call_statements(body: str) -> tuple[int, int]:
    """(số câu lệnh có lời gọi chắc chắn, số câu lệnh có lời gọi theo nghĩa rộng)."""
    strict = loose = 0
    for st in statements(body):
        s = bool(STRICT_CALLS.search(st))
        l = s or any(_looks_external(base, cast, member) for base, cast, member in _MEMBER_CALL.findall(st))
        strict += s
        loose += l
    return strict, loose


def normalized_hash(code: str) -> str:
    """Hash văn bản đã bỏ chú thích và khoảng trắng (P-02 mục 9, khi chưa có D-06)."""
    return hashlib.sha1(re.sub(r"\s+", "", strip_comments(code)).encode()).hexdigest()


# ---------------------------------------------------------------------------
# Khảo sát
# ---------------------------------------------------------------------------

LOCK_NAME = re.compile(r"nonreentrant|noreentran|reentrancyguard|\block\b|mutex", re.I)


@dataclass
class FunctionRecord:
    uid: str
    contract: str
    name: str
    guard: str             # "R1a" | "R1b" | ""
    strict_calls: int
    loose_calls: int
    hash: str


@dataclass
class ProjectScan:
    uid: str
    files: int = 0
    lock_modifiers: dict[str, str] = field(default_factory=dict)   # tên → dạng
    name_only_modifiers: set[str] = field(default_factory=set)      # tên giống khóa nhưng không có mẫu khóa
    functions: list[FunctionRecord] = field(default_factory=list)


def scan_project(uid: str, texts: Iterable[str]) -> ProjectScan:
    """Quét một dự án (mọi tệp cùng contract_uid): modifier khóa giải theo tên trong cả dự án."""
    scan = ProjectScan(uid)
    all_units: list[Unit] = []
    for t in texts:
        scan.files += 1
        all_units += list(units(t))
    per_unit = [(u, list(callables(u))) for u in all_units]
    funcs = {c.name: c.body for _, cs in per_unit for c in cs if c.kind == "function" and c.header.strip().startswith("(")
             and re.match(r"\(\s*\)", c.header)}
    for _, cs in per_unit:
        for c in cs:
            if c.kind == "modifier":
                pattern = lock_modifier_pattern(c.body, funcs)
                if pattern:
                    scan.lock_modifiers[c.name] = pattern
                elif LOCK_NAME.search(c.name):
                    scan.name_only_modifiers.add(c.name)
    lock_names = set(scan.lock_modifiers)
    for u, cs in per_unit:
        if u.kind != "contract":
            continue                                         # P-02 mục 5: không xét library, interface
        svars = state_vars(u)
        for c in cs:
            if c.kind not in ("function", "fallback", "receive"):
                continue                                     # bỏ constructor và modifier
            header_words = set(re.findall(ID, c.header))
            if header_words & lock_names:
                guard = "R1a"
            elif inline_lock(c.body, svars):
                guard = "R1b"
            else:
                guard = ""
            strict, loose = call_statements(c.body)
            scan.functions.append(FunctionRecord(uid, u.name, c.name, guard, strict, loose,
                                                 normalized_hash(c.header + "{" + c.body + "}")))
    return scan


def _author_labels(raw_dir: Path) -> Counter:
    """Đếm nhãn SBP trong total_sbp.json của sbp_dataset (chỉ để tham khảo cho D-10)."""
    counts: Counter = Counter()
    for p in sorted(raw_dir.glob("*/total_sbp.json")):
        try:
            data = json.loads(read_text(p))
        except json.JSONDecodeError:
            counts["<json hỏng>"] += 1
            continue
        for fn in data.values() if isinstance(data, dict) else []:
            labels = {i.get("lable_infos", {}).get("label") for i in fn.get("function_sbp_infos", []) if isinstance(i, dict)}
            for lab in labels:
                counts[str(lab)] += 1
    return counts


def survey(manifest: list[dict[str, str]], base: Path = ROOT) -> dict:
    by_source: dict[str, dict] = {}
    groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    for r in manifest:
        groups[(r["source_dataset"], r["contract_uid"])].append(r["local_path"])

    for (source, uid), paths in sorted(groups.items()):
        s = by_source.setdefault(source, {
            "projects": 0, "files": 0, "bytes": 0, "pragma_minor": Counter(), "spdx": Counter(),
            "lock_modifier_patterns": Counter(), "name_only_rejected": 0,
            "projects_with_guard": 0, "functions": [],
        })
        scan = scan_project(uid, (read_text(base / p) for p in sorted(paths)))
        s["projects"] += 1
        s["files"] += scan.files
        s["lock_modifier_patterns"].update(scan.lock_modifiers.values())
        s["name_only_rejected"] += len(scan.name_only_modifiers)
        s["projects_with_guard"] += any(f.guard for f in scan.functions)
        s["functions"] += scan.functions

    for r in manifest:
        s = by_source[r["source_dataset"]]
        s["bytes"] += int(r["n_bytes"])
        m = re.search(r"0\.(\d+)", r["pragma"])
        s["pragma_minor"][f"0.{m.group(1)}" if m else "không rõ"] += 1
        s["spdx"][r["spdx"] or "(không có)"] += 1

    result = {"sources": {}, "total": None}
    all_fns: list[FunctionRecord] = []
    for source, s in by_source.items():
        fns = s.pop("functions")
        all_fns += fns
        s["estimates"] = estimate(fns)
        s["pragma_minor"] = dict(sorted(s["pragma_minor"].items()))
        s["spdx"] = dict(s["spdx"].most_common(8))
        s["lock_modifier_patterns"] = dict(s["lock_modifier_patterns"])
        result["sources"][source] = s
    result["total"] = estimate(all_fns)
    sbp_raw = base / "data" / "raw" / "sbp_dataset"
    if sbp_raw.exists():
        result["author_labels_sbp_dataset"] = dict(_author_labels(sbp_raw).most_common(12))
    return result


def estimate(fns: list[FunctionRecord]) -> dict:
    """Số liệu theo ngưỡng P-02 mục 9, sau lọc trùng hàm theo hash văn bản."""
    out = {"functions_total": len(fns)}
    for level in ("strict", "loose"):
        pos: dict[str, FunctionRecord] = {}
        neu: set[str] = set()
        for f in fns:
            calls = f.strict_calls if level == "strict" else f.loose_calls
            if f.guard and calls:
                pos.setdefault(f.hash, f)
            elif not f.guard:
                neu.add(f.hash)
        neu -= set(pos)
        n_pos = len(pos)
        out[level] = {
            "stripped_functions": n_pos,
            "stripped_by_guard": dict(Counter(f.guard for f in pos.values())),
            "distinct_contracts": len({f.uid for f in pos.values()}),
            "positive_statements": sum((f.strict_calls if level == "strict" else f.loose_calls) for f in pos.values()),
            "neutral_functions": len(neu),
            "neutral_ratio": round(len(neu) / n_pos, 1) if n_pos else None,
        }
    out["guarded_functions_before_dedup"] = sum(1 for f in fns if f.guard)
    return out


def passes(est: dict) -> dict[str, bool]:
    return {
        "stripped_functions": est["stripped_functions"] >= THRESHOLDS["stripped_functions"],
        "distinct_contracts": est["distinct_contracts"] >= THRESHOLDS["distinct_contracts"],
        "positive_statements": est["positive_statements"] >= THRESHOLDS["positive_statements"],
        "neutral_ratio": (est["neutral_ratio"] or 0) >= THRESHOLDS["neutral_ratio"],
    }


# ---------------------------------------------------------------------------
# Báo cáo
# ---------------------------------------------------------------------------

def render(res: dict, manifest_sha: str) -> str:
    L: list[str] = []
    a = L.append
    a("# Khảo sát corpus (D-01)\n")
    a("> Tệp này do `python -m sbpvd.data.survey` sinh ra. Không sửa tay; chạy lại lệnh để cập nhật.\n")
    a(f"Manifest: `data/manifest.csv` (sha256 `{manifest_sha}`). Phương pháp: tìm kiếm văn bản theo mẫu "
      "của đặc tả P-02 (mục 3.1, 4.1, 6.1), lọc trùng hàm theo hash văn bản đã bỏ chú thích và khoảng trắng "
      "(P-02 mục 9). Đây là **ước lượng**; D-03 cho số thật trên AST.\n")
    a("Hai mức đếm lời gọi ra ngoài:\n")
    a("- **chắc chắn**: `call`/`delegatecall`/`send`/`transfer` một đối số và các hàm bọc của P-02 mục 6.2;")
    a("- **rộng**: thêm mọi lời gọi dạng `x.f(...)` trên biến chữ thường, trừ `msg`/`abi`/`this`/… và các hàm thư viện "
      "phổ biến (`add`, `sub`, `push`, …). Mức này gồm cả lời gọi `view` mà P-02 không tính.\n")

    a("## 1. Số lượng theo nguồn\n")
    a("| Nguồn | Dự án (`contract_uid`) | Tệp `.sol` | Dung lượng (MB) | Dự án có hàm được khóa | Modifier khóa (dạng) | Modifier tên giống khóa nhưng không khóa |")
    a("| --- | ---: | ---: | ---: | ---: | --- | ---: |")
    for name, s in res["sources"].items():
        pats = ", ".join(f"{k}: {v}" for k, v in sorted(s["lock_modifier_patterns"].items())) or "—"
        a(f"| {name} | {s['projects']} | {s['files']} | {s['bytes'] / 1e6:.1f} | {s['projects_with_guard']} | {pats} | {s['name_only_rejected']} |")
    a("")
    a("## 2. Phiên bản `pragma` (số tệp)\n")
    minors = sorted({k for s in res["sources"].values() for k in s["pragma_minor"]})
    a("| Nguồn | " + " | ".join(minors) + " |")
    a("| --- | " + " | ".join("---:" for _ in minors) + " |")
    for name, s in res["sources"].items():
        a(f"| {name} | " + " | ".join(str(s["pragma_minor"].get(k, 0)) for k in minors) + " |")
    a("")
    a("## 3. Ước lượng theo ngưỡng của P-02 (mục 9), sau lọc trùng hàm\n")
    a("| Phạm vi | Mức lời gọi | Hàm `stripped` (R1a / R1b) | Hợp đồng khác nhau | Câu lệnh nhãn 1 | Hàm neutral | Tỷ lệ neutral / stripped |")
    a("| --- | --- | ---: | ---: | ---: | ---: | ---: |")
    rows = [(n, s["estimates"]) for n, s in res["sources"].items()] + [("**Tổng**", res["total"])]
    for name, est in rows:
        for level, label in (("strict", "chắc chắn"), ("loose", "rộng")):
            e = est[level]
            g = e["stripped_by_guard"]
            a(f"| {name} | {label} | {e['stripped_functions']} ({g.get('R1a', 0)} / {g.get('R1b', 0)}) | "
              f"{e['distinct_contracts']} | {e['positive_statements']} | {e['neutral_functions']} | {e['neutral_ratio']} |")
    a("")
    a("| Ngưỡng | Giá trị cần | Tổng, mức chắc chắn | Đạt? | Tổng, mức rộng | Đạt? |")
    a("| --- | ---: | ---: | --- | ---: | --- |")
    ps, pl = passes(res["total"]["strict"]), passes(res["total"]["loose"])
    labels = {"stripped_functions": "Hàm `stripped` có ≥1 nhãn 1", "distinct_contracts": "Hợp đồng gốc khác nhau",
              "positive_statements": "Câu lệnh nhãn 1", "neutral_ratio": "Neutral / stripped"}
    for k, label in labels.items():
        need = f"≥ {THRESHOLDS[k]:g}" + ("×" if k == "neutral_ratio" else "")
        a(f"| {label} | {need} | {res['total']['strict'][k]} | {'Đạt' if ps[k] else 'Không'} | "
          f"{res['total']['loose'][k]} | {'Đạt' if pl[k] else 'Không'} |")
    a("")
    verdict = "ĐI TIẾP" if all(ps.values()) else ("ĐI TIẾP, CẦN XÁC NHẬN Ở D-03" if all(pl.values()) else "BỔ SUNG NGUỒN")
    a(f"**Kết luận tự động:** {verdict}. "
      "Quy tắc: đạt mọi ngưỡng ở mức chắc chắn → đi tiếp; chỉ đạt ở mức rộng → đi tiếp nhưng D-03 phải xác nhận "
      "trên AST trước khi sang D-04; không đạt ở mức rộng → bổ sung nguồn theo P-02 mục 9.\n")
    if "author_labels_sbp_dataset" in res:
        a("## 4. Nhãn SBP của tác giả trong `sbp_dataset` (tham khảo cho D-10)\n")
        a("Số hàm trong `total_sbp.json` mang từng nhãn (một hàm có thể mang nhiều nhãn):\n")
        a("| Nhãn | Số hàm |")
        a("| --- | ---: |")
        for k, v in res["author_labels_sbp_dataset"].items():
            a(f"| `{k}` | {v} |")
        a("")
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Khảo sát nhanh corpus theo ngưỡng của P-02 (D-01).")
    ap.add_argument("--manifest", type=Path, default=DATA_DIR / "manifest.csv")
    ap.add_argument("--report", type=Path, default=REPORT_PATH)
    ap.add_argument("--json", type=Path, default=DATA_DIR / "survey.json")
    args = ap.parse_args(argv)

    manifest = read_manifest(args.manifest)
    res = survey(manifest, args.manifest.parent.parent)
    manifest_sha = hashlib.sha256(args.manifest.read_bytes()).hexdigest()
    args.json.write_text(json.dumps(res, ensure_ascii=False, indent=2, default=list) + "\n", encoding="utf-8")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_bytes(render(res, manifest_sha).encode("utf-8"))
    t = res["total"]
    print(f"[OK] {args.report}: stripped (chắc chắn/rộng) = {t['strict']['stripped_functions']}/{t['loose']['stripped_functions']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
