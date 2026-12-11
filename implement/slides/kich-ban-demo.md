# Kịch bản demo cho người chưa biết gì (khoảng 3 phút)

**Người xem cần hiểu được một câu:** công cụ đọc mã của một "két tiền tự động" trên mạng và chỉ ra đúng dòng mã có thể bị lợi dụng để rút tiền nhiều lần.

## Chuẩn bị

- Ở thư mục gốc repo chạy `.\run-demo.ps1`. Trình duyệt mở `http://127.0.0.1:8765`.
- Bấm `F` để vào chế độ trình chiếu: chữ to, ẩn các bảng số liệu.
- Chép sẵn đoạn mã **Bản A** (cuối tệp) vào bộ nhớ tạm.
- Chỉ quay hoặc chiếu cửa sổ trình duyệt.

## Cảnh 1: Két tiền tự động (khoảng 30 giây, chưa thao tác gì)

> Hãy tưởng tượng một chiếc két sắt đặt trên mạng. Ai cũng gửi tiền vào được và tự rút phần của mình ra. Không có nhân viên nào trông két: mọi việc chạy theo một đoạn mã viết sẵn. Đoạn mã đó gọi là *hợp đồng thông minh*.
>
> Đưa lên mạng rồi thì đoạn mã không sửa được nữa, và tiền trong két là tiền thật. Nếu mã có lỗi, kẻ gian có thể rút sạch két. Trong vụ theDAO, kẻ gian đã lợi dụng một lỗi như vậy và lấy đi khoảng 70 triệu đô la.

## Cảnh 2: Lỗi "rút lại giữa chừng" (khoảng 30 giây)

> Lỗi nổi tiếng nhất có tên *reentrancy*, tạm gọi là lỗi rút lại giữa chừng.
>
> Hình dung một quầy rút tiền làm theo thứ tự: đưa tiền cho bạn trước, rồi mới gạch sổ. Đúng lúc đang cầm tiền, bạn xin rút tiếp. Sổ chưa bị gạch nên quầy vẫn tưởng bạn còn tiền, và đưa tiếp. Cứ thế cho tới khi két rỗng.
>
> Lỗi nằm ở **thứ tự**: đưa tiền trước, ghi sổ sau.

## Cảnh 3: Cho công cụ đọc một chiếc két có lỗi (khoảng 60 giây)

**Thao tác:** bấm `1` → bấm `E` → `Ctrl+A` → `Ctrl+V` (dán Bản A) → `Ctrl+Enter`.

**Màn hình:** đúng một dòng được tô vàng, dòng 13 (`msg.sender.call{value: tien}`), điểm 0,994.

> Đây là mã của một chiếc két như thế, nhóm đặt tên là `HeoDat`, tức heo đất. Bạn không cần đọc hiểu mã. Chỉ cần biết hàm `rutTien` làm ba việc: xem số dư, gửi tiền ra, rồi đặt số dư về 0.
>
> Tôi bấm phân tích… Công cụ tô vàng đúng một dòng: dòng 13, dòng gửi tiền. Điểm của dòng này là 0,99; điểm càng gần 1 thì dòng đó càng giống chỗ nguy hiểm. Các dòng còn lại đều gần 0.
>
> Công cụ chỉ đúng chỗ: tiền được gửi ở dòng 13, mà tới dòng 15 sổ mới được gạch. Nó không chỉ nói chung chung "két này có lỗi", mà chỉ ra từng dòng. Đó là điểm chính của bài báo nhóm hiện thực.

## Cảnh 4: Sửa lỗi thử (khoảng 30 giây)

**Thao tác:** bấm `E`, chuyển dòng `soDu[msg.sender] = 0;` lên trên dòng gửi tiền (hoặc dán **Bản B**) → `Ctrl+Enter`.

**Màn hình:** dòng gửi tiền, giờ là dòng 14, vẫn được tô vàng, điểm 0,995.

> Giờ tôi sửa theo cách đúng: gạch sổ trước, gửi tiền sau. Phân tích lại…
>
> Công cụ vẫn tô dòng gửi tiền. Đây là giới hạn của mô hình. Nó nhận ra "đây là chỗ gửi tiền ra ngoài, loại chỗ hay gây lỗi", nhưng chưa phân biệt được thứ tự trước sau. Vì vậy công cụ dùng để chỉ ra chỗ cần kiểm tra trước, không thay được người kiểm tra.

## Cảnh 5: Máy học từ đâu (khoảng 30 giây, không thao tác)

> Vậy làm sao máy biết dòng nào nguy hiểm, khi không ai ngồi đánh dấu cho nó?
>
> Ý tưởng của bài báo: lập trình viên cẩn thận hay gắn một "ổ khóa" chặn lỗi này vào những hàm nguy hiểm. Nhóm gom 130.520 hàm từ mã thật. Ở những hàm có khóa, nhóm tháo khóa ra và đánh dấu các dòng gửi ra ngoài là nguy hiểm. Nhờ vậy gần một triệu dòng mã có nhãn mà không ai phải đánh dấu tay.
>
> Cũng vì thế, máy học được "chỗ nào giống chỗ người ta hay khóa", chứ chưa học được "chỗ nào chắc chắn bị lợi dụng". Điều này giải thích kết quả ở cảnh 4.

## Câu chốt (khoảng 10 giây)

> Tóm lại: đưa vào mã của một két tiền tự động, công cụ chỉ ra từng dòng có thể bị lợi dụng để rút tiền nhiều lần. Nó giúp người kiểm tra biết nên nhìn vào đâu trước, nhất là khi có hàng nghìn hợp đồng phải xem.

---

## Mã dùng trong demo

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
