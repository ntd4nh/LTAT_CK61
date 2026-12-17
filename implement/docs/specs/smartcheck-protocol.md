# Giao thức baseline SmartCheck (X-08)

| | |
| --- | --- |
| Mã việc | X-08 (việc mở rộng mới, Danh thêm khi mở lại phạm vi) |
| Phiên bản | `smartcheck-protocol-v1` |
| Trạng thái | Đã chạy ở giai đoạn 2 (`run_full --x08`, kết quả ở `results/x08/` và `docs/reports/experiments.md` mục 12). Ánh xạ ở mục 4 giữ nguyên như đã chốt; điểm khác khi chạy ghi ở mục 9 |
| Đặc tả liên quan | [`model-eval-protocol.md`](model-eval-protocol.md) (P-04: mục 3.2 baseline, 5.2 khóa test, 7 chỉ số), [`sbp-label-spec.md`](sbp-label-spec.md) (P-02: nhãn L1, `call_kind`) |
| Dùng bởi | X-08: `eval/smartcheck_baseline.py`, phương pháp `b4`/`b4e`, `prediction-v2`, `metrics-v2` |

Nhãn nguồn: **[TL]** theo toàn văn bài báo, kèm trang (mã TLT ở `docs/evidence-log.md` mục 13); **[NTC]** nguồn thứ cấp hoặc mã, tài liệu công khai của công cụ; **[ĐX]** nhóm đề xuất; **[CXM]** cần xác minh.

---

## 1. Căn cứ

**Điều bài báo nói [TL]:** baseline của RQ2 (phát hiện mức câu lệnh) gồm SmartCheck và Slither (TLT-16, tr. 9: "Smartcheck (Tikhomirov et al., 2018) and Slither (Feist et al., 2019)"). Nhóm đã có Slither (B1, E-03); X-08 thêm SmartCheck. Bài báo không nói phiên bản, bộ luật hay cách ánh xạ cảnh báo của SmartCheck vào nhãn câu lệnh (CXM-08 vẫn mở phần cấu hình).

**Điều đã đọc trực tiếp về SmartCheck [NTC], ngày 17/12/2026**

| Điều | Nguồn |
| --- | --- |
| Phân tích tĩnh bằng XPath trên cây cú pháp (ANTLR) của mã nguồn, xuất dạng XML. Không biên dịch bằng solc, không có luồng điều khiển hay luồng dữ liệu | Kho `smartdec/smartcheck`, README và tệp luật |
| "The project is deprecated since 2020. The analysis might work incorrectly for Solidity versions starting with 0.6.0." | README tại commit `7b02010` |
| "SmartCheck works only with older java8 versions, e.g. 8u102." | README tại commit `7b02010` |
| Giấy phép GPL-3.0; kho không lưu trữ (archived = false); commit mới nhất `7b02010c4b4de20297c6daff5490dd374a796d55` (25/05/2023, chỉ nâng junit) | GitHub API |
| Tệp luật `src/main/resources/solidity-rules.xml` sửa lần cuối ở commit `33c83b91027046dc635dd77426d8ca2c0b2c2c22` (21/10/2019) | GitHub API, lịch sử theo tệp |
| SmartBugs chạy SmartCheck bằng lệnh `smartcheck -p <tệp>` của gói npm, trong ảnh `smartbugs/smartcheck`; tệp `findings.yaml` của SmartBugs gắn `SOLIDITY_UNCHECKED_CALL` với SWC-104 và **không gắn luật nào với SWC-107 (reentrancy)** | Kho `smartbugs/smartbugs`, `tools/smartcheck/` |
| Đầu ra: mỗi cảnh báo là các dòng `ruleId: …`, `patternId: …`, `severity: …`, `line: …`, `column: …` | `tools/smartcheck/parser.py` của SmartBugs |

---

## 2. Hai phiên bản SmartCheck khác nhau về luật

Tải nguyên văn tệp luật của cả hai phiên bản và so từng luật (đọc như dữ liệu, không chép vào repo vì GPL):

