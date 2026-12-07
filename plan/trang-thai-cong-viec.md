# Trạng thái công việc

File này do AI agent cập nhật theo quy trình trong [AGENTS.md](../AGENTS.md). Có thể sửa tay, nhưng mỗi người chỉ sửa dòng của việc mình làm. Nhóm không review chéo: người làm tự kiểm tra bằng AI agent rồi chuyển thẳng sang ✅.

## Thành viên

Điền tên khi đã chọn vai. AI agent dùng bảng này để ghi tên trong thông báo.

| Vai | Họ tên | Liên hệ (nhóm chat, GitHub) |
| --- | --- | --- |
| A — Dữ liệu SBP | Nhi | |
| B — Đồ thị, demo, đánh giá | Trường | |
| C — Mô hình, thực nghiệm | Danh | |

## Ý nghĩa trạng thái

| Trạng thái | Nghĩa |
| --- | --- |
| ⬜ Chưa sẵn sàng | Còn việc ở cột "Cần xong trước" chưa ✅ |
| 🟩 Sẵn sàng | Mọi việc ở cột "Cần xong trước" (trừ mã có dấu `*`) đã ✅; có thể bắt đầu |
| 🟦 Đang làm | Người chính đang làm |
| ✅ Xong | AI agent đã tự kiểm tra đạt mọi tiêu chí hoàn thành, có báo cáo, đã gộp vào `main` |

Dấu `*` là **phụ thuộc mềm**: được bắt đầu trước khi việc đó xong. P-02 và P-03 chỉ cần P-05 để biên dịch tệp mẫu; I-03 chỉ cần E-04 khi thay checkpoint thật cho bản cuối.

Việc báo cáo (R-xx) được viết nháp phần không cần kết quả trước khi chuyển 🟩. Đợt lấy theo [mục 5 của bản tóm tắt](tom-tat-ke-hoach.md).

## Việc cốt lõi

| Mã | Việc | Người chính | Cần xong trước | Đợt | Trạng thái | Báo cáo |
| --- | --- | --- | --- | --- | --- | --- |
| P-01 | Sổ căn cứ, căn cứ chọn nhánh rubric | A | — | 1 | ✅ Xong | [P-01](bao-cao-viec/P-01.md) |
| P-02 | Đặc tả cơ chế bảo vệ (SBP) và luật gán nhãn, ≥12 tệp `.sol` mẫu | A | P-05* | 1 | ✅ Xong | [P-02](bao-cao-viec/P-02.md) |
| P-03 | Đặc tả đồ thị (nút, cạnh, cách chuẩn hóa token), ≥15 tệp `.sol` mẫu | B | P-05* | 1 | ✅ Xong | [P-03](bao-cao-viec/P-03.md) |
| P-04 | Đặc tả mô hình và cách làm thí nghiệm | C | — | 1 | ✅ Xong | [P-04](bao-cao-viec/P-04.md) |
| P-05 | Khung repo và môi trường (làm đầu tiên) | C | — | 1 | ✅ Xong | [P-05](bao-cao-viec/P-05.md) |
| D-01 | Thu thập hợp đồng (ưu tiên `sbp_dataset`), lập manifest, khảo sát đủ dữ liệu chưa | A | P-05, P-02 | 2 | ✅ Xong | [D-01](bao-cao-viec/D-01.md) |
| R-04 | Báo cáo và slide phần bối cảnh bài toán | A | P-01 | 2 | ✅ Xong | [R-04](bao-cao-viec/R-04.md) |
| S-01 | Schema `sample-v1` và bộ kiểm tra | A | P-02, P-05 | 2 | ✅ Xong | [S-01](bao-cao-viec/S-01.md) |
| G-01 | Đọc AST, chuẩn hóa giữa các phiên bản solc, đổi vị trí byte sang dòng–cột | B | P-03, P-05 | 2 | ✅ Xong | [G-01](bao-cao-viec/G-01.md) |
| S-02 | Schema `graph-v1`, bộ kiểm tra, ≥200 đồ thị giả cho C | B | P-03, P-05 | 2 | ✅ Xong | [S-02](bao-cao-viec/S-02.md) |
| M-01 | Child-sum Tree-LSTM xử lý theo tầng | C | P-04 | 2 | ✅ Xong | [M-01](bao-cao-viec/M-01.md) |
| S-03 | Schema `prediction-v1` và `metrics-v1` | C | P-04, P-05 | 2 | ✅ Xong | [S-03](bao-cao-viec/S-03.md) |
| D-02 | Biên dịch hàng loạt nhiều phiên bản solc, hàm `compile_file()` dùng chung | A | D-01, P-05 | 3 | ✅ Xong | [D-02](bao-cao-viec/D-02.md) |
| E-01 | Bộ tính Precision, Recall, F1, PR-AUC | B | S-03, P-04 | 3 | ✅ Xong | [E-01](bao-cao-viec/E-01.md) |
| G-02 | Tách nút câu lệnh và cây AST con; hàm `enclosing_statement` | B | G-01, S-02 | 3 | ✅ Xong | [G-02](bao-cao-viec/G-02.md) |
| G-05 | Từ vựng và chuyển đồ thị sang tensor PyG | C | S-02 | 3 | ✅ Xong | [G-05](bao-cao-viec/G-05.md) |
| D-03 | Tìm cơ chế khóa: modifier `nonReentrant` và khóa viết trong thân hàm | A | G-01, D-02, P-02 | 4 | ✅ Xong | [D-03](bao-cao-viec/D-03.md) |
| G-03 | Dựng CFG cấp câu lệnh — việc khó nhất của nhóm | B | G-02 | 4 | ✅ Xong | [G-03](bao-cao-viec/G-03.md) |
| M-02 | SS-GNN và hai biến thể so sánh B2, B3 | C | M-01, G-05 | 4 | ✅ Xong | [M-02](bao-cao-viec/M-02.md) |
| M-03 | Huấn luyện, lưu và nạp checkpoint | C | M-02, S-03 | 4 | ✅ Xong | [M-03](bao-cao-viec/M-03.md) |
| M-04 | Xuất dự đoán | C | M-03, S-03 | 4 | ✅ Xong | [M-04](bao-cao-viec/M-04.md) |
| D-04 | Gỡ cơ chế khóa, biên dịch lại, so AST trước và sau | A | D-03, D-02 | 5 | ✅ Xong | [D-04](bao-cao-viec/D-04.md) |
| D-05 | Gán nhãn câu lệnh, xuất `samples` | A | D-04, G-02, S-01 | 5 | ✅ Xong | [D-05](bao-cao-viec/D-05.md) |
| I-01 | Chạy thông cả chuỗi trên dữ liệu giả | C | S-02, G-05, M-03, M-04, E-01 | 5 | ✅ Xong | [I-01](bao-cao-viec/I-01.md) |
| D-10 | Kiểm kê và đối chiếu bộ dữ liệu của tác giả | A | D-01, D-05 | 6 | ✅ Xong | [D-10](bao-cao-viec/D-10.md) |
| I-02 | Chạy thông cả chuỗi trên một ít dữ liệu thật | A | D-05, G-04, G-05, M-04, E-01 | 6 | ✅ Xong | [I-02](bao-cao-viec/I-02.md) |
| G-04 | Xuất đồ thị cho toàn bộ dữ liệu, gắn nhãn | B | G-03, D-05, S-01, S-02 | 6 | ✅ Xong | [G-04](bao-cao-viec/G-04.md) |
| D-06 | Lọc trùng, chia train/val/test theo nhóm, gắn tag `data-v1` | C | G-04, D-05, D-01 | 6 | ✅ Xong | [D-06](bao-cao-viec/D-06.md) |
| E-02 | Baseline B0 bằng luật (không học máy) | A | G-04, D-05, S-03 | 7 | ✅ Xong | [E-02](bao-cao-viec/E-02.md) |
| E-03 | Baseline Slither | B | D-06, G-04, S-03 | 7 | ✅ Xong | [E-03](bao-cao-viec/E-03.md) |
| I-03 | Demo CLI và 5 tệp mẫu | B | M-04, G-04, D-02, I-01, E-04* | 7 | ✅ Xong | [I-03](bao-cao-viec/I-03.md) |
| D-07 | Kiểm tra nhãn bằng tay lượt 1, tính kappa với lượt 2 | C | D-06, D-05 | 7 | ✅ Xong | [D-07](bao-cao-viec/D-07.md) |
| D-08 | Thống kê dữ liệu, phân tích nhãn mâu thuẫn | A | D-06, D-07, D-09, E-03 | 8 | ✅ Xong | [D-08](bao-cao-viec/D-08.md) |
| R-01 | Báo cáo và slide phần dữ liệu SBP | A | D-08, D-10, E-02 | 8 | ✅ Xong | [R-01](bao-cao-viec/R-01.md) |
| D-09 | Chấm nhãn bằng tay lượt 2 (độc lập với lượt 1) | B | D-07 | 8 | ✅ Xong | [D-09](bao-cao-viec/D-09.md) |
| E-04 | Thực nghiệm chính: SS-GNN, B2, B3, B0, B1, ≥3 seed | C | D-06, G-05, M-04, E-01, E-02, E-03, I-02 | 8 | 🟦 Đang làm | — |
| E-05 | Phân tích cảnh báo nhầm và bỏ sót | B | E-04, D-07, D-09 | 9 | ⬜ Chưa sẵn sàng | — |
| R-03 | Báo cáo và slide phần mô hình và kết quả | C | E-04 | 9 | ⬜ Chưa sẵn sàng | — |
| R-05 | Biên tập báo cáo tổng, bảng đối chiếu rubric | A | R-01, R-02, R-03, R-04, E-05 | 10 | ⬜ Chưa sẵn sàng | — |
| R-02 | Báo cáo và slide phần đồ thị và demo | B | G-04, I-03, E-03, E-05 | 10 | ⬜ Chưa sẵn sàng | — |
| R-06 | Ghép slide, ngân hàng câu hỏi, diễn tập | B | R-01, R-02, R-03, R-04, I-03 | 10 | ⬜ Chưa sẵn sàng | — |
| I-04 | Lệnh chạy lại toàn bộ, hướng dẫn tái lập | C | E-04, I-03 | 10 | ⬜ Chưa sẵn sàng | — |

