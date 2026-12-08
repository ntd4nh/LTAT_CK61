# Đặc tả mô hình và giao thức thí nghiệm (P-04)

Người làm: C – Danh. Cập nhật theo toàn văn bài báo ở E-04 (08/12/2026): mục 1, 3, 4.2, 4.4, 6, 6.1, 8.2, 8.4, 9. Đặc tả này chốt mô hình SS-GNN, các phương pháp so sánh, cách huấn luyện, công thức chỉ số và quy tắc làm thí nghiệm. Mọi việc về mô hình và đánh giá đều dựa vào đây.

Nhãn nguồn:
- **[TL]**: theo bài báo. "trang N" không ghi gì thêm là trang của bản in 8 trang trong `docs/`; "TL tr. N" ở mục 3, 4, 6 là trang của toàn văn (mã `TLT-xx` trong sổ căn cứ, mục 13).
- **[NTC]**: lấy từ mã BSP_SC hoặc mẫu dữ liệu `sbp_dataset` của nhóm tác giả.
- **[ĐX]**: nhóm đề xuất.
- **[CXM]**: toàn văn cũng không nói, chưa xác minh được.

| Việc dùng đặc tả này | Mục cần đọc |
| --- | --- |
| S-03 (schema dự đoán và chỉ số) | 7, 8.2 |
| M-01, M-02 (Tree-LSTM, SS-GNN, B2, B3) | 2, 3 |
| M-03, M-04 (huấn luyện, dự đoán) | 4, 5 |
| E-01 (bộ tính chỉ số) | 7 (kèm ví dụ tính tay ở 7.5) |
| E-02, E-03 (baseline B0, B1) | 3.2, 8.1 |
| D-06 (lọc trùng, chia tập) | 5.1 |
| E-04, E-05, X-01, X-05, X-07 (thí nghiệm) | 3.3, 5, 6, 7 |
| P-03, S-02, G-02, G-04, D-05 (đồ thị và nhãn) | 8.1 — các trường mô hình và bộ đánh giá cần có trong đồ thị |

---

## 1. Căn cứ từ bài báo và phần nhóm tự thiết kế

| Nội dung | Nguồn |
| --- | --- |
| Phát hiện mức câu lệnh được mô hình hóa thành **phân loại nút** | [TL] trang 4; TLT-13 |
| Đồ thị dựng **cho từng hàm**; dự đoán từng nút | [TL] trang 5 |
| Nội dung nút là cây AST con và loại câu lệnh; cạnh là CFG của Slither và luồng dữ liệu def-use, có hướng; thêm nút ảo `v_fun`, `v_loop` | TLT-04 … TLT-06 (toàn văn trang 6–7) |
| Mô hình: Tree-LSTM child-sum, lấy ở gốc → GCN với attention theo loại câu lệnh → MLP trên `[h_syn \| h_sem]` | TLT-08 … TLT-12 (toàn văn trang 7–8, pt. 1–6) |
| Thiết lập: embedding 100, vector ẩn 64, lô 1024, Adamax, warmup tuyến tính, dropout 0,1 | TLT-17 (toàn văn trang 9) |
| RQ3 so với GGNN, GCN, GAT, GATv2; các GNN này đọc nút như chuỗi token | TLT-14, TLT-23 |
| Đối chứng tĩnh mức câu lệnh là Smartcheck và Slither | TLT-16 |
| Mã BSP_SC: Child-Sum cell, token AST 100 chiều (embedding InferCode), trạng thái ẩn 150, lấy trung bình, Adam lr 0,01; xáo ngẫu nhiên không seed rồi cắt 80/10/10 theo từng đồ thị | [NTC] NTC-06, NTC-07; không phải cấu hình của bài báo (bài báo ghi ẩn 64, Adamax) |
| Số lớp, số đầu attention, δ, hàm mất mát, lr đỉnh, số epoch, cách chọn ngưỡng, cách chia tập | Toàn văn không nói → nhóm tự chốt [ĐX] (mục 3–6) |
| Đơn vị của lô 1024 (đồ thị hay nút) | [CXM]; nhóm dùng đồ thị |

Những chỗ mã của nhóm khác bài báo và tác động khi đọc kết quả: sổ căn cứ mục 14 (K1 … K11). Quan trọng nhất là `graph-v1` **không có cạnh def-use** (K1).

Kết quả của bài báo (Precision 91,40%, Recall 89,77%, trang 5 bản in) là **reentrancy cấp hợp đồng** trên dữ liệu của tác giả; Table 5–7 là mức câu lệnh nhưng gộp 7 loại lỗ hổng. Đặc tả này **không** dùng các số đó làm mục tiêu hay ngưỡng, và báo cáo không so trực tiếp với chúng.

---

## 2. Bài toán

