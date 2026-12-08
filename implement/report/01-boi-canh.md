# 1. Bối cảnh và bài toán

> **R-04.** Phần này không cần kết quả thực nghiệm. Slide tương ứng: `implement/slides/01-boi-canh.md` (bổ sung sau khi R-04 xong; B – Trường làm thay A – Nhi).
>
> Nhãn nguồn: **[TL]** theo bài báo, kèm trang; **[NTC]** nguồn thứ cấp hoặc mã, dữ liệu của tác giả; **[ĐX]** nhóm đề xuất; **[CXM]** cần xác minh. Số trang là trang của bản in 8 trang trong `docs/` ở gốc repo. Bản in chỉ có trang tóm tắt của ScienceDirect, không phải toàn văn. Về sau nhóm có toàn văn; mã `TLT-xx` chỉ trang của toàn văn (sổ căn cứ mục 13). Mã như `TL-26` hay `NTC-15` tra ở sổ căn cứ `implement/docs/evidence-log.md`, kèm đoạn trích nguyên văn.

## 1.1. Hợp đồng thông minh và vì sao lỗ hổng nguy hiểm

Hợp đồng thông minh là chương trình viết bằng ngôn ngữ cấp cao như Solidity hoặc Vyper và chạy trên nền tảng blockchain. Hợp đồng có các tính chất như thực thi phi tập trung, không sửa được và ẩn danh, nên đã được dùng trong IoT, quản lý dữ liệu và tài chính [TL, trang 2; TL-26]. Solidity là ngôn ngữ chủ đạo, nên phần lớn nghiên cứu, kể cả bài báo, lấy hợp đồng viết bằng Solidity làm đối tượng [TL, trang 2; TL-28].

Như mọi chương trình, hợp đồng thông minh vẫn có lỗ hổng [TL, trang 2; TL-26]. Hậu quả thường nặng, vì hợp đồng hay giữ lượng lớn tài sản tiền mã hóa hoặc thông tin nhạy cảm [TL, trang 2; TL-27]. Bài báo lấy ví dụ vụ theDAO: tin tặc khai thác một lỗ hổng trong mã hợp đồng và lấy khoảng 70 triệu USD [TL, trang 2; TL-27]. Bản in không nói lỗ hổng đó thuộc loại nào. Theo tài liệu bảo mật của ethereum.org, vụ DAO năm 2016 là một vụ tấn công reentrancy, làm mất 3,6 triệu ETH [NTC-16].

Vì những lý do trên, bài báo coi việc phát hiện lỗ hổng trong hợp đồng thông minh là nhiệm vụ cấp bách [TL, trang 2; TL-27].

## 1.2. Lỗ hổng reentrancy

**Cơ chế.** Khi hợp đồng A gọi một hàm của hợp đồng B, hoặc gửi Ether cho B, A trao quyền điều khiển cho B. Vì vậy B có thể gọi ngược lại vào A trước khi lời gọi ban đầu kết thúc [NTC-15]. Nếu A chưa kịp cập nhật trạng thái trước lời gọi, lần gọi lại sẽ thấy trạng thái cũ.

**Ví dụ.** Hàm `withdraw` dưới đây lấy từ tệp mẫu demo của nhóm (`implement/demo/samples/d1_classic_reentrancy.sol`):

```solidity
contract ClassicBank {
    mapping(address => uint256) public balances;

    function deposit() external payable {
        balances[msg.sender] += msg.value;
    }

    function withdraw(uint256 amount) external {
        require(balances[msg.sender] >= amount, "insufficient");
        (bool ok, ) = msg.sender.call{value: amount}("");
        require(ok, "send failed");
        balances[msg.sender] -= amount;
    }
}
```

Một kịch bản tấn công [ĐX, suy từ cơ chế ở NTC-15]:

1. Kẻ tấn công triển khai hợp đồng X và gửi 1 ETH vào `ClassicBank` qua `deposit`.
2. X gọi `withdraw(1 ether)`. Điều kiện `require` đầu tiên đạt.
3. Lời gọi `msg.sender.call{value: amount}("")` gửi 1 ETH cho X. Hàm nhận tiền của X chạy và gọi lại `withdraw(1 ether)`.
4. Dòng trừ số dư ở cuối hàm chưa chạy, nên số dư của X vẫn là 1 ETH. `require` lại đạt và ngân hàng gửi thêm 1 ETH. Vòng này lặp tới khi ngân hàng hết tiền hoặc giao dịch hết gas.

Chỗ gây lỗi là **một câu lệnh cụ thể**: lời gọi ra ngoài đứng trước phép ghi trạng thái.

**Cách phòng.** Có hai cách phổ biến:

- **Checks-Effects-Interactions:** tương tác với hợp đồng khác là bước cuối của hàm, sau khi đã cập nhật trạng thái [NTC-15]. Ở ví dụ trên, chỉ cần chuyển dòng trừ số dư lên trước lời gọi.
- **Khóa loại trừ lẫn nhau (mutex):** một biến trạng thái được đóng khi hàm bắt đầu và mở khi hàm kết thúc; lần gọi lại gặp khóa đang đóng thì bị chặn. Ví dụ của ethereum.org viết khóa thành một modifier, tức đoạn mã bọc quanh thân hàm [NTC-16]. Mẫu dữ liệu công khai của tác giả có modifier `nonReentrant` [NTC-05].

Khóa chống gọi lại là một **SBP** (security best practice, cách làm an toàn được khuyến nghị). Cách xây dữ liệu của bài báo dựa trên các SBP như vậy (mục 1.5).

**Vì sao chọn reentrancy.** Theo bài báo, phần lớn phương pháp học sâu trước đây chỉ đánh giá trên bài toán phát hiện reentrancy [TL, trang 5; TL-19]. Nhóm chỉ làm reentrancy [ĐX, P-02], với hai loại SBP:

- **R1a:** modifier khóa chống gọi lại;
- **R1b:** khóa viết thẳng trong thân hàm.

Bài báo xét 7 loại lỗ hổng ở mức câu lệnh: IO, ERC20-TOD, RE (reentrancy), UR, ULC, DosGL, AC [TLT-20, trang 11 của toàn văn; trước đó nhóm chỉ biết qua nguồn thứ cấp NTC-10]. Phạm vi của nhóm vì vậy là phạm vi rút gọn so với bài báo: một trong bảy loại.

## 1.3. Các hướng phát hiện hiện có và mức chi tiết

Bài báo chia các phương pháp phát hiện lỗ hổng hợp đồng Solidity thành hai nhóm [TL, trang 2; TL-29]:

| Nhóm | Cách làm | Hạn chế bài báo nêu |
| --- | --- | --- |
| Dựa trên mẫu (pattern-based) | Phân tích tĩnh, ví dụ thực thi tượng trưng hoặc phân tích vết, rồi tìm các mẫu lỗ hổng định nghĩa sẵn trong mã | Mẫu do chuyên gia viết khó phủ các mẫu phức tạp và ca biên, nên dễ sai và tốn công người |
| Dựa trên học (learning-based) | Chuyển hợp đồng sang một biểu diễn (chuỗi, đồ thị) rồi dùng mô hình học sâu học mẫu lỗ hổng từ dữ liệu đã gán nhãn | Cần dữ liệu có nhãn tốt (mục 1.4) |

Mức chi tiết của kết quả khác nhau:

- **Cấp hợp đồng:** chỉ nói hợp đồng có lỗ hổng hay không.
- **Mức chi tiết (mức câu lệnh):** chỉ ra câu lệnh nào đáng ngờ.

Trong các phương pháp bài báo dùng để đối chứng, ba phương pháp học sâu chỉ hỗ trợ cấp hợp đồng. Chỉ hai phương pháp phân tích tĩnh hỗ trợ mức chi tiết [TL, trang 2; TL-07]. Phần tóm tắt của bài báo cũng nói việc dùng học sâu cho phát hiện mức chi tiết vẫn còn nhiều thách thức [TL, trang 1; TL-30]. Mục tiêu bài báo đặt ra là chỉ ra các câu lệnh nghi ngờ có lỗ hổng [TL, trang 4; TL-35].

