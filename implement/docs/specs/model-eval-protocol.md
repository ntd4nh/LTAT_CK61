# Đặc tả mô hình và giao thức thí nghiệm (P-04)

Người làm: C – Danh. Đặc tả này chốt mô hình SS-GNN theo cách hiểu của nhóm, các phương pháp so sánh, cách huấn luyện, công thức chỉ số và quy tắc làm thí nghiệm. Mọi việc về mô hình và đánh giá đều dựa vào đây.

Nhãn nguồn:
- **[TL]**: theo bài báo, kèm trang của tệp PDF trong `docs/`.
- **[NTC]**: lấy từ mã BSP_SC hoặc mẫu dữ liệu `sbp_dataset` của nhóm tác giả, chưa đối chiếu được với toàn văn.
- **[ĐX]**: nhóm đề xuất.
- **[CXM]**: cần xác minh khi có toàn văn.

| Việc dùng đặc tả này | Mục cần đọc |
| --- | --- |
| S-03 (schema dự đoán và chỉ số) | 7, 8.2 |
| M-01, M-02 (Tree-LSTM, SS-GNN, B2, B3) | 2, 3 |
| M-03, M-04 (huấn luyện, dự đoán) | 4, 5 |
| E-01 (bộ tính chỉ số) | 7 (kèm ví dụ tính tay ở 7.5) |
| E-02, E-03 (baseline B0, B1) | 3.2, 8.1 |
| D-06 (lọc trùng, chia tập) | 5.1 |
| E-04, E-05, X-01, X-05, X-07 (thí nghiệm) | 5, 6, 7 |
| P-03, S-02, G-02, G-04, D-05 (đồ thị và nhãn) | 8.1 — các trường mô hình và bộ đánh giá cần có trong đồ thị |

---

## 1. Căn cứ từ bài báo và phần nhóm tự thiết kế

| Nội dung | Nguồn |
| --- | --- |
| Phát hiện mức câu lệnh được mô hình hóa thành **phân loại nút** | [TL] trang 4 |
| Đồ thị dựng **cho từng hàm**; dự đoán từng nút | [TL] trang 5 |
| Nút là cây AST con của một câu lệnh, cạnh nền là CFG | [TL] trang 1, 3 |
| SS-GNN thêm một **child-sum Tree-LSTM cell** (Tai và cộng sự, 2015) để học cú pháp từ cây **trước khi** truyền thông điệp giữa các nút kề | [TL] trang 2, 3 |
| Bài báo so SS-GNN với 4 mô hình GNN (Li 2015, Kipf & Welling 2016, Veličković 2017, Brody 2021) | [TL] trang 4, 6; tên GGNN, GCN, GAT, GATv2 là suy từ trích dẫn [CXM] |
| Đối chứng tĩnh hỗ trợ mức chi tiết (Tikhomirov 2018, Feist 2019) | [TL] trang 2, 4; hiểu là SmartCheck, Slither [CXM] |
| Mã BSP_SC: Child-Sum cell, token AST 100 chiều (embedding InferCode), trạng thái ẩn 150, lấy trung bình, Adam lr 0,01; chia 80/10/10 theo thứ tự | [NTC]; chưa biết có phải cấu hình của bài báo |
| Tree-LSTM áp một lần trước GNN hay ở mọi bước truyền thông điệp; số lớp; kích thước; hàm mất mát; siêu tham số | **Không có** trong bản in (không có Fig. 11) → nhóm tự chốt [ĐX], ghi [CXM] |

Kết quả của bài báo (Precision 91,40%, Recall 89,77%, trang 5) là **reentrancy cấp hợp đồng** trên dữ liệu của tác giả. Đặc tả này **không** dùng hai số đó làm mục tiêu hay ngưỡng, và báo cáo không so trực tiếp với chúng.

---

## 2. Bài toán

- **Đầu vào:** một đồ thị `graph-v1` của một hàm, do G-04 sinh. Nút gồm các câu lệnh và hai nút ảo ENTRY, EXIT. Mỗi nút câu lệnh có cây AST con với token đã chuẩn hóa: mảng `types`, `values`, `parent`, trong đó `parent = -1` là gốc và thứ tự con theo thứ tự chỉ số.
- **Nhãn:** `y(v) ∈ {0, 1}` cho mỗi nút câu lệnh, theo luật L1 trong đặc tả P-02 (`sbp-label-spec.md`, mục 6; hiện nằm ở `docs/specs/` của gốc repo, sẽ được chuyển vào `implement/docs/specs/`). Nút ảo có `label = -1` và bị bỏ qua cả khi huấn luyện lẫn khi đánh giá.
- **Đầu ra:** điểm `p(v) ∈ [0, 1]` (xác suất nút v có nhãn 1) và nhãn dự đoán `ŷ(v) = 1[p(v) ≥ τ]`, với τ chọn trên validation (mục 4.3).

