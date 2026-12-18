# Giao thức kiểm tra nhãn bằng tay (D-07, D-09, X-04)

Mục đích: ước lượng tỷ lệ nhãn tự động của luật L1 (P-02 mục 6) là đúng, và độ đồng thuận giữa hai lượt chấm độc lập. Nhãn tay của 150 câu lệnh còn được E-05 dùng để đánh giá lại mô hình (E5-audit).

Công cụ: `python -m sbpvd.data.audit` (`src/sbpvd/data/audit.py`). Mọi tệp chấm nằm trong `data/audit/` và không đưa lên Git, vì phiếu chấm chứa mã của hợp đồng. Riêng bảng nhãn tay cuối cùng (chỉ có mã định danh và nhãn) nằm ở `results/audit/label-audit.csv`.

## 1. Mẫu

| | |
| --- | --- |
| Tổng thể | Nút câu lệnh không ảo trong `data/splits/test.jsonl` của `data-v1` |
| Tầng `duong` | Nút có nhãn tự động 1 (đều nằm trong mẫu `stripped`) |
| Tầng `neutral` | Nút có nhãn 0 và `call_kind` khác null, tức câu lệnh có lời gọi ra ngoài (đều nằm trong mẫu `original_unguarded`, P-02 mục 6.1) |
| Cỡ mẫu | 75 câu lệnh mỗi tầng, ngẫu nhiên đơn, không hoàn lại |
| Seed | `20261207` (hằng `SEED` trong `audit.py`) |
| Thứ tự | Hai tầng được trộn và xáo trước khi đánh số `A001` … `A150`, để người chấm không đoán tầng theo thứ tự |
| Ghi lại | `data/audit/sample.json`: cỡ tổng thể N_h của từng tầng, sha256 của `test.jsonl` và `items.csv` |

Vì sao lấy từ test [ĐX]: đây là tập dùng để báo cáo kết quả, nên ước lượng chất lượng nhãn phải nói về chính tập đó. Việc chấm không tính chỉ số nào của mô hình. Kết quả chấm không được dùng để chọn siêu tham số hay ngưỡng (mục 6).

## 2. Phiếu chấm

Mỗi mục có một phiếu `data/audit/sheets/A###.md`, gồm:

- đường dẫn tệp, phiên bản solc, hợp đồng, hàm;
- dòng đầu và dòng cuối của câu lệnh được đánh dấu, loại nút (P-03);
- nhãn tự động, `call_kind`, loại mẫu (`stripped` hoặc `original_unguarded`), `neutral_source`;
- với mẫu `stripped`: khóa đã gỡ (loại R1a/R1b, tên) và đường dẫn tệp gốc còn khóa;
- mã của cả hàm, có số dòng; các dòng của câu lệnh được đánh dấu bằng `>>`.

Phiếu **không** có dự đoán của mô hình, và không có kết quả của lượt chấm kia. Người chấm được mở tệp nguồn đầy đủ để xem khai báo biến, modifier, hàm được gọi.

## 3. Mã kết quả

Cột `ket_qua` nhận đúng một mã.

| Mã | Tầng | Nghĩa | Nhãn tay cho E-05 |
| --- | --- | --- | --- |
| `dung` | dương | Nhãn 1 hợp lý: khi không có khóa, chính lời gọi này mở đường cho reentrancy gây hại | 1 |
| `khong_khai_thac` | dương | Lời gọi thật sự gọi ra ngoài, nhưng reentrancy qua nó không gây hại được | 0 |
| `khong_lien_quan` | dương | Lời gọi không trao quyền điều khiển cho mã có thể gọi lại theo nghĩa reentrancy | 0 |
| `dung` | neutral | Nhãn 0 hợp lý: không thấy đường khai thác reentrancy qua lời gọi này | 0 |
| `nghi_lo_hong` | neutral | Câu lệnh không có khóa nhưng có dấu hiệu reentrancy gây hại được | 1 |
| `loi_anh_xa` | cả hai | Dòng được đánh dấu không phải câu lệnh chứa lời gọi, hoặc không khớp mã của hàm | trống (loại) |

**Cách quyết định, tầng dương.** Hỏi: *nếu bỏ khóa, lời gọi ở câu lệnh này có cho bên được gọi cơ hội gọi lại hợp đồng khi trạng thái chưa nhất quán không?*

