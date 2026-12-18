<!-- Tệp sinh bởi `python -m sbpvd.scripts.build_report`. Không sửa tay: sửa tệp phần trong report/ rồi chạy lại. -->

# Báo cáo đồ án: Phát hiện lỗ hổng hợp đồng thông minh ở mức câu lệnh

**Bài báo:** *Fine-grained smart contract vulnerability detection by heterogeneous code feature learning and automated dataset construction*, Journal of Systems and Software, DOI 10.1016/j.jss.2023.111919.

**Mã môn học NT521.R12.ANTT · Nhóm G05 · Mã đề tài CK61**

| Họ và tên | MSSV |
| --- | --- |
| Nguyễn Quốc Trường | 24521896 |
| Nguyễn Thị Tuyết Nhi | 24521263 |
| Nguyễn Tấn Danh | 24520262 |

Trong báo cáo, ba thành viên được gọi tắt là Trường, Nhi, Danh. Nhóm không chia vai; ai đã làm việc nào được ghi ở phụ lục A.

## Tóm tắt

Lỗ hổng reentrancy nằm ở một câu lệnh cụ thể: lời gọi ra ngoài đứng trước lệnh ghi trạng thái. Bài báo đề xuất phát hiện lỗ hổng ở mức câu lệnh bằng hai ý: lấy nhãn từ những chỗ lập trình viên đã đặt cơ chế bảo vệ (SBP), và học trên đồ thị mã có cây AST trong từng nút CFG bằng mô hình SS-GNN [TL, trang 2–3].

Nhóm không tìm thấy mã nguồn công khai của SS-GNN; toàn văn có công thức mô hình nhưng không trỏ tới mã [TLT-24]. Vì vậy nhóm theo nhánh "bài báo không có mã nguồn chia sẻ công khai" và tự hiện thực cả ba thành phần cho lỗ hổng reentrancy (phần 1, mục 1.7):

- bộ xây dữ liệu: nhận diện và gỡ khóa chống gọi lại, gán nhãn câu lệnh, lọc trùng và chia theo nhóm hợp đồng. Kết quả là `data-v1` với 130.520 hàm, 967.610 câu lệnh, trong đó 7.208 câu lệnh (0,74%) có nhãn 1;
- bộ dựng đồ thị chạy trên solc 0.4 tới 0.8, được kiểm chứng bằng đáp án viết tay và đối chiếu với CFG của Slither;
- mô hình SS-GNN theo công thức của toàn văn (Tree-LSTM, GCN với attention theo loại câu lệnh, MLP), cùng hai biến thể bỏ từng thành phần (B2, B3), hai luật (B0a, B0b) và Slither (B1). Chỗ còn khác bài báo, như thiếu cạnh def-use, được ghi kèm tác động (phần 4, mục 4.1).

Đợt kiểm tra nhãn (người chấm là tác tử AI) cho thấy nhãn 1 chủ yếu là khóa đặt để phòng xa: chỉ 2/75 câu lệnh nhãn 1 được chấm là khai thác được. Vì vậy chỉ số của mô hình nên đọc là khả năng tìm lại chỗ lập trình viên đặt khóa.

**Kết quả trên tập test** (lần chạy chính thức, lưới full, GPU; phần 4, mục 4.4):

- SS-GNN đạt F1 mức câu lệnh 0,5166 ± 0,0344 qua 3 seed, cao nhất trong các phương pháp của E-04 (Bảng 4.2).
- **Q1, Tree-LSTM:** chưa thấy khác biệt rõ so với B2, mô hình bỏ Tree-LSTM. Hiệu F1 là 0,0122, khoảng bootstrap 95% [−0,0581; 0,0827].
- **Q2, ngữ cảnh đồ thị:** có giúp. SS-GNN hơn B3 0,0863 F1, khoảng [0,0079; 0,1620], dù cận dưới sát 0.
- **Q3, so với luật:** hơn rõ hai luật đơn giản: 0,3177 F1 so với B0a và 0,3389 so với B0b.
- **Q4, so với Slither:** hơn Slither 0,4028 F1 trên nhãn SBP. Nhưng Slither đo một điều khác nhãn, và theo nhãn chấm tay thì Slither lại đứng đầu.
- **Q5, nhiễu nhãn:** trên 150 câu lệnh chấm tay, F1 của SS-GNN giảm từ 0,6239 theo nhãn tự động xuống 0,0803 theo nhãn tay. Phân tích lỗi (người phân loại là tác tử AI) xếp 82/120 lỗi vào nhóm thông tin quyết định nằm ngoài thân hàm.
- **Kịch bản RQ3 (X-01):** bốn GNN phổ biến (GCN, GGNN, GAT, GATv2) đạt F1 0,4861–0,5165, GGNN ngang SS-GNN. Cả 8 phép so với B2 và SS-GNN đều chưa thấy khác biệt rõ, nên kết luận RQ3 của bài báo chưa được tái hiện (phần 4, mục 4.9).
- Huấn luyện trên GPU không tất định: 5 lần chạy lại cùng cấu hình cho F1 validation 0,5855–0,6134. Lần tái lập trên bản clone sạch nằm trong dung sai đo được (phần 4, mục 4.7).

## Cách đọc báo cáo

**Nhãn nguồn**, dùng suốt báo cáo:

| Nhãn | Nghĩa |
| --- | --- |
| [TL, trang N] | Theo bài báo, kèm trang của bản in 8 trang trong `docs/` |
| [TLT-xx, trang N] | Theo toàn văn bài báo, kèm trang; nhóm có toàn văn sau khi viết các đặc tả đầu, không đưa lên repo |
| [NTC] | Nguồn thứ cấp, hoặc mã và dữ liệu của tác giả |
| [ĐX] | Nhóm đề xuất |
| [CXM] | Cần xác minh: chưa có căn cứ đủ chắc, kể cả trong toàn văn |

Mã như TL-05, NTC-07, CXM-06 tra ở sổ căn cứ `implement/docs/evidence-log.md`, kèm đoạn trích nguyên văn. Báo cáo không mô tả hình khung phương pháp (Fig. 11) và bảng kết quả (Table 4) của bài báo, theo quy tắc của nhóm ở `AGENTS.md`.

**Đường dẫn** như `implement/docs/...` tính từ gốc repo. Mọi con số trong báo cáo đều có nguồn: một tệp, một lệnh, hoặc một `run_id` trong `implement/results/registry.csv`. Mục cuối của mỗi phần liệt kê nguồn số liệu.

**Thuật ngữ**

| Thuật ngữ | Nghĩa trong báo cáo |
| --- | --- |
| Reentrancy | Lỗ hổng gọi lại: hợp đồng bị gọi ngược vào trước khi cập nhật xong trạng thái |
| SBP | *Security best practice*, cách làm an toàn được khuyến nghị; ở đây là khóa chống gọi lại |
| R1a, R1b | Hai dạng khóa nhóm nhận: modifier khóa, và khóa viết thẳng trong thân hàm |
| Gỡ khóa | Bỏ SBP khỏi hàm để khôi phục dạng mã dễ bị tấn công |
| Nhãn 1, nhãn 0 | Câu lệnh "vulnerable" và "neutral" theo luật L1 |
| AST | Cây cú pháp trừu tượng của mã |
| CFG | Đồ thị luồng điều khiển giữa các câu lệnh |
| Lời gọi ra ngoài | Câu lệnh gọi hợp đồng khác hoặc gửi Ether (`call_kind` khác rỗng) |
| Tập ứng viên | Các câu lệnh có lời gọi ra ngoài; chỉ số trên tập này đo phần khó của bài toán |
| Tree-LSTM | Mạng hồi quy chạy trên cây, từ lá lên gốc |
| GNN, GCN | Mạng nơ-ron đồ thị; GCN là loại lấy tổng có trọng số của láng giềng, bài báo dùng GCN có attention theo loại câu lệnh |
| Loại câu lệnh | Loại nút gốc của cây AST câu lệnh, có tách gán biến trạng thái/biến bộ nhớ và lời gọi ngoài/trong; 36 loại |
| GGNN, GAT, GATv2 | Các loại GNN khác mà bài báo so ở RQ3; nhóm so trong kịch bản điểm cộng X-01 |
| τ | Ngưỡng điểm để báo một câu lệnh, chọn trên validation |
| `run_id`, registry | Mã của một lần chạy, và bảng ghi mọi lần chạy kèm commit, cấu hình, dữ liệu, checkpoint |

## Mục lục

| Phần | Nội dung | Tệp nguồn |
| --- | --- | --- |
| 1 | Bối cảnh và bài toán | `implement/report/01-boi-canh.md` |
| 2 | Xây dữ liệu dựa trên SBP | `implement/report/02-du-lieu-sbp.md` |
| 3 | Biểu diễn mã, demo, baseline Slither, phân tích lỗi | `implement/report/03-bieu-dien-ma-demo.md` |
| 4 | Mô hình SS-GNN, thực nghiệm và kết quả | `implement/report/04-mo-hinh-thuc-nghiem.md` |
| 5 | Kết luận | `implement/report/05-ket-luan.md` |
| — | Đối chiếu tiêu chí chấm | `implement/report/90-doi-chieu-rubric.md` |
| A–C | Phụ lục: đóng góp, danh mục nguồn, phần còn chờ | Sinh tự động |

Tệp này (`bao-cao.md`) được ghép bằng `python -m sbpvd.scripts.build_report`; sửa ở tệp nguồn rồi ghép lại.

# 1. Bối cảnh và bài toán

> **R-04.** Phần này không cần kết quả thực nghiệm. Slide tương ứng: `implement/slides/01-boi-canh.md` (bổ sung sau khi R-04 xong).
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

# 2. Xây dữ liệu dựa trên SBP

> **R-01.** Phần này trình bày cách nhóm xây dữ liệu mức câu lệnh từ SBP, bộ dữ liệu `data-v1` thu được, kết quả kiểm tra nhãn và các hạn chế của dữ liệu.
>
> Nhãn nguồn: **[TL]** theo bài báo, kèm trang; **[NTC]** nguồn thứ cấp hoặc mã, dữ liệu của tác giả; **[ĐX]** nhóm đề xuất; **[CXM]** cần xác minh. Mã như `TL-03` tra ở sổ căn cứ `implement/docs/evidence-log.md`.
>
> **Nguồn số liệu.** Số về dữ liệu lấy từ `implement/docs/reports/data-stats.md` (D-08). Số về kiểm tra nhãn lấy từ `implement/docs/reports/label-audit.md` (D-07, D-09). Hai báo cáo này đều do script sinh ra trên `data-v1` và sinh lại được. Phần đối chiếu với dữ liệu của tác giả (mục 2.7) lấy số từ `implement/docs/reports/author-dataset.md` (D-10). Phần baseline luật (mục 2.6) lấy số từ báo cáo E-02, chỉ trên tập validation. Bảng nguồn ở mục 2.10 ghi rõ số nào lấy từ tệp nào.

## 2.1. Ý tưởng của bài báo

