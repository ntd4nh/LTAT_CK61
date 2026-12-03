# Thống kê gỡ SBP và kiểm chứng biến thể (D-04)

Sinh bằng `python -m sbpvd.data.sbp_strip batch` từ `data/sbp_hits.jsonl` (D-03). Một biến thể = một tệp nguồn đã gỡ mọi SBP được nhận của một loại (P-02 mục 3.3, 4.2). Chỉ biến thể `ok` đi tiếp sang D-05.

## 1. Biến thể theo loại và trạng thái

| Loại | Biến thể | ok | strip_compile_failed | ast_diff_mismatch | strip_error | Tỷ lệ giữ | Hàm đã gỡ | Hàm trong biến thể ok |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R1a | 4624 | 4624 | 0 | 0 | 0 | 100.0% | 15574 | 15574 |
| R1b | 49 | 49 | 0 | 0 | 0 | 100.0% | 66 | 66 |
| **Tổng** | 4673 | 4673 | 0 | 0 | 0 | 100.0% | 15640 | 15640 |

## 2. Theo nguồn dữ liệu

| Nguồn | ok | strip_compile_failed | ast_diff_mismatch | strip_error |
| --- | --- | --- | --- | --- |
| sbp_dataset | 4213 | 0 | 0 | 0 |
| smartbugs_wild | 460 | 0 | 0 | 0 |

## 3. Biến thể bị loại theo lý do

Không có.

Thời gian chạy: 105.5 giây.
