# Đặc tả SBP chống reentrancy và luật gán nhãn câu lệnh (P-02)

| | |
| --- | --- |
| Mã việc | P-02 |
| Người làm | A – Nhi (tự kiểm tra bằng AI agent, không review chéo) |
| Phiên bản | `sbp-spec-v1` |
| Đặc tả liên quan | [`code-graph-spec.md`](code-graph-spec.md) (P-03, định nghĩa nút), [`model-eval-protocol.md`](model-eval-protocol.md) (P-04, mục 8.1) |
| Fixture | [`tests/fixtures/sbp/`](../../tests/fixtures/sbp/) — 17 tệp `.sol` và [`expected_labels.json`](../../tests/fixtures/sbp/expected_labels.json) |
| Test fixture | [`tests/test_sbp_fixtures.py`](../../tests/test_sbp_fixtures.py) |
| Dùng bởi | D-03 (nhận diện), D-04 (gỡ), D-05 (gán nhãn), S-01 (schema `sample-v1`), G-02/G-04 của B (ánh xạ nhãn vào nút), D-07 (chấm nhãn tay), D-10 (đối chiếu với tác giả) |

Nhãn nguồn dùng trong tài liệu: **[TL]** theo bài báo, kèm trang PDF trong `docs/`; **[NTC]** theo nguồn thứ cấp hoặc mã/dữ liệu công khai của nhóm tác giả; **[ĐX]** nhóm đề xuất; **[CXM]** cần xác minh. Mọi căn cứ được ghi ở sổ căn cứ `docs/evidence-log.md` (P-01).

---

## 1. Căn cứ và phạm vi

**Điều bài báo nói [TL]**

- Ý tưởng xây dữ liệu: đoạn mã được SBP bảo vệ có thể chứa lỗ hổng ở dạng gốc chưa bảo vệ. Vì vậy, định vị và gỡ SBP để khôi phục dạng mã dễ bị tấn công, rồi gán nhãn vulnerable (trang 2, đoạn Method; trang 3).
- Đoạn mã không áp dụng SBP được gán nhãn neutral (trang 3).
- Phát hiện mức câu lệnh được mô hình hóa thành bài toán phân loại nút trên đồ thị mã (trang 4).

**Điều bài báo không cho biết (bản PDF chỉ là trang tóm tắt)**

Danh sách SBP, quy tắc nhận diện và gỡ, câu lệnh nào nhận nhãn. Toàn bộ quy tắc dưới đây vì thế là **[ĐX]**, có tham khảo mẫu `example/` của `sbp_dataset` và mã BSP_SC **[NTC]** (mục 10).

**Phạm vi**

- Chỉ lỗ hổng **reentrancy** [ĐX]. Theo nguồn thứ cấp, bài báo xét 7 loại lỗ hổng [NTC], nên đây là phạm vi rút gọn.
- Hai loại SBP:
  - **R1a**: modifier khóa chống gọi lại.
  - **R1b**: khóa viết thẳng trong thân hàm.
- Mẫu checks-effects-interactions nằm ở phần mở rộng X-03.
- Khóa bằng transient storage (`tstore`/`tload`, solc ≥ 0.8.24) và khóa viết bằng inline assembly nằm ngoài phạm vi.

**Đơn vị dữ liệu**

Mỗi mẫu là **một hàm trong một biến thể của một tệp nguồn**. Nhãn đặt ở từng **câu lệnh**, tức từng nút không ảo trong đồ thị của P-03.

---

## 2. Thuật ngữ

| Thuật ngữ | Nghĩa trong đặc tả này |
| --- | --- |
| Biến khóa | Biến trạng thái (state variable), không `constant`/`immutable`, kiểu `bool` hoặc số nguyên, khai báo trong hợp đồng hoặc hợp đồng cha. |
| Hằng khóa | Literal (`true`, `false`, `0`, `1`, `2`, …) hoặc biến `constant` có giá trị literal. |
| CHECK(v) | Câu lệnh chặn thực thi khi khóa đang đóng. Có các dạng: `require(E)` / `require(E, msg)`; `assert(E)`; `if (E) { revert…; }` / `if (E) revert(…);` / `if (E) throw;`. Trong đó E chỉ đọc v: `!v`, `v`, `v == c`, `v != c`, `c == v`, `c != v`, với c là hằng khóa. |
| SET(v) | Phép gán `v = c` bằng hằng khóa, nằm ở một ExpressionStatement. |
| RESET(v) | Phép gán `v = c'` bằng hằng khóa, với `c' ≠ c` của SET(v). `delete v` được coi là gán giá trị mặc định (`false` hoặc `0`) [ĐX, bổ sung ở D-03]. |
| INC(v) | `v += 1`, `v++`, `++v` hoặc `v = v + 1`. |
| Câu lệnh cấp cao | Câu lệnh là nút trong đồ thị P-03. Với `if`, `while`, `for`, `do-while`, `try`, nút chỉ gồm phần đầu (điều kiện, khởi tạo, cập nhật, lời gọi của `try`); thân là các nút riêng. |
| Lời gọi ra ngoài | Lời gọi thuộc một trong các loại ở mục 6.1. |

---

## 3. R1a — modifier khóa chống gọi lại

### 3.1. Điều kiện nhận

Một hàm F có SBP R1a khi F có một `ModifierInvocation` M thỏa cả 4 điều kiện dưới đây [ĐX]:

1. **Giải tham chiếu được:** `referencedDeclaration` của M trỏ tới một `ModifierDefinition` D. D có thể nằm trong hợp đồng của F hoặc trong hợp đồng cha. Nếu D bị ghi đè (`override`), lấy bản của hợp đồng dẫn xuất cuối cùng.
2. **D có đúng một `_`** (`PlaceholderStatement`) ở cấp cao nhất của thân D. Gọi phần trước `_` là PRE, phần sau `_` là POST.
3. **Thân D có mẫu khóa**, theo một trong hai dạng:
   - **Dạng cờ (`flag`):** PRE chứa CHECK(v), sau đó là SET(v); POST chứa RESET(v), trên cùng một biến khóa v.
   - **Dạng bộ đếm (`counter`, kiểu OpenZeppelin 2.x):**
     - PRE chứa INC(v);
     - PRE chứa `uint… x = v` (biến cục bộ x);
     - POST chứa CHECK dạng `require(x == v)` hoặc `require(v == x)`.
     - Biến thể dYdX [ĐX, bổ sung ở D-03]: PRE chứa `uint… x = v + 1` rồi `v = x`; POST giống trên.
