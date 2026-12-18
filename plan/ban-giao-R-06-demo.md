# Bàn giao — Đợt làm trang demo R-06

Tài liệu này ghi lại hiện trạng để tiếp tục. **Toàn bộ thay đổi làm ở nhánh
`task/R-06-nhat-ky-mo-hinh`, đã gộp vào `main` ngày 18/12.** R-06 vẫn 🟩: còn video demo và PDF slide.

## 1. Mục tiêu đợt này

Làm lại trang `/demo` (phần Danh trình bày) cho dễ hiểu và trung thực hơn:
đổi tình huống mẫu, thêm nút minh họa, thêm một tình huống "có gọi ra ngoài
nhưng an toàn", bỏ footer, và viết lại toàn bộ thoại / kịch bản / số liệu cho
khớp. Không thêm điểm/ngưỡng/số liệu lên trang `/demo` (giữ ràng buộc cũ).

## 2. Năm tình huống của trang demo (sau khi sửa)

| # | Mã | Tệp / hàm | Kết quả mô hình | Ý nghĩa |
| --- | --- | --- | --- | --- |
| 1 | `loi` | HeoDat.sol / rutTien | báo dòng 13 (0,994) | két, gửi tiền trước gạch sổ → LỖI |
| 2 | `antoan` | HeoDat.sol / chuyenSo | không báo | chỉ chuyển số dư nội bộ, không gọi ra ngoài → an toàn |
| 3 | `khaosat` | KhaoSat.sol / traLoi | báo dòng 17 (0,987) | khảo sát có thưởng, trả thưởng trước đánh dấu → LỖI (khác ngữ cảnh két) |
| 4 | `diemdanh` | LopHoc.sol / diemDanh | không báo (dòng 18 = 0,590) | CÓ gọi ra ngoài (ghi sổ) nhưng không gửi tiền → an toàn; chứng minh không phải if-else |
| 5 | `rieng` | Mã của bạn (dán) | — | khi demo dán Honeypot (Solidity by Example), báo dòng 41 (0,991) |

Checkpoint: `tune-ssgnn-16-75f279ea`, ngưỡng τ = 0,9741. Mọi số trên đã kiểm
bằng checkpoint thật (ổn định qua nhiều lần chạy).

## 3. Đã làm trong đợt này

- **Đổi tình huống 3** từ "Két giữ token" → **"Khảo sát có thưởng"** (Danh muốn
  khác nội dung két sắt).
- **Thêm tình huống 4 "Điểm danh lớp học"**: có lời gọi ra ngoài thật
  (`so.ghiNhan`, dòng 18) nhưng không gửi tiền, mô hình không báo. "Mã của bạn"
  dời thành tình huống 5.
- **Nút "Vá lỗi"** chỉ ở tình huống 1: bấm đổi sang bản vá CEI (gạch sổ trước
  lời gọi). Mô hình VẪN báo bản đã vá (0,995) — cố ý, để minh họa giới hạn. Tải
  lại trang thì về bản lỗi (bản vá chỉ nằm trong bộ nhớ trình duyệt).
- **Bỏ footer** (dòng phím tắt và dòng "Mô hình SS-GNN... CPU") khỏi trang động
  và bản tĩnh.
- **Nhật ký mô hình** in ra cửa sổ máy chủ mỗi lần bấm Kiểm tra (đã có từ trước,
  giữ nguyên): cho thấy điểm liên tục + hai luật B0a/B0b, để chứng minh không
  phải if-else.

## 4. File đã đổi

Mã + test (sửa):
- `src/sbpvd/demo/showcase.py` — EXAMPLES: khaosat, diemdanh, trường `fix` ở loi
- `src/sbpvd/demo/webapp.py`, `pipeline.py` — nhật ký mô hình, n_params
- `src/sbpvd/demo/web_static/showcase.{html,js,css}` — nút Vá lỗi, bỏ footer
- `tests/test_demo_showcase.py` — cập nhật CALL_LINES/EXPECTED/FAKE + test mới
- `results/demo/demo-mo-hinh.html` — bản tĩnh đã sinh lại
- `docs/demo-guide.md`, `slides/kich-ban-demo.md`, `slides/pptx/build_bao_cao.py`