**Vì sao cần mức câu lệnh [ĐX].** Bản in không nêu lý do này một cách trực tiếp. Nhóm lập luận như sau:

- Kết quả cấp hợp đồng chỉ cho biết hợp đồng có vấn đề. Người kiểm tra vẫn phải đọc từng hàm để tìm chỗ sai.
- Với reentrancy, chỗ cần sửa là một câu lệnh cụ thể, tức lời gọi ra ngoài đứng trước phép ghi trạng thái (mục 1.2). Biết đúng câu lệnh thì biết cần khóa hàm nào hoặc đổi thứ tự những câu lệnh nào.
- Kết quả mức câu lệnh kiểm chứng được: người đọc nhìn vào câu lệnh bị chỉ ra và xác nhận đúng hay sai. Ở cấp hợp đồng, một dự đoán "có lỗ hổng" có thể đúng nhưng vì lý do khác.

## 1.4. Hai thách thức bài báo nêu ra

Bài báo nêu hai thách thức khi dùng học sâu để phát hiện lỗ hổng mức chi tiết [TL, trang 3; TL-08].

**Thách thức 1: thiếu dữ liệu có đủ nhãn mức câu lệnh.** Muốn huấn luyện mô hình mức câu lệnh thì cần nhiều hợp đồng có nhãn ở từng câu lệnh. Bài báo cho rằng cả ba cách làm dữ liệu hiện có đều có hạn chế [TL, trang 3; TL-09, TL-31]:

| Cách làm dữ liệu | Hạn chế theo bài báo |
| --- | --- |
| Gán nhãn tay | Tốn nhiều công, cần người có chuyên môn đọc từng hợp đồng |
| Gán nhãn bằng công cụ phát hiện | Không sinh được nhãn mức câu lệnh, do giới hạn của các công cụ hiện có |
| Chèn lỗ hổng theo khuôn mẫu | Không phủ hết các dạng của một loại lỗ hổng; mã chèn vào tách khỏi ngữ cảnh của mã thật nên có thể không phản ánh đúng hợp đồng thực tế |

Theo bài báo, cả ba cách đều không cân bằng được công gán nhãn và chất lượng nhãn mức câu lệnh [TL, trang 3; TL-31].

**Thách thức 2: bỏ qua sự khác loại giữa đặc trưng cú pháp và đặc trưng ngữ nghĩa.**

- Đặc trưng cú pháp của một câu lệnh có dạng cây, nằm trong AST (cây cú pháp trừu tượng của mã).
- Đặc trưng ngữ nghĩa nằm ở quan hệ giữa các câu lệnh, có dạng đồ thị, ví dụ CFG (đồ thị luồng điều khiển) [TL, trang 3; TL-11].

Các công trình trước dùng CPG (code property graph) với GNN (mạng nơ-ron đồ thị) [TL, trang 3; TL-24]. CPG gộp AST vào PDG (đồ thị phụ thuộc chương trình): cây AST con của mỗi câu lệnh được đổi thành đồ thị rồi gắn vào nút tương ứng của PDG [TL, trang 3; TL-32]. Sau đó GNN truyền thông tin giữa các nút theo cạnh. Cây có thứ bậc, đi từ lá lên gốc. Bài báo cho rằng gom thông tin theo láng giềng như vậy sẽ phá cấu trúc cây vốn có của đặc trưng cú pháp [TL, trang 3; TL-32].

## 1.5. Hướng giải của bài báo

Phần này chỉ tóm lược. Cách nhóm hiện thực từng thành phần nằm ở các phần sau.

**Với thách thức 1: xây dữ liệu dựa trên SBP.** Các SBP được cộng đồng lập trình viên hợp đồng thông minh chấp nhận rộng rãi. Nhận định gốc của bài báo là: câu lệnh được SBP bảo vệ phản ánh hiểu biết của lập trình viên về những câu lệnh có thể bị tấn công [TL, trang 3; TL-33]. Từ đó bài báo xây dữ liệu như sau:

