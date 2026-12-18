# Đặc tả cạnh phụ thuộc dữ liệu def-use (X-05)

| | |
| --- | --- |
| Mã việc | X-05 (việc mở rộng, mở lại phạm vi theo quyết định của Danh) |
| Phiên bản | `defuse-spec-v1` |
| Trạng thái | Bản giai đoạn 1 (lý thuyết), chờ duyệt. Chưa có mã |
| Đặc tả liên quan | [`code-graph-spec.md`](code-graph-spec.md) (P-03: nút, CFG), [`model-eval-protocol.md`](model-eval-protocol.md) (P-04: mô hình, chỉ số, bootstrap), [`overflow-label-spec.md`](overflow-label-spec.md) (X-04: dùng chung `graph-v2`) |
| Dùng bởi | X-05: `graph/defuse.py`, schema `graph-v2`, `data/splits-v2`, `tensor-v3`/`packed-v3`, `run_full --x05`. X-04: schema `graph-v2` |

Nhãn nguồn: **[TL]** theo toàn văn bài báo, kèm trang (mã TLT ở `docs/evidence-log.md` mục 13); **[NTC]** nguồn thứ cấp hoặc mã, dữ liệu của tác giả; **[ĐX]** nhóm đề xuất; **[CXM]** cần xác minh.

---

## 1. Căn cứ và phạm vi

**Điều bài báo nói [TL]**

- Đồ thị mã lấy CFG của Slither làm nền, rồi thêm luồng dữ liệu giữa các câu lệnh theo chuỗi define-use của từng biến. Cạnh có hướng, gồm cả luồng điều khiển lẫn luồng dữ liệu (TLT-04, tr. 6–7: "we extract the data flow between statements through each variable's define-use chain"; "the directed edges indicating the control flows and data flows").
- Mô hình tổng hợp thông tin từ tập láng giềng N(i) của mỗi nút (Pt. 1, Pt. 4–5; TLT-09, TLT-11, tr. 7–8). Bài báo không nói N(i) phân biệt cạnh điều khiển với cạnh dữ liệu.

**Điều bài báo không nói**

Định nghĩa chính xác của "define-use chain" (reaching definitions hay chỉ cặp ghi, đọc kề nhau), cách xử lý mapping, mảng, struct, tham số, biến trạng thái và lời gọi hàm nội bộ. Mã BSP_SC có import một bộ phân tích luồng dữ liệu, nhưng mã đó không có trong repo nên không xem được (NTC-14) [CXM]. Mọi quy tắc dưới đây vì thế là **[ĐX]**.

**Hiện trạng của nhóm**

`graph-v1` không có cạnh dữ liệu (sổ căn cứ mục 14, K1). Định danh trong cây AST của nút đã được chuẩn hóa thành token vai trò (`STATE_VAR`, `LOCAL_VAR`, …; P-03 mục 5.2), nên **không dựng lại được def-use từ `graph-v1`**. X-05 tính def-use từ AST của solc ngay lúc xuất đồ thị (G-04), dùng `referencedDeclaration` để biết hai lần xuất hiện có cùng là một biến hay không.

**Phạm vi**

- Trong **một hàm**, giữa các **nút câu lệnh** của P-03. Không có cạnh tới hay từ nút ảo (ENTRY, EXIT, `v_fun`, `v_loop`).
- Không phân tích liên thủ tục, không xét modifier, không xét inline assembly (mục 5).
- `data-v1` giữ nguyên. Cạnh dữ liệu là trường mới của `graph-v2`; cách chia tập, nhãn và nút không đổi.

---

## 2. Thuật ngữ

