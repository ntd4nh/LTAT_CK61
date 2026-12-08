---
marp: true
paginate: true
size: 16:9
footer: "Phần 4 · Mô hình SS-GNN và thực nghiệm · C – Danh"
---

<!--
Slide phần 4 (R-03, nháp). Cú pháp Marp; R-06 ghép và xuất PDF.
Lời nói của người trình bày nằm trong ghi chú HTML. Số liệu lấy từ implement/report/04-mo-hinh-thuc-nghiem.md.
Ba slide còn chờ số liệu của run_full: kết quả chính (slide 7), Tree-LSTM và ngữ cảnh (slide 8), ưu và nhược điểm (slide 10, cột kết quả).
-->

# Phần 4. Mô hình SS-GNN và thực nghiệm

SS-GNN theo toàn văn bài báo · phương pháp so sánh · thiết lập · kết quả · X-01

Người trình bày: C – Danh

<!--
Phần 3 cho mỗi hàm một đồ thị: nút là câu lệnh mang cây AST con, cạnh là CFG. Phần này là mô hình học trên đồ thị đó.
-->

---

## Bài báo nói gì (toàn văn), nhóm làm gì

**Toàn văn** [TL, trang của toàn văn; sổ căn cứ mục 13]

- Nút = cây AST con + **loại câu lệnh** (State/Memory Assignment, External/Internal FunctionCall) (tr. 6)
- Cạnh CFG + def-use, có hướng; nút ảo **v_fun**, **v_loop** (tr. 6–7)
- Tree-LSTM child-sum → **GCN với attention theo loại câu lệnh** → MLP trên [h_syn | h_sem] (pt. 1–6, tr. 7–8)
- Embedding 100, ẩn 64, lô 1024, Adamax, warmup tuyến tính, dropout 0,1 (tr. 9)

**Nhóm khác ở đâu** [ĐX, sổ căn cứ mục 14]

- Không có cạnh def-use (`graph-v1` đã chuẩn hóa tên biến); embedding học từ đầu, không InferCode
- Cạnh tới nút ảo dùng hai chiều; số lớp, số đầu, lr chọn trên validation

<!--
Toàn văn có từ 08/12/2026, lưu ngoài Git vì bản quyền. Mô hình đã viết lại theo pt. 1–6. Kiến trúc cũ (GGNN) vẫn nạp được nhưng không dùng cho E-04.
Không mô tả Fig. 11 (quy tắc trong AGENTS.md).
-->

---

## Kiến trúc nhóm hiện thực

| Bước | Làm gì |
| --- | --- |
| 1. Embedding | x_j = E_type + E_value, d_x = 100, học từ đầu |
| 2. Tree-LSTM | Child-sum, từ lá lên gốc; h_syn = trạng thái ở **gốc** cây, d_h = 64 |
| 3. Loại câu lệnh, nút ảo | Bảng 36 loại `stmt-types-v1`; v_fun cho hàm, v_loop cho mỗi vòng lặp |
| 4. GCN + attention theo loại | L ∈ {1, 2, 3} lớp, K = 4 đầu; trọng số chỉ phụ thuộc **loại** câu lệnh |
| 5. Phân loại | MLP trên [h_syn \| h_sem]; ŷ = 1 nếu p ≥ τ (τ chọn trên validation) |

- 299.877 tham số (d_h 64, L 2); B2: 264.101; B3: 231.765
- Ví dụ F02: lời gọi `transfer` là External FunctionCall, lệnh `owed[...] = 0` là State Assignment

<!--
Sơ đồ đầy đủ là Hình 4.1 trong báo cáo (report/diagrams/kien-truc-ssgnn.mmd).
Ví dụ F02: ở lớp đầu nút transfer nhận thông tin của nút "owed[msg.sender] = 0" qua cạnh ngược, với trọng số tính từ loại câu lệnh; từ lớp hai nó nhận ngữ cảnh cả hàm từ v_fun.
-->

---

## Mỗi phương pháp so sánh trả lời một câu hỏi

| Mã | Khác SS-GNN ở đâu | Câu hỏi |
| --- | --- | --- |
| **B2** | Bỏ Tree-LSTM, lấy trung bình token | Tree-LSTM có giúp không? |
| **B3** | L = 0, bỏ phần đồ thị | Ngữ cảnh đồ thị có giúp không? |
| **B0a** | Luật: mọi lời gọi ra ngoài | Hơn luật đơn giản nhất không? |
| **B0b** | Luật: gọi rồi ghi trạng thái | Hơn mẫu reentrancy kinh điển không? |
| **B1** | Slither | So với công cụ phân tích tĩnh? |

- B2, B3 khác **đúng một thành phần** (có test kiểm tra)
- Ba phương pháp học sâu của bài báo chỉ làm cấp hợp đồng [TL, tr. 2] → không dùng được ở mức câu lệnh

<!--
Bốn GNN của RQ3 (GGNN, GCN, GAT, GATv2; toàn văn tr. 9) để ở việc mở rộng X-01, slide cuối.
-->

---

## Thiết lập thực nghiệm

