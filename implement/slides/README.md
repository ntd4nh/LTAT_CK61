# Slide thuyết trình (R-06)

> Đã có slide của cả bốn phần, có số liệu của lần chạy chính thức `run_full` (lưới full, GPU). Còn lại hai việc cần người thật: xuất PDF (mục 3) và một lượt diễn tập đủ ba người có demo, theo danh sách kiểm tra ở mục 4.

## 1. Thứ tự trình bày

Mỗi người trình bày phần mình sở hữu.

| # | Tệp | Nội dung | Người trình bày | Số trang | Còn chờ |
| --- | --- | --- | --- | --- | --- |
| 1 | `01-boi-canh.md` | Bối cảnh, reentrancy, hai thách thức, phát biểu bài toán, nhánh rubric | A – Nhi | 9 | Không |
| 2 | `02-du-lieu-sbp.md` | Xây dữ liệu bằng SBP, `data-v1`, kiểm tra nhãn, hạn chế | A – Nhi | 11 | Không |
| 3 | `03-bieu-dien-ma-demo.md` | Đồ thị câu lệnh, kiểm chứng, Slither, demo, phân tích lỗi | B – Trường | 10 | Không |
| 4 | `04-mo-hinh-thuc-nghiem.md` | SS-GNN theo toàn văn bài báo, thiết lập, kết quả, ưu và nhược điểm | C – Danh | 10 | Không |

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
  footer: "Phần <số> · <tên phần> · <người trình bày>"
  ---
  ```

- **Trang đầu** của mỗi phần ghi tên phần và người trình bày.
- **Lời nói** của người trình bày đặt trong ghi chú HTML `<!-- ... -->`; Marp hiển thị chúng ở chế độ người trình bày.
- **Không dùng `<div>` hay CSS riêng**, để mọi phần giữ cùng một giao diện mặc định.
- **Nhãn nguồn** như báo cáo: [TL, tr. N], [NTC], [ĐX], [CXM]. Không mô tả Fig. 11 hay Table 4 của bài báo.
- **Số liệu** chỉ chép từ báo cáo phần tương ứng (`implement/report/0N-*.md`). Số trên tập test chỉ xuất hiện sau lần chạy chính thức, và phải có `run_id` trong registry.
- **Hình** dùng tệp SVG có sẵn: `implement/results/figures/*.svg` (sinh bởi `run_full`). Sơ đồ mermaid của báo cáo cần xuất sang SVG trước khi đưa vào slide, vì Marp không vẽ mermaid.

## 3. Xuất PDF

Máy hiện tại chưa cài Marp. Người xuất cài một trong hai:

- tiện ích **Marp for VS Code**: mở từng tệp, chọn "Export Slide Deck…" → PDF;
- **Marp CLI** (cần Node.js): `npx @marp-team/marp-cli implement/slides/01-boi-canh.md --pdf --allow-local-files`.

Xuất từng phần thành PDF riêng rồi ghép theo thứ tự ở mục 1, hoặc trình chiếu lần lượt bốn tệp. Bản PDF không đưa lên Git nếu chứa mã lấy từ `sbp_dataset` (dữ liệu không có giấy phép). Các slide hiện tại không chép mã nào của `sbp_dataset`.

## 4. Diễn tập

Danh sách kiểm tra cho buổi diễn tập đầy đủ (tiêu chí hoàn thành của R-06):

- [ ] Cả ba người trình bày phần mình, đúng thứ tự ở mục 1.
- [ ] Demo chạy trực tiếp theo kịch bản 4 bước ở báo cáo phần 3, mục 3.9. Nếu máy không chạy được, mở `implement/results/demo/*.html`.
  - Máy trình bày cần checkpoint final, chép theo `implement/docs/demo-guide.md` mục 8 và kiểm sha256.
  - Bước 4 chạy kèm `--threshold 0.85`, và người trình bày nói rõ là đã hạ ngưỡng.
- [ ] Mỗi người trả lời thử ít nhất ba câu của mình trong `implement/docs/qa-bank.md`.
- [ ] Ghi lại thời lượng từng phần, câu hỏi trả lời chưa tốt, và chỗ cần sửa trên slide.
