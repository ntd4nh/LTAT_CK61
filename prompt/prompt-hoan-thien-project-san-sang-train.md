# Hoàn thiện đồ án LTAT_CK61 đến mức chỉ còn chờ huấn luyện

Bạn làm trực tiếp trong repo `LTAT_CK61` cho tôi, C – Danh. Trong phạm vi prompt này, tôi giao bạn làm cả việc của A – Nhi và B – Trường. Báo cáo của những việc đó ghi người làm là "C – Danh (làm thay A – Nhi)" hoặc "C – Danh (làm thay B – Trường)". Hãy làm cho đến khi đạt **trạng thái đích** dưới đây; gặp lỗi thì tự sửa và chạy lại.

## Trạng thái đích

Khi phiên này kết thúc, phần còn lại của đồ án chỉ là chạy huấn luyện. Cụ thể:

1. Mọi việc không cần kết quả huấn luyện đã ✅ trên `main`, theo đúng quy trình ở mục 2 của AGENTS.md. Đó là I-01, G-04, D-06 (kèm tag `data-v1`), I-02, E-02, E-03, D-07, D-09, D-08 và R-01.
2. Các việc cần kết quả huấn luyện (E-04, E-05, I-03, I-04, R-02, R-03, R-05, R-06) đã làm xong mọi phần không phụ thuộc số liệu: mã, cấu hình, khung báo cáo, slide, và script tự điền số liệu.
3. Có **một lệnh PowerShell** chạy từ gốc repo, làm toàn bộ phần việc của máy, từ huấn luyện đến bảng kết quả cuối. Lệnh này phải chạy tiếp được sau khi bị ngắt (yêu cầu chi tiết ở mục 4).
4. Có tệp `prompt/prompt-sau-train.md`. Sau khi lệnh trên chạy xong, một phiên agent khác dùng prompt này để đóng các việc còn lại mà không cần tôi quyết thêm gì (xem mục 5).

## 1. Cách làm việc

- **Đọc trước khi làm:**
  - `AGENTS.md`;
  - mục C của `plan/ke-hoach-trien-khai-nhom-3-nguoi.md`;
  - bảng trạng thái trên `origin/main`;
  - `plan/ban-giao-tam-dung.md` trên nhánh `task/D-06-dedup-split`;
  - `implement/README.md`;
  - `implement/docs/specs/model-eval-protocol.md` (P-04);
  - bộ nhớ của agent trên máy này.
- **Chỉ hỏi một lần, ở đầu phiên.** Gom mọi điểm thật sự cần tôi quyết mà prompt này và bộ nhớ chưa trả lời vào một lượt hỏi. Sau đó làm liên tục, không dừng lại để hỏi. Gặp lựa chọn mới thì chọn theo kế hoạch và P-04, rồi ghi [ĐX] vào mục 5 của báo cáo việc đó.
- **Mỗi việc đi đủ quy trình của AGENTS.md:**
  - làm trên nhánh riêng;
  - tự kiểm tra theo **từng** tiêu chí hoàn thành;
  - viết báo cáo, tóm tắt cho nhóm, cập nhật trạng thái;
  - gộp vào `main` và push ngay khi việc đạt, để phiên có bị ngắt cũng không mất phần đã xong.
- **Lỗi ở việc đã ✅:** sửa trên nhánh `fix/<MÃ>-...` theo mục 3 của AGENTS.md.
- **Tiêu chí cần "người khác chạy lại":** làm như AGENTS.md hướng dẫn, tức clone mới vào một thư mục tạm rồi chạy lại từ đầu.
- **Repo đang để công khai.** Không đưa lên Git các thư mục `data/`, `runs/`, checkpoint, dữ liệu của tác giả hay bất kỳ thông tin cá nhân nào. Không sửa hai tệp kế hoạch.
- **Không bịa số liệu.** Mọi con số trong báo cáo phải truy được về một tệp, một lệnh hoặc một `run_id`. Việc nào chưa đạt thì ghi đúng là chưa đạt, nêu lỗi và những gì đã thử, rồi làm tiếp các việc không phụ thuộc vào nó.
- **Tập test bị khóa trong suốt phiên này.** Không tính bất kỳ chỉ số nào trên test của `data-v1`; chỉ lệnh chạy chính thức ở mục 4 mới được đánh giá trên test (P-04 mục 5.2).
  - Ngoại lệ là những việc kế hoạch đã cho làm trên test: D-07 và D-09 lấy mẫu và chấm nhãn trên test; E-03 chạy Slither trên các hợp đồng thuộc test và ghi tỷ lệ chạy được.
  - Khi cần thử một đường chạy có bước test, dùng dữ liệu giả.

## 2. Xuất phát điểm, dữ liệu và môi trường

- **Xuất phát điểm.** Lần kiểm tra gần nhất:
  - `origin/main` ở `5831710`: E-01 đã xong; I-01 và G-04 đang 🟩;
  - nhánh `task/D-06-dedup-split` ở `03cc049`, tách ra từ `13d5b89`, chứa phần làm trước của D-06.

  Fetch rồi lấy hiện trạng mới nhất làm căn cứ. Gộp `main` mới vào nhánh D-06 trước khi dùng.