Phần 1 (mục 1.4) đã nêu thách thức thứ nhất: thiếu dữ liệu có đủ nhãn mức câu lệnh. Gán nhãn tay thì tốn công; công cụ phát hiện thì không cho nhãn mức câu lệnh; chèn lỗ hổng theo khuôn mẫu thì tách khỏi ngữ cảnh mã thật [TL, trang 3; TL-09, TL-31].

Bài báo giải bằng SBP (security best practice, cách làm an toàn được khuyến nghị):

- SBP được cộng đồng lập trình viên hợp đồng thông minh chấp nhận rộng rãi. Câu lệnh được SBP bảo vệ phản ánh hiểu biết của lập trình viên về những câu lệnh có thể bị tấn công [TL, trang 3; TL-33].
- Vì vậy, định vị và gỡ SBP khỏi mã để khôi phục dạng mã gốc dễ bị tấn công, rồi gán nhãn [TL, trang 2; TL-03].
- Câu lệnh được SBP bảo vệ nhận nhãn vulnerable. Đoạn mã không áp dụng SBP nào nhận nhãn neutral [TL, trang 3; TL-10].

Nói gọn: nhãn không do người đọc từng câu lệnh gán, mà lấy từ chỗ lập trình viên đã đặt cơ chế bảo vệ.

**Điều bản in không cho biết.** Bản in chỉ có trang tóm tắt. Nó không nêu danh sách SBP, quy tắc nhận diện và gỡ, hay câu lệnh nào nhận nhãn. Mọi quy tắc trong phần này do nhóm tự thiết kế [ĐX], ghi trong đặc tả P-02 (`implement/docs/specs/sbp-label-spec.md`). Khi thiết kế, nhóm có tham khảo mẫu `example/` của bộ dữ liệu công khai `sbp_dataset` và mã BSP_SC của tác giả [NTC-04, NTC-05, NTC-13].

## 2.2. Phạm vi và SBP được nhận

**Phạm vi [ĐX].** Nhóm chỉ làm lỗ hổng reentrancy, với một loại SBP là **khóa chống gọi lại** (mutex). Khóa này có hai dạng:

| Loại | Khóa nằm ở đâu | Ví dụ |
| --- | --- | --- |
| **R1a** | Trong một modifier (đoạn mã bọc quanh thân hàm) | `function claimRefund() nonReentrant external { … }` |
| **R1b** | Viết thẳng trong thân hàm | `require(!locked); locked = true; … locked = false;` |

Bài báo xét 7 loại lỗ hổng ở mức câu lệnh, reentrancy là một [TLT-20, trang 11 của toàn văn]. Phạm vi của nhóm vì vậy là phạm vi rút gọn.

**Nhận khóa theo hành vi, không theo tên [ĐX, P-02 mục 3].** Một modifier được coi là khóa khi thân của nó có mẫu khóa thật, không phụ thuộc tên:

- **dạng cờ:** kiểm tra cờ, đặt cờ, chạy thân hàm (`_`), rồi mở cờ;
- **dạng bộ đếm** (kiểu OpenZeppelin 2.x): tăng bộ đếm, lưu giá trị, chạy thân hàm, rồi kiểm tra bộ đếm chưa đổi.

Phép kiểm tra phải chặn thật khi khóa đang đóng. Vì vậy một modifier tên `nonReentrant` nhưng không có mẫu khóa bị từ chối, còn `noReentrancy` hay `lock` có mẫu khóa vẫn được nhận. Khóa viết bằng inline assembly và khóa dùng transient storage nằm ngoài phạm vi.

## 2.3. Pipeline xây dữ liệu

```mermaid
flowchart TD
    A["D-01 · Thu thập<br/>sbp_dataset của tác giả + SmartBugs-wild<br/>(ghim sha256)"]
    B["D-02 · Biên dịch<br/>chọn solc theo pragma, lưu AST"]
    C["D-03 · Nhận diện SBP chống reentrancy<br/>R1a: modifier khóa · R1b: khóa viết trong thân hàm"]
    D["D-04 · Gỡ SBP<br/>biến thể strip-R1a / strip-R1b của tệp"]
    E["D-05 · Gán nhãn câu lệnh (luật L1)<br/>hàm vừa gỡ khóa: câu lệnh có lời gọi ra ngoài → nhãn 1<br/>hàm không khóa: mọi câu lệnh → nhãn 0 (neutral)"]
    F["G-04 · Đồ thị graph-v1<br/>nút câu lệnh mang cây AST, cạnh CFG"]
    G["D-06 · Lọc trùng và chia theo nhóm<br/>1.101.072 mẫu → 130.520 mẫu"]
    H[("data-v1<br/>train 104.283 · val 13.100 · test 13.137 hàm")]
    A --> B --> C --> D --> E --> F --> G --> H
    C -. "hàm không có SBP" .-> E
```

*Hình 2.1. Pipeline xây dữ liệu của nhóm. Hình do nhóm vẽ, dựng theo mô tả ở trang 2–3 của bài báo [TL-03, TL-10] và đặc tả P-02; các bước cụ thể là của nhóm [ĐX]. Nguồn: `implement/report/diagrams/pipeline-du-lieu.mmd`.*

| Bước | Làm gì | Đầu ra |
| --- | --- | --- |
| D-01 Thu thập | Lấy mã nguồn từ hai nguồn: bộ `sbp_dataset` của tác giả và SmartBugs-wild. Ghim sha256 của tệp tải về | `data/raw/` |
| D-02 Biên dịch | Chọn phiên bản solc (0.4.24 tới 0.8) theo `pragma` của tệp, biên dịch, lưu AST | AST của từng tệp |
| D-03 Nhận diện SBP | Tìm khóa R1a, R1b theo mục 2.2; ghi cả lý do từ chối | danh sách hàm có khóa |
| D-04 Gỡ SBP | Xóa đúng đoạn byte của khóa: lời gọi modifier (R1a) hoặc 3 câu lệnh khóa (R1b). Biên dịch lại, rồi so AST trước và sau: chỉ được khác ở phần vừa gỡ | tệp biến thể `strip-R1a`, `strip-R1b` |
| D-05 Gán nhãn | Áp luật L1 (mục 2.5) cho hàm vừa gỡ khóa và cho hàm vốn không có khóa | mẫu `sample-v1` |
| G-04 Dựng đồ thị | Mỗi hàm thành một đồ thị: nút là câu lệnh mang cây AST con, cạnh theo CFG (phần 3) | đồ thị `graph-v1` |
| D-06 Lọc trùng, chia tập | Bỏ hợp đồng trùng và hàm trùng; gom hợp đồng gần trùng thành nhóm; chia train/val/test 80/10/10 theo nhóm, seed 0 | `data-v1` và tệp khóa sha256 |

**Hai quyết định đáng chú ý [ĐX, P-02 mục 5].**

- **Không đưa hàm gốc có khóa vào dữ liệu.** Đồ thị không chứa modifier, nên với R1a, đồ thị của hàm gốc trùng hoàn toàn với đồ thị sau khi gỡ khóa. Nếu giữ cả hai, cùng một đồ thị sẽ mang hai nhãn.
- **Chia theo nhóm hợp đồng, không theo hàm.** Hợp đồng gần trùng (sao chép, sửa nhẹ) được gom vào cùng một nhóm, và cả nhóm nằm trọn trong một tập. Nhờ vậy test không chứa bản gần như y hệt một hợp đồng của train.

## 2.4. Ví dụ thật: trước và sau khi gỡ khóa

Ví dụ lấy từ dữ liệu thật, không phải fixture: hàm `claimRefund` của hợp đồng `DataWalletCrowdsale`, tệp `0x201dcb47a936db8d0c6358783a7d24b37d5fd1cd.sol` của SmartBugs-wild (solc 0.4.26). Mẫu này thuộc tập **train** của `data-v1`.

Modifier khóa nằm trong hợp đồng cha `ReentrancyGuard` của cùng tệp, dạng cờ:

```solidity
bool private reentrancy_lock = false;

modifier nonReentrant() {
    require(!reentrancy_lock);
    reentrancy_lock = true;
    _;
    reentrancy_lock = false;
}
```

**Trước khi gỡ** (`data/raw/smartbugs_wild/…cd1cd.sol`, dòng 464–468):

```solidity
function claimRefund() nonReentrant external {
    require(isFinalized);
    require(!goalReached());
    vault.refund(msg.sender);
}
```

**Sau khi gỡ** (tệp biến thể `strip-R1a` trong `data/variants/`, cùng dòng):

```solidity
function claimRefund() external {
    require(isFinalized);
    require(!goalReached());
    vault.refund(msg.sender);
}
```

D-04 chỉ xóa đoạn ` nonReentrant` (`removed_src` 14809:12). Định nghĩa modifier và biến khóa vẫn giữ nguyên, để các hàm khác của tệp vẫn biên dịch được. Tệp biến thể biên dịch lại được, và AST của hàm chỉ khác ở danh sách modifier.

**Đồ thị và nhãn** của mẫu này, đọc từ `data/splits/train.jsonl`:

| Nút | Câu lệnh | Token của cây AST con | `call_kind` | Nhãn y |
| --- | --- | --- | --- | --- |
| 0 | ENTRY | — | — | −1 (bỏ qua) |
| 1 | `require(isFinalized);` | `functionCall`, `IDENT`, `STATE_VAR` | — | 0 |
| 2 | `require(!goalReached());` | `functionCall`, `IDENT`, `!`, `functionCall`, `FUNC` | — | 0 |
| 3 | `vault.refund(msg.sender);` | `functionCall`, `FUNC`, `STATE_VAR`, `sender`, `IDENT` | `external-call` | **1** |
| 4 | EXIT | — | — | −1 (bỏ qua) |

Lập trình viên đã khóa hàm này, nên câu lệnh duy nhất gọi ra ngoài (nút 3) nhận nhãn 1. Hai câu lệnh `require` nhận nhãn 0.

**Nhãn 1 ở đây có phải lỗ hổng không? [ĐX, nhóm đọc mã].** `vault` là một `RefundVault` do chính crowdsale tạo ra. Hàm `refund` của nó đặt `deposited[investor] = 0` **trước** khi chuyển tiền bằng `investor.transfer(…)`, lệnh chỉ chuyển 2300 gas. Như vậy, kể cả khi không có `nonReentrant`, gọi lại cũng không rút được tiền hai lần. Khóa ở đây là khóa phòng xa. Đây đúng là dạng nhãn 1 phổ biến nhất trong đợt kiểm tra nhãn (mục 2.6).

## 2.5. Luật nhãn L1 và nhãn neutral

**Luật L1 [ĐX, P-02 mục 6].** Trong một hàm vừa gỡ khóa, mỗi câu lệnh chứa ít nhất một lời gọi ra ngoài nhận nhãn 1. Mọi câu lệnh khác của hàm đó, và mọi câu lệnh của hàm vốn không có khóa, nhận nhãn 0.

"Lời gọi ra ngoài" được nhận bằng thông tin kiểu trong AST, không dựa vào tên biến. Mỗi lời gọi được xếp vào một loại `call_kind`:

- `external-call`: gọi hàm của hợp đồng khác, như `token.transfer(to, x)`;
- `low-level-call`, `low-level-call-value`: gọi `call`, không kèm hoặc kèm Ether;
- `delegatecall`;
- `send`, `transfer`: hai cách gửi Ether của `address`;
- `wrapper`: gọi các hàm bọc quen thuộc như `safeTransfer`, `sendValue`.

Lời gọi tới hàm `view`/`pure`, `this.f()` và hàm nội bộ không được tính.

**Hai nguồn của nhãn neutral [ĐX, P-02 mục 7].**

- `unguarded_in_sbp_contract`: hàm không có khóa, nằm trong hợp đồng có khóa ở hàm khác. Lập trình viên biết về reentrancy nhưng không khóa hàm này.
- `contract_without_sbp`: hàm của hợp đồng không có khóa nào.

**Ca bị loại [ĐX, P-02 mục 8]** (không vào dữ liệu):

- hàm đã gỡ khóa nhưng không còn lời gọi ra ngoài nào trong thân (`no_external_call`);
- hàm nội bộ được gọi từ một hàm có khóa (`reachable_from_guarded`), vì lời gọi trong nó thực ra đã được khóa;
- hàm có hai loại khóa, hàm có lời gọi viết bằng assembly, biến thể không biên dịch lại được.

## 2.6. Kết quả: bộ dữ liệu `data-v1`

**Từ mẫu tới `data-v1`.** Pipeline sinh 1.101.072 mẫu có đồ thị, từ 50.904 hợp đồng (mỗi mẫu là một hàm trong một biến thể của tệp). D-06 loại 69.583 mẫu của hợp đồng trùng tuyệt đối và 900.969 mẫu là hàm trùng. Còn lại **130.520 hàm** của **21.479 hợp đồng**. Các hợp đồng này được gom thành 16.684 nhóm (4.795 cặp gần trùng), rồi chia theo nhóm. Số lượng giảm mạnh vì mã hợp đồng thông minh được sao chép rất nhiều: cùng một hàm thư viện xuất hiện ở hàng nghìn hợp đồng.

**Quy mô theo tập** (cả bảng sinh từ tệp đồ thị và khớp manifest của D-06):

| Tập | Hợp đồng | Hàm | Câu lệnh | Nhãn 1 | Tỷ lệ nhãn 1 | Câu lệnh có lời gọi ra ngoài |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| train | 17.157 | 104.283 | 774.083 | 5.775 | 0,75% | 52.435 |
| val | 2.147 | 13.100 | 97.495 | 716 | 0,73% | 6.752 |
| test | 2.175 | 13.137 | 96.032 | 717 | 0,75% | 6.588 |
| **Tổng** | 21.479 | 130.520 | 967.610 | 7.208 | 0,74% | 65.775 |

Những điểm cần nhớ:

- **Lớp rất lệch:** cứ khoảng 134 câu lệnh mới có một câu lệnh nhãn 1. Vì vậy chỉ số chính là F1 của lớp dương, không dùng accuracy.
- **Hai nguồn:** 34.341 hàm từ `sbp_dataset`, 96.179 hàm từ SmartBugs-wild.
- **Gần như chỉ có R1a:** 3.578 hàm có nhãn 1 được gỡ khóa dạng modifier, chỉ 27 hàm dạng R1b.
- **Phiên bản solc:** solc 0.4 chiếm 87.510/130.520 hàm (67%), solc 0.8 chiếm 19.382.
- **Độ dài:** trung bình 7,42 câu lệnh mỗi hàm ở train (trung vị 5, p99 37) và 7,17 nút AST mỗi câu lệnh.

**Câu lệnh có lời gọi ra ngoài.** Mọi câu lệnh nhãn 1 đều có lời gọi ra ngoài (7.208/7.208). Đây là hệ quả trực tiếp của L1. Nhưng phần lớn câu lệnh có lời gọi lại mang nhãn 0:

| `call_kind` | Nhãn 1 | Nhãn 0 | Tỷ lệ nhãn 1 |
| --- | ---: | ---: | ---: |
| `external-call` | 3.708 | 35.136 | 9,55% |
| `wrapper` | 2.608 | 4.683 | 35,77% |
| `transfer` | 475 | 13.884 | 3,31% |
| `low-level-call-value` | 353 | 1.365 | 20,55% |
| `send` | 25 | 2.843 | 0,87% |
| `low-level-call` | 21 | 489 | 4,12% |
| `delegatecall` | 18 | 167 | 9,73% |
| **Tổng** | 7.208 | 58.567 | 10,96% |

Trong số câu lệnh có lời gọi ra ngoài, chỉ 10,96% mang nhãn 1. Mô hình phải phân biệt 7.208 câu lệnh này với 58.567 câu lệnh nhãn 0 có cùng dạng lời gọi.

Baseline luật của E-02 cho thấy rõ điều này **trên tập validation**. Luật B0a đánh dấu mọi câu lệnh có lời gọi ra ngoài. Nó đạt recall 1,000 nhưng precision chỉ 0,106 (F1 0,192). Luật B0b chỉ đánh dấu lời gọi có đường CFG tới một câu lệnh ghi trạng thái; nó đạt F1 0,229 (`plan/bao-cao-viec/E-02.md`, mục 3). Như vậy, biết câu lệnh có lời gọi ra ngoài thì chưa đủ; mô hình cần học thêm từ ngữ cảnh.

**So với bài báo, chỉ ở mức mô tả.** Bài báo ghi 21.183 "lines of vulnerable statements" và 103.585 "lines of neutral statements" [TL, trang 4; TL-13]. `data-v1` có 7.208 câu lệnh nhãn 1 và 960.402 câu lệnh nhãn 0, sau khi lọc trùng. Hai bộ số không so trực tiếp được:

- chưa rõ bài báo đếm câu lệnh nhiều dòng thế nào [CXM-10];
- không biết bài báo lọc trùng thế nào [CXM-04];
- bài báo xét nhiều loại SBP, nhóm chỉ xét khóa chống reentrancy;
- tập hợp đồng và luật nhãn khác nhau (mục 2.7).

## 2.7. Kiểm tra nhãn bằng tay

**Cách làm (D-07, D-09; giao thức `implement/docs/specs/audit-protocol.md`).**

- Lấy ngẫu nhiên 150 câu lệnh từ test của `data-v1` (seed 20261207), chia hai tầng:
  - 75 câu lệnh nhãn 1, lấy trong 717 câu;
  - 75 câu lệnh nhãn 0 có lời gọi ra ngoài, lấy trong 5.871 câu.
- Hai lượt chấm độc lập. Lượt 1 được khóa bằng sha256 trước khi đọc lượt 2. Một người thứ ba phân xử 7 bất đồng.
- Mỗi câu lệnh nhận một mã kết quả: `dung` (nhãn đúng), `khong_khai_thac` (có lời gọi nhưng không khai thác được), `khong_lien_quan` (lời gọi không liên quan tới reentrancy), `nghi_lo_hong` (nhãn 0 nhưng nghi có lỗ hổng), `loi_anh_xa`.

**Người chấm là tác tử AI, không phải người** (Claude Opus 5.5, ba phiên riêng cho lượt 1, lượt 2 và phân xử). Các con số dưới đây vì vậy là mức đồng thuận giữa hai lượt chấm của mô hình ngôn ngữ theo cùng một giao thức. Chúng không thay được kiểm tra của chuyên gia.

| Tầng | n | Nhãn đúng | Tỷ lệ đúng (Wilson 95%) | Phân bố kết quả cuối |
| --- | ---: | ---: | --- | --- |
| Nhãn 1 | 75 | 2 | 2,7% (0,7% – 9,2%) | `dung` 2, `khong_khai_thac` 56, `khong_lien_quan` 17 |
| Nhãn 0 có lời gọi | 75 | 73 | 97,3% (90,8% – 99,3%) | `dung` 73, `nghi_lo_hong` 2 |

- Gia trọng theo cỡ tầng, tỷ lệ nhãn đúng chung là **87,0%** (bootstrap phân tầng 95%: 83,5% – 89,6%).
- Hai lượt trùng nhau ở 95,3% số mục, **Cohen's κ = 0,922** (bootstrap 95%: 0,859 – 0,968).

**Đọc kết quả.** Nhãn 0 gần như luôn đúng. Nhãn 1 thì hầu hết là **khóa phòng xa**: lập trình viên khóa hàm có lời gọi ra ngoài, nhưng hàm vốn đã an toàn, như ví dụ `claimRefund` ở mục 2.4. Kết quả này không mâu thuẫn với ý tưởng của bài báo. Bài báo nói câu lệnh được SBP bảo vệ phản ánh hiểu biết của lập trình viên về câu lệnh **có thể** bị tấn công [TL-33]; điều đó không có nghĩa là câu lệnh chắc chắn khai thác được.

Nhãn đã kiểm tra của 150 câu lệnh được lưu ở `implement/results/audit/label-audit.csv`. E-04 dùng chúng để tính thêm chỉ số trên nhãn đã kiểm tra. Kết quả kiểm tra không được dùng để chọn siêu tham số hay ngưỡng.

## 2.8. Đối chiếu với dữ liệu của tác giả

D-10 đọc tệp nén `sbp_dataset` của tác giả và đối chiếu với cách làm của nhóm (`author-dataset.md`). Dữ liệu này không có giấy phép, nên nhóm chỉ ghi số liệu tổng hợp, không chép mã [NTC-02].

- **Tệp nén có cả nhãn.** 4.328/6.000 thư mục có nhãn SBP của tác giả: 76.769 hàm có ít nhất một SBP, trong đó 12.013 hàm có nhãn `nonReentrant` [NTC-17].
- **Nhóm nhận lại phần lớn khóa của tác giả.** Trong 12.013 hàm đó, nhóm cũng nhận SBP ở 96,4%. 58,9% có mẫu đã gỡ khóa trong dữ liệu của nhóm. 37,5% bị loại vì thân hàm không có lời gọi ra ngoài, nên L1 không có câu lệnh nào để gán nhãn 1.
- **Tác giả nhận khóa theo tên, nhóm nhận theo hành vi.** Mọi nhãn của tác giả đều là modifier tên đúng `nonReentrant`. Ngược lại, nhóm nhận thêm 134 hàm có modifier khóa mang tên khác (`lock`, `messageInProgressLocker`, …). Nhóm từ chối 355 hàm tác giả gán `nonReentrant`, trong đó 210 hàm khóa bằng assembly.
- **Nhãn đặt ở chỗ khác.** Tác giả đặt nhãn `nonReentrant` ở nút modifier (`v_modifier`) của đồ thị [NTC-04]. Nhóm đặt nhãn ở câu lệnh có lời gọi ra ngoài. Tuy vậy, khi tác giả gán nhãn "low-level call" hay "transaction order dependency" cho một câu lệnh lời gọi, 99,4% câu lệnh đó cũng là câu lệnh nhãn 1 của nhóm.

