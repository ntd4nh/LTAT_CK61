# Báo cáo lọc trùng và chia tập (D-06)

Sinh tự động bởi `python -m sbpvd.data.dedup_split run`. Không sửa tay.

## 1. Đầu vào và tham số

| Tệp | sha256 | Số bản ghi |
| --- | --- | --- |
| samples: `sbp_dataset.jsonl` | `38c144987c48787f…` | 342.208 |
| samples: `smartbugs_wild.jsonl` | `3ed23737c7e53f8f…` | 758.864 |
| graphs: `sbp_dataset.jsonl` | `4cd4c2e4dd890cec…` | 342.208 |
| graphs: `smartbugs_wild.jsonl` | `5398bef483d986d9…` | 758.864 |
| manifest nguồn: `manifest.csv` | `51bb7b05fd8b6fe7…` | 111.047 |

- seed 0; tỷ lệ 80/10/10 theo nhóm, phân tầng theo nhóm có/không có nhãn 1.
- Gần trùng: MinHash 128 hoán vị, 5-gram token, LSH 32 dải, ngưỡng Jaccard ước lượng ≥ 0,8.
- `config_hash` 23e322dbb7aa076f; sha256 của `manifest.json`: `31aa331131ead574b4170966105135ac79e081963bdc01b2ea47c27884c56bf7`.

## 2. Lọc trùng

| Bước | Số mẫu |
| --- | --- |
| Mẫu đầu vào | 1.101.072 |
| Loại: hợp đồng trùng tuyệt đối (`dup_contract`; 548 cụm) | 69.583 |
| Loại: không có đồ thị (`no_graph`) | 0 |
| Loại: hàm trùng (`dup_function`; 55.443 cụm) | 900.969 |
| **Còn lại** | **130.520** |

Xung đột nhãn (cùng một hàm, các bản có nhãn khác nhau): 123 cụm. Mỗi cụm giữ bản có nhiều nhãn 1 nhất; danh sách ở khóa `label_conflicts` của manifest (D-08 phân tích tiếp).

## 3. Nhóm

- 21.479 hợp đồng còn mẫu, gom thành 16.684 nhóm; 4.795 cặp gần trùng đã dùng để gộp nhóm (mỗi cặp nối hai nhóm còn khác nhau lúc được xét; số cặp = số hợp đồng − số nhóm).
- Nhóm lớn nhất `g-sbw-0x004a0ea16df8e38e9107461dffe34d6a7f9caab1`: 88 hợp đồng, 4.683 câu lệnh (0,5% số câu lệnh), ở tập `train`.

## 4. Chia tập

| Tập | Nhóm | Hợp đồng | Hàm | Câu lệnh | Nhãn 1 | Tỷ lệ nhãn 1 | % câu lệnh | % nhãn 1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 13.266 | 17.157 | 104.283 | 774.083 | 5.775 | 0,75% | 80,0% | 80,1% |
| val | 1.692 | 2.147 | 13.100 | 97.495 | 716 | 0,73% | 10,1% | 9,9% |
| test | 1.726 | 2.175 | 13.137 | 96.032 | 717 | 0,75% | 9,9% | 9,9% |
| **Tổng** | 16.684 | 21.479 | 130.520 | 967.610 | 7.208 | 0,7% | | |

## 5. Kiểm tra rò rỉ

| Kiểm tra | Kết quả |
| --- | --- |
| Không nhóm, không hợp đồng nào có mẫu ở hơn một tập | Đạt |
| Không hash hàm nào ở hơn một tập | Đạt |
| Gần trùng chéo tập dưới ngưỡng (các cặp ứng viên LSH: 477.769 cặp; Jaccard ước lượng lớn nhất 0,7969) | Đạt |

## 6. Chạy lại

```
python -m sbpvd.data.dedup_split run --samples ... --graphs ... --sources ... --out data/splits
python -m sbpvd.data.dedup_split check --manifest data/splits/manifest.json --graphs ... --sources ...
```

Cùng đầu vào (sha256 ở mục 1) và cùng `configs/split.yaml` thì `manifest.json` giống hệt từng byte.
