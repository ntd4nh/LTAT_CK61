# Thống kê đồ thị (G-04)

Sinh tự động bằng `python -m sbpvd.graph.export run --report docs/reports/graph-stats.md`. Nguồn mẫu (D-05): `data/samples/sbp_dataset.jsonl`, `data/samples/smartbugs_wild.jsonl`. Đồ thị ở `data/graphs/<nguồn>.jsonl`, mẫu bị bỏ ở `data/graphs/meta/skipped.jsonl` (không đưa lên Git).

## 1. Tổng quan

| Chỉ số | Giá trị |
| --- | ---: |
| Mẫu đầu vào | 1.101.072 |
| Đồ thị xuất ra | 1.101.072 (100,00%) |
| Mẫu bị bỏ | 0 (0,00%) |
| Nhãn dương trong mẫu | 16.807 |
| Nhãn dương trong đồ thị | 16.807 |
| Nhãn dương của mẫu bị bỏ | 0 |
| Nút câu lệnh có `call_kind` (tập ứng viên) | 197.048 |
| Nút bị cắt cây | 19 |
| Đồ thị có assembly | 12.601 |

Kiểm tra độc lập (`python -m sbpvd.graph.export check`, đọc lại tệp ra): 1.101.072 đồ thị, **0 lỗi validator `graph-v1`**; mẫu = đồ thị + bỏ (1.101.072 = 1.101.072 + 0, thiếu 0, trùng 0); nhãn dương 16.807 = 16.807 − 0: **khớp**.

## 2. Theo nguồn

| Nguồn | Mẫu | Đồ thị | Bỏ | Nhãn dương (mẫu → đồ thị) |
| --- | ---: | ---: | ---: | ---: |
| `sbp_dataset` | 342.208 | 342.208 | 0 | 15.958 → 15.958 |
| `smartbugs_wild` | 758.864 | 758.864 | 0 | 849 → 849 |

## 3. Theo loại mẫu

| `variant` | Mẫu | Đồ thị | Bỏ | Tỷ lệ bỏ | Nhãn dương (mẫu → đồ thị) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `original_unguarded` | 1.091.922 | 1.091.922 | 0 | 0,00% | 0 → 0 |
| `stripped` | 9.150 | 9.150 | 0 | 0,00% | 16.807 → 16.807 |

## 4. Mẫu bị bỏ ở G-04 theo lý do

| Lý do | Số mẫu | Tỷ lệ trên mọi mẫu | Nhãn dương mất theo |
| --- | ---: | ---: | ---: |
| — | 0 | 0% | 0 |

## 5. Hàm bị loại trước G-04 (D-05) theo lý do

D-05 loại hàm trước khi xuất mẫu (P-02 mục 8; tệp `data/samples/excluded.jsonl`). Lý do đánh dấu ★ là của G-02, vì D-05 gọi chính bộ tách câu lệnh của G-02. Tỷ lệ tính trên mọi hàm đã xét = mẫu + hàm bị loại = 1.155.708.

| Lý do | Số hàm | Tỷ lệ trên mọi hàm đã xét |
| --- | ---: | ---: |
| `empty_body` ★ | 34.742 | 3,01% |
| `reachable_from_guarded` | 11.909 | 1,03% |
| `no_external_call` | 6.434 | 0,56% |
| `assembly_external_call` | 1.311 | 0,11% |
| `sbp_helper` | 188 | 0,02% |
| `duplicate_sample_id` | 41 | 0,00% |
| `too_many_nodes` ★ | 9 | 0,00% |
| `function_named_constructor` | 2 | 0,00% |
| **Tổng bị loại hoặc bỏ (D-05 + G-04)** | **54.636** | **4,73%** |

## 6. Kích thước đồ thị

| Đại lượng | Nhỏ nhất | Trung vị | Trung bình | Lớn nhất |
| --- | ---: | ---: | ---: | ---: |
| Nút câu lệnh mỗi đồ thị | 1 | 2 | 3,87 | 402 |
| Cạnh mỗi đồ thị | 2 | 3 | 5,29 | 625 |
| Độ sâu cây AST con | 1 | 4 | 4,06 | 33 |
| Số nút cây AST con | 1 | 6 | 6,81 | 256 |