- **Đầu vào:** một đồ thị `graph-v1` của một hàm, do G-04 sinh. Nút gồm các câu lệnh và hai nút ảo ENTRY, EXIT. Mỗi nút câu lệnh có cây AST con với token đã chuẩn hóa: mảng `types`, `values`, `parent`, trong đó `parent = -1` là gốc và thứ tự con theo thứ tự chỉ số.
- **Nhãn:** `y(v) ∈ {0, 1}` cho mỗi nút câu lệnh, theo luật L1 trong đặc tả P-02 (`docs/specs/sbp-label-spec.md`, mục 6). Nút ENTRY/EXIT có `label = -1` và bị bỏ qua cả khi huấn luyện lẫn khi đánh giá. Nút ảo `v_fun`, `v_loop` của mô hình theo bài báo chỉ có ở bước tensor hóa (mục 3.1), không có trong đồ thị hay dự đoán.
- **Đầu ra:** điểm `p(v) ∈ [0, 1]` (xác suất nút v có nhãn 1) và nhãn dự đoán `ŷ(v) = 1[p(v) ≥ τ]`, với τ chọn trên validation (mục 4.3).

---

## 3. Mô hình

Có hai kiến trúc, chọn bằng khóa `arch` trong phần `model` của cấu hình:
- **`arch: paper`** (mục 3.1): theo toàn văn bài báo. Dùng cho E-04 và X-01 (`configs/model/{ssgnn,b2,b3}.yaml`, `configs/model/rq3-*.yaml`).
- **Không ghi `arch`** (mục 3.4): kiến trúc cũ của nhóm (Tree-LSTM → GGNN), viết trước khi có toàn văn. Giữ để nạp và tái lập (`configs/model/legacy/`).

Mỗi checkpoint ghi định danh kiến trúc `architecture_id` (ví dụ `paper/typeattn/stmt-types-v1`, `paper/none/stmt-types-v1` cho B3, `legacy/ggnn`). Định danh này nằm trong checkpoint, `summary.json` và cột `architecture` của registry; `run_full --verify` đối chiếu nó với `config.yaml` của run.

### 3.1. SS-GNN theo bài báo (`arch: paper`) [TL, ĐX]

Mô hình theo toàn văn trang 6–9 (sổ căn cứ TLT-05 … TLT-12, TLT-17). Mã ở `src/sbpvd/models/ssgnn.py`, `src/sbpvd/models/treelstm.py`, `src/sbpvd/features/stmt_types.py`. Những chỗ khác bài báo ghi ở sổ căn cứ mục 14 (K1 … K11).

**(1) Embedding token.** Mỗi nút cây j có vector

```text
x_j = E_type[types_j] + E_value[values_j]      (d_x = 100 [TL tr. 9])
```

`values_j` rỗng thì dùng token `<NONE>`; token không có trong từ vựng thì dùng `<UNK>`. Embedding học từ đầu; bài báo dùng InferCode (TLT-07), nhóm không dùng [ĐX, K2].

**(2) Child-sum Tree-LSTM** (Tai và cộng sự, 2015), áp cho từng cây con. C(j) là tập con của nút j; nút lá có C(j) rỗng.

```text
h̃_j  = Σ_{k∈C(j)} h_k
i_j  = σ(W_i x_j + U_i h̃_j + b_i)
f_jk = σ(W_f x_j + U_f h_k  + b_f)          (một cổng quên cho mỗi con k)
o_j  = σ(W_o x_j + U_o h̃_j + b_o)
u_j  = tanh(W_u x_j + U_u h̃_j + b_u)
c_j  = i_j ⊙ u_j + Σ_{k∈C(j)} f_jk ⊙ c_k
h_j  = o_j ⊙ tanh(c_j)                     (d_h = 64 [TL tr. 9])
```

- Tính theo tầng, từ lá lên gốc (G-05 cung cấp độ cao từng nút).
- `h_v^syn = h_root(v)`, trạng thái ẩn ở gốc cây (pt. 2) [TL tr. 8]. Pt. 3 của bài báo viết cổng theo `z_{k−1}` và trung bình `c_j`, không khớp mô tả "summing all its sub-nodes hidden features" ở cùng trang; nhóm theo Tai 2015 [ĐX, K3].
- Nút ENTRY/EXIT có cây một nút với token `ENTRY`/`EXIT`.

**(3) Loại câu lệnh và nút ảo** (thêm ở bước tensor hóa, định dạng `tensor-v2`/`packed-v2`; `graph-v1` không đổi).

- Loại câu lệnh `type_v` lấy theo bảng cố định `stmt-types-v1` (36 loại, `features/stmt_types.py`) [TL tr. 6, cách ánh xạ là ĐX, K4]:
  - mặc định là `nodeType` của gốc cây AST con; `ExpressionStatement` lấy `nodeType` của biểu thức bên trong;
  - `Assignment` → `State Assignment` nếu nút có `writes_state`, không thì `Memory Assignment`;
  - `FunctionCall` → `External FunctionCall` nếu nút có `call_kind` khác rỗng, không thì `Internal FunctionCall`;
  - ENTRY, EXIT, `v_fun`, `v_loop` có loại riêng; loại lạ thì `<UNK>`.
