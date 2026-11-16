# Sổ căn cứ (P-01)

| | |
| --- | --- |
| Mã việc | P-01 |
| Người chính / review | A / C |
| Trạng thái sổ | Bản nháp. Còn chờ ý kiến giảng viên (mục 8), đặc tả P-03, P-04 (mục 7) và kết quả xin toàn văn (mục 9) |
| Lần kiểm tra nguồn gần nhất | 16/11/2026 |

Sổ này là **nơi duy nhất** ghi mọi thông tin về bài báo mà đặc tả, báo cáo và slide dùng tới. Khi viết một khẳng định về bài báo, ghi mã căn cứ (ví dụ `TL-07`) hoặc trích trang/URL trực tiếp. Nếu chưa có căn cứ, thêm dòng mới vào sổ trước.

## 1. Quy ước

| Nhãn | Nghĩa | Yêu cầu |
| --- | --- | --- |
| **TL** | Theo tài liệu bài báo | Ghi số trang của tệp PDF trong `docs/` (bản in 8 trang) và đoạn trích nguyên văn |
| **NTC** | Nguồn thứ cấp, hoặc mã/dữ liệu công khai của nhóm tác giả | Ghi URL, ngày kiểm tra và cách kiểm tra (đọc trực tiếp hay chép lại từ nguồn khác) |
| **ĐX** | Nhóm đề xuất | Ghi việc nào quyết định (P-02, P-03, …) |
| **CXM** | Cần xác minh | Ghi người theo dõi và việc bị ảnh hưởng (mục 10) |

**Không mô tả nội dung Fig. 11 hay Table 4.** Bản PDF chỉ nhắc tới tên của chúng (trang 5), không có hình hay bảng.

## 2. Danh mục nguồn

