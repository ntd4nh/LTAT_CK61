"""Bộ dữ liệu giả có sẵn các ca trùng, để viết trước D-06 (lọc trùng, chia tập) và D-07 (lấy mẫu kiểm định nhãn).

Khi chưa có đồ thị thật của G-04, module này sinh trong một thư mục:

- ``raw/<contract_uid>.sol`` (dự án nhiều tệp: ``raw/<contract_uid>/*.sol``): mã nguồn giả, giống Solidity về từ
  vựng nhưng không biên dịch được;
- ``manifest.csv``: đúng định dạng manifest của D-01, ``local_path`` tính từ thư mục này;
- ``samples.jsonl``: mẫu ``sample-v1``, 100% qua validator S-01;
- ``graphs.jsonl``: đồ thị ``graph-v1`` (lấy từ ``sbpvd.graph.mock``), 100% qua validator S-02, khớp từng mẫu;
- ``truth.json``: các ca có sẵn, để test đối chiếu.

==============  =====================================================================================
Ca              Nội dung
==============  =====================================================================================
``exact``       hợp đồng chép lại, chỉ khác chú thích và thụt lề → trùng tuyệt đối
``near``        hợp đồng sửa vài dòng (Jaccard 5-gram cao) → phải vào cùng nhóm
``far``         hợp đồng sửa hơn nửa số dòng (Jaccard thấp) → không bị gộp
``library``     một hàm thư viện lặp lại ở nhiều hợp đồng → cùng hash hàm, chỉ giữ một bản
``conflict``    cùng một hàm: ở hợp đồng này nhãn 1 (đã gỡ SBP), ở hợp đồng kia nhãn 0
``project``     một hợp đồng gồm hai tệp (bố cục ``project_dirs`` của D-01)
``no_graph``    một mẫu không có đồ thị (như khi G-04 bỏ qua mẫu)
==============  =====================================================================================

Tất định theo ``seed``. Vị trí (``span``) trong đồ thị không khớp với mã nguồn giả.

Dùng (trong ``implement/``)::

    python -m sbpvd.data.mock_corpus --out data/mock/corpus [--contracts 60] [--seed 0]
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import random
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sbpvd.data import collect
from sbpvd.data.validate import validate_sample
from sbpvd.graph import mock
from sbpvd.graph.validate import validate_graph

ROOT = Path(__file__).resolve().parents[3]
DATASET = "mock"
MIN_CONTRACTS = 24
FUNCTION_BASES = ["withdraw", "deposit", "claim", "pay", "redeem", "execute", "swap", "harvest", "stake", "settle"]
NAMES = ["amount", "bal", "owner", "user", "to", "src", "fee", "rate", "share", "debt", "lp", "vault", "pool",
         "reward", "nonce", "price", "cap", "limit"]
WORDS = ["rút", "nạp", "phí", "kiểm", "tra", "số", "dư", "note", "todo", "fix", "audit", "safe", "check", "pool"]

# Chỉ số hợp đồng của các ca đặc biệt.
EXACT = (0, 1)
NEAR = (2, 3)
FAR = (4, 5)
LIBRARY = tuple(range(6, 14))
CONFLICT = (14, 15)
PROJECT = 16
NO_GRAPH = 17


@dataclass
class MockCorpus:
    root: Path
    sources: Path
    samples: Path
    graphs: Path
    truth: dict[str, Any]


def _ident(rng: random.Random) -> str:
    return f"{rng.choice(NAMES)}{rng.randint(0, 99999)}"


def _code_line(rng: random.Random) -> str:
    a, b, c, n = _ident(rng), _ident(rng), _ident(rng), rng.randint(1, 10**6)
    return [
        f"uint256 {a} = {b} + {n};",
        f"balances[{a}] -= {b} * {n};",
        f'require({a} >= {b}, "{c}");',
        f"emit Moved({a}, {b}, {n});",
        f'(bool {a}, ) = {b}.call{{value: {n}}}("");',
        f"if ({a} > {n}) {{ {b} = {c}; }}",
        f"{a} = IToken({b}).balanceOf({c});",
        f"for (uint256 i = 0; i < {n}; i++) {{ {a} += {b}; }}",
    ][rng.randrange(8)]


def _comment(rng: random.Random) -> str:
    return "// " + " ".join(rng.choice(WORDS) for _ in range(4))


def _body(rng: random.Random) -> list[str]:
    lines = []
    for _ in range(rng.randint(80, 140)):
        if rng.random() < 0.08:
            lines.append(_comment(rng))
        lines.append(_code_line(rng))
    return lines


def _library(seed: int) -> list[str]:
    rng = random.Random(seed * 7_919 + 99)
    return ["library MockLib {", *(f"    {_code_line(rng)}" for _ in range(25)), "}"]


def _render(name: str, body: list[str], extra: list[str] | None = None) -> str:
    lines = ["pragma solidity ^0.8.0;", "", *(extra or []), f"contract {name} {{", *(f"    {x}" for x in body), "}"]
    return "\n".join(lines) + "\n"


def _reformat(text: str, rng: random.Random) -> str:
    """Giữ nguyên chuỗi token, chỉ đổi chú thích và khoảng trắng (trùng tuyệt đối)."""
    out = ["/* bản chép lại: chỉ khác chú thích và khoảng trắng */"]
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("//"):
            continue
        if rng.random() < 0.1:
            out.append(_comment(rng))
        out.append(("\t" if line.startswith("    ") else "") + s + ("   " if rng.random() < 0.2 else ""))
    return "\r\n".join(out) + "\r\n"


def _mutate(body: list[str], rng: random.Random, fraction: float) -> list[str]:
    """Thay ``fraction`` số dòng mã (không tính chú thích) bằng dòng mới."""
    out = list(body)
    code = [i for i, x in enumerate(out) if not x.startswith("//")]
    for i in rng.sample(code, max(1, round(fraction * len(code)))):
        out[i] = _code_line(rng)
    return out


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _graph_for(template: dict[str, Any], sid: str, contract: str, function: str, file_path: str,
               positive: bool) -> dict[str, Any]:
    g = copy.deepcopy(template)
    g.update(graph_id=sid, sample_id=sid, file_path=file_path, contract=contract, function=function)
    if not positive:
        for n in g["nodes"]:
            if not n["virtual"]:
                n["label"] = 0
    return g


def _sample_for(g: dict[str, Any], uid: str, source_ref: str, source_sha256: str, positive: bool,
                neutral_source: str | None) -> dict[str, Any]:
    stmts = [n for n in g["nodes"] if not n["virtual"]]
    start = g["function_src"].split(":")[0]
    return {
        "schema_version": "sample-v1", "sample_id": g["sample_id"], "contract_uid": uid, "group_id": None,
        "source_dataset": DATASET, "source_ref": source_ref, "source_sha256": source_sha256,
        "variant": "stripped" if positive else "original_unguarded",
        "sbp": [{"type": "R1a", "name": "nonReentrant", "pattern": "flag", "removed_src": f"{start}:12:0"}]
        if positive else [],
        "neutral_source": None if positive else neutral_source,
        "solc_version": g["solc_version"], "file_path": g["file_path"], "contract": g["contract"],
        "function": g["function"], "function_src": g["function_src"],
        "statement_labels": [{"stmt_src": n["src"], "label": 1, "rule": "L1", "call_kind": n["call_kind"]}
                             for n in stmts if n["label"] == 1],
        "statement_calls": [{"stmt_src": n["src"], "call_kind": n["call_kind"], "call_count": 1}
                            for n in stmts if n["call_kind"] is not None],
        "default_label": 0,
    }


def build(out: str | Path, contracts: int = 60, seed: int = 0, sbp_rate: float = 0.35) -> MockCorpus:
    """Sinh bộ dữ liệu giả vào thư mục ``out``. Tất định theo (``contracts``, ``seed``, ``sbp_rate``)."""
    if contracts < MIN_CONTRACTS:
        raise ValueError(f"cần ít nhất {MIN_CONTRACTS} hợp đồng để có đủ các ca đặc biệt")
    root = Path(out)
    rng = random.Random(seed)
    pool = mock.generate(contracts * 12, seed=seed, stripped_rate=0.5)
    pos_pool = [g for g in pool if any(n["label"] == 1 for n in g["nodes"])]
    neg_pool = [g for g in pool if not any(n["label"] == 1 for n in g["nodes"])]
    library_fn = neg_pool.pop()
    conflict_fn = pos_pool.pop()
    library = _library(seed)

    texts: dict[int, dict[str, str]] = {}     # chỉ số → {đường dẫn tương đối: nội dung}
    bodies: dict[int, list[str]] = {}
    plans: dict[int, list[tuple[str, dict[str, Any], bool]]] = {}  # (tên hàm, đồ thị mẫu, nhãn 1?)

    def uid(i: int) -> str:
        return f"mk-{i:04d}"

    def name(i: int) -> str:
        return f"Mock{i:04d}"

    cname = {i: name(i) for i in range(contracts)}

    def new_functions(i: int, has_sbp: bool) -> list[tuple[str, dict[str, Any], bool]]:
        nf = rng.randint(2, 5)
        n_pos = rng.randint(1, min(2, nf)) if has_sbp else 0
        bases = rng.sample(FUNCTION_BASES, nf)
        return [(f"{b}{i}", pos_pool.pop() if k < n_pos else neg_pool.pop(), k < n_pos) for k, b in enumerate(bases)]

    for i in range(contracts):
        if i == EXACT[1]:
            texts[i] = {f"raw/{uid(i)}.sol": _reformat(texts[EXACT[0]][f"raw/{uid(EXACT[0])}.sol"], rng)}
            cname[i] = cname[EXACT[0]]  # cùng mã nguồn nên cùng tên hợp đồng và tên hàm, chỉ khác contract_uid
            plans[i] = list(plans[EXACT[0]])
            continue
        if i in (NEAR[1], FAR[1]):
            base = NEAR[0] if i == NEAR[1] else FAR[0]
            bodies[i] = _mutate(bodies[base], rng, 0.03 if i == NEAR[1] else 0.6)
            texts[i] = {f"raw/{uid(i)}.sol": _render(name(i), bodies[i])}
            kept = plans[base][:-1] if i == NEAR[1] else []
            plans[i] = [(fn.replace(str(base), str(i)), g, p) for fn, g, p in kept] + new_functions(i, False)
            continue
        bodies[i] = _body(rng)
        # bản nhãn 1 của ca xung đột nằm ở hợp đồng có contract_uid lớn hơn, để "giữ bản có nhiều nhãn 1 nhất" khác
        # "giữ sample_id nhỏ nhất"
        has_sbp = i == CONFLICT[1] or (i not in (CONFLICT[0], NO_GRAPH) and rng.random() < sbp_rate)
        plans[i] = new_functions(i, has_sbp)
        extra = library if i in LIBRARY else None
        if i in LIBRARY:
            plans[i].append((f"mulDiv{i}", library_fn, False))
        if i in CONFLICT:
            plans[i].append(("payout", conflict_fn, i == CONFLICT[1]))
        if i == PROJECT:
            texts[i] = {f"raw/{uid(i)}/Main.sol": _render(name(i), bodies[i][: len(bodies[i]) // 2]),
                        f"raw/{uid(i)}/Helper.sol": _render(f"{name(i)}Helper", bodies[i][len(bodies[i]) // 2:])}
        else:
            texts[i] = {f"raw/{uid(i)}.sol": _render(name(i), bodies[i], extra)}

    rows, samples, graphs = [], [], []
    no_graph: str | None = None
    for i in range(contracts):
        for rel, text in texts[i].items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))
        main_rel = next(iter(texts[i]))
        main_bytes = (root / main_rel).read_bytes()
        for rel in texts[i]:
            data = (root / rel).read_bytes()
            rows.append({"contract_uid": uid(i), "source_dataset": DATASET,
                         "source_ref": rel.removeprefix("raw/"), "local_path": rel, "sha256": _sha256(data),
                         "n_bytes": str(len(data)), "license": "none", "spdx": "", "pragma": "^0.8.0",
                         "solc_hint": "", "is_main": ("1" if rel == main_rel else "0") if i == PROJECT else ""})
        has_sbp = any(p for _, _, p in plans[i])
        for fn, template, positive in plans[i]:
            sid = f"{uid(i)}__{cname[i]}__{fn}__{'strip-R1a' if positive else 'orig'}"
            g = _graph_for(template, sid, cname[i], fn, main_rel, positive)
            s = _sample_for(g, uid(i), main_rel.removeprefix("raw/"), _sha256(main_bytes), positive,
                            "unguarded_in_sbp_contract" if has_sbp else "contract_without_sbp")
            samples.append(s)
            if i == NO_GRAPH and no_graph is None:
                no_graph = sid
                continue
            graphs.append(g)

    for s in samples:
        issues = validate_sample(s)
        if issues:  # pragma: no cover - lỗi của chính module này
            raise RuntimeError(f"mẫu giả {s['sample_id']} không qua sample-v1: {issues[:3]}")
    for g in graphs:
        issues = validate_graph(g)
        if issues:  # pragma: no cover
            raise RuntimeError(f"đồ thị giả {g['graph_id']} không qua graph-v1: {issues[:3]}")

    samples.sort(key=lambda s: s["sample_id"])
    graphs.sort(key=lambda g: g["graph_id"])
    sources = root / "manifest.csv"
    collect.write_manifest(rows, sources)
    samples_path, graphs_path = root / "samples.jsonl", root / "graphs.jsonl"
    with open(samples_path, "w", encoding="utf-8", newline="\n") as f:
        for s in samples:
            f.write(json.dumps(s, ensure_ascii=False, separators=(",", ":")) + "\n")
    mock.write_jsonl(graphs, graphs_path)

    def sids(i: int) -> list[str]:
        return sorted(s["sample_id"] for s in samples if s["contract_uid"] == uid(i))

    truth = {
        "exact": [uid(EXACT[0]), uid(EXACT[1])],
        "near": [uid(NEAR[0]), uid(NEAR[1])],
        "far": [uid(FAR[0]), uid(FAR[1])],
        "library": {"contracts": [uid(i) for i in LIBRARY],
                    "sample_ids": sorted(s for i in LIBRARY for s in sids(i) if f"__mulDiv{i}__" in s)},
        "conflict": {"positive": f"{uid(CONFLICT[1])}__{name(CONFLICT[1])}__payout__strip-R1a",
                     "neutral": f"{uid(CONFLICT[0])}__{name(CONFLICT[0])}__payout__orig"},
        "project": uid(PROJECT),
        "no_graph": no_graph,
        "contracts": contracts,
        "samples": len(samples),
        "graphs": len(graphs),
    }
    (root / "truth.json").write_text(json.dumps(truth, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return MockCorpus(root, sources, samples_path, graphs_path, truth)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Sinh bộ dữ liệu giả có sẵn các ca trùng cho D-06, D-07.")
    parser.add_argument("--out", default="data/mock/corpus", help="thư mục ra (mặc định data/mock/corpus)")
    parser.add_argument("--contracts", type=int, default=60)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)
    out = Path(args.out) if Path(args.out).is_absolute() else ROOT / args.out
    try:
        c = build(out, args.contracts, args.seed)
    except (ValueError, OSError) as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1
    print(f"Đã ghi {c.truth['contracts']} hợp đồng, {c.truth['samples']} mẫu, {c.truth['graphs']} đồ thị vào {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
