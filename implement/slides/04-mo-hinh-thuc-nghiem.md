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

SS-GNN theo cách hiểu của nhóm · phương pháp so sánh · thiết lập · kết quả

Người trình bày: C – Danh

<!--
Phần 3 cho mỗi hàm một đồ thị: nút là câu lệnh mang cây AST con, cạnh là CFG. Phần này là mô hình học trên đồ thị đó.
-->

---

## Bài báo nói gì, không nói gì

**Có trong bản in** [TL]

- Phát hiện mức câu lệnh = phân loại nút, đồ thị cho từng hàm (tr. 4–5)
- SS-GNN = GNN + ô **child-sum Tree-LSTM** (tr. 2–3)
- Tree-LSTM học cú pháp **trước khi** truyền thông điệp giữa các nút (tr. 3)

**Không có** → nhóm tự chốt **[ĐX, CXM]**

- Tree-LSTM áp một lần hay ở mọi bước; GNN nền; số lớp; kích thước; hàm mất mát; siêu tham số
- Không mô tả Fig. 11: nhóm chưa xem được

<!--
Nhấn mạnh: mọi chi tiết kiến trúc ở slide sau là của nhóm, ghi trong đặc tả P-04. Kết quả là của "SS-GNN theo cách hiểu của nhóm".
-->

---

## Kiến trúc nhóm chốt [ĐX]

| Bước | Làm gì |
| --- | --- |
| 1. Embedding | x_j = E_type + E_value, d_x = 100, học từ đầu |
| 2. Tree-LSTM | Child-sum, từ lá lên gốc; vector câu lệnh = trạng thái ở **gốc** cây |
| 3. GGNN | K ∈ {2, 3, 4} bước trên cạnh CFG **hai chiều** |
| 4. Phân loại | d_h → d_h/2 → 1; ŷ = 1 nếu p ≥ τ (τ chọn trên validation) |

- Cạnh hai chiều: lời gọi ra ngoài "thấy" lệnh ghi trạng thái **sau** nó
- 550.701 tham số (d_h 150, K 3); B2: 415.251; B3: 347.301

<!--
Sơ đồ đầy đủ là Hình 4.1 trong báo cáo, do nhóm vẽ (report/diagrams/kien-truc-ssgnn.mmd).
Ví dụ F02: nút transfer nhận thông tin của nút "owed[msg.sender] = 0" qua cạnh ngược ngay ở bước GGNN đầu tiên.
-->

---

## Mỗi phương pháp so sánh trả lời một câu hỏi

| Mã | Khác SS-GNN ở đâu | Câu hỏi |
| --- | --- | --- |
| **B2** | Bỏ Tree-LSTM, lấy trung bình token | Tree-LSTM có giúp không? |
| **B3** | K = 0, bỏ GGNN | Ngữ cảnh CFG có giúp không? |
| **B0a** | Luật: mọi lời gọi ra ngoài | Hơn luật đơn giản nhất không? |
| **B0b** | Luật: gọi rồi ghi trạng thái | Hơn mẫu reentrancy kinh điển không? |
| **B1** | Slither | So với công cụ phân tích tĩnh? |

- B2, B3 khác **đúng một thành phần** (có test kiểm tra)
- Ba phương pháp học sâu của bài báo chỉ làm cấp hợp đồng [TL, tr. 2] → không dùng được ở mức câu lệnh

<!--
Bốn loại GNN bài báo so (GGNN, GCN, GAT, GATv2, tên là suy luận) để ở việc mở rộng X-01.
-->

---

## Thiết lập thực nghiệm

- `data-v1`: 104.283 / 13.100 / 13.137 hàm; chỉ **0,75%** câu lệnh train có nhãn 1 → w₊ = 50 (trần)
- Chọn siêu tham số trên **validation**, seed 0: lưới đầy đủ 56 run (thu gọn 14)
- Test: cấu hình final, 3 seed; B0, B1 chạy một lần
- **Khóa test trong mã**: chỉ cấu hình `final: true`, mỗi (phương pháp, seed) một lần
- Mỗi con số truy về `run_id` → commit, cấu hình, dữ liệu, checkpoint

<!--
Chi phí: SS-GNN 125–144 giây mỗi epoch, B2 24–31 giây (RTX 3050 Ti Laptop, lần kiểm tra kỹ thuật). Tree-LSTM tính theo từng tầng của cây nên chậm.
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
4. Khác mô hình: nhóm dựng lại từ vài câu mô tả [CXM]
5. F1 của bài báo bị cắt trong bản in; thiết lập đầy đủ chưa xem được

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
| N1 | Chậm hơn GNN thường 4–6 lần mỗi epoch | Đo ở kiểm tra kỹ thuật | **Đã có** |
| N2 | Không thấy modifier, lời gọi trong hàm nội bộ | Phân tích lỗi E-05 | (chờ) |
| N3 | Học "chỗ đặt khóa", không phải lỗ hổng đã xác nhận | Q5 | (chờ) |

<!--
Điểm nào kết quả không ủng hộ thì nói thẳng. Báo cáo mục 4.6 có thêm N4 (ngưỡng) và N5 (GPU).
-->