## Việc mở rộng

Chỉ chuyển sang 🟩 khi E-04 đã ✅ **và** người chính đã ✅ mọi việc cốt lõi của mình.

| Mã | Việc | Người chính | Cần xong trước | Đợt | Trạng thái | Báo cáo |
| --- | --- | --- | --- | --- | --- | --- |
| X-02 | Tập kiểm thử có nhãn do người gán (SmartBugs-curated) | A | E-04, I-03 | sau 8 | ⬜ Chưa sẵn sàng | — |
| X-04 | Thêm lỗi tràn số (SafeMath) | A | E-04, D-05 | sau 8 | ⬜ Chưa sẵn sàng | — |
| X-06 | Giao diện web cho demo | A | I-03 | sau 8 | ⬜ Chưa sẵn sàng | — |
| X-03 | Thêm SBP checks-effects-interactions | B | E-04, G-03, D-04 | sau 8 | ⬜ Chưa sẵn sàng | — |
| X-07 | Thử cách gán nhãn và dựng đồ thị của tác giả (v_modifier) | B | E-04, G-03, D-10 | sau 8 | ⬜ Chưa sẵn sàng | — |
| X-01 | So sánh 4 loại GNN | C | E-04 | sau 8 | ⬜ Chưa sẵn sàng | — |
| X-05 | Thêm cạnh phụ thuộc dữ liệu | C | E-04, G-03 | sau 8 | ⬜ Chưa sẵn sàng | — |

## Nhật ký bàn giao

AI agent thêm một dòng mỗi khi trạng thái một việc thay đổi. Dòng mới nhất ở dưới cùng.

