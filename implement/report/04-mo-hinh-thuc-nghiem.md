# 4. Mô hình SS-GNN, thực nghiệm và kết quả

> **NHÁP (R-03, chuẩn bị trước).** Các mục 4.1–4.3, 4.5, 4.7 và 4.9 đã viết xong. Mục 4.4 và 4.6 mới có khung:
>
> - bảng ở mục 4.4 nằm giữa các dấu `<!-- AUTO:... -->` và được điền từ `implement/results/tables/` sau lần chạy chính thức `run_full`;
> - phần "Nhận xét" ở mục 4.4 và cột "Kết quả" ở mục 4.6 được viết sau khi có số liệu.
>
> Nhãn nguồn: **[TL]** theo bài báo, **[NTC]** theo mã/dữ liệu của tác giả, **[ĐX]** nhóm đề xuất, **[CXM]** chưa xác minh được. Mã TL-xx (trang của bản in 8 trang), TLT-xx (trang của toàn văn), NTC-xx, CXM-xx và K1 … K11 tra ở `implement/docs/evidence-log.md`.

## 4.1. SS-GNN theo bài báo và cách nhóm hiện thực

**Bài báo nói gì.** Nhóm đã đọc toàn văn (sổ căn cứ, mục 13).

- Phát hiện mức câu lệnh là bài toán phân loại nút trên đồ thị của từng hàm [TL, trang 4–5; TL-12, TL-18].
- Nội dung mỗi nút gồm cây AST con và **loại câu lệnh**. Loại câu lệnh là `nodeType` của gốc cây; `Assignment` được tách thành State/Memory Assignment, `FunctionCall` thành External/Internal FunctionCall [TLT-05, toàn văn trang 6].
- Cạnh là CFG của Slither cộng luồng dữ liệu def-use, có hướng. Thêm hai loại nút ảo không có nội dung: `v_fun` nhận cạnh từ mọi nút của hàm, `v_loop` nhận cạnh từ mọi nút trong một khối lặp [TLT-04, TLT-06, trang 6–7].
- Mô hình có ba phần [TLT-08 … TLT-12, trang 7–8]: Tree-LSTM child-sum cho vector cú pháp `h_syn` ở gốc cây (pt. 2); một lớp GCN có attention theo loại câu lệnh cho vector ngữ nghĩa `h_sem` (pt. 1, 4, 5); MLP trên `[h_syn | h_sem]` (pt. 6).
- Thiết lập: embedding 100, vector ẩn 64, lô 1024, Adamax, warmup tuyến tính, dropout 0,1 [TLT-17, trang 9].

**Kiến trúc nhóm hiện thực** (P-04 mục 3.1; `implement/src/sbpvd/models/ssgnn.py`). Mô hình xử lý một hàm qua năm bước.

1. **Embedding token.** Mỗi nút j của cây AST con có vector x_j = E_type[types_j] + E_value[values_j], d_x = 100, học từ đầu. Bài báo dùng InferCode [TLT-07]; nhóm không dùng [ĐX, K2].
2. **Child-sum Tree-LSTM** (Tai và cộng sự, 2015), tính từ lá lên gốc. `h_syn(v)` là trạng thái ẩn ở gốc cây, d_h = 64. Pt. 3 của bài báo viết khác dạng chuẩn của Tai 2015, nhóm theo Tai 2015 [ĐX, K3].
3. **Loại câu lệnh và nút ảo**, thêm ở bước tensor hóa nên `graph-v1` và `data-v1` không đổi (`implement/src/sbpvd/features/stmt_types.py`):
   - loại câu lệnh lấy theo bảng cố định 36 loại `stmt-types-v1`; External/Internal FunctionCall dựa trên `call_kind` của đồ thị, State/Memory Assignment dựa trên `writes_state` [ĐX, K4];
   - một nút `v_fun` cho mỗi hàm, một nút `v_loop` cho mỗi khối lặp, vector ban đầu bằng 0 [TL];
   - cạnh dùng **hai chiều** [ĐX, K5]. Theo đúng chiều của bài báo, nút câu lệnh không bao giờ nhận thông tin từ `v_fun`.