---

## 3. Mô hình

### 3.1. SS-GNN theo cách hiểu của nhóm [ĐX, CXM]

Tree-LSTM mã hóa từng cây AST con thành một vector, rồi GNN truyền thông điệp giữa các câu lệnh theo CFG. Thứ tự "cây trước, đồ thị sau" theo đúng mô tả ở trang 3 [TL]. Chi tiết ghép nối là đề xuất của nhóm.

**(1) Embedding token.** Mỗi nút cây j có vector

```text
x_j = E_type[types_j] + E_value[values_j]      (d_x = 100)
```

`values_j` rỗng thì dùng token `<NONE>`; token không có trong từ vựng thì dùng `<UNK>`. Embedding học từ đầu, không dùng InferCode như BSP_SC [ĐX].

**(2) Child-sum Tree-LSTM** (Tai và cộng sự, 2015), áp cho từng cây con. C(j) là tập con của nút j; nút lá có C(j) rỗng.

```text
h̃_j  = Σ_{k∈C(j)} h_k
i_j  = σ(W_i x_j + U_i h̃_j + b_i)
f_jk = σ(W_f x_j + U_f h_k  + b_f)          (một cổng quên cho mỗi con k)
o_j  = σ(W_o x_j + U_o h̃_j + b_o)
u_j  = tanh(W_u x_j + U_u h̃_j + b_u)
c_j  = i_j ⊙ u_j + Σ_{k∈C(j)} f_jk ⊙ c_k
h_j  = o_j ⊙ tanh(c_j)                     (d_h = 150 mặc định)
```

- Tính theo tầng, từ lá lên gốc: nút có độ cao 0 trước, rồi độ cao 1, và cứ thế. G-05 cung cấp độ cao từng nút; M-01 gộp trạng thái các con bằng phép scatter.
- Vector của câu lệnh v là trạng thái ẩn ở **gốc cây**: `z_v = h_root(v)`. Lấy trung bình mọi `h_j` (như BSP_SC [NTC]) chỉ là tùy chọn cấu hình `tree_readout: mean`, không dùng trong E-04.
- Nút ảo ENTRY/EXIT có cây một nút với token `ENTRY`/`EXIT`.

**(3) GNN trên CFG.**

- Khởi đầu `h_v^(0) = z_v`; kích thước ẩn của GNN bằng `d_h`.
- Cạnh CFG được dùng **hai chiều**: thêm cạnh ngược, để mỗi câu lệnh nhận thông tin từ cả câu lệnh trước lẫn câu lệnh sau, ví dụ biết có lệnh ghi trạng thái sau lời gọi ra ngoài [ĐX].
- Phần lõi bỏ qua loại cạnh (đồ thị đồng nhất) [ĐX].

```text
h_v^(l+1) = h_v^(l) + Dropout(ReLU(GNNLayer(h^(l), E))_v)     với l = 0 … K-1
```

- `GNNLayer` chọn qua cấu hình `gnn_type ∈ {ggnn, gcn, gat, gatv2}`, dùng lớp có sẵn của PyTorch Geometric.
- **Mặc định `ggnn`, K = 3** [ĐX]. GGNN (Li 2015) là mô hình đầu tiên trong danh sách bài báo so sánh, và được dùng nhiều cho phát hiện lỗ hổng trên đồ thị mã (Zhou 2019, được bài báo trích ở trang 3).
- Với `ggnn`, GatedGraphConv đã có bước cập nhật GRU riêng, nên K là số bước và không cộng phần dư (residual).

**(4) Đầu phân loại.**

```text
logit_v = W_2 · Dropout(ReLU(W_1 h_v^(K) + b_1)) + b_2,      p(v) = σ(logit_v)
```

W_1 có kích thước d_h → d_h/2, W_2 có kích thước d_h/2 → 1.

### 3.2. Các phương pháp so sánh