| | Bản cuối trên GitHub | Gói npm `@smartdec/smartcheck@2.0.1` |
| --- | --- | --- |
| Ghim | commit `7b02010c…`; tệp luật sửa lần cuối ở `33c83b91…` | tarball sha1 `8745b3a5cbeb5a10300e0dd49b1acde00c197fb5`, phát hành 24/01/2019; jar `smartcheck-2.0-jar-with-dependencies.jar` bên trong |
| Tệp luật | 102.849 byte, sha256 `e22b741811eba41f2fec45d64cc759a577412d0c19e7bbf4926ddc463f47bb1f` | 59.220 byte, sha256 `f45f0da9cdc1b270a462ec1a76a7efeaec761f71ee166da81df34d5538d7f6a9` |
| Số luật (`RuleId`) | 44, trong đó 43 có mẫu đang bật (`SOLIDITY_DOS_WITH_THROW` bị chú thích hết) | 40 |
| Luật về reentrancy hay tràn số | **Không có.** Chuỗi "reentr" và "overflow" không xuất hiện trong tệp luật | Không có |

- Gói npm 2.0.1 ra **trước** ba lần sửa luật năm 2019, và văn phạm ANTLR cũng đã đổi (ví dụ `callArguments/expression` thành `callArguments/tupleExpression`), nên XPath của hai bản không so thẳng được với nhau.
- Ảnh Docker `smartbugs/smartcheck:latest` (bản amd64 `sha256:3d1e348d7e8e34a9eb59cc70cd7a8020f706c44080272e2fd92ae4ebd9b58b34`, cập nhật 06/05/2019) chạy lệnh npm. Rất có thể nó chứa gói 2.0.1, nhưng chưa trích jar ra để kiểm [CXM].

**Chốt trước [ĐX]:**
- **Bản chính** là bản cuối trên GitHub (commit `7b02010c…`), vì đó là bộ luật cuối cùng của dự án, đã sửa những lỗi khớp chuỗi nêu ở mục 3.
- **Bản phụ** là npm 2.0.1, cũng là bộ luật mà SmartBugs dùng. Bản phụ chỉ để xem kết luận có phụ thuộc phiên bản không; không dùng để kết luận.

---

## 3. Luật nào gần với nhãn reentrancy nhất

Nhãn L1 đặt ở câu lệnh có lời gọi ra ngoài trong hàm vừa bị gỡ khóa (P-02 mục 6). Không luật nào của SmartCheck xét trình tự "gọi ra ngoài rồi ghi trạng thái". Các luật đang bật có **nút khớp chính là lời gọi ra ngoài** chỉ gồm ba luật dưới đây (XPath đọc nguyên văn từ bản chính):

| Luật | Khớp gì | Vì sao gần với L1 | Vì sao không phải reentrancy |
| --- | --- | --- | --- |
| `SOLIDITY_UNCHECKED_CALL` (f39eed) | `call`, `delegatecall`, `send`, `callcode` không nằm trong `if`, `return`, lời gọi hàm khác (như `require`), khai báo biến hay phép gán | Đúng các lời gọi cấp thấp mà reentrancy đi qua (`call` chuyển hết gas) | Luật bắt **giá trị trả về không được kiểm tra** (SWC-104): `require(msg.sender.call.value(x)())`, vốn là mẫu reentrancy kinh điển ở solc 0.4, lại **không** bị bắt |
| `SOLIDITY_CALL_WITHOUT_DATA` (om991k, lr991l, 111ppp, 111ttt) | `call` không có dữ liệu, có hoặc không có giới hạn gas | Mẫu chuyển Ether bằng `call.value(x)()` hay `call{value: x}("")` | Luật về cách gọi, không về thứ tự gọi và ghi |
| `SOLIDITY_SEND` (430636, we5gu5) | `send` nằm trong `require`/`assert` hay trong `if (!…) throw/revert` | Lời gọi chuyển Ether ra ngoài | `send` chỉ chuyển 2300 gas nên khó gọi lại; luật này thực chất khuyên dùng `transfer` |

