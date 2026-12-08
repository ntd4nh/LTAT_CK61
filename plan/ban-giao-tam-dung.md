# Bàn giao: sẵn sàng huấn luyện (B – Trường)

Tệp này ghi lại trạng thái của đồ án ngay trước lần huấn luyện chính thức, để phiên làm tiếp (người hay AI agent) không cần ngữ cảnh cũ. **Đọc tệp này trước, rồi đọc `AGENTS.md`.** Làm xong phần nào thì cập nhật hoặc xóa phần đó.

Bản trước của tệp này do C – Danh viết khi tạm dừng (dữ liệu từ `data.rar`, thiết kế D-07, ước lượng thời gian trên CPU). Mọi việc trong bản đó đã xong; xem lịch sử Git của tệp nếu cần.

> **Cập nhật của E-04 (C – Danh): mô hình đã đổi sang SS-GNN theo toàn văn bài báo.** `configs/model/ssgnn.yaml` giờ là `arch: paper`: Tree-LSTM, GCN với attention theo loại câu lệnh, nút ảo `v_fun`/`v_loop`, d_h 64, lô 1024 đồ thị, Adamax có warmup (P-04 mục 3.1; chỗ còn khác bài báo ở `implement/docs/evidence-log.md` mục 14). Kiến trúc cũ (Tree-LSTM → GGNN) nằm ở `configs/model/legacy/`.
>
> - **Mọi số đo thời gian và bộ nhớ ở mục 2 dưới đây là của kiến trúc cũ** (d_h 150, lô 32). Chúng không còn dùng để chọn lưới hay chọn máy. Chạy lại `-Check` trên chính máy sẽ huấn luyện trước khi quyết định.
> - Thêm kịch bản điểm cộng X-01 (so lớp GNN như RQ3 của bài báo), chạy **sau** E-04 bằng một lệnh riêng (mục 3).

## 1. Hiện trạng

- **Việc cốt lõi đã ✅:** mọi việc trừ bảy việc cần kết quả huấn luyện. Bảng đầy đủ ở `plan/trang-thai-cong-viec.md`.
- **Bảy việc còn lại** đã xong mọi phần không cần số liệu, và phần đó đã nằm trên `main`:

  | Việc | Trạng thái | Phần đã có | Còn chờ |
  | --- | --- | --- | --- |
  | E-04 | 🟦 | Mô hình theo toàn văn (`arch: paper`); `python -m sbpvd.scripts.run_full` (kể cả `--check`, `--verify`, `--x01`), `run-full.ps1`, `run-full.sh`, `implement/docs/reproduce.md`, khung `implement/docs/reports/experiments.md` | `-Check` trên máy huấn luyện, rồi lần chạy chính thức |
  | E-05 | ⬜ | Giao thức `implement/docs/specs/error-analysis-protocol.md`; lệnh `python -m sbpvd.eval.error_analysis` (`sheet`, `check`, `report`) | Mẫu lỗi của lần chạy chính thức |
  | I-04 | ⬜ | `run_full --reproduce <run_id>`; mục 7 của `reproduce.md` | Một run trong registry để tái lập |
  | R-03 | ⬜ | `implement/report/04-mo-hinh-thuc-nghiem.md` (mục 4.1–4.3, 4.5, 4.7; luật kết luận Q1–Q5 chốt trước), slide phần 4 | Bảng, nhận xét, cột "Kết quả" của mục 4.6 |
  | R-02 | ⬜ | `implement/report/03-bieu-dien-ma-demo.md` (mục 3.1–3.9), slide phần 3 | B1 trên test, điểm demo với checkpoint final, tóm tắt E-05 |
  | R-06 | ⬜ | Slide cả bốn phần, `implement/slides/README.md`, ngân hàng 24 câu hỏi `implement/docs/qa-bank.md` | Số liệu; buổi diễn tập đủ ba người |
  | R-05 | ⬜ | `python -m sbpvd.scripts.build_report` (ghép `implement/report/bao-cao.md`, bảng đóng góp, danh mục nguồn, phần còn chờ), mở đầu, kết luận, đối chiếu rubric | Số liệu; bản PDF |

