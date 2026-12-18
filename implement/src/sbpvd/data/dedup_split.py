"""Lọc trùng, gom nhóm và chia train/validation/test (việc D-06). Đặc tả: P-04 mục 5.1; tham số: ``configs/split.yaml``.

Đầu vào (đọc theo luồng, không nạp cả tệp):

- ``samples`` (``sample-v1``, D-05; hoặc ``sample-v2`` của X-04): lấy ``sample_id`` và ``contract_uid``;
- ``graphs`` (``graph-v1``, G-04; hoặc ``graph-v2``): đầu vào mô hình của từng mẫu (cây AST con đã chuẩn hóa, cạnh
  CFG) và nhãn. Một lần chạy chỉ một phiên bản schema cho mỗi loại tệp;
- manifest nguồn của D-01 (``data/manifest.csv``): các tệp mã nguồn của từng ``contract_uid``.

Các bước, theo thứ tự [ĐX trừ chỗ ghi P-04]:

1. **Trùng tuyệt đối** (cấp hợp đồng): hash chuỗi token của mã nguồn đã bỏ chú thích và khoảng trắng; hợp đồng
   nhiều tệp lấy hash của tập hash từng tệp. Mỗi cụm giữ hợp đồng có ``contract_uid`` nhỏ nhất; mẫu của các hợp
   đồng còn lại bị loại với lý do ``dup_contract``.
2. Mẫu không có đồ thị (G-04 đã bỏ qua) bị loại với lý do ``no_graph``.
3. **Trùng hàm:** hash của đầu vào mô hình: ``types``, ``values``, ``parent`` của mọi nút theo thứ tự, và cạnh. Mỗi
   hash giữ một mẫu: mẫu có nhiều nhãn 1 nhất, hòa thì ``sample_id`` nhỏ nhất. Các bản còn lại bị loại với lý do
   ``dup_function``. Hàm thư viện lặp lại ở nhiều hợp đồng vì vậy chỉ còn một bản, và **không** kéo các hợp đồng đó
   vào chung một nhóm. Cụm mà các bản có nhãn khác nhau được ghi là xung đột nhãn (cho D-08).
4. **Nhóm:** đơn vị là một ``contract_uid`` (hợp đồng gốc và mọi biến thể của nó). Hai đơn vị có Jaccard ước lượng
   ≥ 0,8 (MinHash 128 hoán vị trên tập 5-gram token, P-04) vào cùng nhóm; hợp theo bắc cầu. Ứng viên tìm bằng LSH
   32 dải × 4 hàng. ``group_id`` = ``g-`` + ``contract_uid`` nhỏ nhất trong nhóm.
5. **Chia 80/10/10 theo nhóm** (P-04), phân tầng theo nhóm có hay không có nhãn 1. Trọng số của nhóm là số nhãn 1
   ở tầng dương và số câu lệnh ở tầng âm. Nhóm lớn (≥ ``large_group`` trọng số của tầng) xếp trước, từ lớn đến nhỏ;
   các nhóm còn lại theo thứ tự sha256(seed, group_id). Mỗi nhóm vào tập đang thiếu nhiều nhất so với tỷ lệ.

**Ràng buộc với một lần chia có sẵn** (``--forced-from``, X-04, ``overflow-label-spec.md`` mục 9) [ĐX]: nhóm nào chứa
hợp đồng đã có trong lần chia cũ (``data-v1``) thì lấy tập của hợp đồng đó; nhiều tập khác nhau thì ưu tiên test,
rồi val, rồi train. Các nhóm này được xếp trước và tính vào phần đã có của từng tập, các nhóm còn lại chia như bước 5.
Kiểm tra thêm: hợp đồng của lần chia cũ không vào tập "thấp" hơn tập cũ (thứ tự train < val < test). Không dùng tùy
chọn này thì kết quả giống hệt trước (``data-v1``).

Đầu ra (thư mục ``--out``, mặc định ``data/splits/``):

- ``manifest.json`` (``split-v1``): ``samples`` (sample_id → tập, chỉ mẫu được giữ; M-03 đọc khóa này),
  ``contracts`` (contract_uid → group_id), ``groups``, ``removed`` (mẫu bị loại, lý do, bản được giữ), thống kê.
  Chạy lại cùng đầu vào và cấu hình cho tệp giống hệt từng byte;
- ``train.jsonl``, ``val.jsonl``, ``test.jsonl``: đồ thị của mẫu được giữ, giữ nguyên dòng gốc, theo thứ tự đầu vào;
- ``run.json``: commit, phiên bản, sha256 của manifest;
- báo cáo Markdown (``--report``), có kết quả ba kiểm tra rò rỉ.

Dùng (trong ``implement/``)::

    python -m sbpvd.data.dedup_split run --samples "data/samples/*.jsonl" --graphs "data/graphs/*.jsonl" \\
        --sources data/manifest.csv --out data/splits --report docs/reports/split-report.md
    python -m sbpvd.data.dedup_split check --manifest data/splits/manifest.json --graphs "data/graphs/*.jsonl" \\
        --sources data/manifest.csv
"""

from __future__ import annotations

import argparse
import copy
import csv
import glob
import hashlib
import json
import math
import os
import platform
import re
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Iterator

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[3]
CONFIG_PATH = ROOT / "configs" / "split.yaml"
FORMAT = "split-v1"
SPLITS = ("train", "val", "test")
REASONS = ("dup_contract", "no_graph", "dup_function")
SAMPLE_SCHEMAS = ("sample-v1", "sample-v2")
GRAPH_SCHEMAS = ("graph-v1", "graph-v2")
FORCE_PRIORITY = ("test", "val", "train")
PRIME = 4294967311  # số nguyên tố nhỏ nhất lớn hơn 2^32: a·x + b < 2^64 với a, b, x < 2^32
EXHAUSTIVE_LIMIT = 3000  # dưới số hợp đồng này, kiểm tra gần trùng chéo tập xét mọi cặp thay vì chỉ ứng viên LSH


class SplitError(ValueError):
    """Đầu vào hoặc cấu hình không dùng được để chia tập."""


# ---------------------------------------------------------------------------
# Cấu hình
# ---------------------------------------------------------------------------

