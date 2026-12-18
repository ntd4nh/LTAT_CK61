# Báo cáo lọc trùng và chia tập (D-06)

Sinh tự động bởi `python -m sbpvd.data.dedup_split run`. Không sửa tay.

## 1. Đầu vào và tham số

| Tệp | sha256 | Số bản ghi |
| --- | --- | --- |
| samples: `sbp_dataset.jsonl` | `00abc4e8a31ab01f…` | 155.311 |
| samples: `smartbugs_wild.jsonl` | `aeceaeafc7585b31…` | 673.457 |
| graphs: `sbp_dataset.jsonl` | `340cba95f79a516f…` | 155.311 |
| graphs: `smartbugs_wild.jsonl` | `11129f923187a07f…` | 673.457 |
| manifest nguồn: `manifest.csv` | `51bb7b05fd8b6fe7…` | 111.047 |

- seed 0; tỷ lệ 80/10/10 theo nhóm, phân tầng theo nhóm có/không có nhãn 1.
- Gần trùng: MinHash 128 hoán vị, 5-gram token, LSH 32 dải, ngưỡng Jaccard ước lượng ≥ 0,8.
- `config_hash` 23e322dbb7aa076f; sha256 của `manifest.json`: `eda4010d35c2f18c273fe99eb6c9cf7d46866631bbbc4dc58e72065272222e2c`.

## 2. Lọc trùng

| Bước | Số mẫu |
| --- | --- |
| Mẫu đầu vào | 828.768 |
| Loại: hợp đồng trùng tuyệt đối (`dup_contract`; 459 cụm) | 61.631 |
| Loại: không có đồ thị (`no_graph`) | 0 |
| Loại: hàm trùng (`dup_function`; 42.716 cụm) | 670.228 |
| **Còn lại** | **96.909** |

Xung đột nhãn (cùng một hàm, các bản có nhãn khác nhau): 190 cụm. Mỗi cụm giữ bản có nhiều nhãn 1 nhất; danh sách ở khóa `label_conflicts` của manifest (D-08 phân tích tiếp).

## 3. Nhóm

- 17.571 hợp đồng còn mẫu, gom thành 14.215 nhóm; 3.356 cặp gần trùng đã dùng để gộp nhóm (mỗi cặp nối hai nhóm còn khác nhau lúc được xét; số cặp = số hợp đồng − số nhóm).
- Ràng buộc với `data/splits/manifest.json`: 17.423 hợp đồng đã có tập; 14.129 nhóm lấy tập theo hợp đồng đó (test 1.427, val 1.424, train 11.278); 1 nhóm có hợp đồng ở nhiều tập cũ (lấy test, rồi val, rồi train).
- Nhóm lớn nhất `g-sbp-0x062138265bc254cd93362ca956237469b9da0d5c`: 3 hợp đồng, 1.668 câu lệnh (0,3% số câu lệnh), ở tập `train`.

## 4. Chia tập

| Tập | Nhóm | Hợp đồng | Hàm | Câu lệnh | Nhãn 1 | Tỷ lệ nhãn 1 | % câu lệnh | % nhãn 1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 11.278 | 13.955 | 77.783 | 530.976 | 30.480 | 5,74% | 80,7% | 80,7% |
| val | 1.486 | 1.815 | 9.366 | 62.078 | 3.555 | 5,73% | 9,4% | 9,4% |
| test | 1.451 | 1.801 | 9.760 | 64.861 | 3.723 | 5,74% | 9,9% | 9,9% |
| **Tổng** | 14.215 | 17.571 | 96.909 | 657.915 | 37.758 | 5,7% | | |

## 5. Kiểm tra rò rỉ

| Kiểm tra | Kết quả |
| --- | --- |
| Không nhóm, không hợp đồng nào có mẫu ở hơn một tập | Đạt |
| Không hash hàm nào ở hơn một tập | Đạt |
| Gần trùng chéo tập dưới ngưỡng (các cặp ứng viên LSH: 305.941 cặp; Jaccard ước lượng lớn nhất 0,7969) | Đạt |

## 6. Chạy lại

```
python -m sbpvd.data.dedup_split run --samples ... --graphs ... --sources ... --out data/splits
python -m sbpvd.data.dedup_split check --manifest data/splits/manifest.json --graphs ... --sources ...
```

Cùng đầu vào (sha256 ở mục 1) và cùng `configs/split.yaml` thì `manifest.json` giống hệt từng byte.
