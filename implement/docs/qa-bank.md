# Ngân hàng câu hỏi phản biện (R-06)

> 36 câu hỏi, chia theo phần trình bày. Mỗi câu có ý trả lời và nguồn để mở ra khi bị hỏi sâu. Số liệu là của lần chạy chính thức `run_full` (lưới full, GPU), kèm `run_id` hoặc bảng nguồn. Chỉ nêu số có trong báo cáo; không ước đoán số khác.

**Quy ước khi trả lời**

- Mỗi ý nói rõ nguồn: theo bài báo (kèm trang), mã/dữ liệu của tác giả, hay nhóm đề xuất. Không trình bày ý của nhóm như ý của bài báo.
- Không mô tả Fig. 11 hay Table 4 của bài báo. Nhóm đã có toàn văn, nhưng quy tắc ở `AGENTS.md` mục 7 vẫn còn hiệu lực cho tới khi nhóm quyết định bỏ.
- Trang của bài báo: [TL-xx, trang N] là bản in 8 trang; [TLT-xx, trang N] là toàn văn (sổ căn cứ mục 13).
- Không biết thì nói không biết và nói cách nhóm sẽ kiểm tra.

| Phần | Câu hỏi |
| --- | --- |
| 1. Bối cảnh và bài toán | Q01–Q04 |
| 2. Xây dữ liệu dựa trên SBP | Q05–Q09 |
| 3. Đồ thị, demo, Slither, phân tích lỗi | Q10–Q15 |
| 4. Mô hình và thực nghiệm | Q16–Q22 |
| Chung | Q23–Q24 |
| 5. Nền tảng học máy (câu hỏi kiểu môn nhập môn AI) | Q25–Q32 |
| Việc mở rộng sau E-04 | Q33–Q36 |

## Phần 1. Bối cảnh và bài toán

### Q01. Một nguồn nói bài báo xét 7 loại lỗ hổng. Sao nhóm chỉ làm reentrancy?

- Bài báo nói phần lớn phương pháp học sâu trước đây chỉ đánh giá trên reentrancy [TL, trang 5].
- Toàn văn xác nhận bài báo xét 7 loại ở mức câu lệnh (Table 6), reentrancy là một trong số đó [TLT-20, trang 11].
- Nhóm tự làm toàn bộ pipeline, nên chọn phạm vi hẹp để làm kỹ, với hai dạng khóa R1a và R1b [ĐX].

**Nguồn:** báo cáo phần 1, mục 1.2.

### Q02. Repo BSP_SC chẳng phải là mã của tác giả sao? Sao nhóm theo nhánh "không có mã nguồn"?

- BSP_SC không có phần GNN trên CFG, thiếu module `sol_analyzer.*` nên không chạy được, không có README mô tả bài báo, không có giấy phép [NTC-06, NTC-14].
- Không tìm thấy mã SS-GNN ở đâu khác; thứ công khai là bộ dữ liệu `sbp_dataset` [NTC-02, NTC-09].
- Nhóm có xét bằng chứng ngược (một bài tổng hợp ghi "có mã") nhưng nó không chỉ ra repo nào [NTC-10].

**Nguồn:** báo cáo phần 1, mục 1.7.

### Q03. Phát hiện ở mức câu lệnh có thật sự cần không, hay cấp hợp đồng là đủ?

- Đây là lập luận của nhóm [ĐX].
- Cấp hợp đồng chỉ nói "có vấn đề"; người kiểm tra vẫn phải đọc từng hàm.
- Với reentrancy, chỗ cần sửa là một câu lệnh: lời gọi ra ngoài đứng trước lệnh ghi trạng thái.
- Kết quả mức câu lệnh kiểm chứng được: nhìn câu lệnh bị chỉ ra và xác nhận đúng hay sai.

**Nguồn:** báo cáo phần 1, mục 1.3.

### Q04. Làm sao biết nhóm hiểu đúng bài báo?

- Mỗi khẳng định về bài báo đều kèm trang và đoạn trích nguyên văn trong sổ căn cứ (`implement/docs/evidence-log.md`).
- Lúc đầu nhóm chỉ có bản in 8 trang; sau đó có toàn văn và đã đối chiếu lại: mô hình, dữ liệu, thiết lập, RQ3 [TLT-01 … TLT-25].
- Phần nhóm tự thiết kế ghi [ĐX]; mọi chỗ mã khác bài báo được liệt kê, kèm tác động, ở sổ căn cứ mục 14 (K1–K11).
- Phần còn chưa chắc ghi [CXM], ví dụ đơn vị của lô 1024 [CXM, K7].

**Nguồn:** sổ căn cứ mục 10 (danh sách CXM), 13 và 14.

## Phần 2. Xây dữ liệu dựa trên SBP

### Q05. Kiểm tra cho thấy chỉ 2/75 câu lệnh nhãn 1 khai thác được. Vậy dữ liệu còn dùng được không?

