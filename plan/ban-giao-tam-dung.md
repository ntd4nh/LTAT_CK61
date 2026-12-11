# Bàn giao: sau đêm 10/12, cập nhật khi đóng X-01 và hoàn thiện slide (11/12)

Tệp này ghi trạng thái đồ án sau đêm 10/12, khi E-04 và các việc sau huấn luyện được đóng, để người hay AI agent làm tiếp không cần ngữ cảnh cũ. **Đọc tệp này trước, rồi đọc `AGENTS.md`.** Các bản trước nằm trong lịch sử Git của tệp.

## 1. Hiện trạng

**Phần triển khai đã xong.** Mọi việc cốt lõi về dữ liệu, mô hình, thí nghiệm, demo và tái lập đã ✅. Còn hai việc cốt lõi về trình bày, R-05 và R-06, đều 🟩 và cần người thật (mục 4).

- Lần chạy chính thức của E-04: lưới `full` trên GPU RTX 5060 Laptop, 7 giờ 54 phút máy. Registry sau E-04 có 76 dòng (12 dòng test); sau X-01 có 120 dòng (24 dòng test). `run_full --verify` đạt.
- **Tái lập (E-04 tiêu chí 3, I-04):** 5 lần chạy lặp `main-ssgnn-s1-5bb645af` cho F1 val 0,5964, 0,5923, 0,5982, 0,6134, 0,5855; dung sai đo được P 0,109, R 0,067, F1 0,044. Lần tái lập trên bản clone sạch (clone mới từ GitHub, cài đúng `implement/docs/reproduce.md`, không sửa tay bước nào): `trong_dung_sai`, mọi hiệu nằm trong dung sai đo được của chỉ số tương ứng.
- **X-01 (so 4 loại GNN, việc mở rộng):** ✅ xong ngày 11/12. Bốn GNN phổ biến đạt F1 test 0,4861–0,5165; cả 8 phép so với B2 và SS-GNN đều chưa thấy khác biệt rõ (báo cáo phần 4, mục 4.9; `implement/results/x01/`).
- **Phạm vi việc mở rộng (Danh chốt ngày 11/12):** đồ án chỉ cần vừa đủ phạm vi một đồ án môn học. Việc mở rộng dừng ở X-01 và X-06; không làm X-02, X-03, X-04, X-05, X-07. Kế hoạch không sửa.
- **Giao diện web cho demo (X-06):** ở gốc repo chạy `.\run-demo.ps1`; cần checkpoint final (mục 3).

**Kết quả chính trên test** (`implement/results/tables/main.md`; báo cáo phần 4, mục 4.4):

| Phương pháp | F1 câu lệnh | PR-AUC | F1 hợp đồng |
| --- | --- | --- | --- |
| SS-GNN | 0,5166 ± 0,0344 | 0,4611 ± 0,0380 | 0,5164 ± 0,0328 |
| B2 (không Tree-LSTM) | 0,5040 ± 0,0066 | 0,4562 ± 0,0203 | 0,5061 ± 0,0345 |
| B3 (không học trên đồ thị) | 0,4296 ± 0,0139 | 0,3666 ± 0,0157 | 0,4429 ± 0,0175 |
| B0a (mọi lời gọi) | 0,1963 | — | 0,1679 |
| B0b (gọi rồi ghi trạng thái) | 0,1754 | — | 0,1578 |
| B1 (Slither) | 0,1109 | — | 0,1614 |

- **Q1, Tree-LSTM:** chưa thấy khác biệt rõ. SS-GNN − B2 = 0,0122, khoảng [−0,0581; 0,0827]; hiệu này cũng nhỏ hơn mức dao động của GPU.
- **Q2, ngữ cảnh đồ thị:** có. SS-GNN − B3 = 0,0863, khoảng [0,0079; 0,1620], cận dưới sát 0.
- **Q3, so với luật:** có. SS-GNN hơn B0a 0,3177 và hơn B0b 0,3389.
- **Q4, so với Slither:** có trên nhãn SBP (0,4028). Nhưng theo nhãn chấm tay, Slither đứng đầu.
- **Q5, nhiễu nhãn:** rất lớn. F1 của SS-GNN theo nhãn tự động là 0,6239, theo nhãn chấm tay chỉ 0,0803. Phân tích lỗi xếp 82/120 lỗi vào nhóm thông tin nằm ngoài thân hàm.

**Trạng thái các việc sau huấn luyện** (bảng đầy đủ ở `plan/trang-thai-cong-viec.md`):

| Việc | Trạng thái | Đã có | Còn lại |
| --- | --- | --- | --- |
| E-04 | ✅ | Số liệu, nhận xét, tái lập trong dung sai đo được | — |
| E-05 | ✅ | 120 mẫu lỗi đã phân loại; `docs/reports/error-analysis.md` | — |
| R-03 | ✅ | Báo cáo và slide phần 4, có kết quả X-01 (mục 4.9) | — |
| I-04 | ✅ | Một lệnh chạy lại; `docs/reproduce.md`; dung sai GPU đo được | — |
| R-02 | ✅ | Báo cáo và slide phần 3 | — |
| X-06 | ✅ | Giao diện web cho demo | — |
| X-01 | ✅ | So 4 loại GNN như RQ3; `results/x01/`, báo cáo mục 4.9 | — |
| R-05 | 🟩 | `report/bao-cao.md` ghép xong, `build_report --check` 0 chỗ chờ | **Bản PDF** (người thật) |
| R-06 | 🟩 | Ngân hàng câu hỏi có số liệu; slide bốn phần đủ số | **Video demo** (người thật) |
| X-02, X-03, X-04, X-05, X-07 | 🟩 | — | Không làm: Danh chốt phạm vi ngày 11/12 (mục 1) |

