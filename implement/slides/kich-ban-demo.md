# Kịch bản demo mô hình (khoảng 12 phút, khung 15 phút)

**Người xem cần nhớ một câu:** nhóm huấn luyện được một mô hình đọc hợp đồng Solidity và chỉ ra từng câu lệnh cần xem lại; trên dữ liệu chưa từng thấy, nó thu hẹp chỗ cần xem từ hàng nghìn câu lệnh xuống vài trăm, và nhóm biết rõ nó còn sai ở đâu.

Demo dùng trang **demo mô hình** (`docs/demo-guide.md` mục 10), bốn bước: mô hình, thử trực tiếp, tốt đến đâu, chưa làm được. Số liệu dưới đây là kết quả thật với checkpoint final (`tune-ssgnn-16-75f279ea`, seed 0, τ = 0,974), đọc từ trang. Năm ví dụ là hợp đồng `HeoDat` (heo đất) do nhóm tự viết.

| Phần | Thời gian | Màn hình |
| --- | --- | --- |
| Mở đầu | 20 giây | Bước 1 |
| Bước 1. Mô hình | khoảng 2,5 phút | Sơ đồ, bốn ô số, hai biểu đồ huấn luyện |
| Bước 2. Thử trực tiếp | khoảng 5 phút | Năm ví dụ, có một lần sửa mã tại chỗ |
| Bước 3. Tốt đến đâu | khoảng 2,5 phút | Phễu trên tập test, biểu đồ so sánh |
| Bước 4. Chưa làm được | khoảng 2 phút | Bốn thẻ giới hạn, câu tóm lại |
| Dự phòng | khoảng 2,5 phút | Hỏi đáp, hoặc bù khi máy chậm |

## Chuẩn bị

- Ở gốc repo chạy `.\run-demo.ps1`. Đợi cửa sổ dòng lệnh in "Trang demo sẵn sàng"; trình duyệt tự mở `http://127.0.0.1:8765/demo`. Bấm `F` để toàn màn hình.
- Chuyển bước bằng `→` hoặc `←` (bút trình chiếu dùng được), nhảy thẳng bằng phím `1`–`4`. Chọn ví dụ bằng chuột.
- Máy không có checkpoint hoặc không chạy được máy chủ: mở `implement/results/demo/demo-mo-hinh.html` bằng trình duyệt. Trang giống hệt, kết quả đã chạy sẵn, đầu trang ghi "Bản tĩnh dự phòng"; chỉ không sửa mã được. Nói rõ điều đó với người xem.
- Chỉ chiếu cửa sổ trình duyệt; cửa sổ dòng lệnh có đường dẫn chứa tên tài khoản máy.

## Mở đầu (20 giây)

> Phần demo trả lời ba câu: nhóm đã huấn luyện ra mô hình gì, nó làm được gì, và nó còn sai ở đâu.

## Bước 1. Mô hình (khoảng 2,5 phút)

**Màn hình:** bên trái là sơ đồ "hợp đồng → SS-GNN → điểm từng câu lệnh" và đoạn "Mô hình học từ đâu"; bên phải là bốn ô số và hai biểu đồ huấn luyện.

> Đầu vào là một hợp đồng Solidity bất kỳ. Mô hình SS-GNN của nhóm, 476.389 tham số, chấm mỗi câu lệnh một điểm từ 0 đến 1. Điểm từ 0,974 trở lên thì báo: câu lệnh đó giống chỗ dễ bị reentrancy, tức gửi tiền hay gọi sang hợp đồng khác trước khi cập nhật sổ, để bên kia gọi ngược lại và rút nhiều lần.
>
> Nhãn để học không do người gán. Trong 1.101.072 hàm Solidity thật, nhóm tìm ra 15.640 hàm mà lập trình viên đã tự đặt khóa chống reentrancy; lời gọi ra ngoài trong các hàm đó là chỗ nguy hiểm. Sau lọc trùng còn 130.520 hàm. Mô hình học trên 104.283 hàm, trong đó có 5.775 câu lệnh nhãn 1.
>
> Nhóm thử 24 cấu hình và giữ cấu hình tốt nhất trên tập validation. Cấu hình đó học 45 epoch, khoảng 8,4 phút trên GPU laptop RTX 5060.

**Thao tác:** rê chuột trên biểu đồ F1 để hiện giá trị từng epoch.