Luật bị loại khỏi ánh xạ: `SOLIDITY_TRANSFER_IN_LOOP`. Nút khớp của luật này là **cả câu lệnh vòng lặp**, nên dòng cảnh báo là dòng của phần đầu vòng lặp, trong khi L1 đặt nhãn ở câu lệnh trong thân (P-02 mục 6.3). Không có luật đang bật nào xét lời gọi hàm của hợp đồng khác (ví dụ `token.transfer(…)`), lời gọi hàm bọc hay `transfer`.

**Trần recall đã biết trước.** Theo bảng E4-break đã công bố (`docs/reports/experiments.md` mục 5), test có 717 nút nhãn 1:
- `external-call` 381, `wrapper` 250, `transfer` 47;
- `low-level-call-value` 38, `delegatecall` 1; `low-level-call` và `send` không có nút nào.

Ba luật trên chỉ khớp lời gọi cấp thấp, tức 39/717 nút (5,4%). Vì vậy recall mức câu lệnh của B4 và B4e gần như không thể vượt khoảng 5%; phần dư chỉ đến từ ca hai câu lệnh chung một dòng (mục 4, quy tắc 4). Điều này được nói trước để không ai đọc recall thấp như một phát hiện.

Khác biệt giữa hai phiên bản ở ba luật này:
- `SOLIDITY_UNCHECKED_CALL` của npm 2.0.1 khớp tên hàm bằng biểu thức `call|delegatecall|send|callcode` **không neo hai đầu**, nên cũng khớp tên như `sendTokens`; bản này cũng chưa loại lời gọi nằm trong phép gán.
- `SOLIDITY_SEND` của npm 2.0.1 chỉ có một mẫu.
- `SOLIDITY_CALL_WITHOUT_DATA` có cùng 4 mẫu, chỉ khác đường dẫn trên cây cú pháp.

---

## 4. Ánh xạ cảnh báo vào nút câu lệnh (chốt trước khi chạy)

| Phương pháp | Tập luật | Vai trò |
| --- | --- | --- |
| **B4** | `SOLIDITY_UNCHECKED_CALL` | Bản chính, dùng để báo cáo và so sánh |
| **B4e** | `SOLIDITY_UNCHECKED_CALL` ∪ `SOLIDITY_CALL_WITHOUT_DATA` ∪ `SOLIDITY_SEND` | Bản mở rộng, chỉ báo cáo phụ |

Không thêm, bớt hay đổi luật sau khi đã thấy kết quả trên validation hay test.

**Quy tắc ánh xạ [ĐX]**, cùng tinh thần với B1 (P-04 mục 3.2):

1. **Tệp được phân tích** là tệp chứa hàm của đồ thị, tìm bằng `eval/graph_source.py` (dùng chung với B1, D-07, E-05), với **đúng nội dung đã đưa cho solc**: tệp biến thể của D-04 với mẫu `stripped`, tệp gốc với mẫu `original_unguarded`. SmartCheck chỉ đọc mã nguồn nên chạy trên từng tệp riêng lẻ, không cần dựng đơn vị biên dịch.
2. **Một nút có `ŷ(v) = 1`** khi có một cảnh báo thuộc tập luật của phương pháp, ở cùng tệp, có `line` nằm trong khoảng `[span.start_line, span.end_line]` của nút. Ngược lại `ŷ(v) = 0`. Cảnh báo ở tệp khác không được tính.
3. `line` của SmartCheck là dòng bắt đầu của nút khớp, đếm từ 1, cùng quy ước với `span` của P-03 mục 7.
4. Hai câu lệnh trên cùng một dòng cùng nhận cảnh báo của dòng đó. B1 cũng chịu giới hạn này.
5. Điểm là 0/1, nên ngưỡng τ = 0,5 chỉ là danh nghĩa và không báo PR-AUC (P-04 mục 7.1). Mức hợp đồng: `pred(c)` = OR của `ŷ(v)` (P-04 mục 7.3).

