# Thống kê dữ liệu và phân tích nhãn (D-08)

Sinh bằng `python -m sbpvd.data.stats report`. Không sửa tay. Dữ liệu: `data-v1` (manifest `31aa331131ead574…`), đã kiểm tra sha256 với `configs/data-v1.lock.json`. Mọi số đếm theo tập được đếm lại từ tệp đồ thị và khớp `manifest.json` của D-06.

Các thống kê trên test ở đây chỉ là số đếm và phân bố của dữ liệu, không phải chỉ số của mô hình.

## 0. Từ mẫu tới `data-v1`

Số liệu lấy từ khóa `counts` của `manifest.json` (D-06). Mẫu là một hàm của một biến thể tệp (D-05).

| Bước | Số mẫu (hàm) | Số hợp đồng |
| --- | ---: | ---: |
| Mẫu có đồ thị (D-05, G-04) | 1.101.072 | 50.904 |
| Loại: hợp đồng trùng tuyệt đối | 69.583 | |
| Loại: không có đồ thị | 0 | |
| Loại: hàm trùng (cùng hash) | 900.969 | |
| **Còn lại trong `data-v1`** | **130.520** | **21.479** |

Hợp đồng còn lại được gom thành 16.684 nhóm gần trùng (4.795 cặp gần trùng), rồi chia train/val/test theo nhóm.

## 1. Quy mô theo tập

| Tập | Hợp đồng | Hàm (đồ thị) | Câu lệnh | Nhãn 1 | Tỷ lệ nhãn 1 | Hàm có nhãn 1 | Câu lệnh có lời gọi ra ngoài |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| train | 17.157 | 104.283 | 774.083 | 5.775 | 0,75% | 2.876 | 52.435 |
| val | 2.147 | 13.100 | 97.495 | 716 | 0,73% | 358 | 6.752 |
| test | 2.175 | 13.137 | 96.032 | 717 | 0,75% | 371 | 6.588 |
| **Tổng** | 21.479 | 130.520 | 967.610 | 7.208 | 0,74% | 3.605 | 65.775 |

Tỷ lệ lớp: cứ khoảng 134 câu lệnh mới có một câu lệnh nhãn 1. Vì vậy chỉ số chính là F1 của lớp dương, không dùng độ chính xác (accuracy).

**So với bài báo, chỉ ở mức mô tả.** Bài báo ghi 21.183 "lines of vulnerable statements" và 103.585 "lines of neutral statements" [TL, trang 4]. Chưa rõ bài báo đếm câu lệnh nhiều dòng thế nào [CXM], nên không so trực tiếp. Sau khi lọc trùng, `data-v1` có 7.208 câu lệnh nhãn 1 và 960.402 câu lệnh nhãn 0, trên tập hợp đồng và luật nhãn của nhóm.

## 2. Câu lệnh có lời gọi ra ngoài theo loại (`call_kind`)

Đếm trên cả ba tập. Cột cuối là số câu lệnh nhãn 0 ứng với mỗi câu lệnh nhãn 1 cùng loại lời gọi.

| `call_kind` | Nhãn 1 | Nhãn 0 | Tỷ lệ nhãn 1 | Nhãn 0 trên mỗi nhãn 1 |
| --- | ---: | ---: | ---: | ---: |
| `delegatecall` | 18 | 167 | 9,73% | 9,28 |
| `external-call` | 3.708 | 35.136 | 9,55% | 9,48 |
| `low-level-call` | 21 | 489 | 4,12% | 23,29 |
| `low-level-call-value` | 353 | 1.365 | 20,55% | 3,87 |
| `send` | 25 | 2.843 | 0,87% | 113,72 |
| `transfer` | 475 | 13.884 | 3,31% | 29,23 |
| `wrapper` | 2.608 | 4.683 | 35,77% | 1,80 |
| **Tổng** | 7.208 | 58.567 | 10,96% | 8,13 |

Câu lệnh nhãn 1 nào cũng có lời gọi ra ngoài (7.208/7.208). Có 58.567 câu lệnh nhãn 0 (6,10% số câu lệnh nhãn 0) mang cùng loại lời gọi với một câu lệnh nhãn 1. Đây là những câu lệnh mà mô hình phải phân biệt chỉ bằng ngữ cảnh, không bằng dạng của lời gọi.

## 3. Biến thể mẫu và nguồn của mẫu neutral

| Tập | `original_unguarded` | `stripped` |
| --- | ---: | ---: |
| train | 101.407 | 2.876 |
| val | 12.742 | 358 |
| test | 12.766 | 371 |

Hàm không có câu lệnh nhãn 1, theo nguồn neutral, và số câu lệnh nhãn 0 có lời gọi ra ngoài của nhóm đó (cả ba tập):

| Nguồn neutral | Hàm | Câu lệnh nhãn 0 có lời gọi |
| --- | ---: | ---: |
| `contract_without_sbp` | 111.917 | 53.009 |
| `unguarded_in_sbp_contract` | 14.998 | 5.558 |
| (nằm trong hàm có nhãn 1) | — | 0 |

- `stripped`: hàm đã gỡ khóa (SBP); câu lệnh có lời gọi trong hàm này mang nhãn 1.
- `unguarded_in_sbp_contract`: hàm không có khóa nằm trong hợp đồng có khóa ở hàm khác.
- `contract_without_sbp`: hàm của hợp đồng không có khóa nào.