4. **Theo hàm trợ giúp:** nếu PRE hoặc POST chứa câu lệnh chỉ gồm một lời gọi hàm nội bộ (`private`/`internal`, cùng cây kế thừa, không đối số), thay câu lệnh đó bằng thân hàm được gọi rồi kiểm tra lại điều kiện 3. Ví dụ là `_nonReentrantBefore()` / `_nonReentrantAfter()` của OpenZeppelin 4.9/5.x. Tối đa **2 cấp** [ĐX]. Các hàm trợ giúp này được ghi lại (`helpers`) để loại khỏi tập mẫu (mục 8, `sbp_helper`).

**CHECK phải chặn thật** [ĐX, bổ sung ở D-03]. Với dạng cờ, điều kiện của CHECK phải cho đi tiếp khi v mang giá trị của RESET, và phải chặn khi v mang giá trị của SET. Ví dụ `require(!locked); locked = true; … locked = false;` đạt. `require(locked); locked = true; …` không đạt, lý do `check_does_not_block`. Với `require`/`assert`, "đi tiếp" là E đúng; với `if (E) revert…`, "đi tiếp" là E sai. Cách nhận này không phụ thuộc giá trị khởi tạo của biến khóa, nên cờ ngược nghĩa kiểu OpenZeppelin 3.x (`_notEntered = true` khi chưa vào) vẫn được nhận.

**Tên modifier không được dùng làm tiêu chí.**
- `nonReentrant` không có mẫu khóa sẽ bị từ chối.
- `noReentrancy`, `lock`, `mutex` có mẫu khóa vẫn được nhận.

Tên chỉ dùng để lọc nhanh và để thống kê "tên giống khóa nhưng bị từ chối" trong D-03.

D có thể chứa thêm câu lệnh khác, ví dụ kiểm tra quyền. Khi gỡ M thì các câu lệnh đó cũng mất. Đây là hạn chế đã biết (mục 11).

### 3.2. Lý do từ chối (D-03 ghi vào `sbp_hits.jsonl`)

| `reject_reason` | Khi nào | Fixture |
| --- | --- | --- |
| `unresolved_modifier` | Không giải được `referencedDeclaration` | — |
| `placeholder_count` | Thân modifier có 0 hoặc ≥2 `_` ở cấp cao nhất | — |
| `no_lock_pattern` | Không có CHECK/SET/INC trên biến trạng thái nào | F03 `nonReentrant` |
| `no_lock_check` | PRE có SET, POST có RESET, nhưng không có CHECK [ĐX, bổ sung ở D-03] | — |
| `lock_not_released` | Có CHECK và SET nhưng POST không có RESET | F03 `oneShot` |
| `check_does_not_block` | Có CHECK, SET, RESET nhưng CHECK không chặn khi khóa đóng (mục 3.1) [ĐX, bổ sung ở D-03] | — |
| `lock_var_not_state` | Biến được kiểm tra không phải biến trạng thái, ví dụ phần tử mapping (`busy[msg.sender]`) hay trường struct | — |
| `assembly_lock` | Khóa viết bằng inline assembly có ghi storage (`sstore`/`tstore`) hoặc transient storage [ĐX, siết ở D-03] | — |

**Ghi vào `sbp_hits.jsonl`** [ĐX, bổ sung ở D-03]. Modifier được nhận luôn được ghi. Modifier bị từ chối chỉ được ghi khi có dấu hiệu khóa (lý do khác `no_lock_pattern`), hoặc khi tên khớp `sbp.lock_name_pattern` trong `configs/data.yaml`. Nhờ vậy `onlyOwner` không được ghi, còn `nonReentrant` không khóa (F03) vẫn được ghi.

### 3.3. Thao tác gỡ R1a (D-04)

- Xóa đúng **byte span của `ModifierInvocation`** M trong phần đầu của F, cùng khoảng trắng liền trước nó. Khoảng trắng ở đây chỉ gồm dấu cách và tab, không gồm xuống dòng, để không kéo một chú thích `//` ở dòng trên nuốt mất phần còn lại của dòng [ĐX, bổ sung ở D-04]. Không xóa định nghĩa modifier và không xóa biến khóa, để các hàm khác vẫn biên dịch được.
- Một biến thể `strip-R1a` của một tệp gỡ **mọi** lời gọi modifier R1a đã được nhận trong tệp đó [ĐX].
- Kiểm chứng (D-04): biến thể phải biên dịch được với cùng phiên bản solc. So sánh AST của F trước và sau khi gỡ chỉ được khác ở danh sách `modifiers`. D-04 so AST của **mọi tệp** trong đơn vị biên dịch, sau khi bỏ id, vị trí và các trường chứa id (`referencedDeclaration`, `scope`, `sourceUnit`, `superFunction`, `*Location`, …; danh sách ở `_DROP_KEYS` trong `sbp_strip.py`) [ĐX, bổ sung ở D-04].

---

## 4. R1b — khóa nội tuyến trong thân hàm

### 4.1. Điều kiện nhận

Hàm F có SBP R1b khi các **câu lệnh cấp cao nhất** trong thân F (không xét câu lệnh lồng trong `if`/vòng lặp) thỏa cả 4 điều kiện [ĐX]:

1. Có CHECK(v) ở vị trí i và SET(v) ở vị trí j, với i < j. Không câu lệnh nào trước j chứa lời gọi ra ngoài.
2. Có RESET(v) ở vị trí k, với k > j. RESET là câu lệnh cuối cùng, hoặc chỉ đứng trước một `return`/`emit`.
3. v là biến khóa (mục 2).
4. Có ít nhất một lời gọi ra ngoài giữa j và k. Nếu không, hàm vẫn được nhận R1b nhưng sẽ bị loại ở mục 8 với lý do `no_external_call`.

| `reject_reason` | Khi nào | Fixture |
| --- | --- | --- |
| `no_lock_check` | Chỉ có SET/RESET, không có CHECK (không chặn gọi lại) | F08 `batchPay` |
| `lock_not_released` | Có CHECK, SET nhưng không có RESET ở cấp cao nhất | — |
| `nested_lock` | Khóa nằm lồng trong `if`/vòng lặp | — |
| `reset_not_last` | Sau RESET còn câu lệnh khác ngoài `return`/`emit` (điều kiện 2) [ĐX, bổ sung ở D-03] | — |
| `call_before_lock` | Có lời gọi ra ngoài trước SET (điều kiện 1) [ĐX, bổ sung ở D-03] | — |
| `check_does_not_block` | CHECK không chặn khi khóa đóng, như mục 3.1 [ĐX, bổ sung ở D-03] | — |
| `lock_var_not_state` | Biến khóa không phải biến trạng thái, ví dụ `busy[msg.sender]` (điều kiện 3) [ĐX, bổ sung ở D-03] | — |
| `no_lock_pattern` | Có CHECK và phép gán nhưng không theo thứ tự nào ở trên [ĐX, bổ sung ở D-03] | — |

