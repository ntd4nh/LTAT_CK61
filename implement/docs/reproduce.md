# Chạy lại toàn bộ thí nghiệm trên một máy khác (I-04)

Tài liệu này dành cho người chạy lệnh huấn luyện chính thức, kể cả trên một máy chưa từng cài dự án (ví dụ máy HOC). Một lệnh ở gốc repo chạy hết chuỗi của E-04: chọn siêu tham số trên validation, chạy 3 seed, đánh giá trên test đúng một lần, bootstrap, rồi sinh bảng, hình, demo và mẫu lỗi. Bị ngắt giữa chừng thì chạy lại đúng lệnh đó.

Mô hình là SS-GNN theo toàn văn bài báo (`arch: paper` trong `configs/model/ssgnn.yaml`: Tree-LSTM, GCN với attention theo loại câu lệnh, lô 1024 đồ thị, Adamax có warmup). Sau khi E-04 xong, kịch bản điểm cộng X-01 chạy bằng một lệnh riêng (mục 3, bước 3).

> **Số đo thời gian và bộ nhớ ở mục 1 và mục 4 là của kiến trúc cũ** (Tree-LSTM → GGNN, d_h 150, lô 32 đồ thị). Kiến trúc theo bài báo chưa được đo trên `data-v1` thật. Trước khi chọn máy và lưới, chạy lại `-Check` (mục 3, bước 1) trên chính máy sẽ huấn luyện.

## 1. Máy cần có

| | Tối thiểu | Ghi chú |
| --- | --- | --- |
| Hệ điều hành | Windows 10/11 hoặc Linux (macOS chưa thử) | Lệnh có cả bản PowerShell (`run-full.ps1`) và bash (`run-full.sh`) |
| Python | 3.11 (đã chạy với 3.11.9; bản clone mới đã cài được với 3.13.7) | |
| GPU | Không bắt buộc. Với kiến trúc cũ, CPU 4 nhân nhanh ngang GPU laptop (mục 4); kiến trúc theo bài báo cần đo lại | Cài torch bản CUDA hợp với driver. Không có GPU thì `--device auto` tự dùng CPU |
| CPU | 4 nhân thật trở lên, xung nhịp càng cao càng tốt | Lệnh huấn luyện từng run một và tốc độ không tăng quá 4 luồng (mục 4), nên máy nhiều nhân không nhanh hơn |
| RAM | 4 GB trống trở lên | Đỉnh đo được với kiến trúc cũ, lô 32, là 2,3 GB (mục 4). Lô 1024 của kiến trúc theo bài báo cần nhiều hơn: xem dòng `[check] RAM đỉnh` (`memory.peak_rss_mb`) của `-Check` |
| Ổ đĩa | Khoảng 10 GB trống | Dữ liệu cần chép khoảng 3,2 GB. Dự đoán val và test của 63 run khoảng 3,3 GB (44 MB mỗi tập). Lệnh từ chối chạy khi ổ chứa `runs/` còn dưới 5 GB |
| Internet | Chỉ lúc cài | Tải thư viện và solc (`env_check --install`) |

## 2. Chuẩn bị máy

**Bước 1. Lấy mã và cài môi trường.** Clone repo, rồi làm theo mục "Cài đặt" của [README.md](../README.md), cài thêm nhóm `ml` theo mục "Cài thêm khi cần". Torch cài đúng chỉ mục cho máy: CPU dùng `--index-url https://download.pytorch.org/whl/cpu`; GPU thì chọn bản CUDA trên pytorch.org. Không cần nhóm `eval`, vì dự đoán Slither (B1) đã có sẵn từ E-03.

```powershell
git clone <địa chỉ repo> sbpvd
cd sbpvd\implement
python -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements-lock.txt
.venv\Scripts\python -m pip install "torch==2.15.0+cu132" --index-url https://download.pytorch.org/whl/cu132
#   máy không có GPU NVIDIA: .venv\Scripts\python -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
.venv\Scripts\python -m pip install -r requirements-ml.txt
.venv\Scripts\python -m pip install -e . --no-deps
.venv\Scripts\python -m sbpvd.env_check --install
```

Trên Linux, thay `.venv\Scripts\python` bằng `.venv/bin/python`. Bản GPU của torch 2.15.0 hiện chỉ có ở chỉ mục `cu132` và phải ghi rõ hậu tố `+cu132` (chi tiết ở đầu `requirements-ml.txt`). Driver NVIDIA phải đủ mới cho CUDA 13.2: xem `nvidia-smi`. Cài xong, `env_check` hoặc `python -c "import torch; print(torch.cuda.is_available())"` phải in `True`.

