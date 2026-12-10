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

1. Mở các trang HTML và tệp JSON đã sinh sẵn trong `results/demo/`. Thư mục này nằm trong Git, sinh bằng checkpoint final (mục 8), nên dùng được cả trên máy không có checkpoint.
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
- **Chỉ có tệp `checkpoint.pt` là đủ.** Demo đọc cấu hình, τ và bộ từ vựng từ chính checkpoint, không cần các tệp khác trong thư mục run.
- **Đầu ra mong đợi** với checkpoint final nằm ở `results/demo/`. Chạy lại phải ra cùng câu lệnh và cùng điểm.
- **Mẫu 4 với checkpoint final** không có câu lệnh nào vượt τ. Câu lệnh trải dòng 20–23 của `pay` có điểm 0,861, nên muốn minh họa tô sáng nhiều dòng thì chạy kèm `--threshold 0.85` và nói rõ là đã hạ ngưỡng.
- **Không lấy được checkpoint** (hoặc sha256 không khớp): dùng `results/demo/` làm phương án dự phòng (mục 6), đừng thay bằng checkpoint mock khi trình bày kết quả.
