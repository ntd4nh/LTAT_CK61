# Hoàn thiện đồ án LTAT_CK61, huấn luyện mô hình là bước cuối

Bạn làm việc trực tiếp trong repo `LTAT_CK61`, cho B – Trường. Nhóm giao Trường hoàn thiện toàn bộ đồ án, kể cả việc của A – Nhi và C – Danh. Báo cáo của những việc làm thay ghi người làm là "B – Trường (làm thay A – Nhi)" hoặc "B – Trường (làm thay C – Danh)".

Huấn luyện mô hình là bước cuối cùng, chỉ chạy sau khi mọi việc khác đã xong. Hãy làm cho đến khi đạt **trạng thái đích** dưới đây. Gặp lỗi thì tự sửa rồi chạy lại.

## Trạng thái đích

Khi phiên này kết thúc, việc còn lại chỉ là chạy huấn luyện:

1. Mọi việc không cần kết quả huấn luyện đã ✅ trên `main`, đi đúng quy trình ở mục 2 của AGENTS.md. Gồm: I-01, D-06 (kèm tag `data-v1`), I-02, E-02, E-03, D-07, D-09, D-08, R-01.
2. Các việc cần kết quả huấn luyện (E-04, E-05, I-03, I-04, R-02, R-03, R-05, R-06) đã xong mọi phần không phụ thuộc số liệu: mã, cấu hình, khung báo cáo, slide, và script tự điền số liệu.
3. Có **một lệnh PowerShell** chạy từ gốc repo, làm hết phần việc của máy từ huấn luyện đến bảng kết quả cuối. Lệnh phải chạy tiếp được nếu bị ngắt giữa chừng (yêu cầu ở mục 4).
4. Có tệp `prompt/prompt-sau-train.md`. Sau khi lệnh trên chạy xong, một phiên agent mới dùng tệp này để đóng các việc còn lại mà không cần ai quyết thêm (mục 5).

## 1. Cách làm việc

- **Đọc trước khi làm:**
  - `AGENTS.md`;
  - mục C của `plan/ke-hoach-trien-khai-nhom-3-nguoi.md`;
  - bảng trạng thái trên `origin/main`;
  - `plan/ban-giao-tam-dung.md` trên nhánh `task/D-06-dedup-split`. Tệp này do Danh viết; mục 2 của nó mô tả máy của Danh, không phải máy này;
  - `implement/README.md`;
  - `implement/docs/specs/model-eval-protocol.md` (P-04).
- **Chỉ hỏi Trường một lần, ở đầu phiên.** Gom mọi điểm thật sự cần Trường quyết mà prompt này chưa trả lời vào một lượt hỏi. Sau đó làm liên tục, không dừng lại hỏi nữa. Gặp lựa chọn mới thì chọn theo kế hoạch và P-04, rồi ghi [ĐX] vào mục 5 của báo cáo việc đó.
- **Mỗi việc đi đủ quy trình của AGENTS.md:** làm trên nhánh riêng; tự kiểm tra theo **từng** tiêu chí; viết báo cáo, tóm tắt, cập nhật trạng thái. Việc nào đạt thì gộp vào `main` và push ngay, để phiên có bị ngắt cũng không mất phần đã xong.
- **Dùng lại phần đã có.** Nếu có nhánh `task/...` hay `fix/...` đã push của việc đang làm, dùng tiếp nhánh đó, không làm lại từ đầu.
- **Lỗi ở việc đã ✅:** sửa trên nhánh `fix/<MÃ>-...` theo mục 3 của AGENTS.md.
- **Tiêu chí cần "người khác chạy lại":** clone mới vào một thư mục tạm, cài theo README, rồi chạy lại.
- **Repo đang để công khai.** Không đưa lên Git: `data/`, `runs/`, checkpoint, dữ liệu của tác giả, thông tin cá nhân. Không sửa hai tệp kế hoạch.
- **Không bịa số liệu.** Mọi con số trong báo cáo phải truy được về một tệp, một lệnh hoặc một `run_id`. Việc nào chưa đạt thì ghi đúng là chưa đạt, kèm lỗi và những gì đã thử, rồi làm tiếp các việc không phụ thuộc vào nó.
- **Tập test bị khóa suốt phiên này.** Không tính bất kỳ chỉ số nào trên test của `data-v1`; chỉ lệnh chạy chính thức ở mục 4 mới được đánh giá trên test (P-04 mục 5.2).
  - Ngoại lệ là những gì kế hoạch đã cho làm trên test: D-07 và D-09 lấy mẫu và chấm nhãn trên test; E-03 chạy Slither trên các hợp đồng thuộc test và ghi tỷ lệ chạy được.
  - Khi cần thử một đường chạy có bước test, dùng dữ liệu giả.

