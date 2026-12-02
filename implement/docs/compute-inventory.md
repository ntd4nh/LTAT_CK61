# Kiểm kê tài nguyên tính toán

Thuộc việc P-05. Mỗi thành viên chạy lệnh sau trong `implement/`, rồi dán dòng được in ra vào bảng và sửa cột "Vai":

```text
python -m sbpvd.env_check --inventory
```

## Máy của các thành viên

| Vai | Hệ điều hành | Python | CPU | RAM | GPU | Ghi chú |
| --- | --- | --- | --- | --- | --- | --- |
| Máy làm P-05 | Windows 11 | 3.12.10 | AMD Ryzen 7 H 255 (8 nhân, 16 luồng) | 15,3 GB | NVIDIA GeForce RTX 5060 Laptop GPU, 8 GB; Radeon 780M tích hợp | Môi trường P-05 đã chạy được trên máy này |
| | | | | | | |
| | | | | | | |

## Phương án GPU khi máy không đủ

| Phương án | Ghi chú |
| --- | --- |
| GPU NVIDIA trên máy thành viên (bảng trên) | Ưu tiên: không giới hạn lượt dùng, dữ liệu nằm sẵn trên máy. RTX 50xx cần PyTorch dựng với CUDA 12.8 trở lên (xem README) |
| Google Colab (gói miễn phí) | Có GPU miễn phí nhưng có hạn mức và phiên có thể bị ngắt; phải tải dữ liệu đã xử lý lên mỗi phiên |
| Kaggle Notebooks | Có GPU miễn phí theo hạn mức; hợp để chạy nhiều seed của E-04 nếu máy cá nhân bận |
| Chỉ dùng CPU | Đủ cho test, dữ liệu giả và lát dữ liệu nhỏ (I-01, I-02); thí nghiệm đầy đủ sẽ chậm hơn |

Hạn mức của Colab và Kaggle thay đổi theo thời điểm, nên kiểm tra trên trang của từng dịch vụ trước khi dựa vào.

## Kết luận tạm

Nhóm có ít nhất một máy có GPU NVIDIA 8 GB. Với quy mô dữ liệu dự kiến của phần cốt lõi (một loại lỗ hổng), máy này có khả năng đủ để chạy E-04 [CXM]. Việc này cần xác nhận lại khi M-03 đo được chi phí huấn luyện thật trên dữ liệu thật. Hai dòng còn lại do A và B tự điền.
