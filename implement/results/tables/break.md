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