| Thuật ngữ | Nghĩa |
| --- | --- |
| Biến | Một `VariableDeclaration` của solc: biến trạng thái, biến cục bộ, tham số, tham số trả về. Khóa của biến là **id của khai báo** (`referencedDeclaration` của `Identifier`), không phải tên. Hai biến cùng tên ở hai phạm vi là hai biến khác nhau |
| Nút sống | Nút câu lệnh không có `unreachable = true` (P-03 mục 3.2, G-03) |
| Ghi mạnh (strong def) | Câu lệnh gán **cả** biến: vế trái là đúng một `Identifier`. Ghi mạnh thay hẳn giá trị cũ, nên chặn (KILL) mọi lần ghi khác của biến đó |
| Ghi yếu (weak def) | Câu lệnh chỉ sửa **một phần** biến: vế trái là `IndexAccess`, `IndexRangeAccess` hay `MemberAccess` có gốc là biến đó, hoặc `push`/`pop`. Ghi yếu không chặn lần ghi nào |
| Đọc (use) | Một `Identifier` trỏ tới biến và không nằm ở vị trí chỉ-ghi |
| Gốc của vế trái | Đi theo `baseExpression`/`expression` qua các `IndexAccess`, `IndexRangeAccess`, `MemberAccess` cho tới khi gặp nút khác. Ví dụ gốc của `balances[msg.sender]` là `balances`, gốc của `s.items[i].x` là `s` |
| Phần thuộc nút | Như P-03 mục 2.1: câu lệnh thường là cả câu lệnh; nút phần đầu (`if`, `while`, `do-while`, `for`, `try`) chỉ gồm các phần đầu (điều kiện, khởi tạo, cập nhật, lời gọi sau `try`). Thân là các nút riêng |

---

## 3. Đọc và ghi của từng nút

Với mỗi nút sống n, duyệt phần thuộc nút để lấy ba tập: `DEF_s(n)` (ghi mạnh), `DEF_w(n)` (ghi yếu), `USE(n)` (đọc). Biến dựng sẵn (`msg`, `block`, `now`, `this`, …; `is_builtin` của G-01) và khai báo không phải biến (hàm, sự kiện, hợp đồng, kiểu) bị bỏ qua.

| Cấu trúc | Ghi | Đọc | Ghi chú |
| --- | --- | --- | --- |
| `x = e` với `x` là `Identifier` | x mạnh | biến trong e | Đúng cho mọi kiểu, kể cả mapping, mảng, struct, con trỏ `storage` (gán lại cả biến) |
| `a[i] = e`, `a[i].f = e`, `s.f = e`, `a[i:j]…` | gốc a (hoặc s) **yếu** | biến trong e, trong mọi biểu thức chỉ số (`i`, `j`) | Không coi là đọc a |
| `x op= e` (`+=`, `-=`, `*=`, `/=`, `%=`, `|=`, `&=`, `^=`, `<<=`, `>>=`) | như dòng `=` (mạnh nếu `Identifier`, yếu nếu không) | **thêm** gốc của vế trái, cùng biến trong e và chỉ số | Vừa đọc vừa ghi |
| `x++`, `++x`, `x--`, `--x` | như dòng `op=` | gốc của toán hạng | Vừa đọc vừa ghi |
| `delete x` | x mạnh nếu `Identifier`, gốc yếu nếu không | chỉ số trong toán hạng | **Chỉ ghi**: `delete` đặt lại giá trị mặc định mà không đọc giá trị cũ |
| `a.push(e)`, `a.pop()`, `a.push()` (hàm dựng sẵn) | gốc a yếu | gốc a, biến trong e | `push`/`pop` đọc độ dài của mảng |
| `a.length = n` (solc < 0.6) | gốc a yếu | biến trong n | Vế trái là `MemberAccess` |
| `T x;`, `T x = e;` | x mạnh | biến trong e | Khai báo không có giá trị đầu vẫn là ghi mạnh (giá trị mặc định) |
| `(T x, , U y) = e;`, `var (x, y) = e;` (0.4) | mỗi biến khai báo, mạnh | biến trong e | Thành phần rỗng bỏ qua |
| `(x, a[i]) = e;` | từng thành phần theo các dòng trên | biến trong e, chỉ số | Bộ (tuple) xét từng vế |
| Biểu thức lồng, ví dụ `if ((x = f()) > 0)` | theo các dòng trên, ở nút chứa biểu thức | | Phép gán trong điều kiện thuộc nút phần đầu |
| Phần đầu `try` | mỗi tham số của mọi mệnh đề (`returns (uint v)`, `catch Error(string memory r)`, …), mạnh | biến trong lời gọi | Các tham số này không thuộc phần nào khác; gán chúng cho nút phần đầu `try` |
| `InlineAssembly` | không | không | Nút mờ (P-03 mục 8); hạn chế ở mục 5 |
| Vế trái không thuộc các dạng trên | không | biến trong vế trái | Ví dụ hàm trả về tham chiếu `storage` |

