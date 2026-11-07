## Việc

- Mã việc: <MÃ> — <tên việc>
- Báo cáo kỹ thuật: `plan/bao-cao-viec/<MÃ>.md`
- Tóm tắt cho nhóm: `docs/tom-tat-viec/<MÃ>.md`
- Người review: <vai> (theo `plan/trang-thai-cong-viec.md`)

## Checklist của người chính

- [ ] Đạt mọi tiêu chí hoàn thành của việc trong kế hoạch (mục C); bảng đối chiếu có trong báo cáo
- [ ] Đã có bản tóm tắt cho nhóm `docs/tom-tat-viec/<MÃ>.md` và dòng mới trong mục lục
- [ ] `python -m pytest` chạy qua trong `implement/`
- [ ] Dữ liệu đầu ra qua validator của schema tương ứng (nếu việc có sinh dữ liệu)
- [ ] Không commit `data/`, `runs/`, checkpoint hay dữ liệu tải về
- [ ] Thêm thư viện thì đã cập nhật `pyproject.toml` và `requirements-lock.txt`
- [ ] Chỉ sửa mã thuộc việc của mình; lỗi ở module khác đã mở issue
- [ ] Đã cập nhật `plan/trang-thai-cong-viec.md` (🟨 Chờ review, link báo cáo, dòng nhật ký)

## Checklist của người review

- [ ] Đã chạy lại mục "Cách kiểm tra lại" của báo cáo trên máy mình
- [ ] Đã ghi kết quả vào mục "Kết quả review" của báo cáo
- [ ] Đã đổi trạng thái việc sang ✅ Xong hoặc 🟥 Cần sửa