Vì đơn vị nhãn khác nhau, chỉ số của nhóm không so trực tiếp được với số của bài báo. Phần 4 giải thích thêm.

## 2.9. Hạn chế của dữ liệu

Mỗi hạn chế dưới đây có số liệu minh chứng.

1. **Nhãn 1 không có nghĩa là khai thác được.** Chỉ 2/75 câu lệnh nhãn 1 được kiểm tra là reentrancy gây hại được (2,7%; Wilson 95% 0,7% – 9,2%). 56 câu có lời gọi ra ngoài nhưng không khai thác được, 17 câu là lời gọi không liên quan (mục 2.7). Nhãn 1 đo chỗ lập trình viên đặt khóa, không đo chỗ có lỗ hổng.
2. **Nhãn 0 không có nghĩa là an toàn.**
   - Trong 75 câu lệnh nhãn 0 có lời gọi được kiểm tra, 2 câu nghi có lỗ hổng.
   - Nhóm chạy Slither (bộ phát hiện `reentrancy-eth`, `reentrancy-no-eth`) trên 500 hàm neutral có lời gọi, lấy ngẫu nhiên từ train. Slither chạy được 499 hàm và cảnh báo reentrancy ở **91 hàm (18,2%; Wilson 95% 15,1% – 21,9%)**. Trên 199 hàm có nhãn 1 lấy cùng cách, Slither cảnh báo 58 hàm (29,1%).
   - Cảnh báo của Slither không phải là xác nhận lỗ hổng. Nhưng con số này cho thấy nhóm neutral có lẫn nhiều hàm mang dạng reentrancy.
3. **Bộ nhận diện có thể bỏ sót khóa.**
   - Ví dụ mục A042 của đợt kiểm tra nhãn: `PendleRouter.tokenizeYield` có modifier `nonReentrant` tự viết. Khóa này là một bộ đếm tăng rồi giảm, với phần kiểm tra nằm trong `if`/`else` của hàm trợ giúp. Dạng này nằm ngoài hai dạng mà P-02 nhận, nên hàm bị xếp vào neutral dù đã được khóa.
   - Nhóm cũng từ chối 355/12.013 hàm (3,0%) mà tác giả gán `nonReentrant`, phần lớn là khóa bằng assembly (mục 2.8).
   - Nhóm chưa ước lượng được có bao nhiêu hàm như vậy trong dữ liệu.
4. **Mô hình không thấy khóa, chỉ thấy thân hàm.** Đồ thị không chứa modifier (phần 3). Có 58.567 câu lệnh nhãn 0 cùng dạng lời gọi với câu lệnh nhãn 1, tức khoảng 8 câu lệnh nhãn 0 cho mỗi câu lệnh nhãn 1. Mô hình chỉ có ngữ cảnh trong thân hàm để đoán lập trình viên có đặt khóa hay không.
5. **Cùng một hàm, nhãn khác nhau.** D-06 gặp 123 cụm hàm trùng nhau (13.974 bản), trong đó 851 bản có nhãn 1 và các bản còn lại nhãn 0. Đó là khi cùng một hàm được khóa ở hợp đồng này nhưng không ở hợp đồng khác. D-06 giữ bản có nhiều nhãn 1 nhất.
6. **Phạm vi hẹp.**
   - Chỉ reentrancy; gần như chỉ có khóa dạng modifier (R1b chỉ có 27 hàm).
   - Không phân tích liên thủ tục. Hàm có khóa nhưng không có lời gọi ra ngoài ngay trong thân bị loại, kể cả khi lời gọi nằm trong một hàm nội bộ mà nó gọi. 37,5% hàm `nonReentrant` của tác giả rơi vào trường hợp này (mục 2.8). Nhóm chưa tách được bao nhiêu hàm trong số đó thực ra có lời gọi nằm ở hàm nội bộ.
7. **Người kiểm tra nhãn là tác tử AI.** κ = 0,922 chỉ là độ đồng thuận giữa hai lượt chấm của mô hình. Nó không thay được kiểm tra của chuyên gia.

**Hệ quả cho phần thực nghiệm.** Chỉ số của mô hình trên dữ liệu này nên đọc là khả năng **tìm lại chỗ lập trình viên đã đặt khóa**, không phải khả năng tìm lỗ hổng đã được xác nhận. Vì vậy, ngoài chỉ số trên nhãn tự động, E-04 tính thêm chỉ số trên 150 câu lệnh đã kiểm tra (phần 4).

## 2.10. Nguồn số liệu

| Số liệu | Tệp nguồn | Sinh bằng |
| --- | --- | --- |
| Mục 2.4: mã trước và sau, nhãn của ví dụ | `data/raw/smartbugs_wild/0x201dcb47…cd1cd.sol`, `data/variants/files/a354481caec56a4c/…`, `data/splits/train.jsonl` | D-04, G-04 (dữ liệu cục bộ, không đưa lên Git) |
| Mục 2.6: số mẫu, quy mô theo tập, `call_kind`, solc, độ dài | `implement/docs/reports/data-stats.md` mục 0–4 | `python -m sbpvd.data.stats report` |
| Mục 2.6: B0a, B0b trên val | `plan/bao-cao-viec/E-02.md` mục 3 | `python -m sbpvd.eval.heuristic_baseline` |
| Mục 2.7: kết quả kiểm tra nhãn, κ | `implement/docs/reports/label-audit.md` mục 1–3 | `python -m sbpvd.data.audit report` |
| Mục 2.8: đối chiếu với tác giả | `implement/docs/reports/author-dataset.md` mục 1–7 | `python -m sbpvd.data.author_dataset report` |
| Mục 2.9: Slither trên hàm neutral, xung đột nhãn, A042 | `implement/docs/reports/data-stats.md` mục 5–6 | `python -m sbpvd.data.stats report` |

Riêng số hàm theo solc ở mục 2.6 (87.510 hàm solc 0.4; 19.382 hàm solc 0.8) là tổng ba dòng train, val, test trong bảng solc của `data-stats.md` mục 4.

# 3. Biểu diễn mã, demo, baseline Slither và phân tích lỗi

> Mọi sơ đồ được sinh tự động từ đầu ra của bộ dựng đồ thị (`python -m sbpvd.graph.diagram`), không vẽ tay. Số liệu của mục 3.8–3.10 lấy từ lần chạy chính thức `run_full` (lưới full, GPU) và phân tích lỗi E-05.
>
> Nhãn nguồn: **[TL]** theo bài báo (kèm trang), **[NTC]** theo mã/dữ liệu của tác giả, **[ĐX]** nhóm đề xuất, **[CXM]** cần xác minh.

## 3.1. Từ hợp đồng tới đồ thị

Mỗi hàm Solidity có thân được biến thành **một đồ thị** [TL, trang 5]. Nút của đồ thị là các câu lệnh, mỗi nút mang cây AST con của câu lệnh đó; quan hệ nền giữa các nút là luồng điều khiển (CFG) [TL, trang 1 và 3]. Cách định nghĩa nút, cạnh và token dưới đây là lựa chọn của nhóm [ĐX]. Bản in của bài báo không mô tả chi tiết các điểm này, nên nhóm ghi chúng vào đặc tả `implement/docs/specs/code-graph-spec.md`.

Chuỗi xử lý gồm năm bước:

1. **Biên dịch** bằng đúng phiên bản solc mà tệp yêu cầu, lấy AST dạng compact của solc.
2. **Nạp AST và chuẩn hóa phiên bản** (G-01): đưa cú pháp cũ 0.4–0.6 về hình dạng của cú pháp mới (mục 3.4), và ánh xạ vị trí byte của solc sang dòng–cột.
3. **Tách nút câu lệnh và cây AST con** (G-02): mỗi câu lệnh là một nút. Câu lệnh điều khiển (`if`, `while`, `for`, `do-while`, `try`) chỉ giữ **phần đầu**, ví dụ điều kiện; thân của nó là các nút riêng.
4. **Dựng CFG cấp câu lệnh** (G-03) với 8 loại cạnh.
5. **Ghép nhãn** từ dữ liệu SBP (G-04): nhãn đặt ở nút chứa lời gọi ra ngoài.

Corpus của nhóm trải đủ các phiên bản solc từ 0.4 tới 0.8. `sbp_dataset` có khoảng 22.000 tệp 0.6 và 32.000 tệp 0.8; SmartBugs-wild có khoảng 43.000 tệp 0.4 (`implement/docs/reports/corpus-survey.md`). Vì vậy bước chuẩn hóa phiên bản là bắt buộc.

## 3.2. Nút câu lệnh và cây AST con

Cây AST con của mỗi nút được tuần tự hóa theo thứ tự duyệt trước thành ba mảng: `types` (loại nút AST), `values` (token đã chuẩn hóa) và `parent` [ĐX].

Hình 3.1 là cây của câu lệnh `(bool ok, ) = to.call{value: amt}("")` trong fixture g14 (solc 0.8.34). Tên do người viết mã đặt (`to`, `amt`) được thay bằng **token vai trò** (`PARAM`). Tên dựng sẵn (`call`, `value`) được giữ nguyên.

```mermaid
flowchart TD
    t0["VariableDeclarationStatement"]
    t1["VariableDeclaration<br/><b>bool</b>"]
    t2["FunctionCall<br/><b>functionCall</b>"]
    t3["FunctionCallOptions<br/><b>value</b>"]
    t4["MemberAccess<br/><b>call</b>"]
    t5["Identifier<br/><b>PARAM</b>"]
    t6["Identifier<br/><b>PARAM</b>"]
    t7["Literal<br/><b>EMPTY_STR</b>"]
    t0 --> t1
    t0 --> t2
    t2 --> t3
    t3 --> t4
    t4 --> t5
    t3 --> t6
    t2 --> t7
```

*Hình 3.1. Cây AST con của nút 4 trong hàm `G14.settle` (`report/diagrams/g14-node4-ast.mmd`).*

Lý do dùng token vai trò [ĐX]: mô hình cần học cấu trúc, không học thuộc tên. Nếu giữ tên, tên biến khóa như `locked` hay `_status` còn sót lại sau khi gỡ SBP sẽ thành dấu hiệu "lộ nhãn". Nhóm kiểm tra tự động điều này: đổi tên mọi định danh do người viết mã đặt rồi biên dịch lại, cây phải giống hệt (64 trường hợp, mục 3.5).

## 3.3. Cạnh CFG

Có 8 loại cạnh [ĐX]: `seq`, `true`/`false`, `loop_back`, `break`, `continue`, `return` và `revert` (hai loại cuối đi tới EXIT). Hình 3.2 là CFG của hàm `G03.loop`:

```solidity
function loop(uint256 n) public {
    uint256 i = 0;
    while (i < n) {
        i++;
        if (i == 3) {
            continue;
        }
        if (i > 7) break;
        count += i;
    }
    count = count * 2;
}
```

