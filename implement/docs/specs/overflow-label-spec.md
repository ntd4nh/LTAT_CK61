# Đặc tả nhãn tràn số nguyên qua SafeMath (X-04)

| | |
| --- | --- |
| Mã việc | X-04 (việc mở rộng, mở lại phạm vi theo quyết định của Danh) |
| Phiên bản | `overflow-spec-v1` |
| Trạng thái | Bản giai đoạn 1 (lý thuyết), chờ duyệt. Chưa có mã |
| Đặc tả liên quan | [`sbp-label-spec.md`](sbp-label-spec.md) (P-02, khuôn cho reentrancy), [`code-graph-spec.md`](code-graph-spec.md) (P-03), [`model-eval-protocol.md`](model-eval-protocol.md) (P-04), [`def-use-spec.md`](def-use-spec.md) (mục 6: `graph-v2`), [`audit-protocol.md`](audit-protocol.md) |
| Dùng bởi | X-04: `data/safemath_detect.py`, `data/safemath_strip.py`, gán nhãn L2, schema `sample-v2` và `graph-v2`, `data-io-v1`, `run_full --x04` |

Nhãn nguồn: **[TL]** theo toàn văn bài báo, kèm trang (mã TLT ở `docs/evidence-log.md` mục 13); **[NTC]** nguồn thứ cấp hoặc mã, dữ liệu của tác giả; **[ĐX]** nhóm đề xuất; **[CXM]** cần xác minh.

---

## 1. Căn cứ và phạm vi

**Điều bài báo nói [TL]**

- Có ba kiểu áp dụng SBP: gọi API an toàn, modifier an toàn, kiểm tra `gasleft()` trong vòng lặp (TLT-01, tr. 5). `data-v1` mới có kiểu modifier.
- Tràn số nguyên (IO) là một trong 7 loại lỗ hổng ở mức câu lệnh (TLT-20, tr. 11, Table 6).
- Danh sách SBP tổng hợp tay có thể thiếu, nên có mẫu bị gán nhãn sai (TLT-25, tr. 12).

**Điều lấy từ dữ liệu của tác giả [NTC]**

`sbp_info.json` mẫu của tác giả ghi SBP `SafeMath` với các API `add`, `mul`, `sub` (NTC-05). Kiểm kê D-10 cho thấy SafeMath là nhãn SBP nhiều nhất (`docs/reports/author-dataset.md` mục 2). Đếm thêm cho đặc tả này, trên 4.328 thư mục có `total_sbp.json` và `download_done.txt`:

| Phiên bản solc | Nhãn SafeMath | Tỷ lệ | Hàm có nhãn | Thư mục |
| --- | --- | --- | --- | --- |
| 0.4 | 1.787 | 1,6% | 840 | 50 |
| 0.5 | 12.549 | 10,9% | 4.191 | 299 |
| 0.6 | 61.860 | 53,9% | 19.100 | 1.102 |
| 0.7 | 18.419 | 16,1% | 7.452 | 591 |
| 0.8 | 20.098 | 17,5% | 7.556 | 733 |
| **Tổng** | **114.713** | | **39.139** | |

- Theo API: `sub` 34.934, `add` 33.397, `mul` 26.613, `div` 19.769.
- Theo thư viện (`sbp_lib`): `SafeMath` 97.625, `LowGasSafeMath` 3.456, `SafeMathUpgradeable` 3.231, `FixedPoint` 2.269, `SignedSafeMath` 1.531, `SafeMathInt` 1.358, `SafeInt256` 1.340, `ABDKMath64x64` 816.

Ba điểm nhóm rút ra từ bảng này, và cũng là lý do nhóm không chép cách làm của tác giả [ĐX]:
1. 17,5% nhãn nằm ở solc 0.8. Từ 0.8, trình biên dịch tự kiểm tra tràn, nên gỡ SafeMath **không** tạo lỗ hổng (trừ trong khối `unchecked`).
2. 17,2% nhãn là `div`, trong khi chia số không dấu không tràn được.
3. Nhãn gồm cả thư viện số có dấu và số thực điểm cố định, nên có lẽ tác giả nhận SafeMath theo tên thư viện và tên hàm [CXM].

