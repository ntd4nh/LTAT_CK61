Tập con: **13137** đồ thị test có tệp chứa hàm SmartCheck (bản chính) chạy được. Hàng SS-GNN là dự đoán test của E4-main chấm lại trên đúng tập con này (không phải lần chạy test mới). B4-npm, B4e-npm tính trên tập con của bản npm, có thể khác.

| Phương pháp | Số seed | P câu lệnh | R câu lệnh | F1 câu lệnh | PR-AUC câu lệnh | F1 tập ứng viên | F1 hợp đồng | run_id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SS-GNN | 3 | 0,4796 ± 0,0278 | 0,5621 ± 0,0589 | 0,5166 ± 0,0344 | 0,4611 ± 0,0380 | 0,5244 ± 0,0339 | 0,5164 ± 0,0328 | `tune-ssgnn-16-75f279ea`, `main-ssgnn-s1-5bb645af`, `main-ssgnn-s2-dcf884cd` |
| B4 (SmartCheck, UNCHECKED_CALL) | 1 | 0,0682 | 0,0042 | 0,0079 | — | 0,0079 | 0,0197 | `smartcheck-test-b4` |
| B4e (SmartCheck, 3 luật) | 1 | 0,0370 | 0,0084 | 0,0137 | — | 0,0138 | 0,0219 | `smartcheck-test-b4e` |
| B4 (SmartCheck npm 2.0.1) | 1 | 0,0299 | 0,0282 | 0,0290 | — | 0,0339 | 0,0270 | `smartcheck-npm-test-b4` |
| B4e (SmartCheck npm 2.0.1) | 1 | 0,0113 | 0,0282 | 0,0161 | — | 0,0183 | 0,0143 | `smartcheck-npm-test-b4e` |
