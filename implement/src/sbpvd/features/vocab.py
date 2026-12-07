"""Từ vựng token AST (việc G-05). Đặc tả: P-04 mục 3.1 và 5.1, P-03 mục 4–5.

Hai từ vựng riêng, cho ``types`` (``nodeType``) và cho ``values`` (token chuẩn hóa) của cây AST con:

- chỉ xây từ **tập train**: ``build_vocabs`` từ chối mọi ``split`` khác ``"train"`` (P-04 mục 5.1, 5.2);
- token xuất hiện ít hơn ``min_freq`` lần (mặc định 2) thành ``<UNK>``;
- giá trị rỗng (``values[i] == ""``) thành ``<NONE>``;
- chỉ số 0 là ``<PAD>``, 1 là ``<UNK>``, 2 là ``<NONE>``; các token còn lại xếp theo tần suất giảm dần rồi theo chữ
  cái, nên cùng dữ liệu thì luôn ra cùng từ vựng;
- ``hash`` là 16 ký tự đầu của sha256 trên nội dung từ vựng. Checkpoint (M-03) lưu hash này; nạp checkpoint với
  từ vựng khác hash phải báo lỗi.

Dùng::

    vocabs = build_vocabs(train_graphs, split="train")
    vocabs.save("runs/x/vocab.json"); Vocabs.load("runs/x/vocab.json")
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

PAD, UNK, NONE = "<PAD>", "<UNK>", "<NONE>"
SPECIALS = (PAD, UNK, NONE)
FORMAT = "vocab-v1"


class VocabError(ValueError):
    """Xây hoặc nạp từ vựng sai cách (ví dụ từ tập không phải train)."""


@dataclass(frozen=True)
class Vocab:
    """Một từ vựng: ``itos[i]`` là token có chỉ số i."""

    itos: tuple[str, ...]
    stoi: dict[str, int] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        if tuple(self.itos[: len(SPECIALS)]) != SPECIALS:
            raise VocabError(f"từ vựng phải bắt đầu bằng {SPECIALS}")
        if len(set(self.itos)) != len(self.itos):
            raise VocabError("từ vựng có token trùng")
        object.__setattr__(self, "stoi", {t: i for i, t in enumerate(self.itos)})

    def __len__(self) -> int:
        return len(self.itos)

    def encode(self, token: str) -> int:
        if token == "":
            token = NONE
        return self.stoi.get(token, self.stoi[UNK])

    @classmethod
    def from_counter(cls, counter: Counter, min_freq: int) -> "Vocab":
        kept = sorted((t for t, c in counter.items() if c >= min_freq and t not in SPECIALS), key=lambda t: (-counter[t], t))
        return cls(SPECIALS + tuple(kept))


@dataclass(frozen=True)
class Vocabs:
    """Cặp từ vựng ``types`` và ``values`` cùng tham số đã dùng để xây."""

    types: Vocab
    values: Vocab
    min_freq: int

    @property
    def hash(self) -> str:
        payload = json.dumps({"format": FORMAT, "min_freq": self.min_freq, "types": list(self.types.itos),
                              "values": list(self.values.itos)}, ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    def to_dict(self) -> dict[str, Any]:
        return {"format": FORMAT, "hash": self.hash, "min_freq": self.min_freq,
                "types": list(self.types.itos), "values": list(self.values.itos)}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Vocabs":
        if d.get("format") != FORMAT:
            raise VocabError(f"định dạng từ vựng {d.get('format')!r} không phải {FORMAT}")
        vocabs = cls(Vocab(tuple(d["types"])), Vocab(tuple(d["values"])), int(d["min_freq"]))
        if d.get("hash") not in (None, vocabs.hash):
            raise VocabError(f"hash ghi trong tệp ({d['hash']}) khác hash tính lại ({vocabs.hash}): tệp đã bị sửa")
        return vocabs

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: str | Path) -> "Vocabs":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def count_tokens(graphs: Iterable[dict[str, Any]]) -> tuple[Counter, Counter]:
    """Đếm token ``types`` và ``values`` trên mọi nút (kể cả nút ảo, có token ``ENTRY``/``EXIT``)."""
    types, values = Counter(), Counter()
    for g in graphs:
        for node in g["nodes"]:
            types.update(node["ast"]["types"])
            values.update(v if v != "" else NONE for v in node["ast"]["values"])
    return types, values


def build_vocabs(graphs: Iterable[dict[str, Any]], *, split: str, min_freq: int = 2) -> Vocabs:
    """Xây từ vựng từ đồ thị của **tập train**. ``split`` bắt buộc và phải là ``"train"``.

    Tham số ``split`` buộc người gọi nói rõ đồ thị lấy từ tập nào, để không ai vô tình xây từ vựng trên
    validation hay test (rò rỉ dữ liệu, P-04 mục 5.2)."""
    if split != "train":
        raise VocabError(f"chỉ được xây từ vựng từ tập train, không phải {split!r} (P-04 mục 5.1)")
    if min_freq < 1:
        raise VocabError("min_freq phải ≥ 1")
    seen = 0

    def counted() -> Iterable[dict[str, Any]]:  # đọc theo luồng: không giữ cả tập train trong bộ nhớ (sửa M-03)
        nonlocal seen
        for g in graphs:
            seen += 1
            yield g

    types, values = count_tokens(counted())
    if not seen:
        raise VocabError("không có đồ thị nào để xây từ vựng")
    return Vocabs(Vocab.from_counter(types, min_freq), Vocab.from_counter(values, min_freq), min_freq)


def main(argv: list[str] | None = None) -> int:
    import argparse
    import sys

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    root = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(description="Xây từ vựng token AST từ đồ thị của tập train (G-05).")
    parser.add_argument("--graphs", required=True, help="tệp .jsonl đồ thị graph-v1 của tập train")
    parser.add_argument("--split", required=True, help='phải là "train"; tham số bắt buộc để không xây nhầm trên tập khác')
    parser.add_argument("--min-freq", type=int, default=2)
    parser.add_argument("--out", required=True, help="tệp từ vựng .json")
    args = parser.parse_args(argv)
    resolve = lambda p: Path(p) if Path(p).is_absolute() else root / p  # noqa: E731
    with open(resolve(args.graphs), encoding="utf-8") as f:
        graphs = [json.loads(line) for line in f if line.strip()]
    try:
        vocabs = build_vocabs(graphs, split=args.split, min_freq=args.min_freq)
    except VocabError as exc:
        print(f"LỖI: {exc}")
        return 1
    out = vocabs.save(resolve(args.out))
    print(f"Từ vựng {vocabs.hash}: {len(vocabs.types)} token types, {len(vocabs.values)} token values → {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
