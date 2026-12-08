# 2. Xây dữ liệu dựa trên SBP

> **R-01.** Phần này trình bày cách nhóm xây dữ liệu mức câu lệnh từ SBP, bộ dữ liệu `data-v1` thu được, kết quả kiểm tra nhãn và các hạn chế của dữ liệu.
>
> Nhãn nguồn: **[TL]** theo bài báo, kèm trang; **[NTC]** nguồn thứ cấp hoặc mã, dữ liệu của tác giả; **[ĐX]** nhóm đề xuất; **[CXM]** cần xác minh. Mã như `TL-03` tra ở sổ căn cứ `implement/docs/evidence-log.md`.
>
> **Nguồn số liệu.** Số về dữ liệu lấy từ `implement/docs/reports/data-stats.md` (D-08). Số về kiểm tra nhãn lấy từ `implement/docs/reports/label-audit.md` (D-07, D-09). Hai báo cáo này đều do script sinh ra trên `data-v1` và sinh lại được. Phần đối chiếu với dữ liệu của tác giả (mục 2.7) lấy số từ `implement/docs/reports/author-dataset.md` (D-10). Phần baseline luật (mục 2.6) lấy số từ báo cáo E-02, chỉ trên tập validation. Bảng nguồn ở mục 2.10 ghi rõ số nào lấy từ tệp nào.

## 2.1. Ý tưởng của bài báo

Phần 1 (mục 1.4) đã nêu thách thức thứ nhất: thiếu dữ liệu có đủ nhãn mức câu lệnh. Gán nhãn tay thì tốn công; công cụ phát hiện thì không cho nhãn mức câu lệnh; chèn lỗ hổng theo khuôn mẫu thì tách khỏi ngữ cảnh mã thật [TL, trang 3; TL-09, TL-31].

Bài báo giải bằng SBP (security best practice, cách làm an toàn được khuyến nghị):

- SBP được cộng đồng lập trình viên hợp đồng thông minh chấp nhận rộng rãi. Câu lệnh được SBP bảo vệ phản ánh hiểu biết của lập trình viên về những câu lệnh có thể bị tấn công [TL, trang 3; TL-33].
- Vì vậy, định vị và gỡ SBP khỏi mã để khôi phục dạng mã gốc dễ bị tấn công, rồi gán nhãn [TL, trang 2; TL-03].
- Câu lệnh được SBP bảo vệ nhận nhãn vulnerable. Đoạn mã không áp dụng SBP nào nhận nhãn neutral [TL, trang 3; TL-10].

Nói gọn: nhãn không do người đọc từng câu lệnh gán, mà lấy từ chỗ lập trình viên đã đặt cơ chế bảo vệ.

**Điều bản in không cho biết.** Bản in chỉ có trang tóm tắt. Nó không nêu danh sách SBP, quy tắc nhận diện và gỡ, hay câu lệnh nào nhận nhãn. Mọi quy tắc trong phần này do nhóm tự thiết kế [ĐX], ghi trong đặc tả P-02 (`implement/docs/specs/sbp-label-spec.md`). Khi thiết kế, nhóm có tham khảo mẫu `example/` của bộ dữ liệu công khai `sbp_dataset` và mã BSP_SC của tác giả [NTC-04, NTC-05, NTC-13].

## 2.2. Phạm vi và SBP được nhận

**Phạm vi [ĐX].** Nhóm chỉ làm lỗ hổng reentrancy, với một loại SBP là **khóa chống gọi lại** (mutex). Khóa này có hai dạng:

| Loại | Khóa nằm ở đâu | Ví dụ |
| --- | --- | --- |
| **R1a** | Trong một modifier (đoạn mã bọc quanh thân hàm) | `function claimRefund() nonReentrant external { … }` |
| **R1b** | Viết thẳng trong thân hàm | `require(!locked); locked = true; … locked = false;` |

Bài báo xét 7 loại lỗ hổng ở mức câu lệnh, reentrancy là một [TLT-20, trang 11 của toàn văn]. Phạm vi của nhóm vì vậy là phạm vi rút gọn.

**Nhận khóa theo hành vi, không theo tên [ĐX, P-02 mục 3].** Một modifier được coi là khóa khi thân của nó có mẫu khóa thật, không phụ thuộc tên:

