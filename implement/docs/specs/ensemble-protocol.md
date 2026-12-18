# Giao thức gộp ba mô hình SS-GNN (X-09)

Đặc tả này chốt **trước** khi có bất kỳ con số nào của bộ gộp trên test. Mọi lựa chọn dưới đây là đề xuất của nhóm [ĐX], không lấy từ bài báo.

## 1. Câu hỏi

SS-GNN của E-04 được huấn luyện với 3 seed, mỗi seed cho một mô hình. Ba mô hình cùng cấu hình, cùng dữ liệu, chỉ khác trọng số khởi tạo và thứ tự lô. F1 trên test của chúng lệch nhau khoảng 0,03, tức là mỗi mô hình có một phần cảnh báo là do ngẫu nhiên. Câu hỏi: chỉ báo một câu lệnh khi đa số mô hình cùng báo thì F1 mức câu lệnh có tốt hơn một mô hình đơn không?

Không huấn luyện gì thêm. Không đổi dữ liệu, nhãn, cách chia hay cách tính chỉ số.

## 2. Thành viên

Đúng ba run SS-GNN có dòng test trong `E4-main`, seed 0, 1, 2. Dùng đủ cả ba, không chọn bớt theo kết quả. Mỗi thành viên giữ ngưỡng τ của nó, đã chọn trên validation ở E-04.

## 3. Luật gộp

Với nút v, mô hình i cho điểm s_i(v) trong [0, 1]. Câu lệnh bị báo khi **ít nhất 2 trong 3** mô hình có s_i(v) ≥ τ_i.

Để có điểm liên tục cho PR-AUC và cho mức hợp đồng, dùng một điểm tương đương với luật bầu:

- độ vượt ngưỡng của từng mô hình: m_i(v) = logit(s_i(v)) − logit(τ_i);
- điểm gộp: s(v) = sigmoid(trung vị của m_1, m_2, m_3), ngưỡng τ = 0,5.

Trung vị của ba số không âm đúng khi ít nhất hai số không âm, nên s(v) ≥ 0,5 trùng với luật 2/3. Mã kiểm lại điều này ở **mọi** nút và dừng nếu lệch.

Ví dụ tính tay, τ = (0,9; 0,8; 0,6):

| Nút | s_1 | s_2 | s_3 | Số phiếu | Trung vị của m | Báo? |
| --- | --- | --- | --- | --- | --- | --- |
| a | 0,95 | 0,85 | 0,10 | 2 | +0,348 | có |
| b | 0,99 | 0,70 | 0,50 | 1 | −0,405 | không |

Ngưỡng mức hợp đồng τ_c chọn trên validation bằng đúng cách của mô hình đơn (F1 hợp đồng cao nhất, điểm hợp đồng là điểm lớn nhất trong các câu lệnh). Luật 2/3 không có tham số nào phải khớp ở mức câu lệnh.

## 4. Vì sao chọn luật này

Luật được chọn khi chỉ xem validation. Thử nhanh trên validation (97.495 nút, 716 nhãn 1):

| Cách | Cảnh báo | Precision | Recall | F1 |
| --- | --- | --- | --- | --- |
| Đơn, seed 0 / 1 / 2 | 826 / 921 / 1.122 | 0,556 / 0,522 / 0,467 | 0,641 / 0,672 / 0,732 | 0,595 / 0,588 / 0,570 |
| Trung bình logit, ngưỡng chọn lại | 932 | 0,548 | 0,714 | 0,620 |
| **Bầu 2/3** | **903** | **0,567** | **0,715** | **0,632** |
| Cả ba cùng báo | 567 | 0,637 | 0,504 | 0,563 |

Số của validation lạc quan cho mọi cách gộp, vì τ_i được chọn trên chính tập này. Chúng chỉ dùng để chọn luật, không dùng làm kết quả.

## 5. Chạy và khóa test

- Lệnh duy nhất được tính chỉ số trên test: `python -m sbpvd.scripts.run_full --x09`.
- Định nghĩa bộ gộp (run_id, sha256 checkpoint, τ_i của từng thành viên, luật, τ_c) ghi vào `results/x09/ensemble.json` trước khi đọc test; `config_hash` trong registry là hash của định nghĩa này.
- Registry: phương pháp `ssgnn-ens`, thí nghiệm `X9-main`, một dòng val và một dòng test. Cột seed ghi 0 theo quy ước, vì bộ gộp không có seed riêng. Khóa test chặn lần chạy thứ hai.
- Chỉ luật 2/3 được chạy trên test. Các cách gộp khác ở mục 4 không được chạy trên test.

## 6. So sánh và luật kết luận

So với SS-GNN đơn của `E4-main` trên cùng tập test: bootstrap theo hợp đồng, ghép cặp với từng seed rồi gộp (P-04 mục 7.4), và hiệu F1 câu lệnh với từng seed.

- **"Gộp giúp"** khi (a) khoảng bootstrap 95% của hiệu F1 câu lệnh (bộ gộp − SS-GNN đơn) nằm hẳn trên 0 **và** (b) hiệu dương so với cả 3 seed.
- **"Gộp làm giảm"** khi điều ngược lại đúng cho cả (a) và (b).
- Các trường hợp khác: **"chưa thấy khác biệt rõ"**.

Số cảnh báo, cảnh báo đúng, cảnh báo nhầm, bỏ sót, precision, recall, PR-AUC và mức hợp đồng chỉ để mô tả.

## 7. Giới hạn

- **So sánh bổ sung.** Tập test đã được dùng ở E-04, X-01, X-08, X-05 trước khi có ý tưởng này. Kết quả trả lời câu hỏi ở mục 1, không thay số chính của E-04.
- Chỉ có **một** bộ gộp, nên không đo được độ lệch của bộ gộp khi đổi seed. Muốn đo phải huấn luyện thêm nhiều bộ ba.
- Gộp chỉ giảm phần sai do ngẫu nhiên khi huấn luyện. Nó không sửa được sai do nhãn tự động, do đồ thị thiếu modifier, hay do cả ba mô hình cùng học sai.
- Thời gian chấm điểm gấp khoảng ba lần một mô hình.
