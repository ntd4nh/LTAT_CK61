# Báo cáo thí nghiệm (E-04, E-05, X-01, X-08, X-05, X-04, X-09)

> **Trạng thái:** đã có số liệu của lần chạy chính thức: lưới **full**, huấn luyện trên GPU (`cuda`), 76 dòng registry, 12 dòng test (`results/DONE.json`). Sau X-01, registry có 120 dòng, 24 dòng test, và `run_full --verify` đạt (`results/verify.json`). Các bảng nằm giữa các dấu `<!-- AUTO:... -->` do `python -m sbpvd.scripts.run_full` sinh từ `results/registry.csv`. Phần "Nhận xét" của mục 2–6 viết sau khi chạy, theo `prompt/prompt-sau-train.md`. Mục 8 là kết quả X-01 (`run_full --x01 --grid reduced`, `results/x01/`); mục 9 tóm tắt phân tích lỗi của E-05 (`docs/reports/error-analysis.md`); mục 12 là baseline SmartCheck của X-08 (`run_full --x08`, `results/x08/`), sau X-08 registry có 124 dòng, 28 dòng test. Mục 13 là cạnh def-use của X-05 (`run_full --x05`, `results/x05/`), mục 14 là tràn số của X-04 (`run_full --x04 --grid reduced`, `results/x04/`); sau hai việc này registry có 184 dòng, 41 dòng test, và `run_full --verify` vẫn đạt. Mục 15 là bộ gộp ba mô hình SS-GNN của X-09 (`run_full --x09`, `results/x09/`, không huấn luyện); sau X-09 registry có 186 dòng, 42 dòng test, `--verify` đạt. Không sửa tay các bảng: sửa thì chạy lại `run_full` (bước bảng) để sinh lại.

Mọi con số trong báo cáo này truy được về một dòng của `results/registry.csv` qua `run_id`. Từ dòng đó lấy được commit, `config_hash`, hash split manifest, hash từ vựng, seed, đường dẫn và sha256 của checkpoint và tệp dự đoán.

## 1. Thiết lập

- **Dữ liệu:** `data-v1` của D-06, gồm 104.283 đồ thị train, 13.100 val và 13.137 test. Mỗi lần chạy đều kiểm tra sha256 với `configs/data-v1.lock.json` trước khi bắt đầu. Từ vựng xây một lần từ train (P-04 mục 5.1).
- **Giao thức:** P-04 (`docs/specs/model-eval-protocol.md`):
  - hàm mất mát có trọng số lớp dương;
  - cấu hình gốc theo bài báo: Adamax, warmup tuyến tính, lô 1024 đồ thị, d_h 64, dropout 0,1, embedding 100 (TL tr. 9); lưới quanh cấu hình gốc ở P-04 mục 6.1; tối đa 100 epoch;
  - dừng sớm sau 10 epoch không tăng F1 câu lệnh trên validation;
  - τ và τ_c chọn trên validation.
- **Phương pháp** (P-04 mục 3.2):
  - SS-GNN theo bài báo: Tree-LSTM cho cây AST của từng câu lệnh (h_syn), GCN với attention theo loại câu lệnh trên CFG có thêm nút ảo `v_fun`, `v_loop` (h_sem), rồi MLP trên [h_syn | h_sem] (TL tr. 7–8, Eq. 1–6; phần nhóm tự chọn ghi ở P-04 mục 3.1);
  - B2 (bỏ Tree-LSTM, nút là túi token);
  - B3 (bỏ phần học trên đồ thị, MLP chỉ trên h_syn);
  - B0a (báo mọi câu lệnh có lời gọi ra ngoài);
  - B0b (lời gọi ra ngoài đi trước một lệnh ghi trạng thái);
  - B1 (Slither, `reentrancy-eth` và `reentrancy-no-eth`).
- **Khóa tập test** (P-04 mục 5.2), kiểm tra trong mã (`sbpvd.eval.registry.check_test_allowed`) trước khi đọc tệp test:
  - chỉ cấu hình có `final: true` mới được chạy trên test;
  - mỗi cặp (phương pháp, seed) chỉ được chạy trên test một lần.
- **B1** chỉ được đánh giá trên các tệp Slither chạy được. Trên test có 2.321/2.327 tệp, tức 13.086/13.137 đồ thị (báo cáo E-03).

<!-- AUTO:grid -->
Lưới: **full**.
<!-- /AUTO:grid -->

## 2. Chọn siêu tham số (E4-tune)

Mỗi phương pháp học chạy trên lưới của P-04 mục 6.1 với seed 0. Cấu hình final là cấu hình có F1 mức câu lệnh trên **validation** cao nhất; hòa thì chọn mô hình ít tham số hơn. Cấu hình đã chọn được ghi vào `configs/experiments/<phương pháp>.yaml` với `final: true`.

<!-- AUTO:tune -->
| Phương pháp | Số cấu hình đã thử | F1 val tốt nhất | Run được chọn |
| --- | --- | --- | --- |
| SS-GNN | 24 | 0,5953 | `tune-ssgnn-16-75f279ea` |
| B2 (không Tree-LSTM) | 24 | 0,5550 | `tune-b2-22-c0d5c451` |
| B3 (không học trên đồ thị) | 8 | 0,4570 | `tune-b3-04-26a0cd62` |
<!-- /AUTO:tune -->

**Nhận xét:** Cả ba phương pháp chọn d_h = 128 và lr = 0,002 (`configs/experiments/*.yaml`), tức vector ẩn lớn hơn mức 64 của bài báo. SS-GNN chọn L = 2, dropout 0,1 (`tune-ssgnn-16-75f279ea`); B2 chọn L = 3, dropout 0,3 (`tune-b2-22-c0d5c451`); B3 chọn dropout 0,1 (`tune-b3-04-26a0cd62`). Trên lưới, F1 val trải từ 0,4564 đến 0,5953 với SS-GNN, từ 0,4044 đến 0,5550 với B2 và từ 0,4095 đến 0,4570 với B3 (24, 24 và 8 dòng E4-tune của registry). Ba cấu hình SS-GNN tốt nhất chỉ cách nhau 0,011 (0,5953; 0,5844 ở `tune-ssgnn-22-ab2af289`; 0,5843 ở `tune-ssgnn-17-4af4b378`), ít hơn độ lệch 0,018 khi chạy lại đúng cấu hình final trên GPU (mục 7). Vì vậy thứ hạng giữa các cấu hình đứng đầu một phần do nhiễu của GPU.

## 3. Kết quả chính trên test (E4-main)

SS-GNN, B2 và B3 chạy 3 seed (0, 1, 2), báo trung bình ± độ lệch chuẩn mẫu. B0a, B0b và B1 không có tham số ngẫu nhiên nên chạy một lần. Chỉ số theo P-04 mục 7.1–7.3:

- mức câu lệnh: P, R, F1, PR-AUC;
- F1 trên tập ứng viên, tức các câu lệnh có lời gọi ra ngoài;
- F1 mức hợp đồng.

<!-- AUTO:main -->
| Phương pháp | Số seed | P câu lệnh | R câu lệnh | F1 câu lệnh | PR-AUC câu lệnh | F1 tập ứng viên | F1 hợp đồng | run_id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SS-GNN | 3 | 0,4796 ± 0,0278 | 0,5621 ± 0,0589 | 0,5166 ± 0,0344 | 0,4611 ± 0,0380 | 0,5244 ± 0,0339 | 0,5164 ± 0,0328 | `tune-ssgnn-16-75f279ea`, `main-ssgnn-s1-5bb645af`, `main-ssgnn-s2-dcf884cd` |
| B2 (không Tree-LSTM) | 3 | 0,4496 ± 0,0349 | 0,5797 ± 0,0555 | 0,5040 ± 0,0066 | 0,4562 ± 0,0203 | 0,5073 ± 0,0062 | 0,5061 ± 0,0345 | `tune-b2-22-c0d5c451`, `main-b2-s1-5c195957`, `main-b2-s2-69b354c2` |
| B3 (không học trên đồ thị) | 3 | 0,3866 ± 0,0160 | 0,4868 ± 0,0520 | 0,4296 ± 0,0139 | 0,3666 ± 0,0157 | 0,4494 ± 0,0173 | 0,4429 ± 0,0175 | `tune-b3-04-26a0cd62`, `main-b3-s1-87b61acb`, `main-b3-s2-6600f745` |
| B0a (mọi lời gọi) | 1 | 0,1088 | 1,0000 | 0,1963 | — | 0,1963 | 0,1679 | `b0a-data-v1` |
| B0b (gọi rồi ghi trạng thái) | 1 | 0,1265 | 0,2859 | 0,1754 | — | 0,1754 | 0,1578 | `b0b-data-v1` |
| B1 (Slither) | 1 | 0,0722 | 0,2391 | 0,1109 | — | 0,1736 | 0,1614 | `slither-test` |
<!-- /AUTO:main -->