4. **GCN với attention theo loại câu lệnh**, L lớp: `h_i ← Σ_{j∈N(i)} φ_ij · ReLU(W h_j)`, với φ_ij là trung bình K = 4 đầu attention, mỗi đầu là softmax trên hàng xóm của `a_k^T [U_k t_i | U_k t_j]` và chỉ phụ thuộc loại câu lệnh t của hai nút [TL, pt. 1, 4, 5]. K, L, δ = ReLU, vòng tự thân là lựa chọn của nhóm [ĐX, K6].
5. **Đầu phân loại** trên `[h_syn | h_sem]`: 2·d_h → d_h → 1, có ReLU và dropout [TL, pt. 6]. p(v) = σ(logit_v), ŷ(v) = 1 nếu p(v) ≥ τ.

```mermaid
flowchart LR
    subgraph N["Với mỗi nút câu lệnh v (làm song song cho mọi nút)"]
        direction TB
        T["Cây AST con của v<br/>types, values, parent"]
        X["Embedding token<br/>x_j = E_type[types_j] + E_value[values_j]<br/>d_x = 100, học từ đầu"]
        L["Child-sum Tree-LSTM<br/>tính từ lá lên gốc"]
        Z["h_syn(v) = trạng thái ẩn ở gốc cây<br/>d_h = 64"]
        T --> X --> L --> Z
    end
    S["Loại câu lệnh t_v<br/>(stmt-types-v1)<br/>và nút ảo v_fun, v_loop"]
    G["GCN với attention theo loại câu lệnh,<br/>L lớp, K = 4 đầu,<br/>cạnh CFG và cạnh tới nút ảo, hai chiều"]
    H["Đầu phân loại trên [h_syn | h_sem]<br/>2·d_h → d_h → 1, ReLU, dropout"]
    P["p(v) = σ(logit_v)<br/>ŷ(v) = 1 nếu p(v) ≥ τ<br/>τ chọn trên validation"]
    Z --> G
    S --> G
    G -- "h_sem(v)" --> H
    Z -- "h_syn(v)" --> H
    H --> P
    B2["B2: thay Tree-LSTM bằng<br/>W_p · trung bình x_j"]
    B3["B3: L = 0, bỏ phần đồ thị<br/>MLP chỉ trên h_syn"]
    B2 -.-> L
    B3 -.-> G
```

*Hình 4.1. Kiến trúc SS-GNN mà nhóm hiện thực, vẽ theo pt. 1–6 ở toàn văn trang 7–8 [TLT-08 … TLT-12] và đặc tả P-04 mục 3.1; phần khác bài báo ghi ở sổ căn cứ mục 14. Không dựa trên Fig. 11 (quy tắc ở `AGENTS.md`). Hai ô nét đứt là chỗ B2 và B3 khác SS-GNN. Nguồn: `implement/report/diagrams/kien-truc-ssgnn.mmd`.*

**Ví dụ trên fixture F02** (phần 1, mục 1.6), hàm `claim` sau khi gỡ khóa. Loại câu lệnh dưới đây do `stmt_types.virtual_layout` tính trên đồ thị mà demo dựng (test `test_demo_graphs_carry_call_kind_like_the_dataset`).

| Nút | Câu lệnh | `call_kind` | Loại câu lệnh | Nhãn y |
| --- | --- | --- | --- | --- |
| 0 | ENTRY | — | `ENTRY` | −1 |
| 1 | `uint256 amount = owed[msg.sender];` | — | `VariableDeclarationStatement` | 0 |
| 2 | `rewardToken.transfer(msg.sender, amount);` | `external-call` | `External FunctionCall` | **1** |
| 3 | `owed[msg.sender] = 0;` | — | `State Assignment` | 0 |
| 4 | EXIT | — | `EXIT` | −1 |

