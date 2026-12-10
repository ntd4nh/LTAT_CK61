# Bàn giao: sau lần huấn luyện chính thức

Tệp này ghi lại trạng thái của đồ án sau lần huấn luyện chính thức và phiên làm theo `prompt/prompt-sau-train.md`, để người hay AI agent làm tiếp không cần ngữ cảnh cũ. **Đọc tệp này trước, rồi đọc `AGENTS.md`.** Bản trước, "sẵn sàng huấn luyện", nằm trong lịch sử Git của tệp.

## 1. Hiện trạng

**Lần chạy chính thức đã xong.**

- Chạy lưới `full` trên GPU NVIDIA GeForce RTX 5060 Laptop. Lệnh bị ngắt ba lần rồi chạy tiếp, tổng 7 giờ 54 phút máy.
- Registry có 76 dòng, trong đó 12 dòng test. `run_full --verify` đạt.
- Kết quả đã lên Git: `implement/results/`, `implement/configs/experiments/`. Chi tiết ở `plan/bao-cao-viec/E-04.md`.

**Kết quả chính trên test** (`implement/results/tables/main.md`; báo cáo phần 4, mục 4.4):

| Phương pháp | F1 câu lệnh | PR-AUC | F1 hợp đồng |
| --- | --- | --- | --- |
| SS-GNN | 0,5166 ± 0,0344 | 0,4611 ± 0,0380 | 0,5164 ± 0,0328 |
| B2 (không Tree-LSTM) | 0,5040 ± 0,0066 | 0,4562 ± 0,0203 | 0,5061 ± 0,0345 |
| B3 (không học trên đồ thị) | 0,4296 ± 0,0139 | 0,3666 ± 0,0157 | 0,4429 ± 0,0175 |
| B0a (mọi lời gọi) | 0,1963 | — | 0,1679 |
| B0b (gọi rồi ghi trạng thái) | 0,1754 | — | 0,1578 |
| B1 (Slither) | 0,1109 | — | 0,1614 |

- **Q1, Tree-LSTM:** chưa thấy khác biệt rõ. SS-GNN − B2 = 0,0122, khoảng [−0,0581; 0,0827]. Chưa đủ bằng chứng là Tree-LSTM giúp ích.
- **Q2, ngữ cảnh đồ thị:** có. SS-GNN − B3 = 0,0863, khoảng [0,0079; 0,1620], cận dưới sát 0.
- **Q3, so với luật:** có. SS-GNN hơn B0a 0,3177 và hơn B0b 0,3389.
- **Q4, so với Slither:** có trên nhãn SBP (0,4028). Nhưng theo nhãn chấm tay, Slither đứng đầu.
- **Q5, nhiễu nhãn:** rất lớn. F1 của SS-GNN theo nhãn tự động là 0,6239, theo nhãn chấm tay chỉ 0,0803. Phân tích lỗi xếp 82/120 lỗi vào nhóm thông tin nằm ngoài thân hàm.

**Trạng thái các việc sau huấn luyện.** Mọi phần đã nằm trên `main`.

| Việc | Trạng thái | Đã có | Còn chờ |
| --- | --- | --- | --- |
| E-04 | 🟦 | Số liệu, nhận xét mục 2–6 của `experiments.md`, báo cáo | **Tiêu chí 3 (tái lập trong dung sai) chưa đạt**: nhóm chọn cách đóng (mục 2) |
| I-04 | ⬜ | Đã tái lập `main-ssgnn-s1-5bb645af` trên bản clone sạch: không sửa tay bước nào, nhưng kết quả `khac` | Như E-04 |
| I-03 | ✅ (bổ sung) | Demo với checkpoint final; `docs/demo-guide.md` mục 8 | — |
| E-05 | ⬜ | 120 mẫu lỗi do tác tử AI phân loại; `docs/reports/error-analysis.md`; `experiments.md` mục 9 | E-04 ✅ |
| R-03 | ⬜ | Báo cáo và slide phần 4 đủ bảng, nhận xét Q1–Q5, ưu và nhược điểm | E-04 ✅ |
| R-02 | ⬜ | Báo cáo và slide phần 3 đủ B1, điểm demo, phân tích lỗi | E-05 ✅ |
| R-06 | ⬜ | Ngân hàng câu hỏi có số liệu; slide bốn phần không còn chỗ chờ | R-02, R-03 ✅; **buổi diễn tập** (người thật) |
| R-05 | ⬜ | `report/bao-cao.md` ghép xong, `build_report --check` 0 chỗ chờ | R-02, R-03, E-05 ✅; **bản PDF** (người thật) |

