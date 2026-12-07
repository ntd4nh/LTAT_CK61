# 4. Mô hình SS-GNN, thực nghiệm và kết quả

> **NHÁP (R-03, chuẩn bị trước).** Các mục 4.1–4.3, 4.5 và 4.7 đã viết xong. Mục 4.4 và 4.6 mới có khung:
>
> - bảng ở mục 4.4 nằm giữa các dấu `<!-- AUTO:... -->` và được điền từ `implement/results/tables/` sau lần chạy chính thức `run_full`;
> - phần "Nhận xét" ở mục 4.4 và cột "Kết quả" ở mục 4.6 được viết sau khi có số liệu.
>
> Nhãn nguồn: **[TL]** theo bài báo (kèm trang), **[NTC]** theo mã/dữ liệu của tác giả, **[ĐX]** nhóm đề xuất, **[CXM]** cần xác minh. Mã TL-xx, NTC-xx, CXM-xx tra ở `implement/docs/evidence-log.md`.

## 4.1. SS-GNN theo cách hiểu của nhóm

**Bài báo nói gì.**

- Phát hiện lỗ hổng mức câu lệnh được mô hình hóa thành bài toán phân loại nút [TL, trang 4; TL-12]. Đồ thị được dựng cho từng hàm, và mô hình dự đoán cho từng nút [TL, trang 5; TL-18].
- SS-GNN tăng cường GNN bằng một ô child-sum Tree-LSTM (Tai và cộng sự, 2015) [TL, trang 2–3; TL-05].
- Ô này học đặc trưng cú pháp từ cây **trước khi** các nút kề nhau truyền thông tin cho nhau [TL, trang 3; TL-06].
- Bài báo so SS-GNN với bốn mô hình GNN phổ biến: Li 2015, Kipf & Welling 2016, Veličković 2017, Brody 2021 [TL, trang 4; TL-15]. Nhóm suy ra đó là GGNN, GCN, GAT, GATv2. Riêng GATv2 có căn cứ ở danh mục tham khảo [TL-25]; ba tên còn lại là suy luận [CXM-09].

**Bài báo không nói gì.** Bản in nhóm có không cho biết:

- Tree-LSTM được áp một lần trước GNN hay ở mọi bước truyền thông điệp;
- GNN nền, số lớp, kích thước ẩn, hàm mất mát, siêu tham số [CXM-06, CXM-07].

Hình khung phương pháp (Fig. 11) nằm ở phần nhóm chưa xem được, nên báo cáo không mô tả hình đó [CXM-15]. Mọi chi tiết dưới đây do nhóm tự chốt trong đặc tả P-04 (`implement/docs/specs/model-eval-protocol.md`, mục 3) [ĐX], và có thể phải đổi khi đọc được toàn văn.

**Kiến trúc nhóm chốt [ĐX, P-04 mục 3.1].** Mô hình xử lý một hàm qua bốn bước.

1. **Embedding token.** Mỗi nút j của cây AST con có vector x_j = E_type[types_j] + E_value[values_j], kích thước d_x = 100, học từ đầu.
   - Mã BSP_SC của tác giả dùng embedding InferCode [NTC-06].
   - Bài báo có trích InferCode [TL, trang 6; TL-21], nhưng bản in không nói mô hình có dùng nó hay không [CXM-14].
2. **Child-sum Tree-LSTM.** Áp cho từng cây con, tính từ lá lên gốc, theo công thức của Tai và cộng sự (2015) ở P-04 mục 3.1. Vector của câu lệnh v là trạng thái ẩn ở gốc cây: z_v = h_gốc(v).
3. **GGNN K bước trên CFG.** Khởi đầu h_v⁽⁰⁾ = z_v.
   - Cạnh CFG được dùng **hai chiều** [ĐX]. Nhờ vậy, một lời gọi ra ngoài nhận được thông tin từ lệnh ghi trạng thái đứng sau nó, tức đúng dạng reentrancy kinh điển.
   - Mô hình không phân biệt 8 loại cạnh [ĐX].
   - Nhóm chọn GGNN vì đây là mô hình đầu tiên trong danh sách bài báo so sánh, và được dùng nhiều cho phát hiện lỗ hổng trên đồ thị mã. Bài báo có trích một công trình như vậy (Zhou 2019) ở trang 3 [TL-24].