---

## 5. Lỗi khi chạy

- **Một tệp bị coi là lỗi** khi gặp một trong ba trường hợp: mã thoát khác 0; quá thời gian (mặc định 120 giây một tệp); hoặc đầu ra có thông báo lỗi cú pháp của ANTLR (`line <số>:<số> mismatched input …`, `no viable alternative …`, `extraneous input …`, `missing …`, `token recognition error …`).
- Lỗi cú pháp tính là lỗi dù SmartCheck vẫn in cảnh báo, vì cây cú pháp có thể không đầy đủ [ĐX].
- Tệp lỗi được ghi vào `failures.jsonl` (tệp, phiên bản solc của đồ thị, loại lỗi, đoạn đầu thông báo) và **loại khỏi phép so**, như B1. Chỉ số của B4 và hiệu `SS-GNN − B4` chỉ tính trên các đồ thị có tệp chạy được.
- Báo cáo phải có **bảng tỷ lệ tệp và đồ thị chạy được theo phiên bản solc nhỏ** (0.4 … 0.8). README tự nhận phân tích có thể sai từ 0.6, và khoảng 76% đồ thị test là solc 0.4–0.5.

---

## 6. Thí nghiệm

| Mã | Nội dung |
| --- | --- |
| **X8-main** | B4 và B4e (bản chính) chạy **một lần** trên test của `data-v1`. Không có tham số để chọn, nên không cần chạy validation trước. Registry ghi `experiment = X8-main` |
| **X8-sens** | B4 và B4e với npm 2.0.1, cũng một lần trên test. Registry ghi `experiment = X8-sens`; kết quả chỉ ở phần phụ của báo cáo |
| **So sánh** | Bootstrap ghép cặp theo hợp đồng của hiệu F1 câu lệnh `SS-GNN − B4` (P-04 mục 7.4), với mọi seed của SS-GNN dùng cùng một bộ dự đoán của B4, và chỉ trên các đồ thị B4 chạy được |
| **Bảng phụ** | P/R/F1 của B4 theo `call_kind` (P-04, E4-break), để thấy luật chỉ chạm tới các lời gọi cấp thấp |

**Câu chữ khi báo cáo (chốt trước):**
- Viết: "bộ luật SmartCheck gần nhất (`SOLIDITY_UNCHECKED_CALL`) không bắt được nhãn reentrancy theo SBP ở mức …".
- **Không** viết "SmartCheck kém trong phát hiện reentrancy": SmartCheck không có luật reentrancy, và luật thay thế đo một điều khác (SWC-104).
- Kết quả của B4 đặt cạnh B1, kèm cùng lưu ý đã ghi cho B1 ("Slither đo một điều khác nhãn SBP", `docs/reports/experiments.md` mục 4).
- Không so với số SmartCheck trong bài báo: cấu hình của tác giả là CXM, và dữ liệu, nhãn khác (K9).

---

## 7. Cài đặt ở giai đoạn 2

- `src/sbpvd/eval/smartcheck_baseline.py` theo khuôn `slither_baseline.py`: tách phần ghi cứng `method = "b1"`; dùng lại `iter_predict`, cache theo khóa (tệp, sha256 nội dung, phiên bản SmartCheck, sha256 tệp luật), `failures.jsonl`, `write_outputs`.
- `meta.json` ghi: phiên bản và cách chạy, sha256 tệp luật thực dùng (trích từ jar), danh sách `RuleId` của tệp luật đó, tập luật của B4 và B4e, tỷ lệ chạy được.
- Kiểm tra trước khi chạy test: sha256 tệp luật trong jar phải trùng giá trị ở mục 2. Không trùng thì dừng và ghi lại.
- **Cách chạy bản chính:** dựng jar từ commit `7b02010c…` bằng Maven với JDK 8. Có hai lựa chọn:
  - trong một ảnh Docker JDK 8 ghim digest (cần bật Docker Desktop);
  - bằng một bản JDK 8 portable trên máy.

  Chạy `java -jar … -p <tệp>`.
