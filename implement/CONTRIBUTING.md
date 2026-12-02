# Quy ước làm việc

Áp dụng cho mọi việc trong kế hoạch. Khi dùng AI agent, agent làm theo [../AGENTS.md](../AGENTS.md): làm xong việc nào thì viết báo cáo, cập nhật trạng thái và báo ai làm tiếp.

## Nhánh và commit

- Mỗi việc làm trên một nhánh riêng: `task/<MÃ>-<mô-tả-ngắn>`, ví dụ `task/D-03-sbp-detect`.
- Thông điệp commit bắt đầu bằng mã việc: `D-03: nhận diện modifier nonReentrant`.
- Không commit thẳng lên `main`. Làm trên nhánh của việc, tự kiểm tra đạt rồi mới gộp vào `main`.

## Tự kiểm tra và gộp vào main

Nhóm không review chéo. Người làm nhờ AI agent tự kiểm tra thay cho review (chi tiết ở `AGENTS.md`, mục 2):

1. Chạy `python -m pytest` và mọi lệnh liên quan, rồi đối chiếu từng tiêu chí hoàn thành trong kế hoạch. Tiêu chí nào ghi "người khác cài lại" hay "người khác chạy lại" thì agent tự làm thay trên một bản clone mới.
2. Viết hai tệp:
   - báo cáo kỹ thuật `plan/bao-cao-viec/<MÃ>.md`, có bảng kết quả tự kiểm tra và mục "Cách chạy lại";
   - bản tóm tắt ngắn cho cả nhóm `docs/tom-tat-viec/<MÃ>.md`, kèm một dòng mới trong mục lục `docs/tom-tat-viec/README.md` (mẫu ở `AGENTS.md`, mục 5b).
3. Đạt hết tiêu chí thì đổi trạng thái việc sang ✅ Xong, cập nhật `main` mới nhất vào nhánh, chạy lại `pytest`, rồi gộp vào `main` và push. Có thể mở PR để lưu vết, nhưng không cần ai duyệt.
4. Phát hiện lỗi ở một việc đã xong: mở issue cho người làm việc đó; người đó sửa trên nhánh `fix/<MÃ>-...` rồi tự kiểm tra lại như trên.

## Ranh giới module

- Chỉ sửa mã thuộc việc của mình. Chủ sở hữu từng thư mục ghi ở [README.md](README.md), mục "Cấu trúc thư mục".
- Thấy lỗi ở module người khác: mở issue, giao cho chủ module, ghi cách tái hiện lỗi. Chỉ tự sửa khi chủ module đồng ý.
- Đổi schema (`schemas/*.schema.json`) phải tăng phiên bản (ví dụ `graph-v2`), cập nhật validator, và được cả bên cung cấp lẫn bên dùng schema đồng ý.

## Mã nguồn và test

- Python ≥ 3.10. Khuyến khích chú thích kiểu (type hints) cho hàm công khai.
- Test đặt trong `tests/`, chạy được bằng `python -m pytest` trong `implement/`. Mỗi module có test riêng; tệp `.sol` mẫu đặt trong `tests/fixtures/<nhóm>/`.
- Đọc và ghi tệp văn bản luôn dùng `encoding="utf-8"`. Vị trí trong AST của solc tính theo **byte**, không theo ký tự.
- Lệnh chạy viết dưới dạng `python -m sbpvd...`, để chạy giống nhau trên Windows và Linux. Không viết script chỉ chạy được trên một hệ điều hành.

## Thư viện

- Thêm thư viện thì ghi vào `pyproject.toml`, sinh lại `requirements-lock.txt`, và commit cả hai trong cùng PR (xem README).

## Dữ liệu và kết quả

- Không commit `data/`, `runs/`, checkpoint (`*.pt`) hay dữ liệu tải về. Không phát hành lại dữ liệu của tác giả bài báo; chỉ trích dẫn.
- Mọi tham số nằm trong `configs/*.yaml`. Mỗi lần chạy thí nghiệm ghi một dòng vào `results/registry.csv` (kế hoạch, mục E.7).
- Tập test bị khóa: chọn ngưỡng và siêu tham số trên tập validation.

## Ghi nguồn

Trong đặc tả và báo cáo, gắn nhãn cho mọi thông tin về phương pháp:

- **TL**: theo bài báo, kèm trang.
- **NTC**: nguồn thứ cấp, hoặc mã/dữ liệu của nhóm tác giả.
- **ĐX**: nhóm đề xuất.
- **CXM**: cần xác minh.
