# Đặc tả đồ thị mã (P-03)

Người làm: C – Danh, làm hộ B – Trường. Đặc tả này chốt cách biến mỗi hàm Solidity thành một đồ thị: nút là gì, cạnh là gì, cây AST của mỗi nút được chuẩn hóa ra sao, và vị trí trong mã được ánh xạ thế nào. Mọi việc dựng và dùng đồ thị đều dựa vào đây.

Nhãn nguồn:
- **[TL]**: theo bài báo, kèm trang PDF.
- **[NTC]**: theo mã BSP_SC hoặc mẫu `sbp_dataset` của tác giả.
- **[ĐX]**: nhóm đề xuất.
- **[CXM]**: cần xác minh.

| Việc dùng đặc tả này | Mục cần đọc |
| --- | --- |
| S-02 (schema `graph-v1`, mock) | 6 |
| G-01 (nạp AST, chuẩn hóa phiên bản, ánh xạ vị trí) | 5.3, 7 |
| G-02 (nút câu lệnh, cây AST con, `enclosing_statement`) | 2, 4, 5, 6 |
| G-03 (CFG) | 3 |
| G-04 (xuất đồ thị, ghép nhãn) | 1, 2.4, 6 |
| G-05 (từ vựng, tensor hóa) | 4, 5 |
| D-05 và P-02 (nhãn đặt ở nút nào) | 2.4 |
| E-02 (B0 dùng `call_kind`, `writes_state`) | 6.2 |
| I-03 (demo tô sáng dòng) | 7 |

---

## 1. Phạm vi

- **Một đồ thị cho mỗi hàm có thân** [TL, trang 5]: hàm thường, `constructor`, `receive`, `fallback`. Tên hàm ghi là `name` của AST; ba loại đặc biệt ghi là `constructor`, `receive`, `fallback`.
- **Bỏ qua, ghi lý do vào `skipped.jsonl`:**
  - `no_body`: hàm không có thân (interface, abstract);
  - `empty_body`: thân rỗng;
  - `too_many_nodes`: hàm có hơn 500 nút câu lệnh [ĐX].
- **Modifier không có đồ thị riêng và không được chèn vào đồ thị của hàm** [ĐX, theo mục A.9 của kế hoạch]. Nút ENTRY không mang tên modifier. Mã và mẫu dữ liệu của tác giả có nút ảo `v_modifier` và chèn thân modifier quanh thân hàm [NTC]; cách đó để dành cho phần mở rộng X-07.
- **Không phân tích liên thủ tục:** lời gọi hàm nội bộ không sinh cạnh sang hàm khác.
- **Khoảng phiên bản solc:** đặc tả được kiểm tra trên 0.4.26 và 0.8.34. G-01 đã kiểm tra lớp nạp AST, chuẩn hóa và ánh xạ vị trí trên một bản cho mỗi phiên bản nhỏ: 0.4.24, 0.4.26, 0.5.17, 0.6.12, 0.7.6, 0.8.34 (mục 5.3). D-02 chốt phiên bản dùng để biên dịch từng tệp; mục 5.3 ghi các khác biệt giữa phiên bản cần chuẩn hóa.

---

## 2. Nút

### 2.1. Danh mục câu lệnh

Duyệt thân hàm theo cây AST của solc. Mỗi câu lệnh dưới đây thành **một nút**, có `kind` bằng `nodeType` của solc. Riêng lời gọi sự kiện không có `emit` ở 0.4.x được ghi là `EmitStatement`.

| Câu lệnh (`nodeType`) | Thành nút | `src` của nút | Cây AST con của nút | Fixture |
| --- | --- | --- | --- | --- |
| `ExpressionStatement` | Có | `src` của câu lệnh | Cả câu lệnh | g01, g14 |
| `VariableDeclarationStatement` | Có | `src` của câu lệnh | Cả câu lệnh | g01, g14 |
| `Return` | Có | `src` của câu lệnh | Cả câu lệnh | g01, g06 |
| `EmitStatement` (kể cả lời gọi sự kiện không có `emit` ở 0.4.x) | Có | `src` của câu lệnh | Cả câu lệnh | g01, g08, g11 |
| `RevertStatement` (`revert Loi(...)`, từ 0.8.4) | Có | `src` của câu lệnh | Cả câu lệnh | g07 |
| `Throw` (0.4.x) | Có | `src` của câu lệnh | Một nút `Throw` | g08 |
| `Break`, `Continue` | Có | `src` của câu lệnh | Một nút | g03, g05, g13 |
| `InlineAssembly` | Có, là **nút mờ** | `src` của cả khối `assembly { … }` | Một nút `InlineAssembly`, không đọc bên trong | g10 |
| `IfStatement` | **Chỉ phần đầu** | `src` của **điều kiện** | Gốc `IfStatement` → cây của điều kiện | g02, g16 |
| `WhileStatement` | **Chỉ phần đầu** | `src` của **điều kiện** | Gốc `WhileStatement` → điều kiện | g03, g16 |
| `DoWhileStatement` | **Chỉ phần đầu** | `src` của **điều kiện** | Gốc `DoWhileStatement` → điều kiện | g04 |
| `ForStatement` | **Chỉ phần đầu** | `src` của **điều kiện**; không có điều kiện thì của phần khởi tạo, rồi của phần cập nhật; không có cả ba thì 3 byte đầu (từ khóa `for`) | Gốc `ForStatement` → các phần có mặt theo thứ tự: khởi tạo, điều kiện, cập nhật | g05, g13 |
| `TryStatement` | **Chỉ phần đầu** | `src` của **lời gọi sau `try`** (`externalCall`) | Gốc `TryStatement` → cây của lời gọi | g09 |
| `Block` (kể cả khối `{ … }` đứng riêng) | **Không**, làm phẳng | — | — | g16 |
| `UncheckedBlock` | **Không**, làm phẳng | — | — | g10 |