- **dạng cờ:** kiểm tra cờ, đặt cờ, chạy thân hàm (`_`), rồi mở cờ;
- **dạng bộ đếm** (kiểu OpenZeppelin 2.x): tăng bộ đếm, lưu giá trị, chạy thân hàm, rồi kiểm tra bộ đếm chưa đổi.

Phép kiểm tra phải chặn thật khi khóa đang đóng. Vì vậy một modifier tên `nonReentrant` nhưng không có mẫu khóa bị từ chối, còn `noReentrancy` hay `lock` có mẫu khóa vẫn được nhận. Khóa viết bằng inline assembly và khóa dùng transient storage nằm ngoài phạm vi.

## 2.3. Pipeline xây dữ liệu

```mermaid
flowchart TD
    A["D-01 · Thu thập<br/>sbp_dataset của tác giả + SmartBugs-wild<br/>(ghim sha256)"]
    B["D-02 · Biên dịch<br/>chọn solc theo pragma, lưu AST"]
    C["D-03 · Nhận diện SBP chống reentrancy<br/>R1a: modifier khóa · R1b: khóa viết trong thân hàm"]
    D["D-04 · Gỡ SBP<br/>biến thể strip-R1a / strip-R1b của tệp"]
    E["D-05 · Gán nhãn câu lệnh (luật L1)<br/>hàm vừa gỡ khóa: câu lệnh có lời gọi ra ngoài → nhãn 1<br/>hàm không khóa: mọi câu lệnh → nhãn 0 (neutral)"]
    F["G-04 · Đồ thị graph-v1<br/>nút câu lệnh mang cây AST, cạnh CFG"]
    G["D-06 · Lọc trùng và chia theo nhóm<br/>1.101.072 mẫu → 130.520 mẫu"]
    H[("data-v1<br/>train 104.283 · val 13.100 · test 13.137 hàm")]
    A --> B --> C --> D --> E --> F --> G --> H
    C -. "hàm không có SBP" .-> E
```

*Hình 2.1. Pipeline xây dữ liệu của nhóm. Hình do nhóm vẽ, dựng theo mô tả ở trang 2–3 của bài báo [TL-03, TL-10] và đặc tả P-02; các bước cụ thể là của nhóm [ĐX]. Nguồn: `implement/report/diagrams/pipeline-du-lieu.mmd`.*

| Bước | Làm gì | Đầu ra |
| --- | --- | --- |
| D-01 Thu thập | Lấy mã nguồn từ hai nguồn: bộ `sbp_dataset` của tác giả và SmartBugs-wild. Ghim sha256 của tệp tải về | `data/raw/` |
| D-02 Biên dịch | Chọn phiên bản solc (0.4.24 tới 0.8) theo `pragma` của tệp, biên dịch, lưu AST | AST của từng tệp |
| D-03 Nhận diện SBP | Tìm khóa R1a, R1b theo mục 2.2; ghi cả lý do từ chối | danh sách hàm có khóa |
| D-04 Gỡ SBP | Xóa đúng đoạn byte của khóa: lời gọi modifier (R1a) hoặc 3 câu lệnh khóa (R1b). Biên dịch lại, rồi so AST trước và sau: chỉ được khác ở phần vừa gỡ | tệp biến thể `strip-R1a`, `strip-R1b` |
| D-05 Gán nhãn | Áp luật L1 (mục 2.5) cho hàm vừa gỡ khóa và cho hàm vốn không có khóa | mẫu `sample-v1` |
| G-04 Dựng đồ thị | Mỗi hàm thành một đồ thị: nút là câu lệnh mang cây AST con, cạnh theo CFG (phần 3) | đồ thị `graph-v1` |
| D-06 Lọc trùng, chia tập | Bỏ hợp đồng trùng và hàm trùng; gom hợp đồng gần trùng thành nhóm; chia train/val/test 80/10/10 theo nhóm, seed 0 | `data-v1` và tệp khóa sha256 |

**Hai quyết định đáng chú ý [ĐX, P-02 mục 5].**

