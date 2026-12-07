# Điểm tích hợp 2: một lát nhỏ dữ liệu thật đi qua cả chuỗi (I-02)

Lệnh: `python -m sbpvd.scripts.smoke_real` (trong `implement/`). Kết quả ghi vào `runs/smoke-real/smoke.json` (không có trên Git).

**Cách chia tạm chỉ để kiểm tra luồng chạy.** Mọi đơn vị trong lát đều thuộc tập train của `data-v1`. Chỉ số in ra trên "test tạm" không phải kết quả thực nghiệm và không được dùng trong báo cáo. Tập val và test của `data-v1` không bị đụng tới.

## 1. Chuỗi đã chạy

| Bước | Module | Kết quả trên lát (seed 0, 40 đơn vị) |
| --- | --- | --- |
| 0 | D-06 | Đọc split manifest `data-v1` (130.520 mẫu, sha256 `31aa3311…`) để chỉ lấy đơn vị có mọi mẫu thuộc train |
| 1 | D-02 → D-05 | 40 đơn vị biên dịch (10 có nhãn 1). Biên dịch lại bằng solc thật vào cache mới (191 kết quả mới). Gán nhãn ra 314 mẫu `sample-v1` |
| 1b | D-05 | Đối chiếu với `data/samples`: **314/314** mẫu giống hệt, so trên `sample_id`, hàm, tệp, phiên bản solc, biến thể, nhãn và lời gọi |
| 2 | G-04 | 314 đồ thị `graph-v1` qua validator; 0 mẫu bị bỏ; tổng nhãn dương giữ nguyên |
| 2b | G-04 / D-06 | Đối chiếu với `data/splits/train.jsonl`: **314/314** đồ thị giống hệt đồ thị cùng `graph_id` trong `data-v1` |
| 3 | — | Chia tạm theo đơn vị (3/1/1, xen kẽ đơn vị có và không có nhãn 1): train 184, val 47, test 83 đồ thị. Ghi split manifest tạm |
| 4 | G-05 → M-03 | Từ vựng từ train tạm; huấn luyện 2 epoch có kiểm tra split manifest tạm |
| 5 | M-04 | Nạp lại checkpoint; 580 dự đoán, bằng đúng số nút câu lệnh của test tạm; qua validator `prediction-v1` |
| 6 | E-01 | `metrics.json` qua validator `metrics-v1` |

Thời gian: 52,5 giây trên CPU máy B, đỉnh 1.420 MB RAM. Lệnh xóa và ghi lại `runs/smoke-real/` mỗi lần chạy.

Đơn vị bị bỏ khi chọn (đã thử 151 đơn vị theo thứ tự xáo tất định):

- 92 đơn vị không còn mẫu nào trong `data-v1`, vì D-06 đã lọc trùng;
- 15 đơn vị có mẫu thuộc val hoặc test;
- 4 đơn vị không có nhãn 1, trong khi cần đơn vị có nhãn 1.

## 2. Lỗi giao tiếp tìm được và cách xử lý

Máy B không có `gh` nên không mở được issue trên GitHub. Mỗi lỗi được ghi ở đây và ở nhật ký trạng thái, kèm người chịu trách nhiệm và cách xử lý.