def check_config(cfg: Any) -> dict[str, Any]:
    if not isinstance(cfg, dict):
        raise SplitError("cấu hình chia tập phải là một bảng")
    unknown = sorted(set(cfg) - {"seed", "ratios", "near_dup", "large_group"})
    if unknown:
        raise SplitError(f"khóa lạ trong cấu hình chia tập: {unknown}")
    seed = cfg.get("seed")
    if not isinstance(seed, int) or isinstance(seed, bool) or seed < 0:
        raise SplitError("seed phải là số nguyên ≥ 0")
    ratios = cfg.get("ratios")
    if not isinstance(ratios, dict) or set(ratios) != set(SPLITS):
        raise SplitError(f"ratios phải có đúng các khóa {list(SPLITS)}")
    if any(not isinstance(v, (int, float)) or isinstance(v, bool) or v <= 0 for v in ratios.values()):
        raise SplitError("mỗi tỷ lệ phải là số dương")
    if abs(sum(ratios.values()) - 1) > 1e-9:
        raise SplitError(f"tổng tỷ lệ phải bằng 1, đang là {sum(ratios.values())}")
    nd = cfg.get("near_dup")
    if not isinstance(nd, dict) or set(nd) != {"num_perm", "shingle", "bands", "threshold"}:
        raise SplitError("near_dup phải có đúng các khóa num_perm, shingle, bands, threshold")
    for key in ("num_perm", "shingle", "bands"):
        if not isinstance(nd[key], int) or isinstance(nd[key], bool) or nd[key] < 1:
            raise SplitError(f"near_dup.{key} phải là số nguyên ≥ 1")
    if nd["num_perm"] % nd["bands"]:
        raise SplitError("near_dup.num_perm phải chia hết cho near_dup.bands")
    if not isinstance(nd["threshold"], (int, float)) or not 0 < nd["threshold"] <= 1:
        raise SplitError("near_dup.threshold phải thuộc (0, 1]")
    large = cfg.get("large_group")
    if not isinstance(large, (int, float)) or isinstance(large, bool) or not 0 < large <= 1:
        raise SplitError("large_group phải thuộc (0, 1]")
    return {"seed": seed, "ratios": {s: float(ratios[s]) for s in SPLITS},
            "near_dup": {"num_perm": nd["num_perm"], "shingle": nd["shingle"], "bands": nd["bands"],
                         "threshold": float(nd["threshold"])},
            "large_group": float(large)}


def load_config(path: str | Path = CONFIG_PATH) -> dict[str, Any]:
    return check_config(yaml.safe_load(Path(path).read_text(encoding="utf-8")))


