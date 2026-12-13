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

Video demo thay cho buổi diễn tập (Danh yêu cầu ngày 11/12); đây là tiêu chí hoàn thành còn lại của R-06. Video chỉ cần phần demo, không cần quay lại toàn bộ slide. Phần demo có khung 15 phút, nên video quay **trang demo** (`implement/docs/demo-guide.md` mục 10): mô hình nhóm đã huấn luyện chạy trực tiếp trên bốn hợp đồng tự viết và chỉ ra câu lệnh có nguy cơ reentrancy.

**Chuẩn bị**

- Quay trên máy có checkpoint final (máy của Danh, hoặc máy đã chép checkpoint theo `implement/docs/demo-guide.md` mục 8).
- Đợi máy rảnh: không quay khi đang huấn luyện trên GPU, vì giao diện sẽ chậm.
- Ở gốc repo chạy `.\run-demo.ps1`. Trình duyệt tự mở `http://127.0.0.1:8765/demo`; đợi cửa sổ dòng lệnh in "Trang demo sẵn sàng", rồi bấm `F` để toàn màn hình.
- Chỉ quay cửa sổ trình duyệt. Cửa sổ dòng lệnh có đường dẫn chứa tên tài khoản máy, đừng để lọt vào hình.
- Công cụ quay, chọn một: Snipping Tool của Windows 11 (chế độ Record, chọn vùng cửa sổ trình duyệt); Xbox Game Bar (`Win + Alt + R`, quay cửa sổ đang mở); hoặc OBS Studio. Bật micro để nói kèm.

**Kịch bản** (khoảng 9 phút, còn dư khoảng 6 phút trong khung 15 phút cho hỏi đáp): [kich-ban-demo.md](kich-ban-demo.md), mỗi tình huống một đoạn lời dẫn, kèm ý trả lời cho các câu hỏi về giới hạn. Chọn tình huống bằng phím `1`–`4`, bấm `Enter` để kiểm tra; cuối cùng có một lần sửa mã tại chỗ.

**Khi bị hỏi thêm** về cách dựng dữ liệu, đồ thị hay tái lập: mở trang phụ `http://127.0.0.1:8765/toan-trinh` ở đúng bước được hỏi (bảng ở phụ lục của kịch bản). Không quay trang này trong video chính.

**Lưu ý**

- Bốn tình huống của trang demo đều là hợp đồng do nhóm tự viết, nên quay công khai được. Không quay mẫu 5 của công cụ phát hiện: mã của nó lấy từ dữ liệu của tác giả, không có giấy phép.
- Máy không có checkpoint hoặc giao diện không chạy được: mở `implement/results/demo/demo-mo-hinh.html` (bản tĩnh, kết quả chạy sẵn, không sửa mã được) và nói rõ trong video.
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
