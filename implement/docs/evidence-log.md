# Sổ căn cứ (P-01)

| | |
| --- | --- |
| Mã việc | P-01 |
| Người làm | A – Nhi (tự kiểm tra bằng AI agent, không review chéo) |
| Trạng thái sổ | Đã chốt cho chặng 0. Sổ vẫn được cập nhật khi có nguồn mới (mục 11–14) |
| Lần kiểm tra nguồn gần nhất | 08/12/2026 (đối chiếu toàn văn, mục 13–14) |

Sổ này là **nơi duy nhất** ghi mọi thông tin về bài báo mà đặc tả, báo cáo và slide dùng tới. Khi viết một khẳng định về bài báo, ghi mã căn cứ (ví dụ `TL-07`) hoặc trích trang/URL trực tiếp. Nếu chưa có căn cứ, thêm dòng mới vào sổ trước.

Đường dẫn `docs/…` trong sổ tính từ **gốc repo** (tài liệu bài báo). Đường dẫn `docs/specs/…` tính từ `implement/`, theo quy ước của `implement/README.md`.

## 1. Quy ước

| Nhãn | Nghĩa | Yêu cầu |
| --- | --- | --- |
| **TL** | Theo tài liệu bài báo | Mã `TL-xx`: số trang của bản in 8 trang trong `docs/` ở gốc repo (S1). Mã `TLT-xx`: số trang của **toàn văn** 14 trang (S15, trùng số trang tạp chí). Kèm đoạn trích nguyên văn |
| **NTC** | Nguồn thứ cấp, hoặc mã/dữ liệu công khai của nhóm tác giả | Ghi URL, ngày kiểm tra và cách kiểm tra (đọc trực tiếp hay chép lại từ nguồn khác) |
| **ĐX** | Nhóm đề xuất | Ghi việc nào quyết định (P-02, P-03, …) |
| **CXM** | Cần xác minh | Ghi người theo dõi và việc bị ảnh hưởng (mục 10) |

**Không mô tả nội dung Fig. 11 hay Table 4.** Bản in S1 chỉ nhắc tới tên của chúng (trang 5). Toàn văn S15 có cả hai, nhưng quy tắc ở `AGENTS.md` mục 7 vẫn còn hiệu lực cho tới khi nhóm quyết định bỏ, nên mục 13 cũng không mô tả chúng.

## 2. Danh mục nguồn