| Mã | Tên | Khác SS-GNN ở đâu | Câu hỏi trả lời | Ai làm |
| --- | --- | --- | --- | --- |
| **SS-GNN** | Mô hình chính | — | — | M-02 |
| **B2** | GNN không học cú pháp | Thay Tree-LSTM bằng **trung bình embedding token** của cây: `z_v = W_p · mean_j x_j` (chiếu d_x → d_h). Phần GNN và đầu phân loại giữ nguyên | Tree-LSTM có giúp gì không | M-02 (cờ cấu hình) |
| **B3** | Tree-LSTM không ngữ cảnh | **K = 0**: không truyền thông điệp, mỗi câu lệnh được phân loại riêng từ `z_v` | Ngữ cảnh CFG có giúp gì không | M-02 (cờ cấu hình) |
| **B0a** | Luật: mọi lời gọi ra ngoài | `p(v) = 1` nếu nút có `call_kind` khác rỗng, ngược lại 0 | Mô hình có hơn luật đơn giản nhất không | E-02 |
| **B0b** | Luật: lời gọi ra ngoài rồi ghi trạng thái | `p(v) = 1` nếu nút có `call_kind` khác rỗng **và** có đường đi trên CFG (theo chiều gốc, ít nhất một cạnh) từ v tới một nút có `writes_state = true`; ngược lại 0 | Mô hình có hơn mẫu reentrancy kinh điển không | E-02 |
| **B1** | Slither | Gộp các cảnh báo `reentrancy-eth` và `reentrancy-no-eth` [ĐX]. Một nút có `p(v) = 1` nếu span của nó giao với dòng của lời gọi ra ngoài trong cảnh báo. Bản gộp thêm `reentrancy-benign` và `reentrancy-events` chỉ báo cáo phụ | Mô hình so với công cụ phân tích tĩnh | E-03 |

- B2 và B3 chỉ được khác SS-GNN đúng ở thành phần ghi trong bảng. M-02 kiểm tra điều này bằng cách so sánh cấu hình.
- B0 và B1 cho điểm 0/1, nên với chúng ngưỡng τ = 0,5 chỉ là danh nghĩa và không báo cáo PR-AUC (mục 7.1).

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

- Adam, `weight_decay = 0`; cắt chuẩn gradient ở 1,0 vì Tree-LSTM dễ bùng gradient.
- Lô (batch) gồm 32 đồ thị; tối đa 100 epoch.
- **Dừng sớm theo F1 tốt nhất trên validation**: mỗi epoch tính F1 mức câu lệnh trên validation ở ngưỡng cho F1 cao nhất. Dừng khi F1 này không tăng trong 10 epoch liên tiếp; giữ checkpoint có F1 cao nhất.

### 4.3. Chọn ngưỡng

- **τ (mức câu lệnh):** sau khi huấn luyện xong, chọn trên validation ngưỡng cho F1 mức câu lệnh cao nhất, duyệt mọi giá trị điểm có trong validation. Gặp hòa thì lấy ngưỡng lớn hơn. τ được lưu trong checkpoint, và M-04 dùng đúng τ đó.
- **τ_c (mức hợp đồng):** chọn riêng theo cùng cách, nhưng tối đa hóa F1 mức hợp đồng trên validation (mục 7.3).
- Không bao giờ chọn ngưỡng trên tập test.

### 4.4. Seed và tính lặp lại

- Thí nghiệm chính chạy 3 seed: **0, 1, 2** [ĐX].
- Mỗi seed được đặt cho `random`, `numpy` và `torch`. Trên CPU, chạy lại cùng cấu hình và seed phải ra chỉ số giống hệt.
- Trên GPU, phép scatter có thể không tất định. E-04 ghi dung sai đo được (chạy lại một cấu hình hai lần) vào báo cáo thí nghiệm.

---

## 5. Dữ liệu và quy tắc khóa tập test

### 5.1. Chia tập và lọc trùng (cho D-06) [ĐX]

