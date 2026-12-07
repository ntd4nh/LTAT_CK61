---
marp: true
paginate: true
size: 16:9
footer: "Phần 1 · Bối cảnh và bài toán · A – Nhi"
---

<!--
Slide phần 1 (phần còn nợ của R-04). Cú pháp Marp; R-06 ghép và xuất PDF.
Lời nói của người trình bày nằm trong ghi chú HTML. Nội dung và nguồn lấy từ implement/report/01-boi-canh.md.
Phần này không cần số liệu thực nghiệm.
-->

# Phát hiện lỗ hổng hợp đồng thông minh ở mức câu lệnh

Đồ án dựa trên bài báo *Fine-grained smart contract vulnerability detection by heterogeneous code feature learning and automated dataset construction*

Phần 1. Bối cảnh và bài toán · Người trình bày: A – Nhi

<!--
Giới thiệu nhóm và thứ tự trình bày: phần 1 bối cảnh (Nhi), phần 2 dữ liệu, phần 3 đồ thị và demo (Trường), phần 4 mô hình và kết quả (Danh).
Quy ước nhãn nguồn dùng suốt bài: [TL] theo bài báo kèm trang, [NTC] nguồn thứ cấp hoặc mã của tác giả, [ĐX] nhóm đề xuất, [CXM] cần xác minh.
-->

---

## Hợp đồng thông minh và vì sao lỗ hổng nguy hiểm

- Chương trình viết bằng Solidity, Vyper, chạy trên blockchain; **không sửa được** sau khi triển khai [TL, tr. 2]
- Solidity là ngôn ngữ chủ đạo; bài báo lấy hợp đồng Solidity làm đối tượng [TL, tr. 2]
- Hợp đồng giữ nhiều tài sản tiền mã hóa → lỗ hổng gây hậu quả nặng [TL, tr. 2]
- theDAO: tin tặc khai thác một lỗ hổng, lấy khoảng **70 triệu USD** [TL, tr. 2]
  - Bản in không nói loại lỗ hổng; theo ethereum.org đó là reentrancy [NTC]

<!--
Nhấn mạnh "không sửa được": vì vậy phát hiện lỗi trước khi triển khai càng quan trọng (nhận định của nhóm [ĐX]).
-->

---

## Lỗ hổng reentrancy

```solidity
function withdraw(uint256 amount) external {
    require(balances[msg.sender] >= amount, "insufficient");
    (bool ok, ) = msg.sender.call{value: amount}("");   // gửi tiền trước
    require(ok, "send failed");
    balances[msg.sender] -= amount;                      // trừ số dư sau
}
```

- Gửi tiền = trao quyền điều khiển → kẻ nhận gọi lại `withdraw` khi số dư **chưa bị trừ** [NTC]
- Chỗ gây lỗi là **một câu lệnh**: lời gọi ra ngoài đứng trước lệnh ghi trạng thái

<!--
Hàm lấy từ tệp demo d1 của nhóm. Kịch bản tấn công 4 bước ở báo cáo mục 1.2 là nhóm suy ra từ cơ chế [ĐX].
Phần 3 sẽ chạy demo trên đúng hàm này.
-->

---

## Cách phòng và khái niệm SBP

- **Checks-Effects-Interactions:** cập nhật trạng thái trước, gọi ra ngoài sau [NTC]
- **Khóa chống gọi lại (mutex):** đóng khi vào hàm, mở khi ra; thường viết thành modifier `nonReentrant` [NTC]

**SBP** (security best practice) = cách làm an toàn được cộng đồng khuyến nghị; khóa chống gọi lại là một SBP

- Phạm vi nhóm: **chỉ reentrancy**, hai dạng khóa R1a (modifier) và R1b (viết trong thân hàm) **[ĐX]**
- Lý do: phần lớn phương pháp học sâu trước đây chỉ đánh giá trên reentrancy [TL, tr. 5]

<!--
Một nguồn thứ cấp nói bài báo xét 7 loại lỗ hổng; nhóm chưa xác minh trên toàn văn [CXM-13], nên coi phạm vi của nhóm là phạm vi rút gọn.
-->

---

## Cấp hợp đồng hay mức câu lệnh?

| Nhóm phương pháp | Cách làm | Hạn chế bài báo nêu [TL, tr. 2] |
| --- | --- | --- |
| Dựa trên mẫu | Phân tích tĩnh, tìm mẫu định nghĩa sẵn | Mẫu khó phủ ca phức tạp, dễ sai, tốn công |
| Dựa trên học | Học mẫu lỗ hổng từ dữ liệu có nhãn | Cần dữ liệu có nhãn tốt |