- `dung` khi đủ ba điều:
  - bên được gọi có thể do người khác kiểm soát: `msg.sender`, địa chỉ do tham số truyền vào, token tùy ý, token hoặc NFT có hook (ERC777, `onERC721Received`, `onERC1155Received`);
  - lời gọi chuyển đủ gas: không phải `transfer` hay `send`;
  - sau lời gọi, hàm còn ghi hoặc dựa vào trạng thái lẽ ra phải cập nhật trước, hoặc trạng thái đang dở dang có thể bị hàm khác của hợp đồng đọc (reentrancy chéo hàm).
- `khong_khai_thac` khi lời gọi là `transfer` hoặc `send` (2300 gas), hoặc hàm đã theo đúng checks-effects-interactions và không trạng thái nào bị dùng sau lời gọi, hoặc bên được gọi cố định trong mã (`constant`/`immutable`) là hợp đồng không có callback.
- `khong_lien_quan` khi lời gọi thực chất chỉ đọc: hàm getter khai báo thiếu `view`/`constant` trong interface cũ, ví dụ `balanceOf`, `decimals`, `allowance`. Cũng dùng mã này khi lời gọi tới chính hệ thống của hợp đồng mà không thể dẫn tới mã do người khác viết.

**Cách quyết định, tầng neutral.** Hỏi: *câu lệnh này không có khóa; có đường reentrancy gây hại qua lời gọi này không?*

- `nghi_lo_hong` khi đủ ba điều như `dung` của tầng dương.
- `dung` trong các trường hợp còn lại, ví dụ:
  - hàm theo checks-effects-interactions;
  - lời gọi là `transfer`/`send`;
  - lời gọi chỉ đọc;
  - chỉ chủ hợp đồng gọi được hàm (`onlyOwner` hoặc tương đương) và bên được gọi do chủ đặt.

**Độ tin cậy.** Cột `do_tin_cay` là `chac` hoặc `khong_chac`. Chọn `khong_chac` khi kết luận phụ thuộc điều không thấy trong mã, ví dụ token thật được triển khai là loại nào. Khi đó **bắt buộc** ghi `ghi_chu` nói rõ vì sao không chắc.

**Ghi chú.** Cột `ghi_chu` nên có một câu lý do cho mọi mục không phải `dung`/`chac`. Cột `nguoi_cham` ghi đúng người hoặc tác tử đã chấm. Nếu là tác tử AI thì ghi tên mô hình, ví dụ `AI-1 (Claude Opus 5.5)`.

## 4. Quy trình

1. **Lấy mẫu:** `python -m sbpvd.data.audit sample` ghi `items.csv`, `sample.json`, `sheets/`, `audit_template.csv`.
2. **Chấm thử để thống nhất cách hiểu:** dùng các ví dụ ở Phụ lục B, lấy từ fixture P-02. Không dùng tập test và không tính vào kappa.
3. **Hai lượt chấm độc lập:**
   - lượt 1 ghi `audit_1.csv`, lượt 2 ghi `audit_2.csv`, cùng cột `item_id, ket_qua, do_tin_cay, ghi_chu, nguoi_cham`;
   - người chấm lượt 2 không được xem `audit_1.csv`. Khi người chấm là tác tử AI, hai lượt chạy cùng lúc, mỗi lượt ghi vào thư mục riêng mà lượt kia không được cho biết;
   - `python -m sbpvd.data.audit check <tệp>` phải báo 0 lỗi: đủ 150 mục, không ô trống bắt buộc, mã hợp lệ với tầng, mọi mục `khong_chac` có ghi chú.
4. **Khóa lượt 1:** `python -m sbpvd.data.audit lock data/audit/audit_1.csv` ghi sha256 vào `audit_1.lock.json` **trước** khi đưa `audit_2.csv` vào `data/audit/`. Lệnh `agree` và `report` từ chối chạy nếu `audit_1.csv` đã đổi sau khi khóa.
5. **So hai lượt:** `python -m sbpvd.data.audit agree` ghi `disagreements.csv`.
6. **Phân xử:**
   - người phân xử (không phải hai người chấm) đọc phiếu, hai kết quả và hai ghi chú, rồi ghi `adjudication.csv` với cột `item_id, ket_qua, ly_do, nguoi_phan_xu`;
   - mọi bất đồng đều phải có `ly_do`;
   - mục mà hai lượt trùng nhau thì lấy kết quả chung.