Việc bài báo dùng đúng SafeMath làm SBP cho IO chưa có trích dẫn kèm trang: bản PDF trong `docs/` chỉ là trang tóm tắt, chưa đối chiếu được với bảng SBP của toàn văn [CXM].

**Phạm vi của nhóm [ĐX]**

- Tràn số **không dấu** do `+`, `-`, `*` ở **solc < 0.8** (0.4.24 tới 0.7.6, theo `configs/solc.yaml`).
- SBP kiểu **R2**: hàm bảo vệ tràn số, nhận theo **hành vi** của thân hàm (mục 3), không theo tên.
- Không xét: số có dấu, `div`, `mod`, `**`, phép ép kiểu thu hẹp, và mọi mã solc ≥ 0.8.
- Đơn vị dữ liệu như P-02: một hàm trong một biến thể của một tệp. Nhãn đặt ở từng nút câu lệnh của P-03.
- Bộ dữ liệu riêng `data-io-v1`, mô hình nhị phân riêng. Không gộp với reentrancy, không gộp bảng kết quả.

---

## 2. Thuật ngữ

| Thuật ngữ | Nghĩa |
| --- | --- |
| Kiểu T | Kiểu số nguyên không dấu `uintN` (kể cả `uint`) |
| Hàm R2 | Hàm thỏa mục 3 (hàm bọc kiểm tra tràn số) |
| Lời gọi R2 | `FunctionCall` mà khai báo được gọi (`referencedDeclaration`) là một hàm R2. Có ba dạng: **gắn** `a.add(b)` (qua `using L for T`), **tĩnh** `L.add(a, b)`, **nội bộ** `add(a, b)` (hàm R2 `internal`/`private` của chính hợp đồng hay hợp đồng cha) |
| Phép thô | `BinaryOperation` có toán tử `+`, `-`, `*` và kiểu kết quả là kiểu số nguyên (mục 7.2); phép gán gộp `+=`, `-=`, `*=`; `++`, `--` trên số nguyên |
| CHECK(E) | Câu lệnh chặn khi E sai: `require(E)`, `require(E, msg)`, `assert(E)`, `if (!E) revert…`, `if (!E) throw;`. Như CHECK của P-02 mục 2, chỉ khác điều kiện |

---

## 3. R2: nhận hàm bảo vệ tràn số theo hành vi [ĐX]

Một hàm F là **hàm R2 cho phép op ∈ {add, sub, mul}** khi thỏa cả bốn điều kiện:

1. **Vị trí:** F là `internal` hoặc `private`, nằm trong một `library` hoặc trong một hợp đồng. Hàm `public` của thư viện thì bị từ chối (`not_internal`), vì lời gọi tới nó là delegatecall chứ không chép mã vào chỗ gọi.
2. **Chữ ký:** hai tham số đầu (a, b) cùng một kiểu T không dấu; có thể có tham số thứ ba kiểu `string` (thông báo lỗi); trả về đúng một giá trị kiểu T.
3. **Thân khớp một mẫu**, với a, b là hai tham số đầu theo đúng thứ tự:

   | op | Phép tính | Kiểm tra |
   | --- | --- | --- |
   | add | `c = a + b`; c là biến cục bộ hoặc tham số trả về có tên. Phép gán có thể nằm ngay trong điều kiện: `require((c = a + b) >= a)` | CHECK(`c >= a`), CHECK(`c >= b`), CHECK(`c >= a && c >= b`), hoặc các dạng đối xứng (`a <= c`) |
   | sub | `a - b`, trả thẳng hoặc qua c | CHECK(`b <= a`) hay CHECK(`a >= b`) **trước** phép trừ; hoặc CHECK(`c <= a`) **sau** phép trừ |
   | mul | `c = a * b` | CHECK(`c / a == b`) hay CHECK(`c / b == a`); được phép kèm `a == 0 \|\|` trong điều kiện, hoặc câu lệnh `if (a == 0) return 0;` đứng trước |

   Giá trị trả về phải là kết quả của phép tính (`return c;`, `return a - b;`, hoặc tham số trả về có tên đã được gán).
