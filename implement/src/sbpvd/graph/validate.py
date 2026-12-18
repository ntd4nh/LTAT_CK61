"""Validator cho schema ``graph-v1`` (việc S-02) và ``graph-v2`` (X-05, X-04).

Kiểm tra hai lớp:

1. Cấu trúc theo ``schemas/graph.schema.json`` (JSON Schema 2020-12).
2. Luật liên trường của đặc tả P-03 (``docs/specs/code-graph-spec.md``) mà JSON Schema không
   diễn đạt được:

   - nút sắp theo ``id`` liên tục từ 0; ENTRY đầu, EXIT cuối, chỉ hai nút này là nút ảo, và nút ảo
     có ``label = -1``, ``src``/``span`` rỗng, cây một nút;
   - ``src`` của nút câu lệnh nằm trong hàm và tăng dần theo ``id``;
   - cây AST con: ba mảng cùng độ dài, ``parent`` là cây duyệt trước hợp lệ (chỉ số cha trỏ tới
     nút đứng trước), gốc là chính câu lệnh, giới hạn số nút và độ sâu, ``truncated`` khớp ``TRUNC``;
   - cạnh: chỉ số nút hợp lệ, không trùng, ENTRY/EXIT đúng vai trò, số cạnh theo loại nút như
     mục 3.2, ``unreachable`` khớp với việc đến được từ ENTRY, EXIT đến được;
   - nhãn 1 chỉ ở nút có ``call_kind``; ``unsupported`` khớp nút InlineAssembly;
     ``sample_id`` khớp ``contract``/``function``.

``graph-v2`` (``schemas/graph-v2.schema.json``, ``docs/specs/def-use-spec.md`` mục 6) giữ mọi luật trên và thêm:

   - ``data_edges``: hai đầu khác nhau, là nút câu lệnh sống; không trùng; sắp theo (nguồn, đích); có đường CFG từ
     nguồn tới đích;
   - ``arith_ops``: đã sắp, nút ảo là ``[]``;
   - luật nhãn theo ``vulnerability``: ``reentrancy`` như ``graph-v1``; ``integer-overflow`` thì nhãn 1 chỉ ở nút
     có ``arith_ops`` khác rỗng; ``sample_id`` nhận thêm hậu tố ``strip-R2``.

Mỗi lỗi là một ``Issue`` (dùng chung với validator ``sample-v1``) có ``path`` chỉ đúng chỗ sai,
ví dụ ``nodes[3].ast.parent`` hoặc ``edges[5][1]``.

Dùng trong mã::

    from sbpvd.graph.validate import validate_graph, validate_jsonl
    issues = validate_graph(record)          # [] nếu hợp lệ

Dùng từ dòng lệnh (trong ``implement/``)::

    python -m sbpvd.graph.validate data/mock/graphs.jsonl
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, deque
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

import yaml

from sbpvd.data.validate import Issue
from sbpvd.graph.tree import TRUNC, depths, preorder_error

ROOT = Path(__file__).resolve().parents[3]
SCHEMA_PATH = ROOT / "schemas" / "graph.schema.json"
SCHEMA_PATH_V2 = ROOT / "schemas" / "graph-v2.schema.json"
CONFIG_PATH = ROOT / "configs" / "graph.yaml"
SCHEMA_VERSION = "graph-v1"
SCHEMA_VERSIONS = ("graph-v1", "graph-v2")

VIRTUAL_KINDS = ("ENTRY", "EXIT")
LOOP_HEADERS = {"WhileStatement", "ForStatement", "DoWhileStatement"}
ONE_PART_HEADERS = {"IfStatement", "WhileStatement", "DoWhileStatement", "TryStatement"}
LEAF_KINDS = {"Break", "Continue", "Throw", "InlineAssembly"}
FOR_STATEMENT_PARTS = {"VariableDeclarationStatement", "ExpressionStatement"}
SAMPLE_TAGS = ("strip-R1a", "strip-R1b", "orig")
SAMPLE_TAGS_V2 = SAMPLE_TAGS + ("strip-R2",)
ARITH_ORDER = ("*", "+", "-")
VIRTUAL_FIELDS = (
    ("src", None), ("span", None), ("label", -1), ("call_kind", None),
    ("writes_state", False), ("unreachable", False), ("truncated", False),
)


@lru_cache(maxsize=2)
def _validator(version: str = SCHEMA_VERSION):
    import jsonschema

    path = SCHEMA_PATH_V2 if version == "graph-v2" else SCHEMA_PATH
    schema = json.loads(path.read_text(encoding="utf-8"))
    cls = jsonschema.validators.validator_for(schema)
    cls.check_schema(schema)
    return cls(schema)


@lru_cache(maxsize=1)
def load_limits() -> dict[str, int]:
    """Giới hạn kích thước từ ``configs/graph.yaml`` (khóa ``limits``)."""
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    return {k: int(v) for k, v in config["limits"].items()}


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
            for name in sorted(k for k in err.instance if k not in known):
                issues.append(Issue(_join(parts + [name]), f"trường không có trong {version}"))
            continue
        else:
            msg = err.message
        issues.append(Issue(_join(parts), msg))
    return issues


def _parse_src(src: str) -> tuple[int, int, int]:
    start, length, file_index = (int(x) for x in src.split(":"))
    return start, length, file_index


def _is_revert_call(ast: dict[str, list]) -> bool:
    """Câu lệnh là lời gọi hàm dựng sẵn ``revert(...)``: con đầu của FunctionCall là callee."""
    t, v, p = ast["types"], ast["values"], ast["parent"]
    return (len(t) >= 3 and t[:3] == ["ExpressionStatement", "FunctionCall", "Identifier"]
            and p[1] == 0 and p[2] == 1 and v[2] == "revert")


def _check_virtual(i: int, node: dict, want: str, add) -> None:
    p = f"nodes[{i}]"
    if node["kind"] != want:
        add(f"{p}.kind", f"nút {'đầu' if want == 'ENTRY' else 'cuối'} phải là {want}")
    if not node["virtual"]:
        add(f"{p}.virtual", f"{want} là nút ảo: virtual phải là true")
    for field, value in VIRTUAL_FIELDS:
        if node[field] != value:
            add(f"{p}.{field}", f"nút ảo phải có {field} = {json.dumps(value)}")
    if node["ast"] != {"types": [want], "values": [want], "parent": [-1]}:
        add(f"{p}.ast", f"nút ảo có cây một nút với token {want}")


def _check_tree(i: int, node: dict, limits: dict[str, int], add) -> bool:
    """Kiểm tra cây AST con của một nút câu lệnh. Trả về False nếu cây hỏng cấu trúc."""
    p = f"nodes[{i}]"
    kind, ast = node["kind"], node["ast"]
    t, v, par = ast["types"], ast["values"], ast["parent"]
    if not len(t) == len(v) == len(par):
        add(f"{p}.ast", f"types, values, parent phải cùng độ dài ({len(t)}, {len(v)}, {len(par)})")
        return False
    error = preorder_error(par)
    if error:
        add(f"{p}.ast.parent", error)
        return False
    if t[0] != kind:
        add(f"{p}.ast.types[0]", f"gốc cây phải là chính câu lệnh ({kind})")
    for j, typ in enumerate(t):
        if typ in VIRTUAL_KINDS:
            add(f"{p}.ast.types[{j}]", "ENTRY/EXIT chỉ dùng cho nút ảo")
    if kind in LEAF_KINDS and len(t) != 1:
        add(f"{p}.ast", f"nút {kind} có cây một nút (đặc tả mục 2.1)")
    if kind == "InlineAssembly" and v[0] != "ASM":
        add(f"{p}.ast.values[0]", "nút InlineAssembly có token ASM")
    root_children = [j for j, x in enumerate(par) if x == 0]
    if kind in ONE_PART_HEADERS and len(root_children) != 1:
        add(f"{p}.ast", f"nút phần đầu {kind} có đúng một con là phần đầu (đặc tả mục 2.1, 4)")
    if kind == "ForStatement" and len(root_children) > 3:
        add(f"{p}.ast", "nút phần đầu ForStatement có tối đa 3 con: khởi tạo, điều kiện, cập nhật")

    max_nodes, max_depth = limits["max_tree_nodes"], limits["max_tree_depth"]
    if len(t) > max_nodes:
        add(f"{p}.ast", f"cây có {len(t)} nút, vượt giới hạn {max_nodes}")
    depth = depths(par)
    has_children = set(par)
    too_deep = False
    for j, typ in enumerate(t):
        if typ == TRUNC:
            if v[j] != TRUNC:
                add(f"{p}.ast.values[{j}]", "nút TRUNC có token TRUNC")
            if depth[j] != max_depth + 1:
                add(f"{p}.ast.types[{j}]", f"nút TRUNC phải ở tầng {max_depth + 1} (ngay dưới tầng giới hạn)")
            if j in has_children:
                add(f"{p}.ast.types[{j}]", "nút TRUNC phải là lá")
        elif depth[j] > max_depth:
            too_deep = True
    if too_deep:
        add(f"{p}.ast", f"cây sâu {max(depth)} tầng, vượt giới hạn {max_depth} (phần sâu hơn phải thành TRUNC)")
    has_trunc = TRUNC in t
    if has_trunc and not node["truncated"]:
        add(f"{p}.truncated", "cây có nút TRUNC thì truncated phải là true")
    if node["truncated"] and not has_trunc and len(t) < max_nodes:
        add(f"{p}.truncated", "truncated = true nhưng cây không có TRUNC và chưa chạm giới hạn số nút")
    return True


def _expected_out(kind: str, ast: dict[str, list], tree_ok: bool) -> Counter | None:
    """Số cạnh đi ra theo loại mà mục 3.2 yêu cầu; None nếu luật không cố định được (TryStatement)."""
    if kind in ("IfStatement", "WhileStatement"):
        return Counter({"true": 1, "false": 1})
    if kind == "ForStatement":
        parts = [ast["types"][j] for j, x in enumerate(ast["parent"]) if x == 0] if tree_ok else []
        has_condition = any(typ not in FOR_STATEMENT_PARTS for typ in parts)
        return Counter({"true": 1, "false": 1}) if has_condition else Counter({"true": 1})
    if kind == "DoWhileStatement":
        return Counter({"loop_back": 1, "false": 1})
    if kind == "Break":
        return Counter({"break": 1})
    if kind == "Continue":
        return Counter({"continue": 1})
    if kind == "Return":
        return Counter({"return": 1})
    if kind in ("Throw", "RevertStatement"):
        return Counter({"revert": 1})
    return None


def _check_edges(g: dict, tree_ok: dict[int, bool], add) -> None:
    nodes, edges = g["nodes"], g["edges"]
    n = len(nodes)
    exit_id = n - 1
    kinds = [node["kind"] for node in nodes]
    out: dict[int, list[tuple[int, str, int]]] = {i: [] for i in range(n)}
    incoming: dict[int, list[int]] = {i: [] for i in range(n)}
    seen: set[tuple[int, int, str]] = set()
    for k, (s, d, typ) in enumerate(edges):
        ok = True
        for pos, idx, role in ((0, s, "nguồn"), (1, d, "đích")):
            if idx >= n:
                add(f"edges[{k}][{pos}]", f"nút {role} {idx} không tồn tại (đồ thị có nút 0…{n - 1})")
                ok = False
        if (s, d, typ) in seen:
            add(f"edges[{k}]", "cạnh bị lặp (cạnh là tập hợp)")
            continue
        seen.add((s, d, typ))
        if ok:
            out[s].append((d, typ, k))
            incoming[d].append(k)

    for k in incoming[0]:
        add(f"edges[{k}]", "ENTRY không được có cạnh đi vào")
    if [(d, typ) for d, typ, _ in out[0]] != [(1, "seq")]:
        add("nodes[0]", "ENTRY phải có đúng một cạnh seq tới nút 1 (câu lệnh đầu tiên)")
    for _, _, k in out[exit_id]:
        add(f"edges[{k}]", "EXIT không được có cạnh đi ra")

    for i in range(1, exit_id):
        kind, ast = kinds[i], nodes[i]["ast"]
        got = Counter(typ for _, typ, _ in out[i])
        p = f"nodes[{i}]"
        if not out[i]:
            add(p, "nút câu lệnh phải có ít nhất một cạnh đi ra (đặc tả mục 3.2)")
            continue
        want = _expected_out(kind, ast, tree_ok.get(i, False))
        if kind == "TryStatement":
            if got["true"] != 1 or got["false"] < 1 or set(got) - {"true", "false"}:
                add(p, f"TryStatement cần một cạnh true và ≥1 cạnh false, đang có {dict(got)}")
        elif want is not None:
            if got != want:
                add(p, f"{kind} cần cạnh đi ra {dict(want)}, đang có {dict(got)}")
        elif kind == "ExpressionStatement" and tree_ok.get(i) and _is_revert_call(ast):
            if got != Counter({"revert": 1}):
                add(p, f"lời gọi revert(...) cần đúng một cạnh revert tới EXIT, đang có {dict(got)}")
        elif len(out[i]) != 1 or out[i][0][1] not in ("seq", "loop_back"):
            add(p, f"{kind} cần đúng một cạnh seq hoặc loop_back, đang có {dict(got)}")
        for d, typ, k in out[i]:
            if typ in ("return", "revert") and d != exit_id:
                add(f"edges[{k}][1]", f"cạnh {typ} phải trỏ tới EXIT (nút {exit_id})")
            if typ == "continue" and kinds[d] not in LOOP_HEADERS:
                add(f"edges[{k}][1]", "cạnh continue phải trỏ tới phần đầu một vòng lặp")
            if typ == "loop_back" and kind != "DoWhileStatement" and kinds[d] not in ("WhileStatement", "ForStatement"):
                add(f"edges[{k}][1]", "cạnh loop_back (ngoài do-while) phải trỏ tới phần đầu while/for")

    reached = {0}
    queue = deque([0])
    while queue:
        for d, _, _ in out[queue.popleft()]:
            if d not in reached:
                reached.add(d)
                queue.append(d)
    if exit_id not in reached:
        add("edges", "EXIT không đến được từ ENTRY")
    for i in range(1, exit_id):
        if nodes[i]["unreachable"] == (i in reached):
            state = "không đến được" if i not in reached else "đến được"
            add(f"nodes[{i}].unreachable", f"nút {state} từ ENTRY: unreachable phải là {json.dumps(i not in reached)}")


def _semantic_issues(g: dict[str, Any], limits: dict[str, int]) -> list[Issue]:
    """Luật liên trường. Chỉ gọi khi bản ghi đã đúng cấu trúc."""
    issues: list[Issue] = []
    add = lambda path, msg: issues.append(Issue(path, msg))  # noqa: E731

    nodes = g["nodes"]
    n = len(nodes)
    v2 = g["schema_version"] == "graph-v2"
    overflow = v2 and g["vulnerability"] == "integer-overflow"
    for i, node in enumerate(nodes):
        if node["id"] != i:
            add(f"nodes[{i}].id", f"phải là {i}: nút sắp theo id, đánh số liên tục từ 0")
    if n - 2 > limits["max_statements"]:
        add("nodes", f"{n - 2} nút câu lệnh, vượt giới hạn {limits['max_statements']} "
                     "(hàm phải bị bỏ qua với lý do too_many_nodes)")

    f_start, f_len, f_file = _parse_src(g["function_src"])
    prev_start = -1
    tree_ok: dict[int, bool] = {}
    for i, node in enumerate(nodes):
        if i in (0, n - 1):
            _check_virtual(i, node, "ENTRY" if i == 0 else "EXIT", add)
            continue
        p = f"nodes[{i}]"
        if node["kind"] in VIRTUAL_KINDS:
            add(f"{p}.kind", "ENTRY/EXIT chỉ đứng ở đầu và cuối danh sách nút")
        if node["virtual"]:
            add(f"{p}.virtual", "chỉ ENTRY và EXIT là nút ảo")
        if node["label"] == -1:
            add(f"{p}.label", "nút câu lệnh có nhãn 0 hoặc 1; -1 chỉ dành cho nút ảo")
        if node["label"] == 1 and overflow and not node["arith_ops"]:
            add(f"{p}.label", "nhãn 1 chỉ đặt ở câu lệnh có phép số học thô (arith_ops khác rỗng, luật L2)")
        if node["label"] == 1 and not overflow and node["call_kind"] is None:
            add(f"{p}.label", "nhãn 1 chỉ đặt ở câu lệnh có lời gọi ra ngoài (call_kind khác null, luật L1)")
        if node["src"] is None:
            add(f"{p}.src", "nút câu lệnh phải có src")
        else:
            start, length, file_index = _parse_src(node["src"])
            if file_index != f_file or start < f_start or start + length > f_start + f_len:
                add(f"{p}.src", f"src {node['src']} nằm ngoài function_src {g['function_src']}")
            if start <= prev_start:
                add(f"{p}.src", "nút câu lệnh phải đánh số theo byte đầu của src tăng dần (đặc tả mục 2.3)")
            prev_start = start
        span = node["span"]
        if span is None:
            add(f"{p}.span", "nút câu lệnh phải có span")
        elif (span["end_line"], span["end_col"]) < (span["start_line"], span["start_col"]):
            add(f"{p}.span", "điểm cuối của span đứng trước điểm đầu")
        tree_ok[i] = _check_tree(i, node, limits, add)

    _check_edges(g, tree_ok, add)
    if v2:
        _check_v2(g, add)

    has_asm = any(node["kind"] == "InlineAssembly" for node in nodes)
    if has_asm != ("InlineAssembly" in g["unsupported"]):
        add("unsupported", "phải chứa InlineAssembly khi và chỉ khi đồ thị có nút InlineAssembly")

    sid, start = g["sample_id"], g["function_src"].split(":")[0]
    tails = [f"__{g['contract']}__{fn}__{tag}" for fn in (g["function"], f"{g['function']}@{start}")
             for tag in (SAMPLE_TAGS_V2 if v2 else SAMPLE_TAGS)]
    if not any(sid.endswith(tail) and len(sid) > len(tail) for tail in tails):
        add("sample_id", f"phải có dạng <contract_uid>__{g['contract']}__{g['function']}[@{start}]__<loại biến thể>")
    return issues


def _check_v2(g: dict[str, Any], add) -> None:
    """Bất biến riêng của ``graph-v2`` (def-use-spec.md mục 6): ``arith_ops`` và ``data_edges``."""
    nodes = g["nodes"]
    n = len(nodes)
    for i, node in enumerate(nodes):
        ops = node["arith_ops"]
        if node["virtual"] and ops:
            add(f"nodes[{i}].arith_ops", "nút ảo phải có arith_ops = []")
        if list(ops) != sorted(ops, key=ARITH_ORDER.index):
            add(f"nodes[{i}].arith_ops", f"phải sắp theo thứ tự {list(ARITH_ORDER)}")
    succ: dict[int, set[int]] = {}
    for s, d, _ in g["edges"]:
        if 0 <= s < n and 0 <= d < n:
            succ.setdefault(s, set()).add(d)
    prev = None
    for k, (s, d) in enumerate(g["data_edges"]):
        p = f"data_edges[{k}]"
        if s == d:
            add(p, "không có cạnh dữ liệu tự nối")
        for j, x in ((0, s), (1, d)):
            if not 0 < x < n - 1:
                add(f"{p}[{j}]", f"phải là id của nút câu lệnh (1…{n - 2})")
            elif nodes[x]["unreachable"]:
                add(f"{p}[{j}]", "nút không đến được từ ENTRY không có cạnh dữ liệu")
        if prev is not None and (s, d) <= prev:
            add(p, "cạnh dữ liệu phải không trùng và sắp theo (nguồn, đích)")
        prev = (s, d)
        if 0 < s < n - 1 and 0 < d < n - 1 and s != d:
            seen, queue = {s}, deque([s])
            while queue and d not in seen:
                for m in succ.get(queue.popleft(), ()):
                    if m not in seen:
                        seen.add(m)
                        queue.append(m)
            if d not in seen:
                add(p, f"không có đường CFG từ nút {s} tới nút {d}")


def _dedupe(issues: list[Issue]) -> list[Issue]:
    return sorted(set(issues), key=lambda i: (i.path, i.message))


def validate_graph(record: Any, limits: dict[str, int] | None = None) -> list[Issue]:
    """Trả về danh sách lỗi của một đồ thị; rỗng nghĩa là hợp lệ."""
    issues = _schema_issues(record)
    if issues:
        return _dedupe(issues)
    return _dedupe(_semantic_issues(record, limits or load_limits()))


def validate_records(records: Iterable[tuple[int, Any]], limits: dict[str, int] | None = None) -> list[Issue]:
    """Kiểm tra nhiều đồ thị (số dòng, bản ghi); thêm kiểm tra graph_id không trùng."""
    issues: list[Issue] = []
    first_line: dict[str, int] = {}
    for line, rec in records:
        issues += [Issue(i.path, i.message, line) for i in validate_graph(rec, limits)]
        gid = rec.get("graph_id") if isinstance(rec, dict) else None
        if isinstance(gid, str):
            if gid in first_line:
                issues.append(Issue("graph_id", f"trùng với dòng {first_line[gid]}", line))
            else:
                first_line[gid] = line
    return issues


def read_jsonl(path: str | Path) -> tuple[list[tuple[int, Any]], list[Issue]]:
    """Đọc tệp JSONL: trả về (danh sách (số dòng, bản ghi), lỗi đọc JSON)."""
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
    return records, issues


def validate_jsonl(path: str | Path, limits: dict[str, int] | None = None) -> list[Issue]:
    """Kiểm tra một tệp JSONL, mỗi dòng một đồ thị graph-v1 hoặc graph-v2."""
    records, issues = read_jsonl(path)
    return issues + validate_records(records, limits)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Kiểm tra tệp đồ thị theo schema graph-v1 hoặc graph-v2.")
    parser.add_argument("files", nargs="+", help="Tệp .jsonl (mỗi dòng một đồ thị) hoặc .json (một đồ thị)")
    parser.add_argument("--show", type=int, default=20, help="Số lỗi tối đa in ra cho mỗi tệp (mặc định 20)")
    args = parser.parse_args(argv)

    total_bad = 0
    for name in args.files:
        if name.endswith(".jsonl"):
            records, issues = read_jsonl(name)
            issues += validate_records(records)
            count = len(records)
        else:
            issues = validate_graph(json.loads(Path(name).read_text(encoding="utf-8")))
            count = 1
        bad = {i.line for i in issues}
        total_bad += len(issues)
        status = "OK" if not issues else "LỖI"
        print(f"[{status}] {name}: {count} đồ thị, {len(issues)} lỗi ở {len(bad)} đồ thị")
        for issue in issues[: args.show]:
            print(f"    {issue}")
        if len(issues) > args.show:
            print(f"    … và {len(issues) - args.show} lỗi khác (dùng --show để in thêm)")
    return 0 if total_bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
