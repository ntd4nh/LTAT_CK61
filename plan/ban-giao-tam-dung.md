# Bàn giao: hiện trạng sau các việc mở rộng X-08, X-05, X-04, X-09 (18/12)

Tệp này ghi trạng thái đồ án để người hay AI agent làm tiếp không cần ngữ cảnh cũ. **Đọc tệp này trước, rồi đọc `AGENTS.md`.** Các bản trước nằm trong lịch sử Git của tệp.

## 1. Hiện trạng

**Phần triển khai cốt lõi đã xong.** Mọi việc cốt lõi về dữ liệu, mô hình, thí nghiệm, demo và tái lập đã ✅, cùng các việc mở rộng X-01, X-06, X-08, X-05, X-04 (mục 1a) và X-09. Còn R-05 và R-06, đều 🟩, mỗi việc chờ một sản phẩm cần người thật làm (mục 4).

- Trang demo viết lại theo hướng "cho xem kết quả" ở nhánh `task/R-06-demo-ket-qua`, gộp vào `main` (nhật ký dòng 124). Sau đó đổi tình huống 3, 4, thêm nút "Vá lỗi", nhật ký mô hình và kịch bản video (nhật ký dòng 133); chi tiết ở `plan/ban-giao-R-06-demo.md`.
- X-08, X-05, X-04 (đặc tả, mã, kết quả) làm ở nhánh `task/X-05-dac-ta-mo-rong`, Danh duyệt và đã gộp vào `main` (nhật ký dòng 125–132). Nhánh làm ở worktree `C:\work\LTAT_CK61-x05`; `implement/data` và `implement/runs` ở đó là junction sang cây chính.
- **Phạm vi mở rộng:** ngày 11/12 Danh chốt dừng ở X-01 và X-06. Ngày 17/12 Danh mở lại cho X-05, X-04 và việc mới X-08; X-02, X-03, X-07 vẫn không làm. Kế hoạch chỉ sửa ở mục 6.9 (thêm X-08, ghi chú phạm vi).
- **Lần chạy chính thức E-04:** lưới `full` trên GPU RTX 5060 Laptop, 7 giờ 54 phút máy. Registry có 120 dòng (24 dòng test) sau X-01, 184 dòng (41 dòng test) sau X-08, X-05, X-04, 186 dòng (42 dòng test) sau X-09; `run_full --verify` đạt.
- **Tái lập trên GPU đã đóng:** dung sai đo bằng 5 lần chạy lặp (P 0,109, R 0,067, F1 0,044); lần tái lập trên bản clone sạch cho kết quả `trong_dung_sai`. Quy tắc ở `implement/docs/reproduce.md` mục 7, tệp ở `implement/results/tolerance-gpu.json` và `implement/results/reproduce/`.
- **Test:** chạy `python -m pytest` trong `implement/` trên máy của Danh, có `runs/` thật: 1821 passed, 3 skipped (ba test cần sklearn, Slither hoặc dữ liệu thật). Chạy hết khoảng 3 phút. Trên máy không có checkpoint, các test cần checkpoint tự bỏ qua.

**Kết quả chính trên test** (`implement/results/tables/main.md`; báo cáo phần 4, mục 4.4):

| Phương pháp | F1 câu lệnh | PR-AUC | F1 hợp đồng |
| --- | --- | --- | --- |
| SS-GNN | 0,5166 ± 0,0344 | 0,4611 ± 0,0380 | 0,5164 ± 0,0328 |
| B2 (không Tree-LSTM) | 0,5040 ± 0,0066 | 0,4562 ± 0,0203 | 0,5061 ± 0,0345 |
| B3 (không học trên đồ thị) | 0,4296 ± 0,0139 | 0,3666 ± 0,0157 | 0,4429 ± 0,0175 |
| B0a (mọi lời gọi) | 0,1963 | — | 0,1679 |
| B0b (gọi rồi ghi trạng thái) | 0,1754 | — | 0,1578 |
| B1 (Slither) | 0,1109 | — | 0,1614 |

