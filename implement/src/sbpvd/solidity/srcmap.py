"""Ánh xạ vị trí ``src`` của solc sang dòng–cột và trích đoạn mã (việc G-01).

Đặc tả P-03 mục 7 (``docs/specs/code-graph-spec.md``):

- ``src`` của solc có dạng ``start:length:file``, tính theo **byte UTF-8** của nội dung đã đưa cho solc;
- dòng đánh số từ 1, bằng số ký tự ``\\n`` đứng trước byte; tệp CRLF vẫn đúng vì ``\\n`` nằm cuối;
- cột đánh số từ 1, đếm theo **ký tự Unicode** trên dòng (tab là một ký tự);
- ``end_col`` là cột của ký tự cuối của ``src`` (tính cả nó).

Dùng::

    from sbpvd.solidity.srcmap import SourceText, Src
    text = SourceText(Path("a.sol").read_bytes())      # đọc BYTE, không đọc văn bản (giữ CRLF)
    text.span("252:17:0")      # Span(start_line=10, start_col=9, end_line=10, end_col=25)
    text.text("252:17:0")      # 'uint256 y = x + 1'

Nhiều tệp trong một lần biên dịch: ``SourceMap({file_index: SourceText})``; chỉ số tệp lấy từ
``output["sources"][path]["id"]`` của solc (``SolidityAst`` trong ``ast_loader`` tự dựng).
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from typing import Mapping, Union


class SrcError(ValueError):
    """``src`` không hợp lệ hoặc không khớp nội dung tệp (sai tệp, tệp bị đổi xuống dòng, …)."""


@dataclass(frozen=True, order=True)
class Src:
    """Byte span của solc."""

    start: int
    length: int
    file_index: int

    @classmethod
    def parse(cls, src: "SrcLike") -> "Src":
        if isinstance(src, Src):
            return src
        try:
            start, length, file_index = (int(x) for x in str(src).split(":"))
        except ValueError:
            raise SrcError(f"src không đúng dạng start:length:file: {src!r}") from None
        if start < 0 or length < 0:
            raise SrcError(f"src có số âm: {src!r}")
        return cls(start, length, file_index)

    @property
    def end(self) -> int:
        """Byte ngay sau byte cuối."""
        return self.start + self.length

    def contains(self, other: "SrcLike") -> bool:
        """``other`` nằm trọn trong span này (cùng tệp)."""
        o = Src.parse(other)
        return o.file_index == self.file_index and self.start <= o.start and o.end <= self.end

    def __str__(self) -> str:
        return f"{self.start}:{self.length}:{self.file_index}"


SrcLike = Union[str, Src]


@dataclass(frozen=True)
class Span:
    """Vị trí hiển thị theo đặc tả P-03 mục 7 (đều đánh số từ 1)."""

    start_line: int
    start_col: int
    end_line: int
    end_col: int

    def as_dict(self) -> dict[str, int]:
        """Dạng dùng trong ``graph-v1`` (trường ``span`` của nút)."""
        return {"start_line": self.start_line, "start_col": self.start_col,
                "end_line": self.end_line, "end_col": self.end_col}


class SourceText:
    """Nội dung một tệp nguồn (đúng các byte đã đưa cho solc) và bảng vị trí đầu dòng."""

    def __init__(self, data: bytes | str, path: str | None = None):
        self.data = data.encode("utf-8") if isinstance(data, str) else bytes(data)
        self.path = path
        starts = [0]
        pos = self.data.find(b"\n")
        while pos != -1:
            starts.append(pos + 1)
            pos = self.data.find(b"\n", pos + 1)
        self._line_starts = starts

    def __len__(self) -> int:
        return len(self.data)

    @property
    def line_count(self) -> int:
        return len(self._line_starts)

    def _check(self, src: Src) -> None:
        where = f" của {self.path}" if self.path else ""
        if src.end > len(self.data):
            raise SrcError(f"src {src} vượt quá độ dài tệp{where} ({len(self.data)} byte)")
        for pos in (src.start, src.end):
            if pos < len(self.data) and self.data[pos] & 0xC0 == 0x80:
                raise SrcError(f"src {src} cắt giữa một ký tự UTF-8{where}: có thể sai tệp hoặc tệp đã bị đổi")

    def line_of(self, offset: int) -> int:
        """Dòng (từ 1) chứa byte ``offset``."""
        return bisect_right(self._line_starts, offset)

    def line_start(self, line: int) -> int:
        """Byte đầu của dòng ``line`` (từ 1)."""
        return self._line_starts[line - 1]

    def col_of(self, offset: int) -> int:
        """Cột (từ 1, theo ký tự Unicode) của ký tự bắt đầu ở byte ``offset``."""
        start = self.line_start(self.line_of(offset))
        return len(self.data[start:offset].decode("utf-8", errors="replace")) + 1

    def span(self, src: SrcLike) -> Span:
        """``src`` → dòng–cột. ``src`` dài 0 cho span một điểm ở vị trí đầu."""
        s = Src.parse(src)
        self._check(s)
        start_line = self.line_of(s.start)
        start_col = self.col_of(s.start)
        if s.length == 0:
            return Span(start_line, start_col, start_line, start_col)
        end_line = self.line_of(s.end - 1)
        end_col = len(self.data[self.line_start(end_line):s.end].decode("utf-8", errors="replace"))
        return Span(start_line, start_col, end_line, end_col)

    def text(self, src: SrcLike) -> str:
        """Đoạn mã đúng theo ``src`` (giữ nguyên xuống dòng, kể cả ``\\r\\n``)."""
        s = Src.parse(src)
        self._check(s)
        return self.data[s.start:s.end].decode("utf-8", errors="replace")

    def line_text(self, line: int) -> str:
        """Nội dung dòng ``line`` (từ 1), bỏ ``\\n`` và ``\\r`` cuối dòng."""
        if not 1 <= line <= self.line_count:
            raise SrcError(f"dòng {line} nằm ngoài tệp (1…{self.line_count})")
        start = self._line_starts[line - 1]
        end = self._line_starts[line] - 1 if line < self.line_count else len(self.data)
        return self.data[start:end].decode("utf-8", errors="replace").rstrip("\r")

    def lines(self, src: SrcLike) -> list[str]:
        """Các dòng đầy đủ mà ``src`` phủ (dùng để tô sáng ở demo)."""
        sp = self.span(src)
        return [self.line_text(i) for i in range(sp.start_line, sp.end_line + 1)]


class SourceMap:
    """Nhiều tệp của cùng một lần biên dịch, tra theo chỉ số tệp trong ``src``."""

    def __init__(self, files: Mapping[int, SourceText]):
        self.files = dict(files)

    def __getitem__(self, file_index: int) -> SourceText:
        try:
            return self.files[file_index]
        except KeyError:
            raise SrcError(f"không có tệp số {file_index} trong lần biên dịch này "
                           f"(có {sorted(self.files)})") from None

    def file(self, src: SrcLike) -> SourceText:
        return self[Src.parse(src).file_index]

    def span(self, src: SrcLike) -> Span:
        return self.file(src).span(src)

    def text(self, src: SrcLike) -> str:
        return self.file(src).text(src)

    def lines(self, src: SrcLike) -> list[str]:
        return self.file(src).lines(src)
