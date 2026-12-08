# Báo cáo đồ án: Phát hiện lỗ hổng hợp đồng thông minh ở mức câu lệnh

> **NHÁP (R-05, chuẩn bị trước).** Khung báo cáo tổng đã ghép đủ bốn phần. Còn chờ: kết quả của lần chạy chính thức `run_full` (phần 3, 4, 5 và câu cuối của tóm tắt), phân tích lỗi E-05, và xác nhận nội dung của B và C cho phần của mình.

**Bài báo:** *Fine-grained smart contract vulnerability detection by heterogeneous code feature learning and automated dataset construction*, Journal of Systems and Software, DOI 10.1016/j.jss.2023.111919.

**Nhóm:**

| Vai | Thành viên | Trụ cột phụ trách | Phần trình bày |
| --- | --- | --- | --- |
| A | Nhi | Xây dữ liệu dựa trên SBP | 1, 2 |
| B | Trường | Đồ thị mã, demo, đánh giá | 3 |
| C | Danh | Mô hình SS-GNN, thực nghiệm | 4 |

## Tóm tắt

Lỗ hổng reentrancy nằm ở một câu lệnh cụ thể: lời gọi ra ngoài đứng trước lệnh ghi trạng thái. Bài báo đề xuất phát hiện lỗ hổng ở mức câu lệnh bằng hai ý: lấy nhãn từ những chỗ lập trình viên đã đặt cơ chế bảo vệ (SBP), và học trên đồ thị mã có cây AST trong từng nút CFG bằng mô hình SS-GNN [TL, trang 2–3].

Nhóm không tìm thấy mã nguồn công khai của SS-GNN; toàn văn có công thức mô hình nhưng không trỏ tới mã [TLT-24]. Vì vậy nhóm theo nhánh "bài báo không có mã nguồn chia sẻ công khai" và tự hiện thực cả ba thành phần cho lỗ hổng reentrancy (phần 1, mục 1.7):

- bộ xây dữ liệu: nhận diện và gỡ khóa chống gọi lại, gán nhãn câu lệnh, lọc trùng và chia theo nhóm hợp đồng. Kết quả là `data-v1` với 130.520 hàm, 967.610 câu lệnh, trong đó 7.208 câu lệnh (0,74%) có nhãn 1;
- bộ dựng đồ thị chạy trên solc 0.4 tới 0.8, được kiểm chứng bằng đáp án viết tay và đối chiếu với CFG của Slither;
- mô hình SS-GNN theo công thức của toàn văn (Tree-LSTM, GCN với attention theo loại câu lệnh, MLP), cùng hai biến thể bỏ từng thành phần (B2, B3), hai luật (B0a, B0b) và Slither (B1). Chỗ còn khác bài báo, như thiếu cạnh def-use, được ghi kèm tác động (phần 4, mục 4.1).

Đợt kiểm tra nhãn (người chấm là tác tử AI) cho thấy nhãn 1 chủ yếu là khóa đặt để phòng xa: chỉ 2/75 câu lệnh nhãn 1 được chấm là khai thác được. Vì vậy chỉ số của mô hình nên đọc là khả năng tìm lại chỗ lập trình viên đặt khóa. Kết quả trên tập test: (chờ `run_full`).

## Cách đọc báo cáo

**Nhãn nguồn**, dùng suốt báo cáo:

| Nhãn | Nghĩa |
| --- | --- |
| [TL, trang N] | Theo bài báo, kèm trang của bản in 8 trang trong `docs/` |
| [TLT-xx, trang N] | Theo toàn văn bài báo, kèm trang; nhóm có toàn văn sau khi viết các đặc tả đầu, không đưa lên repo |
| [NTC] | Nguồn thứ cấp, hoặc mã và dữ liệu của tác giả |
| [ĐX] | Nhóm đề xuất |
| [CXM] | Cần xác minh: chưa có căn cứ đủ chắc, kể cả trong toàn văn |

Mã như TL-05, NTC-07, CXM-06 tra ở sổ căn cứ `implement/docs/evidence-log.md`, kèm đoạn trích nguyên văn. Báo cáo không mô tả hình khung phương pháp (Fig. 11) và bảng kết quả (Table 4) của bài báo, theo quy tắc của nhóm ở `AGENTS.md`.

**Đường dẫn** như `implement/docs/...` tính từ gốc repo. Mọi con số trong báo cáo đều có nguồn: một tệp, một lệnh, hoặc một `run_id` trong `implement/results/registry.csv`. Mục cuối của mỗi phần liệt kê nguồn số liệu.

**Thuật ngữ**

| Thuật ngữ | Nghĩa trong báo cáo |
| --- | --- |
| Reentrancy | Lỗ hổng gọi lại: hợp đồng bị gọi ngược vào trước khi cập nhật xong trạng thái |
| SBP | *Security best practice*, cách làm an toàn được khuyến nghị; ở đây là khóa chống gọi lại |
| R1a, R1b | Hai dạng khóa nhóm nhận: modifier khóa, và khóa viết thẳng trong thân hàm |
| Gỡ khóa | Bỏ SBP khỏi hàm để khôi phục dạng mã dễ bị tấn công |
| Nhãn 1, nhãn 0 | Câu lệnh "vulnerable" và "neutral" theo luật L1 |
| AST | Cây cú pháp trừu tượng của mã |
| CFG | Đồ thị luồng điều khiển giữa các câu lệnh |
| Lời gọi ra ngoài | Câu lệnh gọi hợp đồng khác hoặc gửi Ether (`call_kind` khác rỗng) |
| Tập ứng viên | Các câu lệnh có lời gọi ra ngoài; chỉ số trên tập này đo phần khó của bài toán |
| Tree-LSTM | Mạng hồi quy chạy trên cây, từ lá lên gốc |
| GNN, GCN | Mạng nơ-ron đồ thị; GCN là loại lấy tổng có trọng số của láng giềng, bài báo dùng GCN có attention theo loại câu lệnh |
| Loại câu lệnh | Loại nút gốc của cây AST câu lệnh, có tách gán biến trạng thái/biến bộ nhớ và lời gọi ngoài/trong; 36 loại |
| GGNN, GAT, GATv2 | Các loại GNN khác mà bài báo so ở RQ3; nhóm so trong kịch bản điểm cộng X-01 |
| τ | Ngưỡng điểm để báo một câu lệnh, chọn trên validation |
| `run_id`, registry | Mã của một lần chạy, và bảng ghi mọi lần chạy kèm commit, cấu hình, dữ liệu, checkpoint |

## Mục lục

| Phần | Nội dung | Tệp nguồn |
| --- | --- | --- |
| 1 | Bối cảnh và bài toán | `implement/report/01-boi-canh.md` |
| 2 | Xây dữ liệu dựa trên SBP | `implement/report/02-du-lieu-sbp.md` |
| 3 | Biểu diễn mã, demo, baseline Slither, phân tích lỗi | `implement/report/03-bieu-dien-ma-demo.md` |
| 4 | Mô hình SS-GNN, thực nghiệm và kết quả | `implement/report/04-mo-hinh-thuc-nghiem.md` |
| 5 | Kết luận | `implement/report/05-ket-luan.md` |
| — | Đối chiếu tiêu chí chấm | `implement/report/90-doi-chieu-rubric.md` |
| A–C | Phụ lục: đóng góp, danh mục nguồn, phần còn chờ | Sinh tự động |

Tệp này (`bao-cao.md`) được ghép bằng `python -m sbpvd.scripts.build_report`; sửa ở tệp nguồn rồi ghép lại.
