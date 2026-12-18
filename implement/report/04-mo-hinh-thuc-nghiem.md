# 4. Mô hình SS-GNN, thực nghiệm và kết quả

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

**Vì sao không dùng đúng các phương pháp đối chứng của bài báo.** Ở RQ1 bài báo so với TMP, Peculiar, CBGRU, Smartcheck và Slither; ở RQ2 (mức câu lệnh) với Smartcheck và Slither [TLT-16]. Ba phương pháp học sâu chỉ làm cấp hợp đồng [TL, trang 2; TL-07], nên không cho được dự đoán mức câu lệnh. Nhóm dùng Slither làm B1; SmartCheck được thêm sau ở việc mở rộng X-08 (mục 4.10). Hai việc mở rộng khác đi theo hướng của bài báo: thêm cạnh phụ thuộc dữ liệu (X-05, mục 4.11) và thêm loại lỗ hổng thứ hai, tràn số nguyên (X-04, mục 4.12). Thay cho các đối chứng còn lại, nhóm dùng B2 và B3 để tách vai trò từng thành phần, và B0 để có mốc so sánh rẻ nhất [ĐX]. So sánh với bốn GNN của RQ3 là việc mở rộng X-01 (mục 4.9).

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
- Khi huấn luyện trên GPU, phép scatter có thể không tất định. Dung sai cho việc huấn luyện lại đo bằng 5 lần chạy lặp cùng cấu hình: 3·√2·s cho từng chỉ số P, R, F1 [ĐX] (I-04, `implement/results/tolerance-gpu.json`). Mức 0,005 chỉ dùng cho việc dự đoán lại trên CPU. Lần chạy lặp ở lần chạy chính thức nằm ở bảng `tolerance` của mục 4.4.

**Chi phí tính toán.** Lần chạy chính thức dùng lưới full trên một GPU NVIDIA GeForce RTX 5060 Laptop (7,9 GB), torch 2.15.0+cu132 (`implement/results/steps/preflight.json`). Thời gian huấn luyện là tổng trường `seconds` trong `train_log.jsonl` của mọi run có trong registry (báo cáo việc E-04, `plan/bao-cao-viec/E-04.md` mục 1):

| Phương pháp | Số run | Số epoch | Thời gian | Giây mỗi epoch |
| --- | ---: | ---: | ---: | ---: |
| SS-GNN | 26 (24 tune, 2 main) | 1.515 | 4,27 giờ | 10,15 |
| B2 | 26 | 1.918 | 1,50 giờ | 2,82 |
| B3 | 10 | 492 | 1,26 giờ | 9,24 |

- Cả lệnh chạy 7 giờ 54 phút. Lệnh bị ngắt ba lần và chạy tiếp từ trạng thái đã lưu.
- Một epoch của SS-GNN chậm gấp khoảng 3,6 lần B2. B3 cũng có Tree-LSTM và chậm gần bằng SS-GNN, nên phần chậm nằm ở Tree-LSTM.
- Số đo cũ trong `implement/docs/reproduce.md` mục 4 là của kiến trúc cũ với lô 32, không dùng cho kiến trúc mới.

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
Lưới: **full**.
<!-- /AUTO:grid -->

**Bảng 4.1. Chọn siêu tham số trên validation (E4-tune)**

<!-- AUTO:tune -->
| Phương pháp | Số cấu hình đã thử | F1 val tốt nhất | Run được chọn |
| --- | --- | --- | --- |
| SS-GNN | 24 | 0,5953 | `tune-ssgnn-16-75f279ea` |
| B2 (không Tree-LSTM) | 24 | 0,5550 | `tune-b2-22-c0d5c451` |
| B3 (không học trên đồ thị) | 8 | 0,4570 | `tune-b3-04-26a0cd62` |
<!-- /AUTO:tune -->

**Bảng 4.2. Kết quả chính trên test (E4-main)**

<!-- AUTO:main -->
| Phương pháp | Số seed | P câu lệnh | R câu lệnh | F1 câu lệnh | PR-AUC câu lệnh | F1 tập ứng viên | F1 hợp đồng | run_id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SS-GNN | 3 | 0,4796 ± 0,0278 | 0,5621 ± 0,0589 | 0,5166 ± 0,0344 | 0,4611 ± 0,0380 | 0,5244 ± 0,0339 | 0,5164 ± 0,0328 | `tune-ssgnn-16-75f279ea`, `main-ssgnn-s1-5bb645af`, `main-ssgnn-s2-dcf884cd` |
| B2 (không Tree-LSTM) | 3 | 0,4496 ± 0,0349 | 0,5797 ± 0,0555 | 0,5040 ± 0,0066 | 0,4562 ± 0,0203 | 0,5073 ± 0,0062 | 0,5061 ± 0,0345 | `tune-b2-22-c0d5c451`, `main-b2-s1-5c195957`, `main-b2-s2-69b354c2` |
| B3 (không học trên đồ thị) | 3 | 0,3866 ± 0,0160 | 0,4868 ± 0,0520 | 0,4296 ± 0,0139 | 0,3666 ± 0,0157 | 0,4494 ± 0,0173 | 0,4429 ± 0,0175 | `tune-b3-04-26a0cd62`, `main-b3-s1-87b61acb`, `main-b3-s2-6600f745` |
| B0a (mọi lời gọi) | 1 | 0,1088 | 1,0000 | 0,1963 | — | 0,1963 | 0,1679 | `b0a-data-v1` |
| B0b (gọi rồi ghi trạng thái) | 1 | 0,1265 | 0,2859 | 0,1754 | — | 0,1754 | 0,1578 | `b0b-data-v1` |
| B1 (Slither) | 1 | 0,0722 | 0,2391 | 0,1109 | — | 0,1736 | 0,1614 | `slither-test` |
<!-- /AUTO:main -->

**Bảng 4.3. Khoảng bootstrap 95% của hiệu F1 mức câu lệnh**

<!-- AUTO:bootstrap -->
| So sánh | Hiệu F1 trung bình (A − B) | Khoảng 95% | Rõ? | Số giá trị gộp |
| --- | --- | --- | --- | --- |
| SS-GNN − B2 (không Tree-LSTM) | 0,0122 | [-0,0581; 0,0827] | không | 3000 |
| SS-GNN − B3 (không học trên đồ thị) | 0,0863 | [0,0079; 0,1620] | có | 3000 |
| SS-GNN − B0a (mọi lời gọi) | 0,3177 | [0,2434; 0,3940] | có | 3000 |
| SS-GNN − B0b (gọi rồi ghi trạng thái) | 0,3389 | [0,2488; 0,4254] | có | 3000 |
| SS-GNN − B1 (Slither) | 0,4028 | [0,3163; 0,4900] | có | 3000 |
<!-- /AUTO:bootstrap -->

**Bảng 4.4. Theo loại lời gọi và nguồn của mẫu neutral (E4-break)**

<!-- AUTO:break -->
**F1 mức câu lệnh theo `call_kind`** (số nút nhãn 1 / nhãn 0 trong ngoặc)

| `call_kind` | SS-GNN | B0a (mọi lời gọi) |
| --- | --- | --- |
| `delegatecall` (1 / 16) | 0,1333 ± 0,2309 | 0,1111 |
| `external-call` (381 / 3679) | 0,4756 ± 0,0419 | 0,1716 |
| `low-level-call` (0 / 40) | — | — |
| `low-level-call-value` (38 / 159) | 0,6236 ± 0,0634 | 0,3234 |
| `send` (0 / 266) | — | — |
| `transfer` (47 / 1325) | 0,2113 ± 0,0148 | 0,0662 |
| `wrapper` (250 / 386) | 0,6398 ± 0,0301 | 0,5643 |

