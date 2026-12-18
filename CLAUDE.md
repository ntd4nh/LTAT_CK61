# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Quy trình làm việc và bàn giao cho AI agent (nhánh, tự kiểm tra, báo cáo, cập nhật trạng thái, gộp vào `main`) nằm ở AGENTS.md. Claude Code đọc nó qua dòng dưới:

@AGENTS.md

Trước khi làm tiếp, đọc [plan/ban-giao-tam-dung.md](plan/ban-giao-tam-dung.md): hiện trạng đồ án, kết quả chính và những việc còn lại.

## Lệnh thường dùng

Mọi lệnh Python chạy trong `implement/`, bằng Python của môi trường ảo (`.venv\Scripts\python` trên Windows, `.venv/bin/python` trên Linux). Bảng đủ mọi lệnh của gói nằm ở [implement/README.md](implement/README.md), mục "Lệnh có sẵn"; dưới đây chỉ là những lệnh hay dùng.

```powershell
# Cài lần đầu (trong implement/)
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-lock.txt
.venv\Scripts\python -m pip install -e . --no-deps
.venv\Scripts\python -m sbpvd.env_check --install   # tải các bản solc ghi trong configs/solc.yaml

# Test
.venv\Scripts\python -m pytest                       # toàn bộ; khoảng 8 phút khi có runs/ thật
.venv\Scripts\python -m pytest tests/test_label.py   # một tệp
.venv\Scripts\python -m pytest tests/test_label.py::test_neutral_statement_calls_are_recorded   # một test
.venv\Scripts\python -m pytest -k demo               # lọc theo tên
```

- Tệp khóa chỉ có phần lõi. Nhóm `ml` (torch, torch_geometric; cài theo hướng dẫn ở đầu `requirements-ml.txt`) và nhóm `eval` (`pip install -e ".[eval]"`: scikit-learn, datasketch, Slither) cài riêng. Thiếu nhóm nào thì test của nhóm đó tự bỏ qua qua `pytest.importorskip`; test cần checkpoint final trong `runs/` cũng tự bỏ qua. Vì vậy nhiều "skipped" nghĩa là môi trường thiếu thư viện, không có nghĩa là mã đúng.
- `SBPVD_SKIP_SOLC=1` bỏ test tải solc; `SBPVD_REAL_SMOKE=1` bật test chạy thông trên dữ liệu thật (cần `data/`).
- Repo không cấu hình linter hay formatter.
- Thêm thư viện: ghi vào `pyproject.toml`, sinh lại `requirements-lock.txt` theo lệnh ghi ở đầu tệp đó, commit cả hai cùng lúc.

Lệnh ở gốc repo (PowerShell; hai script tự tìm `.venv` và đặt `PYTHONIOENCODING=utf-8`):

- `.\run-full.ps1 -Check`, `-Mock`, `-Grid full|reduced`, `-X01 -Grid reduced`: bọc `python -m sbpvd.scripts.run_full`, lần chạy chính thức của E-04 (hướng dẫn ở `implement/docs/reproduce.md`). Bị ngắt thì chạy lại đúng lệnh đó: run đã xong được bỏ qua, run dở chạy tiếp từ `state.pt`.
- `.\run-demo.ps1`: bọc `python -m sbpvd.demo.webapp`, mở `http://127.0.0.1:8765/demo`. Chi tiết ở `implement/docs/demo-guide.md`.
- `python implement/slides/pptx/build_bao_cao.py`: dựng `implement/slides/pptx/bao-cao-cuoi-ky.pptx` theo template ở `slide_template/pptx/`. Cần python-pptx, Pillow, PyMuPDF; ba thư viện này không có trong tệp khóa.

## Kiến trúc

Gói `sbpvd` (`implement/src/sbpvd/`) là một chuỗi xử lý từng chặng. Mỗi chặng ghi tệp JSONL theo một schema có phiên bản ở `implement/schemas/` và có validator riêng; chặng sau chỉ đọc tệp đó, nên mỗi chặng chạy lại và kiểm tra được độc lập. Mã việc trong ngoặc (D-02, G-04, …) là mã trong kế hoạch, và cũng là cách docstring trong mã gọi tên các phần.

