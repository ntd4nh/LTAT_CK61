# 5. Kết luận

> **NHÁP (R-05).** Mục 5.1 và 5.3 đã viết. Mục 5.2 viết sau khi có kết quả của `run_full` và E-05, theo đúng luật kết luận đã chốt ở phần 4, mục 4.4.

## 5.1. Nhóm đã làm được gì

- **Hiện thực các giai đoạn chính của bài báo**, theo nhánh "bài báo không có mã nguồn chia sẻ công khai" (phần 1, mục 1.7):
  - xây dữ liệu mức câu lệnh bằng cách gỡ khóa chống gọi lại (phần 2);
  - đồ thị mã với cây AST trong từng nút CFG, chạy trên solc 0.4 tới 0.8 (phần 3);
  - mô hình SS-GNN theo công thức của toàn văn, cùng các phương pháp so sánh và kịch bản X-01 so lớp GNN như RQ3 (phần 4).
- **Kiểm chứng từng thành phần** bằng đáp án viết tay, đối chiếu với công cụ độc lập (Slither) và với dữ liệu của tác giả (phần 2, mục 2.8; phần 3, mục 3.5–3.6).
- **Kiểm tra chất lượng nhãn** trên 150 câu lệnh của tập test, và báo cáo thẳng kết quả: nhãn 1 chủ yếu là khóa phòng xa (phần 2, mục 2.7).
- **Thực nghiệm có kiểm soát**: siêu tham số chỉ chọn trên validation, khóa tập test trong mã, mọi con số truy được về `run_id`, một lệnh chạy lại toàn bộ (phần 4, mục 4.3).

## 5.2. Kết quả trả lời các câu hỏi

(viết sau khi chạy: một câu cho mỗi câu hỏi Q1–Q5 ở phần 4, mục 4.4, kèm số và `run_id`)

## 5.3. Hạn chế chính và hướng tiếp

- **Nhãn đo chỗ đặt khóa, không đo lỗ hổng đã xác nhận.** Hướng tiếp: kiểm tra nhãn bởi chuyên gia, và báo thêm chỉ số trên nhãn đã kiểm tra.
- **Mô hình chỉ thấy thân hàm.** Hướng tiếp: thêm cạnh phụ thuộc dữ liệu (việc mở rộng X-05), phân tích liên thủ tục.
- **Chỉ có reentrancy.** Hướng tiếp: thêm một loại SBP hoặc loại lỗ hổng thứ hai.
- **Mô hình còn khác bài báo ở vài điểm.** Đã đối chiếu với toàn văn; chỗ còn khác (không có cạnh def-use, không dùng InferCode, tự chọn số lớp và lr) ghi ở sổ căn cứ mục 14. Hướng tiếp: cạnh def-use (ý trên) và embedding tiền huấn luyện thay cho embedding học từ đầu.
