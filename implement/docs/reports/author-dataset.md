# Kiểm kê và đối chiếu bộ dữ liệu của tác giả (D-10)

Sinh bằng `python -m sbpvd.data.author_dataset all` (hoặc `report` để sinh lại từ `data/author/`). Không sửa tay. Dữ liệu của tác giả không có giấy phép: báo cáo chỉ ghi số liệu tổng hợp và tên hàm làm ví dụ, không chép mã nguồn [NTC-02].

## 1. Tệp nén chứa gì

- Tệp `sbp_dataset_src_6K.tar.gz`, 96.123.443 byte, sha256 `118124afba7bed79d018aa478b0e5525928594e75d2439f36ddf463a8a42681c` (khớp giá trị ghim ở `configs/data.yaml`).
- 6.000 thư mục có tệp, mỗi thư mục là một địa chỉ hợp đồng; 6.000 thư mục có mã Solidity (6 trong đó chỉ có tệp `main` không đuôi).
- **Có cả nhãn**, không chỉ mã nguồn: 4.328 thư mục có `total_sbp.json` (SBP tác giả gán cho từng hàm, gắn với `expr_id` là id nút AST của solc) và `download_done.txt` (tệp chính, phiên bản solc, `compile: ok`).
- 1.672 thư mục chỉ có `compile.json` với `compile: NA`: không có nhãn, coi là tác giả chưa xử lý xong.
- Không có đồ thị, đặc trưng hay nhãn cấp câu lệnh dựng sẵn; các tệp `.json` duy nhất là ba loại trên.

| Loại tệp | Số tệp |
| --- | --- |
| sol | 63.649 |
| json | 6.020 |
| txt | 4.328 |
| (không đuôi) | 6 |

Tệp không đuôi tên là `main`, chứa mã Solidity; D-01 không giữ các tệp này (chỉ giữ `.sol`, `total_sbp.json`, `download_done.txt`).

## 2. Số hợp đồng, phiên bản solc, loại SBP

- 76.769 hàm có ít nhất một SBP, thuộc 13.807 hợp đồng (cặp thư mục, tên hợp đồng).
- Nhãn `nonReentrant`: 12.013 hàm, 3.527 hợp đồng, 3.209 thư mục. Mọi nhãn này có `sbp_lib.sbp_api` là `nonReentrant.nonReentrant`: tác giả chỉ nhận modifier tên đúng `nonReentrant`.

| Loại SBP (`label`) | Số nhãn | Số hàm có |
| --- | --- | --- |
| SafeMath | 114.713 | 39.139 |
| onlyOwner | 21.885 | 21.885 |
| low-level call | 14.043 | 12.087 |
| nonReentrant | 12.013 | 12.013 |
| transaction order dependency | 5.393 | 3.288 |
| safe cast | 3.185 | 1.782 |
| resumable_loop | 486 | 482 |

| Phiên bản solc | Thư mục có nhãn | Thư mục không nhãn |
| --- | --- | --- |
| 0.4 | 56 | 3 |
| 0.5 | 342 | 11 |
| 0.6 | 1.161 | 58 |
| 0.7 | 626 | 30 |
| 0.8 | 2.143 | 1.590 |

## 3. Cách đối chiếu

- Biên dịch lại tệp chính của mỗi thư mục có nhãn bằng đúng phiên bản solc trong `download_done.txt` (cache D-02). `function_id`, `expr_id` của tác giả là id nút AST nên tra ra được vị trí byte.
- Khóa nối với dữ liệu của nhóm: (thư mục, tệp định nghĩa hàm, byte đầu của hàm). Byte đầu không đổi giữa các phiên bản solc và không đổi khi D-04 gỡ khóa.
- So ba tầng: (a) hàm tác giả gán `nonReentrant` ↔ hàm nhóm nhận SBP (D-03) và có mẫu stripped (D-05); (b) chiều ngược lại; (c) trong hàm khớp, vị trí nhãn: nút của tác giả ↔ câu lệnh nhãn 1 (L1) của nhóm. Ở tầng (c), biểu thức tác giả gán `low-level call` hoặc `transaction order dependency` được quy về câu lệnh chứa nó bằng `enclosing_statement` của G-02, rồi đổi vị trí sang tệp biến thể của D-04.
- Kết quả dựng lại: compile_error 9, ok 4.319 thư mục (77.8 giây). Thư mục không biên dịch được: missing_import (solc 0.8.4): 1; solc_not_installed (solc 0.4.15): 1; solc_not_installed (solc 0.4.19): 1; solc_not_installed (solc 0.4.20): 3; solc_not_installed (solc 0.4.21): 3. `solc_not_installed` là các bản solc cũ hơn 0.4.24, ngoài dải D-02 hỗ trợ (`configs/solc.yaml`).