- **Q1, Tree-LSTM:** chưa thấy khác biệt rõ. SS-GNN − B2 = 0,0122, khoảng [−0,0581; 0,0827].
- **Q2, ngữ cảnh đồ thị:** có. SS-GNN − B3 = 0,0863, khoảng [0,0079; 0,1620], cận dưới sát 0.
- **Q3, so với luật:** có. SS-GNN hơn B0a 0,3177 và hơn B0b 0,3389.
- **Q4, so với Slither:** có trên nhãn SBP (hơn 0,4028). Nhưng theo nhãn chấm tay, Slither đứng đầu.
- **Q5, nhiễu nhãn:** rất lớn. F1 của SS-GNN theo nhãn tự động là 0,6239, theo nhãn chấm tay chỉ 0,0803. Phân tích lỗi xếp 82/120 lỗi vào nhóm thông tin nằm ngoài thân hàm.
- **X-01:** bốn GNN phổ biến đạt F1 test 0,4861–0,5165; cả 8 phép so với B2 và SS-GNN đều chưa thấy khác biệt rõ (báo cáo mục 4.9).
- **X-08:** luật SmartCheck gần nhất đạt F1 câu lệnh 0,0079 (bản ba luật 0,0137); SS-GNN hơn rõ (báo cáo mục 4.10).
- **X-05:** thêm cạnh def-use, F1 0,5235 ± 0,0282 so với 0,5166 ± 0,0344; theo luật chốt trước, chưa thấy khác biệt rõ (báo cáo mục 4.11).
- **X-04 (tràn số, dữ liệu và mô hình riêng):** SS-GNN F1 0,8680 ± 0,0030, hơn rõ B2 0,8469, B3 0,8217 và B0-io 0,4934; đọc kèm dấu vết của phép gỡ và kết quả kiểm tra nhãn: chỉ 36% câu lệnh nhãn 1 trong mẫu thật sự có thể tràn (báo cáo mục 4.12).
- **X-09 (gộp ba mô hình SS-GNN, không huấn luyện):** F1 0,5438 so với trung bình mô hình đơn 0,5166; theo luật chốt trước, chưa thấy khác biệt rõ (báo cáo mục 4.13). Demo vẫn mặc định dùng checkpoint final; `.\run-demo.ps1 -Ensemble` để thử bộ gộp.

**Trạng thái** (bảng đầy đủ ở `plan/trang-thai-cong-viec.md`):

| Việc | Trạng thái | Đã có | Còn lại |
| --- | --- | --- | --- |
| Mọi việc cốt lõi khác, X-01, X-06 | ✅ | Báo cáo từng việc ở `plan/bao-cao-viec/` | — |
| R-05 | 🟩 | `implement/report/bao-cao.md` ghép xong, `build_report --check` báo 0 chỗ chờ | **Bản PDF** |
| R-06 | 🟩 | Bộ slide PPTX 42 trang đủ số liệu (chưa có trang X-08, X-05, X-04, X-09; trang 34 còn ghi 35 câu hỏi); ngân hàng 36 câu hỏi; trang demo và trang toàn trình, kèm bản tĩnh; kịch bản demo, kịch bản quay video, trang thoại, bảng số liệu hỏi đáp | **Video demo**, PDF của slide |
| X-08, X-05 | ✅ | Báo cáo `plan/bao-cao-viec/X-08.md`, `X-05.md`; kết quả ở `implement/results/x08/`, `x05/` | — |
| X-04 | ✅ | Dữ liệu `data-io-v1`, mô hình, bảng ở `implement/results/x04/`; kiểm tra nhãn 100 câu lệnh (tác tử AI chấm) ở `implement/docs/reports/label-audit-io.md`; báo cáo `plan/bao-cao-viec/X-04.md` | — |
| X-09 | ✅ | Đặc tả `implement/docs/specs/ensemble-protocol.md`, kết quả ở `implement/results/x09/`; báo cáo `plan/bao-cao-viec/X-09.md` | — |
| X-02, X-03, X-07 | 🟩 | — | Không làm (phạm vi ở trên) |