- Nhãn 1 nghĩa là "lập trình viên đã thấy câu lệnh này cần khóa", không phải "khai thác được". Phần lớn là khóa phòng xa (56/75 có lời gọi nhưng không khai thác được).
- Điều này không mâu thuẫn với bài báo: SBP phản ánh hiểu biết của lập trình viên về câu lệnh **có thể** bị tấn công [TL, trang 3].
- Nhóm báo cáo thêm chỉ số trên 150 câu lệnh đã kiểm tra, đặt cạnh chỉ số trên nhãn tự động (phần 4, Q5, Bảng 4.5).
  - Trên tập này, nhãn chấm tay chỉ có 4 câu lệnh nhãn 1.
  - F1 của SS-GNN là 0,6239 ± 0,0775 theo nhãn tự động, nhưng chỉ 0,0803 ± 0,0099 theo nhãn chấm tay. Số này tính trên ba run `tune-ssgnn-16-75f279ea`, `main-ssgnn-s1-5bb645af`, `main-ssgnn-s2-dcf884cd`.
- Vì vậy kết quả nên đọc là "tìm lại chỗ lập trình viên đã khóa", không phải "tìm lỗ hổng".

**Nguồn:** báo cáo phần 2, mục 2.7, 2.9; `implement/docs/reports/label-audit.md`.

### Q06. Tác giả đặt nhãn ở nút modifier. Sao nhóm đặt ở câu lệnh có lời gọi ra ngoài?

- Mục tiêu là chỉ ra câu lệnh nghi có lỗ hổng [TL, trang 4]; nút modifier không phải câu lệnh của thân hàm.
- Sau khi gỡ khóa, chỗ có thể bị gọi lại là lời gọi ra ngoài; đó là luật L1 [ĐX].
- Khi tác giả gán nhãn "low-level call" cho một câu lệnh lời gọi, 99,4% câu lệnh đó cũng là nhãn 1 của nhóm (D-10).
- Hệ quả: chỉ số của nhóm không so trực tiếp được với bài báo.

**Nguồn:** báo cáo phần 2, mục 2.5, 2.8; `implement/docs/reports/author-dataset.md`.

### Q07. Từ 1,1 triệu mẫu chỉ còn 130.520 hàm. Lọc trùng có quá tay không? Sao phải chia theo nhóm?

- Mã hợp đồng được sao chép rất nhiều; cùng một hàm thư viện xuất hiện ở hàng nghìn hợp đồng. 900.969 mẫu bị loại là hàm trùng.
- Nếu để trùng, cùng một hàm có thể nằm ở cả train lẫn test, và mô hình chỉ cần nhớ là đạt điểm cao.
- Chia theo nhóm hợp đồng gần trùng (MinHash, Jaccard ≥ 0,8) để test thật sự là mã chưa thấy [ĐX].

**Nguồn:** báo cáo phần 2, mục 2.6; `implement/docs/reports/split-report.md`.

### Q08. Nhãn được kiểm tra bởi AI, không phải người. Tin được đến đâu?

- Báo cáo ghi rõ người chấm là tác tử AI (ba phiên riêng: hai lượt chấm độc lập, một phiên phân xử).
- Lượt 1 được khóa bằng sha256 trước khi đọc lượt 2; κ = 0,922.
- κ chỉ đo độ đồng thuận giữa hai lượt của cùng một loại mô hình. Nó không thay được kiểm tra của chuyên gia; đây là hạn chế đã ghi.

**Nguồn:** báo cáo phần 2, mục 2.7 và hạn chế 7 ở mục 2.9.

### Q09. Hàm neutral có thể chứa lỗ hổng. Điều đó ảnh hưởng gì?

- Slither cảnh báo reentrancy ở 91/499 hàm neutral có lời gọi lấy từ train (18,2%), so với 58/199 hàm nhãn 1 (29,1%).
- Cảnh báo của Slither không phải xác nhận lỗ hổng, nhưng cho thấy nhóm neutral có lẫn hàm mang dạng reentrancy.
- Hệ quả: một số "cảnh báo nhầm" của mô hình có thể là đúng. Phân tích lỗi E-05 có mã `nhieu_nhan` để đếm trường hợp này.
- Trong 30 cảnh báo nhầm của SS-GNN (`tune-ssgnn-16-75f279ea`), 2 được xếp nhiễu nhãn, còn 25 là thiếu ngữ cảnh ngoài hàm (`implement/docs/reports/error-analysis.md` mục 2). Người phân loại là tác tử AI.

**Nguồn:** báo cáo phần 2, mục 2.9, hạn chế 2.

## Phần 3. Đồ thị, demo, Slither, phân tích lỗi

### Q10. Đồ thị không có modifier. Vậy mô hình không thấy `nonReentrant`?

- Đúng, và đó là chủ ý [ĐX]. Nhãn được đặt ở hàm **đã gỡ khóa**; nếu mô hình thấy khóa thì bài toán trở thành "có modifier khóa hay không", tầm thường.
- Đổi lại, khi dùng thật, hàm đã có khóa vẫn có thể bị báo. Demo d3 cho thấy điều này.
- Đây là hạn chế 1 trong phần 3.