4. **Không có gì khác:** thân chỉ gồm các câu lệnh của mẫu. Không ghi biến trạng thái, không gọi hàm nào khác ngoài `require`/`assert`/`revert`, không có inline assembly.

**Tên không phải tiêu chí.** Hàm tên `add` không kiểm tra tràn bị từ chối; hàm tên `plus` có kiểm tra đúng mẫu vẫn được nhận. Tên chỉ dùng để thống kê các hàm "tên giống SafeMath nhưng bị từ chối", như D-03 làm với khóa.

**Lý do từ chối** (ghi vào `data/io/r2_hits.jsonl` cho mọi hàm có tên khớp `io.safe_name_pattern`, hoặc có dấu hiệu kiểm tra tràn). `io.safe_name_pattern` là khóa mới của `configs/data.yaml`, cùng vai trò với `sbp.lock_name_pattern` của D-03: chỉ để thống kê và để nhận ra `unrecognized_safe_call` (mục 8), không dùng để nhận hàm R2:

| `reject_reason` | Khi nào |
| --- | --- |
| `signed_type` | T là kiểu có dấu (`int256`, …): ngoài phạm vi |
| `not_internal` | Hàm `public`/`external` |
| `signature_mismatch` | Số tham số, kiểu tham số hay kiểu trả về không đúng điều kiện 2 |
| `no_overflow_check` | Có phép tính nhưng không có CHECK đúng mẫu |
| `operand_order` | Phép tính không theo thứ tự (a, b), ví dụ `b - a` |
| `extra_statements` | Thân có câu lệnh ngoài mẫu |
| `out_of_scope_op` | `div`, `mod`, `pow` và các phép khác: không phải R2, chỉ ghi để thống kê |

Hàm R2 tìm được trong một đơn vị biên dịch được ghi kèm thư viện hoặc hợp đồng chứa nó, op, và dạng kiểm tra đã khớp.

---

## 4. Gỡ R2 (biến thể `strip-R2`) [ĐX]

### 4.1. Thao tác

Mỗi lời gọi R2 được thay bằng một phép thô `L OP R`, với OP là `+`, `-` hoặc `*`:

| Dạng gọi | L | R |
| --- | --- | --- |
| Gắn: `a.add(b)` | biểu thức nhận (`a`) | đối số thứ nhất (`b`) |
| Tĩnh: `L.add(a, b)` | đối số thứ nhất | đối số thứ hai |
| Nội bộ: `add(a, b)` | đối số thứ nhất | đối số thứ hai |

- **Đối số thông báo** (thứ ba) bị bỏ. Nếu nó không phải literal chuỗi, có thể có tác dụng phụ, nên loại cả hàm (`message_not_literal`, mục 8).
- **Lồng nhau:** gỡ từ trong ra ngoài, ghép theo byte span của tệp gốc. Ví dụ `a.mul(b).add(c)` thành `a * b + c`.
- **Ngoặc tối thiểu:** chỉ thêm ngoặc khi bỏ ngoặc sẽ đổi cách solc phân tích câu lệnh. Có hai trường hợp:
  - phép thô đứng ở chỗ cần biểu thức nguyên tố: trước `.member`, trước `[i]`, sau toán tử một ngôi, ví dụ `a.mul(b).div(c)` thành `(a * b).div(c)`;
  - phép thô làm toán hạng của một phép có độ ưu tiên cao hơn, hoặc bằng nhưng ở vế phải của `-`, ví dụ `a.sub(b.add(c))` thành `a - (b + c)`.

  Toán hạng L, R cũng được bọc ngoặc khi là phép hai ngôi, biểu thức điều kiện hay phép gán có độ ưu tiên thấp hơn OP: `L.mul(x + y, z)` thành `(x + y) * z`. Ngoặc có sẵn trong mã gốc được giữ. Lý do chọn ngoặc tối thiểu ở mục 10.
