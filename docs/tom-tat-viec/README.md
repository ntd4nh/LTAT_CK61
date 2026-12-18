# Tóm tắt công việc cho nhóm

Mỗi việc làm xong có một bản tóm tắt ngắn ở đây, viết bằng lời thường, để cả nhóm biết đang làm gì mà không cần đọc báo cáo kỹ thuật.

- Báo cáo kỹ thuật đầy đủ, kèm kết quả tự kiểm tra, nằm ở `plan/bao-cao-viec/`.
- Trạng thái của mọi việc nằm ở [plan/trang-thai-cong-viec.md](../../plan/trang-thai-cong-viec.md).

AI agent tự tạo tệp tóm tắt và thêm dòng vào bảng dưới theo [AGENTS.md](../../AGENTS.md), mục 2 và 5b. Dòng mới nhất ở dưới cùng.

| # | Mã | Việc | Người làm | Trạng thái | Nhờ việc này nhóm có thêm |
| --- | --- | --- | --- | --- | --- |
| 1 | [P-05](P-05.md) | Khung repo và môi trường | C – Danh | ✅ Xong | Môi trường chung cho cả nhóm: cài theo README là biên dịch được Solidity và chạy được test |
| 2 | [P-04](P-04.md) | Đặc tả mô hình và cách làm thí nghiệm | C – Danh | ✅ Xong | Cả nhóm có chung một bản mô tả mô hình, các phương pháp so sánh và cách chấm điểm; đồ thị cần thêm `call_kind` và `writes_state` |
| 3 | [P-03](P-03.md) | Đặc tả đồ thị mã | C – Danh (làm hộ B – Trường) | ✅ Xong | Định dạng đồ thị chung cho cả nhóm, kèm 16 hợp đồng mẫu có đáp án để kiểm tra mã dựng đồ thị |
| 4 | [P-02](P-02.md) | Đặc tả SBP và luật gán nhãn | A – Nhi | ✅ Xong | Luật chung để nhận, gỡ khóa chống gọi lại và gán nhãn câu lệnh, kèm 17 hợp đồng mẫu có đáp án nhãn |
| 5 | [P-01](P-01.md) | Sổ căn cứ, căn cứ chọn nhánh rubric | A – Nhi | ✅ Xong | Một chỗ duy nhất để tra điều gì có trong bài báo (kèm trang) và điều gì nhóm tự đặt; lập luận chọn nhánh rubric "không có mã" |
| 6 | [S-01](S-01.md) | Schema `sample-v1` và bộ kiểm tra | A – Nhi | ✅ Xong | Định dạng mẫu dữ liệu chung giữa phần dữ liệu và phần đồ thị, kèm lệnh kiểm tra chỉ ra đúng trường sai |
| 7 | [D-01](D-01.md) | Thu thập hợp đồng, lập manifest, khảo sát đủ dữ liệu chưa | A – Nhi | ✅ Xong | 111.047 tệp hợp đồng thật từ 2 nguồn, có sổ ghi mã băm; khảo sát cho thấy đủ dữ liệu để đi tiếp |
| 8 | [S-02](S-02.md) | Schema `graph-v1`, bộ kiểm tra, ≥200 đồ thị giả cho C | B – Trường | ✅ Xong | Định dạng đồ thị chung giữa phần đồ thị và phần mô hình, lệnh kiểm tra chỉ ra đúng chỗ sai, và 200 đồ thị giả để Danh viết mô hình ngay |
| 9 | [G-01](G-01.md) | Đọc AST, chuẩn hóa giữa các phiên bản solc, đổi vị trí byte sang dòng–cột | B – Trường | ✅ Xong | Một cách chung để đọc AST của mọi bản solc 0.4–0.8 và chỉ đúng dòng–cột của câu lệnh, kể cả khi có tiếng Việt, emoji, CRLF |
| 10 | [G-02](G-02.md) | Tách nút câu lệnh và cây AST con; hàm `enclosing_statement` | B – Trường | ✅ Xong | Phần nút của đồ thị (câu lệnh kèm cây cú pháp đã bỏ tên tự đặt), và hàm cho Nhi biết lời gọi ra ngoài thuộc câu lệnh nào để gán nhãn |
| 11 | [G-03](G-03.md) | Dựng CFG cấp câu lệnh | B – Trường | ✅ Xong | Phần cạnh của đồ thị (câu lệnh nào chạy sau câu lệnh nào); từ hợp đồng ra được đồ thị `graph-v1` hoàn chỉnh, đã so với Slither |
| 12 | [D-02](D-02.md) | Biên dịch hàng loạt nhiều phiên bản solc, hàm `compile_file()` dùng chung | A – Nhi | ✅ Xong | Một hàm biên dịch chung tự chọn đúng bản solc, và 97,3% trong 111 nghìn tệp hợp đồng đã có AST sẵn trong cache; tệp lỗi nào cũng ghi lý do |
| 13 | [R-04](R-04.md) | Báo cáo phần bối cảnh bài toán | A – Nhi | ✅ Xong (slide bổ sung sau) | Phần 1 của báo cáo: vì sao reentrancy nguy hiểm, hai thách thức của bài báo, và bài toán phân loại nút có ví dụ thật; mọi câu về bài báo có số trang |
| 14 | [D-03](D-03.md) | Nhận diện SBP trên AST (R1a, R1b) | A – Nhi | ✅ Xong | Danh sách 15.640 hàm có khóa chống reentrancy trên corpus thật, kèm vị trí khóa để D-04 gỡ ra; kiểm tra tay 30/30 hàm nhận đúng |
| 15 | [D-04](D-04.md) | Gỡ SBP, biên dịch lại, so AST trước và sau | A – Nhi | ✅ Xong | 4.673 tệp đã gỡ khóa chống reentrancy (15.640 hàm), tất cả biên dịch được và chỉ khác đúng phần đã xóa; nguồn mẫu nhãn dương cho D-05 |
| 16 | [D-05](D-05.md) | Gán nhãn câu lệnh, xuất `samples` | A – Nhi | ✅ Xong | Tập mẫu có nhãn đầu tiên: 1,1 triệu hàm, 9.150 hàm mang 16.807 câu lệnh nhãn 1, tất cả qua bộ kiểm tra; đầu vào cho G-04 và D-06 |
| 17 | [S-03](S-03.md) | Schema `prediction-v1` và `metrics-v1` | C – Danh | ✅ Xong | Định dạng chung cho tệp dự đoán và tệp chỉ số, kèm bộ kiểm tra và dự đoán giả để chạy thử bộ tính chỉ số |
| 18 | [G-05](G-05.md) | Từ vựng và chuyển đồ thị sang tensor PyG | C – Danh | ✅ Xong | Đồ thị đổi được sang dạng số cho mô hình; từ vựng chỉ xây từ tập train |
| 19 | [M-01](M-01.md) | Child-sum Tree-LSTM xử lý theo tầng | C – Danh | ✅ Xong | Phần đọc cú pháp của mô hình, khớp bản đệ quy độc lập trên 120 cây |
| 20 | [M-02](M-02.md) | SS-GNN và hai biến thể so sánh B2, B3 | C – Danh | ✅ Xong | Mô hình hoàn chỉnh của đề tài, kèm hai biến thể để chứng minh từng khối có ích |
| 21 | [D-10](D-10.md) | Kiểm kê và đối chiếu bộ dữ liệu của tác giả | A – Nhi | ✅ Xong | Biết dữ liệu nhóm giống và khác bài báo ở đâu: trùng 96,4% hàm có khóa, 99,4% câu lệnh lời gọi; khác chỗ đặt nhãn (modifier so với câu lệnh) |
| 22 | [M-03](M-03.md) | Huấn luyện, lưu và nạp checkpoint | C – Danh | ✅ Xong | Huấn luyện được mô hình, tự chọn ngưỡng trên validation và lưu thành checkpoint dùng lại được; dữ liệu test bị chặn khỏi huấn luyện |
| 23 | [M-04](M-04.md) | Xuất dự đoán | C – Danh | ✅ Xong | Từ checkpoint ra tệp dự đoán `prediction-v1` đã qua bộ kiểm tra, chạy lại ra đúng từng byte; đầu vào cho bộ tính chỉ số và demo |
| 24 | [E-01](E-01.md) | Bộ tính Precision, Recall, F1, PR-AUC | B – Trường | ✅ Xong | Một bộ chấm điểm chung cho mô hình và mọi baseline, ở mức câu lệnh, tập ứng viên và hợp đồng; tệp sai định dạng bị chặn ngay |
| 25 | [G-04](G-04.md) | Xuất đồ thị cho toàn bộ dữ liệu, gắn nhãn | B – Trường | ✅ Xong | 1,1 triệu đồ thị có nhãn câu lệnh, đã kiểm tra đủ định dạng và đủ 16.807 nhãn 1; đầu vào cho chia tập, huấn luyện và các baseline |
| 26 | [I-01](I-01.md) | Chạy thông cả chuỗi trên dữ liệu giả | B – Trường (làm thay C – Danh) | ✅ Xong | Một lệnh kiểm tra cả chuỗi đồ thị → mô hình → dự đoán → chỉ số; có checkpoint mock cho demo |
| 27 | [D-06](D-06.md) | Lọc trùng, chia train/val/test theo nhóm, gắn tag `data-v1` | B – Trường (làm thay C – Danh) | ✅ Xong | Bộ dữ liệu cố định `data-v1` chia theo nhóm không rò rỉ giữa các tập, kèm tệp khóa sha256 để máy khác kiểm tra trước khi huấn luyện |
| 28 | [E-02](E-02.md) | Baseline B0 bằng luật (không học máy) | B – Trường (làm thay A – Nhi) | ✅ Xong | Mốc so sánh không cần huấn luyện cho bảng kết quả chính, đã chạy được trên val thật và chấm bằng E-01 |
| 29 | [I-02](I-02.md) | Chạy thông cả chuỗi trên một ít dữ liệu thật | B – Trường (làm thay A – Nhi) | ✅ Xong | Chắc chắn các module ghép được trên hợp đồng thật và `data-v1` dựng lại được từ mã nguồn; có danh sách lỗi ghép nối đã xử lý |
| 30 | [E-03](E-03.md) | Baseline Slither | B – Trường | ✅ Xong | Dự đoán của Slither trên toàn bộ hợp đồng test, gắn đúng vào câu lệnh, sẵn cho bảng kết quả chính |
| 31 | [I-03](I-03.md) | Demo CLI và 5 tệp mẫu | B – Trường | ✅ Xong | Nhóm có lệnh demo từ tệp .sol ra câu lệnh nghi ngờ (text, JSON, HTML), 5 mẫu kèm đầu ra mong đợi và hướng dẫn chạy lại |
| 32 | [D-07](D-07.md) | Kiểm tra nhãn bằng tay lượt 1, tính kappa với lượt 2 | B – Trường (làm thay C – Danh) | ✅ Xong | Biết nhãn tự động đúng tới đâu: nhãn 0 gần như luôn đúng, còn nhãn 1 phần lớn là khóa phòng xa chứ không phải lỗ hổng thật; có nhãn đã kiểm tra cho 150 câu lệnh test |
| 33 | [D-09](D-09.md) | Chấm nhãn bằng tay lượt 2 (độc lập với lượt 1) | B – Trường | ✅ Xong | Có lượt chấm thứ hai độc lập để đo độ thống nhất, nên kết luận về chất lượng nhãn của D-07 có căn cứ |
| 34 | [D-08](D-08.md) | Thống kê dữ liệu, phân tích nhãn mâu thuẫn | B – Trường (làm thay A – Nhi) | ✅ Xong | Bảng thống kê data-v1 sinh lại được, khớp manifest, có mục hạn chế nhãn kèm số liệu (Slither cảnh báo 18,2% hàm neutral) |
| 35 | [R-01](R-01.md) | Báo cáo và slide phần dữ liệu SBP | B – Trường (làm thay A – Nhi) | ✅ Xong | Có phần 2 của báo cáo và slide kèm lời trình bày: cách xây dữ liệu từ SBP, ví dụ thật trước và sau khi gỡ khóa, kết quả data-v1, kiểm tra nhãn và 7 hạn chế có số liệu |
| 36 | [E-04](E-04.md) | Thực nghiệm chính: SS-GNN, B2, B3, B0, B1, ≥3 seed | Danh | ✅ Xong | Có bảng kết quả chính trên test đã kiểm lại với registry, và biết mức dao động của GPU khi huấn luyện lại (đo bằng 5 lần chạy lặp) |
| 37 | [E-05](E-05.md) | Phân tích cảnh báo nhầm và bỏ sót | Danh | ✅ Xong | Biết mô hình sai vì đâu: phần lớn lỗi do thông tin nằm ngoài thân hàm, và F1 theo nhãn chấm tay thấp hơn hẳn theo nhãn tự động |
| 38 | [R-03](R-03.md) | Báo cáo và slide phần mô hình và kết quả | Danh | ✅ Xong | Phần 4 của báo cáo và slide có bảng kết quả lấy tự động từ registry, câu trả lời Q1–Q5 và ưu nhược điểm gắn với số liệu |
| 39 | [I-04](I-04.md) | Lệnh chạy lại toàn bộ, hướng dẫn tái lập | Danh | ✅ Xong | Người ngoài nhóm chạy lại được kết quả theo hướng dẫn trên bản tải mới, và biết lần chạy lại trên GPU được phép lệch bao nhiêu |
| 40 | [R-02](R-02.md) | Báo cáo và slide phần đồ thị và demo | Danh | ✅ Xong | Phần 3 của báo cáo và slide: cách biến mã thành đồ thị, Slither, kịch bản demo có phương án dự phòng và tóm tắt phân tích lỗi |
| 41 | [X-06](X-06.md) | Giao diện web cho demo | Danh | ✅ Xong | Trang web chạy demo ngay trên máy, không cần Internet, cho cùng kết quả với lệnh demo; dùng để trình bày và quay video |
| 42 | [X-01](X-01.md) | So sánh 4 loại GNN | Danh | ✅ Xong | Có câu trả lời cho kịch bản RQ3 của bài báo: lớp attention theo loại câu lệnh chưa hơn rõ bốn GNN phổ biến trên dữ liệu của nhóm |
| 43 | [X-08](X-08.md) | Baseline SmartCheck (luật gần nhất) | Danh | ✅ Xong | Có đủ hai công cụ so sánh của RQ2 như bài báo: luật SmartCheck gần nhất không bắt được nhãn reentrancy của nhóm (F1 0,008 so với 0,517 của SS-GNN) |
| 44 | [X-05](X-05.md) | Thêm cạnh phụ thuộc dữ liệu | Danh | ✅ Xong | Có câu trả lời cho phần đồ thị còn thiếu so với bài báo: thêm cạnh def-use chưa làm F1 khác rõ (0,524 so với 0,517 của SS-GNN) |
| 45 | [X-04](X-04.md) | Thêm lỗi tràn số (SafeMath) | Danh | ✅ Xong | Có loại lỗ hổng thứ hai với dữ liệu và mô hình riêng: SS-GNN đạt F1 0,868, hơn rõ B2, B3 và luật; nhãn đo chỗ người viết dùng SafeMath, chỉ khoảng 1/3 nhãn 1 thật sự có thể tràn |
| 46 | [X-09](X-09.md) | Gộp ba mô hình SS-GNN | Danh | ✅ Xong | Biết cho ba mô hình bỏ phiếu có giúp không: F1 0,544 so với trung bình 0,517, nhưng chưa đủ rõ để nói là tốt hơn |