4. **Đầu phân loại.** Mạng hai lớp d_h → d_h/2 → 1, có ReLU và dropout. Mô hình cho p(v) = σ(logit_v) và ŷ(v) = 1 nếu p(v) ≥ τ.

```mermaid
flowchart LR
    subgraph N["Với mỗi nút câu lệnh v (làm song song cho mọi nút)"]
        direction TB
        T["Cây AST con của v<br/>types, values, parent"]
        X["Embedding token<br/>x_j = E_type[types_j] + E_value[values_j]<br/>d_x = 100, học từ đầu"]
        L["Child-sum Tree-LSTM<br/>tính từ lá lên gốc"]
        Z["z_v = trạng thái ẩn ở gốc cây<br/>d_h ∈ {100, 150}"]
        T --> X --> L --> Z
    end
    G["GGNN, K bước (K ∈ {2, 3, 4})<br/>trên cạnh CFG hai chiều,<br/>không phân biệt loại cạnh"]
    H["Đầu phân loại<br/>d_h → d_h/2 → 1, ReLU, dropout"]
    P["p(v) = σ(logit_v)<br/>ŷ(v) = 1 nếu p(v) ≥ τ<br/>τ chọn trên validation"]
    Z --> G --> H --> P
    B2["B2: thay Tree-LSTM bằng<br/>W_p · trung bình x_j"]
    B3["B3: K = 0<br/>bỏ bước GGNN"]
    B2 -.-> L
    B3 -.-> G
```

*Hình 4.1. Kiến trúc SS-GNN theo cách hiểu của nhóm. Hình do nhóm vẽ [ĐX, CXM-06], dựng theo mô tả ở trang 2–3 của bài báo [TL-05, TL-06] và đặc tả P-04; không dựa trên Fig. 11 của bài báo. Hai ô nét đứt là chỗ B2 và B3 khác SS-GNN. Nguồn: `implement/report/diagrams/kien-truc-ssgnn.mmd`.*

**Ví dụ trên fixture F02** (phần 1, mục 1.6). Câu lệnh cần tìm là nút 2, `rewardToken.transfer(msg.sender, amount);`.

- Tree-LSTM đọc cây của nút 2 theo quan hệ cha–con: lời gọi `transfer` trên một biến trạng thái. Tên tự đặt đã được thay bằng `STATE_VAR`, `LOCAL_VAR`, nên mô hình không học tên biến.
- Qua cạnh ngược 3 → 2, ngay sau bước GGNN đầu tiên, vector của nút 2 đã có thông tin của nút 3 `owed[msg.sender] = 0;`, tức lệnh ghi trạng thái sau lời gọi.
- B3 (K = 0) không có thông tin của nút 3. B2 có, nhưng mất thứ tự cha–con trong cây: hai câu lệnh có cùng tập token mà khác cấu trúc sẽ cho cùng một vector.

Hai tính chất của B2 và B3 vừa nêu được kiểm bằng test: `test_b3_ignores_cfg_edges_but_ssgnn_does_not` và `test_b2_ignores_tree_shape_but_ssgnn_does_not` (`implement/tests/test_ssgnn.py`).

**Các lựa chọn và nguồn của chúng.**

