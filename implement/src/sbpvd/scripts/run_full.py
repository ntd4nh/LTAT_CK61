"""Một lệnh chạy hết thí nghiệm, từ ``data-v1`` đến bảng kết quả (việc I-04; các bước theo P-04 mục 6).

Dùng (trong ``implement/``; từ gốc repo thì dùng ``run-full.ps1`` hoặc ``run-full.sh``)::

    python -m sbpvd.scripts.run_full --grid full                 # lưới đầy đủ của P-04 mục 6.1
    python -m sbpvd.scripts.run_full --grid reduced              # lưới thu gọn (ghi rõ trong registry và báo cáo)
    python -m sbpvd.scripts.run_full --mock --grid smoke         # chạy thử trọn chuỗi trên dữ liệu giả
    python -m sbpvd.scripts.run_full --check                     # kiểm tra kỹ thuật trên dữ liệu thật + ước tính giờ
    python -m sbpvd.scripts.run_full --x01 --grid reduced        # X-01 (RQ3 của bài báo), chạy sau khi E-04 xong
    python -m sbpvd.scripts.run_full --x08                       # X-08 (SmartCheck), sau khi chạy smartcheck_baseline
    python -m sbpvd.scripts.run_full --x09                       # X-09 (gộp 3 mô hình SS-GNN), không huấn luyện

**Kiểm tra kỹ thuật (``--check``), chạy trước trên máy sẽ train:** SS-GNN một epoch trên train và val đầy đủ của
``data-v1`` (split manifest thật, run ID riêng ``check-…`` trong ``runs/check/``, không ghi registry); nạp lại
checkpoint, dự đoán val, chạy validator ``prediction-v1`` và E-01; đo thời gian một lô của từng cấu hình trong lưới;
ước tính tổng thời gian của ``full`` và ``reduced``. Kết quả ở ``results/check/technical-check.json``. Không đọc test.

**Chạy tiếp sau khi bị ngắt:** chạy lại đúng lệnh đó. Run đã có ``checkpoint.pt`` và dòng registry thì bỏ qua; run
đang dở chạy tiếp từ ``state.pt`` của epoch cuối (M-03); bước đã xong có tệp đánh dấu ở ``results/steps/``.

Các bước:

0. **Kiểm tra trước khi chạy:** phiên bản Python, torch, PyG; GPU (``--device auto`` chọn ``cuda`` nếu có, thử một
   lượt forward và backward); hash ``data/splits`` khớp ``configs/data-v1.lock.json`` (D-06); dung lượng đĩa; giữ máy
   không ngủ (Windows).
1. **Từ vựng và đóng gói:** từ vựng xây một lần từ train của ``data-v1`` (P-04 mục 5.1); train và val đóng gói theo
   luồng, có kiểm tra split ngay khi đọc (M-03). Tập test không được đọc ở bước này.
2. **E4-tune:** SS-GNN, B2, B3 trên lưới đã chọn, seed 0; mỗi run ghi một dòng registry trên val.
3. **Chọn cấu hình final** chỉ bằng F1 mức câu lệnh trên validation; hòa thì chọn mô hình ít tham số hơn (P-04 mục
   6). Ghi ``configs/experiments/<phương pháp>.yaml`` với ``final: true``.
4. **E4-main:** SS-GNN, B2, B3 ở cấu hình final, seed 0, 1, 2 (seed 0 dùng lại run E4-tune cùng cấu hình và seed); B0a,
   B0b chạy một lần; B1 lấy dự đoán Slither của E-03. Mỗi lần đánh giá trên test đi qua **khóa test**: cấu hình phải
   ``final`` và cặp (phương pháp, seed) chưa có dòng test trong registry (``sbpvd.eval.registry``).
   Trên GPU: chạy lặp cấu hình final của SS-GNN seed 0 một lần, đo dung sai trên **validation** (P-04 mục 4.4).
5. **E4-break** (theo ``call_kind`` và ``neutral_source``), rồi **E5-audit** (tập con đã chấm tay của D-07/D-09).
6. **Bootstrap** hiệu F1 mức câu lệnh theo hợp đồng (P-04 mục 7.4).
7. **Bảng và hình** cho ``docs/reports/experiments.md`` (giữa các dấu ``<!-- AUTO:... -->``), sinh từ registry.
8. **Demo** chạy lại với checkpoint final (I-03).
9. **Mẫu lỗi cho E-05:** 30 FP và 30 FN của SS-GNN (seed 0) và B0b trên test, seed 0, kèm span, đoạn mã, nhãn.
10. **``results/DONE.json``** và in bước tiếp theo (``prompt/prompt-sau-train.md``). ``--post-train-agent`` (mặc định
    tắt) mở một phiên Claude Code không tương tác chạy prompt đó, với đúng các quyền nó cần.

``--verify`` (sau lần chạy chính thức): đối chiếu từng dòng registry với checkpoint, dự đoán (sha256), tệp metrics và
khóa test; ghi ``results/verify.json``.

``--reproduce RUN_ID`` (I-04, sau lần chạy chính thức, thường trên một bản clone mới): huấn luyện lại một run học của
registry trong ``runs/reproduce/``, dự đoán validation trên CPU và so P/R/F1 với registry; không đọc test, không ghi
registry. Kết quả: ``results/reproduce/<RUN_ID>.json``. Run gốc huấn luyện trên GPU thì so với dung sai đo được ở
``results/tolerance-gpu.json``.

``--reproduce RUN_ID --repeats K`` (I-04, đo dung sai GPU): chạy lặp K lần đúng cấu hình của run đó trong
``runs/reproduce-lap/``, dự đoán validation trên CPU; với mỗi chỉ số P, R, F1 mức câu lệnh, dung sai = 3·√2·s (s là độ
lệch chuẩn mẫu của K lần), làm tròn lên tới 0,001. Không đọc test, không ghi registry. Kết quả:
``results/tolerance-gpu.json``.

``--x01`` (việc mở rộng X-01, sau E-04): so lớp GNN như RQ3 của bài báo. Bốn phương pháp ``rq3-gcn``, ``rq3-ggnn``,
``rq3-gat``, ``rq3-gatv2`` là B2 (biểu diễn nút bằng túi token, đúng "token sequence" của RQ3 [TL tr. 12]) với lớp GNN
thay cho attention theo loại câu lệnh; cùng đồ thị, đầu phân loại, lưới (của B2), cách chọn final trên validation và
3 seed như E-04. Mỗi (phương pháp, seed) chạy test đúng một lần, ``experiment`` = ``X1-tune``/``X1-main`` trong
registry. So sánh: B2 − rq3-* chỉ đổi lớp GNN; SS-GNN − rq3-* đổi cả biểu diễn lẫn lớp GNN (như Table 7 của bài báo).
Kết quả ở ``results/x01/``; cần ``results/DONE.json`` của E-04.

``--x08`` (việc mở rộng X-08, sau E-04): baseline SmartCheck như RQ2 của bài báo (``smartcheck-protocol.md``). Đọc dự
đoán đã chạy sẵn bằng ``sbpvd.eval.smartcheck_baseline`` (``--x08-dir``: bản chính ``7b02010``; ``--x08-sens-dir``: bản
phụ npm 2.0.1, có thì dùng), tính chỉ số trên các đồ thị SmartCheck chạy được, mỗi phương pháp một lần qua khóa test
(``b4``, ``b4e`` là ``X8-main``; ``b4-npm``, ``b4e-npm`` là ``X8-sens``), bootstrap ``SS-GNN − B4`` trên cùng tập con,
rồi ghi bảng vào ``results/x08/``. Không huấn luyện gì.

``--x05`` (việc mở rộng X-05, sau E-04): cạnh def-use (``def-use-spec.md`` mục 8). Phương pháp ``ssgnn-du`` là SS-GNN
thêm cạnh def-use D' vào tập láng giềng (``configs/model/ssgnn-du.yaml``), học trên ``data/splits-v2`` (``graph-v2``,
khóa ``configs/data-v1-du.lock.json``; cùng đồ thị, cùng cách chia và cùng từ vựng với ``data-v1``, đã kiểm lại trước
khi huấn luyện). Lưới ``full`` như SS-GNN của E-04, chọn final trên validation, 3 seed, mỗi seed chạy test một lần
(``X5-tune``/``X5-main``). So với SS-GNN của E4-main bằng bootstrap ghép cặp theo seed và luật kết luận chốt trước
(mục 8.3). Kết quả ở ``results/x05/``. ``--x05 --check``: ước tính thời gian (đo thời gian một lô của ``ssgnn-du`` so với
SS-GNN trên mọi điểm của lưới, nhân với thời gian huấn luyện thật của SS-GNN ở E-04), không huấn luyện, không đọc test.

``--x04`` (việc mở rộng X-04, sau E-04): tràn số (``overflow-label-spec.md`` mục 11). Ba phương pháp ``io-ssgnn``,
``io-b2``, ``io-b3`` là SS-GNN, B2, B3 nhị phân (cùng thân cấu hình với ``configs/model/ssgnn|b2|b3.yaml``) học trên
``data/splits-io`` (``graph-v2`` với ``vulnerability = integer-overflow``, khóa ``configs/data-io-v1.lock.json``), từ vựng
riêng dựng chỉ từ train của ``data-io-v1`` (``results/x04/vocab.json``). Lưới ``reduced``, chọn final trên validation,
3 seed, mỗi (phương pháp, seed) chạy test một lần (``X4-tune``/``X4-main``); ``b0io`` (B0-io) chạy một lần. Trước khi
huấn luyện đo dấu vết của phép gỡ trên train và validation (mục 10). So ``io-ssgnn`` với B0-io, io-b2, io-b3 bằng
bootstrap; bảng theo phép và theo ``neutral_source``. Kết quả ở ``results/x04/``, không gộp bảng với reentrancy.
``--x04 --check``: ước tính thời gian, không huấn luyện, không đọc test.

``--x09`` (việc mở rộng X-09, sau E-04): gộp ba mô hình SS-GNN của E4-main (``ensemble-protocol.md``). Không huấn luyện:
đọc dự đoán đã có trong ``runs/``, báo câu lệnh khi ít nhất 2 trong 3 mô hình báo, mỗi mô hình giữ τ của nó. Định nghĩa
bộ gộp ghi vào ``results/x09/ensemble.json`` trước khi đọc test; ``ssgnn-ens`` có một dòng val và một dòng test
(``X9-main``). So với SS-GNN đơn bằng bootstrap và luật kết luận chốt trước (mục 6). Kết quả ở ``results/x09/``.

Nhật ký ghi vào ``results/logs/run_full.log``; màn hình in run đang chạy, epoch và thời gian còn lại ước tính.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import itertools
import json
import math
import os
import platform
import shutil
import statistics
import subprocess
import sys
import time
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Callable

import yaml

ROOT = Path(__file__).resolve().parents[3]
REPO = ROOT.parent
REL_BASE = ROOT  # gốc của mọi đường dẫn ghi ra JSON, CSV, log (_rel); test đổi được
LEARNED = ("ssgnn", "b2", "b3")
RQ3_METHODS = ("rq3-gcn", "rq3-ggnn", "rq3-gat", "rq3-gatv2")  # X-01: B2 với lớp GNN khác (configs/model/rq3-*.yaml)
X08_EXPERIMENT = {"b4": "X8-main", "b4e": "X8-main", "b4-npm": "X8-sens", "b4e-npm": "X8-sens"}  # X-08: SmartCheck
X05_METHOD = "ssgnn-du"  # X-05: SS-GNN thêm cạnh def-use D' (configs/model/ssgnn-du.yaml)
X04_METHODS = ("io-ssgnn", "io-b2", "io-b3")  # X-04: SS-GNN, B2, B3 nhị phân cho tràn số (configs/model/io-*.yaml)
X09_METHOD = "ssgnn-ens"  # X-09: gộp đa số 2/3 ba mô hình SS-GNN của E4-main (ensemble-protocol.md)
X04_BASELINE = "b0io"  # X-04: luật B0-io, báo mọi câu lệnh có phép số học thô (overflow-label-spec.md mục 10)
SEEDS = (0, 1, 2)
GRIDS = ("full", "reduced", "smoke")
DISK_MIN_GB = 5.0  # dự đoán val, test của 63 run khoảng 3,3 GB (đo bằng --check: 44 MB mỗi tập)
POST_TRAIN_PROMPT = REPO / "prompt" / "prompt-sau-train.md"
I04_CLONE = REPO.parent / f"{REPO.name}-i04-clone"  # bản clone sạch cho I-04 (cạnh repo, ngoài Git của repo)
POST_TRAIN_TOOLS = ("Read", "Edit", "Write", "Glob", "Grep", "Agent", "Bash(git:*)", "Bash(python:*)",
                    "Bash(implement/.venv/Scripts/python:*)", "Bash(.venv/Scripts/python:*)",
                    "Bash(implement/.venv/bin/python:*)", "Bash(.venv/bin/python:*)", "Bash(ls:*)", "Bash(cat:*)",
                    "Bash(sha256sum:*)")


class RunFullError(RuntimeError):
    """Một bước không chạy tiếp được (kiểm tra trước khi chạy thất bại, thiếu dữ liệu, cấu hình sai)."""


# ---------------------------------------------------------------------------
# Lưới siêu tham số (P-04 mục 6.1)
# ---------------------------------------------------------------------------

def grid_points(method: str, grid: str) -> list[dict[str, Any]]:
    """Các điểm của lưới: mỗi điểm ghi đè ``{"model": {...}, "train": {...}}`` lên ``configs/model/<method>.yaml``.

    Gốc là cấu hình của bài báo (d_h 64, dropout 0,1, Adamax, warmup, lô 1024 [TL tr. 9]); lưới quanh nó [ĐX]:

    - ``full``: SS-GNN, B2, rq3-*: d_h {64, 128} × L {1, 2, 3} × dropout {0,1; 0,3} × lr {2e-3; 5e-4} = 24;
      B3 (L = 0): 8;
    - ``reduced``: d_h = 64, dropout = 0,1 (đúng bài báo); L {1, 2, 3} × lr {2e-3; 5e-4} = 6; B3: 2;
    - ``smoke``: chỉ để chạy thử trên dữ liệu giả (mô hình nhỏ, lô 32, vài epoch); không dùng cho dữ liệu thật.

    L = 1 là đúng một lớp như Eq. 1; L ≥ 2 cho nút ảo v_fun, v_loop trả ngữ cảnh về nút câu lệnh."""
    if grid not in GRIDS:
        raise RunFullError(f"lưới {grid!r} không thuộc {GRIDS}")
    no_graph = method in ("b3", "io-b3")  # B3 (và B3 của X-04): không học trên đồ thị, L = 0
    if grid == "smoke":
        ks = [0] if no_graph else [1, 2]
        return [{"model": {"d_x": 16, "d_h": 16, "num_layers": k, "dropout": 0.1},
                 "train": {"lr": 0.01, "max_epochs": 3, "patience": 2, "batch_size": 32}} for k in ks]
    d_hs, drops = ([64, 128], [0.1, 0.3]) if grid == "full" else ([64], [0.1])
    ks = [0] if no_graph else [1, 2, 3]
    lrs = [0.002, 0.0005]
    return [{"model": {"d_h": d_h, "num_layers": k, "dropout": p}, "train": {"lr": lr}}
            for d_h, k, p, lr in itertools.product(d_hs, ks, drops, lrs)]


def make_config(method: str, point: dict[str, Any], *, seed: int = 0, max_epochs: int | None = None) -> dict[str, Any]:
    from sbpvd.models import ssgnn as S
    from sbpvd.train import train as TR

    cfg = S.load_config(ROOT / "configs" / "model" / f"{method}.yaml")
    cfg["model"].update(point.get("model", {}))
    cfg.setdefault("train", {}).update(point.get("train", {}))
    cfg["train"]["seed"] = seed
    if max_epochs is not None:
        cfg["train"]["max_epochs"] = max_epochs
    return TR.resolve_config(cfg)


# ---------------------------------------------------------------------------
# Nhật ký, ETA, giữ máy thức
# ---------------------------------------------------------------------------

def _strip_base(msg: str) -> str:
    """Bỏ phần đường dẫn của máy (thư mục implement/) khỏi một dòng log, kể cả trong thông báo lỗi của Python
    (dạng ``'D:\\...'``). results/logs/ được commit sau lần chạy chính thức."""
    for b in {REL_BASE, REL_BASE.resolve()}:
        for s in (str(b).replace("\\", "\\\\"), str(b), b.as_posix()):
            for sep in ("\\\\", "\\", "/"):
                msg = msg.replace(s + sep, "")
    return msg


class Log:
    def __init__(self, path: Path, echo: Callable[[str], None] | None = print):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.f = open(path, "a", encoding="utf-8", newline="\n")
        self.echo = echo

    def __call__(self, msg: str) -> None:
        line = f"{time.strftime('%H:%M:%S')} {_strip_base(msg)}"
        self.f.write(line + "\n")
        self.f.flush()
        if self.echo is not None:
            self.echo(line)

    def close(self) -> None:
        self.f.close()


@dataclass
class Eta:
    """Thời gian còn lại ước tính: giây mỗi epoch (trung bình 50 epoch gần nhất) × số epoch còn lại dự kiến."""

    runs_total: int = 0
    runs_done: int = 0
    epoch_seconds: list[float] = field(default_factory=list)
    epochs_per_run: list[int] = field(default_factory=list)
    max_epochs: int = 100

    def remaining(self, epoch_in_run: int) -> float | None:
        if not self.epoch_seconds:
            return None
        recent = self.epoch_seconds[-50:]
        per_epoch = sum(recent) / len(recent)
        per_run = (sum(self.epochs_per_run) / len(self.epochs_per_run)) if self.epochs_per_run else self.max_epochs
        left_runs = max(self.runs_total - self.runs_done - 1, 0)
        return per_epoch * (max(per_run - epoch_in_run, 0) + left_runs * per_run)


def fmt_seconds(s: float | None) -> str:
    if s is None:
        return "chưa ước lượng được"
    s = int(s)
    h, m = divmod(s // 60, 60)
    return f"{h} giờ {m:02d} phút" if h else f"{m} phút {s % 60:02d} giây"


class KeepAwake:
    """Giữ máy không ngủ trong lúc chạy (Windows: SetThreadExecutionState). Hệ khác: chỉ ghi nhắc nhở."""

    ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001

    def __init__(self, log: Callable[[str], None]):
        self.active = False
        if sys.platform == "win32":
            try:
                self.active = bool(ctypes.windll.kernel32.SetThreadExecutionState(
                    self.ES_CONTINUOUS | self.ES_SYSTEM_REQUIRED))
            except (AttributeError, OSError):
                self.active = False
        log("giữ máy không ngủ: " + ("bật (SetThreadExecutionState)" if self.active else
                                     "không tự bật được trên hệ này, hãy tắt chế độ ngủ thủ công"))

    def release(self) -> None:
        if self.active:
            ctypes.windll.kernel32.SetThreadExecutionState(self.ES_CONTINUOUS)
            self.active = False


# ---------------------------------------------------------------------------
# Dữ liệu giả cho --mock
# ---------------------------------------------------------------------------

def build_mock_data(out: Path, *, count: int = 160, seed: int = 0) -> dict[str, Path]:
    """Dữ liệu giả cho chạy thử trọn chuỗi: ``splits/`` (ba tập, manifest), tệp khóa, dự đoán B1 giả, bảng chấm tay
    giả. Chia theo tệp nguồn (mỗi tệp giả là một nhóm), 80/10/10 theo thứ tự. Mọi thứ ở đây là giả."""
    from sbpvd.data.dedup_split import make_lock
    from sbpvd.graph import mock

    index = out / "mock-data.json"
    if index.exists():
        return {k: Path(v) for k, v in json.loads(index.read_text(encoding="utf-8")).items()}
    splits = out / "splits"
    graphs = mock.generate(count, seed=seed)
    files = sorted({g["file_path"] for g in graphs})
    n = len(files)
    part = {f: ("train" if i < 0.8 * n else "val" if i < 0.9 * n else "test") for i, f in enumerate(files)}
    splits.mkdir(parents=True, exist_ok=True)
    for s in ("train", "val", "test"):
        mock.write_jsonl([g for g in graphs if part[g["file_path"]] == s], splits / f"{s}.jsonl")
    samples = {g["sample_id"]: part[g["file_path"]] for g in graphs}
    counts = {s: sum(1 for v in samples.values() if v == s) for s in ("train", "val", "test")}
    manifest = {"format": "split-v1", "note": "split manifest giả của run_full --mock", "config_hash": "mock",
                "inputs": {"mock_seed": seed, "count": count}, "splits": {"train": 0.8, "val": 0.1, "test": 0.1},
                "counts": counts, "samples": samples}
    (splits / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                                          encoding="utf-8", newline="\n")
    lock_path = out / "data-mock.lock.json"
    lock_path.write_text(json.dumps(make_lock(splits, "mock"), ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                         newline="\n")
    # B1 giả: mọi tệp thứ 5 "làm Slither lỗi"; nút có lời gọi ra ngoài được báo với xác suất 1/2 (tất định).
    test = [g for g in graphs if part[g["file_path"]] == "test"]
    test_files = sorted({g["file_path"] for g in test})
    failed = set(test_files[::5])
    b1 = out / "slither-test"
    b1.mkdir(parents=True, exist_ok=True)
    with open(b1 / "predictions.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for g in test:
            if g["file_path"] in failed:
                continue
            for node in g["nodes"]:
                if node["virtual"]:
                    continue
                h = int(hashlib.sha256(f"{g['graph_id']}:{node['id']}".encode()).hexdigest(), 16)
                hit = int(node["call_kind"] is not None and h % 2 == 0)
                f.write(json.dumps({"run_id": "b1-mock", "method": "b1", "seed": None, "graph_id": g["graph_id"],
                                    "node_id": node["id"], "file_path": g["file_path"], "contract": g["contract"],
                                    "span": node["span"], "score": float(hit), "pred": hit, "threshold": 0.5}) + "\n")
    with open(b1 / "failures.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for fp in sorted(failed):
            f.write(json.dumps({"file_path": fp, "solc_version": "0.8.34", "error": "giả"}) + "\n")
    (b1 / "meta.json").write_text(json.dumps({"run_id": "b1-mock", "method": "b1", "slither_version": "giả",
                                              "files": len(test_files), "failed_files": len(failed)}) + "\n",
                                  encoding="utf-8")
    # Bảng chấm tay giả: 40 nút test có lời gọi ra ngoài; nhãn tay = nhãn tự động, đảo 1/10.
    audit = out / "label-audit.csv"
    rows = [(g["graph_id"], node["id"], node["label"]) for g in test for node in g["nodes"]
            if not node["virtual"] and node["call_kind"] is not None][:40]
    with open(audit, "w", encoding="utf-8", newline="") as f:
        f.write("graph_id,node_id,auto_label,manual_label,category\n")
        for i, (gid, nid, y) in enumerate(rows):
            f.write(f"{gid},{nid},{y},{1 - y if i % 10 == 0 else y},gia\n")
    # SmartCheck giả (X-08): mọi tệp thứ 4 "lỗi"; nút low-level-call-value được báo (B4), thêm transfer (B4e).
    sc_dirs = {}
    for name, version in (("smartcheck-test", "7b02010"), ("smartcheck-npm-test", "npm-2.0.1")):
        d = out / name
        d.mkdir(parents=True, exist_ok=True)
        sc_failed = set(test_files[1::4])
        for method, kinds in (("b4", {"low-level-call-value"}), ("b4e", {"low-level-call-value", "transfer"})):
            with open(d / f"predictions-{method}.jsonl", "w", encoding="utf-8", newline="\n") as f:
                for g in test:
                    if g["file_path"] in sc_failed:
                        continue
                    for node in g["nodes"]:
                        if node["virtual"]:
                            continue
                        hit = int(node["call_kind"] in kinds)
                        f.write(json.dumps({"schema_version": "prediction-v2", "run_id": f"{name}-mock-{method}",
                                            "method": method, "seed": None, "graph_id": g["graph_id"],
                                            "node_id": node["id"], "file_path": g["file_path"],
                                            "contract": g["contract"], "span": node["span"], "score": float(hit),
                                            "pred": hit, "threshold": 0.5}) + "\n")
        (d / "failures.jsonl").write_text("".join(json.dumps({"source": fp, "kind": "syntax", "error": "giả"}) + "\n"
                                                  for fp in sorted(sc_failed)), encoding="utf-8")
        cov = {"0.8": {"graphs": len(test), "graphs_ok": sum(g["file_path"] not in sc_failed for g in test),
                       "files": len(test_files), "files_ok": len(test_files) - len(sc_failed)}}
        (d / "meta.json").write_text(json.dumps({"run_id": f"{name}-mock", "version": version, "java": "giả",
                                                 "rules_sha256": "giả", "files": len(test_files),
                                                 "files_ok": len(test_files) - len(sc_failed),
                                                 "coverage_by_solc_minor": cov}) + "\n", encoding="utf-8")
        sc_dirs[name] = d
    # splits-v2 giả (X-05): cùng đồ thị, cùng tập, thêm phần của graph-v2; cạnh def-use giả là cặp (d, u) có đường CFG
    splits2 = out / "splits-v2"
    splits2.mkdir(parents=True, exist_ok=True)
    for s in ("train", "val", "test"):
        mock.write_jsonl([_mock_graph_v2(g) for g in graphs if part[g["file_path"]] == s], splits2 / f"{s}.jsonl")
    shutil.copyfile(splits / "manifest.json", splits2 / "manifest.json")
    lock2 = out / "data-mock-du.lock.json"
    lock2.write_text(json.dumps(make_lock(splits2, "mock-du"), ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                     newline="\n")
    # data-io-v1 giả (X-04): cùng đồ thị, cùng tập; nhãn tràn số giả (nút nhãn 1 cũ cộng một phép "+"; nút khác có phép
    # thô với xác suất 1/3, nhãn 0)
    splits_io = out / "splits-io"
    splits_io.mkdir(parents=True, exist_ok=True)
    for s in ("train", "val", "test"):
        mock.write_jsonl([_mock_graph_io(g) for g in graphs if part[g["file_path"]] == s], splits_io / f"{s}.jsonl")
    shutil.copyfile(splits / "manifest.json", splits_io / "manifest.json")
    lock_io = out / "data-mock-io.lock.json"
    lock_io.write_text(json.dumps(make_lock(splits_io, "mock-io"), ensure_ascii=False, indent=1) + "\n",
                       encoding="utf-8", newline="\n")
    paths = {"splits": splits, "lock": lock_path, "b1": b1, "audit": audit, "x08": sc_dirs["smartcheck-test"],
             "x08_sens": sc_dirs["smartcheck-npm-test"], "x05_splits": splits2, "x05_lock": lock2,
             "x04_splits": splits_io, "x04_lock": lock_io}
    index.write_text(json.dumps({k: str(v) for k, v in paths.items()}) + "\n", encoding="utf-8")
    return paths


def _mock_graph_v2(g: dict[str, Any]) -> dict[str, Any]:
    """Đồ thị giả ``graph-v2`` từ đồ thị giả ``graph-v1``: mỗi nút sống nhận tối đa hai cạnh def-use tới nút sống đi
    tới được trên CFG (chọn tất định theo hash), để thỏa bất biến của ``graph-v2``. Không phải def-use thật."""
    live = {n["id"] for n in g["nodes"] if not n["virtual"] and not n["unreachable"]}
    succ: dict[int, list[int]] = {}
    for a, b, _ in g["edges"]:
        succ.setdefault(a, []).append(b)
    pairs: set[tuple[int, int]] = set()
    for d in sorted(live):
        seen, stack = set(), list(succ.get(d, []))
        while stack:
            x = stack.pop()
            if x not in seen:
                seen.add(x)
                stack.extend(succ.get(x, []))
        targets = sorted(seen & live - {d}, key=lambda u: hashlib.sha256(f"{g['graph_id']}:{d}:{u}".encode()).hexdigest())
        pairs |= {(d, u) for u in targets[:2]}
    out = {"schema_version": "graph-v2", "vulnerability": "reentrancy"}
    out.update({k: v for k, v in g.items() if k != "schema_version"})
    out["nodes"] = [{**n, "arith_ops": []} for n in g["nodes"]]
    out["data_edges"] = [list(e) for e in sorted(pairs)]
    return out


def _mock_graph_io(g: dict[str, Any]) -> dict[str, Any]:
    """Đồ thị giả ``graph-v2`` của tràn số từ đồ thị giả ``graph-v1``: nút nhãn 1 cũ mang phép ``+`` (giữ nhãn 1, đúng
    luật L2: nhãn 1 chỉ ở nút có ``arith_ops``); nút sống khác mang một phép thô với xác suất 1/3 (tất định theo hash),
    nhãn 0. Cạnh def-use giả như ``_mock_graph_v2``. Không phải tràn số thật."""
    out = _mock_graph_v2(g)
    out["vulnerability"] = "integer-overflow"
    nodes = []
    for n in out["nodes"]:
        ops: list[str] = []
        if not n["virtual"]:
            h = int(hashlib.sha256(f"io:{g['graph_id']}:{n['id']}".encode()).hexdigest(), 16)
            if n["label"] == 1:
                ops = ["+"]
            elif h % 3 == 0:
                ops = [("*", "+", "-")[(h // 3) % 3]]
        nodes.append({**n, "arith_ops": ops})
    out["nodes"] = nodes
    return out


# ---------------------------------------------------------------------------
# Ngữ cảnh một lần chạy
# ---------------------------------------------------------------------------

@dataclass
class Ctx:
    grid: str
    device: str
    mock: bool
    splits: Path
    lock: Path
    runs: Path
    results: Path
    exp_dir: Path
    cache: Path
    b1_dir: Path
    audit: Path | None
    samples: list[Path]
    report: Path | None
    log: Log
    max_epochs: int | None = None
    split_of: dict[str, str] = field(default_factory=dict)
    manifest_hash: str = ""
    vocabs: Any = None
    packed: dict[str, Any] = field(default_factory=dict)
    eta: Eta = field(default_factory=Eta)
    stop_after: str | None = None  # chỉ dùng trong test: giả lập bị ngắt ngay sau một bước
    stop_after_epochs: int | None = None  # chỉ dùng trong test: giả lập bị ngắt sau ngần ấy epoch (state.pt đã ghi)
    epochs_this_session: int = 0
    x08_dir: Path | None = None       # X-08: dự đoán SmartCheck bản chính (smartcheck_baseline)
    x08_sens_dir: Path | None = None  # X-08: bản phụ npm 2.0.1
    x05_splits: Path | None = None    # X-05: data/splits-v2 (graph-v2)
    x05_lock: Path | None = None      # X-05: configs/data-v1-du.lock.json
    x04_splits: Path | None = None    # X-04: data/splits-io (graph-v2, integer-overflow)
    x04_lock: Path | None = None      # X-04: configs/data-io-v1.lock.json
    x04_samples: list[Path] = field(default_factory=list)  # X-04: sample-v2 (neutral_source cho bảng FPR)

    @property
    def registry(self) -> Path:
        return self.results / "registry.csv"

    def step_done(self, name: str) -> bool:
        return (self.results / "steps" / f"{name}.json").exists()

    def mark(self, name: str, info: Any) -> None:
        path = self.results / "steps" / f"{name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(info, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8")
        if self.stop_after == name:
            raise KeyboardInterrupt(f"dừng giả lập sau bước {name}")

    def info(self, name: str) -> Any:
        return json.loads((self.results / "steps" / f"{name}.json").read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _rel(p: Path) -> str:
    """Đường dẫn tính từ implement/ để ghi vào JSON. Thử bản chưa resolve trước: data/, runs/ có thể là
    liên kết (junction) tới ổ khác, khi đó bản đã resolve nằm ngoài ROOT và lộ đường dẫn của máy."""
    for q in (Path(os.path.abspath(p)), p.resolve()):
        try:
            return q.relative_to(REL_BASE).as_posix()
        except ValueError:
            pass
    return p.as_posix()


def _abs(p: str) -> Path:
    return Path(p) if Path(p).is_absolute() else REL_BASE / p


def _pct(x: float | None) -> str:
    """Tỷ lệ dạng phần trăm, dấu phẩy thập phân như các bảng khác (``12,5%``)."""
    return "—" if x is None else f"{100 * x:.1f}%".replace(".", ",")


# ---------------------------------------------------------------------------
# Bước 0: kiểm tra trước khi chạy
# ---------------------------------------------------------------------------

def preflight(ctx: Ctx, *, step: str = "preflight") -> dict[str, Any]:
    import torch
    import torch_geometric

    from sbpvd.data.dedup_split import verify_lock

    info: dict[str, Any] = {"python": platform.python_version(), "platform": platform.platform(),
                            "torch": str(torch.__version__), "torch_geometric": str(torch_geometric.__version__),
                            "cuda_available": torch.cuda.is_available(), "grid": ctx.grid, "mock": ctx.mock,
                            # Trên CPU, kết quả chỉ giống hệt khi cùng loại CPU và cùng số luồng (thứ tự cộng dồn):
                            # tái lập I-04 phải dùng lại đúng số luồng này (OMP_NUM_THREADS), xem docs/reproduce.md
                            "torch_threads": torch.get_num_threads(), "cpu": platform.processor() or platform.machine()}
    if ctx.device == "auto":
        ctx.device = "cuda" if torch.cuda.is_available() else "cpu"
    if ctx.device.startswith("cuda"):
        if not torch.cuda.is_available():
            raise RunFullError("--device cuda nhưng torch không thấy GPU (torch.cuda.is_available() = False)")
        p = torch.cuda.get_device_properties(0)
        info["gpu"] = {"name": p.name, "vram_gb": round(p.total_memory / 2**30, 1)}
        x = torch.randn(64, 64, device=ctx.device, requires_grad=True)
        (x @ x).sum().backward()  # thử một lượt forward + backward trên GPU
    info["device"] = ctx.device
    if not ctx.lock.exists():
        raise RunFullError(f"thiếu tệp khóa dữ liệu {_rel(ctx.lock)}: dựng data/splits theo docs/reproduce.md rồi chạy lại")
    lock = json.loads(ctx.lock.read_text(encoding="utf-8"))
    problems = verify_lock(lock, ctx.splits)
    if problems:
        raise RunFullError(f"{_rel(ctx.splits)} không khớp {ctx.lock.name}: " + "; ".join(problems[:5]))
    info["data"] = {"tag": lock.get("tag"), "lock": _rel(ctx.lock),
                    "manifest_sha256": lock["manifest"]["sha256"]}
    marker = ctx.results / "steps" / f"{step}.json"
    if marker.exists():  # chạy tiếp: không được đổi lưới giữa chừng
        old = json.loads(marker.read_text(encoding="utf-8"))
        if old.get("grid") != ctx.grid:
            raise RunFullError(f"{_rel(ctx.results)} đã chạy với --grid {old.get('grid')}, lệnh này là --grid {ctx.grid}. "
                               f"Chạy tiếp thì dùng lại --grid {old.get('grid')}; muốn đổi lưới thì chuyển results/ và "
                               f"configs/experiments/ sang chỗ khác trước (docs/reproduce.md)")
    ctx.runs.mkdir(parents=True, exist_ok=True)
    free_gb = shutil.disk_usage(ctx.runs).free / 2**30
    info["disk_free_gb"] = round(free_gb, 1)
    need = 0.5 if ctx.mock else DISK_MIN_GB
    if free_gb < need:
        raise RunFullError(f"đĩa chỉ còn {free_gb:.1f} GB trống, cần ít nhất {need} GB")
    ctx.log(f"[0] môi trường: Python {info['python']}, torch {info['torch']}, PyG {info['torch_geometric']}, "
            f"thiết bị {ctx.device}" + (f" ({info['gpu']['name']}, {info['gpu']['vram_gb']} GB)" if "gpu" in info else "")
            + f", {info['torch_threads']} luồng CPU")
    ctx.log(f"[0] dữ liệu khớp tag {info['data']['tag']} (manifest {info['data']['manifest_sha256'][:12]}…); "
            f"đĩa trống {info['disk_free_gb']} GB; lưới {ctx.grid}")
    return info


# ---------------------------------------------------------------------------
# Bước 1: từ vựng, đóng gói train/val
# ---------------------------------------------------------------------------

def load_data(ctx: Ctx, vocab_path: Path | None = None) -> None:
    """Từ vựng (dựng một lần từ train rồi lưu ở ``vocab_path``, mặc định ``<results>/vocab.json``) và bản đóng gói
    train, val. X-04 có từ vựng riêng (``results/x04/vocab.json``), dựng chỉ từ train của ``data-io-v1``."""
    from sbpvd.features.vocab import Vocabs, build_vocabs
    from sbpvd.train import train as TR
    from sbpvd.train.packed import PackedGraphs, iter_jsonl

    ctx.split_of, ctx.manifest_hash = TR.load_split_manifest(ctx.splits / "manifest.json")
    vocab_path = vocab_path or ctx.results / "vocab.json"
    if vocab_path.exists():
        ctx.vocabs = Vocabs.load(vocab_path)
    else:
        ctx.vocabs = build_vocabs(TR.checked_graphs(iter_jsonl(ctx.splits / "train.jsonl"), "train", ctx.split_of),
                                  split="train")
        vocab_path.parent.mkdir(parents=True, exist_ok=True)
        ctx.vocabs.save(vocab_path)
    for split in ("train", "val"):
        ctx.packed[split] = PackedGraphs.from_file(ctx.splits / f"{split}.jsonl", ctx.vocabs, split=split,
                                                   manifest=ctx.split_of, manifest_hash=ctx.manifest_hash,
                                                   cache_dir=ctx.cache, log=ctx.log)
    pos, neg = ctx.packed["train"].count_labels()
    ctx.log(f"[1] từ vựng {ctx.vocabs.hash} ({len(ctx.vocabs.types)} types, {len(ctx.vocabs.values)} values); "
            f"train {len(ctx.packed['train'])} đồ thị ({pos} nhãn 1 / {neg} nhãn 0), val {len(ctx.packed['val'])} "
            f"đồ thị; bản đóng gói {(ctx.packed['train'].nbytes() + ctx.packed['val'].nbytes()) / 2**20:.0f} MB")


# ---------------------------------------------------------------------------
# Huấn luyện và đánh giá một run
# ---------------------------------------------------------------------------

def train_one(ctx: Ctx, cfg: dict[str, Any], run_id: str, label: str, method: str | None = None) -> dict[str, Any]:
    """Huấn luyện (hoặc chạy tiếp, hoặc bỏ qua nếu đã xong) một run; trả về ``summary.json``. ``method``: tên ghi
    vào checkpoint và registry (mặc định ``variant``; X-01 cần ``rq3-…``)."""
    from sbpvd.train import train as TR

    run_dir = ctx.runs / run_id
    if (run_dir / "summary.json").exists() and (run_dir / "checkpoint.pt").exists():
        ctx.log(f"{label} {run_id}: đã xong, bỏ qua")
        return json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    max_ep = cfg["train"]["max_epochs"]
    ctx.eta.max_epochs = max_ep

    def on_epoch(row: dict[str, Any]) -> None:
        ctx.eta.epoch_seconds.append(row["seconds"])
        ctx.epochs_this_session += 1
        ctx.log(f"{label} {run_id} epoch {row['epoch']}/{max_ep}: train_loss {row['train_loss']:.4f}, "
                f"val_f1 {row['val_f1']:.4f} (best epoch {row['best_epoch']}), {row['seconds']:.1f} s; "
                f"còn khoảng {fmt_seconds(ctx.eta.remaining(row['epoch']))}")
        if ctx.stop_after_epochs is not None and ctx.epochs_this_session >= ctx.stop_after_epochs:
            raise KeyboardInterrupt(f"dừng giả lập sau {ctx.epochs_this_session} epoch ({run_id} epoch {row['epoch']})")

    ctx.log(f"{label} {run_id}: bắt đầu" + (" (chạy tiếp từ state.pt)" if (run_dir / "state.pt").exists() else ""))
    summary = TR.train_run(cfg, ctx.packed["train"], ctx.packed["val"], run_dir, split_manifest=ctx.split_of,
                           manifest_hash=ctx.manifest_hash, vocabs=ctx.vocabs, run_id=run_id, device=ctx.device,
                           on_epoch=on_epoch, log=ctx.log, method=method)
    ctx.eta.epochs_per_run.append(summary["epochs_run"])
    return summary


def registry_row(summary: dict[str, Any], metrics: dict[str, Any], *, split: str, experiment: str, grid: str,
                 final: bool, metrics_path: Path, pred_path: Path, gnn_type: str | None, note: str = "") -> dict[str, Any]:
    st, cand, con = metrics["statement"], metrics["statement_candidates"], metrics["contract"]
    return {"run_id": metrics["run_id"], "commit": summary.get("commit", ""),
            "config_hash": summary.get("config_hash", ""), "manifest_hash": summary.get("manifest_hash", ""),
            "vocab_hash": summary.get("vocab_hash", ""), "seed": metrics["seed"], "split": split,
            "statement_precision": st["precision"], "statement_recall": st["recall"], "statement_f1": st["f1"],
            "checkpoint_path": _rel(Path(summary["checkpoint_path"])) if summary.get("checkpoint_path") else "",
            "checkpoint_sha256": summary.get("checkpoint_sha256", ""),
            # tên phương pháp của run (X-01: rq3-…); tệp metrics/dự đoán ghi họ mô hình theo schema v1
            "method": summary.get("method") or metrics["method"],
            "gnn_type": gnn_type or "", "final": final, "statement_pr_auc": st["pr_auc"], "candidate_f1": cand["f1"],
            "contract_f1": con["f1"], "experiment": experiment, "grid": grid, "threshold": metrics["threshold"],
            "threshold_contract": metrics["threshold_contract"], "metrics_path": _rel(metrics_path),
            "predictions_path": _rel(pred_path), "predictions_sha256": sha256_file(pred_path), "note": note,
            "architecture": summary.get("architecture", "")}


def evaluate_run(ctx: Ctx, summary: dict[str, Any], split: str, *, experiment: str, final: bool,
                 final_hash: str | None = None, note: str = "") -> dict[str, str]:
    """Dự đoán một run trên ``split`` (val hoặc test), tính chỉ số, ghi registry. Đã có dòng thì trả về dòng đó."""
    from sbpvd.eval import metrics as E
    from sbpvd.eval import registry as R
    from sbpvd.train import predict as P
    from sbpvd.train import train as TR

    rows = R.read(ctx.registry)
    done = R.find(rows, run_id=summary["run_id"], split=split)
    if done:
        return done[0]
    if split == "test":  # khóa test: kiểm tra TRƯỚC khi đọc tệp test
        R.check_test_allowed(rows, method=summary["method"], seed=summary["seed"], final=final,
                             config_hash=summary["config_hash"], final_config_hash=final_hash)
    run_dir = ctx.runs / summary["run_id"]
    pred_path, _ = P.predict_file(run_dir / "checkpoint.pt", ctx.splits / f"{split}.jsonl",
                                  run_dir / "predictions" / f"{split}.jsonl", device="cpu")
    metrics, _ = E.evaluate(E.read_jsonl(pred_path), TR.read_graphs(ctx.splits / f"{split}.jsonl"), split=split,
                            threshold_contract=summary["threshold_contract"])
    mpath = run_dir / f"metrics-{split}.json"
    mpath.write_text(json.dumps(metrics, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    cfg = yaml.safe_load((run_dir / "config.yaml").read_text(encoding="utf-8"))
    row = registry_row(summary, metrics, split=split, experiment=experiment, grid=ctx.grid, final=final,
                       metrics_path=mpath, pred_path=pred_path, gnn_type=cfg["model"].get("gnn_type"), note=note)
    return R.append(ctx.registry, row)


# ---------------------------------------------------------------------------
# Bước 2–3: E4-tune và chọn cấu hình final
# ---------------------------------------------------------------------------

def tune(ctx: Ctx, methods: tuple[str, ...] = LEARNED, *, experiment: str = "E4-tune", prefix: str = "tune"
         ) -> dict[str, list[dict[str, Any]]]:
    from sbpvd.train import train as TR

    plan = {m: grid_points(m, ctx.grid) for m in methods}
    total = sum(len(v) for v in plan.values())
    ctx.eta.runs_total, ctx.eta.runs_done = total + 2 * len(methods), 0
    out: dict[str, list[dict[str, Any]]] = {}
    i = 0
    for method, points in plan.items():
        out[method] = []
        for j, point in enumerate(points):
            i += 1
            cfg = make_config(method, point, seed=0, max_epochs=ctx.max_epochs)
            run_id = f"{prefix}-{method}-{j:02d}-{TR.config_hash(cfg)[:8]}"
            summary = train_one(ctx, cfg, run_id, f"[{experiment} {i}/{total}]", method=method)
            row = evaluate_run(ctx, summary, "val", experiment=experiment, final=False)
            out[method].append({"run_id": run_id, "config": cfg, "config_hash": summary["config_hash"],
                                "val_f1": float(row["statement_f1"]) if row["statement_f1"] else 0.0})
            ctx.eta.runs_done += 1
    return out


def count_params(cfg: dict[str, Any], vocabs) -> int:
    from sbpvd.models import ssgnn as S

    return sum(p.numel() for p in S.build_model(cfg["model"], vocabs).parameters())


def select_final(ctx: Ctx, tuned: dict[str, list[dict[str, Any]]]) -> dict[str, dict[str, Any]]:
    """F1 mức câu lệnh trên val cao nhất; hòa thì ít tham số hơn, rồi thứ tự trong lưới (P-04 mục 6)."""
    finals = {}
    ctx.exp_dir.mkdir(parents=True, exist_ok=True)
    for method, runs in tuned.items():
        ranked = sorted(range(len(runs)), key=lambda i: (-runs[i]["val_f1"], count_params(runs[i]["config"], ctx.vocabs), i))
        best = runs[ranked[0]]
        doc = {"final": True, "method": method, "grid": ctx.grid, "selected_from": best["run_id"],
               "selected_by": "F1 mức câu lệnh trên validation cao nhất; hòa thì ít tham số hơn (P-04 mục 6)",
               "val_statement_f1": best["val_f1"], "params": count_params(best["config"], ctx.vocabs),
               "config_hash": best["config_hash"], "candidates": len(runs), "config": best["config"]}
        path = ctx.exp_dir / f"{method}.yaml"
        if path.exists():
            old = yaml.safe_load(path.read_text(encoding="utf-8"))
            if old.get("config_hash") != doc["config_hash"]:
                raise RunFullError(f"{_rel(path)} đã chốt cấu hình {old.get('config_hash')}, khác lựa chọn mới "
                                   f"{doc['config_hash']}: không tự ghi đè cấu hình final (P-04 mục 5.2)")
        else:
            header = (f"# Cấu hình final của {method}, do run_full (I-04) sinh sau E4-tune trên validation.\n"
                      f"# Chỉ cấu hình có final: true mới được chạy trên test (P-04 mục 5.2). Không sửa tay.\n")
            path.write_text(header + yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
        finals[method] = doc
        ctx.log(f"[3] final {method}: {best['run_id']} (val F1 {best['val_f1']:.4f}, {doc['params']} tham số) → {_rel(path)}")
    return finals


def load_final(ctx: Ctx, method: str) -> dict[str, Any]:
    from sbpvd.train import train as TR

    path = ctx.exp_dir / f"{method}.yaml"
    if not path.exists():
        raise RunFullError(f"{method}: chưa có {_rel(path)} (chưa chọn cấu hình final)")
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    if doc.get("final") is not True:
        raise RunFullError(f"{method}: {_rel(path)} không có final: true")
    if TR.config_hash(TR.resolve_config(doc["config"])) != doc["config_hash"]:
        raise RunFullError(f"{method}: cấu hình final đã bị sửa (config_hash không khớp)")
    return doc


# ---------------------------------------------------------------------------
# Bước 4: E4-main
# ---------------------------------------------------------------------------

def main_runs(ctx: Ctx, methods: tuple[str, ...] = LEARNED, *, experiment: str = "E4-main", prefix: str = "main"
              ) -> dict[str, list[str]]:
    from sbpvd.train import train as TR

    out: dict[str, list[str]] = {}
    jobs = [(m, s) for m in methods for s in SEEDS]
    ctx.eta.runs_total, ctx.eta.runs_done = len(jobs), 0
    for k, (method, seed) in enumerate(jobs, start=1):
        doc = load_final(ctx, method)
        cfg = TR.resolve_config({**doc["config"], "train": {**doc["config"]["train"], "seed": seed}})
        # seed 0: cùng cấu hình, cùng seed với run E4-tune đã chọn, nên dùng lại đúng run đó [ĐX]
        run_id = doc["selected_from"] if seed == 0 else f"{prefix}-{method}-s{seed}-{TR.config_hash(cfg)[:8]}"
        summary = train_one(ctx, cfg, run_id, f"[{experiment} {k}/{len(jobs)}]", method=method)
        # seed 0 là chính run E4-tune đã chọn: dòng val đã có (experiment E4-tune) nên được dùng lại
        val = evaluate_run(ctx, summary, "val", experiment=experiment, final=True)
        final_hash = TR.config_hash(TR.resolve_config({**doc["config"], "train": {**doc["config"]["train"],
                                                                                    "seed": seed}}))
        test = evaluate_run(ctx, summary, "test", experiment=experiment, final=True, final_hash=final_hash,
                            note=f"seed 0 dùng lại run {experiment.split('-')[0]}-tune cùng cấu hình" if seed == 0 else "")
        out.setdefault(method, []).append(test["run_id"])
        ctx.eta.runs_done += 1
        ctx.log(f"[4] {method} seed {seed}: val F1 {float(val['statement_f1'] or 0):.4f}, "
                f"test F1 {float(test['statement_f1'] or 0):.4f} → registry")
    return out


def rule_baselines(ctx: Ctx) -> dict[str, Any]:
    """B0a, B0b trên val và test (một lần); B1 trên test từ dự đoán Slither của E-03."""
    from sbpvd.eval import heuristic_baseline as HB
    from sbpvd.eval import metrics as E
    from sbpvd.eval import registry as R
    from sbpvd.train import train as TR

    info: dict[str, Any] = {}
    commit = TR.git_commit()
    for method in ("b0a", "b0b"):
        run_id = f"{method}-mock" if ctx.mock else f"{method}-data-v1"
        for split in ("val", "test"):
            rows = R.read(ctx.registry)
            if R.find(rows, run_id=run_id, split=split):
                continue
            if split == "test":  # luật cố định, không có siêu tham số để chọn: luôn là cấu hình final
                R.check_test_allowed(rows, method=method, seed=None, final=True)
            out = ctx.runs / run_id / "predictions" / f"{split}.jsonl"
            HB.write_predictions([ctx.splits / f"{split}.jsonl"], method, run_id, out)
            metrics, _ = E.evaluate(E.read_jsonl(out), TR.read_graphs(ctx.splits / f"{split}.jsonl"), split=split)
            mpath = ctx.runs / run_id / f"metrics-{split}.json"
            mpath.write_text(json.dumps(metrics, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            summary = {"commit": commit, "manifest_hash": ctx.manifest_hash}
            R.append(ctx.registry, registry_row(summary, metrics, split=split, experiment="E4-main", grid=ctx.grid,
                                                final=True, metrics_path=mpath, pred_path=out, gnn_type=None,
                                                note="luật cố định (E-02), không học"))
        info[method] = run_id
    info["b1"] = b1_baseline(ctx)
    return info


def b1_subset(ctx: Ctx) -> tuple[set[str], dict[str, Any]] | None:
    """(tệp test làm Slither lỗi, meta) của E-03, hoặc ``None`` nếu chưa có dự đoán B1."""
    pred, fail, meta = ctx.b1_dir / "predictions.jsonl", ctx.b1_dir / "failures.jsonl", ctx.b1_dir / "meta.json"
    if not (pred.exists() and fail.exists() and meta.exists()):
        return None
    failed = {json.loads(line)["file_path"] for line in fail.read_text(encoding="utf-8").splitlines() if line.strip()}
    return failed, json.loads(meta.read_text(encoding="utf-8"))


def b1_baseline(ctx: Ctx) -> dict[str, Any]:
    from sbpvd.eval import metrics as E
    from sbpvd.eval import registry as R
    from sbpvd.train import train as TR

    sub = b1_subset(ctx)
    if sub is None:
        ctx.log(f"[4] B1: chưa có dự đoán Slither ở {ctx.b1_dir} (E-03); bỏ qua B1, ghi vào DONE.json")
        return {"status": "missing", "dir": _rel(ctx.b1_dir)}
    failed, meta = sub
    rows = R.read(ctx.registry)
    preds = E.read_jsonl(ctx.b1_dir / "predictions.jsonl")
    run_id = preds[0]["run_id"] if preds else "b1"
    if not R.find(rows, run_id=run_id, split="test"):
        R.check_test_allowed(rows, method="b1", seed=None, final=True)
        graphs = [g for g in TR.read_graphs(ctx.splits / "test.jsonl") if g["file_path"] not in failed]
        metrics, _ = E.evaluate(preds, graphs, split="test")
        mpath = ctx.results / "b1" / "metrics-test.json"
        mpath.parent.mkdir(parents=True, exist_ok=True)
        mpath.write_text(json.dumps(metrics, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        note = (f"Slither {meta.get('slither_version')}: chạy được {meta.get('files', 0) - len(failed)}/"
                f"{meta.get('files', 0)} tệp test; tệp lỗi bị loại khỏi phép so sánh (E-03)")
        R.append(ctx.registry, registry_row({"commit": TR.git_commit(), "manifest_hash": ctx.manifest_hash}, metrics,
                                            split="test", experiment="E4-main", grid=ctx.grid, final=True,
                                            metrics_path=mpath, pred_path=ctx.b1_dir / "predictions.jsonl",
                                            gnn_type=None, note=note))
    return {"status": "ok", "run_id": run_id, "failed_files": len(failed), "files": meta.get("files")}


def repeat_tolerance(ctx: Ctx) -> dict[str, Any] | None:
    """Trên GPU: chạy lặp cấu hình final của SS-GNN seed 0 một lần, so trên validation (P-04 mục 4.4)."""
    if not ctx.device.startswith("cuda"):
        return None
    from sbpvd.eval.metrics import read_jsonl
    from sbpvd.train import predict as P
    from sbpvd.train import train as TR

    doc = load_final(ctx, "ssgnn")
    cfg = TR.resolve_config(doc["config"])
    run_id = f"repeat-ssgnn-s0-{TR.config_hash(cfg)[:8]}"
    summary = train_one(ctx, cfg, run_id, "[E4-repeat]")
    first = json.loads((ctx.runs / doc["selected_from"] / "summary.json").read_text(encoding="utf-8"))
    a = ctx.runs / doc["selected_from"] / "predictions" / "val.jsonl"
    b, _ = P.predict_file(ctx.runs / run_id / "checkpoint.pt", ctx.splits / "val.jsonl",
                          ctx.runs / run_id / "predictions" / "val.jsonl")
    sa = [r["score"] for r in read_jsonl(a)]
    sb = [r["score"] for r in read_jsonl(b)]
    tol = {"runs": [doc["selected_from"], run_id], "device": ctx.device, "split": "val",
           "val_f1": [first["val"]["f1"], summary["val"]["f1"]],
           "abs_diff_val_f1": abs(first["val"]["f1"] - summary["val"]["f1"]),
           "threshold": [first["threshold"], summary["threshold"]],
           "max_abs_diff_score": max(abs(x - y) for x, y in zip(sa, sb)) if len(sa) == len(sb) and sa else None,
           "best_epoch": [first["best_epoch"], summary["best_epoch"]]}
    (ctx.results / "tolerance.json").write_text(json.dumps(tol, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ctx.log(f"[4] dung sai GPU (val): |ΔF1| = {tol['abs_diff_val_f1']:.6f}, max |Δđiểm| = {tol['max_abs_diff_score']}")
    return tol


# ---------------------------------------------------------------------------
# Bước 5–9: phân tích, bootstrap, bảng, demo, mẫu lỗi
# ---------------------------------------------------------------------------

def test_rows(ctx: Ctx) -> list[dict[str, str]]:
    from sbpvd.eval import registry as R

    return R.find(R.read(ctx.registry), split="test", experiment="E4-main")


def _test_nodes(ctx: Ctx):
    from sbpvd.eval import analysis as AN
    from sbpvd.train import train as TR

    nodes = AN.node_table(TR.read_graphs(ctx.splits / "test.jsonl"))
    source_of = AN.neutral_sources(ctx.samples, {n["sample_id"] for n in nodes.values()})
    audit = AN.read_audit(ctx.audit) if ctx.audit and ctx.audit.exists() else None
    return nodes, source_of, audit


def analyses(ctx: Ctx) -> dict[str, Any]:
    from sbpvd.eval import analysis as AN
    from sbpvd.eval.metrics import read_jsonl

    nodes, source_of, audit = _test_nodes(ctx)
    out: dict[str, Any] = {"break": {}, "audit": {}, "audit_file": _rel(ctx.audit) if audit else None}
    for row in test_rows(ctx):
        preds = read_jsonl(_abs(row["predictions_path"]))
        metrics = json.loads(_abs(row["metrics_path"]).read_text(encoding="utf-8"))
        key = f"{row['method']}:{row['seed'] or '-'}"
        out["break"][key] = {"run_id": row["run_id"], "by_call_kind": metrics.get("by_call_kind", {}),
                             "neutral_fpr": AN.neutral_fpr(preds, nodes, source_of)}
        if audit is not None:
            out["audit"][key] = {"run_id": row["run_id"], **AN.audit_metrics(preds, nodes, audit)}
    if audit is None:
        ctx.log("[5] E5-audit: chưa có bảng chấm tay đã phân xử (D-07/D-09); bỏ qua, ghi vào DONE.json")
    (ctx.results / "analysis.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ctx.log(f"[5] E4-break ({len(out['break'])} run) và E5-audit ({len(out['audit'])} run) → analysis.json")
    return {"break": len(out["break"]), "audit": len(out["audit"])}


def _paired_bootstrap(counts: dict[str, dict[str, Any]], base: str, other: str) -> dict[str, Any] | None:
    """Hiệu F1 mức câu lệnh ``base − other``, bootstrap theo hợp đồng, ghép cặp theo seed rồi gộp (P-04 mục 7.4)."""
    import numpy as np

    from sbpvd.eval import aggregate as A

    if other not in counts or not counts.get(base):
        return None
    diffs = []
    for seed, a in sorted(counts[base].items()):
        b = counts[other].get(seed) or counts[other].get("-")  # B0, B1: cùng một bộ dự đoán cho mọi seed
        if b is None:
            continue
        if other == "b1":
            a = {k: v for k, v in a.items() if k in b}
        diffs.append(A.bootstrap_f1_diff(a, b))
    if not diffs:
        return None
    pooled = np.concatenate(diffs)
    lo, hi = A.interval(pooled)
    return {"base": base, "other": other, "mean": float(pooled.mean()), "low": lo, "high": hi, "n": int(pooled.size),
            "seeds": len(diffs), "subset": "tệp Slither chạy được" if other == "b1" else "toàn bộ test"}


def bootstrap(ctx: Ctx) -> list[dict[str, Any]]:
    from sbpvd.eval import aggregate as A
    from sbpvd.eval.metrics import join, read_jsonl
    from sbpvd.train import train as TR

    graphs = TR.read_graphs(ctx.splits / "test.jsonl")
    sub = b1_subset(ctx)
    failed = sub[0] if sub else set()
    counts: dict[str, dict[str, Any]] = {}
    for row in test_rows(ctx):
        gs = graphs if row["method"] != "b1" else [g for g in graphs if g["file_path"] not in failed]
        nodes, _ = join(read_jsonl(_abs(row["predictions_path"])), gs)
        counts.setdefault(row["method"], {})[row["seed"] or "-"] = A.contract_counts(nodes)
    results = [r for other in ("b2", "b3", "b0a", "b0b", "b1") if (r := _paired_bootstrap(counts, "ssgnn", other))]
    (ctx.results / "bootstrap.json").write_text(json.dumps(results, ensure_ascii=False, indent=1) + "\n",
                                                encoding="utf-8")
    ctx.log(f"[6] bootstrap: {len(results)} phép so sánh (1.000 lần mỗi seed, seed bootstrap 0) → bootstrap.json")
    return results


def tables(ctx: Ctx) -> dict[str, str]:
    from sbpvd.eval import aggregate as A
    from sbpvd.eval import registry as R

    rows = test_rows(ctx)
    boot = json.loads((ctx.results / "bootstrap.json").read_text(encoding="utf-8"))
    tune_rows = R.find(R.read(ctx.registry), split="val", experiment="E4-tune")
    tdir, fdir = ctx.results / "tables", ctx.results / "figures"
    tdir.mkdir(parents=True, exist_ok=True)
    fdir.mkdir(parents=True, exist_ok=True)
    main_md = A.main_table_md(rows)
    boot_md = A.bootstrap_table_md(boot)
    tune_md = "| Phương pháp | Số cấu hình đã thử | F1 val tốt nhất | Run được chọn |\n| --- | --- | --- | --- |\n"
    for m in LEARNED:
        doc = load_final(ctx, m)
        n = len({r["run_id"] for r in tune_rows if r["method"] == m})
        tune_md += f"| {A.METHOD_NAMES[m]} | {n} | {A._num(doc['val_statement_f1'])} | `{doc['selected_from']}` |\n"
    grid_md = (f"Lưới: **{ctx.grid}**" + (" (lưới thu gọn của P-04 mục 6.1)" if ctx.grid == "reduced" else "")
               + (" — dữ liệu giả, chỉ để chạy thử" if ctx.mock else "") + ".\n")
    analysis = json.loads((ctx.results / "analysis.json").read_text(encoding="utf-8"))
    tol_path = ctx.results / "tolerance.json"
    tol = json.loads(tol_path.read_text(encoding="utf-8")) if tol_path.exists() else None
    blocks = {"grid": grid_md, "tune": tune_md, "main": main_md, "bootstrap": boot_md,
              "break": A.break_table_md(analysis), "audit": A.audit_table_md(analysis), "tolerance": A.tolerance_md(tol)}
    for name, body in blocks.items():
        (tdir / f"{name}.md").write_text(body, encoding="utf-8")
    items = []
    for m in A.LEARNED + A.RULES:
        vals = [A._f(r, "statement_f1") for r in rows if r["method"] == m]
        if vals:
            mean, sd, _ = A.mean_sd(vals)
            items.append((A.METHOD_NAMES[m], mean, sd))
    (fdir / "f1-statement.svg").write_text(
        A.bar_svg(items, title="F1 mức câu lệnh trên test (trung bình ± độ lệch chuẩn qua seed)"), encoding="utf-8")
    if boot:
        (fdir / "bootstrap.svg").write_text(A.forest_svg(boot, title="Hiệu F1 mức câu lệnh, khoảng bootstrap 95%"),
                                            encoding="utf-8")
    filled = False
    if ctx.report is not None and ctx.report.exists():
        text = ctx.report.read_text(encoding="utf-8")
        for name in blocks:
            if f"<!-- AUTO:{name} -->" in text:
                text = A.replace_block(text, name, (tdir / f"{name}.md").read_text(encoding="utf-8"))
                filled = True
        ctx.report.write_text(text, encoding="utf-8", newline="\n")
    ctx.log(f"[7] bảng → {_rel(tdir)}, hình → {_rel(fdir)}" + (f"; đã điền {ctx.report.name}" if filled else ""))
    return {"tables": _rel(tdir), "figures": _rel(fdir), "report_filled": filled}


def demo(ctx: Ctx) -> dict[str, Any]:
    """Ghi con trỏ checkpoint final (``final-checkpoint.json``, demo CLI tự dùng) và chạy lại 5 mẫu demo với checkpoint
    final của SS-GNN (I-03): JSON, text, HTML vào ``<results>/demo/`` (mẫu 5 chỉ có JSON, không có mã)."""
    from sbpvd.demo import expected as X
    from sbpvd.demo.pipeline import DemoError

    doc = load_final(ctx, "ssgnn")
    ckpt = ctx.runs / doc["selected_from"] / "checkpoint.pt"
    pointer = ctx.results / "final-checkpoint.json"
    pointer.write_text(json.dumps({"checkpoint_path": _rel(ckpt), "run_id": doc["selected_from"], "method": "ssgnn",
                                   "config_hash": doc["config_hash"], "checkpoint_sha256": sha256_file(ckpt)},
                                  ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    out_dir = ctx.results / "demo"
    try:
        written = X.write_all(ckpt, out_dir, all_formats=True, device="cpu")
        status = "ok"
    except DemoError as exc:  # thiếu solc, lỗi biên dịch...: không chặn các bước sau, ghi vào DONE.json
        written, status = [], f"lỗi {int(exc.code)}: {exc.message}"
    ctx.log(f"[8] demo với checkpoint final {doc['selected_from']}: {status}; {len(written)} tệp → {_rel(out_dir)}")
    return {"checkpoint": _rel(ckpt), "pointer": _rel(pointer), "status": status, "files": written}


def error_sampling(ctx: Ctx) -> dict[str, Any]:
    from sbpvd.eval import analysis as AN
    from sbpvd.eval.metrics import read_jsonl

    nodes, source_of, audit = _test_nodes(ctx)
    out = []
    for row in test_rows(ctx):
        if (row["method"], row["seed"]) in (("ssgnn", "0"), ("b0b", "")):
            out += AN.error_samples(read_jsonl(_abs(row["predictions_path"])), nodes, method=row["method"], k=30,
                                    seed=0, root=ROOT, audit=audit, source_of=source_of)
    path = ctx.runs / "analysis" / "error-samples.jsonl"  # có đoạn mã nguồn nên để trong runs/ (không lên Git)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    ctx.log(f"[9] {len(out)} mẫu lỗi cho E-05 → {_rel(path)}")
    # Phiếu phân loại nguyên nhân (không có mã nguồn) và khung error-analysis.md có sẵn E5-audit: phiên sau huấn
    # luyện chỉ còn điền phiếu (docs/specs/error-analysis-protocol.md)
    from sbpvd.eval import error_analysis as EA

    sheet, cards = ctx.results / "analysis" / "error-causes.csv", ctx.runs / "analysis" / "error-cards.md"
    try:
        EA.make_sheet(path, sheet, cards)
    except EA.ErrorAnalysisError as exc:  # phiếu đã được điền từ lần chạy trước: giữ nguyên
        ctx.log(f"[9] giữ phiếu đã điền: {exc}")
    report = None
    if ctx.report is not None:
        report = ctx.report.parent / "error-analysis.md"
        try:
            EA.report(path, sheet, ctx.results / "analysis.json", report)
        except EA.ErrorAnalysisError as exc:
            ctx.log(f"[9] chưa sinh {report.name}: {exc}")
            report = None
    ctx.log(f"[9] phiếu E-05 → {_rel(sheet)}, phiếu đọc → {_rel(cards)}"
            + (f", khung báo cáo → {_rel(report)}" if report else ""))
    return {"path": _rel(path), "samples": len(out), "sheet": _rel(sheet), "cards": _rel(cards),
            "report": _rel(report) if report else None}


# ---------------------------------------------------------------------------
# Đối chiếu registry với tệp trên đĩa (--verify; phiên sau huấn luyện, E-04)
# ---------------------------------------------------------------------------

METRIC_COLUMNS = (("statement_precision", "statement", "precision"), ("statement_recall", "statement", "recall"),
                  ("statement_f1", "statement", "f1"), ("statement_pr_auc", "statement", "pr_auc"),
                  ("candidate_f1", "statement_candidates", "f1"), ("contract_f1", "contract", "f1"))


def verify(ctx: Ctx) -> dict[str, Any]:
    """Kiểm từng dòng hợp lệ của registry theo chuỗi ``run_id`` → cấu hình → checkpoint → dự đoán → chỉ số:

    - checkpoint (nếu có) và tệp dự đoán tồn tại, đúng sha256 ghi trong registry;
    - ``config.yaml`` cạnh checkpoint cho đúng ``config_hash`` và ``architecture`` ghi trong registry;
    - tệp metrics tồn tại, cùng ``run_id``, và sáu cột chỉ số của registry trùng tệp đó;
    - dòng test chỉ thuộc E4-main (X1-main với rq3-* của X-01; X8-main/X8-sens với b4* của X-08; X5-main với ssgnn-du
      của X-05; X4-main với io-* và b0io của X-04; X9-main với ssgnn-ens của X-09), có ``final = true``, mỗi (phương
      pháp, seed) đúng một dòng; với phương pháp học, ``config_hash`` trùng cấu hình final trong ``configs/experiments/``
      với seed của dòng (khóa test, P-04 mục 5.2).

    Không đọc tập test, không ghi registry; kết quả ở ``results/verify.json``."""
    from sbpvd.eval import registry as R
    from sbpvd.models import ssgnn as S
    from sbpvd.train import train as TR

    rows = R.find(R.read(ctx.registry))
    issues: list[str] = []
    for r in rows:
        tag = f"{r['run_id']}/{r['split']}"
        cfg_path = _abs(r["checkpoint_path"]).parent / "config.yaml" if r["checkpoint_path"] else None
        if cfg_path is not None and cfg_path.exists():
            try:
                cfg = TR.resolve_config(yaml.safe_load(cfg_path.read_text(encoding="utf-8")))
                if TR.config_hash(cfg) != r["config_hash"]:
                    issues.append(f"{tag}: config.yaml của run cho config_hash {TR.config_hash(cfg)}, registry ghi "
                                  f"{r['config_hash']}")
                if r["architecture"] and S.architecture_id(cfg["model"]) != r["architecture"]:
                    issues.append(f"{tag}: kiến trúc {S.architecture_id(cfg['model'])} theo config.yaml, registry ghi "
                                  f"{r['architecture']}")
            except ValueError as exc:
                issues.append(f"{tag}: {cfg_path.name}: {exc}")
        for col, sha_col in (("checkpoint_path", "checkpoint_sha256"), ("predictions_path", "predictions_sha256")):
            if not r[col]:
                if col == "predictions_path":
                    issues.append(f"{tag}: thiếu predictions_path")
                continue
            path = _abs(r[col])
            if not path.exists():
                issues.append(f"{tag}: không thấy {col} {r[col]}")
            elif r[sha_col] and sha256_file(path) != r[sha_col]:
                issues.append(f"{tag}: sha256 của {r[col]} khác {sha_col} trong registry")
        mpath = _abs(r["metrics_path"]) if r["metrics_path"] else None
        if mpath is None or not mpath.exists():
            issues.append(f"{tag}: không thấy metrics_path {r['metrics_path'] or '(trống)'}")
        else:
            m = json.loads(mpath.read_text(encoding="utf-8"))
            if m.get("run_id") != r["run_id"] or m.get("split") != r["split"]:
                issues.append(f"{tag}: {r['metrics_path']} là của {m.get('run_id')}/{m.get('split')}")
            for col, block, key in METRIC_COLUMNS:
                want = m.get(block, {}).get(key)
                have = float(r[col]) if r[col] else None
                if (want is None) != (have is None) or (want is not None and float(want) != have):
                    issues.append(f"{tag}: {col} = {r[col] or '(trống)'} trong registry, {want} trong tệp metrics")
    tests = [r for r in rows if r["split"] == "test"]
    seen: dict[tuple[str, str], int] = {}
    for r in tests:
        tag = f"{r['run_id']}/test"
        seen[(r["method"], r["seed"])] = seen.get((r["method"], r["seed"]), 0) + 1
        want_exp = test_experiment(r["method"])
        if r["final"] != "true" or r["experiment"] != want_exp:
            issues.append(f"{tag}: dòng test phải là {want_exp} với final = true (đang {r['experiment']}, {r['final']})")
        if r["method"] in LEARNED + RQ3_METHODS + (X05_METHOD,) + X04_METHODS:
            try:
                doc = load_final(ctx, r["method"])
                cfg = TR.resolve_config({**doc["config"], "train": {**doc["config"]["train"], "seed": int(r["seed"])}})
                if TR.config_hash(cfg) != r["config_hash"]:
                    issues.append(f"{tag}: config_hash {r['config_hash']} khác cấu hình final seed {r['seed']}")
            except (RunFullError, ValueError) as exc:
                issues.append(f"{tag}: {exc}")
        if r["method"] == X09_METHOD:  # thành viên, τ và luật của bộ gộp phải đúng như E4-main ghi trong registry
            try:
                if x09_define(ctx)["config_hash"] != r["config_hash"]:
                    issues.append(f"{tag}: config_hash {r['config_hash']} khác bộ gộp dựng lại từ E4-main")
            except RunFullError as exc:
                issues.append(f"{tag}: {exc}")
    issues += [f"test: ({m}, seed {s or '—'}) có {n} dòng" for (m, s), n in seen.items() if n != 1]
    out = {"registry": _rel(ctx.registry), "rows": len(rows), "test_rows": len(tests), "issues": issues,
           "ok": not issues}
    (ctx.results / "verify.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ctx.log(f"[verify] {len(rows)} dòng ({len(tests)} dòng test): " + ("đạt" if not issues else f"{len(issues)} lỗi"))
    return out


# ---------------------------------------------------------------------------
# Tái lập một run từ registry (--reproduce RUN_ID; I-04)
# ---------------------------------------------------------------------------

REPRODUCE_EXACT = 1e-9  # trùng khớp: cùng máy loại CPU, cùng seed (P-04 mục 4.4)


def config_for_row(ctx: Ctx, method: str, row: dict[str, str]) -> tuple[dict[str, Any], str]:
    """Dựng lại cấu hình của một dòng registry: thử cấu hình final trong Git (seed 0, 1, 2) rồi mọi điểm của các lưới
    P-04 (seed 0); chỉ nhận cấu hình có ``config_hash`` trùng dòng registry. Trả về (cấu hình, nguồn)."""
    from sbpvd.train import train as TR

    want = row["config_hash"]
    path = ctx.exp_dir / f"{method}.yaml"
    if path.exists():
        doc = load_final(ctx, method)
        for seed in SEEDS:
            cfg = TR.resolve_config({**doc["config"], "train": {**doc["config"]["train"], "seed": seed}})
            if TR.config_hash(cfg) == want:
                return cfg, f"{_rel(path)} (final, seed {seed})"
    for grid in GRIDS if ctx.mock else ("full", "reduced"):
        for j, point in enumerate(grid_points(method, grid)):
            cfg = make_config(method, point, seed=0, max_epochs=ctx.max_epochs)
            if TR.config_hash(cfg) == want:
                return cfg, f"lưới {grid}, điểm {j} (P-04 mục 6.1)"
    raise RunFullError(f"không dựng lại được cấu hình có config_hash {want}: không trùng cấu hình final trong "
                       f"{_rel(ctx.exp_dir)} hay điểm nào của lưới P-04")


STATEMENT_KEYS = ("statement_precision", "statement_recall", "statement_f1")
GPU_TOLERANCE_FILE = "tolerance-gpu.json"  # dung sai GPU đo bằng --reproduce RUN_ID --repeats K
REPEAT_SIGMAS = 3.0  # [ĐX] dung sai = 3·√2·s: √2·s là độ lệch chuẩn của hiệu giữa hai lần chạy (docs/reproduce.md mục 7)
TOLERANCE_RULE = ("Chạy lặp K lần đúng cấu hình của run gốc trên cùng GPU, chỉ dùng validation. Với mỗi chỉ số P, R, F1 "
                  "mức câu lệnh: s là độ lệch chuẩn mẫu của K giá trị; dung sai = 3·√2·s, làm tròn lên tới 0,001. "
                  "Phán quyết là một lần tái lập trên bản clone sạch: mọi hiệu so với registry phải nằm trong dung sai "
                  "của chỉ số tương ứng.")


def repeat_tolerance_value(values: list[float]) -> tuple[float, float]:
    """(s, dung sai) từ K ≥ 2 giá trị của một chỉ số: s là độ lệch chuẩn mẫu, dung sai = 3·√2·s làm tròn lên tới 0,001."""
    s = statistics.stdev(values)
    return s, math.ceil(round(REPEAT_SIGMAS * math.sqrt(2) * s * 1000, 9)) / 1000


def reproduce_verdict(diffs: dict[str, float | None], *, gpu_run: bool,
                      tol_doc: dict[str, Any] | None) -> tuple[str, dict[str, Any]]:
    """Phán quyết của một lần tái lập và dung sai đã dùng.

    - ``trung_khop``: mọi hiệu ≤ 1e-9 (CPU, P-04 mục 4.4).
    - Run gốc huấn luyện trên GPU và có dung sai đo được (``tol_doc``, cùng phương pháp): ``trong_dung_sai`` khi
      **từng** hiệu ≤ dung sai của chỉ số đó.
    - Không có dung sai đo được: ``trong_dung_sai`` khi mọi hiệu ≤ 0,005 (như trước).
    - Còn lại ``khac``."""
    tolerance: dict[str, Any] = {"exact": REPRODUCE_EXACT}
    if gpu_run and tol_doc:
        tolerance.update({"per_metric": {k: tol_doc["tolerance"][k] for k in STATEMENT_KEYS},
                          "source": f"results/{GPU_TOLERANCE_FILE}", "measured_on": tol_doc.get("run_id"),
                          "k": tol_doc.get("k"), "rule": tol_doc.get("rule")})
    else:
        tolerance["fixed"] = RELOAD_F1_TOL_GPU
    if any(diffs.get(k) is None for k in STATEMENT_KEYS):
        return "khac", tolerance
    worst = max(diffs[k] for k in STATEMENT_KEYS)
    if worst <= REPRODUCE_EXACT:
        return "trung_khop", tolerance
    if "per_metric" in tolerance:
        ok = all(diffs[k] <= tolerance["per_metric"][k] for k in STATEMENT_KEYS)
    else:
        ok = worst <= RELOAD_F1_TOL_GPU
    return ("trong_dung_sai" if ok else "khac"), tolerance


def load_gpu_tolerance(ctx: Ctx, method: str) -> dict[str, Any] | None:
    """Dung sai đo được (``results/tolerance-gpu.json``) nếu có và đo trên cùng phương pháp."""
    path = ctx.results / GPU_TOLERANCE_FILE
    if not path.exists():
        return None
    doc = json.loads(path.read_text(encoding="utf-8"))
    return doc if doc.get("method") == method and doc.get("tolerance") else None


def _reproduce_setup(ctx: Ctx, run_id: str) -> tuple[dict[str, str], str, dict[str, Any], str, dict[str, Any],
                                                      dict[str, Any]]:
    """Phần chung của ``--reproduce`` và ``--repeats``: dòng val của registry, cấu hình dựng lại, preflight, dữ liệu.
    Trả về (dòng registry, phương pháp, cấu hình, nguồn cấu hình, preflight chính thức, preflight lần này)."""
    import torch

    from sbpvd.eval import registry as R

    rows = R.find(R.read(ctx.registry), run_id=run_id, split="val")
    if not rows:
        raise RunFullError(f"{_rel(ctx.registry)} không có dòng val của {run_id}")
    row = rows[0]
    method = row.get("method", "")
    if method not in LEARNED + RQ3_METHODS:
        raise RunFullError(f"{run_id} là {method or '?'}: chỉ tái lập được run học ({', '.join(LEARNED + RQ3_METHODS)})")
    cfg, source = config_for_row(ctx, method, row)
    marker = ctx.results / "steps" / "preflight.json"
    official = json.loads(marker.read_text(encoding="utf-8")) if marker.exists() else {}
    # lưới không ảnh hưởng việc tái lập; lấy đúng lưới của lần chạy chính thức để preflight không chặn
    ctx.grid = official.get("grid", ctx.grid)
    official_threads = official.get("torch_threads")
    info = preflight(ctx)
    if official_threads and int(official_threads) != torch.get_num_threads():
        # Trên CPU, kết quả chỉ trùng khớp khi cùng số luồng (và cùng loại CPU). Bước dự đoán val luôn chạy trên CPU,
        # nên kể cả khi huấn luyện trên GPU cũng dùng lại số luồng của lần chạy chính thức; người tái lập không phải
        # đặt tay OMP_NUM_THREADS
        ctx.log(f"[I-04] đặt số luồng CPU = {official_threads} như lần chạy chính thức (máy này mặc định "
                f"{torch.get_num_threads()})")
        torch.set_num_threads(int(official_threads))
    load_data(ctx)
    for key, have in (("manifest_hash", ctx.manifest_hash), ("vocab_hash", ctx.vocabs.hash)):
        if row.get(key) and row[key] != have:
            raise RunFullError(f"{key} của {run_id} là {row[key]}, dữ liệu hiện tại cho {have}: không cùng data-v1")
    return row, method, cfg, source, official, info


def _retrain_and_score(ctx: Ctx, sub: Path, cfg: dict[str, Any], name: str, method: str,
                       label: str) -> tuple[dict[str, Any], dict[str, float]]:
    """Huấn luyện (hoặc chạy tiếp, hoặc bỏ qua nếu đã xong) run ``sub/name``, dự đoán val trên CPU; trả về (summary,
    P/R/F1 mức câu lệnh)."""
    from sbpvd.eval import metrics as E
    from sbpvd.train import predict as P
    from sbpvd.train import train as TR

    summary = train_one(replace(ctx, runs=sub), cfg, name, label, method=method)
    run_dir = sub / name
    pred, _ = P.predict_file(run_dir / "checkpoint.pt", ctx.splits / "val.jsonl", run_dir / "predictions" / "val.jsonl",
                             device="cpu")
    metrics, _ = E.evaluate(E.read_jsonl(pred), TR.read_graphs(ctx.splits / "val.jsonl"), split="val",
                            threshold_contract=summary["threshold_contract"])
    st = metrics["statement"]
    return summary, {"statement_precision": st["precision"], "statement_recall": st["recall"], "statement_f1": st["f1"]}


def reproduce(ctx: Ctx, run_id: str) -> dict[str, Any]:
    """I-04: huấn luyện lại một run học (SS-GNN, B2, B3, rq3-*) của registry trong ``runs/reproduce/``, dự đoán val trên CPU
    và so P/R/F1 mức câu lệnh với dòng val của registry.

    - Không đọc tập test, không ghi registry, không đụng cấu hình final; chỉ ghi ``results/reproduce/<run_id>.json``.
    - Phán quyết theo ``reproduce_verdict``: ``trung_khop`` khi mọi hiệu ≤ 1e-9 (CPU); run gốc huấn luyện trên GPU thì
      ``trong_dung_sai`` khi từng hiệu nằm trong dung sai đo được ở ``results/tolerance-gpu.json`` (``--repeats``),
      thiếu tệp đó thì khi mọi hiệu ≤ 0,005; ngược lại ``khac``.
    - Bị ngắt thì chạy lại đúng lệnh: run tiếp tục từ ``state.pt`` như mọi run khác."""
    import torch

    from sbpvd.train import train as TR

    row, method, cfg, source, official, info = _reproduce_setup(ctx, run_id)
    sub = ctx.runs / "reproduce"
    summary, new = _retrain_and_score(ctx, sub, cfg, run_id, method, "[I-04 tái lập]")
    compare = {}
    for key in STATEMENT_KEYS:
        old = float(row[key]) if row.get(key) not in (None, "") else None
        compare[key] = {"registry": old, "reproduced": new[key],
                        "abs_diff": abs(old - new[key]) if old is not None and new[key] is not None else None}
    gpu_run = str(official.get("device", "")).startswith("cuda")
    verdict, tolerance = reproduce_verdict({k: c["abs_diff"] for k, c in compare.items()}, gpu_run=gpu_run,
                                           tol_doc=load_gpu_tolerance(ctx, method) if gpu_run else None)
    out = {"run_id": run_id, "method": method, "seed": row.get("seed"), "config_hash": row["config_hash"],
           "config_source": source, "device": ctx.device, "device_official": official.get("device"),
           "commit": TR.git_commit(), "split": "val",
           "threshold": {"registry": row.get("threshold"), "reproduced": summary["threshold"]},
           "best_epoch": summary["best_epoch"], "compare": compare, "verdict": verdict, "tolerance": tolerance,
           "torch_threads": torch.get_num_threads(), "cpu": info["cpu"], "torch_threads_official": official.get("torch_threads"),
           "cpu_official": official.get("cpu"),
           "data": info["data"], "reproduce_dir": _rel(sub / run_id)}
    path = ctx.results / "reproduce" / f"{run_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    f1 = compare["statement_f1"]
    ctx.log(f"[I-04] {run_id}: F1 val registry {f1['registry']}, chạy lại {f1['reproduced']}, "
            f"|Δ| = {f1['abs_diff']} → {verdict} ({_rel(path)})")
    return out


def repeat_runs(ctx: Ctx, run_id: str, k: int) -> dict[str, Any]:
    """I-04, đo dung sai GPU: chạy lặp ``k`` lần đúng cấu hình của một run học trong ``runs/reproduce-lap/<run_id>-r<i>/``,
    dự đoán val trên CPU, rồi ghi ``results/tolerance-gpu.json`` theo ``TOLERANCE_RULE``.

    Không đọc test, không ghi registry. Bị ngắt thì chạy lại đúng lệnh: lần nào xong thì bỏ qua, lần đang dở chạy tiếp
    từ ``state.pt``."""
    import torch

    from sbpvd.train import train as TR

    if k < 2:
        raise RunFullError("--repeats cần K ≥ 2 để tính độ lệch chuẩn")
    row, method, cfg, source, official, info = _reproduce_setup(ctx, run_id)
    sub = ctx.runs / "reproduce-lap"
    reps = []
    for i in range(1, k + 1):
        name = f"{run_id}-r{i}"
        summary, m = _retrain_and_score(ctx, sub, cfg, name, method, f"[I-04 chạy lặp {i}/{k}]")
        reps.append({"run": _rel(sub / name), **m, "threshold": summary["threshold"],
                     "best_epoch": summary["best_epoch"], "epochs_run": summary["epochs_run"]})
        ctx.log(f"[I-04 chạy lặp {i}/{k}] {name}: P {m['statement_precision']:.4f}, R {m['statement_recall']:.4f}, "
                f"F1 {m['statement_f1']:.4f} (val)")
    registry = {key: float(row[key]) for key in STATEMENT_KEYS}
    mean, sd, tol, side = {}, {}, {}, {}
    for key in STATEMENT_KEYS:
        values = [r[key] for r in reps]
        sd[key], tol[key] = repeat_tolerance_value(values)
        mean[key] = statistics.fmean(values)
        side[key] = {"above_registry": sum(v > registry[key] for v in values),
                     "below_registry": sum(v < registry[key] for v in values)}
    cuda = ctx.device.startswith("cuda") and torch.cuda.is_available()
    out = {"rule": TOLERANCE_RULE, "run_id": run_id, "method": method, "seed": row.get("seed"),
           "config_hash": row["config_hash"], "config_source": source, "device": ctx.device,
           "gpu": torch.cuda.get_device_name(0) if cuda else None, "device_official": official.get("device"),
           "gpu_official": (official.get("gpu") or {}).get("name"), "commit": TR.git_commit(), "split": "val", "k": k,
           "registry": registry, "repeats": reps, "mean": mean, "sd": sd, "tolerance": tol, "side": side,
           "torch_threads": torch.get_num_threads(), "torch_threads_official": official.get("torch_threads"),
           "data": info["data"]}
    path = ctx.results / GPU_TOLERANCE_FILE
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ctx.log("[I-04] dung sai đo được (" + ", ".join(f"{key.split('_')[1]} s {sd[key]:.4f} → {tol[key]:.3f}"
                                                    for key in STATEMENT_KEYS) + f"): {_rel(path)}")
    return out


# ---------------------------------------------------------------------------
# Kiểm tra kỹ thuật trên dữ liệu thật và ước tính thời gian (--check)
# ---------------------------------------------------------------------------

CHECK_POINT = {"model": {"d_h": 64, "num_layers": 2, "dropout": 0.1}, "train": {"lr": 0.002}}  # cấu hình gốc
EPOCH_SCENARIOS = (11, 30, 100)  # số epoch mỗi run: ít nhất (dừng sớm ngay), giả định [ĐX], nhiều nhất (max_epochs)
RELOAD_F1_TOL_GPU = 0.005  # [ĐX] F1 val dự đoán lại trên CPU so với F1 trong checkpoint huấn luyện trên GPU


def peak_rss_mb() -> float | None:
    """RAM đỉnh của tiến trình (MB): Windows ``peak_wset`` (psutil), Linux/macOS ``ru_maxrss``."""
    try:
        import psutil

        peak = getattr(psutil.Process().memory_info(), "peak_wset", None)
        if peak:
            return round(peak / 2**20, 1)
    except ImportError:
        pass
    try:
        import resource

        r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return round(r / 2**20 if sys.platform == "darwin" else r / 1024, 1)
    except ImportError:
        return None


def batch_seconds(ctx: Ctx, cfg: dict[str, Any], *, warmup: int | None = None, timed: int | None = None) -> float:
    """Giây trung bình cho một lô huấn luyện của ``cfg`` (dựng lô, chép sang thiết bị, forward, backward, bước tối
    ưu). Lô lớn (bài báo: 1024 đồ thị) thì đo ít lô hơn: tổng số đồ thị đo vẫn cỡ 1.300."""
    import torch
    from torch import nn

    from sbpvd.models import ssgnn as S
    from sbpvd.train import train as TR

    bs0 = cfg["train"]["batch_size"]
    timed = timed if timed is not None else max(5, min(40, 1280 // bs0))
    warmup = warmup if warmup is not None else min(5, max(2, timed // 4))
    TR.set_seed(0)
    model = S.build_model(cfg["model"], ctx.vocabs).to(ctx.device)
    model.train()
    opt = TR.make_optimizer(model.parameters(), cfg["train"])
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(10.0, device=ctx.device))
    cuda = ctx.device.startswith("cuda")
    gen = torch.Generator().manual_seed(0)
    data, bs = ctx.packed["train"], cfg["train"]["batch_size"]
    it = iter(())
    times: list[float] = []
    for k in range(warmup + timed):
        started = time.perf_counter()
        batch = next(it, None)
        if batch is None:  # dữ liệu nhỏ (mock): xáo lại và đi tiếp
            it = TR.batches(data, bs, torch.randperm(len(data), generator=gen).tolist())
            batch = next(it)
        batch = batch.to(ctx.device)
        loss, n = TR.masked_loss(model(batch), batch, loss_fn)
        if n:
            opt.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), cfg["train"]["grad_clip"])
            opt.step()
        if cuda:
            torch.cuda.synchronize()
        if k >= warmup:
            times.append(time.perf_counter() - started)
    return sum(times) / len(times)


def estimate_hours(per_epoch: dict[tuple[str, int, int], float], pe: float, load_s: float, post_s: float,
                   *, cuda: bool, methods: tuple[str, ...] = LEARNED, grids: tuple[str, ...] = ("full", "reduced"),
                   repeat: bool = True) -> dict[str, dict[str, float]]:
    """Ước tính tổng giây của mỗi lưới với từng kịch bản số epoch mỗi run.

    ``per_epoch[(phương pháp, d_h, K)]``: giây một epoch (đã gồm đánh giá val trong epoch); ``pe``: giây dự đoán + E-01
    cho một tập (val hoặc test, cùng cỡ). E4-tune: mỗi điểm của lưới một run và một lần đánh giá val; E4-main: seed 1, 2
    của mỗi phương pháp (val + test), seed 0 chỉ thêm test; trên GPU thêm một run lặp của SS-GNN."""
    out: dict[str, dict[str, float]] = {}
    for grid in grids:
        out[grid] = {}
        for epochs in EPOCH_SCENARIOS:
            total = load_s + post_s
            for method in methods:
                points = grid_points(method, grid)
                eps = [per_epoch[(method, p["model"]["d_h"], p["model"]["num_layers"])] for p in points]
                total += sum(eps) * epochs + len(points) * pe          # E4-tune
                total += 2 * (sum(eps) / len(eps)) * epochs + 5 * pe  # E4-main seed 1, 2 (+ test của seed 0)
                if repeat and cuda and method == "ssgnn":
                    total += (sum(eps) / len(eps)) * epochs + pe      # run lặp đo dung sai
            out[grid][str(epochs)] = round(total, 1)
    return out


def technical_check(ctx: Ctx) -> dict[str, Any]:
    """Kiểm tra kỹ thuật trên dữ liệu thật (không phải kết quả thí nghiệm): SS-GNN một epoch trên train và val đầy đủ
    với split manifest thật và run ID riêng; nạp lại checkpoint, dự đoán val, validator ``prediction-v1`` và E-01; đo
    thời gian một lô của mọi cấu hình trong lưới; ước tính tổng thời gian. Không đọc test, không ghi registry."""
    import torch

    from sbpvd.eval import metrics as E
    from sbpvd.eval import validate as V
    from sbpvd.train import predict as P
    from sbpvd.train import train as TR

    started = time.time()
    awake = KeepAwake(ctx.log)
    try:
        info: dict[str, Any] = {"format": "technical-check-v1", "mock": ctx.mock,
                                "note": "Kiểm tra kỹ thuật, không phải kết quả thí nghiệm: một epoch, không chọn cấu "
                                        "hình, không đọc test, không ghi registry."}
        info["preflight"] = preflight(ctx)
        cuda = ctx.device.startswith("cuda")
        if cuda:
            torch.cuda.reset_peak_memory_stats()
        t0 = time.perf_counter()
        load_data(ctx)
        info["load_seconds"] = round(time.perf_counter() - t0, 1)
        train, val = ctx.packed["train"], ctx.packed["val"]
        info["data"] = {"train_graphs": len(train), "val_graphs": len(val),
                        "packed_mb": round((train.nbytes() + val.nbytes()) / 2**20, 1), "vocab_hash": ctx.vocabs.hash}

        cfg = make_config("ssgnn", CHECK_POINT, seed=0, max_epochs=1)
        run_id = f"check-ssgnn-1ep-{TR.config_hash(cfg)[:8]}"
        run_dir = ctx.runs / run_id
        epochs: list[dict[str, Any]] = []
        ctx.log(f"[check] {run_id}: SS-GNN một epoch trên {len(train)} đồ thị train, {len(val)} đồ thị val "
                f"(kiểm tra kỹ thuật, không phải kết quả)")
        summary = TR.train_run(cfg, train, val, run_dir, split_manifest=ctx.split_of, manifest_hash=ctx.manifest_hash,
                               vocabs=ctx.vocabs, run_id=run_id, device=ctx.device, on_epoch=epochs.append,
                               log=ctx.log, overwrite=True)
        epoch_s = float(epochs[0]["seconds"])
        ctx.log(f"[check] một epoch: {fmt_seconds(epoch_s)} ({epoch_s:.1f} s, gồm đánh giá val trong epoch)")

        t0 = time.perf_counter()
        pred, count = P.predict_file(run_dir / "checkpoint.pt", ctx.splits / "val.jsonl",
                                     run_dir / "predictions" / "val.jsonl", device="cpu")
        predict_s = time.perf_counter() - t0
        pred_issues = V.validate_predictions_jsonl(pred, ctx.splits / "val.jsonl")
        t0 = time.perf_counter()
        metrics, warnings = E.evaluate(E.read_jsonl(pred), TR.read_graphs(ctx.splits / "val.jsonl"), split="val",
                                       threshold_contract=summary["threshold_contract"])
        eval_s = time.perf_counter() - t0
        metric_issues = V.validate_metrics(metrics)
        f1_ckpt, f1_pred = summary["val"]["f1"], metrics["statement"]["f1"]
        diff = abs(f1_ckpt - f1_pred) if f1_ckpt is not None and f1_pred is not None else None
        # Trên CPU: phải trùng (M-04). Trên GPU: τ là một giá trị điểm tính trên GPU, còn run_full dự đoán lại trên CPU
        # để chạy lại được; điểm lệch cỡ 1e-7 làm vài nút nằm đúng tại τ đổi phía, nên chỉ đòi lệch nhỏ.
        tol = RELOAD_F1_TOL_GPU if cuda else 1e-6
        same = (f1_ckpt is None and f1_pred is None) or (diff is not None and diff <= tol)
        (run_dir / "metrics-val.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=1) + "\n",
                                                  encoding="utf-8")
        info["run"] = {"run_id": run_id, "dir": _rel(run_dir), "config_hash": summary["config_hash"],
                       "config": CHECK_POINT, "device": ctx.device, "epoch_seconds": epoch_s,
                       "predictions": count, "predict_device": "cpu", "predict_val_seconds": round(predict_s, 1),
                       "evaluate_val_seconds": round(eval_s, 1), "prediction_issues": len(pred_issues),
                       "metrics_issues": len(metric_issues), "val_f1_checkpoint": f1_ckpt,
                       "val_f1_reloaded": f1_pred, "val_f1_abs_diff": diff, "val_f1_tolerance": tol,
                       "reload_matches_checkpoint": same, "warnings": warnings}
        if cuda:  # đo trực tiếp độ lệch điểm GPU so với CPU trên cùng checkpoint
            from sbpvd.eval.metrics import read_jsonl

            gpu_pred, _ = P.predict_file(run_dir / "checkpoint.pt", ctx.splits / "val.jsonl",
                                         run_dir / "predictions" / "val-gpu.jsonl", device=ctx.device)
            sa = [r["score"] for r in read_jsonl(pred)]
            sb = [r["score"] for r in read_jsonl(gpu_pred)]
            tau = summary["threshold"]
            info["run"]["gpu_vs_cpu"] = {
                "max_abs_diff_score": max(abs(a - b) for a, b in zip(sa, sb)),
                "flips_at_threshold": sum((a >= tau) != (b >= tau) for a, b in zip(sa, sb))}
        ctx.log(f"[check] nạp lại, dự đoán val trên CPU: {count} dòng, {predict_s:.1f} s; validator prediction-v1: "
                f"{len(pred_issues)} lỗi; E-01: {eval_s:.1f} s, validator metrics-v1: {len(metric_issues)} lỗi; "
                f"F1 val {f1_pred} so với checkpoint {f1_ckpt}: {'khớp' if same else 'KHÔNG khớp'} "
                f"(dung sai {tol})" + (f"; GPU so với CPU: {info['run']['gpu_vs_cpu']}" if cuda else ""))
        out = ctx.results / "technical-check.json"
        if pred_issues or metric_issues or not same:
            info["status"] = "không đạt"
            out.write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            raise RunFullError(f"kiểm tra kỹ thuật không đạt: xem {_rel(out)}")

        combos = sorted({(m, p["model"]["d_h"], p["model"]["num_layers"]) for m in LEARNED
                         for p in grid_points(m, "full")}
                        | {(m, p["model"]["d_h"], p["model"]["num_layers"]) for m in RQ3_METHODS
                           for p in grid_points(m, "reduced")})
        n_batches = -(-len(train) // cfg["train"]["batch_size"])
        per_batch: dict[tuple[str, int, int], float] = {}
        for k, (method, d_h, layers) in enumerate(combos, start=1):
            point = {"model": {"d_h": d_h, "num_layers": layers}, "train": {}}
            per_batch[(method, d_h, layers)] = batch_seconds(ctx, make_config(method, point))
            ctx.log(f"[check] đo lô {k}/{len(combos)}: {method} d_h={d_h} K={layers}: "
                    f"{per_batch[(method, d_h, layers)] * 1000:.0f} ms/lô")
        factor = epoch_s / (per_batch[("ssgnn", CHECK_POINT["model"]["d_h"], CHECK_POINT["model"]["num_layers"])]
                            * n_batches)  # hiệu chỉnh theo epoch đo thật
        per_epoch = {k: v * n_batches * factor for k, v in per_batch.items()}
        pe = predict_s + eval_s
        post_s = 30 * eval_s  # bước sau huấn luyện (B0, phân tích, bootstrap, mẫu lỗi): ước lượng thô
        est = estimate_hours(per_epoch, pe, info["load_seconds"], post_s, cuda=cuda)
        est_x01 = estimate_hours(per_epoch, pe, 0.0, 0.0, cuda=cuda, methods=RQ3_METHODS, grids=("reduced",),
                                 repeat=False)
        est["x01-reduced"] = est_x01["reduced"]
        info["timing"] = {"batches_per_epoch": n_batches, "calibration": round(factor, 3),
                          "ms_per_batch": {f"{m}/d_h={d}/K={k}": round(v * 1000, 1) for (m, d, k), v in per_batch.items()},
                          "epoch_seconds": {f"{m}/d_h={d}/K={k}": round(v, 1) for (m, d, k), v in per_epoch.items()},
                          "predict_eval_seconds_per_split": round(pe, 1), "post_train_seconds_rough": round(post_s, 1)}
        info["estimate_seconds"] = est
        info["estimate_note"] = (f"Mỗi run dừng sớm sau ít nhất 11 epoch (patience 10) và nhiều nhất 100; {EPOCH_SCENARIOS[1]}"
                                 " epoch là giả định [ĐX]. Ước tính tuyến tính theo thời gian một lô đo được, "
                                 "hiệu chỉnh theo epoch SS-GNN đo thật. x01-reduced: X-01 (--x01 --grid reduced), "
                                 "chạy sau E-04, chưa gồm thời gian nạp dữ liệu.")
        info["memory"] = {"peak_rss_mb": peak_rss_mb(),
                          "peak_gpu_mb": round(torch.cuda.max_memory_allocated() / 2**20, 1) if cuda else None}
        info["seconds"] = round(time.time() - started, 1)
        info["status"] = "đạt"
        out.write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        ctx.log(f"[check] RAM đỉnh {info['memory']['peak_rss_mb']} MB"
                + (f", GPU đỉnh {info['memory']['peak_gpu_mb']} MB" if cuda else ""))
        for grid, scen in est.items():
            ctx.log(f"[check] ước tính lưới {grid} trên {ctx.device}: " + "; ".join(
                f"{e} epoch/run → {fmt_seconds(s)}" for e, s in scen.items()))
        ctx.log(f"[check] XONG → {_rel(out)}")
        return info
    finally:
        awake.release()


# ---------------------------------------------------------------------------
# Điều phối
# ---------------------------------------------------------------------------

STEPS = ("preflight", "tune", "select", "main", "baselines", "repeat", "analyses", "bootstrap", "tables", "demo",
         "errors")


def run(ctx: Ctx) -> dict[str, Any]:
    started = time.time()
    awake = KeepAwake(ctx.log)
    try:
        info = preflight(ctx)
        ctx.mark("preflight", info)
        load_data(ctx)
        tuned = tune(ctx)
        ctx.mark("tune", {m: [{k: r[k] for k in ("run_id", "val_f1", "config_hash")} for r in v]
                          for m, v in tuned.items()})
        finals = select_final(ctx, tuned)
        ctx.mark("select", {m: {k: d[k] for k in ("selected_from", "val_statement_f1", "config_hash")}
                            for m, d in finals.items()})
        ctx.mark("main", main_runs(ctx))
        ctx.mark("baselines", rule_baselines(ctx))
        for name, fn in (("repeat", repeat_tolerance), ("analyses", analyses), ("bootstrap", bootstrap),
                         ("tables", tables), ("demo", demo), ("errors", error_sampling)):
            if not ctx.step_done(name):
                ctx.mark(name, {"result": fn(ctx)})
        return write_done(ctx, started)
    finally:
        awake.release()


# ---------------------------------------------------------------------------
# X-01: so lớp GNN như RQ3 của bài báo (--x01), sau khi E-04 xong
# ---------------------------------------------------------------------------

X01_STEPS = ("x01-preflight", "x01-tune", "x01-select", "x01-main", "x01-bootstrap", "x01-tables")
X01_COMPARE = ("ssgnn", "b2") + RQ3_METHODS


def x01_bootstrap(ctx: Ctx) -> list[dict[str, Any]]:
    """B2 − rq3-* (chỉ đổi lớp GNN) và SS-GNN − rq3-* (đổi cả biểu diễn lẫn lớp GNN, như Table 7 của bài báo)."""
    from sbpvd.eval import aggregate as A
    from sbpvd.eval import registry as R
    from sbpvd.eval.metrics import join, read_jsonl
    from sbpvd.train import train as TR

    graphs = TR.read_graphs(ctx.splits / "test.jsonl")
    rows = R.read(ctx.registry)
    tests = [r for r in R.find(rows, split="test") if r["method"] in X01_COMPARE and r["experiment"] in ("E4-main",
                                                                                                        "X1-main")]
    counts: dict[str, dict[str, Any]] = {}
    for row in tests:
        nodes, _ = join(read_jsonl(_abs(row["predictions_path"])), graphs)
        counts.setdefault(row["method"], {})[row["seed"]] = A.contract_counts(nodes)
    out = [r for base in ("b2", "ssgnn") for other in RQ3_METHODS if (r := _paired_bootstrap(counts, base, other))]
    for r in out:
        r["changes"] = "chỉ lớp GNN" if r["base"] == "b2" else "biểu diễn nút và lớp GNN"
    path = ctx.results / "x01" / "bootstrap.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ctx.log(f"[X-01] bootstrap: {len(out)} phép so sánh → {_rel(path)}")
    return out


def x01_tables(ctx: Ctx) -> dict[str, Any]:
    from sbpvd.eval import aggregate as A
    from sbpvd.eval import registry as R

    rows = R.read(ctx.registry)
    tests = [r for r in R.find(rows, split="test") if r["method"] in X01_COMPARE and r["experiment"] in ("E4-main",
                                                                                                        "X1-main")]
    tune_rows = R.find(rows, split="val", experiment="X1-tune")
    boot = json.loads((ctx.results / "x01" / "bootstrap.json").read_text(encoding="utf-8"))
    tune_md = "| Phương pháp | Số cấu hình đã thử | F1 val tốt nhất | Run được chọn |\n| --- | --- | --- | --- |\n"
    for m in RQ3_METHODS:
        doc = load_final(ctx, m)
        n = len({r["run_id"] for r in tune_rows if r["method"] == m})
        tune_md += f"| {A.METHOD_NAMES[m]} | {n} | {A._num(doc['val_statement_f1'])} | `{doc['selected_from']}` |\n"
    blocks = {"x01-main": A.main_table_md(tests, methods=X01_COMPARE), "x01-bootstrap": A.bootstrap_table_md(boot),
              "x01-tune": f"Lưới: **{ctx.grid}**" + (" — dữ liệu giả, chỉ để chạy thử" if ctx.mock else "")
                          + ".\n\n" + tune_md}
    tdir, fdir = ctx.results / "x01" / "tables", ctx.results / "x01" / "figures"
    tdir.mkdir(parents=True, exist_ok=True)
    fdir.mkdir(parents=True, exist_ok=True)
    for name, body in blocks.items():
        (tdir / f"{name}.md").write_text(body, encoding="utf-8")
    items = []
    for m in X01_COMPARE:
        vals = [A._f(r, "statement_f1") for r in tests if r["method"] == m]
        if vals:
            mean, sd, _ = A.mean_sd(vals)
            items.append((A.METHOD_NAMES[m], mean, sd))
    (fdir / "f1-statement.svg").write_text(
        A.bar_svg(items, title="X-01: F1 mức câu lệnh trên test (trung bình ± độ lệch chuẩn qua seed)"), encoding="utf-8")
    if boot:
        (fdir / "bootstrap.svg").write_text(A.forest_svg(boot, title="X-01: hiệu F1 mức câu lệnh, khoảng bootstrap 95%"),
                                            encoding="utf-8")
    filled = False
    if ctx.report is not None and ctx.report.exists():
        text = ctx.report.read_text(encoding="utf-8")
        for name in blocks:
            if f"<!-- AUTO:{name} -->" in text:
                text = A.replace_block(text, name, (tdir / f"{name}.md").read_text(encoding="utf-8"))
                filled = True
        ctx.report.write_text(text, encoding="utf-8", newline="\n")
    ctx.log(f"[X-01] bảng → {_rel(tdir)}, hình → {_rel(fdir)}" + (f"; đã điền {ctx.report.name}" if filled else ""))
    return {"tables": _rel(tdir), "figures": _rel(fdir), "report_filled": filled}


def run_x01(ctx: Ctx) -> dict[str, Any]:
    """X-01 sau E-04: cùng data-v1, từ vựng, khóa test, cách chọn final và seed; thêm dòng ``X1-*`` vào registry."""
    from sbpvd.eval import registry as R

    started = time.time()
    awake = KeepAwake(ctx.log)
    try:
        if not (ctx.results / "DONE.json").exists():
            raise RunFullError(f"X-01 chạy sau E-04: chưa có {_rel(ctx.results / 'DONE.json')} (chạy run_full trước)")
        for m in ("ssgnn", "b2"):
            load_final(ctx, m)
        info = preflight(ctx, step="x01-preflight")
        ctx.mark("x01-preflight", info)
        load_data(ctx)
        tuned = tune(ctx, RQ3_METHODS, experiment="X1-tune", prefix="x01-tune")
        ctx.mark("x01-tune", {m: [{k: r[k] for k in ("run_id", "val_f1", "config_hash")} for r in v]
                              for m, v in tuned.items()})
        finals = select_final(ctx, tuned)
        ctx.mark("x01-select", {m: {k: d[k] for k in ("selected_from", "val_statement_f1", "config_hash")}
                                for m, d in finals.items()})
        ctx.mark("x01-main", main_runs(ctx, RQ3_METHODS, experiment="X1-main", prefix="x01-main"))
        ctx.mark("x01-bootstrap", {"result": len(x01_bootstrap(ctx))})
        ctx.mark("x01-tables", {"result": x01_tables(ctx)})
        rows = R.read(ctx.registry)
        done = {"format": "run-full-x01-done-v1", "grid": ctx.grid, "mock": ctx.mock, "device": ctx.device,
                "data_manifest_sha256": ctx.manifest_hash, "registry": _rel(ctx.registry),
                "x01_test_rows": len(R.find(rows, split="test", experiment="X1-main")),
                "finals": {m: load_final(ctx, m)["selected_from"] for m in RQ3_METHODS},
                "compare": {"B2 − rq3-*": "chỉ đổi lớp GNN (cùng biểu diễn túi token, đồ thị, đầu phân loại)",
                            "SS-GNN − rq3-*": "đổi biểu diễn nút (Tree-LSTM + loại câu lệnh) và lớp GNN, như Table 7"},
                "steps": sorted(s for s in X01_STEPS if ctx.step_done(s)),
                "seconds_this_session": round(time.time() - started, 1)}
        path = ctx.results / "x01" / "DONE.json"
        path.write_text(json.dumps(done, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        ctx.log(f"[X-01] XONG → {_rel(path)}")
        return done
    finally:
        awake.release()


def test_experiment(method: str) -> str:
    """Thí nghiệm duy nhất được phép có dòng test của ``method`` (khóa test, P-04 mục 5.2)."""
    if method in RQ3_METHODS:
        return "X1-main"
    if method in X08_EXPERIMENT:
        return X08_EXPERIMENT[method]
    if method == X05_METHOD:
        return "X5-main"
    if method in X04_METHODS or method == X04_BASELINE:
        return "X4-main"
    if method == X09_METHOD:
        return "X9-main"
    return "E4-main"


# ---------------------------------------------------------------------------
# X-08: baseline SmartCheck như RQ2 của bài báo (--x08), sau khi E-04 xong
# ---------------------------------------------------------------------------

X08_STEPS = ("x08-main", "x08-sens", "x08-bootstrap", "x08-tables")


def _x08_sources(ctx: Ctx) -> list[tuple[Path, bool]]:
    """(thư mục dự đoán, có phải bản phụ không) của các bản SmartCheck đã chạy."""
    out = []
    for d, sens in ((ctx.x08_dir, False), (ctx.x08_sens_dir, True)):
        if d is not None and (d / "meta.json").exists() and (d / "predictions-b4.jsonl").exists():
            out.append((d, sens))
    return out


def _covered(pred_path: Path) -> set[str]:
    from sbpvd.eval.metrics import read_jsonl

    return {p["graph_id"] for p in read_jsonl(pred_path)}


def x08_eval(ctx: Ctx, src: Path, *, sens: bool) -> dict[str, Any]:
    """B4, B4e của một bản SmartCheck trên test: một lần qua khóa test, chỉ trên các đồ thị chạy được."""
    from sbpvd.eval import metrics as E
    from sbpvd.eval import registry as R
    from sbpvd.train import train as TR

    meta = json.loads((src / "meta.json").read_text(encoding="utf-8"))
    info: dict[str, Any] = {"dir": _rel(src), "version": meta.get("version")}
    for m in ("b4", "b4e"):
        method = f"{m}-npm" if sens else m
        pred_path = src / f"predictions-{m}.jsonl"
        preds = E.read_jsonl(pred_path)
        if not preds or preds[0]["method"] != m:
            raise RunFullError(f"{_rel(pred_path)}: không có dự đoán {m}")
        run_id = preds[0]["run_id"]
        rows = R.read(ctx.registry)
        if not R.find(rows, run_id=run_id, split="test"):
            R.check_test_allowed(rows, method=method, seed=None, final=True)  # công cụ cố định: luôn là final
            covered = {p["graph_id"] for p in preds}
            graphs = [g for g in TR.read_graphs(ctx.splits / "test.jsonl") if g["graph_id"] in covered]
            if len(graphs) != len(covered):
                raise RunFullError(f"{_rel(pred_path)} có đồ thị không thuộc test của data-v1")
            metrics, _ = E.evaluate(preds, graphs, split="test")
            mpath = ctx.results / "x08" / f"metrics-{method}-test.json"
            mpath.parent.mkdir(parents=True, exist_ok=True)
            mpath.write_text(json.dumps(metrics, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            note = (f"SmartCheck {meta.get('version')} ({', '.join(meta.get('methods', {}).get(m, {}).get('rules', []))}"
                    f"): chạy được {meta.get('files_ok')}/{meta.get('files')} tệp chứa hàm, {len(graphs)} đồ thị test; "
                    f"đồ thị có tệp lỗi bị loại khỏi phép so (smartcheck-protocol.md mục 5)")
            R.append(ctx.registry, registry_row({"commit": TR.git_commit(), "manifest_hash": ctx.manifest_hash,
                                                 "method": method}, metrics, split="test",
                                                experiment=X08_EXPERIMENT[method], grid=ctx.grid, final=True,
                                                metrics_path=mpath, pred_path=pred_path, gnn_type=None, note=note))
            ctx.log(f"[X-08] {method}: F1 câu lệnh {metrics['statement']['f1']} trên {len(graphs)} đồ thị → registry")
        info[method] = run_id
    return info


def _counts_on(pred_path: Path, covered: set[str], graphs: list[dict]) -> dict[tuple[str, str], tuple[int, int, int]]:
    from sbpvd.eval import aggregate as A
    from sbpvd.eval.metrics import join, read_jsonl

    preds = [p for p in read_jsonl(pred_path) if p["graph_id"] in covered]
    nodes, _ = join(preds, [g for g in graphs if g["graph_id"] in covered])
    return A.contract_counts(nodes)


def x08_bootstrap(ctx: Ctx) -> list[dict[str, Any]]:
    """SS-GNN − B4 và SS-GNN − B4e (bản chính), mọi seed của SS-GNN, chỉ trên các đồ thị B4 chạy được."""
    from sbpvd.train import train as TR

    src = ctx.x08_dir
    covered = _covered(src / "predictions-b4.jsonl")
    graphs = TR.read_graphs(ctx.splits / "test.jsonl")
    counts: dict[str, dict[str, Any]] = {"ssgnn": {}}
    for row in test_rows(ctx):
        if row["method"] == "ssgnn":
            counts["ssgnn"][row["seed"]] = _counts_on(_abs(row["predictions_path"]), covered, graphs)
    for m in ("b4", "b4e"):
        counts[m] = {"-": _counts_on(src / f"predictions-{m}.jsonl", covered, graphs)}
    out = [r for m in ("b4", "b4e") if (r := _paired_bootstrap(counts, "ssgnn", m))]
    for r in out:
        r["subset"] = f"{len(covered)} đồ thị test có tệp chứa hàm SmartCheck chạy được"
    path = ctx.results / "x08" / "bootstrap.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ctx.log(f"[X-08] bootstrap: {len(out)} phép so sánh trên {len(covered)} đồ thị → {_rel(path)}")
    return out


def x08_tables(ctx: Ctx) -> dict[str, Any]:
    from sbpvd.eval import aggregate as A
    from sbpvd.eval import metrics as E
    from sbpvd.eval import registry as R
    from sbpvd.train import train as TR

    rows = R.read(ctx.registry)
    tdir = ctx.results / "x08" / "tables"
    tdir.mkdir(parents=True, exist_ok=True)
    covered = _covered(ctx.x08_dir / "predictions-b4.jsonl")
    graphs = [g for g in TR.read_graphs(ctx.splits / "test.jsonl") if g["graph_id"] in covered]
    # SS-GNN (E4-main, đã có dự đoán test) chấm lại trên đúng tập con B4 chạy được: không phải lần chạy test mới
    sub_rows = []
    for row in test_rows(ctx):
        if row["method"] != "ssgnn":
            continue
        preds = [p for p in E.read_jsonl(_abs(row["predictions_path"])) if p["graph_id"] in covered]
        tc = float(row["threshold_contract"]) if row["threshold_contract"] else None
        m, _ = E.evaluate(preds, graphs, split="test", threshold_contract=tc)
        sub_rows.append({"method": "ssgnn", "seed": row["seed"], "run_id": row["run_id"],
                         "statement_precision": m["statement"]["precision"], "statement_recall": m["statement"]["recall"],
                         "statement_f1": m["statement"]["f1"], "statement_pr_auc": m["statement"]["pr_auc"],
                         "candidate_f1": m["statement_candidates"]["f1"], "contract_f1": m["contract"]["f1"]})
    sub_rows = [{k: ("" if v is None else str(v)) for k, v in r.items()} for r in sub_rows]
    x8 = [r for r in R.find(rows, split="test") if r["experiment"] in ("X8-main", "X8-sens")]
    main_md = (f"Tập con: **{len(graphs)}** đồ thị test có tệp chứa hàm SmartCheck (bản chính) chạy được. Hàng SS-GNN là "
               f"dự đoán test của E4-main chấm lại trên đúng tập con này (không phải lần chạy test mới). B4-npm, "
               f"B4e-npm tính trên tập con của bản npm, có thể khác.\n\n"
               + A.main_table_md(sub_rows + x8, methods=("ssgnn", "b4", "b4e", "b4-npm", "b4e-npm")))
    cov_md = ("| Phiên bản solc | Đồ thị test | Chạy được (bản chính) | Tệp chứa hàm | Tệp chạy được (bản chính) |"
              + (" Đồ thị chạy được (npm 2.0.1) |" if ctx.x08_sens_dir and (ctx.x08_sens_dir / "meta.json").exists()
                 else "") + "\n")
    sens_cov = {}
    if ctx.x08_sens_dir and (ctx.x08_sens_dir / "meta.json").exists():
        sens_cov = json.loads((ctx.x08_sens_dir / "meta.json").read_text(encoding="utf-8")).get(
            "coverage_by_solc_minor", {})
    cov_md += "| --- | --- | --- | --- | --- |" + (" --- |" if sens_cov else "") + "\n"
    meta = json.loads((ctx.x08_dir / "meta.json").read_text(encoding="utf-8"))
    pct = lambda a, b: f"{a} ({_pct(a / b)})" if b else "—"  # noqa: E731
    for minor, v in sorted(meta.get("coverage_by_solc_minor", {}).items()):
        cov_md += (f"| {minor} | {v['graphs']} | {pct(v['graphs_ok'], v['graphs'])} | {v['files']} | "
                   f"{pct(v['files_ok'], v['files'])} |")
        if sens_cov:
            s = sens_cov.get(minor, {"graphs": 0, "graphs_ok": 0})
            cov_md += f" {pct(s['graphs_ok'], s['graphs'])} |"
        cov_md += "\n"
    kind_md = "| `call_kind` | Nhãn 1 / nhãn 0 | B4: P / R / F1 | B4e: P / R / F1 |\n| --- | --- | --- | --- |\n"
    blocks_by = {}
    for r in x8:
        if r["method"] in ("b4", "b4e"):
            blocks_by[r["method"]] = json.loads(_abs(r["metrics_path"]).read_text(encoding="utf-8")).get(
                "by_call_kind", {})
    for kind in sorted(set().union(*[set(b) for b in blocks_by.values()]) if blocks_by else []):
        cells, support = [], ""
        for m in ("b4", "b4e"):
            b = blocks_by.get(m, {}).get(kind)
            if b is None:
                cells.append("—")
                continue
            support = f"{b['support_pos']} / {b['support_neg']}"
            cells.append(f"{A._num(b['precision'])} / {A._num(b['recall'])} / {A._num(b['f1'])}")
        kind_md += f"| `{kind}` | {support} | " + " | ".join(cells) + " |\n"
    boot = json.loads((ctx.results / "x08" / "bootstrap.json").read_text(encoding="utf-8"))
    blocks = {"x08-main": main_md, "x08-coverage": cov_md, "x08-callkind": kind_md,
              "x08-bootstrap": A.bootstrap_table_md(boot)}
    for name, body in blocks.items():
        (tdir / f"{name}.md").write_text(body, encoding="utf-8")
    filled = False
    if ctx.report is not None and ctx.report.exists():
        text = ctx.report.read_text(encoding="utf-8")
        for name in blocks:
            if f"<!-- AUTO:{name} -->" in text:
                text = A.replace_block(text, name, (tdir / f"{name}.md").read_text(encoding="utf-8"))
                filled = True
        ctx.report.write_text(text, encoding="utf-8", newline="\n")
    ctx.log(f"[X-08] bảng → {_rel(tdir)}" + (f"; đã điền {ctx.report.name}" if filled else ""))
    return {"tables": _rel(tdir), "report_filled": filled}


def run_x08(ctx: Ctx) -> dict[str, Any]:
    """X-08 sau E-04: chấm điểm SmartCheck trên test (một lần mỗi phương pháp), bootstrap, bảng. Không huấn luyện."""
    from sbpvd.eval import registry as R

    started = time.time()
    if not (ctx.results / "DONE.json").exists():
        raise RunFullError(f"X-08 chạy sau E-04: chưa có {_rel(ctx.results / 'DONE.json')} (chạy run_full trước)")
    sources = _x08_sources(ctx)
    if not sources or sources[0][1]:
        raise RunFullError(f"chưa có dự đoán SmartCheck bản chính ở {_rel(ctx.x08_dir) if ctx.x08_dir else '?'} "
                           f"(chạy python -m sbpvd.eval.smartcheck_baseline trước)")
    from sbpvd.data.dedup_split import verify_lock

    if not ctx.lock.exists():
        raise RunFullError(f"thiếu tệp khóa dữ liệu {_rel(ctx.lock)}")
    problems = verify_lock(json.loads(ctx.lock.read_text(encoding="utf-8")), ctx.splits)
    if problems:
        raise RunFullError(f"{_rel(ctx.splits)} không khớp {ctx.lock.name}: " + "; ".join(problems[:5]))
    ctx.manifest_hash = sha256_file(ctx.splits / "manifest.json")
    if not ctx.step_done("x08-main"):
        ctx.mark("x08-main", x08_eval(ctx, sources[0][0], sens=False))
    if len(sources) > 1 and not ctx.step_done("x08-sens"):
        ctx.mark("x08-sens", x08_eval(ctx, sources[1][0], sens=True))
    ctx.mark("x08-bootstrap", {"result": len(x08_bootstrap(ctx))})
    ctx.mark("x08-tables", {"result": x08_tables(ctx)})
    rows = R.read(ctx.registry)
    meta = json.loads((ctx.x08_dir / "meta.json").read_text(encoding="utf-8"))
    done = {"format": "run-full-x08-done-v1", "mock": ctx.mock, "data_manifest_sha256": ctx.manifest_hash,
            "registry": _rel(ctx.registry),
            "x08_test_rows": len([r for r in R.find(rows, split="test") if r["experiment"] in ("X8-main", "X8-sens")]),
            "smartcheck": {"version": meta.get("version"), "java": meta.get("java"),
                           "rules_sha256": meta.get("rules_sha256"), "files": meta.get("files"),
                           "files_ok": meta.get("files_ok")},
            "sens": bool(len(sources) > 1), "steps": sorted(s for s in X08_STEPS if ctx.step_done(s)),
            "seconds_this_session": round(time.time() - started, 1)}
    path = ctx.results / "x08" / "DONE.json"
    path.write_text(json.dumps(done, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ctx.log(f"[X-08] XONG → {_rel(path)}")
    return done


# ---------------------------------------------------------------------------
# X-09: gộp ba mô hình SS-GNN (--x09), sau khi E-04 xong (ensemble-protocol.md)
# ---------------------------------------------------------------------------

X09_STEPS = ("x09-define", "x09-val", "x09-test", "x09-compare", "x09-tables")
X09_RULE = ("«Gộp giúp» khi (a) khoảng bootstrap 95% của hiệu F1 câu lệnh (bộ gộp − SS-GNN đơn) nằm hẳn trên 0 và (b) "
            "hiệu dương so với cả 3 seed; «gộp làm giảm» khi điều ngược lại đúng cho cả (a) và (b); còn lại: «chưa "
            "thấy khác biệt rõ» (ensemble-protocol.md mục 6, chốt trước khi chạy)")


def x09_members(ctx: Ctx) -> list[dict[str, str]]:
    """Ba dòng test SS-GNN của E4-main, theo seed (chỉ đọc registry, không đọc tập test)."""
    rows = sorted((r for r in test_rows(ctx) if r["method"] == "ssgnn"), key=lambda r: int(r["seed"]))
    if [r["seed"] for r in rows] != [str(s) for s in SEEDS]:
        raise RunFullError(f"X-09 cần đủ SS-GNN seed {SEEDS} của E4-main, đang có {[r['seed'] for r in rows]}")
    return rows


def x09_define(ctx: Ctx) -> dict[str, Any]:
    """Định nghĩa bộ gộp, ghi ra trước khi đọc test: thành viên, τ_i, luật (mục 2, 3 của đặc tả)."""
    from sbpvd.eval import ensemble as N

    doc = N.definition([{"run_id": r["run_id"], "seed": int(r["seed"]), "checkpoint_path": r["checkpoint_path"],
                         "checkpoint_sha256": r["checkpoint_sha256"], "threshold": float(r["threshold"])}
                        for r in x09_members(ctx)])
    doc["config_hash"] = N.definition_hash(doc)
    doc["run_id"] = f"x09-{X09_METHOD}-{doc['config_hash'][:8]}"
    return doc


def _x09_member_preds(ctx: Ctx, doc: dict[str, Any], split: str) -> list[Path]:
    """Tệp dự đoán đã có của từng thành viên trên ``split``, đúng sha256 ghi trong registry."""
    from sbpvd.eval import registry as R

    rows, out = R.read(ctx.registry), []
    for m in doc["members"]:
        found = R.find(rows, run_id=m["run_id"], split=split)
        if not found:
            raise RunFullError(f"registry chưa có dòng {split} của {m['run_id']}")
        path = _abs(found[0]["predictions_path"])
        if not path.exists() or sha256_file(path) != found[0]["predictions_sha256"]:
            raise RunFullError(f"{found[0]['predictions_path']}: thiếu hoặc khác sha256 trong registry")
        out.append(path)
    return out


def x09_eval(ctx: Ctx, doc: dict[str, Any], split: str) -> dict[str, Any]:
    """Gộp dự đoán có sẵn của ba mô hình trên ``split``, tính chỉ số, ghi một dòng registry. Với val: chọn luôn τ_c."""
    from sbpvd.eval import ensemble as N
    from sbpvd.eval import metrics as E
    from sbpvd.eval import registry as R
    from sbpvd.train import train as TR

    rows = R.read(ctx.registry)
    found = R.find(rows, run_id=doc["run_id"], split=split)
    if found:
        return doc
    if split == "test":  # khóa test: kiểm tra TRƯỚC khi đọc dự đoán và nhãn của test
        if doc.get("threshold_contract") is None:
            raise RunFullError("X-09: chưa chọn τ_c trên validation")
        R.check_test_allowed(rows, method=X09_METHOD, seed=0, final=True, config_hash=doc["config_hash"],
                             final_config_hash=x09_define(ctx)["config_hash"])
    pred_path = ctx.runs / doc["run_id"] / "predictions" / f"{split}.jsonl"
    N.combine_files(_x09_member_preds(ctx, doc, split), pred_path, run_id=doc["run_id"])
    graphs, preds = TR.read_graphs(ctx.splits / f"{split}.jsonl"), E.read_jsonl(pred_path)
    if split == "val":
        nodes, _ = E.join(preds, graphs)
        gold: dict[tuple[str, str], int] = {}
        top: dict[tuple[str, str], float] = {}
        for n in nodes:
            gold[n.contract] = max(gold.get(n.contract, 0), int(n.label))
            top[n.contract] = max(top.get(n.contract, 0.0), n.score)
        keys = sorted(gold)
        doc = {**doc, "threshold_contract": E.best_threshold([gold[k] for k in keys], [top[k] for k in keys])[0]}
    metrics, _ = E.evaluate(preds, graphs, split=split, threshold_contract=doc["threshold_contract"])
    mpath = ctx.results / "x09" / f"metrics-{split}.json"
    mpath.parent.mkdir(parents=True, exist_ok=True)
    mpath.write_text(json.dumps(metrics, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    first = x09_members(ctx)[0]
    note = ("gộp đa số 2/3 của " + ", ".join(m["run_id"] for m in doc["members"])
            + "; không huấn luyện; seed 0 chỉ là quy ước; so sánh bổ sung (ensemble-protocol.md)")
    R.append(ctx.registry, registry_row(
        {"commit": TR.git_commit(), "config_hash": doc["config_hash"], "manifest_hash": first["manifest_hash"],
         "vocab_hash": first["vocab_hash"], "method": X09_METHOD, "architecture": first["architecture"]},
        metrics, split=split, experiment="X9-main", grid=ctx.grid, final=True, metrics_path=mpath, pred_path=pred_path,
        gnn_type=first["gnn_type"] or None, note=note))
    st = metrics["statement"]
    ctx.log(f"[X-09] {split}: {st['tp'] + st['fp']} cảnh báo, P {st['precision']}, R {st['recall']}, F1 {st['f1']} "
            f"→ registry")
    return doc


def x09_verdict(boot: dict[str, Any] | None, per_seed: dict[str, float | None]) -> str:
    """Luật kết luận của ensemble-protocol.md mục 6 (chốt trước khi chạy)."""
    diffs = list(per_seed.values())
    if boot is None or len(diffs) != len(SEEDS) or any(d is None for d in diffs):
        return "chưa đủ dữ liệu"
    if boot["low"] > 0 and all(d > 0 for d in diffs):
        return "gộp giúp"
    if boot["high"] < 0 and all(d < 0 for d in diffs):
        return "gộp làm giảm"
    return "chưa thấy khác biệt rõ"


def x09_compare(ctx: Ctx, doc: dict[str, Any]) -> dict[str, Any]:
    """Hiệu bộ gộp − SS-GNN đơn trên cùng test: bootstrap theo hợp đồng, hiệu từng seed, luật kết luận; số cảnh báo
    đúng, nhầm, bỏ sót của từng mô hình và của bộ gộp trên val và test (chỉ mô tả)."""
    from sbpvd.eval import aggregate as A
    from sbpvd.eval import registry as R
    from sbpvd.eval.metrics import join, read_jsonl
    from sbpvd.train import train as TR

    rows = R.read(ctx.registry)
    graphs = TR.read_graphs(ctx.splits / "test.jsonl")
    counts = lambda row: A.contract_counts(join(read_jsonl(_abs(row["predictions_path"])), graphs)[0])  # noqa: E731
    ens = R.find(rows, run_id=doc["run_id"], split="test")[0]
    ens_counts, members = counts(ens), x09_members(ctx)
    boot = _paired_bootstrap({X09_METHOD: {r["seed"]: ens_counts for r in members},
                              "ssgnn": {r["seed"]: counts(r) for r in members}}, X09_METHOD, "ssgnn")
    cols = ("statement_f1", "statement_precision", "statement_recall", "statement_pr_auc", "candidate_f1", "contract_f1")
    diff = {c: {r["seed"]: (float(ens[c]) - float(r[c]) if ens[c] and r[c] else None) for r in members} for c in cols}
    table: dict[str, list[dict[str, Any]]] = {}
    for split in ("val", "test"):
        for run_id, name in [(r["run_id"], f"SS-GNN seed {r['seed']}") for r in members] + [(doc["run_id"], "Gộp 2/3")]:
            row = R.find(rows, run_id=run_id, split=split)[0]
            st = json.loads(_abs(row["metrics_path"]).read_text(encoding="utf-8"))["statement"]
            table.setdefault(split, []).append({"name": name, "run_id": run_id, "alerts": st["tp"] + st["fp"],
                                                **{k: st[k] for k in ("tp", "fp", "fn", "precision", "recall", "f1")}})
    out = {"base": f"{X09_METHOD} (X9-main)", "other": "ssgnn (E4-main)", "bootstrap": boot,
           "per_seed_f1_diff": diff.pop("statement_f1"), "rule": X09_RULE, "secondary_diff_by_seed": diff,
           "counts": table}
    out["verdict"] = x09_verdict(boot, out["per_seed_f1_diff"])
    path = ctx.results / "x09" / "compare.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ctx.log(f"[X-09] so với SS-GNN đơn: {out['verdict']} → {_rel(path)}")
    return out


def x09_tables(ctx: Ctx, doc: dict[str, Any], cmp_: dict[str, Any]) -> dict[str, Any]:
    from sbpvd.eval import aggregate as A
    from sbpvd.eval import registry as R

    tests = [r for r in R.find(R.read(ctx.registry), split="test")
             if (r["method"], r["experiment"]) in (("ssgnn", "E4-main"), (X09_METHOD, "X9-main"))]
    boot = [cmp_["bootstrap"]] if cmp_["bootstrap"] else []
    seeds = sorted(cmp_["per_seed_f1_diff"])
    verdict_md = ("| So với seed | " + " | ".join(seeds) + " |\n| --- |" + " --- |" * len(seeds) + "\n"
                  "| Hiệu F1 câu lệnh (gộp − đơn) | "
                  + " | ".join(A._num(cmp_["per_seed_f1_diff"][s]) for s in seeds) + " |\n\n"
                  + f"**Kết luận theo luật chốt trước: {cmp_['verdict']}.** {cmp_['rule']}.\n")
    counts_md = ("| Tập | Mô hình | Cảnh báo | Đúng | Nhầm | Bỏ sót | Precision | Recall | F1 |\n"
                 "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n")
    for split, rows in cmp_["counts"].items():
        for r in rows:
            counts_md += (f"| {split} | {r['name']} | {r['alerts']} | {r['tp']} | {r['fp']} | {r['fn']} | "
                          f"{A._num(r['precision'])} | {A._num(r['recall'])} | {A._num(r['f1'])} |\n")
    blocks = {"x09-main": A.main_table_md(tests, methods=("ssgnn", X09_METHOD)), "x09-bootstrap": A.bootstrap_table_md(boot),
              "x09-verdict": verdict_md, "x09-counts": counts_md}
    tdir = ctx.results / "x09" / "tables"
    tdir.mkdir(parents=True, exist_ok=True)
    for name, body in blocks.items():
        (tdir / f"{name}.md").write_text(body, encoding="utf-8")
    filled = False
    if ctx.report is not None and ctx.report.exists():
        text = ctx.report.read_text(encoding="utf-8")
        for name in blocks:
            if f"<!-- AUTO:{name} -->" in text:
                text = A.replace_block(text, name, (tdir / f"{name}.md").read_text(encoding="utf-8"))
                filled = True
        ctx.report.write_text(text, encoding="utf-8", newline="\n")
    ctx.log(f"[X-09] bảng → {_rel(tdir)}" + (f"; đã điền {ctx.report.name}" if filled else ""))
    return {"tables": _rel(tdir), "report_filled": filled}


def run_x09(ctx: Ctx) -> dict[str, Any]:
    """X-09 sau E-04: gộp dự đoán có sẵn của ba mô hình SS-GNN, chấm trên test một lần. Không huấn luyện."""
    from sbpvd.data.dedup_split import verify_lock
    from sbpvd.eval import registry as R

    started = time.time()
    if not (ctx.results / "DONE.json").exists():
        raise RunFullError(f"X-09 chạy sau E-04: chưa có {_rel(ctx.results / 'DONE.json')} (chạy run_full trước)")
    if not ctx.lock.exists():
        raise RunFullError(f"thiếu tệp khóa dữ liệu {_rel(ctx.lock)}")
    problems = verify_lock(json.loads(ctx.lock.read_text(encoding="utf-8")), ctx.splits)
    if problems:
        raise RunFullError(f"{_rel(ctx.splits)} không khớp {ctx.lock.name}: " + "; ".join(problems[:5]))
    ctx.manifest_hash = sha256_file(ctx.splits / "manifest.json")
    dpath = ctx.results / "x09" / "ensemble.json"
    dpath.parent.mkdir(parents=True, exist_ok=True)
    doc = x09_define(ctx)
    if dpath.exists():
        old = json.loads(dpath.read_text(encoding="utf-8"))
        if old["config_hash"] != doc["config_hash"]:
            raise RunFullError(f"{_rel(dpath)} là của bộ gộp khác ({old['run_id']}, registry cho {doc['run_id']})")
        doc = old
    ctx.mark("x09-define", {"run_id": doc["run_id"], "config_hash": doc["config_hash"]})
    doc = x09_eval(ctx, doc, "val")
    dpath.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ctx.mark("x09-val", {"threshold_contract": doc["threshold_contract"]})
    x09_eval(ctx, doc, "test")
    ctx.mark("x09-test", {"run_id": doc["run_id"]})
    cmp_ = x09_compare(ctx, doc)
    ctx.mark("x09-compare", {"verdict": cmp_["verdict"]})
    ctx.mark("x09-tables", {"result": x09_tables(ctx, doc, cmp_)})
    done = {"format": "run-full-x09-done-v1", "mock": ctx.mock, "data_manifest_sha256": ctx.manifest_hash,
            "registry": _rel(ctx.registry), "run_id": doc["run_id"], "members": [m["run_id"] for m in doc["members"]],
            "x09_test_rows": len(R.find(R.read(ctx.registry), split="test", experiment="X9-main")),
            "verdict": cmp_["verdict"], "steps": sorted(s for s in X09_STEPS if ctx.step_done(s)),
            "seconds_this_session": round(time.time() - started, 1)}
    path = ctx.results / "x09" / "DONE.json"
    path.write_text(json.dumps(done, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ctx.log(f"[X-09] XONG → {_rel(path)}")
    return done


# ---------------------------------------------------------------------------
# X-05: cạnh def-use (--x05), sau khi E-04 xong (def-use-spec.md mục 8)
# ---------------------------------------------------------------------------

X05_STEPS = ("x05-preflight", "x05-vocab", "x05-tune", "x05-select", "x05-main", "x05-compare", "x05-tables")
X05_BASE = ("ssgnn", "E4-main")
X05_RULE = ("«Cạnh def-use giúp» khi (a) khoảng bootstrap 95% của hiệu F1 câu lệnh (ssgnn-du − SS-GNN) nằm hẳn trên 0 "
            "và (b) hiệu dương ở cả 3 seed; «làm giảm» khi điều ngược lại đúng cho cả (a) và (b); còn lại: «chưa thấy "
            "khác biệt rõ» (def-use-spec.md mục 8.3, chốt trước khi chạy)")


def x05_ctx(ctx: Ctx) -> Ctx:
    """Ngữ cảnh của X-05: cùng registry, thư mục run, cấu hình final và từ vựng; đọc ``splits-v2`` với khóa riêng."""
    if ctx.x05_splits is None or ctx.x05_lock is None:
        raise RunFullError("X-05 cần --x05-splits và --x05-lock")
    return replace(ctx, splits=ctx.x05_splits, lock=ctx.x05_lock, split_of={}, manifest_hash="", vocabs=None,
                   packed={})


def x05_vocab(ctx: Ctx) -> dict[str, Any]:
    """Từ vựng dựng lại từ train của ``splits-v2`` phải trùng từ vựng của E-04 (def-use-spec.md mục 8.2): token của nút
    không đổi, nên ``ssgnn-du`` và SS-GNN dùng cùng một từ vựng."""
    from sbpvd.features.vocab import Vocabs, build_vocabs
    from sbpvd.train import train as TR
    from sbpvd.train.packed import iter_jsonl

    path = ctx.results / "vocab.json"
    if not path.exists():
        raise RunFullError(f"thiếu {_rel(path)} của E-04")
    old = Vocabs.load(path)
    split_of, _ = TR.load_split_manifest(ctx.splits / "manifest.json")
    new = build_vocabs(TR.checked_graphs(iter_jsonl(ctx.splits / "train.jsonl"), "train", split_of), split="train")
    if new.hash != old.hash:
        raise RunFullError(f"từ vựng dựng lại từ {_rel(ctx.splits / 'train.jsonl')} có hash {new.hash}, khác từ vựng "
                           f"E-04 {old.hash}: splits-v2 không cùng nội dung nút với data-v1")
    ctx.log(f"[X-05] từ vựng dựng lại từ splits-v2 trùng từ vựng E-04 ({old.hash})")
    return {"vocab_hash": old.hash, "rebuilt_from": _rel(ctx.splits / "train.jsonl"), "same_as": _rel(path)}


def _x05_tests(ctx: Ctx) -> list[dict[str, str]]:
    from sbpvd.eval import registry as R

    return [r for r in R.find(R.read(ctx.registry), split="test")
            if (r["method"], r["experiment"]) in (X05_BASE, (X05_METHOD, "X5-main"))]


def _f1(tp: int, fp: int, fn: int) -> float | None:
    return 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None


def x05_verdict(boot: dict[str, Any] | None, per_seed: dict[str, float | None]) -> str:
    """Luật kết luận của def-use-spec.md mục 8.3 (chốt trước khi chạy)."""
    diffs = list(per_seed.values())
    if boot is None or len(diffs) != len(SEEDS) or any(d is None for d in diffs):
        return "chưa đủ dữ liệu"
    if boot["low"] > 0 and all(d > 0 for d in diffs):
        return "cạnh def-use giúp"
    if boot["high"] < 0 and all(d < 0 for d in diffs):
        return "cạnh def-use làm giảm"
    return "chưa thấy khác biệt rõ"


def x05_compare(ctx: Ctx) -> dict[str, Any]:
    """Hiệu ``ssgnn-du − SS-GNN`` trên cùng tập test: bootstrap ghép cặp theo seed (P-04 mục 7.4), hiệu từng seed, luật
    kết luận; phân tích phụ (chỉ mô tả): hiệu theo nhóm đồ thị có D' rỗng và khác rỗng, các chỉ số khác của registry."""
    from sbpvd.eval import aggregate as A
    from sbpvd.eval.metrics import join, read_jsonl
    from sbpvd.graph.defuse import extra_data_edges
    from sbpvd.train import train as TR

    graphs = TR.read_graphs(ctx.splits / "test.jsonl")  # graph-v2: nhãn và nút trùng data-v1 (đã đối chiếu)
    with_extra = {g["graph_id"] for g in graphs if extra_data_edges(g)}
    tests = _x05_tests(ctx)
    counts: dict[str, dict[str, Any]] = {}
    groups: dict[str, dict[str, dict[str, float | None]]] = {}
    for row in tests:
        nodes, _ = join(read_jsonl(_abs(row["predictions_path"])), graphs)
        counts.setdefault(row["method"], {})[row["seed"]] = A.contract_counts(nodes)
        for name, keep in (("D' khác rỗng", lambda n: n.graph_id in with_extra),
                           ("D' rỗng", lambda n: n.graph_id not in with_extra)):
            sel = [n for n in nodes if keep(n)]
            tp = sum(1 for n in sel if n.pred and n.label == 1)
            fp = sum(1 for n in sel if n.pred and n.label == 0)
            fn = sum(1 for n in sel if not n.pred and n.label == 1)
            groups.setdefault(name, {}).setdefault(row["method"], {})[row["seed"]] = _f1(tp, fp, fn)
    boot = _paired_bootstrap(counts, X05_METHOD, "ssgnn")
    by = {(r["method"], r["seed"]): r for r in tests}

    def diff(col: str, seed: str) -> float | None:
        a, b = by.get((X05_METHOD, seed)), by.get(("ssgnn", seed))
        if a is None or b is None or a[col] in ("", None) or b[col] in ("", None):
            return None
        return float(a[col]) - float(b[col])

    seeds = [str(s) for s in SEEDS]
    per_seed = {s: diff("statement_f1", s) for s in seeds}
    secondary = {col: {s: diff(col, s) for s in seeds}
                 for col in ("statement_precision", "statement_recall", "statement_pr_auc", "candidate_f1", "contract_f1")}
    group_diff = {}
    for name, per in groups.items():
        vals = {s: (per.get(X05_METHOD, {}).get(s), per.get("ssgnn", {}).get(s)) for s in seeds}
        group_diff[name] = {s: (a - b if a is not None and b is not None else None) for s, (a, b) in vals.items()}
    out = {"base": "ssgnn (E4-main)", "other": f"{X05_METHOD} (X5-main)", "bootstrap": boot, "per_seed_f1_diff": per_seed,
           "rule": X05_RULE, "verdict": x05_verdict(boot, per_seed),
           "secondary": {"note": "chỉ mô tả, không dùng để kết luận (mục 8.3)", "diff_by_seed": secondary,
                         "groups": {"graphs_with_extra_edges": len(with_extra), "graphs": len(graphs),
                                    "f1_diff_by_seed": group_diff}}}
    path = ctx.results / "x05" / "compare.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ctx.log(f"[X-05] so sánh với SS-GNN: {out['verdict']} → {_rel(path)}")
    return out


