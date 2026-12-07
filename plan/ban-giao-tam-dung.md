# Bàn giao khi tạm dừng (C – Danh)

Tệp này ghi lại trạng thái lúc Danh tạm dừng để dùng máy cho việc khác, để phiên làm tiếp (người hay AI agent) không cần ngữ cảnh cũ. **Đọc tệp này trước, rồi đọc `AGENTS.md`.** Làm xong phần nào thì cập nhật hoặc xóa phần đó.

## 1. Trạng thái lúc dừng

- Nhánh `task/D-06-dedup-split` tách từ `main` ở commit `13d5b89` (M-04 xong) và chưa gộp `main` mới. Nhánh có phần làm trước của D-06 (49 test qua) và tệp này; chi tiết ở [bao-cao-viec/D-06.md](bao-cao-viec/D-06.md).
- Việc của C đã ✅: P-04, P-05, S-03, G-05, M-01, M-02, M-03, M-04.
- Sau đó `main` lên `5831710`: E-01 (B – Trường) xong, nên **I-01 của C đã 🟩**. D-06 vẫn chờ G-04 (B – Trường, đang 🟩).
- Đã in thông báo M-03, M-04 cho nhóm chat; chưa rõ đã gửi chưa.
- E-01 có sửa lỗi hòa ngưỡng của `best_threshold`. Cần xem bản sửa đã khớp điều báo cáo M-03 mục 6 nêu chưa (ngưỡng nhỏ hơn được chọn khi F1 hòa).
- Cần báo B – Trường: bản sửa D-02 của A – Nhi đã qua trên Python 3.12 (đã ghi ở nhật ký trạng thái dòng 49).
- Dùng dữ liệu Nhi gửi (`data.rar`), không tải lại từ đầu. PyTorch bản CUDA (12.8+) cho RTX 5060 chưa cài.

## 2. Dữ liệu trên máy này (không có trong Git)

| Đường dẫn | Nội dung | Ghi chú |
| --- | --- | --- |
| `data.rar` (gốc repo, 329 MB) | Dữ liệu Nhi gửi | Đã thêm `/data.rar` vào `.git/info/exclude` (chỉ ở máy này) để không lỡ commit |
| `implement/data/_from_nhi/` | Đã giải nén đủ `data.rar` (UnRAR thoát mã 0, CRC đúng): `raw/` 111.047 tệp `.sol` và 4.328 cặp `download_done.txt`/`total_sbp.json`; `variants/` 4.673 tệp, `variants.jsonl`, `run.json`; `samples/` gồm `sbp_dataset.jsonl` (271.628.673 byte), `smartbugs_wild.jsonl` (577.110.189 byte), `excluded.jsonl`, `check.json`, `run.json` | Chưa chuyển vào `implement/data/` |
| `implement/data/_raw_partial_collect/sbp_dataset/` | 72.305 tệp do `collect` (D-01) giải nén từ tệp nén đã ghim sha256 | Dùng để so từng byte với `raw/sbp_dataset` của Nhi; so xong thì xóa |
| `implement/data/archives/sbp_dataset_src_6K.tar.gz` | Tệp nén gốc (91,7 MB) | `collect` dừng trước khi tải `smartbugs-wild` |

**Bộ của Nhi còn thiếu,** nhưng cả ba đều sinh lại được:

- `manifest.csv` (D-01, D-06 cần);
- `compiled/` (D-02, cache AST mà G-04 và D-05 `check` dùng);
- `sbp_hits.jsonl` (D-03, D-08 cần).

## 3. Việc làm tiếp, theo thứ tự

1. Chuyển dữ liệu vào chỗ:
   - so `_from_nhi/raw/sbp_dataset` với `_raw_partial_collect/sbp_dataset` (phải giống hệt);
   - chuyển `_from_nhi/{raw,variants,samples}` thành `implement/data/{raw,variants,samples}`;
   - xóa `_raw_partial_collect`.