**Thứ tự trong một nút.** Mọi phép đọc của nút coi như xảy ra **trước** mọi phép ghi của chính nút đó. Ví dụ `x = x + 1` đọc giá trị x đến từ nút khác. Nút phần đầu `for` gộp khởi tạo, điều kiện và cập nhật nên có thể vừa ghi vừa đọc `i`; quan hệ giữa các phần đầu với nhau là cạnh tự nối và bị bỏ (mục 4.3).

**Ghi mạnh thắng ghi yếu.** Nếu một nút vừa ghi mạnh vừa ghi yếu cùng một biến, biến đó tính là ghi mạnh ở nút này.

---

## 4. Reaching definitions và cạnh def-use

### 4.1. Phương trình

Một **định nghĩa** là cặp (n, x): nút n ghi biến x, mạnh hoặc yếu. Với `pred(n)` là các nút đứng trước n trên CFG, chỉ xét cạnh có cả hai đầu là ENTRY hoặc nút sống:

```text
GEN(n)  = { (n, x) : x ∈ DEF_s(n) ∪ DEF_w(n) }
KILL(n) = { (m, x) : x ∈ DEF_s(n), m ≠ n, m ghi x }
IN(n)   = ⋃_{p ∈ pred(n)} OUT(p)          IN(ENTRY) = OUT(ENTRY) = ∅
OUT(n)  = GEN(n) ∪ (IN(n) − KILL(n))

DU = { (d, u) : d ≠ u, ∃ x ∈ USE(u) với (d, x) ∈ IN(u) }
```

Nói bằng lời: có cạnh **d → u** khi câu lệnh d ghi biến x, câu lệnh u đọc x, và trên CFG có một đường đi từ d tới u mà không câu lệnh nào ở giữa ghi mạnh x. Ghi yếu không cắt đường đi: sau `a[i] = 1; a[j] = 2;`, một lần đọc `a` nhận cạnh từ **cả hai** câu lệnh.

### 4.2. Thuật toán

Điểm bất động theo danh sách việc (worklist):

1. Gán `OUT(n) = ∅` cho mọi nút sống; đưa mọi nút sống vào hàng đợi theo thứ tự id.
2. Lấy n ra khỏi hàng đợi; tính `IN(n)`, rồi `OUT(n)` theo mục 4.1.
3. Nếu `OUT(n)` đổi, đưa mọi nút sống đứng sau n trên CFG vào hàng đợi (nếu chưa có).
4. Lặp đến khi hàng đợi rỗng. Thuật toán dừng vì các tập chỉ lớn lên và bị chặn bởi tập hữu hạn mọi định nghĩa của hàm.

Cạnh `loop_back`, `break`, `continue` của G-03 tự cho quan hệ giữa các vòng lặp (loop-carried), không cần xử lý riêng. Cạnh `return`, `revert` dẫn tới EXIT; EXIT không đọc biến nào nên không sinh cạnh.

### 4.3. Hậu xử lý

- **Bỏ cạnh tự nối** (d = u). Mô hình đã có vòng tự thân (P-04 mục 6.1), nên cạnh tự nối không thêm thông tin.
- **Gộp theo cặp nút:** nhiều biến cùng nối d → u chỉ cho **một** cạnh. Cạnh dữ liệu không mang loại hay tên biến, vì lớp attention theo loại câu lệnh không dùng loại cạnh (P-04 mục 3.1).
- Sắp cạnh theo (d, u).
- Nút không sống không có cạnh dữ liệu nào, vào hay ra.

---

## 5. Giới hạn đã biết [ĐX]

| Giới hạn | Hệ quả |
| --- | --- |
| Không có cạnh từ ENTRY cho tham số và biến trạng thái | Lần đọc đầu tiên của tham số hay biến trạng thái (giá trị có từ trước khi hàm chạy) không có cạnh. Theo TLT-04 (tr. 6–7), cạnh nối **giữa các câu lệnh**, nên nhóm giữ đúng như vậy |
| Không liên thủ tục | Hàm nội bộ được gọi có ghi biến trạng thái thì lời gọi đó không tính là ghi; modifier không có trong đồ thị (P-03) nên cũng không có def-use |
| Không theo bí danh (alias) | `Info storage s = infos[id]; s.amount = 0;` là ghi yếu `s`, không phải ghi `infos`; lần đọc `infos[id].amount` sau đó không nhận cạnh |
| Inline assembly | Nút mờ: không đọc, không ghi |
| Biểu thức điều kiện, ngắn mạch | `c ? (x = 1) : (y = 2)` tính cả hai phép gán là ghi mạnh, dù chỉ một phép chạy thật |
| Tham số trả về có tên | `return;` hay hết hàm ngầm đọc tham số trả về; nhóm không tạo cạnh cho lần đọc ngầm này |
| Hàm bị bỏ qua | Hàm không có trong `samples` hay bị G-02 bỏ qua thì không có đồ thị, nên cũng không có def-use (P-02 mục 6.3) |

