# Phân công ban đầu (lịch sử)

Tệp này chỉ còn là **lịch sử**. Nhóm không còn chia vai: mọi việc từ dòng nhật ký #93 của [trang-thai-cong-viec.md](trang-thai-cong-viec.md) trở đi làm trên máy của Danh. Không dùng tệp này để chia việc hay chọn việc tiếp theo.

Lệnh `python -m sbpvd.scripts.build_report` đọc tệp này để sinh phụ lục đóng góp của báo cáo: cột "Người chính theo kế hoạch ban đầu" và cách đọc các dòng nhật ký cũ ghi theo vai (A, B, C).

## Thành viên

| Vai cũ | Họ tên | Trụ cột theo kế hoạch ban đầu |
| --- | --- | --- |
| A | Nhi | Xây dữ liệu dựa trên SBP |
| B | Trường | Đồ thị mã, demo, đánh giá |
| C | Danh | Mô hình SS-GNN, thực nghiệm |

## Mốc

| Từ dòng nhật ký | Ghi chú |
| --- | --- |
| 93 | Mọi việc làm trên máy của Danh, với AI agent hỗ trợ. Đợt hoàn thiện của Trường kết thúc ở dòng #92 (commit cuối `3d6fc4e`) |

## Người chính theo kế hoạch ban đầu

| Mã | Việc | Người chính | Loại |
| --- | --- | --- | --- |
| P-01 | Sổ căn cứ, căn cứ chọn nhánh rubric | A | cốt lõi |
| P-02 | Đặc tả cơ chế bảo vệ (SBP) và luật gán nhãn, ≥12 tệp `.sol` mẫu | A | cốt lõi |
| P-03 | Đặc tả đồ thị (nút, cạnh, cách chuẩn hóa token), ≥15 tệp `.sol` mẫu | B | cốt lõi |
| P-04 | Đặc tả mô hình và cách làm thí nghiệm | C | cốt lõi |
| P-05 | Khung repo và môi trường (làm đầu tiên) | C | cốt lõi |
| D-01 | Thu thập hợp đồng (ưu tiên `sbp_dataset`), lập manifest, khảo sát đủ dữ liệu chưa | A | cốt lõi |
| R-04 | Báo cáo và slide phần bối cảnh bài toán | A | cốt lõi |
| S-01 | Schema `sample-v1` và bộ kiểm tra | A | cốt lõi |
| G-01 | Đọc AST, chuẩn hóa giữa các phiên bản solc, đổi vị trí byte sang dòng–cột | B | cốt lõi |
| S-02 | Schema `graph-v1`, bộ kiểm tra, ≥200 đồ thị giả cho C | B | cốt lõi |
| M-01 | Child-sum Tree-LSTM xử lý theo tầng | C | cốt lõi |
| S-03 | Schema `prediction-v1` và `metrics-v1` | C | cốt lõi |
| D-02 | Biên dịch hàng loạt nhiều phiên bản solc, hàm `compile_file()` dùng chung | A | cốt lõi |
| E-01 | Bộ tính Precision, Recall, F1, PR-AUC | B | cốt lõi |
| G-02 | Tách nút câu lệnh và cây AST con; hàm `enclosing_statement` | B | cốt lõi |
| G-05 | Từ vựng và chuyển đồ thị sang tensor PyG | C | cốt lõi |
| D-03 | Tìm cơ chế khóa: modifier `nonReentrant` và khóa viết trong thân hàm | A | cốt lõi |
| G-03 | Dựng CFG cấp câu lệnh — việc khó nhất của nhóm | B | cốt lõi |
| M-02 | SS-GNN và hai biến thể so sánh B2, B3 | C | cốt lõi |
| M-03 | Huấn luyện, lưu và nạp checkpoint | C | cốt lõi |
| M-04 | Xuất dự đoán | C | cốt lõi |
| D-04 | Gỡ cơ chế khóa, biên dịch lại, so AST trước và sau | A | cốt lõi |
| D-05 | Gán nhãn câu lệnh, xuất `samples` | A | cốt lõi |
| I-01 | Chạy thông cả chuỗi trên dữ liệu giả | C | cốt lõi |
| D-10 | Kiểm kê và đối chiếu bộ dữ liệu của tác giả | A | cốt lõi |
| I-02 | Chạy thông cả chuỗi trên một ít dữ liệu thật | A | cốt lõi |
| G-04 | Xuất đồ thị cho toàn bộ dữ liệu, gắn nhãn | B | cốt lõi |
| D-06 | Lọc trùng, chia train/val/test theo nhóm, gắn tag `data-v1` | C | cốt lõi |
| E-02 | Baseline B0 bằng luật (không học máy) | A | cốt lõi |
| E-03 | Baseline Slither | B | cốt lõi |
| I-03 | Demo CLI và 5 tệp mẫu | B | cốt lõi |
| D-07 | Kiểm tra nhãn bằng tay lượt 1, tính kappa với lượt 2 | C | cốt lõi |
| D-08 | Thống kê dữ liệu, phân tích nhãn mâu thuẫn | A | cốt lõi |
| R-01 | Báo cáo và slide phần dữ liệu SBP | A | cốt lõi |
| D-09 | Chấm nhãn bằng tay lượt 2 (độc lập với lượt 1) | B | cốt lõi |
| E-04 | Thực nghiệm chính: SS-GNN, B2, B3, B0, B1, ≥3 seed | C | cốt lõi |
| E-05 | Phân tích cảnh báo nhầm và bỏ sót | B | cốt lõi |
| R-03 | Báo cáo và slide phần mô hình và kết quả | C | cốt lõi |
| R-05 | Biên tập báo cáo tổng, bảng đối chiếu rubric | A | cốt lõi |
| R-02 | Báo cáo và slide phần đồ thị và demo | B | cốt lõi |
| R-06 | Ghép slide, ngân hàng câu hỏi, diễn tập | B | cốt lõi |
| I-04 | Lệnh chạy lại toàn bộ, hướng dẫn tái lập | C | cốt lõi |
| X-02 | Tập kiểm thử có nhãn do người gán (SmartBugs-curated) | A | mở rộng |
| X-04 | Thêm lỗi tràn số (SafeMath) | A | mở rộng |
| X-06 | Giao diện web cho demo | A | mở rộng |
| X-03 | Thêm SBP checks-effects-interactions | B | mở rộng |
| X-07 | Thử cách gán nhãn và dựng đồ thị của tác giả (v_modifier) | B | mở rộng |
| X-01 | So sánh 4 loại GNN | C | mở rộng |
| X-05 | Thêm cạnh phụ thuộc dữ liệu | C | mở rộng |
