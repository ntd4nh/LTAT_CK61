# Slide thuyết trình (R-06)

> **Bộ slide dùng khi trình bày cuối kỳ là bản PPTX** `pptx/bao-cao-cuoi-ky.pptx` (mục 5), có đủ số liệu của lần chạy chính thức `run_full` (lưới full, GPU) và kết quả X-01; chỉ còn ô giữ chỗ tên GVHD và ngày trình bày. Bốn tệp Marp ở mục 1 là bản nguồn theo từng phần. Còn lại hai việc cần người thật: xuất PDF (mục 3) và quay video demo theo kịch bản ở mục 4.

## 1. Thứ tự trình bày

| # | Tệp | Nội dung | Số trang | Còn chờ |
| --- | --- | --- | --- | --- |
| 1 | `01-boi-canh.md` | Bối cảnh, reentrancy, hai thách thức, phát biểu bài toán, nhánh rubric | 9 | Không |
| 2 | `02-du-lieu-sbp.md` | Xây dữ liệu bằng SBP, `data-v1`, kiểm tra nhãn, hạn chế | 11 | Không |
| 3 | `03-bieu-dien-ma-demo.md` | Đồ thị câu lệnh, kiểm chứng, Slither, demo, phân tích lỗi | 10 | Không |
| 4 | `04-mo-hinh-thuc-nghiem.md` | SS-GNN theo toàn văn bài báo, thiết lập, kết quả, ưu và nhược điểm | 10 | Không |

Bốn phần ứng với tiêu chí của đồ án (`docs/Project.md`):

- phần 1 cho tiêu chí 1 (ngữ cảnh, vấn đề);
- phần 2, 3, 4 cho tiêu chí 2 (giải thích phương pháp) và 3 (hiện thực, demo, ưu và nhược điểm);
- phần 4 cho tiêu chí 4 (thực nghiệm kịch bản của bài báo).

## 2. Quy ước chung