- Thân của `if`, `else`, vòng lặp, `try` và các nhánh `catch` là các nút riêng.
- Phần khởi tạo và phần cập nhật của `for` là câu lệnh trong AST nhưng thuộc nút phần đầu `for`, **không** thành nút riêng.
- Quy tắc `src` của nút phần đầu khớp với đặc tả P-02 (mục 6.3) và test fixture của P-02.

### 2.2. Nút ảo

- **ENTRY** có `id = 0`; **EXIT** có `id` lớn nhất.
- Cả hai có `virtual = true`, `label = -1`, `src = null`, `span = null`, và cây một nút với token `ENTRY` hoặc `EXIT`.
- Hai nút ảo `v_fun`, `v_loop` của bài báo (toàn văn trang 7, sổ căn cứ TLT-06) và loại câu lệnh (TLT-05) **không** nằm trong `graph-v1`. Mô hình theo bài báo thêm chúng ở bước tensor hóa (`features/stmt_types.py`, định dạng `tensor-v2`/`packed-v2`), tính từ cây AST, `call_kind`, `writes_state` và cạnh của đồ thị này; xem P-04 mục 3.1 (3). Nhờ vậy `graph-v1` và `data-v1` không đổi.

### 2.3. Thứ tự và mã nút

Các nút câu lệnh được đánh số `1 … n` theo **thứ tự tăng dần của byte đầu trong `src`** của nút. Thứ tự này tất định và trùng thứ tự đọc mã nguồn. Riêng nút phần đầu `do-while` đứng sau các nút trong thân, vì điều kiện nằm sau thân.

### 2.4. Nhãn đặt ở nút nào

- Nhãn của một lời gọi ra ngoài đặt ở **nút chứa lời gọi**, theo đúng đặc tả P-02 mục 6.3. G-02 cung cấp hàm `enclosing_statement(src)` trả về nút đó.
- Nếu lời gọi nằm trong điều kiện của `if`/`while`/`do-while`, trong một phần của đầu `for`, hoặc ngay sau `try`, thì nút chứa nó là **nút phần đầu**, vì cây con của nút phần đầu chứa phần đó.
- Câu lệnh trong thân không bao giờ "chứa" lời gọi nằm ở phần đầu.

---

## 3. Cạnh (CFG cấp câu lệnh)

Cạnh có dạng `[nguồn, đích, loại]`. Cạnh là tập hợp: không có hai cạnh trùng cả ba thành phần. Có thể có hai cạnh cùng cặp nút nếu khác loại.

### 3.1. Loại cạnh

| Loại | Ý nghĩa |
| --- | --- |
| `seq` | Chạy tiếp sang câu lệnh kế |
| `true` / `false` | Nhánh đúng/sai của phần đầu `if`, `while`, `for`. Với `try`: `true` là lời gọi thành công, `false` là vào một nhánh `catch` |
| `loop_back` | Đi hết thân vòng lặp `while`/`for` rồi quay lại phần đầu. Với `do-while`: từ phần đầu (điều kiện đúng) quay lại câu lệnh đầu của thân |
| `break` | `break` → câu lệnh sau vòng lặp gần nhất |
| `continue` | `continue` → phần đầu của vòng lặp gần nhất |
| `return` | `return` → EXIT |
| `revert` | `revert Loi(...)`, `throw`, hoặc lời gọi hàm dựng sẵn `revert(...)` → EXIT |

### 3.2. Quy tắc

- **Nút kế (follow)** của một câu lệnh là nút đầu tiên của câu lệnh đứng sau nó trong cùng khối. Nếu nó là câu lệnh cuối khối, nút kế là nút kế của cấu trúc bao ngoài:
  - trong thân `while`/`for`: phần đầu của vòng lặp;
  - trong thân `do-while`: nút phần đầu (điều kiện);
  - ở cuối hàm: EXIT.
