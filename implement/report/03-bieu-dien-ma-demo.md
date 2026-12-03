# 3. Biểu diễn mã, demo, baseline Slither và phân tích lỗi

> **NHÁP (R-02, chuẩn bị trước).** Các mục 3.1–3.7 không cần kết quả thực nghiệm và đã viết xong ở mức nháp. Các mục 3.8–3.10 còn chờ E-03, I-03, E-05. Mọi sơ đồ được sinh tự động từ đầu ra của bộ dựng đồ thị (`python -m sbpvd.graph.diagram`), không vẽ tay.
>
> Nhãn nguồn: **[TL]** theo bài báo (kèm trang), **[NTC]** theo mã/dữ liệu của tác giả, **[ĐX]** nhóm đề xuất, **[CXM]** cần xác minh.

## 3.1. Từ hợp đồng tới đồ thị

Mỗi hàm Solidity có thân được biến thành **một đồ thị** [TL, trang 5]. Nút của đồ thị là các câu lệnh, mỗi nút mang cây AST con của câu lệnh đó; quan hệ nền giữa các nút là luồng điều khiển (CFG) [TL, trang 1 và 3]. Cách định nghĩa nút, cạnh và token dưới đây là lựa chọn của nhóm [ĐX]. Bản in của bài báo không mô tả chi tiết các điểm này, nên nhóm ghi chúng vào đặc tả `implement/docs/specs/code-graph-spec.md`.

Chuỗi xử lý gồm năm bước:

1. **Biên dịch** bằng đúng phiên bản solc mà tệp yêu cầu, lấy AST dạng compact của solc.
2. **Nạp AST và chuẩn hóa phiên bản** (G-01): đưa cú pháp cũ 0.4–0.6 về hình dạng của cú pháp mới (mục 3.4), và ánh xạ vị trí byte của solc sang dòng–cột.
3. **Tách nút câu lệnh và cây AST con** (G-02): mỗi câu lệnh là một nút. Câu lệnh điều khiển (`if`, `while`, `for`, `do-while`, `try`) chỉ giữ **phần đầu**, ví dụ điều kiện; thân của nó là các nút riêng.
4. **Dựng CFG cấp câu lệnh** (G-03) với 8 loại cạnh.
5. **Ghép nhãn** từ dữ liệu SBP (G-04): nhãn đặt ở nút chứa lời gọi ra ngoài.

Corpus của nhóm trải đủ các phiên bản solc từ 0.4 tới 0.8. `sbp_dataset` có khoảng 22.000 tệp 0.6 và 32.000 tệp 0.8; SmartBugs-wild có khoảng 43.000 tệp 0.4 (`implement/docs/reports/corpus-survey.md`). Vì vậy bước chuẩn hóa phiên bản là bắt buộc.

## 3.2. Nút câu lệnh và cây AST con

Cây AST con của mỗi nút được tuần tự hóa theo thứ tự duyệt trước thành ba mảng: `types` (loại nút AST), `values` (token đã chuẩn hóa) và `parent` [ĐX].

Hình 3.1 là cây của câu lệnh `(bool ok, ) = to.call{value: amt}("")` trong fixture g14 (solc 0.8.34). Tên do người viết mã đặt (`to`, `amt`) được thay bằng **token vai trò** (`PARAM`). Tên dựng sẵn (`call`, `value`) được giữ nguyên.

```mermaid
flowchart TD
    t0["VariableDeclarationStatement"]
    t1["VariableDeclaration<br/><b>bool</b>"]
    t2["FunctionCall<br/><b>functionCall</b>"]
    t3["FunctionCallOptions<br/><b>value</b>"]
    t4["MemberAccess<br/><b>call</b>"]
    t5["Identifier<br/><b>PARAM</b>"]
    t6["Identifier<br/><b>PARAM</b>"]
    t7["Literal<br/><b>EMPTY_STR</b>"]
    t0 --> t1
    t0 --> t2
    t2 --> t3
    t3 --> t4
    t4 --> t5
    t3 --> t6
    t2 --> t7
```

*Hình 3.1. Cây AST con của nút 4 trong hàm `G14.settle` (`report/diagrams/g14-node4-ast.mmd`).*

Lý do dùng token vai trò [ĐX]: mô hình cần học cấu trúc, không học thuộc tên. Nếu giữ tên, tên biến khóa như `locked` hay `_status` còn sót lại sau khi gỡ SBP sẽ thành dấu hiệu "lộ nhãn". Nhóm kiểm tra tự động điều này: đổi tên mọi định danh do người viết mã đặt rồi biên dịch lại, cây phải giống hệt (64 trường hợp, mục 3.5).

## 3.3. Cạnh CFG

Có 8 loại cạnh [ĐX]: `seq`, `true`/`false`, `loop_back`, `break`, `continue`, `return` và `revert` (hai loại cuối đi tới EXIT). Hình 3.2 là CFG của hàm `G03.loop`:

```solidity
function loop(uint256 n) public {
    uint256 i = 0;
    while (i < n) {
        i++;
        if (i == 3) {
            continue;
        }
        if (i > 7) break;
        count += i;
    }
    count = count * 2;
}
```

```mermaid
flowchart TD
    n0(["ENTRY"])
    n1["1 · VariableDeclarationStatement<br/>uint256 i = 0"]
    n2{{"2 · WhileStatement<br/>i #lt; n"}}
    n3["3 · ExpressionStatement<br/>i++"]
    n4{{"4 · IfStatement<br/>i == 3"}}
    n5["5 · Continue<br/>continue"]
    n6{{"6 · IfStatement<br/>i #gt; 7"}}
    n7["7 · Break<br/>break"]
    n8["8 · ExpressionStatement<br/>count += i"]
    n9["9 · ExpressionStatement<br/>count = count * 2"]
    n10(["EXIT"])
    n0 -->|seq| n1
    n1 -->|seq| n2
    n2 -->|true| n3
    n2 -.->|false| n9
    n3 -->|seq| n4
    n4 -->|true| n5
    n4 -.->|false| n6
    n5 -.->|continue| n2
    n6 -->|true| n7
    n6 -.->|false| n8
    n7 -.->|break| n9
    n8 ==>|loop_back| n2
    n9 -->|seq| n10
```

*Hình 3.2. CFG cấp câu lệnh của `G03.loop` (`report/diagrams/g03-loop-cfg.mmd`). Nút hình lục giác là nút phần đầu của câu lệnh điều khiển; mỗi nút mang một cây AST con như Hình 3.1.*

Các lựa chọn chính [ĐX]:

- Không có cạnh ngoại lệ cho `require`/`assert`: hai lệnh này chỉ có cạnh `seq`. Riêng `revert`, `throw` và `revert(...)` có cạnh tới EXIT.
- Mã chết (ví dụ câu lệnh sau `return`) vẫn là nút và vẫn có cạnh đi ra, nhưng được đánh dấu `unreachable`.
- Modifier không nằm trong đồ thị (xem hạn chế ở mục 3.7). Mã và dữ liệu của tác giả có nút ảo `v_modifier` [NTC]; cách đó để dành cho phần mở rộng X-07.

## 3.4. Chuẩn hóa giữa các phiên bản solc

Cùng một ý nghĩa nhưng mỗi phiên bản solc cho AST khác nhau. Lớp nạp AST đưa cú pháp cũ về hình dạng của cú pháp mới ngay khi đọc [ĐX]:

- `.call.value(v).gas(g)(…)` → `call{value: v, gas: g}(…)`;
- `now` → `block.timestamp`;
- gọi sự kiện không có `emit` → `emit`;
- `sha3` → `keccak256`, `suicide` → `selfdestruct`;
- `block.blockhash` → `blockhash`, `msg.gas` → `gasleft()`.

Hình 3.3 là cây của `msg.sender.call.value(amount)()` (solc 0.4.26) sau chuẩn hóa. Hình dạng giống câu lệnh ở Hình 3.1, chỉ thiếu đối số `""` mà cú pháp cũ không có.

```mermaid
flowchart TD
    t0["ExpressionStatement"]
    t1["FunctionCall<br/><b>functionCall</b>"]
    t2["FunctionCallOptions<br/><b>value</b>"]
    t3["MemberAccess<br/><b>call</b>"]
    t4["MemberAccess<br/><b>sender</b>"]
    t5["Identifier<br/><b>msg</b>"]
    t6["Identifier<br/><b>PARAM</b>"]
    t0 --> t1
    t1 --> t2
    t2 --> t3
    t3 --> t4
    t4 --> t5
    t2 --> t6
```

*Hình 3.3. Cây AST con của nút 3 trong `G08.pay`, solc 0.4.26 (`report/diagrams/g08-node3-ast-v04.mmd`).*

## 3.5. Kiểm chứng bộ dựng đồ thị

Nhóm viết tay đáp án cho 16 hợp đồng mẫu phủ mọi loại câu lệnh, câu lệnh nhiều dòng, chú thích tiếng Việt và emoji, xuống dòng CRLF. Ngoài ra có thêm các hợp đồng cho ca khó. Mỗi hợp đồng được biên dịch bằng mọi phiên bản solc hợp lệ trong 6 phiên bản 0.4.24, 0.4.26, 0.5.17, 0.6.12, 0.7.6, 0.8.34.

