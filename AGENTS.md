# Hướng dẫn cho AI agent trong repo này

Repo của đồ án *Fine-grained smart contract vulnerability detection by heterogeneous code feature learning and automated dataset construction*, của một nhóm 3 người.

**Nhóm không chia vai.** Không có người chính hay người trình bày theo phần. Mọi việc hiện làm trên máy của Danh, với AI agent hỗ trợ. Phân công theo vai trước đây (A, B, C) chỉ còn là lịch sử ở [plan/phan-cong-ban-dau.md](plan/phan-cong-ban-dau.md), dùng để sinh phụ lục đóng góp của báo cáo; không dùng nó để chia việc hay chọn việc.

Mục tiêu chính của file này: **mỗi khi AI agent làm xong một việc, agent phải tự kiểm tra việc đó theo tiêu chí hoàn thành, viết báo cáo kỹ thuật, viết bản tóm tắt ngắn cho cả nhóm, cập nhật trạng thái, gộp vào `main` và cho biết việc tiếp theo.**

**Không có review chéo.** Bước tự kiểm tra bằng AI agent (mục 2) thay cho review.

| Tệp | Dùng để |
| --- | --- |
| [plan/ke-hoach-du-an.md](plan/ke-hoach-du-an.md) | Kế hoạch dự án. Phạm vi, sản phẩm và **tiêu chí hoàn thành** của từng việc nằm ở mục 6; thứ tự làm việc theo đợt ở mục 5.4 |
| [plan/trang-thai-cong-viec.md](plan/trang-thai-cong-viec.md) | Trạng thái từng việc, nhật ký bàn giao |
| `plan/bao-cao-viec/<MÃ>.md` | Báo cáo kỹ thuật của từng việc, kèm kết quả tự kiểm tra; theo mẫu ở mục 5 |
| `docs/tom-tat-viec/<MÃ>.md` | Bản tóm tắt ngắn, dễ hiểu của từng việc, cho cả nhóm; theo mẫu ở mục 5b |
| [docs/tom-tat-viec/README.md](docs/tom-tat-viec/README.md) | Mục lục các bản tóm tắt: nhìn một bảng là biết nhóm đã làm đến đâu |
| `implement/` | Toàn bộ mã nguồn, cấu hình, test; cài đặt theo [implement/README.md](implement/README.md) |

## 1. Khi bắt đầu làm một việc

1. Xác định đang làm việc mã nào. Suy từ tên nhánh `task/<MÃ>-...` nếu có, không thì hỏi.
2. Cập nhật nhánh `main` mới nhất (`git fetch`, `git pull`), rồi tạo nhánh `task/<MÃ>-<mô-tả-ngắn>` từ `main`.
3. Đọc dòng của việc đó trong bảng mục 6 của kế hoạch (`plan/ke-hoach-du-an.md`): phạm vi, sản phẩm bàn giao, tiêu chí hoàn thành.
4. Kiểm tra trạng thái của việc trong `plan/trang-thai-cong-viec.md`:
   - **🟩 Sẵn sàng:** đổi sang 🟦 Đang làm và thêm một dòng nhật ký.
   - **⬜ Chưa sẵn sàng:** báo người dùng việc nào còn chặn. Chỉ làm tiếp trên fixture hoặc mock nếu kế hoạch cho phép.

## 2. Khi người dùng báo đã làm xong một việc

Áp dụng khi người dùng nói "xong", "hoàn thành <MÃ>", "done", hoặc khi agent vừa làm xong phần việc được giao. Làm đủ các bước theo thứ tự:

1. **Tự kiểm tra theo tiêu chí hoàn thành** (thay cho review):
   - chạy `python -m pytest` trong `implement/` và mọi lệnh liên quan tới việc;
   - đối chiếu **từng** tiêu chí hoàn thành trong kế hoạch, ghi lại minh chứng;
   - tiêu chí nào trong kế hoạch ghi "người khác cài lại", "người khác chạy lại" hay "người khác xác nhận" thì agent tự làm thay: clone mới nhánh vào một thư mục tạm, cài theo `implement/README.md` và chạy lại; với đặc tả hoặc schema, đọc dòng của các việc dùng nó trong kế hoạch rồi kiểm tra xem đã đủ cho các việc đó chưa;
   - nếu còn tiêu chí chưa đạt: sửa tiếp, hoặc báo người dùng còn thiếu gì và **dừng ở đây**, không chuyển sang Xong.
