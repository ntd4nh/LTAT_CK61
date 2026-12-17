| Dấu vết | Train: nhãn 1 | Train: ứng viên nhãn 0 | Val: nhãn 1 | Val: ứng viên nhãn 0 |
| --- | --- | --- | --- | --- |
| Có ngoặc `( … )` | 20,2% | 13,4% | 18,4% | 13,1% |
| Có ép kiểu `T(…)` | 5,7% | 6,7% | 6,8% | 6,7% |
| Dạng `x = x op y` | 50,5% | 4,2% | 53,1% | 3,0% |

Luật «câu lệnh dạng `x = x op y` thì nhãn 1» trên tập ứng viên của validation (3555 nút nhãn 1, 8448 nút nhãn 0): P 0,8807, R 0,5314, F1 0,6628. Luật «x = x op y» đạt F1 0.6628 < 0.9 trên tập ứng viên của validation: dạng câu lệnh một mình chưa suy ra được nhãn.
