# Hướng dẫn chạy demo (I-03)

Demo tìm các câu lệnh có nguy cơ reentrancy trong một tệp Solidity. Với mỗi câu lệnh bị báo, demo in hợp đồng, hàm, dòng–cột, đoạn mã và điểm, rồi tô sáng các dòng đó trong một trang HTML.

Chuỗi xử lý giống hệt lúc dựng dữ liệu: chọn solc theo `pragma` và biên dịch bằng D-02, dựng đồ thị bằng G-01…G-04 (kể cả `call_kind` của từng câu lệnh, như D-05 làm khi dựng `data-v1`), chấm điểm bằng đúng hàm dự đoán của M-04, rồi so điểm với ngưỡng τ lưu trong checkpoint. `call_kind` cần cho loại câu lệnh External FunctionCall mà SS-GNN theo bài báo dùng; `tests/test_demo.py` kiểm tra đồ thị của demo khớp với đồ thị của bộ dữ liệu.

## 1. Cài đặt

1. Cài theo [README](../README.md), mục "Cài đặt" (cần nhóm `ml`).
2. Chạy `python -m sbpvd.env_check --install` để có đủ các phiên bản solc.
3. Lấy một checkpoint, theo một trong hai cách:
   - **Checkpoint final** do lệnh chạy chính thức ghi ra (`run_full`, xem `docs/reproduce.md`). Lệnh đó ghi đường dẫn vào `results/final-checkpoint.json`. Xem mục 8 để biết đó là run nào và cách lấy tệp khi máy không có `runs/`.
   - **Checkpoint mock** để thử khi chưa có checkpoint final: `python -m sbpvd.scripts.smoke_mock` (khoảng 10 giây trên CPU). Lệnh ghi `runs/smoke-mock/checkpoint.pt`. Checkpoint này học trên đồ thị giả, nên điểm không có ý nghĩa; demo sẽ in cảnh báo.

## 2. Lệnh

Chạy trong `implement/`:

```bash
python -m sbpvd.demo demo/samples/d1_classic_reentrancy.sol
python -m sbpvd.demo demo/samples/d4_multiline_unicode.sol --format html --out d4.html
python -m sbpvd.demo <tệp.sol> --checkpoint <checkpoint.pt> --format json
```

- `--checkpoint`: bỏ trống thì dùng checkpoint final; chưa có checkpoint final thì dùng checkpoint mock.
- `--format`: `text` (mặc định), `json`, `html`. Trang HTML tự chứa, mở được bằng trình duyệt mà không cần mạng.
- `--threshold`: ngưỡng điểm. Mặc định là τ lưu trong checkpoint, tức ngưỡng đã chọn trên validation.
- `--device`: `cpu` (mặc định) hoặc `cuda`.
- Phiên bản solc được chọn theo dòng `pragma`, giống D-02. Tệp import tệp khác thì các tệp đó phải nằm trong thư mục chứa tệp được phân tích.

Đầu ra JSON có trường `model` (`run_id` của checkpoint, và `mock` cho biết có phải checkpoint mock không).

## 3. Mã thoát

| Mã | Nghĩa |
| ---: | --- |
| 0 | Thành công |
| 2 | Sai tham số dòng lệnh |
| 3 | Không thấy tệp |
| 4 | `pragma` không khớp phiên bản solc nào được hỗ trợ, hoặc tệp không có `pragma` |
| 5 | solc báo lỗi biên dịch, kể cả khi thiếu tệp được import |
| 6 | Tệp không có hàm nào có thân (chỉ có interface, hàm trừu tượng hoặc hàm rỗng) |
| 7 | Không có checkpoint, hoặc không nạp được checkpoint |

## 4. Năm mẫu demo