- **Định dạng:** markdown theo cú pháp [Marp](https://marp.app/). Mỗi tệp mở đầu bằng cùng một khối:

  ```yaml
  ---
  marp: true
  paginate: true
  size: 16:9
  footer: "Phần <số> · <tên phần>"
  ---
  ```

- **Trang đầu** của mỗi phần ghi tên phần.
- **Lời nói** của người trình bày đặt trong ghi chú HTML `<!-- ... -->`; Marp hiển thị chúng ở chế độ người trình bày.
- **Không dùng `<div>` hay CSS riêng**, để mọi phần giữ cùng một giao diện mặc định.
- **Nhãn nguồn** như báo cáo: [TL, tr. N], [NTC], [ĐX], [CXM]. Không mô tả Fig. 11 hay Table 4 của bài báo.
- **Số liệu** chỉ chép từ báo cáo phần tương ứng (`implement/report/0N-*.md`). Số trên tập test chỉ xuất hiện sau lần chạy chính thức, và phải có `run_id` trong registry.
- **Hình** dùng tệp SVG có sẵn: `implement/results/figures/*.svg` (sinh bởi `run_full`). Sơ đồ mermaid của báo cáo cần xuất sang SVG trước khi đưa vào slide, vì Marp không vẽ mermaid.

## 3. Xuất PDF

**Bộ PPTX:** mở `pptx/bao-cao-cuoi-ky.pptx` bằng PowerPoint, chọn File → Export → Create PDF/XPS. Xuất sau khi đã điền GVHD và ngày (mục 5).

**Bốn tệp Marp:** Máy hiện tại chưa cài Marp. Người xuất cài một trong hai:

- tiện ích **Marp for VS Code**: mở từng tệp, chọn "Export Slide Deck…" → PDF;
- **Marp CLI** (cần Node.js): `npx @marp-team/marp-cli implement/slides/01-boi-canh.md --pdf --allow-local-files`.

Xuất từng phần thành PDF riêng rồi ghép theo thứ tự ở mục 1, hoặc trình chiếu lần lượt bốn tệp. Bản PDF không đưa lên Git nếu chứa mã lấy từ `sbp_dataset` (dữ liệu không có giấy phép). Các slide hiện tại không chép mã nào của `sbp_dataset`.

## 4. Video demo

Video demo thay cho buổi diễn tập (Danh yêu cầu ngày 11/12); đây là tiêu chí hoàn thành còn lại của R-06. Video chỉ cần phần demo, không cần quay lại toàn bộ slide. Video quay **trang toàn trình** (`implement/docs/demo-guide.md` mục 10): một hợp đồng đi qua 8 bước, từ sinh nhãn tới kết quả, lỗi và tái lập, nên một video là thấy toàn bộ việc của nhóm.

**Chuẩn bị**

- Quay trên máy có checkpoint final (máy của Danh, hoặc máy đã chép checkpoint theo `implement/docs/demo-guide.md` mục 8).
- Đợi máy rảnh: không quay khi đang huấn luyện trên GPU, vì giao diện sẽ chậm.
- Ở gốc repo chạy `.\run-demo.ps1`. Đợi cửa sổ dòng lệnh in "Trang toàn trình sẵn sàng (7 mô hình)", rồi mở `http://127.0.0.1:8765/toan-trinh` và bấm `F` để toàn màn hình.
- Chỉ quay cửa sổ trình duyệt. Cửa sổ dòng lệnh có đường dẫn chứa tên tài khoản máy, đừng để lọt vào hình.
- Công cụ quay, chọn một: Snipping Tool của Windows 11 (chế độ Record, chọn vùng cửa sổ trình duyệt); Xbox Game Bar (`Win + Alt + R`, quay cửa sổ đang mở); hoặc OBS Studio. Bật micro để nói kèm.

**Kịch bản chính** (khoảng 8 phút): [kich-ban-demo.md](kich-ban-demo.md), mỗi bước của trang một đoạn lời dẫn, số liệu lấy đúng từ trang. Chuyển bước bằng `→`.

**Bản ngắn** (khoảng 3 phút, cho người xem không chuyên): phụ lục của cùng tệp, dùng hợp đồng `HeoDat` do nhóm tự viết và chỉ dùng công cụ phát hiện ở `http://127.0.0.1:8765`.

**Nếu còn thời gian sau bước 4**, có thể bấm "Mở công cụ phát hiện" để chiếu các thao tác của công cụ (theo báo cáo phần 3, mục 3.9 và `demo-guide.md` mục 9):

1. Mẫu 1 (phím `1`): mô hình báo dòng 14, lời gọi gửi tiền, điểm 0,991. Tiền được gửi trước khi trừ số dư.
2. Mẫu 2 (phím `2`): trừ số dư trước khi gửi tiền mà mô hình vẫn báo dòng 15 (0,992): nó nhận ra dạng lời gọi gửi tiền nhưng không phân biệt trước hay sau. Nói thẳng đây là kết quả thật.
3. Mẫu 4 (phím `4`): ở τ không có câu lệnh nào vượt ngưỡng. Kéo thanh ngưỡng xuống 0,86: câu lệnh trải dòng 20–23 được tô cả bốn dòng (điểm 0,861). Nói rõ là đã hạ ngưỡng.
4. Sửa mã ở mẫu 1 (phím `E`): thay cả hai dòng 14 và 15 bằng `payable(msg.sender).transfer(amount);`, bấm `Ctrl+Enter`. Câu lệnh mới vẫn bị báo (0,986), vì tiền vẫn được gửi trước khi trừ số dư.

**Lưu ý**

- Không quay mẫu 5 nếu video đưa lên chỗ công khai: mã của nó lấy từ dữ liệu của tác giả, không có giấy phép. Trang toàn trình không có mẫu này.
- Máy không có checkpoint hoặc giao diện không chạy được: mở `implement/results/demo/toan-trinh.html` (bản tĩnh của trang toàn trình, kết quả chạy sẵn) và nói rõ trong video. Các trang `implement/results/demo/*.html` khác là dự phòng cho công cụ phát hiện (`demo-guide.md` mục 6).
- Video là tệp lớn, không đưa vào Git. Sau khi có video, ghi nơi lưu vào báo cáo R-06 rồi đóng R-06.

## 5. Bộ slide PPTX cho buổi trình bày

- Tệp: `implement/slides/pptx/bao-cao-cuoi-ky.pptx`, 42 trang: trang đầu, trang mục lục, 27 trang nội dung, 6 trang mở phần, trang cảm ơn, 5 trang dự phòng cho phần hỏi đáp và trang tài liệu tham khảo. Lời nói cho từng trang nằm trong ghi chú của trang (Notes).
- Slide không ghi ai trình bày phần nào (nhóm không chia vai): chân trang chỉ có tên nhóm và tên đề tài; trang 2 liệt kê thành viên và MSSV.
- Dựng bằng script `pptx/build_bao_cao.py` trên mẫu `slide_template/` (template UIT). **Không sửa tay tệp PPTX**: sửa script rồi dựng lại, nếu không lần dựng sau sẽ xóa mất phần sửa tay.
- Mọi số liệu do script đọc thẳng từ `results/tables/`, `results/x01/tables/`, `results/demo/`, `docs/reports/error-analysis.md` và `configs/experiments/`, làm tròn 3 chữ số. Các câu kết luận Q1–Q5 được tính từ cột "Rõ?" của bảng bootstrap; nếu số đổi mà câu chữ không còn đúng, script dừng và báo lỗi.
- Dựng lại, chạy ở gốc repo (cần `python-pptx`, `PyYAML`, `PyMuPDF`; môi trường `.venv` của `implement/` chưa có `python-pptx`):

  ```bash
  python implement/slides/pptx/build_bao_cao.py
  ```

  Kết quả mong đợi: `[OK ] bao-cao-cuoi-ky.pptx 42 slide`.
- Ô giữ chỗ còn lại (chữ cam nghiêng ở trang đầu): tên GVHD và ngày trình bày. Điền trong hàm `opening` của script.