- **Câu lệnh thường** (biểu thức, khai báo, `emit`, assembly): một cạnh tới nút kế. Loại cạnh là `seq`, trừ khi nút kế là phần đầu `while`/`for` do đi hết thân vòng lặp; khi đó loại là `loop_back`.
- **`if`:**
  - `true` → nút đầu của nhánh đúng;
  - `false` → nút đầu của nhánh `else`, hoặc nút kế của `if` nếu không có `else`;
  - nhánh rỗng thì cạnh đi thẳng tới nút kế của `if`.
  - Loại `true`/`false` được giữ ngay cả khi đích là phần đầu vòng lặp (g13: `12 → 1 false`).
- **`while` / `for`:**
  - phần đầu `true` → nút đầu của thân; thân rỗng thì cạnh `true` quay về chính phần đầu (g16);
  - phần đầu `false` → nút kế của vòng lặp. `for` không có điều kiện thì **không** có cạnh `false`.
- **`do-while`:**
  - nút trước vòng lặp → nút đầu của thân;
  - câu lệnh cuối thân → phần đầu (`seq`);
  - phần đầu `loop_back` → nút đầu của thân, `false` → nút kế.
- **`try`:**
  - `true` → nút đầu của khối thành công;
  - mỗi nhánh `catch`: một cạnh `false` → nút đầu của nhánh đó;
  - khối rỗng thì cạnh đi tới nút kế của `try`.
- **`break`, `continue`, `return`, `revert`, `throw`:** đúng một cạnh theo loại tương ứng, **không** có cạnh `seq`.
- **Không có cạnh ngoại lệ** cho `require`, `assert` hay lời gọi ra ngoài có thể revert. Hai lệnh `require`/`assert` chỉ có cạnh `seq` [ĐX]. Riêng `revert(...)` dựng sẵn luôn dừng hàm, nên có cạnh `revert`.
- **Mã chết** (ví dụ câu lệnh sau `return` trong cùng khối) vẫn là nút và vẫn có cạnh đi ra, nhưng không có cạnh đi vào. Nút đó có `unreachable = true` (g06).
- **ENTRY** có một cạnh `seq` tới nút câu lệnh đầu tiên. EXIT không có cạnh đi ra.

**Bất biến mà G-03 phải thỏa** (test fixture kiểm tra trên đáp án viết tay):
- mọi nút trừ EXIT có ít nhất một cạnh đi ra;
- ENTRY không có cạnh đi vào;
- nút không ảo nào không có `unreachable = true` thì đến được từ ENTRY, nút có `unreachable = true` thì không;
- EXIT đến được;
- số cạnh theo loại đúng như mục 3.2 cho từng loại nút.

### 3.3. Đã chốt ở G-03

Cài đặt: `sbpvd.graph.cfg` (`build_cfg`, `to_graph`, `check_invariants`). Kiểm tra bất biến dùng chính validator `graph-v1` của S-02. Các quy ước dưới đây bổ sung cho mục 3.2 [ĐX]:

| Điểm | Quy ước |
| --- | --- |
| Khối lồng | `Block`/`UncheckedBlock` được làm phẳng ở mọi chỗ, kể cả khi là thân của `if`/vòng lặp hay khối đứng riêng trong thân |
| `revert(...)` | Chỉ lời gọi tới hàm **dựng sẵn** `revert` mới có cạnh `revert`; hàm do người dùng đặt tên `revert` (0.4.x cho phép) là câu lệnh thường |
| `try` | Mệnh đề đầu tiên là khối thành công (`true`); mỗi mệnh đề `catch` sau đó một cạnh `false`, theo thứ tự trong mã. Hai `catch` rỗng cùng đi tới nút kế thì chỉ còn một cạnh `false` (cạnh là tập hợp) |
| EXIT không đến được | Chỉ xảy ra với `for(;;)` không có `break`/`return`/`revert` thoát ra. CFG không tính giá trị hằng của điều kiện, nên `while (true)` vẫn có cạnh `false`. `build_cfg` vẫn dựng (`exit_reachable = False`), nhưng đồ thị không qua validator. G-04 bỏ hàm với lý do `exit_unreachable` |
| Đối chiếu với Slither | [`docs/reports/cfg-crosscheck.md`](../reports/cfg-crosscheck.md) (`python -m sbpvd.graph.cfg_crosscheck`, cần nhóm `eval`). Khác biệt đã biết: Slither không cắt luồng sau `revert`; Slither nối `continue` của `while`/`do-while` tới câu lệnh cuối thân; Slither thêm cạnh từ `try` tới câu lệnh sau; Slither không có nút cho phần đầu `for(;;)` |

---

## 4. Cây AST con của nút