- Hàm không có vòng lặp, nên chỉ có một nút ảo `v_fun`, nhận cạnh từ cả 5 nút.
- Tree-LSTM đọc cây của nút 2: lời gọi `transfer` trên một biến trạng thái. Tên tự đặt đã được thay bằng `STATE_VAR`, `LOCAL_VAR`, nên mô hình không học tên biến.
- Ở lớp đầu, nút 2 nhận thông tin của nút 3 qua cạnh ngược 3 → 2. Trọng số φ tính từ loại câu lệnh của nút 2 và các hàng xóm của nó (External FunctionCall, State Assignment, …), không từ nội dung, nên mô hình có thể học riêng mẫu "gọi ra ngoài rồi ghi trạng thái". Cùng lúc, `v_fun` gom vector của mọi câu lệnh; từ lớp thứ hai nút 2 nhận lại ngữ cảnh cả hàm từ `v_fun`.
- B3 (L = 0) chỉ có `h_syn(2)`, không biết nút 3 hay loại câu lệnh. B2 có ngữ cảnh, nhưng mất thứ tự cha–con trong cây: hai câu lệnh cùng tập token mà khác cấu trúc cho cùng một vector.

Các tính chất này được kiểm bằng test trong `implement/tests/test_ssgnn_paper.py`: attention tính tay trên một đồ thị nhỏ, φ chỉ đổi khi đổi loại câu lệnh, nút câu lệnh cần cạnh ngược mới nhận được thông tin từ `v_fun`, B3 không đổi điểm khi đổi đồ thị, B2 không đổi điểm khi đổi hình cây.

**Các lựa chọn và nguồn của chúng.**

| Thành phần | Nhóm chọn | Nguồn |
| --- | --- | --- |
| Đơn vị dự đoán | Nút câu lệnh của đồ thị từng hàm | [TL, trang 4–5] |
| Thứ tự | Tree-LSTM một lần cho mỗi cây, rồi lớp đồ thị | [TLT-08, pt. 1–2] |
| Vector câu lệnh | Trạng thái ở gốc cây | [TLT-10, pt. 2] |
| Embedding | Học từ đầu, d_x = 100 | 100 theo [TLT-17]; học từ đầu là [ĐX, K2] |
| Loại câu lệnh | Bảng `stmt-types-v1`, External/Internal theo `call_kind` | Ý tưởng [TLT-05]; cách ánh xạ [ĐX, K4] |
| Cạnh | CFG và cạnh tới `v_fun`/`v_loop`, hai chiều; không có def-use | Nút ảo [TLT-06]; hai chiều [ĐX, K5]; thiếu def-use [K1] |
| Lớp đồ thị | GCN với attention theo loại, K = 4, L ∈ {1, 2, 3} | Công thức [TLT-09, TLT-11]; K, L [ĐX, K6] |
| Đầu phân loại | MLP trên `[h_syn \| h_sem]` | [TLT-12, pt. 6] |
| Hàm mất mát | BCE có trọng số lớp dương w₊ = min(N_neg/N_pos, 50) | [ĐX]; bài báo không nói |
| Tối ưu | Adamax, lr ∈ {0,002; 0,0005}, warmup tuyến tính 1 epoch, lô 1024 đồ thị, cắt gradient 1,0, tối đa 100 epoch, dừng sau 10 epoch không tăng F1 val | Adamax, warmup, lô 1024 [TLT-17]; lr, độ dài warmup [ĐX, K8]; đơn vị lô [CXM, K7] |
| Ngưỡng | τ và τ_c chọn trên validation | [ĐX, K10] |

**Kích thước mô hình.** Từ vựng xây từ train có 38 token `types` và 1.815 token `values`, tức 185.300 tham số embedding token (`vocab_hash` `446bb26ce9143dc0` trong `implement/results/check/technical-check.json`). Với cấu hình mặc định (d_h = 64, L = 2):

