# Kịch bản quay video demo (khoảng 5 phút)

**Người xem cần nhớ một câu:** đưa mã Solidity thật vào, công cụ của nhóm chỉ ra đúng câu lệnh có nguy cơ reentrancy, kể cả với mã của người ngoài mà mô hình chưa từng thấy.

Video chỉ cho xem công cụ chạy. Lý thuyết (reentrancy là gì, đồ thị mã, SS-GNN), điểm, ngưỡng và số liệu đánh giá đã nằm ở slide: **không giảng lại, không đọc con số nào**. Lời nói chỉ mô tả việc đang diễn ra trên màn hình.

| Cảnh | Thời gian | Trên màn hình | Video cho thấy điều gì |
| --- | --- | --- | --- |
| Mở đầu | 15 giây | Trang demo, chưa bấm gì | Đây là sản phẩm chạy được |
| 1. Két heo đất | 50 giây | Báo dòng 13 | Kết quả là một dòng trong mã |
| 2. Két heo đất an toàn | 25 giây | Không báo gì | Không báo bừa |
| 3. Khảo sát có thưởng | 50 giây | Báo dòng 17 (lời gọi trả thưởng) | Không phải két tiền: cùng một sai thứ tự trong ngữ cảnh khác |
| 4. Điểm danh lớp học | 40 giây | Không báo gì (gọi ra ngoài ở dòng 18 nhưng không gửi tiền) | Không phải if-else: phân biệt lời gọi gửi tiền với lời gọi ghi sổ |
| Sửa mã tại chỗ | 30 giây | Xóa lệnh gửi tiền ở tình huống 1 | Kết quả tính ngay, không dựng sẵn |
| 5. Mã từ trang web | khoảng 1 phút 45 giây | Solidity by Example, bài Honeypot | Mã của người ngoài, đối chiếu với lời giải thích của trang |
| Câu chốt | 15 giây | | |

## Chuẩn bị trước khi quay

- Quay trên máy đã chạy thử: máy này đã có solc 0.8.34 mà đoạn mã ở cảnh 5 cần. Máy khác phải có Internet để tải solc ở lần kiểm tra đầu.
- Ở gốc repo chạy `.\run-demo.ps1`, đợi cửa sổ dòng lệnh in "Trang demo sẵn sàng". Dùng tab trình duyệt vừa tự mở; đóng các tab demo cũ.
- Mở sẵn một tab thứ hai: https://solidity-by-example.org/hacks/honeypot/
- Chỉ thu cửa sổ trình duyệt. Cửa sổ dòng lệnh có đường dẫn chứa tên tài khoản máy, và phải để nó chạy suốt lúc quay.
- Tập một lượt đủ 7 cảnh trước khi quay thật. Nếu trang demo báo "Không kiểm tra được" thì máy chủ đã tắt: chạy lại `.\run-demo.ps1`.
- Phím: `1`–`5` chọn tình huống, `Enter` kiểm tra, `E` sửa mã, `Ctrl+Enter` kiểm tra mã đã sửa, `Esc` hủy sửa.

## Mở đầu (15 giây)

**Màn hình:** trang demo, tình huống 1, chưa bấm Kiểm tra.

> Đây là công cụ nhóm làm ra, chạy mô hình SS-GNN mà nhóm đã huấn luyện, trên một máy tính thường. Tôi đưa vào bốn đoạn mã Solidity và xem công cụ chỉ ra câu lệnh nào.

## 1. Két heo đất (50 giây)

**Màn hình:** mã `HeoDat.sol`.

> Két heo đất: ai cũng gửi tiền vào và rút phần của mình ra. Hàm `rutTien` gửi tiền ở dòng 13 rồi mới đặt số dư về 0, đúng kiểu lỗi đã nói ở phần slide.

**Thao tác:** `Enter`.

> Công cụ báo đúng một câu lệnh, dòng 13, tô đỏ ngay trong mã. Bên phải ghi câu lệnh đó làm gì và vì sao nguy hiểm. Hàm `guiTien` không bị báo.

## 2. Két heo đất an toàn (25 giây)

