# Giao thức phân tích lỗi (E-05)

> Đặc tả cho E-05. Viết trước khi có kết quả huấn luyện, để việc phân loại nguyên nhân không bị điều chỉnh theo kết quả [ĐX]. Công cụ: `python -m sbpvd.eval.error_analysis` (`sheet`, `check`, `report`).

## 1. Mẫu

- **Nguồn:** bước 9 của `run_full` ghi `runs/analysis/error-samples.jsonl` trên **test** của `data-v1`, với run final đã chốt trong registry:
  - SS-GNN, seed 0;
  - B0b, baseline luật tốt hơn trên val (E-02).
- **Không dùng B0a:** B0a đánh dấu mọi câu lệnh có lời gọi ra ngoài, nên không có FN (recall 1,000 trên val). FP của B0a chính là mọi câu lệnh nhãn 0 có lời gọi.
- **Cỡ mẫu:** tối đa 30 FP (cảnh báo nhầm: dự đoán 1, nhãn 0) và 30 FN (bỏ sót: dự đoán 0, nhãn 1) cho mỗi phương pháp, tức tối đa 120 mẫu [ĐX, theo đề xuất của kế hoạch].
  - Cách lấy: sắp theo (`graph_id`, `node_id`), rồi lấy ngẫu nhiên không hoàn lại với seed `"0:<phương pháp>:<FP|FN>"` (`sbpvd.eval.analysis.error_samples`).
- **Thông tin mỗi mẫu:**
  - vị trí (`span`), đoạn mã câu lệnh và mã của cả hàm;
  - loại lời gọi (`call_kind`), nguồn neutral (`neutral_source`);
  - nhãn tự động; nhãn kiểm tra tay và mã kết quả của D-07 nếu câu lệnh nằm trong 150 câu đã kiểm tra;
  - điểm và ngưỡng τ.

Mẫu lấy trên test chỉ dùng để mô tả lỗi; không dùng để chọn ngưỡng, siêu tham số hay sửa mô hình.

## 2. Phiếu phân loại

`python -m sbpvd.eval.error_analysis sheet` sinh hai tệp:

| Tệp | Nội dung | Lên Git |
| --- | --- | --- |
| `results/analysis/error-causes.csv` | Mỗi mẫu một dòng: mã mục `E001…`, phương pháp, FP/FN, run, `graph_id`, `node_id`, nguồn dữ liệu, `call_kind`, `neutral_source`, nhãn tự động, nhãn tay, mã D-07, điểm, ngưỡng; các cột để điền: `cause`, `khong_chac`, `minh_hoa`, `ghi_chu`, `nguoi_phan_loai` | Có (không chứa mã nguồn) |
| `runs/analysis/error-cards.md` | Phiếu đọc: mỗi mục kèm đoạn mã câu lệnh và mã của cả hàm | **Không** (có mã của `sbp_dataset`) |

Người phân loại chỉ điền 5 cột cuối của tệp CSV.

## 3. Mã nguyên nhân

Mỗi mẫu nhận **đúng một** mã. Xét theo thứ tự dưới đây và chọn mã **đầu tiên** thỏa.

| Thứ tự | Mã | Tên | Chọn khi |
| --- | --- | --- | --- |
| 1 | `loi_anh_xa` | Lỗi ánh xạ | Đoạn mã của mục không phải câu lệnh được dự đoán: span lệch, sai tệp, đoạn mã rỗng dù mẫu là dữ liệu thật, hoặc nút ứng với câu lệnh khác |
| 2 | `nhieu_nhan` | Nhiễu nhãn | Nhãn tự động sai so với điều nó muốn đo (mục 3.1). Khi đó dự đoán của mô hình có thể đúng |
| 3 | `cau_truc` | Cấu trúc không hỗ trợ | Câu lệnh hoặc hàm có cấu trúc mà đồ thị P-03 biểu diễn kém hoặc bỏ qua, và chính chỗ đó mang thông tin cần cho quyết định: inline assembly, `try`/`catch`, nút bị cắt (`truncated`), hàm bị cắt bớt vì quá dài, lời gọi viết qua biến kiểu hàm |
| 4 | `thieu_ngu_canh` | Thiếu ngữ cảnh ngoài hàm | Thông tin quyết định nằm ngoài thân hàm (mục 3.2) |
| 5 | `loi_mo_hinh` | Lỗi mô hình | Còn lại: trong thân hàm có dấu hiệu đủ để quyết định đúng theo nghĩa của nhãn, nhưng mô hình (hoặc luật B0b) vẫn sai. Ghi dấu hiệu đó vào `ghi_chu` |