**Nguồn:** báo cáo phần 3, mục 3.7.

### Q11. Làm sao biết bộ dựng đồ thị đúng?

- Có đáp án viết tay cho 16 hợp đồng mẫu, biên dịch bằng mọi phiên bản solc hợp lệ trong 6 bản: 485 câu lệnh đúng đoạn mã và dòng–cột.
- Test bắt được 23/23 kiểu lỗi cố ý cài vào mã.
- So với CFG của Slither trên 95 hàm: 82 hàm trùng hoàn toàn; 40 cạnh khác đều có giải thích.

**Nguồn:** báo cáo phần 3, mục 3.5, 3.6; `implement/docs/reports/cfg-crosscheck.md`.

### Q12. Dữ liệu trải từ solc 0.4 tới 0.8. Cú pháp khác nhau thì xử lý thế nào?

- Mỗi tệp được biên dịch bằng đúng phiên bản solc mà `pragma` yêu cầu.
- Cú pháp cũ được đổi sang dạng mới ngay khi đọc AST, ví dụ `.call.value(v)()` thành `call{value: v}()`, `now` thành `block.timestamp`.
- Nhờ vậy cùng một câu lệnh ở hai phiên bản cho cùng hình dạng cây; có test kiểm tra trên các phiên bản.

**Nguồn:** báo cáo phần 3, mục 3.4.

### Q13. Slither là công cụ có tiếng. Nếu F1 của nó thấp thì có phải nhóm đánh giá sai cách?

- Slither và nhãn SBP đo hai thứ khác nhau: Slither tìm dạng reentrancy và phân tích xuyên hàm; nhãn SBP là chỗ lập trình viên đặt khóa.
- Slither không nhận ra khóa tự viết, và cảnh báo ở 18,2% hàm neutral lấy mẫu.
- Ánh xạ cảnh báo về câu lệnh đã được kiểm tra đúng 10/10 cảnh báo (người kiểm tra là tác tử AI).
- B1 chỉ được đánh giá trên tệp Slither chạy được: 2.321/2.327 tệp test.

**Nguồn:** báo cáo phần 3, mục 3.8.

### Q14. Trong demo, hàm có `nonReentrant` vẫn bị báo. Đó có phải lỗi của mô hình?

- Mô hình không thấy modifier (Q10), nên nó đánh giá thân hàm như thể chưa có khóa.
- Điểm cao ở d3 nghĩa là "câu lệnh này có dạng của chỗ cần khóa", và lập trình viên đã khóa thật.
- Với checkpoint final (`tune-ssgnn-16-75f279ea`, τ = 0,9741; `implement/results/demo/`):
  - d1 được 0,9906, d3 cũng 0,9906, tức mô hình coi hàm đã khóa giống hệt hàm chưa khóa;
  - d2, bản đã sửa, vẫn bị báo với 0,9920, vì mô hình không phân biệt thứ tự trừ số dư;
  - d4 không vượt τ.

**Nguồn:** báo cáo phần 3, mục 3.9; `implement/docs/demo-guide.md`.

### Q15. Phân tích lỗi do tác tử AI phân loại. Có thiên lệch không?

- Giao thức và thứ tự xét nguyên nhân được viết **trước** khi có kết quả (`implement/docs/specs/error-analysis-protocol.md`).
- Mỗi mẫu chỉ nhận một mã, xét theo thứ tự cố định; tiêu chí "nhiễu nhãn" dùng chung với đợt kiểm tra nhãn D-07.
- Mỗi phiếu có cột ghi chú bắt buộc nêu căn cứ (dòng mã), để người đọc kiểm lại; báo cáo ghi rõ người phân loại là tác tử AI.
- Phân bố nguyên nhân (`implement/docs/reports/error-analysis.md` mục 2):
  - thiếu ngữ cảnh ngoài hàm 82/120, lỗi mô hình 21, nhiễu nhãn 17, lỗi ánh xạ và cấu trúc 0;
  - 14/120 mục đánh dấu không chắc.
- Chỉ có một người phân loại (Claude Opus 5.5) và không đo độ đồng thuận. Đây là giới hạn, cần nói thẳng.

**Nguồn:** báo cáo phần 3, mục 3.10.

## Phần 4. Mô hình và thực nghiệm

### Q16. Sao không so với Precision 91,40% và Recall 89,77% của bài báo?

- Hai số đó là kết quả cấp hợp đồng [TL, trang 5]; kết quả chính của nhóm là mức câu lệnh.
- Mức câu lệnh, bài báo báo SS-GNN gộp 7 loại lỗ hổng [TLT-19, trang 11]; nhóm chỉ làm reentrancy, với dữ liệu, cách chia và luật nhãn khác [K9].
- Mô hình của nhóm cũng còn khác: không có cạnh def-use, không có InferCode [K1, K2].
- Phép so có ý nghĩa là so trong cùng dữ liệu và cách đo: SS-GNN với B0–B3.