- **Test:** `python -m pytest` trong `implement/` qua hết. Số test và log ở dòng nhật ký mới nhất của `plan/trang-thai-cong-viec.md`.

## 2. Việc còn lại: chạy huấn luyện

Hướng dẫn đầy đủ ở `implement/docs/reproduce.md`.

1. **Chuẩn bị máy** theo mục 1–2 của `reproduce.md`:
   - cài môi trường;
   - chép `data/splits/` (bắt buộc), `data/samples/`, `data/raw/`, `data/variants/` và `runs/slither-test/` (B1).

   Máy của Trường đã có đủ những thứ này.
2. **Kiểm tra kỹ thuật** trên chính máy sẽ chạy, từ gốc repo: `.\run-full.ps1 -Check` (Linux: `./run-full.sh --check`). Lệnh in ước tính thời gian cho từng lưới, cả lưới `x01-reduced` của X-01, và RAM đỉnh. **Bắt buộc chạy lại** sau khi đổi sang kiến trúc theo bài báo: ước tính trong bảng dưới là của kiến trúc cũ.
3. **Chạy chính thức**, từ gốc repo. Cột "Ước tính" là số **của kiến trúc cũ**, đo trên máy của Trường (RTX 3050 Ti Laptop 4 GB, mục 4 của `reproduce.md`), với giả định mỗi run dừng sau 30 epoch; khoảng trong ngoặc ứng với 11 và 100 epoch. Chỉ giữ để tham khảo; dùng ước tính mới của bước 2:

   | Lưới | Windows | Linux | Ước tính |
   | --- | --- | --- | --- |
   | Đầy đủ | `.\run-full.ps1 -Grid full` | `./run-full.sh --grid full` | khoảng 48 giờ (18–158 giờ) |
   | Thu gọn | `.\run-full.ps1 -Grid reduced` | `./run-full.sh --grid reduced` | khoảng 16 giờ (6–54 giờ) |

   - Thêm `-Device cpu` hoặc `-Device cuda` (Linux: `--device cpu` hoặc `--device cuda`) nếu muốn chọn thiết bị; mặc định tự chọn GPU khi có.
   - Thêm `-PostTrainAgent` (Linux: `--post-train-agent`) để khi xong thì tự mở một phiên Claude Code chạy `prompt/prompt-sau-train.md`. Mặc định tùy chọn này tắt.
   - Bị ngắt thì chạy lại **đúng lệnh cũ**. Không đổi lưới giữa chừng.
4. **Lưu ý cho máy của Trường.**
   - Ổ C: chỉ còn khoảng 0,4 GB trống. Khi chạy pytest, máy từng báo WinError 1455 (tệp hoán đổi quá nhỏ). Nên dọn ổ C: (ít nhất vài GB) và tắt bớt ứng dụng trước khi chạy lâu.
   - `implement/` nằm trên ổ D:, còn khoảng 150 GB trống, đủ cho `runs/`.
   - `data.rar` ở gốc repo đã được bỏ qua bằng `.git/info/exclude`, chỉ trên máy này. Đừng commit.
5. **Nếu chạy trên CPU** (ví dụ thuê máy CPU). Chi tiết ở mục 3, 4 và 7 của `reproduce.md`.
   - **Số đo trên CPU của máy Trường, 4 luồng (kiến trúc cũ, lô 32; chỉ để tham khảo):**
     - một lô SS-GNN mất khoảng 31 ms, ngang GPU;
     - quá 4 luồng thì không nhanh hơn: 8 luồng 31 ms, 16 luồng 37 ms;
     - ước tính lưới `full` khoảng 37,5 giờ, lưới `reduced` khoảng 14 giờ.
   - **Cấu hình máy nên thuê:**
     - 4–8 nhân thật, xung nhịp cao;
     - RAM 8 GB, đĩa 20 GB trở lên.

     Máy nhiều nhân không nhanh hơn, vì lệnh huấn luyện từng run một.
   - **Trước mọi lệnh**, đặt `OMP_NUM_THREADS=4`. Chạy `-Check` (Linux: `--check`) trên chính máy thuê để có ước tính đúng.
   - **Trước khi trả máy:**
     - tái lập một run chính trong bản clone sạch trên chính máy đó (mục 7 của `reproduce.md`). Trên CPU, kết quả chỉ trùng khớp khi cùng loại CPU và cùng số luồng;
     - chép về `implement/runs/` và `implement/results/`, kể cả `results/reproduce/`.
