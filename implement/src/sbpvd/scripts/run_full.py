"""Một lệnh chạy hết thí nghiệm, từ ``data-v1`` đến bảng kết quả (việc I-04; các bước theo P-04 mục 6).

Dùng (trong ``implement/``; từ gốc repo thì dùng ``run-full.ps1`` hoặc ``run-full.sh``)::

    python -m sbpvd.scripts.run_full --grid full                 # lưới đầy đủ của P-04 mục 6.1
    python -m sbpvd.scripts.run_full --grid reduced              # lưới thu gọn (ghi rõ trong registry và báo cáo)
    python -m sbpvd.scripts.run_full --mock --grid smoke         # chạy thử trọn chuỗi trên dữ liệu giả
    python -m sbpvd.scripts.run_full --check                     # kiểm tra kỹ thuật trên dữ liệu thật + ước tính giờ
    python -m sbpvd.scripts.run_full --x01 --grid reduced        # X-01 (RQ3 của bài báo), chạy sau khi E-04 xong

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
    if grid == "smoke":
        ks = [0] if method == "b3" else [1, 2]
        return [{"model": {"d_x": 16, "d_h": 16, "num_layers": k, "dropout": 0.1},
                 "train": {"lr": 0.01, "max_epochs": 3, "patience": 2, "batch_size": 32}} for k in ks]
    d_hs, drops = ([64, 128], [0.1, 0.3]) if grid == "full" else ([64], [0.1])
    ks = [0] if method == "b3" else [1, 2, 3]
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
    paths = {"splits": splits, "lock": lock_path, "b1": b1, "audit": audit}
    index.write_text(json.dumps({k: str(v) for k, v in paths.items()}) + "\n", encoding="utf-8")
    return paths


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

def load_data(ctx: Ctx) -> None:
    from sbpvd.features.vocab import Vocabs, build_vocabs
    from sbpvd.train import train as TR
    from sbpvd.train.packed import PackedGraphs, iter_jsonl

    ctx.split_of, ctx.manifest_hash = TR.load_split_manifest(ctx.splits / "manifest.json")
    vocab_path = ctx.results / "vocab.json"
    if vocab_path.exists():
        ctx.vocabs = Vocabs.load(vocab_path)
    else:
        ctx.vocabs = build_vocabs(TR.checked_graphs(iter_jsonl(ctx.splits / "train.jsonl"), "train", ctx.split_of),
                                  split="train")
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
    - dòng test chỉ thuộc E4-main (X1-main với phương pháp rq3-* của X-01), có ``final = true``, mỗi (phương pháp,
      seed) đúng một dòng; với phương pháp học, ``config_hash`` trùng cấu hình final trong ``configs/experiments/``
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
        want_exp = "X1-main" if r["method"] in RQ3_METHODS else "E4-main"
        if r["final"] != "true" or r["experiment"] != want_exp:
            issues.append(f"{tag}: dòng test phải là {want_exp} với final = true (đang {r['experiment']}, {r['final']})")
        if r["method"] in LEARNED + RQ3_METHODS:
            try:
                doc = load_final(ctx, r["method"])
                cfg = TR.resolve_config({**doc["config"], "train": {**doc["config"]["train"], "seed": int(r["seed"])}})
                if TR.config_hash(cfg) != r["config_hash"]:
                    issues.append(f"{tag}: config_hash {r['config_hash']} khác cấu hình final seed {r['seed']}")
            except (RunFullError, ValueError) as exc:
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
        samples = [ROOT / "data" / "samples" / "sbp_dataset.jsonl", ROOT / "data" / "samples" / "smartbugs_wild.jsonl"]
        report = _abs(args.report) if args.report else None
    if args.check:  # kiểm tra kỹ thuật: thư mục riêng, không chạm registry, cấu hình final hay báo cáo
        runs, results, exp_dir, report = runs / "check", results / "check", exp_dir / "check", None
    results.mkdir(parents=True, exist_ok=True)
    log = Log(results / "logs" / "run_full.log", echo=None if args.quiet else print)
    return Ctx(grid=args.grid, device=args.device, mock=args.mock, splits=splits, lock=lock, runs=runs,
               results=results, exp_dir=exp_dir, cache=cache, b1_dir=b1, audit=audit, samples=samples, report=report,
               log=log, max_epochs=args.max_epochs)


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
    if sum(map(bool, (args.reproduce, args.verify, args.check, args.post_train_agent, args.x01))) > 1:
        print("[LỖI] --verify, --reproduce, --check, --post-train-agent, --x01: mỗi lần chỉ dùng một", file=sys.stderr)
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
        if args.check:
            info = technical_check(ctx)
            ctx.log.close()
            print(json.dumps({k: info[k] for k in ("run", "memory", "estimate_seconds", "estimate_note")},
                             ensure_ascii=False, indent=1))
            return 0
        done = run_with_retry(ctx, fn=run_x01 if args.x01 else None)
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