![F1 mức câu lệnh trên test](../../results/figures/f1-statement.svg)

**Nhận xét:** SS-GNN có F1 câu lệnh trung bình cao nhất (0,5166 ± 0,0344), trên B2 (0,5040 ± 0,0066) và B3 (0,4296 ± 0,0139). Thứ tự này giữ nguyên ở PR-AUC (0,4611; 0,4562; 0,3666), F1 tập ứng viên (0,5244; 0,5073; 0,4494) và F1 hợp đồng (0,5164; 0,5061; 0,4429). Khoảng cách SS-GNN − B2 nhỏ hơn độ dao động giữa các seed của SS-GNN: F1 test là 0,4890 ở `tune-ssgnn-16-75f279ea`, 0,5552 ở `main-ssgnn-s1-5bb645af` và 0,5055 ở `main-ssgnn-s2-dcf884cd`. Ba phương pháp học đều cao hơn nhiều so với luật và Slither: B0a 0,1963 (`b0a-data-v1`), B0b 0,1754 (`b0b-data-v1`), B1 0,1109 (`slither-test`); B0b chính xác hơn B0a (P 0,1265 so với 0,1088) nhưng chỉ tìm được 0,2859 số nhãn 1. B1 có F1 tập ứng viên 0,1736, cao hơn F1 câu lệnh 0,1109, tức một phần cảnh báo của Slither rơi vào câu lệnh không có lời gọi ra ngoài.

## 4. Khoảng bootstrap của hiệu F1 (P-04 mục 7.4)

Cách tính hiệu F1 mức câu lệnh giữa SS-GNN và mỗi phương pháp X:

- lấy mẫu lại theo hợp đồng trên test, có ghép cặp, 1.000 lần cho mỗi seed, với seed bootstrap 0;
- gộp 3 × 1.000 giá trị rồi lấy phân vị 2,5% và 97,5% làm khoảng 95%;
- với B0 và B1, mọi seed của SS-GNN dùng cùng một bộ dự đoán của X;
- so với B1 chỉ trên các tệp Slither chạy được.

Hiệu được gọi là "rõ" khi khoảng 95% không chứa 0. Đây là khoảng bootstrap, không phải kiểm định thống kê chính thức.

<!-- AUTO:bootstrap -->
| So sánh | Hiệu F1 trung bình (A − B) | Khoảng 95% | Rõ? | Số giá trị gộp |
| --- | --- | --- | --- | --- |
| SS-GNN − B2 (không Tree-LSTM) | 0,0122 | [-0,0581; 0,0827] | không | 3000 |
| SS-GNN − B3 (không học trên đồ thị) | 0,0863 | [0,0079; 0,1620] | có | 3000 |
| SS-GNN − B0a (mọi lời gọi) | 0,3177 | [0,2434; 0,3940] | có | 3000 |
| SS-GNN − B0b (gọi rồi ghi trạng thái) | 0,3389 | [0,2488; 0,4254] | có | 3000 |
| SS-GNN − B1 (Slither) | 0,4028 | [0,3163; 0,4900] | có | 3000 |
<!-- /AUTO:bootstrap -->

![Khoảng bootstrap của hiệu F1](../../results/figures/bootstrap.svg)

**Nhận xét:** Kết luận theo luật đã chốt trước khi chạy (`report/04-mo-hinh-thuc-nghiem.md`, mục 4.4), đọc từ bảng trên:

- **Q1, Tree-LSTM (SS-GNN − B2):** hiệu 0,0122, khoảng [-0,0581; 0,0827] chứa 0, nên **chưa thấy khác biệt rõ**. Kết quả này không ủng hộ nhận định rằng Tree-LSTM giúp ích.
- **Q2, ngữ cảnh đồ thị (SS-GNN − B3):** hiệu 0,0863, khoảng [0,0079; 0,1620] nằm hẳn trên 0: **có**, dù cận dưới rất sát 0.
- **Q3, luật:** hiệu với B0a là 0,3177 [0,2434; 0,3940], với B0b là 0,3389 [0,2488; 0,4254]: **có**.
- **Q4, Slither (chỉ trên tệp Slither chạy được):** hiệu 0,4028 [0,3163; 0,4900]: **có**. Slither đo một điều khác nhãn SBP (báo cáo phần 3, mục 3.8), nên đây không phải phép so trên cùng một mục tiêu.

## 5. Phân tích theo nhóm (E4-break)

SS-GNN được đặt cạnh B0a, phương pháp báo mọi lời gọi ra ngoài, trên hai cách chia nhóm:

- F1 mức câu lệnh theo từng loại lời gọi (`call_kind`);
- tỷ lệ cảnh báo nhầm trên nút nhãn 0, chia theo nguồn của mẫu neutral (`neutral_source`). Nhóm `stripped` là các hàm đã gỡ khóa, nhóm `unguarded_in_sbp_contract` là hàm không khóa trong hợp đồng có khóa, nhóm `contract_without_sbp` là hợp đồng không có khóa nào.

<!-- AUTO:break -->
**F1 mức câu lệnh theo `call_kind`** (số nút nhãn 1 / nhãn 0 trong ngoặc)

| `call_kind` | SS-GNN | B0a (mọi lời gọi) |
| --- | --- | --- |
| `delegatecall` (1 / 16) | 0,1333 ± 0,2309 | 0,1111 |
| `external-call` (381 / 3679) | 0,4756 ± 0,0419 | 0,1716 |
| `low-level-call` (0 / 40) | — | — |
| `low-level-call-value` (38 / 159) | 0,6236 ± 0,0634 | 0,3234 |
| `send` (0 / 266) | — | — |
| `transfer` (47 / 1325) | 0,2113 ± 0,0148 | 0,0662 |
| `wrapper` (250 / 386) | 0,6398 ± 0,0301 | 0,5643 |

**Tỷ lệ cảnh báo nhầm trên nút nhãn 0 theo `neutral_source`** (FP / số nút nhãn 0)

| Nguồn | SS-GNN | B0a (mọi lời gọi) |
| --- | --- | --- |
| `contract_without_sbp` (82784 nút) | 0,0037 ± 0,0005 | 0,0638 |
| `stripped` (3735 nút) | 0,0015 ± 0,0006 | 0,0000 |
| `unguarded_in_sbp_contract` (8796 nút) | 0,0146 ± 0,0028 | 0,0670 |
<!-- /AUTO:break -->

**Nhận xét:** Theo `call_kind`, SS-GNN tốt nhất ở `wrapper` (0,6398 ± 0,0301, 250 nút nhãn 1) và `low-level-call-value` (0,6236 ± 0,0634), kém nhất ở `transfer` (0,2113 ± 0,0148, chỉ 47 nút nhãn 1 trên 1.372 nút). `delegatecall` chỉ có 1 nút nhãn 1 nên F1 0,1333 ± 0,2309 không đọc được; `send` và `low-level-call` không có nút nhãn 1 nào trên test. SS-GNN cao hơn B0a ở mọi loại lời gọi có nhãn 1, nhưng ở `wrapper` khoảng cách nhỏ nhất (0,6398 so với 0,5643), vì ở đó chỉ cần thấy lời gọi là đã đúng hơn một phần ba. Theo nguồn neutral, nhóm khó nhất với SS-GNN là `unguarded_in_sbp_contract`: tỷ lệ cảnh báo nhầm 0,0146 ± 0,0028, gần bốn lần nhóm `contract_without_sbp` (0,0037 ± 0,0005); đây là hàm không khóa nằm cạnh hàm có khóa trong cùng hợp đồng. Ở nhóm `stripped`, B0a không báo nhầm nút nào (0,0000) vì mọi lời gọi trong hàm đã gỡ khóa đều mang nhãn 1, còn SS-GNN có 0,0015 ± 0,0006, tức đôi khi báo cả câu lệnh không có lời gọi trong các hàm này.

## 6. Ảnh hưởng của nhiễu nhãn (E5-audit)

Tập con là 150 câu lệnh của test đã được chấm tay ở D-07 và D-09: 75 câu lệnh nhãn 1 và 75 câu lệnh nhãn 0 có lời gọi ra ngoài. Người chấm là hai tác tử AI chấm độc lập, cộng một tác tử AI phân xử (báo cáo D-07). Trên tập con này, P/R/F1 được tính theo nhãn chấm tay và đặt cạnh P/R/F1 theo nhãn tự động của **cùng tập con**. Nhãn chấm tay chỉ dùng để báo cáo, không dùng để chỉnh mô hình hay ngưỡng (P-04 mục 5.2, ý 5).