def x05_tables(ctx: Ctx) -> dict[str, Any]:
    from sbpvd.eval import aggregate as A
    from sbpvd.eval import registry as R

    rows = R.read(ctx.registry)
    tests = _x05_tests(ctx)
    cmp_ = json.loads((ctx.results / "x05" / "compare.json").read_text(encoding="utf-8"))
    boot = [cmp_["bootstrap"]] if cmp_["bootstrap"] else []
    doc = load_final(ctx, X05_METHOD)
    n = len({r["run_id"] for r in R.find(rows, split="val", experiment="X5-tune") if r["method"] == X05_METHOD})
    tune_md = (f"Lưới: **{ctx.grid}**" + (" — dữ liệu giả, chỉ để chạy thử" if ctx.mock else "") + ".\n\n"
               "| Phương pháp | Số cấu hình đã thử | F1 val tốt nhất | Run được chọn |\n| --- | --- | --- | --- |\n"
               f"| {A.METHOD_NAMES[X05_METHOD]} | {n} | {A._num(doc['val_statement_f1'])} | `{doc['selected_from']}` |\n")
    seeds = sorted(cmp_["per_seed_f1_diff"])
    verdict_md = ("| Seed | " + " | ".join(seeds) + " |\n| --- |" + " --- |" * len(seeds) + "\n"
                  "| Hiệu F1 câu lệnh (ssgnn-du − SS-GNN) | "
                  + " | ".join(A._num(cmp_["per_seed_f1_diff"][s]) for s in seeds) + " |\n\n"
                  + (f"Khoảng bootstrap 95% (gộp {boot[0]['seeds']} seed): [{A._num(boot[0]['low'])}; "
                     f"{A._num(boot[0]['high'])}], trung bình {A._num(boot[0]['mean'])}.\n\n" if boot else "")
                  + f"**Kết luận theo luật chốt trước: {cmp_['verdict']}.** {cmp_['rule']}.\n")
    g = cmp_["secondary"]["groups"]
    groups_md = (f"Chỉ mô tả, không dùng để kết luận. {g['graphs_with_extra_edges']}/{g['graphs']} đồ thị test có ít "
                 f"nhất một cạnh D'.\n\n| Nhóm đồ thị | " + " | ".join(f"seed {s}" for s in seeds) + " |\n| --- |"
                 + " --- |" * len(seeds) + "\n")
    for name, per in g["f1_diff_by_seed"].items():
        groups_md += f"| {name} | " + " | ".join(A._num(per.get(s)) for s in seeds) + " |\n"
    blocks = {"x05-main": A.main_table_md(tests, methods=("ssgnn", X05_METHOD)), "x05-bootstrap": A.bootstrap_table_md(boot),
              "x05-verdict": verdict_md, "x05-groups": groups_md, "x05-tune": tune_md}
    tdir, fdir = ctx.results / "x05" / "tables", ctx.results / "x05" / "figures"
    tdir.mkdir(parents=True, exist_ok=True)
    fdir.mkdir(parents=True, exist_ok=True)
    for name, body in blocks.items():
        (tdir / f"{name}.md").write_text(body, encoding="utf-8")
    if boot:
        (fdir / "bootstrap.svg").write_text(A.forest_svg(boot, title="X-05: hiệu F1 mức câu lệnh, khoảng bootstrap 95%"),
                                            encoding="utf-8")
    filled = False
    if ctx.report is not None and ctx.report.exists():
        text = ctx.report.read_text(encoding="utf-8")
        for name in blocks:
            if f"<!-- AUTO:{name} -->" in text:
                text = A.replace_block(text, name, (tdir / f"{name}.md").read_text(encoding="utf-8"))
                filled = True
        ctx.report.write_text(text, encoding="utf-8", newline="\n")
    ctx.log(f"[X-05] bảng → {_rel(tdir)}" + (f"; đã điền {ctx.report.name}" if filled else ""))
    return {"tables": _rel(tdir), "figures": _rel(fdir), "report_filled": filled}


