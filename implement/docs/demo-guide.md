# Hướng dẫn chạy demo (NHÁP — I-03)

Demo tìm các câu lệnh có nguy cơ reentrancy trong một tệp Solidity. Với mỗi câu lệnh bị báo, demo in hợp đồng, hàm, dòng–cột, đoạn mã và điểm, rồi tô sáng các dòng đó trong một trang HTML.

> **Trạng thái:** bản nháp. Demo đã có đầy đủ phần biên dịch, dựng đồ thị (G-01…G-03) và trình bày. **Chưa có mô hình**, vì bộ dự đoán thuộc M-04 và checkpoint thuộc I-01/E-04. Hiện chạy lệnh dưới sẽ báo mã lỗi 7.

## 1. Cài đặt

Cài theo [README](../README.md) (mục "Cài đặt"), rồi chạy `python -m sbpvd.env_check --install` để có đủ các phiên bản solc.

## 2. Lệnh

Chạy trong `implement/`:

```bash
python -m sbpvd.demo demo/samples/d1_classic_reentrancy.sol --checkpoint <checkpoint> --format text
python -m sbpvd.demo demo/samples/d4_multiline_unicode.sol --checkpoint <checkpoint> --format html --out d4.html
python -m sbpvd.demo <tệp.sol> --checkpoint <checkpoint> --format json
```

- `--format`: `text` (mặc định), `json`, `html` (trang tự chứa, mở bằng trình duyệt).
- `--threshold`: ngưỡng điểm. Mặc định là τ lưu trong checkpoint; khi chưa có checkpoint thì tạm dùng 0,5.
- Phiên bản solc được chọn theo dòng `pragma` của tệp. Bản tạm chọn trong các phiên bản ở `configs/solc.yaml`; D-02 sẽ thay bằng bộ chọn đầy đủ.

## 3. Mã thoát

| Mã | Nghĩa |
| ---: | --- |
| 0 | Thành công |
| 2 | Sai tham số dòng lệnh |
| 3 | Không thấy tệp |
| 4 | `pragma` không khớp phiên bản solc nào được hỗ trợ, hoặc tệp không có `pragma` |
| 5 | solc báo lỗi biên dịch |
| 6 | Tệp không có hàm nào có thân (chỉ có interface, hàm trừu tượng hoặc hàm rỗng) |
| 7 | Chưa có bộ dự đoán (M-04) hoặc checkpoint |

## 4. Tệp demo (`demo/samples/`)

| Tệp | Minh họa |
| --- | --- |
| `d1_classic_reentrancy.sol` | Reentrancy kinh điển: gửi tiền rồi mới trừ số dư |
| `d2_checks_effects_interactions.sol` | Cùng hợp đồng, sửa theo checks-effects-interactions |
| `d3_nonreentrant_guard.sol` | Hàm có `nonReentrant`: mô hình không thấy modifier nên vẫn có thể báo (hạn chế đã nêu) |
| `d4_multiline_unicode.sol` | Câu lệnh trải nhiều dòng, chú thích tiếng Việt và emoji: kiểm tra tô sáng đúng dòng |
| (chờ D-06) | Một hợp đồng thuộc tập test |

Đầu ra mong đợi (`demo/expected/`) chỉ ghi được sau khi có checkpoint cố định (I-01, rồi E-04).

## 5. Phương án dự phòng khi trình bày

Nếu máy trình bày không chạy được, mở các trang HTML và tệp JSON đã sinh sẵn trong `demo/expected/` (sẽ thêm khi có checkpoint).