| Mẫu | Minh họa |
| --- | --- |
| `demo/samples/d1_classic_reentrancy.sol` | Reentrancy kinh điển: gửi tiền rồi mới trừ số dư |
| `demo/samples/d2_checks_effects_interactions.sol` | Cùng hợp đồng, sửa theo checks-effects-interactions |
| `demo/samples/d3_nonreentrant_guard.sol` | Hàm có `nonReentrant`: mô hình không thấy modifier nên vẫn có thể báo (hạn chế đã nêu) |
| `demo/samples/d4_multiline_unicode.sol` | Câu lệnh trải nhiều dòng, chú thích tiếng Việt và emoji: kiểm tra tô sáng đúng dòng |
| `demo/samples/d5_test_contract.json` | Một hợp đồng thuộc tập test của `data-v1` (một biến thể đã gỡ khóa) |

Mẫu 5 là dữ liệu của tác giả nên mã của nó **không** nằm trong Git. Tệp `d5_test_contract.json` chỉ ghi đường dẫn trong `data/` và sha256. Máy có `data/` đúng phiên bản thì chạy được:

```bash
python -m sbpvd.demo data/variants/files/306d0619af2cfb64/KaliShareManager.sol
```

## 5. Đầu ra mong đợi

- `demo/expected/*.json` là đầu ra của 5 mẫu với **checkpoint mock cố định** (`smoke_mock` seed 0, 200 đồ thị, 5 epoch, lô 32, CPU; kiến trúc `paper/typeattn/stmt-types-v1`). Đầu ra của mẫu 5 bỏ trường `code` (đoạn mã).
- Với checkpoint mock và τ của nó (0,6836), mẫu 1–3 báo dòng gửi tiền, mẫu 4 **không** báo câu lệnh nào. Muốn minh họa tô sáng nhiều dòng ở mẫu 4 bằng checkpoint mock thì hạ ngưỡng: `--threshold 0.65` báo một câu lệnh trải các dòng 20–23 của hàm `pay` (điểm 0,670). Điểm của checkpoint mock không có ý nghĩa; chỉ dùng để thử luồng chạy.
- `tests/test_demo.py` huấn luyện lại checkpoint đó rồi so khớp: cùng câu lệnh, cùng dòng–cột, điểm lệch không quá 0,002.
- Ghi lại sau khi đổi mã demo hoặc mô hình: `python -m sbpvd.demo.expected --checkpoint runs/smoke-mock/checkpoint.pt`.
- Đầu ra với checkpoint final do `run_full` ghi vào `results/demo/` (JSON, text và HTML).

## 6. Phương án dự phòng khi trình bày

Nếu máy trình bày không chạy được demo:

1. Mở các trang HTML và tệp JSON đã sinh sẵn trong `results/demo/`. Thư mục này nằm trong Git, sinh bằng checkpoint final (mục 8), nên dùng được cả trên máy không có checkpoint. Bản tĩnh của trang demo là `results/demo/demo-mo-hinh.html` (mục 10), của trang toàn trình là `results/demo/toan-trinh.html` (mục 11).
2. Chỉ khi không có `results/demo/` mới sinh bản với checkpoint mock: `python -m sbpvd.demo.expected --checkpoint runs/smoke-mock/checkpoint.pt --out runs/demo-backup --all-formats`. Nói rõ khi trình bày rằng đây là checkpoint mock.

## 7. Hạn chế cần nói khi trình bày

- Mô hình chỉ nhìn thân hàm. Modifier như `nonReentrant` không có trong đồ thị (mẫu 3).
- Nhãn huấn luyện sinh tự động từ bản vá của SBP. Một câu lệnh bị báo nghĩa là "giống các câu lệnh đã được vá", chưa chắc là lỗ hổng.
- Demo không thay cho kiểm toán; mọi câu lệnh bị báo cần người đọc lại.

## 8. Checkpoint final