| # | Module (chủ) | Lỗi | Cách xử lý | Trạng thái |
| --- | --- | --- | --- | --- |
| 1 | D-02 (A – Nhi) | Biên dịch lại trên máy B báo `solc_not_installed` cho 84/252 đơn vị ở lần chạy đầu. `data/compiled` được sinh ở máy khác; máy B chỉ có 6/61 phiên bản solc mà corpus cần. D-02 báo đúng lỗi và không ghi lỗi này vào cache, nên đây không phải lỗi mã | Cài 55 bản còn thiếu bằng `install_versions` của D-02 (tương đương `python -m sbpvd.solidity.compile batch --install`). Ổ C: của máy B đầy nên cài vào `D:\sbpvd-tools\solcx` qua biến `SOLCX_BINARY_PATH`. Hướng dẫn ghi ở `docs/reproduce.md`. Chạy lại: 0 lỗi biên dịch | Đã xử lý |
| 2 | G-04 → E-03 (B – Trường) | Tệp biến thể `data/variants/files/<hash>/X.sol` import các tệp cùng dự án (ví dụ `import "IERC20.sol"`) không nằm cạnh nó. D-02 và G-04 biên dịch tệp này qua đơn vị gốc với `overrides`. Tệp gốc thì import kiểu `@openzeppelin/…` được D-02 tìm theo tên tệp. Vì vậy Slither chạy thẳng trên tệp sẽ lỗi hoặc biên dịch khác với G-04. Tập test có 371/13.137 đồ thị biến thể | E-03 dựng lại đúng đơn vị biên dịch của D-02 (`resolve_unit`, kể cả `overrides`) vào một thư mục tạm, rồi chạy Slither trên đó | Xử lý trong E-03 |
| 3 | D-06 (C – Danh) | Ghi `manifest.json` (227 MB) bằng `json.dumps` bị `MemoryError` trên máy B | Ghi theo luồng, cho ra cùng từng byte (commit `12a0ef3`, báo cáo D-06) | Đã đóng |
| 4 | D-05 → D-06 | `data/samples/` có cả `excluded.jsonl` (hàm bị D-05 loại, không theo `sample-v1`). Đọc bằng mẫu `*.jsonl` sẽ lẫn tệp này | D-06 liệt kê rõ hai tệp mẫu (báo cáo D-06, mục 4) | Đã xử lý |
| 5 | M-03 (C – Danh) | `train.py` chỉ ghi checkpoint khi huấn luyện xong, nên ngắt giữa chừng là mất hết. Thư mục run chỉ được kiểm tra sau khi train. Cả tập train được giữ trong RAM dưới dạng dict Python và tensor PyG, không hợp với 104.283 đồ thị train (451 MB JSONL) trên máy B | Nhánh `fix/M-03-resume-stream` (đã gộp vào `main`): lưu `state.pt` sau mỗi epoch; chạy tiếp ra kết quả giống hệt khi không ngắt (test trên CPU); từ chối thư mục đã có checkpoint trước khi đọc dữ liệu; đóng gói đồ thị dạng mảng (`PackedGraphs`, lô giống hệt `Batch.from_data_list`) | Đã đóng |
| 6 | G-05, M-04 (C – Danh) | `build_vocabs` và `predict_file` đọc cả tệp đồ thị vào RAM | Đọc theo luồng (cùng nhánh sửa M-03) | Đã đóng |
| 7 | D-05/G-04 → E-03, D-07, E-05 (B – Trường) | Tìm thấy ở D-07, sau I-02. Theo `sbp-label-spec.md` (ĐX của D-05), `file_path` của mẫu và đồ thị là **tệp chính của đơn vị biên dịch**; hàm có thể nằm trong tệp được import, và `span` tính trên tệp đó. Bên dùng đọc `span` như dòng của `file_path` sẽ đọc sai tệp: 818/13.137 đồ thị test, 820/13.100 val, 5.507/104.283 train (đều không có nút nhãn 1). B1 của E-03 và phiếu chấm của D-07 đã đọc sai như vậy | `sbpvd.eval.graph_source.SourceResolver`: tệp chứa hàm là `sorted(tên nguồn của đơn vị D-02)[chỉ số nguồn của function_src]`, khớp `source_ref` của D-05 trên cả 13.137 đồ thị test. Nhánh `fix/E-03-imported-source` sửa B1; D-07 sửa phiếu chấm. `graph/diagram.py` (G-04) vẫn đọc `file_path`, nhưng chỉ dùng cho fixture một tệp | Đã đóng |

## 3. Điều đã xác nhận

- D-05 chạy lại trên solc thật cho đúng mẫu đã lưu, nên `data/samples` của Nhi tái lập được trên máy B.
- G-04 chạy lại cho đúng đồ thị trong `data-v1`, nên `data/splits` tái lập được từ mã nguồn.
- Chuỗi G-05 → M-03 → M-04 → E-01 chạy trên đồ thị thật, có kiểm tra split manifest; mọi đầu ra qua validator S-03.

## 4. Chạy lại

```powershell
# trong implement/; cần data/{compiled/status.csv,variants,samples,splits} và đủ phiên bản solc
python -m sbpvd.scripts.smoke_real                       # mặc định 40 đơn vị, 10 có nhãn 1, 2 epoch, CPU
python -m pytest tests/test_smoke_real.py                # 4 test, 1 test chạy thật bị bỏ qua nếu thiếu SBPVD_REAL_SMOKE=1
```