- Mỗi hàm có một nút ảo `v_fun`; mọi nút câu lệnh (kể cả ENTRY/EXIT) có cạnh tới `v_fun` [TL tr. 7].
- Mỗi khối lặp có một nút ảo `v_loop`; mọi nút trong khối có cạnh tới `v_loop` của khối đó [TL tr. 7]. Đầu khối là đích của một cạnh lùi hoặc một nút `WhileStatement`/`ForStatement` đến được từ ENTRY. Thân khối là vòng tự nhiên của cạnh lùi, cộng các nút bị đầu khối dominate có chỉ số nằm giữa đầu khối và đích nhánh sai (lối ra) của nó; `for(;;)` không có nhánh sai thì lấy đích `break` xa nhất [ĐX].
- Nút ảo không có nội dung: `h^(0) = 0` [TL tr. 7]. Nút ảo không có nhãn, không có logit, không xuất hiện trong dự đoán.
- **Chiều cạnh** [ĐX, K5]: theo đúng chiều của bài báo thì nút câu lệnh không bao giờ nhận thông tin từ `v_fun`. Mặc định `edge_direction: both` thêm chiều ngược cho mọi cạnh (CFG và cạnh tới nút ảo); `forward` giữ đúng chiều bài báo.
- Mỗi nút có thêm một vòng tự thân [ĐX].

**(4) GCN với attention theo loại câu lệnh** (pt. 1, 4, 5) [TL tr. 7–8], L lớp chồng lên nhau:

```text
t_v       = E_stmt[type_v]                                                  (d_x chiều)
α^k_ij    = softmax_{j∈N(i)} LeakyReLU_0,2( a_k^T [U_k t_i | U_k t_j] )      (k = 1 … K)
φ_ij      = (1/K) Σ_k α^k_ij
h_i^(l+1) = Dropout( Σ_{j∈N(i)} φ_ij · ReLU(W^(l) h_j^(l)) )               (l = 0 … L−1)
h^(0)     = [h^syn của các nút câu lệnh ; 0 cho các nút ảo]
h_v^sem   = h_v^(L)
```

- Attention chỉ phụ thuộc loại câu lệnh, không phụ thuộc nội dung nút, đúng ý của bài báo ở trang 12 (TLT-22).
- `U_k` tách khỏi `W` vì hai ma trận nhận vector khác cỡ (bài báo dùng chung ký hiệu `W`); K = 4; δ = ReLU; L chọn trên validation (mục 6.1) [ĐX, K6].

**(5) Đầu phân loại** (pt. 6) [TL tr. 8]:

```text
logit_v = W_2 · Dropout(ReLU(W_1 [h_v^syn | h_v^sem] + b_1)) + b_2,      p(v) = σ(logit_v)
```

W_1 có kích thước 2·d_h → d_h, W_2 có kích thước d_h → 1.

### 3.2. Các phương pháp so sánh

| Mã | Tên | Khác SS-GNN ở đâu | Câu hỏi trả lời | Ai làm |
| --- | --- | --- | --- | --- |
| **SS-GNN** | Mô hình chính | — | — | M-02, E-04 |
| **B2** | Không học cú pháp dạng cây | Thay Tree-LSTM bằng **trung bình embedding token** của cây: `h_v^syn = W_p · mean_j x_j` (chiếu d_x → d_h). Loại câu lệnh, nút ảo, lớp attention theo loại và đầu phân loại giữ nguyên | Tree-LSTM có giúp gì không | M-02 (cờ `variant: b2`) |
| **B3** | Không học trên đồ thị | **L = 0**: bỏ lớp attention theo loại câu lệnh và GCN; `logit_v = MLP(h_v^syn)` (W_1: d_h → d_h). Vì loại câu lệnh chỉ đi vào qua attention, B3 cũng không dùng loại câu lệnh | Phần học trên đồ thị (ngữ cảnh CFG, hàm, vòng lặp và loại câu lệnh) có giúp gì không | M-02 (cờ `variant: b3`) |
| **B0a** | Luật: mọi lời gọi ra ngoài | `p(v) = 1` nếu nút có `call_kind` khác rỗng, ngược lại 0 | Mô hình có hơn luật đơn giản nhất không | E-02 |
| **B0b** | Luật: lời gọi ra ngoài rồi ghi trạng thái | `p(v) = 1` nếu nút có `call_kind` khác rỗng **và** có đường đi trên CFG (theo chiều gốc, ít nhất một cạnh) từ v tới một nút có `writes_state = true`; ngược lại 0 | Mô hình có hơn mẫu reentrancy kinh điển không | E-02 |
| **B1** | Slither | Gộp các cảnh báo `reentrancy-eth` và `reentrancy-no-eth` [ĐX]. Một nút có `p(v) = 1` nếu span của nó giao với dòng của lời gọi ra ngoài trong cảnh báo. Bản gộp thêm `reentrancy-benign` và `reentrancy-events` chỉ báo cáo phụ | Mô hình so với công cụ phân tích tĩnh | E-03 |

- B2 và B3 chỉ được khác SS-GNN đúng ở thành phần ghi trong bảng. `tests/test_ssgnn_paper.py` kiểm tra: tệp cấu hình chỉ khác ở `variant` (và `num_layers` với B3), tập tham số chỉ khác ở phần bị bỏ, B3 không đổi điểm khi đổi đồ thị, B2 không đổi điểm khi đổi hình cây.
- B0 và B1 cho điểm 0/1, nên với chúng ngưỡng τ = 0,5 chỉ là danh nghĩa và không báo cáo PR-AUC (mục 7.1).

### 3.3. So sánh lớp GNN như RQ3 của bài báo (X-01) [ĐX]