<!-- AUTO:audit -->
| Phương pháp | Số nút | P (tự động) | R (tự động) | F1 (tự động) | P (chấm tay) | R (chấm tay) | F1 (chấm tay) | F1 chấm tay − tự động |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SS-GNN | 150 | 0,8175 ± 0,0419 | 0,5067 ± 0,0874 | 0,6239 ± 0,0775 | 0,0437 ± 0,0058 | 0,5000 ± 0,0000 | 0,0803 ± 0,0099 | -0,5437 ± 0,0869 |
| B2 (không Tree-LSTM) | 150 | 0,8786 ± 0,0442 | 0,5733 ± 0,0706 | 0,6921 ± 0,0570 | 0,0413 ± 0,0056 | 0,5000 ± 0,0000 | 0,0762 ± 0,0095 | -0,6158 ± 0,0649 |
| B3 (không học trên đồ thị) | 150 | 0,8777 ± 0,0077 | 0,4800 ± 0,0353 | 0,6202 ± 0,0311 | 0,0489 ± 0,0031 | 0,5000 ± 0,0000 | 0,0891 ± 0,0051 | -0,5311 ± 0,0362 |
| B0a (mọi lời gọi) | 150 | 0,5000 | 1,0000 | 0,6667 | 0,0267 | 1,0000 | 0,0519 | -0,6147 |
| B0b (gọi rồi ghi trạng thái) | 150 | 0,5000 | 0,1600 | 0,2424 | 0,1250 | 0,7500 | 0,2143 | -0,0281 |
| B1 (Slither) | 150 | 0,4737 | 0,1200 | 0,1915 | 0,1579 | 0,7500 | 0,2609 | 0,0694 |
<!-- /AUTO:audit -->

**Nhận xét:** Trên 150 câu lệnh của D-07, nhãn chấm tay chỉ có 4 câu lệnh nhãn 1, so với 75 theo nhãn tự động (`results/analysis.json`, mục `audit`, `support_pos`). Vì vậy F1 theo nhãn chấm tay của cả ba phương pháp học đều rất thấp: SS-GNN 0,0803 ± 0,0099 so với 0,6239 ± 0,0775 theo nhãn tự động (chênh −0,5437 ± 0,0869); B2 0,0762, B3 0,0891. Thứ tự đảo lại: theo nhãn chấm tay, B1 (0,2609) và B0b (0,2143) đứng đầu, có thể vì hai phương pháp này tìm mẫu "gọi ra ngoài rồi ghi trạng thái", gần với lỗ hổng gây hại được hơn là với chỗ đặt khóa. Với chỉ 4 nhãn 1, một câu lệnh đổi phía cũng làm F1 chấm tay đổi nhiều, nên số này chỉ cho thấy hướng: mô hình học tốt điều nhãn SBP đo (chỗ lập trình viên đặt khóa), không phải lỗ hổng đã được xác nhận. Người chấm của D-07 là tác tử AI, không phải chuyên gia (`docs/reports/label-audit.md`).

## 7. Tính lặp lại

<!-- AUTO:tolerance -->
Chạy lại cấu hình final của SS-GNN, seed 0, trên `cuda`: `tune-ssgnn-16-75f279ea` và `repeat-ssgnn-s0-75f279ea`. Trên validation, |ΔF1| = 0,018055, |Δđiểm| lớn nhất = 0,846851, best epoch 35 và 33.
<!-- /AUTO:tolerance -->

**Dung sai GPU đo bằng 5 lần chạy lặp (I-04, `results/tolerance-gpu.json`).** Chạy lại 5 lần cấu hình của `main-ssgnn-s1-5bb645af` (SS-GNN final, seed 1) trên cùng GPU, chỉ dùng validation. F1 val của 5 lần: 0,5964, 0,5923, 0,5982, 0,6134, 0,5855; registry ghi 0,5877. Độ lệch chuẩn s: P 0,0255, R 0,0156, F1 0,0103. Dung sai mỗi chỉ số là 3·√2·s, theo quy tắc chốt trước khi chạy (`docs/reproduce.md` mục 7): P 0,109, R 0,067, F1 0,044. Tái lập trên bản clone sạch: P lệch 0,0085, R lệch 0,0084, F1 lệch 0,0020, nên `trong_dung_sai`. F1 val của 5 lần nằm cả hai phía giá trị trong registry (0,5877): 4 lần cao hơn, 1 lần thấp hơn. Một lần chạy đơn lẻ trên GPU dao động cỡ này, nên các hiệu nhỏ hơn mức đó, như SS-GNN − B2 ở mục 3, không cho biết phương pháp nào hơn.

## 8. So sánh lớp GNN như RQ3 của bài báo (X-01, việc mở rộng)

Chỉ chạy sau khi E-04 xong (`.\run-full.ps1 -X01 -Grid reduced`). Bốn phương pháp `rq3-*` là B2 với lớp GNN phổ biến (GCN, GGNN, GAT, GATv2) thay cho attention theo loại câu lệnh; cùng đồ thị có nút ảo, cùng đầu phân loại, cùng lưới thu gọn, cùng cách chọn final và 3 seed như E-04. Mỗi (phương pháp, seed) chạy test một lần, ghi registry với `experiment` = `X1-main`.

- **B2 − rq3-\*** chỉ đổi lớp GNN, nên trả lời "attention theo loại câu lệnh có hơn GNN thường không" trên cùng biểu diễn.
- **SS-GNN − rq3-\*** đổi cả biểu diễn nút (Tree-LSTM, loại câu lệnh) lẫn lớp GNN, đúng kiểu so sánh của Table 7 trong bài báo (TL tr. 12). Hiệu ở đây không tách được phần nào do biểu diễn, phần nào do lớp GNN.

<!-- AUTO:x01-tune -->
Lưới: **reduced**.

| Phương pháp | Số cấu hình đã thử | F1 val tốt nhất | Run được chọn |
| --- | --- | --- | --- |
| RQ3 GCN | 6 | 0,5321 | `x01-tune-rq3-gcn-04-d0363df8` |
| RQ3 GGNN | 6 | 0,5278 | `x01-tune-rq3-ggnn-04-72c74dbf` |
| RQ3 GAT | 6 | 0,5409 | `x01-tune-rq3-gat-02-7056d17e` |
| RQ3 GATv2 | 6 | 0,5530 | `x01-tune-rq3-gatv2-02-06c81a4c` |
<!-- /AUTO:x01-tune -->

<!-- AUTO:x01-main -->
| Phương pháp | Số seed | P câu lệnh | R câu lệnh | F1 câu lệnh | PR-AUC câu lệnh | F1 tập ứng viên | F1 hợp đồng | run_id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SS-GNN | 3 | 0,4796 ± 0,0278 | 0,5621 ± 0,0589 | 0,5166 ± 0,0344 | 0,4611 ± 0,0380 | 0,5244 ± 0,0339 | 0,5164 ± 0,0328 | `tune-ssgnn-16-75f279ea`, `main-ssgnn-s1-5bb645af`, `main-ssgnn-s2-dcf884cd` |
| B2 (không Tree-LSTM) | 3 | 0,4496 ± 0,0349 | 0,5797 ± 0,0555 | 0,5040 ± 0,0066 | 0,4562 ± 0,0203 | 0,5073 ± 0,0062 | 0,5061 ± 0,0345 | `tune-b2-22-c0d5c451`, `main-b2-s1-5c195957`, `main-b2-s2-69b354c2` |
| RQ3 GCN | 3 | 0,4509 ± 0,0312 | 0,5579 ± 0,0078 | 0,4983 ± 0,0200 | 0,4633 ± 0,0271 | 0,5214 ± 0,0179 | 0,5294 ± 0,0266 | `x01-tune-rq3-gcn-04-d0363df8`, `x01-main-rq3-gcn-s1-07b28f29`, `x01-main-rq3-gcn-s2-1fa4f628` |
| RQ3 GGNN | 3 | 0,4812 ± 0,0372 | 0,5649 ± 0,0723 | 0,5165 ± 0,0201 | 0,4945 ± 0,0056 | 0,5399 ± 0,0275 | 0,5173 ± 0,0186 | `x01-tune-rq3-ggnn-04-72c74dbf`, `x01-main-rq3-ggnn-s1-f41a6083`, `x01-main-rq3-ggnn-s2-1fbaf0ff` |
| RQ3 GAT | 3 | 0,4985 ± 0,0101 | 0,5146 ± 0,0544 | 0,5052 ± 0,0211 | 0,4780 ± 0,0208 | 0,5241 ± 0,0298 | 0,4913 ± 0,0045 | `x01-tune-rq3-gat-02-7056d17e`, `x01-main-rq3-gat-s1-13ab52f8`, `x01-main-rq3-gat-s2-f62e0188` |
| RQ3 GATv2 | 3 | 0,4584 ± 0,0092 | 0,5188 ± 0,0406 | 0,4861 ± 0,0171 | 0,4585 ± 0,0221 | 0,5096 ± 0,0180 | 0,4950 ± 0,0148 | `x01-tune-rq3-gatv2-02-06c81a4c`, `x01-main-rq3-gatv2-s1-372237fd`, `x01-main-rq3-gatv2-s2-7bdfc6d2` |
<!-- /AUTO:x01-main -->