- **Run nào.** Checkpoint final là của run `tune-ssgnn-16-75f279ea`. Đây là SS-GNN với cấu hình đã chốt (`config_hash` `75f279ea55598b5a`, seed 0), huấn luyện trong lần chạy chính thức của E-04. τ lưu trong checkpoint là 0,9741. `results/final-checkpoint.json` ghi đường dẫn và sha256 của tệp.
- **Không nằm trong Git.** Thư mục `runs/` không đưa lên Git, nên máy vừa clone chưa có checkpoint. Nếu chạy demo khi chưa có tệp, lệnh sẽ dùng checkpoint mock và in cảnh báo.
- **Cách lấy khi máy không có `runs/`:**
  1. Trên máy đã huấn luyện, lấy tệp `implement/runs/tune-ssgnn-16-75f279ea/checkpoint.pt` (khoảng 1,9 MB).
  2. Chép tệp vào đúng đường dẫn đó trên máy trình bày, tính từ `implement/`.
  3. Kiểm sha256. Kết quả phải trùng `checkpoint_sha256` trong `results/final-checkpoint.json`:
     ```bash
     python -c "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" runs/tune-ssgnn-16-75f279ea/checkpoint.pt
     ```
     PowerShell dùng được lệnh `Get-FileHash runs\tune-ssgnn-16-75f279ea\checkpoint.pt` (in chữ hoa).
  4. Chạy demo **không** kèm `--checkpoint`. Đầu ra JSON phải có `"run_id": "tune-ssgnn-16-75f279ea"` và `"mock": false`.
- **Chỉ có tệp `checkpoint.pt` là đủ** cho CLI, công cụ phát hiện và trang demo (mục 10): demo đọc cấu hình, τ và bộ từ vựng từ chính checkpoint.
- **Đầu ra mong đợi** với checkpoint final nằm ở `results/demo/`. Chạy lại phải ra cùng câu lệnh và cùng điểm.
- **Mẫu 4 với checkpoint final** không có câu lệnh nào vượt τ. Câu lệnh trải dòng 20–23 của `pay` có điểm 0,861, nên muốn minh họa tô sáng nhiều dòng thì chạy kèm `--threshold 0.85` và nói rõ là đã hạ ngưỡng.
- **Không lấy được checkpoint** (hoặc sha256 không khớp): dùng `results/demo/` làm phương án dự phòng (mục 6), đừng thay bằng checkpoint mock khi trình bày kết quả.

## 9. Giao diện web (X-06)

Giao diện web bọc đúng pipeline của CLI (mục 2), nên cùng một tệp và cùng ngưỡng sẽ cho cùng câu lệnh bị báo và cùng điểm. Không cần cài thêm thư viện: máy chủ dùng `http.server` của Python, trang web không tải gì từ Internet.

**Mở giao diện.** Từ thư mục gốc của repo:

```powershell
.\run-demo.ps1
```

hoặc trong `implement/`: `python -m sbpvd.demo.webapp`. Trình duyệt tự mở trang demo `http://127.0.0.1:8765/demo` (mục 10); công cụ phát hiện ở `http://127.0.0.1:8765`. Nếu cổng 8765 bận, chương trình tự thử 8766 đến 8775 và in địa chỉ thật. Dừng bằng Ctrl+C trong cửa sổ đã chạy lệnh.

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `--checkpoint <tệp>` | checkpoint khác; mặc định là checkpoint final (mục 8). Dùng checkpoint mock thì trang hiện dải cảnh báo màu đỏ ở đầu trang |
| `--ensemble` | chạy bằng bộ gộp ba mô hình của X-09 (báo khi ít nhất 2/3 mô hình báo, ngưỡng 0,5) thay cho checkpoint final; từ gốc repo: `.\run-demo.ps1 -Ensemble`. Cần đủ ba checkpoint trong `runs/`. Không dùng khi trình bày: slide và kịch bản lấy số của checkpoint final |
| `--device cpu\|cuda` | mặc định `cpu`, đủ nhanh cho năm mẫu |
| `--port <số>` | cổng, mặc định 8765 |
| `--no-browser` | không tự mở trình duyệt |

**Trên màn hình.**

- Cột trái: năm mẫu demo, nút mở tệp `.sol` hoặc dán mã mới, kết quả F1 trên tập test (biểu đồ, bấm "Xem bảng" để xem số), chênh lệch bootstrap và hai khối "Mô hình trả lời câu hỏi gì?", "Hạn chế".
- Giữa: mã nguồn. Câu lệnh có điểm từ ngưỡng trở lên được tô vàng, kèm nhãn điểm ở cuối dòng. Thanh ngưỡng chạy từ 0,5 đến 1; vạch τ đánh dấu ngưỡng đã chọn trên validation. Kéo thanh ngưỡng chỉ đổi phần tô sáng, không chạy lại mô hình.
- Cột phải: danh sách câu lệnh bị báo (bấm để nhảy tới dòng), bảng theo hàm, các hàm bị bỏ qua và lý do.