Sau RESET được phép có nhiều `emit` rồi một `return` [ĐX, bổ sung ở D-03]. Cũng như R1a, CHECK phải chặn thật.

**Ghi vào `sbp_hits.jsonl`** [ĐX, bổ sung ở D-03]. Một biến v là ứng viên R1b khi thân hàm, kể cả phần lồng bên trong, gán cho v hai hằng khóa khác nhau, hoặc vừa có CHECK(v) vừa có phép gán hằng khóa cho v. Ứng viên bị từ chối chỉ được ghi khi có hai phép gán khác nhau, hoặc khi tên v khớp `sbp.lock_name_pattern`. Nhờ vậy các cờ dùng một lần như `require(!initialized); initialized = true;` không làm đầy tệp kết quả.

### 4.2. Thao tác gỡ R1b (D-04)

- Xóa nguyên **3 câu lệnh** CHECK, SET, RESET theo byte span. Với dạng `if (v) { revert(); }`, xóa cả câu lệnh `if`.
- solc (0.4 đến 0.8) không tính dấu `;` cuối vào `src` của câu lệnh biểu thức. Vì vậy D-03 ghi `removed_src` đã nới thêm `;` theo sau, để xóa xong không còn sót `;`.
- Biến thể `strip-R1b` gỡ mọi khóa R1b đã nhận trong tệp.
- Kiểm chứng: biên dịch lại được. AST của F chỉ mất đúng 3 câu lệnh đó; mọi câu lệnh còn lại giữ nguyên thứ tự và nội dung.

### 4.3. Đầu ra của D-03: `data/sbp_hits.jsonl` (`sbp-hits-v1`) [ĐX, bổ sung ở D-03]

Lệnh `python -m sbpvd.data.sbp_detect batch` sinh tệp này. Mỗi dòng ứng với một hàm được xét (mục 5) có ít nhất một ứng viên được ghi. Tệp sắp theo (`source_dataset`, `source_ref`, hợp đồng, vị trí hàm).

| Trường | Nghĩa |
| --- | --- |
| `schema_version` | `"sbp-hits-v1"` |
| `source_dataset`, `contract_uid`, `source_ref`, `local_path`, `sha256` | Tệp chứa hàm, lấy theo `data/compiled/status.csv` (D-02) |
| `unit_path`, `solc_version`, `compile_key` | Đơn vị biên dịch, phiên bản và khóa cache của D-02 đã dùng. Mọi `src` dưới đây tính theo chỉ số tệp của đơn vị này |
| `file` | Tên nguồn của tệp trong đơn vị biên dịch |
| `contract`, `contract_abstract`, `function`, `function_src`, `function_line`, `visibility`, `state_mutability` | Hàm. `function` theo quy ước P-03 mục 1 |
| `sbp[]` | Các ứng viên, xem bảng dưới |

| Trường của `sbp[]` | R1a | R1b |
| --- | --- | --- |
| `type`, `name` | `"R1a"`, tên modifier | `"R1b"`, tên biến khóa |
| `accepted`, `pattern`, `reject_reason` | `pattern` ∈ `flag`, `flag-via-helpers`, `counter` khi được nhận; `reject_reason` theo mục 3.2 khi bị từ chối | `pattern` = `flag`; `reject_reason` theo mục 4.1 |
| `removed_src` | `src` của `ModifierInvocation`, dùng làm `sbp[].removed_src` của `sample-v1` | Mảng 3 `src` (CHECK, SET, RESET), đã gồm `;`; `null` nếu bị từ chối |
| `line` | Dòng của lời gọi modifier | Dòng của CHECK, hoặc của câu lệnh khóa đầu tiên nếu bị từ chối (`anchor_src`) |
| `lock_var`, `lock_var_src` | Biến khóa và `src` khai báo của nó | như R1a |
| Riêng R1a | `modifier_src`, `modifier_line`, `modifier_file`, `modifier_contract`; `helpers[]` gồm `{contract, function, src}`; `overridden: true` khi bản ghi đè ở hợp đồng dẫn xuất khác với khai báo tĩnh | — |
| Riêng R1b | — | `external_call_inside`: có lời gọi ra ngoài giữa SET và RESET không. `false` thì D-05 loại hàm với lý do `no_external_call` |

Một hàm có thể có nhiều ứng viên được nhận, ví dụ cả R1a và R1b (F13 `guardedTwice`). D-05 quyết định loại hàm ở mục 8.

---

## 5. Biến thể và tập mẫu

| `variant` | Sinh từ | Hàm trở thành mẫu |
| --- | --- | --- |
| `stripped` | Biến thể `strip-R1a` hoặc `strip-R1b` của tệp | Chỉ những hàm vừa được gỡ SBP loại tương ứng |
| `original_unguarded` | Tệp gốc | Những hàm **không** có SBP nào được nhận |

**Không đưa hàm gốc có khóa vào tập mẫu** [ĐX]. Đồ thị P-03 không chứa modifier, nên với R1a, đồ thị của hàm gốc trùng hoàn toàn với đồ thị sau khi gỡ. Nếu đưa vào, cùng một đồ thị sẽ mang hai nhãn khác nhau.

Với R1b thì đồ thị gốc có khác, vì còn 3 câu lệnh khóa. Nhóm vẫn bỏ hàm gốc để hai loại SBP được xử lý giống nhau.

**Phạm vi hàm được xét (universe)**

| Có / không | Loại hàm | Ghi chú |
| --- | --- | --- |
| Xét | `FunctionDefinition` có thân, `kind` ∈ {`function`, `fallback`, `receive`}, trong hợp đồng `contractKind = contract` (kể cả `abstract`) | — |
| Không xét | `constructor` | `reason: constructor`. Không thể gọi lại vào mã chưa được triển khai. |
| Không xét | Hàm trong `library` | `reason: in_library`. Mã thư viện lặp lại nhiều; các hàm bọc được xử lý ở mục 6.1. |
| Không xét | Hàm trong `interface` | Không có thân. |

---

### 5.1. Đầu ra của D-04: `data/variants/` (`sbp-variant-v1`) [ĐX, bổ sung ở D-04]