**Thao tác:** `2`, rồi `Enter`.

> Bản này chỉ chuyển số dư giữa hai người trong sổ, không gửi tiền ra ngoài. Không có câu lệnh nào bị báo.

## 3. Khảo sát có thưởng (50 giây)

**Thao tác:** `3`.

> Lần này là một cuộc khảo sát có thưởng, mỗi người trả lời một lần được nhận một khoản thưởng nhỏ. Hàm `traLoi` trả thưởng ở dòng 17 rồi mới đánh dấu "đã trả lời" ở dòng 19. Trả tiền trước, chốt sổ sau.

**Thao tác:** `Enter`.

> Công cụ báo dòng 17, lệnh trả thưởng. Vì dấu "đã trả lời" bật sau, một hợp đồng kẻ gian nhận thưởng rồi gọi lại `traLoi` ngay có thể rút thưởng nhiều lần cho một lần trả lời.

## 4. Điểm danh lớp học (40 giây)

**Thao tác:** `4`.

> Trường hợp này trả lời câu "có phải cứ gọi ra ngoài là báo?". Đây là lớp học ghi điểm danh vào sổ do một hợp đồng khác giữ. Hàm `diemDanh` gọi `so.ghiNhan(...)` ở dòng 18 — một lời gọi ra ngoài thật, nhưng không gửi đồng tiền nào.

**Thao tác:** `Enter`.

> Công cụ không báo dòng nào, dù dòng 18 là lời gọi ra ngoài. Mô hình phân biệt lời gọi gửi tiền (nguy hiểm) với lời gọi chỉ ghi sổ (an toàn), nên nó không phải luật "cứ gọi ra ngoài là báo".

## Sửa mã tại chỗ (30 giây)

**Thao tác:** `1`, rồi `E`. Xóa dòng 13 và 14, bấm `Ctrl+Enter`.

> Xóa lệnh gửi tiền rồi kiểm tra lại: không còn câu lệnh nào bị báo, kết quả có ngay.

**Thao tác:** bấm "Khôi phục mã gốc", rồi `Enter`.

> Trả lại mã cũ thì dòng 13 lại bị báo.

## 5. Mã từ một trang web bên ngoài (khoảng 1 phút 45 giây)

**Vì sao chọn trang này.** Solidity by Example là trang dạy Solidity, mã theo giấy phép MIT. Bài Honeypot có một hợp đồng `Bank`, và lời chú thích ngay đầu đoạn mã viết: *"Bank.withdraw() is vulnerable to the reentrancy attack."* Đó là kết quả để đối chiếu. Đoạn mã khác ba tình huống trên: tác giả khác, bốn hợp đồng trong một tệp (`Bank`, `Logger`, `Attack`, `HoneyPot`), rút một số tiền tùy chọn, và có những lời gọi sang hợp đồng khác không liên quan tới lỗi (`logger.log`). Nhóm đã tìm trong toàn bộ dữ liệu huấn luyện và không thấy đoạn mã này.

**Màn hình 1:** tab Solidity by Example, bài Honeypot. Cuộn tới khung mã, dừng ở đoạn chú thích đầu.

> Đây là mã của người khác, trên một trang dạy Solidity. Ngay đầu đoạn mã, tác giả viết: hàm `withdraw` của hợp đồng `Bank` bị lỗi reentrancy.

**Thao tác:** cuộn xuống hàm `Bank.withdraw` cho người xem thấy, rồi sao chép **cả khung mã đầu tiên** (nút copy ở góc khung nếu có, không thì bôi đen cả khung rồi `Ctrl+C`).

**Màn hình 2:** tab trang demo. Bấm `5` (Mã của bạn), dán vào khung, bấm `Ctrl+Enter`.

> Tôi dán nguyên văn vào công cụ, không sửa gì.

**Kết quả trên màn hình** (đã chạy thử với checkpoint final):