Bài báo so SS-GNN với GGNN, GCN, GAT, GATv2; các GNN này đọc nội dung nút như chuỗi token của câu lệnh (TLT-14, TLT-23). X-01 làm phiên bản trong phạm vi reentrancy trên `data-v1`:

- `rq3-gcn`, `rq3-ggnn`, `rq3-gat`, `rq3-gatv2` (`configs/model/rq3-*.yaml`) = **B2** với `gnn_type` đổi từ `typeattn` sang lớp tương ứng của PyTorch Geometric (`GCNConv`, `GatedGraphConv` L bước, `GATConv`/`GATv2Conv` K = 4 đầu lấy trung bình). Cùng đồ thị (CFG, `v_fun`, `v_loop`, hai chiều), cùng đầu vào túi token, cùng đầu phân loại trên `[h^syn | h^sem]`. Các lớp này không dùng loại câu lệnh.
- Hai phép so:
  - **B2 − rq3-\***: chỉ đổi lớp truyền thông điệp (attention theo loại câu lệnh so với GNN phổ biến), biểu diễn nút giữ nguyên;
  - **SS-GNN − rq3-\***: đổi cả biểu diễn nút (Tree-LSTM so với túi token) lẫn lớp truyền thông điệp, giống cách đặt của Table 7.
- Lưới, seed, cách chọn final, chọn ngưỡng, khóa test và bootstrap ghép cặp như E-04 (mục 4, 6.1, 7.4). Lưới mặc định khi chạy là lưới thu gọn (6 cấu hình mỗi phương pháp).
- Không so với số của Table 7: khác dữ liệu, nhãn, phạm vi lỗ hổng, và Table 7 có chỗ không nhất quán (TLT-21).
- Chạy sau khi E-04 có `results/DONE.json`: `python -m sbpvd.scripts.run_full --x01 --grid reduced`. Registry có dòng `X1-tune`, `X1-main`; tệp dự đoán và metrics ghi `method = b2` (schema `prediction-v1` giữ nguyên), còn checkpoint, `summary.json` và registry ghi tên `rq3-*`. Kết quả vào `docs/reports/experiments.md` mục 8 và `results/x01/DONE.json`.

### 3.4. Kiến trúc cũ (không ghi `arch`)

Viết ở M-02 khi chưa có toàn văn; giữ để nạp lại checkpoint cũ và tái lập. Cấu hình ở `configs/model/legacy/`; cấu hình không có `arch` được điền đúng các mặc định cũ nên `config_hash` không đổi (`tests/test_ssgnn_paper.py`, `LEGACY_HASHES`).

- Tree-LSTM như mục 3.1 (2) với d_h = 150; không có loại câu lệnh, không có nút ảo.
- GNN trên cạnh CFG hai chiều, bỏ loại cạnh: `h_v^(l+1) = h_v^(l) + Dropout(ReLU(GNNLayer(h^(l), E))_v)`, mặc định `ggnn` với K = 3 bước (GatedGraphConv, không cộng phần dư).
- Đầu phân loại chỉ trên `h_v^(K)`: W_1 d_h → d_h/2, W_2 d_h/2 → 1.
- Huấn luyện: Adam, lô 32 đồ thị, không warmup (mục 4.2).

---

## 4. Huấn luyện

### 4.1. Hàm mất mát

Binary cross-entropy có trọng số, chỉ tính trên nút không ảo:

```text
L = −(1/N) Σ_v [ w₊ · y(v) · log p(v) + (1 − y(v)) · log(1 − p(v)) ]
w₊ = min(N_neg / N_pos, 50)        (đếm trên tập train) [ĐX]
```

Dùng `BCEWithLogitsLoss(pos_weight=w₊)` để ổn định số học.

### 4.2. Tối ưu và dừng sớm [ĐX]

- **Kiến trúc theo bài báo:** Adamax [TL tr. 9], `weight_decay = 0`. Tốc độ học tăng tuyến tính trong `warmup_epochs = 1` epoch rồi giữ hằng: ở bước tối ưu thứ s (đếm từ 0) `lr_s = lr · (s + 1) / W` khi s < W, với `W = ⌈warmup_epochs · ⌈N_train / batch_size⌉⌉` ("linear warmup" [TL tr. 9]; độ dài 1 epoch và giữ hằng sau đó là ĐX). Số bước đã đi được lưu trong `state.pt`, nên chạy tiếp sau khi bị ngắt ra đúng cùng lịch học (test `tests/test_ssgnn_paper.py`).
- Lô (batch) gồm **1024 đồ thị** [TL tr. 9; đơn vị là CXM]; với khoảng 104 nghìn đồ thị train, một epoch có khoảng 102 bước.
- **Kiến trúc cũ:** Adam, lô 32 đồ thị, không warmup (khóa `optimizer`, `warmup_epochs` không ghi thì là `adam`, 0).
- Cắt chuẩn gradient ở 1,0 vì Tree-LSTM dễ bùng gradient; tối đa 100 epoch.
- **Dừng sớm theo F1 tốt nhất trên validation**: mỗi epoch tính F1 mức câu lệnh trên validation ở ngưỡng cho F1 cao nhất. Dừng khi F1 này không tăng trong 10 epoch liên tiếp; giữ checkpoint có F1 cao nhất.