**Tỷ lệ cảnh báo nhầm trên nút nhãn 0 theo `neutral_source`** (FP / số nút nhãn 0)

| Nguồn | SS-GNN | B0a (mọi lời gọi) |
| --- | --- | --- |
| `contract_without_sbp` (82784 nút) | 0,0037 ± 0,0005 | 0,0638 |
| `stripped` (3735 nút) | 0,0015 ± 0,0006 | 0,0000 |
| `unguarded_in_sbp_contract` (8796 nút) | 0,0146 ± 0,0028 | 0,0670 |
<!-- /AUTO:break -->

**Bảng 4.5. Nhãn chấm tay và nhãn tự động trên cùng tập con (E5-audit)**

<!-- AUTO:audit -->
| Phương pháp | Số nút | P (tự động) | R (tự động) | F1 (tự động) | P (chấm tay) | R (chấm tay) | F1 (chấm tay) | F1 chấm tay − tự động |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SS-GNN | 150 | 0,8175 ± 0,0419 | 0,5067 ± 0,0874 | 0,6239 ± 0,0775 | 0,0437 ± 0,0058 | 0,5000 ± 0,0000 | 0,0803 ± 0,0099 | -0,5437 ± 0,0869 |
| B2 (không Tree-LSTM) | 150 | 0,8786 ± 0,0442 | 0,5733 ± 0,0706 | 0,6921 ± 0,0570 | 0,0413 ± 0,0056 | 0,5000 ± 0,0000 | 0,0762 ± 0,0095 | -0,6158 ± 0,0649 |
| B3 (không học trên đồ thị) | 150 | 0,8777 ± 0,0077 | 0,4800 ± 0,0353 | 0,6202 ± 0,0311 | 0,0489 ± 0,0031 | 0,5000 ± 0,0000 | 0,0891 ± 0,0051 | -0,5311 ± 0,0362 |
| B0a (mọi lời gọi) | 150 | 0,5000 | 1,0000 | 0,6667 | 0,0267 | 1,0000 | 0,0519 | -0,6147 |
| B0b (gọi rồi ghi trạng thái) | 150 | 0,5000 | 0,1600 | 0,2424 | 0,1250 | 0,7500 | 0,2143 | -0,0281 |
| B1 (Slither) | 150 | 0,4737 | 0,1200 | 0,1915 | 0,1579 | 0,7500 | 0,2609 | 0,0694 |
<!-- /AUTO:audit -->

**Bảng 4.6. Tính lặp lại**

<!-- AUTO:tolerance -->
Chạy lại cấu hình final của SS-GNN, seed 0, trên `cuda`: `tune-ssgnn-16-75f279ea` và `repeat-ssgnn-s0-75f279ea`. Trên validation, |ΔF1| = 0,018055, |Δđiểm| lớn nhất = 0,846851, best epoch 35 và 33.
<!-- /AUTO:tolerance -->

### 4.4.1. Vai trò của Tree-LSTM (Q1: SS-GNN so với B2)

Đọc: Bảng 4.2, dòng SS-GNN và B2; Bảng 4.3, dòng B2.

**Nhận xét:** **chưa thấy khác biệt rõ**, nên kết quả **không ủng hộ** nhận định "Tree-LSTM giúp ích".

- F1 câu lệnh trung bình của SS-GNN là 0,5166 ± 0,0344, của B2 là 0,5040 ± 0,0066 (Bảng 4.2). Hiệu 0,0122 có khoảng bootstrap 95% [−0,0581; 0,0827], chứa 0 (Bảng 4.3).
- Khoảng cách này nhỏ hơn độ dao động giữa ba seed của SS-GNN: F1 test 0,4890 (`tune-ssgnn-16-75f279ea`), 0,5552 (`main-ssgnn-s1-5bb645af`), 0,5055 (`main-ssgnn-s2-dcf884cd`).
- SS-GNN vẫn nhỉnh hơn B2 ở các chỉ số khác, nhưng đều sát nhau: PR-AUC 0,4611 so với 0,4562, F1 tập ứng viên 0,5244 so với 0,5073, F1 hợp đồng 0,5164 so với 0,5061.
- Đổi lại, Tree-LSTM làm mỗi epoch chậm gấp khoảng 3,6 lần (mục 4.3).

### 4.4.2. Vai trò của phần học trên đồ thị (Q2: SS-GNN so với B3)

Đọc: Bảng 4.2, dòng SS-GNN và B3; Bảng 4.3, dòng B3.

**Nhận xét:** **có**, nhưng sát ngưỡng kết luận.

- SS-GNN đạt F1 0,5166 ± 0,0344, B3 đạt 0,4296 ± 0,0139 (Bảng 4.2). Hiệu 0,0863 có khoảng [0,0079; 0,1620], nằm hẳn trên 0 nhưng cận dưới rất gần 0 (Bảng 4.3).
- Thứ tự giữ nguyên ở PR-AUC (0,4611 so với 0,3666) và F1 tập ứng viên (0,5244 so với 0,4494).
- B3 có cùng Tree-LSTM nhưng bỏ phần lan truyền trên đồ thị (L = 0). Vậy ngữ cảnh luồng điều khiển quanh câu lệnh có giúp.

### 4.4.3. So với luật đơn giản (Q3: B0a, B0b)

Đọc: Bảng 4.2, cột tập ứng viên; Bảng 4.4.

**Nhận xét:** **có**, và khác biệt rõ.

- Hiệu F1 so với hai luật đều có khoảng nằm hẳn trên 0 (Bảng 4.3):
  - SS-GNN − B0a: 0,3177, khoảng [0,2434; 0,3940];
  - SS-GNN − B0b: 0,3389, khoảng [0,2488; 0,4254].
- B0a báo mọi lời gọi ra ngoài.
  - Trên tập ứng viên, B0a có Recall = 1 nhưng F1 chỉ 0,1963, vì P chỉ 0,1088. SS-GNN đạt 0,5244.
  - Nghĩa là phần lớn cảnh báo của B0a là cảnh báo nhầm.
- B0b chính xác hơn B0a một chút (P 0,1265), nhưng chỉ tìm được 0,2859 số câu lệnh nhãn 1.
- Theo loại lời gọi (Bảng 4.4), SS-GNN cao hơn B0a ở mọi loại có nhãn 1.
  - Khoảng cách nhỏ nhất ở `wrapper` (0,6398 so với 0,5643), lớn ở `external-call` (0,4756 so với 0,1716).
  - `transfer` khó nhất với cả hai (0,2113 và 0,0662).
- Theo nguồn neutral, SS-GNN báo nhầm ít hơn B0a ở hai nguồn: `contract_without_sbp` (0,0037 so với 0,0638) và `unguarded_in_sbp_contract` (0,0146 so với 0,0670).

### 4.4.4. So với Slither (Q4: B1)

Đọc: Bảng 4.2, dòng B1; Bảng 4.3, dòng B1.

**Nhận xét:** **có** theo luật đã chốt, nhưng phải đọc kèm khác biệt về điều được đo.

