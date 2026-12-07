# Phân tích cảnh báo nhầm và bỏ sót (E-05)

Sinh bằng `python -m sbpvd.eval.error_analysis report`. Không sửa tay. Giao thức: `docs/specs/error-analysis-protocol.md`.

> **Chưa có kết quả.** Cần: `run_full` chạy xong (bước 9 ghi `runs/analysis/error-samples.jsonl`); phiếu `results/analysis/error-causes.csv` đã điền và qua `check`.

## 1. Mẫu

(chưa chạy)

## 2. Nguyên nhân

(chưa chạy)

## 3. Nguyên nhân theo loại lời gọi

(chưa chạy)

## 4. Đối chiếu với kiểm tra nhãn (D-07)

(chưa chạy)

## 5. Chỉ số trên tập con đã kiểm tra tay (E5-audit)

(chưa chạy: cần `results/analysis.json` từ bước phân tích của `run_full`)

## 6. Ca minh họa

(chưa chạy)

## 7. Hạn chế của phân tích

- Mỗi nhóm chỉ có tối đa 30 mẫu: tỷ lệ theo nguyên nhân là ước lượng thô.
- Một người phân loại, không đo độ đồng thuận; mã được định nghĩa trước khi có kết quả (`error-analysis-protocol.md`).
- Mẫu lấy trên test chỉ để mô tả lỗi; không dùng để chọn ngưỡng, siêu tham số hay sửa mô hình.