- định vị và gỡ SBP khỏi mã để khôi phục dạng mã gốc dễ bị tấn công, rồi gán nhãn [TL, trang 2; TL-03];
- câu lệnh được SBP bảo vệ nhận nhãn vulnerable; đoạn mã không có SBP nào nhận nhãn neutral [TL, trang 3; TL-10].

Phần 2 trình bày cách nhóm hiện thực ý tưởng này.

**Với thách thức 2: đồ thị mã và mô hình SS-GNN.**

- **Đồ thị mã:** nút là cây AST con của từng câu lệnh, cạnh theo CFG [TL, trang 1, 2; TL-01, TL-04]. Bài báo tránh gộp thẳng AST vào đồ thị mã. Thay vào đó, nội dung mỗi nút được thay bằng cây AST con của câu lệnh tương ứng, để giữ nguyên cấu trúc cây của đặc trưng cú pháp [TL, trang 3; TL-34].
- **SS-GNN** (syntax-sensitive GNN): thêm một ô child-sum Tree-LSTM (Tai và cộng sự, 2015) vào GNN [TL, trang 2, 3; TL-05]. Ô này học đặc trưng cú pháp từ cây **trước khi** các nút kề nhau truyền thông tin cho nhau [TL, trang 3; TL-06].

Phần 3 trình bày đồ thị mã; phần 4 trình bày mô hình.

Bản in không có hình, bảng hay công thức. Mọi chi tiết cài đặt đều do nhóm tự thiết kế [ĐX] và ghi trong ba đặc tả:

- P-02 `implement/docs/specs/sbp-label-spec.md`: SBP nào được nhận, cách gỡ, câu lệnh nào nhận nhãn;
- P-03 `implement/docs/specs/code-graph-spec.md`: nút, cạnh, token của đồ thị;
- P-04 `implement/docs/specs/model-eval-protocol.md`: kiến trúc, huấn luyện, cách đo.

## 1.6. Phát biểu bài toán

Bài báo mô hình hóa phát hiện lỗ hổng mức chi tiết thành **bài toán phân loại nút** trên đồ thị mã [TL, trang 4; TL-12]. Đồ thị được dựng cho từng hàm, mô hình dự đoán cho từng nút, và cách làm gồm pha huấn luyện và pha phát hiện [TL, trang 5; TL-18]. Phát biểu cụ thể dưới đây là của nhóm [ĐX], theo ba đặc tả P-02, P-03, P-04.

**Đầu vào [ĐX, P-03].** Mỗi hàm Solidity có thân được biểu diễn thành một đồ thị G = (V, E):

- V gồm một nút cho mỗi câu lệnh, cộng hai nút ảo ENTRY và EXIT. Với câu lệnh điều khiển (`if`, `while`, `for`, `do-while`, `try`), nút chỉ giữ phần đầu, ví dụ điều kiện; thân của nó là các nút riêng.
- Mỗi nút câu lệnh mang cây AST con của câu lệnh đó. Tên do người viết mã đặt được thay bằng token vai trò như `STATE_VAR` (biến trạng thái), `LOCAL_VAR` (biến cục bộ), `PARAM` (tham số).
- E là các cạnh luồng điều khiển giữa các câu lệnh, gồm 8 loại.

**Nhãn [ĐX, P-02].** Mỗi nút câu lệnh v có nhãn y(v) ∈ {0, 1}. Nút ảo mang nhãn −1 và bị bỏ qua khi huấn luyện và khi đánh giá. Luật gán nhãn L1:

- trong một hàm vừa được gỡ khóa chống gọi lại, mỗi câu lệnh chứa lời gọi ra ngoài nhận nhãn 1;
- mọi câu lệnh khác của hàm đó, và mọi câu lệnh của hàm vốn không có khóa, nhận nhãn 0.

**Đầu ra [ĐX, P-04].** Với mỗi nút câu lệnh v, mô hình cho:

- điểm p(v) ∈ [0, 1], là xác suất v có nhãn 1;
- nhãn dự đoán ŷ(v) = 1 nếu p(v) ≥ τ, ngược lại 0.

Ngưỡng τ được chọn trên tập validation, không chọn trên tập test.

**Ví dụ có nhãn 1.** Fixture F02 (`implement/tests/fixtures/sbp/f02_r1a_bool_custom_name.sol`) có hàm `claim` được khóa bằng modifier `noReentrancy` (loại R1a):

```solidity
modifier noReentrancy() {
    require(!locked, "no reentrancy");
    locked = true;
    _;
    locked = false;
}

function claim() public noReentrancy {
    uint256 amount = owed[msg.sender];
    rewardToken.transfer(msg.sender, amount);
    owed[msg.sender] = 0;
}
```

Gỡ `noReentrancy` khỏi `claim` cho ra mẫu cần học. Bảng dưới là đồ thị của mẫu này, do bộ dựng đồ thị của nhóm sinh ra; kết quả giống nhau trên solc 0.4.26 và 0.8.34. Nhãn lấy từ tệp kết quả mong đợi `implement/tests/fixtures/sbp/expected_labels.json`.

| Nút | Câu lệnh | Token của cây AST con | Nhãn y |
| --- | --- | --- | --- |
| 0 | ENTRY | — | −1 (bỏ qua) |
| 1 | `uint256 amount = owed[msg.sender];` | `uint`, `STATE_VAR`, `sender`, `msg` | 0 |
| 2 | `rewardToken.transfer(msg.sender, amount);` | `functionCall`, `transfer`, `STATE_VAR`, `sender`, `msg`, `LOCAL_VAR` | **1** |
| 3 | `owed[msg.sender] = 0;` | `=`, `STATE_VAR`, `sender`, `msg`, `0` | 0 |
| 4 | EXIT | — | −1 (bỏ qua) |

Cạnh của đồ thị nối tuần tự 0 → 1 → 2 → 3 → 4. Một mô hình tốt phải cho p(2) cao, còn p(1) và p(3) thấp. Câu lệnh 3 ghi trạng thái sau lời gọi, nhưng vẫn nhận nhãn 0, vì L1 chỉ đặt nhãn ở câu lệnh chứa lời gọi ra ngoài.

**Nhãn nói gì và không nói gì [ĐX, P-02 mục 6, 11].**

- Nhãn 1 chỉ nói rằng lập trình viên đã thấy câu lệnh này cần khóa. Nó không có nghĩa câu lệnh chắc chắn khai thác được.
- Nhãn 0 không có nghĩa câu lệnh đã được chứng minh an toàn. Ví dụ, hàm `withdraw` của `ClassicBank` ở mục 1.2 không có khóa. Nếu nằm trong dữ liệu, mọi câu lệnh của nó sẽ mang nhãn 0, dù hàm này có lỗ hổng thật.

Như vậy, mô hình học cách đoán chỗ mà một lập trình viên cẩn thận sẽ đặt khóa. Phần 2 phân tích độ nhiễu của nhãn trên dữ liệu thật.

**Cách đo [ĐX, P-04 mục 7].** Kết quả được đo ở ba mức:

| Mức | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| Câu lệnh | Mọi nút câu lệnh | Mô hình chỉ đúng câu lệnh đến đâu |
| Tập ứng viên | Nút câu lệnh có lời gọi ra ngoài | Phần khó: phân biệt lời gọi cần khóa với lời gọi không cần |
| Hợp đồng | Một hợp đồng trong một biến thể của tệp; nhãn 1 nếu có ít nhất một câu lệnh nhãn 1, điểm là điểm cao nhất của các câu lệnh | Cùng đơn vị với các phương pháp chỉ làm cấp hợp đồng |