- B1 (`slither-test`) có P 0,0722, R 0,2391, F1 0,1109 (Bảng 4.2). SS-GNN − B1 là 0,4028, khoảng [0,3163; 0,4900] (Bảng 4.3).
- Slither tìm mẫu reentrancy theo luồng dữ liệu, không tìm "chỗ lập trình viên đặt khóa" như nhãn SBP (phần 3, mục 3.8).
- F1 tập ứng viên của B1 (0,1736) cao hơn F1 câu lệnh (0,1109), tức một phần cảnh báo của Slither rơi vào câu lệnh không có lời gọi ra ngoài.
- Theo nhãn chấm tay thì ngược lại: B1 đứng đầu với F1 0,2609 (Bảng 4.5).
- Vì vậy kết quả này chỉ nói SS-GNN khớp nhãn SBP tốt hơn Slither. Nó không nói SS-GNN tìm lỗ hổng thật tốt hơn Slither.

### 4.4.5. Ảnh hưởng của nhiễu nhãn (Q5)

Đọc: Bảng 4.5; phần 2, mục 2.7. Ở D-07, chỉ 2/75 câu lệnh nhãn 1 có kết quả chấm cuối là `dung`; người chấm là tác tử AI (`implement/docs/reports/label-audit.md`).

**Nhận xét:** nhiễu nhãn ảnh hưởng rất lớn.

- Trên 150 câu lệnh của D-07, nhãn chấm tay chỉ có 4 câu lệnh nhãn 1, so với 75 theo nhãn tự động (`implement/results/analysis.json`, mục `audit`).
- F1 của SS-GNN là 0,6239 ± 0,0775 theo nhãn tự động, nhưng chỉ 0,0803 ± 0,0099 theo nhãn chấm tay, chênh −0,5437 ± 0,0869 (Bảng 4.5). B2 và B3 theo nhãn chấm tay cũng chỉ đạt 0,0762 và 0,0891.
- Thứ tự đảo lại: theo nhãn chấm tay, B1 (0,2609) và B0b (0,2143) đứng đầu. Có thể vì hai phương pháp này tìm mẫu "gọi ra ngoài rồi ghi trạng thái", gần với lỗ hổng gây hại được hơn là với chỗ đặt khóa.
- Với chỉ 4 nhãn 1, một câu lệnh đổi phía cũng làm F1 theo nhãn chấm tay đổi nhiều, nên số này chỉ cho thấy hướng.
- Người chấm D-07 và người phân loại E-05 đều là tác tử AI, không phải chuyên gia.
- Phân tích lỗi E-05 cho cùng hướng (`implement/docs/reports/error-analysis.md`): 82/120 lỗi do thông tin quyết định nằm ngoài thân hàm, 17/120 do nhiễu nhãn.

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
| U1 | Chỉ ra được câu lệnh nghi có lỗ hổng, không chỉ hợp đồng | F1 mức câu lệnh, Bảng 4.2; đầu ra demo (phần 3, mục 3.9) | Có một phần: F1 câu lệnh 0,5166 ± 0,0344 (Bảng 4.2), demo chỉ đúng dòng gửi tiền ở d1; nhưng bản d2 đã sửa theo checks-effects-interactions vẫn bị báo (`implement/results/demo/`) |
| U2 | Học được cấu trúc cú pháp mà không phụ thuộc tên biến | Q1, mục 4.4.1 | **Không ủng hộ**: SS-GNN − B2 chưa thấy khác biệt rõ, khoảng [−0,0581; 0,0827] (Bảng 4.3) |
| U3 | Dùng được ngữ cảnh luồng điều khiển quanh câu lệnh | Q2, mục 4.4.2; so với B0b, luật dùng cùng ý tưởng | Có: SS-GNN − B3 = 0,0863, khoảng [0,0079; 0,1620], cận dưới sát 0; SS-GNN − B0b = 0,3389 (Bảng 4.3) |
| U4 | Không cần luật viết tay; học thẳng từ nhãn SBP | Q3, mục 4.4.3 | Có: hơn B0a 0,3177 và B0b 0,3389 F1, cả hai khoảng nằm hẳn trên 0 (Bảng 4.3) |

**Nhược điểm**

| # | Nhận định | Căn cứ hoặc cách kiểm | Kết quả |
| --- | --- | --- | --- |
| N1 | Tree-LSTM làm huấn luyện chậm hơn hẳn mô hình không có cây | So thời gian mỗi epoch của SS-GNN với B2 (mục 4.3). Với kiến trúc cũ đã đo được 125–144 giây so với 24–31 giây; kiến trúc mới đo lại bằng `--check` | Đúng: 10,15 so với 2,82 giây mỗi epoch, gấp khoảng 3,6 lần (mục 4.3) |
| N2 | Chỉ thấy thân hàm: không thấy modifier như `nonReentrant`, không thấy lời gọi trong hàm nội bộ (loại câu lệnh không phân tích liên thủ tục, K4), không có cạnh def-use (K1) | Phần 3, mục 3.7; nhóm `thieu_ngu_canh` trong phân tích lỗi E-05 | Đúng: E-05 xếp 25/30 FP và 24/30 FN của SS-GNN vào `thieu_ngu_canh` (`implement/docs/reports/error-analysis.md` mục 2) |
| N3 | Học "chỗ lập trình viên đặt khóa", không học lỗ hổng đã xác nhận | Q5, mục 4.4.5 | Đúng: F1 theo nhãn chấm tay 0,0803 ± 0,0099, so với 0,6239 ± 0,0775 theo nhãn tự động (Bảng 4.5) |
| N4 | Phụ thuộc ngưỡng τ khi dữ liệu lệch lớp mạnh (0,75% nhãn 1) | So F1 với PR-AUC trong Bảng 4.2 | Đúng: PR-AUC 0,4611 ± 0,0380; τ final 0,9741, điểm dồn sát 1, và 11/30 FN của SS-GNN trong mẫu E-05 có điểm 0,9595–0,9720, ngay dưới τ (`implement/results/analysis/error-causes.csv`) |
| N5 | Kết quả trên GPU có thể lệch nhẹ giữa hai lần chạy | Bảng 4.6 | Đúng và lớn hơn dự kiến: chạy lại cấu hình final lệch 0,018055 F1 val (Bảng 4.6); 5 lần chạy lặp một run chính cho F1 val 0,5855–0,6134, dung sai F1 đo được 0,044; lần tái lập trên bản clone sạch nằm trong dung sai đo được (`implement/results/reproduce/main-ssgnn-s1-5bb645af.json`) |

## 4.7. Hạn chế và mối đe dọa tính hợp lệ

- **Tính hợp lệ nội tại.**
  - Kiến trúc theo pt. 1–6 của toàn văn, nhưng còn 11 điểm khác bài báo (sổ căn cứ mục 14), quan trọng nhất là thiếu cạnh def-use và không có InferCode. Kết quả là của SS-GNN do nhóm hiện thực, không phải của mô hình gốc.
  - Lưới siêu tham số nhỏ: lưới full có 24, 24 và 8 cấu hình. Ba cấu hình SS-GNN đứng đầu chỉ cách nhau 0,011 F1 val, ít hơn độ lệch 0,018 khi chạy lại đúng cấu hình final trên GPU (Bảng 4.6), nên thứ hạng giữa chúng nằm trong nhiễu.
- **Tính hợp lệ cấu trúc.** Nhãn SBP đo "câu lệnh lập trình viên thấy cần khóa", không đo "câu lệnh khai thác được". Kiểm tra nhãn D-07 do tác tử AI chấm, không phải chuyên gia (phần 2, mục 2.7).
- **Tính hợp lệ bên ngoài.**
  - Chỉ xét reentrancy, trên hợp đồng Solidity 0.4–0.8 từ `sbp_dataset` và SmartBugs-wild.
  - Kết quả có thể không đúng với hợp đồng viết theo khuôn mẫu khác, ví dụ dùng thư viện khóa có sẵn.
