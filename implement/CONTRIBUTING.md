# Quy ước làm việc

Áp dụng cho mọi việc trong kế hoạch. Khi dùng AI agent, agent làm theo [../AGENTS.md](../AGENTS.md): làm xong việc nào thì viết báo cáo, cập nhật trạng thái và báo ai làm tiếp.

## Nhánh và commit

- Mỗi việc làm trên một nhánh riêng: `task/<MÃ>-<mô-tả-ngắn>`, ví dụ `task/D-03-sbp-detect`.
- Thông điệp commit bắt đầu bằng mã việc: `D-03: nhận diện modifier nonReentrant`.
- Không commit thẳng lên `main`. Chỉ gộp vào `main` qua pull request đã được người review chấp nhận.

## Pull request và review

1. Người chính mở PR từ nhánh của việc, gán người review ghi trong [../plan/trang-thai-cong-viec.md](../plan/trang-thai-cong-viec.md), và điền mẫu PR.
2. PR phải kèm hai tệp:
   - báo cáo kỹ thuật `plan/bao-cao-viec/<MÃ>.md`, có bảng đối chiếu tiêu chí hoàn thành và mục "Cách kiểm tra lại";
   - bản tóm tắt ngắn cho cả nhóm `docs/tom-tat-viec/<MÃ>.md`, kèm một dòng mới trong mục lục `docs/tom-tat-viec/README.md` (mẫu ở `AGENTS.md`, mục 5b).
3. Người review **chạy lại** các lệnh trong mục đó trên máy mình, không chỉ đọc mã. Kết quả ghi vào mục "Kết quả review" của báo cáo.
4. Đạt thì người review chấp nhận PR, đổi trạng thái việc sang ✅ Xong, rồi gộp vào `main`. Chưa đạt thì ghi rõ cần sửa gì và đổi trạng thái sang 🟥 Cần sửa.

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