- Ba phương pháp học sâu bài báo đối chứng **chỉ làm cấp hợp đồng** [TL, tr. 2]
- Vì sao cần mức câu lệnh **[ĐX]**: biết đúng chỗ cần sửa; người đọc kiểm chứng được từng cảnh báo

<!--
Lý do cần mức câu lệnh là lập luận của nhóm, bản in không nêu trực tiếp. Phải nói rõ đây là [ĐX].
-->

---

## Hai thách thức bài báo nêu ra [TL, tr. 3]

**1. Thiếu dữ liệu có nhãn mức câu lệnh**

| Cách làm dữ liệu | Hạn chế |
| --- | --- |
| Gán nhãn tay | Tốn công, cần chuyên gia |
| Gán nhãn bằng công cụ | Không sinh được nhãn mức câu lệnh |
| Chèn lỗ hổng theo khuôn | Không phủ hết dạng lỗi, tách khỏi ngữ cảnh thật |

**2. Bỏ qua sự khác loại giữa cú pháp (cây AST) và ngữ nghĩa (đồ thị như CFG)**

- Gộp AST vào đồ thị rồi cho GNN gom theo láng giềng làm **phá cấu trúc cây** [TL, tr. 3]

---

## Hướng giải của bài báo

**Thách thức 1 → xây dữ liệu dựa trên SBP** [TL, tr. 2–3]

- Câu lệnh được SBP bảo vệ phản ánh hiểu biết của lập trình viên về chỗ có thể bị tấn công
- Gỡ SBP để khôi phục mã dễ bị tấn công; câu lệnh được bảo vệ → **vulnerable**, mã không có SBP → **neutral**

**Thách thức 2 → đồ thị mã + SS-GNN** [TL, tr. 1–3]

- Nút = cây AST con của từng câu lệnh, cạnh theo CFG
- SS-GNN: ô **child-sum Tree-LSTM** học cú pháp **trước khi** truyền thông điệp giữa các nút

<!--
Chỉ tóm lược. Bản in không có hình, bảng, công thức; mọi chi tiết cài đặt là của nhóm, ghi trong ba đặc tả P-02, P-03, P-04.
Phần 2 trình bày dữ liệu, phần 3 đồ thị, phần 4 mô hình.
-->

---

## Phát biểu bài toán

Phân loại nút trên đồ thị mã [TL, tr. 4]; đồ thị cho từng hàm [TL, tr. 5]. Chi tiết dưới đây là **[ĐX]**:

- **Đầu vào:** đồ thị của một hàm; nút = câu lệnh mang cây AST con, cạnh = luồng điều khiển
- **Nhãn (luật L1):** trong hàm vừa gỡ khóa, câu lệnh có lời gọi ra ngoài → 1; còn lại → 0
- **Đầu ra:** điểm p(v) ∈ [0, 1] cho mỗi câu lệnh; báo khi p(v) ≥ τ, τ chọn trên validation
- **Đo ở 3 mức:** câu lệnh, tập ứng viên (câu lệnh có lời gọi ra ngoài), hợp đồng; P, R, F1, PR-AUC

Nhãn 1 nghĩa là "lập trình viên đã thấy câu lệnh này cần khóa", **không** phải "chắc chắn khai thác được"

<!--
Ví dụ F02 ở báo cáo mục 1.6: hàm claim gỡ modifier noReentrancy, nút rewardToken.transfer nhận nhãn 1, hai câu lệnh còn lại nhận nhãn 0.
Không dùng accuracy đứng một mình vì nhãn 1 rất ít.
-->

---

## Phạm vi của nhóm và nhánh rubric

**Nhánh "bài báo không có mã nguồn chia sẻ công khai" [ĐX]**

- Không tìm thấy mã SS-GNN; repo BSP_SC của tác giả không có GNN trên CFG, thiếu module, không có giấy phép [NTC]
- Thứ công khai là bộ dữ liệu `sbp_dataset`, không phải mã mô hình [NTC]

**Nhóm tự hiện thực:** xây dữ liệu bằng SBP · đồ thị AST + CFG · SS-GNN, cho reentrancy

Dùng `sbp_dataset` làm nguồn hợp đồng; không phát hành lại vì không có giấy phép

<!--
Bằng chứng ngược: một bài tổng hợp đánh dấu bài báo "có mã" nhưng không chỉ ra repo; danh mục defect-datasets ghi "available" nhưng trỏ tới dữ liệu. Không đủ để đổi quyết định (báo cáo mục 1.7).
Chuyển sang phần 2: dữ liệu.
-->
