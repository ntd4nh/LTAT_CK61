Tỷ lệ cảnh báo nhầm trên nút nhãn 0 (FP / số nút nhãn 0) theo `neutral_source` của mẫu; `stripped` là các câu lệnh khác trong hàm đã gỡ R2.

| Nguồn | SS-GNN (tràn số) | B2 (tràn số) | B3 (tràn số) | B0-io (mọi phép số học) |
| --- | --- | --- | --- | --- |
| `contract_without_safemath` (36899 nút) | 0,0100 ± 0,0015 | 0,0087 ± 0,0008 | 0,0167 ± 0,0017 | 0,1562 |
| `stripped` (11778 nút) | 0,0160 ± 0,0014 | 0,0143 ± 0,0009 | 0,0090 ± 0,0009 | 0,0678 |
| `unguarded_in_safemath_contract` (12461 nút) | 0,0064 ± 0,0022 | 0,0063 ± 0,0008 | 0,0085 ± 0,0013 | 0,0870 |