- **Không đưa hàm gốc có khóa vào dữ liệu.** Đồ thị không chứa modifier, nên với R1a, đồ thị của hàm gốc trùng hoàn toàn với đồ thị sau khi gỡ khóa. Nếu giữ cả hai, cùng một đồ thị sẽ mang hai nhãn.
- **Chia theo nhóm hợp đồng, không theo hàm.** Hợp đồng gần trùng (sao chép, sửa nhẹ) được gom vào cùng một nhóm, và cả nhóm nằm trọn trong một tập. Nhờ vậy test không chứa bản gần như y hệt một hợp đồng của train.

## 2.4. Ví dụ thật: trước và sau khi gỡ khóa

Ví dụ lấy từ dữ liệu thật, không phải fixture: hàm `claimRefund` của hợp đồng `DataWalletCrowdsale`, tệp `0x201dcb47a936db8d0c6358783a7d24b37d5fd1cd.sol` của SmartBugs-wild (solc 0.4.26). Mẫu này thuộc tập **train** của `data-v1`.

Modifier khóa nằm trong hợp đồng cha `ReentrancyGuard` của cùng tệp, dạng cờ:

```solidity
bool private reentrancy_lock = false;

modifier nonReentrant() {
    require(!reentrancy_lock);
    reentrancy_lock = true;
    _;
    reentrancy_lock = false;
}
```

**Trước khi gỡ** (`data/raw/smartbugs_wild/…cd1cd.sol`, dòng 464–468):

```solidity
function claimRefund() nonReentrant external {
    require(isFinalized);
    require(!goalReached());
    vault.refund(msg.sender);
}
```

**Sau khi gỡ** (tệp biến thể `strip-R1a` trong `data/variants/`, cùng dòng):

```solidity
function claimRefund() external {
    require(isFinalized);
    require(!goalReached());
    vault.refund(msg.sender);
}
```

D-04 chỉ xóa đoạn ` nonReentrant` (`removed_src` 14809:12). Định nghĩa modifier và biến khóa vẫn giữ nguyên, để các hàm khác của tệp vẫn biên dịch được. Tệp biến thể biên dịch lại được, và AST của hàm chỉ khác ở danh sách modifier.

**Đồ thị và nhãn** của mẫu này, đọc từ `data/splits/train.jsonl`:

| Nút | Câu lệnh | Token của cây AST con | `call_kind` | Nhãn y |
| --- | --- | --- | --- | --- |
| 0 | ENTRY | — | — | −1 (bỏ qua) |
| 1 | `require(isFinalized);` | `functionCall`, `IDENT`, `STATE_VAR` | — | 0 |
| 2 | `require(!goalReached());` | `functionCall`, `IDENT`, `!`, `functionCall`, `FUNC` | — | 0 |
| 3 | `vault.refund(msg.sender);` | `functionCall`, `FUNC`, `STATE_VAR`, `sender`, `IDENT` | `external-call` | **1** |
| 4 | EXIT | — | — | −1 (bỏ qua) |

Lập trình viên đã khóa hàm này, nên câu lệnh duy nhất gọi ra ngoài (nút 3) nhận nhãn 1. Hai câu lệnh `require` nhận nhãn 0.

**Nhãn 1 ở đây có phải lỗ hổng không? [ĐX, nhóm đọc mã].** `vault` là một `RefundVault` do chính crowdsale tạo ra. Hàm `refund` của nó đặt `deposited[investor] = 0` **trước** khi chuyển tiền bằng `investor.transfer(…)`, lệnh chỉ chuyển 2300 gas. Như vậy, kể cả khi không có `nonReentrant`, gọi lại cũng không rút được tiền hai lần. Khóa ở đây là khóa phòng xa. Đây đúng là dạng nhãn 1 phổ biến nhất trong đợt kiểm tra nhãn (mục 2.6).

## 2.5. Luật nhãn L1 và nhãn neutral

**Luật L1 [ĐX, P-02 mục 6].** Trong một hàm vừa gỡ khóa, mỗi câu lệnh chứa ít nhất một lời gọi ra ngoài nhận nhãn 1. Mọi câu lệnh khác của hàm đó, và mọi câu lệnh của hàm vốn không có khóa, nhận nhãn 0.

"Lời gọi ra ngoài" được nhận bằng thông tin kiểu trong AST, không dựa vào tên biến. Mỗi lời gọi được xếp vào một loại `call_kind`:

- `external-call`: gọi hàm của hợp đồng khác, như `token.transfer(to, x)`;
- `low-level-call`, `low-level-call-value`: gọi `call`, không kèm hoặc kèm Ether;
- `delegatecall`;
- `send`, `transfer`: hai cách gửi Ether của `address`;
- `wrapper`: gọi các hàm bọc quen thuộc như `safeTransfer`, `sendValue`.

Lời gọi tới hàm `view`/`pure`, `this.f()` và hàm nội bộ không được tính.

**Hai nguồn của nhãn neutral [ĐX, P-02 mục 7].**

- `unguarded_in_sbp_contract`: hàm không có khóa, nằm trong hợp đồng có khóa ở hàm khác. Lập trình viên biết về reentrancy nhưng không khóa hàm này.
- `contract_without_sbp`: hàm của hợp đồng không có khóa nào.

**Ca bị loại [ĐX, P-02 mục 8]** (không vào dữ liệu):

- hàm đã gỡ khóa nhưng không còn lời gọi ra ngoài nào trong thân (`no_external_call`);
- hàm nội bộ được gọi từ một hàm có khóa (`reachable_from_guarded`), vì lời gọi trong nó thực ra đã được khóa;
- hàm có hai loại khóa, hàm có lời gọi viết bằng assembly, biến thể không biên dịch lại được.

## 2.6. Kết quả: bộ dữ liệu `data-v1`

**Từ mẫu tới `data-v1`.** Pipeline sinh 1.101.072 mẫu có đồ thị, từ 50.904 hợp đồng (mỗi mẫu là một hàm trong một biến thể của tệp). D-06 loại 69.583 mẫu của hợp đồng trùng tuyệt đối và 900.969 mẫu là hàm trùng. Còn lại **130.520 hàm** của **21.479 hợp đồng**. Các hợp đồng này được gom thành 16.684 nhóm (4.795 cặp gần trùng), rồi chia theo nhóm. Số lượng giảm mạnh vì mã hợp đồng thông minh được sao chép rất nhiều: cùng một hàm thư viện xuất hiện ở hàng nghìn hợp đồng.

**Quy mô theo tập** (cả bảng sinh từ tệp đồ thị và khớp manifest của D-06):

| Tập | Hợp đồng | Hàm | Câu lệnh | Nhãn 1 | Tỷ lệ nhãn 1 | Câu lệnh có lời gọi ra ngoài |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| train | 17.157 | 104.283 | 774.083 | 5.775 | 0,75% | 52.435 |
| val | 2.147 | 13.100 | 97.495 | 716 | 0,73% | 6.752 |
| test | 2.175 | 13.137 | 96.032 | 717 | 0,75% | 6.588 |
| **Tổng** | 21.479 | 130.520 | 967.610 | 7.208 | 0,74% | 65.775 |

Những điểm cần nhớ:

- **Lớp rất lệch:** cứ khoảng 134 câu lệnh mới có một câu lệnh nhãn 1. Vì vậy chỉ số chính là F1 của lớp dương, không dùng accuracy.
- **Hai nguồn:** 34.341 hàm từ `sbp_dataset`, 96.179 hàm từ SmartBugs-wild.
- **Gần như chỉ có R1a:** 3.578 hàm có nhãn 1 được gỡ khóa dạng modifier, chỉ 27 hàm dạng R1b.
- **Phiên bản solc:** solc 0.4 chiếm 87.510/130.520 hàm (67%), solc 0.8 chiếm 19.382.
- **Độ dài:** trung bình 7,42 câu lệnh mỗi hàm ở train (trung vị 5, p99 37) và 7,17 nút AST mỗi câu lệnh.

**Câu lệnh có lời gọi ra ngoài.** Mọi câu lệnh nhãn 1 đều có lời gọi ra ngoài (7.208/7.208). Đây là hệ quả trực tiếp của L1. Nhưng phần lớn câu lệnh có lời gọi lại mang nhãn 0:

| `call_kind` | Nhãn 1 | Nhãn 0 | Tỷ lệ nhãn 1 |
| --- | ---: | ---: | ---: |
| `external-call` | 3.708 | 35.136 | 9,55% |
| `wrapper` | 2.608 | 4.683 | 35,77% |
| `transfer` | 475 | 13.884 | 3,31% |
| `low-level-call-value` | 353 | 1.365 | 20,55% |
| `send` | 25 | 2.843 | 0,87% |
| `low-level-call` | 21 | 489 | 4,12% |
| `delegatecall` | 18 | 167 | 9,73% |
| **Tổng** | 7.208 | 58.567 | 10,96% |