def config_hash(cfg: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Token mã nguồn, trùng tuyệt đối, MinHash
# ---------------------------------------------------------------------------

_LEX = re.compile(r"""
    (?P<ws>\s+)
  | (?P<comment>//[^\n]*|/\*.*?(?:\*/|\Z))
  | (?P<tok>
        (?:hex|unicode)?"(?:[^"\\\n]|\\.)*"
      | (?:hex|unicode)?'(?:[^'\\\n]|\\.)*'
      | [A-Za-z_$][A-Za-z0-9_$]*
      | 0[xX][0-9a-fA-F_]*
      | \d[\d_]*(?:\.[\d_]+)?(?:[eE]-?\d+)?
      | \.\d[\d_]*(?:[eE]-?\d+)?
      | >>>=|<<=|>>=|>>>|\*\*=|\*\*|&&|\|\||\+\+|--|==|!=|<=|>=|<<|>>|\+=|-=|\*=|/=|%=|&=|\|=|\^=|=>|->|:=
      | .)
""", re.S | re.X)


def tokens(text: str) -> list[str]:
    """Token của mã nguồn Solidity sau khi bỏ chú thích và khoảng trắng. Chuỗi ký tự giữ nguyên, kể cả ``//`` bên trong."""
    return [m.group("tok") for m in _LEX.finditer(text) if m.lastgroup == "tok"]


def tokens_digest(toks: list[str]) -> str:
    return hashlib.sha256("\n".join(toks).encode("utf-8")).hexdigest()


@lru_cache(maxsize=1 << 20)
def _token_hash(tok: str) -> int:
    return int.from_bytes(hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest(), "little")


def shingles(toks: list[str], k: int) -> np.ndarray:
    """Tập hash 32 bit của các k-gram token (đã sắp xếp, không lặp). Ít hơn k token thì cả dãy là một k-gram."""
    n = len(toks)
    if n == 0:
        return np.empty(0, dtype=np.uint64)
    k = min(k, n)
    th = np.fromiter((_token_hash(t) for t in toks), dtype=np.uint64, count=n)
    m = n - k + 1
    with np.errstate(over="ignore"):
        h = th[:m].copy()
        for j in range(1, k):
            h = h * np.uint64(0x9E3779B97F4A7C15) + th[j:j + m]
        h ^= h >> np.uint64(31)
        h *= np.uint64(0xBF58476D1CE4E5B9)
        h ^= h >> np.uint64(29)
    return np.unique(h & np.uint64(0xFFFFFFFF))


@lru_cache(maxsize=8)
def _perm(num_perm: int) -> tuple[np.ndarray, np.ndarray]:
    """Tham số (a, b) của num_perm hàm băm h(x) = (a·x + b) mod PRIME, sinh từ sha256 nên giống nhau trên mọi máy."""
    a, b = [], []
    for i in range(num_perm):
        d = hashlib.sha256(f"sbpvd-minhash-{i}".encode()).digest()
        a.append(int.from_bytes(d[:4], "little") or 1)
        b.append(int.from_bytes(d[4:8], "little"))
    return np.array(a, dtype=np.uint64), np.array(b, dtype=np.uint64)


def minhash(sh: np.ndarray, num_perm: int) -> np.ndarray:
    """Chữ ký MinHash của một tập hash 32 bit. Tập rỗng cho chữ ký toàn PRIME (không khớp với tập nào khác rỗng)."""
    a, b = _perm(num_perm)
    sig = np.full(num_perm, PRIME, dtype=np.uint64)
    p = np.uint64(PRIME)
    for lo in range(0, len(sh), 2048):
        x = sh[lo:lo + 2048]
        v = (a[:, None] * x[None, :] + b[:, None]) % p
        np.minimum(sig, v.min(axis=1), out=sig)
    return sig


def jaccard(sh_a: np.ndarray, sh_b: np.ndarray) -> float:
    """Jaccard đúng của hai tập hash (dùng trong test và báo cáo)."""
    if not len(sh_a) and not len(sh_b):
        return 1.0
    inter = len(np.intersect1d(sh_a, sh_b, assume_unique=True))
    return inter / (len(sh_a) + len(sh_b) - inter)


@dataclass
class Fingerprint:
    digest: str            # trùng tuyệt đối
    signature: np.ndarray  # MinHash
    n_tokens: int


def fingerprint(texts: Iterable[str], k: int, num_perm: int) -> Fingerprint:
    digests, parts, n = [], [], 0
    for text in texts:
        toks = tokens(text)
        n += len(toks)
        digests.append(tokens_digest(toks))
        parts.append(shingles(toks, k))
    digest = hashlib.sha256("\n".join(sorted(digests)).encode()).hexdigest()
    sh = np.unique(np.concatenate(parts)) if parts else np.empty(0, dtype=np.uint64)
    return Fingerprint(digest, minhash(sh, num_perm), n)


def read_sources(path: str | Path) -> dict[str, list[dict[str, str]]]:
    """Manifest D-01 → {contract_uid: [dòng, ...]} theo thứ tự source_ref."""
    out: dict[str, list[dict[str, str]]] = defaultdict(list)
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            out[row["contract_uid"]].append(row)
    return {uid: sorted(rows, key=lambda r: r["source_ref"]) for uid, rows in out.items()}


def contract_fingerprints(uids: Iterable[str], sources: dict[str, list[dict[str, str]]], base: Path,
                          cfg: dict[str, Any]) -> dict[str, Fingerprint]:
    """Đọc mã nguồn của từng hợp đồng (kiểm tra sha256 với manifest D-01) và tính dấu vân tay."""
    nd = cfg["near_dup"]
    out = {}
    missing = sorted(u for u in uids if u not in sources)
    if missing:
        raise SplitError(f"{len(missing)} contract_uid có mẫu nhưng không có trong manifest nguồn, ví dụ {missing[:3]}")
    for uid in sorted(uids):
        texts = []
        for row in sources[uid]:
            path = base / row["local_path"]
            try:
                data = path.read_bytes()
            except OSError as exc:
                raise SplitError(f"không đọc được mã nguồn của {uid}: {path} ({exc.strerror})") from exc
            if hashlib.sha256(data).hexdigest() != row["sha256"]:
                raise SplitError(f"{path}: sha256 khác manifest nguồn (tệp đã đổi sau D-01)")
            texts.append(data.decode("utf-8", errors="replace"))
        out[uid] = fingerprint(texts, nd["shingle"], nd["num_perm"])
    return out


# ---------------------------------------------------------------------------
# Đọc samples và graphs
# ---------------------------------------------------------------------------

def expand(patterns: Iterable[str | Path]) -> list[Path]:
    """Mở rộng mẫu glob (tương đối thì tính từ ``implement/``); giữ thứ tự, bỏ trùng."""
    out: list[Path] = []
    for p in patterns:
        p = Path(p) if Path(p).is_absolute() else ROOT / p
        hits = sorted(Path(x) for x in glob.glob(str(p))) if glob.has_magic(str(p)) else [p]
        if not hits:
            raise SplitError(f"không có tệp nào khớp {p}")
        out += [h for h in hits if h not in out]
    return out


def iter_jsonl(path: Path) -> Iterator[tuple[int, dict[str, Any]]]:
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            if line.strip():
                try:
                    yield line_no, json.loads(line)
                except json.JSONDecodeError as exc:
                    raise SplitError(f"{path}:{line_no}: không đọc được JSON ({exc.msg})") from exc


def file_info(path: Path, records: int) -> dict[str, Any]:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return {"name": path.name, "sha256": h.hexdigest(), "records": records}


def contract_of(sample_id: str) -> str:
    return sample_id.split("__", 1)[0]


def read_samples(paths: list[Path]) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """{sample_id: contract_uid} của mọi mẫu."""
    out: dict[str, str] = {}
    info = []
    schema = None
    for path in paths:
        n = 0
        for line_no, s in iter_jsonl(path):
            n += 1
            v = s.get("schema_version")
            if v not in SAMPLE_SCHEMAS or (schema is not None and v != schema):
                raise SplitError(f"{path}:{line_no}: cần {schema or ' hoặc '.join(SAMPLE_SCHEMAS)}, gặp {v!r}")
            schema = v
            sid, uid = s["sample_id"], s["contract_uid"]
            if contract_of(sid) != uid:
                raise SplitError(f"{path}:{line_no}: sample_id {sid} không bắt đầu bằng contract_uid {uid}")
            if sid in out:
                raise SplitError(f"{path}:{line_no}: sample_id {sid} lặp")
            out[sid] = uid
        info.append(file_info(path, n))
    return out, info


def function_hash(g: dict[str, Any]) -> str:
    """Hash đầu vào mô hình của một hàm: cây AST con đã chuẩn hóa của mọi nút theo thứ tự, và cạnh CFG.

    Không gồm tên hàm, tên hợp đồng, vị trí hay nhãn."""
    payload = [[[n["ast"]["types"], n["ast"]["values"], n["ast"]["parent"]] for n in g["nodes"]], g["edges"]]
    return hashlib.sha256(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()[:32]


@dataclass(slots=True)  # 1,1 triệu bản ghi trên dữ liệu thật: slots giảm bộ nhớ
class GraphInfo:
    fhash: str
    statements: int
    positives: int
    labels: str  # nhãn của các nút câu lệnh theo thứ tự, để phát hiện xung đột nhãn


def graph_info(g: dict[str, Any]) -> GraphInfo:
    labels = [n["label"] for n in g["nodes"] if not n["virtual"]]
    return GraphInfo(function_hash(g), len(labels), sum(1 for x in labels if x == 1), "".join(map(str, labels)))


def scan_graphs(paths: list[Path], known: dict[str, str]) -> tuple[dict[str, GraphInfo], list[dict[str, Any]]]:
    out: dict[str, GraphInfo] = {}
    info = []
    schema = None
    for path in paths:
        n = 0
        for line_no, g in iter_jsonl(path):
            n += 1
            v = g.get("schema_version")
            if v not in GRAPH_SCHEMAS or (schema is not None and v != schema):
                raise SplitError(f"{path}:{line_no}: cần {schema or ' hoặc '.join(GRAPH_SCHEMAS)}, gặp {v!r}")
            schema = v
            sid = g["sample_id"]
            if sid not in known:
                raise SplitError(f"{path}:{line_no}: đồ thị của sample_id {sid} không có trong samples")
            if sid in out:
                raise SplitError(f"{path}:{line_no}: có hai đồ thị cho sample_id {sid}")
            out[sid] = graph_info(g)
        info.append(file_info(path, n))
    return out, info


# ---------------------------------------------------------------------------
# Gom nhóm gần trùng
# ---------------------------------------------------------------------------

class UnionFind:
    def __init__(self, n: int):
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[x] != root:
            self.parent[x], x = root, self.parent[x]
        return root

    def union(self, a: int, b: int) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if rb < ra:
            ra, rb = rb, ra
        self.parent[rb] = ra
        return True


def min_agree(threshold: float, num_perm: int) -> int:
    """Số vị trí chữ ký trùng tối thiểu để Jaccard ước lượng ≥ ngưỡng (so bằng số nguyên, tránh sai số float)."""
    return math.ceil(threshold * num_perm - 1e-9)


def _candidate_buckets(sigs: np.ndarray, valid: np.ndarray, bands: int) -> Iterator[list[int]]:
    rows = sigs.shape[1] // bands
    for b in range(bands):
        buckets: dict[bytes, list[int]] = defaultdict(list)
        block = np.ascontiguousarray(sigs[:, b * rows:(b + 1) * rows])
        for i in np.flatnonzero(valid):
            buckets[block[i].tobytes()].append(int(i))
        for members in buckets.values():
            if len(members) > 1:
                yield members


def near_dup_pairs(sigs: np.ndarray, valid: np.ndarray, bands: int, threshold: float,
                   uf: UnionFind | None = None) -> list[tuple[int, int, int]]:
    """Các cặp (i, j, số vị trí trùng) có Jaccard ước lượng ≥ ngưỡng, trong số ứng viên LSH.

    Không có ``uf``: trả về mọi cặp như vậy. Có ``uf``: hợp nhóm ngay và chỉ ghi các cặp **nối hai nhóm còn khác
    nhau** lúc được xét, tức các cạnh của một rừng khung; bỏ qua dải mà mọi phần tử đã cùng nhóm. Nhóm thu được giống
    hệt khi ghi mọi cặp, vì cặp có hai đầu đã cùng nhóm không làm đổi nhóm. Cách này giữ bộ nhớ nhỏ trên dữ liệu thật:
    một cụm vài nghìn hợp đồng gần giống nhau (ví dụ token ERC20) có hàng triệu cặp nhưng chỉ cần vài nghìn cạnh."""
    need = min_agree(threshold, sigs.shape[1])
    found: dict[tuple[int, int], int] = {}
    for members in _candidate_buckets(sigs, valid, bands):
        if uf is not None and len({uf.find(m) for m in members}) == 1:
            continue
        idx = np.array(members)
        sub = sigs[idx]
        for lo in range(0, len(idx), 64):
            agree = (sub[lo:lo + 64, None, :] == sub[None, :, :]).sum(axis=2)
            hit = (agree >= need) & (idx[lo:lo + 64, None] < idx[None, :])
            if uf is not None:  # bỏ trước các cặp đã cùng nhóm (tính theo nhóm ở đầu khối 64 dòng)
                comp = np.fromiter((uf.find(int(m)) for m in idx), dtype=np.int64, count=len(idx))
                hit &= comp[lo:lo + 64, None] != comp[None, :]
            for a, b in zip(*np.nonzero(hit)):
                i, j = int(idx[lo + a]), int(idx[b])
                if (i, j) in found:
                    continue
                if uf is None or uf.union(i, j):
                    found[(i, j)] = int(agree[a, b])
    return sorted((i, j, c) for (i, j), c in found.items())


# ---------------------------------------------------------------------------
# Chia tập
# ---------------------------------------------------------------------------

def _rank(seed: int, key: str) -> str:
    return hashlib.sha256(f"{seed}:{key}".encode()).hexdigest()


def assign_splits(groups: dict[str, dict[str, int]], ratios: dict[str, float], seed: int,
                  large_group: float, fixed: dict[str, str] | None = None) -> dict[str, str]:
    """{group_id: tập}. ``groups[g]`` có ``statements`` và ``positives``. ``fixed``: nhóm đã có tập (ràng buộc với lần
    chia cũ); được tính vào phần đã có của tập trước khi xếp các nhóm còn lại."""
    out: dict[str, str] = dict(fixed or {})
    for positive in (True, False):
        gs = sorted(g for g, v in groups.items() if (v["positives"] > 0) == positive)
        weight = {g: groups[g]["positives"] if positive else groups[g]["statements"] for g in gs}
        total = sum(weight.values())
        load = dict.fromkeys(SPLITS, 0)
        for g in gs:
            if g in out:
                load[out[g]] += weight[g]
        gs = [g for g in gs if g not in out]
        big = sorted((g for g in gs if weight[g] >= large_group * total), key=lambda g: (-weight[g], _rank(seed, g)))
        rest = sorted((g for g in gs if weight[g] < large_group * total), key=lambda g: _rank(seed, g))
        for g in big + rest:
            s = max(SPLITS, key=lambda s: (ratios[s] * total - load[s], -SPLITS.index(s)))
            out[g] = s
            load[s] += weight[g]
    return out


# ---------------------------------------------------------------------------
# Chạy cả quy trình
# ---------------------------------------------------------------------------

@dataclass
class SplitResult:
    manifest: dict[str, Any]
    fingerprints: dict[str, Fingerprint] = field(repr=False)


def forced_splits(manifest_path: Path) -> dict[str, str]:
    """{contract_uid: tập} của một lần chia có sẵn: hợp đồng được giữ, và hợp đồng bị loại vì trùng tuyệt đối (lấy tập
    của bản được giữ, vì nội dung giống hệt)."""
    m = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if m.get("format") != FORMAT:
        raise SplitError(f"{manifest_path}: cần manifest {FORMAT}")
    out = {u: m["groups"][g]["split"] for u, g in m["contracts"].items()}
    for sid, r in m["removed"].items():
        if r["reason"] == "dup_contract" and r["dup_of"] in out:
            out.setdefault(contract_of(sid), out[r["dup_of"]])
    return out


def build_split(sample_paths: list[Path], graph_paths: list[Path], sources_path: Path, *, base: Path = ROOT,
                cfg: dict[str, Any] | None = None, forced: dict[str, str] | None = None,
                forced_source: dict[str, Any] | None = None) -> SplitResult:
    cfg = check_config(copy.deepcopy(cfg)) if cfg is not None else load_config()
    nd = cfg["near_dup"]
    samples, sample_info = read_samples(sample_paths)
    graphs, graph_info_ = scan_graphs(graph_paths, samples)
    sources = read_sources(sources_path)
    removed: dict[str, dict[str, str]] = {}

    # 1. Trùng tuyệt đối cấp hợp đồng.
    fps = contract_fingerprints(set(samples.values()), sources, base, cfg)
    by_digest: dict[str, list[str]] = defaultdict(list)
    for uid in sorted(fps):
        by_digest[fps[uid].digest].append(uid)
    dropped_contract = {uid: uids[0] for uids in by_digest.values() for uid in uids[1:]}
    for sid in sorted(samples):
        if samples[sid] in dropped_contract:
            removed[sid] = {"reason": "dup_contract", "dup_of": dropped_contract[samples[sid]]}

    # 2. Mẫu không có đồ thị.
    for sid in sorted(samples):
        if sid not in removed and sid not in graphs:
            removed[sid] = {"reason": "no_graph", "dup_of": ""}

    # 3. Trùng hàm.
    by_hash: dict[str, list[str]] = defaultdict(list)
    for sid in sorted(samples):
        if sid not in removed:
            by_hash[graphs[sid].fhash].append(sid)
    conflicts = []
    for sids in by_hash.values():
        if len(sids) == 1:
            continue
        keep = min(sids, key=lambda s: (-graphs[s].positives, s))
        for sid in sids:
            if sid != keep:
                removed[sid] = {"reason": "dup_function", "dup_of": keep}
        if len({graphs[s].labels for s in sids}) > 1:
            conflicts.append({"kept": keep, "copies": len(sids),
                              "positive_copies": sum(1 for s in sids if graphs[s].positives > 0)})
    kept = sorted(sid for sid in samples if sid not in removed)

    # 4. Nhóm gần trùng trên các hợp đồng còn mẫu được giữ.
    uids = sorted({samples[sid] for sid in kept})
    sigs = np.stack([fps[u].signature for u in uids]) if uids else np.empty((0, nd["num_perm"]), np.uint64)
    valid = np.array([fps[u].n_tokens > 0 for u in uids], dtype=bool)
    uf = UnionFind(len(uids))
    pairs = near_dup_pairs(sigs, valid, nd["bands"], nd["threshold"], uf)
    members: dict[int, list[str]] = defaultdict(list)
    for i, u in enumerate(uids):
        members[uf.find(i)].append(u)
    contract_group = {u: f"g-{ms[0]}" for ms in members.values() for u in ms}

    # 5. Chia theo nhóm, phân tầng.
    stats: dict[str, dict[str, Any]] = {}
    for sid in kept:
        g = contract_group[samples[sid]]
        st = stats.setdefault(g, {"contracts": set(), "samples": 0, "statements": 0, "positives": 0})
        st["contracts"].add(samples[sid])
        st["samples"] += 1
        st["statements"] += graphs[sid].statements
        st["positives"] += graphs[sid].positives
    fixed: dict[str, str] = {}
    forced_info: dict[str, Any] | None = None
    if forced is not None:
        conflict = 0
        for g, v in stats.items():
            want = {forced[u] for u in v["contracts"] if u in forced}
            if want:
                fixed[g] = next(s for s in FORCE_PRIORITY if s in want)
                conflict += len(want) > 1
        mine = {u: forced[u] for u in uids if u in forced}
        forced_info = {**(forced_source or {}), "contracts": dict(sorted(mine.items())), "groups_forced": len(fixed),
                       "groups_conflict": conflict,
                       "groups_by_split": {s: sum(1 for x in fixed.values() if x == s) for s in SPLITS}}
    split_of = assign_splits(stats, cfg["ratios"], cfg["seed"], cfg["large_group"], fixed)
    groups = {g: {"split": split_of[g], "contracts": sorted(v["contracts"]), "samples": v["samples"],
                  "statements": v["statements"], "positives": v["positives"]} for g, v in sorted(stats.items())}

    manifest = {
        "format": FORMAT,
        "config": cfg,
        "config_hash": config_hash(cfg),
        "inputs": {"samples": sample_info, "graphs": graph_info_,
                   "sources": file_info(sources_path, sum(len(v) for v in sources.values()))},
        "counts": {
            "samples_in": len(samples),
            "removed": {r: sum(1 for v in removed.values() if v["reason"] == r) for r in REASONS},
            "samples_kept": len(kept),
            "contracts_in": len(set(samples.values())),
            "exact_dup_clusters": sum(1 for v in by_digest.values() if len(v) > 1),
            "function_dup_clusters": sum(1 for v in by_hash.values() if len(v) > 1),
            "label_conflicts": len(conflicts),
            "contracts_kept": len(uids),
            "groups": len(groups),
            "near_dup_pairs": len(pairs),
        },
        "splits": split_summary(groups),
        "groups": groups,
        "contracts": dict(sorted(contract_group.items())),
        "samples": {sid: split_of[contract_group[samples[sid]]] for sid in kept},
        "removed": dict(sorted(removed.items())),
        "label_conflicts": sorted(conflicts, key=lambda c: c["kept"]),
        "near_dup_pairs": [[uids[i], uids[j], round(c / nd["num_perm"], 4)] for i, j, c in pairs],
    }
    if forced_info is not None:
        manifest["forced"] = forced_info
    return SplitResult(manifest, fps)


def split_summary(groups: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    out = {s: {"groups": 0, "contracts": 0, "samples": 0, "statements": 0, "positives": 0} for s in SPLITS}
    for v in groups.values():
        o = out[v["split"]]
        o["groups"] += 1
        o["contracts"] += len(v["contracts"])
        for key in ("samples", "statements", "positives"):
            o[key] += v[key]
    for o in out.values():
        o["positive_rate"] = round(o["positives"] / o["statements"], 6) if o["statements"] else 0.0
    return out


def dumps_manifest(manifest: dict[str, Any]) -> str:
    return json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=1) + "\n"


def write_manifest(manifest: dict[str, Any], path: Path) -> str:
    """Ghi manifest theo luồng (cùng từng byte với ``dumps_manifest``) và trả về sha256 của tệp.

    Không dựng cả chuỗi JSON trong RAM: manifest thật có hơn một triệu mẫu, chuỗi đó cần vài trăm MB."""
    h = hashlib.sha256()
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as f:
        enc = json.JSONEncoder(ensure_ascii=False, sort_keys=True, indent=1)
        for chunk in enc.iterencode(manifest):
            b = chunk.encode("utf-8")
            h.update(b)
            f.write(b)
        f.write(b"\n")
        h.update(b"\n")
    tmp.replace(path)
    return h.hexdigest()


def write_split_graphs(manifest: dict[str, Any], graph_paths: list[Path], out_dir: Path) -> dict[str, int]:
    """Ghi đồ thị của mẫu được giữ vào ``<out_dir>/<tập>.jsonl``, giữ nguyên dòng gốc và thứ tự đầu vào."""
    out_dir.mkdir(parents=True, exist_ok=True)
    split_of = manifest["samples"]
    tmp = {s: out_dir / f"{s}.jsonl.tmp" for s in SPLITS}
    counts = dict.fromkeys(SPLITS, 0)
    files = {s: open(p, "w", encoding="utf-8", newline="\n") for s, p in tmp.items()}
    try:
        for path in graph_paths:
            with open(path, encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    sid = json.loads(line)["sample_id"]
                    s = split_of.get(sid)
                    if s is not None:
                        files[s].write(line.rstrip("\r\n") + "\n")
                        counts[s] += 1
    finally:
        for f in files.values():
            f.close()
    for s, p in tmp.items():
        os.replace(p, out_dir / f"{s}.jsonl")
    return counts


# ---------------------------------------------------------------------------
# Kiểm tra rò rỉ (độc lập với cách chia: chỉ đọc manifest, đồ thị và mã nguồn)
# ---------------------------------------------------------------------------

@dataclass
class CheckResult:
    group_leaks: list[str]
    function_leaks: list[str]
    near_dup_leaks: list[tuple[str, str, float]]
    max_cross_jaccard: float
    cross_pairs_checked: int
    exhaustive: bool
    splits: dict[str, dict[str, Any]]

    @property
    def ok(self) -> bool:
        return not (self.group_leaks or self.function_leaks or self.near_dup_leaks)


def check_split(manifest: dict[str, Any], graph_paths: list[Path], fps: dict[str, Fingerprint], *,
                exhaustive_limit: int = EXHAUSTIVE_LIMIT) -> CheckResult:
    """Ba kiểm tra của tiêu chí hoàn thành D-06:

    1. không ``group_id`` nào (và không hợp đồng nào) có mẫu ở hơn một tập;
    2. không hash hàm nào nằm ở hơn một tập (tính lại từ đồ thị);
    3. không cặp hợp đồng nào ở hai tập khác nhau có Jaccard ước lượng ≥ ngưỡng. Xét mọi cặp khi số hợp đồng
       ≤ ``exhaustive_limit``, nếu không thì xét các ứng viên LSH."""
    nd = manifest["config"]["near_dup"]
    samples, contracts, groups = manifest["samples"], manifest["contracts"], manifest["groups"]
    group_leaks: list[str] = []
    listed: dict[str, str] = {}
    for g, v in groups.items():
        for u in v["contracts"]:
            if u in listed:
                group_leaks.append(f"hợp đồng {u} nằm trong hai nhóm {listed[u]} và {g}")
            listed[u] = g
            if contracts.get(u) != g:
                group_leaks.append(f"hợp đồng {u}: contracts ghi {contracts.get(u)}, groups ghi {g}")
    splits_of_group: dict[str, set[str]] = defaultdict(set)
    contract_split: dict[str, set[str]] = defaultdict(set)
    for sid, s in samples.items():
        u = contract_of(sid)
        g = contracts.get(u)
        if g is None or g not in groups:
            group_leaks.append(f"mẫu {sid}: hợp đồng {u} không thuộc nhóm nào")
            continue
        splits_of_group[g].add(s)
        contract_split[u].add(s)
        if groups[g]["split"] != s:
            group_leaks.append(f"mẫu {sid} ở {s} nhưng nhóm {g} ở {groups[g]['split']}")
    group_leaks += [f"nhóm {g} có mẫu ở {sorted(ss)}" for g, ss in sorted(splits_of_group.items()) if len(ss) > 1]
    for u, old in (manifest.get("forced") or {}).get("contracts", {}).items():
        g = contracts.get(u)
        if g in groups and SPLITS.index(groups[g]["split"]) < SPLITS.index(old):
            group_leaks.append(f"hợp đồng {u} ở {old} của lần chia cũ nhưng vào {groups[g]['split']}")

    hash_splits: dict[str, set[str]] = defaultdict(set)
    seen: set[str] = set()
    for path in graph_paths:
        for _, g in iter_jsonl(path):
            s = samples.get(g["sample_id"])
            if s is not None:
                seen.add(g["sample_id"])
                hash_splits[function_hash(g)].add(s)
    function_leaks = [f"hash hàm {h} nằm ở {sorted(ss)}" for h, ss in sorted(hash_splits.items()) if len(ss) > 1]
    function_leaks += [f"mẫu {sid} được giữ nhưng không có đồ thị" for sid in sorted(set(samples) - seen)]

    uids = sorted(contract_split)
    split_idx = np.array([SPLITS.index(min(contract_split[u])) for u in uids], dtype=np.int64)
    sigs = np.stack([fps[u].signature for u in uids]) if uids else np.empty((0, nd["num_perm"]), np.uint64)
    valid = np.array([fps[u].n_tokens > 0 for u in uids], dtype=bool)
    need = min_agree(nd["threshold"], nd["num_perm"])
    leaks, best, checked = [], 0, 0
    exhaustive = len(uids) <= exhaustive_limit
    if exhaustive:
        for i in range(len(uids)):
            if not valid[i]:
                continue
            other = np.flatnonzero((split_idx > split_idx[i]) & valid)
            if not len(other):
                continue
            agree = (sigs[other] == sigs[i]).sum(axis=1)
            checked += len(other)
            best = max(best, int(agree.max()))
            for j, c in zip(other[agree >= need], agree[agree >= need]):
                leaks.append((uids[i], uids[int(j)], round(int(c) / nd["num_perm"], 4)))
    else:
        # Mọi cặp ứng viên LSH nằm ở hai tập khác nhau, mỗi cặp tính một lần. Tính theo khối bằng numpy (vòng lặp
        # Python từng cặp quá chậm khi một dải có vài nghìn hợp đồng); khóa cặp là số nguyên a·n + b.
        n = len(uids)
        keys: list[np.ndarray] = []
        leak_keys: dict[int, int] = {}
        pending = 0
        for members in _candidate_buckets(sigs, valid, nd["bands"]):
            idx = np.array(members, dtype=np.int64)
            sp = split_idx[idx]
            if (sp == sp[0]).all():
                continue
            sub = sigs[idx]
            for lo in range(0, len(idx), 64):
                cross = (sp[lo:lo + 64, None] != sp[None, :]) & (idx[lo:lo + 64, None] < idx[None, :])
                aa, bb = np.nonzero(cross)
                if not len(aa):
                    continue
                agree = (sub[lo + aa] == sub[bb]).sum(axis=1)
                best = max(best, int(agree.max()))
                k = idx[lo + aa] * n + idx[bb]
                keys.append(k)
                pending += len(k)
                for key, c in zip(k[agree >= need].tolist(), agree[agree >= need].tolist()):
                    leak_keys[key] = int(c)
                if pending > 20_000_000:  # gộp định kỳ để bộ nhớ không phình theo số lần một cặp lặp lại
                    keys = [np.unique(np.concatenate(keys))]
                    pending = len(keys[0])
        checked = int(len(np.unique(np.concatenate(keys)))) if keys else 0
        leaks = [(uids[key // n], uids[key % n], round(c / nd["num_perm"], 4)) for key, c in leak_keys.items()]
    return CheckResult(group_leaks, function_leaks, sorted(leaks), round(best / nd["num_perm"], 4), checked,
                       exhaustive, split_summary(groups))


# ---------------------------------------------------------------------------
# Báo cáo
# ---------------------------------------------------------------------------

def _n(x: int) -> str:
    """Số nguyên kiểu Việt Nam: dấu chấm ngăn hàng nghìn."""
    return f"{x:,}".replace(",", ".")


def _dec(x: float, digits: int) -> str:
    """Số thập phân kiểu Việt Nam: dấu phẩy thập phân."""
    return f"{x:.{digits}f}".replace(".", ",")


def _pct(a: int, b: int) -> str:
    return f"{_dec(100 * a / b, 1)}%" if b else "—"


def render_report(manifest: dict[str, Any], check: CheckResult, manifest_sha256: str) -> str:
    c, cfg, sp = manifest["counts"], manifest["config"], manifest["splits"]
    tot = {k: sum(sp[s][k] for s in SPLITS) for k in ("groups", "contracts", "samples", "statements", "positives")}
    biggest = max(manifest["groups"].items(), key=lambda kv: (kv[1]["statements"], kv[0]), default=None)
    lines = [
        "# Báo cáo lọc trùng và chia tập (D-06)",
        "",
        "Sinh tự động bởi `python -m sbpvd.data.dedup_split run`. Không sửa tay.",
        "",
        "## 1. Đầu vào và tham số",
        "",
        "| Tệp | sha256 | Số bản ghi |",
        "| --- | --- | --- |",
    ]
    for kind in ("samples", "graphs"):
        for f in manifest["inputs"][kind]:
            lines.append(f"| {kind}: `{f['name']}` | `{f['sha256'][:16]}…` | {_n(f['records'])} |")
    src = manifest["inputs"]["sources"]
    lines += [
        f"| manifest nguồn: `{src['name']}` | `{src['sha256'][:16]}…` | {_n(src['records'])} |",
        "",
        f"- seed {cfg['seed']}; tỷ lệ {'/'.join(str(round(cfg['ratios'][s] * 100)) for s in SPLITS)} theo nhóm, "
        "phân tầng theo nhóm có/không có nhãn 1.",
        f"- Gần trùng: MinHash {cfg['near_dup']['num_perm']} hoán vị, {cfg['near_dup']['shingle']}-gram token, "
        f"LSH {cfg['near_dup']['bands']} dải, ngưỡng Jaccard ước lượng ≥ {_dec(cfg['near_dup']['threshold'], 1)}.",
        f"- `config_hash` {manifest['config_hash']}; sha256 của `manifest.json`: `{manifest_sha256}`.",
        "",
        "## 2. Lọc trùng",
        "",
        "| Bước | Số mẫu |",
        "| --- | --- |",
        f"| Mẫu đầu vào | {_n(c['samples_in'])} |",
        f"| Loại: hợp đồng trùng tuyệt đối (`dup_contract`; {_n(c['exact_dup_clusters'])} cụm) "
        f"| {_n(c['removed']['dup_contract'])} |",
        f"| Loại: không có đồ thị (`no_graph`) | {_n(c['removed']['no_graph'])} |",
        f"| Loại: hàm trùng (`dup_function`; {_n(c['function_dup_clusters'])} cụm) | {_n(c['removed']['dup_function'])} |",
        f"| **Còn lại** | **{_n(c['samples_kept'])}** |",
        "",
        f"Xung đột nhãn (cùng một hàm, các bản có nhãn khác nhau): {_n(c['label_conflicts'])} cụm. Mỗi cụm giữ bản có "
        "nhiều nhãn 1 nhất; danh sách ở khóa `label_conflicts` của manifest (D-08 phân tích tiếp).",
        "",
        "## 3. Nhóm",
        "",
        f"- {_n(c['contracts_kept'])} hợp đồng còn mẫu, gom thành {_n(c['groups'])} nhóm; {_n(c['near_dup_pairs'])} cặp gần "
        "trùng đã dùng để gộp nhóm (mỗi cặp nối hai nhóm còn khác nhau lúc được xét; số cặp = số hợp đồng − số nhóm).",
    ]
    if manifest.get("forced"):
        f = manifest["forced"]
        lines.append(f"- Ràng buộc với `{f.get('source', '?')}`: {_n(len(f['contracts']))} hợp đồng đã có tập; "
                     f"{_n(f['groups_forced'])} nhóm lấy tập theo hợp đồng đó (test {_n(f['groups_by_split']['test'])}, "
                     f"val {_n(f['groups_by_split']['val'])}, train {_n(f['groups_by_split']['train'])}); "
                     f"{_n(f['groups_conflict'])} nhóm có hợp đồng ở nhiều tập cũ (lấy test, rồi val, rồi train).")
    if biggest:
        g, v = biggest
        lines.append(f"- Nhóm lớn nhất `{g}`: {_n(len(v['contracts']))} hợp đồng, {_n(v['statements'])} câu lệnh "
                     f"({_pct(v['statements'], tot['statements'])} số câu lệnh), ở tập `{v['split']}`.")
    lines += [
        "",
        "## 4. Chia tập",
        "",
        "| Tập | Nhóm | Hợp đồng | Hàm | Câu lệnh | Nhãn 1 | Tỷ lệ nhãn 1 | % câu lệnh | % nhãn 1 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for s in SPLITS:
        v = sp[s]
        lines.append(f"| {s} | {_n(v['groups'])} | {_n(v['contracts'])} | {_n(v['samples'])} | {_n(v['statements'])} | "
                     f"{_n(v['positives'])} | {_dec(100 * v['positive_rate'], 2)}% | {_pct(v['statements'], tot['statements'])} "
                     f"| {_pct(v['positives'], tot['positives'])} |")
    lines.append(f"| **Tổng** | {_n(tot['groups'])} | {_n(tot['contracts'])} | {_n(tot['samples'])} | {_n(tot['statements'])} "
                 f"| {_n(tot['positives'])} | {_pct(tot['positives'], tot['statements'])} | | |")
    mode = "mọi cặp" if check.exhaustive else "các cặp ứng viên LSH"
    lines += [
        "",
        "## 5. Kiểm tra rò rỉ",
        "",
        "| Kiểm tra | Kết quả |",
        "| --- | --- |",
        f"| Không nhóm, không hợp đồng nào có mẫu ở hơn một tập | {'Đạt' if not check.group_leaks else 'KHÔNG ĐẠT: ' + str(len(check.group_leaks))} |",
        f"| Không hash hàm nào ở hơn một tập | {'Đạt' if not check.function_leaks else 'KHÔNG ĐẠT: ' + str(len(check.function_leaks))} |",
        f"| Gần trùng chéo tập dưới ngưỡng ({mode}: {_n(check.cross_pairs_checked)} cặp; Jaccard ước lượng lớn nhất "
        f"{_dec(check.max_cross_jaccard, 4)}) | {'Đạt' if not check.near_dup_leaks else 'KHÔNG ĐẠT: ' + str(len(check.near_dup_leaks))} |",
        "",
        "## 6. Chạy lại",
        "",
        "```",
        "python -m sbpvd.data.dedup_split run --samples ... --graphs ... --sources ... --out data/splits",
        "python -m sbpvd.data.dedup_split check --manifest data/splits/manifest.json --graphs ... --sources ...",
        "```",
        "",
        "Cùng đầu vào (sha256 ở mục 1) và cùng `configs/split.yaml` thì `manifest.json` giống hệt từng byte.",
        "",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Dòng lệnh
# ---------------------------------------------------------------------------

def git_commit() -> str:
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True)
        dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT,
                               capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return head.stdout.strip() + ("+dirty" if dirty.stdout.strip() else "")


def _abs(p: str | Path) -> Path:
    return Path(p) if Path(p).is_absolute() else ROOT / p


def run(samples: list[str], graphs: list[str], sources: str, out: str, *, base: str | None = None,
        config: str | None = None, seed: int | None = None, report: str | None = None,
        write_graphs: bool = True, forced_from: str | None = None) -> tuple[dict[str, Any], CheckResult]:
    sample_paths, graph_paths, sources_path = expand(samples), expand(graphs), _abs(sources)
    cfg = load_config(_abs(config) if config else CONFIG_PATH)
    if seed is not None:
        cfg["seed"] = seed
    forced, forced_source = None, None
    if forced_from:
        path = _abs(forced_from)
        forced = forced_splits(path)
        try:
            name = path.relative_to(ROOT).as_posix()
        except ValueError:
            name = path.name
        forced_source = {"source": name, "source_sha256": file_info(path, 0)["sha256"]}
    result = build_split(sample_paths, graph_paths, sources_path, base=_abs(base) if base else ROOT, cfg=cfg,
                         forced=forced, forced_source=forced_source)
    check = check_split(result.manifest, graph_paths, result.fingerprints)
    out_dir = _abs(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    sha = write_manifest(result.manifest, out_dir / "manifest.json")
    graph_counts = write_split_graphs(result.manifest, graph_paths, out_dir) if write_graphs else {}
    run_info = {"manifest_sha256": sha, "commit": git_commit(), "python": platform.python_version(),
                "numpy": np.__version__, "graph_files": graph_counts, "check_ok": check.ok}
    (out_dir / "run.json").write_text(json.dumps(run_info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if report:
        path = _abs(report)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_report(result.manifest, check, sha), encoding="utf-8", newline="\n")
    return result.manifest, check


# ---------------------------------------------------------------------------
# Khóa phiên bản dữ liệu (tag data-v1): sha256 của manifest và ba tệp đồ thị theo tập
# ---------------------------------------------------------------------------

LOCK_FORMAT = "data-lock-v1"


def make_lock(splits_dir: Path, tag: str) -> dict[str, Any]:
    """Bản khóa của một lần chia: sha256 và số bản ghi của ``manifest.json``, ``train/val/test.jsonl``, kèm hash
    đầu vào và thống kê lấy từ manifest. Tệp khóa nằm trong Git; dữ liệu thì không (chỉ so được bằng hash)."""
    manifest_path = splits_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = {}
    for s in SPLITS:
        path = splits_dir / f"{s}.jsonl"
        with open(path, "rb") as f:
            records = sum(1 for line in f if line.strip())
        files[s] = {"name": path.name, **file_info(path, records)}
    return {"format": LOCK_FORMAT, "tag": tag,
            "manifest": file_info(manifest_path, len(manifest["samples"])),
            "files": files, "config_hash": manifest["config_hash"], "inputs": manifest["inputs"],
            "splits": manifest["splits"], "counts": manifest["counts"]}


def verify_lock(lock: dict[str, Any], splits_dir: Path) -> list[str]:
    """Danh sách chỗ khác bản khóa (rỗng nếu dữ liệu đúng là phiên bản đã khóa)."""
    if lock.get("format") != LOCK_FORMAT:
        return [f"tệp khóa không phải {LOCK_FORMAT}"]
    problems = []
    targets = [("manifest.json", lock["manifest"])] + [(f"{s}.jsonl", lock["files"][s]) for s in SPLITS]
    for name, want in targets:
        path = splits_dir / name
        if not path.exists():
            problems.append(f"thiếu {path}")
            continue
        got = file_info(path, 0)["sha256"]
        if got != want["sha256"]:
            problems.append(f"{path}: sha256 {got[:16]}… khác bản khóa {want['sha256'][:16]}…")
    return problems


def _print_check(check: CheckResult) -> None:
    for title, items in (("nhóm/hợp đồng ở hơn một tập", check.group_leaks),
                         ("hash hàm ở hơn một tập", check.function_leaks),
                         ("cặp gần trùng ở hai tập", check.near_dup_leaks)):
        status = "Đạt" if not items else f"KHÔNG ĐẠT ({len(items)})"
        print(f"  {title}: {status}")
        for item in items[:5]:
            print(f"    - {item}")
    print(f"  Jaccard ước lượng lớn nhất giữa hai tập: {check.max_cross_jaccard} "
          f"({check.cross_pairs_checked} cặp, {'mọi cặp' if check.exhaustive else 'ứng viên LSH'})")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Lọc trùng, gom nhóm, chia train/val/test (D-06).")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_run = sub.add_parser("run", help="lọc trùng, chia tập, ghi manifest và đồ thị theo tập")
    p_run.add_argument("--samples", nargs="+", required=True, help="tệp sample-v1 hoặc sample-v2 (nhận mẫu glob)")
    p_run.add_argument("--graphs", nargs="+", required=True, help="tệp graph-v1 hoặc graph-v2 (nhận mẫu glob)")
    p_run.add_argument("--sources", required=True, help="manifest nguồn của D-01 (data/manifest.csv)")
    p_run.add_argument("--base", help="thư mục gốc của local_path trong manifest nguồn (mặc định implement/)")
    p_run.add_argument("--config", help="mặc định configs/split.yaml")
    p_run.add_argument("--seed", type=int, help="ghi đè seed của cấu hình")
    p_run.add_argument("--out", default="data/splits")
    p_run.add_argument("--report", help="ghi báo cáo Markdown, ví dụ docs/reports/split-report.md")
    p_run.add_argument("--no-graphs-out", action="store_true", help="không ghi train/val/test.jsonl")
    p_run.add_argument("--forced-from", help="manifest của lần chia cũ (data/splits/manifest.json): hợp đồng đã có "
                                             "giữ tập cũ, ưu tiên test > val > train (X-04)")
    p_chk = sub.add_parser("check", help="kiểm tra rò rỉ của một manifest có sẵn")
    p_chk.add_argument("--manifest", required=True)
    p_chk.add_argument("--graphs", nargs="+", required=True)
    p_chk.add_argument("--sources", required=True)
    p_chk.add_argument("--base")
    p_lock = sub.add_parser("lock", help="ghi tệp khóa (sha256) của một lần chia, ví dụ configs/data-v1.lock.json")
    p_lock.add_argument("--splits", default="data/splits")
    p_lock.add_argument("--tag", default="data-v1")
    p_lock.add_argument("--out", default="configs/data-v1.lock.json")
    p_ver = sub.add_parser("verify-lock", help="kiểm tra data/splits có đúng là phiên bản trong tệp khóa")
    p_ver.add_argument("--splits", default="data/splits")
    p_ver.add_argument("--lock", default="configs/data-v1.lock.json")
    args = parser.parse_args(argv)
    if args.cmd == "lock":
        lock = make_lock(_abs(args.splits), args.tag)
        _abs(args.out).write_text(json.dumps(lock, ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                                  newline="\n")
        print(f"Đã ghi {_abs(args.out)}: manifest {lock['manifest']['sha256'][:16]}…, "
              + ", ".join(f"{s} {lock['files'][s]['records']}" for s in SPLITS))
        return 0
    if args.cmd == "verify-lock":
        problems = verify_lock(json.loads(_abs(args.lock).read_text(encoding="utf-8")), _abs(args.splits))
        for p in problems:
            print(f"  KHÁC: {p}")
        print("Khớp bản khóa." if not problems else f"KHÔNG khớp bản khóa ({len(problems)} chỗ).")
        return 0 if not problems else 1
    try:
        if args.cmd == "run":
            manifest, check = run(args.samples, args.graphs, args.sources, args.out, base=args.base,
                                  config=args.config, seed=args.seed, report=args.report,
                                  write_graphs=not args.no_graphs_out, forced_from=args.forced_from)
            c = manifest["counts"]
            print(f"Giữ {c['samples_kept']}/{c['samples_in']} mẫu, {c['groups']} nhóm; "
                  + ", ".join(f"{s} {manifest['splits'][s]['samples']}" for s in SPLITS)
                  + f". Đã ghi {_abs(args.out) / 'manifest.json'}")
        else:
            manifest = json.loads(_abs(args.manifest).read_text(encoding="utf-8"))
            if manifest.get("format") != FORMAT:
                raise SplitError(f"cần manifest {FORMAT}, gặp {manifest.get('format')!r}")
            cfg = check_config(manifest["config"])
            uids = set(manifest["contracts"])
            fps = contract_fingerprints(uids, read_sources(_abs(args.sources)),
                                        _abs(args.base) if args.base else ROOT, cfg)
            check = check_split(manifest, expand(args.graphs), fps)
    except (ValueError, OSError, KeyError) as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1
    print("Kiểm tra rò rỉ:")
    _print_check(check)
    return 0 if check.ok else 1


if __name__ == "__main__":
    sys.exit(main())