## 4. Các dạng lệch

| Mã | Dạng |
| --- | --- |
| F0 | Khớp: nhóm cũng nhận SBP và có mẫu stripped |
| F1 | Nhóm nhận SBP nhưng D-05 loại hàm (lý do theo P-02 mục 8) |
| F2 | Nhóm thấy modifier nhưng D-03 từ chối (không phải khóa theo P-02 mục 3) |
| F3 | Nhóm biên dịch được hàm nhưng D-03 không thấy SBP |
| F4 | Tệp chứa hàm không biên dịch được ở D-02, hoặc biến thể D-04 hỏng |
| F5 | Không dựng lại được vị trí của tác giả (tệp chính không biên dịch được, hoặc id không trỏ tới hàm) |
| G1 | Thư mục không có nhãn của tác giả (không có total_sbp.json) |
| G2 | Khóa viết trong thân hàm (R1b): tác giả không gán nonReentrant |
| G3 | Modifier khóa không tên nonReentrant (R1a, tên khác) |
| G4 | Modifier nonReentrant, tác giả không gán cho hàm này |
| P1 | Tác giả đặt nhãn nonReentrant ở nút modifier (v_modifier), nhóm đặt ở câu lệnh có lời gọi ra ngoài |
| S0 | Câu lệnh tác giả gán nhãn lời gọi cũng là câu lệnh nhãn 1 của nhóm |
| S1 | Câu lệnh tác giả gán nhãn lời gọi, nhóm gán 0 (không coi là lời gọi ra ngoài) |
| S2 | Biểu thức tác giả gán nhãn lời gọi nằm ngoài thân hàm (trong modifier), không có câu lệnh |
| S3 | Câu lệnh nhãn 1 của nhóm, tác giả không gán nhãn lời gọi ở câu lệnh này |

## 5. Tầng hàm: tác giả gán `nonReentrant` → nhóm

Tổng 12.013 hàm. Nhóm cũng nhận SBP ở 96.4% (F0 + F1); tỷ lệ trùng tới mức có mẫu stripped (F0) là 58.9%. Phần lớn chênh lệch là F1 `no_external_call`: hàm có `nonReentrant` nhưng không có lời gọi ra ngoài nào, nên L1 không có câu lệnh để gán nhãn 1 và P-02 mục 8 loại hàm.

| Dạng | Số hàm | Tỷ lệ | Chi tiết |
| --- | --- | --- | --- |
| F0 | 7.076 | 58.9% | R1a: 7.076 |
| F1 | 4.505 | 37.5% | assembly_external_call: 14; empty_body: 23; no_external_call: 4.468 |
| F2 | 355 | 3.0% | assembly_lock: 210; lock_var_not_state: 34; lock_var_not_state;no_lock_pattern: 2; no_lock_check: 53; no_lock_pattern: 56 |
| F3 | 41 | 0.3% | hàm không tên (constructor, fallback, receive): 41 |
| F4 | 9 | 0.1% | D-02: missing_import: 2; D-02: unsupported_version: 7 |
| F5 | 27 | 0.2% | compile_error:missing_import: 2; compile_error:solc_not_installed: 22; function_id không phải hàm: 3 |

## 6. Tầng hàm: nhóm nhận SBP → tác giả

Nhóm nhận SBP ở 14.315 hàm của `sbp_dataset` (D-03, sau khi nhận). 11.581 hàm trong đó cũng được tác giả gán `nonReentrant`.