Trong số câu lệnh có lời gọi ra ngoài, chỉ 10,96% mang nhãn 1. Mô hình phải phân biệt 7.208 câu lệnh này với 58.567 câu lệnh nhãn 0 có cùng dạng lời gọi.

Baseline luật của E-02 cho thấy rõ điều này **trên tập validation**. Luật B0a đánh dấu mọi câu lệnh có lời gọi ra ngoài. Nó đạt recall 1,000 nhưng precision chỉ 0,106 (F1 0,192). Luật B0b chỉ đánh dấu lời gọi có đường CFG tới một câu lệnh ghi trạng thái; nó đạt F1 0,229 (`plan/bao-cao-viec/E-02.md`, mục 3). Như vậy, biết câu lệnh có lời gọi ra ngoài thì chưa đủ; mô hình cần học thêm từ ngữ cảnh.

**So với bài báo, chỉ ở mức mô tả.** Bài báo ghi 21.183 "lines of vulnerable statements" và 103.585 "lines of neutral statements" [TL, trang 4; TL-13]. `data-v1` có 7.208 câu lệnh nhãn 1 và 960.402 câu lệnh nhãn 0, sau khi lọc trùng. Hai bộ số không so trực tiếp được:

- chưa rõ bài báo đếm câu lệnh nhiều dòng thế nào [CXM-10];
- không biết bài báo lọc trùng thế nào [CXM-04];
- bài báo xét nhiều loại SBP, nhóm chỉ xét khóa chống reentrancy;
- tập hợp đồng và luật nhãn khác nhau (mục 2.7).

## 2.7. Kiểm tra nhãn bằng tay

**Cách làm (D-07, D-09; giao thức `implement/docs/specs/audit-protocol.md`).**

- Lấy ngẫu nhiên 150 câu lệnh từ test của `data-v1` (seed 20261207), chia hai tầng:
  - 75 câu lệnh nhãn 1, lấy trong 717 câu;
  - 75 câu lệnh nhãn 0 có lời gọi ra ngoài, lấy trong 5.871 câu.
- Hai lượt chấm độc lập. Lượt 1 được khóa bằng sha256 trước khi đọc lượt 2. Một người thứ ba phân xử 7 bất đồng.
- Mỗi câu lệnh nhận một mã kết quả: `dung` (nhãn đúng), `khong_khai_thac` (có lời gọi nhưng không khai thác được), `khong_lien_quan` (lời gọi không liên quan tới reentrancy), `nghi_lo_hong` (nhãn 0 nhưng nghi có lỗ hổng), `loi_anh_xa`.

**Người chấm là tác tử AI, không phải người** (Claude Opus 5.5, ba phiên riêng cho lượt 1, lượt 2 và phân xử). Các con số dưới đây vì vậy là mức đồng thuận giữa hai lượt chấm của mô hình ngôn ngữ theo cùng một giao thức. Chúng không thay được kiểm tra của chuyên gia.

| Tầng | n | Nhãn đúng | Tỷ lệ đúng (Wilson 95%) | Phân bố kết quả cuối |
| --- | ---: | ---: | --- | --- |
| Nhãn 1 | 75 | 2 | 2,7% (0,7% – 9,2%) | `dung` 2, `khong_khai_thac` 56, `khong_lien_quan` 17 |
| Nhãn 0 có lời gọi | 75 | 73 | 97,3% (90,8% – 99,3%) | `dung` 73, `nghi_lo_hong` 2 |

- Gia trọng theo cỡ tầng, tỷ lệ nhãn đúng chung là **87,0%** (bootstrap phân tầng 95%: 83,5% – 89,6%).
- Hai lượt trùng nhau ở 95,3% số mục, **Cohen's κ = 0,922** (bootstrap 95%: 0,859 – 0,968).