**Bước 2. Chép dữ liệu.** Dữ liệu không nằm trong Git: repo công khai, còn `sbp_dataset` của tác giả không có giấy phép phát hành lại. Chép từ máy đã dựng dữ liệu (USB, ổ chung), **giữ nguyên đường dẫn** dưới `implement/`:

| Thư mục | Cỡ | Dùng cho |
| --- | --- | --- |
| `implement/data/splits/` | 755 MB | Huấn luyện và đánh giá (bắt buộc; được kiểm tra sha256) |
| `implement/data/samples/` | 834 MB | Nguồn của mẫu neutral (E4-break) |
| `implement/data/raw/`, `implement/data/variants/` | 1,4 GB và 164 MB | Đoạn mã trong mẫu lỗi của E-05; mẫu demo số 5 |
| `implement/runs/slither-test/` | 46 MB | Dự đoán của B1 (E-03) |

Thiếu `samples`, `raw` hay `variants` thì lệnh vẫn chạy hết, nhưng phần tương ứng sẽ trống. Thiếu `runs/slither-test/` thì B1 bị bỏ qua và `DONE.json` ghi rõ điều đó.

**Bước 3. Kiểm tra dữ liệu đúng `data-v1`.** Lệnh chạy chính thức tự kiểm tra. Muốn kiểm tra riêng thì chạy:

```powershell
.venv\Scripts\python -m sbpvd.data.dedup_split verify-lock --splits data/splits --lock configs/data-v1.lock.json
```

Lệnh phải không báo lỗi. Manifest đúng có sha256 bắt đầu bằng `31aa3311`.

## 3. Chạy

Mọi lệnh dưới đây chạy ở **gốc repo**. Nếu Windows chặn chạy script, thêm `powershell -ExecutionPolicy Bypass -File` trước tên script, ví dụ `powershell -ExecutionPolicy Bypass -File .\run-full.ps1 -Check`.

| Bước | Windows | Linux | Làm gì |
| --- | --- | --- | --- |
| 0 (tùy chọn) | `.\run-full.ps1 -Mock` | `./run-full.sh --mock` | Chạy thử trọn chuỗi trên dữ liệu giả, kể cả bước test, trong vài phút |
| 1 | `.\run-full.ps1 -Check` | `./run-full.sh --check` | Kiểm tra kỹ thuật trên dữ liệu thật, rồi ước tính thời gian cho từng lưới trên chính máy này. Không đọc test |
| 2 | `.\run-full.ps1 -Grid full` | `./run-full.sh --grid full` | Chạy chính thức với lưới đầy đủ của P-04 mục 6.1 |
| 2' | `.\run-full.ps1 -Grid reduced` | `./run-full.sh --grid reduced` | Hoặc lưới thu gọn, nếu bước 1 ước tính lưới đầy đủ quá lâu |
| 3 (điểm cộng) | `.\run-full.ps1 -X01 -Grid reduced` | `./run-full.sh --x01 --grid reduced` | X-01: so lớp GNN như RQ3 của bài báo (P-04 mục 3.3). Chỉ chạy được sau khi bước 2 ghi `results/DONE.json`. Kết quả ở `implement/results/x01/`. Bước 1 in sẵn ước tính `x01-reduced` |
| 4 (mở rộng) | `.\run-full.ps1 -X08`, `-X05`, `-X04` | `./run-full.sh --x08`, `--x05`, `--x04` | X-08 (SmartCheck), X-05 (cạnh def-use), X-04 (tràn số). Đều chạy sau bước 2 và cần chuẩn bị riêng: mục 8 |
| 5 (mở rộng) | `.\run-full.ps1 -X09` | `./run-full.sh --x09` | X-09 (gộp ba mô hình SS-GNN của bước 2). Không huấn luyện, dưới một phút; chỉ cần `runs/` và `data/splits/`: mục 8 |

**Chạy trên CPU** (máy không GPU, hoặc máy CPU thuê): đặt số luồng **trước** mọi lệnh, và giữ nguyên số đó khi chạy lại sau khi bị ngắt. Lệnh ghi số luồng vào `results/steps/preflight.json` (`torch_threads`) và vào dòng `[0] môi trường` của log. Lúc tái lập (mục 7), lệnh tự dùng lại đúng số này.

```powershell
$env:OMP_NUM_THREADS = "4"      # Linux: export OMP_NUM_THREADS=4
.\run-full.ps1 -Check
.\run-full.ps1 -Grid full
```

Bốn luồng là mức nhanh nhất đo được trên máy của B – Trường, với kiến trúc cũ (mục 4). Với kiến trúc theo bài báo, hoặc trên máy khác, đo trước bằng `-Check` với vài giá trị.

