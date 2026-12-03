"""Demo CLI (việc I-03, bản chuẩn bị trước khi có M-04 và D-02).

    python -m sbpvd.demo <tệp.sol> --checkpoint <đường dẫn> [--format text|json|html] [--out tệp] [--threshold 0.5]

Mã thoát: 0 thành công; 2 sai tham số; 3 không thấy tệp; 4 phiên bản solc không hỗ trợ; 5 lỗi biên dịch;
6 tệp không có hàm để phân tích; 7 chưa có bộ dự đoán (M-04).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sbpvd.demo.pipeline import DemoError, ExitCode, Scorer, analyze, compile_by_pragma, load_scorer
from sbpvd.demo.render import RENDERERS


def main(argv: list[str] | None = None, *, scorer: Scorer | None = None, compiler=compile_by_pragma) -> int:
    for stream in (sys.stdout, sys.stderr):  # console Windows mặc định cp1252: in tiếng Việt sẽ lỗi
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass
    parser = argparse.ArgumentParser(prog="python -m sbpvd.demo", description="Tìm câu lệnh nghi ngờ reentrancy trong một tệp .sol.")
    parser.add_argument("file", help="tệp .sol")
    parser.add_argument("--checkpoint", help="checkpoint của mô hình (M-04)")
    parser.add_argument("--format", choices=sorted(RENDERERS), default="text")
    parser.add_argument("--out", help="ghi kết quả vào tệp thay vì in ra")
    parser.add_argument("--threshold", type=float, default=None, help="ngưỡng điểm (mặc định: τ lưu trong checkpoint, tạm là 0.5)")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return ExitCode.USAGE if exc.code else ExitCode.OK
    try:
        report = analyze(args.file, compiler=compiler, scorer=scorer or load_scorer(args.checkpoint),
                         threshold=0.5 if args.threshold is None else args.threshold)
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