## 2. Xuất phát điểm, máy, dữ liệu và môi trường

- **Xuất phát điểm.** Lần kiểm tra gần nhất:
  - `origin/main` ở `6aa0375`: E-01 và G-04 đã xong; I-01, I-02, D-06, E-02 đang 🟩;
  - nhánh `task/D-06-dedup-split` có phần làm trước của D-06 (tách từ `13d5b89`).

  Fetch rồi lấy hiện trạng mới nhất làm căn cứ. Gộp `main` mới vào nhánh D-06 trước khi dùng.
- **Máy.** Chạy `python -m sbpvd.env_check --inventory`, rồi điền dòng của B vào `implement/docs/compute-inventory.md`. Từ đó quyết định dùng GPU hay CPU, và ước lượng RAM, đĩa cho từng bước. Khi làm G-04, máy này từng thiếu RAM (báo cáo G-04 mục 6), nên bước nào nặng phải đo RAM trước.
- **Dữ liệu** (không có trong Git):
  - máy này đã có `data/raw`, `data/variants`, `data/samples`, `data/compiled` chép từ máy Nhi, và `data/graphs` do G-04 xuất ra. Kiểm tra `data/graphs` bằng sha256 trong mục 4 của báo cáo G-04. Nếu chạy trên máy chưa có dữ liệu, lấy `data.rar` từ A – Nhi hoặc C – Danh, rồi làm theo mục 3 của tệp bàn giao và mục 4 của báo cáo G-04;
  - dựng lại các tệp còn thiếu theo mục 3 của tệp bàn giao:
    - `data/manifest.csv` mà D-06 cần: dựng từ `raw/` (111.047 tệp), so sha256 với báo cáo D-01, rồi chạy `collect --verify`. Khớp sha256 nghĩa là mã nguồn giống hệt D-01;
    - `sbp_hits.jsonl` mà D-08 cần.
- **Đĩa:** kiểm tra dung lượng trước mỗi bước sinh dữ liệu lớn. Giữ nguyên bản gốc; dùng lại các đầu ra đã xác minh.
- **Môi trường:**
  - nếu máy có GPU NVIDIA, cài PyTorch bản CUDA hợp với GPU, driver và PyG, rồi xác nhận bằng một batch có cả forward và backward trên GPU. Nếu không có GPU, dùng bản CPU;
  - ghi phiên bản vào `requirements-ml.txt` theo cách G-05 đã quy định;
  - chạy lại toàn bộ `python -m pytest`.

## 3. Các việc trước huấn luyện, theo thứ tự phụ thuộc

- **I-01:** `python -m sbpvd.scripts.smoke_mock` chạy thông từ đồ thị giả đến checkpoint, dự đoán và metrics hợp lệ.
- **D-06:**
  - chạy phần mã đã viết trên `data/graphs/*.jsonl`, `data/samples/*.jsonl` và `data/manifest.csv`, giữ các lựa chọn đã chốt trong báo cáo nháp. G-04 không chia tệp theo tập (báo cáo G-04 mục 5), nên D-06 ghi đồ thị đã chia ra `data/splits/`;
  - đo thời gian, RAM và kích thước nhóm lớn nhất. Nếu vượt RAM của máy, sửa cách đọc nhưng giữ nguyên kết quả chia;
  - kiểm tra rò rỉ giữa các tập; chứng minh chạy lại cùng seed cho cùng hash manifest;
  - gắn tag `data-v1` rồi push tag.