| Mô hình | Tree-LSTM | Lớp đồ thị | Embedding loại câu lệnh | Chiếu trung bình (B2) | Đầu phân loại | Tổng, kể cả embedding |
| --- | --- | --- | --- | --- | --- | --- |
| SS-GNN | 42.240 | 60.416 | 3.600 | — | 8.321 | 299.877 |
| B2 | — | 60.416 | 3.600 | 6.464 | 8.321 | 264.101 |
| B3 | 42.240 | — | — | — | 4.225 | 231.765 |

Số liệu từ `sbpvd.models.ssgnn.count_parameters` với `configs/model/{ssgnn,b2,b3}.yaml`. Lớp đồ thị lớn hơn Tree-LSTM chủ yếu vì ma trận chiếu loại câu lệnh cho 4 đầu attention (100 × 256 mỗi lớp).

**Kiến trúc cũ.** Trước khi có toàn văn, nhóm đã cài Tree-LSTM (d_h = 150) → GGNN 3 bước → MLP chỉ trên vector sau GNN (550.701 tham số). Kiến trúc này vẫn nạp và tái lập được qua `configs/model/legacy/` (P-04 mục 3.4), nhưng không dùng cho E-04. Mỗi checkpoint và mỗi dòng registry ghi định danh kiến trúc (`architecture`, ví dụ `paper/typeattn/stmt-types-v1`), nên không thể nhầm kết quả của hai kiến trúc.

## 4.2. Các phương pháp so sánh

Mỗi phương pháp so sánh trả lời một câu hỏi riêng (P-04 mục 3.2).

| Mã | Phương pháp | Khác SS-GNN ở đâu | Câu hỏi trả lời |
| --- | --- | --- | --- |
| **B2** | Không học cú pháp dạng cây | Thay Tree-LSTM bằng trung bình embedding token của cây, chiếu d_x → d_h; phần đồ thị giữ nguyên | Tree-LSTM có giúp gì không |
| **B3** | Không học trên đồ thị | L = 0: bỏ lớp attention theo loại câu lệnh và GCN; MLP chỉ trên h_syn | Ngữ cảnh đồ thị (CFG, hàm, vòng lặp, loại câu lệnh) có giúp gì không |
| **B0a** | Luật: mọi lời gọi ra ngoài | Báo mọi câu lệnh có lời gọi ra ngoài | Mô hình có hơn luật đơn giản nhất không |
| **B0b** | Luật: gọi rồi ghi trạng thái | Báo lời gọi ra ngoài có đường đi trên CFG tới một lệnh ghi trạng thái | Mô hình có hơn mẫu reentrancy kinh điển không |
| **B1** | Slither 0.11.6 | `reentrancy-eth` + `reentrancy-no-eth`, ánh xạ cảnh báo về câu lệnh (phần 3, mục 3.8) | Mô hình so với một công cụ phân tích tĩnh |

- B2 và B3 khác SS-GNN **đúng một thành phần**. Test `test_config_files_differ_only_in_the_removed_component` và `test_parameter_sets_differ_only_in_the_removed_component` (`implement/tests/test_ssgnn_paper.py`) kiểm tra điều này trên tệp cấu hình và trên tập tham số.
- B0 và B1 chỉ cho điểm 0 hoặc 1, nên không có PR-AUC.

**Vì sao không dùng đúng các phương pháp đối chứng của bài báo.** Ở RQ1 bài báo so với TMP, Peculiar, CBGRU, Smartcheck và Slither; ở RQ2 (mức câu lệnh) với Smartcheck và Slither [TLT-16]. Ba phương pháp học sâu chỉ làm cấp hợp đồng [TL, trang 2; TL-07], nên không cho được dự đoán mức câu lệnh. Nhóm dùng Slither làm B1; Smartcheck không được cài lại. Thay cho các đối chứng còn lại, nhóm dùng B2 và B3 để tách vai trò từng thành phần, và B0 để có mốc so sánh rẻ nhất [ĐX]. So sánh với bốn GNN của RQ3 là việc mở rộng X-01 (mục 4.9).

## 4.3. Thiết lập thực nghiệm

**Dữ liệu.** Dùng `data-v1` (phần 2, mục 2.6): 104.283 hàm train, 13.100 val, 13.137 test.

