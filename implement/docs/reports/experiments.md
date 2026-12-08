# Báo cáo thí nghiệm (E-04, E-05, X-01)

> **Trạng thái:** khung đã viết xong; **chưa có số liệu**. Các bảng nằm giữa các dấu `<!-- AUTO:... -->` do `python -m sbpvd.scripts.run_full` sinh từ `results/registry.csv`. Phần "Nhận xét" của từng mục được viết sau khi chạy, theo `prompt/prompt-sau-train.md`. Không sửa tay các bảng: sửa thì chạy lại `run_full` (bước bảng) để sinh lại.

Mọi con số trong báo cáo này truy được về một dòng của `results/registry.csv` qua `run_id`. Từ dòng đó lấy được commit, `config_hash`, hash split manifest, hash từ vựng, seed, đường dẫn và sha256 của checkpoint và tệp dự đoán.

## 1. Thiết lập

- **Dữ liệu:** `data-v1` của D-06, gồm 104.283 đồ thị train, 13.100 val và 13.137 test. Mỗi lần chạy đều kiểm tra sha256 với `configs/data-v1.lock.json` trước khi bắt đầu. Từ vựng xây một lần từ train (P-04 mục 5.1).
- **Giao thức:** P-04 (`docs/specs/model-eval-protocol.md`):
  - hàm mất mát có trọng số lớp dương;
  - cấu hình gốc theo bài báo: Adamax, warmup tuyến tính, lô 1024 đồ thị, d_h 64, dropout 0,1, embedding 100 (TL tr. 9); lưới quanh cấu hình gốc ở P-04 mục 6.1; tối đa 100 epoch;
  - dừng sớm sau 10 epoch không tăng F1 câu lệnh trên validation;
  - τ và τ_c chọn trên validation.
- **Phương pháp** (P-04 mục 3.2):
  - SS-GNN theo bài báo: Tree-LSTM cho cây AST của từng câu lệnh (h_syn), GCN với attention theo loại câu lệnh trên CFG có thêm nút ảo `v_fun`, `v_loop` (h_sem), rồi MLP trên [h_syn | h_sem] (TL tr. 7–8, Eq. 1–6; phần nhóm tự chọn ghi ở P-04 mục 3.1);
  - B2 (bỏ Tree-LSTM, nút là túi token);
  - B3 (bỏ phần học trên đồ thị, MLP chỉ trên h_syn);
  - B0a (báo mọi câu lệnh có lời gọi ra ngoài);
  - B0b (lời gọi ra ngoài đi trước một lệnh ghi trạng thái);
  - B1 (Slither, `reentrancy-eth` và `reentrancy-no-eth`).
- **Khóa tập test** (P-04 mục 5.2), kiểm tra trong mã (`sbpvd.eval.registry.check_test_allowed`) trước khi đọc tệp test:
  - chỉ cấu hình có `final: true` mới được chạy trên test;
  - mỗi cặp (phương pháp, seed) chỉ được chạy trên test một lần.
- **B1** chỉ được đánh giá trên các tệp Slither chạy được. Trên test có 2.321/2.327 tệp, tức 13.086/13.137 đồ thị (báo cáo E-03).

<!-- AUTO:grid -->
(chưa chạy)
<!-- /AUTO:grid -->

## 2. Chọn siêu tham số (E4-tune)

Mỗi phương pháp học chạy trên lưới của P-04 mục 6.1 với seed 0. Cấu hình final là cấu hình có F1 mức câu lệnh trên **validation** cao nhất; hòa thì chọn mô hình ít tham số hơn. Cấu hình đã chọn được ghi vào `configs/experiments/<phương pháp>.yaml` với `final: true`.

<!-- AUTO:tune -->
(chưa chạy)
<!-- /AUTO:tune -->

**Nhận xét:** (viết sau khi chạy)

## 3. Kết quả chính trên test (E4-main)

SS-GNN, B2 và B3 chạy 3 seed (0, 1, 2), báo trung bình ± độ lệch chuẩn mẫu. B0a, B0b và B1 không có tham số ngẫu nhiên nên chạy một lần. Chỉ số theo P-04 mục 7.1–7.3:

- mức câu lệnh: P, R, F1, PR-AUC;
- F1 trên tập ứng viên, tức các câu lệnh có lời gọi ra ngoài;
- F1 mức hợp đồng.

<!-- AUTO:main -->
(chưa chạy)
<!-- /AUTO:main -->

![F1 mức câu lệnh trên test](../../results/figures/f1-statement.svg)

**Nhận xét:** (viết sau khi chạy)

## 4. Khoảng bootstrap của hiệu F1 (P-04 mục 7.4)

Cách tính hiệu F1 mức câu lệnh giữa SS-GNN và mỗi phương pháp X:

- lấy mẫu lại theo hợp đồng trên test, có ghép cặp, 1.000 lần cho mỗi seed, với seed bootstrap 0;
- gộp 3 × 1.000 giá trị rồi lấy phân vị 2,5% và 97,5% làm khoảng 95%;
- với B0 và B1, mọi seed của SS-GNN dùng cùng một bộ dự đoán của X;
- so với B1 chỉ trên các tệp Slither chạy được.

Hiệu được gọi là "rõ" khi khoảng 95% không chứa 0. Đây là khoảng bootstrap, không phải kiểm định thống kê chính thức.

<!-- AUTO:bootstrap -->
(chưa chạy)
<!-- /AUTO:bootstrap -->