| Thành phần | Nhóm chọn | Nguồn |
| --- | --- | --- |
| Đơn vị dự đoán | Nút câu lệnh của đồ thị từng hàm | [TL, trang 4–5] |
| Vị trí Tree-LSTM | Child-sum, áp **một lần** trước GNN | "Child-sum" và "trước" theo [TL, trang 2–3]; "một lần" là [ĐX, CXM-06] |
| Vector câu lệnh | Trạng thái ở gốc cây | [ĐX]; BSP_SC lấy trung bình mọi nút cây [NTC-07] |
| Embedding token | Học từ đầu, d_x = 100 | [ĐX]; con số 100 theo BSP_SC [NTC-07] |
| GNN nền, số bước | GGNN, K ∈ {2, 3, 4} | [ĐX, CXM-06] |
| Cạnh | CFG hai chiều, không phân biệt loại | [ĐX] |
| Hàm mất mát | BCE có trọng số lớp dương w₊ = min(N_neg/N_pos, 50) | [ĐX, CXM-06] |
| Tối ưu | Adam, lr ∈ {10⁻³; 3·10⁻⁴}, cắt gradient 1,0, lô 32 đồ thị, tối đa 100 epoch, dừng sau 10 epoch không tăng F1 val | [ĐX]; BSP_SC dùng lr 0,01 [NTC-07] |
| Ngưỡng | τ và τ_c chọn trên validation | [ĐX] |

**Kích thước mô hình.** Từ vựng xây từ train có 38 token `types` và 1.815 token `values`, tức 185.300 tham số embedding. Từ vựng này được dựng ở lần kiểm tra kỹ thuật, có `vocab_hash` `446bb26ce9143dc0` trong `implement/results/check/technical-check.json`. Với cấu hình mặc định (d_h = 150, K = 3):

| Mô hình | Tree-LSTM | GGNN | Chiếu trung bình (B2) | Đầu phân loại | Tổng, kể cả embedding |
| --- | --- | --- | --- | --- | --- |
| SS-GNN | 150.600 | 203.400 | — | 11.401 | 550.701 |
| B2 | — | 203.400 | 15.150 | 11.401 | 415.251 |
| B3 | 150.600 | — | — | 11.401 | 347.301 |

Số liệu từ `sbpvd.models.ssgnn.count_parameters` với `configs/model/{ssgnn,b2,b3}.yaml`. Mô hình nhỏ, nên chi phí nằm ở cách tính Tree-LSTM theo từng tầng của cây, không nằm ở số tham số (mục 4.3).

## 4.2. Các phương pháp so sánh

Mỗi phương pháp so sánh trả lời một câu hỏi riêng (P-04 mục 3.2).

| Mã | Phương pháp | Khác SS-GNN ở đâu | Câu hỏi trả lời |
| --- | --- | --- | --- |
| **B2** | GNN không học cú pháp | Thay Tree-LSTM bằng trung bình embedding token của cây, chiếu d_x → d_h | Tree-LSTM có giúp gì không |
| **B3** | Tree-LSTM không ngữ cảnh | K = 0: không truyền thông điệp, mỗi câu lệnh được phân loại riêng | Ngữ cảnh CFG có giúp gì không |
| **B0a** | Luật: mọi lời gọi ra ngoài | Báo mọi câu lệnh có lời gọi ra ngoài | Mô hình có hơn luật đơn giản nhất không |
| **B0b** | Luật: gọi rồi ghi trạng thái | Báo lời gọi ra ngoài có đường đi trên CFG tới một lệnh ghi trạng thái | Mô hình có hơn mẫu reentrancy kinh điển không |
| **B1** | Slither 0.11.6 | `reentrancy-eth` + `reentrancy-no-eth`, ánh xạ cảnh báo về câu lệnh (phần 3, mục 3.8) | Mô hình so với một công cụ phân tích tĩnh |

- B2 và B3 khác SS-GNN **đúng một thành phần**. Test `test_config_files_differ_only_in_the_removed_component` và `test_parameter_sets_differ_only_in_the_removed_component` kiểm tra điều này trên tệp cấu hình và trên tập tham số.
- B0 và B1 chỉ cho điểm 0 hoặc 1, nên không có PR-AUC.

