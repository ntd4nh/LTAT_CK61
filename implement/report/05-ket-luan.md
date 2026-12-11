# 5. Kết luận

## 5.1. Nhóm đã làm được gì

- **Hiện thực các giai đoạn chính của bài báo**, theo nhánh "bài báo không có mã nguồn chia sẻ công khai" (phần 1, mục 1.7):
  - xây dữ liệu mức câu lệnh bằng cách gỡ khóa chống gọi lại (phần 2);
  - đồ thị mã với cây AST trong từng nút CFG, chạy trên solc 0.4 tới 0.8 (phần 3);
  - mô hình SS-GNN theo công thức của toàn văn, cùng các phương pháp so sánh và kịch bản X-01 so lớp GNN như RQ3 (phần 4).
- **Kiểm chứng từng thành phần** bằng đáp án viết tay, đối chiếu với công cụ độc lập (Slither) và với dữ liệu của tác giả (phần 2, mục 2.8; phần 3, mục 3.5–3.6).
- **Kiểm tra chất lượng nhãn** trên 150 câu lệnh của tập test, và báo cáo thẳng kết quả: nhãn 1 chủ yếu là khóa phòng xa (phần 2, mục 2.7).
- **Thực nghiệm có kiểm soát**: siêu tham số chỉ chọn trên validation, khóa tập test trong mã, mọi con số truy được về `run_id`, một lệnh chạy lại toàn bộ (phần 4, mục 4.3).

## 5.2. Kết quả trả lời các câu hỏi

Kết luận theo luật đã chốt trước khi chạy (phần 4, mục 4.4). Số liệu là của lần chạy chính thức: SS-GNN gồm `tune-ssgnn-16-75f279ea`, `main-ssgnn-s1-5bb645af`, `main-ssgnn-s2-dcf884cd`; các run khác ghi ở Bảng 4.2.

- **Q1, Tree-LSTM có giúp không:** chưa thấy khác biệt rõ.
  - SS-GNN đạt F1 câu lệnh 0,5166 ± 0,0344, B2 (`tune-b2-22-c0d5c451`, `main-b2-s1-5c195957`, `main-b2-s2-69b354c2`) đạt 0,5040 ± 0,0066.
  - Hiệu 0,0122 có khoảng [−0,0581; 0,0827], chứa 0.
  - Kết quả không ủng hộ vai trò của Tree-LSTM, trong khi Tree-LSTM làm mỗi epoch chậm gấp khoảng 3,6 lần.
- **Q2, ngữ cảnh đồ thị có giúp không:** có.
  - SS-GNN − B3 (`tune-b3-04-26a0cd62`, `main-b3-s1-87b61acb`, `main-b3-s2-6600f745`) là 0,0863, khoảng [0,0079; 0,1620].
  - Cận dưới sát 0.
- **Q3, có hơn luật không:** có.
  - SS-GNN − B0a (`b0a-data-v1`) là 0,3177, khoảng [0,2434; 0,3940].
  - SS-GNN − B0b (`b0b-data-v1`) là 0,3389, khoảng [0,2488; 0,4254].
- **Q4, so với Slither:** có, theo luật đã chốt.
  - SS-GNN − B1 (`slither-test`) là 0,4028, khoảng [0,3163; 0,4900].
  - Slither đo dạng "gọi rồi mới ghi trạng thái", không đo chỗ đặt khóa. Theo nhãn chấm tay, B1 có F1 cao nhất (0,2609).
- **Q5, ảnh hưởng của nhiễu nhãn:** rất lớn.
  - Trên 150 câu lệnh của D-07, F1 của SS-GNN là 0,6239 ± 0,0775 theo nhãn tự động và 0,0803 ± 0,0099 theo nhãn chấm tay, vì nhãn chấm tay chỉ có 4 câu lệnh nhãn 1.
  - Phân tích lỗi E-05 xếp 25/30 cảnh báo nhầm và 24/30 bỏ sót của SS-GNN vào nhóm "thiếu ngữ cảnh ngoài hàm" (`implement/docs/reports/error-analysis.md`).
- **Kịch bản RQ3 (X-01), attention theo loại câu lệnh có hơn GNN phổ biến không:** chưa thấy khác biệt rõ.
  - Trên test, GCN, GGNN, GAT, GATv2 đạt F1 câu lệnh 0,4983, 0,5165, 0,5052, 0,4861 (3 seed, lưới thu gọn); B2 đạt 0,5040, SS-GNN 0,5166.
  - Cả 8 hiệu B2 − rq3-\* và SS-GNN − rq3-\* có khoảng 95% chứa 0 (`implement/results/x01/bootstrap.json`).

Tóm lại, SS-GNN do nhóm hiện thực tìm lại chỗ lập trình viên đặt khóa tốt hơn rõ so với luật và Slither, và phần học trên đồ thị có giúp. Nhưng thí nghiệm chưa cho thấy Tree-LSTM giúp ích, cũng chưa cho thấy attention theo loại câu lệnh hơn các GNN phổ biến (X-01). Phần lớn lỗi còn lại cần thông tin nằm ngoài thân hàm.

## 5.3. Hạn chế chính và hướng tiếp

- **Nhãn đo chỗ đặt khóa, không đo lỗ hổng đã xác nhận.** Hướng tiếp: kiểm tra nhãn bởi chuyên gia, và báo thêm chỉ số trên nhãn đã kiểm tra.
- **Mô hình chỉ thấy thân hàm.** Hướng tiếp: thêm cạnh phụ thuộc dữ liệu (việc mở rộng X-05), phân tích liên thủ tục.
- **Chỉ có reentrancy.** Hướng tiếp: thêm một loại SBP hoặc loại lỗ hổng thứ hai.
- **Huấn luyện trên GPU không tất định.** 5 lần chạy lại cùng cấu hình cho F1 validation 0,5855–0,6134; lần tái lập trên bản clone sạch nằm trong dung sai đo được nhưng không trùng từng chữ số (báo cáo việc I-04). Muốn trùng khớp phải huấn luyện trên CPU hoặc bật thuật toán tất định (báo cáo việc E-04, mục 6).
- **Mô hình còn khác bài báo ở vài điểm.** Đã đối chiếu với toàn văn; chỗ còn khác (không có cạnh def-use, không dùng InferCode, tự chọn số lớp và lr) ghi ở sổ căn cứ mục 14. Hướng tiếp: cạnh def-use (ý trên) và embedding tiền huấn luyện thay cho embedding học từ đầu.