2. **Viết báo cáo kỹ thuật** `plan/bao-cao-viec/<MÃ>.md` theo mẫu ở mục 5, kèm kết quả tự kiểm tra.
3. **Viết bản tóm tắt cho nhóm** `docs/tom-tat-viec/<MÃ>.md` theo mẫu ở mục 5b, rồi thêm một dòng vào bảng mục lục của `docs/tom-tat-viec/README.md`.
4. **Cập nhật** `plan/trang-thai-cong-viec.md`:
   - đổi dòng của việc sang ✅ Xong và điền link báo cáo vào cột "Báo cáo";
   - tìm các việc được mở khóa (mục 4) và đổi chúng sang 🟩 Sẵn sàng;
   - thêm một dòng nhật ký, cột "Người thực hiện" ghi `Danh`.
5. **Commit và gộp vào `main`:**
   - commit trên nhánh của việc với thông điệp `<MÃ>: <tóm tắt ngắn>`;
   - lấy `main` mới nhất về và gộp vào nhánh của việc. Nếu xung đột ở file trạng thái, mục lục tóm tắt hay nhật ký: giữ mọi dòng của cả hai bên, đánh lại số thứ tự nhật ký;
   - chạy lại `python -m pytest`; đạt thì gộp nhánh vào `main` và push.
6. **In thông báo** theo mẫu ở mục 6, để người dùng gửi vào nhóm chat.

## 3. Khi phát hiện lỗi ở một việc đã Xong

- Nếu máy có `gh`, mở issue trên GitHub, ghi cách tái hiện lỗi. Không có thì ghi "Không có issue (máy không có `gh`)" ở dòng nhật ký.
- Sửa trên nhánh `fix/<MÃ>-<mô-tả-ngắn>`, tự kiểm tra lại như mục 2 bước 1, rồi gộp vào `main`.
- Thêm một dòng nhật ký: `<MÃ>`, "sửa lỗi", link issue. Trạng thái của việc vẫn là ✅ Xong.

## 4. Cách xác định việc tiếp theo

Luôn dùng bảng trong `plan/trang-thai-cong-viec.md`.

**a. Việc được mở khóa:** một việc X được mở khóa khi thỏa cả hai điều kiện:
- mã của việc vừa xong có trong cột "Cần xong trước" của X;
- mọi mã **không có dấu `*`** trong cột đó đều đã ✅.

**b. Việc tiếp theo:** việc cốt lõi 🟩 Sẵn sàng có số "Đợt" nhỏ nhất. Nếu không còn việc cốt lõi nào sẵn sàng, làm việc mở rộng 🟩 (mục c), hoặc việc chuẩn bị trước theo phần "Ghi chú về thứ tự" ở mục 5.4 của kế hoạch (viết nháp báo cáo, làm trên mock, viết sẵn mã trên dữ liệu mẫu).

**c. Việc mở rộng (X-xx):** sẵn sàng khi mọi mã ở cột "Cần xong trước" đã ✅ (luôn gồm E-04), theo mục 6.9 của kế hoạch. Việc mở rộng không được làm chậm việc cốt lõi: còn việc cốt lõi 🟩 thì làm việc đó trước.

**d. Kiểm tra trước khi in thông báo:** không ghi một việc là "đã mở khóa" nếu còn mã nào chưa ✅. Phải ghi rõ việc đó còn chờ mã nào.

## 5. Mẫu báo cáo kỹ thuật

Tạo tệp `plan/bao-cao-viec/<MÃ>.md`. Viết ngắn và cụ thể; mọi khẳng định phải có minh chứng là lệnh, test, tệp hoặc số liệu.

```markdown
# <MÃ> — <tên việc>

| | |
| --- | --- |
| Trạng thái | ✅ Xong |
| Nhánh | `task/<MÃ>-...` (đã gộp vào `main`) |

## 1. Đã làm gì
- <3–5 gạch đầu dòng>

## 2. Sản phẩm bàn giao
| Sản phẩm | Đường dẫn | Việc nào dùng tiếp |
| --- | --- | --- |

## 3. Kết quả tự kiểm tra theo tiêu chí hoàn thành
| Tiêu chí (chép từ kế hoạch) | Đạt? | Minh chứng |
| --- | --- | --- |

## 4. Cách chạy lại
Các lệnh để bất kỳ ai chạy lại, và kết quả mong đợi của từng lệnh.

## 5. Khác với kế hoạch và quyết định mới
Ghi nhãn ĐX hoặc CXM cho từng quyết định. Nếu không có thì ghi "Không có".

## 6. Vấn đề còn mở và rủi ro

## 7. Bàn giao tiếp
- Đã mở khóa: <MÃ> <tên>, ...
- Vẫn chờ: <MÃ> (cần <MÃ chưa xong>)
- Việc tiếp theo: <MÃ> <tên>

## 8. Phần AI agent đã hỗ trợ
Ghi ngắn gọn phần nào do AI viết hoặc gợi ý.
```

## 5b. Mẫu bản tóm tắt cho nhóm