- **Tính hợp lệ thống kê.**
  - Chỉ có 3 seed. Khoảng bootstrap cho biết độ dao động theo mẫu hợp đồng, nhưng không thay cho kiểm định chính thức.
  - Huấn luyện trên GPU không tất định. 5 lần huấn luyện lại cùng cấu hình cho F1 val 0,5855–0,6134; lần tái lập trên bản clone sạch nằm trong dung sai đo được nhưng không trùng từng chữ số (I-04, `implement/results/reproduce/main-ssgnn-s1-5bb645af.json`). Các con số ở mục 4.4 là của một lần chạy; hiệu nhỏ hơn mức dao động này, như SS-GNN − B2, không cho biết phương pháp nào hơn.

## 4.8. Nguồn số liệu

| Số liệu | Nguồn |
| --- | --- |
| Số hàm, câu lệnh, tỷ lệ nhãn 1 của `data-v1` | `implement/docs/reports/data-stats.md` |
| Kích thước từ vựng, `vocab_hash` | `implement/results/check/technical-check.json`; từ vựng dựng từ train |
| Số tham số | `sbpvd.models.ssgnn.count_parameters` với `configs/model/{ssgnn,b2,b3}.yaml` và từ vựng 38/1.815 token |
| Loại câu lệnh và nút ảo của ví dụ F02 | `sbpvd.features.stmt_types.virtual_layout`; test `test_demo_graphs_carry_call_kind_like_the_dataset` |
| Công thức, thiết lập và bảng của bài báo | Sổ căn cứ `implement/docs/evidence-log.md`, mục 13 (TLT-xx, trang toàn văn) |
| Thời gian huấn luyện (mục 4.3) | Trường `seconds` trong `runs/<run_id>/train_log.jsonl` của từng run, tổng hợp ở báo cáo việc E-04 mục 1; giờ chạy ở `implement/results/logs/run_full.log` |
| Độ phủ của Slither trên test | Phần 3, mục 3.8; báo cáo E-03 |
| Kết quả chấm nhãn D-07 | `implement/docs/reports/label-audit.md` |
| Mọi bảng ở mục 4.4 | `implement/results/registry.csv` → `implement/results/tables/*.md`, sinh bởi `run_full` |
| Bảng của mục 4.9–4.13 | `implement/results/registry.csv` → `implement/results/{x01,x08,x05,x04,x09}/tables/*.md`, sinh bởi `run_full --x01`, `--x08`, `--x05`, `--x04`, `--x09` |
| Số đồ thị, câu lệnh, nhãn 1 của `data-io-v1` (mục 4.12) | `implement/docs/reports/split-io-report.md` |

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

**Kết quả trên test.** Lệnh `python -m sbpvd.scripts.run_full --x01 --grid reduced` chạy trên GPU ngày 11/12/2026, sau khi E-04 đã ✅ (trước đó lệnh đã chạy thông trên dữ liệu giả, `tests/test_run_full.py::test_x01_runs_after_e04_with_its_own_rows_and_test_lock`). Registry có 24 run `X1-tune` và 12 dòng test `X1-main`; `run_full --verify` đạt (120 dòng, 24 dòng test). Ba bảng dưới đây chép nguyên từ `implement/results/x01/tables/`, sinh từ registry, không gõ tay; hình ở `implement/results/x01/figures/`.

**Bảng 4.7. Chọn cấu hình cho bốn GNN phổ biến trên validation (X1-tune)**

<!-- AUTO:x01-tune -->
Lưới: **reduced**.

| Phương pháp | Số cấu hình đã thử | F1 val tốt nhất | Run được chọn |
| --- | --- | --- | --- |
| RQ3 GCN | 6 | 0,5321 | `x01-tune-rq3-gcn-04-d0363df8` |
| RQ3 GGNN | 6 | 0,5278 | `x01-tune-rq3-ggnn-04-72c74dbf` |
| RQ3 GAT | 6 | 0,5409 | `x01-tune-rq3-gat-02-7056d17e` |
| RQ3 GATv2 | 6 | 0,5530 | `x01-tune-rq3-gatv2-02-06c81a4c` |
<!-- /AUTO:x01-tune -->

**Bảng 4.8. Kết quả trên test của bốn GNN phổ biến, cùng SS-GNN và B2 của E-04 (X1-main)**

<!-- AUTO:x01-main -->
| Phương pháp | Số seed | P câu lệnh | R câu lệnh | F1 câu lệnh | PR-AUC câu lệnh | F1 tập ứng viên | F1 hợp đồng | run_id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SS-GNN | 3 | 0,4796 ± 0,0278 | 0,5621 ± 0,0589 | 0,5166 ± 0,0344 | 0,4611 ± 0,0380 | 0,5244 ± 0,0339 | 0,5164 ± 0,0328 | `tune-ssgnn-16-75f279ea`, `main-ssgnn-s1-5bb645af`, `main-ssgnn-s2-dcf884cd` |
| B2 (không Tree-LSTM) | 3 | 0,4496 ± 0,0349 | 0,5797 ± 0,0555 | 0,5040 ± 0,0066 | 0,4562 ± 0,0203 | 0,5073 ± 0,0062 | 0,5061 ± 0,0345 | `tune-b2-22-c0d5c451`, `main-b2-s1-5c195957`, `main-b2-s2-69b354c2` |
| RQ3 GCN | 3 | 0,4509 ± 0,0312 | 0,5579 ± 0,0078 | 0,4983 ± 0,0200 | 0,4633 ± 0,0271 | 0,5214 ± 0,0179 | 0,5294 ± 0,0266 | `x01-tune-rq3-gcn-04-d0363df8`, `x01-main-rq3-gcn-s1-07b28f29`, `x01-main-rq3-gcn-s2-1fa4f628` |
| RQ3 GGNN | 3 | 0,4812 ± 0,0372 | 0,5649 ± 0,0723 | 0,5165 ± 0,0201 | 0,4945 ± 0,0056 | 0,5399 ± 0,0275 | 0,5173 ± 0,0186 | `x01-tune-rq3-ggnn-04-72c74dbf`, `x01-main-rq3-ggnn-s1-f41a6083`, `x01-main-rq3-ggnn-s2-1fbaf0ff` |
| RQ3 GAT | 3 | 0,4985 ± 0,0101 | 0,5146 ± 0,0544 | 0,5052 ± 0,0211 | 0,4780 ± 0,0208 | 0,5241 ± 0,0298 | 0,4913 ± 0,0045 | `x01-tune-rq3-gat-02-7056d17e`, `x01-main-rq3-gat-s1-13ab52f8`, `x01-main-rq3-gat-s2-f62e0188` |
| RQ3 GATv2 | 3 | 0,4584 ± 0,0092 | 0,5188 ± 0,0406 | 0,4861 ± 0,0171 | 0,4585 ± 0,0221 | 0,5096 ± 0,0180 | 0,4950 ± 0,0148 | `x01-tune-rq3-gatv2-02-06c81a4c`, `x01-main-rq3-gatv2-s1-372237fd`, `x01-main-rq3-gatv2-s2-7bdfc6d2` |
<!-- /AUTO:x01-main -->

**Bảng 4.9. Khoảng bootstrap 95% của hiệu F1 mức câu lệnh (X-01)**