### 3.1. Khi nào nhãn tự động là nhiễu

Nhãn tự động theo luật L1 (P-02 mục 6) đo chỗ lập trình viên đặt khóa chống gọi lại. Nhãn là nhiễu khi:

- **FP, tức nhãn 0 mà đáng ra là 1**, có ba trường hợp:
  - hàm thật ra có khóa chống gọi lại mà D-03 không nhận (ví dụ khóa dạng bộ đếm nằm trong `if`/`else` của hàm trợ giúp, như mục A042 của D-07; khóa trong modifier có tên lạ nhưng có mẫu khóa);
  - cùng hàm đó ở hợp đồng khác mang nhãn 1 (cụm xung đột nhãn của D-06);
  - câu lệnh đủ ba điều của `dung` ở tầng dương trong giao thức kiểm tra nhãn (`audit-protocol.md` mục 3), tức reentrancy gây hại được.
- **FN, tức nhãn 1 mà đáng ra là 0:** lời gọi thuộc `khong_lien_quan` theo `audit-protocol.md` mục 3, ví dụ getter thiếu `view` trong interface cũ, hoặc lời gọi vào chính hệ thống của hợp đồng mà không dẫn tới mã do người khác viết. Câu lệnh mang nhãn 1 chỉ vì nằm trong hàm có khóa, không vì bản thân nó.
- **Không phải nhiễu:** FN trên lời gọi `khong_khai_thac`, tức khóa phòng xa. Nhãn 1 vẫn đúng theo nghĩa của nó, vì lập trình viên đã khóa. Mẫu này thường thuộc `thieu_ngu_canh`.
- Nếu mẫu đã có mã D-07 (`audit_category`), dùng mã đó làm căn cứ:
  - `nghi_lo_hong` ứng với nhiễu FP;
  - `khong_lien_quan` ứng với nhiễu FN.
  - Muốn chọn khác D-07 thì ghi lý do.

### 3.2. Khi nào là thiếu ngữ cảnh ngoài hàm

Đồ thị chỉ chứa thân một hàm, không chứa modifier (P-03 mục 1). Chọn `thieu_ngu_canh` khi điều quyết định nhãn nằm ở:

- khóa ở modifier của chính hàm, mà mô hình không thấy: điển hình là FN trên khóa phòng xa;
- hàm gọi nó, hoặc hàm nội bộ mà nó gọi;
- trạng thái mà hàm khác của hợp đồng dùng;
- loại hoặc hành vi của hợp đồng được gọi (token có hook hay không, địa chỉ cố định hay do người dùng truyền vào).

Dấu hiệu nhận biết: trong thân hàm, không có gì phân biệt câu lệnh này với các câu lệnh cùng dạng mang nhãn ngược lại.

### 3.3. Cột phụ

- `khong_chac` = `x` khi không đủ thông tin để chắc chắn, ví dụ thiếu mã của hợp đồng được gọi.
- `minh_hoa` = `x` cho tối đa **4** mục nên dùng làm ca minh họa trong báo cáo. Ưu tiên mục từ SmartBugs-wild (`source` = `smartbugs_wild`), vì mã của `sbp_dataset` không được chép vào báo cáo. Nên có ít nhất một FP và một FN của SS-GNN.
- `ghi_chu`: **bắt buộc**, tối đa 2 câu, nêu căn cứ và dẫn số dòng.
- `nguoi_phan_loai`: ai phân loại. Nếu là tác tử AI thì ghi rõ, ví dụ `AI (Claude Opus 5.5)`.

## 4. Quy trình

1. `python -m sbpvd.eval.error_analysis sheet`: sinh phiếu. Lệnh từ chối ghi đè phiếu đã điền, trừ khi có `--force`.
2. Người phân loại đọc `runs/analysis/error-cards.md` theo Phụ lục A và điền `results/analysis/error-causes.csv`.
   - Một người phân loại [ĐX]: kế hoạch không yêu cầu đo độ đồng thuận cho E-05.
   - Người phân loại không xem kết quả tổng hợp trước khi điền xong.
