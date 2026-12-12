# Kịch bản demo toàn trình (khoảng 8 phút)

**Người xem cần nhớ một câu:** từ những chỗ lập trình viên đã đặt khóa, nhóm tự sinh nhãn cho gần một triệu dòng mã, học một mô hình đọc cấu trúc mã, và mô hình chỉ ra từng câu lệnh cần xem lại. Mọi con số trên màn hình đều truy được về một lần chạy.

Demo dùng trang **toàn trình** (`docs/demo-guide.md` mục 10). Một hợp đồng, mẫu 3 `GuardedBank`, đi qua 8 bước; mỗi bước ghi mã các việc của nhóm mà nó minh họa. Số liệu dưới đây là kết quả thật với checkpoint final, đọc từ trang.

## Chuẩn bị

- Ở gốc repo chạy `.\run-demo.ps1`. Đợi cửa sổ dòng lệnh in "Trang toàn trình sẵn sàng (7 mô hình)", rồi mở `http://127.0.0.1:8765/toan-trinh`.
- Bấm `F` để toàn màn hình. Chuyển bước bằng `→` (bút trình chiếu dùng được), quay lại bằng `←`.
- Máy không có checkpoint hoặc không chạy được máy chủ: mở `implement/results/demo/toan-trinh.html` bằng trình duyệt. Trang giống hệt, kết quả đã chạy sẵn, đầu trang ghi "Bản tĩnh dự phòng". Nói rõ điều đó với người xem.
- Chỉ chiếu cửa sổ trình duyệt; cửa sổ dòng lệnh có đường dẫn chứa tên tài khoản máy.

## Bước 1. Dữ liệu (khoảng 90 giây)

**Màn hình:** cột 1 là mã gốc, lời gọi `nonReentrant` ở dòng 21 bị gạch đỏ; cột 2 là các bước kiểm chứng; cột 3 là biến thể đã gỡ khóa, dòng 23 mang nhãn 1. Hàng dưới là phễu số liệu của cả kho mã.

> Bài báo giải bài toán thiếu nhãn bằng một ý: lập trình viên chỉ đặt khóa chống reentrancy ở chỗ họ thấy nguy hiểm. Đây là hàm `withdraw` có khóa `nonReentrant`.
>
> Ngay lúc này, trang đang chạy đúng mã nhóm đã dùng để dựng dữ liệu. Bộ nhận khóa tìm ra khóa dựa trên cấu trúc AST, không dựa vào tên. Nhóm xóa lời gọi khóa, biên dịch lại và so AST: chỉ khác đúng nút đã gỡ. Trong hàm đã gỡ khóa, câu lệnh gọi ra ngoài ở dòng 23 thành nhãn 1, các câu lệnh khác nhãn 0. Hàm `deposit` không có khóa nên là mẫu trung tính.
>
> Chạy trên cả kho mã: 111.047 tệp nguồn, 1.155.708 hàm được xét, 15.640 hàm có khóa. Ra 1.101.072 mẫu hàm, sau lọc trùng còn 130.520, chia train, validation, test theo nhóm hợp đồng.

## Bước 2. Đồ thị mã (khoảng 60 giây)

**Thao tác:** nút dòng 23 đang được chọn; bấm `↓` một hai lần rồi quay lại dòng 23.

> Mỗi hàm thành một đồ thị. Nút là câu lệnh, nối theo luồng chạy: đây là CFG nhóm tự dựng. Nút ảo `v_fun` theo bài báo nối tới mọi câu lệnh để gom ngữ cảnh cả hàm.
>
> Bên phải là bên trong một nút: cây AST của câu lệnh gửi tiền, và loại câu lệnh, ở đây là `VariableDeclarationStatement` (khai báo biến, vế phải là lời gọi ra ngoài có gửi tiền). Hai thứ này là đầu vào của mô hình.

## Bước 3. Mô hình (khoảng 60 giây)