### 4.3. Chọn ngưỡng

- **τ (mức câu lệnh):** sau khi huấn luyện xong, chọn trên validation ngưỡng cho F1 mức câu lệnh cao nhất, duyệt mọi giá trị điểm có trong validation. Gặp hòa thì lấy ngưỡng lớn hơn. τ được lưu trong checkpoint, và M-04 dùng đúng τ đó.
- **τ_c (mức hợp đồng):** chọn riêng theo cùng cách, nhưng tối đa hóa F1 mức hợp đồng trên validation (mục 7.3).
- Không bao giờ chọn ngưỡng trên tập test.

### 4.4. Seed và tính lặp lại

- Thí nghiệm chính chạy 3 seed: **0, 1, 2** [ĐX].
- Mỗi seed được đặt cho `random`, `numpy` và `torch`. Trên CPU, chạy lại cùng cấu hình và seed phải ra chỉ số giống hệt.
- Trên CPU nhiều luồng, đạo hàm của phép lấy hàng `x[idx]` (cộng dồn khi chỉ số lặp) không tất định ở mức 1e-7. Tree-LSTM và SS-GNN vì thế lấy hàng bằng `index_select` và cộng bằng `index_add_`; test `test_gradients_are_bitwise_deterministic_on_a_large_batch` kiểm tra gradient giống hệt từng bit trên 600 đồ thị.
- Trên GPU, phép scatter có thể không tất định. E-04 ghi dung sai đo được (chạy lại một cấu hình hai lần) vào báo cáo thí nghiệm.

---

## 5. Dữ liệu và quy tắc khóa tập test

### 5.1. Chia tập và lọc trùng (cho D-06) [ĐX]

- Chia train/validation/test **80/10/10 theo nhóm** (`group_id`), phân tầng theo nhóm có hay không có nhãn dương. BSP_SC xáo ngẫu nhiên không seed rồi cắt theo từng đồ thị, nên các hàm của cùng hợp đồng có thể rơi vào cả train và test [NTC-07]; toàn văn không mô tả cách chia (TLT-15).
- **Gần trùng cấp hợp đồng:**
  - MinHash 128 hoán vị trên tập 5-gram token của mã nguồn đã bỏ chú thích và chuẩn hóa khoảng trắng;
  - hai hợp đồng có độ tương tự Jaccard ước lượng **≥ 0,8** thì vào cùng nhóm. Ngưỡng 0,8 chặt hơn 0,9 để giảm rò rỉ, chấp nhận có ít nhóm hơn.
- **Trùng hàm:** hai hàm có cùng hash của chuỗi token AST đã chuẩn hóa thì chỉ giữ một bản (theo đặc tả trong D-06).
- **Từ vựng:** chỉ xây từ tập train. Token xuất hiện dưới 2 lần thì thành `<UNK>`. Có hai từ vựng riêng, cho `types` và cho `values`.

### 5.2. Quy tắc khóa tập test

1. Chỉ cấu hình có `final: true` trong `configs/experiments/` mới được chạy trên test. Cấu hình final chỉ được chọn bằng kết quả validation.
2. Mỗi cặp (phương pháp, seed) final chạy trên test **một lần** và ghi một dòng vào `results/registry.csv` với `split = test`.
3. Nếu phát hiện lỗi sau khi đã chạy test:
   - sửa lỗi, rồi chạy lại **mọi** phương pháp bị ảnh hưởng trên cả validation và test;
   - giữ các dòng cũ trong registry, đánh dấu không hợp lệ và ghi lý do;
   - báo cáo thí nghiệm nêu rõ đã chạy lại.
4. Mã huấn luyện chỉ đọc mẫu thuộc train và validation trong split manifest; M-03 có `assert` kiểm tra điều này.
5. Nhãn chấm tay của D-07 (lấy trên test) chỉ dùng để báo cáo, không dùng để chỉnh mô hình hay ngưỡng.

---

## 6. Danh mục thí nghiệm