**Phím tắt** (bấm `?` trên trang để xem): `1`–`5` chọn mẫu, `E` sửa mã, `Ctrl+Enter` phân tích, `Esc` hủy sửa, `F` chế độ trình chiếu (ẩn cột trái, chữ to), `[` `]` câu lệnh bị báo trước/sau, `T` về τ.

**Mở thẳng một mẫu:** thêm `#d1` … `#d5` vào địa chỉ, ví dụ `http://127.0.0.1:8765/#d4`.

**Gợi ý khi trình bày hoặc quay video.**

- Mẫu 1: mô hình báo dòng 14 (gửi tiền), điểm 0,991.
- Mẫu 4: ở τ không có câu lệnh nào vượt ngưỡng. Kéo ngưỡng xuống 0,86 thì câu lệnh trải dòng 20–23 được tô cả bốn dòng. Nói rõ là đã hạ ngưỡng (như mục 8).
- Sửa mã ở mẫu 1: thay **cả hai dòng 14 và 15** bằng `payable(msg.sender).transfer(amount);` rồi bấm Phân tích. Chỉ thay dòng 14 thì dòng 15 còn dùng biến `ok` đã mất, solc báo lỗi biên dịch. Sau khi sửa, câu lệnh mới vẫn bị báo (điểm 0,986), vì tiền vẫn được gửi trước khi trừ số dư.
- Mẫu 5 là mã của tác giả (`sbp_dataset`, không có giấy phép). Chỉ chạy được khi máy có thư mục `data/` của nhóm. Video đưa lên chỗ công khai thì bỏ mẫu 5, hoặc không quay phần mã của nó.

**Giới hạn của giao diện.**

- Chỉ nhận một tệp `.sol`, tối đa 1 MB. Tệp có `import` tệp khác sẽ báo lỗi biên dịch: chạy bằng CLI trong thư mục có đủ tệp.
- Mặc định máy chủ chỉ nghe ở `127.0.0.1`, máy khác trong mạng không vào được.
- Không chạy được giao diện thì dùng phương án dự phòng ở mục 6.

## 10. Trang demo (R-06)

Trang dùng cho phần demo khi trình bày (khung 15 phút; kịch bản ở `slides/kich-ban-demo.md`). Trang `/demo` cho xem kết quả nhóm làm được: đưa vào một hợp đồng Solidity, mô hình SS-GNN đã huấn luyện chỉ ra câu lệnh có nguy cơ reentrancy. Cách làm, số liệu đánh giá và giới hạn nằm ở slide; trang không hiện điểm, ngưỡng hay biểu đồ.

| Tình huống | Hợp đồng (nhóm tự viết) | Kết quả với checkpoint final |
| --- | --- | --- |
| 1. Két heo đất | `HeoDat.sol`: `rutTien` gửi tiền trước, trừ số dư sau | báo dòng 13 (lời gọi gửi tiền) |
| 2. Két heo đất an toàn | `HeoDat.sol`: `chuyenSo` chỉ chuyển số dư trong sổ | không báo câu lệnh nào |
| 3. Khảo sát có thưởng | `KhaoSat.sol`: `traLoi` trả thưởng trước, đánh dấu "đã trả lời" sau | báo dòng 17 (lời gọi trả thưởng) |
| 4. Điểm danh lớp học | `LopHoc.sol`: `diemDanh` gọi hàm hợp đồng khác để ghi sổ, không gửi tiền | không báo (lời gọi ra ngoài ở dòng 18 nhưng an toàn) |
| 5. Mã của bạn | dán mã hoặc mở tệp `.sol` (chỉ khi chạy máy chủ) | kết quả thật của mô hình |

