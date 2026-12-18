# Kịch bản demo (khoảng 9 phút, khung 15 phút)

**Người xem cần nhớ một câu:** nhóm làm ra được một công cụ đọc hợp đồng Solidity và chỉ đúng câu lệnh có nguy cơ bị tấn công reentrancy; hợp đồng an toàn thì nó không báo.

Demo dùng trang `/demo` (`docs/demo-guide.md` mục 10). Trang có bốn hợp đồng tình huống do nhóm tự viết và một khung để dán mã (tình huống 5). Trang không hiện điểm, ngưỡng hay số liệu đánh giá, vì những thứ đó đã nằm ở slide. Mọi kết quả trên trang là mô hình SS-GNN nhóm đã huấn luyện (checkpoint final `tune-ssgnn-16-75f279ea`) chạy trực tiếp trên mã đang hiện.

| Phần | Thời gian | Màn hình |
| --- | --- | --- |
| Mở đầu | 30 giây | Tình huống 1, chưa bấm Kiểm tra |
| 1. Két heo đất | khoảng 2 phút | Báo dòng 13 |
| 2. Két heo đất an toàn | khoảng 1 phút | Không báo gì |
| 3. Khảo sát có thưởng | khoảng 1,5 phút | Báo dòng 17 (lời gọi trả thưởng, đặt trước khi đánh dấu đã trả lời) |
| 4. Điểm danh lớp học | khoảng 1 phút | Không báo gì (có lời gọi ra ngoài ở dòng 18 nhưng không gửi tiền) |
| Sửa mã tại chỗ | khoảng 1,5 phút | Quay lại tình huống 1 |
| Câu chốt | 20 giây | |
| Dự phòng | khoảng 6 phút | Hỏi đáp, thử mã của giám khảo |

## Chuẩn bị

- Ở gốc repo chạy `.\run-demo.ps1`. Đợi cửa sổ dòng lệnh in "Trang demo sẵn sàng"; trình duyệt tự mở `http://127.0.0.1:8765/demo`. Bấm `F` để toàn màn hình.
- Phím: `1`–`5` chọn tình huống (hoặc `→` `←`, bút trình chiếu dùng được); `Enter` kiểm tra; `E` sửa mã, `Ctrl+Enter` kiểm tra mã đã sửa, `Esc` hủy sửa.
- Máy không có checkpoint hoặc không chạy được máy chủ: mở `implement/results/demo/demo-mo-hinh.html` bằng trình duyệt. Bốn tình huống mẫu giống hệt, kết quả do mô hình chạy sẵn; chỉ không sửa mã và không dán mã được. Đầu trang ghi "Bản tĩnh dự phòng"; nói rõ điều đó với người xem.
- Chỉ chiếu cửa sổ trình duyệt; cửa sổ dòng lệnh có đường dẫn chứa tên tài khoản máy.

## Mở đầu (30 giây)

> Đây là sản phẩm nhóm làm ra: một công cụ đọc hợp đồng thông minh viết bằng Solidity và chỉ ra câu lệnh nào có nguy cơ bị tấn công reentrancy. Mọi kết quả trên màn hình là mô hình của nhóm chạy trực tiếp trên mã đang hiện. Tôi thử ba hợp đồng.

## 1. Két heo đất (khoảng 2 phút)

**Màn hình:** mã `HeoDat.sol` bên trái; bên phải chưa có kết quả.

> Đây là một két heo đất: ai cũng gửi tiền vào và rút phần của mình ra. Hàm `rutTien` gửi tiền cho người rút ở dòng 13, rồi mới đặt số dư về 0 ở dòng 15. Kẻ tấn công nhận tiền bằng một hợp đồng, và ngay lúc nhận, nó gọi lại `rutTien`. Lúc đó số dư chưa bị trừ, nên nó rút thêm được lần nữa, cứ thế cho tới khi két hết tiền.

**Thao tác:** bấm `Enter` (Kiểm tra).

> Công cụ báo đúng một câu lệnh: dòng 13, dòng gửi tiền, tô đỏ ngay trong mã. Bên phải ghi câu lệnh đó làm gì, là gửi tiền ra ngoài bằng `.call`, và nguy cơ: bên nhận gọi ngược lại `rutTien` trước khi hàm chạy xong. Các câu lệnh khác, kể cả hàm `guiTien`, không bị báo. Công cụ không chỉ nói "hợp đồng này có lỗi" mà chỉ ra đúng dòng cần sửa.