| Mã | Mục đích | Phương pháp và cấu hình | Dữ liệu | Chỉ số | Phép so sánh |
| --- | --- | --- | --- | --- | --- |
| **E4-tune** | Chọn siêu tham số | SS-GNN, B2, B3 (`arch: paper`) trên lưới ở mục 6.1, seed 0 | train → validation của `data-v1` | F1 mức câu lệnh tốt nhất trên validation | Chọn cấu hình F1 cao nhất cho từng phương pháp; hòa thì chọn mô hình ít tham số hơn |
| **E4-main** | Kết quả chính | SS-GNN, B2, B3 ở cấu hình final, seed 0, 1, 2; B0a, B0b, B1 chạy một lần | test của `data-v1` | Mục 7.1–7.3 | SS-GNN với từng phương pháp khác: trung bình ± độ lệch chuẩn qua 3 seed, kèm khoảng bootstrap của hiệu F1 (mục 7.4) |
| **E4-break** | Phân tích theo nhóm | Dự đoán của E4-main | test | P/R/F1 theo từng `call_kind`; tỷ lệ cảnh báo nhầm trên nút neutral theo `neutral_source` | So SS-GNN với B0a trên từng nhóm |
| **E5-audit** | Ảnh hưởng của nhiễu nhãn | Dự đoán của E4-main | Tập con test đã chấm tay ở D-07 | P/R/F1 trên nhãn chấm tay, đặt cạnh P/R/F1 trên nhãn tự động của **cùng tập con** | Chênh lệch giữa hai cách tính |
| **X-01** (mở rộng) | So lớp GNN như RQ3 (mục 3.3) | `rq3-gcn`, `rq3-ggnn`, `rq3-gat`, `rq3-gatv2` (khung B2, đổi lớp GNN); lưới thu gọn ở mục 6.1; 3 seed; dùng lại SS-GNN, B2 của E4-main | Như E4 | Như E4-main | B2 − rq3-\* (chỉ đổi lớp GNN) và SS-GNN − rq3-\* (đổi cả biểu diễn, như Table 7), khoảng bootstrap như mục 7.4 |
| **X-05** (mở rộng) | Cạnh phụ thuộc dữ liệu | SS-GNN final thêm cạnh def-use (cần đồ thị mới giữ được tên biến, tức tăng phiên bản schema; xem K1) | Như E4 | Như E4-main | Có so với không có cạnh def-use |
| **X-07** (mở rộng) | Cách gán nhãn của tác giả | Nhãn ở nút `v_modifier` theo mẫu `example/` [NTC] | Như E4 | P/R/F1 trên **đơn vị nhãn khác** | Chỉ so trong cùng cách gán nhãn; không đặt hai bảng làm một |

### 6.1. Siêu tham số và miền tìm [ĐX]

Gốc là cấu hình của bài báo [TL tr. 9]; lưới tìm quanh nó trên validation (`run_full.grid_points`).

| Tham số | Mặc định | Miền tìm ở E4-tune | Ghi chú |
| --- | --- | --- | --- |
| `d_x` (embedding token và loại câu lệnh) | 100 | cố định | TL tr. 9 |
| `d_h` (Tree-LSTM và GNN) | 64 | {64, 128} | 64 theo TL tr. 9 |
| `gnn_type` | `typeattn` | cố định | X-01 dùng `gcn`, `ggnn`, `gat`, `gatv2` |
| `num_layers` (L) | 2 | {1, 2, 3}; B3 = 0 | L = 1 đúng một lớp như pt. 1; L ≥ 2 để nút ảo trả ngữ cảnh về nút câu lệnh |
| `heads` (K) | 4 | cố định | ĐX |
| `edge_direction` | `both` | cố định | ĐX (K5) |
| `virtual_nodes`, `self_loops` | `true`, `true` | cố định | TL tr. 7; ĐX |
| `dropout` | 0,1 | {0,1; 0,3} | 0,1 theo TL tr. 9 |
| `optimizer` | `adamax` | cố định | TL tr. 9 |
| `lr` | 0,002 | {0,002; 0,0005} | Bài báo không nêu; 0,002 là mặc định của Adamax |
| `warmup_epochs` | 1 | cố định | Warmup tuyến tính theo TL tr. 9; độ dài là ĐX |
| `batch_size` | 1024 đồ thị | cố định | TL tr. 9; đơn vị là CXM |
| `max_epochs`, `patience` | 100, 10 | cố định | — |
| `w₊` | N_neg/N_pos, tối đa 50 | cố định | — |
| `tree_readout` | `root` | cố định | Pt. 2; `mean` chỉ là tùy chọn |
| Giới hạn kích thước cây | Theo P-03 | — | Mô hình nhận mọi cây G-04 xuất ra |

- **Lưới đầy đủ (`full`):** SS-GNN, B2 và mỗi `rq3-*` có 2 × 3 × 2 × 2 = 24 cấu hình; B3 có 2 × 2 × 2 = 8.
- **Lưới thu gọn (`reduced`,** dùng khi thiếu tài nguyên tính toán, rủi ro R8, và cho X-01): cố định `d_h = 64`, `dropout = 0,1` (đúng bài báo), chỉ tìm L và `lr`, nên SS-GNN, B2 và mỗi `rq3-*` còn 6 cấu hình, B3 còn 2. Nếu dùng lưới thu gọn, báo cáo thí nghiệm phải ghi rõ.
- **Lưới `smoke`:** chỉ để chạy thử trên dữ liệu giả (`--mock`): d_x = d_h = 16, L ∈ {1, 2}, lô 32, 3 epoch.
- `run_full --check` đo thời gian ở điểm d_h 64, L 2, dropout 0,1, lr 0,002.

Cấu hình SS-GNN (`configs/model/ssgnn.yaml`; B2, B3 và `rq3-*` chỉ khác ở các dòng ghi ở mục 3.2, 3.3):

```yaml
model:
  arch: paper
  variant: ssgnn           # ssgnn | b2 | b3
  d_x: 100
  d_h: 64
  tree_readout: root
  gnn_type: typeattn       # typeattn | gcn | ggnn | gat | gatv2 (X-01)
  num_layers: 2            # b3 bắt buộc 0
  heads: 4
  edge_direction: both     # both | forward
  virtual_nodes: true
  self_loops: true
  dropout: 0.1
train:
  optimizer: adamax
  lr: 0.002
  warmup_epochs: 1
  batch_size: 1024
  max_epochs: 100
  patience: 10
  pos_weight_cap: 50
  grad_clip: 1.0
  seed: 0
```

