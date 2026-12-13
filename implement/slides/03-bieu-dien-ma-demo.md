---
marp: true
paginate: true
size: 16:9
footer: "Phần 3 · Biểu diễn mã, demo, Slither"
---

<!--
Slide phần 3 (R-02). Cú pháp Marp; R-06 ghép và xuất PDF.
Lời nói của người trình bày nằm trong ghi chú HTML. Số liệu lấy từ implement/report/03-bieu-dien-ma-demo.md.
Số liệu của lần chạy chính thức (lưới full, GPU), demo với checkpoint final tune-ssgnn-16-75f279ea, phân tích lỗi E-05.
-->

# Phần 3. Biểu diễn mã thành đồ thị

Đồ thị câu lệnh · chuẩn hóa phiên bản solc · kiểm chứng · Slither · demo

<!--
Phần 2 cho ta nhãn ở từng câu lệnh. Phần này biến mỗi hàm thành một đồ thị để mô hình học trên đó.
-->

---

## Mỗi hàm thành một đồ thị

- **Nút** = câu lệnh, mang **cây AST con** của câu lệnh đó; **cạnh** = luồng điều khiển (CFG) [TL, tr. 1, 3, 5]
- Định nghĩa nút, cạnh, token là của nhóm **[ĐX]**, ghi ở đặc tả P-03

| Bước | Việc |
| --- | --- |
| 1 | Biên dịch bằng đúng solc mà tệp yêu cầu, lấy AST |
| 2 | Chuẩn hóa cú pháp cũ 0.4–0.6 về dạng mới; vị trí byte → dòng–cột |
| 3 | Tách nút câu lệnh; câu lệnh điều khiển chỉ giữ phần đầu (điều kiện) |
| 4 | Dựng CFG với 8 loại cạnh |
| 5 | Ghép nhãn: nhãn ở nút chứa lời gọi ra ngoài |

<!--
Ý của bài báo: giữ nguyên cấu trúc cây của từng câu lệnh thay vì trộn AST vào đồ thị (phần 1, mục 1.5).
Corpus trải từ solc 0.4 tới 0.8, nên bước chuẩn hóa là bắt buộc.
-->

---

## Cây AST con của một câu lệnh

`(bool ok, ) = to.call{value: amt}("")` (fixture g14, solc 0.8.34)

| # | `types` | `values` | cha |
| --- | --- | --- | --- |
| 0 | `VariableDeclarationStatement` | | — |
| 1 | `VariableDeclaration` | `bool` | 0 |
| 2 | `FunctionCall` | `functionCall` | 0 |
| 3 | `FunctionCallOptions` | `value` | 2 |
| 4 | `MemberAccess` | `call` | 3 |
| 5 | `Identifier` | `PARAM` (`to`) | 4 |
| 6 | `Identifier` | `PARAM` (`amt`) | 3 |
| 7 | `Literal` | `EMPTY_STR` | 2 |

- Tên tự đặt (`to`, `amt`) → `PARAM`, `LOCAL_VAR`, `STATE_VAR`; tên dựng sẵn (`call`, `value`) giữ nguyên
- Đổi tên mọi định danh thì cây không đổi: mô hình không học tên biến

<!--
Hình 3.1 trong báo cáo là cây đầy đủ, sinh tự động từ đầu ra của bộ dựng đồ thị.
-->

---

## Cạnh CFG và chuẩn hóa phiên bản

**8 loại cạnh**: `seq`, `true`/`false`, `loop_back`, `break`, `continue`, `return`, `revert` (hai loại cuối tới EXIT)

- `require`/`assert` không có cạnh ngoại lệ; mã chết vẫn là nút, đánh dấu `unreachable`

**Cú pháp cũ → mới** ngay khi đọc AST:

| Cũ | Mới |
| --- | --- |
| `.call.value(v).gas(g)(…)` | `call{value: v, gas: g}(…)` |
| `now`, `sha3`, `suicide` | `block.timestamp`, `keccak256`, `selfdestruct` |
| gọi sự kiện không có `emit` | `emit` |

→ `msg.sender.call.value(x)()` (0.4.26) cho cùng hình dạng cây với cú pháp 0.8, chỉ thiếu đối số `""` mà cú pháp cũ không có

---

## Kiểm chứng bộ dựng đồ thị

- Đáp án viết tay cho 16 hợp đồng mẫu, biên dịch bằng mọi phiên bản hợp lệ trong 6 bản solc (0.4.24 → 0.8.34)
  - 485 câu lệnh đúng đoạn mã và dòng–cột, kể cả ký tự nhiều byte, CRLF, tab
  - nhãn lời gọi rơi đúng nút: 60 nhãn dương, 62 câu lệnh nhãn 0
- Test bắt đủ **23/23** kiểu lỗi cố ý cài vào mã
- So với CFG của **Slither 0.11.6** trên 95 hàm: 82 hàm trùng hoàn toàn, 494 cạnh trùng
  - 40 cạnh khác, đều có giải thích; ví dụ Slither nối `continue` của `while` sai đích (12 cạnh)

<!--
Điểm muốn nhấn: đồ thị không chỉ "chạy được" mà được so với đáp án viết tay và với một công cụ độc lập.
-->

---

## Hạn chế của cách biểu diễn