- **Gốc** là chính câu lệnh. Với nút phần đầu, gốc là câu lệnh điều khiển nhưng chỉ có con là các phần đầu (mục 2.1); thân bị cắt bỏ.
- **Tuần tự hóa:** duyệt trước (pre-order); con của mỗi nút xếp theo byte đầu trong `src`. Kết quả gồm ba mảng cùng độ dài:
  - `types[i]`: `nodeType`;
  - `values[i]`: token chuẩn hóa (mục 5);
  - `parent[i]`: chỉ số nút cha, `-1` với gốc.
- **Không đưa vào cây:**
  - `typeDescriptions`, `documentation`;
  - cây con `typeName` của `VariableDeclaration` và `ElementaryTypeNameExpression` (kiểu được gom vào token, mục 5);
  - nội dung bên trong `InlineAssembly`.
- **Giới hạn kích thước** [ĐX], đặt trong `configs/graph.yaml`: tối đa 256 nút, độ sâu tối đa 32. Vượt giới hạn thì:
  - nút sâu hơn 32 bị thay bằng một nút `TRUNC`;
  - nếu vẫn quá 256 nút thì giữ 256 nút đầu theo thứ tự duyệt trước;
  - nút đồ thị được ghi `truncated = true`.

**Ví dụ** (0.8.34): `msg.sender.call{value: amount}("")`, trong đó `amount` là tham số.

| i | types | values | parent |
| --- | --- | --- | --- |
| 0 | `ExpressionStatement` | `""` | −1 |
| 1 | `FunctionCall` | `functionCall` | 0 |
| 2 | `FunctionCallOptions` | `value` | 1 |
| 3 | `MemberAccess` | `call` | 2 |
| 4 | `MemberAccess` | `sender` | 3 |
| 5 | `Identifier` | `msg` | 4 |
| 6 | `Identifier` | `PARAM` | 2 |
| 7 | `Literal` | `EMPTY_STR` | 1 |

Ở 0.4.26, `msg.sender.call.value(amount)()` được chuẩn hóa về **cùng hình dạng** nhưng không có nút 7 (không có đối số `""`), xem mục 5.3.

---

## 5. Chuẩn hóa token

Mục đích: mô hình học cấu trúc và ý nghĩa, không học thuộc tên do người viết mã đặt, ví dụ tên biến khóa `locked` hay `_status` còn sót lại sau khi gỡ SBP.

### 5.1. Token theo `nodeType`

| `nodeType` | `values[i]` |
| --- | --- |
| `Identifier` | Tên giữ nguyên nếu là **dựng sẵn**; ngược lại là token vai trò (mục 5.2) |
| `MemberAccess` | Giữ `memberName` nếu thành viên là dựng sẵn (không có `referencedDeclaration`), hoặc tên nằm trong danh sách giữ tên (mục 5.2); ngược lại là token vai trò của khai báo được trỏ tới |
| `FunctionCall` | `kind`: `functionCall`, `typeConversion` hoặc `structConstructorCall` |
| `FunctionCallOptions` | Tên các tùy chọn, xếp theo chữ cái, nối bằng dấu phẩy: `value`, `gas`, `gas,value` |
| `BinaryOperation`, `UnaryOperation`, `Assignment` | Toán tử: `+`, `==`, `+=`, `++`, `!`, `delete`, … |
| `Literal` | Số: giữ `0` và `1`, số khác thành `NUM`. Bool: `true`/`false`. Chuỗi: `EMPTY_STR` nếu rỗng, ngược lại `STR`. Hex: `HEX`. Địa chỉ: `ADDR` |
| `ElementaryTypeNameExpression` | Nhóm kiểu: `address`, `address_payable`, `uint`, `int`, `bytes`, `bool`, `string` |
| `VariableDeclaration` | Nhóm kiểu của biến: như trên, cộng thêm `mapping`, `array`, `struct`, `contract`, `enum` |
| `NewExpression` | `new` |
| `IndexAccess`, `IndexRangeAccess`, `TupleExpression`, `Conditional` và các câu lệnh | Rỗng; khi tạo embedding thì thay bằng `<NONE>` (đặc tả P-04, mục 3.1) |
| `InlineAssembly` | `ASM` |

### 5.2. Token vai trò và danh sách giữ tên

- **Dựng sẵn:** `referencedDeclaration` âm **hoặc** không trỏ tới nút khai báo nào trong AST đã biên dịch. Ví dụ: `msg`, `block`, `tx`, `this`, `now`, `require`, `assert`, `revert`, `keccak256`, `abi`.

  Lưu ý: ở 0.4.26, `msg` có `referencedDeclaration` dương (ví dụ 34) nhưng không trỏ tới khai báo nào. Vì vậy không được chỉ dựa vào dấu âm.