- **I-02, E-02, E-03:**
  - `python -m sbpvd.scripts.smoke_real` đi đúng chuỗi từ hợp đồng thật đến `metrics.json`;
  - làm các baseline B0a, B0b, và B1 (Slither chạy với đúng phiên bản solc);
  - phần "kiểm tra tay 10 cảnh báo" của E-03 do tác tử AI làm thì báo cáo ghi rõ là tác tử AI.
- **D-07, D-09:** viết `docs/specs/audit-protocol.md` theo thiết kế ở mục 4 của tệp bàn giao. Người chấm là tác tử AI:
  - viết một prompt cho người chấm: vai người chấm độc lập, giao thức, định nghĩa và tiêu chí của từng nhãn, ví dụ lấy từ đợt chấm thử trên fixture P-02;
  - hai tác tử con (mô hình mạnh nhất có sẵn, mức suy nghĩ cao nhất) chấm độc lập. Mỗi tác tử chỉ thấy phiếu chấm, không thấy lượt của tác tử kia, không thấy dự đoán của mô hình;
  - khóa lượt 1 bằng sha256 trước khi chạy lượt 2. Một tác tử thứ ba phân xử mọi bất đồng và ghi lý do;
  - cột `nguoi_cham` và báo cáo ghi rõ người chấm là tác tử AI. Báo cáo nói rõ kappa ở đây là mức đồng thuận giữa hai tác tử AI, không phải giữa hai người, và ghi chỗ khác kế hoạch vào mục 5.
- **D-08, R-01:** thống kê dữ liệu; báo cáo và slide phần dữ liệu.
- **Chuẩn bị cho phần sau huấn luyện:**
  - demo I-03 chạy được với checkpoint thử, và tự chuyển sang checkpoint final khi có;
  - viết xong mọi phần không cần số liệu của `docs/reports/experiments.md`, `docs/reports/error-analysis.md`, `docs/reproduce.md`, R-02, R-03, R-05 và R-06. Bảng và hình do script sinh từ registry;
  - hoàn tất phần còn nợ của R-04 nếu phần đó không cần số liệu E-04.

## 4. Lệnh huấn luyện duy nhất

Lệnh này là `python -m sbpvd.scripts.run_full` của I-04, kèm một tệp `.ps1` để gọi từ gốc repo. Yêu cầu:

- **Kiểm tra trước khi chạy:** môi trường; GPU nếu có; hash dữ liệu khớp tag `data-v1`; dung lượng đĩa. Giữ máy không ngủ trong lúc chạy.
- **Nạp dữ liệu vừa RAM:** `train.py` hiện dựng tensor cho toàn bộ train và val trong RAM. Đo trên `data-v1`; nếu vượt RAM hoặc VRAM của máy train, sửa đường nạp (ví dụ đọc theo lô) mà vẫn giữ đúng split, nhãn và giao thức.
- **Các bước, theo P-04 mục 6:**
  1. E4-tune trên lưới đã chọn.
  2. Chọn cấu hình final chỉ bằng kết quả validation, rồi ghi `final: true`.
  3. E4-main: SS-GNN, B2, B3 với seed 0, 1, 2; B0a, B0b, B1 chạy một lần.
  4. E4-break, rồi E5-audit.
  5. Tính khoảng bootstrap theo mục 7.4.
  6. Ghi registry; sinh bảng và hình cho `experiments.md`.
  7. Chạy lại demo với checkpoint final.
  8. Lấy mẫu cảnh báo nhầm và bỏ sót cho E-05 với seed cố định. Mỗi mẫu kèm span, đoạn mã và nhãn.
  9. Ghi `results/DONE.json` và in ra bước tiếp theo.

  Nếu chạy trên GPU, thêm một lần chạy lặp một cấu hình để đo dung sai (P-04 mục 4.4).