> Biểu đồ trái là F1 trên validation: tăng nhanh rồi chững lại, cao nhất ở epoch 35, 0,595. Mười epoch sau không tốt hơn nên dừng; mô hình giữ trọng số epoch 35. Biểu đồ phải: loss trên tập học giảm đều, còn loss trên validation thấp nhất ở epoch 13 rồi tăng. Nhóm chọn theo F1 vì đó là thước đo dùng để đánh giá. Ngưỡng 0,974 cũng chọn trên validation; tập test giữ kín tới lần chạy cuối.

## Bước 2. Thử trực tiếp (khoảng 5 phút)

**Màn hình:** năm ô ví dụ ở trên; bên trái là mã, mỗi câu lệnh có điểm ở cuối dòng; bên phải là kết luận và thanh điểm của từng câu lệnh, vạch đứng là ngưỡng.

**Ví dụ 1, Rút tiền có lỗi** (mở sẵn):

> Đây là một chiếc két heo đất. Hàm `rutTien` xem số dư, gửi tiền ra, rồi mới đặt số dư về 0. Đó là lỗi reentrancy kinh điển: kẻ nhận tiền gọi ngược lại `rutTien` trước khi sổ kịp gạch.
>
> Mô hình báo đúng một câu lệnh: dòng 13, dòng gửi tiền, điểm 0,994. Các câu lệnh khác gần 0. Nó không chỉ nói "hợp đồng này có lỗi" mà chỉ ra từng dòng.

**Ví dụ 2, Không gửi tiền ra ngoài:**

> Hàm này chỉ chuyển số dư giữa hai người trong sổ, không gọi ra ngoài. Mô hình không báo câu lệnh nào: nó không báo bừa.

**Sửa mã tại chỗ** (bỏ qua nếu chiếu bản tĩnh): quay lại ví dụ 1, bấm `E`, xóa hai dòng 13–14 (lời gọi gửi tiền và `require(ok);`), bấm `Ctrl+Enter`.

> Tôi bỏ lời gọi gửi tiền rồi chấm lại… Không còn câu lệnh nào bị báo. Mô hình chạy thật trên mã đang hiện, mất chưa tới một giây. Bấm "Khôi phục mã gốc" để quay lại.

**Ví dụ 3, Đã sửa thứ tự:**

> Giờ sửa đúng cách: gạch sổ trước, gửi tiền sau. Đây là cách viết an toàn. Nhưng mô hình vẫn báo dòng gửi tiền, dòng 14, điểm 0,995. Nó nhận ra dạng lời gọi gửi tiền, chưa xét nó đứng trước hay sau. Đây là giới hạn đầu tiên, tôi quay lại ở bước 4.

**Ví dụ 4, Đã có khóa:**

> Hàm rút tiền đã gắn khóa `nonReentrant`, mà dòng gửi tiền vẫn bị báo, dòng 21, điểm 0,994. Mô hình chỉ đọc thân hàm; khóa nằm ở modifier, ngoài thân hàm. Cũng chính vì thế mà nhãn tự sinh được: gỡ khóa đi thì thân hàm y hệt. Nên điểm cao nghĩa là "chỗ này giống chỗ người ta hay khóa", chưa phải "chắc chắn có lỗi".

**Ví dụ 5, Gửi tiền qua hàm phụ:**

> Lỗi y như ví dụ 1, nhưng lời gọi gửi tiền chuyển sang hàm phụ `guiRa`. Mô hình không báo câu lệnh nào. Dòng gọi `guiRa` trong `rutTien` gần 0, vì mô hình chấm từng hàm riêng, không biết `guiRa` gửi tiền; lời gọi bên trong `guiRa` được 0,968, dưới ngưỡng. Đây là một lần bỏ sót.

## Bước 3. Tốt đến đâu (khoảng 2,5 phút)

**Màn hình:** bên trái là phễu bốn tầng; bên phải là biểu đồ F1 của sáu cách.