- **Test:** `python -m pytest` trong `implement/` trên `main` sạch, không có `runs/`: 1648 passed, 4 skipped. Khi đóng X-01, trong thư mục làm việc có `runs/` thật: 1649 passed, 3 skipped. Test so trang web với CLI tự bỏ qua khi thiếu checkpoint; trên máy có checkpoint, `tests/test_demo_webapp.py` 14 passed.

## 2. Tái lập trên GPU đã đóng thế nào

- Huấn luyện trên GPU không tất định: hai lần chạy cùng cấu hình lệch nhau ngay từ epoch 1. Lần tái lập 1 lệch 0,0236 F1 val, vượt mức 0,005 đặt trong lệnh; mức đó dành cho dự đoán lại trên CPU.
- Nhóm đo dung sai bằng chạy lặp, theo quy tắc chốt trước khi chạy (`implement/docs/reproduce.md` mục 7): 5 lần cùng cấu hình, dung sai = 3·√2·s cho từng chỉ số, phán quyết là một lần tái lập mới, không chạy lại để lọt dung sai. Kế hoạch không phải sửa vì đã ghi "trong dung sai đã ghi (GPU)".
- Kết quả: 5 lần chạy lặp `main-ssgnn-s1-5bb645af` cho F1 val 0,5964, 0,5923, 0,5982, 0,6134, 0,5855; dung sai đo được P 0,109, R 0,067, F1 0,044. Lần tái lập trên bản clone sạch (clone mới từ GitHub, cài đúng `implement/docs/reproduce.md`, không sửa tay bước nào): `trong_dung_sai`, mọi hiệu nằm trong dung sai đo được của chỉ số tương ứng.
- Lệnh: `--reproduce <run_id> --repeats 5 --device cuda` (đo dung sai), `--reproduce <run_id> --device cuda` (tái lập). Tệp: `implement/results/tolerance-gpu.json`, `implement/results/reproduce/`.

## 3. Checkpoint final và các tệp ngoài Git

- **Checkpoint final:** run `tune-ssgnn-16-75f279ea`, tệp `implement/runs/tune-ssgnn-16-75f279ea/checkpoint.pt` (khoảng 1,9 MB), sha256 `8cc121aecabd26b767d13468e86bebde6338d25b0ce087362529607a0a6dc919` (`implement/results/final-checkpoint.json`). Tệp chỉ có trên máy huấn luyện (máy của Danh).
- **Cách lấy:** chép đúng đường dẫn đó sang máy khác, kiểm sha256, rồi chạy demo không kèm `--checkpoint` (`implement/docs/demo-guide.md` mục 8). Không có tệp thì dùng `implement/results/demo/` làm phương án dự phòng.
- **Cả thư mục `implement/runs/`** cần cho `--verify` và cho E-05 (`runs/analysis/`, có mã nên không lên Git). Muốn làm tiếp trên máy khác thì chép cả thư mục này, cùng `implement/results/vocab.json` (không lên Git).
- **Bản clone dùng để tái lập** nằm trên máy huấn luyện: lần 1 ở `LTAT_CK61-i04-clone` cạnh repo, lần 2 ở `C:\work\LTAT_CK61-repro`. Có thể xóa khi không cần.

## 4. Việc còn lại

Cần người thật:

- **R-06:** quay video demo theo kịch bản ở mục 4 của `implement/slides/README.md`, hoặc bản ngắn khoảng 3 phút cho người xem không chuyên ở `implement/slides/kich-ban-demo.md` (thay buổi diễn tập, theo yêu cầu của Danh ngày 11/12); xuất PDF của slide. Máy trình bày cần checkpoint final (mục 3); bước 4 của demo chạy kèm `--threshold 0.85`.
- **R-05:** xuất `implement/report/bao-cao.md` sang PDF (kế hoạch dự án vẫn ghi bản PDF là sản phẩm của R-05), rồi đóng R-05 theo mục 2 của `AGENTS.md`.
- **Thông tin định danh còn thiếu:** giảng viên hướng dẫn và ngày trình bày. Nhóm G05, mã môn học, mã đề tài, họ tên và MSSV đã có ở trang đầu báo cáo; bộ slide PPTX (`implement/slides/pptx/bao-cao-cuoi-ky.pptx`) cũng đã có các thông tin này, đủ số liệu thật và trang X-01; chỉ còn hai ô giữ chỗ GVHD và ngày. Sửa trong `build_bao_cao.py` rồi dựng lại, không sửa tay tệp PPTX.
- **Đọc lại nội dung do agent viết:** phần 4 (báo cáo và slide, cả mục 4.9 của X-01), mở đầu, kết luận và đối chiếu rubric.

Kết quả X-01 đã vào báo cáo (phần 4 mục 4.9, mở đầu, kết luận, rubric), slide markdown phần 4, bộ slide PPTX và `implement/docs/qa-bank.md` Q18; `implement/report/bao-cao.md` đã sinh lại. Ngân hàng câu hỏi có thêm Q25–Q32, câu hỏi nền tảng học máy (F1, ngưỡng τ, chia tập, bootstrap, "reentrancy đã cũ").

## 5. Không được làm

- Không tính chỉ số nào trên tập test ngoài các lần chạy đã ghi trong registry. Không gọi lại `run_full` trừ khi kèm `--verify` hoặc `--reproduce`. Không sửa tay `implement/results/registry.csv` hay `implement/configs/experiments/`.
- Không đưa lên Git: `implement/data/`, `implement/runs/`, checkpoint (`*.pt`), `implement/results/vocab.json`, mã của `sbp_dataset`, thông tin cá nhân.
- Không sửa kế hoạch (`plan/ke-hoach-du-an.md`) nếu người dùng không yêu cầu.