## 1a. Ba việc mở rộng mở lại: X-08, X-05, X-04

Danh mở lại ngày 17/12, duyệt đặc tả giai đoạn 1, rồi cho làm hết và tự huấn luyện qua đêm. Cả ba làm trên nhánh `task/X-05-dac-ta-mo-rong`, đã gộp vào `main`. Trước khi push, lịch sử nhánh được viết lại để bỏ một tệp từ vựng, nên cột `commit` của 60 dòng registry ghi hash cũ; bảng đối chiếu ở `implement/docs/reproduce.md` mục 8.

| Việc | Đặc tả | Kết quả | Còn lại |
| --- | --- | --- | --- |
| X-08, SmartCheck ✅ | `implement/docs/specs/smartcheck-protocol.md` | B4 F1 0,0079, B4e 0,0137; `results/x08/` | — |
| X-05, cạnh def-use ✅ | `implement/docs/specs/def-use-spec.md` | `ssgnn-du` 0,5235 so với SS-GNN 0,5166, chưa thấy khác biệt rõ; `results/x05/` | — |
| X-04, tràn số ✅ | `implement/docs/specs/overflow-label-spec.md` | io-ssgnn 0,8680, hơn rõ io-b2, io-b3, B0-io; `results/x04/`. Kiểm tra nhãn: 36% nhãn 1 có thể tràn, kappa 0,864 | — |

- Bản giải thích cho nhóm: `implement/docs/ly-thuyet-mo-rong.md`. Câu trả lời khi bị hỏi: Q33–Q35 trong `implement/docs/qa-bank.md`.
- Chạy lại: `implement/docs/reproduce.md` mục 8. SmartCheck cần JDK 8 và hai jar ở `C:\work\tools\smartcheck\` (GPL-3.0, chỉ gọi như công cụ ngoài).
- Test trên worktree: 1808 passed, 3 skipped, 1 failed. Test hỏng (`test_rel_path_hides_machine_specific_prefix`) chỉ vì `data/` là junction; trên cây chính, sau khi gộp cả R-06: 1812 passed, 3 skipped, không hỏng.
- `data-v1`, checkpoint final, các dòng registry cũ, slide và demo giữ nguyên. Slide PPTX chưa có trang cho ba việc này.

## 2. Demo khi trình bày

Phần demo có khung 15 phút. Danh chốt hướng ngày 13/12: cách nhóm làm đã nằm ở slide, nên demo chỉ cho xem **kết quả nhóm làm được**: công cụ phát hiện chạy thật và chỉ đúng câu lệnh có nguy cơ reentrancy. Trang demo không hiện điểm, ngưỡng, biểu đồ hay số liệu đánh giá. Hai hướng trước (trang toàn trình 8 bước, rồi trang demo mô hình 4 bước có biểu đồ huấn luyện và giới hạn) đều đã bị thay.

| | Trang demo (chính) | Trang toàn trình (phụ) |
| --- | --- | --- |
| Mở | `.\run-demo.ps1` ở gốc repo, tự mở `http://127.0.0.1:8765/demo` | `http://127.0.0.1:8765/toan-trinh` |
| Nội dung | 4 hợp đồng tình huống tự viết và khung "Mã của bạn"; bấm Kiểm tra, dòng có nguy cơ tô đỏ trong mã, kèm câu lệnh làm gì; sửa mã tại chỗ | 8 bước đi qua mọi phần việc, có mã việc |
| Dùng khi | Video và buổi trình bày, theo kịch bản khoảng 9 phút | Chỉ khi bị hỏi thêm về dữ liệu, đồ thị hay tái lập |
| Bản tĩnh dự phòng | `implement/results/demo/demo-mo-hinh.html` | `implement/results/demo/toan-trinh.html` |
| Mã | `implement/src/sbpvd/demo/showcase.py`, `web_static/showcase.*` | `implement/src/sbpvd/demo/journey.py`, `web_static/journey.*` |