## 2. Két heo đất an toàn (khoảng 1 phút)

**Thao tác:** bấm `2`.

> Vẫn là két heo đất, nhưng hàm `chuyenSo` chỉ chuyển số dư giữa hai người trong sổ của hợp đồng, không gửi tiền ra ngoài.

**Thao tác:** `Enter`.

> Không phát hiện câu lệnh nào. Hợp đồng an toàn thì công cụ không báo bừa.

## 3. Khảo sát có thưởng (khoảng 1,5 phút)

**Thao tác:** bấm `3`.

> Lần này không phải két tiền mà là một cuộc khảo sát có thưởng: ai trả lời thì được nhận một khoản thưởng nhỏ, mỗi người chỉ một lần. Hàm `traLoi` kiểm tra "chưa trả lời", ghi câu trả lời, rồi trả thưởng ở dòng 17, sau đó mới đánh dấu "đã trả lời" ở dòng 19. Thứ tự này sai: nó trả tiền trước, chốt sổ sau.

**Thao tác:** `Enter`.

> Công cụ báo đúng dòng 17, lệnh trả thưởng. Dòng này gửi tiền ra một ví bên ngoài bằng `.call`. Nếu ví đó là hợp đồng của kẻ gian, khi nhận tiền nó gọi lại `traLoi` ngay; vì dấu "đã trả lời" chưa được bật, lần gọi lại vẫn lọt qua và nhận thưởng thêm, lặp nhiều vòng cho đến khi quỹ thưởng cạn. Chỉ một lần trả lời mà rút được nhiều phần thưởng.

## 4. Điểm danh lớp học (khoảng 1 phút)

**Thao tác:** bấm `4`.

> Tình huống này để trả lời một câu dễ bị hỏi: có phải cứ thấy lời gọi ra ngoài là công cụ báo? Đây là một lớp học ghi điểm danh vào cuốn sổ do một hợp đồng khác giữ. Hàm `diemDanh` cộng số lần của mình rồi gọi `so.ghiNhan(...)` ở dòng 18 — một lời gọi ra ngoài thật, gọi sang hợp đồng khác. Nhưng nó không gửi một đồng tiền nào, nên dù bên kia có gọi ngược lại cũng không rút được gì.

**Thao tác:** `Enter`.

> Công cụ không báo dòng nào, dù dòng 18 đúng là lời gọi ra ngoài. Nghĩa là mô hình không chạy theo luật "cứ gọi ra ngoài là báo": nó phân biệt lời gọi gửi tiền (nguy hiểm) với lời gọi chỉ ghi sổ (an toàn). Nếu muốn, mở cửa sổ máy chủ cho xem: luật B0a báo dòng 18, còn mô hình thì không.

## Sửa mã tại chỗ (khoảng 1,5 phút)

Bỏ qua phần này nếu đang chiếu bản tĩnh.

**Thao tác:** bấm `1`, rồi `E`. Xóa hai dòng 13 và 14 (lời gọi gửi tiền và `require(ok);`), bấm `Ctrl+Enter`.

> Để thấy công cụ chạy thật chứ không phải kết quả dựng sẵn, tôi xóa lời gọi gửi tiền rồi kiểm tra lại… Không còn câu lệnh nào bị báo, kết quả có ngay, chưa tới một giây.

**Thao tác:** bấm "Khôi phục mã gốc", rồi `Enter`.

> Trả lại mã cũ thì dòng gửi tiền lại bị báo.

## Câu chốt (20 giây)

> Tóm lại, nhóm làm ra được một công cụ chỉ đúng câu lệnh có nguy cơ reentrancy trong hợp đồng Solidity, kể cả khi hợp đồng dài; hợp đồng an toàn thì nó không báo. Kết quả đánh giá trên dữ liệu thật và giới hạn của mô hình đã trình bày ở phần slide.

## Dự phòng: thử mã của giám khảo

Chỉ làm khi được mời hoặc còn thời gian. Bấm `5` (Mã của bạn), dán mã hoặc bấm "Mở tệp .sol", rồi `Ctrl+Enter`.

- Mã phải gói trong một tệp và biên dịch được với solc 0.8 (công cụ chọn bản solc theo `pragma`); không import tệp khác.
- Kết quả là thật nên có thể sai. Nếu bị báo nhầm hay bỏ sót, nói thẳng và dẫn sang phần giới hạn ở slide (câu hỏi dưới đây).

## Chuẩn bị cho câu hỏi