Bước 1 in ra ba ước tính cho mỗi lưới, ứng với mỗi run dừng sau 11, 30 hoặc 100 epoch (mục 4). Dựa vào đó để chọn lưới. Lưới thu gọn được ghi vào cột `grid` của registry và vào mục 1 của báo cáo.

**Trong lúc chạy:**

- Màn hình in run đang chạy, epoch và thời gian còn lại ước tính. Nhật ký đầy đủ nằm ở `implement/results/logs/run_full.log`.
- Trên Windows, lệnh tự giữ máy không ngủ. Trên Linux, `run-full.sh` dùng `systemd-inhibit` nếu có. Máy chủ truy cập qua SSH thì chạy trong `tmux` hoặc `screen`.
- Bị ngắt (Ctrl+C, mất điện, tắt máy) thì chạy lại **đúng lệnh cũ**. Run đã xong được bỏ qua; run đang dở chạy tiếp từ epoch cuối đã lưu. Trên CPU, kết quả giống hệt lần chạy liền một mạch, và điều này có test kiểm tra (`tests/test_run_full.py`).
- Không đổi lưới giữa chừng: lệnh sẽ từ chối. Muốn đổi lưới thì chuyển `implement/results/` và `implement/configs/experiments/` sang chỗ khác trước.
- Trên GPU, phép cộng dồn song song có thể làm kết quả lệch nhẹ giữa hai lần chạy. Lệnh tự chạy lặp một run để đo độ lệch này và ghi vào mục 7 của báo cáo. Dung sai dùng để phán quyết tái lập được đo riêng bằng 5 lần chạy lặp (mục 7, "Dung sai GPU").

**Khóa tập test.** Chỉ cấu hình được chọn trên validation (`final: true` trong `configs/experiments/<phương pháp>.yaml`) mới được chạy trên test, và mỗi cặp (phương pháp, seed) chỉ một lần. Khóa được kiểm tra trong mã trước khi đọc tệp test. Không sửa tay `configs/experiments/` hay `results/registry.csv`.

## 4. Số đo của lần kiểm tra kỹ thuật

> **Không còn dùng được để ước tính thời gian.** Toàn bộ số trong mục này đo trên kiến trúc cũ (Tree-LSTM → GGNN, d_h 150, K 3, lô 32 đồ thị, 3.259 lô mỗi epoch), trước khi nhóm chuyển sang mô hình theo toàn văn. Kiến trúc theo bài báo dùng d_h 64, lô 1024 đồ thị (khoảng 102 bước tối ưu mỗi epoch) và có thêm nút ảo `v_fun`, `v_loop`, nên thời gian mỗi epoch và bộ nhớ đều khác. `run_full --check` đo ở điểm d_h 64, L 2, dropout 0,1, lr 0,002 (P-04 mục 6.1). Phần dưới giữ lại để tham khảo và để tái lập kiến trúc cũ (`configs/model/legacy/`).

Kiểm tra kỹ thuật chạy trên máy làm việc của B – Trường: Windows 11, Intel Core thế hệ 11 (16 luồng), 15,7 GB RAM, GPU RTX 3050 Ti Laptop 4 GB, torch 2.15.0+cu132. Đây không phải kết quả thí nghiệm. Số liệu nằm trong `implement/results/check/technical-check.json`.

**Đúng về kỹ thuật** (`python -m sbpvd.scripts.run_full --check --device cuda`, run `check-ssgnn-1ep-5c465f00`):

- SS-GNN (d_h = 150, K = 3) học một epoch trên 104.283 đồ thị train và 13.100 đồ thị val của `data-v1`, có kiểm tra split theo manifest thật. Một epoch mất 124,7 giây, kể cả đánh giá val cuối epoch.
- Nạp lại checkpoint và dự đoán val trên CPU mất 25,5 giây, ra 97.495 dòng. Validator `prediction-v1` báo 0 lỗi; E-01 chạy 14 giây; validator `metrics-v1` báo 0 lỗi.
- F1 val khi dự đoán lại trên CPU là 0,4173, trùng giá trị lưu trong checkpoint. Điểm của GPU và CPU lệch nhau tối đa 2,7·10⁻⁷, không nút nào đổi phía tại τ.
- Độ lệch đó có thể làm một nút nằm ngay tại τ đổi phía. τ được chọn trên điểm tính bằng GPU, còn `run_full` dự đoán lại trên CPU để kết quả chạy lại được. Ở một lần kiểm tra trước (chạy với mã cũ hơn, cùng cấu hình), đúng 1 nút đã đổi phía: F1 dự đoán lại 0,4359 so với 0,4370 trong checkpoint. Vì vậy lệnh chấp nhận độ lệch F1 tới 0,005 khi huấn luyện trên GPU [ĐX]; trên CPU thì đòi trùng khớp.
- RAM đỉnh 2,2 GB; GPU chỉ dùng 79 MB. Bản đóng gói train và val nặng 144 MB và được cache ở `data/cache/packed/`.