- **Tài liệu:** kịch bản ở `implement/slides/kich-ban-demo.md`, có bảng ý trả lời cho câu hỏi về điểm, ngưỡng và giới hạn; cách quay video ở `implement/slides/README.md` mục 4; chi tiết hai trang ở `implement/docs/demo-guide.md` mục 10 và 11.
- **Kết quả bốn tình huống** với checkpoint final, ngưỡng τ = 0,974:
  - két heo đất (`rutTien` gửi tiền trước, trừ số dư sau): báo dòng 13 (0,994);
  - két heo đất an toàn (chỉ chuyển tiền trong sổ): không báo;
  - quỹ lớp, 7 hàm, 20 câu lệnh: báo đúng dòng 52 trong `rutPhanMinh` (0,994);
  - đấu giá, hai chỗ gửi tiền: báo dòng 30 dùng `.call` (0,992), không báo dòng 39 dùng `transfer` (0,874);
  - sửa mã: ở tình huống 1, xóa dòng 13–14 thì không còn câu lệnh nào bị báo.

  Khi có checkpoint, `implement/tests/test_demo_showcase.py` kiểm đúng các kết quả này; test cũng báo lỗi nếu bản tĩnh không còn khớp mã của các tình huống.
- **Giới hạn không chiếu trên trang** mà để trong ý trả lời của kịch bản: sửa đúng thứ tự vẫn bị báo (0,995), có khóa `nonReentrant` vẫn bị báo (0,994), lời gọi trong hàm phụ bị bỏ sót (0,968), gọi hợp đồng khác qua interface bị bỏ sót (0,927). Muốn cho xem thì mở công cụ phát hiện, mẫu d2 và d3.
- **Khi đổi tình huống hoặc checkpoint:**
  1. Trong `implement/`, chạy `python -m sbpvd.demo.showcase --snapshot` để sinh lại bản tĩnh.
  2. Dựng lại bộ PPTX. Script đọc kết quả tình huống từ bản tĩnh và dừng nếu kết quả không còn khớp chữ trên trang 30.
  3. Sửa kịch bản theo kết quả mới.
- **Chỉ cần `checkpoint.pt`:** trang demo không đọc thư mục run nữa.
- **Công cụ phát hiện của X-06** vẫn ở `http://127.0.0.1:8765/`. Không quay mẫu 5 của công cụ này, vì mã của nó lấy từ dữ liệu của tác giả.

## 3. Checkpoint final và các tệp ngoài Git

- **Checkpoint final:** run `tune-ssgnn-16-75f279ea`, tệp `implement/runs/tune-ssgnn-16-75f279ea/checkpoint.pt` (khoảng 1,9 MB), sha256 `8cc121aecabd26b767d13468e86bebde6338d25b0ce087362529607a0a6dc919` (`implement/results/final-checkpoint.json`). Tệp chỉ có trên máy huấn luyện (máy của Danh).
- **Chép sang máy trình bày:** chép cả thư mục `implement/runs/tune-ssgnn-16-75f279ea/` vào đúng đường dẫn đó, kiểm sha256, rồi chạy `.\run-demo.ps1` (`implement/docs/demo-guide.md` mục 8). Không chép được thì dùng các bản tĩnh ở mục 2.
- **Cả thư mục `implement/runs/`** cần cho `--verify` và cho E-05 (`runs/analysis/` có mã của tác giả nên không lên Git). Muốn làm tiếp trên máy khác thì chép cả thư mục này, cùng `implement/results/vocab.json` (cũng không lên Git).
- **Gói dữ liệu cho thành viên:** trên máy của Danh, ở gốc repo, có `1-splits.zip` … `4-slither-test.zip`, `SHA256SUMS.txt` và `README.txt` (đã có trong `.gitignore`). Chỉ chuyển riêng trong nhóm. `README.txt` ghi nội dung từng tệp và cách kiểm. Riêng `1-splits.zip` đã đủ để chạy `run-full.ps1 -Check`.
- **Bản clone dùng để tái lập** nằm trên máy huấn luyện, ở `LTAT_CK61-i04-clone` cạnh repo và ở `C:\work\LTAT_CK61-repro`. Xóa được khi không cần.