Nguồn dữ liệu theo hàm: `sbp_dataset` 34.341; `smartbugs_wild` 96.179.

Loại SBP đã gỡ ở các hàm có nhãn 1 (một hàm có thể có nhiều loại): `R1a` 3.578; `R1b` 27.

## 4. Phiên bản solc và độ dài

| Tập | solc 0.4 | solc 0.5 | solc 0.6 | solc 0.7 | solc 0.8 |
| --- | ---: | ---: | ---: | ---: | ---: |
| train | 69.979 | 9.725 | 5.695 | 3.636 | 15.248 |
| val | 8.708 | 1.212 | 666 | 348 | 2.166 |
| test | 8.823 | 1.134 | 771 | 441 | 1.968 |

| Tập | Câu lệnh mỗi hàm: trung bình | trung vị | p90 | p99 | lớn nhất | Nút AST mỗi câu lệnh: trung bình | trung vị | p99 | lớn nhất |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| train | 7,42 | 5 | 15 | 37 | 402 | 7,17 | 6 | 22 | 256 |
| val | 7,44 | 5 | 15 | 37 | 164 | 7,26 | 6 | 22 | 119 |
| test | 7,31 | 5 | 15 | 35 | 189 | 7,19 | 6 | 22 | 162 |

## 5. Xung đột nhãn khi lọc trùng

D-06 gặp 123 cụm hàm trùng nhau (cùng hash) mà các bản lại có nhãn khác nhau: tổng 13.974 bản, trong đó 851 bản có nhãn 1. Điều này xảy ra khi cùng một hàm được khóa ở hợp đồng này nhưng không ở hợp đồng khác. D-06 giữ bản có nhiều nhãn 1 nhất.

| Tỷ lệ bản có nhãn 1 trong cụm | Số cụm |
| --- | ---: |
| < 25% | 42 |
| 25–50% | 21 |
| 50–75% | 41 |
| ≥ 75% | 19 |

Bản được giữ nằm ở: test 13; train 103; val 7.

## 6. Hạn chế nhãn

Nhãn của dữ liệu không phải nhãn lỗ hổng đã được xác nhận. Nhãn 1 nghĩa là nhà phát triển đã đặt khóa chống reentrancy (SBP) ở hàm đó; nhãn 0 nghĩa là hàm không có khóa. Các số dưới đây cho thấy hai điều này khác nhau tới mức nào.

1. **Loại SBP không đồng nghĩa chắc chắn khai thác được.** Trong 75 câu lệnh nhãn 1 lấy ngẫu nhiên từ test và được kiểm tra (D-07, D-09; người chấm là tác tử AI), chỉ 2 câu (2,7%, khoảng Wilson 95% 0,7%–9,2%) là reentrancy gây hại được. 56 câu có lời gọi ra ngoài nhưng không khai thác được (khóa đặt để phòng xa), 17 câu là lời gọi không liên quan.
2. **Neutral không đồng nghĩa an toàn.** Trong 75 câu lệnh nhãn 0 có lời gọi ra ngoài được kiểm tra, 2 câu nghi có lỗ hổng. Tỷ lệ nhãn đúng là 97,3% (Wilson 95% 90,8%–99,3%).
3. **Slither trên hàm neutral.** Lấy 500 hàm neutral có lời gọi ra ngoài từ train (seed 0, trong 27.727 hàm như vậy), chạy Slither (`reentrancy-eth`, `reentrancy-no-eth`) bằng bộ chạy của E-03. Slither chạy được 499 hàm và cảnh báo reentrancy ở 91 hàm (18,2%, Wilson 95% 15,1%–21,9%). Để so sánh: trên 199 hàm có nhãn 1 lấy cùng cách, Slither cảnh báo 58 hàm (29,1%). Cảnh báo của Slither không phải xác nhận lỗ hổng; con số này chỉ là cận thô cho phần neutral có dạng reentrancy.
4. **Bộ nhận diện SBP có thể bỏ sót khóa.** Ví dụ mục A042 của đợt kiểm tra: `PendleRouter.tokenizeYield` có modifier `nonReentrant` tự viết. Khóa này là một bộ đếm tăng rồi giảm, với phần kiểm tra nằm trong `if`/`else` của một hàm trợ giúp, nên không thuộc hai dạng R1a mà P-02 nhận (mục 3.1). Kết quả là hàm bị xếp `contract_without_sbp`. Nhãn 0 vẫn đúng vì hàm được khóa, nhưng nhóm neutral có lẫn cả hàm đã khóa.
5. **Mô hình chỉ thấy thân hàm.** Modifier như `nonReentrant` không có trong đồ thị (P-03 mục 1), nên với 58.567 câu lệnh nhãn 0 cùng loại lời gọi với câu lệnh nhãn 1 (mục 2), mô hình phải dựa vào ngữ cảnh trong thân hàm để đoán nhà phát triển có đặt khóa hay không.
6. **Nhãn không nhất quán giữa các bản của cùng một hàm:** 123 cụm (mục 5).

Vì vậy, chỉ số của mô hình trên dữ liệu này nên đọc là khả năng tìm lại chỗ nhà phát triển đã đặt khóa, không phải khả năng tìm lỗ hổng đã được xác nhận. E-04 tính thêm chỉ số trên nhãn đã kiểm tra (E5-audit).
