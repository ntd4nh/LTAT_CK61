# Thống kê gán nhãn và tập mẫu (D-05)

Sinh bằng `python -m sbpvd.data.label batch`. Luật nhãn L1 và các ca bị loại theo đặc tả P-02 mục 5–8. Một mẫu = một hàm trong một biến thể (`sample-v1`).

## 1. Mẫu theo nguồn và loại

| Nguồn | Mẫu | stripped | trong đó R1a | trong đó R1b | original_unguarded | Nhãn 1 | Hàm bị loại |
| --- | --- | --- | --- | --- | --- | --- | --- |
| sbp_dataset | 342208 | 8544 | 8541 | 3 | 333664 | 15958 | 26800 |
| smartbugs_wild | 758864 | 606 | 555 | 51 | 758258 | 849 | 27836 |
| **Tổng** | 1101072 | 9150 | 9096 | 54 | 1091922 | 16807 | 54636 |

## 2. Neutral theo `neutral_source`

| `neutral_source` | Mẫu | Có ≥1 câu lệnh gọi ra ngoài |
| --- | --- | --- |
| `contract_without_sbp` | 938033 | 115263 |
| `unguarded_in_sbp_contract` | 153889 | 13547 |

## 3. Nhãn 1 theo `call_kind`

| `call_kind` | Nhãn 1 (stripped) | Mọi câu lệnh có lời gọi (mọi mẫu) |
| --- | --- | --- |
| `delegatecall` | 38 | 588 |
| `external-call` | 7670 | 123907 |
| `low-level-call` | 74 | 4687 |
| `low-level-call-value` | 900 | 4880 |
| `send` | 42 | 5946 |
| `transfer` | 833 | 35636 |
| `wrapper` | 7250 | 21404 |

Số nhãn 1 trong một mẫu stripped: 1: 5541, 2: 1916, 3: 716, 4: 405, 5: 282, 6: 91, 7: 91, 8: 29, 9: 20, 10: 34, 11: 12, 12: 1, 13: 3, 14: 3, 15: 1, 16: 4, 17: 1.

## 4. Hàm bị loại theo lý do (P-02 mục 8)

| `excluded_reason` | Loại SBP | Số hàm |
| --- | --- | --- |
| `empty_body` | — | 34702 |
| `reachable_from_guarded` | — | 11909 |
| `no_external_call` | R1a | 6424 |
| `assembly_external_call` | — | 1295 |
| `sbp_helper` | — | 188 |
| `duplicate_sample_id` | — | 41 |
| `empty_body` | R1a | 40 |
| `assembly_external_call` | R1a | 14 |
| `no_external_call` | R1b | 10 |
| `too_many_nodes` | — | 9 |
| `assembly_external_call` | R1b | 2 |
| `function_named_constructor` | — | 2 |

Đơn vị biên dịch: 53435; đơn vị lỗi: 0; thời gian: 739.7 giây.

## 5. Kiểm tra lại (`python -m sbpvd.data.label check`)

- `call_one_node`: 197048
- `positive_one_node`: 16807
- `samples`: 1101072
- `validator_issues:sbp_dataset.jsonl`: 0
- `validator_issues:smartbugs_wild.jsonl`: 0