<!-- AUTO:x01-bootstrap -->
| So sánh | Hiệu F1 trung bình (A − B) | Khoảng 95% | Rõ? | Số giá trị gộp |
| --- | --- | --- | --- | --- |
| B2 (không Tree-LSTM) − RQ3 GCN | 0,0057 | [-0,0378; 0,0551] | không | 3000 |
| B2 (không Tree-LSTM) − RQ3 GGNN | -0,0128 | [-0,0666; 0,0439] | không | 3000 |
| B2 (không Tree-LSTM) − RQ3 GAT | -0,0013 | [-0,0452; 0,0509] | không | 3000 |
| B2 (không Tree-LSTM) − RQ3 GATv2 | 0,0177 | [-0,0273; 0,0666] | không | 3000 |
| SS-GNN − RQ3 GCN | 0,0179 | [-0,0603; 0,1106] | không | 3000 |
| SS-GNN − RQ3 GGNN | -0,0006 | [-0,0723; 0,1007] | không | 3000 |
| SS-GNN − RQ3 GAT | 0,0109 | [-0,0732; 0,1050] | không | 3000 |
| SS-GNN − RQ3 GATv2 | 0,0299 | [-0,0513; 0,1045] | không | 3000 |
<!-- /AUTO:x01-bootstrap -->

**Nhận xét:** cả tám phép so đều chưa thấy khác biệt rõ (khoảng 95% chứa 0). Hiệu F1 trung bình của B2 − rq3-\* từ −0,0128 tới 0,0177, của SS-GNN − rq3-\* từ −0,0006 tới 0,0299. GGNN có F1 ngang SS-GNN (0,5165 so với 0,5166) và PR-AUC cao nhất (0,4945). Mọi hiệu đều nhỏ hơn dung sai F1 của một lần chạy lại trên GPU (0,044). Bốn `rq3-*` dùng lưới reduced (6 cấu hình), SS-GNN và B2 dùng lưới full (24 cấu hình), nên chênh lệch về lưới nghiêng về SS-GNN và B2. Trên dữ liệu này, kết luận RQ3 của bài báo (mô hình hơn cả bốn GNN) chưa được tái hiện; bàn thêm ở báo cáo phần 4, mục 4.9.

## 9. Phân tích lỗi (E-05)

Mẫu lỗi được lấy cố định với seed 0: tối đa 30 cảnh báo nhầm (FP) và 30 bỏ sót (FN) của SS-GNN (seed 0), cùng số mẫu như vậy của B0b. Mỗi mẫu có span, đoạn mã, nhãn tự động, nhãn chấm tay (nếu mẫu thuộc tập D-07) và điểm. Vì đoạn mã là dữ liệu của tác giả, các mẫu nằm ở `runs/analysis/error-samples.jsonl`, không đưa lên Git. Phân loại nguyên nhân nằm ở `docs/reports/error-analysis.md`.

**Người phân loại.** Một tác tử AI (Claude Opus 5.5, mức suy luận cao nhất) phân loại 120 mẫu theo `docs/specs/error-analysis-protocol.md`, chia bốn lô chạy song song. Đây là đánh giá của một mô hình ngôn ngữ, không phải của chuyên gia, và không đo độ đồng thuận. 14/120 mục được đánh dấu không chắc.

**Phân bố nguyên nhân** (`error-analysis.md` mục 2):

- `thieu_ngu_canh` (thiếu ngữ cảnh ngoài hàm) chiếm 82/120 mục (68,3%), và là nguyên nhân chính của cả FP lẫn FN của SS-GNN: 25/30 FP, 24/30 FN.
  - Ở FP, câu lệnh trông như "gọi ra ngoài rồi ghi trạng thái". Điều làm nhãn 0 hợp lý lại nằm ngoài thân hàm: modifier phân quyền, bên được gọi là hằng hoặc hợp đồng của chính hệ thống, hay hàm gọi nó đã có khóa.
  - Ở FN, nhãn 1 đến từ khóa phòng xa ở modifier đã gỡ, và thân hàm không có gì phân biệt câu lệnh đó với câu lệnh cùng dạng mang nhãn 0.
- `nhieu_nhan` (nhiễu nhãn): 17/120 (14,2%), nhiều nhất ở FN của B0b (8/30) và SS-GNN (5/30). Đó là lời gọi vào hợp đồng của chính hệ thống, mang nhãn 1 chỉ vì nằm trong hàm có khóa.
- `loi_mo_hinh` (lỗi mô hình): 21/120 (17,5%), tập trung ở FP của B0b (17/30), phần lớn là `transfer` hay `send` chỉ chuyển 2300 gas mà luật không phân biệt. Theo loại lời gọi, 12/18 mẫu `transfer` là `loi_mo_hinh` (`error-analysis.md` mục 3). SS-GNN chỉ có 4/60 mục loại này (3 FP, 1 FN).
- Không mục nào là `loi_anh_xa` hay `cau_truc`.

**Đối chiếu D-07** (`error-analysis.md` mục 4): 8 mẫu nằm trong 150 câu lệnh đã chấm tay.

- 6 mẫu D-07 chấm `khong_khai_thac` (khóa phòng xa) đều được xếp `thieu_ngu_canh`.
- Mẫu D-07 chấm `khong_lien_quan` (E038) được xếp `nhieu_nhan`.
- Mẫu `dung` ở tầng neutral (E014) được xếp `thieu_ngu_canh`.

Cách xếp khớp mục 3.1 của giao thức.

**Chỉ số trên tập con đã kiểm tra tay** báo riêng ở `error-analysis.md` mục 5 (cùng số với mục 6 ở trên): F1 của SS-GNN theo nhãn tay là 0,080 ± 0,010, so với 0,624 ± 0,078 theo nhãn tự động.

**Ý nghĩa.**

- Phần lớn lỗi của SS-GNN không sửa được bằng cách học tốt hơn trên đồ thị một hàm, vì thông tin quyết định không có trong đồ thị.
- Hướng cải thiện là đưa modifier, hàm gọi hoặc loại hợp đồng được gọi vào biểu diễn (phần 3, mục 3.7; khác biệt K4 với bài báo).
- Lỗi của B0b thì phần lớn nằm ngay trong thân hàm.
- 11/30 FN của SS-GNN có điểm từ 0,9595 đến 0,9720, chỉ dưới τ = 0,9741 một chút (`results/analysis/error-causes.csv`, cột `score`).

**Sửa lỗi khi lập phiếu.** Hai mục E001 và E038 nằm trong tệp xuống dòng bằng CR CR LF. Ở hai mục này, đoạn mã trên phiếu lệch dòng so với span, vì bước cắt đoạn mã tách cả CR đứng riêng.

- Đã sửa `sbpvd.eval.analysis` để đếm dòng theo LF như span, và thêm một test.
- Đã sinh lại đoạn mã của hai mục từ siêu dữ liệu đồ thị (không chạy mô hình, không đánh giá lại).
- Đã giao lại E001 cho tác tử phân loại. 118 mục khác không đổi đoạn mã.

## 10. Hạn chế

- Nhãn sinh tự động từ khóa chống reentrancy mà nhà phát triển đã đặt (SBP), không phải từ lỗ hổng đã được xác nhận. Đợt chấm tay ở D-07 cho thấy nhiều câu lệnh nhãn 1 là khóa đặt để phòng xa (`docs/reports/label-audit.md`), nên chỉ số nên đọc là khả năng "tìm lại chỗ nhà phát triển đã khóa".
- Mô hình chỉ thấy thân hàm. Modifier như `nonReentrant` không có trong đồ thị (P-03 mục 1).
- Nếu dùng lưới thu gọn (`--grid reduced`), dòng "Lưới" ở mục 1 ghi rõ điều đó.
- Trên GPU, phép scatter có thể không tất định. Mục 7 ghi dung sai đo được.
- Mô hình theo bài báo nhưng không giống hệt: không có cạnh luồng dữ liệu (def-use) vì graph-v1 đã chuẩn hóa tên biến; embedding học từ đầu thay cho InferCode; loại câu lệnh suy từ graph-v1. Danh sách đầy đủ ở P-04 mục 3.1 và `docs/evidence-log.md`.

