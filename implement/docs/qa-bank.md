# Ngân hàng câu hỏi phản biện (R-06)

> 24 câu hỏi, chia theo phần trình bày. Mỗi câu có người trả lời chính, ý trả lời và nguồn để mở ra khi bị hỏi sâu. Số liệu là của lần chạy chính thức `run_full` (lưới full, GPU), kèm `run_id` hoặc bảng nguồn. Chỉ nêu số có trong báo cáo; không ước đoán số khác.

**Quy ước khi trả lời**

- Người trả lời chính nói trước; người khác chỉ bổ sung khi được mời.
- Mỗi ý nói rõ nguồn: theo bài báo (kèm trang), mã/dữ liệu của tác giả, hay nhóm đề xuất. Không trình bày ý của nhóm như ý của bài báo.
- Không mô tả Fig. 11 hay Table 4 của bài báo. Nhóm đã có toàn văn, nhưng quy tắc ở `AGENTS.md` mục 7 vẫn còn hiệu lực cho tới khi nhóm quyết định bỏ.
- Trang của bài báo: [TL-xx, trang N] là bản in 8 trang; [TLT-xx, trang N] là toàn văn (sổ căn cứ mục 13).
- Không biết thì nói không biết và nói cách nhóm sẽ kiểm tra.

| Phần | Người trình bày | Câu hỏi |
| --- | --- | --- |
| 1. Bối cảnh và bài toán | A – Nhi | Q01–Q04 |
| 2. Xây dữ liệu dựa trên SBP | A – Nhi | Q05–Q09 |
| 3. Đồ thị, demo, Slither, phân tích lỗi | B – Trường | Q10–Q15 |
| 4. Mô hình và thực nghiệm | C – Danh | Q16–Q22 |
| Chung | B – Trường (điều phối) | Q23–Q24 |

## Phần 1. Bối cảnh và bài toán (A – Nhi)

### Q01. Một nguồn nói bài báo xét 7 loại lỗ hổng. Sao nhóm chỉ làm reentrancy?

**Trả lời chính:** A – Nhi

- Bài báo nói phần lớn phương pháp học sâu trước đây chỉ đánh giá trên reentrancy [TL, trang 5].
- Toàn văn xác nhận bài báo xét 7 loại ở mức câu lệnh (Table 6), reentrancy là một trong số đó [TLT-20, trang 11].
- Nhóm tự làm toàn bộ pipeline, nên chọn phạm vi hẹp để làm kỹ, với hai dạng khóa R1a và R1b [ĐX].

**Nguồn:** báo cáo phần 1, mục 1.2.

### Q02. Repo BSP_SC chẳng phải là mã của tác giả sao? Sao nhóm theo nhánh "không có mã nguồn"?

**Trả lời chính:** A – Nhi

- BSP_SC không có phần GNN trên CFG, thiếu module `sol_analyzer.*` nên không chạy được, không có README mô tả bài báo, không có giấy phép [NTC-06, NTC-14].
- Không tìm thấy mã SS-GNN ở đâu khác; thứ công khai là bộ dữ liệu `sbp_dataset` [NTC-02, NTC-09].
- Nhóm có xét bằng chứng ngược (một bài tổng hợp ghi "có mã") nhưng nó không chỉ ra repo nào [NTC-10].

**Nguồn:** báo cáo phần 1, mục 1.7.

### Q03. Phát hiện ở mức câu lệnh có thật sự cần không, hay cấp hợp đồng là đủ?

**Trả lời chính:** A – Nhi

- Đây là lập luận của nhóm [ĐX].
- Cấp hợp đồng chỉ nói "có vấn đề"; người kiểm tra vẫn phải đọc từng hàm.
- Với reentrancy, chỗ cần sửa là một câu lệnh: lời gọi ra ngoài đứng trước lệnh ghi trạng thái.
- Kết quả mức câu lệnh kiểm chứng được: nhìn câu lệnh bị chỉ ra và xác nhận đúng hay sai.