Chỉ số chính là Precision, Recall, F1, và PR-AUC với phương pháp có điểm liên tục. Nhóm không dùng accuracy đứng một mình, vì số câu lệnh nhãn 1 ít hơn nhiều so với nhãn 0. Dữ liệu, luật nhãn và đơn vị đánh giá của nhóm khác bài báo, nên kết quả không so trực tiếp được với số của bài báo. Phần 4 giải thích chi tiết.

## 1.7. Phạm vi của nhóm và nhánh rubric

**Quyết định [ĐX].** Tiêu chí 3 và 4 của yêu cầu đồ án (`docs/Project.md`) có hai nhánh, tùy bài báo có mã nguồn chia sẻ công khai hay không. Nhóm theo nhánh **"bài báo không có mã nguồn chia sẻ công khai"**. Nhóm tự hiện thực ba thành phần chính: xây dữ liệu bằng SBP, đồ thị mã AST + CFG và mô hình SS-GNN, trong phạm vi lỗ hổng reentrancy.

**Căn cứ** (sổ căn cứ, mục 8):

| # | Căn cứ | Mã |
| --- | --- | --- |
| 1 | Không tìm thấy mã SS-GNN ở đâu: không có trong repo BSP_SC của tác giả; repo `SC_BSP_VDR` rỗng; tìm trên GitHub theo "SS-GNN", "syntax sensitive", "tree-lstm solidity" không thấy repo liên quan | NTC-06, NTC-09; kế hoạch mục A.6 |
| 2 | BSP_SC chỉ là một phần pipeline: có Tree-LSTM nhưng không có GNN trên CFG; thiếu module `sol_analyzer.*` nên không chạy được nguyên trạng | NTC-06, NTC-14 |
| 3 | BSP_SC không ghi là mã của bài báo: mô tả repo là "work3", không có README mô tả bài báo, không có giấy phép, cập nhật lần cuối 23/09/2022 | NTC-06 |
| 4 | Toàn văn không có bản truy cập mở. Bản nhóm có được về sau không trỏ tới mã (căn cứ 6) | NTC-01 |
| 5 | Thứ được công khai và có liên hệ với bài báo là bộ dữ liệu `sbp_dataset`, không phải mã mô hình | NTC-02, NTC-12 |
| 6 | Toàn văn: mục Data availability ghi "Data will be made available on request"; mục 5.2.1 chỉ trỏ `sbp_dataset` cho mã hợp đồng của bộ dữ liệu. Không có liên kết tới mã mô hình | TLT-24, TLT-15 |

**Bằng chứng ngược.** Một bài tổng hợp (Ressi và cộng sự) đánh dấu bài báo là "có mã" [NTC-10], nhưng không chỉ ra repo nào. Danh mục defect-datasets ghi "available" [NTC-12], nhưng mục đó trỏ tới `sbp_dataset`, tức dữ liệu. Hai nguồn này không đủ để đổi quyết định.

**Phần tận dụng của tác giả [NTC].** Nhóm dùng bộ dữ liệu công khai `sbp_dataset` làm nguồn hợp đồng, và đọc mã BSP_SC để tham khảo. Nhóm không phát hành lại dữ liệu này vì repo không có giấy phép. Phần SBP, đồ thị và mô hình do nhóm tự hiện thực theo đặc tả P-02, P-03, P-04.

**Khi nào xem lại.** Nếu tìm thấy mã SS-GNN chạy được, nhóm xem lại quyết định này theo mục A.7 của kế hoạch. Toàn văn đã đọc: mục Data availability không trỏ tới mã, nên quyết định giữ nguyên.

## 1.8. Bố cục các phần sau

| Phần | Nội dung | Tệp |
| --- | --- | --- |
| 2 | Xây dữ liệu dựa trên SBP, kết quả dữ liệu, kiểm định nhãn và hạn chế của dữ liệu | `implement/report/02-du-lieu-sbp.md` |
| 3 | Biểu diễn mã thành đồ thị, demo, baseline Slither và phân tích lỗi | `implement/report/03-bieu-dien-ma-demo.md` |
| 4 | Mô hình SS-GNN, thực nghiệm và kết quả | `implement/report/04-mo-hinh-thuc-nghiem.md` |