**Vì sao không dùng đúng các phương pháp đối chứng của bài báo.** Bài báo so với ba phương pháp học sâu và hai công cụ phân tích tĩnh [TL, trang 4; TL-14]. Ba phương pháp học sâu chỉ làm cấp hợp đồng [TL, trang 2; TL-07], nên không cho được dự đoán mức câu lệnh. Trong hai công cụ phân tích tĩnh, nhóm hiểu một là Slither và đã dùng làm B1 [CXM-08]. Thay cho các đối chứng còn lại, nhóm dùng B2 và B3 để tách vai trò từng thành phần, và B0 để có mốc so sánh rẻ nhất [ĐX]. Bốn loại GNN của bài báo được so ở việc mở rộng X-01, không thuộc phần cốt lõi.

## 4.3. Thiết lập thực nghiệm

**Dữ liệu.** Dùng `data-v1` (phần 2, mục 2.6): 104.283 hàm train, 13.100 val, 13.137 test.

- Mỗi lần chạy kiểm tra sha256 của dữ liệu với `implement/configs/data-v1.lock.json` trước khi bắt đầu.
- Dữ liệu lệch lớp mạnh: chỉ 5.775/774.083 câu lệnh train (0,75%) có nhãn 1 (`implement/docs/reports/data-stats.md`). Vì N_neg/N_pos ≈ 133 vượt trần, trọng số lớp dương w₊ dừng ở trần 50.

**Chọn siêu tham số (E4-tune).** Mỗi phương pháp học chạy trên một lưới với seed 0 (P-04 mục 6.1):

- lưới đầy đủ: d_h ∈ {100, 150}, K ∈ {2, 3, 4}, dropout ∈ {0,1; 0,3}, lr ∈ {10⁻³; 3·10⁻⁴}. SS-GNN và B2 có 24 cấu hình mỗi phương pháp, B3 có 8 (K = 0), tổng 56 run;
- lưới thu gọn, dùng khi thiếu tài nguyên: cố định d_h = 150 và dropout = 0,1. SS-GNN và B2 có 6 cấu hình, B3 có 2, tổng 14 run. Nếu dùng lưới này, mục 4.4 ghi rõ.

Cấu hình final là cấu hình có F1 mức câu lệnh trên **validation** cao nhất; gặp hòa thì chọn mô hình ít tham số hơn.

**Kết quả chính (E4-main).**

- SS-GNN, B2, B3 chạy với cấu hình final và 3 seed (0, 1, 2). Bảng báo trung bình ± độ lệch chuẩn mẫu.
- B0a, B0b, B1 không có tham số ngẫu nhiên nên chạy một lần.
- B1 chỉ được đánh giá trên các tệp Slither chạy được: 2.321/2.327 tệp test (phần 3, mục 3.8).

**Khóa tập test.** Hàm `sbpvd.eval.registry.check_test_allowed` chạy trước khi đọc tệp test và từ chối nếu:

- cấu hình không có `final: true`;
- `config_hash` khác cấu hình final;
- cặp (phương pháp, seed) đã có một dòng test hợp lệ trong registry.

**Truy vết từng con số.** Mỗi lần chạy ghi một dòng vào `implement/results/registry.csv`. Từ `run_id` lấy được commit, `config_hash`, hash split manifest, hash từ vựng, seed, đường dẫn và sha256 của checkpoint và tệp dự đoán. Mọi bảng ở mục 4.4 sinh từ registry, không gõ tay.

**Tính lặp lại.**

- `run_full` dự đoán lại trên CPU, nên chạy lại một cấu hình trên CPU phải ra đúng các chỉ số cũ.
- Khi huấn luyện trên GPU, phép scatter có thể không tất định; lệnh chấp nhận F1 lệch tới 0,005 [ĐX]. Dung sai đo được ở lần chạy chính thức nằm ở bảng `tolerance` của mục 4.4.

**Chi phí tính toán** (lần kiểm tra kỹ thuật trên RTX 3050 Ti Laptop; `implement/docs/reproduce.md` mục 4; không phải kết quả thí nghiệm):