---

## 7. Chỉ số

Mọi chỉ số chỉ tính trên **nút không ảo**. Ký hiệu: TP, FP, FN, TN đếm theo lớp dương (nhãn 1). **Không báo cáo accuracy đứng một mình**, vì dữ liệu lệch lớp.

### 7.1. Mức câu lệnh — đơn vị: một nút câu lệnh

```text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
F1        = 2 · Precision · Recall / (Precision + Recall)
FPR       = FP / (FP + TN)
PR-AUC    = Σ_n (R_n − R_{n−1}) · P_n      (average precision, duyệt các ngưỡng theo điểm giảm dần)
```

- Báo cáo kèm số nút dương và số nút âm.
- **PR-AUC chỉ cho phương pháp có điểm liên tục** (SS-GNN, B2, B3). Với B0 và B1 ghi "—".
- **Ca biên:**
  - TP + FP = 0 (không dự đoán dương nào): Precision ghi "không xác định" và F1 = 0;
  - TP + FN = 0 (không có nhãn dương): Recall và F1 ghi "không xác định".
  - Bộ tính chỉ số không được lỗi chia cho 0.

### 7.2. Tập ứng viên — đơn vị: nút câu lệnh có lời gọi ra ngoài

Tập ứng viên là các nút có `call_kind` khác rỗng theo đặc tả P-02, mục 6.1, **tính cho mọi câu lệnh, kể cả câu lệnh neutral**. Công thức như mục 7.1, chỉ tính trên các nút này.

Lý do: theo L1, mọi nhãn dương đều là câu lệnh có lời gọi ra ngoài. Vì vậy chỉ số trên tập ứng viên đo đúng phần khó: phân biệt lời gọi cần khóa với lời gọi không cần khóa. B0a luôn có Recall = 1 trên tập này.

### 7.3. Mức hợp đồng — đơn vị: một cặp (tệp biến thể, tên hợp đồng)

```text
gold(c)  = 1 nếu có ít nhất một nút câu lệnh trong hợp đồng c có y = 1, ngược lại 0
score(c) = max { p(v) : v là nút không ảo thuộc hợp đồng c }
pred(c)  = 1[ score(c) ≥ τ_c ]                    (B0, B1: pred(c) = OR của ŷ(v))
```

- Precision, Recall, F1 (và PR-AUC cho phương pháp có điểm) tính như mục 7.1 nhưng trên đơn vị hợp đồng.
- Bảng mức hợp đồng ghi rõ: dữ liệu, nhãn và đơn vị khác bài báo, nên **không so được** với kết quả cấp hợp đồng ở trang 5.

### 7.4. Tổng hợp qua seed và khoảng bootstrap

- SS-GNN, B2, B3: báo cáo **trung bình ± độ lệch chuẩn** (độ lệch chuẩn mẫu, n = 3) của mỗi chỉ số qua 3 seed.
- **Hiệu F1 mức câu lệnh** giữa SS-GNN và mỗi phương pháp X:
  - với mỗi seed s, lấy mẫu lại **theo hợp đồng** trên test 1.000 lần (bootstrap có ghép cặp, seed bootstrap = 0), mỗi lần tính `F1(SS-GNN, s) − F1(X, s)`. Với B0 và B1, dùng cùng một bộ dự đoán cho mọi s;
  - gộp 3 × 1.000 giá trị, lấy phân vị 2,5% và 97,5% làm khoảng 95%.
- Hiệu được gọi là "rõ" khi khoảng không chứa 0. Đây là khoảng bootstrap, không phải kiểm định thống kê chính thức.

### 7.5. Ví dụ tính tay (dùng làm test cho E-01)

Mười nút, ngưỡng τ = τ_c = 0,5. Nút 0–4 thuộc hợp đồng c1, nút 5–9 thuộc hợp đồng c2. Nút 0–4 có lời gọi ra ngoài (tập ứng viên).

| Nút | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| y | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| p | 0,9 | 0,6 | 0,3 | 0,8 | 0,4 | 0,2 | 0,1 | 0,55 | 0,05 | 0,35 |

| Mức | TP | FP | FN | TN | Precision | Recall | F1 | FPR | PR-AUC |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Câu lệnh | 2 | 2 | 1 | 5 | 0,5 | 0,6667 | 0,5714 | 0,2857 | 0,6984 |
| Tập ứng viên | 2 | 1 | 1 | 1 | 0,6667 | 0,6667 | 0,6667 | 0,5 | 0,7556 |
| Hợp đồng (score c1 = 0,9, c2 = 0,55) | 1 | 1 | 0 | 0 | 0,5 | 1,0 | 0,6667 | — | — |

**Kiểm tra lỗi hoán đổi FP/FN:** nếu bộ tính chỉ số đếm nhầm FP thành FN (như hàm `calculate_metrics()` của BSP_SC), dòng "Câu lệnh" sẽ ra Precision = 0,6667 và Recall = 0,5, tức là hai số bị đảo. Test của E-01 phải bắt được trường hợp này.

---

## 8. Giao diện với các việc khác

### 8.1. Đồ thị `graph-v1` phải có các trường sau (yêu cầu cho P-03, S-02, G-02, G-04, D-05)