```mermaid
flowchart TD
    n0(["ENTRY"])
    n1["1 · VariableDeclarationStatement<br/>uint256 i = 0"]
    n2{{"2 · WhileStatement<br/>i #lt; n"}}
    n3["3 · ExpressionStatement<br/>i++"]
    n4{{"4 · IfStatement<br/>i == 3"}}
    n5["5 · Continue<br/>continue"]
    n6{{"6 · IfStatement<br/>i #gt; 7"}}
    n7["7 · Break<br/>break"]
    n8["8 · ExpressionStatement<br/>count += i"]
    n9["9 · ExpressionStatement<br/>count = count * 2"]
    n10(["EXIT"])
    n0 -->|seq| n1
    n1 -->|seq| n2
    n2 -->|true| n3
    n2 -.->|false| n9
    n3 -->|seq| n4
    n4 -->|true| n5
    n4 -.->|false| n6
    n5 -.->|continue| n2
    n6 -->|true| n7
    n6 -.->|false| n8
    n7 -.->|break| n9
    n8 ==>|loop_back| n2
    n9 -->|seq| n10
```

*Hình 3.2. CFG cấp câu lệnh của `G03.loop` (`report/diagrams/g03-loop-cfg.mmd`). Nút hình lục giác là nút phần đầu của câu lệnh điều khiển; mỗi nút mang một cây AST con như Hình 3.1.*

Các lựa chọn chính [ĐX]:

- Không có cạnh ngoại lệ cho `require`/`assert`: hai lệnh này chỉ có cạnh `seq`. Riêng `revert`, `throw` và `revert(...)` có cạnh tới EXIT.
- Mã chết (ví dụ câu lệnh sau `return`) vẫn là nút và vẫn có cạnh đi ra, nhưng được đánh dấu `unreachable`.
- Modifier không nằm trong đồ thị (xem hạn chế ở mục 3.7). Mã và dữ liệu của tác giả có nút ảo `v_modifier` [NTC]; cách đó để dành cho phần mở rộng X-07.

## 3.4. Chuẩn hóa giữa các phiên bản solc

Cùng một ý nghĩa nhưng mỗi phiên bản solc cho AST khác nhau. Lớp nạp AST đưa cú pháp cũ về hình dạng của cú pháp mới ngay khi đọc [ĐX]:

- `.call.value(v).gas(g)(…)` → `call{value: v, gas: g}(…)`;
- `now` → `block.timestamp`;
- gọi sự kiện không có `emit` → `emit`;
- `sha3` → `keccak256`, `suicide` → `selfdestruct`;
- `block.blockhash` → `blockhash`, `msg.gas` → `gasleft()`.

Hình 3.3 là cây của `msg.sender.call.value(amount)()` (solc 0.4.26) sau chuẩn hóa. Hình dạng giống câu lệnh ở Hình 3.1, chỉ thiếu đối số `""` mà cú pháp cũ không có.

```mermaid
flowchart TD
    t0["ExpressionStatement"]
    t1["FunctionCall<br/><b>functionCall</b>"]
    t2["FunctionCallOptions<br/><b>value</b>"]
    t3["MemberAccess<br/><b>call</b>"]
    t4["MemberAccess<br/><b>sender</b>"]
    t5["Identifier<br/><b>msg</b>"]
    t6["Identifier<br/><b>PARAM</b>"]
    t0 --> t1
    t1 --> t2
    t2 --> t3
    t3 --> t4
    t4 --> t5
    t2 --> t6
```

*Hình 3.3. Cây AST con của nút 3 trong `G08.pay`, solc 0.4.26 (`report/diagrams/g08-node3-ast-v04.mmd`).*

## 3.5. Kiểm chứng bộ dựng đồ thị

Nhóm viết tay đáp án cho 16 hợp đồng mẫu phủ mọi loại câu lệnh, câu lệnh nhiều dòng, chú thích tiếng Việt và emoji, xuống dòng CRLF. Ngoài ra có thêm các hợp đồng cho ca khó. Mỗi hợp đồng được biên dịch bằng mọi phiên bản solc hợp lệ trong 6 phiên bản 0.4.24, 0.4.26, 0.5.17, 0.6.12, 0.7.6, 0.8.34.

| Kiểm tra | Kết quả | Việc |
| --- | --- | --- |
| Đoạn mã và dòng–cột của câu lệnh khớp đáp án, kể cả có ký tự nhiều byte trước câu lệnh trên cùng dòng, CRLF, tab | 485 câu lệnh / 67 cặp hợp đồng–phiên bản | G-01 |
| Cú pháp cũ cho cùng hình dạng AST với cú pháp mới | 14 cặp phiên bản | G-01 |
| Danh sách nút và `writes_state` khớp đáp án; cùng mã nguồn cho cùng cây ở cả 6 phiên bản | 67 cặp | G-02 |
| Đổi tên mọi định danh thì cây không đổi (không lộ tên) | 64 trường hợp | G-02 |
| Nhãn của lời gọi ra ngoài rơi đúng nút, kể cả lời gọi trong điều kiện `if`/`while`, sau `try`, trong `require` | 60 nhãn dương, 62 câu lệnh nhãn 0 | G-02 |
| Cạnh CFG khớp đáp án; mọi bất biến CFG đạt | 70 lượt hàm–phiên bản, cộng 4 hàm ca khó | G-03 |

Mỗi bộ test đều được thử bằng cách cố ý làm sai mã theo nhiều kiểu (ví dụ đếm cột theo byte, quên chuẩn hóa `now`, cho `continue` đi sai đích). Cả thảy 23 kiểu, và test bắt được đủ cả 23.

## 3.6. Đối chiếu với CFG của Slither

CFG của nhóm được so với CFG của Slither 0.11.6 trên 95 hàm (`implement/docs/reports/cfg-crosscheck.md`). Nút Slither được ánh xạ về nút câu lệnh của nhóm qua vị trí trong mã; các nút ảo của Slither (đầu, cuối vòng lặp, cuối `if`) được nối xuyên qua. Kết quả:

- 82/95 hàm có CFG trùng hoàn toàn; 494 cạnh trùng.
- 40 cạnh khác nhau, chia làm 4 nhóm, đều có giải thích:
  - **Slither không cắt luồng sau `revert(...)`** (8 cạnh). Nhóm cho `revert` đi tới EXIT.
  - **Slither nối `continue` của `while`/`do-while` tới câu lệnh cuối thân vòng lặp** (12 cạnh). Như vậy câu lệnh đó vẫn chạy sau `continue`, trái với ngữ nghĩa của Solidity. Nhóm nối `continue` về điều kiện của vòng lặp.
  - **Slither không có nút cho phần đầu `for(;;)`** (19 cạnh). Nhóm giữ nút này theo đặc tả.
  - **Slither thêm cạnh từ `try` thẳng tới câu lệnh sau** (1 cạnh).

## 3.7. Hạn chế của cách biểu diễn

1. **Không có modifier.** Mô hình không thấy `nonReentrant` (cũng là chủ ý của cách gán nhãn: nhãn đặt ở hàm đã gỡ khóa). Ở demo, hàm có khóa vẫn có thể bị báo.
2. **Không phân tích liên thủ tục.** Lời gọi ra ngoài nằm trong hàm nội bộ không hiện ra ở hàm gọi.
3. **Không có cạnh ngoại lệ** cho `require`, `assert` hay lời gọi có thể revert.
4. **`assembly` là một nút mờ:** không đọc bên trong.
5. **Bỏ qua một số hàm,** có ghi lý do: hàm quá lớn (hơn 500 câu lệnh), và hàm có vòng lặp không thoát được (`for(;;)` không có lối ra). Trên dữ liệu thật, chỉ 9 hàm bị bỏ vì quá lớn. Lý do bỏ nhiều nhất là thân rỗng: 34.742 hàm, 3,01% số hàm đã xét (`docs/reports/graph-stats.md` mục 5).

## 3.8. Baseline Slither (B1)

**Cách chạy [ĐX, P-04 mục 3.2; E-03].**
- Slither 0.11.6 chạy hai detector `reentrancy-eth` và `reentrancy-no-eth`, với đúng phiên bản solc của từng tệp.
- Slither không chạy thẳng trên tệp của đồ thị. Bộ chạy dựng lại đúng đơn vị biên dịch của D-02 vào thư mục tạm, vì tệp biến thể import các tệp cùng dự án không nằm cạnh nó.
- Một câu lệnh bị báo khi các dòng của nó giao với dòng của lời gọi ra ngoài nêu trong cảnh báo. Cảnh báo ở tệp khác của đơn vị biên dịch không được tính.

**Độ phủ trên tập test** (`plan/bao-cao-viec/E-03.md`). Đây là số tệp Slither chạy được, không phải chỉ số phát hiện:
- Slither chạy được 2.321/2.327 tệp (99,74%), tức 3.336/3.347 hợp đồng có đồ thị (99,67%).
- 6 tệp lỗi: 3 tệp quá 600 giây, 3 tệp Slither báo lỗi khi phân tích (`SlitherError`, `AssertionError`, `NotConstant`). Các tệp này được loại khỏi phép so sánh và ghi trong `failures.jsonl`.

**Ánh xạ cảnh báo về câu lệnh** được kiểm tra trên 10 cảnh báo chọn ngẫu nhiên (seed 0, trong 1.814 cảnh báo). Cả 10 đều rơi đúng nút câu lệnh chứa dòng lời gọi. Người kiểm tra là tác tử AI.

**Khác biệt cần nhớ khi đọc kết quả:**
- Slither phân tích xuyên hàm, nên có thể báo cả câu lệnh gọi hàm nội bộ. Mô hình của nhóm chỉ thấy một hàm.
- Slither không nhận ra khóa tự viết, và không dùng nhãn SBP. Nó đo một điều khác với nhãn của dữ liệu: dạng "gọi ra ngoài rồi mới ghi trạng thái".
- Trên 499 hàm neutral lấy từ train, Slither cảnh báo 91 hàm (18,2%); trên 199 hàm nhãn 1 là 58 hàm (29,1%) (`docs/reports/data-stats.md` mục 6). Vì vậy F1 của B1 trên nhãn SBP sẽ thấp, dù Slither không hẳn sai.

**Kết quả trên test** (run `slither-test`; phần 4, Bảng 4.2, sinh từ registry):

- B1 đạt P 0,0722, R 0,2391, F1 câu lệnh 0,1109. F1 tập ứng viên là 0,1736, F1 hợp đồng là 0,1614.
- SS-GNN hơn B1 0,4028 F1 câu lệnh, khoảng bootstrap 95% [0,3163; 0,4900] (phần 4, Bảng 4.3).
- F1 thấp đúng như dự đoán ở trên, vì Slither đo một điều khác nhãn SBP.
- Theo nhãn chấm tay trên 150 câu lệnh của D-07, B1 lại có F1 cao nhất trong các phương pháp (0,2609; phần 4, Bảng 4.5).

## 3.9. Demo

**Lệnh** (`docs/demo-guide.md`):

```bash
python -m sbpvd.demo <tệp.sol> [--checkpoint <checkpoint.pt>] [--format text|json|html] [--out <tệp>]
```