- `data/variants/variants.jsonl`: một dòng cho mỗi biến thể, tức mỗi (đơn vị biên dịch, tệp, loại SBP) có SBP được nhận.
- `data/variants/files/<variant_id>/<tên tệp>`: nội dung tệp sau khi gỡ.
- Không chép cả dự án. Muốn biên dịch biến thể thì biên dịch đơn vị gốc `unit_path` và thay nội dung tệp `file` bằng tệp biến thể; hàm `compile_variant(rec)` trong `sbpvd.data.sbp_strip` làm việc này.

| Trường | Ý nghĩa |
| --- | --- |
| `schema_version` | `sbp-variant-v1` |
| `variant_id` | 16 ký tự hex đầu của sha256(`unit_path`, `file`, loại) |
| `variant`, `sbp_type` | `strip-R1a` / `R1a` hoặc `strip-R1b` / `R1b` |
| `source_dataset`, `contract_uid`, `source_ref`, `local_path`, `sha256` | Chép từ `sbp_hits.jsonl` (của tệp chứa hàm) |
| `unit_path`, `file`, `solc_version` | Đơn vị biên dịch, tên nguồn của tệp bị sửa, phiên bản solc |
| `removed_src` | Mọi span đã xóa, theo vị trí byte trong tệp **gốc** |
| `functions[]` | Mỗi hàm được gỡ: `contract`, `function`, `function_src` (tệp gốc), `function_src_variant` (tệp biến thể), `names`, `removed_src` |
| `variant_path`, `variant_sha256`, `variant_compile_key`, `removed_bytes` | Tệp biến thể, sha256 của nó, khóa cache biên dịch của D-02, số byte đã xóa |
| `status`, `reason` | `ok`, `strip_compile_failed`, `ast_diff_mismatch` hoặc `strip_error`; `reason` mô tả lỗi. D-05 chỉ dùng `ok`; các trạng thái khác ứng với `excluded_reason` cùng tên ở mục 8 |

## 6. Luật nhãn L1

**L1 [ĐX]:** trong một mẫu `stripped`, mỗi **câu lệnh cấp cao chứa ít nhất một lời gọi ra ngoài** (mục 6.1) được gán **1**. Mọi câu lệnh khác của hàm đó, và mọi câu lệnh của mẫu `original_unguarded`, được gán **0** (`default_label = 0`).

> Neutral **không** có nghĩa là đã chứng minh an toàn. Nhãn 1 **không** có nghĩa là chắc chắn khai thác được. Nhãn 1 chỉ nói rằng nhà phát triển đã thấy câu lệnh này cần khóa.

### 6.1. Lời gọi ra ngoài và `call_kind`

Xác định bằng thông tin kiểu trong AST (`typeDescriptions`, `referencedDeclaration`), không dựa vào tên biến.

| `call_kind` | Nhận diện trên AST | Ví dụ | Fixture |
| --- | --- | --- | --- |
| `external-call` | `FunctionCall` có `expression` là `MemberAccess`. Biểu thức gốc có kiểu `contract`/`interface`; hàm được gọi là `external`/`public` và **không** `view`/`pure`. | `token.transfer(to, x)`, `vault.pay(a, x)` | F01–F14, F16 `tryPay` |
| `low-level-call` | `MemberAccess.memberName == "call"` trên kiểu `address`, không kèm value | `target.call(data)` | F15 `execute` |
| `low-level-call-value` | `call` kèm value: `FunctionCallOptions` có `value` (≥ 0.6.2), hoặc `.call.value(x)(…)` (≤ 0.6) | `msg.sender.call{value: x}("")`, `msg.sender.call.value(x)()` | F15, F17 |
| `delegatecall` | `memberName == "delegatecall"` (và `callcode` ở 0.4.x) trên `address` | `impl.delegatecall(data)` | F15 `delegate` |
| `send` | `memberName == "send"` trên `address`/`address payable` | `payable(a).send(x)` | F15, F17 |
| `transfer` | `memberName == "transfer"` trên **kiểu `address`** (không phải `transfer` của token) | `payable(a).transfer(x)`, `msg.sender.transfer(x)` (0.4.x) | F15, F17 |
| `wrapper` | Lời gọi tới hàm bọc trong **danh sách cấu hình** (mục 6.2), gọi trực tiếp hoặc qua `using … for` | `to.sendValue(x)`, `token.safeTransfer(to, x)` | F16 |

**Không tính là lời gọi ra ngoài** [ĐX]:

| Trường hợp | Lý do | Fixture |
| --- | --- | --- |
| Lời gọi hàm `view`/`pure` (từ 0.5 được biên dịch thành `STATICCALL`) và `staticcall` | Bên được gọi không thể sửa trạng thái. Reentrancy chỉ-đọc (read-only reentrancy) nằm ngoài phạm vi. | F06 `sweep`, F08, F14 |
| `this.f()`, `super.f()` | Gọi tới chính hợp đồng | F13 `refresh` |
| `new C(...)` | Tạo hợp đồng mới | — |
| Hàm dựng sẵn và precompile (`keccak256`, `ecrecover`, `sha256`, …), sự kiện | Không gọi ra hợp đồng khác | — |
| Lời gọi hàm nội bộ hoặc hàm thư viện không nằm trong danh sách hàm bọc | Không theo phân tích liên thủ tục | F13 `claim` |

**Một câu lệnh có nhiều lời gọi ra ngoài** được gán **một** nhãn 1. `call_kind` lấy theo lời gọi đứng đầu theo thứ tự byte trong mã nguồn. Có thể thêm trường tùy chọn `call_count` (F14).

**`call_kind` cho mọi câu lệnh** (yêu cầu của P-04 mục 8.1 và P-03 mục 6.2) [ĐX]:

- Bộ nhận diện ở bảng trên được áp cho **mọi** nút câu lệnh của mọi mẫu, kể cả câu lệnh nhãn 0 trong hàm `stripped` và mọi câu lệnh của mẫu `original_unguarded`. Câu lệnh không có lời gọi ra ngoài có `call_kind = null`.
- Phạm vi xét là cây con của chính nút theo P-03: nút phần đầu chỉ xét phần đầu, câu lệnh trong thân là nút riêng (giống mục 6.3).
- D-05 xuất kết quả này vào `sample-v1` (trường `statement_calls`, mục 13). G-04 chép sang `nodes[].call_kind`. Nếu G-04 tự tính thì phải gọi đúng hàm nhận diện của D-05, không viết lại.
- Bất biến kiểm tra được: trong mẫu `stripped`, câu lệnh có nhãn 1 khi và chỉ khi `call_kind ≠ null`. Trong mẫu `original_unguarded`, mọi câu lệnh có nhãn 0 dù `call_kind` có thể khác `null`. Đây chính là tập ứng viên ở P-04 mục 7.2.