6. **Nếu thuê máy GPU.**
   - **Với kiến trúc cũ, GPU mạnh không làm nhanh hơn bao nhiêu.** Kiến trúc mới dùng lô 1024 đồ thị, mỗi phép tính lớn hơn nhiều, nên GPU có thể có ích hơn; chưa đo [CXM]. Số đo cũ trên GPU của laptop:
     - một lô SS-GNN mất 34–39 ms, gần như không đổi khi tăng d_h từ 100 lên 150 hay K từ 2 lên 4;
     - chỉ dùng 79 MB bộ nhớ GPU;
     - CPU 4 luồng cũng chỉ mất 31 ms.

     Vậy thời gian bị chi phối bởi phần việc phía CPU (dựng lô, gọi từng phép tính nhỏ của Tree-LSTM), không bởi sức tính của GPU.
   - **Nên chọn:**
     - GPU NVIDIA loại thường;
     - CPU xung nhịp cao;
     - RAM 8 GB, đĩa 20 GB;
     - đĩa giữ lại được khi máy dừng.

     GPU đắt tiền gần như không giúp gì.
   - **Driver phải hỗ trợ CUDA 13.2,** vì bản GPU của torch 2.15.0 chỉ có ở chỉ mục `cu132` (mục 2 của `reproduce.md`). Xem cột "CUDA Version" của `nvidia-smi` trước khi cài.
   - **Chạy `./run-full.sh --check --device cuda` trước.** Nếu ước tính không thấp hơn rõ so với laptop (lưới full khoảng 48 giờ trên GPU, 37,5 giờ trên CPU), thì không đáng thuê.
   - **Khi xong:**
     - chép `implement/runs/` và `implement/results/` về;
     - tái lập I-04 bằng `--device cuda`, trên máy thuê trước khi trả (mục 7 của `reproduce.md`) hoặc sau đó trên GPU của laptop.

     Trên GPU, kết quả được so trong dung sai: 0,005, hoặc độ lệch đo được ở `results/tolerance.json`.

## 3. Sau huấn luyện

Mở một phiên AI agent mới và đưa nó `prompt/prompt-sau-train.md`, hoặc dùng `-PostTrainAgent` như trên. Phiên đó:

- đối chiếu `results/DONE.json` và registry (`run_full --verify`);
- tái lập một run chính trên bản clone sạch (I-04);
- đóng E-04, I-04, E-05 (tác tử AI phân loại nguyên nhân lỗi), R-03, R-02, và chốt demo của I-03 với checkpoint final;
- điền số liệu cho R-06 và R-05;
- liệt kê các việc mở rộng X-xx đủ điều kiện, nhưng không chạy.

**X-01 (điểm cộng, C – Danh), nếu còn máy sau E-04:** `.\run-full.ps1 -X01 -Grid reduced` (Linux: `./run-full.sh --x01 --grid reduced`). Lệnh từ chối chạy khi chưa có `implement/results/DONE.json` của E-04; kết quả ở `implement/results/x01/`. Sau đó chạy `--verify` lần nữa.

**Việc cần người thật**, sau phiên đó:

- **R-06:** một buổi diễn tập đủ ba người, có demo; checklist ở mục 4 của `implement/slides/README.md`.
- **R-05:** xuất `implement/report/bao-cao.md` sang PDF, rồi đóng R-05 theo mục 2 của `AGENTS.md`.

## 4. Không được làm

- Không tính chỉ số nào trên tập test ngoài lần chạy chính thức. Không sửa tay `results/registry.csv` hay `configs/experiments/`.
- Không đưa lên Git: `implement/data/`, `implement/runs/`, checkpoint, `implement/results/vocab.json`, mã của `sbp_dataset`, thông tin cá nhân.
- Không sửa hai tệp kế hoạch (`plan/ke-hoach-trien-khai-nhom-3-nguoi.md`, `plan/tom-tat-ke-hoach.md`).