**Nguồn:** báo cáo phần 1, mục 1.3.

### Q04. Làm sao biết nhóm hiểu đúng bài báo?

**Trả lời chính:** A – Nhi

- Mỗi khẳng định về bài báo đều kèm trang và đoạn trích nguyên văn trong sổ căn cứ (`implement/docs/evidence-log.md`).
- Lúc đầu nhóm chỉ có bản in 8 trang; sau đó có toàn văn và đã đối chiếu lại: mô hình, dữ liệu, thiết lập, RQ3 [TLT-01 … TLT-25].
- Phần nhóm tự thiết kế ghi [ĐX]; mọi chỗ mã khác bài báo được liệt kê, kèm tác động, ở sổ căn cứ mục 14 (K1–K11).
- Phần còn chưa chắc ghi [CXM], ví dụ đơn vị của lô 1024 [CXM, K7].

**Nguồn:** sổ căn cứ mục 10 (danh sách CXM), 13 và 14.

## Phần 2. Xây dữ liệu dựa trên SBP (A – Nhi)

### Q05. Kiểm tra cho thấy chỉ 2/75 câu lệnh nhãn 1 khai thác được. Vậy dữ liệu còn dùng được không?

**Trả lời chính:** A – Nhi

- Nhãn 1 nghĩa là "lập trình viên đã thấy câu lệnh này cần khóa", không phải "khai thác được". Phần lớn là khóa phòng xa (56/75 có lời gọi nhưng không khai thác được).
- Điều này không mâu thuẫn với bài báo: SBP phản ánh hiểu biết của lập trình viên về câu lệnh **có thể** bị tấn công [TL, trang 3].
- Nhóm báo cáo thêm chỉ số trên 150 câu lệnh đã kiểm tra, đặt cạnh chỉ số trên nhãn tự động (phần 4, Q5, Bảng 4.5).
  - Trên tập này, nhãn chấm tay chỉ có 4 câu lệnh nhãn 1.
  - F1 của SS-GNN là 0,6239 ± 0,0775 theo nhãn tự động, nhưng chỉ 0,0803 ± 0,0099 theo nhãn chấm tay. Số này tính trên ba run `tune-ssgnn-16-75f279ea`, `main-ssgnn-s1-5bb645af`, `main-ssgnn-s2-dcf884cd`.
- Vì vậy kết quả nên đọc là "tìm lại chỗ lập trình viên đã khóa", không phải "tìm lỗ hổng".

**Nguồn:** báo cáo phần 2, mục 2.7, 2.9; `implement/docs/reports/label-audit.md`.

### Q06. Tác giả đặt nhãn ở nút modifier. Sao nhóm đặt ở câu lệnh có lời gọi ra ngoài?

**Trả lời chính:** A – Nhi

- Mục tiêu là chỉ ra câu lệnh nghi có lỗ hổng [TL, trang 4]; nút modifier không phải câu lệnh của thân hàm.
- Sau khi gỡ khóa, chỗ có thể bị gọi lại là lời gọi ra ngoài; đó là luật L1 [ĐX].
- Khi tác giả gán nhãn "low-level call" cho một câu lệnh lời gọi, 99,4% câu lệnh đó cũng là nhãn 1 của nhóm (D-10).
- Hệ quả: chỉ số của nhóm không so trực tiếp được với bài báo.

**Nguồn:** báo cáo phần 2, mục 2.5, 2.8; `implement/docs/reports/author-dataset.md`.

### Q07. Từ 1,1 triệu mẫu chỉ còn 130.520 hàm. Lọc trùng có quá tay không? Sao phải chia theo nhóm?

**Trả lời chính:** A – Nhi