### 6.2. Danh sách hàm bọc mặc định [ĐX]

Đặt trong `configs/data.yaml` (khóa `sbp.wrappers`). Danh sách được so khớp theo **tên thư viện hoặc hợp đồng chứa hàm** và **tên hàm**, sau khi đã giải `referencedDeclaration`:

| Thư viện / hợp đồng | Hàm |
| --- | --- |
| `Address` | `sendValue`, `functionCall`, `functionCallWithValue`, `functionDelegateCall` |
| `SafeERC20` | `safeTransfer`, `safeTransferFrom`, `safeApprove`, `safeIncreaseAllowance`, `safeDecreaseAllowance`, `forceApprove` |
| `SafeTransferLib` (solmate), `TransferHelper` (Uniswap) | `safeTransferETH`, `safeTransfer`, `safeTransferFrom`, `safeApprove` |
| `ERC721` (hàm nội bộ) | `_safeMint`, `_safeTransfer` (gọi `onERC721Received`) |

Danh sách sẽ được bổ sung trong D-05 khi khảo sát corpus. Mọi thay đổi ghi vào báo cáo của D-05 kèm số lời gọi bị ảnh hưởng.

### 6.3. Nhãn đặt ở nút nào (ánh xạ cho B)

Nhãn luôn đặt ở **nút câu lệnh chứa lời gọi**, tính theo định nghĩa nút của P-03. Nút này được tìm bằng `enclosing_statement(call_src)` của G-02 [ĐX]:

| Vị trí lời gọi | Nút mang nhãn 1 | Fixture |
| --- | --- | --- |
| Câu lệnh biểu thức, khai báo biến, `return`, `emit`, `require(...)` | Chính câu lệnh đó (span phủ mọi dòng nếu câu lệnh trải nhiều dòng) | F01, F10, F11 |
| Điều kiện `if` / `while` / `do-while` | Nút phần đầu của `if` / `while`; câu lệnh trong thân **không** mang nhãn | F09, F17 `withdrawSend` |
| Phần khởi tạo / điều kiện / cập nhật của `for` | Nút phần đầu của `for` | — |
| Thân vòng lặp | Câu lệnh trong thân; phần đầu vòng lặp **không** mang nhãn | F14 |
| Lời gọi trong `try <call>` | Nút phần đầu của `try` | F16 `tryPay` |
| Trong inline assembly (`call`, `delegatecall`, …) | Không gán nhãn; loại cả hàm (mục 8, `assembly_external_call`) | — |

**Nguồn sự thật** là byte span `src` của solc.
- `sample-v1` ghi `stmt_src` là `src` của **nút câu lệnh** theo P-03. Với nút điều khiển, đó là `src` của phần đầu (biểu thức điều kiện, hoặc `externalCall` của `try`).
- Fixture viết tay dùng số dòng và đoạn mã để người đọc kiểm tra. `tests/test_sbp_fixtures.py` xác nhận mỗi cặp (dòng đầu, dòng cuối) khớp một nút AST thật trên mọi phiên bản solc đã ghi.
- `node_part` trong fixture nhận một trong các giá trị `statement`, `if-header`, `while-header`, `do-while-header`, `for-header`, `try-header`. Các giá trị này ứng với dòng tương ứng ở bảng mục 2.1 của P-03.
- `Block` và `UncheckedBlock` bị P-03 làm phẳng nên không bao giờ mang nhãn. `InlineAssembly` là nút mờ, mang nhãn 0, và hàm có lời gọi bên trong assembly bị loại (mục 8).

**Hàm không có trong `samples`** (constructor, hàm thư viện, hàm bị loại ở mục 8) không có nhãn. P-03 vẫn có thể dựng đồ thị cho các hàm này, nhưng G-04 không được đưa đồ thị đó vào dữ liệu huấn luyện hay đánh giá. Ngược lại, nếu P-03 bỏ qua một hàm có trong `samples` (`too_many_nodes`, `empty_body`), G-04 bỏ mẫu đó và ghi lý do lấy từ `skipped.jsonl`.

---

## 7. Neutral và `neutral_source`

| `neutral_source` | Nghĩa | Fixture |
| --- | --- | --- |
| `unguarded_in_sbp_contract` | Hàm không có SBP, nhưng hợp đồng dẫn xuất cuối cùng chứa nó có ≥1 hàm có SBP được nhận (kể cả SBP kế thừa). Nhà phát triển biết về reentrancy nhưng không khóa hàm này. | F01, F02, F05–F08, F13, F15, F17 |
| `contract_without_sbp` | Hợp đồng không có SBP nào được nhận. Bao gồm hợp đồng chỉ có modifier "tên giống khóa" bị từ chối. | F03, F12 |

Cách tính trong D-05 [ĐX]: gọi S là tập hợp đồng khai báo ít nhất một hàm có SBP được nhận, trong cùng đơn vị biên dịch. Một hợp đồng D "có SBP" nếu `linearizedBaseContracts` của D giao với S khác rỗng. Hàm khai báo ở hợp đồng C mang `unguarded_in_sbp_contract` nếu có một hợp đồng D có SBP mà C nằm trong `linearizedBaseContracts` của D (kể cả D = C). Hợp đồng dẫn xuất nằm ở đơn vị biên dịch khác không được xét.

Trường này dùng để phân tích nhiễu nhãn trong D-08, ví dụ tỷ lệ câu lệnh có lời gọi ra ngoài trong từng nhóm neutral.

---

## 8. Ca bị loại

D-05 ghi các ca bị loại vào log, kèm `excluded_reason`. Chúng không vào `samples`. Log là `data/samples/excluded.jsonl`, mỗi dòng gồm `contract_uid`, `source_dataset`, `source_ref`, `unit_path`, `file`, `contract`, `function`, `function_src` (tệp gốc), `sbp_types`, `excluded_reason`, `detail` [ĐX, bổ sung ở D-05].

Thứ tự xét [ĐX, bổ sung ở D-05]:
- Hàm có SBP được nhận: `multiple_sbp_kinds`, rồi trạng thái biến thể của D-04, rồi các bước chung.
- Hàm không có SBP: `sbp_helper`, rồi `reachable_from_guarded`, rồi các bước chung.
- Các bước chung: `assembly_external_call`, rồi lý do bỏ qua của G-02, rồi `no_external_call` (chỉ với `stripped`).

