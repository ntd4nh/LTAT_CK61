# sbpvd — mã nguồn đồ án

Thư mục `implement/` chứa toàn bộ mã nguồn, cấu hình, test và kết quả của đồ án: phát hiện lỗ hổng reentrancy ở mức câu lệnh trong Solidity, theo bài báo *Fine-grained smart contract vulnerability detection by heterogeneous code feature learning and automated dataset construction*.

- Kế hoạch dự án (phạm vi, thứ tự làm việc, tiêu chí hoàn thành): [../plan/ke-hoach-du-an.md](../plan/ke-hoach-du-an.md)
- Quy trình bàn giao khi dùng AI agent: [../AGENTS.md](../AGENTS.md)

**Quy ước đường dẫn:** mọi đường dẫn trong kế hoạch (`src/sbpvd/...`, `configs/`, `schemas/`, `data/`, `runs/`, `docs/specs/`, `docs/reports/`, …) đều tính từ thư mục `implement/` này. Thư mục `docs/` ở gốc repo chỉ chứa tài liệu bài báo.

## Cài đặt

Cần: Python ≥ 3.10 (đã kiểm tra với 3.12), Git, và Internet ở lần cài đầu (để tải thư viện và trình biên dịch solc).

**Windows (PowerShell)**

```powershell
cd implement
python -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements-lock.txt
.venv\Scripts\python -m pip install -e . --no-deps
.venv\Scripts\python -m sbpvd.env_check --install
.venv\Scripts\python -m pytest
```

**Linux / macOS**

```bash
cd implement
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements-lock.txt
.venv/bin/python -m pip install -e . --no-deps
.venv/bin/python -m sbpvd.env_check --install
.venv/bin/python -m pytest
```

Muốn gõ ngắn hơn thì kích hoạt môi trường ảo trước: `.venv\Scripts\Activate.ps1` trên Windows, hoặc `source .venv/bin/activate` trên Linux/macOS. Sau đó gõ thẳng `python -m ...` và `pytest`. Nếu PowerShell chặn script kích hoạt, chạy một lần `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, hoặc cứ dùng các lệnh đầy đủ như trên.

**Kết quả mong đợi**

- `env_check` in toàn dòng `[OK]` và kết thúc bằng "Môi trường sẵn sàng."
- `pytest` báo tất cả test đều qua (16 test khi xong P-05).

Trình biên dịch solc được tải vào thư mục `~/.solcx` (trên Windows là `C:\Users\<tên>\.solcx`). Muốn đổi chỗ thì đặt biến môi trường `SOLCX_BINARY_PATH`.

## Cài thêm khi cần

Phần lõi chỉ gồm thư viện để biên dịch Solidity và kiểm thử. Các nhóm thư viện nặng chỉ cài khi bắt đầu việc cần đến:

| Nhóm | Ai cài, khi nào | Lệnh |
| --- | --- | --- |
| `ml` (PyTorch, PyTorch Geometric) | Ai chạy G-05, M-01…M-04 hoặc test của chúng | Cài `torch==2.15.0` từ đúng chỉ mục cho máy (CPU: `--index-url https://download.pytorch.org/whl/cpu`; GPU: theo [pytorch.org](https://pytorch.org/get-started/locally/)), rồi `pip install -r requirements-ml.txt`. Chi tiết ở đầu [requirements-ml.txt](requirements-ml.txt). Thiếu nhóm này thì test của G-05, M-01… tự bỏ qua |
| `eval` (scikit-learn, datasketch, Slither) | B khi làm E-01/E-03; C khi làm D-06 | `pip install -e ".[eval]"` |

GPU NVIDIA dòng RTX 50xx cần bản PyTorch dựng với CUDA 12.8 trở lên; bản cũ hơn không chạy được trên các GPU này. Hãy kiểm tra lại trên pytorch.org khi cài.

**Thêm thư viện mới:** ghi vào `pyproject.toml` (phần lõi hoặc đúng nhóm), cài vào môi trường ảo, rồi sinh lại `requirements-lock.txt` theo lệnh ghi ở đầu tệp đó. Commit hai tệp này trong **cùng một PR**.

## Lệnh có sẵn