**Màn hình:** sơ đồ Tree-LSTM → GNN → MLP; bảng điểm của 7 mô hình cho từng câu lệnh của `withdraw`.

> Tree-LSTM đọc cây AST thành nghĩa cú pháp của từng câu lệnh. GNN với attention theo loại câu lệnh lấy thêm ngữ cảnh từ hàng xóm trên đồ thị. Cấu hình final có 476.389 tham số, chọn trên validation.
>
> Bảng này là 7 mô hình nhóm đã huấn luyện cùng chấm một hàm: SS-GNN, hai bản bỏ bớt B2 và B3, và bốn lớp GNN phổ biến của X-01. Cả bảy cùng cho dòng 23 điểm trên 0,97 và các dòng khác gần 0. Trên ví dụ này, riêng câu lệnh đã mang gần hết tín hiệu; phần đồ thị góp bao nhiêu thì phải xem trên cả tập test, ở bước 5.

## Bước 4. Phát hiện (khoảng 60 giây)

**Màn hình:** mã gốc, dòng 23 tô vàng, điểm 0,991.

> Đây là việc công cụ làm khi người dùng đưa vào một tệp. Hàm này đã có khóa mà vẫn bị báo, vì đồ thị chỉ lấy thân hàm nên mô hình không thấy modifier. Đó cũng chính là cách nhãn được sinh ở bước 1: gỡ khóa đi thì thân hàm y hệt. Nên đọc điểm cao là "chỗ này giống chỗ người ta hay khóa", chưa phải "chỗ này chắc chắn có lỗi".

**Nếu còn thời gian:** đổi ô "Mẫu" sang Mẫu 2 (đã sửa thứ tự gửi tiền, trừ số dư) để thấy mô hình vẫn báo: nó chưa phân biệt thứ tự trước sau. Hoặc bấm "Mở công cụ phát hiện" để sửa mã và kéo ngưỡng.

## Bước 5. Kết quả (khoảng 75 giây)

> F1 trên câu lệnh của tập test: SS-GNN 0,5166, cao nhất. Hơn rõ hai luật và Slither, và hơn rõ B3, bản không học trên đồ thị. Chưa hơn rõ B2, bản bỏ Tree-LSTM: khoảng 95% của hiệu là từ −0,0581 đến 0,0827, có chứa 0. Bốn lớp GNN của X-01 cũng không khác rõ: 0 trên 8 phép so.
>
> Nhóm nói thẳng: kết quả không ủng hộ nhận định Tree-LSTM giúp ích, trên dữ liệu và cấu hình của nhóm.

## Bước 6. Lỗi và nhãn (khoảng 60 giây)

> Nhóm đọc lại 120 cảnh báo nhầm và bỏ sót. 68,3% là do thiếu ngữ cảnh: điều quyết định nằm ngoài thân hàm, như modifier hay hợp đồng khác.
>
> Bên phải là câu hỏi khó nhất: nhãn tự động đúng đến đâu? Chấm tay 75 câu lệnh nhãn 1 thì chỉ 2 câu khai thác được thật. Nghĩa là nhãn phản ánh "chỗ lập trình viên thấy cần khóa", không phải lỗ hổng đã xác nhận. Người chấm và người phân loại lỗi là tác tử AI, nhóm ghi rõ trong báo cáo.

## Bước 7. Tái lập (khoảng 45 giây)

> Mọi con số ở các bước trước đọc từ registry: mỗi lần chạy ghi run ID, cấu hình, commit, hash dữ liệu, checkpoint. Lệnh kiểm tra đối chiếu 120 dòng registry, không lỗi. Chạy lại một run trên bản clone sạch: F1 lệch 0,0020, trong dung sai 0,044 đo bằng 5 lần chạy lặp trên cùng GPU.

## Bước 8. Tổng kết (khoảng 20 giây)

