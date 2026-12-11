---
marp: true
paginate: true
size: 16:9
footer: "Phần 4 · Mô hình SS-GNN và thực nghiệm"
---

<!--
Slide phần 4 (R-03). Cú pháp Marp; R-06 ghép và xuất PDF.
Lời nói của người trình bày nằm trong ghi chú HTML. Số liệu lấy từ implement/report/04-mo-hinh-thuc-nghiem.md.
Số liệu của lần chạy chính thức (lưới full, GPU) lấy từ results/tables/, khớp báo cáo phần 4 mục 4.4 và 4.6.
-->

# Phần 4. Mô hình SS-GNN và thực nghiệm

SS-GNN theo toàn văn bài báo · phương pháp so sánh · thiết lập · kết quả · X-01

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

## Kết quả chính trên test

![bg right:38% fit](../results/figures/f1-statement.svg)

| Phương pháp | F1 câu lệnh | PR-AUC | F1 hợp đồng |
| --- | --- | --- | --- |
| **SS-GNN** | **0,5166 ± 0,0344** | **0,4611** | **0,5164** |
| B2 (không Tree-LSTM) | 0,5040 ± 0,0066 | 0,4562 | 0,5061 |
| B3 (không đồ thị) | 0,4296 ± 0,0139 | 0,3666 | 0,4429 |
| B0a (mọi lời gọi) | 0,1963 | — | 0,1679 |
| B0b (gọi rồi ghi) | 0,1754 | — | 0,1578 |
| B1 (Slither) | 0,1109 | — | 0,1614 |

*Bảng 4.2, `results/tables/main.md`: trung bình ± độ lệch chuẩn qua 3 seed; B0, B1 chạy một lần*

<!--
SS-GNN cao nhất nhưng sát B2. F1 test của SS-GNN dao động 0,4890–0,5552 giữa ba seed (tune-ssgnn-16-75f279ea, main-ssgnn-s1-5bb645af, main-ssgnn-s2-dcf884cd), nhiều hơn khoảng cách với B2.
Mọi run_id nằm trong results/registry.csv; bảng sinh từ registry, không gõ tay.
-->

---

## Tree-LSTM và ngữ cảnh có giúp không?

![h:330](../results/figures/bootstrap.svg)

- **Q1, Tree-LSTM:** SS-GNN − B2 = 0,0122, khoảng [−0,0581; 0,0827] chứa 0, nên **chưa thấy khác biệt rõ**
- **Q2, ngữ cảnh đồ thị:** SS-GNN − B3 = 0,0863, khoảng [0,0079; 0,1620], nên **có**, dù cận dưới sát 0

<!--
Đọc theo luật ở slide 6. Q1 không ủng hộ nhận định Tree-LSTM giúp ích, trong khi Tree-LSTM làm mỗi epoch chậm gấp khoảng 3,6 lần (10,15 so với 2,82 giây).
Q3, Q4 (so với luật và Slither): khoảng nằm hẳn trên 0, hiệu 0,32–0,40. Nhưng Slither đo điều khác nhãn SBP.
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
| U1 | Chỉ ra câu lệnh, không chỉ hợp đồng | F1 câu lệnh, demo | Một phần: F1 0,5166; demo vẫn báo bản d2 đã sửa |
| U2 | Học cú pháp, không phụ thuộc tên biến | Q1 | **Không ủng hộ**: so B2 chưa rõ |
| U3 | Dùng ngữ cảnh luồng điều khiển | Q2, so B0b | Có: +0,0863 so B3, +0,3389 so B0b |
| N1 | Tree-LSTM làm huấn luyện chậm hơn | So thời gian mỗi epoch với B2 | Đúng: 10,15 so với 2,82 giây |
| N2 | Không thấy modifier, lời gọi trong hàm nội bộ | Phân tích lỗi E-05 | Đúng: 25/30 FP, 24/30 FN do thiếu ngữ cảnh |
| N3 | Học "chỗ đặt khóa", không phải lỗ hổng đã xác nhận | Q5 | Đúng: F1 nhãn tay 0,0803 so với 0,6239 |

<!--
Điểm nào kết quả không ủng hộ thì nói thẳng. Báo cáo mục 4.6 có thêm N4 (ngưỡng) và N5 (GPU).
-->

---

## Điểm cộng: so lớp GNN như RQ3 (X-01)

| Phương pháp | F1 câu lệnh trên test (3 seed) |
| --- | --- |
| SS-GNN | 0,5166 ± 0,0344 |
| GGNN | 0,5165 ± 0,0201 |
| GAT | 0,5052 ± 0,0211 |
| B2 (attention theo loại, túi token) | 0,5040 ± 0,0066 |
| GCN | 0,4983 ± 0,0200 |
| GATv2 | 0,4861 ± 0,0171 |

- 8 phép so (B2 − GNN: chỉ đổi lớp GNN; SS-GNN − GNN: như Table 7): khoảng bootstrap 95% đều chứa 0, **chưa thấy khác biệt rõ**
- Bài báo kết luận mô hình hơn cả bốn GNN; trên dữ liệu của nhóm chưa tái hiện được
- Bốn GNN chỉ dò 6 cấu hình (SS-GNN, B2: 24) mà vẫn ngang
- Không so với số của Table 7

<!--
Nguồn: implement/results/x01/tables/x01-main.md và x01-bootstrap.md (sinh từ registry, X1-main); báo cáo phần 4, mục 4.9.
-->