| Dạng | Số hàm | Tỷ lệ | Chi tiết |
| --- | --- | --- | --- |
| G1 | 587 | 4.1% |  |
| G2 | 3 | 0.0% |  |
| G3 | 134 | 0.9% | inExec: 10; lock: 98; messageInProgressLocker: 16; nonReentrantAndUnpaused: 6; nonReentrant_Public: 1; preventReentrant: 3 |
| G4 | 2.010 | 14.0% | hợp đồng abstract (tác giả không xét): 873; hợp đồng thường trong đơn vị biên dịch của tác giả: 78; tệp ngoài đơn vị biên dịch của tác giả: 1.059 |

## 7. Tầng câu lệnh: vị trí nhãn trong các hàm khớp (F0)

- **P1 (khác biệt có hệ thống):** cả 7.076 hàm. Nhãn `nonReentrant` của tác giả trỏ tới nút `ModifierInvocation` (11.986), tức nút `v_modifier` trong đồ thị của tác giả [NTC-04]; L1 của nhóm gán nhãn cho câu lệnh có lời gọi ra ngoài. Hai đơn vị nhãn khác nhau nên không so được số nhãn trực tiếp.
- Số câu lệnh nhãn 1 của nhóm trong mỗi hàm khớp: 1: 4.145, 2: 1.567, 3: 580, ≥4: 784.

| Dạng | Số câu lệnh |
| --- | --- |
| S0 | 5.022 |
| S1 | 32 |
| S2 | 0 |
| S3 | 8.256 |

| Nhãn của tác giả | S0 | S1 | S2 |
| --- | --- | --- | --- |
| low-level call | 4.265 | 28 | 0 |
| transaction order dependency | 757 | 4 | 0 |

Kiểm tra phép đổi vị trí sang tệp biến thể: 5.054 câu lệnh có đoạn mã trùng từng byte, 0 lệch.

Trong các câu lệnh tác giả gán nhãn lời gọi, 99.4% cũng là câu lệnh nhãn 1 của nhóm (S0 / (S0 + S1)).

## 8. Ví dụ (tối đa 3 mỗi dạng)