![Khoảng bootstrap của hiệu F1](../../results/figures/bootstrap.svg)

**Nhận xét:** (viết sau khi chạy)

## 5. Phân tích theo nhóm (E4-break)

SS-GNN được đặt cạnh B0a, phương pháp báo mọi lời gọi ra ngoài, trên hai cách chia nhóm:

- F1 mức câu lệnh theo từng loại lời gọi (`call_kind`);
- tỷ lệ cảnh báo nhầm trên nút nhãn 0, chia theo nguồn của mẫu neutral (`neutral_source`). Nhóm `stripped` là các hàm đã gỡ khóa, nhóm `unguarded_in_sbp_contract` là hàm không khóa trong hợp đồng có khóa, nhóm `contract_without_sbp` là hợp đồng không có khóa nào.

<!-- AUTO:break -->
(chưa chạy)
<!-- /AUTO:break -->

**Nhận xét:** (viết sau khi chạy)

## 6. Ảnh hưởng của nhiễu nhãn (E5-audit)

Tập con là 150 câu lệnh của test đã được chấm tay ở D-07 và D-09: 75 câu lệnh nhãn 1 và 75 câu lệnh nhãn 0 có lời gọi ra ngoài. Người chấm là hai tác tử AI chấm độc lập, cộng một tác tử AI phân xử (báo cáo D-07). Trên tập con này, P/R/F1 được tính theo nhãn chấm tay và đặt cạnh P/R/F1 theo nhãn tự động của **cùng tập con**. Nhãn chấm tay chỉ dùng để báo cáo, không dùng để chỉnh mô hình hay ngưỡng (P-04 mục 5.2, ý 5).

<!-- AUTO:audit -->
(chưa chạy)
<!-- /AUTO:audit -->

**Nhận xét:** (viết sau khi chạy)

## 7. Tính lặp lại

<!-- AUTO:tolerance -->
(chưa chạy)
<!-- /AUTO:tolerance -->

## 8. So sánh lớp GNN như RQ3 của bài báo (X-01, việc mở rộng)

Chỉ chạy sau khi E-04 xong (`.\run-full.ps1 -X01 -Grid reduced`). Bốn phương pháp `rq3-*` là B2 với lớp GNN phổ biến (GCN, GGNN, GAT, GATv2) thay cho attention theo loại câu lệnh; cùng đồ thị có nút ảo, cùng đầu phân loại, cùng lưới thu gọn, cùng cách chọn final và 3 seed như E-04. Mỗi (phương pháp, seed) chạy test một lần, ghi registry với `experiment` = `X1-main`.

- **B2 − rq3-\*** chỉ đổi lớp GNN, nên trả lời "attention theo loại câu lệnh có hơn GNN thường không" trên cùng biểu diễn.
- **SS-GNN − rq3-\*** đổi cả biểu diễn nút (Tree-LSTM, loại câu lệnh) lẫn lớp GNN, đúng kiểu so sánh của Table 7 trong bài báo (TL tr. 12). Hiệu ở đây không tách được phần nào do biểu diễn, phần nào do lớp GNN.

<!-- AUTO:x01-tune -->
(chưa chạy)
<!-- /AUTO:x01-tune -->

<!-- AUTO:x01-main -->
(chưa chạy)
<!-- /AUTO:x01-main -->

<!-- AUTO:x01-bootstrap -->
(chưa chạy)
<!-- /AUTO:x01-bootstrap -->

**Nhận xét:** (viết sau khi chạy)

## 9. Phân tích lỗi (E-05)

Mẫu lỗi được lấy cố định với seed 0: tối đa 30 cảnh báo nhầm (FP) và 30 bỏ sót (FN) của SS-GNN (seed 0), cùng số mẫu như vậy của B0b. Mỗi mẫu có span, đoạn mã, nhãn tự động, nhãn chấm tay (nếu mẫu thuộc tập D-07) và điểm. Vì đoạn mã là dữ liệu của tác giả, các mẫu nằm ở `runs/analysis/error-samples.jsonl`, không đưa lên Git. Phân loại nguyên nhân nằm ở `docs/reports/error-analysis.md`.

## 10. Hạn chế

- Nhãn sinh tự động từ khóa chống reentrancy mà nhà phát triển đã đặt (SBP), không phải từ lỗ hổng đã được xác nhận. Đợt chấm tay ở D-07 cho thấy nhiều câu lệnh nhãn 1 là khóa đặt để phòng xa (`docs/reports/label-audit.md`), nên chỉ số nên đọc là khả năng "tìm lại chỗ nhà phát triển đã khóa".
- Mô hình chỉ thấy thân hàm. Modifier như `nonReentrant` không có trong đồ thị (P-03 mục 1).
- Nếu dùng lưới thu gọn (`--grid reduced`), dòng "Lưới" ở mục 1 ghi rõ điều đó.
- Trên GPU, phép scatter có thể không tất định. Mục 7 ghi dung sai đo được.
- Mô hình theo bài báo nhưng không giống hệt: không có cạnh luồng dữ liệu (def-use) vì graph-v1 đã chuẩn hóa tên biến; embedding học từ đầu thay cho InferCode; loại câu lệnh suy từ graph-v1. Danh sách đầy đủ ở P-04 mục 3.1 và `docs/evidence-log.md`.

## 11. Chạy lại

Xem `docs/reproduce.md`. Lệnh chính, chạy từ gốc repo:

```powershell
.\run-full.ps1 -Grid full
```
