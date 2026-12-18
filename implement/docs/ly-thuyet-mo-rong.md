# Lý thuyết cho ba việc mở rộng: X-05, X-04, X-08

Tài liệu này giải thích bằng lời thường ba việc nhóm làm thêm để tái hiện gần bài báo hơn. Người đọc là cả nhóm, và đây cũng là chỗ tra khi bị hỏi lúc trình bày. Định nghĩa chính xác, ví dụ tính tay và luật kết luận nằm ở ba đặc tả:

- X-05, cạnh def-use: [`specs/def-use-spec.md`](specs/def-use-spec.md)
- X-04, tràn số: [`specs/overflow-label-spec.md`](specs/overflow-label-spec.md)
- X-08, SmartCheck: [`specs/smartcheck-protocol.md`](specs/smartcheck-protocol.md)

Hiện mới xong phần lý thuyết. Chưa có mã, chưa có số liệu kết quả. `data-v1`, mô hình final, slide và demo giữ nguyên; kết quả mới sẽ nằm ở thư mục riêng (`results/x05/`, `results/x04/`, `results/x08/`) và được báo cáo riêng.

---

## 1. X-05: cạnh phụ thuộc dữ liệu (def-use)

**Bài báo làm gì.** Đồ thị của bài báo có hai loại cạnh: cạnh luồng điều khiển (CFG, câu lệnh nào chạy sau câu lệnh nào) và cạnh luồng dữ liệu, nối câu lệnh ghi một biến với câu lệnh đọc biến đó (trang 6–7). Đồ thị của nhóm hiện chỉ có loại thứ nhất.

**Vì sao trước đây chưa làm được.** Khi dựng đồ thị, nhóm đổi tên biến thành vai trò (`STATE_VAR`, `LOCAL_VAR`, …) để mô hình không học thuộc tên. Đồ thị đã lưu vì thế không còn biết hai chữ `amount` có phải cùng một biến hay không. X-05 tính cạnh dữ liệu từ AST (cây cú pháp của mã do solc xuất ra), nơi mỗi biến có mã khai báo riêng.

**Nhóm làm gì.** Dùng phép phân tích "reaching definitions" (định nghĩa nào còn hiệu lực tới đâu). Có cạnh từ câu lệnh A tới câu lệnh B khi:
- A ghi biến x;
- B đọc x;
- có một đường chạy từ A tới B mà không câu lệnh nào ở giữa ghi đè cả biến x.

**Ví dụ nhỏ.**

```solidity
uint256 amount = balances[msg.sender];             // 1
require(amount > 0);                               // 2
(bool ok, ) = msg.sender.call{value: amount}("");  // 3
require(ok);                                       // 4
balances[msg.sender] = 0;                          // 5
```

Cạnh dữ liệu: 1→2 và 1→3 (qua `amount`), 3→4 (qua `ok`). Câu lệnh 5 không có cạnh dữ liệu nào, vì sau nó không còn câu lệnh nào đọc `balances`.

**Kỳ vọng.**
- Đo thử trên 332 hàm của train: mỗi hàm trung bình thêm khoảng 3,5 cạnh mới, nhưng 1/3 số hàm không có cạnh dữ liệu nào.
- Ở lỗi reentrancy, phần quan trọng là "ghi số dư **sau** lời gọi ra ngoài", mà theo ví dụ trên thì phần này không tạo cạnh. Vì vậy cạnh def-use có thể giúp rất ít. Nếu vậy thì đó vẫn là một kết quả hợp lệ.

**Cách kết luận (chốt trước khi chạy).**
- Huấn luyện `ssgnn-du` (SS-GNN có thêm cạnh dữ liệu) trên đúng lưới 24 cấu hình như SS-GNN, với 3 seed.
- So với SS-GNN trên cùng tập test.
- Chỉ nói "có giúp" khi khoảng tin cậy 95% của hiệu F1 nằm hẳn trên 0 **và** hiệu dương ở cả 3 seed. Điều kiện thứ hai cần có vì chạy lại trên GPU đã tự lệch tới 0,018 F1.

**Giới hạn.**
- Chỉ xét trong một hàm, không theo vào hàm được gọi.
- Không có cạnh cho giá trị có sẵn trước khi hàm chạy (tham số, biến trạng thái).
- Không xử lý inline assembly.

---

## 2. X-04: lỗi tràn số nguyên qua SafeMath

**Bài báo làm gì.** Bài báo xét 7 loại lỗ hổng, trong đó có tràn số (IO), và nêu ba kiểu "cách làm an toàn" (SBP): gọi API an toàn, modifier an toàn, kiểm tra `gasleft()` trong vòng lặp (trang 5, trang 11). Nhóm mới làm reentrancy với kiểu modifier. Dữ liệu của tác giả cho thấy SafeMath là SBP được gán nhiều nhất.

**SafeMath là gì.** Trước solc 0.8, phép cộng trừ nhân trên số nguyên có thể tràn mà không báo lỗi: `0 - 1` thành một số rất lớn. Thư viện SafeMath bọc mỗi phép tính bằng một bước kiểm tra, và dừng giao dịch nếu tràn. Từ solc 0.8, trình biên dịch tự kiểm tra, nên SafeMath không còn cần.

**Nhóm làm gì.** Làm giống cách tạo dữ liệu reentrancy:
- tìm các hàm kiểu SafeMath bằng cách đọc thân hàm, không tin vào tên;
- gỡ chúng, ví dụ `balances[to].add(value)` thành `balances[to] + value`;
- câu lệnh có phép tính vừa gỡ mang nhãn 1, câu lệnh khác mang nhãn 0;
- huấn luyện một mô hình riêng chỉ cho tràn số.