**Hệ quả quan trọng với reentrancy.** Ở mẫu reentrancy điển hình, lần ghi trạng thái nằm sau lời gọi ra ngoài (ví dụ `balances[msg.sender] = 0`) không có lần đọc nào sau nó trong cùng hàm, nên **không nhận cạnh dữ liệu** (ví dụ 7.1, nút 5). Quan hệ "đọc số dư → gọi ra ngoài → ghi số dư" đi qua biến trạng thái. Theo định nghĩa ở mục 4, chỉ nửa đầu tạo cạnh: đọc số dư vào biến cục bộ rồi dùng biến đó ở lời gọi (1→3 ở ví dụ 7.1). Nửa sau, ghi số dư sau lời gọi, không tạo cạnh nào. Vì vậy cạnh def-use có thể giúp ít cho reentrancy. Kết quả nào cũng là kết quả hợp lệ; luật kết luận chốt ở mục 8.3.

Phương án **không làm** ở X-05, ghi lại để Danh cân nhắc: thêm cạnh "đọc trước, ghi sau" (anti-dependence, đọc x ở u rồi ghi x ở d). Cạnh này nối thẳng câu lệnh kiểm tra với câu lệnh ghi trạng thái, nhưng nằm ngoài định nghĩa define-use của bài báo (TLT-04, tr. 6–7).

---

## 6. Schema `graph-v2` (chung cho X-05 và X-04)

`graph-v2` = `graph-v1` thêm ba trường dưới đây. Mọi trường cũ và mọi bất biến cũ của `graph-v1` giữ nguyên. Schema mới ở `schemas/graph-v2.schema.json`; `graph/validate.py` nhận cả hai phiên bản. Theo quy tắc của repo, mọi module đọc đồ thị phải được cập nhật để nhận `graph-v2`.

| Trường | Cấp | Kiểu | Ý nghĩa |
| --- | --- | --- | --- |
| `vulnerability` | đồ thị | `"reentrancy"` \| `"integer-overflow"` | Loại lỗ hổng của nhãn. Đồ thị của X-05 ghi `reentrancy`; của X-04 ghi `integer-overflow` |
| `data_edges` | đồ thị | mảng các cặp `[nguồn, đích]` (số nguyên) | Cạnh def-use theo mục 4. Bắt buộc, có thể rỗng |
| `arith_ops` | nút | mảng con không trùng, đã sắp, của `["*", "+", "-"]` | Phép số học thô trên kiểu số nguyên trong phần thuộc nút (X-04, đặc tả tràn số mục 7.2). Nút ảo luôn `[]` |

**Bất biến mới (validator kiểm tra)**

1. Mỗi cặp trong `data_edges` có hai đầu khác nhau, đều là nút câu lệnh (không ảo) có `unreachable = false`.
2. Không có cặp trùng; các cặp sắp theo (nguồn, đích).
3. Với mọi cạnh d → u trong `data_edges`, có đường đi trên `edges` (CFG) từ d tới u. Đây là hệ quả của mục 4, giúp bắt lỗi cài đặt.
4. Luật nhãn theo `vulnerability`: `reentrancy` thì nhãn 1 chỉ đặt ở nút có `call_kind` (như `graph-v1`); `integer-overflow` thì nhãn 1 chỉ đặt ở nút có `arith_ops` khác rỗng.

**Đối chiếu với `data-v1`.** Với mọi đồ thị của `data/splits-v2`: bỏ `data_edges`, `vulnerability`, `arith_ops` và đổi `schema_version` về `graph-v1` thì phải ra **đúng từng byte** (sau khi chuẩn hóa JSON) đồ thị cùng `graph_id` trong `data/splits` của `data-v1`. Kiểm tra này bắt buộc trước khi huấn luyện; lệch một đồ thị là dừng.

---

## 7. Ví dụ tính tay