- Mã hợp đồng được sao chép rất nhiều; cùng một hàm thư viện xuất hiện ở hàng nghìn hợp đồng. 900.969 mẫu bị loại là hàm trùng.
- Nếu để trùng, cùng một hàm có thể nằm ở cả train lẫn test, và mô hình chỉ cần nhớ là đạt điểm cao.
- Chia theo nhóm hợp đồng gần trùng (MinHash, Jaccard ≥ 0,8) để test thật sự là mã chưa thấy [ĐX].

**Nguồn:** báo cáo phần 2, mục 2.6; `implement/docs/reports/split-report.md`.

### Q08. Nhãn được kiểm tra bởi AI, không phải người. Tin được đến đâu?

**Trả lời chính:** A – Nhi

- Báo cáo ghi rõ người chấm là tác tử AI (ba phiên riêng: hai lượt chấm độc lập, một phiên phân xử).
- Lượt 1 được khóa bằng sha256 trước khi đọc lượt 2; κ = 0,922.
- κ chỉ đo độ đồng thuận giữa hai lượt của cùng một loại mô hình. Nó không thay được kiểm tra của chuyên gia; đây là hạn chế đã ghi.

**Nguồn:** báo cáo phần 2, mục 2.7 và hạn chế 7 ở mục 2.9.

### Q09. Hàm neutral có thể chứa lỗ hổng. Điều đó ảnh hưởng gì?

**Trả lời chính:** A – Nhi

- Slither cảnh báo reentrancy ở 91/499 hàm neutral có lời gọi lấy từ train (18,2%), so với 58/199 hàm nhãn 1 (29,1%).
- Cảnh báo của Slither không phải xác nhận lỗ hổng, nhưng cho thấy nhóm neutral có lẫn hàm mang dạng reentrancy.
- Hệ quả: một số "cảnh báo nhầm" của mô hình có thể là đúng. Phân tích lỗi E-05 có mã `nhieu_nhan` để đếm trường hợp này.
- Trong 30 cảnh báo nhầm của SS-GNN (`tune-ssgnn-16-75f279ea`), 2 được xếp nhiễu nhãn, còn 25 là thiếu ngữ cảnh ngoài hàm (`implement/docs/reports/error-analysis.md` mục 2). Người phân loại là tác tử AI.

**Nguồn:** báo cáo phần 2, mục 2.9, hạn chế 2.

## Phần 3. Đồ thị, demo, Slither, phân tích lỗi (B – Trường)

### Q10. Đồ thị không có modifier. Vậy mô hình không thấy `nonReentrant`?

**Trả lời chính:** B – Trường

- Đúng, và đó là chủ ý [ĐX]. Nhãn được đặt ở hàm **đã gỡ khóa**; nếu mô hình thấy khóa thì bài toán trở thành "có modifier khóa hay không", tầm thường.
- Đổi lại, khi dùng thật, hàm đã có khóa vẫn có thể bị báo. Demo d3 cho thấy điều này.
- Đây là hạn chế 1 trong phần 3.

**Nguồn:** báo cáo phần 3, mục 3.7.

### Q11. Làm sao biết bộ dựng đồ thị đúng?

**Trả lời chính:** B – Trường

- Có đáp án viết tay cho 16 hợp đồng mẫu, biên dịch bằng mọi phiên bản solc hợp lệ trong 6 bản: 485 câu lệnh đúng đoạn mã và dòng–cột.
- Test bắt được 23/23 kiểu lỗi cố ý cài vào mã.
- So với CFG của Slither trên 95 hàm: 82 hàm trùng hoàn toàn; 40 cạnh khác đều có giải thích.

**Nguồn:** báo cáo phần 3, mục 3.5, 3.6; `implement/docs/reports/cfg-crosscheck.md`.

### Q12. Dữ liệu trải từ solc 0.4 tới 0.8. Cú pháp khác nhau thì xử lý thế nào?

**Trả lời chính:** B – Trường

