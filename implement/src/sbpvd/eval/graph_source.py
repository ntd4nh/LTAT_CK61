"""Tệp chứa hàm của một đồ thị ``graph-v1`` (sửa lỗi E-03; dùng chung cho B1, D-07, D-08, E-05).

Theo ``docs/specs/sbp-label-spec.md`` (bảng trường của mẫu, dòng ``file_path``, ĐX của D-05), ``file_path`` của mẫu
và của đồ thị là **tệp chính của đơn vị biên dịch**. Hàm có thể nằm trong một tệp được import. ``function_src``,
``src`` và ``span`` của nút tính trên **tệp chứa hàm**, là tệp có chỉ số nguồn ``function_src.split(":")[2]`` trong
lần biên dịch của D-02.

Đọc ``span`` như dòng của ``file_path`` là sai với các đồ thị đó: trên ``data-v1`` có 818/13.137 đồ thị test,
820/13.100 đồ thị val và 5.507/104.283 đồ thị train như vậy (đều không có nút nhãn 1).

Cách tìm tệp chứa hàm: dựng lại đơn vị biên dịch bằng D-02 (``slither_baseline.build_unit``, kể cả biến thể của
D-04), rồi lấy ``sorted(tên nguồn)[chỉ số nguồn]``. solc đánh chỉ số nguồn theo thứ tự tên nguồn đã sắp. Cách này đã được
đối chiếu với ``source_ref`` của D-05 trên cả 13.137 đồ thị test và khớp đủ 13.137.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class FunctionSource:
    name: str        # tên nguồn của tệp chứa hàm trong đơn vị biên dịch
    is_main: bool    # True khi hàm nằm ngay trong ``file_path`` của đồ thị
    path: Path       # tệp trên đĩa chứa đúng các byte đã đưa cho solc


class SourceResolver:
    """``resolver(graph)`` → ``FunctionSource``. Mỗi ``file_path`` chỉ dựng đơn vị biên dịch một lần."""

    def __init__(self, base: Path = ROOT):
        self.base = Path(base)
        self._units: dict[str, tuple[list[str], str, Path]] = {}

    def _unit(self, file_path: str) -> tuple[list[str], str, Path]:
        if file_path not in self._units:
            from sbpvd.eval.slither_baseline import build_unit

            unit, target = build_unit(file_path, self.base)
            self._units[file_path] = (sorted(unit.sources), target, Path(unit.root))
        return self._units[file_path]

    def __call__(self, graph: dict) -> FunctionSource:
        names, target, root = self._unit(graph["file_path"])
        index = int(graph["function_src"].split(":")[2])
        if not 0 <= index < len(names):
            raise ValueError(f"{graph['graph_id']}: chỉ số nguồn {index} ngoài {len(names)} tệp của đơn vị")
        name = names[index]
        if name == target:
            return FunctionSource(name, True, self.base / graph["file_path"])
        return FunctionSource(name, False, root / name)


def function_source(graph: dict, base: Path = ROOT) -> FunctionSource:
    """Tệp chứa hàm của một đồ thị (không cache; dùng ``SourceResolver`` khi xử lý nhiều đồ thị)."""
    return SourceResolver(base)(graph)