1. **Không có modifier**: mô hình không thấy `nonReentrant`
2. **Không phân tích liên thủ tục**: lời gọi trong hàm nội bộ không hiện ở hàm gọi
3. **Không có cạnh ngoại lệ** cho `require`, `assert`
4. **`assembly` là một nút mờ**
5. **Bỏ một số hàm**: 9 hàm quá lớn; 34.742 hàm thân rỗng (3,01%)

<!--
Hạn chế 1 là chủ ý: nhãn đặt ở hàm đã gỡ khóa, nên nếu mô hình thấy khóa thì bài toán trở nên tầm thường. Đổi lại, ở demo hàm có khóa vẫn có thể bị báo.
-->

---

## Baseline Slither (B1)

- `reentrancy-eth` + `reentrancy-no-eth`, đúng phiên bản solc; dựng lại đơn vị biên dịch của D-02
- Câu lệnh bị báo khi dòng của nó giao với dòng lời gọi trong cảnh báo **[ĐX]**
- Chạy được **2.321/2.327 tệp test (99,74%)**; ánh xạ đúng ở 10/10 cảnh báo kiểm tra (tác tử AI)
- Slither đo điều khác nhãn SBP: trên hàm neutral của train, cảnh báo 18,2%

**Kết quả B1 trên test** (`slither-test`): P 0,0722 · R 0,2391 · F1 0,1109 (SS-GNN 0,5166). Theo nhãn chấm tay, B1 lại đứng đầu (F1 0,2609)

<!--
Slither phân tích xuyên hàm và không nhận ra khóa tự viết. F1 của B1 trên nhãn SBP thấp không có nghĩa Slither sai: hai bên đo hai thứ khác nhau.
-->

---

## Demo

```bash
python -m sbpvd.demo demo/samples/d1_classic_reentrancy.sol
python -m sbpvd.demo demo/samples/d2_checks_effects_interactions.sol
python -m sbpvd.demo demo/samples/d3_nonreentrant_guard.sol
python -m sbpvd.demo demo/samples/d4_multiline_unicode.sol --format html --out d4.html --threshold 0.85
```

Checkpoint final (τ = 0,9741): d1 **0,9906** · d2 **0,9920**, bản đã sửa vẫn bị báo · d3 **0,9906** · d4 không vượt τ (câu lệnh nhiều dòng 0,861)

- Tự chọn solc theo `pragma` → đồ thị → dự đoán với τ chọn trên validation
- In hợp đồng, hàm, dòng–cột, đoạn mã, điểm; HTML tô sáng dòng
- Khi trình bày: trang demo `http://127.0.0.1:8765/demo` (sau `.\run-demo.ps1`), mô hình chạy trực tiếp trên 4 hợp đồng tự viết và chỉ ra câu lệnh có nguy cơ; kịch bản ở `slides/kich-ban-demo.md`
- Dự phòng: mở `results/demo/demo-mo-hinh.html` hoặc `results/demo/*.html` đã sinh với checkpoint final

<!--
Kịch bản khoảng 3 phút (báo cáo mục 3.9):
1. d1: withdraw gửi tiền rồi mới trừ số dư, câu lệnh gửi tiền phải có điểm cao.
2. d2: cùng hợp đồng, sửa theo checks-effects-interactions; so điểm với d1.
3. d3: hàm có nonReentrant vẫn có thể bị báo, vì mô hình không thấy modifier.
4. d4: mở HTML, câu lệnh nhiều dòng và chú thích tiếng Việt được tô đúng dòng. Ở τ thật, d4 không bị báo; lệnh hạ ngưỡng xuống 0,85, phải nói rõ.
Nói thẳng ở bước 2: d2 đã sửa nhưng vẫn bị báo, điểm còn cao hơn d1. Mô hình nhận dạng lời gọi gửi tiền, không phân biệt thứ tự trừ số dư.
Nếu máy không chạy được: mở results/demo/. Chưa có thì dùng bản mock và nói rõ.
-->

---

## Phân tích lỗi (E-05)

| Nguyên nhân | SS-GNN FP | SS-GNN FN | B0b FP | B0b FN |
| --- | ---: | ---: | ---: | ---: |
| Nhiễu nhãn | 2 | 5 | 2 | 8 |
| **Thiếu ngữ cảnh ngoài hàm** | **25** | **24** | 11 | 22 |
| Lỗi mô hình / luật | 3 | 1 | **17** | 0 |

30 mẫu mỗi nhóm; lỗi ánh xạ và cấu trúc: 0. Người phân loại: tác tử AI, theo tiêu chí viết trước

**Ca minh họa** (SmartBugs-wild, SS-GNN báo nhầm, điểm 0,978): `GuessBaseBiz.depositAgent`, dòng 452

```solidity
MOS.transferFrom(msg.sender, address(this), totalBean);
```

<!--
Mô hình chỉ thấy "gọi ra ngoài rồi ghi trạng thái". Nhãn 0 hợp lý vì MOS là địa chỉ ghi cứng và hàm chỉ operator gọi được: cả hai nằm ngoài thân hàm.
B0b sai chủ yếu ở transfer/send 2300 gas, ngay trong thân hàm. 14/120 mục không chắc; đây là đánh giá của mô hình ngôn ngữ, không phải chuyên gia.
Nguồn: docs/reports/error-analysis.md mục 2 và 6.
-->