- `data-v1`: 104.283 / 13.100 / 13.137 hàm; chỉ **0,75%** câu lệnh train có nhãn 1 → w₊ = 50 (trần)
- Cấu hình gốc theo bài báo: Adamax, warmup 1 epoch, lô 1024
- Chọn siêu tham số trên **validation**, seed 0: lưới đầy đủ 56 run (thu gọn 14)
- Test: cấu hình final, 3 seed; B0, B1 chạy một lần
- **Khóa test trong mã**: chỉ cấu hình `final: true`, mỗi (phương pháp, seed) một lần
- Mỗi con số truy về `run_id` → commit, cấu hình, dữ liệu, checkpoint

<!--
Chi phí của kiến trúc mới đo bằng run_full --check trên máy huấn luyện. Số cũ (125–144 giây mỗi epoch) là của kiến trúc cũ với lô 32.
-->

---

## Câu hỏi và cách kết luận, chốt trước khi chạy

| | So sánh | "Có" khi |
| --- | --- | --- |
| Q1 | SS-GNN – B2 | Khoảng bootstrap 95% của hiệu F1 câu lệnh nằm hẳn trên 0 |
| Q2 | SS-GNN – B3 | Như Q1 |
| Q3 | SS-GNN – B0a, B0b | Như Q1; xem thêm tập ứng viên |
| Q4 | SS-GNN – B1 | Như Q1, chỉ trên tệp Slither chạy được |
| Q5 | Nhãn chấm tay – nhãn tự động | Báo chênh lệch trên 150 câu lệnh D-07 |

Khoảng chứa 0 → "chưa thấy khác biệt rõ", không nói "tương đương"

<!--
Viết luật kết luận trước khi có số để không chọn cách đọc theo kết quả.
-->

---

## Kết quả chính trên test (chờ `run_full`)

*Bảng 4.2 của báo cáo: P, R, F1, PR-AUC mức câu lệnh; F1 tập ứng viên; F1 mức hợp đồng; trung bình ± độ lệch chuẩn qua 3 seed.*

(chưa chạy)

<!--
Thay bằng bảng rút gọn từ results/tables/main.md và hình results/figures/f1-statement.svg. Mỗi số phải có run_id trong registry.
-->

---

## Tree-LSTM và ngữ cảnh có giúp không? (chờ `run_full`)

*Bảng 4.3 của báo cáo: hiệu F1 mức câu lệnh và khoảng bootstrap 95%.*

(chưa chạy)

<!--
Thay bằng hình results/figures/bootstrap.svg và một câu kết luận cho Q1, Q2 theo luật ở slide 6.
-->

---

## Vì sao không so với 91,40% / 89,77%

1. Đó là kết quả **cấp hợp đồng** [TL, tr. 5]; của nhóm là mức câu lệnh
2. Khác dữ liệu: nhóm lọc trùng và chia theo nhóm; BSP_SC xáo rồi cắt theo đồ thị [NTC]
3. Khác luật nhãn: nhóm đặt ở câu lệnh gọi ra ngoài; mẫu của tác giả đặt ở nút modifier [NTC]
4. Khác mô hình: không có def-use, không InferCode, tự chọn L, K, lr (sổ căn cứ mục 14)
5. Bảng mức câu lệnh của bài báo gộp 7 loại lỗ hổng; Table 7 còn số không nhất quán

→ Chỉ so **trong cùng dữ liệu, nhãn, cách đo**: SS-GNN với B0–B3

<!--
Nếu bị hỏi "vậy mô hình của nhóm tốt hay kém hơn bài báo": không trả lời được bằng số, và nói rõ vì sao.
-->

---

## Ưu và nhược điểm

| | Nhận định | Kiểm bằng | Kết quả |
| --- | --- | --- | --- |
| U1 | Chỉ ra câu lệnh, không chỉ hợp đồng | F1 câu lệnh, demo | (chờ) |
| U2 | Học cú pháp, không phụ thuộc tên biến | Q1 | (chờ) |
| U3 | Dùng ngữ cảnh luồng điều khiển | Q2, so B0b | (chờ) |
| N1 | Tree-LSTM làm huấn luyện chậm hơn | So thời gian mỗi epoch với B2 | (chờ) |
| N2 | Không thấy modifier, lời gọi trong hàm nội bộ | Phân tích lỗi E-05 | (chờ) |
| N3 | Học "chỗ đặt khóa", không phải lỗ hổng đã xác nhận | Q5 | (chờ) |

<!--
Điểm nào kết quả không ủng hộ thì nói thẳng. Báo cáo mục 4.6 có thêm N4 (ngưỡng) và N5 (GPU).
-->

---

## Điểm cộng: so lớp GNN như RQ3 (X-01, kế hoạch đã chốt)

| Phép so | Đổi gì | Câu hỏi |
| --- | --- | --- |
| B2 − rq3-* | Chỉ lớp GNN (attention theo loại ↔ GCN, GGNN, GAT, GATv2) | Attention theo loại câu lệnh có giúp không? |
| SS-GNN − rq3-* | Cả biểu diễn nút lẫn lớp GNN, như Table 7 | Mô hình đầy đủ có hơn GNN phổ biến không? |

- Cùng `data-v1`, lưới thu gọn, 3 seed, khóa test và bootstrap như E-04
- Đã chạy thông trên dữ liệu giả; trên `data-v1` chạy sau E-04: `run_full --x01 --grid reduced`
- Không so với số của Table 7

<!--
Chỉ nói "đã thực nghiệm" khi registry có dòng X1-main. Bảng sinh vào results/x01/ và experiments.md mục 8.
-->