- **Ép kiểu:** nếu kiểu của L (`typeDescriptions.typeString`) khác T thì viết `T(L)`, để phép tính chạy ở đúng độ rộng T như trong thư viện. Literal có kiểu `int_const …` nên luôn bị ép, ví dụ `SafeMath.add(1, x)` thành `uint256(1) + x`. R không cần ép: lời gọi gốc đã biên dịch được, nên R đổi ngầm được sang T.
- **Một biến thể cho mỗi tệp:** biến thể `strip-R2` thay **mọi** lời gọi R2 trong tệp, như `strip-R1a` gỡ mọi modifier R1a (P-02 mục 3.3). Định nghĩa thư viện và câu `using … for …` giữ nguyên, để lời gọi `div`, `mod` còn lại vẫn biên dịch được.

### 4.2. Kiểm chứng (như D-04)

- Biến thể phải biên dịch được với **cùng** phiên bản solc. Không được: `strip_compile_failed`.
- So AST đã chuẩn hóa (`canonical` của `sbp_strip`, mở rộng từ "xóa nút" sang "thay nút"). Mỗi cây con của lời gọi R2 phải thành đúng một `BinaryOperation` có toán tử OP. Bên ngoài nó chỉ được có thêm `TupleExpression` (ngoặc) và phép ép kiểu `T(…)`. Hai toán hạng phải trùng cây con của toán hạng gốc. Phần còn lại của **mọi tệp** phải trùng hẳn. Không đạt: `ast_diff_mismatch`.

### 4.3. Ví dụ đã chạy thử (solc 0.4.26 và 0.5.17)

Hợp đồng viết cho đặc tả, dùng thư viện SafeMath dạng OpenZeppelin 2.x (`require`); `div` không kiểm tra tràn nên không phải R2.

```solidity
contract Token {
    using SafeMath for uint256;
    mapping(address => uint256) public balances;
    uint256 public totalSupply;
    uint256 public price = 10;
    function transfer(address to, uint256 value) public returns (bool) {
        require(value <= balances[msg.sender]);                               // 1
        balances[msg.sender] = balances[msg.sender].sub(value);              // 2
        balances[to] = balances[to].add(value);                              // 3
        return true;                                                         // 4
    }
    function buy(uint256 n) public payable {
        uint256 cost = n.mul(price);                                         // 1
        require(msg.value >= cost);                                          // 2
        totalSupply = totalSupply.add(n);                                    // 3
        balances[msg.sender] += n;                                           // 4
        uint256 fee = cost.mul(3).div(100);                                  // 5
        balances[address(this)] = SafeMath.add(balances[address(this)], fee); // 6
    }
}
```

Bản gỡ (chỉ các dòng đổi):

```solidity
        balances[msg.sender] = balances[msg.sender] - value;                 // 2
        balances[to] = balances[to] + value;                                 // 3
        uint256 cost = n * price;                                            // 1
        totalSupply = totalSupply + n;                                       // 3
        uint256 fee = (cost * 3).div(100);                                   // 5
        balances[address(this)] = balances[address(this)] + fee;             // 6
```

| Hàm | Nút | `arith_ops` | Nhãn L2 | Vì sao |
| --- | --- | --- | --- | --- |
| transfer | 1 | `[]` | 0 | Không có phép đã gỡ |
| transfer | 2 | `["-"]` | **1** | `sub` đã gỡ |
| transfer | 3 | `["+"]` | **1** | `add` đã gỡ |
| transfer | 4 | `[]` | 0 | |
| buy | 1 | `["*"]` | **1** | `mul` đã gỡ |
| buy | 2 | `[]` | 0 | |
| buy | 3 | `["+"]` | **1** | `add` đã gỡ |
| buy | 4 | `["+"]` | 0 | Phép thô có sẵn, lập trình viên không bảo vệ: thuộc tập ứng viên, nhãn 0 |
| buy | 5 | `["*"]` | **1** | `mul` đã gỡ; `div` giữ nguyên |
| buy | 6 | `["+"]` | **1** | Dạng tĩnh `SafeMath.add` đã gỡ |