> Năm ví dụ chỉ là minh họa. Đánh giá thật là trên tập test: 13.137 hàm của 2.175 hợp đồng mô hình chưa từng thấy, 96.032 câu lệnh.
>
> Trong đó có 6.588 câu lệnh gọi ra ngoài. Một luật đơn giản sẽ báo hết số này. Mô hình chỉ báo 743 câu, và 357 câu đúng chỗ có nhãn 1, tức 48%. Tập test có 717 câu lệnh nhãn 1: mô hình tìm ra 357, bỏ sót 360.
>
> So với cách khác, theo F1 (cân bằng giữa báo đúng và tìm đủ): mô hình của nhóm 0,517, cao nhất. Bản bỏ phần đọc cú pháp 0,504, bản bỏ phần đọc đồ thị 0,430, hai luật 0,196 và 0,175, công cụ Slither 0,111. Nói dễ hiểu: cứ khoảng 2 câu mô hình báo thì 1 câu đúng nhãn; luật "báo mọi lời gọi" phải báo khoảng 9 câu mới trúng 1.
>
> Mô hình hơn rõ các luật, Slither và bản bỏ đồ thị. Nhưng chưa hơn rõ bản bỏ phần đọc cú pháp: nhóm nói thẳng, trên dữ liệu của nhóm, phần Tree-LSTM chưa cho thấy lợi ích.

**Nếu bị hỏi vì sao số đếm cho F1 0,489 mà biểu đồ ghi 0,517:** số đếm là của chính mô hình đang chạy trong demo (lần huấn luyện seed 0); biểu đồ là trung bình 3 lần huấn luyện với 3 seed, như bảng kết quả chính của báo cáo.

## Bước 4. Chưa làm được (khoảng 2 phút)

**Màn hình:** bốn thẻ giới hạn; mỗi thẻ ví dụ có nút "Xem trên mô hình" để quay lại bước 2.

> Ba thẻ đầu là ba điều vừa thấy: chưa phân biệt thứ tự trước sau, không thấy khóa đặt ở modifier, không nhìn sang hàm khác. Cái thứ ba phổ biến nhất: trong 120 lỗi nhóm đọc lại trên tập test, 82 lỗi, 68,3%, là do thiếu ngữ cảnh ngoài hàm như vậy.
>
> Thẻ thứ tư là câu hỏi khó nhất: nhãn tự động đúng đến đâu? Chấm tay 75 câu lệnh nhãn 1 thì chỉ 2 câu khai thác được thật. Mô hình học "chỗ lập trình viên hay đặt khóa", không phải lỗ hổng đã xác nhận. Việc phân loại lỗi và chấm tay do tác tử AI làm theo quy trình của nhóm; báo cáo ghi rõ.

## Câu chốt (20 giây)

> Tóm lại: từ nhãn tự sinh, nhóm huấn luyện được một mô hình chỉ ra từng câu lệnh cần xem lại, hơn rõ các luật và Slither. Nó chưa hiểu thứ tự, khóa và hàm khác, nên là công cụ khoanh vùng cho người kiểm tra, chưa thay được người kiểm tra.

## Lưu ý

- Số liệu trên trang đọc từ tệp kết quả và thư mục run của checkpoint. Nếu chạy lại thí nghiệm, lời nói phải theo số mới trên trang.
- Máy chủ chấm năm ví dụ sẵn lúc khởi động; mỗi lần sửa mã mất chưa tới một giây trên CPU. Chỉ lần đầu biên dịch mới chậm hơn.
- Không chiếu mẫu 5 của công cụ phát hiện (mã của tác giả, không có giấy phép). Trang demo không có mẫu này.

## Phụ lục: khi bị hỏi về cách dựng dữ liệu hay đồ thị

Trang **toàn trình** `http://127.0.0.1:8765/toan-trinh` (`docs/demo-guide.md` mục 11) cho một hợp đồng đi qua 8 bước của cả chuỗi xử lý, mỗi bước ghi mã việc. Không chiếu trong 15 phút demo; chỉ mở đúng bước được hỏi:

| Câu hỏi | Mở bước |
| --- | --- |
| Nhãn sinh thế nào, có kiểm chứng không? | `1` Dữ liệu: gỡ khóa, so AST, gán nhãn chạy thật trên mẫu; phễu cả kho mã |
| Mô hình "đọc" mã thế nào? | `2` Đồ thị mã: CFG, nút ảo, cây AST từng câu lệnh |
| Các biến thể và bốn lớp GNN khác cho điểm ra sao? | `3` Mô hình: 7 checkpoint final chấm cùng một hàm |
| Kết quả có tái lập được không? | `7` Tái lập: registry, clone sạch, dung sai |
