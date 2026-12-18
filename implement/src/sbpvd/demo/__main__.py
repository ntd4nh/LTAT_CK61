"""Demo CLI (việc I-03).

    python -m sbpvd.demo <tệp.sol> [--checkpoint <đường dẫn>] [--format text|json|html] [--out tệp] [--threshold τ]

Không đưa ``--checkpoint`` thì dùng checkpoint final do ``run_full`` ghi (``results/final-checkpoint.json``); chưa
có thì dùng checkpoint mock của I-01 và in cảnh báo. Ngưỡng mặc định là τ lưu trong checkpoint.

Mã thoát: 0 thành công; 2 sai tham số; 3 không thấy tệp; 4 phiên bản solc không hỗ trợ; 5 lỗi biên dịch;
6 tệp không có hàm để phân tích; 7 không có hoặc không nạp được checkpoint (M-04).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sbpvd.demo.pipeline import DemoError, ExitCode, Scorer, analyze, compile_with_d02, load_ensemble, load_scorer
from sbpvd.demo.render import RENDERERS


def main(argv: list[str] | None = None, *, scorer: Scorer | None = None, compiler=compile_with_d02) -> int:
    for stream in (sys.stdout, sys.stderr):  # console Windows mặc định cp1252: in tiếng Việt sẽ lỗi
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass
    parser = argparse.ArgumentParser(prog="python -m sbpvd.demo", description="Tìm câu lệnh nghi ngờ reentrancy trong một tệp .sol.")
    parser.add_argument("file", help="tệp .sol")
    parser.add_argument("--checkpoint", help="checkpoint của mô hình (M-04)")
    parser.add_argument("--ensemble", action="store_true",
                        help="dùng bộ gộp 3 mô hình của X-09 (đa số 2/3) thay cho một checkpoint")
    parser.add_argument("--format", choices=sorted(RENDERERS), default="text")
    parser.add_argument("--out", help="ghi kết quả vào tệp thay vì in ra")
    parser.add_argument("--threshold", type=float, default=None, help="ngưỡng điểm (mặc định: τ lưu trong checkpoint)")
    parser.add_argument("--device", default="cpu", help="cpu | cuda")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return ExitCode.USAGE if exc.code else ExitCode.OK
    if args.ensemble and args.checkpoint:
        print("[LỖI] --ensemble và --checkpoint: chỉ dùng một", file=sys.stderr)
        return ExitCode.USAGE
    try:
        model: dict = {"run_id": "scorer-truyen-vao", "mock": False}
        tau = 0.5
        if scorer is None:
            ckpt = load_ensemble(device=args.device) if args.ensemble else load_scorer(args.checkpoint, device=args.device)
            scorer, tau, model = ckpt.scorer, ckpt.threshold, {"run_id": ckpt.run_id, "mock": ckpt.is_mock}
        report = analyze(args.file, compiler=compiler, scorer=scorer,
                         threshold=tau if args.threshold is None else args.threshold)
        report.model = model
    except DemoError as exc:
        print(f"[LỖI {int(exc.code)}] {exc.message}", file=sys.stderr)
        return exc.code
    text = RENDERERS[args.format](report)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8", newline="\n")
        print(f"Đã ghi {args.format} vào {args.out}")
    else:
        sys.stdout.write(text)
    return ExitCode.OK


if __name__ == "__main__":
    sys.exit(main())