- Mỗi lần chạy kiểm tra sha256 của dữ liệu với `implement/configs/data-v1.lock.json` trước khi bắt đầu.
- Dữ liệu lệch lớp mạnh: chỉ 5.775/774.083 câu lệnh train (0,75%) có nhãn 1 (`implement/docs/reports/data-stats.md`). Vì N_neg/N_pos ≈ 133 vượt trần, trọng số lớp dương w₊ dừng ở trần 50.
- Với lô 1024 hàm, một epoch có 102 bước tối ưu; warmup kéo dài đúng 102 bước đầu.

**Chọn siêu tham số (E4-tune).** Mỗi phương pháp học chạy trên một lưới với seed 0, quanh cấu hình của bài báo (P-04 mục 6.1):

- lưới đầy đủ: d_h ∈ {64, 128}, L ∈ {1, 2, 3}, dropout ∈ {0,1; 0,3}, lr ∈ {0,002; 0,0005}. SS-GNN và B2 có 24 cấu hình mỗi phương pháp, B3 có 8 (L = 0), tổng 56 run;
- lưới thu gọn, dùng khi thiếu tài nguyên: cố định d_h = 64 và dropout = 0,1 như bài báo. SS-GNN và B2 có 6 cấu hình, B3 có 2, tổng 14 run. Nếu dùng lưới này, mục 4.4 ghi rõ.

Cấu hình final là cấu hình có F1 mức câu lệnh trên **validation** cao nhất; gặp hòa thì chọn mô hình ít tham số hơn.

**Kết quả chính (E4-main).**

- SS-GNN, B2, B3 chạy với cấu hình final và 3 seed (0, 1, 2). Bảng báo trung bình ± độ lệch chuẩn mẫu.
- B0a, B0b, B1 không có tham số ngẫu nhiên nên chạy một lần.
- B1 chỉ được đánh giá trên các tệp Slither chạy được: 2.321/2.327 tệp test (phần 3, mục 3.8).

**Khóa tập test.** Hàm `sbpvd.eval.registry.check_test_allowed` chạy trước khi đọc tệp test và từ chối nếu:

- cấu hình không có `final: true`;
- `config_hash` khác cấu hình final;
- cặp (phương pháp, seed) đã có một dòng test hợp lệ trong registry.

**Truy vết từng con số.** Mỗi lần chạy ghi một dòng vào `implement/results/registry.csv`. Từ `run_id` lấy được commit, `config_hash`, kiến trúc, hash split manifest, hash từ vựng, seed, đường dẫn và sha256 của checkpoint và tệp dự đoán. `run_full --verify` đối chiếu lại từng dòng với tệp thật. Mọi bảng ở mục 4.4 sinh từ registry, không gõ tay.

**Tính lặp lại.**

- `run_full` dự đoán lại trên CPU, nên chạy lại một cấu hình trên CPU phải ra đúng các chỉ số cũ. Mô hình tránh phép lấy hàng `x[idx]` vì đạo hàm của nó không tất định trên CPU nhiều luồng; test kiểm tra gradient giống hệt từng bit (P-04 mục 4.4).
- Khi huấn luyện trên GPU, phép scatter có thể không tất định; lệnh chấp nhận F1 lệch tới 0,005 [ĐX]. Dung sai đo được ở lần chạy chính thức nằm ở bảng `tolerance` của mục 4.4.

**Chi phí tính toán.** Số đo cũ trong `implement/docs/reproduce.md` mục 4 là của kiến trúc cũ với lô 32, nên không dùng cho kiến trúc mới. Thời gian mỗi lô 1024 và mỗi epoch của kiến trúc mới được đo bằng `run_full --check` trên máy huấn luyện (`implement/results/check/technical-check.json`) và điền vào đây cùng thời gian của lần chạy chính thức.

**Cách đo** (P-04 mục 7; phần 1, mục 1.6):

