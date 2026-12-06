"""Huấn luyện, chọn ngưỡng, lưu và nạp checkpoint (việc M-03). Đặc tả: P-04 mục 4 và 5.2.

Vòng huấn luyện cho SS-GNN, B2, B3 (M-02) trên đồ thị ``graph-v1`` đã tensor hóa (G-05):

- **Hàm mất mát:** ``BCEWithLogitsLoss(pos_weight = w₊)`` chỉ trên nút không ảo, ``w₊ = min(N_neg / N_pos, 50)``
  đếm trên tập train (mục 4.1).
- **Tối ưu:** Adam, ``weight_decay = 0``, cắt chuẩn gradient ở ``grad_clip``; lô ``batch_size`` đồ thị, xáo thứ tự
  mỗi epoch bằng bộ sinh số có seed (mục 4.2).
- **Dừng sớm:** mỗi epoch tính F1 mức câu lệnh trên validation ở ngưỡng cho F1 cao nhất; dừng khi F1 không tăng
  trong ``patience`` epoch liên tiếp; giữ trọng số của epoch có F1 cao nhất (mục 4.2).
- **Chọn ngưỡng:** sau khi huấn luyện, τ (mức câu lệnh) và τ_c (mức hợp đồng) chọn trên validation, duyệt mọi
  giá trị điểm, hòa thì lấy ngưỡng lớn hơn (mục 4.3). Không bao giờ chọn trên test.
- **Seed:** đặt cho ``random``, ``numpy`` (nếu có) và ``torch``; trên CPU chạy lại cùng cấu hình và seed ra cùng
  trọng số (mục 4.4).
- **Khóa tập test:** khi có split manifest (D-06), mọi đồ thị đưa vào phải thuộc đúng tập train hoặc validation
  của manifest, nếu không thì dừng với ``SplitLeakError`` (mục 5.2, ý 4). Không có manifest (dữ liệu giả) thì phải
  nói rõ bằng ``split_manifest=None`` và checkpoint ghi ``split_check = "skipped"``.

Checkpoint ``checkpoint-v1`` (một tệp ``.pt``, nạp được với ``weights_only=True``) gồm trọng số, cấu hình và hash
cấu hình, từ vựng và hash từ vựng, phiên bản schema, mã commit, τ, τ_c, epoch tốt nhất, chỉ số validation.
Nạp checkpoint với từ vựng khác hash thì báo ``CheckpointError`` ghi rõ hai hash.

Thư mục một lần chạy ``runs/<run_id>/``: ``checkpoint.pt``, ``vocab.json``, ``config.yaml`` (cấu hình đã điền mặc
định), ``train_log.jsonl`` (một dòng mỗi epoch), ``summary.json`` (các trường cho ``results/registry.csv``).

Dùng (trong ``implement/``)::

    python -m sbpvd.train.train --config configs/model/ssgnn.yaml \\
        --train data/graphs/train.jsonl --val data/graphs/val.jsonl --split-manifest data/splits/manifest.json
    python -m sbpvd.train.train --config configs/model/ssgnn.yaml \\
        --train data/mock/train.jsonl --val data/mock/val.jsonl --no-split-check      # chỉ cho dữ liệu giả
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import random
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

import torch
import yaml
from torch import Tensor, nn

from sbpvd.features import tensorize as T
from sbpvd.features.vocab import Vocabs, build_vocabs
from sbpvd.models import ssgnn as S

ROOT = Path(__file__).resolve().parents[3]
CHECKPOINT_FORMAT = "checkpoint-v1"
GRAPH_SCHEMA = "graph-v1"
PREDICTION_SCHEMA = "prediction-v1"
TRAIN_DEFAULTS: dict[str, Any] = {
    "lr": 0.001, "batch_size": 32, "max_epochs": 100, "patience": 10, "pos_weight_cap": 50, "grad_clip": 1.0,
    "seed": 0,
}
TRAIN_SPLITS = ("train", "val")
DEFAULT_RUNS = "runs"


class TrainError(ValueError):
    """Dữ liệu hoặc cấu hình huấn luyện không dùng được."""


class SplitLeakError(TrainError):
    """Đồ thị đưa vào huấn luyện không thuộc đúng tập train/validation của split manifest (P-04 mục 5.2)."""


class CheckpointError(ValueError):
    """Checkpoint hỏng, sai định dạng, hoặc không khớp từ vựng."""


# ---------------------------------------------------------------------------
# Cấu hình, seed, hash
# ---------------------------------------------------------------------------

def check_train_config(t: dict[str, Any]) -> dict[str, Any]:
    t = {**TRAIN_DEFAULTS, **(t or {})}
    unknown = set(t) - set(TRAIN_DEFAULTS)
    if unknown:
        raise S.ConfigError(f"khóa lạ trong train: {sorted(unknown)}")
    for key in ("batch_size", "max_epochs", "patience"):
        if not isinstance(t[key], int) or t[key] < 1:
            raise S.ConfigError(f"train.{key} phải là số nguyên ≥ 1")
    if not isinstance(t["seed"], int) or t["seed"] < 0:
        raise S.ConfigError("train.seed phải là số nguyên ≥ 0")
    for key in ("lr", "pos_weight_cap", "grad_clip"):
        if not isinstance(t[key], (int, float)) or t[key] < 0:
            raise S.ConfigError(f"train.{key} phải là số ≥ 0")
    if t["pos_weight_cap"] < 1:
        raise S.ConfigError("train.pos_weight_cap phải ≥ 1")
    return t


def resolve_config(cfg: dict[str, Any]) -> dict[str, Any]:
    """Cấu hình đầy đủ ``{"model": ..., "train": ...}`` đã điền mặc định và kiểm tra."""
    return {"model": S.check_model_config({**S.MODEL_DEFAULTS, **(cfg.get("model") or {})}),
            "train": check_train_config(cfg.get("train") or {})}


def config_hash(cfg: dict[str, Any]) -> str:
    payload = json.dumps(cfg, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def set_seed(seed: int) -> None:
    random.seed(seed)
    try:
        import numpy as np

        np.random.seed(seed)
    except ImportError:  # pragma: no cover - numpy đi kèm torch trên mọi máy của nhóm
        pass
    torch.manual_seed(seed)


def git_commit() -> str:
    """Mã commit hiện tại; thêm ``+dirty`` khi có tệp đã theo dõi bị sửa chưa commit."""
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True,
                              timeout=10).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, capture_output=True,
                               text=True, check=True, timeout=10).stdout.strip()
        return head + ("+dirty" if dirty else "")
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def file_sha256(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Khóa tập test (P-04 mục 5.2, ý 4)
# ---------------------------------------------------------------------------

def load_split_manifest(path: str | Path) -> tuple[dict[str, str], str]:
    """Đọc split manifest của D-06: ``{"samples": {sample_id: "train" | "val" | "test"}, ...}`` [ĐX].

    Trả về (bảng sample_id → tập, sha256 của tệp)."""
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    samples = data.get("samples") if isinstance(data, dict) else None
    if not isinstance(samples, dict) or not samples:
        raise TrainError(f"{path}: split manifest phải có khóa 'samples' là bảng sample_id → tập")
    bad = sorted({v for v in samples.values() if v not in ("train", "val", "test")})
    if bad:
        raise TrainError(f"{path}: tên tập lạ {bad}")
    return samples, file_sha256(path)


def check_split(graphs: Iterable[dict[str, Any]], expected: str, manifest: dict[str, str]) -> int:
    """Mọi đồ thị phải thuộc tập ``expected`` (``train`` hoặc ``val``) trong manifest. Trả về số đồ thị đã kiểm tra."""
    if expected not in TRAIN_SPLITS:
        raise SplitLeakError(f"mã huấn luyện chỉ đọc train và val, không đọc {expected!r}")
    n = 0
    for g in graphs:
        n += 1
        sid = g.get("sample_id") or g["graph_id"]
        actual = manifest.get(sid)
        if actual is None:
            raise SplitLeakError(f"đồ thị {g['graph_id']} (sample_id {sid}) không có trong split manifest")
        if actual != expected:
            raise SplitLeakError(f"đồ thị {g['graph_id']} thuộc tập {actual!r} theo split manifest, "
                                 f"không được đưa vào {expected!r}")
    return n


# ---------------------------------------------------------------------------
# Chọn ngưỡng (P-04 mục 4.3)
# ---------------------------------------------------------------------------

def best_f1_threshold(labels: Sequence[int], scores: Sequence[float]) -> tuple[float, float]:
    """(τ, F1) với τ là giá trị điểm cho F1 cao nhất khi dự đoán dương mọi điểm ≥ τ. Hòa thì lấy τ lớn hơn.

    Không có nhãn dương thì F1 ở mọi ngưỡng là 0 (không xác định) và τ là điểm lớn nhất. Tính một lượt sau khi
    sắp xếp (O(n log n)), để chạy được mỗi epoch trên validation thật."""
    if len(labels) != len(scores):
        raise TrainError("labels và scores khác độ dài")
    if not len(scores):
        raise TrainError("không có điểm nào để chọn ngưỡng")
    s = torch.as_tensor(list(scores), dtype=torch.float64)
    y = torch.as_tensor(list(labels), dtype=torch.float64)
    order = torch.argsort(s, descending=True, stable=True)
    s, y = s[order], y[order]
    tp = torch.cumsum(y, 0)
    fp = torch.cumsum(1 - y, 0)
    last = torch.ones_like(s, dtype=torch.bool)
    last[:-1] = s[:-1] != s[1:]  # vị trí cuối của mỗi nhóm điểm bằng nhau
    tp, fp, thr = tp[last], fp[last], s[last]
    n_pos = float(y.sum())
    if n_pos == 0:
        return float(thr[0]), 0.0
    f1 = 2 * tp / (2 * tp + fp + (n_pos - tp))
    k = int(torch.argmax(f1))  # argmax trả về vị trí đầu tiên của giá trị lớn nhất = ngưỡng lớn hơn
    return float(thr[k]), float(f1[k])


def contract_scores(per_graph: Sequence[tuple[tuple[str, str], Sequence[int], Sequence[float]]]
                    ) -> tuple[list[int], list[float]]:
    """Gom theo (file_path, contract): gold = có nút nhãn 1, score = điểm lớn nhất (P-04 mục 7.3)."""
    gold: dict[tuple[str, str], int] = {}
    best: dict[tuple[str, str], float] = {}
    for key, labels, scores in per_graph:
        if not len(scores):
            continue
        gold[key] = max(gold.get(key, 0), int(any(int(y) == 1 for y in labels)))
        best[key] = max(best.get(key, float("-inf")), max(scores))
    keys = sorted(best)
    return [gold[k] for k in keys], [best[k] for k in keys]


# ---------------------------------------------------------------------------
# Dữ liệu
# ---------------------------------------------------------------------------

@dataclass
class GraphSet:
    """Đồ thị đã tensor hóa, kèm (file_path, contract) của từng đồ thị cho mức hợp đồng."""

    items: list[T.CodeGraphData]
    contracts: list[tuple[str, str]]

    @classmethod
    def build(cls, graphs: Sequence[dict[str, Any]], vocabs: Vocabs) -> "GraphSet":
        for g in graphs:
            version = g.get("schema_version", GRAPH_SCHEMA)
            if version != GRAPH_SCHEMA:
                raise TrainError(f"đồ thị {g.get('graph_id')}: schema {version!r}, mô hình chỉ nhận {GRAPH_SCHEMA}")
        return cls(T.tensorize(graphs, vocabs), [(g["file_path"], g["contract"]) for g in graphs])

    def __len__(self) -> int:
        return len(self.items)


def count_labels(items: Iterable[T.CodeGraphData]) -> tuple[int, int]:
    """(số nút nhãn 1, số nút nhãn 0), chỉ đếm nút không ảo."""
    pos = neg = 0
    for d in items:
        y = d.y[d.stmt_mask]
        pos += int((y == 1).sum())
        neg += int((y == 0).sum())
    return pos, neg


def pos_weight(items: Iterable[T.CodeGraphData], cap: float) -> float:
    """w₊ = min(N_neg / N_pos, cap) trên tập train (P-04 mục 4.1)."""
    pos, neg = count_labels(items)
    if pos == 0:
        raise TrainError("tập train không có nút nhãn 1 nào: không huấn luyện được bộ phát hiện")
    return min(neg / pos, float(cap))


def masked_loss(logits: Tensor, batch, loss_fn: nn.Module) -> tuple[Tensor, int]:
    """(loss, số nút đã tính) chỉ trên nút không ảo (``stmt_mask``); nút ảo có nhãn −1 bị bỏ qua (P-04 mục 2)."""
    mask = batch.stmt_mask
    n = int(mask.sum())
    if n == 0:
        return logits.sum() * 0.0, 0
    return loss_fn(logits[mask], batch.y[mask].float()), n


def batches(items: Sequence[T.CodeGraphData], batch_size: int, order: Sequence[int] | None = None):
    idx = list(order) if order is not None else list(range(len(items)))
    for i in range(0, len(idx), batch_size):
        yield T.collate([items[j] for j in idx[i:i + batch_size]])


@torch.no_grad()
def logits_items(model: nn.Module, items: Sequence[T.CodeGraphData], batch_size: int,
                 device: str | torch.device = "cpu") -> list[Tensor]:
    """Logit của mọi nút câu lệnh (kể cả nút ảo) của từng đồ thị, theo đúng thứ tự ``items``, ở chế độ eval."""
    was_training = model.training
    model.eval()
    out: list[Tensor] = []
    try:
        for batch in batches(items, batch_size):
            batch = batch.to(device)
            logits = model(batch).cpu()
            out.extend(logits.split(torch.diff(batch.ptr).tolist()))
    finally:
        model.train(was_training)
    return out


def score_items(model: nn.Module, items: Sequence[T.CodeGraphData], batch_size: int,
                device: str | torch.device = "cpu") -> list[Tensor]:
    """Xác suất p(v) = σ(logit) cho mọi nút câu lệnh của từng đồ thị.

    Train (chọn τ trên validation) và M-04 (dự đoán) cùng dùng hàm này với cùng ``batch_size``, nên cùng một đồ
    thị cho ra cùng điểm đến từng bit."""
    return [torch.sigmoid(x) for x in logits_items(model, items, batch_size, device)]


def evaluate(model: nn.Module, data: GraphSet, batch_size: int, device: str | torch.device,
             loss_fn: nn.Module | None = None) -> dict[str, Any]:
    """F1 tốt nhất mức câu lệnh và mức hợp đồng trên một tập (dùng cho validation), kèm τ, τ_c và loss."""
    all_logits = logits_items(model, data.items, batch_size, device)
    labels: list[int] = []
    scores: list[float] = []
    per_graph = []
    loss_sum = 0.0
    n = 0
    for d, x, key in zip(data.items, all_logits, data.contracts):
        y = d.y[d.stmt_mask]
        logit = x[d.stmt_mask]
        s = torch.sigmoid(x)[d.stmt_mask]  # cùng phép tính với score_items (M-04): điểm trùng từng bit
        labels += y.tolist()
        scores += s.tolist()
        per_graph.append((key, y.tolist(), s.tolist()))
        if loss_fn is not None and logit.numel():
            loss_sum += float(loss_fn(logit, y.float())) * logit.numel()
            n += logit.numel()
    tau, f1 = best_f1_threshold(labels, scores)
    c_gold, c_score = contract_scores(per_graph)
    tau_c, f1_c = best_f1_threshold(c_gold, c_score)
    return {"f1": f1, "threshold": tau, "contract_f1": f1_c, "threshold_contract": tau_c,
            "loss": loss_sum / n if n else None, "positives": int(sum(labels)), "statements": len(labels),
            "contracts": len(c_gold)}


# ---------------------------------------------------------------------------
# Huấn luyện
# ---------------------------------------------------------------------------

@dataclass
class TrainResult:
    model: S.SSGNN
    vocabs: Vocabs
    checkpoint: dict[str, Any]
    log: list[dict[str, Any]]


def train_model(cfg: dict[str, Any], train_graphs: Sequence[dict[str, Any]], val_graphs: Sequence[dict[str, Any]], *,
                split_manifest: dict[str, str] | None, manifest_hash: str | None = None, vocabs: Vocabs | None = None,
                min_freq: int = 2, run_id: str | None = None, device: str = "cpu",
                on_epoch: Callable[[dict[str, Any]], None] | None = None) -> TrainResult:
    """Huấn luyện một mô hình theo ``cfg`` (``{"model": ..., "train": ...}``) và trả về mô hình ở epoch tốt nhất
    cùng checkpoint (chưa ghi ra đĩa; dùng ``save_checkpoint``).

    ``split_manifest`` bắt buộc phải truyền: bảng sample_id → tập (từ ``load_split_manifest``), hoặc ``None`` để nói
    rõ là bỏ qua kiểm tra (chỉ cho dữ liệu giả)."""
    cfg = resolve_config(cfg)
    t = cfg["train"]
    if not train_graphs:
        raise TrainError("không có đồ thị train")
    if not val_graphs:
        raise TrainError("không có đồ thị validation (cần để dừng sớm và chọn ngưỡng)")
    if split_manifest is not None:
        check_split(train_graphs, "train", split_manifest)
        check_split(val_graphs, "val", split_manifest)

    set_seed(t["seed"])
    if vocabs is None:
        vocabs = build_vocabs(train_graphs, split="train", min_freq=min_freq)
    train_set = GraphSet.build(train_graphs, vocabs)
    val_set = GraphSet.build(val_graphs, vocabs)
    w_pos = pos_weight(train_set.items, t["pos_weight_cap"])

    set_seed(t["seed"])  # khởi tạo trọng số chỉ phụ thuộc seed, không phụ thuộc việc dựng dữ liệu ở trên
    model = S.build_model(cfg["model"], vocabs).to(device)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(w_pos, device=device))
    report_loss = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(w_pos))
    opt = torch.optim.Adam(model.parameters(), lr=t["lr"], weight_decay=0.0)
    shuffle = torch.Generator().manual_seed(t["seed"])

    log: list[dict[str, Any]] = []
    best_f1 = float("-inf")
    best_state: dict[str, Tensor] | None = None
    best_epoch = 0
    stale = 0
    for epoch in range(1, t["max_epochs"] + 1):
        started = time.perf_counter()
        model.train()
        total, count = 0.0, 0
        order = torch.randperm(len(train_set), generator=shuffle).tolist()
        for batch in batches(train_set.items, t["batch_size"], order):
            batch = batch.to(device)
            loss, n = masked_loss(model(batch), batch, loss_fn)
            if n == 0:
                continue
            opt.zero_grad(set_to_none=True)
            loss.backward()
            if t["grad_clip"] > 0:
                nn.utils.clip_grad_norm_(model.parameters(), t["grad_clip"])
            opt.step()
            total += loss.detach().item() * n
            count += n
        val = evaluate(model, val_set, t["batch_size"], device, report_loss)
        improved = val["f1"] > best_f1
        if improved:
            best_f1, best_epoch, stale = val["f1"], epoch, 0
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        else:
            stale += 1
        row = {"epoch": epoch, "train_loss": total / count if count else None, "val_loss": val["loss"],
               "val_f1": val["f1"], "val_threshold": val["threshold"], "val_contract_f1": val["contract_f1"],
               "best_epoch": best_epoch, "seconds": round(time.perf_counter() - started, 3)}
        log.append(row)
        if on_epoch is not None:
            on_epoch(row)
        if stale >= t["patience"]:
            break

    assert best_state is not None
    model.load_state_dict(best_state)
    model.eval()
    final = evaluate(model, val_set, t["batch_size"], device, report_loss)
    run_id = run_id or default_run_id(cfg, vocabs)
    ckpt = {
        "format": CHECKPOINT_FORMAT,
        "run_id": run_id,
        "method": cfg["model"]["variant"],
        "seed": t["seed"],
        "config": cfg,
        "config_hash": config_hash(cfg),
        "vocab": vocabs.to_dict(),
        "vocab_hash": vocabs.hash,
        "schema_versions": {"graph": GRAPH_SCHEMA, "prediction": PREDICTION_SCHEMA, "vocab": vocabs.to_dict()["format"]},
        "commit": git_commit(),
        "threshold": final["threshold"],
        "threshold_contract": final["threshold_contract"],
        "best_epoch": best_epoch,
        "epochs_run": len(log),
        "val": {k: final[k] for k in ("f1", "contract_f1", "loss", "positives", "statements", "contracts")},
        "pos_weight": w_pos,
        "split_check": "manifest" if split_manifest is not None else "skipped",
        "split_manifest_hash": manifest_hash,
        "data": {"train_graphs": len(train_set), "val_graphs": len(val_set),
                 "train_positives": count_labels(train_set.items)[0]},
        "versions": {"python": platform.python_version(), "torch": str(torch.__version__),  # TorchVersion → str
                     "torch_geometric": _pyg_version()},
        "model_state": {k: v.detach().cpu() for k, v in model.state_dict().items()},
    }
    return TrainResult(model, vocabs, ckpt, log)


def _pyg_version() -> str:
    import torch_geometric

    return str(torch_geometric.__version__)


def default_run_id(cfg: dict[str, Any], vocabs: Vocabs) -> str:
    """``<variant>-s<seed>-<hash cấu hình 8 ký tự>-<hash từ vựng 8 ký tự>``: cùng cấu hình và dữ liệu thì cùng tên."""
    return f"{cfg['model']['variant']}-s{cfg['train']['seed']}-{config_hash(cfg)[:8]}-{vocabs.hash[:8]}"


# ---------------------------------------------------------------------------
# Lưu và nạp checkpoint
# ---------------------------------------------------------------------------

def save_checkpoint(ckpt: dict[str, Any], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(ckpt, path)
    return path


def load_checkpoint(path: str | Path, vocabs: Vocabs | None = None, device: str = "cpu"
                    ) -> tuple[S.SSGNN, Vocabs, dict[str, Any]]:
    """Nạp checkpoint → (mô hình ở chế độ eval, từ vựng, phần thông tin còn lại của checkpoint).

    ``vocabs``: từ vựng người gọi định dùng để tensor hóa đồ thị. Nếu hash khác hash ghi trong checkpoint thì báo
    ``CheckpointError``, vì chỉ số token sẽ trỏ sai embedding mà mô hình vẫn chạy được, cho kết quả sai âm thầm."""
    path = Path(path)
    try:
        ckpt = torch.load(path, map_location="cpu", weights_only=True)
    except Exception as exc:  # noqa: BLE001 - mọi lỗi đọc đều quy về một loại lỗi rõ ràng
        raise CheckpointError(f"{path}: không đọc được checkpoint ({exc})") from exc
    if not isinstance(ckpt, dict) or ckpt.get("format") != CHECKPOINT_FORMAT:
        raise CheckpointError(f"{path}: không phải checkpoint {CHECKPOINT_FORMAT}")
    if ckpt["schema_versions"].get("graph") != GRAPH_SCHEMA:
        raise CheckpointError(f"{path}: checkpoint dựng cho {ckpt['schema_versions'].get('graph')}, "
                              f"mã hiện tại dùng {GRAPH_SCHEMA}")
    try:
        stored = Vocabs.from_dict(ckpt["vocab"])
    except ValueError as exc:  # VocabError: định dạng sai hoặc hash ghi trong từ vựng không khớp nội dung
        raise CheckpointError(f"{path}: từ vựng lưu trong checkpoint hỏng ({exc})") from exc
    if stored.hash != ckpt["vocab_hash"]:
        raise CheckpointError(f"{path}: từ vựng trong checkpoint có hash {stored.hash}, khác vocab_hash ghi kèm "
                              f"{ckpt['vocab_hash']}: checkpoint đã bị sửa")
    if vocabs is not None and vocabs.hash != ckpt["vocab_hash"]:
        raise CheckpointError(f"từ vựng không khớp checkpoint: checkpoint {path} huấn luyện với từ vựng hash "
                              f"{ckpt['vocab_hash']}, nhưng từ vựng đưa vào có hash {vocabs.hash}. Dùng vocab.json "
                              f"trong cùng thư mục run, hoặc bỏ tham số từ vựng để dùng từ vựng lưu trong checkpoint")
    if config_hash(ckpt["config"]) != ckpt["config_hash"]:
        raise CheckpointError(f"{path}: cấu hình trong checkpoint không khớp config_hash")
    model = S.build_model(ckpt["config"]["model"], stored)
    try:
        model.load_state_dict(ckpt["model_state"])
    except RuntimeError as exc:
        raise CheckpointError(f"{path}: trọng số không khớp cấu hình mô hình ({exc})") from exc
    model.to(device).eval()
    meta = {k: v for k, v in ckpt.items() if k != "model_state"}
    return model, stored, meta


# ---------------------------------------------------------------------------
# Thư mục run và dòng lệnh
# ---------------------------------------------------------------------------

def read_graphs(path: str | Path) -> list[dict[str, Any]]:
    return T.read_graphs(path)


def write_run(result: TrainResult, run_dir: str | Path, *, train_path: str | Path | None = None,
              val_path: str | Path | None = None) -> dict[str, Any]:
    """Ghi ``checkpoint.pt``, ``vocab.json``, ``config.yaml``, ``train_log.jsonl``, ``summary.json``."""
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    ckpt = result.checkpoint
    if train_path is not None:
        ckpt["data"]["train_sha256"] = file_sha256(train_path)
    if val_path is not None:
        ckpt["data"]["val_sha256"] = file_sha256(val_path)
    ckpt_path = save_checkpoint(ckpt, run_dir / "checkpoint.pt")
    result.vocabs.save(run_dir / "vocab.json")
    (run_dir / "config.yaml").write_text(yaml.safe_dump(ckpt["config"], sort_keys=False, allow_unicode=True),
                                         encoding="utf-8")
    with open(run_dir / "train_log.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for row in result.log:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    summary = {
        "run_id": ckpt["run_id"], "method": ckpt["method"], "commit": ckpt["commit"],
        "config_hash": ckpt["config_hash"], "manifest_hash": ckpt["split_manifest_hash"],
        "vocab_hash": ckpt["vocab_hash"], "seed": ckpt["seed"], "split_check": ckpt["split_check"],
        "threshold": ckpt["threshold"], "threshold_contract": ckpt["threshold_contract"],
        "best_epoch": ckpt["best_epoch"], "epochs_run": ckpt["epochs_run"], "val": ckpt["val"],
        "pos_weight": ckpt["pos_weight"], "data": ckpt["data"],
        "checkpoint_path": ckpt_path.as_posix(), "checkpoint_sha256": file_sha256(ckpt_path),
    }
    (run_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Huấn luyện SS-GNN/B2/B3 và lưu checkpoint (M-03).")
    parser.add_argument("--config", required=True, help="configs/model/ssgnn.yaml | b2.yaml | b3.yaml")
    parser.add_argument("--train", required=True, help="tệp .jsonl đồ thị graph-v1 của tập train")
    parser.add_argument("--val", required=True, help="tệp .jsonl đồ thị graph-v1 của tập validation")
    check = parser.add_mutually_exclusive_group(required=True)
    check.add_argument("--split-manifest", help="split manifest của D-06 (data/splits/manifest.json)")
    check.add_argument("--no-split-check", action="store_true",
                       help="bỏ kiểm tra split manifest; chỉ dùng cho dữ liệu giả, checkpoint ghi split_check=skipped")
    parser.add_argument("--vocab", help="dùng từ vựng có sẵn thay vì xây từ --train")
    parser.add_argument("--min-freq", type=int, default=2, help="ngưỡng tần suất khi xây từ vựng (P-04 mục 5.1: 2)")
    parser.add_argument("--run-id", help="mặc định <variant>-s<seed>-<hash cấu hình>-<hash từ vựng>")
    parser.add_argument("--runs-dir", default=DEFAULT_RUNS, help=f"thư mục chứa các run (mặc định {DEFAULT_RUNS})")
    parser.add_argument("--seed", type=int, help="ghi đè train.seed")
    parser.add_argument("--max-epochs", type=int, help="ghi đè train.max_epochs")
    parser.add_argument("--device", default="cpu", help="cpu | cuda")
    parser.add_argument("--overwrite", action="store_true", help="cho ghi đè thư mục run đã có checkpoint")
    args = parser.parse_args(argv)

    resolve = lambda p: Path(p) if Path(p).is_absolute() else ROOT / p  # noqa: E731
    try:
        cfg = S.load_config(args.config)
        cfg.setdefault("train", {})
        if args.seed is not None:
            cfg["train"]["seed"] = args.seed
        if args.max_epochs is not None:
            cfg["train"]["max_epochs"] = args.max_epochs
        cfg = resolve_config(cfg)
        manifest, manifest_hash = (None, None)
        if args.split_manifest:
            manifest, manifest_hash = load_split_manifest(resolve(args.split_manifest))
        train_path, val_path = resolve(args.train), resolve(args.val)
        vocabs = Vocabs.load(resolve(args.vocab)) if args.vocab else None
        if args.no_split_check:
            print("CẢNH BÁO: không kiểm tra split manifest (--no-split-check); chỉ dùng cho dữ liệu giả.")
        result = train_model(
            cfg, read_graphs(train_path), read_graphs(val_path), split_manifest=manifest, manifest_hash=manifest_hash,
            vocabs=vocabs, min_freq=args.min_freq, run_id=args.run_id, device=args.device,
            on_epoch=lambda r: print(f"epoch {r['epoch']:3d}  train_loss {r['train_loss']:.4f}  val_f1 {r['val_f1']:.4f}"
                                     f"  τ {r['val_threshold']:.4f}  best {r['best_epoch']}  {r['seconds']:.1f}s"))
        run_dir = resolve(args.runs_dir) / result.checkpoint["run_id"]
        if (run_dir / "checkpoint.pt").exists() and not args.overwrite:
            raise TrainError(f"{run_dir} đã có checkpoint; thêm --overwrite hoặc đổi --run-id")
        summary = write_run(result, run_dir, train_path=train_path, val_path=val_path)
    except (ValueError, OSError) as exc:  # TrainError, ConfigError, CheckpointError, VocabError, JSON hỏng
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