**Đọc kết quả.** Nhãn 0 gần như luôn đúng. Nhãn 1 thì hầu hết là **khóa phòng xa**: lập trình viên khóa hàm có lời gọi ra ngoài, nhưng hàm vốn đã an toàn, như ví dụ `claimRefund` ở mục 2.4. Kết quả này không mâu thuẫn với ý tưởng của bài báo. Bài báo nói câu lệnh được SBP bảo vệ phản ánh hiểu biết của lập trình viên về câu lệnh **có thể** bị tấn công [TL-33]; điều đó không có nghĩa là câu lệnh chắc chắn khai thác được.

Nhãn đã kiểm tra của 150 câu lệnh được lưu ở `implement/results/audit/label-audit.csv`. E-04 dùng chúng để tính thêm chỉ số trên nhãn đã kiểm tra. Kết quả kiểm tra không được dùng để chọn siêu tham số hay ngưỡng.

## 2.8. Đối chiếu với dữ liệu của tác giả

D-10 đọc tệp nén `sbp_dataset` của tác giả và đối chiếu với cách làm của nhóm (`author-dataset.md`). Dữ liệu này không có giấy phép, nên nhóm chỉ ghi số liệu tổng hợp, không chép mã [NTC-02].

- **Tệp nén có cả nhãn.** 4.328/6.000 thư mục có nhãn SBP của tác giả: 76.769 hàm có ít nhất một SBP, trong đó 12.013 hàm có nhãn `nonReentrant` [NTC-17].
- **Nhóm nhận lại phần lớn khóa của tác giả.** Trong 12.013 hàm đó, nhóm cũng nhận SBP ở 96,4%. 58,9% có mẫu đã gỡ khóa trong dữ liệu của nhóm. 37,5% bị loại vì thân hàm không có lời gọi ra ngoài, nên L1 không có câu lệnh nào để gán nhãn 1.
- **Tác giả nhận khóa theo tên, nhóm nhận theo hành vi.** Mọi nhãn của tác giả đều là modifier tên đúng `nonReentrant`. Ngược lại, nhóm nhận thêm 134 hàm có modifier khóa mang tên khác (`lock`, `messageInProgressLocker`, …). Nhóm từ chối 355 hàm tác giả gán `nonReentrant`, trong đó 210 hàm khóa bằng assembly.
- **Nhãn đặt ở chỗ khác.** Tác giả đặt nhãn `nonReentrant` ở nút modifier (`v_modifier`) của đồ thị [NTC-04]. Nhóm đặt nhãn ở câu lệnh có lời gọi ra ngoài. Tuy vậy, khi tác giả gán nhãn "low-level call" hay "transaction order dependency" cho một câu lệnh lời gọi, 99,4% câu lệnh đó cũng là câu lệnh nhãn 1 của nhóm.

Vì đơn vị nhãn khác nhau, chỉ số của nhóm không so trực tiếp được với số của bài báo. Phần 4 giải thích thêm.

## 2.9. Hạn chế của dữ liệu

Mỗi hạn chế dưới đây có số liệu minh chứng.

1. **Nhãn 1 không có nghĩa là khai thác được.** Chỉ 2/75 câu lệnh nhãn 1 được kiểm tra là reentrancy gây hại được (2,7%; Wilson 95% 0,7% – 9,2%). 56 câu có lời gọi ra ngoài nhưng không khai thác được, 17 câu là lời gọi không liên quan (mục 2.7). Nhãn 1 đo chỗ lập trình viên đặt khóa, không đo chỗ có lỗ hổng.
2. **Nhãn 0 không có nghĩa là an toàn.**
   - Trong 75 câu lệnh nhãn 0 có lời gọi được kiểm tra, 2 câu nghi có lỗ hổng.
   - Nhóm chạy Slither (bộ phát hiện `reentrancy-eth`, `reentrancy-no-eth`) trên 500 hàm neutral có lời gọi, lấy ngẫu nhiên từ train. Slither chạy được 499 hàm và cảnh báo reentrancy ở **91 hàm (18,2%; Wilson 95% 15,1% – 21,9%)**. Trên 199 hàm có nhãn 1 lấy cùng cách, Slither cảnh báo 58 hàm (29,1%).
   - Cảnh báo của Slither không phải là xác nhận lỗ hổng. Nhưng con số này cho thấy nhóm neutral có lẫn nhiều hàm mang dạng reentrancy.