**Nguồn:** báo cáo phần 4, mục 4.5.

### Q17. SS-GNN của nhóm có đúng là mô hình của bài báo không?

- Đúng ở ba thành phần và công thức của toàn văn: Tree-LSTM child-sum ra `h_syn`, GCN với attention K đầu theo loại câu lệnh ra `h_sem`, MLP trên `[h_syn | h_sem]` [TLT-08 … TLT-12, trang 7–8].
- Có 36 loại câu lệnh (gồm State/Memory Assignment, External/Internal FunctionCall) và hai nút ảo `v_fun`, `v_loop` như trang 6–7 [TLT-05, TLT-06].
- Thiết lập theo trang 9: embedding 100, vector ẩn 64, Adamax, warmup tuyến tính, dropout 0,1, lô 1024 [TLT-17].
- Còn khác ở 11 điểm, ghi kèm tác động; lớn nhất là thiếu cạnh def-use (K1) và không dùng InferCode (K2). Kiến trúc cũ Tree-LSTM → GGNN vẫn nạp được (`configs/model/legacy/`).

**Nguồn:** báo cáo phần 4, mục 4.1; sổ căn cứ mục 14; đặc tả P-04 mục 3.1.

### Q18. Sao dùng GCN có attention theo loại câu lệnh? So với GGNN, GCN, GAT, GATv2 thì sao?

- Đó là lớp của bài báo; lý do bài báo nêu: attention dựa trên loại câu lệnh, không dựa trên nội dung nút như GGNN, GAT, GATv2 [TLT-22, trang 12].
- Kịch bản điểm cộng X-01 đã chạy trên `data-v1` (lưới thu gọn, 3 seed): F1 câu lệnh trên test của GCN 0,4983, GGNN 0,5165, GAT 0,5052, GATv2 0,4861, so với B2 0,5040 và SS-GNN 0,5166. Cả 8 phép so bootstrap đều có khoảng chứa 0: chưa thấy attention theo loại câu lệnh hơn GNN phổ biến, nên lý do bài báo nêu chưa được ủng hộ trên dữ liệu của nhóm.
- B2 so với `rq3-*` chỉ đổi lớp GNN; SS-GNN so với `rq3-*` đổi cả biểu diễn nút lẫn lớp GNN, giống Table 7 của bài báo [TLT-23].
- Số của Table 7 chỉ làm bối cảnh: có chỗ không nhất quán, ví dụ tính lại F1 của GAT ra 78,53 thay vì 75,52 [TLT-21].

**Nguồn:** báo cáo phần 4, mục 4.9; đặc tả P-04 mục 3.3; `implement/results/x01/`.

### Q19. Làm sao chắc không có rò rỉ từ tập test?

- Chia theo nhóm hợp đồng gần trùng, không theo từng hàm (Q07).
- Từ vựng chỉ xây từ train; siêu tham số và ngưỡng chỉ chọn trên validation.
- Khóa test nằm trong mã: chỉ cấu hình `final: true` mới chạy được trên test, mỗi (phương pháp, seed) một lần; mọi lần chạy ghi vào registry.
- Nhãn kiểm tra tay của D-07 chỉ dùng để báo cáo.

**Nguồn:** báo cáo phần 4, mục 4.3; `implement/results/registry.csv`.

### Q20. Chỉ 0,75% câu lệnh có nhãn 1. Mô hình xử lý lệch lớp thế nào?

- Hàm mất mát có trọng số lớp dương; tỷ lệ âm/dương ở train khoảng 133 nên trọng số dừng ở trần 50 [ĐX].
- Không dùng accuracy; chỉ số chính là F1 lớp dương, kèm PR-AUC.
- Ngưỡng τ chọn trên validation, không cố định 0,5.

**Nguồn:** báo cáo phần 4, mục 4.3.

### Q21. Ba seed có đủ không? Hiệu số nhỏ thì sao?

- Bảng báo trung bình ± độ lệch chuẩn qua 3 seed.
- Hiệu F1 có khoảng bootstrap 95%, lấy mẫu lại theo hợp đồng. Luật kết luận chốt trước: khoảng chứa 0 thì ghi "chưa thấy khác biệt rõ".
- Đây không phải kiểm định thống kê chính thức; báo cáo ghi rõ.

**Nguồn:** báo cáo phần 4, mục 4.4 và 4.7.

### Q22. Nếu SS-GNN không hơn B2 hay luật B0 thì nhóm kết luận gì?