| Mô hình | ms mỗi lô 32 đồ thị | Giây mỗi epoch |
| --- | --- | --- |
| SS-GNN | 34–39 | 125–144 |
| B3 | 34–35 | 124–128 |
| B2 | 6,5–8,4 | 24–31 |

Tree-LSTM chiếm gần hết thời gian, vì nó phải duyệt cây theo từng tầng, từ lá lên gốc. Thời gian của lần chạy chính thức sẽ được bổ sung sau khi chạy.

**Cách đo** (P-04 mục 7; phần 1, mục 1.6):

- ba mức: câu lệnh, tập ứng viên (câu lệnh có lời gọi ra ngoài) và hợp đồng;
- chỉ số: Precision, Recall, F1, và PR-AUC với phương pháp có điểm liên tục;
- hiệu F1 mức câu lệnh giữa SS-GNN và từng phương pháp có khoảng bootstrap 95%, lấy mẫu lại theo hợp đồng, 1.000 lần cho mỗi seed.

## 4.4. Kết quả

**Câu hỏi và cách kết luận, chốt trước khi có số liệu [ĐX].**

| # | Câu hỏi | So sánh | Kết luận "có" khi |
| --- | --- | --- | --- |
| Q1 | Tree-LSTM có giúp không | SS-GNN với B2 | Khoảng bootstrap 95% của hiệu F1 câu lệnh nằm hẳn trên 0 |
| Q2 | Ngữ cảnh CFG có giúp không | SS-GNN với B3 | Như Q1 |
| Q3 | Mô hình có hơn luật không | SS-GNN với B0a, B0b | Như Q1; xem thêm F1 trên tập ứng viên, nơi B0a luôn có Recall = 1 |
| Q4 | Mô hình so với Slither ra sao | SS-GNN với B1, chỉ trên tệp Slither chạy được | Như Q1. Đọc kèm phần 3, mục 3.8: Slither đo một điều khác nhãn SBP |
| Q5 | Nhiễu nhãn ảnh hưởng thế nào | F1 theo nhãn chấm tay và theo nhãn tự động, trên cùng 150 câu lệnh của D-07 | Không có ngưỡng; chỉ báo chênh lệch |

- Khoảng chứa 0 thì báo cáo ghi "chưa thấy khác biệt rõ", không ghi "tương đương".
- Khoảng nằm hẳn dưới 0 thì ghi rõ là phương pháp so sánh tốt hơn.
- Đây là khoảng bootstrap, không phải kiểm định thống kê chính thức.

**Lưới đã dùng**

<!-- AUTO:grid -->
(chưa chạy)
<!-- /AUTO:grid -->

**Bảng 4.1. Chọn siêu tham số trên validation (E4-tune)**

<!-- AUTO:tune -->
(chưa chạy)
<!-- /AUTO:tune -->

**Bảng 4.2. Kết quả chính trên test (E4-main)**

<!-- AUTO:main -->
(chưa chạy)
<!-- /AUTO:main -->

**Bảng 4.3. Khoảng bootstrap 95% của hiệu F1 mức câu lệnh**

<!-- AUTO:bootstrap -->
(chưa chạy)
<!-- /AUTO:bootstrap -->

**Bảng 4.4. Theo loại lời gọi và nguồn của mẫu neutral (E4-break)**

<!-- AUTO:break -->
(chưa chạy)
<!-- /AUTO:break -->

**Bảng 4.5. Nhãn chấm tay và nhãn tự động trên cùng tập con (E5-audit)**

<!-- AUTO:audit -->
(chưa chạy)
<!-- /AUTO:audit -->

**Bảng 4.6. Tính lặp lại**

<!-- AUTO:tolerance -->
(chưa chạy)
<!-- /AUTO:tolerance -->

### 4.4.1. Vai trò của Tree-LSTM (Q1: SS-GNN so với B2)