| # | Mã | Thay đổi | Người thực hiện | Commit | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| 1 | P-05 | 🟩 → 🟦 Đang làm | C | — | Bắt đầu trên nhánh `task/P-05-repo-env`; mã đặt trong thư mục `implement/` |
| 2 | P-05 | 🟦 → 🟨 Chờ review | C | f16f542 | Báo cáo `plan/bao-cao-viec/P-05.md`; 16/16 test qua trên bản clone mới (Python 3.12 và 3.14); Linux chưa kiểm tra; nhờ B review |
| 3 | P-02 | 🟩 → 🟦 Đang làm | A | — | Bắt đầu trên nhánh `task/P-02-sbp-spec` |
| 4 | P-02 | 🟦 → 🟨 Chờ review | A | nhánh `task/P-02-sbp-spec` | 17 fixture, `pytest` 84 đạt / 4 skip; nhờ B review |
| 5 | P-05 | 🟨 → 🟦 Đang làm | C – Danh | — | Nhóm bỏ review chéo, bỏ trạng thái Chờ review. Tự kiểm tra: đạt mọi tiêu chí trừ thử chạy trên Linux |
| 6 | P-05 | 🟦 → ✅ Xong | C – Danh | — | Tự kiểm tra đạt: 16/16 test trên Windows và Linux (Docker `python:3.12`). Chưa mở trọn việc nào: D-01, S-01 chờ P-02; G-01, S-02 chờ P-03; S-03 chờ P-04 |
| 7 | P-02 | 🟨 → 🟦 Đang làm | C – Danh (khi gộp P-05) | — | P-02 đã vào `main` qua PR #1 theo quy trình cũ. Trạng thái Chờ review không còn; chờ A – Nhi tự kiểm tra theo quy trình mới và chuyển tệp vào `implement/` |
| 8 | P-04 | 🟩 → 🟦 Đang làm | C – Danh | — | Bắt đầu trên nhánh `task/P-04-model-spec` |
| 9 | P-04 | 🟦 → ✅ Xong | C – Danh | — | Tự kiểm tra đạt 4/4 tiêu chí. Mở khóa M-01, S-03 (C). Yêu cầu mới cho đồ thị: `call_kind` mọi câu lệnh, `writes_state` (P-03, G-04, D-05) |
| 10 | P-03 | 🟩 → 🟦 Đang làm | C – Danh (làm hộ B – Trường) | — | Bắt đầu trên nhánh `task/P-03-graph-spec` |
| 11 | P-03 | 🟦 → ✅ Xong | C – Danh (làm hộ B – Trường) | — | Tự kiểm tra đạt: 16 fixture, 86 test; mở khóa G-01, S-02 (B – Trường) |
| 12 | P-02 | 🟦 → ✅ Xong | A – Nhi | — | Chuyển đặc tả, fixture, test vào `implement/`; fixture dùng solc chung (thêm 0.4.24, 0.6.12 vào `configs/solc.yaml`); bổ sung `call_kind` mọi câu lệnh theo P-04 mục 8.1; 189 test qua, không skip, kể cả trên bản clone mới. Mở khóa D-01, S-01 (A – Nhi) |
| 13 | P-01 | 🟩 → 🟦 Đang làm | A – Nhi | nhánh `task/P-01-evidence-log` | Bản nháp sổ căn cứ (trước đây ghi ở nhật ký cũ); gộp `main` mới, chuyển sổ vào `implement/docs/` |
| 14 | P-01 | 🟦 → ✅ Xong | A – Nhi | — | Đối chiếu đủ 3 đặc tả; 38/38 cụm trích TL khớp PDF; đọc lại mã BSP_SC, sửa NTC-07 (tác giả có xáo dữ liệu); chốt nhánh rubric "không có mã" kèm căn cứ (mục 8 của sổ). Nhờ C sửa 2 chỗ trong P-04 (sổ mục 7.3). Mở khóa R-04 (A – Nhi) |
| 15 | S-01 | 🟩 → 🟦 Đang làm | A – Nhi | nhánh `task/S-01-sample-schema` | Bắt đầu schema `sample-v1` và validator |
| 16 | S-01 | 🟦 → ✅ Xong | A – Nhi | — | Schema `sample-v1` + validator; 4 mẫu hợp lệ, 11 mẫu sai báo đúng trường; ánh xạ `stmt_src` vào nút P-03 kiểm tra trên AST thật; 213 test qua, kể cả bản clone mới. Chưa mở trọn việc nào (D-05 chờ D-04, G-02; G-04 chờ G-03, D-05, S-02) |
| 17 | D-01 | 🟩 → 🟦 Đang làm | A – Nhi | nhánh `task/D-01-collect-manifest` | Bắt đầu thu thập corpus |
| 18 | D-01 | 🟦 → ✅ Xong | A – Nhi | — | 2 nguồn ghim sha256 (`sbp_dataset`, SmartBugs-wild); manifest 111.047 tệp `.sol`, 0 thiếu sha256/nguồn, chạy lại ra đúng từng byte; khảo sát đạt mọi ngưỡng P-02 (≈2.800 hàm stripped, ≈1.400 hợp đồng) → đi tiếp. Mở khóa D-02 (A – Nhi) |
| 19 | S-02 | 🟩 → 🟦 Đang làm | B – Trường | nhánh `task/S-02-graph-schema` | Bắt đầu schema `graph-v1`, validator và bộ sinh đồ thị giả |
| 20 | S-02 | 🟦 → ✅ Xong | B – Trường | — | Schema `graph-v1` + validator (bắt cả bất biến CFG mục 3.2); 200 đồ thị giả qua validator, 6,25% nhãn 1; 4 đồ thị viết tay khớp AST thật (g08 ở 0.4.26); 305 test qua, kể cả bản clone mới; mock cùng sha256 trên Python 3.11 và 3.13. Mở khóa G-05 (C – Danh) |
| 21 | G-01 | 🟩 → 🟦 Đang làm | B – Trường | nhánh `task/G-01-ast-srcmap` | Bắt đầu lớp nạp AST, chuẩn hóa phiên bản, ánh xạ byte → dòng–cột |
| 22 | G-01 | 🟦 → ✅ Xong | B – Trường | — | `srcmap` + `SolidityAst`; chuẩn hóa cú pháp 0.4–0.6 về cú pháp mới; kiểm tra trên 6 bản solc (thêm 0.5.17, 0.7.6 vào `configs/solc.yaml`): 485 câu lệnh của 16 fixture P-03 trích đúng đoạn mã và dòng–cột, kể cả Unicode trước câu lệnh và CRLF; bản nháp D-03 trên mọi fixture P-02 dùng được API; 446 test qua, kể cả bản clone mới. Mở khóa G-02 (B – Trường); D-03 còn chờ D-02 |
| 23 | G-02 | 🟩 → 🟦 Đang làm | B – Trường | nhánh `task/G-02-statements` | Bắt đầu tách nút câu lệnh, cây AST con, `enclosing_statement` |
| 24 | G-02 | 🟦 → ✅ Xong | B – Trường | — | Nút câu lệnh + cây AST con khớp đáp án 16 fixture P-03 × 6 bản solc và 4 đồ thị viết tay S-02; đổi tên mọi định danh thì cây không đổi; `enclosing_statement` đúng 60 nhãn dương và 62 câu lệnh nhãn 0 của P-02 (if, while, try, require); 717 test qua, kể cả bản clone mới. Mở khóa G-03 (B – Trường); D-05 còn chờ D-04, `enclosing_statement` dùng được ngay |
| 25 | G-03 | 🟩 → 🟦 Đang làm | B – Trường | nhánh `task/G-03-cfg` | Bắt đầu dựng CFG cấp câu lệnh và đối chiếu với Slither |
| 26 | G-03 | 🟦 → ✅ Xong | B – Trường | — | Cạnh khớp đáp án 16 fixture P-03 × 6 bản solc và fixture mới s08 (ca khó); bất biến kiểm tra bằng validator S-02; đối chiếu Slither trên 95 hàm: 82 trùng hoàn toàn, 40 cạnh khác nhau đều đã giải thích (`docs/reports/cfg-crosscheck.md`); 828 test qua, kể cả bản clone mới không có Slither. Chưa mở trọn việc nào: G-04 còn chờ D-05 |
| 27 | D-02 | 🟩 → 🟦 Đang làm | A – Nhi | nhánh `task/D-02-batch-compile` | Bắt đầu bộ biên dịch hàng loạt và `compile_file()` |
| 28 | D-02 | 🟦 → ✅ Xong | A – Nhi | — | `compile_file()` dùng chung (chọn solc 0.4.24–0.8.34 theo pragma, cache sha256); cả corpus 108.082/111.047 tệp (97,3%) ok, mọi tệp lỗi có loại và lý do; chạy lần hai gọi solc 0 lần, kết quả giống từng byte; 921 test qua, kể cả bản clone mới. Có sẵn `compile_for_export`/`compile_for_demo` cho G-04, I-03 (B – Trường). Mở khóa D-03 (A – Nhi) |
| 29 | R-04 | 🟩 → 🟦 Đang làm | A – Nhi | nhánh `task/R-04-context` | Bắt đầu phần bối cảnh của báo cáo; slide tạm bỏ qua theo yêu cầu của Nhi |
| 30 | R-04 | 🟦 → ✅ Xong | A – Nhi | — | `implement/report/01-boi-canh.md` (8 mục, có ví dụ thật F02 `claim`); 27/27 thẻ TL đúng trang, 69/69 cụm trích trong sổ khớp PDF; thêm TL-26…TL-35, NTC-15, NTC-16; bản in không nói theDAO là reentrancy nên dẫn NTC-16. Slide phần 1 chưa làm theo yêu cầu của Nhi, làm trước R-06. Chưa mở trọn việc nào: R-05, R-06 còn chờ R-01, R-02, R-03 |
| 31 | D-03 | 🟩 → 🟦 Đang làm | A – Nhi | nhánh `task/D-03-sbp-detect` | Bắt đầu nhận diện SBP R1a, R1b trên AST |
| 32 | D-03 | 🟦 → ✅ Xong | A – Nhi | — | R1a, R1b trên AST; đúng 100% trên 17 fixture P-02 × 34 phiên bản; corpus 108.082 tệp: 15.640 hàm có SBP, 0 lỗi; kiểm tra tay 30/30 nhận đúng, 23/30 từ chối đúng; 1097 test qua. Mở khóa D-04 (A – Nhi) |
| 33 | D-04 | 🟩 → 🟦 Đang làm | A – Nhi | nhánh `task/D-04-sbp-strip` | Bắt đầu gỡ SBP theo span byte, biên dịch lại, so AST |
| 34 | D-04 | 🟦 → ✅ Xong | A – Nhi | — | 4.673 biến thể (15.640 hàm) đều biên dịch lại được và AST chỉ khác đúng phần đã xóa; thử gây lỗi 100/100 bị bắt; fixture R1a, R1b; 1174 test qua. Mở khóa D-05 (A – Nhi) |
| 35 | D-05 | 🟩 → 🟦 Đang làm | A – Nhi | nhánh `task/D-05-label` | Bắt đầu gán nhãn L1 và xuất `samples` theo `sample-v1` |
| 36 | D-05 | 🟦 → ✅ Xong | A – Nhi | — | 1.101.072 mẫu `sample-v1` (9.150 stripped, 16.807 nhãn 1), 54.636 hàm bị loại có lý do; 0 lỗi validator; 16.807/16.807 nhãn đúng một nút G-02; 0 neutral có nhãn 1; bổ sung hàm bọc; 1251 test qua. Mở khóa D-10 (A – Nhi), G-04 (B – Trường) |
| 37 | S-03 | 🟩 → 🟦 Đang làm | C – Danh | nhánh `task/S-03-pred-metrics-schema` | Bắt đầu schema `prediction-v1`, `metrics-v1`, validator, dự đoán giả; khớp với `metrics.py` (E-01) và `slither_baseline.py` (E-03) Trường đã làm trước |
| 38 | S-03 | 🟦 → ✅ Xong | C – Danh | — | Tự kiểm tra đạt: schema, validator, dự đoán giả; đầu ra thật của E-01, E-03 qua validator; 25 test. Mở khóa E-01 (B – Trường). Báo Nhi: test D-02 `too_deep` hỏng trên Windows/Python 3.12 |
| 39 | G-05 | 🟩 → 🟦 Đang làm | C – Danh | nhánh `task/G-05-vocab-tensorize` | Bắt đầu từ vựng (chỉ từ train) và chuyển đồ thị graph-v1 sang tensor PyG |
| 40 | G-05 | 🟦 → ✅ Xong | C – Danh | — | Tự kiểm tra đạt: từ chối từ vựng ngoài train; batch k = 1, 2, 7, 32 khớp từng đồ thị; 200 đồ thị mock và 4 đồ thị viết tay; 20 test. Chưa mở trọn việc nào (M-02 chờ M-01) |
| 41 | M-01 | 🟩 → 🟦 Đang làm | C – Danh | nhánh `task/M-01-treelstm` | Bắt đầu child-sum Tree-LSTM theo tầng (P-04 mục 3.1) |
| 42 | M-01 | 🟦 → ✅ Xong | C – Danh | — | Tự kiểm tra đạt: khớp bản đệ quy trên 120 cây (float64 2e-16, float32 1e-7); đổi thứ tự con không đổi kết quả; gradient tới lá; 9 test. Mở khóa M-02 (C – Danh) |
| 43 | M-02 | 🟩 → 🟦 Đang làm | C – Danh | nhánh `task/M-02-ssgnn` | Bắt đầu ghép SS-GNN và biến thể B2, B3 theo P-04 mục 3 |
| 44 | M-02 | 🟦 → ✅ Xong | C – Danh | — | Tự kiểm tra đạt: 3 biến thể × 4 loại GNN forward/backward; số tham số in ra; B2, B3 chỉ khác đúng một khối (cấu hình, tham số, hành vi); 28 test. Mở khóa M-03 (C – Danh) |
| 45 | D-02 | sửa lỗi | A – Nhi | nhánh `fix/D-02-too-deep-portable` | Không có issue; lỗi Danh báo ở dòng 38. `output_too_deep` phụ thuộc phiên bản Python (3.12+ đọc được JSON sâu nên trả `ok`). Thêm ngưỡng cố định `MAX_OUTPUT_DEPTH = 1000` và `json_depth()` không đệ quy; corpus trên 3.11 không đổi kết quả; test giả lập 3.12+; 1281 test qua trên 3.11. Chưa chạy trên Python 3.12 thật: nhờ C – Danh chạy lại `pytest` |
| 46 | D-10 | 🟩 → 🟦 Đang làm | A – Nhi | nhánh `task/D-10-author-dataset` | Bắt đầu kiểm kê `sbp_dataset_src_6K.tar.gz` (đã tải ở D-01) và đối chiếu nhãn của tác giả với L1 |
| 47 | D-10 | 🟦 → ✅ Xong | A – Nhi | — | Tệp nén có cả nhãn (4.328 thư mục, 76.769 hàm, 13.807 hợp đồng); id của tác giả là id AST solc, dựng lại 4.319/4.328 thư mục; 12.013 hàm `nonReentrant`: nhóm nhận SBP 96,4%, có mẫu 58,9% (37,5% không gọi ra ngoài); nhãn ở `ModifierInvocation`; 99,4% câu lệnh lời gọi trùng nhãn 1 của nhóm; 15 dạng lệch; 1292 test qua. Chưa mở trọn việc nào: R-01 còn chờ D-08, E-02; X-07 còn chờ E-04 |
| 48 | M-03 | 🟩 → 🟦 Đang làm | C – Danh | nhánh `task/M-03-train-checkpoint` | Bắt đầu vòng huấn luyện, chọn ngưỡng trên validation, lưu và nạp checkpoint (P-04 mục 4, 5.2) |
| 49 | M-03 | 🟦 → ✅ Xong | C – Danh | — | Tự kiểm tra đạt: SS-GNN, B2, B3 học thuộc 2 đồ thị giả; lưu → nạp → logit giống từng bit; từ vựng khác hash báo lỗi; split manifest chặn đồ thị test; 8 lỗi cố ý đều bị test bắt; 35 test, cả repo 1384 qua trên Python 3.12 (xác nhận bản sửa D-02 ở dòng 45). Báo B – Trường: `best_threshold` (E-01) chọn ngưỡng nhỏ hơn khi F1 hòa (báo cáo M-03 mục 6). Mở khóa M-04 (C – Danh) |
| 50 | M-04 | 🟩 → 🟦 Đang làm | C – Danh | nhánh `task/M-04-predict` | Bắt đầu xuất dự đoán `prediction-v1` từ checkpoint M-03 và tệp đồ thị |
| 51 | M-04 | 🟦 → ✅ Xong | C – Danh | — | Tự kiểm tra đạt: đầu ra qua validator (kể cả phủ đủ nút); số dòng = số nút không ảo (308/308 trên 20 đồ thị giả); hai lần chạy cùng sha256; dự đoán lại validation ra đúng F1 của checkpoint; 7 lỗi cố ý đều bị test bắt; 15 test, cả repo 1399 qua. Chưa mở trọn việc nào: I-01 còn chờ E-01; I-02 còn chờ G-04, E-01; I-03 còn chờ G-04, I-01; E-04 còn chờ D-06, E-01, E-02, E-03, I-02 |
| 52 | E-01 | 🟩 → 🟦 Đang làm | B – Trường | nhánh `task/E-01-metrics` | Bản làm trước đã có trên `main`; nối validator S-03 vào đầu vào và đầu ra, sửa lỗi hòa ngưỡng `best_threshold` Danh báo ở dòng 49 |
| 53 | E-01 | 🟦 → ✅ Xong | B – Trường | — | Tự kiểm tra đạt: ví dụ tính tay P-04 mục 7.5 và ví dụ `by_call_kind` đúng từng số; bắt được hoán đổi FP/FN; không chia cho 0; đủ 6 phương pháp qua `evaluate()` và validator S-03 (đầu vào và đầu ra); sửa lỗi hòa ngưỡng `best_threshold` (khớp bản vét cạn bằng phân số, O(n log n)); 8 lỗi cố ý đều bị bắt; 23 test, cả repo 1412 qua (Python 3.11, có nhóm `ml`), bản clone mới 1304 qua, 6 bỏ qua. Báo C – Danh: `requirements-ml.txt` chỉ cài được trên Python 3.12+. Mở khóa I-01 (C – Danh) |
| 54 | G-04 | 🟩 → 🟦 Đang làm | B – Trường | nhánh `task/G-04-export` | Bản làm trước đã có trên `main`; viết lại cho chạy theo luồng, nhiều tiến trình, dùng `compile_for_export` của D-02; cần dựng lại `data/` (D-01…D-05) trên máy này |
| 55 | G-04 | 🟦 → ✅ Xong | B – Trường | — | Tự kiểm tra đạt trên dữ liệu thật (D-01…D-05 chép từ máy Nhi vào `implement/data/`): 1.101.072/1.101.072 mẫu ra đồ thị, 0 bỏ; `check` đọc lại hai lần: 0 lỗi validator `graph-v1`, không thiếu, không trùng, nhãn dương 16.807 = 16.807 − 0; báo cáo `docs/reports/graph-stats.md` có tỷ lệ hàm bị loại theo lý do (kể cả 54.636 hàm D-05 loại trước, 4,73%); 8 nhãn 1 kiểm tra tay đều đúng; 1 và 2 tiến trình ra giống từng byte; 10 test, cả repo 1418 qua, bản clone mới 1310 qua, 6 bỏ qua. `data/graphs` 2,7 GB không lên Git (sha256 ở báo cáo). Mở khóa D-06 (C – Danh), E-02, I-02 (A – Nhi) |
| 56 | I-01 | 🟩 → 🟦 Đang làm | B – Trường (làm thay C – Danh) | nhánh `task/I-01-smoke-mock` | Bắt đầu lệnh smoke trên dữ liệu giả; cài torch GPU cho máy B |
| 57 | I-01 | 🟦 → ✅ Xong | B – Trường (làm thay C – Danh) | — | Tự kiểm tra đạt: `smoke_mock` một lệnh từ 200 đồ thị giả đến `metrics.json` qua validator `metrics-v1` (5,3 giây, CPU), có kiểm tra split manifest; 308 dự đoán = số nút test; checkpoint mock `runs/smoke-mock/checkpoint.pt` cho I-03; 5 test; máy B cài torch 2.15.0+cu132, chạy SS-GNN/B2/B3 trên GPU RTX 3050 Ti. Mở khóa I-03 (B – Trường) |
| 58 | D-06 | 🟩 → 🟦 Đang làm | B – Trường (làm thay C – Danh) | nhánh `task/D-06-dedup-split` | Dùng tiếp phần làm trước của Danh; gộp `main` vào nhánh; chạy trên dữ liệu thật của G-04 |
| 59 | D-06 | 🟦 → ✅ Xong | B – Trường (làm thay C – Danh) | tag `data-v1` | Tự kiểm tra đạt trên dữ liệu thật: giữ 130.520/1.101.072 mẫu, 16.684 nhóm; train 104.283, val 13.100, test 13.137 đồ thị; nhãn 1 là 0,75/0,73/0,75%; không nhóm, hàm trùng hay cặp gần trùng nào ở hai tập (Jaccard lớn nhất 0,7969 < 0,8), `check` chạy độc lập cho cùng kết quả; chạy lại ra manifest và ba tệp đồ thị giống từng byte (manifest `31aa3311…`); 339 giây, đỉnh 1,4 GB RAM; nhóm lớn nhất 88 hợp đồng; rừng khung cho cặp gần trùng, ghi manifest theo luồng; tệp khóa `configs/data-v1.lock.json`; 53 test D-06. Mở khóa E-03 (B – Trường), D-07 (C – Danh) |
| 60 | M-03 | sửa lỗi | B – Trường | nhánh `fix/M-03-resume-stream` | Không có issue (máy không có `gh`); lỗi do prompt hoàn thiện nêu: `train.py` chỉ ghi checkpoint khi xong (ngắt giữa chừng là mất hết) và chỉ kiểm tra thư mục run sau khi train; nạp cả tập train vào RAM dưới dạng dict nên tràn bộ nhớ trên dữ liệu thật. Sửa: lưu `state.pt` (`train-state-v1`) sau mỗi epoch, chạy tiếp ra kết quả giống hệt khi không ngắt (kể cả ngắt giữa epoch, test trên CPU), từ chối state của run khác; từ chối thư mục đã có checkpoint trước khi đọc dữ liệu; đóng gói đồ thị dạng mảng (`PackedGraphs`, lô giống hệt `Batch.from_data_list`) có bộ đệm; đọc đồ thị theo luồng ở G-05 `build_vocabs` và M-04 `predict_file`; 1494 test qua |
| 61 | E-02 | 🟩 → 🟦 Đang làm | B – Trường (làm thay A – Nhi) | nhánh `task/E-02-heuristic-baseline` | Dùng tiếp nhánh đã có (mã, fixture, 12 test); gộp `main`; chạy trên val thật của `data-v1` |
| 62 | E-02 | 🟦 → ✅ Xong | B – Trường (làm thay A – Nhi) | — | Tự kiểm tra đạt: 16/16 câu lệnh fixture đúng đáp án viết tay; trên val thật 97.495 dự đoán mỗi luật qua validator `prediction-v1` (phủ đủ nút), `metrics.json` qua validator `metrics-v1` và giống từng byte với CLI của E-01; val: B0a P 0,106 R 1,000 F1 0,192, B0b P 0,166 R 0,366 F1 0,229; CLI từ chối `--eval-split test`. Chưa mở trọn việc nào (E-04 chờ E-03, I-02; R-01 chờ D-08) |
| 63 | I-02 | 🟩 → 🟦 Đang làm | B – Trường (làm thay A – Nhi) | nhánh `task/I-02-smoke-real` | Lệnh chạy thông trên lát dữ liệu thật thuộc train của `data-v1` |
| 64 | I-02 | 🟦 → ✅ Xong | B – Trường (làm thay A – Nhi) | — | Tự kiểm tra đạt: `smoke_real` một lệnh 40 đơn vị thật (10 có nhãn 1) qua D-02 (solc thật, cache mới) → D-05 → G-04 → G-05 → M-03 → M-04 → E-01, 52,5 giây CPU; 314/314 mẫu khớp `data/samples`, 314/314 đồ thị khớp hệt `data-v1`; mọi đầu ra qua validator; 6 lỗi giao tiếp ghi ở `docs/reports/integration-2.md` với chủ module và cách xử lý (không có issue vì máy không có `gh`); cài 55 bản solc còn thiếu. Chưa mở trọn việc nào (E-04 chờ E-03) |
| 65 | E-03 | 🟩 → 🟦 Đang làm | B – Trường | nhánh `task/E-03-slither-baseline` | Dùng tiếp phần làm trước đã có trên `main`; chạy trên hợp đồng của test `data-v1` |
| 66 | E-03 | 🟦 → ✅ Xong | B – Trường | — | Tự kiểm tra đạt: Slither 0.11.6 chạy trên đơn vị biên dịch D-02 dựng lại (kể cả biến thể), 3 tiến trình, timeout 600 giây; chạy được 2.321/2.327 tệp (99,74%), 3.336/3.347 hợp đồng (99,67%), 6 lỗi ghi ở `failures.jsonl`; 95.690 dự đoán qua validator `prediction-v1` (phủ đủ nút của 13.086 đồ thị); kiểm tra tay 10 cảnh báo (seed 0): ánh xạ đúng nút cả 10; chạy lại từ cache ra cùng tệp; không tính chỉ số trên test. Mở khóa E-04 (C – Danh; B – Trường làm thay) |
| 67 | E-03 | sửa lỗi | B – Trường | nhánh `fix/E-03-imported-source` | Không có issue (máy không có `gh`). Hàm nằm trong tệp được import có `span` tính trên tệp đó, không phải `file_path`; B1 đã so sai tệp. Thêm `eval/graph_source.py` (tệp chứa hàm = tên nguồn thứ `chỉ số` sau khi sắp, khớp `source_ref` trên 13.137/13.137 đồ thị test); dựng lại dự đoán test từ cache: 61 nút đổi, 2.354 nút bị báo; 1 test mới. Lỗi số 7 của `integration-2.md` |
| 68 | I-03 | 🟩 → 🟦 Đang làm | B – Trường | nhánh `task/I-03-demo` | Dùng tiếp khung demo đã có trên `main`; thay bộ biên dịch tạm bằng D-02 và bộ chấm giả bằng checkpoint (mock của I-01, final của `run_full`) |
| 69 | I-03 | 🟦 → ✅ Xong | B – Trường | — | Tự kiểm tra đạt: demo dùng D-02 → G-01…G-03 → M-04 với τ của checkpoint (final của `run_full` nếu có, không thì mock có cảnh báo); 5 mẫu (mẫu 5 thuộc test `data-v1`, chỉ lưu đường dẫn và sha256); test huấn luyện lại checkpoint mock cố định và so 5 JSON với `demo/expected/`; mã thoát 2–7 đúng; bản clone mới (Python 3.13, torch CPU) cài theo hướng dẫn và chạy demo được, 1516 test qua. Chưa mở trọn việc nào: R-02 còn chờ E-05; I-04, X-02 còn chờ E-04; R-06 còn chờ R-01, R-02, R-03 |
| 70 | I-03 | sửa lỗi | B – Trường | nhánh `fix/I-03-d5-formats` | Không có issue (máy không có `gh`). `demo.expected --all-formats` không còn ghi bản text, HTML của mẫu 5 (hai bản này in mã của tác giả), để `run_full` không đưa mã đó vào `results/demo/`; 1 test mới |
| 71 | D-07 | 🟩 → 🟦 Đang làm | B – Trường (làm thay C – Danh) | nhánh `task/D-07-label-audit` | Theo thiết kế ở `plan/ban-giao-tam-dung.md` mục 4: giao thức, `audit.py`, lấy 75 + 75 câu lệnh từ test của `data-v1` (seed 20261207); người chấm là tác tử AI (Claude Opus 5.5, mức max): hai lượt chạy song song, mỗi lượt một thư mục riêng |
| 72 | D-07 | 🟦 → ✅ Xong | B – Trường (làm thay C – Danh) | — | Tự kiểm tra đạt: 150 mục (75 nhãn 1, 75 neutral có lời gọi) từ test `data-v1`, seed 20261207; người chấm là tác tử AI (AI-1, AI-2, phân xử AI-3, Claude Opus 5.5), ghi rõ trong báo cáo; lượt 1 khóa sha256 `c07d7751…` trước lượt 2; κ 0,922 (5 mã, bootstrap 0,859–0,968), 0,933 (hai mức); 7 bất đồng đều phân xử có lý do; tầng nhãn 1 chỉ 2/75 `dung` (Wilson 0,7–9,2%), 56 `khong_khai_thac`, 17 `khong_lien_quan`; neutral 73/75 `dung`; tỷ lệ gia trọng 87,0% (83,5–89,6%); A056, A116 chấm lại sau khi sửa phiếu (hàm trong tệp import); mã train không đọc kết quả audit (test). Mở khóa D-09 (B – Trường) |
| 73 | D-09 | 🟩 → 🟦 Đang làm | B – Trường | nhánh `task/D-09-audit-round2` | Lượt 2 đã chấm song song với lượt 1 trong đợt của D-07 (tác tử AI-2, không được biết thư mục của lượt 1); việc này chỉ còn tự kiểm tra và đóng việc |
| 74 | D-09 | 🟦 → ✅ Xong | B – Trường | — | Tự kiểm tra đạt: `audit check data/audit/audit_2.csv` 0 lỗi (150/150 mục, không ô trống, mã hợp lệ với tầng); 20 mục `khong_chac` đều có ghi chú; cùng `items.csv` của D-07; `audit_2.csv` (sha256 `f53b5f2f…`) đưa vào sau khi lượt 1 đã khóa; trùng lượt 1 ở 143/150 mục (κ 0,922). Người chấm là tác tử AI [ĐX]; không tham gia phân xử vì giao thức đòi người phân xử khác hai người chấm [ĐX]. Mở khóa D-08 (A – Nhi; B – Trường làm thay) |
| 75 | D-08 | 🟩 → 🟦 Đang làm | B – Trường (làm thay A – Nhi) | nhánh `task/D-08-data-stats` | Viết `sbpvd.data.stats` (đếm lại từ `data/splits` sau khi kiểm tra khóa, so với manifest; mẫu hàm train cho Slither; tóm tắt D-07/D-09) để sinh `docs/reports/data-stats.md` |
| 76 | D-08 | 🟦 → ✅ Xong | B – Trường (làm thay A – Nhi) | — | Tự kiểm tra đạt: `python -m sbpvd.data.stats report` kiểm tra khóa `data-v1` rồi đếm lại, khớp manifest ở cả 3 tập (130.520 hàm, 967.610 câu lệnh, 7.208 nhãn 1); chạy lại giống từng byte; mục 6 "hạn chế nhãn" có 6 điểm kèm số (nhãn 1 chỉ 2/75 là lỗ hổng gây hại được; Slither cảnh báo 91/499 hàm neutral của train, 18,2%); 5 test mới, 1533 test qua. Mẫu Slither lấy từ train [ĐX]. Mở khóa R-01 (A – Nhi; B – Trường làm thay) |
| 77 | D-08 | sửa lỗi | B – Trường (làm thay A – Nhi) | nhánh `fix/D-08-ratio-format` | Không có issue (máy không có `gh`); B tự phát hiện khi viết R-01. Cột "Nhãn 0 trên mỗi nhãn 1" của `data-stats.md` mục 2 làm tròn 1 chữ số rồi in 2 chữ số (8,125 hiện thành "8,10"); bỏ làm tròn trước, sinh lại (Tổng 8,13; `data-stats.json` không đổi); thêm `test_ratio_column_keeps_two_real_decimals` (hỏng trên mã cũ, đạt trên mã mới). Trạng thái vẫn ✅ |
| 78 | R-01 | 🟩 → 🟦 Đang làm | B – Trường (làm thay A – Nhi) | nhánh `task/R-01-data-report` | Viết `report/02-du-lieu-sbp.md` (sơ đồ pipeline, ví dụ thật trước/sau khi gỡ khóa, số liệu từ `data-stats.md`, `label-audit.md`) và slide phần 2 |
| 79 | R-01 | 🟦 → ✅ Xong | B – Trường (làm thay A – Nhi) | — | Tự kiểm tra đạt: ví dụ thật `DataWalletCrowdsale.claimRefund` (SmartBugs-wild, train) trước và sau khi gỡ khóa, `diff` chỉ khác 1 dòng, byte gỡ khớp `removed_src`, nhãn khớp `train.jsonl`; script đối chiếu 133 số của báo cáo và 67 số của slide với `data-stats.md`, `label-audit.md`, `author-dataset.md`, báo cáo E-02 (3 số còn lại truy được, ghi ở mục 2.10); mục 2.9 có 7 hạn chế kèm số. Slide Marp 11 trang [ĐX], chưa xuất PDF; 1534 test qua. Chưa mở trọn việc nào: R-05 còn chờ R-02, R-03, E-05; R-06 còn chờ R-02, R-03 |
| 80 | E-04 | 🟩 → 🟦 Đang làm | B – Trường (làm thay C – Danh) | nhánh `task/E-04-run-full` | Viết lệnh chạy toàn bộ `run_full` (tune → chọn final theo val → main 3 seed → B0, B1 → lặp lại GPU → phân tích → bootstrap → bảng → demo → mẫu lỗi), chạy tiếp được khi bị ngắt, khóa test trong mã; phần I-04 (lệnh một dòng, `reproduce.md`) làm trước trên cùng nhánh. Chưa chạy trên test của `data-v1` |
| 81 | E-04 | 🟦 (gộp phần không cần số liệu) | B – Trường (làm thay C – Danh) | nhánh `task/E-04-run-full` | Gộp vào `main` để máy chạy chính thức lấy được mã; E-04 vẫn 🟦 tới khi có số liệu. Đã có: `run_full` đủ 11 bước, `--check` (SS-GNN 1 epoch trên train/val thật, run `check-ssgnn-1ep-5c465f00`: nạp lại, dự đoán val 97.495 dòng, validator 0 lỗi, E-01, F1 val nạp lại trùng checkpoint; không đọc test, không ghi registry; ước tính lưới full 18/48/158 giờ, reduced 6/16/54 giờ với 11/30/100 epoch mỗi run trên RTX 3050 Ti); mock trọn chuỗi tới `DONE.json` qua `run-full.ps1 -Mock` (15 giây) và `run-full.sh --mock` (14 giây); đường dẫn ghi ra tính từ `implement/`; tự chạy lại khi Windows khóa tệp tạm thời (lỗi gặp thật khi thử `.sh`); 16 test `test_run_full`. Phần I-04 (`run-full.ps1`, `run-full.sh`, `docs/reproduce.md`) làm trước; I-04 vẫn ⬜ vì cần E-04 |
| 82 | E-05 | ⬜ (chuẩn bị trước) | B – Trường | nhánh `task/E-05-prep` | Chưa sẵn sàng (cần E-04). Làm trước phần không cần số liệu: đặc tả `docs/specs/error-analysis-protocol.md` (5 mã nguyên nhân xét theo thứ tự, tiêu chí nhiễu nhãn gắn với mã D-07, hướng dẫn cho tác tử phân loại), module `sbpvd.eval.error_analysis` (`sheet`, `check`, `report`; CSV không chứa mã, ca minh họa không chép mã `sbp_dataset`), mẫu lỗi có thêm mã của cả hàm; bước 9 của `run_full` tự lập phiếu và khung `docs/reports/error-analysis.md` có sẵn E5-audit; 7 test mới |
| 83 | R-02 | ⬜ (chuẩn bị trước) | B – Trường | nhánh `task/R-02-draft` | Chưa sẵn sàng (cần E-05). Viết trước phần không cần số liệu: `report/03-bieu-dien-ma-demo.md` thêm hạn chế bỏ hàm (9 hàm quá lớn, 34.742 hàm thân rỗng), mục 3.8 B1 (cách chạy, độ phủ 2.321/2.327 tệp test của E-03, ánh xạ 10/10), mục 3.9 kịch bản demo 4 bước và phương án dự phòng, mục 3.10 cách làm E-05; thêm `slides/03-bieu-dien-ma-demo.md` (Marp, 10 trang). Còn chờ: kết quả B1 trên test, đầu ra demo với checkpoint final, bảng phân tích lỗi. |
| 84 | R-04 | ✅ (bổ sung) | B – Trường (làm thay A – Nhi) | nhánh `fix/R-04-slide-phan-1`; không có issue (máy không có `gh`) | Bổ sung phần còn nợ: slide phần 1 `implement/slides/01-boi-canh.md` (Marp, 9 trang, người trình bày A – Nhi). Tự kiểm tra theo hai tiêu chí của R-04: 13/13 thẻ TL trong nội dung có trang, mọi ý ĐX ghi nhãn, không nhắc Fig. 11/Table 4. Báo cáo R-04 thêm mục 9. Trạng thái vẫn ✅. |
| 85 | R-03 | ⬜ (chuẩn bị trước) | B – Trường (làm thay C – Danh) | nhánh `task/R-03-draft` | Chưa sẵn sàng (cần E-04). Viết trước phần không cần số liệu: `report/04-mo-hinh-thuc-nghiem.md` (SS-GNN theo cách hiểu của nhóm kèm bảng nguồn TL/ĐX/NTC/CXM, sơ đồ kiến trúc do nhóm vẽ `report/diagrams/kien-truc-ssgnn.mmd`, số tham số đo bằng `count_parameters`, phương pháp so sánh, thiết lập, 5 câu hỏi và luật kết luận chốt trước khi chạy, 7 bảng AUTO chờ `results/tables/`, vì sao không so với 91,40%/89,77%, khung ưu và nhược điểm, hạn chế); `slides/04-mo-hinh-thuc-nghiem.md` (Marp, 10 trang, người trình bày C – Danh). Còn chờ: số liệu và nhận xét của mục 4.4, cột kết quả của mục 4.6. |
| 86 | R-05 | ⬜ (chuẩn bị trước) | B – Trường (làm thay A – Nhi) | nhánh `task/R-05-draft` | Chưa sẵn sàng (cần R-02, R-03, E-05). Làm trước phần không cần số liệu: lệnh ghép `python -m sbpvd.scripts.build_report [--check]` (4 test) sinh `report/bao-cao.md` từ mở đầu, 5 phần, bảng đối chiếu rubric 1-3-5-1; tự sinh phụ lục đóng góp từ nhật ký (người chính theo kế hoạch, người thực hiện thật, làm thay, sửa lỗi), danh mục nguồn từ sổ căn cứ, và danh sách chỗ còn chờ (hiện 30). Viết `report/00-mo-dau.md` (tóm tắt, nhãn nguồn, thuật ngữ, mục lục), `05-ket-luan.md` (khung), `90-doi-chieu-rubric.md`, `91-tai-lieu.md`. Còn chờ: số liệu, E-05, xuất PDF, B và C xác nhận phần của mình. |
| 87 | R-06 | ⬜ (chuẩn bị trước) | B – Trường | nhánh `task/R-06-draft` | Chưa sẵn sàng (cần R-02, R-03). Làm trước phần không cần số liệu: `implement/docs/qa-bank.md` (24 câu hỏi phản biện chia theo 4 phần, mỗi câu có người trả lời chính, ý trả lời và nguồn; 6 câu đánh dấu chờ số liệu); `implement/slides/README.md` (thứ tự trình bày, quy ước Marp chung, cách xuất PDF, danh sách kiểm tra buổi diễn tập). Slide của cả bốn phần đã có. Còn chờ: số liệu ở slide phần 3, 4; xuất PDF; buổi diễn tập đủ ba người (cần người thật). |
| 88 | I-04 | ⬜ (chuẩn bị trước) | B – Trường (làm thay C – Danh) | nhánh `task/I-04-reproduce` | Chưa sẵn sàng (cần E-04). Thêm `run_full --reproduce <run_id>`: dựng lại cấu hình từ cấu hình final trong Git hoặc lưới P-04 (khớp `config_hash`), kiểm tra `manifest_hash`, `vocab_hash`, huấn luyện lại trong `runs/reproduce/`, so P/R/F1 val với registry (trùng khớp ≤ 1e-9 trên CPU, dung sai 0,005 cho GPU); không đọc test, không ghi registry; test trên bản clone giả lập không có `runs/`. Quyền của `--post-train-agent` thêm đúng hai đường dẫn Python của bản clone I-04 (có test). `docs/reproduce.md` mục 7. Còn chờ: chạy thật trên bản clone sau lần chạy chính thức. |
| 89 | E-04 | 🟦 (bổ sung phần không cần số liệu) | B – Trường (làm thay C – Danh) | nhánh `task/I-04-reproduce` | Thêm `run_full --verify`: đối chiếu từng dòng hợp lệ của registry với checkpoint và dự đoán (sha256), sáu cột chỉ số với tệp metrics, khóa test (chỉ E4-main, final, `config_hash` trùng cấu hình final theo seed, mỗi (phương pháp, seed) một dòng); ghi `results/verify.json`; không đọc test, không ghi registry. Test: lần chạy giả đạt; sửa một F1, một sha256, một đường dẫn thì báo đúng dòng. pytest 1564 passed, 1 skipped. |
| 90 | E-04 | 🟦 (bổ sung: prompt sau huấn luyện) | B – Trường (làm thay C – Danh) | nhánh `task/E-04-post-train-prompt` | Thêm `prompt/prompt-sau-train.md`: phiên agent mới không cần ngữ cảnh, đối chiếu DONE.json và registry (`--verify`, so bảng với registry), tái lập một run chính trên bản clone sạch (I-04), đóng E-04, I-04, E-05 (tác tử AI phân loại), R-03, R-02, bổ sung I-03 với checkpoint final, điền số cho R-06 và R-05, liệt kê X-xx đủ điều kiện mà không chạy. Test mới giữ prompt khớp repo (tệp, mô-đun, cờ, đoạn so bảng chạy trên lần chạy giả). `results/vocab.json` không lên Git. Viết lại `plan/ban-giao-tam-dung.md` theo hiện trạng. pytest 1565 passed, 1 skipped |
| 91 | E-04 | 🟦 (bổ sung: chạy trên CPU) | B – Trường (làm thay C – Danh) | nhánh `task/E-04-cpu` | Đo trên CPU với `data-v1` thật (`results/check/cpu-batch-timing.json`, không đọc test): SS-GNN 53,4/40,8/30,6/31,4/37,3 ms mỗi lô ở 1/2/4/8/16 luồng, tức với 4 luồng ngang GPU; ước tính trên CPU lưới full 37,5 giờ, reduced 14,0 giờ (30 epoch mỗi run). `preflight` ghi `torch_threads` và loại CPU; `--reproduce` tự dùng lại số luồng của lần chạy chính thức (trên CPU chỉ trùng khớp khi cùng số luồng, cùng loại CPU). `reproduce.md` mục 1, 3, 4, 7; prompt sau train mục 3 (dùng kết quả tái lập sẵn trên máy huấn luyện; khác loại CPU thì chấp nhận `trong_dung_sai`); bàn giao mục 2.5 |
| 92 | E-04 | 🟦 (bổ sung: thuê máy GPU) | B – Trường (làm thay C – Danh) | nhánh `task/E-04-gpu-thue` | Bàn giao mục 2.6: thuê GPU không nhanh hơn bao nhiêu (trên GPU laptop SS-GNN 33,8–39,1 ms mỗi lô, gần như không đổi theo d_h, K; GPU đỉnh 78,6 MB; `results/check/technical-check.json`), nên chọn GPU thường, CPU xung nhịp cao; driver phải hỗ trợ CUDA 13.2; chạy `--check --device cuda` trước khi quyết; tái lập I-04 bằng `--device cuda`. Chỉ sửa tài liệu |