- Kết luận theo đúng luật đã chốt trước khi chạy, kể cả khi kết quả không ủng hộ mô hình.
- Bảng ưu và nhược điểm giữ mọi dòng; dòng nào kết quả không ủng hộ thì ghi đúng như vậy.
- Kết quả là của SS-GNN do nhóm hiện thực (còn khác bài báo ở K1–K11, sổ căn cứ mục 14) trên dữ liệu của nhóm, không bác bỏ được bài báo.
- Kết quả thật (Bảng 4.2, 4.3):
  - SS-GNN đạt F1 0,5166 ± 0,0344, B2 đạt 0,5040 ± 0,0066. Hiệu 0,0122 có khoảng [−0,0581; 0,0827], chứa 0, nên **chưa thấy khác biệt rõ**. Vì vậy dòng U2 (vai trò Tree-LSTM) ghi "không ủng hộ".
  - SS-GNN hơn rõ B3 (0,0863, khoảng [0,0079; 0,1620]).
  - SS-GNN hơn rõ B0a, B0b và B1, hiệu 0,3177–0,4028, mọi khoảng nằm hẳn trên 0.

**Nguồn:** báo cáo phần 4, mục 4.4, 4.6.

## Câu hỏi chung

### Q23. Mỗi thành viên đã làm gì?

- Trả lời theo phụ lục A của báo cáo tổng (`implement/report/bao-cao.md`), lấy từ nhật ký bàn giao.
- Tới dòng nhật ký #92 (hết đợt hoàn thiện của Trường), mỗi việc ghi đúng người đã làm. Từ dòng #93, mọi việc làm trên máy của Danh, với AI agent hỗ trợ.
- Nhóm không chia vai. Phụ lục A vẫn ghi người chính theo kế hoạch ban đầu, để thấy việc nào do người khác làm thay. Phần AI hỗ trợ ghi ở mục 8 của từng báo cáo việc.

**Nguồn:** `plan/trang-thai-cong-viec.md` (nhật ký); mục 8 của từng báo cáo việc.

### Q24. Người khác chạy lại kết quả của nhóm được không?

- Một lệnh ở gốc repo chạy từ huấn luyện tới bảng cuối, chạy tiếp được sau khi bị ngắt: `.\run-full.ps1` (Windows) hoặc `./run-full.sh` (Linux).
- Mỗi con số truy được về `run_id` trong registry: commit, hash cấu hình, hash dữ liệu, seed, sha256 checkpoint.
- Hướng dẫn, ước tính thời gian và cách xử lý lỗi thường gặp nằm ở `implement/docs/reproduce.md`.
- Kết quả chạy lại sạch một cấu hình (I-04):
  - Bản clone mới cài đúng hướng dẫn và không phải sửa tay bước nào.
  - Lần tái lập 1 lệch 0,0236 F1 val, vượt mức 0,005 đặt trong lệnh. Mức này dành cho việc dự đoán lại trên CPU, không phải dung sai của việc huấn luyện lại trên GPU.
  - Nhóm đo dung sai bằng 5 lần chạy lặp cùng cấu hình (`implement/results/tolerance-gpu.json`): P 0,109, R 0,067, F1 0,044. Lần tái lập 2 trên bản clone sạch: P 0,5223 / 0,5307 (\|Δ\| 0,0085); R 0,6718 / 0,6634 (\|Δ\| 0,0084); F1 0,5877 / 0,5897 (\|Δ\| 0,0020) → `trong_dung_sai` (`implement/results/reproduce/main-ssgnn-s1-5bb645af.json`).
  - Nguyên nhân dao động là huấn luyện trên GPU không tất định: hai lần chạy lệch nhau ngay từ epoch 1.

**Nguồn:** `implement/docs/reproduce.md`.

## Phần 5. Nền tảng học máy

Các câu hỏi một giảng viên nhập môn AI hay hỏi. Trả lời bằng lời thường trước, số liệu sau.

### Q25. Dữ liệu huấn luyện được xử lý qua những bước nào?

- Thu mã nguồn hợp đồng từ `sbp_dataset` của tác giả và SmartBugs-wild, ghim sha256 (D-01).
- Biên dịch từng tệp bằng đúng phiên bản solc theo `pragma`, lấy AST (cây cú pháp của mã) (D-02).
- Tìm chỗ lập trình viên đặt khóa chống reentrancy (modifier khóa, hoặc khóa viết trong thân hàm), rồi gỡ khóa ra (D-03, D-04).
- Gán nhãn tự động theo luật L1: trong hàm vừa gỡ khóa, câu lệnh có lời gọi ra ngoài nhận nhãn 1; mọi câu lệnh khác nhận nhãn 0 (D-05).
- Lọc trùng và chia tập: 1.101.072 mẫu còn 130.520 hàm của 21.479 hợp đồng, vì mã hợp đồng bị sao chép rất nhiều; chia train/val/test 80/10/10 theo nhóm hợp đồng gần trùng (D-06).
- Dựng đồ thị cho từng hàm: mỗi nút là một câu lệnh mang cây AST của nó, cạnh là luồng điều khiển; tên tự đặt thay bằng `STATE_VAR`, `LOCAL_VAR` (G-04).

**Nguồn:** báo cáo phần 2, mục 2.3, 2.5, 2.6.