- Không có `--checkpoint` thì demo dùng checkpoint final do `run_full` chọn (`results/final-checkpoint.json`). Chưa có checkpoint final thì dùng checkpoint mock và in cảnh báo.
- Demo tự chọn solc theo dòng `pragma`, dựng đồ thị như mục 3.1, rồi dự đoán với ngưỡng τ đã chọn trên validation.
- Đầu ra là danh sách câu lệnh nghi ngờ: hợp đồng, hàm, dòng–cột, đoạn mã, điểm. Bản HTML tô sáng dòng và mở được không cần mạng.
- Mỗi loại lỗi có mã thoát riêng, ví dụ 4 khi phiên bản solc không được hỗ trợ, 5 khi lỗi biên dịch, 6 khi tệp không có hàm nào có thân.

**Demo khi trình bày.** Nhóm dùng trang `/demo` của giao diện web (`docs/demo-guide.md` mục 10) để cho xem kết quả nhóm làm được: mô hình SS-GNN đã huấn luyện chạy trực tiếp trên bốn hợp đồng do nhóm tự viết và chỉ ra câu lệnh có nguy cơ reentrancy. Với checkpoint final, két heo đất có lỗi bị báo đúng dòng gửi tiền; két heo đất chỉ chuyển tiền trong sổ không bị báo gì; hợp đồng quỹ lớp 7 hàm bị báo đúng một dòng trong hàm có lỗi; hợp đồng đấu giá có hai chỗ gửi tiền thì chỉ chỗ dùng `.call` trước khi xóa tiền chờ bị báo, chỗ dùng `transfer` thì không. Người trình bày sửa mã tại chỗ (xóa lời gọi gửi tiền) để thấy kết quả đổi theo, và có thể dán mã do giám khảo đưa. Trang không hiện điểm hay ngưỡng; số liệu đánh giá và giới hạn trình bày ở slide. Bản tĩnh `results/demo/demo-mo-hinh.html` là phương án dự phòng. Kịch bản lời nói (khoảng 9 phút) và ý trả lời cho các câu hỏi về giới hạn ở `slides/kich-ban-demo.md`. Khi bị hỏi về cách dựng dữ liệu, đồ thị hay tái lập, nhóm mở trang phụ `/toan-trinh` (mục 11 của hướng dẫn): một hợp đồng đi qua tám bước của cả chuỗi xử lý.

**Kịch bản demo trực tiếp bằng CLI** (khoảng 3 phút; chạy trong `implement/`):

| Bước | Lệnh | Điều cần nói |
| --- | --- | --- |
| 1 | `python -m sbpvd.demo demo/samples/d1_classic_reentrancy.sol` | Hàm `withdraw` gửi tiền rồi mới trừ số dư: câu lệnh gọi ra ngoài phải có điểm cao |
| 2 | `python -m sbpvd.demo demo/samples/d2_checks_effects_interactions.sol` | Cùng hợp đồng, trừ số dư trước khi gửi. So điểm của câu lệnh gửi tiền với bước 1 |
| 3 | `python -m sbpvd.demo demo/samples/d3_nonreentrant_guard.sol` | Hàm đã có `nonReentrant` vẫn có thể bị báo, vì mô hình không thấy modifier (hạn chế 1, mục 3.7) |
| 4 | `python -m sbpvd.demo demo/samples/d4_multiline_unicode.sol --format html --out d4.html --threshold 0.85`, rồi mở `d4.html` | Câu lệnh trải nhiều dòng, chú thích tiếng Việt và emoji: tô sáng đúng dòng. Ở τ của checkpoint final, d4 không có câu lệnh nào bị báo, nên bước này hạ ngưỡng và nói rõ điều đó |

Mẫu thứ 5 là một hợp đồng thuộc tập test của `data-v1`. Mẫu này chỉ chạy được trên máy có `data/`, nên không nằm trong kịch bản trực tiếp.

**Phương án dự phòng.** Nếu máy trình bày không chạy được demo:
1. Mở các trang HTML và tệp JSON đã sinh sẵn với checkpoint final trong `results/demo/` (bước 8 của `run_full`), kể cả bản tĩnh của trang demo `results/demo/demo-mo-hinh.html`.
2. Nếu chưa có `results/demo/`, sinh bản với checkpoint mock theo `docs/demo-guide.md` mục 6, và nói rõ đó là checkpoint mock.

**Đầu ra với checkpoint final** (`results/demo/`; run `tune-ssgnn-16-75f279ea`, τ = 0,9741):

| Mẫu | Câu lệnh bị báo | Điểm |
| --- | --- | --- |
| d1 | `ClassicBank.withdraw`, dòng 14: lời gọi gửi tiền trước khi trừ số dư | 0,9906 |
| d2 | `SafeBank.withdraw`, dòng 15: lời gọi gửi tiền, sau khi đã trừ số dư | 0,9920 |
| d3 | `GuardedBank.withdraw`, dòng 23: lời gọi gửi tiền trong hàm có `nonReentrant` | 0,9906 |
| d4 | Không có câu lệnh nào vượt τ. Câu lệnh trải dòng 20–23 của `Distributor.pay` có điểm 0,861, nên bị báo khi chạy với `--threshold 0.85` | — |

- **d2 vẫn bị báo, điểm còn cao hơn d1.** Mô hình nhận ra dạng lời gọi gửi tiền, nhưng không phân biệt được việc trừ số dư nằm trước hay sau lời gọi. Đây là kết quả thật, cần nói thẳng ở bước 2 của kịch bản.
- d3 bị báo đúng như hạn chế 1 ở mục 3.7: mô hình không thấy modifier.
- Mẫu 5 (`KaliShareManager.callExtension`, thuộc test) bị báo ở dòng 89 và 91, cả hai điểm 0,9778. Tệp `results/demo/d5_test_contract.json` không chứa mã.
- Chạy lại năm mẫu không kèm `--checkpoint` ra cùng câu lệnh và cùng điểm. Lần chạy lại làm cả trên một bản clone sạch, sau khi chép checkpoint theo `docs/demo-guide.md` mục 8 (báo cáo I-03, mục 9).

## 3.10. Phân tích lỗi

**Cách làm** (`docs/specs/error-analysis-protocol.md`; viết trước khi có kết quả):
- Lấy tối đa 30 cảnh báo nhầm (FP) và 30 bỏ sót (FN) trên test, của SS-GNN (seed 0) và của luật B0b.
- Mỗi mẫu được gán đúng một nguyên nhân, xét theo thứ tự:
  1. lỗi ánh xạ;
  2. nhiễu nhãn;
  3. cấu trúc không hỗ trợ;
  4. thiếu ngữ cảnh ngoài hàm;
  5. lỗi mô hình.
- Nhiễu nhãn được xác định theo cùng tiêu chí với đợt kiểm tra nhãn của D-07.
- Bảng tổng hợp và chỉ số trên 150 câu lệnh đã kiểm tra tay do `python -m sbpvd.eval.error_analysis report` sinh ra.

**Kết quả** (`docs/reports/error-analysis.md`, sinh từ `results/analysis/error-causes.csv`):

- **Người phân loại** là tác tử AI (Claude Opus 5.5), phân loại cả 120 mẫu theo giao thức, chia bốn lô song song.
  - Đây là đánh giá của một mô hình ngôn ngữ, không phải của chuyên gia, và không đo độ đồng thuận.
  - 14/120 mục được đánh dấu không chắc.

| Nguyên nhân | SS-GNN FP | SS-GNN FN | B0b FP | B0b FN | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: |
| Nhiễu nhãn | 2 | 5 | 2 | 8 | 17 (14,2%) |
| Thiếu ngữ cảnh ngoài hàm | 25 | 24 | 11 | 22 | 82 (68,3%) |
| Lỗi mô hình (hoặc luật) | 3 | 1 | 17 | 0 | 21 (17,5%) |
| Lỗi ánh xạ, cấu trúc không hỗ trợ | 0 | 0 | 0 | 0 | 0 |

- **Lỗi của SS-GNN chủ yếu do thông tin nằm ngoài thân hàm**, đúng hạn chế 1 và 2 ở mục 3.7:
  - ở FP, quyết định nằm ở modifier phân quyền, ở bên được gọi là hằng hoặc hợp đồng của chính hệ thống, hay ở hàm gọi đã có khóa;
  - ở FN, nhãn 1 đến từ khóa phòng xa ở modifier đã gỡ.
- **Lỗi của luật B0b** phần lớn nằm ngay trong thân hàm: 17/30 FP là lời gọi `transfer` hay `send` chỉ chuyển 2300 gas, mà luật không phân biệt.
- **Đối chiếu D-07**: 8 mẫu thuộc 150 câu lệnh đã chấm tay.
  - 6 mẫu chấm `khong_khai_thac` (khóa phòng xa) đều được xếp "thiếu ngữ cảnh".
  - Mẫu chấm `khong_lien_quan` được xếp "nhiễu nhãn".
- **Chỉ số trên tập con đã kiểm tra tay** báo riêng ở `error-analysis.md` mục 5: F1 của SS-GNN là 0,080 ± 0,010 theo nhãn tay, so với 0,624 ± 0,078 theo nhãn tự động.
- **Ca minh họa** (SmartBugs-wild, E030): `GuessBaseBiz.depositAgent` dòng 452 kéo token MOS từ người gọi rồi mới cộng tổng cược.
  - Mô hình báo với điểm 0,978.
  - Nhãn 0 vẫn hợp lý: token là địa chỉ ghi cứng và hàm chỉ operator gọi được.
  - Hai điều đó nằm ở khai báo và modifier ngoài thân hàm.
- Khi lập phiếu, hai mục nằm trong tệp xuống dòng bằng CR CR LF hiện sai đoạn mã. Lỗi đã được sửa trước khi chốt phân loại (`docs/reports/experiments.md` mục 9).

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

# 5. Kết luận

## 5.1. Nhóm đã làm được gì

- **Hiện thực các giai đoạn chính của bài báo**, theo nhánh "bài báo không có mã nguồn chia sẻ công khai" (phần 1, mục 1.7):
  - xây dữ liệu mức câu lệnh bằng cách gỡ khóa chống gọi lại (phần 2);
  - đồ thị mã với cây AST trong từng nút CFG, chạy trên solc 0.4 tới 0.8 (phần 3);
  - mô hình SS-GNN theo công thức của toàn văn, cùng các phương pháp so sánh và kịch bản X-01 so lớp GNN như RQ3 (phần 4).
- **Kiểm chứng từng thành phần** bằng đáp án viết tay, đối chiếu với công cụ độc lập (Slither) và với dữ liệu của tác giả (phần 2, mục 2.8; phần 3, mục 3.5–3.6).
- **Kiểm tra chất lượng nhãn** trên 150 câu lệnh của tập test, và báo cáo thẳng kết quả: nhãn 1 chủ yếu là khóa phòng xa (phần 2, mục 2.7).
- **Thực nghiệm có kiểm soát**: siêu tham số chỉ chọn trên validation, khóa tập test trong mã, mọi con số truy được về `run_id`, một lệnh chạy lại toàn bộ (phần 4, mục 4.3).

## 5.2. Kết quả trả lời các câu hỏi

