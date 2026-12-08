# Sau huấn luyện: đóng các việc còn lại của đồ án LTAT_CK61

Bạn làm việc trực tiếp trong repo `LTAT_CK61`, cho B – Trường. Nhóm giao Trường hoàn thiện toàn bộ đồ án, kể cả việc của A – Nhi và C – Danh. Lệnh huấn luyện chính thức (`run-full.ps1` hoặc `run-full.sh`, tức `python -m sbpvd.scripts.run_full`) đã chạy xong và ghi `implement/results/DONE.json`. Phiên này **không có ngữ cảnh** của các phiên trước: mọi điều cần biết nằm trong tệp này, `AGENTS.md`, kế hoạch và các tệp được dẫn tới.

Việc của phiên: đối chiếu kết quả, rồi đóng lần lượt E-04, I-03 (bổ sung), I-04, E-05, R-03, R-02. Sau đó điền số liệu cho R-06 và R-05, hai việc còn cần người thật làm nốt. Cuối cùng, liệt kê các việc mở rộng X-xx đủ điều kiện, nhưng **không chạy** chúng. **Không hỏi ai**: gặp lựa chọn mới thì chọn theo kế hoạch và P-04, rồi ghi [ĐX] vào mục 5 của báo cáo việc đó.

## 0. Quy tắc cho cả phiên

- **Đọc trước khi làm:**
  - `AGENTS.md`, nhất là mục 2, 4, 5, 5b, 6, 7;
  - dòng của E-04, E-05, I-03, I-04, R-02, R-03, R-05, R-06 trong mục C của `plan/ke-hoach-trien-khai-nhom-3-nguoi.md`;
  - `plan/trang-thai-cong-viec.md`;
  - `implement/docs/specs/model-eval-protocol.md` (P-04), mục 5–7;
  - `implement/docs/specs/error-analysis-protocol.md`;
  - `implement/docs/reproduce.md`.
- **Người làm.** Ghi người làm theo việc:

  | Việc | Ghi là |
  | --- | --- |
  | E-04, I-04, R-03 | "B – Trường (làm thay C – Danh)" |
  | R-05 | "B – Trường (làm thay A – Nhi)" |
  | E-05, R-02, R-06, I-03 | "B – Trường" |

  Mục 8 của mỗi báo cáo ghi rõ phần nào do AI agent làm.
- **Mỗi việc đi đủ mục 2 của AGENTS.md:**
  - một nhánh riêng, tự kiểm tra theo **từng** tiêu chí;
  - báo cáo `plan/bao-cao-viec/<MÃ>.md`, tóm tắt `docs/tom-tat-viec/<MÃ>.md` cùng dòng mục lục;
  - cập nhật trạng thái và nhật ký;
  - commit `<MÃ>: <tóm tắt>`, gộp vào `main`, push **ngay khi việc đạt**, để phiên có bị ngắt cũng không mất phần đã xong.

  Bổ sung cho việc đã ✅ thì dùng nhánh `fix/<MÃ>-...`, dòng nhật ký "bổ sung", ghi chú "Không có issue (máy không có `gh`)".