| Lệnh | Việc |
| --- | --- |
| `python -m sbpvd.env_check [--install] [--inventory]` | Kiểm tra môi trường; `--install` tự tải solc còn thiếu; `--inventory` in một dòng cấu hình máy để dán vào [docs/compute-inventory.md](docs/compute-inventory.md) |
| `python -m pytest` | Chạy toàn bộ test |
| `python -m sbpvd.scripts.smoke_mock [--device cuda] [--epochs 5]` | Chạy thông cả chuỗi trên dữ liệu giả: 200 đồ thị giả → từ vựng → huấn luyện SS-GNN ngắn → dự đoán test → `metrics.json` qua validator; ghi `runs/smoke-mock/` gồm checkpoint mock `runs/smoke-mock/checkpoint.pt` (I-01; cần nhóm `ml`) |
| `python -m sbpvd.scripts.smoke_real [--units 40] [--positive-units 10] [--epochs 2] [--device cuda]` | Chạy thông cả chuỗi trên một lát nhỏ dữ liệu thật: biên dịch lại bằng solc thật (D-02) → gán nhãn (D-05) → đồ thị (G-04) → từ vựng, huấn luyện ngắn → dự đoán → chỉ số; chỉ lấy đơn vị thuộc train của `data-v1`, chia tạm để chạy thử; đối chiếu mẫu và đồ thị sinh lại với `data/samples` và `data/splits/train.jsonl`; ghi `runs/smoke-real/smoke.json` (I-02; cần `data/` và đủ phiên bản solc) |
| `python -m sbpvd.scripts.run_full --grid full\|reduced [--device auto\|cpu\|cuda]` (từ gốc repo: `.\run-full.ps1 -Grid full` hoặc `./run-full.sh --grid full`) | **Lệnh chạy chính thức của E-04**, từ `data-v1` đến bảng kết quả. Các bước: kiểm tra môi trường, GPU và sha256 dữ liệu → E4-tune trên lưới P-04 mục 6.1 → chọn final theo val → E4-main 3 seed, B0, B1 trên test (có khóa test) → E4-break, E5-audit → bootstrap → bảng và hình trong `docs/reports/experiments.md` → demo với checkpoint final → mẫu lỗi cho E-05 → `results/DONE.json`. **Bị ngắt thì chạy lại đúng lệnh đó.** `--check`: kiểm tra kỹ thuật trên dữ liệu thật (1 epoch, không đọc test) và ước tính thời gian từng lưới. `--mock --grid smoke`: chạy thử trọn chuỗi trên dữ liệu giả. `--verify`: sau khi chạy xong, đối chiếu từng dòng registry với checkpoint, dự đoán, metrics và khóa test (`results/verify.json`). `--reproduce <run_id>` (I-04): huấn luyện lại một run của registry trên bản clone sạch, so P/R/F1 val, không đọc test (`docs/reproduce.md` mục 7). `--x01 --grid reduced` (sau E-04): kịch bản X-01, so lớp GNN như RQ3 của bài báo, kết quả ở `results/x01/` (P-04 mục 3.3). Các việc mở rộng sau E-04, kết quả ở `results/x08/`, `x05/`, `x04/`: `--x08` (SmartCheck, không huấn luyện), `--x05 --grid full` (cạnh def-use), `--x04 --grid reduced` (tràn số), `--x09` (gộp ba mô hình SS-GNN, không huấn luyện, kết quả ở `results/x09/`); thêm `--check` để ước tính thời gian (`docs/reproduce.md` mục 8). Hướng dẫn cho máy khác: [docs/reproduce.md](docs/reproduce.md) (I-04; cần nhóm `ml`) |
| `python -m sbpvd.solidity.compile batch --install` | Biên dịch cả corpus theo `data/manifest.csv` (D-02): cache ở `data/compiled/`, trạng thái từng tệp ở `data/compiled/status.csv`, thống kê ở [docs/reports/compile-stats.md](docs/reports/compile-stats.md). Chạy lại thì lấy từ cache |
| `python -m sbpvd.solidity.compile file <tệp.sol>` | Biên dịch một tệp (tự chọn solc theo `pragma`) và in kết quả |
| `python -m sbpvd.graph.export run [--workers N] [--report docs/reports/graph-stats.md]` | Xuất đồ thị `graph-v1` cho mọi mẫu `data/samples/*.jsonl` (D-05) và ghép nhãn (G-04). Cần `data/raw`, `data/variants`, `data/samples`; có `data/compiled` (cache D-02) thì không gọi solc. Ghi `data/graphs/<nguồn>.jsonl` (chỉ đồ thị), `data/graphs/meta/skipped.jsonl` (mẫu bị bỏ, kèm lý do), `meta/stats.json`; cuối lệnh tự chạy `check`. `--limit N` chỉ lấy N nhóm đầu mỗi tệp để chạy thử. Mỗi tiến trình cần vài trăm MB RAM |
| `python -m sbpvd.graph.export check [--workers N]` | Đọc lại `data/graphs`: mọi đồ thị qua validator `graph-v1`, mỗi mẫu có đúng một đồ thị hoặc một dòng `skipped`, tổng nhãn dương khớp với mẫu; ghi `meta/check.json` (G-04) |
| `python -m sbpvd.data.dedup_split run --samples data/samples/sbp_dataset.jsonl data/samples/smartbugs_wild.jsonl --graphs data/graphs/sbp_dataset.jsonl data/graphs/smartbugs_wild.jsonl --sources data/manifest.csv --out data/splits --report docs/reports/split-report.md` | Lọc trùng (trùng hẳn và gần trùng MinHash, Jaccard ≥ 0,8), gom nhóm và chia train/val/test 80/10/10 theo nhóm với seed cố định (D-06). Ghi `data/splits/{train,val,test}.jsonl` (đồ thị) và `data/splits/manifest.json` (mẫu → tập). Liệt kê rõ hai tệp mẫu, không dùng `data/samples/*.jsonl` vì có `excluded.jsonl`. Khoảng 6 phút, đỉnh RAM khoảng 1,5 GB (cần nhóm `eval`) |
| `python -m sbpvd.data.dedup_split check --manifest data/splits/manifest.json --graphs data/graphs/sbp_dataset.jsonl data/graphs/smartbugs_wild.jsonl --sources data/manifest.csv` | Kiểm tra lại độc lập từ manifest có sẵn: không hợp đồng nào, không cặp trùng hay gần trùng nào nằm ở hai tập khác nhau (D-06) |
| `python -m sbpvd.data.dedup_split lock --splits data/splits --tag data-v1 --out configs/data-v1.lock.json` / `verify-lock --splits data/splits --lock configs/data-v1.lock.json` | Ghi và kiểm tra sha256 của `data-v1` (manifest, ba tập, cấu hình). Máy khác dựng lại dữ liệu thì chạy `verify-lock` trước khi huấn luyện (D-06) |
| `python -m sbpvd.data.audit sample\|check <tệp>\|lock <tệp>\|agree\|report` | Kiểm tra nhãn theo `docs/specs/audit-protocol.md`: lấy 75 + 75 câu lệnh từ test, ghi phiếu chấm; kiểm tra một lượt chấm; khóa lượt 1 bằng sha256; so hai lượt; tổng hợp sau phân xử ra `docs/reports/label-audit.md` và `results/audit/label-audit.csv` (D-07, D-09) |
| `python -m sbpvd.data.splits_v2 build` / `check` | Dựng `data/splits-v2` (`graph-v2`, thêm cạnh def-use) đúng các đồ thị và cách chia của `data-v1`, rồi kiểm tra khóa `configs/data-v1-du.lock.json` và đối chiếu với `data-v1` (X-05, `docs/specs/def-use-spec.md`) |
| `python -m sbpvd.data.safemath_strip batch` / `file <tệp.sol>` | Tràn số (X-04): nhận hàm kiểu SafeMath theo hành vi, gỡ `add`/`sub`/`mul` thành phép trần ở mã solc < 0.8 → `data/io/variants/` (`docs/specs/overflow-label-spec.md`) |
| `python -m sbpvd.data.label_io batch` / `graphs` / `file <tệp.sol>` | Gán nhãn L2 → `data/io/samples/` (`sample-v2`), rồi xuất `graph-v2` → `data/io/graphs/` (X-04) |
| `python -m sbpvd.eval.io_shortcuts <train.jsonl> <val.jsonl>` | Đo dấu vết học tắt của nhãn tràn số trên train và validation (X-04, đặc tả mục 10) |
| `python -m sbpvd.data.audit_io sample\|check <tệp>\|lock <tệp>\|agree\|report` | Kiểm tra nhãn tràn số (X-04): 50 + 50 câu lệnh từ test của `data-io-v1`, cùng quy trình hai lượt với D-07 (`docs/specs/audit-protocol.md` mục 8); kết quả ở `docs/reports/label-audit-io.md` |
| `python -m sbpvd.data.stats sample --kind neutral\|positive --n N --out runs/data-stats/<kind>-sample.jsonl` / `report` | Thống kê `data-v1` (D-08): đếm lại từ `data/splits` sau khi kiểm tra khóa và so với manifest (khác thì báo lỗi); `sample` lấy hàm của train cho Slither (chạy bằng `sbpvd.eval.slither_baseline`); `report` ghi `docs/reports/data-stats.md` và `results/data-stats.json`, kể cả mục "hạn chế nhãn". Khoảng 25 giây |
| `python -m sbpvd.data.mock_corpus` | Sinh corpus giả nhỏ để thử `dedup_split` khi chưa có dữ liệu thật (D-06) |
| `python -m sbpvd.eval.mock_predictions [--method ssgnn] [--seed 0]` | Sinh dự đoán giả `prediction-v1` cho đồ thị giả `data/mock/graphs.jsonl` (S-03), ghi vào `data/mock/predictions.jsonl` |
| `python -m sbpvd.eval.validate predictions <tệp.jsonl> [--graphs <đồ thị.jsonl>]` | Kiểm tra tệp dự đoán theo `prediction-v1`; có `--graphs` thì kiểm tra thêm việc phủ đủ nút câu lệnh (S-03) |
| `python -m sbpvd.eval.validate metrics <tệp.json>` | Kiểm tra bản ghi chỉ số theo `metrics-v1` (S-03) |
| `python -m sbpvd.eval.metrics --predictions <dự đoán.jsonl> --graphs <đồ thị.jsonl> --split val\|test [--threshold-contract τ_c] [--out metrics.json] [--md bảng.md]` | Tính Precision, Recall, F1, FPR, PR-AUC ở mức câu lệnh, tập ứng viên và mức hợp đồng cho mọi phương pháp (mô hình, B0, B1); nhãn lấy từ đồ thị. Dự đoán phải qua validator `prediction-v1`, bản ghi ra qua `metrics-v1`; sai thì báo `[LỖI]`, không ghi tệp (E-01). Trong mã: `sbpvd.eval.metrics.evaluate()`; chọn ngưỡng trên validation: `best_threshold()` |
| `python -m sbpvd.eval.heuristic_baseline data/splits/val.jsonl --out runs/b0-val --eval-split val` | Baseline B0a, B0b bằng luật: dự đoán `prediction-v1` qua validator, chỉ số E-01 trên `train`/`val` (test chỉ qua `run_full`) (E-02) |
| `python -m sbpvd.eval.slither_baseline data/splits/test.jsonl --out runs/slither-test --run-id slither-test [--workers 3] [--timeout 600]` | Baseline B1 Slither: dựng lại đúng đơn vị biên dịch của D-02 cho từng tệp, chạy Slither trong tiến trình con có giới hạn thời gian, song song; ghi `predictions.jsonl` (qua validator), `failures.jsonl`, `alerts.jsonl`, `meta.json`; kết quả từng tệp lưu ở `<out>/cache/` nên chạy lại là chạy tiếp; không tính chỉ số (E-03; cần nhóm `eval` và đủ phiên bản solc) |
| `python -m sbpvd.eval.smartcheck_baseline data/splits/test.jsonl --out runs/smartcheck-test --run-id smartcheck-test --version 7b02010\|npm-2.0.1` | Baseline B4, B4e SmartCheck (X-08): gọi SmartCheck như công cụ ngoài (JDK 8, jar ghim sha256 tệp luật, thư mục công cụ ở `SBPVD_SMARTCHECK_DIR`), ánh xạ cảnh báo vào nút như B1, ghi dự đoán `prediction-v2` (`docs/specs/smartcheck-protocol.md`) |
| `python -m sbpvd.eval.error_analysis sheet` / `check` / `report` | Phân tích lỗi E-05 sau `run_full`: phiếu phân loại nguyên nhân `results/analysis/error-causes.csv` (phiếu đọc kèm mã ở `runs/analysis/error-cards.md`), kiểm tra phiếu đã điền, sinh `docs/reports/error-analysis.md`. Tiêu chí: `docs/specs/error-analysis-protocol.md`. Bước 9 của `run_full` tự gọi `sheet` và `report` |
| `python -m sbpvd.scripts.build_report [--check]` | Ghép báo cáo tổng `report/bao-cao.md` (R-05) từ `report/00-mo-dau.md`, các phần `01-…05-…`, `90-doi-chieu-rubric.md`; tự sinh phụ lục đóng góp (từ `plan/trang-thai-cong-viec.md`), danh mục nguồn (từ `docs/evidence-log.md` mục 2 và `report/91-tai-lieu.md`) và danh sách chỗ còn chờ. `--check` trả mã 1 nếu còn chỗ chờ. Không sửa tay `bao-cao.md` |
| `python -m sbpvd.features.vocab --graphs <train.jsonl> --split train --out <vocab.json>` | Xây từ vựng token AST, **chỉ từ tập train** (G-05; `--split` khác `train` bị từ chối) |
| `python -m sbpvd.features.tensorize --graphs <đồ thị.jsonl> --vocab <vocab.json>` | Chuyển đồ thị sang tensor PyG, có cache ở `data/cache/tensors/` (G-05; cần nhóm `ml`) |
| `python -m sbpvd.train.train --config configs/model/ssgnn.yaml --train <train.jsonl> --val <val.jsonl> --split-manifest <manifest.json>` | Huấn luyện SS-GNN/B2/B3, dừng sớm và chọn τ, τ_c trên validation; ghi `runs/<run_id>/` gồm `checkpoint.pt`, `vocab.json`, `config.yaml`, `train_log.jsonl`, `summary.json` (M-03; cần nhóm `ml`). Dữ liệu giả không có manifest thì thay `--split-manifest` bằng `--no-split-check`. Đọc đồ thị theo luồng thành bản đóng gói (cache ở `data/cache/packed/`, `--no-cache` để tắt), kiểm tra split ngay khi đọc. Sau mỗi epoch ghi `state.pt`; **bị ngắt thì chạy lại đúng lệnh đó để chạy tiếp** (trên CPU kết quả giống hệt chạy liền). Thư mục run đã có `checkpoint.pt` thì báo lỗi ngay, trước khi đọc dữ liệu |
| `python -m sbpvd.train.predict --checkpoint runs/<run_id>/checkpoint.pt --graphs <đồ thị.jsonl> [--out <tệp.jsonl>]` | Xuất dự đoán `prediction-v1` cho mọi nút câu lệnh, dùng τ lưu trong checkpoint; tự chạy validator S-03 trước khi ghi, mặc định ghi vào `runs/<run_id>/predictions/` (M-04; cần nhóm `ml`) |