Kết quả chạy thử trên cả hai phiên bản:
- tìm lại được đủ 6/6 phép đã thay trong AST của bản gỡ, và `enclosing_statement` (G-02) cho đúng các nút ở bảng trên;
- số nút AST đổi đúng như mục 4.2:
  - `transfer`: `FunctionCall` −2, `MemberAccess` −2, `BinaryOperation` +2;
  - `buy`: `FunctionCall` −4, `MemberAccess` −4, `Identifier` −1 (chữ `SafeMath` của dạng tĩnh), `BinaryOperation` +4, `TupleExpression` +1 (ngoặc trước `.div`).

Nút 2 của `transfer` minh họa giới hạn của nhãn: `require` ở nút 1 đã chặn trường hợp trừ âm, nên phép trừ đã gỡ thực ra không tràn được, nhưng vẫn mang nhãn 1 (mục 6).

---

## 5. Biến thể và tập mẫu

| `variant` | Sinh từ | Hàm trở thành mẫu |
| --- | --- | --- |
| `stripped` | Biến thể `strip-R2` của tệp | Hàm có ít nhất một lời gọi R2 đã thay |
| `original_unguarded` | Tệp gốc | Hàm **không** có lời gọi R2 nào |

- **Không đưa hàm gốc có lời gọi R2 vào tập mẫu**, giống P-02 mục 5. Nếu đưa vào, cùng một hàm xuất hiện hai lần, chỉ khác `a.add(b)` với `a + b`, và mô hình học được mẹo "có lời gọi `.add` thì nhãn 0" thay vì học khi nào phép tính cần bảo vệ.
- **Phạm vi hàm** như P-02 mục 5: hàm có thân, `kind` ∈ {`function`, `fallback`, `receive`}, trong `contract` (kể cả `abstract`); không xét `constructor`, hàm trong `library`, hàm trong `interface`. Thêm điều kiện: đơn vị biên dịch dùng solc < 0.8.
- **`neutral_source`** (chỉ với `original_unguarded`):
  - `unguarded_in_safemath_contract`: hợp đồng dẫn xuất cuối cùng chứa hàm có ít nhất một hàm khác dùng R2. Cách tính như P-02 mục 7, thay "SBP" bằng "lời gọi R2";
  - `contract_without_safemath`: các trường hợp còn lại.

---

## 6. Luật nhãn L2 [ĐX]

**L2:** trong một mẫu `stripped`, mỗi **nút câu lệnh chứa ít nhất một phép thô sinh ra từ việc gỡ R2** được gán **1**. Nút được tìm bằng `enclosing_statement` (G-02) trên AST của biến thể, theo đúng bảng ánh xạ của P-02 mục 6.3; ví dụ phép đã gỡ nằm trong điều kiện `if` thì nhãn đặt ở nút phần đầu của `if`. Mọi nút khác của hàm, kể cả nút có phép thô có sẵn, và mọi nút của mẫu `original_unguarded`, được gán **0**.

> Nhãn 1 nghĩa là "lập trình viên đã thấy phép tính này cần bảo vệ", **không** có nghĩa là chắc chắn tràn được (ví dụ ở mục 4.3, nút 2 của `transfer`). Nhãn 0 **không** có nghĩa là đã chứng minh an toàn. Cách hiểu này giống L1 của reentrancy (P-02 mục 6).

---

## 7. Trường dữ liệu mới

### 7.1. `sample-v2` (chỉ dùng cho X-04)

`sample-v1` giữ nguyên cho reentrancy. `sample-v2` = `sample-v1` với các thay đổi sau; schema mới ở `schemas/sample-v2.schema.json`, validator nhận cả hai phiên bản.

| Trường | Thay đổi |
| --- | --- |
| `schema_version` | `sample-v2` |
| `vulnerability` | Mới, bắt buộc: `"integer-overflow"` |
| `sample_id` | Hậu tố `strip-R2` hoặc `orig` |
| `sbp[]` | Mỗi lời gọi đã thay một phần tử `{type: "R2", name: "<thư viện hoặc hợp đồng>.<hàm>", pattern: "add" \| "sub" \| "mul", form: "bound" \| "static" \| "internal", removed_src: <src của lời gọi trong tệp gốc>}` |
| `statement_labels[]` | `rule: "L2"`; thêm `ops` (các phép đã gỡ trong câu lệnh); `call_kind` là `call_kind` của câu lệnh hoặc `null` |
| `statement_arith[]` | Mới, bắt buộc: `{stmt_src, ops}` cho **mọi** câu lệnh có phép thô (sau khi gỡ), ở mọi mẫu. Tương tự `statement_calls` |
| `statement_calls[]` | Giữ nguyên và vẫn bắt buộc. Loại câu lệnh External/Internal FunctionCall của mô hình lấy từ `call_kind` (sổ căn cứ K4), nên đầu vào của mô hình phải được tính giống hệt reentrancy |
| `neutral_source` | `unguarded_in_safemath_contract` \| `contract_without_safemath` \| `null` |