- **Repo đang để công khai.** Không đưa lên Git:
  - `implement/data/`, `implement/runs/`;
  - checkpoint (`*.pt`) và `implement/results/vocab.json` (từ vựng sinh từ mã của dữ liệu; hash của nó đã có trong registry);
  - mã của `sbp_dataset`, thông tin cá nhân.

  Trước mỗi commit, chạy `git diff --cached --stat`, rồi tìm trong các tệp đã stage đường dẫn máy (`C:/Users/`, `C:\Users\`, `/home/`) và địa chỉ email. Gặp thì bỏ tệp đó ra.
- **Không bịa số liệu.** Mỗi con số viết vào báo cáo, slide hay câu trả lời lấy từ:
  - `implement/results/registry.csv`;
  - một tệp trong `implement/results/`;
  - hoặc một lệnh đã chạy trong phiên.

  Ghi kèm `run_id` hoặc tên tệp. Chép số đúng như bảng sinh tự động, không làm tròn lại theo cách khác.
- **Tập test vẫn khóa.**
  - Không chạy thêm bất kỳ đánh giá nào trên test.
  - Không gọi lại `run_full` không kèm `--verify` hay `--reproduce`, không xóa hay sửa tay dòng nào của registry.
  - Số trên test chỉ đọc từ những gì lần chạy chính thức đã ghi.
- **Kết luận theo luật đã chốt trước.** Luật ở bảng đầu mục 4.4 của `implement/report/04-mo-hinh-thuc-nghiem.md`:
  - hiệu F1 chỉ gọi là "rõ" khi khoảng bootstrap 95% không chứa 0;
  - khoảng chứa 0 thì ghi "chưa thấy khác biệt rõ", không ghi "tương đương";
  - khoảng nằm hẳn dưới 0 thì ghi rõ phương pháp so sánh tốt hơn.

  Kết quả không ủng hộ SS-GNN thì nói thẳng.
- **Không sửa** hai tệp kế hoạch. Không sửa mô-đun hay test của người khác ngoài các việc trong tệp này. Không mô tả nội dung Fig. 11 hay Table 4 của bài báo. Không dùng `calculate_metrics()` của tác giả.
- **Lệnh Python.**
  - Chạy trong `implement/` bằng `.venv\Scripts\python` (Windows) hoặc `.venv/bin/python` (Linux), đặt `PYTHONIOENCODING=utf-8`.
  - Lệnh dài (pytest đầy đủ, tái lập I-04) thì chạy nền, ghi log ra tệp, rồi đọc log.
  - Nếu phiên không chờ được lệnh nền, gọi lại đúng lệnh đó ở chế độ thường với thời hạn dài nhất: run tái lập chạy tiếp từ epoch cuối đã lưu (`state.pt`).

## 1. Điều kiện đầu vào (không đạt thì dừng)

1. Phiên phải chạy trên máy đã huấn luyện, tức máy có `implement/runs/`. Nếu khác máy, chép `implement/runs/` và `implement/results/` sang trước. `git fetch`, chuyển sang `main`, `git pull`.
2. `implement/results/DONE.json` có:
   - `format` = `run-full-done-v1`;
   - `mock` = `false`;
   - `grid` là `full` hoặc `reduced`;
   - `finals` đủ `ssgnn`, `b2`, `b3`;
   - `steps` có `tables`, `demo`, `errors`.

   Ghi lại `grid`, `device`, `registry_rows`, `test_rows`, `finals`, `missing`.
3. `missing` phải rỗng. Nếu có mục:
   - "B1" thì Q4 không kết luận được;
   - "E5-audit" thì Q5 không kết luận được.

   Ghi đúng như vậy vào báo cáo của E-04 và R-03; các phần khác vẫn làm.
4. `python -m sbpvd.scripts.run_full --verify` thoát mã 0 và `results/verify.json` có `"ok": true`. Lệnh này kiểm từng dòng của registry:
   - checkpoint và dự đoán tồn tại, đúng sha256;
   - `config.yaml` cạnh checkpoint cho đúng `config_hash` và cột `architecture`;
   - sáu cột chỉ số trùng tệp metrics;
   - dòng test chỉ có ở E4-main với `final=true` và đúng `config_hash` của cấu hình final;
   - mỗi cặp (phương pháp, seed) đúng một dòng test.

   Có `issues` thì dừng, chép danh sách vào `plan/ban-giao-tam-dung.md`.

   Kiểm thêm cột `architecture` của registry: dòng `ssgnn` và `b2` phải là `paper/typeattn/stmt-types-v1`, dòng `b3` là `paper/none/stmt-types-v1` (mô hình theo toàn văn bài báo, P-04 mục 3.1). Gặp `legacy/ggnn` hoặc ô trống ở phương pháp học thì lần chạy dùng kiến trúc cũ: dừng và ghi vào `plan/ban-giao-tam-dung.md`.
5. Bảng sinh tự động phải khớp registry. Sinh lại từ registry rồi so với tệp:

   ```python
   import json
   from pathlib import Path
   from sbpvd.eval import aggregate as A, registry as R
   res = Path("results")
   rows = R.find(R.read(res / "registry.csv"), split="test", experiment="E4-main")
   analysis = json.loads((res / "analysis.json").read_text(encoding="utf-8"))
   boot = json.loads((res / "bootstrap.json").read_text(encoding="utf-8"))
   tol = json.loads((res / "tolerance.json").read_text(encoding="utf-8")) if (res / "tolerance.json").exists() else None
   want = {"main": A.main_table_md(rows), "bootstrap": A.bootstrap_table_md(boot), "break": A.break_table_md(analysis),
           "audit": A.audit_table_md(analysis), "tolerance": A.tolerance_md(tol)}
   for name, body in want.items():
       print(name, body == (res / "tables" / f"{name}.md").read_text(encoding="utf-8"))
   ```

   Cả năm dòng phải in `True`. Bảng `tune` thì đối chiếu tay:
   - mỗi dòng của `results/tables/tune.md` khớp `configs/experiments/<phương pháp>.yaml` (`selected_from`, `val_statement_f1`);
   - khớp số run E4-tune trong registry.
6. `docs/reports/experiments.md` không còn `(chưa chạy)`: `run_full` đã điền các bảng.
7. `python -m pytest` trong `implement/` qua hết.

Không đạt bước nào ở trên thì:

- ghi "CHƯA ĐÓNG ĐƯỢC", lỗi cụ thể và việc đã thử vào `plan/ban-giao-tam-dung.md`;
- commit trên nhánh `task/E-04-ket-qua`, push nhánh;
- in lỗi cho Trường, rồi dừng.

## 2. Đưa kết quả lên Git (nhánh `task/E-04-ket-qua`)

Tạo nhánh `task/E-04-ket-qua` từ `main`. Add đúng các tệp sau:

- `implement/results/`, trừ `vocab.json`. Gồm:
  - `registry.csv`, `DONE.json`, `verify.json`;
  - `analysis.json`, `bootstrap.json`, `tolerance.json` (nếu có), `final-checkpoint.json`;
  - các thư mục `steps/`, `tables/`, `figures/`, `demo/`, `logs/`;
  - `results/analysis/error-causes.csv` (phiếu trống; không chứa mã).
- `implement/configs/experiments/*.yaml`: cấu hình final, có `final: true`.
- `implement/docs/reports/experiments.md` và `implement/docs/reports/error-analysis.md`: các bảng `run_full` đã điền.

`results/vocab.json` đã nằm trong `implement/.gitignore`. Kiểm tra như ở mục 0, commit `E-04: kết quả lần chạy chính thức (lưới <grid>, <device>)`, rồi push nhánh ngay. Bản clone ở mục 3 lấy cấu hình final từ nhánh này.

## 3. I-04: tái lập một run chính trên bản clone sạch

Làm phần này trước khi đóng E-04. Kết quả của nó là minh chứng cho tiêu chí thứ ba của E-04: "chạy lại một cấu hình bất kỳ từ registry ra cùng chỉ số (trên CPU) hoặc trong dung sai đã ghi".

**Đã tái lập sẵn trên máy huấn luyện.** Nếu `implement/results/reproduce/` đã có tệp kết quả của một run E4-main, thì đã tái lập trên chính máy huấn luyện theo mục 7 của `reproduce.md`, ví dụ trên máy CPU thuê trước khi trả máy. Khi đó:

- dùng tệp đó, bỏ qua bước 1–5 dưới đây;
- kiểm tra `verdict`, `commit`, `device`, `torch_threads` so với `torch_threads_official`, và `cpu` so với `cpu_official`;
- ghi vào báo cáo I-04 rằng bước clone sạch chạy trên máy huấn luyện.

1. **Chọn run.** Dùng dòng val của registry có `experiment` = `E4-main`, `method` = `ssgnn`, `seed` = `1`; `run_id` có dạng `main-ssgnn-s1-<8 ký tự>`.

   Nếu run đó huấn luyện quá 8 giờ, dùng run `main-b2-s1-…` thay thế và ghi [ĐX]. Thời gian huấn luyện là tổng trường `seconds` (giây mỗi epoch) trong `runs/<run_id>/train_log.jsonl`; quá 8 giờ nghĩa là tổng > 28800.
2. **Clone.** Thư mục clone là thư mục anh em của repo, tên `<tên thư mục repo>-i04-clone`. Nếu phiên được mở bằng `--post-train-agent`, đường dẫn đầy đủ nằm ở dòng chú thích đầu prompt.
   - Clone bằng `git clone --branch task/E-04-ket-qua <url của origin> <thư mục clone>`.
   - Nếu thư mục đã có, chỉ dùng lại khi `git -C <clone> status` sạch; khi đó `git -C <clone> pull`.
3. **Cài môi trường** theo `implement/README.md`, mục "Cài đặt", trong `<clone>/implement`:
   - tạo `.venv` bằng Python của môi trường repo chính, để chạy được trên cả Windows và Linux trong quyền của phiên: `implement/.venv/Scripts/python -m venv <clone>/implement/.venv` (Linux: `implement/.venv/bin/python`);
   - `pip install -r requirements-lock.txt`;
   - `pip install -e . --no-deps`;
   - `python -m sbpvd.env_check --install`.

   Cài thêm nhóm `ml` theo đầu tệp `requirements-ml.txt`, cùng bản torch với môi trường của repo chính. Xem bản đó bằng `implement/.venv/Scripts/python -c "import torch; print(torch.__version__, torch.version.cuda)"`.

   Mọi lệnh dùng **đường dẫn tuyệt đối** tới Python của bản clone (`<clone>/implement/.venv/Scripts/python` hoặc `<clone>/implement/.venv/bin/python`) và tới tệp của bản clone, ví dụ `-r <clone>/implement/requirements-lock.txt`, `-e <clone>/implement`. Quyền của phiên `--post-train-agent` chỉ cho phép đúng hai đường dẫn Python đó.
4. **Chép dữ liệu.** Chỉ chép `implement/data/splits/` sang `<clone>/implement/data/splits/`, ví dụ bằng `shutil.copytree`. Không chép `runs/`: bản clone phải tự huấn luyện lại.
5. **Chạy:** `<Python của clone> -m sbpvd.scripts.run_full --reproduce <run_id>`. Thêm `--device cuda` nếu `DONE.json` ghi `device` là `cuda`.
   - Chạy nền, ghi log.
   - Bị ngắt thì chạy lại đúng lệnh: run chạy tiếp từ epoch cuối đã lưu.
   - Lệnh không đọc test và không ghi registry.
6. **Đọc kết quả** ở `<clone>/implement/results/reproduce/<run_id>.json`. Chép tệp này về `implement/results/reproduce/` của repo chính và add vào nhánh `task/E-04-ket-qua`.

   | `verdict` | Ý nghĩa |
   | --- | --- |
   | `trung_khop` | Hiệu ≤ 10⁻⁹ |
   | `trong_dung_sai` | Hiệu ≤ 0,005 |
   | `khac` | Vượt dung sai |

   Nếu `DONE.json` ghi `device` là `cpu`:
   - cùng loại CPU (`cpu` = `cpu_official`) và cùng số luồng thì phải ra `trung_khop`, vì trên CPU cùng cấu hình và seed cho kết quả giống hệt (P-04 mục 4.4);
   - khác loại CPU thì `trong_dung_sai` vẫn đạt "trong dung sai đã ghi". Ghi rõ hai máy khác nhau và đánh [ĐX]. Lý do: thứ tự cộng dồn số thực phụ thuộc loại CPU.

   Lệnh `--reproduce` tự dùng lại số luồng của lần chạy chính thức.

   Nếu `khac`:
   - so |ΔF1| với dung sai đo được ở `results/tolerance.json` (`abs_diff_val_f1`), nếu có tệp đó;
   - nhỏ hơn hoặc bằng thì vẫn đạt "trong dung sai đã ghi". Ghi rõ cách so;
   - lớn hơn thì tiêu chí chưa đạt. Ghi lỗi; E-04 và I-04 giữ 🟦, các việc sau làm như "chuẩn bị trước" và không chuyển ✅.

## 4. Đóng E-04 (nhánh `task/E-04-ket-qua`)

1. Viết các đoạn "**Nhận xét:**" trong `implement/docs/reports/experiments.md`, mục 2–6:
   - đọc bảng ngay trên;
   - 2–5 câu mỗi mục, mỗi số kèm `run_id` hoặc tên bảng;
   - mục 3: so SS-GNN với B2, B3, B0a, B0b, B1 trên F1 câu lệnh, PR-AUC, F1 tập ứng viên, F1 hợp đồng;
   - mục 4: Q1–Q4 theo luật ở mục 0;
   - mục 5: loại lời gọi nào và nguồn neutral nào khó;
   - mục 6: chênh lệch giữa nhãn chấm tay và nhãn tự động (Q5).

   Mục 7 không cần nhận xét. Mục 8 (X-01) giữ nguyên "(chưa chạy)" vì phiên này không chạy X-01. Mục 9 để E-05 viết. Sửa dòng "Trạng thái" ở đầu tệp cho khớp: đã có số liệu, ghi lưới đã dùng.
2. Nếu dùng lưới thu gọn, kiểm tra dòng "Lưới" ở mục 1 đã ghi rõ.
3. Báo cáo `plan/bao-cao-viec/E-04.md` theo mẫu ở mục 5 của AGENTS.md. Tệp đã có bản nháp của phần chuẩn bị trước huấn luyện: viết lại theo mẫu, giữ các ý của mục 5 trong bản nháp. Bảng tự kiểm tra có ba tiêu chí, mỗi tiêu chí kèm minh chứng:

   | Tiêu chí | Minh chứng |
   | --- | --- |
   | Mỗi số truy được qua chuỗi `run_id` → cấu hình → checkpoint → dự đoán | `results/verify.json`: số dòng, `ok`; kết quả so bảng ở mục 1 bước 5 |
   | Test chỉ chạy với cấu hình đã chốt | `verify.json`: `test_rows`, không có `issues` |
   | Chạy lại ra cùng chỉ số hoặc trong dung sai đã ghi | `results/reproduce/<run_id>.json` và `results/tolerance.json` |

   Báo cáo ghi thêm:
   - lưới, thiết bị;
   - thời gian:
     - thời gian huấn luyện của từng phương pháp: tổng trường `seconds` (giây mỗi epoch) trong `runs/<run_id>/train_log.jsonl`;
     - thời gian thực của cả lệnh: theo giờ ở dòng đầu và dòng cuối của `results/logs/run_full.log`, ghi rõ nếu lệnh bị ngắt rồi chạy tiếp;
   - các run final.

   Mục 5 của báo cáo ghi mọi [ĐX] của `run_full`; lấy từ `implement/docs/reproduce.md` và các lần commit "E-04 (bổ sung)" trong nhật ký. Chỗ mô hình còn khác bài báo đã liệt kê ở `implement/docs/evidence-log.md` mục 14 (K1–K11): dẫn tới đó, không chép lại.
4. Tóm tắt `docs/tom-tat-viec/E-04.md`: tệp và dòng mục lục đã có ở trạng thái 🟦; viết lại tóm tắt và sửa dòng đó, không thêm dòng mới.
5. Trạng thái:
   - E-04 sang ✅, điền cột "Báo cáo";
   - mở khóa theo mục 4 của AGENTS.md. Dự kiến E-05, R-03 và I-04 sang 🟩; tự kiểm cột "Cần xong trước", không suy đoán;
   - thêm dòng nhật ký.
6. Gộp vào `main`, push, in thông báo theo mục 6 của AGENTS.md.

## 5. I-03: chốt demo với checkpoint final (nhánh `fix/I-03-final-checkpoint`)

I-03 đã ✅. Phần này là bổ sung, nên dùng nhánh `fix/`.

1. `results/final-checkpoint.json` trỏ tới checkpoint của run final SS-GNN. Kiểm tra `checkpoint_sha256` khớp tệp, và khớp dòng của run đó trong registry.
2. Chạy năm mẫu theo `implement/docs/demo-guide.md`, mục 4, **không** kèm `--checkpoint`: demo tự dùng checkpoint final.
   - So với `results/demo/` do `run_full` sinh: cùng câu lệnh bị báo và cùng điểm.
   - Mẫu 5 không có mã.
   - Không sửa `demo/expected/`: đó là đầu ra của checkpoint mock, test của I-03 dựa vào nó.
3. Bổ sung `implement/docs/demo-guide.md`:
   - checkpoint final là run nào;
   - cách lấy checkpoint khi máy không có `runs/`: chép `runs/<run_id>/checkpoint.pt` từ máy đã huấn luyện vào đúng đường dẫn, rồi kiểm sha256 theo `final-checkpoint.json`;
   - khi không có checkpoint thì dùng `results/demo/` làm phương án dự phòng.
4. Thêm mục 9 "Bổ sung sau khi có checkpoint final" vào `plan/bao-cao-viec/I-03.md`, kèm kết quả chạy lại theo `demo-guide.md`. Tiêu chí "A chạy lại theo hướng dẫn" do agent làm thay, theo mục 2 của AGENTS.md.
5. Nhật ký: `I-03 | ✅ (bổ sung) | B – Trường | … | Checkpoint final <run_id>; không có issue (máy không có gh)`. Gộp vào `main`, push.

## 6. Đóng I-04 (nhánh `task/I-04-tai-lap`)

I-04 cần E-04 và I-03 đã ✅.

- **Báo cáo** `plan/bao-cao-viec/I-04.md`. Tiêu chí: "A chạy lại sạch theo `docs/reproduce.md` ra cùng chỉ số với registry (hoặc trong dung sai đã ghi) mà không phải sửa tay bước nào". Minh chứng:
  - lệnh đã chạy trên bản clone;
  - commit của bản clone;
  - `results/reproduce/<run_id>.json`;
  - không có bước nào phải sửa tay. Nếu có, ghi rõ và sửa `reproduce.md` cho đúng.
- **Sản phẩm:** `run-full.ps1`, `run-full.sh`, `python -m sbpvd.scripts.run_full` (kể cả `--check`, `--verify`, `--reproduce`, `--post-train-agent`), `results/registry.csv`, `docs/reproduce.md`.
- **Hoàn tất:** tóm tắt, mục lục, trạng thái, nhật ký. Gộp vào `main`, push, in thông báo.

## 7. E-05: phân tích cảnh báo nhầm và bỏ sót (nhánh `task/E-05-phan-tich-loi`)

`run_full` đã sinh ba tệp:

| Tệp | Nội dung | Lên Git? |
| --- | --- | --- |
| `runs/analysis/error-samples.jsonl` | Mẫu lỗi | Không, có mã |
| `runs/analysis/error-cards.md` | Phiếu đọc: mỗi mục `## E001 · SS-GNN · FP` kèm mã câu lệnh và cả hàm | Không, có mã |
| `results/analysis/error-causes.csv` | Phiếu trống | Có |

Người phân loại là **tác tử AI**.

1. Chia phiếu theo `(method, kind)` thành bốn nhóm: SS-GNN FP, SS-GNN FN, B0b FP, B0b FN, mỗi nhóm tối đa 30 mục. Lấy danh sách `item_id` của từng nhóm từ phiếu CSV.
2. **Phân loại.** Mở bốn tác tử con chạy song song bằng công cụ Agent, mô hình mạnh nhất có (`opus`), mức suy luận `max`. Mỗi tác tử nhận một nhóm. Lời giao cho tác tử gồm:
   - **nguyên văn Phụ lục A** của `implement/docs/specs/error-analysis-protocol.md`;
   - yêu cầu đọc mục 3 và Phụ lục B của giao thức trước khi phân loại;
   - danh sách `item_id` của nhóm;
   - các ràng buộc:
     - chỉ đọc giao thức, `runs/analysis/error-cards.md` và tệp `.sol` được dẫn trong phiếu. Đường dẫn tệp tính từ `implement/`. Hàm có thể nằm trong một tệp được import, nên lấy mã của hàm trong phiếu làm chuẩn;
     - **không** đọc `results/` (ngoài giao thức), `docs/reports/` hay registry, tức không xem kết quả tổng hợp;
     - mỗi mục đúng một mã trong `loi_anh_xa`, `nhieu_nhan`, `cau_truc`, `thieu_ngu_canh`, `loi_mo_hinh`, xét theo thứ tự đó;
     - `ghi_chu` bắt buộc, tối đa 2 câu, dẫn số dòng. **Không chép dòng mã nào**, vì phiếu được đưa lên Git và mã `sbp_dataset` không có giấy phép;
     - `khong_chac` là `x` hoặc để trống;
     - đánh `minh_hoa` = `x` cho **tối đa 1** mục của nhóm, ưu tiên mục có nguồn `smartbugs_wild`; bốn nhóm cộng lại không quá 4 mục, đủ một FP và một FN của SS-GNN;
     - `nguoi_phan_loai` = `AI (<tên mô hình của tác tử>)`, ví dụ `AI (Claude Opus 5.5)`.
   - Mỗi tác tử ghi kết quả ra `runs/analysis/e05-<method>-<kind>.csv`, các cột `item_id,cause,khong_chac,minh_hoa,ghi_chu,nguoi_phan_loai`. Tác tử không sửa phiếu chung, để bốn tác tử không ghi đè nhau [ĐX].
3. **Ghép** bốn tệp vào 5 cột cuối của `results/analysis/error-causes.csv` bằng một đoạn Python dùng `csv`. Giữ nguyên các cột khác và thứ tự dòng.
4. `python -m sbpvd.eval.error_analysis check` phải báo 0 lỗi. Có lỗi thì giao lại đúng mục lỗi cho tác tử của nhóm đó.
5. `python -m sbpvd.eval.error_analysis report` sinh `docs/reports/error-analysis.md`. Tệp này không sửa tay.

   Kiểm tra trước khi commit:
   - ca minh họa từ `sbp_dataset` chỉ ghi vị trí, không có mã;
   - `results/analysis/error-causes.csv` không có dòng mã nào.
6. Viết mục 9 của `docs/reports/experiments.md`: tóm tắt phân bố nguyên nhân, đối chiếu D-07, chỉ số trên tập con đã kiểm tra tay. Mọi số lấy từ `error-analysis.md`.
7. Báo cáo `plan/bao-cao-viec/E-05.md`. Tiêu chí của kế hoạch:
   - mỗi mẫu có span, đoạn mã, nhãn tự động, nhãn kiểm tra tay (nếu có) và nguyên nhân. Span và mã nằm trong `runs/` vì có mã; phiếu và báo cáo dẫn tới đó;
   - có bảng tổng hợp theo nguyên nhân;
   - chỉ số trên tập con đã kiểm tra tay được báo cáo riêng.

   Báo cáo phải ghi rõ:
   - **người phân loại là tác tử AI** (mô hình nào, mức suy luận), một người phân loại theo giao thức, chia bốn lô song song;
   - đây là đánh giá của một mô hình ngôn ngữ, không phải của chuyên gia;
   - số mục `khong_chac`.
8. Tóm tắt, mục lục, trạng thái: E-05 sang ✅; tự kiểm việc nào được mở khóa, dự kiến R-02. Nhật ký. Gộp vào `main`, push, in thông báo.

## 8. R-03: phần mô hình và kết quả (nhánh `task/R-03-ket-qua`)

Tệp: `implement/report/04-mo-hinh-thuc-nghiem.md` và `implement/slides/04-mo-hinh-thuc-nghiem.md`.

1. **Điền bảng.** Điền bảy khối `<!-- AUTO:grid|tune|main|bootstrap|break|audit|tolerance -->` của phần 4 từ `results/tables/<tên>.md`, dùng `sbpvd.eval.aggregate.replace_block(text, name, body)`. Không gõ tay bảng.
2. **Nhận xét Q1–Q5.** Viết các đoạn "**Nhận xét:**" ở mục 4.4.1–4.4.5 theo luật ở mục 0. Mỗi số kèm `run_id` hoặc số bảng.
3. **Thời gian.** Mục 4.3, câu "Thời gian của lần chạy chính thức sẽ được bổ sung sau khi chạy": thay bằng thời gian thật theo mục 4 bước 3 ở trên.
4. **Ưu, nhược điểm.** Cột "Kết quả" của bảng ưu, nhược điểm ở mục 4.6, từ U1–U4 đến N2–N5: mỗi ô một câu, dẫn bảng hoặc E-05. Điểm nào kết quả không ủng hộ thì ghi "không ủng hộ".
5. **Bỏ banner.** Bỏ banner "NHÁP" ở đầu tệp.
6. **Slide.**
   - Slide "Kết quả chính trên test": bảng rút gọn từ `results/tables/main.md`, cùng hình `../results/figures/f1-statement.svg`.
   - Slide "Tree-LSTM và ngữ cảnh có giúp không?": hình `../results/figures/bootstrap.svg` và một câu kết luận cho Q1, Q2.
   - Slide "Ưu và nhược điểm": cột "Kết quả".
   - Bỏ "(chờ `run_full`)" và "(chưa chạy)".
7. **Tự kiểm tra.**
   - Tiêu chí "mọi số trong bảng truy được về registry": các bảng sinh từ `results/tables/`, đã so với registry ở mục 1 bước 5.
   - Tiêu chí "có mục ưu và nhược điểm gắn với kết quả": mục 4.6 có cột "Kết quả".
   - `python -m pytest tests/test_build_report.py` qua.
8. **Hoàn tất.** Báo cáo `plan/bao-cao-viec/R-03.md`, tóm tắt, mục lục, trạng thái, nhật ký. Gộp vào `main`, push, in thông báo.

## 9. R-02: phần biểu diễn mã và demo (nhánh `task/R-02-ket-qua`)

Đã có nháp `plan/bao-cao-viec/R-02.md`; viết lại thành báo cáo đầy đủ.

1. **Báo cáo phần 3** (`implement/report/03-bieu-dien-ma-demo.md`):
   - mục 3.8: thay dòng "*(Chờ `run_full`: kết quả B1 …)*" bằng P, R, F1 của B1 trên test, lấy từ `results/tables/main.md`, kèm `run_id`. Giữ lời giải thích rằng Slither đo một điều khác nhãn SBP;
   - mục 3.9: thay dòng "*(Chờ `run_full`: điểm của từng câu lệnh …)*" bằng điểm của câu lệnh chính trong d1–d4, lấy từ `results/demo/`, ghi rõ checkpoint final;
   - mục 3.10: thay "chờ E-05" bằng tóm tắt từ `docs/reports/error-analysis.md`;
   - bỏ banner "NHÁP".
2. **Slide** `implement/slides/03-bieu-dien-ma-demo.md`:
   - dòng "Kết quả B1 trên test": điền số;
   - slide "Phân tích lỗi": bảng tổng hợp theo nguyên nhân và một ca minh họa có mã từ SmartBugs-wild, nếu có.
3. **Tự kiểm tra.**
   - Sơ đồ khớp đầu ra G-04 của fixture: `python -m pytest tests/test_report_diagrams.py`.
   - Kịch bản demo chạy được theo `demo-guide.md`: chạy lại bốn lệnh ở mục 3.9 của báo cáo phần 3.
4. **Hoàn tất.** Báo cáo, tóm tắt, mục lục, trạng thái, nhật ký. Gộp vào `main`, push, in thông báo.

## 10. R-06: điền số liệu, chờ diễn tập (nhánh `task/R-06-so-lieu`)

Tiêu chí "cả 3 người trình bày phần mình trong lượt diễn tập" cần người thật, nên R-06 **không** chuyển ✅ trong phiên này.

1. Khi R-01…R-04 và I-03 đã ✅, R-06 sang 🟩 rồi 🟦.
2. `implement/docs/qa-bank.md`: thay các ý đánh dấu ⏳ bằng số và `run_id` thật. Bỏ dấu ⏳.
3. `implement/slides/README.md`: sửa banner. Chỉ còn buổi diễn tập theo checklist ở mục 4 của tệp đó.
4. Kiểm lại cả bốn tệp slide: không còn "(chờ", "(chưa chạy)"; mỗi số có nguồn.
5. Viết `plan/bao-cao-viec/R-06.md` với trạng thái 🟦. Bảng tiêu chí ghi:
   - "mỗi câu hỏi có người trả lời chính": đạt;
   - "demo chạy trực tiếp hoặc dùng phương án dự phòng": đã chạy thử ở mục 5;
   - "cả 3 người trình bày trong lượt diễn tập": chưa, chờ buổi diễn tập.

   Nhật ký: `R-06 | 🟦 (điền số liệu, chờ diễn tập)`. Gộp vào `main`, push. Chưa viết tóm tắt.

## 11. R-05: báo cáo tổng (nhánh `task/R-05-bao-cao-tong`)

Khi R-01…R-04 và E-05 đã ✅, R-05 sang 🟩 rồi 🟦.

1. **Cập nhật các tệp phần.**
   - `implement/report/00-mo-dau.md`: viết lại tóm tắt bằng kết quả thật (Q1–Q5 mỗi câu một ý, có số) và bỏ banner "NHÁP".
   - `implement/report/05-ket-luan.md`, mục 5.2: một câu cho mỗi Q1–Q5, kèm số và `run_id`. Bỏ banner.
   - `implement/report/90-doi-chieu-rubric.md`: cột "Còn thiếu" chỉ giữ những gì thật sự còn thiếu, như buổi diễn tập hay bản PDF.
2. **Ghép.** `python -m sbpvd.scripts.build_report --check` phải thoát mã 0, tức không còn phần chờ. Tệp `report/bao-cao.md` do lệnh sinh, không sửa tay.
3. **Rà nhãn nguồn.** Không mục CXM nào trình bày như TL: tìm mọi "[CXM" trong `report/*.md`, xem câu chứa nó không khẳng định như sự thật của bài báo.
4. **Tiêu chí "B và C xác nhận nội dung phần của mình".** Theo mục 2 của AGENTS.md, agent kiểm tra thay. Với phần 3 (B) và phần 4 (C), so từng số với báo cáo việc tương ứng và registry, rồi ghi kết quả vào báo cáo R-05.
5. **Bản PDF.** Phiên này không có công cụ xuất PDF, nên R-05 giữ 🟦. Viết `plan/bao-cao-viec/R-05.md` (trạng thái 🟦) với hai việc còn lại:
   - xuất `implement/report/bao-cao.md` sang PDF, ví dụ bằng tiện ích Markdown PDF của VS Code hoặc `pandoc`;
   - người xuất PDF đóng R-05 theo mục 2 của AGENTS.md.

   Nhật ký `R-05 | 🟦 (ghép xong, chờ bản PDF)`. Gộp vào `main`, push.

## 12. Việc mở rộng X-xx: chỉ liệt kê, không chạy

Theo mục 4c của AGENTS.md, một việc X-xx sang 🟩 khi:

- E-04 đã ✅;
- người chính của nó đã ✅ **mọi** việc cốt lõi của mình, đếm trên bảng "Việc cốt lõi";
- mọi mã không có `*` ở cột "Cần xong trước" đã ✅.

Người chính:

| Vai | Việc |
| --- | --- |
| A | X-02, X-04, X-06 |
| B | X-03, X-07 |
| C | X-01, X-05 |

Dự kiến sau phiên:

- C đủ điều kiện (E-04, R-03, I-04 xong), nên X-01 và X-05 sang 🟩;
- A còn R-05 🟦 và B còn R-06 🟦, nên việc X của hai vai này giữ ⬜.

Tự đếm lại; đừng dựa vào dự kiến này. Đổi trạng thái các việc đủ điều kiện (cùng nhánh với việc cuối cùng đã đóng, kèm dòng nhật ký) và **không làm** chúng: chúng cần huấn luyện thêm.

X-01 đã có sẵn mã và cấu hình (`implement/configs/model/rq3-gcn.yaml` và ba tệp `rq3-*` khác; P-04 mục 3.3). Ghi vào bàn giao đúng lệnh để người có máy chạy: `.\run-full.ps1 -X01 -Grid reduced` (Linux: `./run-full.sh --x01 --grid reduced`), kèm ước tính `estimate_seconds.x01-reduced` trong `results/technical-check.json` nếu có (do `-Check` ghi).

## 13. Kết thúc phiên

1. `python -m pytest` trên `main` sau lần gộp cuối: ghi số test qua.
2. Viết lại `plan/ban-giao-tam-dung.md` cho khớp hiện trạng:
   - việc đã ✅ trong phiên;
   - việc còn 🟦 và đúng hành động con người cần làm (buổi diễn tập cho R-06, bản PDF cho R-05);
   - việc X-xx đã 🟩;
   - nơi để checkpoint final và cách lấy.

   Commit và push lên `main`.
3. In cho Trường:
   - bảng các việc, ba nhóm: ✅ trong phiên này, 🟦 chờ người, chưa đạt (kèm lý do);
   - kết quả chính (bảng `results/tables/main.md`) và câu trả lời Q1–Q5, mỗi câu một dòng;
   - thông báo cho nhóm chat theo mục 6 của AGENTS.md, **mỗi việc đã đóng một khối**: E-04, I-04, E-05, R-03, R-02, cùng phần bổ sung của I-03;
   - danh sách X-xx đã 🟩 và người làm.