- **Khôi phục dữ liệu** theo mục 2 và 3 của tệp bàn giao:
  - dùng bản Nhi đã giải nén ở `implement/data/_from_nhi/`;
  - dựng lại `manifest.csv` (111.047 tệp), so sha256 với báo cáo D-01, rồi chạy `collect --verify`;
  - dựng lại cache biên dịch của D-02 và tệp `sbp_hits.jsonl`;
  - chạy kiểm tra của D-05. Kết quả phải khớp: 1.101.072 mẫu, 16.807 nhãn dương, 197.048 lời gọi ánh xạ đúng một nút, 0 lỗi validator. Nếu có sai khác, tìm nguyên nhân trước khi đi tiếp.
- **Dung lượng đĩa:** kiểm tra trước mỗi bước sinh dữ liệu lớn. Giữ nguyên bản gốc và dùng lại các đầu ra đã xác minh.
- **Môi trường:**
  - cài PyTorch bản CUDA hợp với RTX 5060 (CUDA 12.8 trở lên), với driver hiện có và với PyG;
  - ghi phiên bản vào `requirements-ml.txt` theo cách G-05 đã quy định;
  - xác nhận bằng một batch chạy cả forward lẫn backward trên GPU;
  - chạy lại toàn bộ `python -m pytest`.

## 3. Các việc trước huấn luyện, theo thứ tự phụ thuộc

- **I-01:** lệnh `python -m sbpvd.scripts.smoke_mock` chạy thông từ đồ thị giả đến checkpoint, dự đoán và metrics hợp lệ.
- **G-04:**
  - nối exporter vào `compile_for_export` của D-02; kiểm tra với dự án nhiều tệp và với mẫu biến thể;
  - exporter hiện đọc toàn bộ JSONL vào RAM, giữ cả danh sách đồ thị lẫn cache AST. Đo trên một phần nhỏ của dữ liệu thật, rồi sửa để chạy hết corpus trong 15 GB RAM của máy này;
  - đối chiếu số đồ thị, lý do bỏ mẫu và số nhãn dương theo tiêu chí của G-04.
- **D-06:**
  - chạy mã đã viết trên đồ thị thật, giữ các lựa chọn đã chốt trong báo cáo nháp; đo thời gian chạy và kích thước nhóm lớn nhất;
  - kiểm tra rò rỉ giữa các tập; chứng minh chạy lại cùng seed ra cùng hash manifest;
  - gắn tag `data-v1` rồi push tag.
- **I-02, E-02, E-03:**
  - lệnh `python -m sbpvd.scripts.smoke_real` đi đúng chuỗi từ hợp đồng thật đến `metrics.json`;
  - làm baseline B0a, B0b, và B1 (Slither chạy với đúng phiên bản solc);
  - phần "kiểm tra tay 10 cảnh báo" của E-03 do tác tử AI làm, và báo cáo ghi rõ người kiểm tra là tác tử AI.
- **D-07, D-09:** viết `docs/specs/audit-protocol.md` theo thiết kế ở mục 4 của tệp bàn giao. Người chấm là tác tử AI:
  - viết một prompt cho người chấm, gồm: vai trò người chấm độc lập, giao thức, định nghĩa và tiêu chí của từng nhãn, ví dụ lấy từ đợt chấm thử trên fixture P-02;
  - cho hai tác tử con (Opus 5.5, effort max) chấm độc lập. Mỗi tác tử chỉ thấy phiếu chấm: không thấy lượt của tác tử kia, không thấy dự đoán của mô hình;
  - khóa lượt 1 bằng sha256 trước khi chạy lượt 2; tác tử thứ ba phân xử mọi bất đồng và ghi lý do;
  - cột `nguoi_cham` và báo cáo ghi rõ người chấm là tác tử AI. Báo cáo cũng nói rõ kappa ở đây là mức đồng thuận giữa hai tác tử AI, không phải giữa hai người, và ghi chỗ khác kế hoạch vào mục 5.
- **D-08, R-01:** thống kê dữ liệu; viết báo cáo và slide phần dữ liệu.
- **Chuẩn bị cho phần sau huấn luyện:**
  - demo I-03 chạy được với checkpoint thử, và tự chuyển sang checkpoint final khi đã có;
  - viết xong mọi phần không cần số liệu của `docs/reports/experiments.md`, `docs/reports/error-analysis.md`, `docs/reproduce.md`, R-02, R-03, R-05 và R-06. Bảng và hình do script sinh ra từ registry;
  - hoàn tất phần còn nợ của R-04 nếu phần đó không cần số liệu E-04.

## 4. Lệnh huấn luyện duy nhất

Lệnh này là `python -m sbpvd.scripts.run_full` của I-04, kèm một tệp `.ps1` để gọi từ gốc repo. Yêu cầu:

- **Kiểm tra trước khi chạy:** môi trường, GPU, hash dữ liệu khớp với tag `data-v1`, dung lượng đĩa. Giữ máy không ngủ trong suốt lúc chạy.
- **Các bước, theo thứ tự ở P-04 mục 6:**
  1. E4-tune trên lưới đã chọn.
  2. Chọn cấu hình final chỉ dựa vào kết quả validation, rồi ghi `final: true`.
  3. E4-main: SS-GNN, B2, B3 với seed 0, 1, 2; B0a, B0b, B1 mỗi loại chạy một lần.
  4. E4-break, rồi E5-audit.
  5. Tính khoảng bootstrap theo mục 7.4.
  6. Ghi registry; sinh bảng và hình cho `experiments.md`.
  7. Chạy lại demo với checkpoint final.
  8. Lấy mẫu cảnh báo nhầm và bỏ sót cho E-05 với seed cố định, mỗi mẫu kèm span, đoạn mã và nhãn.
  9. Ghi `results/DONE.json` và in ra bước tiếp theo.

  Ngoài ra, chạy lặp lại một cấu hình trên GPU để đo dung sai, theo P-04 mục 4.4.
- **Chọn lưới:** lệnh có tham số chọn lưới đầy đủ hoặc lưới thu gọn của P-04 mục 6.1. Nếu dùng lưới thu gọn thì ghi rõ trong registry và trong báo cáo.
- **Chạy tiếp được sau khi bị ngắt:**
  - sau mỗi epoch, ghi đủ trạng thái để chạy tiếp mà kết quả giống hệt chạy liên tục trên CPU: trọng số, trạng thái Adam, mọi trạng thái ngẫu nhiên, trọng số tốt nhất, bộ đếm dừng sớm và nhật ký;
  - chạy lại đúng lệnh cũ thì bỏ qua các run đã xong và chạy tiếp run đang dở;
  - `train.py` hiện chỉ ghi checkpoint khi xong cả run, và chỉ kiểm tra thư mục run *sau* khi train. Sửa cả hai trên nhánh `fix/M-03-...`.
- **Khóa test ngay trong mã:** từ chối đánh giá trên test với cấu hình không có `final: true`, và với cặp (phương pháp, seed) đã có dòng test trong registry.
- **Theo dõi:** ghi nhật ký ra tệp; in ra run đang chạy, epoch hiện tại và thời gian còn lại ước tính.
- **Thử trước khi bàn giao:**
  - chạy trọn lệnh trên dữ liệu giả, kể cả bước test, tới khi có `DONE.json` và bảng kết quả;
  - trên dữ liệu giả và CPU, ngắt giữa chừng rồi chạy lại; kết quả phải giống hệt lần chạy không bị ngắt;
  - trên dữ liệu thật, chạy một lượt SS-GNN một epoch trên train và val đầy đủ, với `--device cuda`, split manifest thật và một run ID riêng. Nạp lại checkpoint, dự đoán trên val, chạy validator và E-01. Không đụng đến test, và ghi rõ đây là lượt kiểm tra kỹ thuật;
  - đo thời gian một epoch trên dữ liệu thật, cả GPU lẫn CPU, rồi ước tính tổng thời gian cho từng lưới.

## 5. Prompt sau huấn luyện

Viết `prompt/prompt-sau-train.md` sao cho một phiên agent mới, không có ngữ cảnh của phiên này, vẫn làm xong được các việc sau:

- kiểm tra `DONE.json` và registry; đối chiếu từng con số với `run_id` của nó;
- E-05: tác tử AI phân loại nguyên nhân cho từng mẫu theo tiêu chí của E-05, và báo cáo ghi rõ người phân loại là tác tử AI;
- điền phần nhận xét của E-04, R-02, R-03, R-05, R-06;
- chốt I-03 với checkpoint final;
- I-04: clone mới repo, chạy lại một cấu hình chính và so kết quả với registry;
- đóng từng việc theo mục 2 của AGENTS.md và in thông báo cho nhóm;
- liệt kê các việc mở rộng X-xx đã đủ điều kiện nhưng không chạy chúng, vì chúng cần huấn luyện thêm.

Nếu máy có Claude Code CLI, thêm vào lệnh ở mục 4 một tùy chọn, mặc định tắt, để tự mở một phiên không tương tác chạy prompt này khi huấn luyện xong. Phiên đó chỉ được cấp đúng những quyền cần dùng.

## 6. Kết thúc phiên

Chỉ kết luận **SẴN SÀNG TRAIN** khi mục 1–3 của trạng thái đích đều đạt và mọi phép thử ở mục 4 đều qua. Khi đó, gửi cho tôi:

- lệnh PowerShell chạy từ gốc repo, sao chép được nguyên văn, cho từng lưới, kèm thời gian ước tính của mỗi lưới;
- bảng các việc, chia ba nhóm: đã ✅, đang chờ huấn luyện, chưa đạt (kèm lý do);
- kết quả `python -m pytest` và liên kết tới các minh chứng.

Nếu vẫn còn chỗ chặn, kết luận **CHƯA SẴN SÀNG**, nêu lỗi cụ thể, những gì đã thử, và đúng hành động cần làm để đi tiếp.

Cuối phiên, cập nhật `plan/ban-giao-tam-dung.md` cho khớp với hiện trạng.