- Mỗi tệp được biên dịch bằng đúng phiên bản solc mà `pragma` yêu cầu.
- Cú pháp cũ được đổi sang dạng mới ngay khi đọc AST, ví dụ `.call.value(v)()` thành `call{value: v}()`, `now` thành `block.timestamp`.
- Nhờ vậy cùng một câu lệnh ở hai phiên bản cho cùng hình dạng cây; có test kiểm tra trên các phiên bản.

**Nguồn:** báo cáo phần 3, mục 3.4.

### Q13. Slither là công cụ có tiếng. Nếu F1 của nó thấp thì có phải nhóm đánh giá sai cách?

**Trả lời chính:** B – Trường

- Slither và nhãn SBP đo hai thứ khác nhau: Slither tìm dạng reentrancy và phân tích xuyên hàm; nhãn SBP là chỗ lập trình viên đặt khóa.
- Slither không nhận ra khóa tự viết, và cảnh báo ở 18,2% hàm neutral lấy mẫu.
- Ánh xạ cảnh báo về câu lệnh đã được kiểm tra đúng 10/10 cảnh báo (người kiểm tra là tác tử AI).
- B1 chỉ được đánh giá trên tệp Slither chạy được: 2.321/2.327 tệp test.

**Nguồn:** báo cáo phần 3, mục 3.8.

### Q14. Trong demo, hàm có `nonReentrant` vẫn bị báo. Đó có phải lỗi của mô hình?

**Trả lời chính:** B – Trường

- Mô hình không thấy modifier (Q10), nên nó đánh giá thân hàm như thể chưa có khóa.
- Điểm cao ở d3 nghĩa là "câu lệnh này có dạng của chỗ cần khóa", và lập trình viên đã khóa thật.
- Với checkpoint final (`tune-ssgnn-16-75f279ea`, τ = 0,9741; `implement/results/demo/`):
  - d1 được 0,9906, d3 cũng 0,9906, tức mô hình coi hàm đã khóa giống hệt hàm chưa khóa;
  - d2, bản đã sửa, vẫn bị báo với 0,9920, vì mô hình không phân biệt thứ tự trừ số dư;
  - d4 không vượt τ.

**Nguồn:** báo cáo phần 3, mục 3.9; `implement/docs/demo-guide.md`.

### Q15. Phân tích lỗi do tác tử AI phân loại. Có thiên lệch không?

**Trả lời chính:** B – Trường

- Giao thức và thứ tự xét nguyên nhân được viết **trước** khi có kết quả (`implement/docs/specs/error-analysis-protocol.md`).
- Mỗi mẫu chỉ nhận một mã, xét theo thứ tự cố định; tiêu chí "nhiễu nhãn" dùng chung với đợt kiểm tra nhãn D-07.
- Mỗi phiếu có cột ghi chú bắt buộc nêu căn cứ (dòng mã), để người đọc kiểm lại; báo cáo ghi rõ người phân loại là tác tử AI.
- Phân bố nguyên nhân (`implement/docs/reports/error-analysis.md` mục 2):
  - thiếu ngữ cảnh ngoài hàm 82/120, lỗi mô hình 21, nhiễu nhãn 17, lỗi ánh xạ và cấu trúc 0;
  - 14/120 mục đánh dấu không chắc.
- Chỉ có một người phân loại (Claude Opus 5.5) và không đo độ đồng thuận. Đây là giới hạn, cần nói thẳng.

**Nguồn:** báo cáo phần 3, mục 3.10.

## Phần 4. Mô hình và thực nghiệm (C – Danh)

### Q16. Sao không so với Precision 91,40% và Recall 89,77% của bài báo?

**Trả lời chính:** C – Danh

- Hai số đó là kết quả cấp hợp đồng [TL, trang 5]; kết quả chính của nhóm là mức câu lệnh.
- Mức câu lệnh, bài báo báo SS-GNN gộp 7 loại lỗ hổng [TLT-19, trang 11]; nhóm chỉ làm reentrancy, với dữ liệu, cách chia và luật nhãn khác [K9].
- Mô hình của nhóm cũng còn khác: không có cạnh def-use, không có InferCode [K1, K2].
- Phép so có ý nghĩa là so trong cùng dữ liệu và cách đo: SS-GNN với B0–B3.

