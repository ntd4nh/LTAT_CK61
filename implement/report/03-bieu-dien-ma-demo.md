# 3. Biểu diễn mã, demo, baseline Slither và phân tích lỗi

> Mọi sơ đồ được sinh tự động từ đầu ra của bộ dựng đồ thị (`python -m sbpvd.graph.diagram`), không vẽ tay. Số liệu của mục 3.8–3.10 lấy từ lần chạy chính thức `run_full` (lưới full, GPU) và phân tích lỗi E-05.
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
5. **Bỏ qua một số hàm,** có ghi lý do: hàm quá lớn (hơn 500 câu lệnh), và hàm có vòng lặp không thoát được (`for(;;)` không có lối ra). Trên dữ liệu thật, chỉ 9 hàm bị bỏ vì quá lớn. Lý do bỏ nhiều nhất là thân rỗng: 34.742 hàm, 3,01% số hàm đã xét (`docs/reports/graph-stats.md` mục 5).

## 3.8. Baseline Slither (B1)

**Cách chạy [ĐX, P-04 mục 3.2; E-03].**
- Slither 0.11.6 chạy hai detector `reentrancy-eth` và `reentrancy-no-eth`, với đúng phiên bản solc của từng tệp.
- Slither không chạy thẳng trên tệp của đồ thị. Bộ chạy dựng lại đúng đơn vị biên dịch của D-02 vào thư mục tạm, vì tệp biến thể import các tệp cùng dự án không nằm cạnh nó.
- Một câu lệnh bị báo khi các dòng của nó giao với dòng của lời gọi ra ngoài nêu trong cảnh báo. Cảnh báo ở tệp khác của đơn vị biên dịch không được tính.

**Độ phủ trên tập test** (`plan/bao-cao-viec/E-03.md`). Đây là số tệp Slither chạy được, không phải chỉ số phát hiện:
- Slither chạy được 2.321/2.327 tệp (99,74%), tức 3.336/3.347 hợp đồng có đồ thị (99,67%).
- 6 tệp lỗi: 3 tệp quá 600 giây, 3 tệp Slither báo lỗi khi phân tích (`SlitherError`, `AssertionError`, `NotConstant`). Các tệp này được loại khỏi phép so sánh và ghi trong `failures.jsonl`.

**Ánh xạ cảnh báo về câu lệnh** được kiểm tra trên 10 cảnh báo chọn ngẫu nhiên (seed 0, trong 1.814 cảnh báo). Cả 10 đều rơi đúng nút câu lệnh chứa dòng lời gọi. Người kiểm tra là tác tử AI.

**Khác biệt cần nhớ khi đọc kết quả:**
- Slither phân tích xuyên hàm, nên có thể báo cả câu lệnh gọi hàm nội bộ. Mô hình của nhóm chỉ thấy một hàm.
- Slither không nhận ra khóa tự viết, và không dùng nhãn SBP. Nó đo một điều khác với nhãn của dữ liệu: dạng "gọi ra ngoài rồi mới ghi trạng thái".
- Trên 499 hàm neutral lấy từ train, Slither cảnh báo 91 hàm (18,2%); trên 199 hàm nhãn 1 là 58 hàm (29,1%) (`docs/reports/data-stats.md` mục 6). Vì vậy F1 của B1 trên nhãn SBP sẽ thấp, dù Slither không hẳn sai.

**Kết quả trên test** (run `slither-test`; phần 4, Bảng 4.2, sinh từ registry):

- B1 đạt P 0,0722, R 0,2391, F1 câu lệnh 0,1109. F1 tập ứng viên là 0,1736, F1 hợp đồng là 0,1614.
- SS-GNN hơn B1 0,4028 F1 câu lệnh, khoảng bootstrap 95% [0,3163; 0,4900] (phần 4, Bảng 4.3).
- F1 thấp đúng như dự đoán ở trên, vì Slither đo một điều khác nhãn SBP.
- Theo nhãn chấm tay trên 150 câu lệnh của D-07, B1 lại có F1 cao nhất trong các phương pháp (0,2609; phần 4, Bảng 4.5).

## 3.9. Demo

**Lệnh** (`docs/demo-guide.md`):

```bash
python -m sbpvd.demo <tệp.sol> [--checkpoint <checkpoint.pt>] [--format text|json|html] [--out <tệp>]
```

- Không có `--checkpoint` thì demo dùng checkpoint final do `run_full` chọn (`results/final-checkpoint.json`). Chưa có checkpoint final thì dùng checkpoint mock và in cảnh báo.
- Demo tự chọn solc theo dòng `pragma`, dựng đồ thị như mục 3.1, rồi dự đoán với ngưỡng τ đã chọn trên validation.
- Đầu ra là danh sách câu lệnh nghi ngờ: hợp đồng, hàm, dòng–cột, đoạn mã, điểm. Bản HTML tô sáng dòng và mở được không cần mạng.
- Mỗi loại lỗi có mã thoát riêng, ví dụ 4 khi phiên bản solc không được hỗ trợ, 5 khi lỗi biên dịch, 6 khi tệp không có hàm nào có thân.