> Đây là toàn bộ việc nhóm đã làm, từ đặc tả, dữ liệu, đồ thị, mô hình tới đánh giá và demo. Bấm vào việc nào cũng quay lại bước minh họa nó.

## Câu chốt

> Tóm lại: nhóm hiện thực trọn chuỗi của bài báo, từ tự sinh nhãn tới chỉ ra từng câu lệnh, đo trung thực trên tập test khóa, và chỉ rõ chỗ mô hình chưa làm được.

## Lưu ý

- Không chiếu mẫu 5 (mã của tác giả, không có giấy phép). Trang toàn trình không có mẫu này.
- Số liệu trên trang đọc từ tệp kết quả, nên nếu chạy lại thí nghiệm thì lời nói phải theo số mới trên trang.
- Giao diện không chạy được và không có bản tĩnh: mở các trang `results/demo/*.html` (`docs/demo-guide.md` mục 6).

## Phụ lục: bản 3 phút cho người chưa biết gì

Dùng khi người xem không chuyên, hoặc khi chỉ có 3 phút. Bản này chỉ dùng công cụ phát hiện (`http://127.0.0.1:8765`), không đi qua các bước của nhóm.

**Người xem cần hiểu được một câu:** công cụ đọc mã của một "két tiền tự động" trên mạng và chỉ ra đúng dòng mã có thể bị lợi dụng để rút tiền nhiều lần.

### Chuẩn bị

- Ở thư mục gốc repo chạy `.\run-demo.ps1`. Trình duyệt mở `http://127.0.0.1:8765`.
- Bấm `F` để vào chế độ trình chiếu: chữ to, ẩn các bảng số liệu.
- Chép sẵn đoạn mã **Bản A** (cuối tệp) vào bộ nhớ tạm.
- Chỉ quay hoặc chiếu cửa sổ trình duyệt.

### Cảnh 1: Két tiền tự động (khoảng 30 giây, chưa thao tác gì)

> Hãy tưởng tượng một chiếc két sắt đặt trên mạng. Ai cũng gửi tiền vào được và tự rút phần của mình ra. Không có nhân viên nào trông két: mọi việc chạy theo một đoạn mã viết sẵn. Đoạn mã đó gọi là *hợp đồng thông minh*.
>
> Đưa lên mạng rồi thì đoạn mã không sửa được nữa, và tiền trong két là tiền thật. Nếu mã có lỗi, kẻ gian có thể rút sạch két. Trong vụ theDAO, kẻ gian đã lợi dụng một lỗi như vậy và lấy đi khoảng 70 triệu đô la.

### Cảnh 2: Lỗi "rút lại giữa chừng" (khoảng 30 giây)

> Lỗi nổi tiếng nhất có tên *reentrancy*, tạm gọi là lỗi rút lại giữa chừng.
>
> Hình dung một quầy rút tiền làm theo thứ tự: đưa tiền cho bạn trước, rồi mới gạch sổ. Đúng lúc đang cầm tiền, bạn xin rút tiếp. Sổ chưa bị gạch nên quầy vẫn tưởng bạn còn tiền, và đưa tiếp. Cứ thế cho tới khi két rỗng.
>
> Lỗi nằm ở **thứ tự**: đưa tiền trước, ghi sổ sau.

### Cảnh 3: Cho công cụ đọc một chiếc két có lỗi (khoảng 60 giây)

**Thao tác:** bấm `1` → bấm `E` → `Ctrl+A` → `Ctrl+V` (dán Bản A) → `Ctrl+Enter`.

**Màn hình:** đúng một dòng được tô vàng, dòng 13 (`msg.sender.call{value: tien}`), điểm 0,994.