## 4. Việc còn lại

**Cần người thật:**

- **R-06:** quay video demo, không quá 15 phút, theo `implement/slides/README.md` mục 4, rồi xuất PDF của slide. Ghi nơi lưu video vào `plan/bao-cao-viec/R-06.md`, rồi đóng R-06 theo mục 2 của `AGENTS.md`.
- **R-05:** xuất `implement/report/bao-cao.md` sang PDF, rồi đóng R-05 theo mục 2 của `AGENTS.md`.
- **Thông tin còn thiếu:**
  - học hàm, học vị và họ tên GVHD;
  - ngày trình bày;
  - tổng thời lượng buổi trình bày (mới biết riêng phần demo là 15 phút).

  GVHD và ngày điền trong hàm `opening` của `implement/slides/pptx/build_bao_cao.py`, rồi dựng lại. Không sửa tay tệp PPTX.
- **Đọc lại nội dung do agent viết:** phần 4 (cả mục 4.9), mở đầu, kết luận, bảng đối chiếu rubric và kịch bản demo. Phần chấm tay nhãn (`label-audit`) và phân tích lỗi do tác tử AI chấm, chưa có chuyên gia xác nhận; báo cáo đã ghi rõ điều này.

**Đề xuất đã bỏ:** thêm 30 giây vào đầu kịch bản demo để giải thích vì sao không dò reentrancy bằng mắt được. Danh quyết định ngày 13/12 là không thêm, vì phần này không thuộc trọng tâm của demo.

## 5. Ghi chú cho AI agent

- **Dựng PPTX:** dùng Python hệ thống có `python-pptx`, vì `.venv` của `implement/` không có thư viện này. Đặt `PYTHONIOENCODING=utf-8`, vì console Windows dùng bảng mã cp1252. Kiểm bằng `validate.py --original slide_template/pptx/BaoVe_Template.pptx` của skill pptx.
- **Báo cáo tổng:** sau khi sửa một tệp phần trong `implement/report/`, chạy `python -m sbpvd.scripts.build_report`, rồi `--check` phải báo 0 chỗ chờ.
- **Test:** khi đang sửa, chỉ chạy test của phần liên quan. Chạy `python -m pytest` đầy đủ một lần trước khi gộp vào `main`.
- **`run-demo.ps1`** có BOM; giữ nguyên khi sửa.

## 6. Không được làm

- Không tính chỉ số nào trên tập test ngoài các lần chạy đã ghi trong registry. Không gọi lại `run_full` trừ khi kèm `--verify`, `--reproduce`, hoặc chế độ mới của X-05, X-04, X-08 sau khi Danh đã duyệt đặc tả. Không sửa tay `implement/results/registry.csv` hay `implement/configs/experiments/`.
- Không đưa lên Git: `implement/data/`, `implement/runs/`, checkpoint (`*.pt`), `implement/results/vocab.json`, mã của `sbp_dataset`, gói dữ liệu ở gốc repo, thông tin cá nhân.
- Không đưa mẫu 5 (`d5`) hay bất kỳ mã nào lấy từ dữ liệu của tác giả vào trang demo, bản tĩnh hay video công khai.
- Không thêm điểm, ngưỡng, số liệu, biểu đồ hay bước vào trang `/demo`: trang chỉ cho xem công cụ chạy thật. Số liệu để ở slide, chi tiết cách làm ở `/toan-trinh`.
- Không ghi ai trình bày phần nào vào slide (nhóm không chia vai).
- Không sửa kế hoạch (`plan/ke-hoach-du-an.md`) nếu người dùng không yêu cầu.