Năm hàm dưới đây đã được tính bằng một nguyên mẫu chạy trên đúng `extract_function` (G-02) và `build_cfg` (G-03) của repo, với AST thật của solc. Kết quả trùng nhau ở mọi phiên bản đã thử (ghi ở từng ví dụ). Nguyên mẫu chỉ dùng để kiểm đặc tả, chưa phải mã của repo. Ở giai đoạn 2, năm hàm này thành fixture `tests/fixtures/defuse/` kèm đáp án viết tay.

Ký hiệu: m = ghi mạnh, y = ghi yếu. Nút 0 là ENTRY.

### 7.1. Hàm rút tiền có lỗ hổng (solc 0.8.34; bản 0.4.26 dùng `call.value` cho cùng kết quả)

```solidity
mapping(address => uint256) public balances;
function withdraw() public {
    uint256 amount = balances[msg.sender];            // 1
    require(amount > 0);                              // 2
    (bool ok, ) = msg.sender.call{value: amount}(""); // 3
    require(ok);                                      // 4
    balances[msg.sender] = 0;                         // 5
}
```

| Nút | Ghi | Đọc |
| --- | --- | --- |
| 1 | amount (m) | balances |
| 2 | — | amount |
| 3 | ok (m) | amount |
| 4 | — | ok |
| 5 | balances (y) | — |

CFG: 0→1→2→3→4→5→EXIT. **DU: 1→2, 1→3 (amount); 3→4 (ok).** Nút 5 không có cạnh dữ liệu (mục 5). Ở bản 0.4.26, câu lệnh 3 và 4 gộp thành `require(msg.sender.call.value(amount)())`, nên DU chỉ còn 1→2, 1→3.

### 7.2. Hàm có `if` lồng (fixture P-03 `g02_if_else.sol`; solc 0.4.26 và 0.8.34)

```solidity
uint256 public level;
function classify(uint256 x) public returns (uint256) {
    if (x > 100) {              // 1
        level = 3;              // 2
    } else {
        if (x > 10) {           // 3
            level = 2;          // 4
        }
        level = level + 1;      // 5
    }
    if (x == 0) return 0;       // 6, 7
    return level;               // 8
}
```

CFG (G-03): 0→1; 1→2 (true), 1→3 (false); 2→6; 3→4 (true), 3→5 (false); 4→5; 5→6; 6→7 (true), 6→8 (false).

Nút 2, 4, 5 ghi mạnh `level`; nút 5, 8 đọc `level`; `x` là tham số nên không có cạnh.

- IN(5) gồm (4, level) đi qua 4→5. Đường 3→5 không có định nghĩa nào của `level`.
- IN(8) gồm (2, level) theo 1→2→6→8, và (5, level) theo …→5→6→8. (4, level) bị nút 5 chặn.

**DU: 2→8, 4→5, 5→8.** Không có 2→5 (hai nhánh khác nhau), không có 4→8 (bị ghi mạnh ở 5).

### 7.3. Vòng lặp (solc 0.5.17 và 0.8.34)

```solidity
function total(uint256[] memory xs) public pure returns (uint256) {
    uint256 s = 0;                            // 1
    for (uint256 i = 0; i < xs.length; i++) { // 2 (phần đầu)
        s += xs[i];                           // 3
    }
    return s;                                 // 4
}
```

CFG: 0→1→2; 2→3 (true), 2→4 (false); 3→2 (loop_back).

| Nút | Ghi | Đọc |
| --- | --- | --- |
| 1 | s (m) | — |
| 2 | i (m) | i, xs |
| 3 | s (m) | s, xs, i |
| 4 | — | s |

**DU: 1→3 (s, vòng đầu), 3→4 (s, sau ít nhất một vòng), 1→4 (s, mảng rỗng), 2→3 (i).** Các cạnh tự nối 3→3 (s qua loop_back) và 2→2 (i giữa khởi tạo, cập nhật và điều kiện) bị bỏ.

### 7.4. Các trường hợp biên (solc 0.5.17 và 0.8.34)

```solidity
mapping(address => uint256) bal;
uint256[] arr;
function f(address a, uint256 v) public returns (uint256) {
    uint256 x;                 // 1
    uint256 y;                 // 2
    (x, y) = (v, v + 1);       // 3
    bal[a] = x;                // 4
    bal[a] += y;               // 5
    arr.push(bal[a]);          // 6
    delete x;                  // 7
    return x + bal[a];         // 8
}
```