- "Phát hiện 1 câu lệnh có nguy cơ reentrancy"; "Đã đọc 18 câu lệnh trong 10 hàm; cần xem lại hàm withdraw".
- Dòng 41 tô đỏ: `(bool sent,) = msg.sender.call{value: _amount}("");` trong `Bank.withdraw`.
- Danh sách hàm: chỉ `Bank.withdraw` có dấu "!", chín hàm còn lại không bị báo. Trong đó có hai lời gọi `logger.log` sang hợp đồng khác và hàm `Attack.fallback`.

> Công cụ chỉ ra đúng một câu lệnh, dòng 41, trong `Bank.withdraw`: chỗ gửi tiền trước khi trừ số dư. Đó cũng là hàm mà trang web nói là bị lỗi. Các lời gọi sang hợp đồng `Logger` và mã của kẻ tấn công không bị báo.

**Màn hình 3:** quay lại tab Solidity by Example, chỉ vào dòng `(bool sent,) = msg.sender.call{value: _amount}("");` trong `Bank.withdraw`. Trang web không đánh số dòng, nên đối chiếu theo tên hàm và nội dung câu lệnh.

> Đối chiếu lại: đúng hàm, đúng câu lệnh.

**Ghi nguồn trên video** (chữ ở góc màn hình trong suốt cảnh 5): *Mã: Solidity by Example, solidity-by-example.org/hacks/honeypot (giấy phép MIT).*

Không cần giải thích phần "bẫy" của bài Honeypot. Nếu bị hỏi: trang dùng `Bank` làm mồi nhử kẻ tấn công, phần bẫy nằm ở hợp đồng `HoneyPot` khác; điều đó không đổi việc `Bank.withdraw` viết sai thứ tự, và chính trang nói hàm đó bị lỗi.

## Câu chốt (15 giây)

> Công cụ cho người kiểm tra biết nên xem câu lệnh nào trước, kể cả với mã nó chưa từng thấy. Kết luận lỗ hổng có khai thác được hay không vẫn cần người kiểm toán, như phần slide đã nói.

## Không đưa vào video

- Điểm, ngưỡng, F1 hay bất kỳ số liệu đánh giá nào.
- Sửa mã cho đúng thứ tự (trừ số dư trước, gửi tiền sau) hoặc thêm `nonReentrant`: mô hình vẫn báo, vì nó chưa xét thứ tự câu lệnh và không đọc modifier (giới hạn ở slide).
- Bài Re-Entrancy của Solidity by Example: hợp đồng `EtherStore` gần như trùng tình huống 1.
- Mã kiểu Solidity 0.4 như SimpleDAO (SWC Registry) hay EtherStore của blog Sigma Prime: lời gọi viết dạng `require(msg.sender.call.value(x)())` bị mô hình bỏ sót.
- Ví dụ trong tài liệu Solidity: bản dùng `send` bị bỏ sót.
- Mã lấy từ dữ liệu của tác giả.

## Chuẩn bị cho câu hỏi về cảnh 5

Số dưới đây chỉ để người trình bày nắm; trang demo không hiện chúng.

| Câu hỏi | Ý trả lời |
| --- | --- |
| Mô hình chấm dòng 41 bao nhiêu? | 0,991, ngưỡng là 0,974. Dòng `logger.log` trong `withdraw` được 0,886; dòng `bank.withdraw` trong `Attack.fallback` được 0,822; cả hai dưới ngưỡng. |
| Đoạn mã này có trong dữ liệu huấn luyện không? | Không. Nhóm đã tìm các dòng đặc trưng của nó trong toàn bộ dữ liệu thô và không thấy. |
| Thử mã kiểu cũ (Solidity 0.4) thì sao? | Lời gọi dạng `require(msg.sender.call.value(x)())` bị bỏ sót, điểm gần 0. Nói thẳng đây là giới hạn. |
| Sửa `Bank.withdraw` cho đúng thứ tự thì sao? | Vẫn bị báo: mô hình chưa xét thứ tự câu lệnh. |
| Cảnh 3 khai thác kiểu gì? | Hợp đồng kẻ gian nhận thưởng rồi gọi lại `traLoi` ngay trong lúc nhận; dấu "đã trả lời" chưa bật nên lọt qua, rút thưởng nhiều lần cho một lần trả lời. Điểm dòng 17 là 0,987, ngưỡng 0,974. |
