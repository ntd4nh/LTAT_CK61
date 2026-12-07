---
marp: true
paginate: true
size: 16:9
footer: "Phần 2 · Xây dữ liệu dựa trên SBP · A – Nhi"
---

<!--
Slide phần 2 (R-01). Viết theo cú pháp Marp; R-06 ghép với các phần khác và xuất PDF.
Lời nói của người trình bày nằm trong các ghi chú HTML như ghi chú này (Marp coi là presenter notes).
Mọi số liệu lấy từ implement/report/02-du-lieu-sbp.md, mục 2.10 ghi nguồn của từng số.
-->

# Phần 2. Xây dữ liệu dựa trên SBP

Dữ liệu mức câu lệnh · kết quả `data-v1` · kiểm tra nhãn · hạn chế

Người trình bày: A – Nhi

<!--
Phần 1 đã nêu thách thức thứ nhất: thiếu dữ liệu có nhãn ở từng câu lệnh. Phần này trình bày cách nhóm xây dữ liệu đó theo ý tưởng của bài báo, bộ dữ liệu thu được, và nhãn đúng tới đâu.
-->

---

## Ý tưởng: lấy nhãn từ chỗ lập trình viên đặt bảo vệ

- **SBP** (security best practice) được cộng đồng chấp nhận rộng rãi; câu lệnh được SBP bảo vệ phản ánh hiểu biết của lập trình viên về câu lệnh **có thể** bị tấn công [TL, tr. 3]
- **Gỡ SBP** để khôi phục dạng mã gốc dễ bị tấn công, rồi gán nhãn [TL, tr. 2]
- Câu lệnh được bảo vệ → **vulnerable**; mã không có SBP → **neutral** [TL, tr. 3]

Bản in không nêu danh sách SBP hay quy tắc gỡ → mọi quy tắc cụ thể là của nhóm **[ĐX]**, đặc tả P-02

<!--
Điểm hay của ý tưởng: không cần ai đọc từng câu lệnh. Nhãn lấy từ một quyết định mà lập trình viên đã làm sẵn, là đặt khóa.
Lưu ý: bản in 8 trang chỉ là trang tóm tắt, nên phần quy tắc là nhóm tự thiết kế, có tham khảo mẫu dữ liệu và mã của tác giả.
-->

---

## Phạm vi của nhóm [ĐX]

| | Khóa chống gọi lại (mutex) | Ví dụ |
| --- | --- | --- |
| **R1a** | trong một modifier | `function claimRefund() nonReentrant external` |
| **R1b** | viết thẳng trong thân hàm | `require(!locked); locked = true; … locked = false;` |

- Chỉ lỗ hổng **reentrancy**; bài báo xét nhiều loại hơn [NTC; CXM]
- Nhận khóa **theo hành vi, không theo tên**: kiểm tra → đặt → `_` → mở
  - `nonReentrant` không có mẫu khóa → từ chối; `lock` có mẫu khóa → nhận
- Ngoài phạm vi: khóa bằng assembly, transient storage

<!--
Vì sao theo hành vi: tên chỉ là quy ước. Có hàm tên nonReentrant nhưng không khóa gì, và có khóa thật mang tên lock hay messageInProgressLocker.
-->

---

## Pipeline xây dữ liệu

*Dựng theo mô tả ở trang 2–3 của bài báo; các bước cụ thể là của nhóm [ĐX]*

| D-01 | D-02 | D-03 | D-04 | D-05 | G-04 | D-06 |
| --- | --- | --- | --- | --- | --- | --- |
| Thu thập `sbp_dataset` + SmartBugs-wild | Biên dịch, lưu AST | Nhận diện khóa R1a, R1b | Gỡ khóa, biên dịch lại, so AST | Gán nhãn câu lệnh (L1) | Đồ thị: AST trong nút CFG | Lọc trùng, chia theo nhóm |

**1.101.072 mẫu → 130.520 hàm** của 21.479 hợp đồng (`data-v1`)