- **Chọn lưới:** lệnh có tham số chọn lưới đầy đủ hoặc lưới thu gọn của P-04 mục 6.1. Nếu dùng lưới thu gọn, ghi rõ trong registry và trong báo cáo.
- **Chạy tiếp sau khi bị ngắt:**
  - sau mỗi epoch, ghi đủ trạng thái để chạy tiếp mà kết quả trên CPU giống hệt khi chạy liền một mạch: trọng số, trạng thái Adam, mọi trạng thái ngẫu nhiên, trọng số tốt nhất, bộ đếm dừng sớm, nhật ký;
  - chạy lại đúng lệnh đó thì bỏ qua các run đã xong và chạy tiếp run đang dở;
  - `train.py` hiện chỉ ghi checkpoint khi xong cả run, và chỉ kiểm tra thư mục run *sau* khi train xong. Sửa cả hai trên nhánh `fix/M-03-...`.
- **Khóa test trong mã:** từ chối đánh giá trên test nếu cấu hình không `final`, hoặc nếu cặp (phương pháp, seed) đã có dòng test trong registry.
- **Theo dõi:** ghi nhật ký ra tệp; in ra run đang chạy, epoch hiện tại và thời gian còn lại ước tính.
- **Chạy trên máy khác.** Nếu máy này không có GPU, hoặc thời gian ước tính quá dài, `docs/reproduce.md` phải hướng dẫn chạy lệnh trên một máy khác, ví dụ máy RTX 5060 của Danh. Hướng dẫn gồm: dựng lại hoặc chuyển `data/splits/` và các tệp cần thiết; kiểm tra hash khớp `data-v1` trước khi chạy.
- **Thử trước khi bàn giao:**
  - chạy trọn lệnh trên dữ liệu giả, kể cả bước test, tới khi có `DONE.json` và bảng kết quả;
  - trên dữ liệu giả và CPU, ngắt giữa chừng rồi chạy lại; kết quả phải giống hệt lần chạy liền một mạch;
  - trên dữ liệu thật, chạy một lượt SS-GNN một epoch trên train và val đầy đủ, với split manifest thật và một run ID riêng. Nạp lại checkpoint, dự đoán trên val, chạy validator và E-01. Không đụng đến test, và ghi rõ đây là lượt kiểm tra kỹ thuật;
  - đo thời gian một epoch trên dữ liệu thật bằng thiết bị sẽ dùng để train, rồi ước tính tổng thời gian cho từng lưới.

## 5. Prompt sau huấn luyện

Viết `prompt/prompt-sau-train.md` sao cho một phiên agent mới, không có ngữ cảnh của phiên này, vẫn làm xong được các việc sau:

- kiểm tra `DONE.json` và registry, đối chiếu từng con số với `run_id`;
- E-05: tác tử AI phân loại nguyên nhân cho từng mẫu theo tiêu chí của E-05; báo cáo ghi rõ là tác tử AI;
- điền phần nhận xét của E-04, R-02, R-03, R-05, R-06;
- chốt I-03 với checkpoint final;
- I-04: clone mới repo, chạy lại một cấu hình chính, so kết quả với registry;
- đóng từng việc theo mục 2 của AGENTS.md và in thông báo cho nhóm;
- liệt kê các việc mở rộng X-xx đã đủ điều kiện, nhưng không chạy, vì chúng cần huấn luyện thêm.

Nếu máy có Claude Code CLI, thêm vào lệnh ở mục 4 một tùy chọn, mặc định tắt, để khi huấn luyện xong thì tự mở một phiên không tương tác chạy prompt này. Phiên đó chỉ được cấp đúng những quyền nó cần.

## 6. Kết thúc phiên

Chỉ kết luận **SẴN SÀNG TRAIN** khi mục 1–3 của trạng thái đích đều đạt và mọi phép thử ở mục 4 đều qua. Khi đó, gửi cho Trường:

- lệnh PowerShell chạy từ gốc repo, sao chép được nguyên văn, cho từng lưới, kèm thời gian ước tính trên máy này;
- bảng các việc, chia ba nhóm: đã ✅, chờ huấn luyện, chưa đạt (kèm lý do);
- kết quả `python -m pytest` và liên kết tới minh chứng;
- thông báo cho nhóm chat theo mục 6 của AGENTS.md.

Nếu còn chỗ chặn, kết luận **CHƯA SẴN SÀNG**: nêu lỗi cụ thể, những gì đã thử và đúng hành động cần làm để đi tiếp.

Cuối phiên, cập nhật `plan/ban-giao-tam-dung.md` cho khớp với hiện trạng.