<!-- AUTO:x01-bootstrap -->
| So sánh | Hiệu F1 trung bình (A − B) | Khoảng 95% | Rõ? | Số giá trị gộp |
| --- | --- | --- | --- | --- |
| B2 (không Tree-LSTM) − RQ3 GCN | 0,0057 | [-0,0378; 0,0551] | không | 3000 |
| B2 (không Tree-LSTM) − RQ3 GGNN | -0,0128 | [-0,0666; 0,0439] | không | 3000 |
| B2 (không Tree-LSTM) − RQ3 GAT | -0,0013 | [-0,0452; 0,0509] | không | 3000 |
| B2 (không Tree-LSTM) − RQ3 GATv2 | 0,0177 | [-0,0273; 0,0666] | không | 3000 |
| SS-GNN − RQ3 GCN | 0,0179 | [-0,0603; 0,1106] | không | 3000 |
| SS-GNN − RQ3 GGNN | -0,0006 | [-0,0723; 0,1007] | không | 3000 |
| SS-GNN − RQ3 GAT | 0,0109 | [-0,0732; 0,1050] | không | 3000 |
| SS-GNN − RQ3 GATv2 | 0,0299 | [-0,0513; 0,1045] | không | 3000 |
<!-- /AUTO:x01-bootstrap -->

**Đọc kết quả** theo luật kết luận đã chốt ở mục 4.4:

- **B2 − rq3-\*: chưa thấy khác biệt rõ ở cả bốn phép.** Hiệu F1 trung bình từ −0,0128 (GGNN) tới 0,0177 (GATv2), khoảng 95% đều chứa 0. Trên cùng biểu diễn túi token, attention theo loại câu lệnh chưa cho thấy hơn GCN, GGNN, GAT hay GATv2.
- **SS-GNN − rq3-\*: chưa thấy khác biệt rõ ở cả bốn phép.** Hiệu F1 trung bình từ −0,0006 (GGNN) tới 0,0299 (GATv2), khoảng 95% đều chứa 0. GGNN đạt F1 0,5165 ± 0,0201, ngang SS-GNN (0,5166 ± 0,0344), và có PR-AUC cao nhất trong sáu phương pháp (0,4945 ± 0,0056).
- Mọi hiệu trung bình đều nhỏ hơn dung sai F1 của một lần chạy lại trên GPU (0,044; `implement/results/tolerance-gpu.json`).
- **Lưới không cân bằng, và nghiêng về SS-GNN, B2.** Theo kế hoạch, bốn `rq3-*` chọn từ lưới thu gọn (6 cấu hình, d_h = 64, dropout 0,1), còn SS-GNN và B2 chọn từ lưới full của E-04 (24 cấu hình). Được dò kỹ hơn mà SS-GNN và B2 vẫn không hơn rõ, nên kết luận "chưa thấy khác biệt rõ" không đến từ việc hai mô hình này bị thiệt về lưới [ĐX].

**So với kết luận của bài báo, chỉ về chiều, không so số.** Ở RQ3, bài báo kết luận mô hình của họ hơn cả bốn GNN phổ biến và giải thích bằng Tree-LSTM cùng attention theo loại câu lệnh [TLT-21, TLT-22]. Trên dữ liệu và nhãn của nhóm, kết luận này chưa được tái hiện. Một số giải thích khả dĩ, chưa kiểm [ĐX]:

- mọi câu lệnh nhãn 1 đều có lời gọi ra ngoài (mục 2.6 của phần 2), và token của câu lệnh đã mang dạng lời gọi (`call`, `transfer`, …), nên lớp GNN nào cũng nắm được tín hiệu chính;
- nhãn nhiễu (chỉ 2/75 câu lệnh nhãn 1 khai thác được, phần 2, mục 2.7) giới hạn mức các mô hình có thể tách khỏi nhau;
- mô hình của nhóm thiếu cạnh def-use và InferCode (K1, K2), hai thành phần mà bài báo có.

Kết quả này cùng chiều với Q1 (mục 4.4.1): Tree-LSTM cũng chưa cho thấy giúp ích.

**Quá trình chạy.** 24 run tune và 8 run main mới; run seed 0 của mỗi phương pháp là run tune được chọn, như E-04. Tổng 2.075 epoch, khoảng 2,3 giờ GPU (cộng trường `seconds` trong `train_log.jsonl` của 32 run). Lệnh bị ngắt ba lần và chạy tiếp từ trạng thái đã lưu: máy tắt giữa chừng, người dùng dừng để dùng máy, và cửa sổ chạy bị đóng. Lần ngắt thứ ba rơi vào lúc đang dự đoán test của `x01-main-rq3-ggnn-s2-1fbaf0ff`, trước khi dòng test được ghi vào registry; khi chạy tiếp, lệnh dự đoán lại với checkpoint và ngưỡng đã cố định, và ghi đúng một dòng test cho cặp này.

## 4.10. Việc mở rộng: baseline SmartCheck như RQ2 của bài báo (X-08)

**Vì sao làm.** Ở RQ2 (mức câu lệnh), bài báo so với SmartCheck và Slither [TLT-16]. Nhóm đã có Slither (B1, mục 4.4.4); X-08 thêm SmartCheck để đủ hai baseline của RQ2.

**Thiết kế (chốt trước khi chạy, `implement/docs/specs/smartcheck-protocol.md`).**

- SmartCheck không có luật reentrancy: tệp luật bản cuối có 44 luật, không luật nào nhắc tới reentrancy hay tràn số. Nhóm dùng luật gần nhất là `SOLIDITY_UNCHECKED_CALL` (B4). Bản mở rộng B4e thêm `SOLIDITY_CALL_WITHOUT_DATA` và `SOLIDITY_SEND`, chỉ để báo cáo phụ [ĐX].
- Bản chính dựng từ commit cuối `7b02010` của SmartCheck, tệp luật ghim bằng sha256. Bản phụ là gói npm 2.0.1, cũng là bộ luật SmartBugs dùng, chỉ để xem kết quả có phụ thuộc phiên bản không.
- Ánh xạ cảnh báo vào nút câu lệnh giống B1: cảnh báo ở đúng tệp chứa hàm, trên một dòng thuộc span của câu lệnh. Tệp SmartCheck chạy lỗi bị loại khỏi phép so. Mỗi phương pháp chạy test một lần (`X8-main`, `X8-sens` trong registry).
- Trước khi chạy đã tính được trần: ba luật chỉ khớp lời gọi cấp thấp, tức 39/717 nút nhãn 1 của test (5,4%), nên recall khó vượt khoảng 5%.

**Kết quả trên test.** Hai bảng dưới chép nguyên từ `implement/results/x08/tables/`, sinh từ registry. Hàng SS-GNN là dự đoán test của E4-main chấm lại trên cùng tập con, không phải lần chạy test mới.

**Bảng 4.10. SmartCheck trên test (X8-main, X8-sens), cùng SS-GNN của E-04**

<!-- AUTO:x08-main -->
Tập con: **13137** đồ thị test có tệp chứa hàm SmartCheck (bản chính) chạy được. Hàng SS-GNN là dự đoán test của E4-main chấm lại trên đúng tập con này (không phải lần chạy test mới). B4-npm, B4e-npm tính trên tập con của bản npm, có thể khác.

| Phương pháp | Số seed | P câu lệnh | R câu lệnh | F1 câu lệnh | PR-AUC câu lệnh | F1 tập ứng viên | F1 hợp đồng | run_id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SS-GNN | 3 | 0,4796 ± 0,0278 | 0,5621 ± 0,0589 | 0,5166 ± 0,0344 | 0,4611 ± 0,0380 | 0,5244 ± 0,0339 | 0,5164 ± 0,0328 | `tune-ssgnn-16-75f279ea`, `main-ssgnn-s1-5bb645af`, `main-ssgnn-s2-dcf884cd` |
| B4 (SmartCheck, UNCHECKED_CALL) | 1 | 0,0682 | 0,0042 | 0,0079 | — | 0,0079 | 0,0197 | `smartcheck-test-b4` |
| B4e (SmartCheck, 3 luật) | 1 | 0,0370 | 0,0084 | 0,0137 | — | 0,0138 | 0,0219 | `smartcheck-test-b4e` |
| B4 (SmartCheck npm 2.0.1) | 1 | 0,0299 | 0,0282 | 0,0290 | — | 0,0339 | 0,0270 | `smartcheck-npm-test-b4` |
| B4e (SmartCheck npm 2.0.1) | 1 | 0,0113 | 0,0282 | 0,0161 | — | 0,0183 | 0,0143 | `smartcheck-npm-test-b4e` |
<!-- /AUTO:x08-main -->