**Thời gian một lô** (32 đồ thị) đo trên GPU. Mỗi epoch có 3.259 lô.

| Mô hình | ms mỗi lô | Giây mỗi epoch |
| --- | --- | --- |
| SS-GNN (d_h 100–150, K 2–4) | 34–39 | 125–144 |
| B3 (Tree-LSTM, không GNN) | 34–35 | 124–128 |
| B2 (GNN, không Tree-LSTM) | 6,5–8,4 | 24–31 |

Tree-LSTM chiếm gần hết thời gian, vì nó duyệt cây theo từng tầng. GPU gần như rỗi, nên một CPU nhanh giúp nhiều hơn một GPU mạnh.

**Ước tính tổng thời gian trên máy này.** Mỗi run dừng sớm sau ít nhất 11 epoch (patience 10) và nhiều nhất 100 epoch. Mức 30 epoch là giả định của nhóm [ĐX].

| Lưới | Số run | 11 epoch mỗi run | 30 epoch mỗi run | 100 epoch mỗi run |
| --- | --- | --- | --- | --- |
| `full` | 56 tune + 6 seed thêm + 1 run lặp trên GPU | 18 giờ | **48 giờ** | 158 giờ |
| `reduced` | 14 tune + 6 seed thêm + 1 run lặp trên GPU | 6 giờ | **16 giờ** | 54 giờ |

Hai lần đo trên cùng máy, cách nhau vài giờ, lệch nhau khoảng 7%; coi các số trên là ước lượng thô.

**Đo thêm trên CPU** của cùng máy (Intel Core thế hệ 11, 8 nhân, 16 luồng), dữ liệu `data-v1` thật, mỗi số là trung bình 30 lô sau 5 lô khởi động. Đây là số đo thời gian, không phải kết quả thí nghiệm, và không đọc test. Số liệu nằm trong `implement/results/check/cpu-batch-timing.json`.

| Số luồng (`OMP_NUM_THREADS`) | 1 | 2 | 4 | 8 | 16 |
| --- | --- | --- | --- | --- | --- |
| SS-GNN d_h 150, K 3: ms mỗi lô | 53,4 | 40,8 | 30,6 | 31,4 | 37,3 |

Với 4 luồng: SS-GNN 22–35 ms mỗi lô, B3 19–25 ms, B2 6,5–11 ms, tức ngang hoặc nhanh hơn GPU ở bảng trên. Ước tính tổng thời gian trên CPU này dùng cùng hệ số hiệu chỉnh của lần đo GPU, vì chưa đo một epoch trọn trên CPU, và không có run lặp đo dung sai:

| Lưới | 11 epoch mỗi run | 30 epoch mỗi run | 100 epoch mỗi run |
| --- | --- | --- | --- |
| `full` | 14,3 giờ | **37,5 giờ** | 122,7 giờ |
| `reduced` | 5,4 giờ | **14,0 giờ** | 45,8 giờ |

Vì Tree-LSTM gồm nhiều phép tính nhỏ theo từng tầng, tốc độ phụ thuộc vào xung nhịp của một nhân hơn là số nhân. Máy CPU thuê có xung nhịp thấp hơn laptop có thể chậm hơn các số trên: chạy `-Check` trên chính máy đó để có ước tính đúng.

Trên máy khác, chạy lại `.\run-full.ps1 -Check` để có ước tính của chính máy đó.

## 5. Khi xong

Lệnh in `XONG` và ghi `implement/results/DONE.json`. Tệp này liệt kê các bước đã chạy, run được chọn và những phần còn thiếu, ví dụ B1 khi không có `runs/slither-test/`.

Sau đó đối chiếu registry với các tệp trên đĩa (chạy ở `implement/`):

```powershell
.venv\Scripts\python -m sbpvd.scripts.run_full --verify
```

Lệnh kiểm từng dòng hợp lệ của registry: checkpoint và tệp dự đoán đúng sha256, `config.yaml` cạnh checkpoint cho đúng `config_hash` và kiến trúc (cột `architecture`, ví dụ `paper/typeattn/stmt-types-v1`), sáu cột chỉ số trùng tệp metrics, dòng test chỉ thuộc cấu hình final và mỗi (phương pháp, seed) đúng một dòng. Kết quả ở `implement/results/verify.json`; mã thoát 0 khi không có lỗi. Lệnh không đọc tập test và không ghi registry.