### 7.2. `graph-v2`: trường `vulnerability` và `arith_ops`

Định nghĩa chung ở `def-use-spec.md` mục 6. Với X-04:

- `vulnerability = "integer-overflow"`; `data_edges` vẫn được tính, nhưng mô hình X-04 không dùng (cấu hình không có `data_edges: true`).
- `arith_ops` của một nút: tập các token trong {`+`, `-`, `*`} lấy từ phần thuộc nút (P-03 mục 2.1). Nguồn của token:
  - `BinaryOperation` có toán tử `+`, `-`, `*` mà `typeString` của kết quả khớp đúng `^u?int[0-9]*$`. Biểu thức hằng (`int_const …`, `rational_const …`) bị loại, vì được tính lúc biên dịch;
  - `Assignment` có toán tử `+=`, `-=`, `*=` trên số nguyên;
  - `UnaryOperation` `++` (cho token `+`) và `--` (cho token `-`) trên số nguyên.
- Validator: với `integer-overflow`, nhãn 1 chỉ được đặt ở nút có `arith_ops` khác rỗng. L2 luôn thỏa điều này, vì phép đã gỡ có kiểu T.

---

## 8. Ca bị loại

Ghi vào `data/io/excluded.jsonl`, cùng cột với `data/samples/excluded.jsonl` của D-05.

| `excluded_reason` | Khi nào |
| --- | --- |
| `sbp_helper` | Hàm là một hàm R2 nằm trong hợp đồng (hàm R2 trong thư viện đã nằm ngoài phạm vi, `in_library`) |
| `unrecognized_safe_call` | Hàm gọi một hàm có tên khớp `io.safe_name_pattern` nhưng bị mục 3 từ chối, ví dụ SafeMath có dấu hay một mẫu lạ. Không rõ phép tính đó có được bảo vệ không, nên không đưa vào biến thể nào |
| `message_not_literal` | Lời gọi R2 có đối số thông báo không phải literal chuỗi |
| `strip_compile_failed`, `ast_diff_mismatch` | Như D-04, cho biến thể `strip-R2` |
| `empty_body`, `too_many_nodes`, `unsupported_construct` | G-02 bỏ qua hàm |
| `function_named_constructor` | Như P-02 mục 8 |

Đơn vị biên dịch dùng solc ≥ 0.8 nằm ngoài phạm vi: không ghi từng hàm, chỉ đếm số đơn vị trong báo cáo.

---

## 9. Dữ liệu `data-io-v1`

- **Nguồn:** như D-01 (`sbp_dataset`, `smartbugs_wild`), chỉ đơn vị biên dịch dùng solc < 0.8. Máy hiện không còn `data/manifest.csv`: dựng lại bằng `python -m sbpvd.data.collect`, đối chiếu sha256 với giá trị đã ghi ở `docs/reports/compile-stats.md` trước khi đi tiếp. Lệch thì dừng.
- **Lọc trùng và chia tập** bằng `data.dedup_split` với đúng cấu hình của D-06 (MinHash, Jaccard ≥ 0,8, trùng hàm theo hash token AST, 80/10/10 theo nhóm, phân tầng theo nhóm có nhãn dương).
- **Ràng buộc với `data-v1`** [ĐX]: nhóm nào chứa hợp đồng đã có trong `data-v1` thì lấy tập (train, val, test) của hợp đồng đó. Nếu các hợp đồng như vậy trong một nhóm thuộc nhiều tập khác nhau, ưu tiên test, rồi val, rồi train, và ghi số nhóm như vậy vào báo cáo. Nhờ vậy một hợp đồng nằm trong test của reentrancy không vào train của tràn số.
- **Khóa:** `configs/data-io-v1.lock.json`, tag Git `data-io-v1`. Từ vựng dựng chỉ từ train của `data-io-v1`.

