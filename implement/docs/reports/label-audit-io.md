# Kiểm tra nhãn tràn số (X-04)

Sinh bởi `python -m sbpvd.data.audit_io report`. Không sửa tay. Quy trình: `docs/specs/audit-protocol.md` mục 8; câu hỏi chấm: phép trần ở câu lệnh có thể tràn khi không có SafeMath không.

**Người chấm là tác tử AI, không phải người.** Đọc mọi con số dưới đây là kết quả chấm của mô hình ngôn ngữ theo cùng một giao thức; chúng không thay được kiểm tra của chuyên gia.

- Mẫu: 50 câu lệnh mỗi tầng từ `test.jsonl` (sha256 `7221a2f529de7679…`), seed 20261217; tổng thể: duong 3723, ung_vien 7645.
- Người chấm: AI-1 (Claude Opus 5.5), AI-2 (Claude Opus 5.5); phân xử: AI-3 (Claude Opus 5.5).
- Lượt 1 khóa bằng sha256 `613aa757d34629cb…` trước khi đọc lượt 2.
- Đồng thuận giữa hai lượt: 92,0% (8 mục bất đồng, đã phân xử); Cohen's kappa (4 mã): 0,864.

| Tầng | n | `co_the_tran` | `da_kiem_tra_truoc` | `khong_ro` | `loi_anh_xa` |
| --- | --- | --- | --- | --- | --- |
| `duong` | 50 | 18 (36,0%; [24,1%; 49,9%]) | 20 (40,0%; [27,6%; 53,8%]) | 12 (24,0%; [14,3%; 37,4%]) | 0 (0,0%; [0,0%; 7,1%]) |
| `ung_vien` | 50 | 13 (26,0%; [15,9%; 39,6%]) | 32 (64,0%; [50,1%; 75,9%]) | 5 (10,0%; [4,3%; 21,4%]) | 0 (0,0%; [0,0%; 7,1%]) |

Nhãn tự động hợp lý khi kết quả là `co_the_tran` (tầng `duong`) hoặc `da_kiem_tra_truoc` (tầng `ung_vien`). Khoảng trong ngoặc vuông là khoảng Wilson 95%.
