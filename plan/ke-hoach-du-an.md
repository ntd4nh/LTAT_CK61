# Kế hoạch đồ án: phát hiện reentrancy ở mức câu lệnh

**Đề tài:** *Fine-grained smart contract vulnerability detection by heterogeneous code feature learning and automated dataset construction* (Cai và cộng sự, *Journal of Systems and Software*, tập 209, bài 111919, DOI [10.1016/j.jss.2023.111919](https://doi.org/10.1016/j.jss.2023.111919)).

Đây là kế hoạch duy nhất của dự án. Nó gộp và thay cho hai tệp cũ là kế hoạch triển khai theo vai và bản tóm tắt. Kế hoạch mô tả việc cần làm, thứ tự làm và khi nào một việc được coi là xong. Kế hoạch không phân công người làm và không chia phần thuyết trình.

| Tệp liên quan | Dùng để |
| --- | --- |
| [trang-thai-cong-viec.md](trang-thai-cong-viec.md) | Trạng thái từng việc và nhật ký bàn giao |
| [../AGENTS.md](../AGENTS.md) | Quy trình cho AI agent khi bắt đầu và khi hoàn thành một việc |
| [ban-giao-tam-dung.md](ban-giao-tam-dung.md) | Hiện trạng ngay trước lần huấn luyện chính thức, và cách chạy |
| `implement/docs/evidence-log.md` | Sổ căn cứ: mọi khẳng định về bài báo, kèm trang hoặc URL |
| `implement/docs/specs/` | Các đặc tả: SBP và nhãn, đồ thị mã, mô hình và giao thức thí nghiệm, kiểm định nhãn, phân tích lỗi |

**Cách đọc**

- Kế hoạch chỉ nêu thứ tự, quan hệ phụ thuộc và điều kiện hoàn thành. Không có lịch, mốc thời gian hay ước lượng thời lượng.
- Nhãn nguồn, theo mục 1 của sổ căn cứ:
  - **[TL]**: theo bài báo. Mã `TL-xx` dùng số trang của bản in 8 trang trong `docs/`. Mã `TLT-xx` dùng số trang của toàn văn 14 trang (nguồn S15; không lưu trong Git vì bản quyền thuộc nhà xuất bản).
  - **[NTC]**: nguồn thứ cấp, hoặc mã và dữ liệu công khai của nhóm tác giả.
  - **[ĐX]**: nhóm đề xuất.
  - **[CXM]**: cần xác minh.
- Việc cốt lõi nằm ở mục 6.1 đến 6.8. Việc mở rộng nằm ở mục 6.9.
- Đường dẫn mã và tài liệu kỹ thuật (`src/`, `tests/`, `configs/`, `docs/specs/`, `docs/reports/`, `report/`, `slides/`, …) tính từ `implement/`.

---

## 1. Mục tiêu

Xây một công cụ nhận một tệp Solidity và chỉ ra **các câu lệnh có thể bị lỗi reentrancy**. Công cụ hiện thực lại ba trụ cột của bài báo, trong phạm vi lỗ hổng reentrancy:

1. **Dữ liệu tự gán nhãn bằng cách gỡ SBP.** SBP (security best practice) là cơ chế bảo vệ mà lập trình viên đã đặt vào mã, ví dụ modifier `nonReentrant`. Tìm SBP, gỡ nó ra để khôi phục dạng mã chưa được bảo vệ, rồi gán nhãn câu lệnh.
2. **Đồ thị mã.** Mỗi hàm thành một đồ thị. Mỗi nút là một câu lệnh, mang cây AST con của câu lệnh đó; cạnh là luồng điều khiển (CFG).
3. **Mô hình SS-GNN.** Tree-LSTM học cú pháp của từng câu lệnh. Một lớp GCN có attention theo loại câu lệnh học ngữ cảnh giữa các câu lệnh. Một MLP phân loại từng nút.

Đi kèm là baseline, ablation, kiểm định nhãn bằng tay, phân tích lỗi, demo và hướng dẫn tái lập.

### 1.1. Đầu vào và đầu ra

| | Nội dung |
| --- | --- |
| Đầu vào khi phát hiện | Một tệp `.sol` đã gộp sẵn, không import tệp ngoài, có `pragma` nằm trong khoảng phiên bản solc mà dự án hỗ trợ (0.4.24 đến 0.8.34, `configs/solc.yaml`) |
| Đầu ra khi phát hiện | Danh sách câu lệnh nghi ngờ reentrancy, mỗi dòng gồm: hợp đồng, hàm, dòng–cột bắt đầu và kết thúc, đoạn mã, điểm số, nhãn dự đoán. Có ba dạng: văn bản trên terminal, JSON và trang HTML tĩnh tô sáng dòng |
| Đầu vào khi huấn luyện | Bản ghi `sample-v1` (mã biến thể và nhãn câu lệnh), được chuyển thành đồ thị `graph-v1` (mục 7.3) |
| Không phải đầu ra | Kết luận một hợp đồng an toàn; bằng chứng khai thác được; so sánh số liệu trực tiếp với bài báo |

### 1.2. Nhánh rubric

Dự án theo nhánh **"bài báo không có mã nguồn chia sẻ công khai"** của `docs/Project.md`. Yêu cầu của nhánh này là hiện thực các giai đoạn và kỹ thuật chính, rồi biện luận ưu và nhược điểm. Căn cứ chọn nhánh nằm ở sổ căn cứ, mục 8:

- Không tìm thấy mã SS-GNN công khai.
- Repo `BSP_SC` của nhóm tác giả chỉ có một phần pipeline, không có phần GNN trên CFG, và không chạy được nguyên trạng [NTC].
- Mục Data availability của toàn văn chỉ ghi "Data will be made available on request", không nhắc tới mã [TLT-24].
- Mã nguồn hợp đồng của bộ dữ liệu thì công khai (`sbp_dataset`) [TLT-15], nên dự án tận dụng nó.

Một số nguồn thứ cấp ghi bài này là "có mã". Vì vậy báo cáo phải trình bày căn cứ trên.

---

## 2. Căn cứ

### 2.1. Nguồn đã dùng

| Nguồn | Vai trò | Ghi chú |
| --- | --- | --- |
| `docs/Project.md` | Yêu cầu đồ án và thang điểm 1-3-5-1 | Căn cứ duy nhất cho rubric |
| Bản in 8 trang (`docs/*.pdf`, `TL-xx`) | Mô tả ban đầu của phương pháp | Chỉ là trang tóm tắt trên ScienceDirect; không có hình hay bảng. Bản `.md` cùng tên chỉ dùng để tra chữ |
| Toàn văn 14 trang (S15, `TLT-01` … `TLT-25`) | Công thức mô hình, thiết lập thí nghiệm, câu hỏi nghiên cứu | Không đưa lên Git. Sổ căn cứ mục 13 ghi trích dẫn kèm trang |
| `docs/tong-quan-de-tai-smart-contract-vulnerability-detection.md` | Tóm tắt đề tài | Mục 8 là đề xuất của người viết [ĐX], không phải cấu hình của tác giả |
| Repo `smartcontract-detect-yzu/sbp_dataset` | Mã nguồn hợp đồng và nhãn của tác giả | **Không có tệp giấy phép**: chỉ dùng cho học tập, ghi nguồn, không phát hành lại |
| Repo `smartcontract-detect-yzu/BSP_SC` | Tham khảo cách tác giả dựng AST, CFG, gỡ SBP | Không sao chép làm sản phẩm. Hàm `calculate_metrics()` đếm nhầm FP và FN, **không dùng lại** |
| Nguồn thứ cấp (Ressi và cộng sự, arXiv 2407.18639; Zhu và cộng sự, arXiv 2504.17977) | Bối cảnh | Nhãn NTC |

### 2.2. Những điều bài báo nói mà kế hoạch dùng

- **Dữ liệu.**
  - Có ba kiểu áp dụng SBP: gọi API an toàn, modifier an toàn, kiểm tra `gasleft()` trong vòng lặp [TLT-01].
  - Reentrancy được bảo vệ bằng modifier; gỡ SBP bằng cách xóa lời gọi modifier [TLT-02].
  - Phần đã gỡ SBP nhận nhãn vulnerable, phần còn lại nhận nhãn neutral. Bài báo không nói câu lệnh nào trong hàm nhận nhãn khi SBP là modifier [TLT-03].
  - Dữ liệu gồm 6.000 hợp đồng lấy từ Etherscan, solc 0.5 đến 0.8. Bài báo không mô tả cách lọc trùng hay chia tập [TLT-15].
  - Bài báo xét 7 loại lỗ hổng ở mức câu lệnh [TLT-20].
- **Đồ thị.**
  - Nền là CFG của Slither, thêm luồng dữ liệu theo chuỗi define-use; cạnh có hướng [TLT-04].
  - Loại câu lệnh lấy từ `nodeType` của gốc cây AST con. `Assignment` tách thành State/Memory Assignment; `FunctionCall` tách thành External/Internal FunctionCall [TLT-05].
  - Có hai loại nút ảo không mang nội dung, `v_fun` và `v_loop` [TLT-06].
- **Mô hình.**
  - Tree-LSTM child-sum, rồi lớp attention theo loại câu lệnh, rồi GCN, rồi MLP trên `[h_syn | h_sem]` [TLT-08 … TLT-12].
  - Embedding ban đầu lấy từ InferCode [TLT-07].
  - Thiết lập: embedding 100, vector ẩn 64, lô 1024, Adamax, warmup tuyến tính, dropout 0,1. Bài báo không nói đơn vị của lô, lr đỉnh, số epoch, số lớp, số đầu attention [TLT-17].
- **Thí nghiệm.**
  - RQ1 ở mức hợp đồng; RQ2 ở mức câu lệnh, so với Smartcheck và Slither [TLT-16].
  - RQ3 so SS-GNN với GGNN, GCN, GAT, GATv2. Các GNN này đọc nội dung nút như chuỗi token của câu lệnh [TLT-14, TLT-23].
  - Chỉ số là A, P, R, F1 theo công thức chuẩn [TLT-18].
- **Mối đe dọa tính hợp lệ:** danh sách SBP tổng hợp tay có thể thiếu, nên có mẫu bị gán nhãn sai [TLT-25].
- **Fig. 11 và Table 4:** không mô tả nội dung. Quy tắc này ở `AGENTS.md` mục 7 vẫn còn hiệu lực cho tới khi nhóm quyết định bỏ (CXM-15).

### 2.3. Chỗ dự án làm khác bài báo

Bảng đầy đủ, kèm tác động khi đọc kết quả, nằm ở sổ căn cứ mục 14 (K1 … K11). Những điểm chính:

| Điểm | Bài báo | Dự án | Lý do |
| --- | --- | --- | --- |
| Phạm vi lỗ hổng | 7 loại | Chỉ reentrancy | Phạm vi rút gọn [ĐX]; tràn số ở việc mở rộng X-04 |
| Câu lệnh nhận nhãn 1 | Không nói rõ [TLT-03]. Mẫu dữ liệu của tác giả đặt nhãn ở nút ảo `v_modifier` [NTC] | Câu lệnh chứa lời gọi ra ngoài trong hàm đã gỡ SBP (luật L1) | Để chỉ ra được câu lệnh rủi ro cụ thể [ĐX]. D-10 đo mức khác biệt; X-07 thử cách của tác giả |
| Modifier trong đồ thị | Có nút `v_modifier`, thân modifier chèn quanh thân hàm [NTC] | Không đưa modifier vào đồ thị | Đơn giản hơn; là hạn chế phải trình bày (mục 3.3) |
| Cạnh def-use | Có [TLT-04] | Không có (K1) | `graph-v1` đã chuẩn hóa tên biến; làm ở X-05 với schema mới |
| Embedding ban đầu | InferCode [TLT-07] | Học từ đầu, từ vựng chỉ dựng từ train (K2) | Không phụ thuộc mô hình tiền huấn luyện |
| External/Internal FunctionCall | Phân tích liên thủ tục [TLT-05] | Theo `call_kind` (phân tích cú pháp trong hàm) (K4) | Đơn giản hơn |
| Chiều cạnh tới nút ảo | Từ nút tới `v_fun`/`v_loop` [TLT-06] | Thêm chiều ngược (K5) | Theo đúng chiều thì nút câu lệnh không bao giờ nhận thông tin từ `v_fun` |
| Số lớp L, lr, số epoch, đơn vị lô | Không nói | L, lr chọn trên validation; lô 1024 là 1024 đồ thị hàm [CXM] (K6–K8) | Bổ sung chỗ bài báo bỏ trống |
| Chia tập | Không mô tả | Chia theo nhóm hợp đồng gần trùng | Tránh rò rỉ giữa train và test |

---

## 3. Phạm vi

### 3.1. Phạm vi cốt lõi [ĐX]

1. **Lỗ hổng:** chỉ reentrancy.
2. **SBP cho reentrancy:**
   - **R1a**: modifier khóa chống gọi lại (kiểu `nonReentrant`). Tên modifier không đủ để kết luận: thân modifier, hoặc hàm trợ giúp nó gọi (1–2 cấp), phải kiểm tra biến khóa trước `_`, đặt khóa trước `_` và mở khóa sau `_`.
   - **R1b**: khóa viết trong thân hàm (kiểm tra biến khóa, đặt khóa, mở khóa).
3. **Luật nhãn L1:**
   - Trong hàm đã gỡ SBP, câu lệnh chứa lời gọi ra ngoài hợp đồng được gán nhãn 1.
   - Các câu lệnh khác của hàm đó, cùng mọi câu lệnh của hàm không có SBP, được gán nhãn 0 (neutral).
   - Lời gọi ra ngoài gồm `call`, `call{value:}`, `.call.value()`, `send`, `transfer`, `delegatecall`, lời gọi hàm external trên biến kiểu contract/interface, và các hàm bọc như `sendValue`, `safeTransfer*`.
   - **Neutral không có nghĩa là đã chứng minh an toàn; nhãn 1 không có nghĩa là chắc chắn khai thác được.**
4. **Đồ thị cấp hàm:** nút câu lệnh, hai nút ảo ENTRY/EXIT, cạnh CFG; mỗi nút mang cây AST con đã chuẩn hóa token. Khi tensor hóa thì thêm loại câu lệnh và nút ảo `v_fun`, `v_loop`.
5. **Mô hình:** SS-GNN theo toàn văn (`arch: paper`), hai biến thể bỏ bớt thành phần (B2, B3), hai loại baseline không học (luật B0a, B0b; Slither B1).
6. **Đánh giá:**
   - mức câu lệnh là chính;
   - báo cáo riêng cho tập con "câu lệnh ứng viên" (câu lệnh có lời gọi ra ngoài) và cho mức hợp đồng;
   - kiểm định nhãn bằng tay trên một mẫu của tập test;
   - phân tích lỗi.
7. **Demo:** CLI kèm trang HTML tĩnh, có hướng dẫn chạy lại.

### 3.2. Ngoài phạm vi cốt lõi

- Các loại lỗ hổng khác reentrancy.
- Cài lại các phương pháp học sâu cấp hợp đồng mà bài báo so sánh (TMP, Peculiar, CBGRU), và Smartcheck.
- InferCode; cạnh def-use (để ở X-05).
- Vyper, bytecode, dự án nhiều tệp có import khi chạy demo.
- Chạy khai thác để chứng minh lỗ hổng.
- Tái hiện đúng số liệu của bài báo.

### 3.3. Quyết định thiết kế [ĐX]

- **Modifier không vào đồ thị hàm.** Đồ thị chỉ chứa câu lệnh trong thân hàm; nút ENTRY không mang tên modifier. Hệ quả:
  - với R1a, hàm gốc có khóa và hàm đã gỡ khóa cho **cùng một đồ thị**;
  - vì vậy hàm gốc có khóa không được đưa vào train như mẫu neutral, để một đồ thị không mang hai nhãn;
  - đây là hạn chế phải trình bày (mô hình không "nhìn thấy" khóa), và demo có một mẫu minh họa nó.
- **Chuẩn hóa định danh** do người dùng đặt thành token vai trò: biến trạng thái, biến cục bộ, tham số, hàm, hợp đồng. Mục đích là để mô hình không học thuộc tên như `locked` hay `_status` sót lại sau khi gỡ SBP.
- **Nhãn đặt ở đúng nút câu lệnh.** Nếu lời gọi ra ngoài nằm trong điều kiện `if` hoặc trong `require(...)`, thì nút nhận nhãn là nút phần đầu của `if` hoặc câu lệnh `require` đó.
- **Ghi nguồn neutral** (`neutral_source`) cho từng hàm. Hàm neutral có thể nằm trong hợp đồng có dùng SBP, hoặc trong hợp đồng không dùng SBP nào. Trường này dùng để phân tích nhiễu nhãn.
- **Loại câu lệnh theo bảng cố định** `stmt-types-v1` (36 loại):
  - External/Internal FunctionCall theo `call_kind`;
  - State/Memory Assignment theo `writes_state`.
- **Chia tập theo nhóm hợp đồng gần trùng**, không chia theo từng đồ thị.
- **Tập test bị khóa:** từ vựng chỉ dựng từ train; siêu tham số và ngưỡng chỉ chọn trên validation; chỉ cấu hình đã chốt mới chạy trên test.

### 3.4. Giả định

- Mọi bước chạy bằng Python, trên Windows và Linux. GPU không bắt buộc. Thời gian huấn luyện ước tính bằng `run_full --check` trên chính máy sẽ chạy.
- Nguồn hợp đồng (`sbp_dataset`, SmartBugs-wild) được dùng cho nghiên cứu, có ghi nguồn, không phát hành lại trong repo.

---

## 4. Phương pháp

### 4.1. Xây dữ liệu

| Bước | Việc | Làm gì |
| --- | --- | --- |
| 1 | D-01 | Thu thập hợp đồng: `sbp_dataset` của tác giả (ưu tiên) và SmartBugs-wild. Manifest ghi nguồn, mã gốc, sha256, giấy phép, `pragma`. Khảo sát trước xem có đủ hàm có SBP hay không (ngưỡng ở P-02) |
| 2 | D-02 | Biên dịch hàng loạt: chọn solc theo `pragma`, dùng standard JSON để lấy AST compact, cache theo sha256, ghi lý do của từng tệp lỗi |
| 3 | D-03 | Nhận diện R1a, R1b trên AST |
| 4 | D-04 | Gỡ SBP theo span byte, biên dịch lại, so AST trước và sau (chỉ được khác đúng phần đã xóa) |
| 5 | D-05 | Gán nhãn L1; ghi `call_kind`, `neutral_source`; xuất `sample-v1` |
| 6 | G-04 | Dựng đồ thị cho mọi mẫu và ghép nhãn theo span nút |
| 7 | D-06 | Lọc trùng tuyệt đối, trùng hàm (hash chuỗi token AST đã chuẩn hóa) và gần trùng cấp hợp đồng (MinHash 128 hoán vị trên 5-gram token, Jaccard ≥ 0,8). Gom thành `group_id`; chia train/validation/test 80/10/10 theo nhóm, phân tầng theo có hay không có nhãn 1; đóng băng thành `data-v1` (tag Git và `configs/data-v1.lock.json`) |
| 8 | D-10, D-07, D-09, D-08 | Đối chiếu với nhãn của tác giả; kiểm định nhãn bằng tay hai lượt độc lập; thống kê dữ liệu và xung đột nhãn |

### 4.2. Đồ thị mã

Đặc tả ở `docs/specs/code-graph-spec.md` (P-03).

- **Nút:**
  - mỗi câu lệnh trong thân hàm là một nút;
  - nút điều khiển (`if`, `for`, `while`, `do-while`, `try`) chỉ giữ phần đầu (điều kiện, khởi tạo, cập nhật), còn thân là các nút riêng;
  - có hai nút ảo ENTRY, EXIT;
  - cấu trúc không hỗ trợ (inline assembly) thành nút mờ.
- **Cạnh CFG:** `seq`, `true`, `false`, `loop_back`, `break`, `continue`; `return`/`revert`/`throw` nối tới EXIT.
- **Cây AST con của mỗi nút:**
  - giữ `nodeType`, toán tử, `memberName`, hàm và biến dựng sẵn;
  - định danh người dùng thành vai trò;
  - giới hạn độ sâu và kích thước theo cấu hình.
- **Trường của nút:** `src`, span dòng–cột, nhãn, `call_kind`, `writes_state`. Vị trí trong AST của solc tính theo byte UTF-8; ánh xạ sang dòng–cột phải đúng cả với chữ Unicode và xuống dòng CRLF.
- **Khi tensor hóa** (`tensor-v2`/`packed-v2`; `graph-v1` giữ nguyên):
  - thêm loại câu lệnh;
  - thêm nút `v_fun`, `v_loop` cùng cạnh nối tới chúng;
  - thêm chiều ngược cho mọi cạnh;
  - thêm vòng tự thân.

### 4.3. Mô hình

Đặc tả ở `docs/specs/model-eval-protocol.md` (P-04) mục 3–4.

- **SS-GNN (`arch: paper`)** [TL, ĐX]:
  1. Embedding token cho mỗi nút cây (d_x = 100).
  2. Tree-LSTM child-sum theo Tai và cộng sự (2015), tính theo tầng từ lá lên gốc. `h_syn` của mỗi câu lệnh là trạng thái ẩn ở gốc cây (d_h = 64).
  3. L lớp GCN, trong đó trọng số giữa hai nút là attention K = 4 đầu, chỉ tính trên embedding loại câu lệnh, cho ra `h_sem`. Nút ảo bắt đầu bằng vector 0.
  4. MLP trên `[h_syn | h_sem]` cho ra xác suất mỗi nút câu lệnh.
- **Biến thể để trả lời câu hỏi "thành phần nào có ích":**
  - **B2:** thay Tree-LSTM bằng trung bình embedding token của cây;
  - **B3:** L = 0, bỏ phần học trên đồ thị.

  Mỗi biến thể chỉ khác SS-GNN đúng một thành phần.
- **Huấn luyện:**
  - Hàm mất mát: BCE có trọng số lớp dương `w₊ = min(N_neg/N_pos, 50)`, chỉ tính trên nút không ảo.
  - Tối ưu: Adamax, warmup tuyến tính 1 epoch, lô 1024 đồ thị, cắt chuẩn gradient 1,0, tối đa 100 epoch. Dừng sớm khi F1 trên validation không tăng sau 10 epoch.
  - Ngưỡng τ chọn trên validation; khi hòa thì lấy ngưỡng lớn hơn.
  - Lưu trạng thái sau mỗi epoch, để khi bị ngắt thì chạy tiếp và ra đúng kết quả như khi không ngắt.
- **Kiến trúc cũ** (Tree-LSTM → GGNN, viết trước khi có toàn văn) giữ ở `configs/model/legacy/` để nạp và tái lập. Thí nghiệm chính không dùng nó.

### 4.4. Đánh giá

Đặc tả ở P-04 mục 3.2, 5–7.

| Mã | Phương pháp | Câu hỏi trả lời |
| --- | --- | --- |
| SS-GNN | Mô hình chính | — |
| B2 | Không học cú pháp dạng cây | Tree-LSTM có giúp không |
| B3 | Không học trên đồ thị | Ngữ cảnh đồ thị có giúp không |
| B0a | Luật: mọi câu lệnh có lời gọi ra ngoài | Mô hình có hơn luật đơn giản nhất không |
| B0b | Luật: lời gọi ra ngoài có đường đi trên CFG tới một câu lệnh ghi biến trạng thái | Mô hình có hơn mẫu reentrancy kinh điển không |
| B1 | Slither 0.11.6, detector `reentrancy-eth` và `reentrancy-no-eth`, ánh xạ dòng cảnh báo về nút | Mô hình so với công cụ phân tích tĩnh |

- **Chỉ số:**
  - Mức câu lệnh: Precision, Recall, F1 của lớp dương, PR-AUC, FPR, ma trận nhầm lẫn.
  - Tập ứng viên: các chỉ số trên chỉ tính trên câu lệnh có lời gọi ra ngoài.
  - Mức hợp đồng: lấy điểm lớn nhất của các nút, với ngưỡng τ_c riêng chọn trên validation.
  - Không báo cáo accuracy đứng một mình, vì dữ liệu lệch lớp.
- **Thí nghiệm:**
  - **E4-tune:** chọn siêu tham số trên validation, seed 0.
    - Lưới đầy đủ: d_h {64, 128} × L {1, 2, 3} × dropout {0,1; 0,3} × lr {0,002; 0,0005}. SS-GNN và B2 mỗi phương pháp 24 cấu hình, B3 có 8 cấu hình (L = 0), tổng 56 lần chạy.
    - Lưới thu gọn khi thiếu tài nguyên: cố định d_h 64, dropout 0,1; SS-GNN và B2 mỗi phương pháp 6 cấu hình, B3 có 2. Nếu dùng lưới này thì báo cáo phải ghi rõ.
  - **E4-main:** SS-GNN, B2, B3 ở cấu hình đã chốt, chạy seed 0, 1, 2 trên test; B0a, B0b, B1 chạy một lần. Báo trung bình ± độ lệch chuẩn, kèm khoảng bootstrap 95% (ghép cặp) của hiệu F1.
  - **E4-break:** chỉ số theo từng `call_kind`, tỷ lệ cảnh báo nhầm theo `neutral_source`.
  - **E5-audit:** chỉ số tính theo nhãn chấm tay, đặt cạnh chỉ số tính theo nhãn tự động, trên cùng mẫu đã kiểm định.
- **Câu hỏi nghiên cứu và luật kết luận** (chốt trước khi chạy, `report/04-mo-hinh-thuc-nghiem.md`):

  | Câu hỏi | So sánh | Kết luận "có" khi |
  | --- | --- | --- |
  | Q1. Tree-LSTM có giúp không | SS-GNN với B2 | Khoảng bootstrap 95% của hiệu F1 câu lệnh nằm hẳn trên 0 |
  | Q2. Ngữ cảnh đồ thị có giúp không | SS-GNN với B3 | Như Q1 |
  | Q3. Mô hình có hơn luật không | SS-GNN với B0a, B0b | Như Q1; xem thêm F1 trên tập ứng viên |
  | Q4. Mô hình so với Slither ra sao | SS-GNN với B1, chỉ trên tệp Slither chạy được | Như Q1 |
  | Q5. Nhiễu nhãn ảnh hưởng thế nào | F1 theo nhãn chấm tay và theo nhãn tự động | Không có ngưỡng; chỉ báo chênh lệch |

- **Khóa tập test:**
  - chỉ cấu hình `final: true` mới chạy trên test;
  - mỗi cặp (phương pháp, seed) chạy test một lần và ghi một dòng vào `results/registry.csv`;
  - nếu sửa lỗi sau khi đã chạy test, thì chạy lại mọi phương pháp bị ảnh hưởng, giữ dòng cũ và đánh dấu không hợp lệ;
  - nhãn chấm tay chỉ dùng để báo cáo, không dùng để chỉnh mô hình.
- **Không so trực tiếp với số của bài báo.** Dữ liệu, nhãn và phạm vi lỗ hổng đều khác. Không lấy 91,40% / 89,77% (số cấp hợp đồng mà bản in nêu ở trang 5) làm mục tiêu.

### 4.5. Demo và tái lập

- **Demo:** `python -m sbpvd.demo <tệp.sol> --checkpoint <đường dẫn> --format text|json|html`.
  - Tự chọn solc theo `pragma`, dựng đồ thị, dự đoán với τ của checkpoint.
  - Có mã lỗi riêng cho lỗi biên dịch, phiên bản không hỗ trợ, tệp không có hàm.
  - Có 5 mẫu kèm đầu ra mong đợi:
    1. hợp đồng reentrancy kinh điển do nhóm viết;
    2. bản sửa theo checks-effects-interactions;
    3. bản có `nonReentrant`, để minh họa hạn chế "mô hình không thấy modifier";
    4. một hợp đồng thuộc test (chỉ lưu đường dẫn và sha256);
    5. một tệp có câu lệnh nhiều dòng và chú thích Unicode.
- **Một lệnh chạy toàn bộ thực nghiệm:** từ gốc repo, `.\run-full.ps1` (Windows) hoặc `./run-full.sh` (Linux), tức `python -m sbpvd.scripts.run_full`.
  - Các bước: tune → chọn final theo validation → chạy chính 3 seed → B0, B1 → phân tích → bootstrap → bảng → demo → mẫu lỗi.
  - Có `--check` (kiểm tra kỹ thuật và ước tính thời gian), `--verify` (đối chiếu registry với checkpoint và dự đoán), `--reproduce <run_id>` (tái lập một run trên bản clone sạch), `--x01` (X-01).
  - Bị ngắt thì chạy lại đúng lệnh cũ. Không đổi lưới hay thiết bị giữa chừng.

---

## 5. Luồng thực hiện

### 5.1. Các chặng

```mermaid
flowchart LR
  C0["Chặng 0<br/>Căn cứ và đặc tả<br/>P-01…P-05"] --> C1["Chặng 1<br/>Schema và mock<br/>S-01…S-03"]
  C1 --> NA["Nhánh dữ liệu<br/>D-01, D-02"]
  C1 --> NB["Nhánh đồ thị<br/>G-01, G-02, G-03, E-01"]
  C1 --> NC["Nhánh mô hình<br/>G-05, M-01…M-04"]
  NB --> I1(("I-01<br/>tích hợp mock"))
  NC --> I1
  NA --> C3["Chặng 3<br/>D-03 → D-04 → D-05 → G-04"]
  NB --> C3
  C3 --> I2(("I-02<br/>lát dữ liệu thật"))
  I1 --> I2
  I2 --> C4["Chặng 4<br/>D-06, D-07, D-09, D-10, E-02, E-03, D-08"]
  C4 --> C5["Chặng 5<br/>E-04, E-05"]
  C5 --> C6["Chặng 6<br/>I-03, I-04"]
  C6 --> C7["Chặng 7<br/>R-01…R-06"]
  C5 -.-> X["Mở rộng<br/>X-01…X-07"]
```

| Chặng | Mục tiêu | Bắt đầu khi | Việc | Chuyển chặng khi |
| --- | --- | --- | --- | --- |
| 0. Căn cứ và đặc tả | Chốt điều đã biết, điều tự thiết kế, đặc tả ba trụ cột | Ngay | P-01…P-05 | Ba đặc tả tự kiểm tra đạt; cài được môi trường theo README trên bản clone mới |
| 1. Schema và mock | Cố định giao tiếp dữ liệu giữa các module để làm song song | P-02…P-05 | S-01, S-02, S-03 | Validator nhận mẫu đúng, từ chối mẫu sai; mock dùng được cho mô hình và bộ đánh giá |
| 2. Module nền tảng | Xây phần lõi của từng nhánh trên fixture hoặc mock | Chặng 1 | D-01, D-02; G-01, G-02, G-03, E-01; G-05, M-01…M-04; I-01 | **I-01 đạt**: một lệnh chạy được chuỗi mock → huấn luyện → dự đoán → chỉ số |
| 3. Dữ liệu có nhãn và đồ thị thật | Tạo mẫu có nhãn từ SBP và đồ thị tương ứng | D-02, G-01, G-02 (G-03 cho G-04) | D-03, D-04, D-05, G-04, I-02 | **I-02 đạt**: lát dữ liệu thật nhỏ chạy hết chuỗi; khảo sát D-01 đạt ngưỡng của P-02 |
| 4. Chia dữ liệu, kiểm định nhãn, baseline | Dữ liệu sạch, chia không rò rỉ; đo chất lượng nhãn; có baseline | I-02 | D-06, D-07, D-09, D-10, D-08, E-02, E-03 | Kiểm tra rò rỉ đạt; `data-v1` được gắn tag; B0 và B1 sinh dự đoán hợp lệ trên test |
| 5. Thực nghiệm và phân tích | Kết quả chính, ablation, phân tích lỗi | Chặng 4 | E-04, E-05 | Mọi số trong bảng truy được về một lần chạy; checkpoint chính được chốt |
| 6. Demo và tái lập | Chứng minh luồng từ `.sol` đến câu lệnh nghi ngờ; chạy lại được | E-04 (I-03 bắt đầu được sau I-01, dùng checkpoint mock) | I-03, I-04 | Test demo đạt; bản clone mới chạy lại ra đúng chỉ số |
| 7. Báo cáo và thuyết trình | Minh chứng đủ rubric | Bản nháp từ đặc tả; bản cuối cần chặng 5–6 | R-01…R-06 | Bảng đối chiếu rubric đủ minh chứng; có video demo |

### 5.2. Làm song song, không phải chờ

- **Mô hình không chờ dữ liệu thật:** G-05 và M-01…M-04 làm trên đồ thị giả của S-02. M-01 kiểm thử trên cây ngẫu nhiên.
- **Bộ đánh giá không chờ mô hình:** E-01 viết dựa trên schema và tệp dự đoán giả của S-03. I-03 dựng với checkpoint mock của I-01; chỉ thay checkpoint thật ở bước cuối.
- **Pipeline dữ liệu không chờ corpus biên dịch xong:** D-03, D-04, D-05 viết và kiểm thử trên fixture của P-02, trong lúc D-02 chạy cho corpus.
- **Báo cáo:** phần phương pháp của R-01…R-04 viết được ngay từ các đặc tả; phần kết quả điền khi E-04 và E-05 xong.

### 5.3. Đường găng

P-03 → G-01 → G-02 → D-05 → G-04 (cần G-03) → D-06 → E-04 → R-03, R-05.

- Làm G-01 → G-02 → G-03 nối tiếp. Bàn giao hàm `enclosing_statement` của G-02 cho D-03, D-05 ngay khi qua test, không đợi xong CFG.
- Làm D-03, D-04 song song với G-02, G-03.
- Nếu G-03 bị chặn thì dùng phương án dự phòng của rủi ro R3 (mục 9) để G-04 không làm chậm cả dự án.

### 5.4. Thứ tự theo đợt

"Đợt" là bước thứ tự, không phải mốc thời gian. Các việc trong một đợt làm song song được. Trong một ô, việc ghi trước làm trước. Chỉ sang đợt sau khi đạt điều kiện ở cột cuối. Cột "Đợt" trong tệp trạng thái lấy theo bảng này.

| Đợt | Việc | Sang đợt sau khi |
| --- | --- | --- |
| 1. Khởi động | **P-05** (trước tiên), P-04, P-01, P-02, P-03 | Khung repo chạy được; 3 đặc tả tự kiểm tra đạt |
| 2. Schema và nền | S-01, S-02, S-03, D-01, G-01, M-01, R-04 (bản nháp) | Có schema và đồ thị giả; đọc được AST; có corpus và manifest |
| 3. Module lõi | D-02, G-02 (bàn giao `enclosing_statement` ngay khi qua test), E-01, G-05 (trên đồ thị giả) | Biên dịch hàng loạt chạy được; tách được nút câu lệnh; có bộ tính chỉ số |
| 4. Module lõi (tiếp) | G-03 (việc dài nhất, bắt đầu càng sớm càng tốt), D-03, M-02, M-03, M-04 | Tìm được cơ chế khóa; mô hình huấn luyện và dự đoán được trên đồ thị giả |
| 5. Mốc 1 | D-04, D-05, G-03 (tiếp), **I-01**; viết sẵn mã D-06 và giao thức D-07 | **Mốc 1 đạt**: cả chuỗi chạy thông trên dữ liệu giả; có `samples` thật |
| 6. Mốc 2 | G-04, D-10, **I-02** và D-06 (khi G-04 xong), gắn tag `data-v1` | **Mốc 2 đạt**: chuỗi chạy thông trên dữ liệu thật; dữ liệu được chia và đóng băng |
| 7. Kiểm định và baseline | E-02, E-03, D-07, I-03 (với checkpoint giả) | Có nhãn chấm tay lượt 1; có dự đoán của B0 và B1 |
| 8. Thực nghiệm | **E-04**, D-09, D-08 (khi D-09 xong), R-01 (phần phương pháp), I-03 (tiếp) | Bảng kết quả chính đã chốt; mọi số truy được về registry |
| 9. Phân tích | E-05, R-03, R-01 (phần kết quả), I-03 thay checkpoint thật | Có phân tích lỗi; demo chạy với mô hình thật |
| 10. Hoàn thiện | I-04, R-02, R-06, **R-05** (việc cuối cùng, khi R-02 xong) | Bản clone mới chạy lại ra đúng chỉ số; báo cáo và slide đủ minh chứng; có video demo |

**Ghi chú về thứ tự**

- **Chuỗi dài nhất là chuỗi đồ thị** G-01 → G-02 → G-03 → G-04. Để chuỗi này không phải chờ: làm P-05 đầu tiên, và bàn giao `compile_file()` (D-02) sớm.
- **Khi đang chờ đồ thị thật (đợt 5–6):** viết sẵn mã chia tập (D-06) và giao thức chấm nhãn (D-07) trên dữ liệu mẫu.
- **Khi đang chờ E-04 (đợt 8):** viết phần phương pháp của R-01, R-02, R-03, dựng I-03 với checkpoint giả, chuẩn bị giao thức và công cụ cho E-05.
- **I-03 và R-01 kéo dài qua nhiều đợt.** I-03 làm trước với checkpoint giả. R-01 viết phần phương pháp trước, phần kết quả sau khi D-08 xong.
- **Việc mở rộng (X-01…X-07)** chỉ bắt đầu sau E-04.

Ba chỗ bàn giao dễ làm các việc khác phải chờ nhất:

- khung repo (P-05), cho mọi việc cần biên dịch fixture;
- hàm `enclosing_statement` (G-02), cho D-03 và D-05;
- hàm `compile_file()` (D-02), cho G-01…G-04 và I-03.

---

## 6. Danh sách công việc

**Quy ước**

- Mỗi việc làm trên một nhánh Git riêng mang mã việc, ví dụ `task/D-03-sbp-detect`.
- Một việc **xong** khi đạt toàn bộ tiêu chí hoàn thành, có báo cáo `plan/bao-cao-viec/<MÃ>.md`, có bản tóm tắt cho nhóm, và đã gộp vào `main`. Quy trình chi tiết ở `AGENTS.md`.
- Không có review chéo. AI agent tự kiểm tra theo tiêu chí. Tiêu chí ghi "chạy lại trên bản clone mới" thì AI agent tự clone nhánh vào thư mục tạm, cài theo `implement/README.md` và chạy lại.
- "Fixture" là các tệp `.sol` nhỏ do nhóm viết, kèm kết quả mong đợi viết tay.
- Cột "Cần xong trước": dấu `*` là phụ thuộc mềm, nghĩa là được bắt đầu trước khi việc đó xong.

### 6.1. Chặng 0 — Căn cứ và đặc tả

| Mã | Việc và phạm vi | Cần xong trước | Sản phẩm | Tiêu chí hoàn thành |
| --- | --- | --- | --- | --- |
| P-01 | Sổ căn cứ. Gồm: mọi thông tin về bài báo dùng trong đặc tả và báo cáo, gắn nhãn TL (kèm trang), NTC, ĐX hoặc CXM; kết quả xác minh nguồn công khai kèm URL; căn cứ chọn nhánh rubric; bảng "bám theo bài báo" và "tự thiết kế"; danh sách CXM. Khi có toàn văn: đối chiếu với nó và ghi chỗ mã còn khác bài báo | — | `docs/evidence-log.md` | Mọi số liệu và khẳng định về bài báo trong 3 đặc tả có trang hoặc URL; đối chiếu ngẫu nhiên ≥5 trích dẫn với nguồn thấy khớp; có mục căn cứ chọn nhánh rubric; mỗi mục CXM ghi việc bị ảnh hưởng |
| P-02 | Đặc tả SBP và nhãn reentrancy. Gồm: định nghĩa R1a, R1b; thao tác gỡ cho từng dạng; luật L1 và danh sách lời gọi ra ngoài; định nghĩa neutral và `neutral_source`; các trường hợp loại trừ; ngưỡng dữ liệu tối thiểu để đi tiếp (đề xuất ≥300 hàm có SBP và có lời gọi ra ngoài sau lọc trùng); bảng khác biệt giữa L1 và cách gán nhãn của tác giả; ≥12 fixture có nhãn mong đợi | P-05* | `docs/specs/sbp-label-spec.md`; `tests/fixtures/sbp/*.sol`, `expected_labels.json` | Fixture có ca dương, ca âm và ca biên: lời gọi trong `if`/`require`, câu lệnh nhiều dòng, modifier tên `nonReentrant` nhưng thân không khóa, khóa nội tuyến; mọi fixture biên dịch được với ≥2 phiên bản solc (0.4.x và 0.8.x), hoặc ghi lý do; đối chiếu với P-03, G-02, D-05 thấy đặc tả đủ để ánh xạ nhãn vào nút câu lệnh |
| P-03 | Đặc tả đồ thị mã. Gồm: danh mục loại câu lệnh thành nút; nút điều khiển chỉ giữ phần đầu; nút ENTRY/EXIT không mang modifier; các loại cạnh CFG; quy tắc chuẩn hóa token AST; quy tắc span hiển thị; cấu trúc không hỗ trợ và cách xử lý (inline assembly, `try/catch`, `unchecked`); ≥15 fixture có nút, cạnh, span viết tay | P-05* | `docs/specs/code-graph-spec.md`; `tests/fixtures/graph/*.sol`, `*.expected.json` | Mỗi loại câu lệnh có ≥1 fixture; có fixture cho câu lệnh nhiều dòng, chú thích Unicode, CRLF, `if`/`for` lồng nhau, `break`/`continue`, `return` giữa hàm; đối chiếu với S-02, G-05 thấy đủ để viết schema đồ thị và tensor hóa |
| P-04 | Đặc tả mô hình và giao thức thí nghiệm. Gồm: kiến trúc SS-GNN (theo toàn văn, `arch: paper`; ghi rõ TL, ĐX, CXM); biến thể B2, B3; baseline B0, B1; hàm mất mát; chọn ngưỡng; chỉ số và công thức; tập ứng viên; quy tắc mức hợp đồng; seed; khóa tập test; ngưỡng gần trùng cho D-06; siêu tham số và miền tìm; X-01 theo RQ3 | — | `docs/specs/model-eval-protocol.md` | Mỗi chỉ số có công thức và đơn vị (câu lệnh hay hợp đồng); mỗi thí nghiệm ghi rõ cấu hình, dữ liệu và phép so sánh; không có ngưỡng mục tiêu lấy từ số của bài báo; B0 tạo được dự đoán theo cùng schema |
| P-05 | Khung repo và môi trường. Gồm: cấu trúc thư mục (mục 7.1); `pyproject.toml` và tệp khóa phiên bản thư viện; cài nhiều phiên bản solc qua `py-solc-x`; `pytest`; `.gitignore` cho `data/`, `runs/`; quy ước nhánh; kiểm kê máy và phương án GPU | — | Khung repo, `README.md`, `CONTRIBUTING.md`, `docs/compute-inventory.md` | Cài theo README trên bản clone mới và chạy `pytest` thành công; biên dịch một fixture bằng 2 phiên bản solc; lệnh chạy là lệnh Python, chạy được trên Windows và Linux |

### 6.2. Chặng 1 — Schema và mock

| Mã | Việc và phạm vi | Cần xong trước | Sản phẩm | Tiêu chí hoàn thành |
| --- | --- | --- | --- | --- |
| S-01 | Schema `sample-v1` (mỗi bản ghi là một hàm trong một biến thể), validator, ≥3 mẫu hợp lệ viết tay (sau khi gỡ R1a, sau khi gỡ R1b, neutral) và ≥3 mẫu sai | P-02, P-05 | `schemas/sample.schema.json`; `src/sbpvd/data/validate.py`; test | Validator nhận mẫu hợp lệ, từ chối mẫu sai và chỉ đúng trường lỗi; đủ trường để ghép nhãn vào nút (kiểm tra trên AST thật) |
| S-02 | Schema `graph-v1`, validator, bộ sinh mock (≥200 đồ thị ngẫu nhiên đúng schema, có cây AST, cạnh, nhãn lệch lớp) và 3 đồ thị viết tay từ fixture P-03 | P-03, P-05 | `schemas/graph.schema.json`; `src/sbpvd/graph/mock.py`; `data/mock/graphs.jsonl` | Mock qua validator; chỉ số nút trong cạnh và chỉ số cha trong cây đều hợp lệ; nút ảo có `label = -1`; nạp được bằng bản nháp G-05 |
| S-03 | Schema `prediction-v1` và `metrics-v1`, validator, tệp dự đoán giả cho bộ đánh giá | P-04, P-05 | `schemas/prediction.schema.json`, `schemas/metrics.schema.json`; `data/mock/predictions.jsonl` | Viết được E-01 chỉ dựa vào schema; validator bắt được lỗi thiếu `score` hoặc `span` |

### 6.3. Chặng 2 — Module nền tảng

| Mã | Việc và phạm vi | Cần xong trước | Sản phẩm | Tiêu chí hoàn thành |
| --- | --- | --- | --- | --- |
| D-01 | Thu thập corpus và manifest. Nguồn: `sbp_dataset` của tác giả (ưu tiên; không giấy phép nên chỉ dùng học tập, không phát hành lại) và SmartBugs-wild. Manifest gồm `contract_uid`, nguồn, mã gốc, sha256, giấy phép, `pragma`. Khảo sát nhanh số tệp có dấu hiệu R1a/R1b để quyết định đi tiếp hay bổ sung nguồn | P-05, P-02 | Script tải; `data/raw/` (không lên Git); `data/manifest.csv`; `docs/reports/corpus-survey.md` | Không bản ghi nào thiếu sha256 hoặc nguồn; báo cáo khảo sát có số lượng theo nguồn và kết luận theo ngưỡng của P-02; chạy lại script tải cho cùng manifest |
| D-02 | Bộ biên dịch hàng loạt. Đọc `pragma` để chọn solc; dùng standard JSON để lấy AST compact; chạy nhiều tiến trình; cache theo sha256; ghi lỗi theo loại; thống kê theo phiên bản; API `compile_file()` dùng chung cho dữ liệu, kiểm tra biến thể và demo | D-01, P-05 | `src/sbpvd/solidity/compile.py`; `data/compiled/`; `docs/reports/compile-stats.md` | Chạy lần hai dùng cache, không biên dịch lại; mọi tệp có trạng thái ok/lỗi kèm lý do; fixture 0.4.x và 0.8.x được biên dịch bằng đúng phiên bản |
| G-01 | Nạp AST và chuẩn hóa giữa các phiên bản. Lớp truy cập nút AST (duyệt cây, tra `referencedDeclaration`, đọc kiểu); chuẩn hóa khác biệt cú pháp giữa các phiên bản (ví dụ `.call.value(x)()` và `call{value: x}`); đổi `src` (byte UTF-8) sang dòng–cột, xử lý CRLF; trích đoạn mã theo span | P-03, P-05 | `src/sbpvd/solidity/ast_loader.py`, `srcmap.py`; test | Trên fixture P-03 với ≥2 phiên bản solc, đoạn mã trích theo span trùng văn bản mong đợi, kể cả khi có ký tự Unicode trước câu lệnh và tệp dùng CRLF; API đủ cho D-03 (thử bằng bản nháp D-03 trên fixture P-02) |
| G-02 | Trích nút câu lệnh và cây AST con. Duyệt thân hàm theo P-03; nút điều khiển chỉ chứa phần đầu; tuần tự hóa cây con (`types`, `values`, `parent`) với token đã chuẩn hóa; giới hạn độ sâu và kích thước cây; hàm `enclosing_statement(src)`; nút mờ cho cấu trúc không hỗ trợ | G-01, S-02 | `src/sbpvd/graph/statements.py`; test | Danh sách nút và span khớp `expected.json` trên mọi fixture P-03; `enclosing_statement` trả đúng nút khi lời gọi nằm trong điều kiện `if` hoặc trong `require`; không định danh gốc nào của người dùng lọt vào cây |
| G-03 | Dựng CFG cấp câu lệnh. Cạnh `seq`/`true`/`false`/`loop_back`/`break`/`continue`; `return`/`revert`/`throw` tới EXIT; vòng lặp; `if` lồng nhau; `try/catch`; kiểm tra bất biến; đối chiếu với CFG của Slither trên một mẫu hàm (để tìm sai khác, không đòi trùng khớp) | G-02 | `src/sbpvd/graph/cfg.py`; test; `docs/reports/cfg-crosscheck.md` | Cạnh khớp `expected.json` trên toàn bộ fixture; mọi nút không ảo đến được từ ENTRY (trừ mã chết đã đánh dấu), EXIT đến được; báo cáo đối chiếu giải thích mọi khác biệt |
| G-05 | Từ vựng và tensor hóa. Xây từ vựng token AST từ đồ thị train (ngưỡng tần suất, `UNK`); chuyển đồ thị thành đối tượng PyG (chỉ số token, quan hệ cha–con, độ cao từng nút cây, ánh xạ cây → nút, `edge_index`, mặt nạ nút ảo; với `arch: paper` thêm loại câu lệnh và nút `v_fun`, `v_loop`); gộp batch; cache; ghi hash từ vựng | S-02 | `src/sbpvd/features/vocab.py`, `tensorize.py`, `stmt_types.py`; test | Từ chối xây từ vựng khi đầu vào không được đánh dấu là train; batch k đồ thị giữ đúng số nút, số cạnh và độ dời chỉ số so với xử lý từng đồ thị; chạy hết mock không lỗi |
| M-01 | Child-sum Tree-LSTM theo Tai và cộng sự (2015): tính theo tầng từ lá lên gốc cho cả batch, cộng trạng thái nút con bằng scatter; một bản đệ quy chỉ dùng làm tham chiếu khi kiểm thử | P-04 | `src/sbpvd/models/treelstm.py`; test | Bản theo tầng và bản đệ quy trùng nhau trong sai số đã ghi trên ≥100 cây ngẫu nhiên; đổi thứ tự nút con không đổi kết quả; gradient chảy tới embedding của nút lá |
| M-02 | Lắp SS-GNN theo P-04: embedding → Tree-LSTM → `h_syn`; L lớp GCN có attention theo loại câu lệnh → `h_sem`; MLP trên `[h_syn \| h_sem]`. Biến thể B2, B3 bật bằng cờ cấu hình, cùng định dạng đầu ra; lớp GNN đổi được bằng `gnn_type` (dùng cho X-01) | M-01, G-05 | `src/sbpvd/models/ssgnn.py`; `configs/model/*.yaml` | Cả 3 cấu hình chạy forward và backward trên batch mock; in số tham số; test chứng minh B2, B3 chỉ khác SS-GNN đúng thành phần cần bỏ (cấu hình, tập tham số, hành vi) |
| M-03 | Huấn luyện và checkpoint: mất mát có trọng số lớp, bỏ qua nút ảo, dừng sớm theo F1 validation, chọn ngưỡng trên validation, cố định seed, log mỗi epoch, lưu trạng thái sau mỗi epoch để chạy tiếp; checkpoint gồm trọng số, cấu hình, hash từ vựng, phiên bản schema, mã commit, định danh kiến trúc | M-02, S-03 | `src/sbpvd/train/train.py`; `runs/<run_id>/` | Học thuộc được 1–2 đồ thị mock; lưu → nạp → dự đoán trên batch cố định cho kết quả giống hệt; nạp checkpoint với từ vựng khác hash thì báo lỗi rõ ràng |
| M-04 | Dự đoán: từ checkpoint và tệp đồ thị sinh `predictions.jsonl` theo `prediction-v1` (span, điểm, nhãn theo ngưỡng đã lưu) | M-03, S-03 | `src/sbpvd/train/predict.py` | Đầu ra qua validator; số dòng bằng số nút không ảo; chạy hai lần cho kết quả giống hệt |
| E-01 | Bộ đánh giá: từ dự đoán và nhãn gốc tính Precision, Recall, F1 của lớp dương, PR-AUC, ma trận nhầm lẫn ở mức câu lệnh; các chỉ số đó trên tập ứng viên; mức hợp đồng theo P-04; xuất `metrics.json` và bảng Markdown | S-03, P-04 | `src/sbpvd/eval/metrics.py`; test | Đúng từng chỉ số trên ví dụ nhỏ tính tay; có test bắt được lỗi hoán đổi FP/FN; khi không có dự đoán dương thì không lỗi chia cho 0 và báo rõ; dùng chung được cho B0, B1 và mô hình |
| I-01 | Tích hợp 1 (mock): đồ thị giả → G-05 → M-03 huấn luyện ngắn → M-04 → E-01; một lệnh smoke và một test tích hợp; lưu checkpoint mock cho I-03 | S-02, G-05, M-03, M-04, E-01 | `python -m sbpvd.scripts.smoke_mock`; test tích hợp; checkpoint mock | Một lệnh chạy từ đầu đến `metrics.json` hợp lệ; test tích hợp nằm trong bộ `pytest` |

### 6.4. Chặng 3 — Dữ liệu có nhãn và đồ thị thật

| Mã | Việc và phạm vi | Cần xong trước | Sản phẩm | Tiêu chí hoàn thành |
| --- | --- | --- | --- | --- |
| D-03 | Nhận diện SBP trên AST. R1a: giải tham chiếu modifier rồi kiểm tra mẫu khóa trong thân modifier hoặc hàm trợ giúp nó gọi; hỗ trợ dạng thư viện phổ biến và dạng tự viết. R1b: `require`/`if` kiểm tra biến khóa, gán khóa, mở khóa trong thân hàm. Xuất danh sách hàm được bảo vệ kèm `src` của cơ chế bảo vệ | G-01, D-02, P-02 | `src/sbpvd/data/sbp_detect.py`; `data/sbp_hits.jsonl` | Đúng 100% trên fixture P-02, gồm ca "tên giống nhưng không khóa" phải bị từ chối; kiểm tra tay 30 hàm được nhận và 30 hàm có từ khóa nhưng bị từ chối trên corpus thật, ghi tỷ lệ đúng vào báo cáo |
| D-04 | Gỡ SBP và kiểm chứng biến thể: xóa theo span byte (lời gọi modifier với R1a; các câu lệnh khóa với R1b); biên dịch lại bằng D-02; so AST trước và sau; loại biến thể không biên dịch được và ghi lý do | D-03, D-02 | `src/sbpvd/data/sbp_strip.py`; `data/variants/`; log | 100% biến thể giữ lại biên dịch được; so AST tự động không thấy thay đổi ngoài phần đã xóa; có test fixture cho R1a và R1b; có thống kê biến thể bị loại theo lý do |
| D-05 | Gán nhãn và xuất `samples`: nhận diện lời gọi ra ngoài (dùng thông tin kiểu trong AST); áp L1 cho hàm đã gỡ SBP; gán neutral cho hàm không có SBP và ghi `neutral_source`; dùng `enclosing_statement` để nhãn rơi đúng nút; ghi `call_kind`; xuất theo `sample-v1` | D-04, G-02, S-01 | `src/sbpvd/data/label.py`; `data/samples/*.jsonl` | 100% bản ghi qua validator; nhãn khớp mong đợi trên fixture P-02; không hàm neutral nào có nhãn 1; mỗi nhãn 1 ánh xạ đúng một nút |
| G-04 | Xuất đồ thị cho toàn bộ dữ liệu và ghép nhãn: chạy G-02, G-03 cho mọi mẫu; ghép nhãn theo span nút; nút ảo `label = -1`; ghi `skipped.jsonl` kèm lý do; thống kê số nút, số cạnh, độ sâu cây | G-03, D-05, S-01, S-02 | `src/sbpvd/graph/export.py`; `data/graphs/*.jsonl`; `docs/reports/graph-stats.md` | 100% đồ thị qua validator; tổng nhãn 1 trong `graphs` bằng tổng trong `samples`, trừ mẫu bị bỏ có ghi lý do; có tỷ lệ hàm bị bỏ theo lý do |
| I-02 | Tích hợp 2 (lát dữ liệu thật nhỏ): một lát nhỏ hợp đồng thật đi qua D-02 → D-05 → G-04 → G-05 → M-03 → M-04 → E-01, với cách chia tạm chỉ để kiểm tra luồng; ghi mọi lỗi giao tiếp tìm được | D-05, G-04, G-05, M-04, E-01 | `python -m sbpvd.scripts.smoke_real`; `docs/reports/integration-2.md` | Một lệnh chạy hết chuỗi trên lát nhỏ; mọi lỗi tìm được có ghi module bị lỗi và đã được sửa hoặc có cách xử lý ghi rõ |

### 6.5. Chặng 4 — Chia dữ liệu, kiểm định nhãn, baseline

| Mã | Việc và phạm vi | Cần xong trước | Sản phẩm | Tiêu chí hoàn thành |
| --- | --- | --- | --- | --- |
| D-06 | Lọc trùng, gom nhóm, chia tập: trùng tuyệt đối (hash mã đã bỏ chú thích và khoảng trắng); trùng hàm (hash chuỗi token AST chuẩn hóa, giữ một bản); gần trùng cấp hợp đồng (MinHash/LSH, Jaccard ≥ 0,8); `group_id` gom hợp đồng gốc, mọi biến thể của nó và cụm gần trùng; chia 80/10/10 theo nhóm, phân tầng, seed cố định; split manifest; tag `data-v1` | G-04, D-05, D-01 | `src/sbpvd/data/dedup_split.py`; `data/splits/manifest.json`; `configs/data-v1.lock.json`; `docs/reports/split-report.md` | Test tự động: không `group_id` hay hash hàm nào nằm ở hơn một tập; không cặp gần trùng nào vượt ngưỡng giữa hai tập; báo cáo tỷ lệ lớp từng tập; chạy lại cùng seed cho manifest giống hệt |
| D-07 | Kiểm định nhãn lượt 1 và giao thức. Gồm: hướng dẫn chấm; các mã kết quả (đúng; lời gọi có nhãn nhưng không khai thác được; không phải lời gọi liên quan; neutral nhưng nghi có lỗ hổng; lỗi ánh xạ vị trí); lấy mẫu phân tầng từ test (75 câu lệnh nhãn 1 và 75 câu lệnh neutral có lời gọi ra ngoài); chấm lượt 1; tính tỷ lệ đúng và Cohen's kappa với lượt 2; phân xử bất đồng. Người chấm phải độc lập với luật nhãn. Nếu người chấm là tác tử AI thì ghi rõ [ĐX] | D-06, D-05 | `docs/specs/audit-protocol.md`; `data/audit/audit_1.csv`; `docs/reports/label-audit.md` | Đủ cỡ mẫu theo giao thức; tỷ lệ đúng và kappa có khoảng tin cậy; mọi bất đồng được phân xử và ghi lý do; kết quả không dùng để chọn siêu tham số hay ngưỡng |
| D-09 | Chấm độc lập lượt 2: chấm cùng mẫu của D-07 theo giao thức, không xem kết quả lượt 1 | D-07 | `data/audit/audit_2.csv` | Chấm đủ 100% mẫu, không ô trống; mọi mẫu "không chắc" có ghi chú |
| D-10 | Kiểm kê và đối chiếu bộ dữ liệu của tác giả: tải `sbp_dataset_src_6K.tar.gz` vào thư mục riêng, chỉ đọc, không chạy mã trong đó; kiểm kê nội dung, số hợp đồng, phân bố SBP, phiên bản solc; nếu có nhãn thì so với L1 trên các hàm trùng (đặc biệt nhãn ở nút `v_modifier` so với nhãn ở câu lệnh lời gọi); ghi giới hạn so sánh | D-01, D-05 | `docs/reports/author-dataset.md`; script kiểm kê | Báo cáo trả lời được tệp chứa gì, bao nhiêu hợp đồng; nếu có nhãn thì có bảng đối chiếu sinh từ script, mọi khác biệt được xếp vào một dạng lệch đã định nghĩa |
| D-08 | Thống kê dữ liệu và xung đột nhãn: số hợp đồng, hàm, câu lệnh theo tập; tỷ lệ lớp; phân bố `call_kind`, `neutral_source`, phiên bản solc, độ dài; tỷ lệ câu lệnh neutral có cùng dạng lời gọi với câu lệnh nhãn 1; chạy Slither trên một mẫu hàm neutral để ước lượng phần neutral có thể là lỗ hổng; so với quy mô của bài báo chỉ ở mức mô tả | D-06, D-07, D-09, E-03 | `docs/reports/data-stats.md`; script sinh bảng | Mọi bảng sinh lại được bằng script từ manifest cố định; số liệu khớp manifest; có mục "hạn chế nhãn" có số liệu minh chứng |
| E-02 | Baseline B0 không học: (a) B0a đánh dấu mọi câu lệnh có lời gọi ra ngoài; (b) B0b chỉ đánh dấu khi có đường đi trên CFG từ lời gọi tới một câu lệnh ghi biến trạng thái; xuất `prediction-v1` | G-04, D-05, S-03 | `src/sbpvd/eval/heuristic_baseline.py` | Đúng kết quả mong đợi trên fixture; đầu ra qua validator và chạy được qua E-01 |
| E-03 | Baseline B1 Slither: chạy detector reentrancy trên hợp đồng thuộc test với đúng phiên bản solc; ánh xạ dòng cảnh báo về nút theo phần giao của span; ghi lại hợp đồng làm Slither lỗi và loại khỏi phép so sánh; xuất `prediction-v1`; ghi phiên bản Slither; cung cấp bộ chạy cho D-08 | D-06, G-04, S-03 | `src/sbpvd/eval/slither_baseline.py`; `runs/slither-*/` | Đầu ra qua validator; báo cáo tỷ lệ hợp đồng Slither chạy được; kiểm tra tay 10 cảnh báo thấy ánh xạ đúng nút |

### 6.6. Chặng 5 — Thực nghiệm và phân tích

| Mã | Việc và phạm vi | Cần xong trước | Sản phẩm | Tiêu chí hoàn thành |
| --- | --- | --- | --- | --- |
| E-04 | Thực nghiệm chính theo P-04 mục 6 (mục 4.4 của kế hoạch này): từ vựng từ train của `data-v1`; E4-tune trên lưới đầy đủ (56 lần chạy, hoặc lưới thu gọn có ghi rõ); chọn final theo F1 validation; E4-main với SS-GNN, B2, B3 × seed 0, 1, 2 và B0a, B0b, B1 trên test đã khóa; E4-break; bootstrap ghép cặp; ghi mọi lần chạy vào registry; bảng mức câu lệnh, tập ứng viên, mức hợp đồng (trung bình ± độ lệch chuẩn); một lệnh `run_full` | D-06, G-05, M-04, E-01, E-02, E-03, I-02 | `results/registry.csv`; `results/DONE.json`; `docs/reports/experiments.md` | Mỗi số trong bảng truy được theo chuỗi run_id → cấu hình → checkpoint → dự đoán (`run_full --verify` đạt); registry cho thấy test chỉ chạy với cấu hình đã chốt; chạy lại một cấu hình bất kỳ từ registry ra cùng chỉ số (CPU) hoặc trong dung sai đã ghi (GPU) |
| E-05 | Phân tích lỗi theo `docs/specs/error-analysis-protocol.md`: lấy mẫu cảnh báo nhầm và bỏ sót của SS-GNN và B0 trên test (khoảng 30 mẫu mỗi loại); phân loại nguyên nhân (nhiễu nhãn, thiếu ngữ cảnh giữa các hàm, cấu trúc không hỗ trợ, lỗi ánh xạ, lỗi mô hình); đối chiếu với D-07; tính lại chỉ số trên tập con đã kiểm tra tay; chọn ca minh họa (không chép mã của `sbp_dataset`) | E-04, D-07, D-09 | `docs/reports/error-analysis.md` | Mỗi mẫu có span, nhãn tự động, nhãn chấm tay (nếu có) và nguyên nhân; có bảng tổng hợp theo nguyên nhân; chỉ số trên tập con đã kiểm tra tay được báo cáo riêng |

### 6.7. Chặng 6 — Demo và tái lập

| Mã | Việc và phạm vi | Cần xong trước | Sản phẩm | Tiêu chí hoàn thành |
| --- | --- | --- | --- | --- |
| I-03 | Demo CLI (mục 4.5): tự chọn solc theo `pragma`; dựng đồ thị; dự đoán; in câu lệnh nghi ngờ (hợp đồng, hàm, dòng–cột, đoạn mã, điểm); HTML tĩnh tô sáng dòng; mã lỗi riêng cho từng loại lỗi; 5 mẫu demo kèm đầu ra mong đợi. Bắt đầu với checkpoint mock của I-01, bản cuối dùng checkpoint final của E-04 | M-04, G-04, D-02, I-01, E-04* | `src/sbpvd/demo/`; `demo/samples/`; `demo/expected/`; `docs/demo-guide.md` | Test tự động so đầu ra JSON của 5 mẫu với checkpoint cố định; tệp lỗi trả đúng mã lỗi và thông báo; cài và chạy demo theo hướng dẫn trên bản clone mới thành công |
| I-04 | Tái lập toàn bộ: một lệnh chạy hết pipeline từ manifest đến bảng kết quả; registry ghi run_id, commit, hash cấu hình, hash manifest, hash từ vựng, seed, chỉ số, kiến trúc, đường dẫn và sha256 checkpoint; hướng dẫn lấy checkpoint và dữ liệu đã xử lý; `run_full --reproduce <run_id>` | E-04, I-03 | `python -m sbpvd.scripts.run_full`; `results/registry.csv`; `docs/reproduce.md` | Chạy lại sạch một cấu hình chính trên bản clone mới theo `docs/reproduce.md` ra cùng chỉ số với registry (CPU), hoặc trong dung sai đã ghi (GPU), mà không phải sửa tay bước nào |

### 6.8. Chặng 7 — Báo cáo và thuyết trình

Mỗi phần báo cáo có slide tương ứng. Slide dùng một mẫu thống nhất. Bài thuyết trình là của cả nhóm; kế hoạch không chia phần trình bày.

| Mã | Việc và phạm vi | Cần xong trước | Sản phẩm | Tiêu chí hoàn thành |
| --- | --- | --- | --- | --- |
| R-04 | Phần bối cảnh và bài toán (tiêu chí 1 điểm): hợp đồng thông minh, reentrancy, lý do cần phát hiện ở mức câu lệnh, hai thách thức của bài báo, phát biểu bài toán phân loại nút, đầu vào–đầu ra | P-01 | `report/01-boi-canh.md`; `slides/01-boi-canh.md` | Mỗi khẳng định về bài báo có số trang; không ý ĐX nào được trình bày như TL |
| R-01 | Phần xây dữ liệu dựa trên SBP: phương pháp, kết quả dữ liệu, kiểm định nhãn, hạn chế; sơ đồ pipeline dữ liệu do nhóm vẽ | D-08, D-10, E-02 | `report/02-du-lieu-sbp.md`; `report/diagrams/`; `slides/02-du-lieu-sbp.md` | Có ví dụ mã thật trước và sau khi gỡ SBP; mọi số liệu lấy từ `data-stats.md`, `label-audit.md`; phần hạn chế có ≥3 điểm kèm số liệu |
| R-02 | Phần biểu diễn mã, demo, baseline Slither và phân tích lỗi; sơ đồ "cây AST trong nút CFG" vẽ từ một fixture thật; kịch bản demo trực tiếp và phương án dự phòng (ảnh chụp hoặc bản ghi đầu ra) | G-04, I-03, E-03, E-05 | `report/03-bieu-dien-ma-demo.md`; `slides/03-bieu-dien-ma-demo.md` | Sơ đồ khớp đầu ra G-04 của fixture minh họa; kịch bản demo chạy được theo `demo-guide.md` |
| R-03 | Phần mô hình SS-GNN (ghi rõ TL, ĐX, CXM), thực nghiệm, bảng kết quả; trả lời Q1–Q5 theo luật kết luận đã chốt; X-01 nếu đã chạy; giải thích vì sao không so trực tiếp với số của bài báo; sơ đồ kiến trúc do nhóm vẽ | E-04 | `report/04-mo-hinh-thuc-nghiem.md`; `slides/04-mo-hinh-thuc-nghiem.md` | Mọi số trong bảng truy được về registry; có mục ưu và nhược điểm của phương pháp gắn với kết quả thực nghiệm |
| R-05 | Biên tập báo cáo tổng: ghép các phần bằng `python -m sbpvd.scripts.build_report`; thống nhất thuật ngữ; mở đầu, kết luận; bảng đối chiếu rubric 1-3-5-1 kèm minh chứng; danh mục nguồn; rà nhãn TL/ĐX/CXM; xuất PDF | R-01, R-02, R-03, R-04, E-05 | `report/bao-cao.md` và bản PDF | Mỗi tiêu chí rubric có ≥1 minh chứng dẫn tới tệp hoặc kết quả cụ thể; không mục CXM nào bị trình bày như TL; `build_report --check` không còn chỗ chờ |
| R-06 | Ghép slide và video demo: thứ tự trình bày; ngân hàng ≥15 câu hỏi phản biện, mỗi câu có ý trả lời và nguồn; một video demo chạy với checkpoint final | R-01, R-02, R-03, R-04, I-03 | `slides/`; `docs/qa-bank.md` | Có video demo theo kịch bản ở `slides/README.md` mục 4, quay với checkpoint final hoặc phương án dự phòng; mỗi câu hỏi có ý trả lời và nguồn |

### 6.9. Việc mở rộng (tùy chọn)

Chỉ bắt đầu khi E-04 đã xong. Việc mở rộng không được làm chậm việc cốt lõi: việc cốt lõi nào đang sẵn sàng thì làm trước. Thứ tự ưu tiên, theo giá trị với tiêu chí điểm cộng ("thực nghiệm kịch bản được đề cập trong tài liệu"):

1. X-01, X-07, X-02, X-08;
2. X-03, X-05;
3. X-04, X-06.

**Phạm vi đã chốt:** Danh chọn làm X-01 và X-06 (đã xong), sau đó mở lại phạm vi cho X-05, X-04 và việc mới X-08. X-02, X-03, X-07 không làm. Ba việc mở lại đi theo hai giai đoạn:

- Giai đoạn 1 viết đặc tả: `docs/specs/def-use-spec.md`, `docs/specs/overflow-label-spec.md`, `docs/specs/smartcheck-protocol.md`, cùng bản giải thích cho nhóm `docs/ly-thuyet-mo-rong.md`.
- Giai đoạn 2 viết mã và huấn luyện, chỉ bắt đầu sau khi Danh duyệt đặc tả, theo thứ tự X-08 → X-05 → X-04.

`data-v1`, checkpoint final và các dòng registry đã có giữ nguyên; kết quả của các việc này báo cáo riêng.

| Mã | Việc và phạm vi | Cần xong trước | Sản phẩm | Tiêu chí hoàn thành |
| --- | --- | --- | --- | --- |
| X-01 | So lớp GNN như RQ3 của bài báo [TLT-14, TLT-23]. `rq3-gcn`, `rq3-ggnn`, `rq3-gat`, `rq3-gatv2` là khung B2 (túi token mỗi câu lệnh), chỉ đổi lớp GNN, trên cùng đồ thị và cùng đầu phân loại. So hai cặp: B2 − rq3-\* (chỉ đổi lớp GNN) và SS-GNN − rq3-\* (đổi cả biểu diễn nút lẫn lớp GNN, như bài báo). Lưới thu gọn, 3 seed; chạy bằng `run_full --x01` | E-04 | `configs/model/rq3-*.yaml`; `results/x01/`; mục 8 của `docs/reports/experiments.md` | Cùng split, cùng giao thức seed, chọn ngưỡng, khóa test và bootstrap như E-04; mọi lần chạy có trong registry (`X1-tune`, `X1-main`); không so với số của bài báo |
| X-02 | Tập kiểm thử ngoài có nhãn do con người gán: nhóm reentrancy của SmartBugs-curated (kiểm tra cách chú thích dòng và giấy phép); biên dịch, ánh xạ dòng được chú thích về nút, đánh giá mô hình đã huấn luyện, phân tích chênh lệch so với nhãn SBP | E-04, I-03 | `docs/reports/external-test.md` | Báo cáo tỷ lệ hợp đồng xử lý được; chỉ số báo cáo riêng, có cảnh báo cỡ mẫu nhỏ; không dùng tập này để chỉnh mô hình |
| X-03 | SBP thứ hai cho reentrancy, mẫu checks-effects-interactions: nhận diện hàm cập nhật trạng thái trước lời gọi ra ngoài; đảo thứ tự để tạo biến thể; kiểm chứng biên dịch; đo tác động lên dữ liệu và mô hình | E-04, G-03, D-04 | Mã nhận diện và biến đổi; báo cáo tác động | Có test fixture cho biến đổi; biến thể biên dịch được; so kết quả có và không có dữ liệu X-03 trên cùng tập test |
| X-04 | Loại lỗ hổng thứ hai: tràn số nguyên với SBP SafeMath (solc < 0.8): đổi `a.add(b)` thành `a + b`, gán nhãn câu lệnh, huấn luyện mô hình riêng hoặc đa lớp | E-04, D-05 | `docs/specs/overflow-label-spec.md`; mã gán nhãn mở rộng; bảng kết quả | Đúng 100% trên fixture; chỉ số báo cáo riêng cho loại lỗ hổng mới |
| X-05 | Thêm cạnh phụ thuộc dữ liệu (def-use giữa câu lệnh) như bài báo [TLT-04]. Cần đồ thị giữ được tên biến, tức tăng phiên bản schema (`graph-v2`) và cập nhật mọi module dùng nó; chạy thí nghiệm bỏ bớt | E-04, G-03 | `docs/specs/def-use-spec.md`; mã dựng cạnh; schema mới; bảng ablation | Fixture có cạnh def-use mong đợi; so có và không có cạnh trên cùng tập test |
| X-06 | Giao diện web đơn giản (Streamlit hoặc Gradio) bọc CLI của I-03 | I-03 | `src/sbpvd/demo/webapp.py` | Chạy 5 mẫu demo cho cùng kết quả với CLI |
| X-07 | Thử cách gán nhãn và dựng đồ thị của tác giả [NTC]: thêm nút ảo `v_modifier`, chèn thân modifier quanh thân hàm, gán nhãn `nonReentrant` tại `v_modifier`; huấn luyện lại và so với cách cốt lõi trên cùng nguồn hợp đồng | E-04, G-03, D-10 | Cấu hình đồ thị và nhãn thay thế; bảng so sánh | Fixture có nút `v_modifier` và cạnh mong đợi; cùng giao thức như E-04; nêu rõ hai cách đo trên hai đơn vị nhãn khác nhau, không gộp làm một bảng |
| X-08 | Baseline SmartCheck cho RQ2 [TLT-16]. SmartCheck không có luật reentrancy, nên dùng luật gần nhất `SOLIDITY_UNCHECKED_CALL` (bản mở rộng thêm `SOLIDITY_CALL_WITHOUT_DATA`, `SOLIDITY_SEND`); ánh xạ dòng cảnh báo vào nút như B1; tệp lỗi loại khỏi phép so, báo tỷ lệ chạy được theo phiên bản solc | E-04, E-03 | `docs/specs/smartcheck-protocol.md`; `src/sbpvd/eval/smartcheck_baseline.py`; `results/x08/` | Phiên bản và tệp luật ghim bằng sha256; ánh xạ chốt trước khi chạy; test ánh xạ chạy trên đầu ra ghi sẵn, không cần Docker hay Java; mỗi phương pháp chạy test một lần và có trong registry (`X8-main`); báo cáo không viết "SmartCheck kém về reentrancy"; không so với số của bài báo |

---

## 7. Quy ước kỹ thuật

### 7.1. Cấu trúc thư mục

```text
LTAT_CK61/
├── AGENTS.md, CLAUDE.md       quy trình cho AI agent
├── docs/                      đề bài (Project.md), bản in bài báo, tổng quan đề tài, tom-tat-viec/
├── plan/                      kế hoạch này, trạng thái, báo cáo từng việc (bao-cao-viec/), bàn giao
├── prompt/                    prompt giao việc cho AI agent
├── run-full.ps1, run-full.sh  một lệnh chạy toàn bộ thực nghiệm
└── implement/
    ├── configs/               data, graph, split, solc .yaml; data-v1.lock.json; model/*.yaml (kể cả rq3-*, legacy/)
    ├── schemas/               sample, graph, prediction, metrics .schema.json
    ├── src/sbpvd/
    │   ├── solidity/          compile, ast_loader, srcmap
    │   ├── data/              collect, survey, sbp_detect, sbp_strip, calls, label, validate, dedup_split, audit, author_dataset, stats
    │   ├── graph/             statements, tree, cfg, cfg_crosscheck, export, mock, validate, diagram
    │   ├── features/          vocab, tensorize, stmt_types
    │   ├── models/            treelstm, ssgnn
    │   ├── train/             train, packed, predict
    │   ├── eval/              metrics, heuristic_baseline, slither_baseline, graph_source, aggregate, analysis, error_analysis, registry, validate
    │   ├── demo/              pipeline, render, expected
    │   └── scripts/           smoke_mock, smoke_real, run_full, build_report
    ├── tests/                 test theo module; fixtures/sbp, fixtures/graph
    ├── demo/                  samples/, expected/
    ├── docs/                  specs/, reports/, evidence-log.md, reproduce.md, demo-guide.md, qa-bank.md
    ├── report/, slides/       các phần báo cáo (ghép thành bao-cao.md) và slide
    ├── results/               registry.csv (có trong Git), bảng, kết quả kiểm tra
    ├── data/                  không đưa lên Git
    └── runs/                  không đưa lên Git
```

Mọi lệnh chạy có dạng `python -m sbpvd...`, để chạy giống nhau trên Windows và Linux.

### 7.2. Công nghệ [ĐX]

Đây là lựa chọn của dự án, không phải công nghệ của tác giả. Tác giả dùng PyTorch và DGL [TLT-17]; mã BSP_SC dùng thêm solc-typed-ast, Slither với solc-select, NetworkX, InferCode [NTC]. Dự án chỉ dùng Python và PyG, chức năng tương đương.

| Thành phần | Lựa chọn | Lý do | Tái sử dụng hay tự viết |
| --- | --- | --- | --- |
| Biên dịch và AST | solc (standard JSON, AST compact) qua `py-solc-x` | Nguồn AST chính thức, có `src` để ánh xạ vị trí; quản lý nhiều phiên bản trong Python | Tái sử dụng trình biên dịch; tự viết lớp nạp AST, chuẩn hóa, ánh xạ vị trí |
| CFG cấp câu lệnh | Tự viết trên AST solc; Slither chỉ để đối chiếu | Cần đúng định nghĩa nút của P-03, khác nút CFG của Slither | Tự viết |
| Nhận diện, gỡ SBP, gán nhãn | Python trên AST solc | Không có công cụ sẵn | Tự viết |
| GNN | PyTorch + PyTorch Geometric | Có sẵn GCN, GAT, GATv2, GatedGraphConv (X-01) và batching đồ thị | Tái sử dụng lớp GNN; tự viết lớp attention theo loại câu lệnh |
| Tree-LSTM | Child-sum theo tầng | PyG không có lớp chuẩn; tự viết giúp giải thích được phương pháp | Tự viết |
| Baseline tĩnh | Slither 0.11.6 | Là đối chứng của bài báo ở RQ2 [TLT-16]; chạy được bằng Python | Tái sử dụng; tự viết phần ánh xạ về nút |
| Chỉ số, lọc trùng | scikit-learn; MinHash | Ổn định | Tái sử dụng chỉ số; tự viết MinHash |
| Kiểm thử, cấu hình | pytest; YAML | Đơn giản | Tái sử dụng |
| Demo | CLI và HTML tĩnh | Đủ chứng minh kết quả, không cần máy chủ | Tự viết |

### 7.3. Định dạng dữ liệu

Định nghĩa chính thức nằm ở `implement/schemas/*.schema.json`. Đổi schema thì phải tăng phiên bản (ví dụ `graph-v2`), cập nhật validator và mọi module dùng schema đó.

| Schema | Mỗi bản ghi là | Tạo ở | Dùng ở |
| --- | --- | --- | --- |
| `sample-v1` | Một hàm trong một biến thể: nguồn, sha256, `variant` (`stripped` hoặc `original_unguarded`), SBP đã gỡ, `neutral_source`, phiên bản solc, nhãn từng câu lệnh kèm `call_kind` | D-05 | G-04, D-06, E-02 |
| `graph-v1` | Đồ thị của một hàm: nút (loại, ảo hay không, `src`, span, nhãn, cây AST con, `call_kind`, `writes_state`), cạnh có loại, cấu trúc không hỗ trợ | G-04 | G-05, D-06, E-02, E-03, I-03 |
| `prediction-v1` | Một nút không ảo: run_id, graph_id, node_id, span, điểm, nhãn dự đoán | M-04, E-02, E-03 | E-01, E-05, I-03 |
| `metrics-v1` | Chỉ số của một lần chạy trên một tập, ở mức câu lệnh, tập ứng viên và mức hợp đồng | E-01 | E-04, báo cáo |
| `tensor-v2`, `packed-v2` (nội bộ) | Đồ thị đã tensor hóa, có loại câu lệnh và nút ảo | G-05, `train/packed.py` | M-03, M-04 |

### 7.4. Bàn giao giữa các việc

| Đầu ra | Việc tạo | Việc dùng | Điều kiện bàn giao |
| --- | --- | --- | --- |
| Fixture SBP, đặc tả nhãn | P-02 | G-02, G-04, D-07 | Fixture biên dịch được, có nhãn mong đợi |
| Fixture đồ thị, đặc tả đồ thị | P-03 | S-02, G-05, D-05 | Fixture có nút, cạnh, span mong đợi |
| `compile_file()` và AST đã biên dịch | D-02 | G-01…G-04, I-03, D-03, D-04 | Test fixture 0.4.x và 0.8.x đạt |
| API AST, `srcmap`, `enclosing_statement` | G-01, G-02 | D-03, D-05, D-06 | Test fixture đạt |
| `samples` | D-05 | G-04, D-06, E-02 | 100% qua validator |
| `graphs` | G-04 | D-06, G-05, E-04, E-02, E-03 | 100% qua validator, tổng nhãn khớp |
| Split manifest `data-v1` | D-06 | Mọi việc dùng dữ liệu | Kiểm tra rò rỉ đạt, đã gắn tag |
| Kiểm kê dữ liệu của tác giả | D-10 | R-01, R-05, X-07 | Báo cáo sinh từ script, nêu giới hạn so sánh |
| Mẫu kiểm định nhãn và kết quả | D-07, D-09 | D-08, E-05 | Kappa và tỷ lệ đúng đã tính |
| Checkpoint, dự đoán | M-03, M-04, E-04 | E-01, E-05, I-03 | Lưu → nạp → dự đoán giống hệt |
| Dự đoán baseline | E-02, E-03 | E-04 | Qua validator |
| `metrics.json`, bảng chỉ số | E-01, E-04 | Mọi phần báo cáo | Truy được về registry |

### 7.5. Các kiểm tra quan trọng

| Nhóm | Kiểm tra | Việc |
| --- | --- | --- |
| Dữ liệu | Mọi biến thể biên dịch được; AST trước/sau chỉ khác phần SBP đã xóa; không hàm neutral nào có nhãn 1; mỗi nhãn 1 rơi vào đúng một nút; không `group_id` hay hash hàm nào nằm ở hai tập; từ vựng chỉ dựng từ train (có assert); báo cáo tỷ lệ lớp | D-04, D-05, G-04, D-06, G-05 |
| Ánh xạ vị trí | Đoạn mã trích theo span trùng văn bản mong đợi với câu lệnh nhiều dòng, chú thích Unicode (offset của solc tính theo byte), CRLF, tab; nút điều khiển chỉ hiển thị phần đầu | G-01, G-02, I-03 |
| Đồ thị | Cạnh khớp fixture; ENTRY đến được mọi nút không ảo trừ mã chết đã đánh dấu; EXIT đến được; không chỉ số nút sai | G-03, S-02 |
| Mô hình | Tree-LSTM theo tầng trùng bản đệ quy; attention theo loại câu lệnh khớp tính tay; học thuộc được batch nhỏ; lưu → nạp → dự đoán giống hệt; báo lỗi khi từ vựng không khớp; gradient tất định trên CPU | M-01, M-02, M-03 |
| Đánh giá | Chỉ số khớp ví dụ tính tay; ngưỡng chỉ chọn trên validation; test chỉ chạy với cấu hình đã chốt; không báo cáo accuracy đơn lẻ | E-01, E-04 |
| Demo | Đầu ra 5 mẫu khớp JSON mong đợi; mã lỗi đúng cho tệp lỗi; chạy được trên bản clone mới | I-03 |

### 7.6. Cấu hình, seed, checkpoint và kết quả

- Mọi tham số nằm trong `configs/*.yaml`. Mỗi lần chạy lưu bản cấu hình đã hợp nhất vào `runs/<run_id>/`.
- `run_id = <tên thí nghiệm>-<8 ký tự đầu hash cấu hình>-s<seed>`, để chạy lại cùng cấu hình thì sinh cùng tên.
- Thư mục `runs/<run_id>/` chứa cấu hình, log huấn luyện, `state.pt` (để chạy tiếp), `checkpoint.pt`, `predictions.jsonl`, `metrics.json`.
- `results/registry.csv` (có trong Git) ghi: run_id, commit, hash cấu hình, hash manifest, hash từ vựng, seed, split, chỉ số chính, kiến trúc, đường dẫn và sha256 checkpoint. Không sửa tay.
- Lần chạy chính thức xong khi có `results/DONE.json`; `run_full --verify` đối chiếu từng dòng registry với tệp thật.
- Dữ liệu đóng băng bằng tag Git `data-v1` và `configs/data-v1.lock.json`. Checkpoint và dữ liệu đã xử lý lưu ngoài Git; `docs/reproduce.md` ghi nơi lưu và sha256.
- Khóa phiên bản môi trường: tệp khóa thư viện Python, danh sách phiên bản solc, phiên bản Slither.

### 7.7. Cách làm việc

- Mỗi việc một nhánh `task/<MÃ>-<mô-tả>`. Sửa lỗi một việc đã xong thì dùng nhánh `fix/<MÃ>-<mô-tả>`.
- Xong một việc thì làm đủ các bước ở `AGENTS.md` mục 2: tự kiểm tra theo tiêu chí, viết báo cáo kỹ thuật, viết bản tóm tắt cho nhóm, cập nhật trạng thái, gộp vào `main`.
- Thay đổi phạm vi so với kế hoạch thì ghi vào mục 5 của báo cáo việc, gắn nhãn ĐX hoặc CXM.
- Lỗi phát hiện khi ghép module thì sửa trong module bị lỗi, trên nhánh `fix/`, và ghi vào nhật ký.
- Ghi nguồn rõ ràng trong đặc tả và báo cáo bằng các nhãn TL, NTC, ĐX, CXM.
- Không đưa lên Git: `implement/data/`, `implement/runs/`, checkpoint, `results/vocab.json`, mã của `sbp_dataset`, toàn văn bài báo, thông tin cá nhân.

---

## 8. Sản phẩm cuối và đối chiếu rubric

### 8.1. Sản phẩm nộp

1. Mã nguồn `src/sbpvd/`, bộ test, hướng dẫn cài đặt.
2. Script sinh lại dữ liệu `data-v1` từ manifest, kèm báo cáo dữ liệu và báo cáo kiểm định nhãn.
3. Checkpoint chính, registry, báo cáo thực nghiệm, báo cáo phân tích lỗi.
4. Demo CLI, 5 mẫu demo, `docs/demo-guide.md`, `docs/reproduce.md`.
5. Báo cáo tổng (Markdown và PDF), slide, ngân hàng câu hỏi.
6. Sổ căn cứ `docs/evidence-log.md`.

### 8.2. Đối chiếu với tiêu chí chấm (`docs/Project.md`)

| Tiêu chí | Điểm | Minh chứng | Việc liên quan | Mức đáp ứng của phần cốt lõi |
| --- | --- | --- | --- | --- |
| Hiểu ngữ cảnh, vai trò, vấn đề của bài toán; kỹ năng thuyết trình | 1 | Phần bối cảnh trong báo cáo và slide; video demo | R-04, R-06, P-01 | Đáp ứng đầy đủ |
| Nắm bắt và giải thích phương pháp, kỹ thuật | 3 | Ba phần phương pháp ứng với ba trụ cột của bài báo (SBP, đồ thị mã, SS-GNN); sơ đồ do nhóm vẽ; công thức có trang của toàn văn | P-02, P-03, P-04, R-01, R-02, R-03 | Đáp ứng; chỗ nào nhóm tự thiết kế thì ghi ĐX |
| Hiện thực và demo; biện luận ưu, nhược điểm | 5 | Pipeline chạy được từ `.sol` đến câu lệnh nghi ngờ; bảng thực nghiệm có baseline và ablation; kiểm định nhãn; phân tích lỗi; hạn chế | D-01…D-10, G-01…G-05, M-01…M-04, E-01…E-05, I-01…I-04 | Đáp ứng nhánh "không có mã nguồn công khai" |
| Điểm cộng xuất sắc: hiện thực phương pháp và thực nghiệm kịch bản được đề cập trong tài liệu | 1 | Mô hình theo đúng công thức của toàn văn; X-01 là kịch bản RQ3 của bài báo; RQ2 (mức câu lệnh, so với Slither) có trong E-04; đánh giá mức hợp đồng có trong E-04; X-07, X-02 bổ sung | E-04, X-01, X-07, X-02 | **Một phần.** Chỉ có reentrancy, trong khi bài báo xét 7 loại lỗ hổng; không cài lại các baseline học sâu của RQ1 và Smartcheck. Vì vậy chỉ thực nghiệm được kịch bản *tương tự* trên phạm vi rút gọn |

### 8.3. Nghiệm thu chung

- [ ] Một lệnh chạy được từ `.sol` đến danh sách câu lệnh nghi ngờ, trên bản clone mới (I-03).
- [ ] Bảng kết quả có SS-GNN, B2, B3, B0a, B0b, B1, đủ mức câu lệnh, tập ứng viên và mức hợp đồng; mọi số truy được về registry (E-04).
- [ ] Có câu trả lời cho Q1–Q5 theo luật kết luận đã chốt trước khi chạy (R-03).
- [ ] Có báo cáo kiểm định nhãn với tỷ lệ đúng và kappa (D-07).
- [ ] Mọi chỗ trình bày phương pháp đều có nhãn TL (kèm trang), ĐX hoặc CXM (R-05).
- [ ] Bản clone mới chạy lại sạch một cấu hình chính ra đúng chỉ số (I-04).
- [ ] Diễn tập trọn bài, có demo (R-06).

---

## 9. Rủi ro và phương án thay thế

| Mã | Rủi ro | Dấu hiệu | Phương án | Giới hạn so với mục tiêu |
| --- | --- | --- | --- | --- |
| R1 | Không đủ hàm có SBP reentrancy | Khảo sát D-01 hoặc kết quả D-03 dưới ngưỡng của P-02 | Dùng thêm hàm có `nonReentrant` trong `sbp_dataset`; bổ sung nguồn có nhiều hợp đồng hiện đại; ưu tiên R1b; đưa X-03 (checks-effects-interactions) vào cốt lõi | Dữ liệu ít đa dạng; kết quả kém ổn định giữa các seed |
| R2 | Biên dịch nhiều phiên bản solc thất bại nhiều | Tỷ lệ biên dịch thấp trong `compile-stats.md` | Thu hẹp khoảng phiên bản; thử `solc-typed-ast` hoặc `crytic-compile` | Mất phần hợp đồng cũ; X-02 có thể không làm được |
| R3 | CFG sai hoặc chưa phủ hết cấu trúc | Test G-03 không đạt; đối chiếu Slither có khác biệt không giải thích được | Dùng CFG của Slither rồi ánh xạ nút về câu lệnh theo `src` (gần cách tác giả làm [TLT-04]); hoặc chỉ dùng cạnh tuần tự và rẽ nhánh đơn giản | Định nghĩa đồ thị khác đặc tả; phải nêu trong phần hạn chế |
| R4 | Nhãn nhiễu: neutral thực ra có lỗ hổng, nhãn 1 không khai thác được | Tỷ lệ đúng thấp ở D-07; D-08 thấy nhiều neutral cùng dạng với nhãn 1 | Báo cáo chỉ số trên tập con đã chấm tay (E5-audit, Q5); phân tích theo `call_kind`, `neutral_source`; nếu cần thì siết luật (chỉ gán 1 khi có ghi trạng thái sau lời gọi) và tạo `data-v2` | Mô hình học theo nhãn yếu, không phải nhãn đã kiểm chứng |
| R5 | Mô hình học lối tắt ("mọi lời gọi ra ngoài đều là lỗi") | SS-GNN xấp xỉ B0a; F1 trên tập ứng viên thấp | Báo cáo trung thực; phân tích theo `call_kind` và `neutral_source`; kiểm tra chuẩn hóa token | Không chứng minh được lợi ích của học sâu trên dữ liệu này |
| R6 | Mô hình không hội tụ hoặc quá chậm | Không học thuộc được batch nhỏ; `--check` ước tính quá dài | Giới hạn kích thước cây; dùng lưới thu gọn; chạy trên GPU | Lệch cấu hình bài báo thì phải ghi rõ |
| R7 | Rò rỉ dữ liệu giữa các tập | Kiểm tra gần trùng chéo tập vượt ngưỡng; kết quả test cao bất thường so với validation | Gom nhóm chặt hơn, chia lại, gắn `data-v2` | Dữ liệu train ít hơn |
| R8 | Thiếu tài nguyên tính toán | Ước tính của `--check` vượt khả năng máy | Lưới thu gọn; chạy trên GPU; thuê máy theo `ban-giao-tam-dung.md` mục 2 | Độ tin cậy thấp hơn; phải ghi lưới và số seed thực tế |
| R9 | Hiểu sai chỗ bài báo không nói rõ (đơn vị lô, số lớp, lr, câu lệnh nhận nhãn) | Kết quả lệch xa kỳ vọng; đọc lại toàn văn thấy khác | Giữ nhãn ĐX/CXM ở mọi chỗ; ghi khác biệt ở sổ căn cứ mục 14; chọn trên validation thay vì đoán | Không tuyên bố là tái hiện bài báo |
| R10 | Slither không chạy được hoặc khó ánh xạ kết quả | Tỷ lệ hợp đồng Slither chạy được thấp | So trên tập con Slither chạy được, nêu độ phủ | So sánh với baseline tĩnh chỉ có giá trị trên tập con |
| R11 | Dữ liệu của tác giả không dùng được (liên kết bị gỡ, định dạng khác, không giấy phép) | D-10 không tải hoặc không đọc được | Dùng nguồn khác ở D-01; chỉ trích dẫn, không phát hành lại | Mất khả năng đối chiếu với nhãn của tác giả |
| R12 | Một việc bị chặn vì việc phía trước chưa xong | Việc phụ thuộc chưa đạt tiêu chí | Làm tiếp trên fixture hoặc mock theo schema (mục 5.2); bàn giao trước phần API cần thiết | Phải chạy lại trên dữ liệu thật khi bàn giao xong |
| R13 | Huấn luyện dài bị ngắt giữa chừng | Máy tắt, mất điện, quá nhiệt | Chạy lại đúng lệnh cũ; `run_full` chạy tiếp từ `state.pt` và ra kết quả như không ngắt; không đổi lưới hay thiết bị giữa chừng | Không có, nếu giữ nguyên lệnh |

---

## 10. Những chỗ dễ sai

- Nhãn **neutral không có nghĩa là an toàn**. Nhãn 1 cũng **không có nghĩa là chắc chắn khai thác được**. Phải nói rõ trong báo cáo.
- **Không so** kết quả của dự án với số của bài báo. Bài báo khác dữ liệu, khác nhãn và xét 7 loại lỗ hổng. Số 91,40% / 89,77% trong bản in là kết quả cấp hợp đồng.
- Vị trí trong AST của solc tính theo **byte**, không theo ký tự. Tệp trên Windows thường dùng xuống dòng CRLF.
- **Không dùng lại** hàm `calculate_metrics()` trong repo BSP_SC: nó đếm nhầm FP và FN.
- Đồ thị **không chứa modifier**, nên hàm có `nonReentrant` và hàm đã gỡ khóa cho **cùng một đồ thị**. Tác giả làm khác (nút ảo `v_modifier`); X-07 thử cách đó.
- Tác giả đặt nhãn reentrancy ở nút `v_modifier`, còn dự án đặt ở câu lệnh gọi ra ngoài. D-10 đo mức khác nhau giữa hai cách.
- Mọi số đo thời gian, bộ nhớ ghi trước khi đổi sang `arch: paper` là của kiến trúc cũ. Muốn ước tính thì chạy lại `--check`.
- Không tính chỉ số nào trên tập test ngoài lần chạy chính thức. Không sửa tay `results/registry.csv` hay `configs/experiments/`.

---

## 11. Hiện trạng và việc còn lại

Trạng thái chi tiết của từng việc ở [trang-thai-cong-viec.md](trang-thai-cong-viec.md). Cách chạy ở [ban-giao-tam-dung.md](ban-giao-tam-dung.md) và `implement/docs/reproduce.md`.

- **Đã xong:** mọi việc cốt lõi không cần kết quả huấn luyện.
  - Dữ liệu `data-v1` đã đóng băng: 21.479 hợp đồng, 130.520 hàm (train 104.283, validation 13.100, test 13.137), 967.610 câu lệnh, trong đó 7.208 câu lệnh nhãn 1 (0,74%).
  - Kiểm định nhãn: κ = 0,922 giữa hai lượt chấm. Ở tầng nhãn 1, chỉ 2/75 câu lệnh là lỗ hổng khai thác được. Ở tầng neutral, 73/75 câu lệnh đúng nhãn.
- **Đang làm:** E-04. Mã mô hình theo toàn văn đã xong. Còn lần chạy chính thức `.\run-full.ps1 -Grid full`; lệnh này chạy tiếp được sau khi bị ngắt.
- **Còn lại, theo thứ tự:**
  1. E-04 xong;
  2. E-05, R-03, I-04, và chốt demo I-03 với checkpoint final;
  3. R-02;
  4. R-06 (video demo) và R-05 (báo cáo tổng, PDF).

  Sau E-04, phiên AI agent theo `prompt/prompt-sau-train.md` làm phần lớn các bước này.
- **Mở rộng, ưu tiên đầu:** X-01. Chạy bằng `.\run-full.ps1 -X01 -Grid reduced`; lệnh chỉ chạy được sau khi có `results/DONE.json` của E-04.