**Ước lượng quy mô (khảo sát trước khi làm, chưa phải số liệu chính thức):**

- Đếm cả kho bằng tìm chuỗi `using SafeMath` trên tệp `.sol` của `data/raw`: 8.201 trên 63.649 tệp của `sbp_dataset`, 22.892 trên 47.398 tệp của `smartbugs_wild`.
- Mẫu ngẫu nhiên 3.000 trên 111.047 tệp (seed 0), đọc `pragma` và tìm bằng biểu thức chính quy, chưa biên dịch, chưa lọc trùng:

  | Phiên bản theo `pragma` | Tệp | Tệp có `using <thư viện tên chứa "math"> for …` | Lời gọi `.add`/`.sub`/`.mul` trong các tệp đó |
  | --- | --- | --- | --- |
  | 0.4 | 1.158 | 553 (48%) | 7.004 |
  | 0.5 | 138 | 58 (42%) | 1.074 |
  | 0.6 | 615 | 169 (27%) | 2.293 |
  | 0.7 | 164 | 28 (17%) | 416 |
  | 0.8 | 870 | 34 (4%) | 733 |

- Khoảng 39% tệp solc < 0.8 trong mẫu dùng một thư viện kiểu SafeMath, nên dữ liệu đủ lớn. Nhiều tệp là bản sao của cùng một mẫu token, nên số mẫu sau D-06 sẽ ít hơn nhiều; số chính thức ghi ở báo cáo X-04.

---

## 10. Nguy cơ học tắt và cách đo [ĐX]

| Nguy cơ | Vì sao xảy ra | Cách xử lý |
| --- | --- | --- |
| "Có phép số học thì nhãn 1" | Mọi nhãn 1 đều có `arith_ops` khác rỗng | Báo chỉ số trên **tập ứng viên** (nút có `arith_ops` khác rỗng) và so với baseline luật **B0-io** (báo mọi nút có phép thô) |
| Dấu vết của phép gỡ | Bản gỡ có thể có thêm ngoặc (`TupleExpression`), phép ép kiểu `T(…)`, và dạng `x = x + y`, trong khi mã viết tay thường dùng `x += y` | Chỉ thêm ngoặc và ép kiểu khi bắt buộc (mục 4.1). Đo trên train và validation: tỷ lệ mỗi dấu vết ở nút nhãn 1 so với nút ứng viên nhãn 0; F1 trên tập ứng viên của validation khi dùng luật "câu lệnh dạng `x = x op y` thì nhãn 1" |
| Phong cách hợp đồng | Mẫu `stripped` đến từ hợp đồng dùng SafeMath, vốn mới hơn và theo mẫu OpenZeppelin | Tỷ lệ cảnh báo nhầm theo `neutral_source`; nhóm `unguarded_in_safemath_contract` có cùng phong cách |

**Chốt trước:** dạng gỡ (ngoặc tối thiểu, giữ `x = x + y`) không đổi sau khi đã thấy kết quả mô hình. Nếu luật dạng câu lệnh ở trên đạt F1 ≥ 0,9 trên tập ứng viên của validation, báo cáo phải ghi rõ nhãn gần như suy được từ dạng câu lệnh, và mọi kết quả của mô hình được đọc kèm cảnh báo đó.

---

## 11. Thí nghiệm và chỉ số