7. **Tổng hợp:** `python -m sbpvd.data.audit report` ghi:
   - `audit_final.csv`;
   - `summary.json`;
   - `results/audit/label-audit.csv` (cho E-05);
   - `docs/reports/label-audit.md`.

## 5. Số liệu

- **Tỷ lệ đúng của từng tầng** = số mục có kết quả cuối `dung` / 75, kèm khoảng Wilson 95%. `loi_anh_xa` được tính là không đúng [ĐX].
- **Tỷ lệ đúng chung** gia trọng theo cỡ tầng: p = Σ_h (N_h / N) · p_h. Khoảng tin cậy lấy bằng bootstrap phân tầng: 2.000 lần lặp, seed 0, lấy lại có hoàn lại trong từng tầng, phân vị 2,5% và 97,5%.
- **Cohen's kappa** giữa lượt 1 và lượt 2, trên 150 mục, theo hai thang:
  - 5 mã kết quả;
  - hai mức: `dung` và không phải `dung`.
- **Khoảng tin cậy của kappa** lấy bằng bootstrap theo mục: 2.000 lần lặp, seed 0. Lần lặp nào có p_e = 1 thì kappa không xác định; lần đó bị bỏ và được đếm lại trong báo cáo.

## 6. Ràng buộc

- Không dùng kết quả chấm để chọn siêu tham số, ngưỡng hay cấu hình. `tests/test_audit.py` khẳng định mã trong `src/sbpvd/train/` không đọc `data/audit` hay `results/audit`.
- E-05 chỉ dùng `results/audit/label-audit.csv` để đánh giá lại mô hình **đã chốt**, trong lệnh chạy chính thức.
- Báo cáo phải ghi rõ người chấm là người hay tác tử AI. Nếu là tác tử AI thì không gọi là "chấm tay", và ghi chỗ khác kế hoạch vào mục 5 của báo cáo việc.

## 7. Ghi chú sau đợt chấm đầu (D-07, D-09)

Các điểm dưới đây không đổi mã kết quả hay số liệu của đợt đầu. Đợt chấm sau nên áp dụng chúng.

**Phiếu sai thì chấm lại mục bị ảnh hưởng.** Ở đợt đầu, hai mục A056 và A116 có hàm nằm trong tệp được import, nhưng phiếu lại trích mã từ tệp chính của đơn vị. Cả hai lượt đều chấm `loi_anh_xa`. Sau khi sửa phiếu (bản sửa lỗi E-03, `sbpvd.eval.graph_source`), mỗi lượt chấm lại hai mục này trong một phiên mới, chỉ với phiếu mới. Lượt 1 chấm lại trước khi khóa. Kết quả cũ được giữ ngoài repo.

**Những chỗ giao thức chưa đủ rõ**, do người phân xử nêu ra:

1. **Đủ ba điều về hình thức nhưng không ai khác bị hại.** Mục 3 liệt kê các trường hợp của `khong_khai_thac` như một danh sách đóng, nhưng phần "Nghĩa" lại đòi reentrancy phải gây hại. Người phân xử theo phần "Nghĩa": vào lại chỉ ảnh hưởng tài sản của chính kẻ gọi lại thì không tính là gây hại (A008, A039, A134).
2. **Token do admin hoặc người triển khai đặt, không rõ loại.** Tiền lệ duy nhất là F12 ở Phụ lục B, thuộc tầng neutral. Người phân xử áp dụng F12 cho cả tầng dương và cho lời gọi lồng qua hợp đồng con của hệ thống (A021, A068), kèm không chắc.
3. **Ranh giới giữa `khong_khai_thac` và `khong_lien_quan`** khi lời gọi đi vào hợp đồng của chính hệ thống mà mã không có trong tệp. Người phân xử chọn mã có tiêu chí kiểm chứng được từ mã đang thấy (A054, A127). Nên thêm thứ tự ưu tiên giữa hai mã này.
4. **Giới hạn vai trò ở tầng dương.** Quy tắc "`onlyOwner` và bên được gọi do chủ đặt" mới chỉ có ở tầng neutral. Hàm tầng dương bị giới hạn vai trò, như `onlyRole(ROLE_AGGREGATOR)` ở A134, thì giao thức chưa nói gì.