File mới, đều là tài liệu trình bày:
- `slides/thoai-video-demo.html` — thoại demo (mở bằng trình duyệt), có cảnh
  1–5 + Sửa mã + Giới hạn + Kết; cảnh 4 Điểm danh có phần chứng minh an toàn
- `slides/kich-ban-video-demo.md` — kịch bản quay video 5 cảnh
- `slides/so-lieu-hoi-dap.md` — bảng tra số liệu hỏi–đáp (mỗi câu một con số)
- `slides/gioi-thieu-5-ma-demo.txt` — giới thiệu 5 đoạn mã cho người phổ thông,
  có giải thích cơ chế reentrancy + giới hạn + tham chiếu số dòng mã

## 5. Đã kiểm tra

- `python -m pytest tests/test_demo_showcase.py tests/test_demo_webapp.py -q`
  → **31 passed** (gồm test checkpoint thật và test bản tĩnh).
- Máy chủ chạy thật, `/api/showcase` xác nhận: loi [13], antoan [], khaosat [17],
  diemdanh [].
- `python -m pytest` toàn bộ trên cây chính, sau khi lấy `main` mới về:
  **1812 passed, 3 skipped**.

## 6. Việc còn lại

Đã xong: chạy toàn bộ test, dựng lại `bao-cao-cuoi-ky.pptx` (trang Demo theo bốn
tình huống mới), commit và gộp vào `main`.

1. **Quay video demo** theo `slides/kich-ban-video-demo.md`, rồi xuất PDF của slide.
2. **Đóng R-06** theo AGENTS.md mục 2 (báo cáo, tóm tắt, trạng thái) khi có hai thứ trên.
3. **Rà lời thoại theo X-05, X-04:** phần Giới hạn và Kết của `thoai-video-demo.html` viết
   trước khi có hai kết quả này (xem `implement/docs/qa-bank.md` Q34, Q35).
4. **Slide PDF/PPTX cũ** của nhóm có thể còn nhắc tình huống/nội dung cũ — rà lại
   nếu dùng bản PDF đã nộp.

## 7. Vận hành demo (nhắc cho buổi trình bày)

- Chạy: `.\run-demo.ps1` ở gốc repo → tự mở `http://127.0.0.1:8765/demo`.
  Server sống nhờ **cửa sổ PowerShell đen** — ĐỪNG đóng; thu nhỏ thì được.
- An toàn: bấm 1–5, Enter, E, nút Vá lỗi, F; đóng/mở lại tab trình duyệt.
- Dự phòng không cần server: mở `implement/results/demo/demo-mo-hinh.html`.
- Trang thoại: `implement/slides/thoai-video-demo.html`.

## 8. Quyết định/khung trình bày đã chốt (để nhất quán khi nói)

- Thông điệp mô hình: **"khoanh vùng dòng đáng ngờ để người kiểm tra soi, KHÔNG
  khẳng định chắc chắn khai thác được"**. Tránh nói "chỉ ra chỗ đang có lỗi".
- Giới hạn nói thẳng: báo cả bản đã vá; bỏ sót (recall ~0,56); chỉ nhìn trong
  một hàm; chỉ làm reentrancy; nhãn tự động còn nhiễu (2/75 khai thác được thật).
- "Có lời gọi ra ngoài" ≠ "chắc chắn khai thác được" (tình huống 4 và 5 minh họa).
- Mẫu 2 trình bày là "một phiên bản két an toàn sẵn" (không gọi ra ngoài), KHÔNG
  gọi là "bản vá hàm rút tiền" — vì bản vá thứ tự thật thì mô hình vẫn báo.