- ba mức: câu lệnh, tập ứng viên (câu lệnh có lời gọi ra ngoài) và hợp đồng;
- chỉ số: Precision, Recall, F1, và PR-AUC với phương pháp có điểm liên tục;
- hiệu F1 mức câu lệnh giữa SS-GNN và từng phương pháp có khoảng bootstrap 95%, lấy mẫu lại theo hợp đồng, 1.000 lần cho mỗi seed.

## 4.4. Kết quả

**Câu hỏi và cách kết luận, chốt trước khi có số liệu [ĐX].**

| # | Câu hỏi | So sánh | Kết luận "có" khi |
| --- | --- | --- | --- |
| Q1 | Tree-LSTM có giúp không | SS-GNN với B2 | Khoảng bootstrap 95% của hiệu F1 câu lệnh nằm hẳn trên 0 |
| Q2 | Ngữ cảnh đồ thị có giúp không | SS-GNN với B3 | Như Q1 |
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

### 4.4.2. Vai trò của phần học trên đồ thị (Q2: SS-GNN so với B3)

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
   - Bài báo lấy 6.000 hợp đồng solc 0.5–0.8 [TLT-15]; `data-v1` có cả solc 0.4. Mã BSP_SC của tác giả xáo ngẫu nhiên (không đặt seed) rồi cắt 80/10/10 theo từng đồ thị, không theo nhóm hợp đồng [NTC-07]; toàn văn không mô tả cách chia [CXM-04].
3. **Khác luật nhãn.**
   - Nhóm đặt nhãn ở câu lệnh có lời gọi ra ngoài (luật L1).
   - Mẫu dữ liệu của tác giả cho thấy nhãn đặt ở nút modifier [NTC-04]. Toàn văn chỉ nói đoạn mã đã gỡ SBP nhận nhãn vulnerable, không nói câu lệnh nào khi SBP là modifier [TLT-03, CXM-03].
4. **Khác mô hình.** Nhóm hiện thực theo pt. 1–6 của toàn văn, nhưng không có cạnh def-use, không dùng InferCode, và tự chọn số lớp, số đầu attention, lr (sổ căn cứ mục 14, K1–K8).
5. **Bảng mức câu lệnh của bài báo gộp 7 loại lỗ hổng.** Table 5 và Table 7 là mức câu lệnh nhưng gộp IO, ERC20-TOD, RE, UR, ULC, DosGL, AC [TLT-19, TLT-20]; Table 6 chỉ cho Recall của từng loại. Table 7 còn có chỗ không nhất quán: P và R của SS-GNN đảo chỗ so với Table 5, F1 của GAT tính lại từ P, R là 78,53 thay vì 75,52 [TLT-21].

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
| N1 | Tree-LSTM làm huấn luyện chậm hơn hẳn mô hình không có cây | So thời gian mỗi epoch của SS-GNN với B2 (mục 4.3). Với kiến trúc cũ đã đo được 125–144 giây so với 24–31 giây; kiến trúc mới đo lại bằng `--check` | (sau khi chạy) |
| N2 | Chỉ thấy thân hàm: không thấy modifier như `nonReentrant`, không thấy lời gọi trong hàm nội bộ (loại câu lệnh không phân tích liên thủ tục, K4), không có cạnh def-use (K1) | Phần 3, mục 3.7; nhóm `thieu_ngu_canh` trong phân tích lỗi E-05 | (sau khi chạy) |
| N3 | Học "chỗ lập trình viên đặt khóa", không học lỗ hổng đã xác nhận | Q5, mục 4.4.5 | (sau khi chạy) |
| N4 | Phụ thuộc ngưỡng τ khi dữ liệu lệch lớp mạnh (0,75% nhãn 1) | So F1 với PR-AUC trong Bảng 4.2 | (sau khi chạy) |
| N5 | Kết quả trên GPU có thể lệch nhẹ giữa hai lần chạy | Bảng 4.6 | (sau khi chạy) |

## 4.7. Hạn chế và mối đe dọa tính hợp lệ