Với mỗi câu lệnh bị báo, trang tô đỏ dòng đó trong mã và ghi câu lệnh làm gì (theo loại lời gọi ra ngoài, tính như D-05: gửi tiền bằng `.call`, gọi hợp đồng khác, `transfer`…) cùng nguy cơ bị gọi ngược lại. Danh sách "Từng hàm mô hình đã đọc" cho thấy hàm nào không có gì, hàm nào có câu lệnh bị báo.

**Mở trang.** Chạy `.\run-demo.ps1` ở gốc repo; trình duyệt tự mở `http://127.0.0.1:8765/demo`. Máy chủ kiểm tra sẵn bốn tình huống mẫu lúc khởi động và in "Trang demo sẵn sàng" khi xong.

**Điều khiển.** `1`–`5` (hoặc `←` `→`, `PageUp` `PageDown` của bút trình chiếu) chọn tình huống; `Enter` kiểm tra; `E` sửa mã, `Ctrl+Enter` kiểm tra mã đã sửa, `Esc` hủy sửa; "Khôi phục mã gốc" quay về mã ban đầu; `F` toàn màn hình. Riêng tình huống 1 có nút "Vá lỗi": bấm để đổi sang bản đã vá reentrancy (gạch sổ trước lời gọi); mô hình vẫn báo bản đã vá (minh họa giới hạn), tải lại trang thì về bản lỗi. Ở tình huống 5, kéo thả tệp `.sol` vào trang cũng được. Mở thẳng một tình huống bằng địa chỉ, ví dụ `/demo?th=diemdanh` (mã: `loi`, `antoan`, `khaosat`, `diemdanh`, `rieng`).

**Máy chủ.**

- `GET /api/showcase`: bốn tình huống mẫu kèm kết quả đã kiểm tra lúc khởi động.
- `POST /api/check` với JSON `{"source", "filename"}`: kiểm tra một hợp đồng bằng đúng chuỗi xử lý của công cụ phát hiện (`pipeline.analyze`). Mỗi câu lệnh có `flag` (điểm ≥ τ của checkpoint) và `call` (loại lời gọi ra ngoài hoặc null). Lỗi biên dịch trả mã 400 kèm thông báo, như `POST /api/analyze` (mục 9).
- `python -m sbpvd.demo.showcase` in kết quả bốn tình huống mẫu ra dòng lệnh; `--json` in toàn bộ dữ liệu của trang.

**Bản tĩnh dự phòng.** `results/demo/demo-mo-hinh.html` là một tệp tự chứa, kết quả bốn tình huống mẫu đã chạy sẵn bằng checkpoint final, mở thẳng bằng trình duyệt; không sửa mã và không dán mã được. Sinh lại sau khi đổi mô hình, tình huống hay mã của trang (`tests/test_demo_showcase.py` báo lỗi nếu bản tĩnh không còn khớp mã của các tình huống):

```powershell
cd implement
python -m sbpvd.demo.showcase --snapshot
```

## 11. Trang toàn trình (R-06, trang phụ khi hỏi đáp)

Trang `/toan-trinh` cho một hợp đồng đi qua mọi phần nhóm đã làm, theo 8 bước, mỗi bước một thông điệp và ghi mã các việc nó minh họa. Trang này dài, không dùng trong 15 phút demo; khi bị hỏi về cách dựng dữ liệu, đồ thị hay tái lập thì mở đúng bước đó (bảng ở phụ lục của `slides/kich-ban-demo.md`).