2. Dựng lại `data/manifest.csv` từ `raw/`, không tải lại:
   - với từng nguồn trong `configs/data.yaml`, gọi `collect.manifest_rows(src, data/raw/<tên>, files)`, trong đó `files` là danh sách đường dẫn tương đối dạng POSIX của mọi tệp dưới `raw/<tên>`, đã sắp xếp;
   - ghi bằng `collect.write_manifest`;
   - sha256 phải là `51bb7b05fd8b6fe766017b63fc4cb8fa8e0a2aade4fd0e2eed69161a0c0ffeb4` (111.047 dòng); sau đó chạy `python -m sbpvd.data.collect --verify`.
3. `python -m sbpvd.solidity.compile batch --install`:
   - khoảng 25 phút, kể cả tải 62 bản solc;
   - mong đợi `[OK] 55977 đơn vị, 111047 tệp`;
   - `git diff docs/reports/compile-stats.md` phải rỗng.
4. `python -m sbpvd.data.sbp_detect batch` (khoảng 5 phút). Bảng thống kê không được đổi.
5. `python -m sbpvd.data.label check --workers 12` trên `samples` của Nhi (khoảng 15 phút). Mong đợi:
   - `validator_issues = 0`;
   - `positive_one_node` 16.807/16.807;
   - `call_one_node` 197.048/197.048.
6. Cài torch bản CUDA, rồi chạy lại cả repo `python -m pytest`.
7. Làm tiếp các việc 🟩 của C theo AGENTS.md mục 4 (hiện là I-01), rồi làm D-06 trên dữ liệu thật khi G-04 xong.

## 4. Thiết kế D-07 đã nghĩ, chưa viết mã

- **Sản phẩm:**
  - `docs/specs/audit-protocol.md`;
  - `src/sbpvd/data/audit.py` (đề xuất), với các lệnh `sample`, `check`, `agree`, `report`;
  - các tệp trong `data/audit/`: `items.csv`, `audit_1.csv`, `audit_2.csv`, `adjudication.csv`, `audit_final.csv`;
  - `docs/reports/label-audit.md`.
- **Lấy mẫu từ tập test của `data-v1`:**
  - tầng DƯƠNG là nút nhãn 1;
  - tầng NEUTRAL là nút nhãn 0 có `call_kind` khác null (chỉ có ở mẫu `original_unguarded`);
  - lấy 75 + 75 câu lệnh, ngẫu nhiên đơn, không hoàn lại, seed cố định;
  - ghi cỡ tổng thể N_h của từng tầng, rồi xáo thứ tự mục.
- **Nhãn chấm** (mã ASCII):

  | Mã | Nghĩa | Dùng cho |
  | --- | --- | --- |
  | `dung` | Nhãn đúng | Cả hai tầng |
  | `khong_khai_thac` | Có nhãn 1 nhưng lời gọi không khai thác được | Chỉ tầng dương |
  | `khong_lien_quan` | Không phải lời gọi liên quan | Chỉ tầng dương |
  | `nghi_lo_hong` | Neutral nhưng nghi có lỗ hổng | Chỉ tầng neutral |
  | `loi_anh_xa` | Lỗi ánh xạ vị trí | Cả hai tầng |

  Cột `do_tin_cay` nhận `chac` hoặc `khong_chac`; nếu `khong_chac` thì bắt buộc có `ghi_chu`.
- **Nhãn tay cho E-05 / E5-audit:**
  - tầng dương: `dung` → 1; `khong_khai_thac`, `khong_lien_quan` → 0;
  - tầng neutral: `dung` → 0; `nghi_lo_hong` → 1;
  - `loi_anh_xa`: loại khỏi phép tính.
- **Số liệu:**
  - tỷ lệ đúng của từng tầng, kèm khoảng Wilson 95%;
  - tỷ lệ đúng chung, gia trọng theo N_h, kèm khoảng bootstrap phân tầng (2.000 lần lặp, seed cố định);
  - Cohen's kappa trên 5 nhãn và trên hai mức đúng/không đúng, kèm khoảng bootstrap; kappa không xác định khi p_e = 1.