**Bảng 4.11. Khoảng bootstrap 95% của hiệu F1 mức câu lệnh (X-08)**

<!-- AUTO:x08-bootstrap -->
| So sánh | Hiệu F1 trung bình (A − B) | Khoảng 95% | Rõ? | Số giá trị gộp |
| --- | --- | --- | --- | --- |
| SS-GNN − B4 (SmartCheck, UNCHECKED_CALL) | 0,5061 | [0,4219; 0,5945] | có | 3000 |
| SS-GNN − B4e (SmartCheck, 3 luật) | 0,5003 | [0,4166; 0,5872] | có | 3000 |
<!-- /AUTO:x08-bootstrap -->

**Đọc kết quả.**

- Bộ luật SmartCheck gần nhất không bắt được nhãn reentrancy theo SBP: F1 câu lệnh của B4 là 0,0079, của B4e là 0,0137. SS-GNN − B4 và SS-GNN − B4e đều rõ (Bảng 4.11).
- Đây là kết quả đã đoán trước từ thiết kế luật, không phải phát hiện mới. `SOLIDITY_UNCHECKED_CALL` bắt lời gọi không kiểm tra giá trị trả về (SWC-104), không xét thứ tự "gọi ra ngoài rồi ghi trạng thái"; B4 không báo nút `transfer` hay `wrapper` nào (`implement/docs/reports/experiments.md` mục 12). Vì vậy không đọc kết quả là "SmartCheck kém về reentrancy", mà là luật thay thế không đo được nhãn này. Cùng lưu ý với B1 ở mục 4.4.4.
- Bản chính phân tích được mọi tệp ở mọi phiên bản solc, nhưng không báo lỗi cú pháp, nên cây cú pháp của tệp solc ≥ 0.6 có thể không đầy đủ mà không bị loại. Bản npm 2.0.1 báo lỗi cú pháp ở phần lớn tệp từ solc 0.5 trở lên, nên hai hàng npm chủ yếu tính trên tệp solc 0.4.
- Không so với số SmartCheck trong bài báo: cấu hình của tác giả chưa rõ (CXM-08), dữ liệu và nhãn khác (mục 4.5).

## 4.11. Việc mở rộng: cạnh phụ thuộc dữ liệu (X-05)

**Vì sao làm.** Bài báo dựng đồ thị có cả cạnh luồng điều khiển lẫn cạnh phụ thuộc dữ liệu [TLT-04]; SS-GNN của nhóm đến E-04 chỉ có cạnh luồng điều khiển. X-05 thêm cạnh def-use để xem phần thiếu này có làm kết quả khác đi không.

**Thiết kế (chốt trước khi chạy, `implement/docs/specs/def-use-spec.md`).**