| Bước | Thông điệp | Chạy trực tiếp | Việc |
| --- | --- | --- | --- |
| 1. Dữ liệu | Nhãn tự sinh từ chỗ lập trình viên đã đặt khóa | nhận khóa, gỡ khóa, biên dịch lại và so AST, gán nhãn L1, xuất đồ thị, bằng đúng mã đã dựng `data-v1`; kèm phễu số liệu của cả kho mã | P-02, S-01, D-01…D-06, D-08, D-10 |
| 2. Đồ thị mã | Nút là câu lệnh, trong nút là cây AST | CFG của từng hàm, nút ảo `v_fun`/`v_loop`, loại câu lệnh, cây AST con | P-03, S-02, G-01…G-05 |
| 3. Mô hình | 7 mô hình cùng chấm một hàm | SS-GNN, B2, B3 và bốn lớp GNN của X-01, mỗi mô hình với checkpoint final và τ của nó | P-04, M-01…M-04, X-01 |
| 4. Phát hiện | Công cụ chỉ ra câu lệnh cần xem lại | kết quả của công cụ phát hiện trên mã gốc; nút mở công cụ đầy đủ (mục 9) | I-03, X-06 |
| 5. Kết quả | SS-GNN hơn rõ ai, chưa hơn rõ ai | F1 trên test, hiệu F1 và khoảng bootstrap Q1–Q4, 8 phép so của X-01 | S-03, E-01…E-04, X-01 |
| 6. Lỗi và nhãn | Lỗi nằm ngoài thân hàm; nhãn là "chỗ đặt khóa" | nguyên nhân lỗi E-05, nhãn tự động so với chấm tay | D-07, D-09, E-05 |
| 7. Tái lập | Mọi con số truy được về một run | `--verify`, dung sai GPU, tái lập trên bản clone sạch, lệnh chạy lại | P-05, I-01, I-02, I-04 |
| 8. Tổng kết | Nhóm đã làm những việc gì | bảng mọi việc trong `plan/trang-thai-cong-viec.md`; bấm một việc để quay lại bước của nó | tất cả |

**Mở trang.** Chạy `.\run-demo.ps1` ở gốc repo, rồi mở `http://127.0.0.1:8765/toan-trinh`. Lúc khởi động, sau khi chấm sẵn ví dụ của trang demo (mục 10), máy chủ chạy sẵn mẫu 3 ở luồng nền: khi cửa sổ dòng lệnh in "Trang toàn trình sẵn sàng (7 mô hình)" thì trang mở ra là có ngay. Trong lúc đó, công cụ phát hiện phải chờ vài giây.

**Điều khiển.** `←` `→` (hoặc `PageUp` `PageDown` của bút trình chiếu) chuyển bước; `1`–`8` nhảy tới bước; `F` toàn màn hình; ở bước 2, `↑` `↓` chuyển nút. Ô "Mẫu" đổi giữa d3 (có khóa, đi qua đủ bước gỡ khóa), d1, d2, d4; mở thẳng một mẫu và một bước bằng địa chỉ, ví dụ `/toan-trinh?mau=d1#3`. Mẫu 5 (mã của tác giả) không bao giờ có ở trang này.

**Dữ liệu của trang.**

- Bước 1–4 chạy trực tiếp trên mẫu (`python -m sbpvd.demo.journey --sample d3` in cùng kết quả ra dòng lệnh). Bước dữ liệu làm việc trong một thư mục tạm, không đọc hay ghi `data/`, và cần solc 0.8.34 (`python -m sbpvd.env_check --install`).
- Bước 3 dùng checkpoint final seed 0 của mọi phương pháp học trong `results/registry.csv` mà còn trên máy (`runs/`, ngoài Git). Thiếu checkpoint nào thì cột của nó không hiện; không có checkpoint nào thì trang chỉ dùng checkpoint của công cụ phát hiện.
- Bước 5–8 chỉ đọc các tệp sinh tự động đã có trong repo: `docs/reports/*-stats.md`, `results/data-stats.json`, `results/registry.csv`, `results/bootstrap.json`, `results/x01/bootstrap.json`, `results/analysis/error-causes.csv`, `results/verify.json`, `results/tolerance-gpu.json`, `results/reproduce/`, `plan/trang-thai-cong-viec.md`. Trang không chép tay số liệu nào.

**Bản tĩnh dự phòng.** `results/demo/toan-trinh.html` là một tệp tự chứa (CSS, JS và kết quả của 4 mẫu đã chạy sẵn bằng checkpoint final), mở thẳng bằng trình duyệt, không cần máy chủ, checkpoint hay mạng. Đầu trang có dải vàng ghi rõ đây là bản tĩnh. Sinh lại sau khi đổi mô hình, kết quả hay mã của trang:

```powershell
cd implement
python -m sbpvd.demo.journey --snapshot
```

