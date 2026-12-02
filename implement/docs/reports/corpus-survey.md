# Khảo sát corpus (D-01)

> Tệp này do `python -m sbpvd.data.survey` sinh ra. Không sửa tay; chạy lại lệnh để cập nhật.

Manifest: `data/manifest.csv` (sha256 `51bb7b05fd8b6fe766017b63fc4cb8fa8e0a2aade4fd0e2eed69161a0c0ffeb4`). Phương pháp: tìm kiếm văn bản theo mẫu của đặc tả P-02 (mục 3.1, 4.1, 6.1), lọc trùng hàm theo hash văn bản đã bỏ chú thích và khoảng trắng (P-02 mục 9). Đây là **ước lượng**; D-03 cho số thật trên AST.

Hai mức đếm lời gọi ra ngoài:

- **chắc chắn**: `call`/`delegatecall`/`send`/`transfer` một đối số và các hàm bọc của P-02 mục 6.2;
- **rộng**: thêm mọi lời gọi dạng `x.f(...)` trên biến chữ thường, trừ `msg`/`abi`/`this`/… và các hàm thư viện phổ biến (`add`, `sub`, `push`, …). Mức này gồm cả lời gọi `view` mà P-02 không tính.

## 1. Số lượng theo nguồn

| Nguồn | Dự án (`contract_uid`) | Tệp `.sol` | Dung lượng (MB) | Dự án có hàm được khóa | Modifier khóa (dạng) | Modifier tên giống khóa nhưng không khóa |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| sbp_dataset | 5994 | 63649 | 438.8 | 3670 | counter: 167, flag: 3672, flag-via-helpers: 83 | 170 |
| smartbugs_wild | 47398 | 47398 | 682.2 | 494 | counter: 160, flag: 326 | 51 |

## 2. Phiên bản `pragma` (số tệp)

| Nguồn | 0.1 | 0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | không rõ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| sbp_dataset | 1 | 0 | 780 | 2943 | 21935 | 5997 | 31906 | 87 |
| smartbugs_wild | 0 | 2 | 42873 | 2705 | 3 | 0 | 0 | 1815 |

## 3. Ước lượng theo ngưỡng của P-02 (mục 9), sau lọc trùng hàm

| Phạm vi | Mức lời gọi | Hàm `stripped` (R1a / R1b) | Hợp đồng khác nhau | Câu lệnh nhãn 1 | Hàm neutral | Tỷ lệ neutral / stripped |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| sbp_dataset | chắc chắn | 2635 (2634 / 1) | 1276 | 3923 | 62139 | 23.6 |
| sbp_dataset | rộng | 4013 (4009 / 4) | 1650 | 10621 | 62139 | 15.5 |
| smartbugs_wild | chắc chắn | 191 (160 / 31) | 127 | 263 | 195737 | 1024.8 |
| smartbugs_wild | rộng | 368 (331 / 37) | 205 | 762 | 195735 | 531.9 |
| **Tổng** | chắc chắn | 2816 (2784 / 32) | 1396 | 4175 | 255988 | 90.9 |
| **Tổng** | rộng | 4355 (4314 / 41) | 1843 | 11308 | 255986 | 58.8 |

| Ngưỡng | Giá trị cần | Tổng, mức chắc chắn | Đạt? | Tổng, mức rộng | Đạt? |
| --- | ---: | ---: | --- | ---: | --- |
| Hàm `stripped` có ≥1 nhãn 1 | ≥ 300 | 2816 | Đạt | 4355 | Đạt |
| Hợp đồng gốc khác nhau | ≥ 100 | 1396 | Đạt | 1843 | Đạt |
| Câu lệnh nhãn 1 | ≥ 400 | 4175 | Đạt | 11308 | Đạt |
| Neutral / stripped | ≥ 3× | 90.9 | Đạt | 58.8 | Đạt |

**Kết luận tự động:** ĐI TIẾP. Quy tắc: đạt mọi ngưỡng ở mức chắc chắn → đi tiếp; chỉ đạt ở mức rộng → đi tiếp nhưng D-03 phải xác nhận trên AST trước khi sang D-04; không đạt ở mức rộng → bổ sung nguồn theo P-02 mục 9.

## 4. Nhãn SBP của tác giả trong `sbp_dataset` (tham khảo cho D-10)

Số hàm trong `total_sbp.json` mang từng nhãn (một hàm có thể mang nhiều nhãn):

| Nhãn | Số hàm |
| --- | ---: |
| `SafeMath` | 39139 |
| `onlyOwner` | 21885 |
| `low-level call` | 12087 |
| `nonReentrant` | 12013 |
| `transaction order dependency` | 3288 |
| `safe cast` | 1782 |
| `resumable_loop` | 482 |