## 8. Đợt chấm tràn số (X-04)

Theo `docs/specs/overflow-label-spec.md` mục 11. Công cụ: `python -m sbpvd.data.audit_io` (`src/sbpvd/data/audit_io.py`), tệp chấm ở `data/audit-io/` (không đưa lên Git). Quy trình như mục 4: lấy mẫu, hai lượt độc lập, khóa lượt 1, so hai lượt, phân xử, tổng hợp; các lệnh `sample`, `check`, `lock`, `agree`, `report` tương ứng.

| | |
| --- | --- |
| Tổng thể | Nút câu lệnh không ảo trong `data/splits-io/test.jsonl` của `data-io-v1` |
| Tầng `duong` | Nút nhãn 1: câu lệnh chứa phép đã gỡ khỏi SafeMath (mẫu `stripped`) |
| Tầng `ung_vien` | Nút nhãn 0 có phép `+`, `-`, `*` trần (`arith_ops` khác rỗng) |
| Cỡ mẫu | 50 câu lệnh mỗi tầng, ngẫu nhiên đơn, không hoàn lại; trộn rồi đánh số `T001` … `T100` |
| Seed | `20261217` (hằng `SEED` trong `audit_io.py`) |

Phiếu `data/audit-io/sheets/T###.md` trích mã từ tệp chứa đúng các byte của hàm: tệp biến thể với mẫu `stripped` (mã đã gỡ SafeMath, kèm tên các lời gọi đã gỡ và tệp gốc), tệp `data/raw/<nguồn>/<source_ref>` với mẫu gốc.

**Câu hỏi, cả hai tầng:** *phép `+`, `-`, `*` trần ở câu lệnh được đánh dấu có thể tràn số khi không có SafeMath không?*

| Mã | Nghĩa |
| --- | --- |
| `co_the_tran` | Có giá trị đầu vào hợp lệ làm phép tính tràn, hoặc âm với `-` |
| `da_kiem_tra_truoc` | Không tràn được: giá trị đã được kiểm tra hoặc bị giới hạn trước trong hàm (`require(a >= b)`, cận vòng lặp nhỏ, hằng số, kiểu hẹp được ép lên `uint256`…) |
| `khong_ro` | Không kết luận được từ mã đang thấy, ví dụ phụ thuộc trạng thái do hàm khác đặt |
| `loi_anh_xa` | Dòng được đánh dấu không có phép số học trần, hoặc không khớp mã của hàm |

- Nhãn tự động hợp lý khi kết quả là `co_the_tran` ở tầng `duong`, `da_kiem_tra_truoc` ở tầng `ung_vien`. Báo cáo ghi số mục của từng mã trong từng tầng, kèm khoảng Wilson 95%, và Cohen's kappa giữa hai lượt trên 4 mã.
- `do_tin_cay`, `ghi_chu`, `nguoi_cham` như mục 3. Hướng dẫn ở Phụ lục A dùng được, thay đường dẫn `data/audit/` bằng `data/audit-io/`.
- Kết quả ghi ở `results/x04/audit.json` và `docs/reports/label-audit-io.md`; không dùng để chọn siêu tham số, ngưỡng hay cấu hình.

**Ghi nhận khi chạy (18/12).** Người chấm là tác tử AI như D-07: lượt 1 AI-1, lượt 2 AI-2, mỗi lượt chia hai phiên song song (T001–T050, T051–T100), mỗi phiên chỉ được giao phiếu của mình và ghi kết quả vào một thư mục riêng; phân xử AI-3. Lượt 1 khóa trước khi `audit_2.csv` được đưa vào `data/audit-io/`. Hai lượt bất đồng 8/100 mục. Người phân xử chỉ ra năm chỗ giao thức chưa nói rõ; nên bổ sung trước đợt chấm sau:

1. **Trạng thái do hàm khác, constructor hay hợp đồng ngoài đặt**, không có cận, có thể dẫn tới tràn. Người phân xử chọn `khong_ro` và chỉ chọn `co_the_tran` khi đầu vào của chính lần gọi (tham số, `msg.value`) đủ gây tràn. Hai lượt chấm cũng theo cách này ở phần lớn mục, nhưng không đều. Nên có quy tắc về vai trò đặc quyền như quy tắc `onlyOwner` ở mục 3.
2. **Cận nằm ngoài hàm** (ở hàm gọi, ở setter, ở hợp đồng khác). Mã `da_kiem_tra_truoc` ghi "trong hàm", nên người phân xử chọn `khong_ro` khi cận chỉ có ở ngoài hàm.
3. **Kiểm tra nằm sau phép tính, hoặc giao dịch revert ngay sau khi quay vòng** (ví dụ `assert(a + b >= a)`). Người phân xử không tính là tràn nếu giá trị quay vòng không bao giờ có tác dụng. Hai lượt hiểu ngược nhau ở điểm này; nên bổ sung trước tiên.
4. **Tham số của hàm `internal`**: có được tính là đầu vào như tham số của hàm `external` không.
5. **Tràn dây chuyền**: phép được đánh dấu chỉ tràn vì một phép đã gỡ ở dòng trước đã quay vòng. Người phân xử xét phép được đánh dấu với giá trị nó thực sự nhận được.

## Phụ lục A. Hướng dẫn giao cho người chấm

Dùng nguyên văn khi giao việc chấm, cho người hay cho tác tử AI.

> Bạn chấm nhãn tự động của các câu lệnh Solidity theo `docs/specs/audit-protocol.md` (đọc mục 3). Với mỗi mục trong danh sách được giao:
>
> 1. Đọc phiếu `data/audit/sheets/<mục>.md`. Mở tệp nguồn nếu cần xem khai báo biến, modifier hay hàm được gọi.
> 2. Chọn đúng một mã hợp lệ với tầng của mục. Chọn `chac` hoặc `khong_chac`. Viết `ghi_chu` một câu nói lý do; bắt buộc khi `khong_chac` hoặc khi mã khác `dung`.
> 3. Không đọc tệp chấm của người khác: `audit_1.csv`, `audit_2.csv`, `adjudication.csv`, và mọi tệp kết quả không được giao cho bạn.
> 4. Không đoán theo nhãn tự động. Nhãn tự động chỉ nói nhà phát triển đã đặt khóa ở hàm này (tầng dương) hoặc không (tầng neutral).
>
> Ghi kết quả vào tệp CSV được chỉ định, với cột `item_id,ket_qua,do_tin_cay,ghi_chu,nguoi_cham`.

## Phụ lục B. Ví dụ chấm thử (fixture P-02, không thuộc tập test)

| Fixture, hàm, câu lệnh | Tầng | Mã | Lý do |
| --- | --- | --- | --- |
| F17 `withdrawAll`: `require(msg.sender.call.value(amount)());` | dương | `dung` | `call.value` chuyển đủ gas tới `msg.sender`; `balances[msg.sender] = 0` nằm **sau** lời gọi |
| F17 `withdrawTransfer`: `msg.sender.transfer(amount);` | dương | `khong_khai_thac` | `transfer` chỉ cho 2300 gas; số dư đã bị trừ trước lời gọi |
| F17 `withdrawSend`: `if (!msg.sender.send(amount))` | dương | `khong_khai_thac` | `send` chỉ cho 2300 gas |
| F12 `release`: `token.transfer(to, amount);` | neutral | `nghi_lo_hong`, `khong_chac` | `deposits[to] = 0` nằm sau lời gọi. Nếu token có hook (ERC777) thì gọi lại được. Không chắc vì không biết token thật là loại nào |
| F12 `release` viết lại theo checks-effects-interactions (`deposits[to] = 0` trước `token.transfer`) | neutral | `dung` | Trạng thái đã cập nhật trước lời gọi; không gì bị dùng sau lời gọi |
| Interface 0.4.x khai báo `function balanceOf(address) public returns (uint)` (thiếu `constant`); câu lệnh `uint b = token.balanceOf(this);` mang nhãn 1 | dương | `khong_lien_quan` | Lời gọi chỉ đọc số dư, không trao quyền điều khiển có ý nghĩa cho bên ngoài |