| Nút | Ghi | Đọc | Quy tắc |
| --- | --- | --- | --- |
| 1 | x (m) | — | Khai báo không giá trị đầu |
| 2 | y (m) | — | |
| 3 | x (m), y (m) | v | Bộ: xét từng vế; chặn 1, 2 |
| 4 | bal (y) | a, x | Vế trái phần tử: ghi yếu, không đọc `bal` |
| 5 | bal (y) | a, bal, y | `+=`: vừa đọc vừa ghi |
| 6 | arr (y) | a, arr, bal | `push`: ghi yếu và đọc |
| 7 | x (m) | — | `delete`: chỉ ghi |
| 8 | — | a, bal, x | |

**DU: 3→4 (x), 3→5 (y), 4→5, 4→6, 4→8, 5→6, 5→8 (bal), 7→8 (x).**
- 4→8 vẫn có vì ghi yếu ở 5 không chặn 4.
- Không có 3→8 vì `delete x` ở 7 ghi mạnh.
- Không có 1→… hay 2→… vì 3 chặn trước mọi lần đọc.

### 7.5. Mật độ cạnh trên dữ liệu thật (đo thử)

Nguyên mẫu chạy trên 400 đồ thị lấy ngẫu nhiên từ train của `data-v1` (seed 0). 332 đồ thị biên dịch lại được và có nút trùng khớp `data-v1`; 68 đồ thị còn lại cần bản solc chưa cài trên máy hiện tại, nên mẫu lệch về các bản đã cài.