| `excluded_reason` | Khi nào | Fixture |
| --- | --- | --- |
| `no_external_call` | Hàm `stripped` không còn câu lệnh nào mang nhãn 1, ví dụ lời gọi ra ngoài nằm trong hàm nội bộ | F13 `setFee`, `claim` |
| `multiple_sbp_kinds` | Hàm có cả R1a và R1b, hoặc ≥2 modifier khóa khác nhau | F13 `guardedTwice` |
| `sbp_helper` | Hàm là phần cài đặt của SBP (hàm trợ giúp ở mục 3.1, điều kiện 4) | F04 |
| `reachable_from_guarded` | Hàm `internal`/`private` được gọi trực tiếp từ một hàm có SBP. Nếu để neutral thì lời gọi ra ngoài bên trong nó mang nhãn 0, dù thực tế đã được khóa ở hàm gọi. | F13 `_pay` |
| `assembly_external_call` | Thân hàm có inline assembly chứa `call`/`delegatecall`/`callcode`/`staticcall` | — |
| `strip_compile_failed` | Biến thể không biên dịch được (D-04) | — |
| `ast_diff_mismatch` | So sánh AST trước và sau khi gỡ thấy khác ngoài phần đã gỡ (D-04) | — |
| `unsupported_construct` | Hàm chứa cấu trúc mà P-03 không hỗ trợ và đánh dấu bỏ | — |
| `empty_body`, `too_many_nodes` | G-02 bỏ qua hàm (thân rỗng, hoặc nhiều hơn `max_statements` nút) nên không có nút để gán nhãn [ĐX, bổ sung ở D-05] | — |
| `variant_missing` | Không tìm thấy biến thể hoặc không tìm lại được hàm trong biến thể (lỗi nội bộ; mong đợi bằng 0) [ĐX, bổ sung ở D-05] | — |
| `duplicate_sample_id` | Hai hàm cho cùng `sample_id` kể cả khi đã thêm `@<byte đầu>` (cùng tên hợp đồng, cùng vị trí, ở hai tệp của một `contract_uid`) [ĐX, bổ sung ở D-05] | — |
| `function_named_constructor` | solc 0.4.x: hàm thường đặt tên `constructor` (không phải hàm dựng; ai cũng gọi được). `sample-v1` không cho `function = constructor` [ĐX, bổ sung ở D-05] | — |

---

## 9. Ngưỡng dữ liệu tối thiểu để đi tiếp (khảo sát ở D-01, chốt ở I-02)

[ĐX] Đo **sau khi lọc trùng hàm** (hash chuỗi token AST đã chuẩn hóa). Nếu D-06 chưa có, dùng hash văn bản thân hàm đã bỏ chú thích và khoảng trắng.

| Chỉ số | Ngưỡng tối thiểu | Lý do |
| --- | --- | --- |
| Hàm `stripped` có ≥1 nhãn 1 | **≥ 300** | Tập test 15% còn ≈45 hàm dương, đủ để tính F1 với khoảng tin cậy có ý nghĩa |
| Số hợp đồng gốc khác nhau chứa các hàm trên | ≥ 100 | Chia theo nhóm (D-06) không dồn một hợp đồng lớn vào một tập |
| Hàm neutral | ≥ 3 × số hàm `stripped` | Giữ tỷ lệ lớp gần thực tế, đủ để lấy mẫu D-07 |
| Câu lệnh mang nhãn 1 | ≥ 400 | Đơn vị đánh giá chính là câu lệnh |

**Nếu không đạt:**
1. Bổ sung nguồn hợp đồng khác ở D-01, ví dụ SmartBugs-wild hoặc hợp đồng đã xác minh trên Etherscan có giấy phép phù hợp.
2. Nới danh sách hàm bọc (mục 6.2).
3. Báo nhóm trước khi hạ ngưỡng. Mọi thay đổi ngưỡng ghi vào báo cáo D-01, nhãn ĐX.

---

## 10. Khác biệt giữa L1 và cách làm của nhóm tác giả [NTC]