1. **Dữ liệu** (`solidity/`, `data/`): `data/manifest.csv` → `solidity.compile` biên dịch bằng nhiều bản solc chọn theo `pragma`, cache ở `data/compiled/` (D-02) → `data.sbp_detect` tìm cơ chế bảo vệ SBP như `nonReentrant` (D-03) → `data.sbp_strip` gỡ SBP để sinh biến thể (D-04) → `data.label` gán nhãn từng câu lệnh, kèm `call_kind` (D-05) → `data/samples/*.jsonl` (`sample-v1`).
2. **Đồ thị** (`solidity/`, `graph/`): `solidity.ast_loader` và `solidity.srcmap` chuẩn hóa AST giữa các bản solc (G-01); `graph.statements` tách nút câu lệnh (G-02), `graph.cfg` dựng cạnh (G-03), `graph.export` ghép nhãn (G-04) → `data/graphs/` (`graph-v1`).
3. **Chia tập** (`data.dedup_split`, D-06): lọc trùng hẳn và gần trùng (MinHash, Jaccard ≥ 0,8), chia train/val/test 80/10/10 theo nhóm → `data/splits/`, khóa sha256 ở `configs/data-v1.lock.json` (tag Git `data-v1`).
4. **Mô hình** (`features/`, `models/`, `train/`): `features.vocab` dựng từ vựng chỉ từ train; `features.tensorize` và `train.packed` đổi đồ thị thành tensor PyG, cache ở `data/cache/` (G-05). `models.treelstm` mã hóa cây AST của từng câu lệnh, `models.ssgnn` học trên đồ thị (M-01, M-02). `train.train` ghi `runs/<run_id>/` (M-03); `train.predict` ghi `prediction-v1` (M-04).
5. **Đánh giá** (`eval/`): `eval.metrics` tính chỉ số ở mức câu lệnh và mức hợp đồng → `metrics-v1` (E-01). Baseline B0 là `eval.heuristic_baseline` (luật), B1 là `eval.slither_baseline`; B2, B3 là biến thể của mô hình, cấu hình ở `configs/model/`. Mọi lần chạy ghi một dòng vào `results/registry.csv`.
6. **Điều phối** (`scripts/run_full.py`, E-04, I-04): chạy cả chuỗi từ `data-v1` tới bảng và hình (`results/tables/`, `results/figures/`), `docs/reports/experiments.md`, rồi `results/DONE.json`. `--verify` đối chiếu từng dòng registry với tệp thật.
7. **Demo** (`demo/`, I-03, R-06, X-06): `demo.pipeline` dùng lại đúng hàm biên dịch của D-02, `call_kind` của D-05, đồ thị của G-02, G-03 và cách chấm điểm của M-04, để demo xử lý giống hệt lúc huấn luyện. `demo.webapp` phục vụ `/demo` (`showcase.py`, trang chính khi trình bày), `/` (công cụ phát hiện) và `/toan-trinh` (`journey.py`); HTML, CSS, JS ở `demo/web_static/`. Checkpoint mặc định đọc từ `results/final-checkpoint.json`.

Cấu hình: `configs/model/*.yaml` dùng `arch: paper` (kiến trúc theo toàn văn bài báo); kiến trúc cũ ở `configs/model/legacy/`, cấu hình thí nghiệm ở `configs/experiments/`. `run_id = <tên thí nghiệm>-<8 ký tự đầu hash cấu hình>-s<seed>`.

Tài liệu đi cùng mã: đặc tả ở `implement/docs/specs/` (đọc trước khi sửa chặng tương ứng); báo cáo thống kê ở `implement/docs/reports/`, mỗi tệp ghi lệnh sinh ra nó ở những dòng đầu. Báo cáo đồ án gồm các phần `implement/report/0N-*.md`, ghép bằng `python -m sbpvd.scripts.build_report` thành `report/bao-cao.md`.

## Những chỗ dễ sai

- Vị trí trong AST của solc tính theo **byte**, không theo ký tự; tệp `.sol` có thể dùng CRLF và chú thích Unicode. Đọc, ghi tệp văn bản luôn dùng `encoding="utf-8"`.
- Đồ thị không có nút modifier, nên hàm có `nonReentrant` và hàm đã gỡ khóa cho cùng một đồ thị. Đây là chủ ý của thiết kế, không phải lỗi.
- Từ vựng chỉ dựng từ train (`--split` khác `train` bị từ chối). Ngưỡng chọn trên validation rồi lưu trong checkpoint. Không tính chỉ số nào trên test ngoài `run_full`.
- Tệp do script sinh, không sửa tay: `results/registry.csv`, `configs/experiments/`, `report/bao-cao.md`, `docs/reports/*.md`. Số liệu trong slide và báo cáo lấy từ `results/tables/` và registry, không gõ tay.
- Sửa tình huống, mô hình hay mã của trang demo thì sinh lại bản tĩnh: `python -m sbpvd.demo.showcase --snapshot` (ghi `results/demo/demo-mo-hinh.html`) và `python -m sbpvd.demo.journey --snapshot` (ghi `results/demo/toan-trinh.html`). `tests/test_demo_showcase.py` báo lỗi khi bản tĩnh lệch với mã các tình huống.
- Không so kết quả của dự án với số của bài báo: khác dữ liệu, khác nhãn, và bài báo xét 7 loại lỗ hổng.
- Các tệp `*.zip`, `README.txt`, `SHA256SUMS.txt` ở gốc repo là bộ dữ liệu chỉ chuyển riêng trong nhóm. Chúng đã có trong `.gitignore`; không đưa lên Git hay bất kỳ chỗ công khai nào.
- Viết lệnh dạng `python -m sbpvd...`, không viết script chỉ chạy trên một hệ điều hành.