**Nguồn:** báo cáo phần 4, mục 4.5.

### Q17. SS-GNN của nhóm có đúng là mô hình của bài báo không?

**Trả lời chính:** C – Danh

- Đúng ở ba thành phần và công thức của toàn văn: Tree-LSTM child-sum ra `h_syn`, GCN với attention K đầu theo loại câu lệnh ra `h_sem`, MLP trên `[h_syn | h_sem]` [TLT-08 … TLT-12, trang 7–8].
- Có 36 loại câu lệnh (gồm State/Memory Assignment, External/Internal FunctionCall) và hai nút ảo `v_fun`, `v_loop` như trang 6–7 [TLT-05, TLT-06].
- Thiết lập theo trang 9: embedding 100, vector ẩn 64, Adamax, warmup tuyến tính, dropout 0,1, lô 1024 [TLT-17].
- Còn khác ở 11 điểm, ghi kèm tác động; lớn nhất là thiếu cạnh def-use (K1) và không dùng InferCode (K2). Kiến trúc cũ Tree-LSTM → GGNN vẫn nạp được (`configs/model/legacy/`).

**Nguồn:** báo cáo phần 4, mục 4.1; sổ căn cứ mục 14; đặc tả P-04 mục 3.1.

### Q18. Sao dùng GCN có attention theo loại câu lệnh? So với GGNN, GCN, GAT, GATv2 thì sao?

**Trả lời chính:** C – Danh

- Đó là lớp của bài báo; lý do bài báo nêu: attention dựa trên loại câu lệnh, không dựa trên nội dung nút như GGNN, GAT, GATv2 [TLT-22, trang 12].
- Kịch bản điểm cộng X-01 đã chốt và đã chạy thử trên dữ liệu giả: bốn cấu hình `rq3-*` giữ khung B2, chỉ đổi lớp GNN; chưa chạy trên dữ liệu thật.
- B2 so với `rq3-*` chỉ đổi lớp GNN; SS-GNN so với `rq3-*` đổi cả biểu diễn nút lẫn lớp GNN, giống Table 7 của bài báo [TLT-23].
- Số của Table 7 chỉ làm bối cảnh: có chỗ không nhất quán, ví dụ tính lại F1 của GAT ra 78,53 thay vì 75,52 [TLT-21].

**Nguồn:** báo cáo phần 4, mục 4.9; đặc tả P-04 mục 3.3.

### Q19. Làm sao chắc không có rò rỉ từ tập test?

**Trả lời chính:** C – Danh

- Chia theo nhóm hợp đồng gần trùng, không theo từng hàm (Q07).
- Từ vựng chỉ xây từ train; siêu tham số và ngưỡng chỉ chọn trên validation.
- Khóa test nằm trong mã: chỉ cấu hình `final: true` mới chạy được trên test, mỗi (phương pháp, seed) một lần; mọi lần chạy ghi vào registry.
- Nhãn kiểm tra tay của D-07 chỉ dùng để báo cáo.

**Nguồn:** báo cáo phần 4, mục 4.3; `implement/results/registry.csv`.

### Q20. Chỉ 0,75% câu lệnh có nhãn 1. Mô hình xử lý lệch lớp thế nào?

**Trả lời chính:** C – Danh

- Hàm mất mát có trọng số lớp dương; tỷ lệ âm/dương ở train khoảng 133 nên trọng số dừng ở trần 50 [ĐX].
- Không dùng accuracy; chỉ số chính là F1 lớp dương, kèm PR-AUC.
- Ngưỡng τ chọn trên validation, không cố định 0,5.

**Nguồn:** báo cáo phần 4, mục 4.3.