**Mang về hoặc commit:**

- `implement/results/`: registry, bảng, hình, `bootstrap.json`, `analysis.json`, demo, `DONE.json`. Commit được, vì không có mã của tác giả. Riêng `results/vocab.json` không lên Git (đã có trong `.gitignore`): từ vựng sinh từ mã của dữ liệu, dựng lại được từ train, và hash của nó đã ghi trong registry.
- `implement/configs/experiments/*.yaml`: cấu hình final. Commit được.
- `implement/docs/reports/experiments.md`: các bảng đã được điền. Commit được.
- `implement/runs/`: **không** lên Git, vì chứa checkpoint và mẫu lỗi có mã của tác giả. Nếu việc sau train làm ở máy khác, chép cả thư mục này sang: `--verify` kiểm checkpoint và tệp dự đoán của mọi run trong registry, demo cần run final của SS-GNN (do `results/final-checkpoint.json` trỏ tới), E-05 cần `runs/analysis/`.

Bước tiếp theo: mở một phiên AI agent mới và làm theo [prompt/prompt-sau-train.md](../../prompt/prompt-sau-train.md). Sau đó, nếu còn tài nguyên, chạy X-01 (mục 3, bước 3) và `--verify` lần nữa. Lệnh `.\run-full.ps1 -Grid full -PostTrainAgent` tự mở phiên đó sau khi chạy xong, nếu máy có lệnh `claude`; mặc định tùy chọn này tắt.

## 6. Lỗi thường gặp

| Báo lỗi | Cách xử lý |
| --- | --- |
| `... không khớp data-v1.lock.json` | Dữ liệu chép thiếu hoặc khác phiên bản. Chép lại `data/splits/` từ máy gốc, rồi chạy `verify-lock` |
| `--device cuda nhưng torch không thấy GPU` | Đã cài torch bản CPU, hoặc bản CUDA không hợp với driver. Cài lại torch, hoặc chạy với `-Device cpu` |
| `đĩa chỉ còn ... GB trống` | Giải phóng ổ chứa `implement/runs/` |
| `đã chạy với --grid ...` | Chạy tiếp bằng đúng lưới cũ, xem mục 3 |
| `cấu hình final đã bị sửa` | Có người sửa tay `configs/experiments/`. Lấy lại tệp gốc từ Git |
| `[cảnh báo] PermissionError ... Lỗi khóa tệp tạm thời` | Một chương trình khác, thường là trình quét virus, đang mở đúng tệp vừa ghi. Lệnh tự chờ rồi chạy tiếp, tối đa 5 lần (chờ 10 giây đến 5 phút). Nếu cảnh báo lặp lại nhiều, loại thư mục `implement/` khỏi quét thời gian thực |
| Màn hình hiện ký tự lạ | Dùng Windows Terminal hoặc PowerShell 7. Nhật ký trong `results/logs/` luôn là UTF-8 |

## 7. Tái lập một run trên bản clone sạch (I-04)

Sau lần chạy chính thức, kiểm tra rằng người khác chạy lại được mà không sửa tay bước nào:

1. Clone repo vào một thư mục mới và cài môi trường theo mục 2 bước 1. Chép `implement/data/splits/` theo bước 2. **Không** chép `implement/runs/`: bản clone phải tự huấn luyện lại.

   Nếu kết quả của lần chạy chính thức **chưa có trong Git**, ví dụ vừa chạy xong trên máy thuê, chép thêm vào bản clone ba thứ nhỏ, giữ nguyên đường dẫn:
   - `implement/results/registry.csv`;
   - `implement/results/steps/preflight.json`;
   - `implement/configs/experiments/*.yaml`.

   Trên Linux, với `REPO` là repo đã huấn luyện và `CLONE` là bản clone:

   ```bash
   cp -r "$REPO/implement/data/splits" "$CLONE/implement/data/"
   mkdir -p "$CLONE/implement/results/steps" "$CLONE/implement/configs/experiments"
   cp "$REPO/implement/results/registry.csv" "$CLONE/implement/results/"
   cp "$REPO/implement/results/steps/preflight.json" "$CLONE/implement/results/steps/"
   cp "$REPO"/implement/configs/experiments/*.yaml "$CLONE/implement/configs/experiments/"
   ```