3. **Bộ nhận diện có thể bỏ sót khóa.**
   - Ví dụ mục A042 của đợt kiểm tra nhãn: `PendleRouter.tokenizeYield` có modifier `nonReentrant` tự viết. Khóa này là một bộ đếm tăng rồi giảm, với phần kiểm tra nằm trong `if`/`else` của hàm trợ giúp. Dạng này nằm ngoài hai dạng mà P-02 nhận, nên hàm bị xếp vào neutral dù đã được khóa.
   - Nhóm cũng từ chối 355/12.013 hàm (3,0%) mà tác giả gán `nonReentrant`, phần lớn là khóa bằng assembly (mục 2.8).
   - Nhóm chưa ước lượng được có bao nhiêu hàm như vậy trong dữ liệu.
4. **Mô hình không thấy khóa, chỉ thấy thân hàm.** Đồ thị không chứa modifier (phần 3). Có 58.567 câu lệnh nhãn 0 cùng dạng lời gọi với câu lệnh nhãn 1, tức khoảng 8 câu lệnh nhãn 0 cho mỗi câu lệnh nhãn 1. Mô hình chỉ có ngữ cảnh trong thân hàm để đoán lập trình viên có đặt khóa hay không.
5. **Cùng một hàm, nhãn khác nhau.** D-06 gặp 123 cụm hàm trùng nhau (13.974 bản), trong đó 851 bản có nhãn 1 và các bản còn lại nhãn 0. Đó là khi cùng một hàm được khóa ở hợp đồng này nhưng không ở hợp đồng khác. D-06 giữ bản có nhiều nhãn 1 nhất.
6. **Phạm vi hẹp.**
   - Chỉ reentrancy; gần như chỉ có khóa dạng modifier (R1b chỉ có 27 hàm).
   - Không phân tích liên thủ tục. Hàm có khóa nhưng không có lời gọi ra ngoài ngay trong thân bị loại, kể cả khi lời gọi nằm trong một hàm nội bộ mà nó gọi. 37,5% hàm `nonReentrant` của tác giả rơi vào trường hợp này (mục 2.8). Nhóm chưa tách được bao nhiêu hàm trong số đó thực ra có lời gọi nằm ở hàm nội bộ.
7. **Người kiểm tra nhãn là tác tử AI.** κ = 0,922 chỉ là độ đồng thuận giữa hai lượt chấm của mô hình. Nó không thay được kiểm tra của chuyên gia.

**Hệ quả cho phần thực nghiệm.** Chỉ số của mô hình trên dữ liệu này nên đọc là khả năng **tìm lại chỗ lập trình viên đã đặt khóa**, không phải khả năng tìm lỗ hổng đã được xác nhận. Vì vậy, ngoài chỉ số trên nhãn tự động, E-04 tính thêm chỉ số trên 150 câu lệnh đã kiểm tra (phần 4).

## 2.10. Nguồn số liệu

| Số liệu | Tệp nguồn | Sinh bằng |
| --- | --- | --- |
| Mục 2.4: mã trước và sau, nhãn của ví dụ | `data/raw/smartbugs_wild/0x201dcb47…cd1cd.sol`, `data/variants/files/a354481caec56a4c/…`, `data/splits/train.jsonl` | D-04, G-04 (dữ liệu cục bộ, không đưa lên Git) |
| Mục 2.6: số mẫu, quy mô theo tập, `call_kind`, solc, độ dài | `implement/docs/reports/data-stats.md` mục 0–4 | `python -m sbpvd.data.stats report` |
| Mục 2.6: B0a, B0b trên val | `plan/bao-cao-viec/E-02.md` mục 3 | `python -m sbpvd.eval.heuristic_baseline` |
| Mục 2.7: kết quả kiểm tra nhãn, κ | `implement/docs/reports/label-audit.md` mục 1–3 | `python -m sbpvd.data.audit report` |
| Mục 2.8: đối chiếu với tác giả | `implement/docs/reports/author-dataset.md` mục 1–7 | `python -m sbpvd.data.author_dataset report` |
| Mục 2.9: Slither trên hàm neutral, xung đột nhãn, A042 | `implement/docs/reports/data-stats.md` mục 5–6 | `python -m sbpvd.data.stats report` |

Riêng số hàm theo solc ở mục 2.6 (87.510 hàm solc 0.4; 19.382 hàm solc 0.8) là tổng ba dòng train, val, test trong bảng solc của `data-stats.md` mục 4.