### Q26. Đây là bài toán học máy loại gì? Đầu vào, đầu ra là gì?

- Học có giám sát, phân loại nhị phân cho **từng câu lệnh**: nhãn 1 (nghi reentrancy) hay 0.
- Đầu vào: đồ thị của một hàm. Đầu ra: mỗi câu lệnh một điểm p(v) từ 0 tới 1; câu lệnh có p(v) ≥ τ bị báo.
- Nhãn lấy tự động từ chỗ đặt khóa, không do người gán từng câu lệnh. Vì vậy có rất nhiều nhãn, nhưng nhãn đo "chỗ lập trình viên đặt khóa", chưa phải lỗ hổng đã xác nhận (Q05).

**Nguồn:** báo cáo phần 1, mục 1.6; phần 2, mục 2.1.

### Q27. Mô hình dùng thuật toán gì?

- **Embedding:** mỗi token của AST thành một vector 100 chiều, học từ đầu.
- **Tree-LSTM** (LSTM chạy trên cây thay vì trên chuỗi): đọc cây AST của từng câu lệnh từ lá lên gốc, cho một vector mô tả cú pháp câu lệnh.
- **GNN** (mạng nơ-ron đồ thị): 2 lớp GCN có attention theo loại câu lệnh; mỗi câu lệnh nhận thông tin từ các câu lệnh lân cận trong luồng điều khiển và từ nút ảo đại diện cả hàm.
- **Đầu phân loại:** MLP (mạng nhiều lớp) trên vector cú pháp ghép với vector ngữ cảnh, ra một điểm qua hàm sigmoid.
- **Huấn luyện:** hàm mất mát BCE (binary cross-entropy) có trọng số cho lớp dương, tối ưu bằng Adamax, lô 1024 đồ thị. Cấu hình final: d_h 128, 2 lớp, dropout 0,1, lr 0,002; 476.389 tham số.

**Nguồn:** báo cáo phần 4, mục 4.1; `implement/configs/experiments/ssgnn.yaml`.

### Q28. F1 tính thế nào? Sao không dùng accuracy?

- Precision P = TP / (TP + FP): trong các câu lệnh bị báo, bao nhiêu phần đúng nhãn 1.
- Recall R = TP / (TP + FN): trong các câu lệnh nhãn 1, mô hình tìm ra bao nhiêu phần.
- F1 = 2·P·R / (P + R), trung bình điều hòa của P và R; chỉ cao khi cả hai cùng cao.
- Accuracy vô nghĩa khi lớp lệch: test có 717/96.032 câu lệnh nhãn 1 (0,75%). Một mô hình đoán mọi câu lệnh là 0 đạt accuracy khoảng 99,25% nhưng F1 bằng 0.
- Nhóm tự viết hàm tính chỉ số và có test; không dùng `calculate_metrics()` của repo tác giả vì hàm đó đếm nhầm FP và FN.

**Nguồn:** báo cáo phần 2, mục 2.6 (bảng quy mô theo tập); phần 4, mục 4.3; `implement/src/sbpvd/eval/metrics.py`.

### Q29. Ngưỡng τ = 0,974 là gì? Sao không lấy 0,5?

- Mô hình cho điểm từ 0 tới 1; τ là mức điểm từ đó trở lên thì báo.
- τ chọn trên validation: duyệt mọi giá trị điểm, lấy giá trị cho F1 cao nhất. Tập test không dùng để chọn τ.
- Điểm của mô hình dồn sát 1, nên ngưỡng cho F1 cao nhất cũng sát 1. Một lý do có thể là trọng số lớp dương trong hàm mất mát (tới 50) kéo điểm lên [ĐX, chưa đo riêng]. Cố định 0,5 là thói quen khi hai lớp cân bằng, không hợp ở đây.
- Hệ quả là kết quả nhạy với τ: 11/30 câu lệnh bỏ sót trong mẫu E-05 có điểm 0,9595–0,9720, ngay dưới τ. Vì vậy báo cáo kèm PR-AUC (0,4611), chỉ số không phụ thuộc ngưỡng.

**Nguồn:** báo cáo phần 4, mục 4.6 (N4); `implement/src/sbpvd/eval/metrics.py` (`best_threshold`).

### Q30. Chia train/val/test thế nào? Làm sao tránh overfitting?

- Ba tập: train 104.283 hàm để học, val 13.100 hàm để chọn cấu hình và τ, test 13.137 hàm chỉ để báo kết quả cuối.
- Chia theo **nhóm hợp đồng gần trùng**, không chia ngẫu nhiên từng hàm: nếu không, hàm gần giống nhau nằm ở cả train và test, mô hình chỉ cần nhớ là đúng (Q07, Q19).
- Chống overfitting: dừng sớm khi F1 trên val không tăng sau 10 epoch, dropout, chọn cấu hình theo val.
- Tập test bị khóa: chỉ chạy với cấu hình đã chốt, mỗi lần chạy ghi vào registry.