Kết luận theo luật đã chốt trước khi chạy (phần 4, mục 4.4). Số liệu là của lần chạy chính thức: SS-GNN gồm `tune-ssgnn-16-75f279ea`, `main-ssgnn-s1-5bb645af`, `main-ssgnn-s2-dcf884cd`; các run khác ghi ở Bảng 4.2.

- **Q1, Tree-LSTM có giúp không:** chưa thấy khác biệt rõ.
  - SS-GNN đạt F1 câu lệnh 0,5166 ± 0,0344, B2 (`tune-b2-22-c0d5c451`, `main-b2-s1-5c195957`, `main-b2-s2-69b354c2`) đạt 0,5040 ± 0,0066.
  - Hiệu 0,0122 có khoảng [−0,0581; 0,0827], chứa 0.
  - Kết quả không ủng hộ vai trò của Tree-LSTM, trong khi Tree-LSTM làm mỗi epoch chậm gấp khoảng 3,6 lần.
- **Q2, ngữ cảnh đồ thị có giúp không:** có.
  - SS-GNN − B3 (`tune-b3-04-26a0cd62`, `main-b3-s1-87b61acb`, `main-b3-s2-6600f745`) là 0,0863, khoảng [0,0079; 0,1620].
  - Cận dưới sát 0.
- **Q3, có hơn luật không:** có.
  - SS-GNN − B0a (`b0a-data-v1`) là 0,3177, khoảng [0,2434; 0,3940].
  - SS-GNN − B0b (`b0b-data-v1`) là 0,3389, khoảng [0,2488; 0,4254].
- **Q4, so với Slither:** có, theo luật đã chốt.
  - SS-GNN − B1 (`slither-test`) là 0,4028, khoảng [0,3163; 0,4900].
  - Slither đo dạng "gọi rồi mới ghi trạng thái", không đo chỗ đặt khóa. Theo nhãn chấm tay, B1 có F1 cao nhất (0,2609).
- **Q5, ảnh hưởng của nhiễu nhãn:** rất lớn.
  - Trên 150 câu lệnh của D-07, F1 của SS-GNN là 0,6239 ± 0,0775 theo nhãn tự động và 0,0803 ± 0,0099 theo nhãn chấm tay, vì nhãn chấm tay chỉ có 4 câu lệnh nhãn 1.
  - Phân tích lỗi E-05 xếp 25/30 cảnh báo nhầm và 24/30 bỏ sót của SS-GNN vào nhóm "thiếu ngữ cảnh ngoài hàm" (`implement/docs/reports/error-analysis.md`).
- **Kịch bản RQ3 (X-01), attention theo loại câu lệnh có hơn GNN phổ biến không:** chưa thấy khác biệt rõ.
  - Trên test, GCN, GGNN, GAT, GATv2 đạt F1 câu lệnh 0,4983, 0,5165, 0,5052, 0,4861 (3 seed, lưới thu gọn); B2 đạt 0,5040, SS-GNN 0,5166.
  - Cả 8 hiệu B2 − rq3-\* và SS-GNN − rq3-\* có khoảng 95% chứa 0 (`implement/results/x01/bootstrap.json`).

Tóm lại, SS-GNN do nhóm hiện thực tìm lại chỗ lập trình viên đặt khóa tốt hơn rõ so với luật và Slither, và phần học trên đồ thị có giúp. Nhưng thí nghiệm chưa cho thấy Tree-LSTM giúp ích, cũng chưa cho thấy attention theo loại câu lệnh hơn các GNN phổ biến (X-01). Phần lớn lỗi còn lại cần thông tin nằm ngoài thân hàm.

## 5.3. Hạn chế chính và hướng tiếp

- **Nhãn đo chỗ đặt khóa, không đo lỗ hổng đã xác nhận.** Hướng tiếp: kiểm tra nhãn bởi chuyên gia, và báo thêm chỉ số trên nhãn đã kiểm tra.
- **Mô hình chỉ thấy thân hàm.** Hướng tiếp: thêm cạnh phụ thuộc dữ liệu (việc mở rộng X-05), phân tích liên thủ tục.
- **Chỉ có reentrancy.** Hướng tiếp: thêm một loại SBP hoặc loại lỗ hổng thứ hai.
- **Huấn luyện trên GPU không tất định.** 5 lần chạy lại cùng cấu hình cho F1 validation 0,5855–0,6134; lần tái lập trên bản clone sạch nằm trong dung sai đo được nhưng không trùng từng chữ số (báo cáo việc I-04). Muốn trùng khớp phải huấn luyện trên CPU hoặc bật thuật toán tất định (báo cáo việc E-04, mục 6).
- **Mô hình còn khác bài báo ở vài điểm.** Đã đối chiếu với toàn văn; chỗ còn khác (không có cạnh def-use, không dùng InferCode, tự chọn số lớp và lr) ghi ở sổ căn cứ mục 14. Hướng tiếp: cạnh def-use (ý trên) và embedding tiền huấn luyện thay cho embedding học từ đầu.

# Đối chiếu tiêu chí chấm

Tiêu chí lấy từ yêu cầu đồ án (`docs/Project.md`), thang 1-3-5-1. Nhóm theo nhánh "bài báo không có mã nguồn chia sẻ công khai" (phần 1, mục 1.7). Mỗi dòng dưới đây dẫn tới tệp hoặc kết quả cụ thể. Cột "Còn thiếu" được cập nhật trước khi nộp.

| # | Tiêu chí | Điểm | Minh chứng | Còn thiếu |
| --- | --- | --- | --- | --- |
| 1 | Hiểu rõ ngữ cảnh, vai trò, vấn đề của bài toán và kỹ năng thuyết trình | 1 | Phần 1 của báo cáo (`implement/report/01-boi-canh.md`): reentrancy, hai thách thức của bài báo, phát biểu bài toán; slide bốn phần (`implement/slides/`); 32 câu hỏi phản biện, mỗi câu có ý trả lời và nguồn, gồm 8 câu nền tảng học máy (`implement/docs/qa-bank.md`) | Video demo (`implement/slides/README.md` mục 4); bản PDF của slide |
| 2 | Nắm bắt và giải thích được phương pháp, kỹ thuật | 3 | Mỗi trụ cột của bài báo có một phần riêng, do người hiện thực trụ cột đó trình bày: SBP (phần 2), đồ thị mã (phần 3), SS-GNN (phần 4). Ba đặc tả `implement/docs/specs/sbp-label-spec.md`, `code-graph-spec.md`, `model-eval-protocol.md`. Sơ đồ do nhóm vẽ: Hình 2.1, Hình 4.1, và các hình sinh từ bộ dựng đồ thị ở phần 3. Phần nào nhóm tự chốt đều ghi [ĐX] hoặc [CXM]; sổ căn cứ `implement/docs/evidence-log.md`. Mô hình đã đối chiếu với toàn văn: công thức, trang và đoạn trích ở sổ căn cứ mục 13; chỗ mã còn khác bài báo và tác động ở mục 14 (K1–K11) | Không |
| 3 | Hiện thực và demo; biện luận, phân tích ưu và nhược điểm | 5 | **Hiện thực:** mã `implement/src/sbpvd/` (dữ liệu, đồ thị, mô hình, huấn luyện, đánh giá) với bộ test `implement/tests/`; bộ dữ liệu `data-v1` (tag Git `data-v1`, `implement/configs/data-v1.lock.json`). **Demo:** `python -m sbpvd.demo`, 5 tệp mẫu, `implement/docs/demo-guide.md`, kịch bản ở phần 3, mục 3.9. **Biện luận:** hạn chế của dữ liệu (phần 2, mục 2.9), của biểu diễn (phần 3, mục 3.7), ưu và nhược điểm gắn với kết quả (phần 4, mục 4.6), phân tích lỗi (`implement/docs/reports/error-analysis.md`). **Kết quả:** bảng thực nghiệm sinh từ registry (`implement/results/tables/`, phần 4, mục 4.4); demo với checkpoint final (`implement/results/demo/`) | Bản PDF của báo cáo |
| 4 | Điểm cộng: hiện thực được phương pháp và thực nghiệm kịch bản được đề cập trong tài liệu | 1 | SS-GNN hiện thực theo pt. 1–6 của toàn văn (`arch: paper`, `implement/src/sbpvd/models/ssgnn.py`), huấn luyện trên dữ liệu dựng theo ý tưởng SBP của bài báo, ở mức câu lệnh và mức hợp đồng; có thí nghiệm bỏ từng thành phần (B2, B3) và so với công cụ phân tích tĩnh (B1). Kịch bản của bài báo được chọn để làm: RQ3, so lớp GNN (X-01; phần 4, mục 4.9; P-04 mục 3.3), đã chạy trên `data-v1` (24 run tune và 12 dòng test trong registry; `implement/results/x01/`): bốn GNN phổ biến chưa khác rõ so với B2 và SS-GNN. Lệnh chạy lại toàn bộ: `run-full.ps1`, `implement/docs/reproduce.md` | Chưa có: các loại lỗ hổng khác ngoài reentrancy |

**Lưu ý khi chấm tiêu chí 4.** Kết quả của nhóm không so trực tiếp được với số của bài báo (phần 4, mục 4.5): khác mức đánh giá, dữ liệu, luật nhãn và mô hình. Điểm cộng, nếu có, dựa trên việc hiện thực và thực nghiệm được phương pháp, không dựa trên việc đạt bằng số của bài báo.

# Phụ lục A. Đóng góp của từng thành viên

Sinh từ nhật ký của `plan/trang-thai-cong-viec.md` và phân công ban đầu ở `plan/phan-cong-ban-dau.md`. "Người thực hiện" lấy từ dòng nhật ký chuyển việc sang ✅; "làm thay" nghĩa là người đó làm việc mà kế hoạch ban đầu giao cho thành viên khác. "Cùng góp phần" là những người khác có dòng nhật ký của việc đó (bắt đầu, làm trước, bổ sung) trước khi việc xong. Từ dòng nhật ký #93 trở đi: Mọi việc làm trên máy của Danh, với AI agent hỗ trợ. Đợt hoàn thiện của Trường kết thúc ở dòng #92 (commit cuối `3d6fc4e`). Phần AI agent hỗ trợ ghi ở mục 8 của từng báo cáo việc trong `plan/bao-cao-viec/`.