> Đây là mã của một chiếc két như thế, nhóm đặt tên là `HeoDat`, tức heo đất. Bạn không cần đọc hiểu mã. Chỉ cần biết hàm `rutTien` làm ba việc: xem số dư, gửi tiền ra, rồi đặt số dư về 0.
>
> Tôi bấm phân tích… Công cụ tô vàng đúng một dòng: dòng 13, dòng gửi tiền. Điểm của dòng này là 0,99; điểm càng gần 1 thì dòng đó càng giống chỗ nguy hiểm. Các dòng còn lại đều gần 0.
>
> Công cụ chỉ đúng chỗ: tiền được gửi ở dòng 13, mà tới dòng 15 sổ mới được gạch. Nó không chỉ nói chung chung "két này có lỗi", mà chỉ ra từng dòng. Đó là điểm chính của bài báo nhóm hiện thực.

### Cảnh 4: Sửa lỗi thử (khoảng 30 giây)

**Thao tác:** bấm `E`, chuyển dòng `soDu[msg.sender] = 0;` lên trên dòng gửi tiền (hoặc dán **Bản B**) → `Ctrl+Enter`.

**Màn hình:** dòng gửi tiền, giờ là dòng 14, vẫn được tô vàng, điểm 0,995.

> Giờ tôi sửa theo cách đúng: gạch sổ trước, gửi tiền sau. Phân tích lại…
>
> Công cụ vẫn tô dòng gửi tiền. Đây là giới hạn của mô hình. Nó nhận ra "đây là chỗ gửi tiền ra ngoài, loại chỗ hay gây lỗi", nhưng chưa phân biệt được thứ tự trước sau. Vì vậy công cụ dùng để chỉ ra chỗ cần kiểm tra trước, không thay được người kiểm tra.

### Cảnh 5: Máy học từ đâu (khoảng 30 giây, không thao tác)

> Vậy làm sao máy biết dòng nào nguy hiểm, khi không ai ngồi đánh dấu cho nó?
>
> Ý tưởng của bài báo: lập trình viên cẩn thận hay gắn một "ổ khóa" chặn lỗi này vào những hàm nguy hiểm. Nhóm gom 130.520 hàm từ mã thật. Ở những hàm có khóa, nhóm tháo khóa ra và đánh dấu các dòng gửi ra ngoài là nguy hiểm. Nhờ vậy gần một triệu dòng mã có nhãn mà không ai phải đánh dấu tay.
>
> Cũng vì thế, máy học được "chỗ nào giống chỗ người ta hay khóa", chứ chưa học được "chỗ nào chắc chắn bị lợi dụng". Điều này giải thích kết quả ở cảnh 4.

### Câu chốt (khoảng 10 giây)

> Tóm lại: đưa vào mã của một két tiền tự động, công cụ chỉ ra từng dòng có thể bị lợi dụng để rút tiền nhiều lần. Nó giúp người kiểm tra biết nên nhìn vào đâu trước, nhất là khi có hàng nghìn hợp đồng phải xem.

---

### Mã dùng trong demo

Dán nguyên văn, kể cả hai dòng đầu, để số dòng khớp với kịch bản. Kết quả ghi trong kịch bản là kết quả chạy thật với checkpoint final (`tune-ssgnn-16-75f279ea`, ngưỡng τ = 0,9741).

**Bản A, có lỗi** (dòng 13 được tô, điểm 0,9943):

```solidity
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

contract HeoDat {
    mapping(address => uint256) public soDu;

    function guiTien() external payable {
        soDu[msg.sender] += msg.value;
    }

    function rutTien() external {
        uint256 tien = soDu[msg.sender];
        (bool ok, ) = msg.sender.call{value: tien}("");
        require(ok);
        soDu[msg.sender] = 0;
    }
}
```

**Bản B, đã sửa thứ tự** (dòng 14 vẫn được tô, điểm 0,9953):

```solidity
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

contract HeoDat {
    mapping(address => uint256) public soDu;

    function guiTien() external payable {
        soDu[msg.sender] += msg.value;
    }

    function rutTien() external {
        uint256 tien = soDu[msg.sender];
        soDu[msg.sender] = 0;
        (bool ok, ) = msg.sender.call{value: tien}("");
        require(ok);
    }
}
```
