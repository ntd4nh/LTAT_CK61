#!/usr/bin/env bash
# Chạy toàn bộ thí nghiệm của đồ án (I-04, E-04) trên Linux hoặc macOS: từ data-v1 đến bảng kết quả.
# Bị ngắt thì chạy lại ĐÚNG lệnh cũ để chạy tiếp. Hướng dẫn đầy đủ: implement/docs/reproduce.md.
#
#   ./run-full.sh --check            # 1) kiểm tra kỹ thuật trên dữ liệu thật + ước tính thời gian (không đọc test)
#   ./run-full.sh --grid full        # 2) lưới đầy đủ của P-04 mục 6.1
#   ./run-full.sh --grid reduced     #    hoặc lưới thu gọn
#   ./run-full.sh --mock             # chạy thử trọn chuỗi trên dữ liệu giả
#   ./run-full.sh --x01 --grid reduced  # X-01 (so lớp GNN như RQ3 của bài báo), chỉ sau khi E-04 xong
#   ./run-full.sh --x08              # X-08 (SmartCheck), sau khi chạy sbpvd.eval.smartcheck_baseline
#   ./run-full.sh --x09              # X-09 (gộp 3 mô hình SS-GNN của E-04); không huấn luyện
#   ./run-full.sh --x05 --check      # X-05 (cạnh def-use): ước tính; bỏ --check để chạy (lưới full)
#   ./run-full.sh --x04 --check      # X-04 (tràn số): ước tính; chạy thật: --x04 --grid reduced
#
# Máy chủ qua SSH: chạy trong tmux hoặc screen để không bị ngắt khi mất kết nối.
# Các tham số khác (--device cpu, --post-train-agent, ...) được chuyển nguyên cho run_full.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
impl="$here/implement"
py="${PYTHON:-}"
if [ -z "$py" ]; then
  for c in "$impl/.venv/bin/python" "$impl/.venv/Scripts/python.exe"; do
    if [ -x "$c" ]; then py="$c"; break; fi
  done
fi
py="${py:-python3}"
export PYTHONIOENCODING=utf-8
export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-1}"

extra=()
for a in "$@"; do
  if [ "$a" = "--mock" ]; then extra=(--grid smoke --report-mock); fi
done

# Giữ máy không ngủ: systemd-inhibit (Linux) hoặc caffeinate (macOS), nếu có và được phép.
keep=()
if command -v systemd-inhibit >/dev/null 2>&1 && systemd-inhibit --what=sleep:idle --who=run-full.sh --why=check true >/dev/null 2>&1; then
  keep=(systemd-inhibit --what=sleep:idle --who=run-full.sh "--why=sbpvd run_full")
elif command -v caffeinate >/dev/null 2>&1; then
  keep=(caffeinate -i)
else
  echo "Không tự giữ máy thức được: hãy tắt chế độ ngủ thủ công." >&2
fi

echo "Python: $py"
echo "Lệnh:   python -m sbpvd.scripts.run_full $* ${extra[*]:-}   (trong implement/)"
cd "$impl"
set +e
${keep[@]+"${keep[@]}"} "$py" -m sbpvd.scripts.run_full "$@" ${extra[@]+"${extra[@]}"}
code=$?
set -e
if [ "$code" -eq 130 ]; then echo "Bị ngắt. Chạy lại đúng lệnh này để chạy tiếp."; fi
exit "$code"
