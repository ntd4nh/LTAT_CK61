"""Đầu ra mong đợi của 5 mẫu demo (việc I-03).

    python -m sbpvd.demo.expected --checkpoint runs/smoke-mock/checkpoint.pt               # ghi demo/expected/
    python -m sbpvd.demo.expected --checkpoint <checkpoint final> --out results/demo --all-formats

- 4 mẫu do nhóm viết nằm ở ``demo/samples/*.sol``.
- Mẫu thứ 5 là một hợp đồng thuộc tập test của ``data-v1``. Mã của nó là dữ liệu của tác giả nên **không** được
  chép vào Git: ``demo/samples/d5_test_contract.json`` chỉ ghi đường dẫn trong ``data/`` và sha256. Máy không có
  ``data/`` thì bỏ qua mẫu này. Đầu ra mong đợi của mẫu 5 bỏ trường ``code`` (đoạn mã) vì cùng lý do, và
  ``--all-formats`` không ghi bản text, HTML của mẫu 5 (hai bản này in cả mã nguồn).

``demo/expected/`` gắn với **checkpoint mock cố định** của I-01 (``smoke_mock`` seed 0, 5 epoch, CPU): test
``tests/test_demo.py`` huấn luyện lại checkpoint đó rồi so khớp. Đầu ra với checkpoint final của E-04 do
``run_full`` ghi vào ``results/demo/``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from sbpvd.demo.pipeline import ROOT, DemoError, analyze, load_scorer
from sbpvd.demo.render import RENDERERS

SAMPLES = ROOT / "demo" / "samples"
EXPECTED = ROOT / "demo" / "expected"
D5_POINTER = SAMPLES / "d5_test_contract.json"


def samples(root: Path = ROOT) -> list[tuple[str, Path, bool]]:
    """[(tên, đường dẫn, có giữ đoạn mã không)]: 4 mẫu trong Git, rồi mẫu 5 nếu máy có ``data/`` đúng sha256."""
    out = [(p.stem, p, True) for p in sorted((root / "demo" / "samples").glob("*.sol"))]
    pointer = root / "demo" / "samples" / D5_POINTER.name
    if pointer.exists():
        info = json.loads(pointer.read_text(encoding="utf-8"))
        path = root / info["path"]
        if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == info["sha256"]:
            out.append((pointer.stem, path, False))
    return out


def report_json(path: Path, ckpt, *, keep_code: bool = True) -> dict[str, Any]:
    report = analyze(path, scorer=ckpt.scorer, threshold=ckpt.threshold)
    report.model = {"run_id": ckpt.run_id, "mock": ckpt.is_mock}
    data = report.as_json()
    if not keep_code:
        for f in data["findings"]:
            f.pop("code", None)
    return data


def write_all(checkpoint: str | Path | None, out: Path = EXPECTED, *, all_formats: bool = False,
              device: str = "cpu") -> list[str]:
    ckpt = load_scorer(checkpoint, device=device)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for name, path, keep in samples():
        data = report_json(path, ckpt, keep_code=keep)
        (out / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
                                          newline="\n")
        written.append(f"{name}.json")
        if all_formats and keep:  # text và HTML in cả mã nguồn: không ghi cho mẫu 5 (mã của tác giả)
            report = analyze(path, scorer=ckpt.scorer, threshold=ckpt.threshold)
            report.model = data["model"]
            for fmt in ("text", "html"):
                ext = "txt" if fmt == "text" else "html"
                (out / f"{name}.{ext}").write_text(RENDERERS[fmt](report), encoding="utf-8", newline="\n")
                written.append(f"{name}.{ext}")
    return written


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Ghi đầu ra mong đợi của 5 mẫu demo (I-03).")
    p.add_argument("--checkpoint", help="mặc định: checkpoint final, rồi checkpoint mock")
    p.add_argument("--out", default="demo/expected")
    p.add_argument("--all-formats", action="store_true", help="ghi cả .txt và .html (phương án dự phòng khi trình bày)")
    p.add_argument("--device", default="cpu")
    args = p.parse_args(argv)
    out = Path(args.out) if Path(args.out).is_absolute() else ROOT / args.out
    try:
        written = write_all(args.checkpoint, out, all_formats=args.all_formats, device=args.device)
    except DemoError as exc:
        print(f"[LỖI {int(exc.code)}] {exc.message}", file=sys.stderr)
        return int(exc.code)
    print(f"Đã ghi {len(written)} tệp vào {out}: {', '.join(written)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
