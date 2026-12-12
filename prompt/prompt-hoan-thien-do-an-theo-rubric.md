# Hoàn thiện đồ án LTAT_CK61 theo rubric 1–3–5–1

> Prompt này viết cho đợt hoàn thiện đồ án theo rubric, khi `main` ở `6fa5b10`; nay giữ làm lịch sử. Một số tệp nó nhắc tới đã đổi: kế hoạch nay là `plan/ke-hoach-du-an.md` (mục 6), hiện trạng mới nhất ở `plan/ban-giao-tam-dung.md`.

Bạn là Claude Code, chạy với effort max tại thư mục gốc của repo `LTAT_CK61`. Hãy trực tiếp đọc, sửa và kiểm chứng toàn bộ đồ án phát hiện reentrancy ở mức câu lệnh. Theo một mẫu từ dữ liệu qua đồ thị, mô hình, đánh giá và demo, rồi lần ngược từ mỗi khẳng định trên slide về mã, nguồn hoặc kết quả thật. Dùng thời gian suy luận để tìm và sửa nguyên nhân gốc, kiểm tra các đường chạy chính và xử lý các điểm mâu thuẫn giữa code, cấu hình, test, báo cáo và tài liệu bàn giao. Tiếp tục thực thi sau khi tìm ra vấn đề.

Mục tiêu bàn giao là một repo chạy được theo hướng dẫn, có thí nghiệm đủ căn cứ, demo có phương án dự phòng và bộ tài liệu nhóm có thể dùng để trình bày, phản biện. Phạm vi thực nghiệm là phát hiện phòng vệ trên `data-v1` hoặc bộ dữ liệu đánh giá đã được cấp quyền, với phân tích tĩnh và demo ngoại tuyến. Kiểm chứng dữ liệu và nhãn đã có, dùng đồ thị tổng hợp hoặc mã Solidity lành tính cho ca kiểm thử mới.

## 1. Xác định hiện trạng và áp dụng đúng chế độ

1. Đọc `CLAUDE.md`, `AGENTS.md`, `docs/Project.md`, mục C của `plan/ke-hoach-trien-khai-nhom-3-nguoi.md`, `plan/trang-thai-cong-viec.md` và `plan/ban-giao-tam-dung.md`. Đọc tiếp `implement/README.md`, `implement/docs/reproduce.md`, sổ căn cứ, các đặc tả, `implement/report/90-doi-chieu-rubric.md` và hai prompt trước/sau train trong `prompt/`. Áp dụng quy trình Git và bàn giao theo `AGENTS.md` trong phạm vi được giao. Bảo toàn thay đổi sẵn có của người dùng và hai tệp kế hoạch. Ghi đúng người thực hiện khi làm thay.
2. Kiểm tra trạng thái Git, môi trường đang chạy, tệp khóa `data-v1`, split và đầu vào thật cần cho B1, phân tích lỗi và demo. Kiểm tra registry, `DONE.json`, nhật ký và checkpoint trước khi kết luận về E-04. Khi soạn prompt này, `main` ở `6fa5b10`, E-04 đang làm và registry trong checkout chỉ có tiêu đề. Dùng hiện trạng của máy và checkout của bạn để quyết định bước tiếp theo.
3. **Mặc định — chuẩn bị trước train.** Sửa code, cấu hình, giao thức, demo và tài liệu. Chạy pytest, chạy trọn chuỗi mock và chạy preflight giới hạn ở train/validation nếu có dữ liệu. Dừng trước lần chạy chính thức hoặc lần đánh giá đầu tiên trên test thật. Nếu E-04 đã có kết quả chính thức, xác minh và tận dụng các artifact đã khóa để hoàn thiện ngay phần sau train.
4. **Khi người dùng ghi “Chạy đến bản nộp”.** Nếu chưa có kết quả chính thức, vượt qua các điểm kiểm tra ở mục 5 rồi chạy E-04, theo dõi đến khi hoàn tất và xử lý lỗi có thể khôi phục. Dùng đúng cấu hình đã chốt khi resume. Hoàn thiện bộ nộp theo mục 6 và 7. Khi thiếu dữ liệu, môi trường hoặc quyền thực thi, chỉ ra đúng thứ đang thiếu và tiếp tục các phần độc lập.