**Demo khi trình bày.** Nhóm dùng trang `/demo` của giao diện web (`docs/demo-guide.md` mục 10) để cho xem kết quả nhóm làm được: mô hình SS-GNN đã huấn luyện chạy trực tiếp trên bốn hợp đồng do nhóm tự viết và chỉ ra câu lệnh có nguy cơ reentrancy. Với checkpoint final, két heo đất có lỗi bị báo đúng dòng gửi tiền; két heo đất chỉ chuyển tiền trong sổ không bị báo gì; hợp đồng quỹ lớp 7 hàm bị báo đúng một dòng trong hàm có lỗi; hợp đồng đấu giá có hai chỗ gửi tiền thì chỉ chỗ dùng `.call` trước khi xóa tiền chờ bị báo, chỗ dùng `transfer` thì không. Người trình bày sửa mã tại chỗ (xóa lời gọi gửi tiền) để thấy kết quả đổi theo, và có thể dán mã do giám khảo đưa. Trang không hiện điểm hay ngưỡng; số liệu đánh giá và giới hạn trình bày ở slide. Bản tĩnh `results/demo/demo-mo-hinh.html` là phương án dự phòng. Kịch bản lời nói (khoảng 9 phút) và ý trả lời cho các câu hỏi về giới hạn ở `slides/kich-ban-demo.md`. Khi bị hỏi về cách dựng dữ liệu, đồ thị hay tái lập, nhóm mở trang phụ `/toan-trinh` (mục 11 của hướng dẫn): một hợp đồng đi qua tám bước của cả chuỗi xử lý.

**Kịch bản demo trực tiếp bằng CLI** (khoảng 3 phút; chạy trong `implement/`):

| Bước | Lệnh | Điều cần nói |
| --- | --- | --- |
| 1 | `python -m sbpvd.demo demo/samples/d1_classic_reentrancy.sol` | Hàm `withdraw` gửi tiền rồi mới trừ số dư: câu lệnh gọi ra ngoài phải có điểm cao |
| 2 | `python -m sbpvd.demo demo/samples/d2_checks_effects_interactions.sol` | Cùng hợp đồng, trừ số dư trước khi gửi. So điểm của câu lệnh gửi tiền với bước 1 |
| 3 | `python -m sbpvd.demo demo/samples/d3_nonreentrant_guard.sol` | Hàm đã có `nonReentrant` vẫn có thể bị báo, vì mô hình không thấy modifier (hạn chế 1, mục 3.7) |
| 4 | `python -m sbpvd.demo demo/samples/d4_multiline_unicode.sol --format html --out d4.html --threshold 0.85`, rồi mở `d4.html` | Câu lệnh trải nhiều dòng, chú thích tiếng Việt và emoji: tô sáng đúng dòng. Ở τ của checkpoint final, d4 không có câu lệnh nào bị báo, nên bước này hạ ngưỡng và nói rõ điều đó |

Mẫu thứ 5 là một hợp đồng thuộc tập test của `data-v1`. Mẫu này chỉ chạy được trên máy có `data/`, nên không nằm trong kịch bản trực tiếp.

**Phương án dự phòng.** Nếu máy trình bày không chạy được demo:
1. Mở các trang HTML và tệp JSON đã sinh sẵn với checkpoint final trong `results/demo/` (bước 8 của `run_full`), kể cả bản tĩnh của trang demo `results/demo/demo-mo-hinh.html`.
2. Nếu chưa có `results/demo/`, sinh bản với checkpoint mock theo `docs/demo-guide.md` mục 6, và nói rõ đó là checkpoint mock.

**Đầu ra với checkpoint final** (`results/demo/`; run `tune-ssgnn-16-75f279ea`, τ = 0,9741):

| Mẫu | Câu lệnh bị báo | Điểm |
| --- | --- | --- |
| d1 | `ClassicBank.withdraw`, dòng 14: lời gọi gửi tiền trước khi trừ số dư | 0,9906 |
| d2 | `SafeBank.withdraw`, dòng 15: lời gọi gửi tiền, sau khi đã trừ số dư | 0,9920 |
| d3 | `GuardedBank.withdraw`, dòng 23: lời gọi gửi tiền trong hàm có `nonReentrant` | 0,9906 |
| d4 | Không có câu lệnh nào vượt τ. Câu lệnh trải dòng 20–23 của `Distributor.pay` có điểm 0,861, nên bị báo khi chạy với `--threshold 0.85` | — |