- **Tính hợp lệ nội tại.**
  - Kiến trúc theo pt. 1–6 của toàn văn, nhưng còn 11 điểm khác bài báo (sổ căn cứ mục 14), quan trọng nhất là thiếu cạnh def-use và không có InferCode. Kết quả là của SS-GNN do nhóm hiện thực, không phải của mô hình gốc.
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
| Số tham số | `sbpvd.models.ssgnn.count_parameters` với `configs/model/{ssgnn,b2,b3}.yaml` và từ vựng 38/1.815 token |
| Loại câu lệnh và nút ảo của ví dụ F02 | `sbpvd.features.stmt_types.virtual_layout`; test `test_demo_graphs_carry_call_kind_like_the_dataset` |
| Công thức, thiết lập và bảng của bài báo | Sổ căn cứ `implement/docs/evidence-log.md`, mục 13 (TLT-xx, trang toàn văn) |
| Thời gian mỗi lô, mỗi epoch | `run_full --check` trên máy huấn luyện (`implement/results/check/technical-check.json`) |
| Độ phủ của Slither trên test | Phần 3, mục 3.8; báo cáo E-03 |
| Kết quả chấm nhãn D-07 | `implement/docs/reports/label-audit.md` |
| Mọi bảng ở mục 4.4 | `implement/results/registry.csv` → `implement/results/tables/*.md`, sinh bởi `run_full` |

## 4.9. Kịch bản điểm cộng: so lớp GNN như RQ3 của bài báo (X-01)

**Vì sao chọn kịch bản này.** RQ3 của bài báo so SS-GNN với GGNN, GCN, GAT, GATv2 ở mức câu lệnh [TLT-14] và là một trong ba câu hỏi nghiên cứu chính. Kịch bản này dùng lại toàn bộ dữ liệu, giao thức và khóa test của E-04, nên làm được trong phạm vi của nhóm.

**Thiết kế (chốt trước khi chạy, P-04 mục 3.3).**

- Bốn phương pháp `rq3-gcn`, `rq3-ggnn`, `rq3-gat`, `rq3-gatv2` là B2 với lớp attention theo loại câu lệnh thay bằng lớp GNN tương ứng của PyTorch Geometric. Đồ thị, nút ảo, đầu vào túi token và đầu phân loại giữ nguyên.
- Bài báo cho các GNN này đọc nút như chuỗi token của câu lệnh [TLT-23]. Khung B2 (trung bình embedding token) là cách gần nhất trong mã của nhóm.
- Hai phép so trả lời hai câu hỏi khác nhau:
  - **B2 − rq3-\***: chỉ đổi lớp truyền thông điệp. Trả lời: attention theo loại câu lệnh có hơn GNN phổ biến khi cùng biểu diễn nút không;
  - **SS-GNN − rq3-\***: đổi cả biểu diễn nút (Tree-LSTM) lẫn lớp truyền thông điệp, giống cách đặt của Table 7. Trả lời: mô hình đầy đủ có hơn GNN phổ biến không.
- Lưới thu gọn (6 cấu hình mỗi phương pháp), seed 0 để chọn, 3 seed trên test, khóa test và bootstrap ghép cặp như E-04. Mỗi (phương pháp, seed) chạy trên test đúng một lần.
- Không so với số của Table 7 (sổ căn cứ TLT-21, mục 4.5).

**Tình trạng.** Chưa có kết quả thật. Lệnh `python -m sbpvd.scripts.run_full --x01 --grid reduced` đã chạy thông trên dữ liệu giả (`tests/test_run_full.py::test_x01_runs_after_e04_with_its_own_rows_and_test_lock`): từ chối chạy khi E-04 chưa xong, thêm dòng `X1-tune`, `X1-main` vào registry, `--verify` đạt, chạy lại không đổi registry. Trên `data-v1`, X-01 chạy sau khi E-04 đã ✅, theo luật việc mở rộng của `AGENTS.md`. Bảng và hình sẽ sinh vào `implement/results/x01/` và `implement/docs/reports/experiments.md` mục 8; phần này chỉ ghi là đã thực nghiệm khi các dòng `X1-main` có trong registry.
