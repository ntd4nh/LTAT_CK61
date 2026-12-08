"""Registry của các lần chạy và khóa tập test (việc I-04, phục vụ E-04). Đặc tả: P-04 mục 5.2 và 8.4.

``results/registry.csv`` có một dòng cho mỗi lần đánh giá (một run trên một tập). 12 cột đầu là của P-05, giữ
nguyên thứ tự; các cột sau do E-04/I-04 thêm (P-04 mục 8.4 và phần [ĐX] của I-04):

- ``method``, ``gnn_type``, ``final``, ``statement_pr_auc``, ``candidate_f1``, ``contract_f1`` (P-04 mục 8.4);
- ``experiment`` (``E4-tune``, ``E4-main``, ``E4-repeat``, ``smoke``…), ``grid`` (``full``/``reduced``/``smoke``),
  ``threshold``, ``threshold_contract``, ``metrics_path``, ``predictions_path``, ``predictions_sha256``;
- ``valid`` (``true``/``false``) và ``note``: dòng không hợp lệ được **giữ lại**, chỉ đánh dấu và ghi lý do
  (P-04 mục 5.2, ý 3);
- ``architecture``: định danh kiến trúc của checkpoint (``models.ssgnn.architecture_id``, ví dụ
  ``paper/typeattn/stmt-types-v1``); trống với B0, B1. Cột thêm ở cuối nên registry cũ vẫn đọc được.

**Khóa tập test** (``check_test_allowed``): chỉ cho đánh giá trên test khi cấu hình có ``final: true`` và cặp
(phương pháp, seed) chưa có dòng test hợp lệ nào trong registry (P-04 mục 5.2, ý 1–2). Vi phạm thì báo
``TestLockError`` trước khi đọc tệp test.
"""

from __future__ import annotations

import csv
import io
import time
from pathlib import Path
from typing import Any, Callable, Iterable

P05_COLUMNS = ("run_id", "commit", "config_hash", "manifest_hash", "vocab_hash", "seed", "split", "statement_precision",
               "statement_recall", "statement_f1", "checkpoint_path", "checkpoint_sha256")
EXTRA_COLUMNS = ("method", "gnn_type", "final", "statement_pr_auc", "candidate_f1", "contract_f1", "experiment", "grid",
                 "threshold", "threshold_contract", "metrics_path", "predictions_path", "predictions_sha256", "valid",
                 "note", "architecture")
COLUMNS = P05_COLUMNS + EXTRA_COLUMNS


class RegistryError(ValueError):
    """Registry hỏng hoặc dòng ghi vào thiếu cột bắt buộc."""


class TestLockError(RegistryError):
    """Vi phạm quy tắc khóa tập test (P-04 mục 5.2)."""


def _fmt(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return repr(v)
    return str(v)


def read(path: str | Path) -> list[dict[str, str]]:
    """Mọi dòng của registry (thiếu tệp thì rỗng). Registry chỉ có 12 cột P-05 vẫn đọc được."""
    path = Path(path)
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        header = tuple(reader.fieldnames or ())
        if header[:len(P05_COLUMNS)] != P05_COLUMNS:
            raise RegistryError(f"{path}: 12 cột đầu phải đúng thứ tự của P-05 {P05_COLUMNS}, đang là {header}")
        return [{c: (row.get(c) or "") for c in COLUMNS} for row in reader]


def write(path: str | Path, rows: Iterable[dict[str, Any]]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    for row in rows:
        w.writerow({c: _fmt(row.get(c)) for c in COLUMNS})
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(buf.getvalue(), encoding="utf-8", newline="")
    _replace(tmp, path)


def _replace(tmp: Path, path: Path, tries: int = 8, sleep: Callable[[float], None] = time.sleep) -> None:
    """Thay ``path`` bằng ``tmp`` nguyên khối. Trên Windows, trình quét virus hay bộ đánh chỉ mục có thể đang mở
    ``path`` trong chốc lát, khi đó thay tệp báo PermissionError: thử lại vài lần (tổng chờ 7 giây) [ĐX]."""
    for i in range(tries):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if i == tries - 1:
                raise
            sleep(0.25 * (i + 1))


def append(path: str | Path, row: dict[str, Any]) -> dict[str, str]:
    """Thêm một dòng (cột lạ bị từ chối; ``valid`` mặc định ``true``). Trả về dòng đã chuẩn hóa."""
    unknown = set(row) - set(COLUMNS)
    if unknown:
        raise RegistryError(f"cột lạ: {sorted(unknown)}")
    for key in ("run_id", "split", "method"):
        if not row.get(key):
            raise RegistryError(f"thiếu cột {key}")
    rows = read(path)
    if any(r["run_id"] == row["run_id"] and r["split"] == row["split"] and r["valid"] != "false" for r in rows):
        raise RegistryError(f"đã có dòng hợp lệ cho run {row['run_id']} trên {row['split']}")
    norm = {c: _fmt(row.get(c)) for c in COLUMNS}
    norm["valid"] = norm["valid"] or "true"
    write(path, [*rows, norm])
    return norm


def find(rows: Iterable[dict[str, str]], **match: Any) -> list[dict[str, str]]:
    """Các dòng hợp lệ khớp mọi điều kiện ``cột=giá trị``."""
    want = {k: _fmt(v) for k, v in match.items()}
    return [r for r in rows if r["valid"] != "false" and all(r.get(k) == v for k, v in want.items())]


def invalidate(path: str | Path, run_id: str, split: str, reason: str) -> int:
    """Đánh dấu không hợp lệ (giữ dòng, ghi lý do). Trả về số dòng đã đổi."""
    rows = read(path)
    n = 0
    for r in rows:
        if r["run_id"] == run_id and r["split"] == split and r["valid"] != "false":
            r["valid"], r["note"] = "false", (r["note"] + "; " if r["note"] else "") + f"không hợp lệ: {reason}"
            n += 1
    write(path, rows)
    return n


def check_test_allowed(rows: Iterable[dict[str, str]], *, method: str, seed: int | None, final: bool,
                       config_hash: str | None = None, final_config_hash: str | None = None) -> None:
    """Báo ``TestLockError`` nếu không được đánh giá (``method``, ``seed``) trên test.

    - ``final`` phải là ``True`` (cấu hình đọc từ ``configs/experiments/`` có ``final: true``);
    - nếu có ``final_config_hash``: ``config_hash`` của run phải đúng bằng nó;
    - registry chưa có dòng test hợp lệ nào cho cùng (phương pháp, seed)."""
    if not final:
        raise TestLockError(f"{method}: cấu hình không có final: true, không được chạy trên test (P-04 mục 5.2, ý 1)")
    if final_config_hash is not None and config_hash != final_config_hash:
        raise TestLockError(f"{method}: config_hash {config_hash} khác cấu hình final {final_config_hash}")
    done = find(rows, method=method, seed=seed, split="test")
    if done:
        raise TestLockError(f"({method}, seed {seed}) đã có dòng test trong registry (run {done[0]['run_id']}); "
                            f"mỗi cặp chỉ chạy test một lần (P-04 mục 5.2, ý 2)")