- **d2 vẫn bị báo, điểm còn cao hơn d1.** Mô hình nhận ra dạng lời gọi gửi tiền, nhưng không phân biệt được việc trừ số dư nằm trước hay sau lời gọi. Đây là kết quả thật, cần nói thẳng ở bước 2 của kịch bản.
- d3 bị báo đúng như hạn chế 1 ở mục 3.7: mô hình không thấy modifier.
- Mẫu 5 (`KaliShareManager.callExtension`, thuộc test) bị báo ở dòng 89 và 91, cả hai điểm 0,9778. Tệp `results/demo/d5_test_contract.json` không chứa mã.
- Chạy lại năm mẫu không kèm `--checkpoint` ra cùng câu lệnh và cùng điểm. Lần chạy lại làm cả trên một bản clone sạch, sau khi chép checkpoint theo `docs/demo-guide.md` mục 8 (báo cáo I-03, mục 9).

## 3.10. Phân tích lỗi

**Cách làm** (`docs/specs/error-analysis-protocol.md`; viết trước khi có kết quả):
- Lấy tối đa 30 cảnh báo nhầm (FP) và 30 bỏ sót (FN) trên test, của SS-GNN (seed 0) và của luật B0b.
- Mỗi mẫu được gán đúng một nguyên nhân, xét theo thứ tự:
  1. lỗi ánh xạ;
  2. nhiễu nhãn;
  3. cấu trúc không hỗ trợ;
  4. thiếu ngữ cảnh ngoài hàm;
  5. lỗi mô hình.
- Nhiễu nhãn được xác định theo cùng tiêu chí với đợt kiểm tra nhãn của D-07.
- Bảng tổng hợp và chỉ số trên 150 câu lệnh đã kiểm tra tay do `python -m sbpvd.eval.error_analysis report` sinh ra.

**Kết quả** (`docs/reports/error-analysis.md`, sinh từ `results/analysis/error-causes.csv`):

- **Người phân loại** là tác tử AI (Claude Opus 5.5), phân loại cả 120 mẫu theo giao thức, chia bốn lô song song.
  - Đây là đánh giá của một mô hình ngôn ngữ, không phải của chuyên gia, và không đo độ đồng thuận.
  - 14/120 mục được đánh dấu không chắc.

| Nguyên nhân | SS-GNN FP | SS-GNN FN | B0b FP | B0b FN | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: |
| Nhiễu nhãn | 2 | 5 | 2 | 8 | 17 (14,2%) |
| Thiếu ngữ cảnh ngoài hàm | 25 | 24 | 11 | 22 | 82 (68,3%) |
| Lỗi mô hình (hoặc luật) | 3 | 1 | 17 | 0 | 21 (17,5%) |
| Lỗi ánh xạ, cấu trúc không hỗ trợ | 0 | 0 | 0 | 0 | 0 |

- **Lỗi của SS-GNN chủ yếu do thông tin nằm ngoài thân hàm**, đúng hạn chế 1 và 2 ở mục 3.7:
  - ở FP, quyết định nằm ở modifier phân quyền, ở bên được gọi là hằng hoặc hợp đồng của chính hệ thống, hay ở hàm gọi đã có khóa;
  - ở FN, nhãn 1 đến từ khóa phòng xa ở modifier đã gỡ.
- **Lỗi của luật B0b** phần lớn nằm ngay trong thân hàm: 17/30 FP là lời gọi `transfer` hay `send` chỉ chuyển 2300 gas, mà luật không phân biệt.
- **Đối chiếu D-07**: 8 mẫu thuộc 150 câu lệnh đã chấm tay.
  - 6 mẫu chấm `khong_khai_thac` (khóa phòng xa) đều được xếp "thiếu ngữ cảnh".
  - Mẫu chấm `khong_lien_quan` được xếp "nhiễu nhãn".
- **Chỉ số trên tập con đã kiểm tra tay** báo riêng ở `error-analysis.md` mục 5: F1 của SS-GNN là 0,080 ± 0,010 theo nhãn tay, so với 0,624 ± 0,078 theo nhãn tự động.
- **Ca minh họa** (SmartBugs-wild, E030): `GuessBaseBiz.depositAgent` dòng 452 kéo token MOS từ người gọi rồi mới cộng tổng cược.
  - Mô hình báo với điểm 0,978.
  - Nhãn 0 vẫn hợp lý: token là địa chỉ ghi cứng và hàm chỉ operator gọi được.
  - Hai điều đó nằm ở khai báo và modifier ngoài thân hàm.
- Khi lập phiếu, hai mục nằm trong tệp xuống dòng bằng CR CR LF hiện sai đoạn mã. Lỗi đã được sửa trước khi chốt phân loại (`docs/reports/experiments.md` mục 9).