Tạo tệp `docs/tom-tat-viec/<MÃ>.md`. Người đọc là các thành viên trong nhóm không theo sát việc này. Họ cần biết ba điều: việc này để làm gì, đã có gì dùng được, và việc gì làm tiếp. Chi tiết và minh chứng thuộc về báo cáo kỹ thuật (mục 5).

**Quy tắc viết**

- Phần nội dung tối đa khoảng 20 dòng; mỗi gạch đầu dòng một ý, gói trong một dòng.
- Viết bằng lời thường. Thuật ngữ nào cần dùng thì giải thích ngay trong ngoặc ở lần đầu, ví dụ "AST (cây cú pháp của mã)".
- Nói kết quả và ý nghĩa, không kể lại quá trình làm.
- Không dán mã. Chỉ ghi lệnh khi người đọc cần tự chạy.
- Chỉ ghi số liệu khi nó giúp hiểu (ví dụ "16/16 test qua"), và lấy đúng số trong báo cáo kỹ thuật.
- Nói thẳng phần chưa xong hoặc chưa kiểm tra.
- Không ghi ngày tháng hay thời hạn.

```markdown
# [<MÃ>] <tên việc>

> ✅ Xong · Chi tiết: [báo cáo kỹ thuật](../../plan/bao-cao-viec/<MÃ>.md)

**Việc này để làm gì:** <1–2 câu: vì sao nhóm cần việc này, nó nằm ở đâu trong cả dự án>

**Đã làm được**
- <tối đa 4 ý, nói kết quả>

**Cả nhóm dùng được ngay**
- <tệp, lệnh hoặc quy ước người khác dùng được, kèm một dòng cách dùng; không có thì ghi "Chưa có">

**Chưa xong hoặc cần lưu ý**
- <tối đa 3 ý; không có thì ghi "Không có">

**Tiếp theo**
- Đã mở khóa: <MÃ>, ... hoặc "chưa mở trọn việc nào, còn chờ <MÃ>"
- Việc tiếp theo: <MÃ> <tên việc>
```

Dòng thêm vào bảng mục lục trong `docs/tom-tat-viec/README.md` (dòng mới nhất ở dưới cùng; cột "Người làm" ghi `Danh`, như nhật ký):

```markdown
| <số thứ tự> | [<MÃ>](<MÃ>.md) | <tên việc> | Danh | <trạng thái> | <một câu: nhờ việc này nhóm có thêm được gì> |
```

## 6. Mẫu thông báo cho nhóm chat

In nguyên khối văn bản, thay phần trong `< >` bằng thông tin thật. Bỏ dòng nào không có nội dung. Không dùng `@tên` GitHub.

```text
✅ [<MÃ>] <tên việc> — Xong, đã tự kiểm tra và gộp vào main
📝 Tóm tắt cho nhóm: docs/tom-tat-viec/<MÃ>.md
🔓 Đã mở khóa, bắt đầu được ngay:
   • <MÃ> <tên việc>
⏳ Vẫn đang chờ: <MÃ> (cần <MÃ chưa xong>)
⏭️ Việc tiếp theo: <MÃ> <tên việc>
```

## 7. Quy tắc luôn áp dụng

- **Phạm vi:** chỉ sửa mã thuộc việc đang làm. Gặp lỗi ở một việc đã Xong thì sửa theo mục 3, trên nhánh riêng.
- **Mọi mã và tài liệu kỹ thuật nằm trong `implement/`.** Đường dẫn trong kế hoạch (`src/`, `tests/`, `configs/`, `docs/specs/`, `docs/reports/`, …) tính từ `implement/`.
- **Không đưa lên Git** các thư mục `data/` và `runs/`. Không phát hành lại dữ liệu của tác giả (`sbp_dataset` không có giấy phép); chỉ trích dẫn.
- **Đổi schema** phải tăng phiên bản (ví dụ `graph-v2`) và cập nhật mọi module đang dùng schema đó.
- **Tập test bị khóa:** chọn ngưỡng và siêu tham số trên validation; chỉ chạy test với cấu hình đã chốt và ghi vào registry.
- **Ghi nguồn:** dùng các nhãn TL (theo bài báo, kèm trang), NTC (nguồn thứ cấp hoặc mã/dữ liệu của tác giả), ĐX (nhóm đề xuất), CXM (cần xác minh). Không mô tả nội dung Fig. 11 hay Table 4 của bài báo, vì nhóm chưa xem được.
- **Không dùng lại** hàm `calculate_metrics()` trong repo BSP_SC của tác giả: nó đếm nhầm FP và FN.
- **Không tự sửa kế hoạch** (`plan/ke-hoach-du-an.md`) trừ khi người dùng yêu cầu. Thay đổi phạm vi thì ghi vào mục 5 của báo cáo.
- **Không thêm lịch hay hạn chót** vào kế hoạch hoặc trạng thái. Nhóm chỉ theo thứ tự phụ thuộc và đợt.