2. Chọn một run chính trong `implement/results/registry.csv`, ví dụ run E4-main seed 1 của SS-GNN (`main-ssgnn-s1-…`), hoặc run được chọn làm final (`results/final-checkpoint.json`).
3. Ở thư mục `implement/` của bản clone, chạy:

   ```powershell
   .venv\Scripts\python -m sbpvd.scripts.run_full --reproduce <run_id>
   ```

   Thêm `--device cuda` nếu run gốc huấn luyện trên GPU.

Lệnh dựng lại cấu hình từ cấu hình final (`configs/experiments/`) hoặc từ lưới của P-04, kiểm tra `config_hash`, `manifest_hash` và `vocab_hash` trùng registry, rồi huấn luyện lại trong `implement/runs/reproduce/`. Sau đó nó dự đoán validation trên CPU và so P, R, F1 mức câu lệnh với dòng val của registry. Lệnh **không đọc tập test và không ghi registry**.

Kết quả nằm ở `implement/results/reproduce/<run_id>.json`, cột `verdict`:

| `verdict` | Nghĩa | Mã thoát |
| --- | --- | --- |
| `trung_khop` | Mọi hiệu ≤ 10⁻⁹, như đòi hỏi khi chạy trên CPU (P-04 mục 4.4) | 0 |
| `trong_dung_sai` | Run gốc huấn luyện trên GPU: **từng** hiệu P, R, F1 nằm trong dung sai đo được của chỉ số đó, ghi ở `implement/results/tolerance-gpu.json` (mục "Dung sai GPU" bên dưới). Chưa có tệp đó, hoặc run gốc chạy trên CPU: mọi hiệu ≤ 0,005 | 0 |
| `khac` | Vượt dung sai: ghi vào báo cáo I-04 và tìm nguyên nhân | 1 |

Tệp kết quả ghi dung sai đã dùng ở mục `tolerance` (`per_metric` khi lấy từ `tolerance-gpu.json`, `fixed` khi dùng 0,005) và thiết bị của run gốc ở `device_official`. Bị ngắt thì chạy lại đúng lệnh: run tái lập chạy tiếp từ epoch cuối đã lưu.

Bước dự đoán validation luôn chạy trên CPU, nên lệnh luôn dùng lại số luồng CPU của lần chạy chính thức (`torch_threads` trong `results/steps/preflight.json`), kể cả khi huấn luyện trên GPU.

### Dung sai GPU

Trên GPU, phép cộng dồn song song không tất định: hai lần huấn luyện cùng cấu hình, cùng seed, cùng máy vẫn lệch nhau (lần chạy chính thức lệch train loss từ epoch 1). Vì vậy dung sai cho run GPU được **đo**, không đặt tay [ĐX]:

1. Trên chính máy và GPU đã huấn luyện, chạy lặp K = 5 lần đúng cấu hình của run sẽ tái lập. Chỉ dùng validation; lệnh không đọc test, không ghi registry:

   ```powershell
   .venv\Scripts\python -m sbpvd.scripts.run_full --reproduce <run_id> --repeats 5 --device cuda
   ```

   Mỗi lần chạy nằm ở `implement/runs/reproduce-lap/<run_id>-r<k>/`. Bị ngắt thì chạy lại đúng lệnh: lần nào xong thì bỏ qua.
2. Với mỗi chỉ số P, R, F1 mức câu lệnh, `s` là độ lệch chuẩn mẫu của 5 giá trị. **Dung sai = 3·√2·s**, làm tròn lên tới 0,001. √2·s là độ lệch chuẩn của hiệu giữa hai lần chạy độc lập, nên dung sai bằng ba lần độ lệch chuẩn đó. Kết quả ghi ở `implement/results/tolerance-gpu.json`, gồm cả 5 giá trị, `s`, dung sai, và số lần chạy nằm trên hay dưới giá trị của registry (`side`).
3. Commit `tolerance-gpu.json`, rồi tái lập **một lần** trên bản clone sạch theo các bước ở đầu mục này. Phán quyết là lần tái lập đó: mọi hiệu phải nằm trong dung sai của chỉ số tương ứng.

Quy tắc này chốt trước khi chạy lặp và không đổi sau khi thấy kết quả. Không chạy tái lập lại để "lọt" dung sai.

**Khi lần chạy chính thức dùng CPU:** trên CPU, kết quả chỉ giống hệt khi cùng loại CPU và cùng số luồng, vì thứ tự cộng dồn số thực thay đổi theo hai yếu tố đó. Vì vậy:

- tái lập **trên chính máy đã huấn luyện** (ví dụ máy thuê), trong một bản clone sạch theo các bước trên, kể cả chép ba thứ nhỏ ở bước 1, trước khi trả máy;
- lệnh `--reproduce` tự dùng lại số luồng của lần chạy chính thức (`torch_threads` trong `results/steps/preflight.json`), nên không cần đặt `OMP_NUM_THREADS` bằng tay. Tệp kết quả ghi số luồng và loại CPU của cả hai lần (`torch_threads`, `torch_threads_official`, `cpu`, `cpu_official`);
- khi trả máy, chép `results/reproduce/<run_id>.json` về cùng `results/` và `runs/`.

Tái lập trên một máy CPU khác loại vẫn chạy được, nhưng có thể ra `trong_dung_sai` thay vì `trung_khop`. Khi đó báo cáo I-04 ghi rõ hai máy khác nhau.

## 8. Việc mở rộng X-08, X-05, X-04, X-09

Bốn việc này chạy sau E-04, ghi thêm dòng vào cùng `results/registry.csv` (cột `experiment` là `X8-*`, `X5-*`, `X4-*`, `X9-main`) và đi qua cùng khóa test: mỗi (phương pháp, seed) chỉ chạy test một lần. Kết quả nằm ở `implement/results/x08/`, `x05/`, `x04/`, `x09/`.

**Hash commit trong registry.** Trước khi gộp vào `main`, lịch sử nhánh được viết lại để bỏ `results/x04/check/vocab.json` (từ vựng không đưa lên Git). Các lần chạy X-05, X-04 xảy ra trước đó, nên cột `commit` của registry và `summary.json` trong `runs/` vẫn ghi hash cũ. Registry do script sinh nên không sửa tay; tra theo bảng:

| Hash trong registry | Commit tương ứng trên `main` | Dòng registry |
| --- | --- | --- |
| `d2f8f2c` | `3bc0680` | 1 dòng `X5-tune` |
| `337d7c2` | `2e585b3` | 59 dòng `X5-*`, `X4-*` |

Mỗi cặp chỉ khác nhau đúng tệp từ vựng đó; mã và cấu hình giống hệt.

### X-08: SmartCheck (`smartcheck-protocol.md`)

SmartCheck theo GPL-3.0 nên không có trong repo. Repo chỉ gọi nó như chương trình ngoài và ghi tên luật, sha256 tệp luật.