| Trường | Dùng ở | Ghi chú |
| --- | --- | --- |
| `nodes[].virtual`, `nodes[].label` (−1 với nút ảo) | M-03, E-01 | — |
| `nodes[].ast.types`, `.values`, `.parent` | M-01, M-02, G-05 | `parent = -1` là gốc; thứ tự con theo chỉ số |
| `nodes[].span`, `nodes[].src` | M-04, E-03, I-03 | — |
| `nodes[].call_kind` (enum theo P-02 mục 6.1, hoặc `null`) | Tập ứng viên (7.2), B0a, E4-break | **Phải có cho mọi câu lệnh**, không chỉ câu lệnh nhãn 1. `sample-v1` hiện chỉ ghi nhãn dương, nên D-05 cần xuất thêm thông tin lời gọi ra ngoài của mọi câu lệnh, hoặc G-04 tự tính bằng cùng bộ nhận diện |
| `nodes[].writes_state` (bool) | B0b | Câu lệnh ghi biến trạng thái: gán, gán kết hợp, `++`/`--`, `delete`, `push`/`pop` trên biến trạng thái hoặc thành phần của nó. G-02 định nghĩa chi tiết |
| `edges[]` = `[nguồn, đích, loại]` | M-02, B0b | Mô hình tự thêm cạnh ngược |
| `graph_id`, `sample_id`, `file_path`, `contract`, `function` | E-01 (mức hợp đồng, nối với `neutral_source` qua `sample_id`) | Cặp (`graph_id`, `node_id`) phải là khóa duy nhất |

### 8.2. Dự đoán và chỉ số (yêu cầu cho S-03)

- **`prediction-v1`:** mỗi dòng là một nút không ảo, gồm:
  - `run_id`, `method` (`ssgnn` | `b2` | `b3` | `b0a` | `b0b` | `b1`), `seed` (`null` với B0, B1);
  - `graph_id`, `node_id`, `file_path`, `contract`, `span`;
  - `score` ∈ [0, 1], `pred` ∈ {0, 1}, `threshold` (τ đã dùng).

  Tệp dự đoán **không** chứa nhãn gốc: E-01 lấy nhãn từ `graphs` theo (`graph_id`, `node_id`), để không ai sửa nhãn trong tệp dự đoán.
- **X-01:** run `rq3-*` ghi `method = b2` trong `prediction-v1` và `metrics-v1` (họ mô hình), để không phải đổi schema; tên `rq3-*` nằm ở checkpoint, `summary.json` và registry.
- **`metrics-v1`:**
  - `run_id`, `method`, `split`, `seed`, `threshold`, `threshold_contract`;
  - ba khối `statement`, `statement_candidates`, `contract`, mỗi khối gồm `tp`, `fp`, `fn`, `tn`, `precision`, `recall`, `f1`, `fpr`, `pr_auc` (`null` với B0, B1), `support_pos`, `support_neg`;
  - khối tùy chọn `by_call_kind`.

  Giá trị không xác định ghi là `null`.

### 8.3. Kiểm tra: B0 có tạo được dự đoán đúng schema không

Đây là tiêu chí hoàn thành của P-04.

- **B0a:** chỉ cần `nodes[].call_kind` → `score = pred = 1` nếu `call_kind` khác rỗng, ngược lại 0. Mọi trường khác của `prediction-v1` lấy thẳng từ đồ thị.
- **B0b:** cần thêm `nodes[].writes_state` và `edges` để tìm đường đi trên CFG.
- Cả hai yêu cầu đều đã ghi ở mục 8.1. Vậy B0 tạo được `prediction-v1` với điều kiện P-03/G-04 có hai trường `call_kind` và `writes_state`.
- B1 cần `span` để ánh xạ dòng cảnh báo của Slither; trường này đã có trong kế hoạch.

### 8.4. Registry

E-04 thêm các cột `method`, `gnn_type`, `final`, `statement_pr_auc`, `candidate_f1`, `contract_f1` vào `results/registry.csv` khi bắt đầu chạy thí nghiệm, cùng các cột của I-04 (`src/sbpvd/eval/registry.py`) và cột cuối `architecture` (định danh kiến trúc, mục 3). Các cột hiện có (từ P-05) giữ nguyên.

---

## 9. Điểm còn cần xác minh [CXM]

Đã đối chiếu toàn văn ngày 08/12/2026 (sổ căn cứ mục 13). Các điểm cũ về vị trí Tree-LSTM, GNN nền và kích thước đã có câu trả lời (mục 1, 3.1). Còn lại:

| Điểm | Ảnh hưởng tới |
| --- | --- |
| Đơn vị của lô 1024 (đồ thị hay nút) | `batch_size`, số bước warmup (mục 4.2) |
| Số lớp GNN, số đầu attention, δ, lr đỉnh, số epoch của tác giả | Mục 6.1 (đang chọn trên validation) |
| Hàm mất mát, cách xử lý lệch lớp và chọn ngưỡng của tác giả | Mục 4.1, 4.3 |
| Cách chia dữ liệu của tác giả (toàn văn không mô tả) | Mục 5.1 |
| Cấu hình Smartcheck/Slither của tác giả | B1 |