Đọc: Bảng 4.2, dòng SS-GNN và B2; Bảng 4.3, dòng B2.

**Nhận xét:** (viết sau khi chạy)

### 4.4.2. Vai trò của ngữ cảnh đồ thị (Q2: SS-GNN so với B3)

Đọc: Bảng 4.2, dòng SS-GNN và B3; Bảng 4.3, dòng B3.

**Nhận xét:** (viết sau khi chạy)

### 4.4.3. So với luật đơn giản (Q3: B0a, B0b)

Đọc: Bảng 4.2, cột tập ứng viên; Bảng 4.4.

**Nhận xét:** (viết sau khi chạy)

### 4.4.4. So với Slither (Q4: B1)

Đọc: Bảng 4.2, dòng B1; Bảng 4.3, dòng B1.

**Nhận xét:** (viết sau khi chạy)

### 4.4.5. Ảnh hưởng của nhiễu nhãn (Q5)

Đọc: Bảng 4.5; phần 2, mục 2.7. Ở D-07, chỉ 2/75 câu lệnh nhãn 1 có kết quả chấm cuối là `dung`; người chấm là tác tử AI (`implement/docs/reports/label-audit.md`).

**Nhận xét:** (viết sau khi chạy)

## 4.5. Vì sao không so trực tiếp với 91,40% và 89,77%

Bài báo báo cáo Precision 91,40% và Recall 89,77% cho reentrancy [TL, trang 5; TL-20]. Nhóm không đặt hai số này cạnh kết quả của mình, vì năm lý do.

1. **Khác mức.** Hai số đó là kết quả **cấp hợp đồng** [TL-20]. Kết quả chính của nhóm là mức câu lệnh.
2. **Khác dữ liệu.**
   - Nhóm tự xây `data-v1` từ `sbp_dataset` và SmartBugs-wild, lọc gần trùng và chia train/val/test theo nhóm (phần 2).
   - Mã BSP_SC của tác giả xáo ngẫu nhiên (không đặt seed) rồi cắt 80/10/10 theo từng đồ thị, không theo nhóm hợp đồng [NTC-07]. Cách chia trong bài báo chưa rõ [CXM-04].
3. **Khác luật nhãn.**
   - Nhóm đặt nhãn ở câu lệnh có lời gọi ra ngoài (luật L1).
   - Mẫu dữ liệu của tác giả cho thấy nhãn đặt ở nút modifier [NTC-04]. Bài báo làm cách nào vẫn chưa rõ [CXM-03].
4. **Khác mô hình.** Nhóm hiện thực SS-GNN từ vài câu mô tả. Kiến trúc, siêu tham số và embedding của tác giả chưa biết [CXM-06, CXM-14].
5. **Thiếu thông tin để đối chiếu.** Giá trị F1 tương ứng bị cắt trong bản in [TL-20]. Thiết lập thực nghiệm đầy đủ nằm ở phần nhóm chưa xem được [CXM-07].

Phép so có ý nghĩa là phép so **trong cùng dữ liệu, cùng nhãn và cùng cách đo**: SS-GNN so với B0, B1, B2, B3 ở mục 4.4. Bảng mức hợp đồng có ở Bảng 4.2, nhưng chỉ để đọc cùng đơn vị với các phương pháp cấp hợp đồng, không để so với bài báo.

## 4.6. Ưu và nhược điểm của phương pháp

Mỗi điểm dưới đây là một nhận định cần kiểm, kèm kết quả dùng để kiểm. Cột "Kết quả" được điền sau lần chạy chính thức. Điểm nào kết quả không ủng hộ thì ghi đúng như vậy, không bỏ đi.

**Ưu điểm (cần kiểm)**