1. Chuẩn bị một thư mục công cụ, ví dụ `C:\work\tools\smartcheck\`, gồm:
   - `jdk8/`: một bản JDK 8 giải nén (đã dùng Temurin `1.8.0_514`). SmartCheck không chạy với Java mới hơn 8;
   - `smartcheck-7b02010.jar` (bản chính): dựng từ commit `7b02010c4b4de20297c6daff5490dd374a796d55` của `smartdec/smartcheck` bằng Maven với JDK 8. **Clone bằng `git -c core.autocrlf=false clone`**: nếu Git đổi xuống dòng thành CRLF, sha256 của tệp luật trong jar sẽ khác giá trị đã ghim và lệnh dừng.

     ```powershell
     git -c core.autocrlf=false clone https://github.com/smartdec/smartcheck src
     git -C src checkout 7b02010c4b4de20297c6daff5490dd374a796d55
     $env:JAVA_HOME = "<thư mục jdk8>"; mvn -f src/pom.xml -q package -DskipTests
     copy src\target\smartcheck-2.1-SNAPSHOT-jar-with-dependencies.jar smartcheck-7b02010.jar
     ```
   - `smartcheck-npm-2.0.1.jar` (bản phụ): jar nằm trong gói npm `@smartdec/smartcheck@2.0.1` (`npm pack @smartdec/smartcheck@2.0.1`, giải nén, lấy `smartcheck-2.0-jar-with-dependencies.jar`).
2. Chạy SmartCheck trên các tệp chứa hàm của test (không tính chỉ số, chỉ ghi dự đoán):

   ```powershell
   $env:SBPVD_SMARTCHECK_DIR = "C:\work\tools\smartcheck"
   .venv\Scripts\python -m sbpvd.eval.smartcheck_baseline data/splits/test.jsonl --out runs/smartcheck-test --run-id smartcheck-test --version 7b02010
   .venv\Scripts\python -m sbpvd.eval.smartcheck_baseline data/splits/test.jsonl --out runs/smartcheck-npm-test --run-id smartcheck-npm-test --version npm-2.0.1
   ```

   Lệnh kiểm sha256 tệp luật trong jar trước khi chạy. Bản `7b02010` chạy theo lô cả thư mục (khoảng 5 phút cho 2.461 tệp trên máy của Danh), bản npm chạy từng tệp (lâu hơn).
3. Chấm điểm một lần trên test: `.\run-full.ps1 -X08`. Không huấn luyện gì.

### X-05: cạnh def-use (`def-use-spec.md`)

1. Dựng `data/splits-v2` (graph-v2, cùng đồ thị và cách chia với `data-v1`) và kiểm lại:

   ```powershell
   .venv\Scripts\python -m sbpvd.data.splits_v2 build
   .venv\Scripts\python -m sbpvd.data.splits_v2 check
   ```

   `check` phải in `[OK] splits-v2 khớp khóa, qua validator graph-v2 và trùng data-v1` (khóa `configs/data-v1-du.lock.json`).
2. Ước tính thời gian: `.\run-full.ps1 -X05 -Check` (đo thời gian một lô, không huấn luyện, ghi `results/x05/check.json`).
3. Chạy: `.\run-full.ps1 -X05` (lưới full như SS-GNN của E-04, 3 seed).

### X-04: tràn số (`overflow-label-spec.md`)

Cần `data/manifest.csv` đúng sha256 ghi ở `docs/reports/compile-stats.md` và cache biên dịch của D-02 cho các bản solc < 0.8. Chuỗi dựng dữ liệu, mỗi lệnh chạy lại được:

```powershell
.venv\Scripts\python -m sbpvd.data.safemath_strip batch       # gỡ R2 → data/io/variants/
.venv\Scripts\python -m sbpvd.data.label_io batch             # nhãn L2 → data/io/samples/ (sample-v2)
.venv\Scripts\python -m sbpvd.data.label_io graphs            # graph-v2 → data/io/graphs/
.venv\Scripts\python -m sbpvd.data.dedup_split run --samples data/io/samples/sbp_dataset.jsonl data/io/samples/smartbugs_wild.jsonl --graphs data/io/graphs/sbp_dataset.jsonl data/io/graphs/smartbugs_wild.jsonl --sources data/manifest.csv --out data/splits-io --forced-from data/splits/manifest.json --report docs/reports/split-io-report.md
.venv\Scripts\python -m sbpvd.data.dedup_split lock --splits data/splits-io --tag data-io-v1 --out configs/data-io-v1.lock.json
```

Liệt kê rõ hai tệp mẫu như D-06: thư mục `data/io/samples/` còn có `excluded.jsonl`. `--forced-from` giữ hợp đồng đã có trong `data-v1` ở đúng tập cũ của nó (ưu tiên test, rồi val, rồi train). Kiểm tra lại khóa và rò rỉ:

```powershell
.venv\Scripts\python -m sbpvd.data.dedup_split verify-lock --splits data/splits-io --lock configs/data-io-v1.lock.json
.venv\Scripts\python -m sbpvd.data.dedup_split check --manifest data/splits-io/manifest.json --graphs data/io/graphs/sbp_dataset.jsonl data/io/graphs/smartbugs_wild.jsonl --sources data/manifest.csv
```

Sau đó:

1. Ước tính thời gian: `.\run-full.ps1 -X04 -Check`.
2. Chạy: `.\run-full.ps1 -X04 -Grid reduced` (io-ssgnn, io-b2, io-b3 trên lưới thu gọn, 3 seed, cùng B0-io).
3. Kiểm tra nhãn (`docs/specs/audit-protocol.md` mục 8): `.venv\Scripts\python -m sbpvd.data.audit_io sample` sinh 100 phiếu ở `data/audit-io/`; hai lượt chấm độc lập (người hoặc tác tử AI, ghi rõ trong cột `nguoi_cham`) ghi `audit_1.csv`, `audit_2.csv`; `audit_io check` từng lượt, `audit_io lock data/audit-io/audit_1.csv` trước khi đưa lượt 2 vào, `audit_io agree`, người thứ ba phân xử vào `adjudication.csv`, rồi `audit_io report` ghi `results/x04/audit.json` và `docs/reports/label-audit-io.md`. Lần chạy của nhóm do tác tử AI chấm, như D-07.

### X-09: gộp ba mô hình SS-GNN (`ensemble-protocol.md`)

Không cần chuẩn bị gì ngoài `runs/` của E-04: lệnh đọc `predictions/val.jsonl` và `predictions/test.jsonl` của ba run SS-GNN (kiểm sha256 với registry), gộp theo luật 2/3, rồi chấm.

1. Chạy: `.\run-full.ps1 -X09`. Định nghĩa bộ gộp ghi ở `results/x09/ensemble.json` trước khi đọc test.
2. Mong đợi: val 903 cảnh báo, F1 0,6325; test 791 cảnh báo, F1 0,5438. Chạy lần nữa thì registry không đổi.