3. `python -m sbpvd.eval.error_analysis check`: báo 0 lỗi. Lệnh kiểm tra:
   - mã hợp lệ;
   - không ô `cause`, `ghi_chu`, `nguoi_phan_loai` nào trống;
   - tối đa 4 mục `minh_hoa`;
   - đúng tập mục của `error-samples.jsonl`.
4. `python -m sbpvd.eval.error_analysis report`: sinh `docs/reports/error-analysis.md`. Báo cáo gồm:
   - bảng tổng hợp theo nguyên nhân;
   - đối chiếu với D-07;
   - chỉ số trên tập con đã kiểm tra tay, đọc từ `results/analysis.json`;
   - ca minh họa.

## 5. Ràng buộc

- Không chép mã của `sbp_dataset` vào báo cáo: ca minh họa từ nguồn này chỉ ghi vị trí.
- Phân loại không thay đổi nhãn của `data-v1` hay kết quả trong registry.
- Báo cáo ghi rõ người phân loại là ai. Nếu là tác tử AI thì nói rõ đó là đánh giá của một mô hình ngôn ngữ, không phải của chuyên gia.

## Phụ lục A. Hướng dẫn giao cho người phân loại

> Bạn phân loại nguyên nhân lỗi của một mô hình phát hiện reentrancy ở mức câu lệnh trong hợp đồng Solidity. Mỗi mục trong `runs/analysis/error-cards.md` là một câu lệnh mô hình (SS-GNN) hoặc luật (B0b) đoán sai: FP là đoán có nhưng nhãn là 0, FN là đoán không nhưng nhãn là 1. Nhãn tự động lấy từ chỗ lập trình viên đặt khóa chống gọi lại: trong hàm có khóa, mọi câu lệnh có lời gọi ra ngoài mang nhãn 1; mọi câu lệnh của hàm không khóa mang nhãn 0. Mô hình chỉ thấy thân hàm, không thấy modifier.
>
> Với mỗi mục, đọc mã của cả hàm, rồi chọn đúng một mã theo thứ tự của mục 3 trong `docs/specs/error-analysis-protocol.md`: `loi_anh_xa`, `nhieu_nhan`, `cau_truc`, `thieu_ngu_canh`, `loi_mo_hinh`. Chọn mã đầu tiên thỏa. Ghi căn cứ vào `ghi_chu` (tối đa 2 câu, dẫn số dòng), đánh `khong_chac` khi thiếu thông tin, và đánh `minh_hoa` cho tối đa 4 mục rõ nhất. Chỉ sửa 5 cột cuối của `results/analysis/error-causes.csv`. Không đọc kết quả tổng hợp, không sửa tệp nào khác.

## Phụ lục B. Ví dụ phân loại (fixture và mẫu đã công bố, không thuộc tập test)

| Tình huống | Mã | Căn cứ |
| --- | --- | --- |
| FN: `vault.refund(msg.sender);` trong `claimRefund` có `nonReentrant` (ví dụ ở phần 2 của báo cáo); `RefundVault.refund` xóa số dư trước khi `transfer` | `thieu_ngu_canh` | Nhãn 1 đúng theo nghĩa của nó (có khóa). Trong thân hàm không có gì cho biết có khóa |
| FN: `uint b = token.balanceOf(this);` mang nhãn 1, interface 0.4.x thiếu `constant` | `nhieu_nhan` | Lời gọi chỉ đọc: `khong_lien_quan` theo `audit-protocol.md` |
| FP: F12 `release`, `token.transfer(to, amount);` rồi mới `deposits[to] = 0;`, hàm không khóa | `nhieu_nhan`, `khong_chac` | Đủ ba điều của reentrancy gây hại được nếu token có hook; không biết token thật là loại nào |
| FP: lời gọi trong hàm có khóa viết bằng inline assembly (`sstore` trên biến khóa) | `nhieu_nhan` | Hàm thật ra có khóa, nhưng D-03 không nhận khóa assembly (P-02 mục 3.2, `assembly_lock`) |
| FP của B0b: `msg.sender.transfer(x);` rồi ghi trạng thái, hàm không khóa | `loi_mo_hinh` | Câu lệnh `transfer` hiếm khi nằm trong hàm có khóa: chỉ 3,31% mang nhãn 1 (`data-stats.md` mục 2), vì nó chỉ cho 2300 gas. Luật B0b bỏ qua loại lời gọi, dù dấu hiệu này nằm ngay trong thân hàm |