Căn cứ:
- `example/0x37d299eF…/sample/GreenVesting-release-1450/` trong [`sbp_dataset`](https://github.com/smartcontract-detect-yzu/sbp_dataset), gồm `sbp_info.json` và `statement_ast_infos.json`. Đã tải và đọc trực tiếp khi viết đặc tả này.
- Mã [`BSP_SC`](https://github.com/smartcontract-detect-yzu/BSP_SC), theo kết quả xác minh ở mục A.6 của kế hoạch.

Đây là dữ liệu và mã của nhóm tác giả, chưa đối chiếu được với toàn văn bài báo.

| Khía cạnh | Nhóm tác giả (mẫu `example/`) | Nhóm (L1) |
| --- | --- | --- |
| Loại SBP | Nhiều loại trong cùng một hàm. `sbp_info.json` của `release` liệt kê `onlyOwner`, `nonReentrant`, 7 lời gọi `SafeMath` (`add`/`mul`/`sub`) và `SafeERC20.safeTransfer` | Chỉ R1a và R1b chống reentrancy |
| Đơn vị gắn SBP | `expr_id` của nút biểu thức. `nonReentrant` gắn với `ModifierInvocation` (id 1359) | `ModifierInvocation` (R1a), hoặc 3 câu lệnh khóa (R1b) |
| Nhãn của `nonReentrant` | Ở **nút ảo `v_modifier`** (`vul: 1`, `vul_type: {"1449": "nonReentrant"}`), không ở câu lệnh gọi ra ngoài | Ở **câu lệnh chứa lời gọi ra ngoài** của hàm đã gỡ khóa |
| Câu lệnh gọi `safeTransfer` | Nhãn 1, loại "low-level call", vì SafeERC20 tự là một SBP | Nhãn 1, `call_kind: wrapper`, **chỉ khi** hàm có khóa reentrancy. Trong hàm không khóa thì nhãn 0. |
| `onlyOwner` | Có trong `sbp_info.json`, nhưng không nút nào mang nhãn `onlyOwner` trong `statement_ast_infos.json` | Bỏ qua |
| Câu lệnh SafeMath | Nhãn 1, loại `SafeMath`. Với lời gọi trong điều kiện `if`, nhãn ở nút `IfStatement` (id 1419) | Ngoài phạm vi cốt lõi (X-04) |
| Nút của đồ thị hàm | 16 nút cho `release`: 14 câu lệnh, `ENTRY_POINT`, `v_modifier`. 7 nút mang nhãn 1 | Câu lệnh + ENTRY/EXIT, không có modifier (P-03) |
| Thân modifier | Tách tại `_` và chèn quanh thân hàm (BSP_SC) | Không đưa vào đồ thị |
| Đẩy nhãn lên câu lệnh chứa biểu thức | Có, ví dụ biểu thức `add` trong điều kiện → nút `IfStatement` | Có, cùng nguyên tắc (mục 6.3) |
| Neutral | Câu lệnh `vul: 0` trong cùng hàm có SBP | Mọi câu lệnh của hàm không có SBP, và các câu lệnh không gọi ra ngoài trong hàm đã gỡ |

**Hệ quả:**
- Không thể so trực tiếp chỉ số giữa hai cách, vì đơn vị nhãn khác nhau (nút `v_modifier` so với câu lệnh lời gọi).
- D-10 đo mức trùng trên các hàm có trong cả hai bộ dữ liệu.
- X-07 thử cách của tác giả.

---

## 11. Hạn chế đã biết của luật nhãn

1. **Nhãn theo ý định của nhà phát triển, không theo khả năng khai thác.**
   - Lời gọi `transfer`/`send` (2300 gas) gần như không thể bị gọi lại, nhưng vẫn mang nhãn 1 khi hàm có khóa.
   - Ngược lại, hàm neutral có thể có lỗ hổng thật (F12 `release`).
2. **Không phân tích liên thủ tục.**
   - Lời gọi ra ngoài trong hàm nội bộ không được gán nhãn ở hàm gọi. Hàm gọi bị loại (`no_external_call`); hàm nội bộ bị loại (`reachable_from_guarded`).
   - Hai luật này làm giảm số mẫu. D-05 ghi lại số bị loại.
3. **Gỡ R1a cũng gỡ mọi câu lệnh khác trong modifier**, ví dụ kiểm tra quyền viết chung trong modifier khóa. AST của hàm vẫn chỉ khác ở danh sách modifier.
4. **Đồ thị không chứa modifier.** Mô hình không thấy khóa; demo phải nêu rõ điều này.
5. **Danh sách hàm bọc và loại trừ `view`/`pure` là lựa chọn của nhóm.** Đổi các danh sách này làm đổi phân bố nhãn, nên phải ghi vào báo cáo D-05.

---

## 12. Bộ fixture

17 tệp. Mỗi tệp biên dịch được với 2 phiên bản solc:
- 14 tệp chung cú pháp: 0.4.26 và 0.8.34. Đây là hai phiên bản chung của dự án, trùng với P-03 và `configs/solc.yaml`.
- 2 tệp cú pháp mới (F15, F16): 0.6.12 và 0.8.34.
- 1 tệp cú pháp cũ (F17): 0.4.24 và 0.4.26.

Lý do giới hạn phiên bản ghi trong `version_note` của từng tệp. Mọi phiên bản trên đều có trong `configs/solc.yaml`, nên `python -m sbpvd.env_check --install` cài đủ. Test `test_fixture_versions_are_installed_by_env_check` giữ cho điều này luôn đúng.

| Tệp | Ca chính | Kết quả mong đợi |
| --- | --- | --- |
| `f01_r1a_oz_status` | R1a cờ `uint` (OZ 3.x–4.8) | 1 nhãn 1; 1 neutral |
| `f02_r1a_bool_custom_name` | R1a tên `noReentrancy`, cờ `bool` | 1 nhãn 1; 1 neutral |
| `f03_r1a_name_without_lock` | **Từ chối:** `nonReentrant` không khóa; `oneShot` không mở khóa | 0 nhãn 1; 2 neutral `contract_without_sbp` |
| `f04_r1a_helper_functions` | R1a qua hàm trợ giúp (OZ 4.9/5.x) | 2 nhãn 1; 2 hàm `sbp_helper` |
| `f05_r1a_counter_guard` | R1a bộ đếm (OZ 2.x) | 1 nhãn 1; 1 neutral |
| `f06_r1a_inherited_guard` | R1a ở hợp đồng cha; lời gọi `view` | 2 nhãn 1; `balanceOf` nhãn 0 |
| `f07_r1b_inline_lock` | R1b `require(!locked)` | Gỡ 3 câu lệnh; 1 nhãn 1 |
| `f08_r1b_if_revert_lock` | R1b `if (mutex == 1) revert`; **từ chối** set/reset không kiểm tra | 2 nhãn 1; 2 lời gọi `view` nhãn 0 |
| `f09_edge_call_in_if_condition` | Lời gọi trong điều kiện `if` và `while` | Nhãn ở phần đầu; thân nhãn 0 |
| `f10_edge_call_in_require_return` | Lời gọi trong `require(...)` và `return` | 2 nhãn 1 |
| `f11_edge_multiline_unicode` | Câu lệnh 4–5 dòng; chú thích tiếng Việt (offset tính theo byte) | 2 nhãn 1, span nhiều dòng |
| `f12_neutral_no_sbp` | Hợp đồng không SBP | 2 neutral, lời gọi nhãn 0 |
| `f13_edge_excluded_cases` | `no_external_call`, `reachable_from_guarded`, `this.f()`, `multiple_sbp_kinds`, constructor | 1 nhãn 1; 4 hàm bị loại |
| `f14_edge_loop_multi_calls` | Lời gọi trong thân `for`; 2 lời gọi trong một câu lệnh; `view` trong `emit` | 2 nhãn 1 |
| `f15_v06_eth_calls` | `call{value:}`, `transfer`, `send`, `call`, `delegatecall` | 5 nhãn 1, mỗi `call_kind` một nhãn |
| `f16_v06_wrappers_try` | `sendValue`, `safeTransfer`, `try` | 3 nhãn 1; hàm thư viện không xét |
| `f17_v04_legacy_calls` | `.call.value()()`, `send` trong `if`, `msg.sender.transfer` | 3 nhãn 1 |

**Tổng cộng:** 30 câu lệnh nhãn 1 trong 26 hàm `stripped`; 13 hàm neutral; 6 hàm bị loại; 17 hàm không xét (constructor, hàm thư viện).

**Định dạng `expected_labels.json`** (`sbp-fixture-expected-v1`):

```json
{"file": "f09_edge_call_in_if_condition.sol",
 "compile_versions": ["0.4.24", "0.8.19"],
 "guards": [{"kind": "modifier", "contract": "Releaser", "name": "nonReentrant", "line": 28,
             "accepted": true, "pattern": "flag", "lock_var": "locked"}],
 "functions": [
   {"contract": "Releaser", "function": "release", "line": 35, "outcome": "stripped", "variant": "strip-R1a",
    "sbp": [{"type": "R1a", "name": "nonReentrant", "line": 35}],
    "strip": [{"line": 35, "remove": "nonReentrant"}],
    "positives": [{"start_line": 36, "end_line": 36, "node_part": "if-header",
                   "text": "token.transfer(to, amount)", "call_kind": "external-call"}],
    "zero_checks": [{"line": 37, "text": "released += amount;", "why": "thân if là nút riêng"}]}]}
```

Danh sách `functions` liệt kê **đầy đủ** mọi hàm có thân, trừ hàm trong `interface`. Test kiểm tra điều này trên AST thật.

**Cách chạy test fixture**: cài môi trường theo [`implement/README.md`](../../README.md), rồi chạy trong `implement/`:

```bash
python -m sbpvd.env_check --install
python -m pytest tests/test_sbp_fixtures.py -v
```

Kết quả mong đợi: `85 passed`, không có skip. Nếu thiếu một phiên bản solc, test báo lỗi kèm lệnh cài ở trên.

---

## 13. Đầu vào cho S-01 (`sample-v1`)

**Đã chốt ở S-01.** Schema: [`schemas/sample.schema.json`](../../schemas/sample.schema.json). Validator: `python -m sbpvd.data.validate <tệp>`. Mẫu hợp lệ: `tests/fixtures/samples/valid/`. Bảng dưới là các trường thêm vào mục E.3 của kế hoạch [ĐX]:

| Trường | Kiểu | Ghi chú |
| --- | --- | --- |
| `sbp[].type` | `"R1a"` \| `"R1b"` | Một mẫu chỉ có một loại |
| `sbp[].name` | định danh | R1a: tên modifier; R1b: tên biến khóa |
| `sbp[].pattern` | `"flag"` \| `"counter"` \| `"flag-via-helpers"` | R1b chỉ có `flag`. Phục vụ thống kê D-08 |
| `sbp[].removed_src` | `string` (R1a) \| mảng đúng 3 `string` (R1b) | Byte span trong **tệp gốc** |
| `statement_labels[].call_kind` | enum ở mục 6.1 | Phải trùng `call_kind` của cùng câu lệnh trong `statement_calls` |
| `statement_calls[]` | `{stmt_src, call_kind, call_count}` | **Bắt buộc**, theo P-04 mục 8.1. Một phần tử cho **mỗi** câu lệnh có ≥1 lời gọi ra ngoài, ở mọi mẫu, kể cả `original_unguarded` và câu lệnh nhãn 0. Câu lệnh không có trong danh sách có `call_kind = null`. `stmt_src` theo mục 6.3 |
| `neutral_source` | `"unguarded_in_sbp_contract"` \| `"contract_without_sbp"` \| `null` | `null` khi `variant = stripped` |
| `file_path` | đường dẫn từ `implement/` | [ĐX, bổ sung ở D-05] `original_unguarded`: đơn vị biên dịch gốc (`unit_path` của D-02), vì hàm có thể nằm trong một tệp được import. `stripped`: tệp biến thể `data/variants/files/<variant_id>/<tên>`; `compile_for_export` của D-02 biên dịch tệp này trong đơn vị gốc của nó. `function_src` và `stmt_src` tính trên AST của đúng lần biên dịch đó |

---

## 14. Điểm cần xác minh (CXM) liên quan đến đặc tả này

| CXM | Ảnh hưởng | Người theo dõi |
| --- | --- | --- |
| Danh sách SBP và quy tắc gỡ của bài báo (mục 3 của bài) | Có thể phải thêm SBP hoặc đổi luật L1 | A |
| Bài báo gán nhãn ở câu lệnh gọi ra ngoài hay ở nút modifier | Ảnh hưởng mục 10 và D-10 | A |
| Đơn vị "lines of vulnerable statements" (trang 4) đếm câu lệnh nhiều dòng thế nào | Chỉ ảnh hưởng so sánh mô tả ở D-08 | A |
| Nội dung `sbp_dataset_src_6K.tar.gz` (chỉ mã nguồn hay có cả nhãn) | D-01, D-10 | A |

---

## 15. Tự kiểm tra: đặc tả đã đủ cho các việc dùng nó chưa

Bước này thay cho tiêu chí "B xác nhận đặc tả đủ để ánh xạ nhãn vào nút" (nhóm không review chéo). Đối chiếu với P-03 (`code-graph-spec.md`) và P-04 (`model-eval-protocol.md`).

| Việc cần | Cần gì từ P-02 | Có ở | Khớp với |
| --- | --- | --- | --- |
| G-02 `enclosing_statement` | Lời gọi thuộc nút nào, nhất là phần đầu của `if`/`while`/`do-while`/`for`/`try` | Mục 6.3 | P-03 mục 2.1, 2.4: `src` nút phần đầu = điều kiện / `externalCall`; `for` không điều kiện thì lấy khởi tạo, rồi cập nhật |
| G-04 ghép nhãn vào nút | Khóa nối là byte span `stmt_src`; nút nào mang nhãn; hàm nào không có nhãn | Mục 6.3, 13 | P-03 mục 6.2 (`src`, `label`); `Block`/`UncheckedBlock` không thành nút |
| G-04, E-02 (B0a), E4-break | `call_kind` cho mọi câu lệnh, cùng bộ nhận diện | Mục 6.1 (đoạn "`call_kind` cho mọi câu lệnh"), 13 (`statement_calls`) | P-04 mục 7.2, 8.1; P-03 mục 6.2 |
| E-02 (B0b) | `writes_state` | Không thuộc P-02 | P-03 mục 6.2 định nghĩa; G-02 tính |
| S-01 | Danh sách trường của `sample-v1` | Mục 13 | Chốt ở S-01 |
| D-03, D-04 | Điều kiện nhận, lý do từ chối, thao tác gỡ | Mục 3, 4 | — |
| D-05 | Luật L1, `call_kind`, neutral, ca loại | Mục 6–8 | — |
| D-07 | Định nghĩa nhãn để chấm tay | Mục 6, 11 | — |
| M-03, E-01 | Nhãn 0/1 ở nút câu lệnh; nút ảo không có nhãn | Mục 1, 6 | P-04 mục 2 (`label = -1` với nút ảo) |
| Phiên bản solc | Fixture dùng đúng phiên bản chung của dự án | Mục 12 | `configs/solc.yaml`, P-03 mục 1 (0.4.26, 0.8.34) |

Không có điểm nào mâu thuẫn giữa ba đặc tả. Có một thiếu sót đã sửa: `call_kind` của mọi câu lệnh (P-04 mục 8.1), xem mục 6.1 và 13.