- Chia train/validation/test **80/10/10 theo nhóm** (`group_id`), phân tầng theo nhóm có hay không có nhãn dương. Không chia theo thứ tự tệp như BSP_SC [NTC].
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
| **E4-tune** | Chọn siêu tham số | SS-GNN, B2, B3 trên lưới ở mục 6.1, seed 0 | train → validation của `data-v1` | F1 mức câu lệnh tốt nhất trên validation | Chọn cấu hình F1 cao nhất cho từng phương pháp; hòa thì chọn mô hình ít tham số hơn |
| **E4-main** | Kết quả chính | SS-GNN, B2, B3 ở cấu hình final, seed 0, 1, 2; B0a, B0b, B1 chạy một lần | test của `data-v1` | Mục 7.1–7.3 | SS-GNN với từng phương pháp khác: trung bình ± độ lệch chuẩn qua 3 seed, kèm khoảng bootstrap của hiệu F1 (mục 7.4) |
| **E4-break** | Phân tích theo nhóm | Dự đoán của E4-main | test | P/R/F1 theo từng `call_kind`; tỷ lệ cảnh báo nhầm trên nút neutral theo `neutral_source` | So SS-GNN với B0a trên từng nhóm |
| **E5-audit** | Ảnh hưởng của nhiễu nhãn | Dự đoán của E4-main | Tập con test đã chấm tay ở D-07 | P/R/F1 trên nhãn chấm tay, đặt cạnh P/R/F1 trên nhãn tự động của **cùng tập con** | Chênh lệch giữa hai cách tính |
| **X-01** (mở rộng) | So các loại GNN | `gnn_type ∈ {gcn, gat, gatv2, ggnn}`, mỗi loại có Tree-LSTM (SS-GNN) và không có (B2); lưới thu gọn ở mục 6.1; 3 seed | Như E4 | Như E4-main | Theo từng loại GNN: có so với không có Tree-LSTM |
| **X-05** (mở rộng) | Cạnh phụ thuộc dữ liệu | SS-GNN final thêm cạnh def-use | Như E4 | Như E4-main | Có so với không có cạnh def-use |
| **X-07** (mở rộng) | Cách gán nhãn của tác giả | Nhãn ở nút `v_modifier` theo mẫu `example/` [NTC] | Như E4 | P/R/F1 trên **đơn vị nhãn khác** | Chỉ so trong cùng cách gán nhãn; không đặt hai bảng làm một |

### 6.1. Siêu tham số và miền tìm [ĐX]

| Tham số | Mặc định | Miền tìm ở E4-tune | Ghi chú |
| --- | --- | --- | --- |
| `d_x` (embedding token) | 100 | cố định | Theo BSP_SC [NTC] |
| `d_h` (Tree-LSTM và GNN) | 150 | {100, 150} | 150 theo BSP_SC [NTC] |
| `gnn_type` | `ggnn` | cố định | X-01 thay đổi tham số này |
| `K` (số lớp/bước GNN) | 3 | {2, 3, 4}; B3 = 0 | — |
| `dropout` | 0,1 | {0,1; 0,3} | — |
| `lr` | 1e-3 | {1e-3; 3e-4} | BSP_SC dùng 0,01 [NTC]; nhóm chọn nhỏ hơn vì có GNN |
| `batch_size` | 32 đồ thị | cố định | — |
| `max_epochs`, `patience` | 100, 10 | cố định | — |
| `w₊` | N_neg/N_pos, tối đa 50 | cố định | — |
| `tree_readout` | `root` | cố định | `mean` chỉ là tùy chọn |
| Giới hạn kích thước cây | Theo P-03 | — | Mô hình nhận mọi cây G-04 xuất ra |

- **Lưới đầy đủ:** SS-GNN và B2 mỗi phương pháp 2 × 3 × 2 × 2 = 24 cấu hình; B3 có 2 × 2 × 2 = 8 cấu hình.
- **Lưới thu gọn** (dùng khi thiếu tài nguyên tính toán, rủi ro R8, và cho X-01): cố định `d_h = 150`, `dropout = 0,1`, chỉ tìm `K` và `lr`, nên SS-GNN và B2 còn 6 cấu hình, B3 còn 2. Nếu dùng lưới thu gọn, báo cáo thí nghiệm phải ghi rõ.

Mẫu cấu hình cho M-02 (`configs/model/ssgnn.yaml`):

```yaml
model:
  variant: ssgnn          # ssgnn | b2 | b3
  d_x: 100
  d_h: 150
  tree_readout: root
  gnn_type: ggnn          # ggnn | gcn | gat | gatv2
  num_layers: 3           # b3 bắt buộc 0
  bidirectional_edges: true
  dropout: 0.1
train:
  lr: 0.001
  batch_size: 32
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

E-04 thêm các cột `method`, `gnn_type`, `final`, `statement_pr_auc`, `candidate_f1`, `contract_f1` vào `results/registry.csv` khi bắt đầu chạy thí nghiệm. Các cột hiện có (từ P-05) giữ nguyên.

---

## 9. Điểm cần xác minh khi có toàn văn [CXM]

| Điểm | Có thể phải đổi |
| --- | --- |
| SS-GNN dùng Tree-LSTM một lần trước GNN hay trong mọi bước truyền thông điệp | Mục 3.1; M-02 |
| GNN nền của SS-GNN, số lớp, kích thước | Mặc định `ggnn`, K, `d_h` |
| Hàm mất mát và cách xử lý lệch lớp của tác giả | Mục 4.1 |
| Cách chia dữ liệu và chỉ số mức câu lệnh của tác giả | Mục 5.1, 7 |
| Cấu hình SmartCheck/Slither của tác giả | B1 |