| Kiểm tra | Kết quả | Việc |
| --- | --- | --- |
| Đoạn mã và dòng–cột của câu lệnh khớp đáp án, kể cả có ký tự nhiều byte trước câu lệnh trên cùng dòng, CRLF, tab | 485 câu lệnh / 67 cặp hợp đồng–phiên bản | G-01 |
| Cú pháp cũ cho cùng hình dạng AST với cú pháp mới | 14 cặp phiên bản | G-01 |
| Danh sách nút và `writes_state` khớp đáp án; cùng mã nguồn cho cùng cây ở cả 6 phiên bản | 67 cặp | G-02 |
| Đổi tên mọi định danh thì cây không đổi (không lộ tên) | 64 trường hợp | G-02 |
| Nhãn của lời gọi ra ngoài rơi đúng nút, kể cả lời gọi trong điều kiện `if`/`while`, sau `try`, trong `require` | 60 nhãn dương, 62 câu lệnh nhãn 0 | G-02 |
| Cạnh CFG khớp đáp án; mọi bất biến CFG đạt | 70 lượt hàm–phiên bản, cộng 4 hàm ca khó | G-03 |

Mỗi bộ test đều được thử bằng cách cố ý làm sai mã theo nhiều kiểu (ví dụ đếm cột theo byte, quên chuẩn hóa `now`, cho `continue` đi sai đích). Cả thảy 23 kiểu, và test bắt được đủ cả 23.

## 3.6. Đối chiếu với CFG của Slither

CFG của nhóm được so với CFG của Slither 0.11.6 trên 95 hàm (`implement/docs/reports/cfg-crosscheck.md`). Nút Slither được ánh xạ về nút câu lệnh của nhóm qua vị trí trong mã; các nút ảo của Slither (đầu, cuối vòng lặp, cuối `if`) được nối xuyên qua. Kết quả:

- 82/95 hàm có CFG trùng hoàn toàn; 494 cạnh trùng.
- 40 cạnh khác nhau, chia làm 4 nhóm, đều có giải thích:
  - **Slither không cắt luồng sau `revert(...)`** (8 cạnh). Nhóm cho `revert` đi tới EXIT.
  - **Slither nối `continue` của `while`/`do-while` tới câu lệnh cuối thân vòng lặp** (12 cạnh). Như vậy câu lệnh đó vẫn chạy sau `continue`, trái với ngữ nghĩa của Solidity. Nhóm nối `continue` về điều kiện của vòng lặp.
  - **Slither không có nút cho phần đầu `for(;;)`** (19 cạnh). Nhóm giữ nút này theo đặc tả.
  - **Slither thêm cạnh từ `try` thẳng tới câu lệnh sau** (1 cạnh).

## 3.7. Hạn chế của cách biểu diễn

1. **Không có modifier.** Mô hình không thấy `nonReentrant` (cũng là chủ ý của cách gán nhãn: nhãn đặt ở hàm đã gỡ khóa). Ở demo, hàm có khóa vẫn có thể bị báo.
2. **Không phân tích liên thủ tục.** Lời gọi ra ngoài nằm trong hàm nội bộ không hiện ra ở hàm gọi.
3. **Không có cạnh ngoại lệ** cho `require`, `assert` hay lời gọi có thể revert.
4. **`assembly` là một nút mờ:** không đọc bên trong.
5. **Bỏ qua một số hàm,** có ghi lý do: hàm quá lớn (hơn 500 câu lệnh), và hàm có vòng lặp không thoát được (`for(;;)` không có lối ra). Tỷ lệ bị bỏ trên dữ liệu thật sẽ có ở `docs/reports/graph-stats.md` (chờ G-04).

## 3.8. Baseline Slither (B1) — chờ E-03

Phương pháp: chạy hai detector `reentrancy-eth` và `reentrancy-no-eth` với đúng phiên bản solc. Câu lệnh bị báo khi các dòng của nó giao với dòng của lời gọi ra ngoài nêu trong cảnh báo [ĐX, P-04 mục 3.2]. Khác biệt cần nêu khi đọc kết quả:

- Slither phân tích xuyên hàm, nên có thể báo cả câu lệnh gọi hàm nội bộ.
- Slither không nhận ra khóa tự viết.

*(Kết quả, tỷ lệ hợp đồng Slither chạy được và kiểm tra tay 10 cảnh báo: chờ E-03.)*

## 3.9. Demo — chờ I-03

Lệnh: `python -m sbpvd.demo <tệp.sol> --checkpoint <…> --format text|json|html`. Đầu ra là danh sách câu lệnh nghi ngờ (hợp đồng, hàm, dòng–cột, đoạn mã, điểm) và trang HTML tô sáng dòng. Kịch bản trình bày dự kiến dùng 4 tệp ở `demo/samples/`:

1. Reentrancy kinh điển: gửi tiền rồi mới trừ số dư.
2. Bản sửa theo checks-effects-interactions.
3. Bản có `nonReentrant`, để nói về hạn chế 1.
4. Câu lệnh nhiều dòng có chú thích tiếng Việt, để thấy tô sáng đúng dòng.

Phương án dự phòng là mở trang HTML đã sinh sẵn. *(Chờ checkpoint của I-01/E-04.)*

## 3.10. Phân tích lỗi — chờ E-05

*(Phân loại cảnh báo nhầm và bỏ sót theo nguyên nhân: nhiễu nhãn, thiếu ngữ cảnh giữa các hàm, cấu trúc không hỗ trợ, lỗi ánh xạ, lỗi mô hình.)*