def run_x05(ctx: Ctx) -> dict[str, Any]:
    """X-05 sau E-04: ``ssgnn-du`` trên ``splits-v2``, cùng registry, khóa test, cách chọn final và seed với E-04."""
    from sbpvd.eval import registry as R

    started = time.time()
    if not ctx.mock and ctx.grid != "full":
        raise RunFullError("X-05 dùng lưới full như SS-GNN của E-04 (def-use-spec.md mục 8.3): chạy với --grid full")
    if not (ctx.results / "DONE.json").exists():
        raise RunFullError(f"X-05 chạy sau E-04: chưa có {_rel(ctx.results / 'DONE.json')} (chạy run_full trước)")
    load_final(ctx, "ssgnn")
    c = x05_ctx(ctx)
    awake = KeepAwake(c.log)
    try:
        info = preflight(c, step="x05-preflight")
        c.mark("x05-preflight", info)
        if not c.step_done("x05-vocab"):
            c.mark("x05-vocab", x05_vocab(c))
        load_data(c)
        if not c.packed["train"].has_data_edges:
            raise RunFullError(f"{_rel(c.splits)} không phải graph-v2 (bản đóng gói không có cạnh def-use)")
        tuned = tune(c, (X05_METHOD,), experiment="X5-tune", prefix="x05-tune")
        c.mark("x05-tune", {m: [{k: r[k] for k in ("run_id", "val_f1", "config_hash")} for r in v]
                            for m, v in tuned.items()})
        finals = select_final(c, tuned)
        c.mark("x05-select", {m: {k: d[k] for k in ("selected_from", "val_statement_f1", "config_hash")}
                              for m, d in finals.items()})
        c.mark("x05-main", main_runs(c, (X05_METHOD,), experiment="X5-main", prefix="x05-main"))
        cmp_ = x05_compare(c)
        c.mark("x05-compare", {"verdict": cmp_["verdict"]})
        c.mark("x05-tables", {"result": x05_tables(c)})
        rows = R.read(c.registry)
        lock = json.loads(c.lock.read_text(encoding="utf-8"))
        done = {"format": "run-full-x05-done-v1", "grid": c.grid, "mock": c.mock, "device": c.device,
                "data": {"tag": lock.get("tag"), "lock": _rel(c.lock), "manifest_sha256": lock["manifest"]["sha256"]},
                "registry": _rel(c.registry),
                "x05_test_rows": len(R.find(rows, split="test", experiment="X5-main")),
                "final": load_final(c, X05_METHOD)["selected_from"], "verdict": cmp_["verdict"],
                "steps": sorted(s for s in X05_STEPS if c.step_done(s)),
                "seconds_this_session": round(time.time() - started, 1)}
        path = c.results / "x05" / "DONE.json"
        path.write_text(json.dumps(done, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        c.log(f"[X-05] XONG → {_rel(path)}")
        return done
    finally:
        awake.release()


def _e04_ssgnn_seconds(ctx: Ctx) -> list[dict[str, Any]]:
    """Thời gian huấn luyện thật của các run SS-GNN ở E-04 (E4-tune và seed 1, 2 của E4-main), đọc ở train_log."""
    return _e04_run_seconds(ctx, "ssgnn")


def x05_check(ctx: Ctx) -> dict[str, Any]:
    """Ước tính thời gian X-05, không huấn luyện thật, không đọc test, không ghi registry: đo thời gian một lô của
    ``ssgnn-du`` và SS-GNN trên cùng bản đóng gói ``splits-v2`` cho mọi (d_h, L) của lưới full, rồi nhân tỉ lệ với
    thời gian huấn luyện thật của từng run SS-GNN ở E-04 (cùng số epoch). Kết quả: ``results/x05/check.json``."""
    started = time.time()
    c = x05_ctx(ctx)
    info: dict[str, Any] = {"format": "x05-check-v1", "mock": c.mock,
                            "note": "Ước tính, không phải kết quả: giả định mỗi run ssgnn-du chạy đúng số epoch của run "
                                    "SS-GNN cùng điểm lưới ở E-04 [ĐX]."}
    info["preflight"] = preflight(c, step="x05-check")
    t0 = time.perf_counter()
    load_data(c)
    info["load_seconds"] = round(time.perf_counter() - t0, 1)
    train = c.packed["train"]
    if not train.has_data_edges:
        raise RunFullError(f"{_rel(c.splits)} không phải graph-v2 (bản đóng gói không có cạnh def-use)")
    info["data"] = {"train_graphs": len(train), "val_graphs": len(c.packed["val"]),
                    "train_extra_edges": int(train.d_off[-1]), "train_cfg_edges": int(train.e_off[-1]),
                    "packed_mb": round((train.nbytes() + c.packed["val"].nbytes()) / 2**20, 1)}
    grid = "smoke" if c.mock else "full"  # dữ liệu giả: E-04 giả chạy lưới smoke
    combos = {(p["model"]["d_h"], p["model"]["num_layers"]): p for p in grid_points(X05_METHOD, grid)}
    ratio: dict[tuple[int, int], float] = {}
    du_s: dict[tuple[int, int], float] = {}
    ms: dict[str, float] = {}
    for (d_h, k), point in sorted(combos.items()):
        a = batch_seconds(c, make_config("ssgnn", point))
        b = batch_seconds(c, make_config(X05_METHOD, point))
        ratio[(d_h, k)] = b / a
        du_s[(d_h, k)] = b
        ms[f"d_h={d_h}/K={k}"] = {"ssgnn": round(a * 1000, 1), X05_METHOD: round(b * 1000, 1), "ratio": round(b / a, 3)}
        c.log(f"[X-05 check] d_h={d_h} K={k}: SS-GNN {a * 1000:.0f} ms/lô, ssgnn-du {b * 1000:.0f} ms/lô "
              f"(×{b / a:.2f})")
    runs = _e04_ssgnn_seconds(c)
    tech = c.results / "check" / "technical-check.json"
    pe = None
    if tech.exists():
        t = json.loads(tech.read_text(encoding="utf-8"))
        pe = t["run"]["predict_val_seconds"] + t["run"]["evaluate_val_seconds"]
    base_s = sum(r["seconds"] for r in runs)
    if not runs:
        raise RunFullError(f"không có run SS-GNN nào của E-04 có train_log trong {_rel(c.runs)}: không ước tính được")
    mean_ratio = statistics.mean(ratio.values())
    est_s = sum(r["seconds"] * ratio.get((r["d_h"], r["num_layers"]), mean_ratio) for r in runs)
    evals = len(grid_points(X05_METHOD, grid)) + 2 + len(SEEDS)  # val mỗi điểm lưới, val seed 1–2, test 3 seed
    info["timing"] = {"device": c.device, "ms_per_batch": ms, "e04_ssgnn_runs": len(runs),
                      "e04_ssgnn_train_seconds": round(base_s, 1), "x05_train_seconds": round(est_s, 1),
                      "predict_eval_seconds_per_split": pe, "evaluations": evals}
    total = est_s + (pe or 0.0) * evals + info["load_seconds"]
    info["estimate_seconds"] = round(total, 1)
    info["estimate_note"] = ("Huấn luyện: thời gian thật của " + str(len(runs)) + " run SS-GNN ở E-04 nhân tỉ lệ thời gian "
                             "một lô đo trên máy này; cộng dự đoán + E-01 cho " + str(evals) + " lần đánh giá (đo ở "
                             "results/check/technical-check.json) và thời gian nạp dữ liệu. E-04 chạy trên GPU; chạy X-05 "
                             "trên thiết bị khác thì ước tính không còn đúng.")
    cal = _device_calibration(c, info["preflight"])
    mean_b = statistics.mean(du_s.values())
    dev_train = sum(r["epochs"] * -(-len(train) // r["batch_size"]) * du_s.get((r["d_h"], r["num_layers"]), mean_b)
                    for r in runs) * cal["calibration"]
    dev_total = dev_train + (pe or 0.0) * evals + info["load_seconds"]
    info["this_device"] = {"device": c.device, "gpu": (info["preflight"].get("gpu") or {}).get("name"),
                           "calibration": cal, "train_seconds": round(dev_train, 1), "estimate_seconds": round(dev_total, 1),
                           "note": "Cho chính thiết bị đang chạy: mỗi run ssgnn-du chạy đúng số epoch của run SS-GNN cùng "
                                   "điểm lưới ở E-04, mỗi epoch = số lô × thời gian một lô đo ở đây × hệ số hiệu chỉnh "
                                   "(epoch thật / ước tính theo lô) của technical-check.json nếu đo trên cùng GPU [ĐX]."}
    info["seconds"] = round(time.time() - started, 1)
    out = c.results / "x05" / "check.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    c.log(f"[X-05 check] ước tính X-05 theo máy của E-04: {fmt_seconds(total)}; trên thiết bị này "
          f"({info['this_device']['gpu'] or c.device}): {fmt_seconds(dev_total)} → {_rel(out)}")
    return info


# ---------------------------------------------------------------------------
# X-04: tràn số (--x04), mô hình nhị phân riêng trên data-io-v1, sau khi E-04 xong
# ---------------------------------------------------------------------------

X04_STEPS = ("x04-preflight", "x04-shortcuts", "x04-tune", "x04-select", "x04-main", "x04-baseline", "x04-analyses",
             "x04-bootstrap", "x04-tables")
X04_COMPARE = X04_METHODS + (X04_BASELINE,)
X04_BASE_OF = {"io-ssgnn": "ssgnn", "io-b2": "b2", "io-b3": "b3"}  # cấu hình gốc cùng thân (configs/model/io-*.yaml)


def x04_ctx(ctx: Ctx) -> Ctx:
    """Ngữ cảnh của X-04: cùng registry, thư mục run, cấu hình final và khóa test với E-04; đọc ``data-io-v1`` với khóa
    riêng và mẫu ``sample-v2`` riêng (cho bảng cảnh báo nhầm theo ``neutral_source``)."""
    if ctx.x04_splits is None or ctx.x04_lock is None:
        raise RunFullError("X-04 cần --x04-splits và --x04-lock")
    return replace(ctx, splits=ctx.x04_splits, lock=ctx.x04_lock, samples=list(ctx.x04_samples), split_of={},
                   manifest_hash="", vocabs=None, packed={})


def x04_vocab_path(ctx: Ctx) -> Path:
    return ctx.results / "x04" / "vocab.json"


def _x04_load(c: Ctx, vocab_path: Path) -> None:
    load_data(c, vocab_path=vocab_path)
    vuln = c.packed["train"].meta.get("vulnerability")
    if vuln != "integer-overflow":
        raise RunFullError(f"{_rel(c.splits)} không phải dữ liệu tràn số (vulnerability = {vuln!r}, cần graph-v2 với "
                           "integer-overflow)")


def x04_shortcuts(ctx: Ctx) -> dict[str, Any]:
    """Dấu vết của phép gỡ trên train và validation (overflow-label-spec.md mục 10; không đọc test): tỷ lệ ngoặc, ép
    kiểu, dạng ``x = x op y`` ở nút nhãn 1 so với nút ứng viên nhãn 0, và F1 của luật «x = x op y» trên tập ứng viên."""
    from sbpvd.eval import io_shortcuts as IS
    from sbpvd.train.packed import iter_jsonl

    out: dict[str, Any] = {split: IS.measure(iter_jsonl(ctx.splits / f"{split}.jsonl")) for split in ("train", "val")}
    out["rule_limit"] = IS.RULE_LIMIT
    out["verdict"] = IS.verdict(out["val"])
    path = ctx.results / "x04" / "shortcuts.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ctx.log(f"[X-04] dấu vết của phép gỡ (train, val) → {_rel(path)}: {out['verdict']}")
    return {"val_rule_f1": out["val"]["self_assign_rule"]["f1"], "verdict": out["verdict"]}


def x04_baseline(ctx: Ctx) -> dict[str, Any]:
    """B0-io trên val và test của ``data-io-v1``, một lần (luật cố định, không có siêu tham số: luôn là final)."""
    from sbpvd.eval import heuristic_baseline as HB
    from sbpvd.eval import metrics as E
    from sbpvd.eval import registry as R
    from sbpvd.train import train as TR

    run_id = f"{X04_BASELINE}-mock" if ctx.mock else f"{X04_BASELINE}-data-io-v1"
    commit = TR.git_commit()
    for split in ("val", "test"):
        rows = R.read(ctx.registry)
        if R.find(rows, run_id=run_id, split=split):
            continue
        if split == "test":
            R.check_test_allowed(rows, method=X04_BASELINE, seed=None, final=True)
        out = ctx.runs / run_id / "predictions" / f"{split}.jsonl"
        HB.write_predictions([ctx.splits / f"{split}.jsonl"], X04_BASELINE, run_id, out)
        metrics, _ = E.evaluate(E.read_jsonl(out), TR.read_graphs(ctx.splits / f"{split}.jsonl"), split=split)
        mpath = ctx.runs / run_id / f"metrics-{split}.json"
        mpath.write_text(json.dumps(metrics, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        R.append(ctx.registry, registry_row({"commit": commit, "manifest_hash": ctx.manifest_hash}, metrics,
                                            split=split, experiment="X4-main", grid=ctx.grid, final=True,
                                            metrics_path=mpath, pred_path=out, gnn_type=None,
                                            note="luật cố định B0-io (overflow-label-spec.md mục 10), không học"))
    ctx.log(f"[X-04] B0-io: {run_id} trên val và test → registry")
    return {"run_id": run_id}


def _x04_tests(ctx: Ctx) -> list[dict[str, str]]:
    from sbpvd.eval import registry as R

    return [r for r in R.find(R.read(ctx.registry), split="test", experiment="X4-main") if r["method"] in X04_COMPARE]


def x04_analyses(ctx: Ctx) -> dict[str, Any]:
    """F1 theo phép (``by_arith_op`` của tệp metrics) và tỷ lệ cảnh báo nhầm trên nút nhãn 0 theo ``neutral_source``
    (mẫu ``stripped`` thành nhóm riêng), cho mọi dòng test của X4-main."""
    from sbpvd.eval import analysis as AN
    from sbpvd.eval.metrics import read_jsonl
    from sbpvd.train import train as TR

    nodes = AN.node_table(TR.read_graphs(ctx.splits / "test.jsonl"))
    source_of = AN.neutral_sources(ctx.samples, {n["sample_id"] for n in nodes.values()})
    out: dict[str, Any] = {"samples": [_rel(p) for p in ctx.samples if p.exists()], "break": {}}
    for row in _x04_tests(ctx):
        metrics = json.loads(_abs(row["metrics_path"]).read_text(encoding="utf-8"))
        key = f"{row['method']}:{row['seed'] or '-'}"
        out["break"][key] = {"run_id": row["run_id"], "by_arith_op": metrics.get("by_arith_op", {}),
                             "neutral_fpr": AN.neutral_fpr(read_jsonl(_abs(row["predictions_path"])), nodes, source_of)}
    path = ctx.results / "x04" / "analysis.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ctx.log(f"[X-04] phân tích theo phép và theo neutral_source ({len(out['break'])} dòng test) → {_rel(path)}")
    return {"rows": len(out["break"]), "samples": len(out["samples"])}


def x04_bootstrap(ctx: Ctx) -> list[dict[str, Any]]:
    """Hiệu F1 mức câu lệnh ``io-ssgnn − {B0-io, io-b2, io-b3}``, bootstrap theo hợp đồng, ghép cặp theo seed."""
    from sbpvd.eval import aggregate as A
    from sbpvd.eval.metrics import join, read_jsonl
    from sbpvd.train import train as TR

    graphs = TR.read_graphs(ctx.splits / "test.jsonl")
    counts: dict[str, dict[str, Any]] = {}
    for row in _x04_tests(ctx):
        nodes, _ = join(read_jsonl(_abs(row["predictions_path"])), graphs)
        counts.setdefault(row["method"], {})[row["seed"] or "-"] = A.contract_counts(nodes)
    out = [r for other in (X04_BASELINE, "io-b2", "io-b3") if (r := _paired_bootstrap(counts, "io-ssgnn", other))]
    path = ctx.results / "x04" / "bootstrap.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ctx.log(f"[X-04] bootstrap: {len(out)} phép so sánh → {_rel(path)}")
    return out


def _x04_break_md(analysis: dict[str, Any]) -> tuple[str, str]:
    """(bảng F1 theo phép, bảng cảnh báo nhầm theo ``neutral_source``): trung bình ± độ lệch chuẩn qua seed."""
    from sbpvd.eval import aggregate as A

    brk = analysis.get("break", {})
    methods = [m for m in X04_COMPARE if any(k.split(":")[0] == m for k in brk)]
    names = [A.METHOD_NAMES.get(m, m) for m in methods]
    head = " | ".join(names) + " |\n| --- | " + " | ".join("---" for _ in methods) + " |\n"
    ops = [op for op in ("+", "-", "*") if any(op in v.get("by_arith_op", {}) for v in brk.values())]
    arith = ("F1 mức câu lệnh trên nút ứng viên có phép đó (số nút nhãn 1 / nhãn 0 trong ngoặc). Một câu lệnh có "
             "nhiều phép được tính ở mọi phép nó có.\n\n| Phép | " + head)
    for op in ops:
        cells, support = [], ""
        for m in methods:
            runs = [v["by_arith_op"].get(op, {}) for k, v in sorted(brk.items()) if k.split(":")[0] == m]
            cells.append(A._cell([r.get("f1") for r in runs]))
            if runs and runs[0] and not support:
                support = f" ({runs[0].get('support_pos', 0)} / {runs[0].get('support_neg', 0)})"
        arith += f"| `{op}`{support} | " + " | ".join(cells) + " |\n"
    sources = sorted({s for v in brk.values() for s in v.get("neutral_fpr", {})})
    neutral = ("Tỷ lệ cảnh báo nhầm trên nút nhãn 0 (FP / số nút nhãn 0) theo `neutral_source` của mẫu; `stripped` là "
               "các câu lệnh khác trong hàm đã gỡ R2.\n\n| Nguồn | " + head)
    for src in sources:
        cells, neg = [], ""
        for m in methods:
            runs = [v["neutral_fpr"].get(src, {}) for k, v in sorted(brk.items()) if k.split(":")[0] == m]
            cells.append(A._cell([r.get("fpr") for r in runs]))
            if runs and runs[0] and not neg:
                neg = f" ({runs[0].get('negatives', 0)} nút)"
        neutral += f"| `{src}`{neg} | " + " | ".join(cells) + " |\n"
    return arith, neutral


def _x04_shortcuts_md(sc: dict[str, Any]) -> str:
    names = {"paren": "Có ngoặc `( … )`", "cast": "Có ép kiểu `T(…)`", "self_assign": "Dạng `x = x op y`"}
    md = ("| Dấu vết | Train: nhãn 1 | Train: ứng viên nhãn 0 | Val: nhãn 1 | Val: ứng viên nhãn 0 |\n"
          "| --- | --- | --- | --- | --- |\n")
    for t, name in names.items():
        tr, va = sc["train"]["traces"][t], sc["val"]["traces"][t]
        md += (f"| {name} | {_pct(tr['label1'])} | {_pct(tr['label0'])} | {_pct(va['label1'])} | "
               f"{_pct(va['label0'])} |\n")
    rule = sc["val"]["self_assign_rule"]
    from sbpvd.eval import aggregate as A

    md += (f"\nLuật «câu lệnh dạng `x = x op y` thì nhãn 1» trên tập ứng viên của validation "
           f"({sc['val']['positives']} nút nhãn 1, {sc['val']['negatives']} nút nhãn 0): P {A._num(rule['precision'])}, "
           f"R {A._num(rule['recall'])}, F1 {A._num(rule['f1'])}. {sc['verdict']}\n")
    return md


def x04_tables(ctx: Ctx) -> dict[str, Any]:
    from sbpvd.eval import aggregate as A
    from sbpvd.eval import registry as R

    rows = R.read(ctx.registry)
    tests = _x04_tests(ctx)
    boot = json.loads((ctx.results / "x04" / "bootstrap.json").read_text(encoding="utf-8"))
    analysis = json.loads((ctx.results / "x04" / "analysis.json").read_text(encoding="utf-8"))
    sc = json.loads((ctx.results / "x04" / "shortcuts.json").read_text(encoding="utf-8"))
    tune_rows = R.find(rows, split="val", experiment="X4-tune")
    tune_md = (f"Lưới: **{ctx.grid}**" + (" (lưới thu gọn của P-04 mục 6.1)" if ctx.grid == "reduced" else "")
               + (" — dữ liệu giả, chỉ để chạy thử" if ctx.mock else "") + ".\n\n"
               "| Phương pháp | Số cấu hình đã thử | F1 val tốt nhất | Run được chọn |\n| --- | --- | --- | --- |\n")
    for m in X04_METHODS:
        doc = load_final(ctx, m)
        n = len({r["run_id"] for r in tune_rows if r["method"] == m})
        tune_md += f"| {A.METHOD_NAMES[m]} | {n} | {A._num(doc['val_statement_f1'])} | `{doc['selected_from']}` |\n"
    arith_md, neutral_md = _x04_break_md(analysis)
    blocks = {"x04-main": A.main_table_md(tests, methods=X04_COMPARE), "x04-bootstrap": A.bootstrap_table_md(boot),
              "x04-arith": arith_md, "x04-neutral": neutral_md, "x04-tune": tune_md,
              "x04-shortcuts": _x04_shortcuts_md(sc)}
    tdir, fdir = ctx.results / "x04" / "tables", ctx.results / "x04" / "figures"
    tdir.mkdir(parents=True, exist_ok=True)
    fdir.mkdir(parents=True, exist_ok=True)
    for name, body in blocks.items():
        (tdir / f"{name}.md").write_text(body, encoding="utf-8")
    items = []
    for m in X04_COMPARE:
        vals = [A._f(r, "statement_f1") for r in tests if r["method"] == m]
        if vals:
            mean, sd, _ = A.mean_sd(vals)
            items.append((A.METHOD_NAMES[m], mean, sd))
    (fdir / "f1-statement.svg").write_text(
        A.bar_svg(items, title="X-04 (tràn số): F1 mức câu lệnh trên test (trung bình ± độ lệch chuẩn qua seed)"),
        encoding="utf-8")
    if boot:
        (fdir / "bootstrap.svg").write_text(
            A.forest_svg(boot, title="X-04 (tràn số): hiệu F1 mức câu lệnh, khoảng bootstrap 95%"), encoding="utf-8")
    filled = False
    if ctx.report is not None and ctx.report.exists():
        text = ctx.report.read_text(encoding="utf-8")
        for name in blocks:
            if f"<!-- AUTO:{name} -->" in text:
                text = A.replace_block(text, name, (tdir / f"{name}.md").read_text(encoding="utf-8"))
                filled = True
        ctx.report.write_text(text, encoding="utf-8", newline="\n")
    ctx.log(f"[X-04] bảng → {_rel(tdir)}, hình → {_rel(fdir)}" + (f"; đã điền {ctx.report.name}" if filled else ""))
    return {"tables": _rel(tdir), "figures": _rel(fdir), "report_filled": filled}


def run_x04(ctx: Ctx) -> dict[str, Any]:
    """X-04 sau E-04: io-ssgnn, io-b2, io-b3 và B0-io trên ``data-io-v1``, cùng registry, khóa test, cách chọn final
    và seed với E-04; lưới thu gọn (overflow-label-spec.md mục 11). Kết quả ở ``results/x04/``."""
    from sbpvd.eval import registry as R

    started = time.time()
    if not ctx.mock and ctx.grid != "reduced":
        raise RunFullError("X-04 dùng lưới thu gọn (overflow-label-spec.md mục 11): chạy với --grid reduced")
    if not (ctx.results / "DONE.json").exists():
        raise RunFullError(f"X-04 chạy sau E-04: chưa có {_rel(ctx.results / 'DONE.json')} (chạy run_full trước)")
    c = x04_ctx(ctx)
    awake = KeepAwake(c.log)
    try:
        info = preflight(c, step="x04-preflight")
        c.mark("x04-preflight", info)
        _x04_load(c, x04_vocab_path(c))
        if not c.step_done("x04-shortcuts"):
            c.mark("x04-shortcuts", x04_shortcuts(c))
        tuned = tune(c, X04_METHODS, experiment="X4-tune", prefix="x04-tune")
        c.mark("x04-tune", {m: [{k: r[k] for k in ("run_id", "val_f1", "config_hash")} for r in v]
                            for m, v in tuned.items()})
        finals = select_final(c, tuned)
        c.mark("x04-select", {m: {k: d[k] for k in ("selected_from", "val_statement_f1", "config_hash")}
                              for m, d in finals.items()})
        c.mark("x04-main", main_runs(c, X04_METHODS, experiment="X4-main", prefix="x04-main"))
        c.mark("x04-baseline", x04_baseline(c))
        c.mark("x04-analyses", {"result": x04_analyses(c)})
        c.mark("x04-bootstrap", {"result": len(x04_bootstrap(c))})
        c.mark("x04-tables", {"result": x04_tables(c)})
        rows = R.read(c.registry)
        lock = json.loads(c.lock.read_text(encoding="utf-8"))
        done = {"format": "run-full-x04-done-v1", "grid": c.grid, "mock": c.mock, "device": c.device,
                "data": {"tag": lock.get("tag"), "lock": _rel(c.lock), "manifest_sha256": lock["manifest"]["sha256"]},
                "vocab": {"path": _rel(x04_vocab_path(c)), "hash": c.vocabs.hash}, "registry": _rel(c.registry),
                "x04_test_rows": len(R.find(rows, split="test", experiment="X4-main")),
                "finals": {m: load_final(c, m)["selected_from"] for m in X04_METHODS},
                "shortcuts": c.info("x04-shortcuts")["verdict"],
                "steps": sorted(s for s in X04_STEPS if c.step_done(s)),
                "seconds_this_session": round(time.time() - started, 1)}
        path = c.results / "x04" / "DONE.json"
        path.write_text(json.dumps(done, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        c.log(f"[X-04] XONG → {_rel(path)}")
        return done
    finally:
        awake.release()


def _e04_run_seconds(ctx: Ctx, method: str) -> list[dict[str, Any]]:
    """Thời gian huấn luyện thật của các run ``method`` ở E-04 (E4-tune và seed 1, 2 của E4-main), đọc ở train_log."""
    from sbpvd.eval import registry as R

    out = []
    for r in R.read(ctx.registry):
        if r["method"] != method or r["split"] != "val" or r["experiment"] not in ("E4-tune", "E4-main"):
            continue
        run_dir = ctx.runs / r["run_id"]
        log_path, cfg_path = run_dir / "train_log.jsonl", run_dir / "config.yaml"
        if not log_path.exists() or not cfg_path.exists():
            continue
        cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
        rows = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        out.append({"run_id": r["run_id"], "experiment": r["experiment"], "d_h": cfg["model"]["d_h"],
                    "num_layers": cfg["model"]["num_layers"], "dropout": cfg["model"]["dropout"],
                    "lr": cfg["train"]["lr"], "seed": cfg["train"]["seed"], "batch_size": cfg["train"]["batch_size"],
                    "epochs": len(rows), "seconds": sum(float(x["seconds"]) for x in rows)})
    return out


def _device_calibration(ctx: Ctx, here: dict[str, Any]) -> dict[str, Any]:
    """Hệ số "một epoch đo thật / (số lô × thời gian một lô)" ghi ở ``results/check/technical-check.json``, chỉ dùng khi
    tệp đó đo trên cùng thiết bị (cùng tên GPU) với lần kiểm tra này; không thì 1,0 (chưa hiệu chỉnh)."""
    tech = ctx.results / "check" / "technical-check.json"
    if not tech.exists():
        return {"calibration": 1.0, "source": None}
    t = json.loads(tech.read_text(encoding="utf-8"))
    there = t.get("preflight", {})
    same = there.get("device") == here.get("device") and (there.get("gpu") or {}).get("name") == (here.get("gpu") or {}).get("name")
    cal = (t.get("timing") or {}).get("calibration") if same else None
    return {"calibration": float(cal) if cal else 1.0, "source": _rel(tech) if cal else None}


def _match_e04(runs: list[dict[str, Any]], point: dict[str, Any]) -> dict[str, Any] | None:
    """Run E-04 cùng điểm lưới (d_h, L, dropout, lr; seed 0), không có thì cùng (d_h, L), không có nữa thì ``None``."""
    m, t = point["model"], point["train"]
    exact = [r for r in runs if (r["d_h"], r["num_layers"], r["dropout"], r["lr"], r["seed"])
             == (m["d_h"], m["num_layers"], m["dropout"], t["lr"], 0)]
    near = [r for r in runs if (r["d_h"], r["num_layers"]) == (m["d_h"], m["num_layers"])]
    return (exact or near or [None])[0]


def x04_check(ctx: Ctx) -> dict[str, Any]:
    """Ước tính thời gian X-04, không huấn luyện thật, không đọc test, không ghi registry. Với mỗi điểm của lưới thu gọn:
    đo thời gian một lô của io-* trên ``data-io-v1`` và của mô hình gốc trên ``data-v1``, nhân tỉ lệ (kể cả số lô mỗi
    epoch) với thời gian thật của run E-04 cùng điểm lưới, giả định cùng số epoch. Kết quả: ``results/x04/check.json``.
    Từ vựng của lần kiểm tra để riêng ở ``results/x04/check/vocab.json``: lần chạy thật dựng lại từ đầu."""
    started = time.time()
    c4 = x04_ctx(ctx)
    grid = "smoke" if ctx.mock else "reduced"
    info: dict[str, Any] = {"format": "x04-check-v1", "mock": ctx.mock, "grid": grid,
                            "note": "Ước tính, không phải kết quả: giả định mỗi run io-* chạy đúng số epoch của run E-04 "
                                    "cùng điểm lưới [ĐX]."}
    info["preflight"] = preflight(c4, step="x04-check")
    t0 = time.perf_counter()
    _x04_load(c4, ctx.results / "x04" / "check" / "vocab.json")
    load_io = time.perf_counter() - t0
    c1 = replace(ctx, split_of={}, manifest_hash="", vocabs=None, packed={}, device=c4.device)
    load_data(c1)
    tr4, tr1 = c4.packed["train"], c1.packed["train"]
    pos, neg = tr4.count_labels()
    info["data"] = {"train_graphs": len(tr4), "val_graphs": len(c4.packed["val"]), "train_label1": pos,
                    "train_label0": neg, "vocab_hash": c4.vocabs.hash, "load_seconds": round(load_io, 1),
                    "packed_mb": round((tr4.nbytes() + c4.packed["val"].nbytes()) / 2**20, 1),
                    "data_v1_train_graphs": len(tr1)}
    tech = ctx.results / "check" / "technical-check.json"
    pe1 = None
    if tech.exists():
        t = json.loads(tech.read_text(encoding="utf-8"))
        pe1 = t["run"]["predict_val_seconds"] + t["run"]["evaluate_val_seconds"]
    v4, v1 = c4.packed["val"], c1.packed["val"]
    pe4 = pe1 * (int(v4.n_off[-1]) / int(v1.n_off[-1])) if pe1 is not None else 0.0
    per_point, ms = [], {}
    for method in X04_METHODS:
        base = X04_BASE_OF[method]
        e04 = _e04_run_seconds(ctx, base)
        if not e04:
            raise RunFullError(f"không có run {base} nào của E-04 có train_log trong {_rel(ctx.runs)}: không ước tính được")
        for point in grid_points(method, grid):
            cfg4, cfg1 = make_config(method, point), make_config(base, point)
            key = f"{method}/d_h={point['model']['d_h']}/K={point['model']['num_layers']}"
            if key not in ms:
                b4, b1 = batch_seconds(c4, cfg4), batch_seconds(c1, cfg1)
                n4 = -(-len(tr4) // cfg4["train"]["batch_size"])
                n1 = -(-len(tr1) // cfg1["train"]["batch_size"])
                ms[key] = {"io_ms_per_batch": round(b4 * 1000, 1), "data_v1_ms_per_batch": round(b1 * 1000, 1),
                           "io_batches": n4, "data_v1_batches": n1, "ratio": round(b4 * n4 / (b1 * n1), 3)}
                c4.log(f"[X-04 check] {key}: {b4 * 1000:.0f} ms/lô × {n4} lô (data-v1: {b1 * 1000:.0f} ms/lô × {n1} "
                       f"lô), tỉ lệ một epoch ×{ms[key]['ratio']:.2f}")
            match = _match_e04(e04, point) or {"run_id": None, "epochs": round(statistics.mean(r["epochs"] for r in e04)),
                                               "seconds": statistics.mean(r["seconds"] for r in e04)}
            epoch_s = match["seconds"] / match["epochs"] * ms[key]["ratio"]
            dev_epoch = ms[key]["io_batches"] * ms[key]["io_ms_per_batch"] / 1000
            per_point.append({"method": method, "point": point, "e04_run": match["run_id"], "epochs": match["epochs"],
                              "epoch_seconds": round(epoch_s, 2), "device_epoch_seconds_raw": round(dev_epoch, 2)})
    train_s, bounds = 0.0, {str(e): 0.0 for e in (EPOCH_SCENARIOS[0], EPOCH_SCENARIOS[-1])}
    for method in X04_METHODS:
        pts = [p for p in per_point if p["method"] == method]
        mean_epoch = statistics.mean(p["epoch_seconds"] for p in pts)
        mean_epochs = statistics.mean(p["epochs"] for p in pts)
        train_s += sum(p["epoch_seconds"] * p["epochs"] for p in pts) + 2 * mean_epoch * mean_epochs  # tune + seed 1, 2
        for e in bounds:
            bounds[e] += (sum(p["epoch_seconds"] for p in pts) + 2 * mean_epoch) * int(e)
    evals = sum(len(grid_points(m, grid)) for m in X04_METHODS) + 5 * len(X04_METHODS) + 2  # tune, main, B0-io
    total = train_s + pe4 * evals + load_io
    cal = _device_calibration(c4, info["preflight"])
    dev_train = 0.0
    for method in X04_METHODS:
        pts = [p for p in per_point if p["method"] == method]
        mean_dev = statistics.mean(p["device_epoch_seconds_raw"] for p in pts)
        mean_epochs = statistics.mean(p["epochs"] for p in pts)
        dev_train += sum(p["device_epoch_seconds_raw"] * p["epochs"] for p in pts) + 2 * mean_dev * mean_epochs
    dev_train *= cal["calibration"]
    dev_total = dev_train + pe4 * evals + load_io
    info["this_device"] = {"device": c4.device, "gpu": (info["preflight"].get("gpu") or {}).get("name"),
                           "calibration": cal, "train_seconds": round(dev_train, 1), "estimate_seconds": round(dev_total, 1),
                           "note": "Cho chính thiết bị đang chạy: cùng số epoch như trên, mỗi epoch = số lô × thời gian "
                                   "một lô đo ở đây × hệ số hiệu chỉnh của technical-check.json nếu đo trên cùng GPU [ĐX]."}
    info["timing"] = {"device": c4.device, "batches": ms, "points": per_point,
                      "train_seconds": round(train_s, 1), "predict_eval_seconds_per_split": round(pe4, 1),
                      "evaluations": evals,
                      "train_seconds_if_every_run": {f"{e} epoch": round(s, 1) for e, s in bounds.items()}}
    info["estimate_seconds"] = round(total, 1)
    info["estimate_note"] = (f"Huấn luyện: {len(per_point)} run X4-tune và 2 seed thêm cho mỗi mô hình final, mỗi run lấy "
                             "thời gian một epoch của run E-04 cùng điểm lưới nhân tỉ lệ (thời gian một lô × số lô) đo "
                             "trên máy này, với đúng số epoch của run E-04 đó; cộng dự đoán + E-01 cho "
                             f"{evals} lần đánh giá (thời gian đo ở results/check/technical-check.json, nhân tỉ lệ số "
                             "nút val) và thời gian nạp dữ liệu. Cận dưới, cận trên: mọi run dừng ở "
                             f"{EPOCH_SCENARIOS[0]} hoặc {EPOCH_SCENARIOS[-1]} epoch.")
    info["seconds"] = round(time.time() - started, 1)
    out = ctx.results / "x04" / "check.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    c4.log(f"[X-04 check] ước tính X-04 theo máy của E-04: {fmt_seconds(total)} (cận "
           + ", ".join(f"{e}: {fmt_seconds(s + pe4 * evals + load_io)}" for e, s in bounds.items())
           + f"); trên thiết bị này ({info['this_device']['gpu'] or c4.device}): {fmt_seconds(dev_total)} → {_rel(out)}")
    return info


TRANSIENT_WAITS = (10, 30, 60, 120, 300)  # giây chờ trước mỗi lần chạy lại sau lỗi khóa tệp tạm thời [ĐX]


def _transient(exc: BaseException) -> bool:
    """Lỗi khóa tệp tạm thời của Windows: trình quét virus hay bộ đánh chỉ mục đang mở đúng tệp vừa ghi, nên
    ``os.replace`` báo PermissionError (WinError 5) hoặc tệp đang bị dùng (WinError 32, 33)."""
    return isinstance(exc, PermissionError) or getattr(exc, "winerror", None) in (5, 32, 33)


def run_with_retry(ctx: Ctx, sleep: Callable[[float], None] = time.sleep,
                   fn: Callable[[Ctx], dict[str, Any]] | None = None) -> dict[str, Any]:
    """Gọi ``run``; gặp lỗi khóa tệp tạm thời thì chờ rồi gọi lại. An toàn vì mọi bước chạy tiếp được: run đã xong
    được bỏ qua, run đang dở chạy tiếp từ epoch cuối. Lỗi khác, hoặc hết lượt thử, thì báo như cũ."""
    for attempt, wait in enumerate((*TRANSIENT_WAITS, None), 1):
        try:
            return (fn or run)(ctx)
        except OSError as exc:
            if wait is None or not _transient(exc):
                raise
            ctx.log(f"[cảnh báo] {type(exc).__name__}: {exc}. Lỗi khóa tệp tạm thời: chạy tiếp sau {wait} giây "
                    f"(lần {attempt}/{len(TRANSIENT_WAITS)})")
            sleep(wait)
    raise AssertionError("không tới được")


def write_done(ctx: Ctx, started: float) -> dict[str, Any]:
    from sbpvd.eval import registry as R

    rows = R.read(ctx.registry)
    steps = {s: ctx.info(s) for s in STEPS if ctx.step_done(s)}
    missing = []
    if steps.get("baselines", {}).get("b1", {}).get("status") != "ok":
        missing.append("B1: chưa có dự đoán Slither của E-03 trên test")
    if not steps.get("analyses", {}).get("result", {}).get("audit"):
        missing.append("E5-audit: chưa có bảng chấm tay đã phân xử của D-07/D-09")
    done = {"format": "run-full-done-v1", "grid": ctx.grid, "mock": ctx.mock, "device": ctx.device,
            "data_manifest_sha256": ctx.manifest_hash, "registry": _rel(ctx.registry), "registry_rows": len(rows),
            "test_rows": len(R.find(rows, split="test")),
            "finals": {m: load_final(ctx, m)["selected_from"] for m in LEARNED}, "steps": sorted(steps),
            "missing": missing, "seconds_this_session": round(time.time() - started, 1),
            "next_step": "Mở một phiên agent mới và làm theo prompt/prompt-sau-train.md"}
    (ctx.results / "DONE.json").write_text(json.dumps(done, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ctx.log(f"[10] XONG → {_rel(ctx.results / 'DONE.json')}" + (f"; còn thiếu: {'; '.join(missing)}" if missing else ""))
    ctx.log("Bước tiếp theo: mở một phiên agent mới và làm theo prompt/prompt-sau-train.md")
    return done


def post_train_tools(clone: Path = I04_CLONE) -> tuple[str, ...]:
    """Quyền của phiên sau huấn luyện: ``POST_TRAIN_TOOLS`` cộng đúng hai đường dẫn Python của bản clone I-04."""
    c = clone.as_posix()
    return POST_TRAIN_TOOLS + (f"Bash({c}/implement/.venv/Scripts/python:*)", f"Bash({c}/implement/.venv/bin/python:*)")


def post_train_prompt(clone: Path = I04_CLONE) -> str:
    head = (f"<!-- run_full --post-train-agent: thư mục clone sạch cho I-04 là {clone.as_posix()}; "
            f"Python của bản clone: {clone.as_posix()}/implement/.venv/Scripts/python (Windows) hoặc "
            f"{clone.as_posix()}/implement/.venv/bin/python (Linux). Gọi đúng các đường dẫn tuyệt đối này. -->\n\n")
    return head + POST_TRAIN_PROMPT.read_text(encoding="utf-8")


def post_train_agent(log: Callable[[str], None]) -> int:
    """Mở một phiên Claude Code không tương tác chạy ``prompt/prompt-sau-train.md``, chỉ với các quyền nó cần:
    đọc, sửa tệp trong repo, git, python (pytest, lệnh của dự án, Python của bản clone I-04), tác tử con cho E-05."""
    exe = shutil.which("claude")
    if exe is None:
        log("--post-train-agent: không thấy lệnh claude trên PATH; tự mở phiên mới và dán prompt/prompt-sau-train.md")
        return 1
    tools = post_train_tools()
    cmd = [exe, "-p", post_train_prompt(), "--allowedTools", ",".join(tools), "--permission-mode", "acceptEdits"]
    log("mở phiên Claude Code không tương tác chạy prompt/prompt-sau-train.md, quyền: " + ", ".join(tools))
    return subprocess.run(cmd, cwd=REPO).returncode


def build_ctx(args: argparse.Namespace) -> Ctx:
    if args.mock:
        base = _abs(args.mock_dir)
        paths = build_mock_data(base / "data")
        splits, lock, b1, audit = paths["splits"], paths["lock"], paths["b1"], paths["audit"]
        x08, x08_sens = paths.get("x08"), paths.get("x08_sens")
        x05_splits, x05_lock = paths.get("x05_splits"), paths.get("x05_lock")
        x04_splits, x04_lock, x04_samples = paths.get("x04_splits"), paths.get("x04_lock"), []
        runs, results, exp_dir, cache = base / "runs", base / "results", base / "configs" / "experiments", base / "cache"
        report, samples = None, []
        if args.report_mock:
            report = base / "experiments.md"
            if not report.exists():
                shutil.copyfile(ROOT / "docs" / "reports" / "experiments.md", report)
    else:
        splits, lock = _abs(args.splits), _abs(args.lock)
        runs, results, exp_dir, cache = _abs(args.runs), _abs(args.results), _abs(args.experiments), _abs(args.cache)
        b1, audit = _abs(args.b1_dir), _abs(args.audit)
        x08, x08_sens = _abs(args.x08_dir), _abs(args.x08_sens_dir)
        x05_splits, x05_lock = _abs(args.x05_splits), _abs(args.x05_lock)
        x04_splits, x04_lock = _abs(args.x04_splits), _abs(args.x04_lock)
        x04_samples = sorted(_abs(args.x04_samples).glob("*.jsonl"))
        samples = [ROOT / "data" / "samples" / "sbp_dataset.jsonl", ROOT / "data" / "samples" / "smartbugs_wild.jsonl"]
        report = _abs(args.report) if args.report else None
    if args.check and not (args.x05 or args.x04):  # kiểm tra kỹ thuật: thư mục riêng, không chạm registry, cấu hình final hay báo cáo
        runs, results, exp_dir, report = runs / "check", results / "check", exp_dir / "check", None
    results.mkdir(parents=True, exist_ok=True)
    log = Log(results / "logs" / "run_full.log", echo=None if args.quiet else print)
    return Ctx(grid=args.grid, device=args.device, mock=args.mock, splits=splits, lock=lock, runs=runs,
               results=results, exp_dir=exp_dir, cache=cache, b1_dir=b1, audit=audit, samples=samples, report=report,
               log=log, max_epochs=args.max_epochs, x08_dir=x08, x08_sens_dir=x08_sens, x05_splits=x05_splits,
               x05_lock=x05_lock, x04_splits=x04_splits, x04_lock=x04_lock, x04_samples=x04_samples)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Chạy hết thí nghiệm E-04 từ data-v1 đến bảng kết quả (I-04).")
    p.add_argument("--grid", choices=GRIDS, default="full", help="full | reduced (P-04 mục 6.1) | smoke (chỉ với --mock)")
    p.add_argument("--device", default="auto", help="auto | cpu | cuda (auto: cuda nếu có)")
    p.add_argument("--splits", default="data/splits", help="data-v1 của D-06")
    p.add_argument("--lock", default="configs/data-v1.lock.json", help="tệp khóa sha256 của data-v1")
    p.add_argument("--runs", default="runs", help="thư mục các run (không lên Git)")
    p.add_argument("--results", default="results", help="registry, bảng, hình, DONE.json")
    p.add_argument("--experiments", default="configs/experiments", help="nơi ghi cấu hình final")
    p.add_argument("--cache", default="data/cache/packed", help="cache bản đóng gói train/val")
    p.add_argument("--b1-dir", default="runs/slither-test", help="dự đoán Slither trên test của E-03")
    p.add_argument("--audit", default="results/audit/label-audit.csv", help="nhãn chấm tay đã phân xử (D-07/D-09)")
    p.add_argument("--report", default="docs/reports/experiments.md", help="báo cáo có dấu <!-- AUTO:... --> để điền")
    p.add_argument("--mock", action="store_true", help="chạy thử trọn chuỗi trên dữ liệu giả (kể cả bước test)")
    p.add_argument("--mock-dir", default="runs/full-mock")
    p.add_argument("--report-mock", action="store_true", help="với --mock: điền một bản chép của experiments.md")
    p.add_argument("--max-epochs", type=int, help="chỉ với --mock: ghi đè max_epochs")
    p.add_argument("--check", action="store_true",
                   help="kiểm tra kỹ thuật trên dữ liệu thật (1 epoch SS-GNN, không đọc test) và ước tính thời gian")
    p.add_argument("--verify", action="store_true",
                   help="đối chiếu registry với checkpoint, dự đoán, metrics và khóa test; ghi results/verify.json "
                        "(không đọc test, không ghi registry)")
    p.add_argument("--reproduce", metavar="RUN_ID",
                   help="I-04: huấn luyện lại một run học của registry trong runs/reproduce/, so P/R/F1 trên val "
                        "(không đọc test, không ghi registry); kết quả ở results/reproduce/<RUN_ID>.json")
    p.add_argument("--repeats", type=int, metavar="K",
                   help="với --reproduce: chạy lặp K lần (K ≥ 2) đúng cấu hình của run đó trong runs/reproduce-lap/ để "
                        "đo dung sai GPU; kết quả ở results/tolerance-gpu.json (không đọc test, không ghi registry)")
    p.add_argument("--x01", action="store_true",
                   help="X-01 sau E-04: so lớp GNN như RQ3 của bài báo (rq3-gcn, rq3-ggnn, rq3-gat, rq3-gatv2); "
                        "nên dùng với --grid reduced; kết quả ở results/x01/")
    p.add_argument("--x08", action="store_true",
                   help="X-08 sau E-04: chấm điểm baseline SmartCheck (b4, b4e) trên test từ dự đoán của "
                        "smartcheck_baseline; không huấn luyện; kết quả ở results/x08/")
    p.add_argument("--x08-dir", default="runs/smartcheck-test", help="dự đoán SmartCheck bản chính (7b02010)")
    p.add_argument("--x08-sens-dir", default="runs/smartcheck-npm-test",
                   help="dự đoán SmartCheck bản phụ (npm 2.0.1); không có thì bỏ qua X8-sens")
    p.add_argument("--x05", action="store_true",
                   help="X-05 sau E-04: SS-GNN thêm cạnh def-use (ssgnn-du) trên data/splits-v2, lưới full, 3 seed; "
                        "kết quả ở results/x05/. Với --check: chỉ ước tính thời gian")
    p.add_argument("--x05-splits", default="data/splits-v2", help="graph-v2 của X-05 (sbpvd.data.splits_v2)")
    p.add_argument("--x05-lock", default="configs/data-v1-du.lock.json", help="tệp khóa sha256 của splits-v2")
    p.add_argument("--x04", action="store_true",
                   help="X-04 sau E-04: tràn số, io-ssgnn, io-b2, io-b3 và B0-io trên data/splits-io (data-io-v1), "
                        "lưới reduced, 3 seed; kết quả ở results/x04/. Với --check: chỉ ước tính thời gian")
    p.add_argument("--x04-splits", default="data/splits-io", help="graph-v2 tràn số của X-04 (dedup_split)")
    p.add_argument("--x04-lock", default="configs/data-io-v1.lock.json", help="tệp khóa sha256 của data-io-v1")
    p.add_argument("--x04-samples", default="data/io/samples",
                   help="thư mục sample-v2 của X-04 (neutral_source cho bảng cảnh báo nhầm)")
    p.add_argument("--x09", action="store_true",
                   help="X-09 sau E-04: gộp đa số 2/3 ba mô hình SS-GNN của E4-main từ dự đoán đã có; không huấn "
                        "luyện; kết quả ở results/x09/")
    p.add_argument("--quiet", action="store_true", help="chỉ ghi nhật ký ra tệp")
    p.add_argument("--post-train-agent", action="store_true",
                   help="xong thì mở phiên Claude Code không tương tác chạy prompt/prompt-sau-train.md (mặc định tắt)")
    return p


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = parser().parse_args(argv)
    if args.grid == "smoke" and not args.mock:
        print("[LỖI] --grid smoke chỉ dùng với --mock", file=sys.stderr)
        return 2
    modes = (args.reproduce, args.verify, args.check and not (args.x05 or args.x04), args.post_train_agent, args.x01,
             args.x08, args.x05, args.x04, args.x09)
    if sum(map(bool, modes)) > 1:
        print("[LỖI] --verify, --reproduce, --check, --post-train-agent, --x01, --x08, --x05, --x04, --x09: mỗi lần "
              "chỉ dùng một (riêng --x05 --check, --x04 --check được dùng cùng nhau)", file=sys.stderr)
        return 2
    if args.repeats is not None and (not args.reproduce or args.repeats < 2):
        print("[LỖI] --repeats K chỉ dùng với --reproduce RUN_ID, và K ≥ 2", file=sys.stderr)
        return 2
    if args.max_epochs is not None and not args.mock:
        print("[LỖI] --max-epochs chỉ dùng với --mock (thí nghiệm thật giữ max_epochs = 100 của P-04)", file=sys.stderr)
        return 2
    ctx = build_ctx(args)
    try:
        if args.verify:
            out = verify(ctx)
            ctx.log.close()
            print(json.dumps(out, ensure_ascii=False, indent=1))
            return 0 if out["ok"] else 1
        if args.reproduce and args.repeats is not None:
            out = repeat_runs(ctx, args.reproduce, args.repeats)
            ctx.log.close()
            print(json.dumps(out, ensure_ascii=False, indent=1))
            return 0
        if args.reproduce:
            out = reproduce(ctx, args.reproduce)
            ctx.log.close()
            print(json.dumps(out, ensure_ascii=False, indent=1))
            return 0 if out["verdict"] != "khac" else 1
        if args.check and args.x05:
            info = x05_check(ctx)
            ctx.log.close()
            print(json.dumps({k: info[k] for k in ("data", "timing", "estimate_seconds", "estimate_note")},
                             ensure_ascii=False, indent=1))
            return 0
        if args.check and args.x04:
            info = x04_check(ctx)
            ctx.log.close()
            print(json.dumps({k: info[k] for k in ("data", "estimate_seconds", "estimate_note")},
                             ensure_ascii=False, indent=1))
            return 0
        if args.check:
            info = technical_check(ctx)
            ctx.log.close()
            print(json.dumps({k: info[k] for k in ("run", "memory", "estimate_seconds", "estimate_note")},
                             ensure_ascii=False, indent=1))
            return 0
        fn = (run_x01 if args.x01 else run_x08 if args.x08 else run_x05 if args.x05 else run_x04 if args.x04
              else run_x09 if args.x09 else None)
        done = run_with_retry(ctx, fn=fn)
    except KeyboardInterrupt as exc:
        ctx.log(f"BỊ NGẮT ({exc}). Chạy lại đúng lệnh này để chạy tiếp.")
        ctx.log.close()
        return 130
    except (RunFullError, ValueError, OSError) as exc:
        ctx.log(f"[LỖI] {type(exc).__name__}: {exc}")
        ctx.log.close()
        return 1
    rc = post_train_agent(ctx.log) if args.post_train_agent and not args.mock else 0
    ctx.log.close()
    print(json.dumps(done, ensure_ascii=False, indent=1))
    return rc


if __name__ == "__main__":
    sys.exit(main())
