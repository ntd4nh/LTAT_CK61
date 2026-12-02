## Việc

- Mã việc: <MÃ> — <tên việc>
- Báo cáo kỹ thuật: `plan/bao-cao-viec/<MÃ>.md`
- Tóm tắt cho nhóm: `docs/tom-tat-viec/<MÃ>.md`

Nhóm không review chéo. PR này chỉ để lưu vết; người làm tự gộp sau khi AI agent tự kiểm tra đạt.

## Checklist tự kiểm tra

- [ ] Đạt mọi tiêu chí hoàn thành của việc trong kế hoạch (mục C); bảng kết quả tự kiểm tra có trong báo cáo
- [ ] Tiêu chí ghi "người khác cài lại / chạy lại / xác nhận" đã được AI agent kiểm tra thay trên bản clone mới
- [ ] Đã có bản tóm tắt cho nhóm `docs/tom-tat-viec/<MÃ>.md` và dòng mới trong mục lục
- [ ] `python -m pytest` chạy qua trong `implement/` sau khi đã cập nhật `main` mới nhất vào nhánh
- [ ] Dữ liệu đầu ra qua validator của schema tương ứng (nếu việc có sinh dữ liệu)
- [ ] Không commit `data/`, `runs/`, checkpoint hay dữ liệu tải về
- [ ] Thêm thư viện thì đã cập nhật `pyproject.toml` và `requirements-lock.txt`
- [ ] Chỉ sửa mã thuộc việc của mình; lỗi ở module khác đã mở issue
- [ ] Đã cập nhật `plan/trang-thai-cong-viec.md` (✅ Xong, link báo cáo, các việc mở khóa, dòng nhật ký)