### Q21. Ba seed có đủ không? Hiệu số nhỏ thì sao?

**Trả lời chính:** C – Danh

- Bảng báo trung bình ± độ lệch chuẩn qua 3 seed.
- Hiệu F1 có khoảng bootstrap 95%, lấy mẫu lại theo hợp đồng. Luật kết luận chốt trước: khoảng chứa 0 thì ghi "chưa thấy khác biệt rõ".
- Đây không phải kiểm định thống kê chính thức; báo cáo ghi rõ.

**Nguồn:** báo cáo phần 4, mục 4.4 và 4.7.

### Q22. Nếu SS-GNN không hơn B2 hay luật B0 thì nhóm kết luận gì?

**Trả lời chính:** C – Danh

- Kết luận theo đúng luật đã chốt trước khi chạy, kể cả khi kết quả không ủng hộ mô hình.
- Bảng ưu và nhược điểm giữ mọi dòng; dòng nào kết quả không ủng hộ thì ghi đúng như vậy.
- Kết quả là của SS-GNN do nhóm hiện thực (còn khác bài báo ở K1–K11, sổ căn cứ mục 14) trên dữ liệu của nhóm, không bác bỏ được bài báo.
- Kết quả thật (Bảng 4.2, 4.3):
  - SS-GNN đạt F1 0,5166 ± 0,0344, B2 đạt 0,5040 ± 0,0066. Hiệu 0,0122 có khoảng [−0,0581; 0,0827], chứa 0, nên **chưa thấy khác biệt rõ**. Vì vậy dòng U2 (vai trò Tree-LSTM) ghi "không ủng hộ".
  - SS-GNN hơn rõ B3 (0,0863, khoảng [0,0079; 0,1620]).
  - SS-GNN hơn rõ B0a, B0b và B1, hiệu 0,3177–0,4028, mọi khoảng nằm hẳn trên 0.

**Nguồn:** báo cáo phần 4, mục 4.4, 4.6.

## Câu hỏi chung (B – Trường điều phối)

### Q23. Mỗi thành viên đã làm gì?

**Trả lời chính:** B – Trường; mỗi người tự nói phần mình

- Trả lời theo bảng đóng góp trong báo cáo tổng (`implement/report/bao-cao.md`), lấy từ nhật ký bàn giao.
- Ghi rõ phần nào một thành viên làm thay thành viên khác, và phần nào có AI hỗ trợ.

**Nguồn:** `plan/trang-thai-cong-viec.md` (nhật ký); mục 8 của từng báo cáo việc.

### Q24. Người khác chạy lại kết quả của nhóm được không?

**Trả lời chính:** B – Trường

- Một lệnh ở gốc repo chạy từ huấn luyện tới bảng cuối, chạy tiếp được sau khi bị ngắt: `.\run-full.ps1` (Windows) hoặc `./run-full.sh` (Linux).
- Mỗi con số truy được về `run_id` trong registry: commit, hash cấu hình, hash dữ liệu, seed, sha256 checkpoint.
- Hướng dẫn, ước tính thời gian và cách xử lý lỗi thường gặp nằm ở `implement/docs/reproduce.md`.
- Kết quả chạy lại sạch một cấu hình (I-04):
  - Bản clone mới cài đúng hướng dẫn và không phải sửa tay bước nào.
  - Nhưng tái lập `main-ssgnn-s1-5bb645af` trên GPU lệch 0,0236 F1 val, vượt dung sai đo được 0,0181 (`implement/results/reproduce/main-ssgnn-s1-5bb645af.json`).
  - Nguyên nhân là huấn luyện trên GPU không tất định: hai lần chạy lệch nhau ngay từ epoch 1.
  - Tiêu chí tái lập chưa đạt; nhóm đang chọn cách đóng (báo cáo I-04, mục 6).

**Nguồn:** `implement/docs/reproduce.md`.