- **Token vai trò** theo loại khai báo được trỏ tới:

  | Khai báo | Token |
  | --- | --- |
  | Biến trạng thái | `STATE_VAR` |
  | Biến trạng thái `constant`/`immutable` | `CONST` |
  | Tham số hàm | `PARAM` |
  | Biến cục bộ, biến trả về có tên | `LOCAL_VAR` |
  | Thành phần của struct | `FIELD` |
  | Hàm | `FUNC` |
  | Modifier | `MODIFIER` |
  | Sự kiện | `EVENT` |
  | Lỗi tự định nghĩa | `ERROR` |
  | Hợp đồng | `CONTRACT` |
  | Interface | `INTERFACE` |
  | Thư viện | `LIBRARY` |
  | Struct, enum, kiểu người dùng | `TYPE` |
  | Giá trị enum | `ENUM_VALUE` |
  | Loại khác | `IDENT` |
- **Danh sách giữ tên** [ĐX], đặt trong `configs/graph.yaml`: tên hàm của `MemberAccess` được giữ nguyên nếu nằm trong danh sách hàm bọc của P-02 (mục 6.2), hoặc là hàm chuẩn ERC20/ERC721:
  - `transfer`, `transferFrom`, `approve`, `balanceOf`, `allowance`, `totalSupply`;
  - `safeTransferFrom`, `ownerOf`.

  Lý do: các tên chuẩn này mang nghĩa giống nhau ở mọi hợp đồng, không phải tên tự đặt.

### 5.3. Chuẩn hóa giữa các phiên bản (G-01 thực hiện)

| Khác biệt | Chuẩn hóa về |
| --- | --- |
| `x.call.value(v)(args)`, `x.call.gas(g)(args)` (≤ 0.6) | Hình dạng `FunctionCall → FunctionCallOptions{value|gas} → MemberAccess call`, giống `x.call{value: v}(args)` |
| Lời gọi sự kiện không có `emit` (0.4.x) | Nút `kind = EmitStatement`, gốc cây là `EmitStatement` |
| `now` (≤ 0.6) | Cây của `block.timestamp`: `MemberAccess timestamp → Identifier block` |
| `throw` (0.4.x) | Giữ `Throw`; cạnh `revert` giống `revert()` |
| `x.call.value(v).gas(g)(…)`, `c.f.value(v)(…)` (≤ 0.6; chốt ở G-01) | Một nút `FunctionCallOptions` gom mọi tùy chọn theo thứ tự trong mã, giống `x.call{value: v, gas: g}(…)`, `c.f{value: v}(…)` |
| `sha3(…)`, `suicide(…)` (0.4.x; chốt ở G-01) [ĐX] | `keccak256(…)`, `selfdestruct(…)` |
| `block.blockhash(n)`, `msg.gas` (0.4.x; chốt ở G-01) [ĐX] | `blockhash(n)`, `gasleft()` (cùng hình dạng cây) |
| `FunctionDefinition` 0.4.x không có `kind` (chốt ở G-01) | Thêm `kind`: `constructor` (kể cả hàm dựng trùng tên hợp đồng), `fallback`, `function` |

Cài đặt: `sbpvd.solidity.ast_loader.SolidityAst` chuẩn hóa ngay khi nạp (tắt bằng `normalize=False`). `src` của mọi câu lệnh giữ nguyên sau chuẩn hóa, nên nhãn ghép theo `stmt_src` vẫn đúng. Nút tạo mới có id mới và khóa `_normalized` ghi lý do. Test: `tests/test_ast_srcmap.py` so hình dạng AST của cặp tệp cú pháp cũ/mới trong `tests/fixtures/solidity/` trên mọi cặp phiên bản.

---

## 6. Trường của nút và của đồ thị (cho S-02)

### 6.1. Đồ thị

| Trường | Kiểu | Ghi chú |
| --- | --- | --- |
| `schema_version` | `"graph-v1"` | — |
| `graph_id`, `sample_id` | chuỗi | `sample_id` nối với `sample-v1` |
| `file_path`, `solc_version`, `contract`, `function`, `function_src` | chuỗi | `function` ghi theo mục 1 |
| `nodes` | danh sách | Mục 6.2, sắp theo `id` |
| `edges` | danh sách `[int, int, str]` | Mục 3 |
| `unsupported` | danh sách chuỗi | Ví dụ `["InlineAssembly"]` nếu hàm có nút mờ |

### 6.2. Nút

| Trường | Kiểu | Ghi chú |
| --- | --- | --- |
| `id` | int | Mục 2.3 |
| `kind` | chuỗi | `nodeType` theo mục 2.1, hoặc `ENTRY`/`EXIT` |
| `virtual` | bool | — |
| `src` | `"start:length:file"` hoặc `null` | Theo mục 2.1, đơn vị byte |
| `span` | `{start_line, start_col, end_line, end_col}` hoặc `null` | Mục 7 |
| `label` | int | `1`/`0` do G-04 ghép từ `sample-v1`; `-1` với nút ảo |
| `call_kind` | enum của P-02 mục 6.1, hoặc `null` | **Có cho mọi nút câu lệnh.** Tính trên cây con của chính nút (nút phần đầu chỉ xét phần đầu), dùng chung bộ nhận diện với D-05. Nhiều lời gọi thì lấy lời gọi đứng đầu theo byte |
| `writes_state` | bool | Cây con của nút có ghi biến trạng thái (mục dưới) |
| `unreachable` | bool | Mục 3.2 |
| `truncated` | bool | Mục 4 |
| `ast` | `{types, values, parent}` | Mục 4, 5 |

