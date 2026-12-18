# Trả lời nhanh khi thầy hỏi số liệu

Cách dùng: nói con số in đậm trước. Thầy hỏi tiếp thì nói thêm câu bên cạnh.

"Dòng lỗi" trong file này là dòng được **gán nhãn lỗi tự động** (nhãn 1), không phải dòng đã chứng minh khai thác được (xem mục 4).

## 1. Mô hình tốt cỡ nào

| Thầy hỏi | Nói ngay | Nếu hỏi thêm |
| --- | --- | --- |
| F1 bao nhiêu? | **0,52** | Chỉ số chính, cân bằng giữa báo đúng và tìm đủ |
| Báo đúng bao nhiêu (precision)? | **48%** | Cứ 100 dòng bị báo thì khoảng 48 dòng là dòng lỗi |
| Tìm được bao nhiêu (recall)? | **56%** | Cứ 100 dòng lỗi thì tìm ra 56, bỏ sót 44 |
| Tỉ lệ báo nhầm? | **khoảng 0,5%** | Cứ 1.000 dòng bình thường thì khoảng 5 dòng bị báo nhầm |
| Accuracy bao nhiêu? | **Nhóm không dùng accuracy** | Chỉ 0,75% số dòng là dòng lỗi, nên đoán "không lỗi" cho tất cả cũng được 99,25% |
| PR-AUC? | **0,46** | Đo chất lượng xếp hạng điểm, không phụ thuộc ngưỡng |
| Ngưỡng báo là bao nhiêu? | **0,974** | Chọn trên tập validation, không dùng tập test để chọn |
| Kết quả có ổn định không? | **lệch ±0,03 F1** | Huấn luyện 3 lần với 3 seed khác nhau |

## 2. So với cách khác

| Thầy hỏi | Nói ngay | Nếu hỏi thêm |
| --- | --- | --- |
| Hơn luật đơn giản không? | **Gấp khoảng 2,6 lần** | F1 0,52 so với 0,20 của luật "báo mọi lời gọi ra ngoài" |
| Hơn Slither không? | **Gấp gần 5 lần** | 0,52 so với 0,11. Nhưng chấm theo nhãn chấm tay thì Slither cao hơn (mục 4) |
| Hơn các GNN khác không? | **Không hơn rõ** | GCN 0,50, GGNN 0,52, GAT 0,51: chênh lệch nằm trong sai số |
| Bỏ phần đồ thị thì sao? | **Giảm còn 0,43** | Phần học trên đồ thị có giúp |
| Sao thấp hơn bài báo (90,76)? | **Không so thẳng được** | Bài báo gộp 7 loại lỗi, nhãn và nguồn mã khác, và không công bố mã |

## 3. Dữ liệu

| Thầy hỏi | Nói ngay | Nếu hỏi thêm |
| --- | --- | --- |
| Bao nhiêu hợp đồng? | **21.479** | Lấy từ 50.904 hợp đồng, sau khi bỏ bản trùng |
| Bao nhiêu câu lệnh? | **khoảng 968 nghìn** | Riêng tập test có 96.032 câu lệnh |
| Dòng lỗi chiếm bao nhiêu? | **0,75%** | Tập test có 717 dòng lỗi |
| Chia tập thế nào? | **80 / 10 / 10** | Chia theo hợp đồng, để mã gần giống nhau không nằm ở cả train lẫn test |
| Nhãn lấy từ đâu? | **Gán tự động** | Lời gọi ra ngoài trong hàm mà lập trình viên đã đặt khóa chống reentrancy; nhóm gỡ khóa đi và đánh dấu lời gọi đó |

## 4. Điểm yếu (nên tự nói trước khi bị hỏi)

| Thầy hỏi | Nói ngay | Nếu hỏi thêm |
| --- | --- | --- |
| Nhãn tự động đúng đến đâu? | **2/75** | Rà tay 75 dòng có nhãn lỗi, chỉ 2 dòng khai thác được thật. Người rà là tác tử AI, không phải chuyên gia |
| Chấm theo nhãn chấm tay thì F1 bao nhiêu? | **0,08** | Slither đạt 0,26, cao hơn. Mô hình học "chỗ đặt khóa", không học "chỗ khai thác được" |
| Vì sao mô hình sai? | **2/3 số lỗi** | 82/120 lỗi do thông tin quyết định nằm ngoài thân hàm (modifier, hàm gọi nó). Việc phân loại lỗi cũng do tác tử AI làm |
| Bản đã sửa có còn bị báo không? | **Còn** | Két heo đất đã sửa thứ tự vẫn được 0,995 điểm |

## 5. Mô hình

| Thầy hỏi | Nói ngay | Nếu hỏi thêm |
| --- | --- | --- |
| Mô hình lớn cỡ nào? | **476 nghìn tham số** | Chạy được trên CPU |
| Chạy nhanh không? | **khoảng 0,05 giây** | Cho mỗi hợp đồng demo, gồm biên dịch, dựng đồ thị và chấm điểm |
| Chọn siêu tham số thế nào? | **24 cấu hình** | Thử trên validation; tập test chỉ chạy một lần với cấu hình đã chốt |
| Chạy lại có ra như cũ không? | **lệch 0,018 F1** | Huấn luyện lại trên GPU, nằm trong dung sai 0,044 |

## 6. Các ví dụ trên trang demo

Chỉ để người trình bày nắm; trang demo không hiện điểm.

| Ví dụ | Dòng bị báo | Điểm | Đáp án đúng |
| --- | --- | --- | --- |
| 1. Két heo đất | 13 | 0,994 | Dòng 13: gửi tiền trước khi trừ số dư |
| 2. Két heo đất an toàn | không có | | Không gửi tiền ra ngoài, nên không có chỗ để gọi lại |
| 3. Khảo sát có thưởng | 17 | 0,987 | Dòng 17: trả thưởng trước khi đánh dấu "đã trả lời" |
| 4. Điểm danh lớp học | không có | dòng 18: 0,590 | Dòng 18 là lời gọi ra ngoài nhưng không gửi tiền → không phải lỗ hổng; mô hình không báo (không phải luật "cứ gọi ra ngoài là báo") |
| 5. Mã của bạn (Honeypot, Solidity by Example) | 41 | 0,991 | Dòng 41: đáp án lấy từ trang web gốc |

Các dòng không bị báo ở ví dụ 1, 2, 3, 5 đều có điểm dưới 0,9; riêng ví dụ 4, dòng gọi ra ngoài được 0,590 — dưới ngưỡng 0,974 nên không báo. Nút "Vá lỗi" ở ví dụ 1: bản đã vá CEI vẫn bị báo (0,995), minh họa giới hạn mô hình không kiểm chứng được đã sửa đúng hay chưa.

## Nguồn

Báo cáo `implement/report/04-mo-hinh-thuc-nghiem.md` (Bảng 4.1–4.9) và `implement/results/data-stats.json`. Tỉ lệ báo nhầm 0,5% là số nhóm tự tính từ Bảng 4.4 (gộp ba nguồn câu lệnh bình thường, có trọng số: 0,46%). Điểm của 4 ví dụ demo lấy từ checkpoint `tune-ssgnn-16-75f279ea`.