Các số dưới đây là kết quả thật của checkpoint final, chỉ để người trình bày nắm; trang demo không hiện chúng.

| Câu hỏi | Ý trả lời |
| --- | --- |
| Mô hình chấm thế nào? Ngưỡng bao nhiêu? | Mỗi câu lệnh một điểm từ 0 đến 1, báo khi từ 0,974 trở lên; ngưỡng chọn trên tập validation. Điểm thật: dòng 13 của tình huống 1 là 0,994; dòng 17 của tình huống 3 là 0,987. |
| Sửa đúng thứ tự (trừ số dư trước, gửi tiền sau) thì sao? | Mô hình vẫn báo dòng gửi tiền (két heo đất đã sửa thứ tự: 0,995): nó chưa xét thứ tự câu lệnh. Đây là giới hạn ở slide. Muốn cho xem: mở công cụ phát hiện `http://127.0.0.1:8765`, mẫu "Đã sửa đúng thứ tự". |
| Hàm đã có khóa `nonReentrant` thì sao? | Vẫn báo (két heo đất có khóa: 0,994): mô hình chỉ đọc thân hàm, khóa nằm ở modifier. Công cụ phát hiện, mẫu "Có khóa nonReentrant". |
| Lời gọi nằm trong một hàm phụ thì sao? | Bỏ sót: mô hình chấm từng hàm riêng; lời gọi trong hàm phụ được 0,968, dưới ngưỡng. Trong 120 lỗi nhóm đọc lại trên tập test, 82 lỗi là do thiếu ngữ cảnh ngoài hàm như vậy. |
| Gọi hàm của hợp đồng khác qua interface thì sao? | Tùy cách viết: một hợp đồng tự viết kiểu này được 0,927, dưới ngưỡng, nên bị bỏ sót; hợp đồng bán vé gọi báo cho ví người mua được 0,889, cũng bị bỏ sót. Mô hình mạnh nhất với lời gọi gửi tiền bằng `.call`. |
| Tình huống 3 khai thác kiểu gì? | Hợp đồng kẻ gian nhận thưởng ở dòng 17 rồi gọi lại `traLoi` ngay; dấu "đã trả lời" (dòng 19) chưa bật nên lọt qua dòng 14, rút thưởng nhiều lần cho một lần trả lời. |
| Trên dữ liệu thật thì tốt đến đâu? | Slide kết quả: F1 cấp câu lệnh 0,517 trên tập test, hơn rõ hai luật và Slither; nhãn tự động còn nhiễu nhiều (slide giới hạn). |
| Nhãn từ đâu ra? Mô hình đọc mã thế nào? | Mở trang phụ `http://127.0.0.1:8765/toan-trinh`: bước 1 (dữ liệu), bước 2 (đồ thị mã). Bảng dưới. |

## Lưu ý

- Máy chủ kiểm tra sẵn bốn tình huống mẫu lúc khởi động; mỗi lần bấm Kiểm tra là mô hình chạy lại thật trên CPU, chưa tới một giây.
- Các dòng bị báo ở bốn tình huống mẫu và kết quả của lần sửa mã được `tests/test_demo_showcase.py` kiểm lại với checkpoint final. Đổi mã tình huống hay checkpoint thì sửa kịch bản theo kết quả mới.
- Không chiếu mẫu 5 của công cụ phát hiện (mã của tác giả, không có giấy phép). Trang demo không có mẫu này.

## Phụ lục: khi bị hỏi về cách dựng dữ liệu hay đồ thị

Trang **toàn trình** `http://127.0.0.1:8765/toan-trinh` (`docs/demo-guide.md` mục 11) cho một hợp đồng đi qua 8 bước của cả chuỗi xử lý, mỗi bước ghi mã việc. Không chiếu trong 15 phút demo; chỉ mở đúng bước được hỏi:

| Câu hỏi | Mở bước |
| --- | --- |
| Nhãn sinh thế nào, có kiểm chứng không? | `1` Dữ liệu: gỡ khóa, so AST, gán nhãn chạy thật trên mẫu; phễu cả kho mã |
| Mô hình "đọc" mã thế nào? | `2` Đồ thị mã: CFG, nút ảo, cây AST từng câu lệnh |
| Các biến thể và bốn lớp GNN khác cho điểm ra sao? | `3` Mô hình: 7 checkpoint final chấm cùng một hàm |
| Kết quả có tái lập được không? | `7` Tái lập: registry, clone sạch, dung sai |