**`writes_state = true`** khi cây con của nút có ít nhất một thao tác dưới đây, trong đó vế bị ghi có **biến gốc** (đi ngược qua `IndexAccess`/`MemberAccess`) là biến trạng thái, hoặc là biến cục bộ khai báo `storage` (con trỏ tới storage):

- `Assignment` (`=`, `+=`, …);
- `UnaryOperation` `++`/`--`/`delete`;
- lời gọi `.push(...)`/`.pop()` trên mảng.

Không xét lời gọi hàm nội bộ có ghi trạng thái [ĐX]. Khai báo con trỏ `T storage p = x;` **chưa** phải là ghi.

### 6.3. Đã chốt ở S-02

Schema: [`schemas/graph.schema.json`](../../schemas/graph.schema.json). Validator: `python -m sbpvd.graph.validate <tệp>`. Đồ thị viết tay từ fixture: `tests/fixtures/graph_v1/valid/`. Đồ thị giả: `python -m sbpvd.graph.mock`. Các quy ước dưới đây bổ sung cho mục 4 và 6 [ĐX]:

| Điểm | Quy ước |
| --- | --- |
| `graph_id` | Bằng `sample_id` khi đồ thị dựng từ một mẫu `sample-v1`; không trùng trong một tệp |
| `sample_id` | Cùng quy ước với `sample-v1`. Validator kiểm tra phần `contract`, `function` (và `@<byte đầu>`) khớp các trường của đồ thị. Đồ thị không lấy từ `samples` (fixture, demo) vẫn đặt một `sample_id` đúng dạng, ví dụ `p03-g01_seq_basic__G01__add__orig` |
| Nút ảo | Cây `types = values = ["ENTRY"]` (hoặc `["EXIT"]`), `parent = [-1]`; `call_kind = null`; `writes_state`, `unreachable`, `truncated` là `false` |
| Nút cây không có token | `values[i] = ""`; P-04 đổi thành `<NONE>` khi tạo embedding |
| Cắt cây (mục 4) | Gốc ở tầng 1. Giữ tối đa `max_tree_depth` (32) tầng nút thật; mỗi cây con bắt đầu ở tầng 33 được thay bằng **một** lá `TRUNC` (`types = values = "TRUNC"`). Sau đó, nếu còn quá `max_tree_nodes` (256) nút thì giữ 256 nút đầu theo duyệt trước. `truncated = true` khi xảy ra một trong hai việc. G-02 dùng hàm `sbpvd.graph.tree.truncate` |
| `unsupported` | Chỉ nhận `"InlineAssembly"`; thêm loại nút mờ mới phải lên `graph-v2` |
| `label` | Luôn là `-1`/`0`/`1`, không có giá trị "chưa gán". Đồ thị dựng từ fixture P-03 (không có SBP) mang nhãn 0 |
| Validator kiểm tra thêm | Mục 2.2–2.3 (nút ảo, đánh số theo byte đầu); mục 3.2 (số cạnh theo loại nút, đích của `return`/`revert`/`continue`/`loop_back`, `unreachable`, EXIT đến được); mục 4 (cây duyệt trước, giới hạn kích thước); nhãn 1 chỉ ở nút có `call_kind` |

### 6.4. Đã chốt ở G-02

Cài đặt: `sbpvd.graph.statements` (`extract_all`, `extract_function`, `enclosing_statement`). Đầu vào là AST đã chuẩn hóa của G-01. Các quy ước dưới đây bổ sung cho mục 1, 2.4, 5 và 6.2 [ĐX]:

| Điểm | Quy ước |
| --- | --- |
| Phạm vi hàm | Mọi `FunctionDefinition` trong hợp đồng, interface, library. Hàm tự do (ngoài hợp đồng, từ 0.7.1) không có đồ thị. Thêm lý do bỏ qua `unsupported_construct` khi thân hàm có loại câu lệnh ngoài mục 2.1 (chưa gặp ở 0.4–0.8) |
| `enclosing_statement(src)` | Trả về nút có **vùng** chứa trọn `src`. Vùng của câu lệnh thường là cả câu lệnh; vùng của nút phần đầu chỉ gồm các phần đầu (điều kiện; khởi tạo, điều kiện, cập nhật của `for`; lời gọi sau `try`), không gồm thân. `src` nằm ngoài mọi vùng (trong modifier, đầu hàm, cả câu lệnh điều khiển) cho `None`. Tra ngược `stmt_src` của `sample-v1` (= `src` của nút) cũng ra đúng nút |
| Token bổ sung (mục 5.1) | `UserDefinedTypeName` (ví dụ dưới `new C(…)`): một nút, token vai trò của khai báo được trỏ tới (bỏ nút con `IdentifierPath` của 0.8 để mọi phiên bản cùng hình dạng). `ElementaryTypeName` (dưới `new uint256[](n)`): nhóm kiểu. `ArrayTypeName`: rỗng. `ElementaryTypeNameExpression` lấy nhóm kiểu từ `typeDescriptions` (`type(address payable)` → `address_payable`). Literal kiểu số mà `typeDescriptions` là `address` → `ADDR`. Đơn vị (`1 ether`) bị bỏ qua |
| Token vai trò (mục 5.2) | Biến `constant`/`immutable` ở bất kỳ đâu (kể cả hằng mức tệp) → `CONST`. Tham số của mệnh đề `catch`, biến trả về có tên → `LOCAL_VAR` |
| Danh sách giữ tên | `configs/graph.yaml`, khóa `tokens.keep_member_names`; phải đồng bộ khi D-05 đổi danh sách hàm bọc của P-02 mục 6.2 |
| `writes_state` (mục 6.2) | Nút phần đầu chỉ xét các phần đầu (ví dụ `while (counter++ < 3)`, phần cập nhật `a++` của `for`). Vế trái dạng tuple `(a, b) = …` xét từng thành phần. Biến gốc là biến trạng thái, hoặc biến `storage` (con trỏ cục bộ, tham số `storage` của hàm internal). `push`/`pop` xét biến gốc của mảng. Không xét bên trong assembly |
| Cắt cây | Dựng cây chỉ tới tầng 33 (phần sâu hơn thành `TRUNC` ngay khi dựng, nên biểu thức rất sâu không làm tràn đệ quy), rồi `tree.truncate` như mục 6.3 |

---

## 7. Vị trí và span hiển thị

- `src` của solc là `start:length:file`, tính theo **byte UTF-8**. `src` của câu lệnh **không gồm dấu `;`**, riêng `DoWhileStatement` gồm cả `;` (đã kiểm tra trên 0.4.26 và 0.8.34).
- Cài đặt (G-01): `sbpvd.solidity.srcmap` (`SourceText.span`, `.text`, `.lines`). Phải đưa vào **đúng các byte** đã đưa cho solc (đọc tệp ở chế độ nhị phân, không đổi xuống dòng); `src` cắt giữa một ký tự UTF-8 hoặc vượt độ dài tệp thì báo lỗi `SrcError`.
- **`span`:**
  - `start_line`/`end_line` đánh số từ 1, tính bằng số ký tự xuống dòng `\n` đứng trước byte đầu/byte cuối của `src`; CRLF vẫn đúng vì `\n` nằm cuối;
  - `start_col`/`end_col` đánh số từ 1, đếm theo **ký tự Unicode** (không phải byte) trên dòng đó; `end_col` là cột của ký tự cuối (tính cả nó).
- Câu lệnh nhiều dòng có `span` phủ mọi dòng. Demo tô sáng mọi dòng từ `start_line` tới `end_line`.
- Với nút phần đầu, `span` là vị trí của `src` theo mục 2.1, tức thường là dòng của điều kiện.

---

## 8. Cấu trúc không hỗ trợ và cách xử lý

| Cấu trúc | Cách xử lý |
| --- | --- |
| `assembly { … }` | Một nút mờ `InlineAssembly`, cạnh `seq`; ghi vào `unsupported`. Lời gọi ra ngoài bên trong assembly bị loại theo P-02 mục 8 |
| `try/catch` | Hỗ trợ (mục 2.1, 3.2) |
| `unchecked { … }` | Làm phẳng; không có token riêng [ĐX] |
| Modifier | Không có trong đồ thị (mục 1) |
| `require`/`assert`/lời gọi có thể revert | Không có cạnh ngoại lệ (mục 3.2) |
| Gọi hàm nội bộ, con trỏ hàm | Không phân tích liên thủ tục |
| Hàm quá lớn | Bỏ qua với lý do `too_many_nodes` |

---

## 9. Bộ fixture

Đặt trong `implement/tests/fixtures/graph/`. Mỗi tệp `gNN_*.sol` có một tệp `gNN_*.expected.json` viết tay, gồm:
- `solc`: các phiên bản dùng để biên dịch;
- `covers`: các trường hợp tệp phủ;
- với mỗi hàm: danh sách nút (`id`, `kind`, dòng, đoạn mã), danh sách cạnh, `unreachable`, `call_kind`, `writes_state`;
- danh sách hàm bị bỏ qua.