- **Quy trình:**
  - chấm thử để thống nhất cách hiểu trên fixture P-02, không dùng tập test, và không tính vào kappa;
  - khóa lượt 1 bằng sha256 trước khi nhận lượt 2; lượt 2 không được xem lượt 1;
  - mọi bất đồng được phân xử và có ghi lý do;
  - kết quả không dùng để chỉnh mô hình hay ngưỡng; có thể thêm test khẳng định `sbpvd.train` không đọc `data/audit`.
- **Phiếu chấm hiển thị:** đường dẫn tệp, dòng, mã của cả hàm với câu lệnh được đánh dấu, nhãn tự động, `call_kind`, khóa đã gỡ (với mẫu `stripped`), `neutral_source`. Không hiển thị dự đoán của mô hình.
- **Người chấm:** cột `nguoi_cham` ghi đúng người hoặc tác tử đã chấm. Nếu người chấm là tác tử AI thì báo cáo phải ghi rõ, không ghi là người chấm tay, và nêu chỗ khác kế hoạch ở mục 5 của báo cáo.

## 5. Ước lượng thời gian huấn luyện E-04 (chưa đo trên dữ liệu thật)

- **Tốc độ đo được.** Lần chạy thử M-03 trên máy này dùng SS-GNN đủ kích thước (d_x 100, d_h 150, GGNN 3 lớp, batch 32) trên CPU 16 luồng. Một epoch cho 160 đồ thị train và 20 đồ thị val mất khoảng 0,65 giây, tức khoảng 3,6 ms cho mỗi đồ thị mỗi epoch.
  - Đồ thị giả có trung bình 17,65 câu lệnh. Hàm thật thường nhỏ hơn nhưng cây AST có thể sâu hơn, nên sai số có thể gấp 2–3 lần về mỗi phía.
- **Quy mô dữ liệu.** Khảo sát D-01 (lọc trùng theo văn bản) còn khoảng 260 nghìn hàm. D-06 lọc theo token chuẩn hóa nên có thể còn ít hơn. Train chiếm khoảng 200 nghìn đồ thị.
- **Thời gian trên CPU:**
  - khoảng 14 phút mỗi epoch;
  - một lần huấn luyện dừng sớm sau khoảng 20–40 epoch, mất khoảng 5–9 giờ.
- **E-04 đầy đủ theo P-04:**
  - dò siêu tham số gồm 24 lần SS-GNN, 24 lần B2 và 8 lần B3, thêm 6 lần cho seed 1, 2 của cấu hình chốt, tổng khoảng 62 lần;
  - trên CPU mất khoảng 300–550 giờ, tức 2–3 tuần chạy liên tục. Số này tính mọi lần như SS-GNN; B2, B3 nhẹ hơn nên tổng thật có thể thấp hơn;
  - trên GPU RTX 5060 thì chưa đo; nếu nhanh hơn CPU 3–10 lần thì mất khoảng 1–8 ngày. Hệ số này là đoán: batch 32 đồ thị nhỏ có thể không dùng hết GPU. Máy đang cài torch bản CPU, phải cài bản CUDA trước.
- **Cách rút ngắn.** Cách nào cũng làm đổi P-04, nên phải ghi [ĐX] vào mục 5 của báo cáo E-04:
  - dò siêu tham số trên khoảng 25% tập train. Riêng cách này đưa tổng xuống còn khoảng 1/3, vì 56/62 lần là lần dò (cấu hình chốt phải chạy lại cả 3 seed trên train đầy đủ);
  - B2, B3 dùng lại dropout và lr tốt nhất của SS-GNN;
  - bớt các hàm neutral không có lời gọi ra ngoài trong train (88% số mẫu neutral thuộc loại này, theo D-05), giữ nguyên val và test;
  - chạy 2–3 lần huấn luyện cùng lúc trên GPU.
- **Việc nên làm trước:** khi máy rảnh và đã có đồ thị thật, đo một epoch trên khoảng 10 nghìn đồ thị, cả trên CPU lẫn GPU (khoảng 10 phút), rồi mới chọn cách rút ngắn.
- **Các bước nặng khác trước khi huấn luyện:**
  - G-04 xuất đồ thị cho 1,1 triệu mẫu, chưa đo;
  - D-02 biên dịch lại, khoảng 25 phút;
  - D-05 `check`, khoảng 15 phút.