| Mã | Nội dung |
| --- | --- |
| **X4-tune** | SS-GNN, B2, B3 (`arch: paper`, nhị phân) trên **lưới thu gọn** của P-04 mục 6.1 (6, 6 và 2 cấu hình), seed 0, train → validation của `data-io-v1`. Chọn final theo F1 câu lệnh trên validation |
| **X4-main** | Ba mô hình final, seed 0, 1, 2, mỗi (phương pháp, seed) chạy test **một lần** qua khóa test. B0-io chạy một lần. Registry ghi `X4-tune`, `X4-main`; kết quả ở `results/x04/` |
| **Chỉ số** | P-04 mục 7.1 (câu lệnh), 7.3 (hợp đồng), 7.4 (trung bình ± độ lệch chuẩn, bootstrap ghép cặp theo hợp đồng). **Tập ứng viên** đổi thành nút có `arith_ops` khác rỗng. Bảng tách theo phép (`+`, `-`, `*`) thay cho bảng theo `call_kind`; tỷ lệ cảnh báo nhầm theo `neutral_source` |
| **Phép so** | SS-GNN với B0-io, B2, B3; hiệu được gọi là "rõ" khi khoảng bootstrap 95% không chứa 0 (P-04 mục 7.4) |
| **Chấm tay** | Theo `audit-protocol.md`: chọn ngẫu nhiên 50 nút nhãn 1 và 50 nút ứng viên nhãn 0 trong test; với mỗi nút, chấm "phép tính có thể tràn khi bỏ bảo vệ không" (có / không, vì đã có kiểm tra trước / không rõ). Ghi rõ người chấm. Chỉ dùng để báo cáo, không dùng để chỉnh mô hình |

- `prediction-v1` và `metrics-v1` chưa có trường loại lỗ hổng và chưa có phương pháp `b0io`. Giai đoạn 2 tăng lên `prediction-v2`, `metrics-v2`, cùng lần với phương pháp `b4` của X-08 (`smartcheck-protocol.md` mục 7).
- Không so với số IO của Table 6 trong bài báo: khác dữ liệu, khác luật nhãn, khác phạm vi phiên bản (K9).

---

## 12. Giới hạn đã biết

- Chỉ số không dấu, chỉ `+`, `-`, `*`, chỉ solc < 0.8. Mã solc ≥ 0.8 dùng `unchecked` không được xét.
- Nhãn theo ý định của lập trình viên (mục 6). Phép tính được kiểm tra bằng `require` riêng thay cho SafeMath mang nhãn 0, dù an toàn như nhau.
- Hàm R2 có mẫu lạ bị từ chối, và hàm gọi nó bị loại (`unrecognized_safe_call`), nên dữ liệu thiên về các thư viện phổ biến.
- Không theo luồng giữa các hàm: một phép thô trong hàm nội bộ mà mọi chỗ gọi đều đã kiểm tra trước vẫn có thể mang nhãn 1 nếu nó vốn dùng SafeMath.

---

## 13. Kiểm tra ở giai đoạn 2

- **Fixture R2**, nhận: OpenZeppelin 1.x (`assert`), 2.x (`require`), 3.x (có thông báo), kiểu DSMath (tham số trả về có tên), kiểu gán trong điều kiện (solc 0.7). Từ chối: không kiểm tra, có dấu, sai thứ tự, thừa câu lệnh.
- **Fixture gỡ:** ba dạng gọi, lồng nhau, các ca độ ưu tiên ở mục 4.1, ca ép kiểu, ca có thông báo; 100% biên dịch được; AST chỉ khác ở các nút đã thay.
- **Fixture nhãn L2** với đáp án viết tay (gồm ví dụ mục 4.3).
- `dedup_split check` không rò rỉ giữa các tập; khóa `data-io-v1`.
- `run_full --mock` cho chế độ `--x04`; `run_full --verify` sau khi chạy thật.

---

## 14. Điểm cần xác minh (CXM)

| CXM | Ảnh hưởng |
| --- | --- |
| Bảng SBP của toàn văn có ghi SafeMath cho IO không, có gồm `div` không (bản PDF trong `docs/` chỉ là trang tóm tắt) | Câu chữ ở mục 1; phạm vi R2 vẫn là ĐX |
| Tác giả nhận SafeMath theo tên hay theo hành vi; vì sao gán nhãn cả ở solc 0.8 | Chỉ ảnh hưởng phần so sánh mô tả với dữ liệu tác giả, như D-10 |
| Giá trị sha256 của `data/manifest.csv` dựng lại khớp `compile-stats.md` | Không khớp thì dừng X-04 (rủi ro "biên dịch lại cho bản hơi khác" của kế hoạch) |