| Fixture | Phủ | Phiên bản solc |
| --- | --- | --- |
| g01_seq_basic | Câu lệnh đơn nối tiếp, `emit`, `return` | 0.4.26, 0.8.34 |
| g02_if_else | `if`/`else`, `if` không `else`, `if` lồng nhau | 0.4.26, 0.8.34 |
| g03_while_break_continue | `while`, `break`, `continue` | 0.4.26, 0.8.34 |
| g04_do_while | `do-while`, `continue` trong `do-while` | 0.4.26, 0.8.34 |
| g05_for_loops | `for`, `for` lồng trong `if`, `for(;;)` | 0.4.26, 0.8.34 |
| g06_return_mid | `return` giữa hàm, mã chết | 0.4.26, 0.8.34 |
| g07_revert_v08 | `revert Loi(...)`, `revert("...")`, `require` | 0.8.34 |
| g08_v04_legacy | `throw`, `.call.value()()`, sự kiện không `emit`, `now`, `transfer` | 0.4.26 |
| g09_try_catch | `try` với hai nhánh `catch` | 0.8.34 |
| g10_assembly_unchecked | Nút mờ `InlineAssembly` nhiều dòng, `unchecked` | 0.8.34 |
| g11_multiline_unicode | Câu lệnh nhiều dòng, chú thích tiếng Việt và emoji (ký tự nhiều byte) | 0.4.26, 0.8.34 |
| g12_crlf | Tệp dùng xuống dòng CRLF | 0.4.26, 0.8.34 |
| g13_nested_loops | `for` lồng `while`; `break`, `continue`, `return` bên trong | 0.4.26, 0.8.34 |
| g14_calls_and_state | `call_kind` mọi loại, `writes_state` gồm con trỏ storage, `push`, `pop`, `delete` | 0.8.34 |
| g15_function_kinds | `constructor`, `receive`, `fallback`, modifier, hàm không thân và thân rỗng bị bỏ qua | 0.8.34 |
| g16_empty_blocks | Khối `{ }` đứng riêng, nhánh rỗng, `else if`, thân vòng lặp rỗng | 0.4.26, 0.8.34 |

`implement/tests/test_graph_fixtures.py` kiểm tra bộ fixture, **không** kiểm tra mã G-02/G-03 (chưa có):
1. Mỗi tệp `.sol` có đúng một tệp đáp án; có ≥ 15 fixture; phủ đủ các loại câu lệnh ở mục 2.1, cùng các trường hợp: nhiều dòng, Unicode, CRLF, lồng nhau, `break`/`continue`, `return` giữa hàm.
2. Mỗi fixture biên dịch được với mọi phiên bản solc đã ghi.
3. Với mỗi phiên bản, danh sách nút viết tay khớp **đúng và đủ** với các câu lệnh lấy từ AST thật theo mục 2: cùng số nút, cùng `kind`, cùng dòng, cùng đoạn mã (so sau khi gom khoảng trắng).
4. Danh sách hàm viết tay cộng danh sách hàm bị bỏ qua phủ đủ mọi hàm trong AST; lý do bỏ qua đúng.
5. Cạnh viết tay thỏa mọi bất biến ở mục 3.2.

Khi G-02 và G-03 xong, test của hai việc đó so đầu ra của mã với các tệp đáp án này.

---

## 10. Tự kiểm tra: có đủ cho S-02 và G-05 không

| Cần cho | Có ở |
| --- | --- |
| S-02: trường của đồ thị và nút, kiểu dữ liệu, giá trị cho nút ảo | Mục 6 |
| S-02: đồ thị giả (mock) đúng hình dạng | Mục 4 (cây), mục 3 (cạnh), mục 6 |
| G-05: cây con dạng `types`/`values`/`parent`, thứ tự con, giới hạn kích thước | Mục 4 |
| G-05: từ vựng cho `types` và `values` | Mục 5 (tập token hữu hạn nhờ token vai trò) |
| G-05: mặt nạ nút ảo, danh sách cạnh | Mục 2.2, 3, 6 |
| P-04 mục 8.1: `call_kind` cho mọi câu lệnh, `writes_state` | Mục 6.2 |
| P-02 mục 6.3: nhãn ở nút phần đầu, `src` của phần đầu | Mục 2.1, 2.4 |

---

## 11. Điểm cần xác minh [CXM]

| Điểm | Có thể phải đổi |
| --- | --- |
| **Đã trả lời** (toàn văn trang 6–7, TLT-04): bài báo có thêm cạnh luồng dữ liệu def-use, có hướng. `graph-v1` thay tên biến bằng token vai trò (mục 5.2) nên không dựng lại được chuỗi def-use; X-05 cần một phiên bản schema mới | Mục 3; X-05 |
| Tác giả xử lý modifier thế nào (mẫu dữ liệu cho thấy có nút `v_modifier`) | Mục 1; X-07 |
| Cách tác giả định nghĩa nút cho câu lệnh điều khiển | Mục 2.1 |
| Cách tác giả chuẩn hóa token. Toàn văn chỉ nói dùng embedding InferCode (TLT-07), không nói cách chuẩn hóa | Mục 5 |