| Mã | Việc | Người chính (kế hoạch ban đầu) | Người thực hiện | Cùng góp phần | Trạng thái | Sửa lỗi, bổ sung sau |
| --- | --- | --- | --- | --- | --- | --- |
| P-01 | Sổ căn cứ, căn cứ chọn nhánh rubric | Nhi | Nhi | — | ✅ Xong | — |
| P-02 | Đặc tả cơ chế bảo vệ (SBP) và luật gán nhãn, ≥12 tệp `.sol` mẫu | Nhi | Nhi | Danh | ✅ Xong | — |
| P-03 | Đặc tả đồ thị (nút, cạnh, cách chuẩn hóa token), ≥15 tệp `.sol` mẫu | Trường | Danh (làm hộ Trường) | — | ✅ Xong | — |
| P-04 | Đặc tả mô hình và cách làm thí nghiệm | Danh | Danh | — | ✅ Xong | — |
| P-05 | Khung repo và môi trường (làm đầu tiên) | Danh | Danh | — | ✅ Xong | — |
| D-01 | Thu thập hợp đồng (ưu tiên `sbp_dataset`), lập manifest, khảo sát đủ dữ liệu chưa | Nhi | Nhi | — | ✅ Xong | — |
| R-04 | Báo cáo và slide phần bối cảnh bài toán | Nhi | Nhi | — | ✅ Xong | bổ sung: Trường (làm thay Nhi) |
| S-01 | Schema `sample-v1` và bộ kiểm tra | Nhi | Nhi | — | ✅ Xong | — |
| G-01 | Đọc AST, chuẩn hóa giữa các phiên bản solc, đổi vị trí byte sang dòng–cột | Trường | Trường | — | ✅ Xong | — |
| S-02 | Schema `graph-v1`, bộ kiểm tra, ≥200 đồ thị giả cho C | Trường | Trường | — | ✅ Xong | — |
| M-01 | Child-sum Tree-LSTM xử lý theo tầng | Danh | Danh | — | ✅ Xong | — |
| S-03 | Schema `prediction-v1` và `metrics-v1` | Danh | Danh | — | ✅ Xong | — |
| D-02 | Biên dịch hàng loạt nhiều phiên bản solc, hàm `compile_file()` dùng chung | Nhi | Nhi | — | ✅ Xong | sửa lỗi: Nhi |
| E-01 | Bộ tính Precision, Recall, F1, PR-AUC | Trường | Trường | — | ✅ Xong | — |
| G-02 | Tách nút câu lệnh và cây AST con; hàm `enclosing_statement` | Trường | Trường | — | ✅ Xong | — |
| G-05 | Từ vựng và chuyển đồ thị sang tensor PyG | Danh | Danh | — | ✅ Xong | — |
| D-03 | Tìm cơ chế khóa: modifier `nonReentrant` và khóa viết trong thân hàm | Nhi | Nhi | — | ✅ Xong | — |
| G-03 | Dựng CFG cấp câu lệnh — việc khó nhất của nhóm | Trường | Trường | — | ✅ Xong | — |
| M-02 | SS-GNN và hai biến thể so sánh B2, B3 | Danh | Danh | — | ✅ Xong | — |
| M-03 | Huấn luyện, lưu và nạp checkpoint | Danh | Danh | — | ✅ Xong | sửa lỗi: Trường |
| M-04 | Xuất dự đoán | Danh | Danh | — | ✅ Xong | — |
| D-04 | Gỡ cơ chế khóa, biên dịch lại, so AST trước và sau | Nhi | Nhi | — | ✅ Xong | — |
| D-05 | Gán nhãn câu lệnh, xuất `samples` | Nhi | Nhi | — | ✅ Xong | — |
| I-01 | Chạy thông cả chuỗi trên dữ liệu giả | Danh | Trường (làm thay Danh) | — | ✅ Xong | — |
| D-10 | Kiểm kê và đối chiếu bộ dữ liệu của tác giả | Nhi | Nhi | — | ✅ Xong | — |
| I-02 | Chạy thông cả chuỗi trên một ít dữ liệu thật | Nhi | Trường (làm thay Nhi) | — | ✅ Xong | — |
| G-04 | Xuất đồ thị cho toàn bộ dữ liệu, gắn nhãn | Trường | Trường | — | ✅ Xong | — |
| D-06 | Lọc trùng, chia train/val/test theo nhóm, gắn tag `data-v1` | Danh | Trường (làm thay Danh) | — | ✅ Xong | — |
| E-02 | Baseline B0 bằng luật (không học máy) | Nhi | Trường (làm thay Nhi) | — | ✅ Xong | — |
| E-03 | Baseline Slither | Trường | Trường | — | ✅ Xong | sửa lỗi: Trường |
| I-03 | Demo CLI và 5 tệp mẫu | Trường | Trường | — | ✅ Xong | sửa lỗi: Trường; bổ sung: Danh |
| D-07 | Kiểm tra nhãn bằng tay lượt 1, tính kappa với lượt 2 | Danh | Trường (làm thay Danh) | — | ✅ Xong | — |
| D-08 | Thống kê dữ liệu, phân tích nhãn mâu thuẫn | Nhi | Trường (làm thay Nhi) | — | ✅ Xong | sửa lỗi: Trường (làm thay Nhi) |
| R-01 | Báo cáo và slide phần dữ liệu SBP | Nhi | Trường (làm thay Nhi) | — | ✅ Xong | — |
| D-09 | Chấm nhãn bằng tay lượt 2 (độc lập với lượt 1) | Trường | Trường | — | ✅ Xong | — |
| E-04 | Thực nghiệm chính: SS-GNN, B2, B3, B0, B1, ≥3 seed | Danh | Danh | Trường | ✅ Xong | — |
| E-05 | Phân tích cảnh báo nhầm và bỏ sót | Trường | Danh | Trường | ✅ Xong | — |
| R-03 | Báo cáo và slide phần mô hình và kết quả | Danh | Danh | Trường | ✅ Xong | — |
| R-05 | Biên tập báo cáo tổng, bảng đối chiếu rubric | Nhi | — | Trường, Danh | 🟩 Sẵn sàng | — |
| R-02 | Báo cáo và slide phần đồ thị và demo | Trường | Danh | Trường | ✅ Xong | — |
| R-06 | Ghép slide, ngân hàng câu hỏi, video demo | Trường | — | Trường, Danh | 🟩 Sẵn sàng | — |
| I-04 | Lệnh chạy lại toàn bộ, hướng dẫn tái lập | Danh | Danh | Trường | ✅ Xong | — |

| Thành viên | Việc chính theo kế hoạch ban đầu | Việc đã ✅ do người này thực hiện | Trong đó làm thay người khác | Việc có góp phần nhưng người khác đóng hoặc chưa xong |
| --- | ---: | ---: | ---: | ---: |
| Nhi | 15 | 10 | 0 | 0 |
| Trường | 13 | 16 | 7 | 7 |
| Danh | 14 | 19 | 1 | 3 |

# Phụ lục B. Danh mục nguồn

Bảng nguồn chép từ sổ căn cứ (`implement/docs/evidence-log.md`, mục 2). Mã TL-xx, NTC-xx, CXM-xx trong báo cáo tra ở mục 3, 4 và 10 của sổ, kèm đoạn trích nguyên văn.

| Mã | Nguồn | Loại |
| --- | --- | --- |
| S1 | `docs/Fine-grained … - Science.pdf` | Bài báo |
| S2 | `docs/Fine-grained … - Science.md` | Bản chuyển chữ của S1 |
| S3 | `docs/Project.md` | Yêu cầu đồ án |
| S4 | `docs/tong-quan-de-tai-smart-contract-vulnerability-detection.md` | Tổng quan của nhóm |
| S5 | <https://github.com/smartcontract-detect-yzu/sbp_dataset> | Dữ liệu của nhóm tác giả |
| S6 | <https://github.com/smartcontract-detect-yzu/BSP_SC> | Mã của nhóm tác giả |
| S7 | [Semantic Scholar API](https://api.semanticscholar.org/graph/v1/paper/DOI:10.1016/j.jss.2023.111919?fields=title,isOpenAccess,openAccessPdf) | Siêu dữ liệu |
| S8 | [OpenAlex](https://api.openalex.org/works/doi:10.1016/j.jss.2023.111919) | Siêu dữ liệu |
| S9 | [Crossref](https://api.crossref.org/works/10.1016/j.jss.2023.111919) | Siêu dữ liệu |
| S10 | Ressi và cộng sự, [arXiv 2407.18639](https://arxiv.org/abs/2407.18639) | Nguồn thứ cấp |
| S11 | Zhu và cộng sự, [arXiv 2504.17977](https://arxiv.org/abs/2504.17977) | Nguồn thứ cấp |
| S12 | [defect-datasets.github.io](https://defect-datasets.github.io/) | Danh mục bộ dữ liệu |
| S13 | [Solidity 0.8.34, Security Considerations](https://docs.soliditylang.org/en/v0.8.34/security-considerations.html) | Tài liệu chính thức của Solidity |
| S14 | [ethereum.org, Smart contract security](https://ethereum.org/en/developers/docs/smart-contracts/security/) | Tài liệu của cộng đồng Ethereum |
| S15 | Toàn văn bài báo, JSS 209 (2024) 111919, 14 trang | Bài báo |
| S16 | [Halborn, Month in Review: Top DeFi Hacks of July 2025](https://www.halborn.com/blog/post/month-in-review-top-defi-hacks-of-july-2025) | Blog của công ty bảo mật |
| S17 | [OWASP Smart Contract Top 10, SC05:2025 - Reentrancy](https://owasp.github.io/www-project-smart-contract-top-10/2025/en/src/SC05-reentrancy-attacks.md) | Danh sách lỗ hổng phổ biến của OWASP |

**Công trình được nhắc trong báo cáo.** Các công trình dưới đây được bài báo trích (mã TL tương ứng trong sổ căn cứ), hoặc là công cụ, dữ liệu nhóm dùng.

| Công trình | Dùng ở | Căn cứ |
| --- | --- | --- |
| Tai, Socher, Manning (2015). *Improved Semantic Representations From Tree-Structured Long Short-Term Memory Networks*. ACL | Child-sum Tree-LSTM (phần 4) | Bài báo trích [TL-05] |
| Li và cộng sự (2015). *Gated Graph Sequence Neural Networks* | GGNN (phần 4) | Bài báo trích [TL-15]; tên mô hình là suy luận [CXM-09] |
| Kipf, Welling (2016); Veličković và cộng sự (2017); Brody và cộng sự (2021) | Ba loại GNN còn lại bài báo so sánh; việc mở rộng X-01 | Bài báo trích [TL-15, TL-25] |
| Zhou và cộng sự (2019) | Ví dụ dùng GNN trên đồ thị mã | Bài báo trích [TL-24] |
| Feist và cộng sự (2019). Slither | Baseline B1, đối chiếu CFG (phần 3) | Bài báo trích [TL-14]; Slither là suy luận [CXM-08]; nhóm dùng Slither 0.11.6 |
| Durieux và cộng sự (2020). Đánh giá công cụ phân tích hợp đồng Ethereum | Nguồn SmartBugs-wild (phần 2): `github.com/smartbugs/smartbugs-wild`, commit `91ec175` ghim trong `implement/configs/data.yaml` | Bài báo trích [TL-22] |
| Bui và cộng sự. *InferCode* | Embedding token của BSP_SC; nhóm không dùng | Bài báo trích [TL-21]; [CXM-14] |
| `sbp_dataset`, BSP_SC của nhóm tác giả | Nguồn hợp đồng; đọc mã để tham khảo; không phát hành lại | S5, S6 ở bảng trên |

# Phụ lục C. Phần còn chờ

Không còn phần nào chờ.