- Các việc ⬜ ở trên đã làm đủ nội dung như "chuẩn bị trước". Chúng chỉ đổi trạng thái theo thứ tự phụ thuộc khi E-04 ✅; khi đó mỗi việc tự kiểm lại theo mục 2 của `AGENTS.md`.
- **Test:** `python -m pytest` trong `implement/` trên `main` sau lần gộp cuối: 1632 passed, 3 skipped.

## 2. Nhóm cần quyết: cách đóng E-04 và I-04

**Vì sao chưa đạt.** Huấn luyện trên GPU không tất định.

- Bản clone sạch dùng đúng cấu hình, dữ liệu, máy, GPU và loại CPU. Dù vậy, train loss đã lệch 7,1·10⁻⁶ ngay ở epoch 1.
- Kết quả cuối lệch 0,0236 F1 validation, vượt dung sai đặt trong lệnh (0,005) và vượt cả độ lệch đo được giữa hai lần chạy (0,0181, `implement/results/tolerance.json`).
- Lần tái lập chỉ chạy một lần, không chạy lại để lọt dung sai. Chi tiết ở báo cáo E-04 mục 6 và báo cáo I-04.

**Ba cách:**

| Cách | Làm gì | Hệ quả |
| --- | --- | --- |
| 1 | Đo dung sai GPU bằng nhiều lần chạy lặp cấu hình final (ví dụ 5 lần, lấy độ lệch lớn nhất), rồi ghi dung sai đó vào tiêu chí | Không chạy lại test, các việc sau giữ nguyên. Cần: người dùng yêu cầu sửa tiêu chí trong `plan/ke-hoach-du-an.md`, và thêm lệnh chạy lặp (hiện `run_full` chỉ có một run lặp). Mỗi run SS-GNN mất khoảng 8–13 phút trên GPU này (run lặp 485,8 giây; lần tái lập khoảng 13 phút) |
| 2 | Huấn luyện lại toàn bộ trên CPU, nơi tái lập trùng khớp được (cùng loại CPU, cùng số luồng) | Lưới `reduced` ước tính khoảng 13,8 giờ ở 30 epoch mỗi run, đo bằng `-Check` với 4 luồng CPU; tệp ngoài Git, ở `implement/data/_e04-preflight/9683fa7-cpu4-e474cc2f/`. Phải chạy lại test, mà khóa test từ chối mọi (phương pháp, seed) đã có dòng test, nên cần nhóm quyết cách xử lý registry cũ. Mọi số ở E-05, R-02, R-03, R-05, R-06 phải làm lại |
| 3 | Bật thuật toán tất định của PyTorch trên GPU rồi chạy lại | Cần sửa mã; có thể chậm hơn, và có phép tính không có bản tất định. Hệ quả với test và các việc sau giống cách 2 |

**Đề xuất của agent [ĐX]:** cách 1. Cách này rẻ nhất và không đụng tới tập test đã khóa. Nó đổi tiêu chí trong kế hoạch, nên cần nhóm đồng ý.

## 3. Checkpoint final và các tệp ngoài Git