| Mã | Nguồn | Loại | Ghi chú |
| --- | --- | --- | --- |
| S1 | `docs/Fine-grained … - Science.pdf` | Bài báo | Bản in trang tóm tắt ScienceDirect (`/abs/pii/S016412122300314X`), 8 trang, không phải toàn văn. Có: Highlights, Abstract, Introduction, đoạn đầu của các mục, một phần danh mục tham khảo. Không có hình hay bảng. |
| S2 | `docs/Fine-grained … - Science.md` | Bản chuyển chữ của S1 | Tiêu đề bị vỡ; các đoạn Method, Results, Conclusion, Introduction bị dồn vào một ô bảng. Chỉ dùng để tra chữ; khi lệch thì theo S1. |
| S3 | `docs/Project.md` | Yêu cầu đồ án | Căn cứ duy nhất cho rubric 1-3-5-1 |
| S4 | `docs/tong-quan-de-tai-smart-contract-vulnerability-detection.md` | Tổng quan của nhóm | Mục 1–7 tóm tắt S1. Mục 8 là ĐX. Mục 9 là danh sách CXM ban đầu. |
| S5 | <https://github.com/smartcontract-detect-yzu/sbp_dataset> | Dữ liệu của nhóm tác giả | Gốc repo chỉ có `README.md` và `example/`; không có tệp giấy phép (kiểm tra lại 02/12/2026) |
| S6 | <https://github.com/smartcontract-detect-yzu/BSP_SC> | Mã của nhóm tác giả | Mô tả repo "work3"; `license: null`. Đã đọc trực tiếp commit `46efe56` (23/09/2022), ngày 02/12/2026 |
| S7 | [Semantic Scholar API](https://api.semanticscholar.org/graph/v1/paper/DOI:10.1016/j.jss.2023.111919?fields=title,isOpenAccess,openAccessPdf) | Siêu dữ liệu | — |
| S8 | [OpenAlex](https://api.openalex.org/works/doi:10.1016/j.jss.2023.111919) | Siêu dữ liệu | — |
| S9 | [Crossref](https://api.crossref.org/works/10.1016/j.jss.2023.111919) | Siêu dữ liệu | — |
| S10 | Ressi và cộng sự, [arXiv 2407.18639](https://arxiv.org/abs/2407.18639) | Nguồn thứ cấp | Bảng tổng hợp các phương pháp |
| S11 | Zhu và cộng sự, [arXiv 2504.17977](https://arxiv.org/abs/2504.17977) | Nguồn thứ cấp | Khảo sát bộ dữ liệu lỗi |
| S12 | [defect-datasets.github.io](https://defect-datasets.github.io/) | Danh mục bộ dữ liệu | — |
| S13 | [Solidity 0.8.34, Security Considerations](https://docs.soliditylang.org/en/v0.8.34/security-considerations.html) | Tài liệu chính thức của Solidity | Nguồn cho cơ chế reentrancy và mẫu Checks-Effects-Interactions (NTC-15) |
| S14 | [ethereum.org, Smart contract security](https://ethereum.org/en/developers/docs/smart-contracts/security/) | Tài liệu của cộng đồng Ethereum | Nguồn cho việc vụ DAO 2016 là tấn công reentrancy (NTC-16) |
| S15 | Toàn văn bài báo, JSS 209 (2024) 111919, 14 trang | Bài báo | C – Danh cung cấp ngày 08/12/2026. Bản quyền Elsevier nên **không** đưa lên Git; chỉ ghi số trang và đoạn trích ngắn (mục 13). Số trang của tệp trùng số trang in ở đầu mỗi trang |
| S16 | [Halborn, Month in Review: Top DeFi Hacks of July 2025](https://www.halborn.com/blog/post/month-in-review-top-defi-hacks-of-july-2025) | Blog của công ty bảo mật | Nguồn cho vụ GMX năm 2025 (NTC-18) |
| S17 | [OWASP Smart Contract Top 10, SC05:2025 - Reentrancy](https://owasp.github.io/www-project-smart-contract-top-10/2025/en/src/SC05-reentrancy-attacks.md) | Danh sách lỗ hổng phổ biến của OWASP | Nguồn cho việc reentrancy vẫn nằm trong Top 10 bản 2025 (NTC-19) |

Thông tin thư mục **[TL, trang 1]**:
- Cai J., Li B., Zhang T., Zhang J., Sun X. *Fine-grained smart contract vulnerability detection by heterogeneous code feature learning and automated dataset construction*.
- *Journal of Systems and Software*, tập 209, tháng 3/2024, bài 111919.
- DOI [10.1016/j.jss.2023.111919](https://doi.org/10.1016/j.jss.2023.111919).

## 3. Căn cứ theo bài báo [TL]

Số trang của TL-01 … TL-35 là của **bản in 8 trang S1**, không phải của toàn văn; đối chiếu với toàn văn nằm ở mục 13. Số trang lấy từ văn bản tách trực tiếp khỏi S1 (pypdf, từng trang). Lần tách đầu ngày 16/11/2026. Ngày 02/12/2026 đối chiếu lại tự động mọi đoạn trích dưới đây với văn bản từng trang: tất cả khớp đúng trang (mục 7.2). Đoạn trích giữ nguyên tiếng Anh.

| Mã | Khẳng định | Trang | Trích nguyên văn (rút gọn) | Dùng ở |
| --- | --- | --- | --- | --- |
| TL-01 | Đồ thị mã gộp cây AST con vào các nút CFG | 1 | "We propose a code graph that merges AST subtrees into CFG nodes for heterogeneous code feature representation." | P-03, P-04, R-02 |
| TL-02 | Highlights ghi thành phần mô hình là "tree-L cell" (bị cắt ngay trong PDF) | 1 | "combines GNN with the tree-L cell" | Dùng TL-05 thay thế |
| TL-03 | Ý tưởng xây dữ liệu: gỡ SBP để khôi phục dạng mã dễ bị tấn công, rồi gán nhãn | 2 | "we locate and strip security best practices from the smart contract code to recover its original vulnerable code form and perform sample labeling" | P-02, R-01, R-04 |
| TL-04 | Nút của đồ thị là cây AST con của từng câu lệnh | 2 | "a code graph whose nodes are each statement's AST subtree" | P-03, P-04 |
| TL-05 | SS-GNN tăng cường GNN bằng child-sum tree-LSTM cell | 2, 3 | Trang 2: "enhances the graph neural network by a child-sum tree-LSTM cell"; trang 3: "incorporates an additional child-sum tree-LSTM cell (Tai et al., 2015)" | P-04, M-01, M-02 |
| TL-06 | Tree-LSTM học cú pháp **trước** khi truyền thông điệp giữa các nút kề | 3 | "to capture syntax features from the tree structure before performing message passing between adjacent nodes" | P-04, M-02 |
| TL-07 | Đối chứng: 3 phương pháp học sâu chỉ hỗ trợ cấp hợp đồng và 2 phương pháp phân tích tĩnh hỗ trợ mức chi tiết; kết quả tốt hơn ở cả hai mức | 2 | "three state-of-the-art deep learning-based approaches that only support contract-level … two popular static analysis-based approaches that support fine detection granularity … outperforms the baselines at both coarse and fine granularities" | P-04, E-03, R-03 |
| TL-08 | Hai thách thức: thiếu dữ liệu có nhãn mức câu lệnh; bỏ qua tính dị thể giữa cú pháp (cây) và ngữ nghĩa (đồ thị) | 3 | "Challenge 1: Lacking the Dataset with Sufficient Statement-Level Labels …"; "Challenge 2: Neglecting the heterogeneity between code syntax and semantic features …" | R-04 |
| TL-09 | Hạn chế của 3 cách làm dữ liệu hiện có: gán nhãn tay, gán nhãn bằng công cụ, chèn lỗ hổng | 3 | "manual-based labeling …, existing detection tools-based labeling …, and vulnerability injection … have limitations" | R-04, R-01 |
| TL-10 | Câu lệnh được SBP bảo vệ gán nhãn vulnerable; đoạn mã không có SBP gán nhãn neutral | 3 | "label them as vulnerable. In contrast, code fragments without any security best practices applied will be labeled as neutral." | P-02 |
| TL-11 | CFG là ví dụ của quan hệ ngữ nghĩa giữa các câu lệnh | 3 | "semantic features are embodied inside the relations between statements and represented as a graph structure, such as the control flow graph (CFG)" | P-03, P-04 |
| TL-12 | Phát hiện mức chi tiết được mô hình hóa thành bài toán phân loại nút | 4 | "we formulate the fine-grained smart contract vulnerability detection as the node classification task" | P-02, P-04, M-02 |
| TL-13 | Quy mô dữ liệu: 21.183 dòng câu lệnh vulnerable và 103.585 dòng câu lệnh neutral | 4 | "21,183 lines of vulnerable statements and 103,585 lines of neutral statements" | P-02 mục 14, D-08 (chỉ so sánh mô tả); xem CXM-10 |
| TL-14 | Baseline: Zhuang 2020, Wu 2021, Zhang 2022a (học sâu); Tikhomirov 2018, Feist 2019 (phân tích tĩnh) | 4 | "three state-of-the-art learning-based detection approaches (Zhuang et al., 2020, Wu et al., 2021, Zhang et al., 2022a) and two static analysis-based detection approaches (Tikhomirov et al., 2018, Feist et al., 2019)" | P-04, E-03; xem CXM-08 |
| TL-15 | So sánh SS-GNN với 4 mô hình GNN phổ biến (Li 2015, Kipf & Welling 2016, Veličković 2017, Brody 2021) | 4 | "four widely used GNN models (Li et al., 2015, Kipf and Welling, 2016, Veličković et al., 2017, Brody et al., 2021)" (chữ "Veličković" bị tách rời dấu trong PDF) | P-04, X-01; xem CXM-09 |
| TL-16 | Bài báo nói đã đánh giá ở cả mức câu lệnh và mức hợp đồng | 4 | "effectively detect vulnerabilities … at both statement and contract levels" | P-04 |
| TL-17 | Bố cục bài: mục 2 bối cảnh SBP; 3 xây dữ liệu; 4 phương pháp; 5 thiết lập; 6 kết quả; 7 thảo luận và mối đe dọa tính hợp lệ; 8 liên quan; 9 kết luận | 4 | "In Section 3, we explain the details of the dataset construction approach. …" | Mục 11 của sổ |
| TL-18 | Đồ thị mã được dựng cho **từng hàm**; mô hình dự đoán từng nút; có pha huấn luyện và pha phát hiện; khung phương pháp ở Fig. 11 | 5 | "construct code graph representations for each function … predictions for each node … two phases: the training phase and the detection phase" | P-03, P-04, M-04, I-03 |
| TL-19 | Phần lớn phương pháp học sâu trước đây chỉ đánh giá trên reentrancy | 5 | "most existing learning-based approaches only evaluate their performance in reentrancy vulnerability detection tasks" | Lý do chọn reentrancy (R-04) |
| TL-20 | Table 4, reentrancy **cấp hợp đồng**: Recall 89,77% (hơn SOTA 23,80%), Precision 91,40% (hơn SOTA 31,34%); giá trị F1 bị cắt | 5 | "our approach achieves a recall of 89.77%, improving the state-of-the-art by 23.80%, and a precision of 91.40%, improving the state-of-the-art by 31.34%. To the F1, ours achieves …" | P-04 mục 1, 7.3; R-03 chỉ làm bối cảnh. **Không** dùng làm mục tiêu. |
| TL-21 | Danh mục tham khảo có InferCode (Bui và cộng sự) | 6 | "Infercode: Self-supervised learning of code representations by predicting subtrees" | P-04; xem CXM-14 |
| TL-22 | Danh mục tham khảo có ConsenSys Mythril (2021), ConsenSys Solc-typed-ast (2022), Durieux và cộng sự (2020) | 7 | "ConsenSys Mythril (2021) ConsenSys Solc-typed-ast (2022) … Durieux, Thomas, …, 2020. Empirical review of automated analysis tools" | E.2 của kế hoạch, X-02 |
| TL-23 | Trang có nút "Access through your organization": có thể lấy toàn văn qua thư viện trường | 4 | "Check access to the full text by signing in through your organization." | Mục 9 |
| TL-24 | Bài báo trích Zhou 2019 trong nhóm công trình dùng Code Property Graph với GNN | 3 | "Prior researchers (Yamaguchi et al., 2014, Zhou et al., 2019, Wang et al., 2020) have proposed using Code Property Graph (CPG) with Graph Neural Networks (GNN)" | P-04 mục 3.1 (lý do chọn `ggnn`) |
| TL-25 | Danh mục tham khảo có Brody và cộng sự 2021, "How attentive are graph attention networks?" — tức bài đề xuất GATv2 | 6 | "Brody Shaked et al. How attentive are graph attention networks? (2021)" | P-04 mục 1; giảm một phần CXM-09 |
| TL-26 | Hợp đồng thông minh là chương trình viết bằng ngôn ngữ cấp cao (Solidity, Vyper), chạy trên blockchain; nhờ các tính chất thực thi phi tập trung, không sửa được, ẩn danh nên được dùng trong IoT, quản lý dữ liệu, tài chính; vẫn có lỗ hổng như mọi chương trình | 2 | "The smart contract is a program written by high-level programming languages (e.g., Solidity … or Vyper …) and runs on the blockchain platform"; "decentralized, unchangeable, and anonymous execution"; "IoT, data management, or finance"; "as a program, the smart contract still suffers from vulnerabilities" | R-04 |
| TL-27 | Hợp đồng quản lý nhiều tài sản tiền mã hóa nên lỗ hổng gây hậu quả nghiêm trọng; vụ theDAO: tin tặc khai thác **một lỗ hổng** (bản in không nói loại nào) lấy khoảng 70 triệu USD; phát hiện lỗ hổng là nhiệm vụ cấp bách | 2 | "manage large amounts of cryptocurrency assets or sensitive information"; "in the infamous theDAO incident …, hackers exploit a vulnerability in the smart contract code to steal approximately $70 million"; "has become an urgent and vital task" | R-04 |
| TL-28 | Solidity là ngôn ngữ chủ đạo của hợp đồng thông minh; bài báo chọn hợp đồng Solidity làm đối tượng | 2 | "As Solidity … is the dominant programming language for smart contracts, most researchers select the smart contracts written by Solidity as the research object" | R-04 |
| TL-29 | Hai nhóm phương pháp phát hiện: dựa trên mẫu (thực thi tượng trưng, phân tích vết; mẫu do chuyên gia định nghĩa khó phủ ca phức tạp, dễ sai, tốn công) và dựa trên học (chuyển hợp đồng sang biểu diễn như chuỗi, đồ thị rồi học mẫu lỗ hổng từ dữ liệu có nhãn) | 2 | "These approaches can be divided into two categories: pattern-based and learning-based"; "symbolic execution … or taint analysis"; "some complex patterns and corner cases are non-trivial to be covered by the expert-defined patterns"; "error-prone and high human effort cost"; "converting the smart contract to a specific representation (e.g., sequence … or graph …)"; "automatically extract vulnerability patterns" | R-04 |
| TL-30 | Phần Context của tóm tắt: còn thách thức khi dùng học sâu cho phát hiện lỗ hổng mức chi tiết | 1 | "challenges still exist in applying deep learning for fine-grained vulnerability detection in smart contracts" | R-04 |
| TL-31 | Chi tiết hạn chế của 3 cách làm dữ liệu (bổ sung TL-09): gán nhãn tay tốn nhiều công và cần chuyên môn; gán nhãn bằng công cụ không sinh được nhãn mức câu lệnh; chèn lỗ hổng chỉ theo khuôn mẫu, mã chèn vào tách khỏi ngữ cảnh thật; cả ba không cân bằng được công gán nhãn và chất lượng nhãn | 3 | "requires a high human effort with professional knowledge"; "cannot generate statement-level labels due to the limitations of existing detection tools"; "cannot fully cover the various forms of a given vulnerability type"; "isolated from the original smart contract code context, which may not accurately reflect real-world smart contract scenarios"; "cannot balance the effort required for labeling and the quality of statement-level labels" | R-04, R-01 |
| TL-32 | Chi tiết thách thức 2 (bổ sung TL-08): CPG gộp AST vào PDG; cây có thứ bậc từ lá lên gốc, gom thông tin theo láng giềng mà không theo thứ tự đó là phá cấu trúc cây | 3 | "merges the Abstract Syntax Tree (AST) into the Program Dependence Graph (PDG) by converting each statement's AST subtree into a graph and attaching it under the corresponding node in the PDG"; "breaks the original tree structure of the syntax features" | R-04 |
| TL-33 | Nhận định gốc của cách xây dữ liệu: câu lệnh được SBP bảo vệ phản ánh hiểu biết của lập trình viên về câu lệnh có thể bị tấn công; SBP được cộng đồng chấp nhận rộng rãi | 3 | "reflect the knowledge of the developers about which statements may be vulnerable"; "widely accepted by the smart contract developer community" | R-04, R-01 |
| TL-34 | Bài báo tránh gộp thẳng AST vào đồ thị mã; thay vào đó thay nội dung mỗi nút bằng cây AST con của câu lệnh để giữ cấu trúc cây | 3 | "avoids simply merging the AST into the code graph"; "we replace each node's content in the graph with each statement's corresponding AST subtree to maintain the original tree structure of the syntax feature" | R-04, R-02 |
| TL-35 | Mục tiêu của mô hình: chỉ ra các câu lệnh nghi ngờ có lỗ hổng | 4 | "to identify suspicious vulnerable statements in smart contracts" | R-04 |

## 4. Căn cứ từ nguồn thứ cấp và dữ liệu, mã của tác giả [NTC]

| Mã | Khẳng định | Nguồn | Cách kiểm tra | Dùng ở |
| --- | --- | --- | --- | --- |
| NTC-01 | Toàn văn không có bản mở: Semantic Scholar `isOpenAccess: false`; OpenAlex `is_oa: false`, `oa_status: closed`, `any_repository_has_fulltext: false` | S7, S8 | Gọi API trực tiếp ngày 16/11/2026 | Mục 5, 9 |
| NTC-02 | `sbp_dataset` chỉ có `README.md` và `example/`. README chỉ có một liên kết Google Drive tới bộ dữ liệu. Không có tệp giấy phép. | S5 | GitHub API `contents/` và `README.md`: 16/11/2026; kiểm tra lại 02/12/2026, không đổi | D-01, D-10 |
| NTC-03 | Tên tệp nén `sbp_dataset_src_6K.tar.gz`, 96.123.443 byte (khoảng 92 MiB), sha256 `118124af…2681c` | S5 (Google Drive) | **Đã kiểm tra**: tải ở D-01, ghim sha256 trong `configs/data.yaml`; D-10 đọc lại và khớp. README không ghi tên tệp hay dung lượng, chỉ có liên kết Drive | D-01, D-10; trả lời CXM-12 cùng NTC-17 |
| NTC-04 | Mẫu `example/…/GreenVesting-release-1450` có 16 nút: 14 câu lệnh, `ENTRY_POINT`, `v_modifier`; 7 nút mang nhãn 1. Nhãn `nonReentrant` nằm ở `v_modifier`. | S5 `statement_ast_infos.json` | Tải và đọc trực tiếp, 16/11/2026 (P-02) | P-02 mục 10, P-03 mục 1, D-10, X-07 |
| NTC-05 | `sbp_info.json` của mẫu trên liệt kê các SBP `onlyOwner`, `nonReentrant`, `SafeMath` (`add`/`mul`/`sub`), `SafeERC20.safeTransfer` (nhãn "low-level call"). Mỗi SBP gắn với một `expr_id`. | S5 `sbp_info.json` | Tải và đọc trực tiếp, 16/11/2026 (P-02) | P-02 mục 10 |
| NTC-06 | BSP_SC gồm: dựng AST bằng solc-typed-ast (`ast_constructor.ts`), phân tích bằng Slither (`ast_analyzer.py`), nhận diện và gỡ SBP, dựng đồ thị DGL với embedding InferCode (`dataset_construct.py`), Tree-LSTM child-sum bằng DGL (`statement_encoder.py`). **Không có phần GNN trên CFG**; `cfg_analyzer.py` import các module `sol_analyzer.*` không có trong repo nên không chạy nguyên trạng. | S6 | **Đọc trực tiếp** commit `46efe56`, 02/12/2026 | P-03, P-04 |
| NTC-07 | Tree-LSTM trong BSP_SC: `x_size = 100`, `h_size = 150`, Adam `lr = 0.01`, `batch_size = 128`; readout là `AvgPooling` (**trung bình** trạng thái ẩn mọi nút của cây). Chia dữ liệu: `random.shuffle(self.graphs)` (**có xáo, không đặt seed**) rồi cắt 80/10/10 theo từng đồ thị, không theo nhóm hợp đồng. | S6 `statement_encoder.py` dòng 43–120, 222–253 | **Đọc trực tiếp** commit `46efe56`, 02/12/2026. **Sửa** bản cũ ghi "chia theo thứ tự, không xáo" (chép từ A.6 của kế hoạch) — sai | P-04 mục 1, 3.1, 5.1, 6.1 |
| NTC-08 | `calculate_metrics()` trong `statement_encoder.py` đếm nhầm: nhãn 1 dự đoán sai bị tính là FP (đúng ra là FN), nhãn 0 dự đoán sai bị tính là FN (đúng ra là FP), nên Precision và Recall bị hoán đổi | S6 `statement_encoder.py` dòng 135–175 | **Đọc trực tiếp** commit `46efe56`, 02/12/2026 | E-01, P-04 mục 7.5 |
| NTC-09 | Repo `SC_BSP_VDR` của cùng tài khoản đang rỗng | GitHub API | Kiểm tra 16/11/2026: `size: 0` | Mục 5 |
| NTC-10 | Bài báo xét 7 loại lỗ hổng, dữ liệu khoảng 6.000 hợp đồng, F1 trung bình 90,57. Cùng nguồn lại nói phần phát hiện mức dòng chỉ xét reentrancy (tự mâu thuẫn). Bảng của nguồn này đánh dấu bài là "có mã". | S10 | Chép từ mục A.6 của kế hoạch, **chưa kiểm tra lại** | P-02 mục 1, R-04, mục 8; xem CXM-13 |
| NTC-11 | Trên dữ liệu SBP, Peculiar (Wu 2021) và Zhuang 2020 có F1 thấp hơn nhiều so với kết quả gốc của các bài đó | S10 | Chép từ mục A.6 của kế hoạch, **chưa kiểm tra lại** | R-03 |
| NTC-12 | Danh mục defect-datasets ghi bài `journals/jss/CaiLZZS24` là "available" kèm repo `sbp_dataset` | S12, S11 | Chép từ mục A.6 của kế hoạch, **chưa kiểm tra lại** | Liên hệ giữa S5 và bài báo; mục 8 |
| NTC-13 | BSP_SC tách thân modifier tại `PlaceholderStatement` thành nửa trước và nửa sau (`_split_modifier`, `_split_modifier_stmts`) rồi chèn quanh thân hàm (`_add_modifier_to_funtion`); modifier SBP (`nonReentrant`, `onlyOwner`) được gỡ khỏi AST hàm (`_normalize_modifier`) | S6 `ast_analyzer.py` dòng 175–393 | **Đọc trực tiếp** commit `46efe56`, 02/12/2026 | P-02 mục 10, P-03 mục 1, X-07 |
| NTC-14 | `cfg_analyzer.py` của BSP_SC import `DataFlowAnalyzer` và `CodeGraphConstructor` (từ `sol_analyzer`, không có trong repo): gợi ý đồ thị của tác giả có thể có thông tin luồng dữ liệu, nhưng không xem được mã | S6 `cfg_analyzer.py` dòng 14–18 | **Đọc trực tiếp** commit `46efe56`, 02/12/2026 | Thêm vào CXM-05; X-05 |
| NTC-15 | Cơ chế reentrancy: khi hợp đồng A tương tác với hợp đồng B hoặc gửi Ether, A trao quyền điều khiển cho B, nên B có thể gọi ngược vào A trước khi tương tác kết thúc. Cách tránh: mẫu Checks-Effects-Interactions (tương tác với hợp đồng khác là bước cuối của hàm). Trang **không** nhắc tới theDAO. | S13 (mục "Pitfalls › Reentrancy" và "Recommendations › Use the Checks-Effects-Interactions Pattern") | Đọc trực tiếp, 03/12/2026: "This makes it possible for B to call back into A before this interaction is completed."; "To avoid reentrancy, you can use the Checks-Effects-Interactions pattern" | R-04 |
| NTC-16 | Vụ DAO năm 2016: 3,6 triệu ETH bị lấy (trang ghi "hơn 1 tỷ USD theo giá hiện nay"). Phần Reentrancy gắn dạng tấn công gọi lại với vụ này ("like what happened in the 2016 DAO hack"). Cách phòng: khóa loại trừ lẫn nhau (mutex), ví dụ modifier `noReentrancy`. Trang không nhắc `nonReentrant` hay `ReentrancyGuard`. | S14 (phần mở đầu; mục "9. Defend against common smart contract vulnerabilities › Reentrancy") | Đọc trực tiếp, 03/12/2026 (trang ghi cập nhật 22/10/2026). Lưu ý: trang gọi nhầm mẫu CEI là "checks-interactions-effects", nên lấy tên mẫu theo S13 | R-04 |
| NTC-17 | Tệp nén có **cả nhãn**: 6.000 thư mục (mỗi thư mục một địa chỉ hợp đồng); 4.328 thư mục có `total_sbp.json` (76.769 hàm có SBP, 13.807 hợp đồng) và `download_done.txt` (tệp chính, phiên bản solc); 1.672 thư mục chỉ có `compile.json` với `compile: NA`, không có nhãn. Nhãn gắn với `function_id`/`expr_id` là id nút AST của solc khi biên dịch tệp chính bằng phiên bản trong `download_done.txt`. Có 12.013 hàm gán `nonReentrant`, và mọi `expr_id` của nhãn này trỏ tới một `ModifierInvocation` (tức `v_modifier`, khớp NTC-04). Không có đồ thị hay nhãn cấp câu lệnh dựng sẵn. | S5 (tệp nén) | Script `python -m sbpvd.data.author_dataset all` (D-10), 06/12/2026; biên dịch lại 4.319/4.328 thư mục, mọi id tra ra được đúng hàm, trừ 3 trường hợp | D-10, R-01, X-07; báo cáo `docs/reports/author-dataset.md` |
| NTC-18 | GMX bị khai thác bằng reentrancy, mất khoảng 42 triệu USD; trang xếp vụ này vào các vụ hack DeFi lớn nhất tháng 7/2025, không ghi ngày cụ thể. Lỗi sinh ra từ bản vá cho một lỗ hổng trước đó | S16 | Đọc trực tiếp, 11/12/2026 (trang ghi ngày đăng 08.04.2025): "GMX, a major DEX, suffered approximately $42 million in losses due to a reentrancy attack on its systems."; "A patch for an earlier vulnerability introduced a bug that allowed the attacker to manipulate global short average prices in a reentrancy exploit." | R-06 (`docs/qa-bank.md` Q32, slide dự phòng) |
| NTC-19 | OWASP Smart Contract Top 10 bản 2025 có mục SC05 về reentrancy; ví dụ nêu Rari Capital, Orion Protocol, không kèm số tiền. Bản xếp hạng sau 2025 chưa kiểm tra | S17 | Đọc trực tiếp, 11/12/2026: tiêu đề "SC05:2025 - Reentrancy". Địa chỉ trên owasp.org chuyển hướng (308) sang owasp.github.io | R-06 (`docs/qa-bank.md` Q32, slide dự phòng) |

## 5. Kết quả xác minh nguồn công khai

Chép từ mục A.6 của kế hoạch, bổ sung kết quả kiểm tra lại ngày 16/11/2026 và 02/12/2026.

| Câu hỏi | Kết quả | Căn cứ |
| --- | --- | --- |
| Toàn văn có bản công khai không? | **Không tìm thấy** bản mở hợp lệ. ResearchGate chặn truy cập tự động nên chưa loại trừ được bản do tác giả tự chia sẻ. Nhóm đã có toàn văn từ 08/12/2026 (S15), lưu ngoài Git. | NTC-01; Unpaywall, arXiv (theo A.6); S15 |
| Bộ dữ liệu có công khai không? | **Có** (`sbp_dataset`). Chưa tải tệp nén nên chưa biết nó chỉ có mã nguồn hay có cả nhãn. | NTC-02, NTC-03, NTC-12 |
| Mã SS-GNN có công khai không? | **Không tìm thấy.** BSP_SC chỉ có phần xử lý dữ liệu và bộ mã hóa Tree-LSTM, không có GNN, không chạy được nguyên trạng. `SC_BSP_VDR` rỗng. | NTC-06, NTC-09, NTC-14 |
| Mục Data availability của bài báo nói gì? | "Data will be made available on request." Không nhắc tới mã. | TLT-24 (trang 13) |

## 6. Phần bám theo bài báo và phần nhóm tự thiết kế

Đặc tả: P-02 `docs/specs/sbp-label-spec.md`, P-03 `docs/specs/code-graph-spec.md`, P-04 `docs/specs/model-eval-protocol.md` (tính từ `implement/`).

| Thành phần | Bám theo bài báo [TL] | Nhóm tự thiết kế [ĐX] | Tham khảo tác giả [NTC] |
| --- | --- | --- | --- |
| Ý tưởng xây dữ liệu | Gỡ SBP rồi gán nhãn vulnerable; mã không có SBP là neutral (TL-03, TL-10) | — | — |
| Loại lỗ hổng và SBP | Bài báo có báo cáo reentrancy (TL-20) | Chỉ reentrancy, với R1a và R1b (P-02) | 7 loại lỗ hổng (NTC-10); nhiều SBP mỗi hàm (NTC-05) |
| Câu lệnh nhận nhãn | — | L1: câu lệnh chứa lời gọi ra ngoài trong hàm đã gỡ khóa (P-02) | Nhãn ở nút `v_modifier` (NTC-04) |
| Nút đồ thị | Cây AST con của từng câu lệnh (TL-01, TL-04); đồ thị theo từng hàm (TL-18) | ENTRY/EXIT, nút điều khiển chỉ giữ phần đầu, chuẩn hóa token, không đưa modifier vào đồ thị (P-03) | `ENTRY_POINT`, `v_modifier` (NTC-04); chèn thân modifier quanh thân hàm (NTC-13) |
| Cạnh đồ thị | CFG của Slither **và** cạnh luồng dữ liệu def-use, có hướng (TLT-04); nút ảo `v_fun`, `v_loop` (TLT-06) | Các loại cạnh CFG cụ thể (P-03). **Không có** cạnh def-use (mục 14, K1). Nút ảo thêm ở bước tensor hóa, `graph-v1` không đổi | Slither (NTC-06); có thể có luồng dữ liệu (NTC-14) |
| Mô hình | Tree-LSTM child-sum → GCN với attention theo loại câu lệnh → MLP trên `[h_syn \| h_sem]` (TLT-08 … TLT-12); loại câu lệnh (TLT-05); embedding 100, ẩn 64, Adamax, warmup tuyến tính, dropout 0,1 (TLT-17) | Số lớp, số đầu attention, δ, vòng tự thân, chiều cạnh tới nút ảo, đơn vị lô, lr, hàm mất mát, cách chọn ngưỡng (P-04, mục 14) | x = 100, h = 150, readout trung bình (NTC-07) |
| Đặc trưng token | InferCode cho nút AST và cho loại câu lệnh (TLT-07) | Embedding học từ đầu (P-04; mục 14, K2) | InferCode (NTC-06) |
| Baseline | RQ1: TMP, Peculiar, CBGRU, Smartcheck, Slither; RQ2: Smartcheck, Slither; RQ3: GGNN, GCN, GAT, GATv2 (TLT-14, TLT-16) | B0 luật, B1 Slither, ablation B2, B3 (P-04); RQ3 làm ở X-01 với khung B2 (TLT-23); không cài lại 3 baseline học sâu | — |
| Chỉ số | Precision, Recall cấp hợp đồng (TL-20); có đánh giá mức câu lệnh nhưng không có số liệu (TL-16) | Định nghĩa chỉ số mức câu lệnh, tập ứng viên, cách tổng hợp cấp hợp đồng (P-04) | `calculate_metrics()` có lỗi (NTC-08) |
| Chia dữ liệu | — | Chia 80/10/10 theo nhóm hợp đồng, lọc trùng (P-04 mục 5.1, D-06) | Xáo ngẫu nhiên không seed rồi cắt 80/10/10 theo đồ thị (NTC-07) |

## 7. Đối chiếu các đặc tả với sổ

Tiêu chí của P-01: mọi số liệu và khẳng định về bài báo trong 3 đặc tả đều có trang hoặc URL; đối chiếu ngẫu nhiên ≥5 trích dẫn với nguồn và thấy khớp.

### 7.1. Từng khẳng định trong 3 đặc tả

Đã rà mọi chỗ gắn [TL], [NTC] hoặc ghi "trang N" trong 3 đặc tả (ngày 02/12/2026).

| Đặc tả | Vị trí | Khẳng định | Căn cứ | Kết quả |
| --- | --- | --- | --- | --- |
| P-02 | Mục 1 | Gỡ SBP để khôi phục dạng dễ bị tấn công, gán nhãn vulnerable (trang 2, 3) | TL-03, TL-10 | Khớp |
| P-02 | Mục 1 | Không có SBP thì neutral (trang 3) | TL-10 | Khớp |
| P-02 | Mục 1 | Phân loại nút (trang 4) | TL-12 | Khớp |
| P-02 | Mục 1 | Bài báo xét 7 loại lỗ hổng [NTC] | NTC-10 | Khớp với sổ (nguồn thứ cấp, CXM-13) |
| P-02 | Mục 10 | Mẫu `example/`: 16 nút, `v_modifier`, `onlyOwner`, `safeTransfer` [NTC] | NTC-04, NTC-05 | Khớp |
| P-02 | Mục 10 | BSP_SC tách modifier tại `_` và chèn quanh thân hàm | NTC-13 | Khớp (đọc trực tiếp mã) |
| P-02 | Mục 14 | "lines of vulnerable statements" (trang 4) | TL-13 | Khớp |
| P-03 | Mục 1 | Một đồ thị cho mỗi hàm [TL, trang 5] | TL-18 | Khớp |
| P-03 | Mục 1 | Tác giả có nút `v_modifier`, chèn thân modifier quanh thân hàm [NTC] | NTC-04, NTC-13 | Khớp |
| P-03 | Mục 11 | Mã BSP_SC dùng embedding InferCode | NTC-06 | Khớp |
| P-04 | Mục 1 | Phân loại nút [TL] trang 4 | TL-12 | Khớp |
| P-04 | Mục 1 | Đồ thị cho từng hàm, dự đoán từng nút [TL] trang 5 | TL-18 | Khớp |
| P-04 | Mục 1 | Nút là cây AST con, cạnh nền là CFG [TL] trang 1, 3 | TL-01, TL-11 (và TL-04, trang 2) | Khớp |
| P-04 | Mục 1, 3.1 | Child-sum Tree-LSTM (Tai 2015), học cú pháp trước khi truyền thông điệp [TL] trang 2, 3 | TL-05, TL-06 | Khớp |
| P-04 | Mục 1 | So với 4 GNN (Li 2015, Kipf & Welling 2016, Veličković 2017, Brody 2021) [TL] trang 4, 6 | TL-15 (trang 4), TL-25 (trang 6, mục tham khảo của Brody) | Khớp. Trang 6 chỉ có mục tham khảo của Brody, không có của 3 bài kia |
| P-04 | Mục 1 | Đối chứng tĩnh mức chi tiết (Tikhomirov 2018, Feist 2019) [TL] trang 2, 4 | TL-07 (trang 2), TL-14 (trang 4) | Khớp. Trang 2 chỉ nói "two popular static analysis-based approaches", tên ở trang 4 |
| P-04 | Mục 1 | BSP_SC: Child-Sum, x = 100 (InferCode), h = 150, lấy trung bình, Adam lr 0,01 [NTC] | NTC-06, NTC-07 | Khớp |
| P-04 | Mục 1 | BSP_SC "chia 80/10/10 **theo thứ tự**" [NTC] | NTC-07 | **Không khớp**: BSP_SC có `random.shuffle` trước khi cắt. Cần sửa (xem 7.3) |
| P-04 | Mục 1, 7.3 | Precision 91,40%, Recall 89,77%, reentrancy cấp hợp đồng, trang 5 | TL-20 | Khớp |
| P-04 | Mục 3.1 | Cây trước, đồ thị sau, trang 3 [TL] | TL-06 | Khớp |
| P-04 | Mục 3.1 | Zhou 2019 được bài báo trích ở trang 3 | TL-24 | Khớp |
| P-04 | Mục 3.1 | Readout trung bình như BSP_SC [NTC] | NTC-07 | Khớp (`AvgPooling`) |
| P-04 | Mục 5.1 | "Không chia theo thứ tự tệp như BSP_SC [NTC]" | NTC-07 | **Không khớp** về mô tả BSP_SC. Quyết định của nhóm (chia theo nhóm) vẫn đúng, vì BSP_SC chia theo từng đồ thị nên vẫn rò rỉ giữa các hàm cùng hợp đồng |
| P-04 | Mục 6.1 | `d_x = 100`, `d_h = 150`, lr 0,01 theo BSP_SC [NTC] | NTC-07 | Khớp |
| P-04 | Mục 7.5 | `calculate_metrics()` của BSP_SC đếm nhầm FP thành FN | NTC-08 | Khớp (đọc trực tiếp mã) |

Không đặc tả nào mô tả nội dung Fig. 11 hay Table 4. P-04 chỉ nhắc tới việc bản in không có Fig. 11.

### 7.2. Đối chiếu trích dẫn với nguồn

- **Toàn bộ 25 dòng TL** (không chỉ 5 dòng ngẫu nhiên) được đối chiếu tự động với văn bản tách từ S1:
  - mỗi đoạn trích được chuẩn hóa chữ thường và khoảng trắng rồi tìm trong đúng trang ghi ở sổ;
  - tổng cộng 44 cụm được kiểm tra: 38 cụm của các dòng TL (một dòng có thể có nhiều cụm) đều khớp đúng trang;
  - 6 cụm phụ kiểm tra cách P-04 ghi trang. 4 cụm khớp. 2 cụm ("Kipf" ở trang 6, "Feist" ở trang 2) không có ở trang đó; bảng 7.1 đã giải thích: P-04 ghi gộp hai trang và vẫn đúng.
- Đọc ngữ cảnh bằng mắt 5 dòng:
  - **TL-07 / TL-14**: Tikhomirov ở trang 2 nằm trong danh sách phương pháp phát hiện chung; tên hai baseline tĩnh chỉ có ở trang 4;
  - **TL-24**: Zhou 2019 ở trang 3, trong câu về CPG + GNN;
  - **TL-25**: Brody 2021 ở trang 6, tiêu đề "How attentive are graph attention networks?";
  - **TL-20**: hai số 89,77% và 91,40% ở trang 5, câu ngay sau "Table 4";
  - **TL-13**: số dòng câu lệnh ở trang 4.
- 4 dòng NTC (NTC-06, 07, 08, 13) được đọc lại trực tiếp trên mã BSP_SC. Kết quả là phát hiện lỗi ở NTC-07.

### 7.3. Việc cần người khác làm sau đối chiếu

| Việc | Ai | Ghi chú |
| --- | --- | --- |
| Sửa P-04 mục 1 (dòng "Mã BSP_SC … chia 80/10/10 theo thứ tự") và mục 5.1 ("Không chia theo thứ tự tệp như BSP_SC") thành "xáo ngẫu nhiên không seed rồi cắt 80/10/10 theo từng đồ thị" | C – Danh (chủ P-04) | Không đổi quyết định của nhóm, chỉ sửa mô tả cách làm của tác giả |
| Sửa P-04 mục 2: đường dẫn đặc tả P-02 nay là `implement/docs/specs/sbp-label-spec.md` | C – Danh | Đường dẫn cũ chỉ còn đúng tới khi P-02 được gộp |
| Kế hoạch mục A.6 (dòng "Công cụ trong mã của tác giả …") cũng ghi "chia 80/10/10 theo thứ tự, không xáo trộn" | Nhóm quyết định | Sổ không tự sửa kế hoạch (quy tắc AGENTS.md mục 7); sổ là nguồn đúng |

## 8. Căn cứ chọn nhánh rubric

**Quyết định của nhóm [ĐX]:** theo nhánh **"bài báo không có mã nguồn chia sẻ công khai"** của `Project.md` (S3, tiêu chí 3). Nhóm tự hiện thực ba thành phần chính: xây dữ liệu bằng SBP, đồ thị mã AST + CFG, mô hình SS-GNN. Phạm vi là lỗi reentrancy, có dùng bộ dữ liệu công khai của tác giả. Kế hoạch đã bỏ yêu cầu hỏi giảng viên; nhóm tự chốt và trình bày căn cứ dưới đây trong báo cáo.

**Căn cứ:**

| # | Căn cứ | Mã |
| --- | --- | --- |
| 1 | Không tìm thấy mã SS-GNN ở bất kỳ đâu: không có trong BSP_SC, repo `SC_BSP_VDR` rỗng, tìm trên GitHub theo "SS-GNN", "syntax sensitive", "tree-lstm solidity" không thấy repo liên quan | NTC-06, NTC-09, kế hoạch A.6 |
| 2 | BSP_SC chỉ là một phần pipeline: có Tree-LSTM nhưng **không có GNN trên CFG**, thiếu module `sol_analyzer.*` nên không chạy được nguyên trạng | NTC-06, NTC-14 (đọc trực tiếp mã) |
| 3 | BSP_SC không ghi là mã của bài báo: mô tả "work3", không có README mô tả bài báo, không có giấy phép, cập nhật lần cuối 23/09/2022 | S6, NTC-06 |
| 4 | Toàn văn không có bản mở. Bản nhóm có được từ 08/12/2026 không trỏ tới mã (căn cứ 6) | NTC-01, S15 |
| 5 | Cái công khai và có liên hệ với bài báo là **bộ dữ liệu**, không phải mã mô hình | NTC-02, NTC-12 |
| 6 | Toàn văn: mục Data availability ghi "Data will be made available on request"; mục 5.2.1 chỉ trỏ `sbp_dataset` cho "the smart contracts of our dataset". Không có liên kết tới mã mô hình | TLT-24, TLT-15 |

**Bằng chứng ngược và vì sao không đổi quyết định:**

- **S10 (Ressi và cộng sự) đánh dấu bài là "có mã" (NTC-10).** Bảng đó không chỉ ra repo nào. Kho duy nhất tìm thấy là dữ liệu (S5) và một phần pipeline không chạy được (S6). Nguồn này cũng tự mâu thuẫn ở chỗ khác.
- **S12 ghi "available" (NTC-12).** Mục đó trỏ tới `sbp_dataset`, tức dữ liệu, không phải mã.

**Khi nào xem lại:** tìm thấy mã SS-GNN chạy được. Toàn văn đã đọc ngày 08/12/2026: mục Data availability không trỏ tới mã, nên quyết định giữ nguyên. Khi đó áp dụng dòng "Tìm thấy mã SS-GNN chạy được" ở bảng điều chỉnh có điều kiện, mục A.7 của kế hoạch.

**Cách trình bày trong báo cáo (R-04, R-05):**
- nêu quyết định và 6 căn cứ trên kèm mã;
- nói rõ nhóm có **tận dụng** dữ liệu và tham khảo mã của tác giả (NTC), nhưng phần SBP, đồ thị và mô hình là tự hiện thực theo đặc tả P-02, P-03, P-04.

## 9. Xin toàn văn

| Kênh | Trạng thái | Ghi chú |
| --- | --- | --- |
| Thư viện trường, qua "Access through your organization" trên ScienceDirect (TL-23) | **Không cần nữa**: đã có toàn văn (S15, C – Danh cung cấp 08/12/2026) | Lưu PDF ngoài Git (bản quyền Elsevier), chỉ ghi số trang vào sổ |
| Email tác giả liên hệ | Chưa gửi — **A – Nhi cần tự gửi** | Lấy địa chỉ email từ trang bài báo trên ScienceDirect (bản PDF tóm tắt không có). Không đoán địa chỉ. |
| ResearchGate (yêu cầu toàn văn) | Chưa thử | Cần tài khoản cá nhân |

Kết quả xin toàn văn không chặn các việc sau. Mọi chỗ chưa có căn cứ đã mang nhãn ĐX/CXM (rủi ro R9 của kế hoạch). Khi có toàn văn, làm theo mục 11.

**Thư đề xuất gửi tác giả** (tiếng Anh):

> Subject: Request for full text — "Fine-grained smart contract vulnerability detection by heterogeneous code feature learning and automated dataset construction" (JSS 209, 111919)
>
> Dear Dr. Cai and co-authors,
>
> We are undergraduate students studying your JSS 2024 paper for a course project on smart contract vulnerability detection. Our university does not provide access to the full text. Would you be willing to share an author copy for study purposes? We would also be grateful to know whether the SS-GNN implementation is publicly available, and whether `sbp_dataset_src_6K.tar.gz` on GitHub contains statement-level labels or source code only.
>
> Thank you very much for your time.

## 10. Danh sách cần xác minh (CXM) và người theo dõi

Mỗi mục có một người theo dõi. Mục CXM trong các đặc tả (P-02 mục 14, P-03 mục 11, P-04 mục 9) đều ánh xạ được vào bảng này.

| Mã | Điểm cần xác minh | Người theo dõi | Việc bị ảnh hưởng | Nguồn có thể trả lời |
| --- | --- | --- | --- | --- |
| CXM-01 | **Đã trả lời** (TLT-01, TLT-20): 7 loại lỗ hổng, 3 kiểu SBP. Danh sách loại lỗ hổng và SBP tương ứng | A – Nhi | P-02, D-03, X-04 | Toàn văn mục 2–3 |
| CXM-02 | Quy tắc nhận diện, gỡ SBP và chọn câu lệnh nhận nhãn | A – Nhi | P-02, D-03, D-04, D-05 | Toàn văn mục 3; S6 |
| CXM-03 | **Trả lời một phần** (TLT-02, TLT-03): gỡ modifier bằng cách xóa lời gọi modifier; bài báo không nói câu lệnh nào của hàm nhận nhãn khi gỡ modifier. Bài báo gán nhãn reentrancy ở câu lệnh lời gọi hay ở nút modifier (NTC-04 cho thấy ở `v_modifier`); tác giả xử lý modifier trong đồ thị thế nào (NTC-13) | A – Nhi | P-02, P-03, D-10, X-07 | Toàn văn mục 3–4; tệp nén S5 |
| CXM-04 | **Trả lời một phần** (TLT-15): 6.000 hợp đồng Etherscan, solc 0.5–0.8; toàn văn **không** mô tả lọc trùng hay chia tập. Nguồn dữ liệu, cách lọc trùng và chia tập của bài báo (mã BSP_SC xáo ngẫu nhiên rồi cắt theo đồ thị, NTC-07) | C – Danh | D-06, P-04 | Toàn văn mục 5 |
| CXM-05 | **Đã trả lời** (TLT-04 … TLT-06): CFG + def-use, có hướng, thêm `v_fun`/`v_loop`. Định nghĩa nút và cạnh, các loại cạnh ngoài CFG (NTC-14 gợi ý có luồng dữ liệu), cách xử lý từng cấu trúc Solidity | B – Trường | P-03, G-02, G-03, X-05 | Toàn văn mục 4; S6 |
| CXM-06 | **Trả lời gần hết** (TLT-08 … TLT-12, TLT-17): GCN với attention theo loại câu lệnh, d_h 64. Bài báo không nói số lớp, số đầu, hàm mất mát (mục 14). Kiến trúc SS-GNN: vị trí Tree-LSTM, GNN nền, số lớp, kích thước, hàm mất mát | C – Danh | P-04, M-02 | Toàn văn mục 4–5 |
| CXM-07 | **Trả lời một phần** (TLT-17, TLT-19 … TLT-21): siêu tham số, kết quả mức câu lệnh. Phần Table 4 vẫn theo quy tắc ở mục 1. Siêu tham số, bảng kết quả đầy đủ, kết quả mức câu lệnh, giá trị F1 ở Table 4 | C – Danh | R-03 | Toàn văn mục 5–6 |
| CXM-08 | **Đã trả lời** (TLT-16): Smartcheck và Slither; cấu hình công cụ của tác giả vẫn không có. Tikhomirov 2018 có phải SmartCheck, Feist 2019 có phải Slither (suy từ tên tác giả và năm); cấu hình công cụ của tác giả | B – Trường | E-03 | Toàn văn, danh mục tham khảo đầy đủ |
| CXM-09 | **Đã trả lời** (TLT-14): toàn văn nêu đủ bốn tên GGNN, GCN, GAT, GATv2. Câu hỏi cũ: tên 4 GNN (trước đó suy từ trích dẫn TL-15; chỉ GATv2 có căn cứ ở TL-25) | C – Danh | X-01 | Toàn văn mục 6; danh mục tham khảo đầy đủ |
| CXM-10 | "Lines of vulnerable statements" (TL-13) đếm câu lệnh nhiều dòng thế nào | A – Nhi | D-08 | Toàn văn mục 5 |
| CXM-11 | **Đã trả lời** (TLT-24): "Data will be made available on request". Mục Data availability; BSP_SC có phải mã chính thức của bài báo không | A – Nhi | Nhánh rubric (mục 8) | Toàn văn; email tác giả |
| CXM-12 | **Đã trả lời** (D-10): NTC-03, NTC-17. Tệp nén của S5: tên, dung lượng, chỉ có mã nguồn hay có cả nhãn; số hợp đồng | A – Nhi | D-01, D-10 | Tải tệp (D-01); đọc tệp (D-10) |
| CXM-13 | **Đã trả lời** (TLT-20): mức câu lệnh xét 7 loại, reentrancy là một. Bài báo xét 7 loại lỗ hổng hay chỉ reentrancy ở mức dòng (S10 tự mâu thuẫn) | A – Nhi | R-04, phạm vi | Toàn văn mục 5–6 |
| CXM-14 | **Đã trả lời** (TLT-07): có, cho nút AST và loại câu lệnh. Tác giả có dùng embedding InferCode cho token AST trong mô hình của bài báo không (có trích dẫn ở TL-21, có trong BSP_SC theo NTC-06); cách chuẩn hóa token | C – Danh | P-03, P-04 | Toàn văn mục 4–5 |
| CXM-15 | Nội dung Fig. 11 (khung phương pháp) và Table 4 (kết quả cấp hợp đồng). Toàn văn S15 có cả hai, nhưng quy tắc ở `AGENTS.md` mục 7 vẫn cấm mô tả; nhóm cần quyết định có bỏ quy tắc không | C – Danh | R-03 | Quyết định của nhóm. Cho tới khi đó thì **không mô tả** |

## 11. Việc phải làm khi có toàn văn

| Mục của bài báo (TL-17) | Đọc để trả lời | Cập nhật |
| --- | --- | --- |
| 2. Bối cảnh SBP | CXM-01 | Đổi NTC-10 thành TL; P-02 mục 1 |
| 3. Xây dữ liệu | CXM-02, CXM-03, CXM-10 | P-02 (R1a, R1b, L1), D-03, D-04, D-05; P-02 mục 10 |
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
| 02/12/2026 | Chuyển sổ vào `implement/docs/`. Đối chiếu đủ 3 đặc tả P-02, P-03, P-04 (mục 7.1). Đối chiếu tự động mọi trích dẫn TL với PDF. Thêm TL-24, TL-25. Đọc trực tiếp mã BSP_SC (commit `46efe56`): xác nhận NTC-06, NTC-08; **sửa NTC-07** (BSP_SC có xáo dữ liệu); thêm NTC-13, NTC-14. Thay mục "xin ý kiến giảng viên" bằng mục 8 "Căn cứ chọn nhánh rubric" theo kế hoạch mới. Ghi tên người theo dõi cho mọi CXM. | A – Nhi (AI agent hỗ trợ) |
| 03/12/2026 | R-04: thêm TL-26 … TL-35 (bối cảnh, hai nhóm phương pháp, chi tiết hai thách thức); 31 cụm trích của 10 dòng mới được đối chiếu tự động với văn bản tách từ S1 (pypdf, từng trang): 31/31 khớp đúng trang. Bản in chỉ có chữ "reentrancy" ở trang 5. Thêm nguồn S13, S14 và NTC-15, NTC-16 cho cơ chế reentrancy và vụ DAO, vì bản in không nói vụ theDAO thuộc loại lỗ hổng nào (TL-27). | A – Nhi (AI agent hỗ trợ) |
| 06/12/2026 | D-10: kiểm tra lại NTC-03 (đúng tên, dung lượng, sha256); thêm NTC-17 (nội dung tệp nén, cách nhãn gắn với id AST, `nonReentrant` ở `ModifierInvocation`); đóng CXM-12. | A – Nhi (AI agent hỗ trợ) |
| 08/12/2026 | E-04: đọc toàn văn S15 (mục 2.2–7, Data availability). Thêm S15, mục 13 (TLT-01 … TLT-25) và mục 14 (khác biệt giữa mã của nhóm và bài báo, tác động). Đóng CXM-01, 05, 08, 09, 11, 13, 14; trả lời một phần CXM-03, 04, 06, 07. Sửa mục 5, 6, 8, 9 theo toàn văn. | C – Danh (AI agent hỗ trợ) |
| 11/12/2026 | R-06: thêm S16, S17 và NTC-18, NTC-19 (reentrancy vẫn gây thiệt hại năm 2025) cho Q32 của ngân hàng câu hỏi và slide dự phòng. Hai trang được đọc trực tiếp qua công cụ tải trang của AI agent. | Danh (AI agent hỗ trợ) |

## 13. Đối chiếu với toàn văn (S15) [TL]

Đọc trực tiếp S15 ngày 08/12/2026: mục 2.2, 3, 4, 5, 6.2, 6.3, 7.2 và Data availability. Số trang là số in ở đầu trang (trùng số trang của tệp). Đoạn trích giữ nguyên tiếng Anh. Theo mục 1, bảng không mô tả Fig. 11 và Table 4.

| Mã | Khẳng định | Trang | Trích nguyên văn (rút gọn) | Dùng ở |
| --- | --- | --- | --- | --- |
| TLT-01 | Ba kiểu áp dụng SBP: gọi API an toàn, modifier an toàn, kiểm tra `gasleft()` trong vòng lặp | 5 | "there are three common types of applying security best practices" | P-02; đóng CXM-01 cùng TLT-20 |
| TLT-02 | Reentrancy được bảo vệ bằng modifier (Table 2 viết `noReentrant`, mục 2.2 viết `nonReentrant`); gỡ bằng cách xóa lời gọi modifier | 4, 5 | "we just directly remove it from where they are called" | P-02, D-03 |
| TLT-03 | Đoạn mã đã gỡ SBP nhận nhãn vulnerable, phần còn lại neutral. Bài báo không nói câu lệnh nào trong hàm nhận nhãn khi SBP là modifier | 5, 9 | "The code fragments that have been stripped of security best practices will be labeled as ''vulnerable''"; "The statement which applied the security best practice will be conducted SBP stripping and labeled 'vulnerable'" | P-02 (quy tắc L1 vẫn là ĐX); CXM-03 |
| TLT-04 | Đồ thị mã: CFG của Slither làm nền, thêm luồng dữ liệu theo chuỗi define-use; cạnh có hướng | 6, 7 | "Slither …, to generate the control flow graph (CFG), which serves as the foundation for the code graph"; "we extract the data flow between statements through each variable's define-use chain"; "the directed edges indicating the control flows and data flows" | P-03; mục 14 (K1) |
| TLT-05 | Loại câu lệnh là `nodeType` của gốc cây AST con. `Assignment` tách thành State/Memory Assignment theo biến được gán; `FunctionCall` tách thành External/Internal FunctionCall bằng phân tích liên thủ tục | 6 | "we obtain each statement's type information from the 'nodeType' field of its AST subtree root node"; "the statement type will be 'Memory Assignment'"; "We will utilize interprocedural analysis to determine whether the called function interacts with external contracts" | `src/sbpvd/features/stmt_types.py`; mục 14 (K4) |
| TLT-06 | Hai loại nút ảo `v_fun`, `v_loop`, không có nội dung; cạnh có hướng **từ** mọi nút CFG **tới** `v_fun`, từ mọi nút trong một khối lặp tới `v_loop` của khối đó | 7 | "all the v_fun and v_loop type nodes have no contents"; "directed edges from all CFG nodes to this v_fun node"; "via directed edges from nodes inside the loop block to this v_loop node" | `stmt_types.virtual_layout`; mục 14 (K5) |
| TLT-07 | Embedding ban đầu lấy từ InferCode, cho mọi nút AST và cho loại câu lệnh | 7 | "we utilize the pre-trained program language model InferCode … to obtain the initial embedding vector for all nodes in statements' AST subtrees and also get the embedding for each statement's type" | P-04; mục 14 (K2); đóng CXM-14 |
| TLT-08 | Mô hình gồm ba phần: Tree-LSTM child-sum (cú pháp), lớp attention theo loại câu lệnh, lớp GCN (ngữ nghĩa); `h_i = [h_syn, h_sem]` | 7 | "(1) a child-sum tree-LSTM cell … (2) the statement type-based attention layer for attention score calculation, and (3) the GCN layer for semantic feature learning" | `src/sbpvd/models/ssgnn.py` |
| TLT-09 | Pt. 1: `h_sem_i = Σ_{j∈N(i)} δ(φ(h_type_i, h_type_j) W h_syn_j)`; δ là hàm kích hoạt, φ là hàm attention theo loại câu lệnh | 7 | "The φ(·) is the attention function, which calculates the attention score based on the statements' type. The W is the learnable weight of the GCN layer" | `TypeAttentionConv` |
| TLT-10 | Pt. 2: `h_syn_j` là trạng thái ẩn ở gốc cây AST con. Pt. 3 viết cổng theo `z_{k−1}` và trung bình trạng thái nhớ của nút con, khác dạng chuẩn của Tai 2015 | 8 | "the syntax feature of the AST subtree T_j can be extracted from its root node" | `src/sbpvd/models/treelstm.py`; mục 14 (K3) |
| TLT-11 | Pt. 4–5: `φ = (1/K) Σ_k α^k_ij`, với `α^k_ij` là softmax trên `N(i)` của `LeakyReLU(a_k^T [W h_type_i \| W h_type_j])` | 8 | "K is the number of attention heads"; "The attention weight is computed using a shared attention mechanism" | `TypeAttentionConv.attention` |
| TLT-12 | Pt. 6: bộ phân loại là MLP trên `[h_syn_i \| h_sem_i]` | 8 | "we utilize a multilayer perceptron (MLP) as the classifier, concatenating each node's syntax and semantic features" | đầu phân loại của `SSGNN` |
| TLT-13 | Pha phát hiện: dựng đồ thị như lúc huấn luyện; nút nào được dự đoán có lỗ hổng thì câu lệnh tương ứng bị báo | 9 | "if one node of these graphs is identified by the well-trained model as containing a potential vulnerability, this statement will be identified as a vulnerable one" | M-04, I-03 (nhóm so điểm với ngưỡng τ) |
| TLT-14 | Ba câu hỏi nghiên cứu; RQ3 so mô hình với GGNN, GCN, GAT, GATv2 ở mức câu lệnh | 9 | "To answer the RQ3, we chose four popular GNN models, including GGNN (Li et al., 2015), GCN (Kipf and Welling, 2016), GAT (Veličković et al., 2017), GATv2 (Brody et al., 2021)" | X-01; đóng CXM-09 |
| TLT-15 | Dữ liệu: 6.000 hợp đồng lấy qua API Etherscan, solc 0.5 tới 0.8; mã hợp đồng ở `sbp_dataset`. Không mô tả lọc trùng hay chia tập | 9 | "collect 6000 open-source smart contracts …, which are implemented with the Solidity version from 0.5 to 0.8"; "The smart contracts of our dataset are available at https://github.com/smartcontract-detect-yzu/sbp_dataset" | D-08; mục 14 (K9); CXM-04 |
| TLT-16 | Baseline: RQ1 gồm TMP, Peculiar, CBGRU, Smartcheck, Slither; RQ2 gồm Smartcheck và Slither | 9 | "Smartcheck (Tikhomirov et al., 2018) and Slither (Feist et al., 2019)" | E-03; đóng CXM-08 |
| TLT-17 | Thiết lập: PyTorch + DGL; embedding 100; lô 1024; Adamax; vector ẩn 64; lr khởi tạo bằng warmup tuyến tính; dropout 0,1. **Không** nói đơn vị của lô, lr đỉnh, số epoch, số lớp GNN, số đầu K, δ | 9 | "The embedding size for each node is 100; the batch size is 1024; the optimizer is ADAMAX; the size of the hidden feature vector size of each node is 64; the learning rate is initialized by the linear warmup strategy; the dropout is 0.1." | `configs/model/{ssgnn,b2,b3}.yaml`; mục 14 (K6–K8) |
| TLT-18 | Chỉ số A, P, R, F1 theo công thức chuẩn | 10 | "R = TP / (TP + FN)"; "P = TP / (TP + FP)" | E-01 |
| TLT-19 | Table 5, mức câu lệnh, gộp mọi loại lỗ hổng: SS-GNN A 96,95; R 90,31; P 91,22; F1 90,76 | 11 | Table 5 | R-03, chỉ làm bối cảnh (khác dữ liệu, nhãn, phạm vi) |
| TLT-20 | Table 6: 7 loại lỗ hổng ở mức câu lệnh (IO, ERC20-TOD, RE, UR, ULC, DosGL, AC); RE của SS-GNN R 89,77 (404/46) | 11 | Table 6 | R-03; đóng CXM-01, CXM-13 |
| TLT-21 | Table 7 (RQ3), F1: GCN 32,46; GGNN 84,52; GAT 75,52; GATv2 86,48; SS-GNN 90,76. Số không nhất quán: (a) P và R của SS-GNN ở Table 7 (90,31 / 91,22) đảo chỗ so với Table 5; (b) tính lại F1 từ P, R: GAT 78,53 (bài ghi 75,52), GCN 32,04 (bài ghi 32,46); (c) các mức "improving the state-of-the-art by 4.41%, 5.51%, 4.94%" khớp với mức tăng **tương đối** so với GATv2 (4,42; 5,52; 4,95), hiệu số tuyệt đối là 3,82; 4,77; 4,28 | 11, 12 | "our approach achieves a precision of 90.31%, improving the state-of-the-art by 4.41%, and a recall of 91.22%, improving the state-of-the-art by 5.51%" | X-01: chỉ dùng thứ tự và khoảng cách làm bối cảnh, không làm mục tiêu |
| TLT-22 | Lý do bài báo đưa ra cho RQ3: Tree-LSTM học cú pháp trong cây AST; attention dựa trên loại câu lệnh, không dựa trên nội dung nút như cổng của GGNN hay attention của GAT/GATv2 | 12 | "our attention score calculation method, which focuses on each statement's type rather than the content of the entire node" | X-01 (giả thuyết để kiểm) |
| TLT-23 | Các GNN đối chứng của RQ3 xem nội dung mỗi nút là chuỗi token của câu lệnh, tức đổi **cả** biểu diễn nút lẫn lớp GNN | 12 | "These baseline models treat each node's content as the token sequence of each statement and do feature learning just by gathering features from its neighboring nodes" | Thiết kế X-01 (P-04 mục 3.3) |
| TLT-24 | Data availability: dữ liệu cung cấp khi được yêu cầu; không nhắc tới mã | 13 | "Data will be made available on request." | Mục 8; đóng CXM-11 |
| TLT-25 | Mối đe dọa nội tại: danh sách SBP tổng hợp tay có thể thiếu, nên có mẫu bị gán nhãn sai | 12 | "Unperfect security best practice collection for some vulnerabilities may make our approach mislabel some samples" | R-01, E-05 |

## 14. Khác biệt giữa mã của nhóm và bài báo, và tác động khi đọc kết quả

Mô hình của nhóm theo TLT-05 … TLT-12 ở `arch: paper` (`src/sbpvd/models/ssgnn.py`, `configs/model/ssgnn.yaml`). Kiến trúc cũ (Tree-LSTM → GGNN, `configs/model/legacy/`) vẫn nạp và tái lập được. Bảng dưới ghi mọi chỗ còn khác.

| # | Điểm | Bài báo | Nhóm | Nhãn | Tác động |
| --- | --- | --- | --- | --- | --- |
| K1 | Cạnh def-use | Có (TLT-04) | Không có. `graph-v1` chuẩn hóa định danh thành vai trò (P-03), nên không dựng lại được chuỗi define-use từ đồ thị đã khóa | ĐX (giữ `data-v1`); X-05 là việc mở rộng | `h_sem` chỉ có luồng điều khiển và ngữ cảnh hàm/vòng lặp. Kết quả của nhóm là cận dưới cho phần ngữ nghĩa của bài báo |
| K2 | Embedding ban đầu | InferCode (TLT-07) | Embedding học từ đầu, từ vựng dựng từ train (d_x 100) | ĐX (P-04) | Không có tri thức tiền huấn luyện; B2 và B3 cùng chịu nên so sánh nội bộ vẫn công bằng |
| K3 | Công thức Tree-LSTM | Pt. 3 dùng `z_{k−1}` và trung bình `c_j` (TLT-10) | Child-sum theo Tai 2015 (tổng `h` của nút con, cổng quên riêng mỗi con), lấy ở gốc | ĐX | Pt. 3 không nhất quán với chính mô tả "summing all its sub-nodes hidden features" ở cùng trang; nhóm theo nguồn gốc bài báo trích (Tai 2015) |
| K4 | Phân loại External/Internal FunctionCall | Phân tích liên thủ tục (TLT-05) | Theo `call_kind` của G-03 (cú pháp, trong hàm); State/Memory Assignment theo `writes_state`. `ExpressionStatement` lấy theo `nodeType` của biểu thức bên trong. Bảng loại cố định `stmt-types-v1` | ĐX | Lời gọi tới hàm nội bộ mà hàm đó gọi ra ngoài bị xếp Internal; tín hiệu này chỉ còn trong cây AST của câu lệnh |
| K5 | Chiều cạnh tới nút ảo | Từ nút tới `v_fun`/`v_loop` (TLT-06) | `edge_direction: both` (thêm chiều ngược); `forward` giữ đúng chiều bài báo | ĐX | Theo đúng chiều, nút câu lệnh không bao giờ nhận thông tin từ `v_fun`, trái với động cơ ở trang 7. Có test chứng minh (`tests/test_ssgnn_paper.py`) |
| K6 | Số lớp L, số đầu K, δ, vòng tự thân, ma trận cho attention | Không nói (TLT-11, TLT-17) | L chọn trên validation trong {1, 2, 3}; K 4; δ ReLU; có vòng tự thân; ma trận `U_k` riêng cho attention vì vector loại khác cỡ với `h_syn` | ĐX | Ghi trong `configs/model/ssgnn.yaml` và P-04 mục 6.1 |
| K7 | Đơn vị của lô 1024 | Không nói (TLT-17) | 1024 đồ thị (hàm) mỗi lô | CXM | Với lô 1024 hàm, một epoch có khoảng 102 bước; warmup 1 epoch |
| K8 | lr đỉnh, số epoch, lịch học | Chỉ nói warmup tuyến tính (TLT-17) | Adamax; lr ∈ {0,002; 0,0005} chọn trên validation; warmup tuyến tính 1 epoch rồi giữ hằng; dừng sớm patience 10, tối đa 100 epoch | ĐX | 0,002 là lr mặc định của Adamax trong PyTorch |
| K9 | Dữ liệu và nhãn | 6.000 hợp đồng, solc 0.5–0.8, 7 loại lỗ hổng (TLT-15, TLT-20) | `data-v1`: chỉ reentrancy, nhãn L1 (P-02), lọc trùng và chia theo nhóm hợp đồng (D-06); có cả solc 0.4 | ĐX | Không so trực tiếp số của nhóm với Table 5–7 |
| K10 | Ngưỡng quyết định | Không nói | τ chọn trên validation (P-04 mục 4.3) | ĐX | Precision, Recall của nhóm phụ thuộc τ; PR-AUC thì không |
| K11 | Đối chứng RQ3 | GNN phổ biến trên nút là chuỗi token (TLT-23) | X-01: khung B2 (túi token mỗi câu lệnh) với lớp GNN đổi thành GCN, GGNN, GAT, GATv2 trên cùng đồ thị | ĐX | B2 so với `rq3-*` chỉ đổi lớp GNN; SS-GNN so với `rq3-*` đổi cả biểu diễn lẫn lớp GNN, giống Table 7 |