| Đại lượng (trên 332 đồ thị) | Trung bình | Trung vị |
| --- | --- | --- |
| Nút câu lệnh | 7,34 | 6 |
| Cạnh CFG giữa hai nút câu lệnh | 6,88 | 5 |
| Cạnh def-use | 4,98 | 2 |
| Cạnh def-use chưa có trong CFG theo chiều nào (tập D' ở mục 8.1) | 3,47 | 1 |

- 108/332 đồ thị (32,5%) không có cạnh def-use nào; với các đồ thị này, đầu vào của mô hình không đổi.
- Mẫu chỉ có 7 nút nhãn 1, trong đó 4 nút chạm ít nhất một cạnh def-use. Số quá nhỏ để kết luận; giai đoạn 2 đo lại trên toàn bộ dữ liệu và ghi vào báo cáo X-05.

---

## 8. Mô hình và giao thức so sánh

### 8.1. Đưa cạnh dữ liệu vào SS-GNN

- Cấu hình `configs/model/ssgnn-du.yaml` = `ssgnn.yaml` thêm khóa `data_edges: true`. Cấu hình **không có** khóa này (mọi cấu hình hiện có) giữ nguyên `config_hash` và cách dựng đồ thị, để checkpoint final cũ vẫn nạp được và cho đúng dự đoán cũ.
- Gọi P là tập cặp (nguồn, đích) của cạnh CFG (`edges`). Cạnh dữ liệu đưa vào mô hình:

  ```text
  D' = { (d, u) ∈ data_edges : (d, u) ∉ P và (u, d) ∉ P }
  ```

  Cặp đã có trong CFG, theo chiều nào cũng vậy, không được thêm lần nữa. Lý do: SS-GNN dùng `edge_direction: both` (K5), nên các cặp này đã là láng giềng; thêm lần nữa sẽ đếm trùng trong tổng và softmax của attention.
- Thứ tự dựng tập cạnh như hiện nay, chỉ thêm D' vào bước đầu: cạnh CFG ∪ D', rồi cạnh tới nút ảo, rồi chiều ngược, rồi vòng tự thân (`SSGNN.paper_graph`). Khối lặp và nút ảo `v_loop` vẫn tính theo CFG (`stmt_types.loop_blocks`).
- Công thức Pt. 1, 4, 5 giữ nguyên (TLT-09, TLT-11, tr. 7–8); chỉ tập láng giềng N(i) lớn thêm. Loại câu lệnh, Tree-LSTM và đầu phân loại không đổi.
- Hệ quả kiểm được bằng test: với đồ thị có D' = ∅, `ssgnn-du` mang đúng trọng số của SS-GNN phải cho logit giống hệt SS-GNN.
- Tensor: `tensor-v3`, `packed-v3` thêm `data_edge_index`; cache cũ (`tensor-v2`, `packed-v2`) giữ nguyên cho các cấu hình cũ.

### 8.2. Dữ liệu

- `data/splits-v2/{train,val,test}.jsonl`: xuất lại bằng `export_sample` từ `data/samples`, **chỉ** cho các `graph_id` có trong split manifest của `data-v1`, và giữ nguyên tập (train, val, test) của từng đồ thị.
- Kiểm tra đối chiếu ở mục 6 phải đạt cho 100% đồ thị. Từ vựng dựng lại từ train của `splits-v2` phải trùng từ vựng của `data-v1`, vì token của nút không đổi.
- Khóa sha256 ở `configs/data-v1-du.lock.json`; `data/` vẫn không đưa lên Git.

### 8.3. Thí nghiệm và luật kết luận (chốt trước khi chạy)

| Mã | Nội dung |
| --- | --- |
| **X5-tune** | `ssgnn-du` trên **lưới đầy đủ** 24 cấu hình của P-04 mục 6.1, seed 0, train → validation của `splits-v2`. Lưới đầy đủ vì SS-GNN của E-04 cũng chọn trên lưới đầy đủ. Chọn final theo F1 câu lệnh trên validation, hòa thì lấy mô hình ít tham số hơn |
| **X5-main** | `ssgnn-du` final, seed 0, 1, 2; mỗi (phương pháp, seed) chạy test **một lần** qua khóa test (P-04 mục 5.2). Registry ghi `experiment` = `X5-tune`, `X5-main` |
| **So sánh** | Với SS-GNN của E4-main (cùng tập test, cùng `graph_id`, nên ghép cặp được). Hiệu F1 câu lệnh `F1(ssgnn-du, s) − F1(SS-GNN, s)` cho từng seed s; khoảng bootstrap 95% theo hợp đồng như P-04 mục 7.4 (1.000 lần mỗi seed, gộp 3 seed) |

**Luật kết luận (chốt trước, không đổi theo kết quả):**

- **"Cạnh def-use giúp"** khi cả hai điều kiện đúng: (a) khoảng 95% của hiệu F1 câu lệnh nằm hẳn trên 0; (b) hiệu dương ở cả 3 seed.
- **"Cạnh def-use làm giảm"** khi điều ngược lại đúng cho cả (a) và (b).
- Các trường hợp còn lại: **"chưa thấy khác biệt rõ"**.
- Điều kiện (b) có vì kết quả trên GPU dao động ngay cả khi giữ nguyên cấu hình: chạy lại cấu hình final lệch 0,018 F1 trên validation, và 5 lần chạy lặp có độ lệch chuẩn F1 0,0103 (`docs/reports/experiments.md` mục 7). Một khoảng bootstrap hẹp vì thế chưa đủ.

**Phân tích phụ (chỉ mô tả, không dùng để kết luận):**
- hiệu trên tập ứng viên, PR-AUC, mức hợp đồng;
- hiệu tách theo hai nhóm đồ thị: D' rỗng và D' khác rỗng;
- mật độ cạnh của mục 7.5 tính trên toàn bộ train.

**Không so với số của bài báo** (K9; P-04 mục 3.3).

---

## 9. Kiểm tra ở giai đoạn 2

- Fixture def-use ở mục 7 × solc 0.4.26, 0.5.17, 0.8.34 (theo cú pháp từng tệp): cạnh khớp đáp án viết tay.
- Thuộc tính trên mọi đồ thị của `splits-v2`: bất biến 1–3 của mục 6; đồ thị có vòng lặp không làm thuật toán lặp vô hạn (giới hạn số lần cập nhật bằng số định nghĩa nhân số nút).
- Đối chiếu `splits-v2` với `data-v1` (mục 6) và từ vựng (mục 8.2).
- Cấu hình cũ giữ `config_hash`; checkpoint final trong `results/final-checkpoint.json` cho dự đoán giống hệt trước khi sửa.
- `run_full --mock` cho chế độ `--x05`; `run_full --verify` sau khi chạy thật.

---

## 10. Điểm cần xác minh (CXM)

| CXM | Ảnh hưởng |
| --- | --- |
| Bộ phân tích luồng dữ liệu của tác giả (`DataFlowAnalyzer`, NTC-14) định nghĩa def-use thế nào: có reaching definitions không, có cạnh cho biến trạng thái và tham số không | Nếu khác, X-05 vẫn là phiên bản của nhóm (ĐX), ghi rõ ở báo cáo |
| Bài báo có tách N(i) theo loại cạnh không (TLT-09, tr. 7, chỉ ghi N(i)) | Nhóm dùng hợp hai loại cạnh, không phân biệt |