## 11. Chạy lại

Xem `docs/reproduce.md`. Lệnh chính, chạy từ gốc repo:

```powershell
.\run-full.ps1 -Grid full
```

## 12. Baseline SmartCheck như RQ2 của bài báo (X-08, việc mở rộng)

Bài báo dùng SmartCheck và Slither làm baseline của RQ2 (TL tr. 9). SmartCheck không có luật reentrancy, nên X-08 dùng luật gần nhất, chốt trước khi chạy (`docs/specs/smartcheck-protocol.md` mục 3–4):

- **B4:** `SOLIDITY_UNCHECKED_CALL`, bản chính dựng từ commit `7b02010` (tệp luật sha256 `e22b7418…`);
- **B4e:** thêm `SOLIDITY_CALL_WITHOUT_DATA` và `SOLIDITY_SEND`, chỉ báo cáo phụ;
- **B4-npm, B4e-npm:** cùng tập luật với gói npm 2.0.1 (bộ luật SmartBugs dùng), chỉ để xem kết quả có phụ thuộc phiên bản không.

Nút câu lệnh được báo khi có cảnh báo của tập luật ở đúng tệp chứa hàm, trên một dòng thuộc span của nút. Tệp SmartCheck chạy lỗi bị loại khỏi phép so, như B1. Mỗi phương pháp chạy test một lần (`X8-main`, `X8-sens`). Hàng SS-GNN là dự đoán test của E4-main chấm lại trên cùng tập con, không phải lần chạy test mới.

<!-- AUTO:x08-main -->
Tập con: **13137** đồ thị test có tệp chứa hàm SmartCheck (bản chính) chạy được. Hàng SS-GNN là dự đoán test của E4-main chấm lại trên đúng tập con này (không phải lần chạy test mới). B4-npm, B4e-npm tính trên tập con của bản npm, có thể khác.

| Phương pháp | Số seed | P câu lệnh | R câu lệnh | F1 câu lệnh | PR-AUC câu lệnh | F1 tập ứng viên | F1 hợp đồng | run_id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SS-GNN | 3 | 0,4796 ± 0,0278 | 0,5621 ± 0,0589 | 0,5166 ± 0,0344 | 0,4611 ± 0,0380 | 0,5244 ± 0,0339 | 0,5164 ± 0,0328 | `tune-ssgnn-16-75f279ea`, `main-ssgnn-s1-5bb645af`, `main-ssgnn-s2-dcf884cd` |
| B4 (SmartCheck, UNCHECKED_CALL) | 1 | 0,0682 | 0,0042 | 0,0079 | — | 0,0079 | 0,0197 | `smartcheck-test-b4` |
| B4e (SmartCheck, 3 luật) | 1 | 0,0370 | 0,0084 | 0,0137 | — | 0,0138 | 0,0219 | `smartcheck-test-b4e` |
| B4 (SmartCheck npm 2.0.1) | 1 | 0,0299 | 0,0282 | 0,0290 | — | 0,0339 | 0,0270 | `smartcheck-npm-test-b4` |
| B4e (SmartCheck npm 2.0.1) | 1 | 0,0113 | 0,0282 | 0,0161 | — | 0,0183 | 0,0143 | `smartcheck-npm-test-b4e` |
<!-- /AUTO:x08-main -->

<!-- AUTO:x08-bootstrap -->
| So sánh | Hiệu F1 trung bình (A − B) | Khoảng 95% | Rõ? | Số giá trị gộp |
| --- | --- | --- | --- | --- |
| SS-GNN − B4 (SmartCheck, UNCHECKED_CALL) | 0,5061 | [0,4219; 0,5945] | có | 3000 |
| SS-GNN − B4e (SmartCheck, 3 luật) | 0,5003 | [0,4166; 0,5872] | có | 3000 |
<!-- /AUTO:x08-bootstrap -->

**Theo `call_kind`** (bản chính):

<!-- AUTO:x08-callkind -->
| `call_kind` | Nhãn 1 / nhãn 0 | B4: P / R / F1 | B4e: P / R / F1 |
| --- | --- | --- | --- |
| `delegatecall` | 1 / 16 | 0,5000 / 1,0000 / 0,6667 | 0,5000 / 1,0000 / 0,6667 |
| `external-call` | 381 / 3679 | 1,0000 / 0,0026 / 0,0052 | 1,0000 / 0,0026 / 0,0052 |
| `low-level-call` | 0 / 40 | 0,0000 / — / — | 0,0000 / — / — |
| `low-level-call-value` | 38 / 159 | 0,2000 / 0,0263 / 0,0465 | 0,0755 / 0,1053 / 0,0879 |
| `send` | 0 / 266 | 0,0000 / — / — | 0,0000 / — / — |
| `transfer` | 47 / 1325 | — / 0,0000 / 0,0000 | — / 0,0000 / 0,0000 |
| `wrapper` | 250 / 386 | — / 0,0000 / 0,0000 | — / 0,0000 / 0,0000 |
<!-- /AUTO:x08-callkind -->

**Tỷ lệ chạy được theo phiên bản solc:**

<!-- AUTO:x08-coverage -->
| Phiên bản solc | Đồ thị test | Chạy được (bản chính) | Tệp chứa hàm | Tệp chạy được (bản chính) | Đồ thị chạy được (npm 2.0.1) |
| --- | --- | --- | --- | --- | --- |
| 0.4 | 8823 | 8823 (100,0%) | 1664 | 1664 (100,0%) | 8823 (100,0%) |
| 0.5 | 1134 | 1134 (100,0%) | 207 | 207 (100,0%) | 238 (21,0%) |
| 0.6 | 771 | 771 (100,0%) | 104 | 104 (100,0%) | 78 (10,1%) |
| 0.7 | 441 | 441 (100,0%) | 97 | 97 (100,0%) | 38 (8,6%) |
| 0.8 | 1968 | 1968 (100,0%) | 389 | 389 (100,0%) | 133 (6,8%) |
<!-- /AUTO:x08-coverage -->

**Nhận xét:** bộ luật SmartCheck gần nhất (`SOLIDITY_UNCHECKED_CALL`) không bắt được nhãn reentrancy theo SBP: F1 mức câu lệnh của B4 là 0,0079, của B4e là 0,0137, trong khi SS-GNN đạt 0,5166 ± 0,0344 trên cùng tập con. Cả hai hiệu SS-GNN − B4 và SS-GNN − B4e đều rõ (khoảng 95% nằm hẳn trên 0).

- Kết quả này đúng như dự đoán trước khi chạy. Ba luật chỉ khớp lời gọi cấp thấp, tức 39/717 nút nhãn 1 của test (đặc tả mục 3). Bảng theo `call_kind` cho thấy đúng điều đó: B4 không báo nút `transfer` hay `wrapper` nào, và chỉ bắt 1/38 nút `low-level-call-value`; B4e bắt 4/38.
- Luật đo một điều khác nhãn: `SOLIDITY_UNCHECKED_CALL` là SWC-104 (không kiểm tra giá trị trả về), không xét thứ tự "gọi ra ngoài rồi ghi trạng thái". Vì vậy không nên đọc kết quả là "SmartCheck kém về reentrancy", mà là luật thay thế không đo được nhãn này. Cùng lưu ý đã ghi cho B1 ở mục 4.
- Bản chính chạy được 2.461/2.461 tệp ở mọi phiên bản solc. Bản `7b02010` không in lỗi cú pháp của ANTLR và luôn thoát với mã 0, nên "chạy được" ở đây chỉ nghĩa là không quá thời gian, không lỗi Java; cây cú pháp của tệp solc ≥ 0.6 có thể không đầy đủ mà không được báo (README của SmartCheck tự nhận điều này). Bản npm 2.0.1 báo lỗi cú pháp ở phần lớn tệp từ 0.5 trở lên, nên B4-npm và B4e-npm chủ yếu tính trên tệp solc 0.4.
- Không so với số SmartCheck của bài báo: cấu hình của tác giả chưa rõ (CXM-08), và dữ liệu, nhãn khác (K9).

## 13. Cạnh phụ thuộc dữ liệu (X-05, việc mở rộng)

Bài báo dựng đồ thị có cả cạnh luồng điều khiển lẫn cạnh phụ thuộc dữ liệu (TLT-04). SS-GNN của nhóm đến E-04 chỉ có cạnh luồng điều khiển. X-05 thêm cạnh def-use giữa các câu lệnh trong một hàm (reaching definitions, `docs/specs/def-use-spec.md`) để trả lời: thêm cạnh này có làm F1 mức câu lệnh tốt hơn không.