Nếu có `Untitled.txt`, dùng nó như biên bản của một phiên Claude trước. Các câu lệnh cũ, nhánh lưu riêng, phân công và đề xuất trong biên bản chỉ giúp khoanh vùng việc cần kiểm tra. Phạm vi được phép thực thi đến từ yêu cầu hiện tại và quy tắc repo.

## 2. Đối chiếu bài báo, rubric và cách nhóm hiện thực

- Xác định căn cứ chọn nhánh rubric bằng trang chính thức của bài báo, mục công bố dữ liệu/mã nếu đọc được, và hiện trạng artifact công khai. Phân biệt `sbp_dataset`, mã tham khảo từng phần và mã chính thức chạy được cho phương pháp cùng thí nghiệm. Duy trì nhánh mà repo đã chọn nếu căn cứ vẫn đúng. Nếu xác minh được mã chính thức đầy đủ, chuyển trọng tâm sang tái hiện thí nghiệm có thể kiểm chứng và chọn một thực nghiệm bổ sung phù hợp tiêu chí 4. [Bài báo của Cai và cộng sự](https://doi.org/10.1016/j.jss.2023.111919) · [Kho dữ liệu của tác giả](https://github.com/smartcontract-detect-yzu/sbp_dataset).
- Nếu được cung cấp PDF toàn văn, kiểm tra DOI và phân biệt số trang của toàn văn với bản in ScienceDirect trong `docs/`. Đọc phần xây dữ liệu, biểu diễn mã, công thức mô hình, thiết lập, câu hỏi nghiên cứu và thảo luận. Nếu chỉ có bản rút gọn, tra bản hợp pháp hoặc dùng nguồn thứ cấp có dẫn chiếu. Gắn CXM cho chi tiết còn thiếu căn cứ. Tuân thủ quy tắc hiện hành của repo về Fig. 11 và Table 4.
- Rà lại từng điểm trong biên bản cũ về GCN có attention theo loại câu lệnh, đầu ra cú pháp/ngữ nghĩa của bộ phân loại, hướng và loại cạnh, nút ảo, embedding, thiết lập huấn luyện và RQ3. Ghi phần đã khớp, phần khác và tác động của khác biệt vào `implement/docs/evidence-log.md` cùng đặc tả liên quan. Dùng TL kèm trang/mục/phương trình đã đọc trực tiếp, NTC kèm nguồn, ĐX cho quyết định của nhóm và CXM cho phần chưa xác minh. Nguồn thứ cấp có thể giúp định vị chi tiết sau đây. [Khảo sát về biểu diễn cây cho phát hiện lỗ hổng hợp đồng thông minh](https://www.mdpi.com/2078-2489/17/10/1013).
- Viết lại những phát biểu lỗi thời trong báo cáo, slide và ngân hàng phản biện. Trình bày rõ bối cảnh, vai trò của phát hiện ở mức câu lệnh, hai thách thức của bài báo, đầu vào/đầu ra và đóng góp trong phạm vi reentrancy. Giải thích bằng một ví dụ xuyên suốt về nhãn theo SBP, cây AST trong nút CFG, vector Tree-LSTM ở gốc, truyền thông điệp và dự đoán theo câu lệnh. Sơ đồ phải truy ngược được về dữ liệu minh họa hoặc đúng luồng thực thi.

## 3. Sửa đường chạy từ dữ liệu tới demo

### Dữ liệu, đồ thị và tensor

- Tái sử dụng `data-v1`. Đối chiếu manifest và hash, lọc trùng/chia nhóm, sự nhất quán giữa đồ thị với nhãn, span AST với dòng/cột, nhãn của các nút được tính loss và metric. Rà đường đi qua các phiên bản solc được README hỗ trợ, trường hợp Unicode/CRLF và JSONL cũ. Kiểm tra cache theo phiên bản biểu diễn, thứ tự và kích thước tensor khi ghép batch. Mọi thống kê học được, từ vựng và quy tắc phụ thuộc dữ liệu phải được xây từ train.
- Rà các trường có sẵn trong `graph-v1` và `features/tensorize.py` để xác định loại câu lệnh và các thông tin mô hình dùng được cả khi demo. Đặc trưng đầu vào phải có từ mã hoặc đồ thị ở thời điểm suy luận. Nếu thêm nút cấu trúc ở bước tensor hóa, xác định kiểu, hướng cạnh, ánh xạ node ID, mask loss/metric và quy tắc xuất span. Giữ định dạng `graph-v1` khi có thể. Nếu thực sự đổi schema, tăng phiên bản, cập nhật mọi nơi đọc/ghi và xác minh dữ liệu cũ. Giữ phiên bản dữ liệu đã khóa để đối chiếu.

### Kiến trúc, huấn luyện và checkpoint

- Đối chiếu `models/ssgnn.py` và giao thức P-04 với các chi tiết đã xác minh. Nếu căn cứ phù hợp, hiện thực đường mô hình theo mô tả đã xác minh, ưu tiên Tree-LSTM → tích chập đồ thị với attention theo loại câu lệnh → phân loại từ biểu diễn cú pháp và ngữ nghĩa. Diễn giải chính xác hướng cạnh, cách chuẩn hóa attention, công thức ghép và hành vi của nút không có hàng xóm trước khi chọn cách cài. Ghi chính xác phần còn khác bài báo, chẳng hạn dữ liệu, đặc trưng cấu trúc hoặc embedding. Với công thức mơ hồ, chọn triển khai có căn cứ và ghi ĐX/CXM; kiểm tra được lựa chọn bằng test nhỏ.
- Giữ đường nạp và định danh cấu hình GGNN cũ để tái lập khi cần. Định danh kiến trúc và phiên bản ở config, checkpoint, pipeline và registry. Đồng bộ train, predict, demo và lệnh tái lập. Với B2/B3, kiểm tra rằng mỗi đối chứng bỏ đúng thành phần theo đặc tả và các điều kiện còn lại đủ tương đồng để biện luận.
- Kiểm tra seed, optimizer, lịch học, chọn checkpoint/ngưỡng bằng validation, lưu/nạp và resume. Kiểm tra numerical sanity bằng forward/backward, mask, loss hữu hạn, học thuộc mẫu nhỏ và dự đoán sau nạp lại. Đo lại preflight trên máy đích nếu kiến trúc, batch hoặc thiết bị đổi. Dùng cấu hình bài báo làm căn cứ thiết kế khi đối chiếu được khác biệt về dữ liệu và tài nguyên, rồi chốt bằng validation.

### Demo phát hiện

- Kiểm thử entry point `python -m sbpvd.demo` và các mẫu đã có theo `implement/docs/demo-guide.md`. So khớp kết quả text/JSON/HTML về hợp đồng, hàm, dòng/cột, điểm và ngưỡng. Kiểm tra trường hợp không có cảnh báo, lỗi biên dịch, đầu vào không được hỗ trợ và checkpoint không tương thích. Demo dùng tệp nguồn cục bộ và chỉ hiển thị kết quả phân tích tĩnh.
- Trước train, ghi rõ checkpoint dùng để kiểm tra kỹ thuật. Sau train, dùng checkpoint final đã xác minh từ registry, lưu bản ghi đầu ra và hình demo từ lần chạy thật để làm phương án dự phòng khi trình bày. Giải thích một cảnh báo và một hạn chế có thể quan sát. Diễn giải điểm theo nhãn và ngưỡng mà mô hình học.

## 4. Chốt thực nghiệm cho tiêu chí 3 và 4

- Dùng giao thức E-04 làm lõi. Chạy SS-GNN, B2, B3 và các đối chứng B0/B1 theo kế hoạch. Rà cách tính P/R/F1/PR-AUC, cách gộp lên cấp hợp đồng, tập ứng viên và phạm vi Slither xử lý được. Chỉ so trực tiếp trên cùng đơn vị đo và cùng phạm vi mẫu. Báo số seed, độ biến động và quy mô mẫu theo giao thức. Dùng E-01 để tính chỉ số.
- Khóa kế hoạch cho **một** kịch bản có giá trị điểm cộng. Với nhánh hiện tại, ưu tiên kịch bản so sánh các GNN của bài báo trong phạm vi reentrancy. Kiểm tra vai trò GGNN, GCN, GAT, GATv2 và biểu diễn đầu vào của từng đối chứng ở nguồn trước khi dùng B2 làm khung. Xác định phép so nào đổi riêng backbone, phép nào đổi cả biểu diễn. Với nhánh có mã chính thức, chọn một kịch bản, bộ dữ liệu đánh giá mới hoặc một cải tiến có thể kiểm chứng. Chỉ bổ sung phép đo phục vụ kết luận của kịch bản đã chọn.
- Rà điều kiện của X-01 trong kế hoạch trước khi chạy. Nếu chưa đủ, hoàn thiện phần chuẩn bị được phép và ghi rõ điều kiện còn thiếu. Chuẩn bị được cấu hình hoặc chạy mock là minh chứng sẵn sàng. Chỉ ghi kịch bản đã thực nghiệm khi có kết quả thật và truy được về registry. Ghi chính xác phạm vi nếu đây là một phiên bản điều chỉnh của kịch bản gốc.
- Chốt trước danh sách phương pháp, cấu hình được phép, seed, tiêu chí chọn ngưỡng, split và chỉ số. Nếu thêm kịch bản cần sửa runner, cập nhật đồng bộ định danh run, registry, tạo bảng, `--verify` và `--reproduce`. Giữ khóa chỉ cho cấu hình final đã chọn trên validation vào test thật, mỗi cặp phương pháp/seed chạy một lần. Khi đã có kết quả test chính thức, dùng lại artifact của run đó để tính các phân tích đã định trước và giữ nguyên lịch sử. Xử lý thay đổi giao thức trên train/validation hoặc theo một giao thức độc lập đã được chốt.
- Mỗi kết luận phải trỏ được từ bảng hoặc hình về run ID, config, commit, hash dữ liệu/từ vựng, checkpoint, dự đoán và metric. So sánh với số bài báo chỉ khi đo cùng đối tượng, nhãn, đơn vị và thiết lập. Với các sai khác quan sát được trong bài báo, đối chiếu lại bảng/công thức và ghi đúng mức độ chắc chắn.

## 5. Kiểm chứng trước khi chạy chính thức

1. Chạy `python -m pytest` từ `implement/` bằng đúng môi trường của dự án. Ghi lệnh, kết quả và lý do từng nhóm test bị skip. Thêm test hồi quy tập trung vào hành vi đã sửa. Kiểm tra cả trường hợp dữ liệu cũ, checkpoint nạp lại, resume và khóa test từ entry point thật.
2. Chạy trọn chuỗi mock vào thư mục riêng, gồm tune, chọn final, ghi registry, verify, dựng bảng, tạo đầu ra demo và chuẩn bị phân tích lỗi. Ví dụ từ `implement/` với cú pháp hiện hành:

   ```text
   python -m sbpvd.scripts.run_full --mock --grid smoke --device cpu
   ```

3. Kiểm tra `data-v1` và chạy `-Check` trên Windows hoặc `--check` trên Linux tại máy sẽ huấn luyện. Xác minh preflight chỉ fit và dự đoán trên train/validation; việc đọc byte để đối chiếu hash của split là kiểm tra tính toàn vẹn. Kiểm tra checkpoint nạp lại, metric hợp lệ, đầu vào cần cho B1 và các phần bàn giao, dung lượng và thời gian đo trên máy hiện tại.
4. Đối chiếu đường dẫn, config và lệnh giữa README, wrapper, `reproduce.md`, prompt sau train và mã. Ghi commit, trạng thái dữ liệu, thiết bị, lưới đã chọn và lệnh chính thức tương ứng. Kết luận riêng cho preflight, tiêu chí rubric và tình trạng sẵn sàng nộp. Khi chưa đạt, chỉ ra kiểm tra nào thất bại và xử lý phần có thể trước khi chạy tiếp.

## 6. Kiểm chứng và biện luận sau khi có kết quả chính thức

- Dùng `prompt/prompt-sau-train.md` cho trình tự bàn giao và đối chiếu lại với giao thức hiện hành. Kiểm tra `DONE.json`, chạy `run_full --verify`, truy bảng về registry và tái lập ít nhất một run chính trên bản clone sạch theo I-04. So sai lệch theo dung sai có căn cứ và ghi môi trường. Giữ kết quả thô, nhật ký và cấu hình final để tiếp tục đúng run nếu bị ngắt.
- Hoàn thành E-05 từ dự đoán đã khóa. Kiểm tra FP/FN, đối chiếu với tập nhãn đã rà, ghi nguyên nhân, công bố phần thiếu ngữ cảnh và phạm vi kiểm tra được. Ghi đúng ai hoặc tác tử nào chấm nhãn. Nêu rằng nhãn neutral nghĩa là mẫu được gán nhãn trung tính theo quy trình, và nhãn dương phản ánh quy tắc gán nhãn. Mô tả giới hạn khi diễn giải chúng thành xác nhận an toàn hoặc lỗ hổng thực tế.
- Viết ưu và nhược điểm dựa trên kết quả. Trả lời phần nào của kiến trúc giúp, ở mức đo nào và trong phạm vi mẫu nào. Nếu kết quả hòa, biến động lớn hoặc kém hơn đối chứng, ghi đúng kết quả và bàn về nhiễu nhãn, giả định đồ thị, chi phí tính toán, vùng solc và khả năng khái quát. Xây lại các bảng/hình từ pipeline và giữ phần kết luận đồng nhất ở mọi tài liệu.

## 7. Hoàn thiện bộ nộp và bàn giao

| Tiêu chí | Minh chứng cần có khi bàn giao |
| --- | --- |
| **TC1 · 1 điểm · Bối cảnh và thuyết trình** | Báo cáo bối cảnh, slide theo mạch bài toán → phương pháp → kết quả → giới hạn, lời nói và điểm chuyển phần, ngân hàng phản biện có người trả lời chính. Chuẩn bị kịch bản diễn tập bao gồm demo và đầu ra dự phòng. Ghi buổi diễn tập đã làm khi nhóm thực sự thực hiện. |
| **TC2 · 3 điểm · Hiểu phương pháp và kỹ thuật** | Giải thích trọn đường đi từ cách xây nhãn SBP và đồ thị AST/CFG đến Tree-LSTM, GNN và dự đoán. Chỉ ra cách nhóm hiện thực, điểm khác với bài báo và ảnh hưởng tới cách đọc kết quả. Mỗi sơ đồ, ví dụ và khẳng định quan trọng có nguồn kiểm được. |
| **TC3 · 5 điểm · Hiện thực, demo và biện luận** | Mã chạy qua các entry point, demo từ checkpoint final, thí nghiệm theo nhánh rubric, phân tích ưu/nhược điểm và lỗi dựa trên kết quả thật, cùng lệnh tái lập đã kiểm tra. |
| **TC4 · 1 điểm · Điểm cộng xuất sắc** | Bảng hoặc hình có run ID và nhận xét từ một kịch bản đủ điều kiện ở mục 4. Ghi mức độ bám sát kịch bản gốc hoặc đóng góp bổ sung theo nhánh rubric phù hợp. |

1. Cập nhật `implement/report/90-doi-chieu-rubric.md` với liên kết minh chứng đến tệp, bảng, hình hoặc run cụ thể. Dùng `python -m sbpvd.scripts.build_report` để sinh báo cáo tổng và lệnh kiểm tra đồng bộ. Ghép và xuất bộ slide theo công cụ repo. Nếu có môi trường xuất PDF, mở bản xuất kiểm tra tiếng Việt, hình, tràn bảng và ngắt trang. Với tài liệu chờ kết quả, ghi đúng mục nào đang chờ và dữ liệu cần điền.
2. Gom thành một hướng dẫn nộp và demo lấy đường dẫn thực từ repo. Kiểm tra cả bản clone sạch theo phần tương ứng của kế hoạch. Giữ dữ liệu, PDF toàn văn dùng riêng, checkpoint, mã hợp đồng bên thứ ba, kết quả thô và thông tin riêng tư ngoài Git theo quy định repo. Xác định artifact tổng hợp nào có thể đưa vào bộ nộp.
3. Đối chiếu từng tiêu chí hoàn thành ở mục C của kế hoạch trước khi đóng việc. Dùng quy trình tự kiểm tra, báo cáo kỹ thuật, tóm tắt nhóm, trạng thái, Git và bàn giao trong `AGENTS.md`. Ghi đúng mức xác minh với các phần cần người thật, đặc biệt là diễn tập. Cập nhật prompt/handoff cũ khi thay đổi lệnh hoặc giao thức làm chúng sai.
4. Kết thúc bằng bảng **tiêu chí → bằng chứng → tình trạng**, kèm các thay đổi chính, kết quả kiểm tra và đúng một lệnh chạy tiếp nếu còn phần thực thi. Nêu rõ điều còn thiếu, quyết định nhóm cần biết và ai làm tiếp theo bảng trạng thái. Kết luận hoàn tất khi bằng chứng đã có và đủ điều kiện bàn giao.