- Không giữ hàm gốc có khóa: đồ thị không chứa modifier, nên bản gốc và bản đã gỡ trùng nhau
- Chia train/val/test 80/10/10 **theo nhóm hợp đồng gần trùng**, để test không chứa bản sao của train

<!--
Hình đầy đủ ở báo cáo, Hình 2.1.
Số mẫu giảm mạnh khi lọc trùng: mã hợp đồng thông minh được sao chép rất nhiều; D-06 bỏ 69.583 mẫu của hợp đồng trùng và 900.969 mẫu là hàm trùng.
-->

---

## Ví dụ thật (1/2): trước và sau khi gỡ khóa

`DataWalletCrowdsale.claimRefund`, SmartBugs-wild, solc 0.4.26, tập train

```solidity
// Trước
function claimRefund() nonReentrant external {
    require(isFinalized);
    require(!goalReached());
    vault.refund(msg.sender);
}

// Sau khi gỡ: chỉ xóa " nonReentrant"; cả tệp chỉ khác đúng dòng này
function claimRefund() external {
    require(isFinalized);
    require(!goalReached());
    vault.refund(msg.sender);
}
```

<!--
Đây là tệp thật của SmartBugs-wild, không phải ví dụ dựng sẵn. Modifier nonReentrant nằm ở hợp đồng cha ReentrancyGuard: kiểm tra cờ, đặt cờ, chạy thân hàm, mở cờ, tức dạng cờ của R1a.
Bước gỡ chỉ xóa lời gọi modifier; định nghĩa modifier và biến khóa vẫn giữ để tệp biên dịch lại được. Tệp biến thể biên dịch lại được, AST của hàm chỉ khác ở danh sách modifier.
-->

---

## Ví dụ thật (2/2): nhãn theo luật L1

| Câu lệnh | `call_kind` | Nhãn |
| --- | --- | --- |
| `require(isFinalized);` | — | 0 |
| `require(!goalReached());` | — | 0 |
| `vault.refund(msg.sender);` | `external-call` | **1** |

- **L1**: trong hàm vừa gỡ khóa, câu lệnh có lời gọi ra ngoài → 1, còn lại → 0
- Hàm vốn không có khóa: mọi câu lệnh → 0 (neutral)
- Nhưng `RefundVault.refund` đã xóa số dư **trước** khi `transfer` → khóa này là **khóa phòng xa**

<!--
Lập trình viên đã khóa hàm, nên câu lệnh duy nhất gọi ra ngoài nhận nhãn 1.
Chi tiết đáng nói: RefundVault.refund đặt deposited về 0 trước khi chuyển tiền, và chuyển bằng transfer (2300 gas). Vậy khóa ở đây là khóa phòng xa; nhãn 1 không có nghĩa là có lỗ hổng. Slide kiểm tra nhãn sẽ cho thấy đây là dạng phổ biến nhất.
-->

---

## Bộ dữ liệu `data-v1`

| Tập | Hợp đồng | Hàm | Câu lệnh | Nhãn 1 | Tỷ lệ |
| --- | ---: | ---: | ---: | ---: | ---: |
| train | 17.157 | 104.283 | 774.083 | 5.775 | 0,75% |
| val | 2.147 | 13.100 | 97.495 | 716 | 0,73% |
| test | 2.175 | 13.137 | 96.032 | 717 | 0,75% |

- **Rất lệch lớp**: ~1 câu lệnh nhãn 1 trên 134 câu → dùng F1 lớp dương, không dùng accuracy
- Mọi câu lệnh nhãn 1 đều có lời gọi ra ngoài, nhưng chỉ **10,96%** câu lệnh có lời gọi mang nhãn 1
- Luật "đánh dấu mọi lời gọi" (B0a, val): recall 1,000, precision 0,106 → cần học ngữ cảnh
- Bài báo: 21.183 / 103.585 dòng câu lệnh [TL, tr. 4]; **không so trực tiếp** (cách đếm, lọc trùng, luật nhãn khác)

<!--
Bảng sinh bằng script từ tệp đồ thị và khớp manifest của D-06.
Ý chính: phần khó của bài toán là trong 65.775 câu lệnh có lời gọi ra ngoài, tìm ra 7.208 câu mà lập trình viên đã khóa.
-->