**Nguồn:** báo cáo phần 2, mục 2.6; phần 4, mục 4.3.

### Q31. Khoảng bootstrap 95% là gì? Sao gọi là "chưa thấy khác biệt rõ"?

- Bootstrap: lấy mẫu lại có hoàn lại các hợp đồng của tập test, tính lại hiệu F1 giữa hai phương pháp; làm 1.000 lần cho mỗi seed, gộp 3 seed được 3.000 giá trị.
- Khoảng 95% là phân vị 2,5% và 97,5% của 3.000 giá trị đó.
- Luật chốt trước khi chạy: khoảng chứa 0 thì ghi "chưa thấy khác biệt rõ". Ví dụ SS-GNN − B2 = 0,0122, khoảng [−0,0581; 0,0827], chứa 0.
- Đây là cách đo độ bất định, không phải kiểm định thống kê chính thức (Q21).

**Nguồn:** báo cáo phần 4, mục 4.3, 4.4; `implement/src/sbpvd/eval/aggregate.py`.

### Q32. Reentrancy là lỗi cũ. Bây giờ còn xảy ra không?

- Dạng đơn giản (rút tiền rồi mới trừ số dư) giờ đã quen thuộc, có khóa dùng sẵn và công cụ quét.
- Nhưng vẫn còn gây mất tiền: GMX mất khoảng 42 triệu USD vì reentrancy, một trong các vụ hack DeFi lớn nhất tháng 7/2025; lỗi sinh ra từ chính bản vá cho một lỗ hổng trước đó [NTC-18].
- OWASP vẫn xếp reentrancy là SC05 trong Smart Contract Top 10 bản 2025 [NTC-19].
- Giá trị của bài báo nằm ở phương pháp: tự gán nhãn mức câu lệnh từ chỗ đặt khóa, rồi chỉ ra đúng dòng. Reentrancy được chọn vì có khóa để gán nhãn tự động.
- Nói thẳng hạn chế: mô hình của nhóm chỉ thấy thân một hàm, nên không bắt được reentrancy đi qua nhiều hàm hay nhiều hợp đồng; nó còn báo cả bản d2 đã sửa đúng thứ tự (Q14). Nguồn về GMX không mô tả chi tiết đường gọi lại, nên đừng nói vụ đó thuộc dạng nào.