Phiên bản solc dùng để kiểm tra môi trường nằm ở [configs/solc.yaml](configs/solc.yaml) (hiện là 0.4.24, 0.4.26, 0.5.17, 0.6.12, 0.7.6, 0.8.34: một bản cho mỗi phiên bản nhỏ mà test dùng). Lớp nạp AST (G-01) đã kiểm tra trên cả 6 bản. Bộ biên dịch D-02 được chọn mọi bản từ 0.4.24 đến 0.8.34 (mục `compile` cùng tệp) theo `pragma` của từng tệp; `batch --install` tự tải các bản cần dùng.

## Cấu trúc thư mục

| Đường dẫn | Nội dung | Chủ sở hữu (việc) |
| --- | --- | --- |
| `src/sbpvd/solidity/` | Biên dịch, nạp AST, ánh xạ vị trí | A (D-02), B (G-01) |
| `src/sbpvd/data/` | Nhận diện và loại bỏ SBP, gán nhãn, validator; lọc trùng và chia tập; kiểm tra nhãn | A (S-01, D-03…D-05), C (D-06, D-07) |
| `src/sbpvd/graph/` | Mock, nút câu lệnh, CFG, xuất đồ thị | B (S-02, G-02…G-04) |
| `src/sbpvd/features/` | Từ vựng, tensor hóa, loại câu lệnh và nút ảo theo bài báo (`stmt_types.py`) | C (G-05, E-04) |
| `src/sbpvd/models/`, `src/sbpvd/train/` | Tree-LSTM, SS-GNN theo toàn văn bài báo (`arch: paper`; kiến trúc cũ GGNN ở `configs/model/legacy/`), huấn luyện, dự đoán | C (M-01…M-04, E-04) |
| `src/sbpvd/eval/` | Chỉ số, baseline, phân tích lỗi | B (E-01, E-03, E-05), A (E-02) |
| `src/sbpvd/demo/` | Demo CLI và HTML | B (I-03) |
| `src/sbpvd/scripts/` | Lệnh chạy cả chuỗi | C (I-01, I-04), A (I-02) |
| `src/sbpvd/env_check.py` | Kiểm tra môi trường | C (P-05) |
| `configs/` | Cấu hình YAML | Theo việc dùng cấu hình |
| `schemas/` | Schema JSON giữa các module | A (S-01), B (S-02), C (S-03) |
| `tests/`, `tests/fixtures/` | Test; tệp `.sol` mẫu (`sbp/` của P-02, `graph/` của P-03, `env/` của P-05) | Chủ của module tương ứng |
| `docs/specs/`, `docs/reports/` | Đặc tả và báo cáo sinh từ script | Theo việc |
| `demo/` | Tệp mẫu và đầu ra mong đợi của demo | B (I-03) |
| `results/registry.csv` | Danh sách mọi lần chạy thí nghiệm (có trong Git) | C (E-04, I-04) |
| `data/`, `runs/` | Dữ liệu và kết quả chạy — **không đưa lên Git** | — |

Quy ước làm việc chung (nhánh, commit, tự kiểm tra, gộp vào `main`): xem [CONTRIBUTING.md](CONTRIBUTING.md).