| Mã | Nguồn | Loại | Ghi chú |
| --- | --- | --- | --- |
| S1 | `docs/Fine-grained … - Science.pdf` | Bài báo | Bản in trang tóm tắt ScienceDirect (`/abs/pii/S016412122300314X`), 8 trang, không phải toàn văn. Có: Highlights, Abstract, Introduction, đoạn đầu của các mục, một phần danh mục tham khảo. Không có hình hay bảng. |
| S2 | `docs/Fine-grained … - Science.md` | Bản chuyển chữ của S1 | Tiêu đề bị vỡ; các đoạn Method, Results, Conclusion, Introduction bị dồn vào một ô bảng. Chỉ dùng để tra chữ; khi lệch thì theo S1. |
| S3 | `docs/Project.md` | Yêu cầu đồ án | Căn cứ duy nhất cho rubric 1-3-5-1 |
| S4 | `docs/tong-quan-de-tai-smart-contract-vulnerability-detection.md` | Tổng quan của nhóm | Mục 1–7 tóm tắt S1. Mục 8 là ĐX. Mục 9 là danh sách CXM ban đầu. |
| S5 | <https://github.com/smartcontract-detect-yzu/sbp_dataset> | Dữ liệu của nhóm tác giả | Không có tệp giấy phép (GitHub API: `license: null`, kiểm tra 16/11/2026) |
| S6 | <https://github.com/smartcontract-detect-yzu/BSP_SC> | Mã của nhóm tác giả | Mô tả repo "work3"; `license: null` |
| S7 | [Semantic Scholar API](https://api.semanticscholar.org/graph/v1/paper/DOI:10.1016/j.jss.2023.111919?fields=title,isOpenAccess,openAccessPdf) | Siêu dữ liệu | — |
| S8 | [OpenAlex](https://api.openalex.org/works/doi:10.1016/j.jss.2023.111919) | Siêu dữ liệu | — |
| S9 | [Crossref](https://api.crossref.org/works/10.1016/j.jss.2023.111919) | Siêu dữ liệu | — |
| S10 | Ressi và cộng sự, [arXiv 2407.18639](https://arxiv.org/abs/2407.18639) | Nguồn thứ cấp | Bảng tổng hợp các phương pháp |
| S11 | Zhu và cộng sự, [arXiv 2504.17977](https://arxiv.org/abs/2504.17977) | Nguồn thứ cấp | Khảo sát bộ dữ liệu lỗi |
| S12 | [defect-datasets.github.io](https://defect-datasets.github.io/) | Danh mục bộ dữ liệu | — |

Thông tin thư mục **[TL, trang 1]**:
- Cai J., Li B., Zhang T., Zhang J., Sun X. *Fine-grained smart contract vulnerability detection by heterogeneous code feature learning and automated dataset construction*.
- *Journal of Systems and Software*, tập 209, tháng 3/2024, bài 111919.
- DOI [10.1016/j.jss.2023.111919](https://doi.org/10.1016/j.jss.2023.111919).

## 3. Căn cứ theo bài báo [TL]

Số trang lấy từ văn bản tách trực tiếp khỏi S1 (pypdf, từng trang), ngày 16/11/2026. Đoạn trích giữ nguyên tiếng Anh.

| Mã | Khẳng định | Trang | Trích nguyên văn (rút gọn) | Dùng ở |
| --- | --- | --- | --- | --- |
| TL-01 | Đồ thị mã gộp cây AST con vào các nút CFG | 1 | "We propose a code graph that merges AST subtrees into CFG nodes for heterogeneous code feature representation." | P-03, R-02 |
| TL-02 | Highlights ghi thành phần mô hình là "tree-L cell" (bị cắt ngay trong PDF) | 1 | "combines GNN with the tree-L cell" | Dùng TL-05 thay thế |
| TL-03 | Ý tưởng xây dữ liệu: gỡ SBP để khôi phục dạng mã dễ bị tấn công, rồi gán nhãn | 2 | "we locate and strip security best practices from the smart contract code to recover its original vulnerable code form and perform sample labeling" | P-02, R-01, R-04 |
| TL-04 | Nút của đồ thị là cây AST con của từng câu lệnh | 2 | "a code graph whose nodes are each statement's AST subtree" | P-03 |
| TL-05 | SS-GNN tăng cường GNN bằng child-sum tree-LSTM cell | 2, 3 | Trang 2: "enhances the graph neural network by a child-sum tree-LSTM cell"; trang 3: "incorporates an additional child-sum tree-LSTM cell (Tai et al., 2015)" | P-04, M-01, M-02 |
| TL-06 | Tree-LSTM học cú pháp **trước** khi truyền thông điệp giữa các nút kề | 3 | "to capture syntax features from the tree structure before performing message passing between adjacent nodes" | P-04, M-02 |
| TL-07 | Đối chứng: 3 phương pháp học sâu chỉ hỗ trợ cấp hợp đồng và 2 phương pháp phân tích tĩnh hỗ trợ mức chi tiết; kết quả tốt hơn ở cả hai mức | 2 | "three state-of-the-art deep learning-based approaches that only support contract-level … two popular static analysis-based approaches that support fine detection granularity … outperforms the baselines at both coarse and fine granularities" | P-04, E-03, R-03 |
| TL-08 | Hai thách thức: thiếu dữ liệu có nhãn mức câu lệnh; bỏ qua tính dị thể giữa cú pháp (cây) và ngữ nghĩa (đồ thị) | 3 | "Challenge 1: Lacking the Dataset with Sufficient Statement-Level Labels …"; "Challenge 2: Neglecting the heterogeneity between code syntax and semantic features …" | R-04 |
| TL-09 | Hạn chế của 3 cách làm dữ liệu hiện có: gán nhãn tay, gán nhãn bằng công cụ, chèn lỗ hổng | 3 | "manual-based labeling …, existing detection tools-based labeling …, and vulnerability injection … have limitations" | R-04, R-01 |
| TL-10 | Câu lệnh được SBP bảo vệ gán nhãn vulnerable; đoạn mã không có SBP gán nhãn neutral | 3 | "label them as vulnerable. In contrast, code fragments without any security best practices applied will be labeled as neutral." | P-02 |
| TL-11 | CFG là ví dụ của quan hệ ngữ nghĩa giữa các câu lệnh | 3 | "semantic features are embodied inside the relations between statements and represented as a graph structure, such as the control flow graph (CFG)" | P-03 |
| TL-12 | Phát hiện mức chi tiết được mô hình hóa thành bài toán phân loại nút | 4 | "we formulate the fine-grained smart contract vulnerability detection as the node classification task" | P-04, M-02 |
| TL-13 | Quy mô dữ liệu: 21.183 dòng câu lệnh vulnerable và 103.585 dòng câu lệnh neutral | 4 | "21,183 lines of vulnerable statements and 103,585 lines of neutral statements" | D-08 (chỉ so sánh mô tả); xem CXM-10 |
| TL-14 | Baseline: Zhuang 2020, Wu 2021, Zhang 2022a (học sâu); Tikhomirov 2018, Feist 2019 (phân tích tĩnh) | 4 | "three state-of-the-art learning-based detection approaches (Zhuang et al., 2020, Wu et al., 2021, Zhang et al., 2022a) and two static analysis-based detection approaches (Tikhomirov et al., 2018, Feist et al., 2019)" | P-04, E-03; xem CXM-08 |
| TL-15 | So sánh SS-GNN với 4 mô hình GNN phổ biến (Li 2015, Kipf & Welling 2016, Veličković 2017, Brody 2021) | 4 | "four widely used GNN models (Li et al., 2015, Kipf and Welling, 2016, Veličković et al., 2017, Brody et al., 2021)" (chữ "Veličković" bị tách rời dấu trong PDF) | P-04, X-01; xem CXM-09 |
| TL-16 | Bài báo nói đã đánh giá ở cả mức câu lệnh và mức hợp đồng | 4 | "effectively detect vulnerabilities … at both statement and contract levels" | P-04 |
| TL-17 | Bố cục bài: mục 2 bối cảnh SBP; 3 xây dữ liệu; 4 phương pháp; 5 thiết lập; 6 kết quả; 7 thảo luận và mối đe dọa tính hợp lệ; 8 liên quan; 9 kết luận | 4 | "In Section 3, we explain the details of the dataset construction approach. …" | Mục 11 của sổ |
| TL-18 | Đồ thị mã được dựng cho **từng hàm**; mô hình dự đoán từng nút; có pha huấn luyện và pha phát hiện; khung phương pháp ở Fig. 11 | 5 | "construct code graph representations for each function … predictions for each node … two phases: the training phase and the detection phase" | P-03, M-04, I-03 |
| TL-19 | Phần lớn phương pháp học sâu trước đây chỉ đánh giá trên reentrancy | 5 | "most existing learning-based approaches only evaluate their performance in reentrancy vulnerability detection tasks" | Lý do chọn reentrancy (R-04) |
| TL-20 | Table 4, reentrancy **cấp hợp đồng**: Recall 89,77% (hơn SOTA 23,80%), Precision 91,40% (hơn SOTA 31,34%); giá trị F1 bị cắt | 5 | "our approach achieves a recall of 89.77%, improving the state-of-the-art by 23.80%, and a precision of 91.40%, improving the state-of-the-art by 31.34%. To the F1, ours achieves …" | Chỉ làm bối cảnh trong R-03. **Không** dùng làm mục tiêu. |
| TL-21 | Danh mục tham khảo có InferCode (Bui và cộng sự) | 6 | "Infercode: Self-supervised learning of code representations by predicting subtrees" | P-04; xem CXM-14 |
| TL-22 | Danh mục tham khảo có ConsenSys Mythril (2021), ConsenSys Solc-typed-ast (2022), Durieux và cộng sự (2020) | 7 | "ConsenSys Mythril (2021) ConsenSys Solc-typed-ast (2022) … Durieux, Thomas, …, 2020. Empirical review of automated analysis tools" | E.2 của kế hoạch, X-02 |
| TL-23 | Trang có nút "Access through your organization": có thể lấy toàn văn qua thư viện trường | 4 | "Check access to the full text by signing in through your organization." | Mục 9 |

## 4. Căn cứ từ nguồn thứ cấp và dữ liệu, mã của tác giả [NTC]

| Mã | Khẳng định | Nguồn | Cách kiểm tra | Dùng ở |
| --- | --- | --- | --- | --- |
| NTC-01 | Toàn văn không có bản mở: Semantic Scholar `isOpenAccess: false`; OpenAlex `is_oa: false`, `oa_status: closed`, `any_repository_has_fulltext: false` | S7, S8 | Gọi API trực tiếp ngày 16/11/2026 | Mục 9 |
| NTC-02 | `sbp_dataset` chỉ có `README.md` và `example/`. README chỉ có một liên kết Google Drive tới bộ dữ liệu. Không có tệp giấy phép. | S5 | GitHub API `contents/` và `README.md`, 16/11/2026 | D-01, D-10 |
| NTC-03 | Tên tệp nén `sbp_dataset_src_6K.tar.gz`, khoảng 92 MB | S5 (Google Drive) | Chép từ mục A.6 của kế hoạch, **chưa kiểm tra lại** | D-01; xem CXM-12 |
| NTC-04 | Mẫu `example/…/GreenVesting-release-1450` có 16 nút: 14 câu lệnh, `ENTRY_POINT`, `v_modifier`; 7 nút mang nhãn 1. Nhãn `nonReentrant` nằm ở `v_modifier`. | S5 `statement_ast_infos.json` | Tải và đọc trực tiếp, 16/11/2026 (P-02) | P-02 mục 10, D-10, X-07 |
| NTC-05 | `sbp_info.json` của mẫu trên liệt kê các SBP `onlyOwner`, `nonReentrant`, `SafeMath` (`add`/`mul`/`sub`), `SafeERC20.safeTransfer` (nhãn "low-level call"). Mỗi SBP gắn với một `expr_id`. | S5 `sbp_info.json` | Tải và đọc trực tiếp, 16/11/2026 (P-02) | P-02 mục 10 |
| NTC-06 | BSP_SC gồm: dựng AST bằng solc-typed-ast, CFG bằng Slither, nhận diện và gỡ SBP, Tree-LSTM child-sum (DGL). Không có phần GNN trên CFG; thiếu các module được import nên không chạy nguyên trạng. | S6 | Chép từ mục A.6 của kế hoạch. Ngày 16/11/2026 chỉ kiểm tra lại siêu dữ liệu repo: tồn tại, mô tả "work3", cập nhật lần cuối 23/09/2022. | P-03, P-04 |
| NTC-07 | Tham số Tree-LSTM trong BSP_SC: x = 100, h = 150, Adam lr 0,01; chia dữ liệu 80/10/10 theo thứ tự, không xáo | S6 | Chép từ mục A.6 của kế hoạch, **chưa kiểm tra lại** | P-04 |
| NTC-08 | `calculate_metrics()` trong `statement_encoder.py` của BSP_SC đếm nhầm FP và FN | S6 | Chép từ mục A.6 của kế hoạch, **chưa kiểm tra lại** | E-01 |
| NTC-09 | Repo `SC_BSP_VDR` của cùng tài khoản đang rỗng | GitHub API | Kiểm tra 16/11/2026: `size: 0` | Mục 5 |
| NTC-10 | Bài báo xét 7 loại lỗ hổng, dữ liệu khoảng 6.000 hợp đồng, F1 trung bình 90,57. Cùng nguồn lại nói phần phát hiện mức dòng chỉ xét reentrancy (tự mâu thuẫn). Bảng của nguồn này đánh dấu bài là "có mã". | S10 | Chép từ mục A.6 của kế hoạch, **chưa kiểm tra lại** | R-04, mục 8; xem CXM-13 |
| NTC-11 | Trên dữ liệu SBP, Peculiar (Wu 2021) và Zhuang 2020 có F1 thấp hơn nhiều so với kết quả gốc của các bài đó | S10 | Chép từ mục A.6 của kế hoạch, **chưa kiểm tra lại** | R-03 |
| NTC-12 | Danh mục defect-datasets ghi bài `journals/jss/CaiLZZS24` là "available" kèm repo `sbp_dataset` | S12, S11 | Chép từ mục A.6 của kế hoạch, **chưa kiểm tra lại** | Liên hệ giữa S5 và bài báo |

Người review (C) nên chọn ngẫu nhiên ít nhất 5 dòng để đối chiếu. Ưu tiên các dòng TL (mở S1 đúng trang) và các dòng NTC ghi "kiểm tra trực tiếp".

## 5. Kết quả xác minh nguồn công khai

Chép từ mục A.6 của kế hoạch, bổ sung kết quả kiểm tra lại ngày 16/11/2026.

| Câu hỏi | Kết quả | Căn cứ |
| --- | --- | --- |
| Toàn văn có bản công khai không? | **Không tìm thấy** bản mở hợp lệ. ResearchGate chặn truy cập tự động nên chưa loại trừ được bản do tác giả tự chia sẻ. | NTC-01; Unpaywall, arXiv (theo A.6) |
| Bộ dữ liệu có công khai không? | **Có** (`sbp_dataset`). Chưa tải tệp nén nên chưa biết nó chỉ có mã nguồn hay có cả nhãn. | NTC-02, NTC-03, NTC-12 |
| Mã SS-GNN có công khai không? | **Không tìm thấy.** BSP_SC chỉ có một phần pipeline và không chạy được nguyên trạng. `SC_BSP_VDR` rỗng. | NTC-06, NTC-09 |
| Mục Data availability của bài báo nói gì? | **Không truy cập được.** | CXM-11 |

**Kết luận tạm** cho nhánh rubric (`Project.md`, tiêu chí 3): nhóm theo nhánh **"bài báo không có mã nguồn chia sẻ công khai"** và tận dụng bộ dữ liệu công khai. Vì S10 đánh dấu bài này là "có mã", **phải hỏi giảng viên xác nhận** (mục 8).

## 6. Phần bám theo bài báo và phần nhóm tự thiết kế

| Thành phần | Bám theo bài báo [TL] | Nhóm tự thiết kế [ĐX] | Tham khảo tác giả [NTC] |
| --- | --- | --- | --- |
| Ý tưởng xây dữ liệu | Gỡ SBP rồi gán nhãn vulnerable; mã không có SBP là neutral (TL-03, TL-10) | — | — |
| Loại lỗ hổng và SBP | Bài báo có báo cáo reentrancy (TL-20) | Chỉ reentrancy, với R1a và R1b (`docs/specs/sbp-label-spec.md`) | 7 loại lỗ hổng (NTC-10); nhiều SBP mỗi hàm (NTC-05) |
| Câu lệnh nhận nhãn | — | L1: câu lệnh chứa lời gọi ra ngoài trong hàm đã gỡ khóa (P-02) | Nhãn ở nút `v_modifier` (NTC-04) |
| Nút đồ thị | Cây AST con của từng câu lệnh (TL-04); đồ thị theo từng hàm (TL-18) | ENTRY/EXIT, nút điều khiển chỉ giữ phần đầu, chuẩn hóa token (P-03) | `ENTRY_POINT`, `v_modifier` (NTC-04) |
| Cạnh đồ thị | CFG (TL-01, TL-11) | Các loại cạnh CFG cụ thể (P-03) | CFG từ Slither (NTC-06) |
| Mô hình | Child-sum Tree-LSTM trước bước truyền thông điệp (TL-05, TL-06); phân loại nút (TL-12) | Loại GNN, số lớp, kích thước, hàm mất mát, cách chọn ngưỡng (P-04) | x = 100, h = 150 (NTC-07) |
| Đặc trưng token | — | Embedding học từ đầu (P-04) | InferCode (NTC-06; TL-21 chỉ cho thấy có trích dẫn) |
| Baseline | 3 phương pháp học sâu, 2 phân tích tĩnh (TL-14); 4 GNN (TL-15) | B0 luật, B1 Slither, ablation B2, B3 (P-04); không cài lại 3 baseline học sâu | — |
| Chỉ số | Precision, Recall cấp hợp đồng (TL-20); có đánh giá mức câu lệnh nhưng không có số liệu (TL-16) | Định nghĩa chỉ số mức câu lệnh, tập ứng viên, cách tổng hợp cấp hợp đồng (P-04) | — |
| Chia dữ liệu | — | Chia theo nhóm hợp đồng, lọc trùng (D-06) | 80/10/10 theo thứ tự (NTC-07) |

## 7. Đối chiếu các đặc tả với sổ

Tiêu chí của P-01 yêu cầu mọi số liệu và khẳng định về bài báo trong 3 đặc tả đều có trang hoặc URL.

| Đặc tả | Việc | Trạng thái | Khẳng định về bài báo | Đã có căn cứ? |
| --- | --- | --- | --- | --- |
| `docs/specs/sbp-label-spec.md` | P-02 | 🟨 Chờ review (nhánh `task/P-02-sbp-spec`) | Mục 1: TL-03 (tr. 2), TL-10 (tr. 3), TL-12 (tr. 4). Mục 1: 7 loại lỗ hổng (NTC-10). Mục 10: NTC-04, NTC-05, NTC-06. Mục 14: TL-13 (tr. 4). | Có, đủ cả 4 nhóm |
| `docs/specs/code-graph-spec.md` | P-03 (B) | Chưa có | — | Kiểm tra khi B gửi |
| `docs/specs/model-eval-protocol.md` | P-04 (C) | Chưa có | — | Kiểm tra khi C gửi. Lưu ý: không lấy 91,40%/89,77% (TL-20) làm mục tiêu. |

## 8. Nhánh rubric: xin ý kiến giảng viên

**Trạng thái:** chưa hỏi.

**Nội dung đề xuất gửi giảng viên** (nhóm sửa lại cho phù hợp với kênh liên lạc):

> Thưa thầy/cô, nhóm em làm đề tài *Fine-grained smart contract vulnerability detection by heterogeneous code feature learning and automated dataset construction* (Cai và cộng sự, JSS 2024). Nhóm em xin thầy/cô xác nhận nhánh rubric ở tiêu chí 3.
>
> Kết quả tra cứu của nhóm:
>
> 1. Bộ dữ liệu của tác giả có công khai: repo `smartcontract-detect-yzu/sbp_dataset`, gồm một liên kết tải dữ liệu và một mẫu ví dụ, không có giấy phép.
> 2. Không tìm thấy mã nguồn mô hình SS-GNN. Cùng tài khoản có repo `BSP_SC`, nhưng repo này chỉ có phần xử lý dữ liệu và bộ mã hóa Tree-LSTM, thiếu phần GNN, thiếu module nên không chạy được, và không ghi là mã chính thức của bài báo.
> 3. Toàn văn bài báo không có bản mở.
>
> Vì vậy nhóm em dự định theo nhánh **"bài báo không có mã nguồn chia sẻ công khai"**: tự hiện thực ba thành phần chính (xây dữ liệu bằng SBP, đồ thị mã AST + CFG, mô hình SS-GNN) cho lỗi reentrancy, có dùng bộ dữ liệu công khai của tác giả. Một số khảo sát khác ghi bài này là "có mã", nên nhóm em muốn hỏi thầy/cô có đồng ý với cách hiểu trên không ạ.

**Ghi nhận câu trả lời** (điền khi có):

| Ngày | Kênh | Người hỏi | Câu trả lời (trích nguyên văn) | Ảnh hưởng |
| --- | --- | --- | --- | --- |
| | | | | Nếu giảng viên coi là "có mã": áp dụng điều chỉnh ở dòng 3, bảng "Điều chỉnh có điều kiện", mục A.7 của kế hoạch |

## 9. Xin toàn văn

| Kênh | Trạng thái | Ghi chú |
| --- | --- | --- |
| Thư viện trường, qua "Access through your organization" trên ScienceDirect (TL-23) | Chưa thử | Thử trước tiên. Nếu có, lưu PDF ngoài Git (bản quyền Elsevier) và chỉ ghi số trang vào sổ |
| Email tác giả liên hệ | Chưa gửi | Lấy địa chỉ email từ trang bài báo trên ScienceDirect (bản PDF tóm tắt không có). Không đoán địa chỉ. |
| ResearchGate (yêu cầu toàn văn) | Chưa thử | Cần tài khoản cá nhân |

**Thư đề xuất gửi tác giả** (tiếng Anh):

> Subject: Request for full text — "Fine-grained smart contract vulnerability detection by heterogeneous code feature learning and automated dataset construction" (JSS 209, 111919)
>
> Dear Dr. Cai and co-authors,
>
> We are undergraduate students studying your JSS 2024 paper for a course project on smart contract vulnerability detection. Our university does not provide access to the full text. Would you be willing to share an author copy for study purposes? We would also be grateful to know whether the SS-GNN implementation is publicly available, and whether `sbp_dataset_src_6K.tar.gz` on GitHub contains statement-level labels or source code only.
>
> Thank you very much for your time.

## 10. Danh sách cần xác minh (CXM) và người theo dõi

| Mã | Điểm cần xác minh | Người theo dõi | Việc bị ảnh hưởng | Nguồn có thể trả lời |
| --- | --- | --- | --- | --- |
| CXM-01 | Danh sách loại lỗ hổng và SBP tương ứng | A | P-02, D-03, X-04 | Toàn văn mục 2–3 |
| CXM-02 | Quy tắc nhận diện, gỡ SBP và chọn câu lệnh nhận nhãn | A | P-02, D-03, D-04, D-05 | Toàn văn mục 3; S6 |
| CXM-03 | Bài báo gán nhãn reentrancy ở câu lệnh lời gọi hay ở nút modifier (NTC-04 cho thấy ở `v_modifier`) | A | D-10, X-07 | Toàn văn mục 3–4; tệp nén S5 |
| CXM-04 | Nguồn dữ liệu, cách lọc trùng và chia tập | C | D-06 | Toàn văn mục 5 |
| CXM-05 | Định nghĩa nút và cạnh, các loại cạnh ngoài CFG, cách xử lý từng cấu trúc Solidity | B | P-03, G-02, G-03 | Toàn văn mục 4; S6 |
| CXM-06 | Kiến trúc SS-GNN: vị trí Tree-LSTM, số lớp, kích thước, hàm mất mát | C | P-04, M-02 | Toàn văn mục 4–5 |
| CXM-07 | Siêu tham số, bảng kết quả đầy đủ, kết quả mức câu lệnh, giá trị F1 ở Table 4 | C | R-03 | Toàn văn mục 5–6 |
| CXM-08 | Tikhomirov 2018 có phải SmartCheck, Feist 2019 có phải Slither (suy từ tên tác giả và năm) | B | E-03 | Toàn văn, danh mục tham khảo đầy đủ |
| CXM-09 | Tên 4 GNN là GGNN, GCN, GAT, GATv2 (suy từ trích dẫn TL-15) | C | X-01 | Toàn văn mục 6 |
| CXM-10 | "Lines of vulnerable statements" (TL-13) đếm câu lệnh nhiều dòng thế nào | A | D-08 | Toàn văn mục 5 |
| CXM-11 | Mục Data availability; BSP_SC có phải mã chính thức của bài báo không | A | Nhánh rubric (mục 8) | Toàn văn; email tác giả |
| CXM-12 | Tệp nén của S5 chỉ có mã nguồn hay có cả nhãn; số hợp đồng | A | D-01, D-10 | Tải tệp (D-01) |
| CXM-13 | Bài báo xét 7 loại lỗ hổng hay chỉ reentrancy ở mức dòng (S10 tự mâu thuẫn) | A | R-04, phạm vi | Toàn văn mục 5–6 |
| CXM-14 | Tác giả có dùng embedding InferCode cho token AST không (có trích dẫn ở TL-21, có trong BSP_SC theo NTC-06) | C | P-04 | Toàn văn mục 4–5 |
| CXM-15 | Nội dung Fig. 11 (khung phương pháp) và Table 4 (kết quả cấp hợp đồng) | C | R-03 | Toàn văn. Cho tới khi xem được thì **không mô tả** |

## 11. Việc phải làm khi có toàn văn

| Mục của bài báo (TL-17) | Đọc để trả lời | Cập nhật |
| --- | --- | --- |
| 2. Bối cảnh SBP | CXM-01 | Đổi NTC-10 thành TL; P-02 mục 1 |
| 3. Xây dữ liệu | CXM-02, CXM-03, CXM-10 | P-02 (R1a, R1b, L1), D-03, D-04, D-05; đặc tả mục 10 |
| 4. Phương pháp | CXM-05, CXM-06, CXM-14, CXM-15 (Fig. 11) | P-03, P-04, G-03, M-02. Sửa đặc tả và fixture **trước** khi sang chặng 2 (mục A.7 kế hoạch) |
| 5. Thiết lập thí nghiệm | CXM-04, CXM-07, CXM-08, CXM-09 | P-04, D-06, E-03 |
| 6. Kết quả | CXM-07, CXM-13, CXM-15 (Table 4) | R-03 (chỉ làm bối cảnh, không so trực tiếp) |
| 7. Thảo luận, mối đe dọa | — | R-01, R-03 (phần hạn chế) |
| Data availability | CXM-11 | Mục 5, mục 8; có thể đổi nhánh rubric |

Mỗi lần cập nhật, đổi nhãn những dòng đã khớp từ NTC/ĐX sang TL kèm trang, rồi ghi vào mục 12.

## 12. Nhật ký sổ

| Ngày | Thay đổi | Người |
| --- | --- | --- |
| 16/11/2026 | Lập sổ từ kế hoạch mục A.2–A.6. Xác minh lại số trang bằng văn bản tách từ PDF. Thêm TL-21 (InferCode, trang 6). Kiểm tra lại S5–S9 qua API. Thêm NTC-04, NTC-05 từ `example/` của `sbp_dataset`. | A (AI agent hỗ trợ) |
