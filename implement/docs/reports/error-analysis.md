# Phân tích cảnh báo nhầm và bỏ sót (E-05)

Sinh bằng `python -m sbpvd.eval.error_analysis report`. Không sửa tay. Giao thức: `docs/specs/error-analysis-protocol.md`.

> **Chưa có kết quả.** Cần: phiếu `results/analysis/error-causes.csv` đã điền và qua `check`.

## 1. Mẫu

Lấy trên test của `data-v1`, với run final trong registry: tối đa 30 FP (dự đoán 1, nhãn 0) và 30 FN (dự đoán 0, nhãn 1) mỗi phương pháp, ngẫu nhiên có seed sau khi sắp theo câu lệnh.

| Phương pháp | Run | FP | FN |
| --- | --- | ---: | ---: |
| SS-GNN | `tune-ssgnn-16-75f279ea` | 30 | 30 |
| B0b | `b0b-data-v1` | 30 | 30 |

## 2. Nguyên nhân

(chưa chạy)

## 3. Nguyên nhân theo loại lời gọi

(chưa chạy)

## 4. Đối chiếu với kiểm tra nhãn (D-07)

(chưa chạy)

## 5. Chỉ số trên tập con đã kiểm tra tay (E5-audit)

Tập con là 150 câu lệnh test đã kiểm tra tay ở D-07 (75 nhãn 1, 75 nhãn 0 có lời gọi ra ngoài). Tập này phân tầng, không đại diện cho cả tập test, nên chỉ dùng để so cùng một dự đoán với hai loại nhãn: nhãn tự động và nhãn tay. Mục `loi_anh_xa` của D-07 không có nhãn tay và bị loại.

| Phương pháp | Seed | Run | Số câu lệnh | F1 (nhãn tự động) | P (nhãn tay) | R (nhãn tay) | F1 (nhãn tay) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| SS-GNN | 0 | `tune-ssgnn-16-75f279ea` | 150 | 0,557 | 0,050 | 0,500 | 0,091 |
| SS-GNN | 1 | `main-ssgnn-s1-5bb645af` | 150 | 0,709 | 0,038 | 0,500 | 0,071 |
| SS-GNN | 2 | `main-ssgnn-s2-dcf884cd` | 150 | 0,607 | 0,043 | 0,500 | 0,078 |
| B2 | 0 | `tune-b2-22-c0d5c451` | 150 | 0,746 | 0,039 | 0,500 | 0,073 |
| B2 | 1 | `main-b2-s1-5c195957` | 150 | 0,698 | 0,037 | 0,500 | 0,069 |
| B2 | 2 | `main-b2-s2-69b354c2` | 150 | 0,632 | 0,048 | 0,500 | 0,087 |
| B3 | 0 | `tune-b3-04-26a0cd62` | 150 | 0,655 | 0,045 | 0,500 | 0,083 |
| B3 | 1 | `main-b3-s1-87b61acb` | 150 | 0,596 | 0,051 | 0,500 | 0,093 |
| B3 | 2 | `main-b3-s2-6600f745` | 150 | 0,609 | 0,050 | 0,500 | 0,091 |
| B0a | - | `b0a-data-v1` | 150 | 0,667 | 0,027 | 1,000 | 0,052 |
| B0b | - | `b0b-data-v1` | 150 | 0,242 | 0,125 | 0,750 | 0,214 |
| B1 (Slither) | - | `slither-test` | 150 | 0,191 | 0,158 | 0,750 | 0,261 |

Trung bình ± độ lệch chuẩn theo seed:

| Phương pháp | Số seed | F1 (nhãn tự động) | F1 (nhãn tay) |
| --- | ---: | ---: | ---: |
| SS-GNN | 3 | 0,624 ± 0,078 | 0,080 ± 0,010 |
| B2 | 3 | 0,692 ± 0,057 | 0,076 ± 0,009 |
| B3 | 3 | 0,620 ± 0,031 | 0,089 ± 0,005 |

## 6. Ca minh họa

(chưa chạy)

## 7. Hạn chế của phân tích

- Mỗi nhóm chỉ có tối đa 30 mẫu: tỷ lệ theo nguyên nhân là ước lượng thô.
- Một người phân loại, không đo độ đồng thuận; mã được định nghĩa trước khi có kết quả (`error-analysis-protocol.md`).
- Mẫu lấy trên test chỉ để mô tả lỗi; không dùng để chọn ngưỡng, siêu tham số hay sửa mô hình.