Chỉ xét solc < 0.8 và chỉ `+`, `-`, `*`, vì phép chia số không dấu không tràn được.

**Ví dụ nhỏ.**

```solidity
require(value <= balances[msg.sender]);                     // nhãn 0
balances[msg.sender] = balances[msg.sender] - value;        // nhãn 1 (trước là .sub)
balances[to] = balances[to] + value;                        // nhãn 1 (trước là .add)
balances[msg.sender] += n;                                  // nhãn 0: phép cộng có sẵn, không ai bảo vệ
```

Dòng thứ hai mang nhãn 1, dù `require` ở dòng đầu đã chặn trường hợp trừ âm. Nhãn 1 chỉ có nghĩa là "lập trình viên đã thấy phép tính này cần bảo vệ", không phải "chắc chắn có lỗi". Nhãn reentrancy cũng có ý nghĩa như vậy.

**Điểm cần cẩn thận.**
- Mô hình có thể học mẹo "cứ có phép cộng là nhãn 1". Vì vậy nhóm báo thêm chỉ số trên các câu lệnh có phép tính (tập ứng viên), và so với luật B0-io: báo mọi câu lệnh có phép tính.
- Phép gỡ có thể để lại dấu vết, ví dụ dạng `x = x + y` trong khi người viết tay hay dùng `x += y`. Nhóm đo dấu vết này trước, và giữ nguyên cách gỡ dù kết quả ra sao.
- 17,5% nhãn SafeMath của tác giả nằm ở solc 0.8, nơi gỡ SafeMath không tạo ra lỗi; 17% là phép chia. Đây là lý do nhóm không chép cách gán nhãn của tác giả.

**Dữ liệu.**
- Trong mẫu thử, khoảng 39% tệp solc < 0.8 dùng thư viện kiểu SafeMath, nên dữ liệu đủ lớn.
- Bộ dữ liệu mới tên `data-io-v1`, chia tập theo cùng cách với `data-v1`. Hợp đồng đã ở test của reentrancy thì vẫn ở test.

---

## 3. X-08: SmartCheck làm baseline

**Bài báo làm gì.** Ở mức câu lệnh, bài báo so mô hình với hai công cụ là SmartCheck và Slither (trang 9). Nhóm đã có Slither (B1).

**SmartCheck là gì.** Công cụ phân tích tĩnh, dò mẫu trên cây cú pháp của mã bằng các luật XPath. Nó không theo luồng dữ liệu hay thứ tự thực thi. Dự án đã ngừng từ 2020, tự ghi là có thể phân tích sai từ solc 0.6, và chỉ chạy với Java 8.

**Điều nhóm đã kiểm.** Đọc nguyên văn toàn bộ tệp luật của bản cuối (44 luật) và của gói npm 2.0.1 mà SmartBugs dùng (40 luật):
- **không có luật reentrancy hay tràn số nào đang bật**;
- hai bản có bộ luật khác nhau, nên nhóm chốt trước bản chính là bản cuối, còn bản npm chỉ để đối chiếu.

**Nhóm làm gì.** Dùng luật gần nhất là `SOLIDITY_UNCHECKED_CALL`. Luật này bắt lời gọi cấp thấp (`call`, `send`, `delegatecall`) không kiểm tra giá trị trả về. Câu lệnh chứa dòng bị cảnh báo được tính là "SmartCheck báo lỗi". Bản mở rộng thêm hai luật về `call` và `send`.

**Kỳ vọng, nói trước để không đọc nhầm.** Trên test, chỉ 39/717 câu lệnh nhãn 1 (5,4%) là lời gọi cấp thấp; phần lớn là lời gọi tới hàm của hợp đồng khác, như `token.transfer(...)`. Recall của SmartCheck vì thế gần như không thể vượt khoảng 5%. Khi báo cáo, nhóm sẽ viết "luật SmartCheck gần nhất không bắt được nhãn reentrancy theo SBP", **không** viết "SmartCheck kém về reentrancy", vì công cụ vốn không có luật đó.

---

## 4. Trả lời nhanh khi bị hỏi

| Câu hỏi | Trả lời ngắn |
| --- | --- |
| Sao không gộp tràn số vào cùng mô hình với reentrancy? | Hai loại nhãn khác nhau về bản chất. Mô hình riêng thì so được với baseline riêng (B0-io), và không làm thay đổi kết quả reentrancy đã có |
| Def-use có giúp không? | Đến giờ chưa biết. Luật kết luận đã chốt trước khi chạy; dự đoán trước là giúp ít với reentrancy, vì lần ghi trạng thái sau lời gọi không tạo cạnh |
| Sao kết quả SmartCheck không so được với bài báo? | Bài báo không nói phiên bản và cách ánh xạ của SmartCheck; dữ liệu và nhãn cũng khác |
| Nhãn 1 có phải là lỗi thật không? | Không chắc. Nó chỉ nói lập trình viên đã thấy chỗ đó cần bảo vệ. Với reentrancy, đợt kiểm tra nhãn cho thấy chỉ 2/75 câu lệnh nhãn 1 là khai thác được. Với tràn số, đợt kiểm tra 100 câu lệnh (tác tử AI chấm) cho thấy chỉ 18/50 câu lệnh nhãn 1 thật sự có thể tràn |
| Có so số với Table 6 của bài báo không? | Không: khác dữ liệu, khác luật nhãn, khác phạm vi phiên bản |