- **Dữ liệu:** `splits-v2` (`graph-v2`) gồm đúng các đồ thị và cách chia của `data-v1`, thêm trường `data_edges`; khóa `configs/data-v1-du.lock.json`. Từ vựng dựng lại trùng từ vựng của E-04 (`446bb26ce9143dc0`). Train có 482.266 cạnh dữ liệu đưa vào mô hình (D', các cặp chưa có trong CFG), bên cạnh 990.264 cạnh CFG (`results/x05/check.json`).
- **Mô hình:** `ssgnn-du` là SS-GNN với D' thêm vào tập láng giềng; công thức và mọi siêu tham số khác giữ nguyên (đặc tả mục 8.1).
- **Thí nghiệm:** X5-tune trên lưới full 24 cấu hình, như SS-GNN của E-04; X5-main 3 seed, mỗi seed chạy test một lần qua khóa test. So với SS-GNN của E4-main trên cùng `graph_id`.
- **Luật kết luận chốt trước (đặc tả mục 8.3):** "cạnh def-use giúp" khi khoảng bootstrap 95% của hiệu F1 câu lệnh nằm hẳn trên 0 **và** hiệu dương ở cả 3 seed; "làm giảm" khi điều ngược lại đúng cho cả hai điều kiện; các trường hợp khác là "chưa thấy khác biệt rõ".

<!-- AUTO:x05-main -->
| Phương pháp | Số seed | P câu lệnh | R câu lệnh | F1 câu lệnh | PR-AUC câu lệnh | F1 tập ứng viên | F1 hợp đồng | run_id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SS-GNN | 3 | 0,4796 ± 0,0278 | 0,5621 ± 0,0589 | 0,5166 ± 0,0344 | 0,4611 ± 0,0380 | 0,5244 ± 0,0339 | 0,5164 ± 0,0328 | `tune-ssgnn-16-75f279ea`, `main-ssgnn-s1-5bb645af`, `main-ssgnn-s2-dcf884cd` |
| SS-GNN + cạnh def-use | 3 | 0,4990 ± 0,0372 | 0,5509 ± 0,0174 | 0,5235 ± 0,0282 | 0,4774 ± 0,0440 | 0,5302 ± 0,0253 | 0,5281 ± 0,0364 | `x05-tune-ssgnn-du-16-0546ff6b`, `x05-main-ssgnn-du-s1-a36c1761`, `x05-main-ssgnn-du-s2-202edd06` |
<!-- /AUTO:x05-main -->

<!-- AUTO:x05-bootstrap -->
| So sánh | Hiệu F1 trung bình (A − B) | Khoảng 95% | Rõ? | Số giá trị gộp |
| --- | --- | --- | --- | --- |
| SS-GNN + cạnh def-use − SS-GNN | 0,0069 | [-0,0327; 0,0541] | không | 3000 |
<!-- /AUTO:x05-bootstrap -->

**Kết luận theo luật:**

<!-- AUTO:x05-verdict -->
| Seed | 0 | 1 | 2 |
| --- | --- | --- | --- |
| Hiệu F1 câu lệnh (ssgnn-du − SS-GNN) | 0,0306 | -0,0018 | -0,0081 |

Khoảng bootstrap 95% (gộp 3 seed): [-0,0327; 0,0541], trung bình 0,0069.

**Kết luận theo luật chốt trước: chưa thấy khác biệt rõ.** «Cạnh def-use giúp» khi (a) khoảng bootstrap 95% của hiệu F1 câu lệnh (ssgnn-du − SS-GNN) nằm hẳn trên 0 và (b) hiệu dương ở cả 3 seed; «làm giảm» khi điều ngược lại đúng cho cả (a) và (b); còn lại: «chưa thấy khác biệt rõ» (def-use-spec.md mục 8.3, chốt trước khi chạy).
<!-- /AUTO:x05-verdict -->

**Tách theo nhóm đồ thị** (D' rỗng và D' khác rỗng):

<!-- AUTO:x05-groups -->
Chỉ mô tả, không dùng để kết luận. 5959/13137 đồ thị test có ít nhất một cạnh D'.

| Nhóm đồ thị | seed 0 | seed 1 | seed 2 |
| --- | --- | --- | --- |
| D' khác rỗng | 0,0320 | 0,0083 | -0,0049 |
| D' rỗng | 0,0234 | -0,0451 | -0,0335 |
<!-- /AUTO:x05-groups -->

**Chọn cấu hình:**

<!-- AUTO:x05-tune -->
Lưới: **full**.

| Phương pháp | Số cấu hình đã thử | F1 val tốt nhất | Run được chọn |
| --- | --- | --- | --- |
| SS-GNN + cạnh def-use | 24 | 0,6204 | `x05-tune-ssgnn-du-16-0546ff6b` |
<!-- /AUTO:x05-tune -->

**Nhận xét:** thêm cạnh def-use chưa làm F1 mức câu lệnh khác rõ so với SS-GNN. Hiệu trung bình là +0,0069, khoảng 95% [−0,0327; 0,0541] chứa 0; hiệu dương ở seed 0 (+0,0306) nhưng âm ở seed 1 (−0,0018) và seed 2 (−0,0081). Theo luật chốt trước, kết luận là "chưa thấy khác biệt rõ".

- Phép so khá sạch: tune chọn đúng điểm lưới 16, cũng là cấu hình final của SS-GNN ở E-04, nên hai mô hình chỉ khác nhau ở khóa `data_edges`. Trên validation, seed 0 hơn 0,025 F1 (0,6204 so với 0,5953), nhưng chênh lệch này không lặp lại ở seed 1, 2 và trên test.
- Độ lệch chuẩn giữa các seed (0,0344 với SS-GNN, 0,0282 với `ssgnn-du`) lớn gấp nhiều lần hiệu trung bình; mục 7 cũng cho thấy chạy lại đúng một cấu hình đã lệch 0,018 F1 trên validation.
- Phân tích phụ, chỉ để mô tả: precision tăng ở cả 3 seed (+0,016, +0,031, +0,012), còn recall giảm ở seed 1, 2 (−0,043, −0,038); PR-AUC tăng ở seed 0, 1 và giảm nhẹ ở seed 2 (`results/x05/compare.json`).
- Tách theo nhóm đồ thị: trên đồ thị có cạnh D', hiệu theo seed là +0,032, +0,008, −0,005. Trên đồ thị không có D', nơi hai mô hình nhận cùng một đồ thị, hiệu vẫn dao động từ +0,023 tới −0,045. Phần chênh lệch quan sát được vì thế chủ yếu đến từ trọng số học khác nhau, chưa tách được tác động riêng của cạnh mới.
- Giả thuyết cho kết quả này, chưa kiểm: 54,6% đồ thị test không có cạnh D' nào; thứ tự "gọi ra ngoài rồi ghi trạng thái" đã có sẵn trong cạnh CFG; và lệnh ghi sau lời gọi chỉ có cạnh def-use khi còn lệnh đọc biến đó phía sau (đặc tả mục 5).
- Không so với số của bài báo (K9).

## 14. Lỗ hổng thứ hai: tràn số nguyên với SBP SafeMath (X-04, việc mở rộng)

Bài báo xét 7 loại lỗ hổng; đến E-04 nhóm chỉ xét reentrancy. X-04 thêm tràn số nguyên ở mã solc < 0.8, theo cùng ý tưởng SBP: lời gọi `add`, `sub`, `mul` của thư viện kiểu SafeMath (nhận theo hành vi) được gỡ thành phép `+`, `-`, `*` trần, và câu lệnh chứa phép đã gỡ mang nhãn 1 (luật L2, `docs/specs/overflow-label-spec.md`). Mô hình nhị phân riêng, dữ liệu riêng; không gộp bảng với reentrancy.

- **Dữ liệu:** `data-io-v1` gồm 96.909 hàm sau lọc trùng (train 77.783, val 9.366, test 9.760), 657.915 câu lệnh, trong đó 37.758 câu lệnh nhãn 1 (5,7%). Hợp đồng đã có trong `data-v1` giữ đúng tập cũ (`docs/reports/split-io-report.md`). Nhãn 1 nghĩa là "người viết đã bảo vệ phép tính này", không phải lỗi đã xác nhận.
- **Mô hình:** io-ssgnn, io-b2, io-b3, cùng cấu hình với SS-GNN, B2, B3; lưới thu gọn, 3 seed. B0-io là luật báo mọi câu lệnh có `+`, `-` hoặc `*`.
- **Chỉ số:** như reentrancy; tập ứng viên là các câu lệnh có phép số học. Hiệu được gọi là "rõ" khi khoảng bootstrap 95% không chứa 0. Bảng tách theo phép thay cho bảng theo `call_kind`.

<!-- AUTO:x04-main -->
| Phương pháp | Số seed | P câu lệnh | R câu lệnh | F1 câu lệnh | PR-AUC câu lệnh | F1 tập ứng viên | F1 hợp đồng | run_id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SS-GNN (tràn số) | 3 | 0,8400 ± 0,0177 | 0,8983 ± 0,0164 | 0,8680 ± 0,0030 | 0,9403 ± 0,0023 | 0,8680 ± 0,0030 | 0,8465 ± 0,0053 | `x04-tune-io-ssgnn-02-159ddf96`, `x04-main-io-ssgnn-s1-afd7a215`, `x04-main-io-ssgnn-s2-00b06096` |
| B2 (tràn số) | 3 | 0,8476 ± 0,0108 | 0,8463 ± 0,0044 | 0,8469 ± 0,0065 | 0,9144 ± 0,0074 | 0,8471 ± 0,0065 | 0,8184 ± 0,0096 | `x04-tune-io-b2-02-3aaca457`, `x04-main-io-b2-s1-6b29dc43`, `x04-main-io-b2-s2-db96bfcc` |
| B3 (tràn số) | 3 | 0,7933 ± 0,0135 | 0,8528 ± 0,0222 | 0,8217 ± 0,0041 | 0,9049 ± 0,0007 | 0,8217 ± 0,0041 | 0,8224 ± 0,0050 | `x04-tune-io-b3-00-7b56ec70`, `x04-main-io-b3-s1-d279651c`, `x04-main-io-b3-s2-09af8fcd` |
| B0-io (mọi phép số học) | 1 | 0,3275 | 1,0000 | 0,4934 | — | 0,4934 | 0,5169 | `b0io-data-io-v1` |
<!-- /AUTO:x04-main -->

<!-- AUTO:x04-bootstrap -->
| So sánh | Hiệu F1 trung bình (A − B) | Khoảng 95% | Rõ? | Số giá trị gộp |
| --- | --- | --- | --- | --- |
| SS-GNN (tràn số) − B0-io (mọi phép số học) | 0,3751 | [0,3458; 0,4065] | có | 3000 |
| SS-GNN (tràn số) − B2 (tràn số) | 0,0212 | [0,0082; 0,0354] | có | 3000 |
| SS-GNN (tràn số) − B3 (tràn số) | 0,0464 | [0,0330; 0,0604] | có | 3000 |
<!-- /AUTO:x04-bootstrap -->

**Theo phép số học:**

<!-- AUTO:x04-arith -->
F1 mức câu lệnh trên nút ứng viên có phép đó (số nút nhãn 1 / nhãn 0 trong ngoặc). Một câu lệnh có nhiều phép được tính ở mọi phép nó có.

| Phép | SS-GNN (tràn số) | B2 (tràn số) | B3 (tràn số) | B0-io (mọi phép số học) |
| --- | --- | --- | --- | --- |
| `+` (1754 / 4830) | 0,8656 ± 0,0023 | 0,8444 ± 0,0044 | 0,8246 ± 0,0047 | 0,4207 |
| `-` (1367 / 2142) | 0,8696 ± 0,0018 | 0,8528 ± 0,0063 | 0,8187 ± 0,0072 | 0,5607 |
| `*` (1079 / 1492) | 0,8581 ± 0,0077 | 0,8250 ± 0,0124 | 0,8208 ± 0,0034 | 0,5912 |
<!-- /AUTO:x04-arith -->

**Cảnh báo nhầm theo nguồn của mẫu nhãn 0:**

<!-- AUTO:x04-neutral -->
Tỷ lệ cảnh báo nhầm trên nút nhãn 0 (FP / số nút nhãn 0) theo `neutral_source` của mẫu; `stripped` là các câu lệnh khác trong hàm đã gỡ R2.

| Nguồn | SS-GNN (tràn số) | B2 (tràn số) | B3 (tràn số) | B0-io (mọi phép số học) |
| --- | --- | --- | --- | --- |
| `contract_without_safemath` (36899 nút) | 0,0100 ± 0,0015 | 0,0087 ± 0,0008 | 0,0167 ± 0,0017 | 0,1562 |
| `stripped` (11778 nút) | 0,0160 ± 0,0014 | 0,0143 ± 0,0009 | 0,0090 ± 0,0009 | 0,0678 |
| `unguarded_in_safemath_contract` (12461 nút) | 0,0064 ± 0,0022 | 0,0063 ± 0,0008 | 0,0085 ± 0,0013 | 0,0870 |
<!-- /AUTO:x04-neutral -->

**Dấu vết học tắt** (đo trên train và validation trước khi huấn luyện, đặc tả mục 10):

<!-- AUTO:x04-shortcuts -->
| Dấu vết | Train: nhãn 1 | Train: ứng viên nhãn 0 | Val: nhãn 1 | Val: ứng viên nhãn 0 |
| --- | --- | --- | --- | --- |
| Có ngoặc `( … )` | 20,2% | 13,4% | 18,4% | 13,1% |
| Có ép kiểu `T(…)` | 5,7% | 6,7% | 6,8% | 6,7% |
| Dạng `x = x op y` | 50,5% | 4,2% | 53,1% | 3,0% |

Luật «câu lệnh dạng `x = x op y` thì nhãn 1» trên tập ứng viên của validation (3555 nút nhãn 1, 8448 nút nhãn 0): P 0,8807, R 0,5314, F1 0,6628. Luật «x = x op y» đạt F1 0.6628 < 0.9 trên tập ứng viên của validation: dạng câu lệnh một mình chưa suy ra được nhãn.
<!-- /AUTO:x04-shortcuts -->

**Chọn cấu hình:**

<!-- AUTO:x04-tune -->
Lưới: **reduced** (lưới thu gọn của P-04 mục 6.1).

| Phương pháp | Số cấu hình đã thử | F1 val tốt nhất | Run được chọn |
| --- | --- | --- | --- |
| SS-GNN (tràn số) | 6 | 0,8837 | `x04-tune-io-ssgnn-02-159ddf96` |
| B2 (tràn số) | 6 | 0,8773 | `x04-tune-io-b2-02-3aaca457` |
| B3 (tràn số) | 2 | 0,8320 | `x04-tune-io-b3-00-7b56ec70` |
<!-- /AUTO:x04-tune -->

**Nhận xét:** SS-GNN cho tràn số đạt F1 mức câu lệnh 0,8680 ± 0,0030, trên B2 (0,8469 ± 0,0065), B3 (0,8217 ± 0,0041) và B0-io (0,4934). Cả ba hiệu đều rõ: SS-GNN − B0-io 0,3751 [0,3458; 0,4065], SS-GNN − B2 0,0212 [0,0082; 0,0354], SS-GNN − B3 0,0464 [0,0330; 0,0604].

- B0-io có recall 1 theo cách dựng, precision 0,3275: trong test chỉ một phần ba câu lệnh có phép số học mang nhãn 1 (3.723 trên 11.368 nút ứng viên). Mô hình giữ recall 0,90 mà nâng precision lên 0,84, tức là phân biệt được phép đã được bảo vệ với phép không được bảo vệ, chứ không chỉ nhận ra có phép số học.
- F1 tập ứng viên bằng F1 câu lệnh tới bốn chữ số ở SS-GNN và B3 (B2 lệch 0,0002): mô hình gần như không cảnh báo câu lệnh không có phép số học.
- Với reentrancy, hiệu SS-GNN − B2 (vai trò của Tree-LSTM) chưa rõ (mục 4); với tràn số thì rõ. Hiệu SS-GNN − B3 (ngữ cảnh đồ thị) rõ ở cả hai loại lỗ hổng. Độ lệch giữa các seed nhỏ hơn reentrancy khoảng mười lần (0,0030 so với 0,0344), một phần vì test có nhiều nút nhãn 1 hơn (3.723 so với 717).
- Kết quả đều nhau giữa ba phép: F1 của SS-GNN là 0,8656 với `+`, 0,8696 với `-`, 0,8581 với `*`. Tỷ lệ cảnh báo nhầm trên nút nhãn 0 thấp ở cả ba nguồn mẫu (0,64% tới 1,60% với SS-GNN, so với 6,8% tới 15,6% của B0-io). Nhóm `unguarded_in_safemath_contract` (phép thô trong hợp đồng có dùng SafeMath, cùng phong cách mã) có tỷ lệ thấp nhất, nên chưa thấy dấu hiệu mô hình học theo phong cách hợp đồng.
- **Cần đọc kèm dấu vết của phép gỡ.** Dạng `x = x op y` có ở 50,5% nút nhãn 1 của train nhưng chỉ 4,2% nút ứng viên nhãn 0, vì `x = x.add(y)` gỡ thành `x = x + y`, còn mã viết tay thường dùng `x += y`. Riêng luật "dạng `x = x op y` thì nhãn 1" đạt F1 0,6628 trên tập ứng viên của validation (P 0,8807, R 0,5314), dưới ngưỡng 0,9 đã chốt ở đặc tả mục 10, nên theo luật chốt trước chưa phải ghi "nhãn suy được từ dạng câu lệnh". Mô hình hơn luật này nhiều, nhưng chưa đo được mô hình dựa vào dấu vết đó bao nhiêu.
- **Kiểm tra nhãn trên 100 câu lệnh của test** (`docs/reports/label-audit-io.md`, `results/x04/audit.json`; người chấm là tác tử AI như D-07, không phải người; hai lượt đồng thuận 92%, kappa 0,864). Ở tầng nhãn 1, chỉ 18/50 câu lệnh (36%, khoảng Wilson [24,1%; 49,9%]) được chấm là có thể tràn khi bỏ SafeMath; 20/50 không tràn được vì giá trị đã bị giới hạn, 12/50 không rõ. Ở tầng ứng viên nhãn 0, 32/50 (64%) đã được giới hạn trước, nhưng 13/50 (26%) có thể tràn. Nhãn L2 vì thế đo đúng điều đặc tả nói: chỗ người viết đặt bảo vệ, không phải chỗ phép tính thật sự nguy hiểm. Điều này giống kết luận về nhãn reentrancy ở mục 6. Chưa tính lại chỉ số của mô hình theo nhãn này như E5-audit ở mục 6: đặc tả X-04 mục 11 không có bước đó, và chỉ số trên test chỉ được tính trong `run_full`.
- Không so với số IO của bài báo (K9): khác dữ liệu, khác luật nhãn, khác phạm vi phiên bản solc.

## 15. Gộp ba mô hình SS-GNN (X-09, việc mở rộng)

Ba mô hình SS-GNN của E-04 chỉ khác nhau ở seed, nhưng F1 trên test lệch nhau khoảng 0,03. X-09 gộp dự đoán có sẵn của ba mô hình này, không huấn luyện thêm, để trả lời: chỉ báo câu lệnh mà đa số mô hình cùng báo thì F1 mức câu lệnh có tốt hơn một mô hình đơn không.

- **Luật (chốt trước khi chạy test, `docs/specs/ensemble-protocol.md`):** câu lệnh bị báo khi ít nhất 2 trong 3 mô hình báo, mỗi mô hình giữ ngưỡng τ đã chọn trên validation ở E-04. Luật được chọn khi chỉ xem validation; không khớp thêm ngưỡng nào ở mức câu lệnh.
- **So sánh bổ sung:** tập test đã dùng ở các thí nghiệm trước, nên kết quả này không thay số chính ở mục 2.
- **Luật kết luận chốt trước:** "gộp giúp" khi khoảng bootstrap 95% của hiệu F1 câu lệnh nằm hẳn trên 0 **và** hiệu dương so với cả 3 seed; "gộp làm giảm" khi điều ngược lại đúng; còn lại là "chưa thấy khác biệt rõ".

<!-- AUTO:x09-main -->
| Phương pháp | Số seed | P câu lệnh | R câu lệnh | F1 câu lệnh | PR-AUC câu lệnh | F1 tập ứng viên | F1 hợp đồng | run_id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SS-GNN | 3 | 0,4796 ± 0,0278 | 0,5621 ± 0,0589 | 0,5166 ± 0,0344 | 0,4611 ± 0,0380 | 0,5244 ± 0,0339 | 0,5164 ± 0,0328 | `tune-ssgnn-16-75f279ea`, `main-ssgnn-s1-5bb645af`, `main-ssgnn-s2-dcf884cd` |
| Gộp 3 SS-GNN (đa số 2/3) | 1 | 0,5183 | 0,5718 | 0,5438 | 0,4994 | 0,5500 | 0,5478 | `x09-ssgnn-ens-29b91490` |
<!-- /AUTO:x09-main -->

<!-- AUTO:x09-bootstrap -->
| So sánh | Hiệu F1 trung bình (A − B) | Khoảng 95% | Rõ? | Số giá trị gộp |
| --- | --- | --- | --- | --- |
| Gộp 3 SS-GNN (đa số 2/3) − SS-GNN | 0,0271 | [-0,0422; 0,0763] | không | 3000 |
<!-- /AUTO:x09-bootstrap -->

**Kết luận theo luật:**

<!-- AUTO:x09-verdict -->
| So với seed | 0 | 1 | 2 |
| --- | --- | --- | --- |
| Hiệu F1 câu lệnh (gộp − đơn) | 0,0547 | -0,0114 | 0,0382 |

**Kết luận theo luật chốt trước: chưa thấy khác biệt rõ.** «Gộp giúp» khi (a) khoảng bootstrap 95% của hiệu F1 câu lệnh (bộ gộp − SS-GNN đơn) nằm hẳn trên 0 và (b) hiệu dương so với cả 3 seed; «gộp làm giảm» khi điều ngược lại đúng cho cả (a) và (b); còn lại: «chưa thấy khác biệt rõ» (ensemble-protocol.md mục 6, chốt trước khi chạy).
<!-- /AUTO:x09-verdict -->

**Số cảnh báo của từng mô hình** (chỉ mô tả; số trên val lạc quan vì τ chọn trên chính tập này):

<!-- AUTO:x09-counts -->
| Tập | Mô hình | Cảnh báo | Đúng | Nhầm | Bỏ sót | Precision | Recall | F1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| val | SS-GNN seed 0 | 826 | 459 | 367 | 257 | 0,5557 | 0,6411 | 0,5953 |
| val | SS-GNN seed 1 | 921 | 481 | 440 | 235 | 0,5223 | 0,6718 | 0,5877 |
| val | SS-GNN seed 2 | 1122 | 524 | 598 | 192 | 0,4670 | 0,7318 | 0,5702 |
| val | Gộp 2/3 | 903 | 512 | 391 | 204 | 0,5670 | 0,7151 | 0,6325 |
| test | SS-GNN seed 0 | 743 | 357 | 386 | 360 | 0,4805 | 0,4979 | 0,4890 |
| test | SS-GNN seed 1 | 868 | 440 | 428 | 277 | 0,5069 | 0,6137 | 0,5552 |
| test | SS-GNN seed 2 | 913 | 412 | 501 | 305 | 0,4513 | 0,5746 | 0,5055 |
| test | Gộp 2/3 | 791 | 410 | 381 | 307 | 0,5183 | 0,5718 | 0,5438 |
<!-- /AUTO:x09-counts -->

**Nhận xét:** gộp ba mô hình chưa cho F1 mức câu lệnh khác rõ so với một mô hình đơn. Hiệu trung bình là +0,0271, khoảng 95% [−0,0422; 0,0763] chứa 0. Bộ gộp hơn seed 0 (+0,0547) và seed 2 (+0,0382) nhưng kém seed 1 (−0,0114), nên không đạt cả hai điều kiện của luật chốt trước.

- Precision của bộ gộp (0,5183) cao hơn cả ba mô hình đơn (0,4805; 0,5069; 0,4513), và số cảnh báo nhầm (381) ít nhất. Recall (0,5718) nằm giữa. Phần này chỉ mô tả, chưa kiểm định riêng.
- So với mô hình đang dùng cho demo (seed 0): thêm 53 cảnh báo đúng (410 so với 357), bớt 5 cảnh báo nhầm (381 so với 386).
- Vẫn còn 381/791 cảnh báo (48%) là nhầm theo nhãn SBP. Gộp chỉ giảm phần sai do ngẫu nhiên khi huấn luyện; nó không thêm thông tin ngoài thân hàm, nơi E-05 thấy phần lớn lỗi.
- Trên validation bộ gộp hơn cả ba mô hình (F1 0,6325 so với cao nhất 0,5953), nhưng lợi thế này không lặp lại trọn vẹn trên test. τ của các thành viên và luật gộp đều chọn trên validation, nên số đó lạc quan.
- Validation cũng không chỉ đúng mô hình đơn tốt nhất: seed 0 cao nhất trên validation (0,5953) lại thấp nhất trên test (0,4890).
- Chỉ có một bộ gộp, nên không đo được độ lệch của nó khi đổi seed.
- Không so với số của bài báo (K9).