**Nguồn:** sổ căn cứ NTC-18 ([Halborn, Month in Review: Top DeFi Hacks of July 2025](https://www.halborn.com/blog/post/month-in-review-top-defi-hacks-of-july-2025)), NTC-19 ([OWASP SC05:2025 - Reentrancy](https://owasp.github.io/www-project-smart-contract-top-10/2025/en/src/SC05-reentrancy-attacks.md)). Bản xếp hạng sau 2025 nhóm chưa xác minh trên trang của OWASP.

## Việc mở rộng sau E-04

### Q33. Bài báo so với SmartCheck ở RQ2. Nhóm có so không?

- Có, ở việc mở rộng X-08 [TLT-16, trang 9: baseline RQ2 là SmartCheck và Slither].
- SmartCheck không có luật reentrancy (44 luật của bản cuối, không luật nào về reentrancy hay tràn số), nên nhóm dùng luật gần nhất `SOLIDITY_UNCHECKED_CALL`, chốt trước khi chạy [ĐX].
- Trên test, F1 câu lệnh của luật đó là 0,0079 (bản mở rộng ba luật: 0,0137), SS-GNN 0,5166 trên cùng tập con; hiệu rõ (khoảng 95% của SS-GNN − B4 là [0,4219; 0,5945]).
- Cách nói đúng: luật thay thế không bắt được nhãn reentrancy theo SBP, vì nó bắt "không kiểm tra giá trị trả về" (SWC-104), không xét thứ tự gọi rồi ghi. Đừng nói "SmartCheck kém về reentrancy".
- Không so với số SmartCheck trong bài báo: không rõ tác giả cấu hình SmartCheck thế nào (CXM-08).

**Nguồn:** báo cáo phần 4, mục 4.10; `implement/docs/reports/experiments.md` mục 12; `implement/docs/specs/smartcheck-protocol.md`; `implement/results/x08/`.

### Q34. Bài báo có cạnh phụ thuộc dữ liệu, đồ thị của nhóm có không?

- Đến E-04 thì chưa: đồ thị chỉ có cạnh luồng điều khiển. Việc mở rộng X-05 thêm cạnh def-use giữa các câu lệnh trong một hàm [TLT-04: đồ thị của bài báo có cả hai loại cạnh; định nghĩa def-use là của nhóm, ĐX].
- Cạnh def-use nối câu lệnh gán biến x với câu lệnh đọc x, khi trên đường đi giữa hai câu lệnh x không bị gán lại (reaching definitions). Mô hình chỉ thêm các cặp chưa có trong CFG; công thức của bài báo giữ nguyên.
- Phép so: cùng dữ liệu, cùng cách chia, cùng lưới 24 cấu hình và 3 seed như SS-GNN; tune chọn đúng cấu hình của SS-GNN, nên hai mô hình chỉ khác nhau ở cạnh mới.
- Kết quả: F1 câu lệnh 0,5235 ± 0,0282 so với 0,5166 ± 0,0344; hiệu +0,0069, khoảng 95% [−0,0327; 0,0541] chứa 0, hiệu dương ở seed 0 nhưng âm nhẹ ở seed 1, 2. Theo luật chốt trước khi chạy: chưa thấy khác biệt rõ.
- Cách nói đúng: với định nghĩa def-use của nhóm và dữ liệu reentrancy này, thêm cạnh chưa đo được lợi ích. Không nói "cạnh dữ liệu vô ích" nói chung, và không so với số của bài báo (K9). Nhóm chưa biết tác giả dựng cạnh dữ liệu thế nào (CXM ở `def-use-spec.md` mục 10).

**Nguồn:** báo cáo phần 4, mục 4.11; `implement/docs/reports/experiments.md` mục 13; `implement/docs/specs/def-use-spec.md`; `implement/results/x05/`.

### Q35. Bài báo xét 7 loại lỗ hổng. Nhóm có làm loại nào ngoài reentrancy không?

- Có một loại, ở việc mở rộng X-04: tràn số nguyên ở mã solc < 0.8, với cơ chế bảo vệ là thư viện kiểu SafeMath. Cách nhận thư viện "bảo vệ tràn số" theo hành vi của thân hàm và luật nhãn là của nhóm [ĐX, `overflow-label-spec.md`].
- Cách làm giống reentrancy: gỡ lời gọi `a.add(b)` thành `a + b`, câu lệnh chứa phép đã gỡ mang nhãn 1. Dữ liệu riêng `data-io-v1` (96.909 hàm sau lọc trùng), mô hình nhị phân riêng; hợp đồng đã ở test của reentrancy không vào train của tràn số.
- Kết quả trên test: SS-GNN đạt F1 câu lệnh 0,8680 ± 0,0030, hơn rõ B2 (0,8469), B3 (0,8217) và luật B0-io báo mọi phép số học (0,4934).
- Hai lưu ý phải nói kèm. Phép gỡ để lại dấu vết: dạng `x = x op y` có ở một nửa số nút nhãn 1 nhưng chỉ ở 4,2% nút ứng viên nhãn 0; riêng luật theo dạng này đạt F1 0,66 trên validation, dưới ngưỡng 0,9 đã chốt trước. Và nhãn 1 nghĩa là "người viết đã bảo vệ phép tính này", không phải lỗi đã xác nhận: khi kiểm tra 100 câu lệnh của test (tác tử AI chấm, không phải người; hai lượt đồng thuận 92%), chỉ 36% câu lệnh nhãn 1 thật sự có thể tràn, còn 26% câu lệnh ứng viên nhãn 0 lại có thể tràn.
- Không so với số IO của bài báo (K9): khác dữ liệu, khác luật nhãn, khác phạm vi phiên bản solc.

**Nguồn:** báo cáo phần 4, mục 4.12; `implement/docs/reports/experiments.md` mục 14; `implement/docs/reports/label-audit-io.md`; `implement/docs/specs/overflow-label-spec.md`; `implement/results/x04/`.

### Q36. Nhóm có ba mô hình khác seed. Sao không gộp lại cho tốt hơn?

- Có thử, ở việc mở rộng X-09: chỉ báo câu lệnh khi ít nhất 2 trong 3 mô hình cùng báo. Không huấn luyện thêm; luật chọn trên validation và chốt trước khi chạy test [ĐX, `ensemble-protocol.md`].
- Kết quả trên test: F1 câu lệnh 0,5438, trung bình ba mô hình đơn là 0,5166. Hiệu +0,0271, khoảng 95% [−0,0422; 0,0763] chứa 0; bộ gộp hơn seed 0 và seed 2 nhưng kém seed 1. Theo luật chốt trước: chưa thấy khác biệt rõ.
- Precision 0,5183, cao hơn cả ba mô hình đơn, nhưng vẫn còn 48% cảnh báo là nhầm. Gộp chỉ giảm phần sai do ngẫu nhiên, không thêm thông tin ngoài thân hàm.
- Demo vẫn dùng một mô hình (seed 0). Muốn chạy bằng bộ gộp: `.\run-demo.ps1 -Ensemble`; bốn tình huống của trang demo cho cùng các dòng bị báo.
- Cách nói đúng: "gộp cho F1 cao hơn trung bình, nhưng chưa đủ bằng chứng để nói là tốt hơn". Đây là so sánh bổ sung, vì test đã dùng ở các thí nghiệm trước.

**Nguồn:** báo cáo phần 4, mục 4.13; `implement/docs/reports/experiments.md` mục 15; `implement/docs/specs/ensemble-protocol.md`; `implement/results/x09/`.