- **Cách chạy bản phụ:** chạy thẳng jar trong gói npm 2.0.1 bằng cùng JDK 8; hoặc dùng ảnh `smartbugs/smartcheck` ghim digest ở mục 2, sau khi đã trích jar trong ảnh ra để xác nhận phiên bản.
- **GPL-3.0:** chỉ gọi SmartCheck như chương trình ngoài. Không chép mã hay tệp luật vào repo; repo chỉ ghi tên luật và sha256.
- **Schema:** thêm `b4`, `b4e` vào enum `method`. Theo quy tắc của repo, việc này tăng phiên bản thành `prediction-v2`, `metrics-v2`, cùng lần với `b0io` và trường `vulnerability` của X-04 (`overflow-label-spec.md` mục 11).
- **Test không cần Docker hay Java:**
  - bộ đọc đầu ra chạy trên đầu ra ghi sẵn (lấy từ lần chạy đầu trên fixture của nhóm, không dùng dữ liệu của tác giả);
  - phần ánh xạ dòng vào nút có đáp án viết tay, gồm ca hai câu lệnh một dòng, ca câu lệnh nhiều dòng, ca tệp lỗi.

---

## 8. Điểm cần xác minh (CXM)

| CXM | Ảnh hưởng |
| --- | --- |
| Tác giả dùng phiên bản và cấu hình SmartCheck nào, ánh xạ cảnh báo vào nhãn câu lệnh ra sao (CXM-08) | Không so được với số của bài báo; X-08 là phiên bản của nhóm |
| Ảnh `smartbugs/smartcheck:latest` có đúng gói npm 2.0.1 không | Chỉ ảnh hưởng bản phụ |
| ~~Bản dựng từ commit `7b02010` có chạy được với một JDK 8 mới hơn 8u102 không~~ | Đã đóng: dựng bằng Maven 3.9 và chạy được với Temurin `1.8.0_514` (mục 9) |

---

## 9. Ghi nhận khi chạy (giai đoạn 2)

- **Cách chạy thực tế:** không dùng Docker. Bản chính dựng từ commit `7b02010c…` bằng Maven 3.9 với JDK 8 portable (Temurin `1.8.0_514`); bản phụ là jar trong gói npm 2.0.1, chạy bằng cùng JDK. Hướng dẫn ở `docs/reproduce.md` mục 8.
- **sha256 tệp luật** trong cả hai jar trùng giá trị ở mục 2. Phải clone bằng `git -c core.autocrlf=false`: nếu Git đổi xuống dòng thành CRLF lúc clone trên Windows, tệp luật đóng vào jar có sha256 khác và lệnh dừng.
- **Khác mục 5 [ĐX]:** bản `7b02010` đã gỡ bộ báo lỗi của ANTLR, nên không in lỗi cú pháp nào và luôn thoát với mã 0, kể cả với tệp rác. Với bản này chỉ "quá thời gian" và "mã thoát khác 0" được tính là lỗi; kết quả là 2.461/2.461 tệp chạy được. Bản npm 2.0.1 vẫn in lỗi cú pháp ra stderr, nên áp dụng đủ ba quy tắc của mục 5 (1.799/2.461 tệp chạy được). Hệ quả: với bản chính, cây cú pháp của tệp solc ≥ 0.6 có thể không đầy đủ mà không bị loại.
- **Chạy theo lô:** bản `7b02010` chạy một lần trên cả thư mục (mỗi tệp tên `<sha256>.sol`) rồi tách kết quả theo dòng đường dẫn; lô quá thời gian thì chạy lại từng tệp. Bản npm chạy từng tệp, vì lỗi cú pháp in ra stderr không tách được theo tệp khi chạy cả thư mục. Cách chạy không đổi kết quả của từng tệp.
- **Số liệu:** bảng và nhận xét ở `docs/reports/experiments.md` mục 12. Câu chữ theo đúng mục 6: không viết "SmartCheck kém về reentrancy", không so với số của bài báo.