- Cạnh d → u nối câu lệnh d gán biến x với câu lệnh u đọc x, khi có đường đi trên CFG từ d tới u mà x không bị gán lại (reaching definitions trong một hàm). Biến được nhận theo `referencedDeclaration`, không theo tên. Gán vào mapping, mảng, struct là gán yếu, không xóa định nghĩa cũ [ĐX].
- Đồ thị `graph-v2` giữ nguyên cạnh CFG và thêm trường riêng `data_edges`, nên luật B0b, khối lặp và các bất biến CFG không đổi. Dữ liệu `splits-v2` gồm đúng các đồ thị và cách chia của `data-v1`; bỏ trường mới thì mỗi đồ thị trùng bản cũ.
- Mô hình `ssgnn-du` chỉ thêm vào tập láng giềng các cặp chưa có trong CFG (D'); công thức của bài báo giữ nguyên. Train có 482.266 cạnh D' bên cạnh 990.264 cạnh CFG.
- Thí nghiệm như SS-GNN của E-04: lưới full 24 cấu hình, 3 seed, mỗi seed chạy test một lần. Luật kết luận chốt trước: "cạnh def-use giúp" khi khoảng bootstrap 95% của hiệu F1 câu lệnh nằm hẳn trên 0 **và** hiệu dương ở cả 3 seed.

**Bảng 4.12. SS-GNN có và không có cạnh def-use trên test (X5-main, E4-main)**

<!-- AUTO:x05-main -->
| Phương pháp | Số seed | P câu lệnh | R câu lệnh | F1 câu lệnh | PR-AUC câu lệnh | F1 tập ứng viên | F1 hợp đồng | run_id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SS-GNN | 3 | 0,4796 ± 0,0278 | 0,5621 ± 0,0589 | 0,5166 ± 0,0344 | 0,4611 ± 0,0380 | 0,5244 ± 0,0339 | 0,5164 ± 0,0328 | `tune-ssgnn-16-75f279ea`, `main-ssgnn-s1-5bb645af`, `main-ssgnn-s2-dcf884cd` |
| SS-GNN + cạnh def-use | 3 | 0,4990 ± 0,0372 | 0,5509 ± 0,0174 | 0,5235 ± 0,0282 | 0,4774 ± 0,0440 | 0,5302 ± 0,0253 | 0,5281 ± 0,0364 | `x05-tune-ssgnn-du-16-0546ff6b`, `x05-main-ssgnn-du-s1-a36c1761`, `x05-main-ssgnn-du-s2-202edd06` |
<!-- /AUTO:x05-main -->

**Bảng 4.13. Khoảng bootstrap 95% của hiệu F1 mức câu lệnh (X-05) và kết luận theo luật**

<!-- AUTO:x05-bootstrap -->
| So sánh | Hiệu F1 trung bình (A − B) | Khoảng 95% | Rõ? | Số giá trị gộp |
| --- | --- | --- | --- | --- |
| SS-GNN + cạnh def-use − SS-GNN | 0,0069 | [-0,0327; 0,0541] | không | 3000 |
<!-- /AUTO:x05-bootstrap -->

<!-- AUTO:x05-verdict -->
| Seed | 0 | 1 | 2 |
| --- | --- | --- | --- |
| Hiệu F1 câu lệnh (ssgnn-du − SS-GNN) | 0,0306 | -0,0018 | -0,0081 |

Khoảng bootstrap 95% (gộp 3 seed): [-0,0327; 0,0541], trung bình 0,0069.

**Kết luận theo luật chốt trước: chưa thấy khác biệt rõ.** «Cạnh def-use giúp» khi (a) khoảng bootstrap 95% của hiệu F1 câu lệnh (ssgnn-du − SS-GNN) nằm hẳn trên 0 và (b) hiệu dương ở cả 3 seed; «làm giảm» khi điều ngược lại đúng cho cả (a) và (b); còn lại: «chưa thấy khác biệt rõ» (def-use-spec.md mục 8.3, chốt trước khi chạy).
<!-- /AUTO:x05-verdict -->

**Đọc kết quả.**

- Theo luật chốt trước, kết luận là **chưa thấy khác biệt rõ**. Hiệu F1 câu lệnh trung bình là +0,0069, khoảng 95% [−0,0327; 0,0541] chứa 0; hiệu dương ở seed 0 nhưng âm nhẹ ở seed 1 và 2 (Bảng 4.13).
- Tune chọn đúng điểm lưới mà SS-GNN của E-04 đã chọn, nên hai mô hình chỉ khác nhau ở cạnh D'. Độ lệch giữa các seed của mỗi mô hình (khoảng 0,03) lớn gấp nhiều lần hiệu trung bình.
- Trên các đồ thị không có cạnh D' nào (54,6% test), hai mô hình nhận cùng một đồ thị mà F1 vẫn chênh tới 0,045 ở một seed. Phần chênh lệch quan sát được vì thế chủ yếu do trọng số học khác nhau, chưa tách được tác động riêng của cạnh mới (`implement/docs/reports/experiments.md` mục 13).
- Một lý do có thể, chưa kiểm: thứ tự "gọi ra ngoài rồi ghi trạng thái" của reentrancy đã có trong cạnh CFG, còn cạnh def-use chỉ nối lệnh ghi với lệnh đọc phía sau nó. Kết quả này chỉ áp cho định nghĩa def-use của nhóm (trong một hàm, không theo bí danh); cách dựng của tác giả chưa rõ (CXM ở đặc tả mục 10). Không so với số của bài báo (mục 4.5).

## 4.12. Việc mở rộng: lỗ hổng thứ hai, tràn số nguyên với SBP SafeMath (X-04)

**Vì sao làm.** Bài báo xét 7 loại lỗ hổng, nhóm mới xét reentrancy. X-04 áp cùng ý tưởng SBP cho loại thứ hai: tràn số nguyên ở mã solc < 0.8, với cơ chế bảo vệ là thư viện kiểu SafeMath.

**Thiết kế (chốt trước khi chạy, `implement/docs/specs/overflow-label-spec.md`).**

- Hàm thư viện được nhận là "bảo vệ tràn số" theo hành vi của thân hàm (tính phép trần rồi kiểm tra tràn trước khi trả về), không theo tên `SafeMath` [ĐX]. Chỉ xét `add`, `sub`, `mul` không dấu.
- Biến thể `strip-R2` thay mỗi lời gọi như `a.add(b)` bằng `(a + b)`, chỉ thêm ngoặc khi bắt buộc; biến thể phải biên dịch được và cây cú pháp chỉ khác ở các phép đã thay. Câu lệnh chứa ít nhất một phép đã gỡ mang nhãn 1 (luật L2). Nhãn 1 nghĩa là "người viết đã bảo vệ phép tính này", không phải lỗi đã xác nhận.
- Dữ liệu riêng `data-io-v1`: 96.909 hàm sau lọc trùng, 657.915 câu lệnh, 5,7% nhãn 1; hợp đồng đã có trong `data-v1` giữ đúng tập cũ, nên hợp đồng ở test của reentrancy không vào train của tràn số.
- Mô hình nhị phân riêng, cùng kiến trúc và cấu hình với SS-GNN, B2, B3, trên lưới thu gọn, 3 seed. Mốc so sánh rẻ nhất là B0-io: báo mọi câu lệnh có `+`, `-` hoặc `*`. Vì mọi nhãn 1 đều có phép số học, mô hình chỉ có ích khi hơn B0-io.

**Bảng 4.14. Tràn số trên test (X4-main)**

<!-- AUTO:x04-main -->
| Phương pháp | Số seed | P câu lệnh | R câu lệnh | F1 câu lệnh | PR-AUC câu lệnh | F1 tập ứng viên | F1 hợp đồng | run_id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SS-GNN (tràn số) | 3 | 0,8400 ± 0,0177 | 0,8983 ± 0,0164 | 0,8680 ± 0,0030 | 0,9403 ± 0,0023 | 0,8680 ± 0,0030 | 0,8465 ± 0,0053 | `x04-tune-io-ssgnn-02-159ddf96`, `x04-main-io-ssgnn-s1-afd7a215`, `x04-main-io-ssgnn-s2-00b06096` |
| B2 (tràn số) | 3 | 0,8476 ± 0,0108 | 0,8463 ± 0,0044 | 0,8469 ± 0,0065 | 0,9144 ± 0,0074 | 0,8471 ± 0,0065 | 0,8184 ± 0,0096 | `x04-tune-io-b2-02-3aaca457`, `x04-main-io-b2-s1-6b29dc43`, `x04-main-io-b2-s2-db96bfcc` |
| B3 (tràn số) | 3 | 0,7933 ± 0,0135 | 0,8528 ± 0,0222 | 0,8217 ± 0,0041 | 0,9049 ± 0,0007 | 0,8217 ± 0,0041 | 0,8224 ± 0,0050 | `x04-tune-io-b3-00-7b56ec70`, `x04-main-io-b3-s1-d279651c`, `x04-main-io-b3-s2-09af8fcd` |
| B0-io (mọi phép số học) | 1 | 0,3275 | 1,0000 | 0,4934 | — | 0,4934 | 0,5169 | `b0io-data-io-v1` |
<!-- /AUTO:x04-main -->

**Bảng 4.15. Khoảng bootstrap 95% của hiệu F1 mức câu lệnh (X-04)**

<!-- AUTO:x04-bootstrap -->
| So sánh | Hiệu F1 trung bình (A − B) | Khoảng 95% | Rõ? | Số giá trị gộp |
| --- | --- | --- | --- | --- |
| SS-GNN (tràn số) − B0-io (mọi phép số học) | 0,3751 | [0,3458; 0,4065] | có | 3000 |
| SS-GNN (tràn số) − B2 (tràn số) | 0,0212 | [0,0082; 0,0354] | có | 3000 |
| SS-GNN (tràn số) − B3 (tràn số) | 0,0464 | [0,0330; 0,0604] | có | 3000 |
<!-- /AUTO:x04-bootstrap -->

**Bảng 4.16. Kết quả theo phép số học (X-04)**

<!-- AUTO:x04-arith -->
F1 mức câu lệnh trên nút ứng viên có phép đó (số nút nhãn 1 / nhãn 0 trong ngoặc). Một câu lệnh có nhiều phép được tính ở mọi phép nó có.

| Phép | SS-GNN (tràn số) | B2 (tràn số) | B3 (tràn số) | B0-io (mọi phép số học) |
| --- | --- | --- | --- | --- |
| `+` (1754 / 4830) | 0,8656 ± 0,0023 | 0,8444 ± 0,0044 | 0,8246 ± 0,0047 | 0,4207 |
| `-` (1367 / 2142) | 0,8696 ± 0,0018 | 0,8528 ± 0,0063 | 0,8187 ± 0,0072 | 0,5607 |
| `*` (1079 / 1492) | 0,8581 ± 0,0077 | 0,8250 ± 0,0124 | 0,8208 ± 0,0034 | 0,5912 |
<!-- /AUTO:x04-arith -->

**Đọc kết quả.**

- SS-GNN cho tràn số đạt F1 câu lệnh 0,8680 ± 0,0030, hơn rõ B0-io (0,4934), B2 (0,8469) và B3 (0,8217) (Bảng 4.14, 4.15). B0-io bắt mọi nút nhãn 1 nhưng chỉ đúng một phần ba số cảnh báo; mô hình giữ recall 0,90 và nâng precision lên 0,84, tức là phân biệt được phép đã được bảo vệ với phép không được bảo vệ.
- Với tràn số, cả hai thành phần đều có hiệu rõ: Tree-LSTM (SS-GNN − B2) và ngữ cảnh đồ thị (SS-GNN − B3). Với reentrancy, hiệu SS-GNN − B2 chưa rõ (mục 4.4.1). Kết quả đều nhau giữa ba phép `+`, `-`, `*` (Bảng 4.16), và độ lệch giữa các seed nhỏ hơn reentrancy khoảng mười lần.
- Cần đọc kèm hai lưu ý. Thứ nhất, phép gỡ để lại dấu vết: dạng `x = x op y` có ở một nửa số nút nhãn 1 của train nhưng chỉ ở 4,2% nút ứng viên nhãn 0. Riêng luật theo dạng này đạt F1 0,66 trên validation, dưới ngưỡng 0,9 đã chốt, và mô hình hơn luật đó nhiều, nhưng chưa đo được mô hình dựa vào dấu vết bao nhiêu (`implement/docs/reports/experiments.md` mục 14). Thứ hai, nhãn 1 nghĩa là "người viết đã bảo vệ phép tính này". Kiểm tra 100 câu lệnh của test (tác tử AI chấm theo `audit-protocol.md` mục 8, hai lượt đồng thuận 92%) cho thấy chỉ 36% câu lệnh nhãn 1 thật sự có thể tràn khi bỏ SafeMath, còn 26% câu lệnh ứng viên nhãn 0 lại có thể tràn (`implement/docs/reports/label-audit-io.md`). Như với reentrancy (mục 4.4.5), mô hình học chỗ người viết đặt bảo vệ, không học lỗi đã xác nhận.
- Không so với số IO trong bài báo: khác dữ liệu, khác luật nhãn, khác phạm vi phiên bản solc (mục 4.5).

## 4.13. Việc mở rộng: gộp ba mô hình SS-GNN (X-09)

**Vì sao làm.** Ba mô hình SS-GNN ở Bảng 4.2 chỉ khác nhau ở seed, nhưng F1 trên test lệch nhau khoảng 0,03. Một phần cảnh báo của mỗi mô hình vì thế là do ngẫu nhiên khi huấn luyện. X-09 kiểm tra xem chỉ báo câu lệnh mà đa số mô hình cùng báo thì có tốt hơn không.

**Thiết kế (chốt trước khi chạy test, `implement/docs/specs/ensemble-protocol.md`) [ĐX].**

- Không huấn luyện thêm. Câu lệnh bị báo khi ít nhất 2 trong 3 mô hình báo; mỗi mô hình giữ ngưỡng đã chọn trên validation ở E-04.
- Dùng đủ ba seed, không chọn bớt. Luật 2/3 được chọn khi chỉ xem validation, và là cách gộp duy nhất chạy trên test.
- Đây là so sánh bổ sung: tập test đã dùng ở các thí nghiệm trước. Kết luận "gộp giúp" cần khoảng bootstrap 95% của hiệu F1 câu lệnh nằm hẳn trên 0 **và** hiệu dương so với cả 3 seed.

**Bảng 4.17. Bộ gộp và SS-GNN đơn trên test (X9-main, E4-main)**

<!-- AUTO:x09-main -->
| Phương pháp | Số seed | P câu lệnh | R câu lệnh | F1 câu lệnh | PR-AUC câu lệnh | F1 tập ứng viên | F1 hợp đồng | run_id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SS-GNN | 3 | 0,4796 ± 0,0278 | 0,5621 ± 0,0589 | 0,5166 ± 0,0344 | 0,4611 ± 0,0380 | 0,5244 ± 0,0339 | 0,5164 ± 0,0328 | `tune-ssgnn-16-75f279ea`, `main-ssgnn-s1-5bb645af`, `main-ssgnn-s2-dcf884cd` |
| Gộp 3 SS-GNN (đa số 2/3) | 1 | 0,5183 | 0,5718 | 0,5438 | 0,4994 | 0,5500 | 0,5478 | `x09-ssgnn-ens-29b91490` |
<!-- /AUTO:x09-main -->

**Bảng 4.18. Khoảng bootstrap 95% của hiệu F1 mức câu lệnh (X-09) và kết luận theo luật**

<!-- AUTO:x09-bootstrap -->
| So sánh | Hiệu F1 trung bình (A − B) | Khoảng 95% | Rõ? | Số giá trị gộp |
| --- | --- | --- | --- | --- |
| Gộp 3 SS-GNN (đa số 2/3) − SS-GNN | 0,0271 | [-0,0422; 0,0763] | không | 3000 |
<!-- /AUTO:x09-bootstrap -->

<!-- AUTO:x09-verdict -->
| So với seed | 0 | 1 | 2 |
| --- | --- | --- | --- |
| Hiệu F1 câu lệnh (gộp − đơn) | 0,0547 | -0,0114 | 0,0382 |

**Kết luận theo luật chốt trước: chưa thấy khác biệt rõ.** «Gộp giúp» khi (a) khoảng bootstrap 95% của hiệu F1 câu lệnh (bộ gộp − SS-GNN đơn) nằm hẳn trên 0 và (b) hiệu dương so với cả 3 seed; «gộp làm giảm» khi điều ngược lại đúng cho cả (a) và (b); còn lại: «chưa thấy khác biệt rõ» (ensemble-protocol.md mục 6, chốt trước khi chạy).
<!-- /AUTO:x09-verdict -->

**Bảng 4.19. Số cảnh báo của từng mô hình và của bộ gộp (X-09)**

<!-- AUTO:x09-counts -->
| Tập | Mô hình | Cảnh báo | Đúng | Nhầm | Bỏ sót | Precision | Recall | F1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| val | SS-GNN seed 0 | 826 | 459 | 367 | 257 | 0,5557 | 0,6411 | 0,5953 |
| val | SS-GNN seed 1 | 921 | 481 | 440 | 235 | 0,5223 | 0,6718 | 0,5877 |
| val | SS-GNN seed 2 | 1122 | 524 | 598 | 192 | 0,4670 | 0,7318 | 0,5702 |
| val | Gộp 2/3 | 903 | 512 | 391 | 204 | 0,5670 | 0,7151 | 0,6325 |
| test | SS-GNN seed 0 | 743 | 357 | 386 | 360 | 0,4805 | 0,4979 | 0,4890 |
| test | SS-GNN seed 1 | 868 | 440 | 428 | 277 | 0,5069 | 0,6137 | 0,5552 |
| test | SS-GNN seed 2 | 913 | 412 | 501 | 305 | 0,4513 | 0,5746 | 0,5055 |
| test | Gộp 2/3 | 791 | 410 | 381 | 307 | 0,5183 | 0,5718 | 0,5438 |
<!-- /AUTO:x09-counts -->

**Đọc kết quả.**

- Theo luật chốt trước, kết luận là **chưa thấy khác biệt rõ**. Hiệu F1 trung bình +0,0271, khoảng 95% [−0,0422; 0,0763] chứa 0; bộ gộp hơn seed 0 và seed 2 nhưng kém seed 1.
- Chỉ để mô tả: precision của bộ gộp cao hơn cả ba mô hình đơn và số cảnh báo nhầm ít nhất (Bảng 4.19). So với mô hình dùng cho demo, bộ gộp thêm 53 cảnh báo đúng và bớt 5 cảnh báo nhầm.
- Gần một nửa số cảnh báo (48%) vẫn là nhầm theo nhãn SBP. Gộp không sửa được lỗi do thiếu ngữ cảnh ngoài thân hàm, nhóm lỗi lớn nhất ở phân tích lỗi (phần 3).
- Mô hình mặc định của demo và số chính ở mục 4.4 giữ nguyên. Chỉ có một bộ gộp, nên chưa đo được độ lệch của nó khi đổi seed.