---

## Kiểm tra nhãn bằng tay (150 câu lệnh của test)

| Tầng | Nhãn đúng | Wilson 95% | Kết quả cuối |
| --- | ---: | --- | --- |
| Nhãn 1 (75 câu) | **2/75 = 2,7%** | 0,7–9,2% | 56 không khai thác được, 17 không liên quan |
| Nhãn 0 có lời gọi (75 câu) | **73/75 = 97,3%** | 90,8–99,3% | 2 nghi có lỗ hổng |

- Hai lượt chấm độc lập + phân xử 7 bất đồng; **κ = 0,922**
- Tỷ lệ đúng chung (gia trọng theo tầng): 87,0%
- **Người chấm là tác tử AI**, không phải chuyên gia

<!--
Kết quả không mâu thuẫn với bài báo: bài báo nói câu lệnh được bảo vệ là câu lệnh CÓ THỂ bị tấn công. Thực tế phần lớn là khóa phòng xa, như ví dụ claimRefund.
Phải nói rõ người chấm là mô hình ngôn ngữ; κ chỉ là độ đồng thuận giữa hai lượt chấm của mô hình.
-->

---

## Đối chiếu với dữ liệu của tác giả (D-10)

- Tệp nén của tác giả có cả nhãn: 12.013 hàm gán `nonReentrant`
- Nhóm cũng nhận khóa ở **96,4%**; 58,9% có mẫu đã gỡ khóa; 37,5% không có lời gọi ra ngoài trong thân
- Tác giả nhận theo **tên**; nhóm nhận theo **hành vi**: thêm 134 hàm khóa tên khác, từ chối 355 hàm (210 khóa bằng assembly)
- Nhãn đặt ở chỗ khác: tác giả ở nút modifier, nhóm ở câu lệnh lời gọi; câu lệnh lời gọi tác giả gán nhãn thì **99,4%** cũng là nhãn 1 của nhóm

<!--
Dữ liệu của tác giả không có giấy phép: nhóm chỉ báo số tổng hợp, không chép mã.
Vì đơn vị nhãn khác nhau, chỉ số của nhóm không so trực tiếp được với số của bài báo.
-->

---

## Hạn chế của dữ liệu

1. **Nhãn 1 ≠ khai thác được**: 2/75 câu lệnh nhãn 1 là reentrancy gây hại được
2. **Nhãn 0 ≠ an toàn**: Slither cảnh báo **91/499 hàm neutral (18,2%)** lấy từ train; trên hàm nhãn 1 là 58/199 (29,1%)
3. **Bỏ sót khóa**: khóa dạng bộ đếm trong `if`/`else` (Pendle, mục A042) bị xếp neutral
4. **Mô hình không thấy khóa**: 58.567 câu lệnh nhãn 0 cùng dạng lời gọi với câu lệnh nhãn 1
5. **Cùng hàm, khác nhãn**: 123 cụm hàm trùng có bản nhãn 1 và bản nhãn 0
6. **Phạm vi hẹp**: chỉ reentrancy; R1b chỉ 27 hàm

<!--
Mỗi hạn chế có số liệu; nguồn ở mục 2.9 và 2.10 của báo cáo.
Cảnh báo của Slither không phải xác nhận lỗ hổng, chỉ là cận thô cho phần neutral có dạng reentrancy.
-->

---

## Thông điệp của phần 2

- Ý tưởng SBP cho **nhiều nhãn mức câu lệnh mà không cần gán tay**: 7.208 câu lệnh nhãn 1 trên 130.520 hàm
- Nhưng nhãn đo **chỗ lập trình viên đặt khóa**, không đo lỗ hổng đã xác nhận
- Vì vậy phần 4 báo hai loại chỉ số: trên nhãn tự động, và trên **150 câu lệnh đã kiểm tra**

<!--
Chuyển sang phần 3 (B – Trường): biểu diễn mỗi hàm thành đồ thị mà mô hình học trên đó.
-->