- **F1:** `0x00372812abcB11c2EA291aeb7F612D9e0524b013/ERC721Creator.sol ERC721Creator.mintBase: no_external_call`; `0x00372812abcB11c2EA291aeb7F612D9e0524b013/ERC721Creator.sol ERC721Creator.mintBaseBatch: no_external_call`; `0x00372812abcB11c2EA291aeb7F612D9e0524b013/ERC721Creator.sol ERC721Creator.mintExtension: no_external_call`
- **F2:** `0x065E51B8786d8031645E8871Aac0E1386F50EA38/ProtocolFeesCollector.sol ProtocolFeesCollector.withdrawCollectedFees: no_lock_check`; `0x08f3a0637851aa1b0e0750aa3d46e0e356f349ac/ConvexStrategy.sol ConvexStrategy.collectRewardToken: assembly_lock`; `0x0F3e0c4218b7b0108a3643cFe9D3ec0d4F57c54e/LiquidityBootstrappingPool.sol LiquidityBootstrappingPool.setSwapEnabled: no_lock_check`
- **F3:** `0x051a8C09Fc088008aEeF4b0722FB300F8D41A3fb/SyntheticToken.sol SyntheticToken.`; `0x051a8C09Fc088008aEeF4b0722FB300F8D41A3fb/LongShortPairCreator.sol LongShortPairCreator.`; `0x0548BA0cF38F8e5600b18C4153a89e0E05239647/SyntheticToken.sol SyntheticToken.`
- **F4:** `0x0c64f31de90463f947f78a623e75414d0c4ac3f1/BoomstarterPresale.sol BoomstarterPresale.buy: D-02 unsupported_version`; `0x65897aDCBa42dcCA5DD162c647b1cC3E31238490/KyberNetwork.sol KyberNetwork.tradeWithHint: D-02 unsupported_version`; `0x96B610046D63638d970E6243151311d8827D69a5/ExpectedRate.sol KyberNetwork.tradeWithHint: D-02 unsupported_version`
- **G1:** `0x001Ba0474ff8796a007AfBA716237FC5D2e8299e/AFireBurns.sol AFireBurns.withdraw`; `0x005E6b6776108f4c9e9C5C1259B9554036f8d55E/ProjectGPT.sol ProjectGPT.whiteListMint`; `0x005E6b6776108f4c9e9C5C1259B9554036f8d55E/ProjectGPT.sol ProjectGPT.withdraw`
- **G2:** `0x7F58bb8311DB968AB110889F2Dfa04ab7E8E831B/Replica.sol Replica.process`; `0xDFBF1C5951C26b5f5ec850673ABB4806a4DF9E57/HodlDex.sol HOracle.increaseTxnCount`; `0xFC4060e4Fd5979f848b8EDc8505d2f89D83b9E04/Replica.sol Replica.process`
- **G3:** `0x0209B161D99E121C026697F6C7558905a9bD7089/MessageProxyForMainnet.sol MessageProxyForMainnet.postIncomingMessages`; `0x06FE670E7647A67F95f09EbC292a833d66ebb681/MessageProxyForMainnet.sol MessageProxyForMainnet.postIncomingMessages`; `0x0c4b79205f6cc20c0e0201b61b99e77f3ce3b67a/CallProxy.sol CallProxy.call`
- **G4:** `0x00f8328cd8968e5f13cb3fb9a88bd63df76876ab/SimpleStaking.sol SimpleStaking.stake`; `0x00f8328cd8968e5f13cb3fb9a88bd63df76876ab/SimpleStaking.sol SimpleStaking.withdrawStake`; `0x00f8328cd8968e5f13cb3fb9a88bd63df76876ab/SimpleStaking.sol SimpleStaking.withdrawRewards`
- **S1:** `0x044a4C29dcAD5FE3DA932155F949FC0564F8fCae/SmartWalletVault.sol SmartWalletVault.vaultDeposit: transaction order dependency ERC20Wrapper.approve tại 43195:60:0`; `0x044a4C29dcAD5FE3DA932155F949FC0564F8fCae/SmartWalletVault.sol SmartWalletVault.vaultDeposit: transaction order dependency ERC20Wrapper.approve tại 43264:66:0`; `0x07df2ad9878F8797B4055230bbAE5C808b8259b3/Exec.sol Exec.pTokenWrap: low-level call Utils.safeTransferFrom tại 12281:65:7`
- **S3:** `0x0000000000cEAe464ae8a73EDDc0B482383490e7/DFStrategyV1.sol DFStrategyV1.claimAndStake: 1 câu lệnh`; `0x0063fCe4D9ebb2e90Cb85cD2755ee7c34E897024/yVaren.sol yVaren.executeProposal: 1 câu lệnh`; `0x006dFA6D6aA7Ebd0C8c706bF433a80C70D703A06/Vesting.sol Vesting.claim: 2 câu lệnh`

## 9. Giới hạn của phép so

- Tác giả gán `nonReentrant` theo tên modifier; nhóm nhận khóa theo hành vi (P-02 mục 3), nên hai bên không cùng định nghĩa SBP (G2, G3, F2).
- Nhãn của tác giả là nhãn SBP (cơ chế bảo vệ có mặt), không phải nhãn lỗ hổng. L1 của nhóm là nhãn trên hàm đã gỡ khóa. So ở tầng câu lệnh chỉ cho biết hai bên có chỉ vào cùng câu lệnh rủi ro hay không.
- Chỉ so được các thư mục tác giả biên dịch xong (có `total_sbp.json`); thư mục chỉ có `compile.json` nằm ngoài phép so (G1).
- Tác giả chỉ gán nhãn các tệp trong đơn vị biên dịch của tệp chính; nhóm biên dịch mọi tệp `.sol` (D-02), nên nhóm có thể thấy hàm mà tác giả không xét (G4, "tệp ngoài đơn vị biên dịch").
- Không biết tác giả lọc trùng thế nào; số trên là trước lọc trùng (D-06 chưa làm).