| # | Nhận định | Kiểm bằng | Kết quả |
| --- | --- | --- | --- |
| U1 | Chỉ ra được câu lệnh nghi có lỗ hổng, không chỉ hợp đồng | F1 mức câu lệnh, Bảng 4.2; đầu ra demo (phần 3, mục 3.9) | (sau khi chạy) |
| U2 | Học được cấu trúc cú pháp mà không phụ thuộc tên biến | Q1, mục 4.4.1 | (sau khi chạy) |
| U3 | Dùng được ngữ cảnh luồng điều khiển quanh câu lệnh | Q2, mục 4.4.2; so với B0b, luật dùng cùng ý tưởng | (sau khi chạy) |
| U4 | Không cần luật viết tay; học thẳng từ nhãn SBP | Q3, mục 4.4.3 | (sau khi chạy) |

**Nhược điểm**

| # | Nhận định | Căn cứ hoặc cách kiểm | Kết quả |
| --- | --- | --- | --- |
| N1 | Huấn luyện chậm hơn GNN thường khoảng 4–6 lần mỗi epoch | **Đã đo:** 125–144 giây so với 24–31 giây của B2 (mục 4.3) | Đã có |
| N2 | Chỉ thấy thân hàm: không thấy modifier như `nonReentrant`, không thấy lời gọi trong hàm nội bộ | Phần 3, mục 3.7; nhóm `thieu_ngu_canh` trong phân tích lỗi E-05 | (sau khi chạy) |
| N3 | Học "chỗ lập trình viên đặt khóa", không học lỗ hổng đã xác nhận | Q5, mục 4.4.5 | (sau khi chạy) |
| N4 | Phụ thuộc ngưỡng τ khi dữ liệu lệch lớp mạnh (0,75% nhãn 1) | So F1 với PR-AUC trong Bảng 4.2 | (sau khi chạy) |
| N5 | Kết quả trên GPU có thể lệch nhẹ giữa hai lần chạy | Bảng 4.6 | (sau khi chạy) |

## 4.7. Hạn chế và mối đe dọa tính hợp lệ

- **Tính hợp lệ nội tại.**
  - Kiến trúc được dựng từ mô tả ngắn của bài báo [CXM-06]. Kết quả là của SS-GNN theo cách hiểu của nhóm, không phải của mô hình gốc.
  - Lưới siêu tham số nhỏ. Nếu dùng lưới thu gọn thì không gian tìm càng hẹp.
- **Tính hợp lệ cấu trúc.** Nhãn SBP đo "câu lệnh lập trình viên thấy cần khóa", không đo "câu lệnh khai thác được". Kiểm tra nhãn D-07 do tác tử AI chấm, không phải chuyên gia (phần 2, mục 2.7).
- **Tính hợp lệ bên ngoài.**
  - Chỉ xét reentrancy, trên hợp đồng Solidity 0.4–0.8 từ `sbp_dataset` và SmartBugs-wild.
  - Kết quả có thể không đúng với hợp đồng viết theo khuôn mẫu khác, ví dụ dùng thư viện khóa có sẵn.
- **Tính hợp lệ thống kê.** Chỉ có 3 seed. Khoảng bootstrap cho biết độ dao động theo mẫu hợp đồng, nhưng không thay cho kiểm định chính thức.

## 4.8. Nguồn số liệu

| Số liệu | Nguồn |
| --- | --- |
| Số hàm, câu lệnh, tỷ lệ nhãn 1 của `data-v1` | `implement/docs/reports/data-stats.md` |
| Kích thước từ vựng, `vocab_hash` | `implement/results/check/technical-check.json`; từ vựng dựng từ train |
| Số tham số | `sbpvd.models.ssgnn.count_parameters` với `configs/model/{ssgnn,b2,b3}.yaml` |
| Thời gian mỗi lô, mỗi epoch | `implement/docs/reproduce.md` mục 4 |
| Độ phủ của Slither trên test | Phần 3, mục 3.8; báo cáo E-03 |
| Kết quả chấm nhãn D-07 | `implement/docs/reports/label-audit.md` |
| Mọi bảng ở mục 4.4 | `implement/results/registry.csv` → `implement/results/tables/*.md`, sinh bởi `run_full` |