- **Checkpoint final:** run `tune-ssgnn-16-75f279ea`, tệp `implement/runs/tune-ssgnn-16-75f279ea/checkpoint.pt` (khoảng 1,9 MB), sha256 `8cc121aecabd26b767d13468e86bebde6338d25b0ce087362529607a0a6dc919` (`implement/results/final-checkpoint.json`). Tệp chỉ có trên máy huấn luyện (máy của Danh).
- **Cách lấy:** chép đúng đường dẫn đó sang máy khác, kiểm sha256, rồi chạy demo không kèm `--checkpoint` (`implement/docs/demo-guide.md` mục 8). Chỉ cần tệp `checkpoint.pt`. Không có tệp thì dùng `implement/results/demo/` làm phương án dự phòng.
- **Cả thư mục `implement/runs/`** cần cho `--verify` (checkpoint và dự đoán của mọi run) và cho E-05 (`runs/analysis/`, có mã nên không lên Git). Muốn làm tiếp trên máy khác thì chép cả thư mục này, cùng `implement/results/vocab.json` (không lên Git).
- **Bản clone dùng cho I-04** nằm ở thư mục `LTAT_CK61-i04-clone` cạnh repo, trên máy huấn luyện. Có thể xóa khi không cần.

## 4. Việc cần người thật

- **Quyết định ở mục 2.**
- **R-06:** một buổi diễn tập có demo, theo danh sách ở mục 4 của `implement/slides/README.md`.
  - Máy trình bày cần checkpoint final (mục 3).
  - Bước 4 của demo chạy kèm `--threshold 0.85`.
- **R-05:** xuất `implement/report/bao-cao.md` sang PDF, rồi đóng R-05 theo mục 2 của `AGENTS.md`. Chỉ đóng được khi R-02, R-03, E-05 đã ✅.
- **Đọc lại nội dung do agent viết:** phần 4 (báo cáo và slide), mở đầu, kết luận và đối chiếu rubric.

## 5. Việc mở rộng X-xx

**Chưa việc nào 🟩.** Theo mục 4c của `AGENTS.md`, việc mở rộng 🟩 khi mọi mã ở cột "Cần xong trước" đã ✅. Mọi việc X-xx đều cần E-04, mà E-04 còn 🟦. X-01 chỉ cần E-04, nên chuyển 🟩 ngay khi E-04 ✅. Việc mở rộng không được làm chậm việc cốt lõi: việc cốt lõi được mở khóa cùng lúc (E-05, R-03, I-04) làm trước.

**X-01 (điểm cộng)** đã có mã và cấu hình (`implement/configs/model/rq3-*.yaml`).

- Lệnh chạy khi được phép: `.\run-full.ps1 -X01 -Grid reduced` (Linux: `./run-full.sh --x01 --grid reduced`).
- Lệnh từ chối chạy khi chưa có `implement/results/DONE.json`. Kết quả ghi ở `implement/results/x01/`; sau đó chạy `--verify` lần nữa.
- **Ước tính** (`estimate_seconds.x01-reduced` của `-Check` trên RTX 5060 Laptop; tệp ngoài Git ở `implement/data/_e04-preflight/9683fa7-rtx5060-cu132/results/check/technical-check.json`):
  - 2.330,7 giây ở 11 epoch;
  - 4.029,3 giây ở 30 epoch;
  - 10.287,5 giây ở 100 epoch.
- Trong Git chỉ có `implement/results/check/technical-check.json`, và tệp này không có mục `x01-reduced`.

## 6. Không được làm

- Không tính chỉ số nào trên tập test ngoài lần chạy chính thức. Không gọi lại `run_full` trừ khi kèm `--verify`, `--reproduce`, hoặc `--x01` khi X-01 đã 🟩. Không sửa tay `implement/results/registry.csv` hay `implement/configs/experiments/`.
- Không đưa lên Git: `implement/data/`, `implement/runs/`, checkpoint (`*.pt`), `implement/results/vocab.json`, mã của `sbp_dataset`, thông tin cá nhân.
- Không sửa kế hoạch (`plan/ke-hoach-du-an.md`) nếu người dùng không yêu cầu.
