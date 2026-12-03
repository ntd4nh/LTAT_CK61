# Đối chiếu CFG của nhóm với CFG của Slither (G-03)

Sinh tự động bằng `python -m sbpvd.graph.cfg_crosscheck` (cần `pip install -e ".[eval]"`). Slither 0.11.6. Cách so ghi ở đầu tệp `src/sbpvd/graph/cfg_crosscheck.py`: ánh xạ nút Slither về nút câu lệnh của nhóm qua `src`, nối xuyên nút ảo của Slither, so cạnh **không xét loại cạnh**.

Mục đích là phát hiện sai khác, không yêu cầu trùng khớp (kế hoạch, việc G-03).

## 1. Tổng hợp

| Chỉ số | Giá trị |
| --- | ---: |
| Hàm trong mẫu | 95 |
| Cạnh của nhóm (không xét loại) | 515 |
| Cạnh của Slither sau ánh xạ | 513 |
| Cạnh trùng | 494 |
| Hàm trùng hoàn toàn | 82 |
| Cạnh khác nhau | 40 |
| Cạnh khác nhau chưa giải thích | 0 |

## 2. Khác biệt theo nhóm nguyên nhân

| Nhóm | Số cạnh | Giải thích |
| --- | ---: | --- |
| `no-slither-node` | 19 | Nút này của nhóm không có nút Slither tương ứng (ví dụ phần đầu `for(;;)` không có phần nào): Slither nối thẳng qua nó, nhóm giữ nút theo đặc tả mục 2.1. |
| `continue` | 12 | Slither nối `continue` trong `while`/`do-while` tới câu lệnh cuối của thân vòng lặp (nên câu lệnh đó vẫn chạy sau `continue`); theo ngữ nghĩa Solidity, `continue` bỏ phần còn lại của thân và kiểm tra lại điều kiện, như đặc tả mục 3.1 (cạnh `continue` về phần đầu). Với `for`, Slither nối tới phần cập nhật, trùng với nhóm. |
| `revert` | 8 | Slither không coi `revert(...)`/`revert Lỗi(...)` là lệnh kết thúc hàm nên nối tiếp sang câu lệnh sau; đặc tả P-03 mục 3.1 cho một cạnh `revert` tới EXIT (giống `throw`, mà Slither cũng cho kết thúc). |
| `try-skip` | 1 | Slither thêm cạnh từ `try` thẳng tới câu lệnh sau `try/catch`; đặc tả mục 3.2 chỉ cho cạnh vào khối thành công (`true`) và từng `catch` (`false`), khối rỗng mới đi thẳng tới nút kế. |

**Nút Slither không ánh xạ được** (coi như nút ảo, nối xuyên qua): `CATCH` trong thân hàm × 7, `EXPRESSION` ngoài thân hàm × 30, `RETURN` ngoài thân hàm × 1. Nút ngoài thân hàm là lời gọi modifier hay hàm dựng của lớp cha ở đầu hàm (đặc tả mục 1 không đưa modifier vào đồ thị) và nút `RETURN` ngầm của biến trả về có tên; nút `CATCH` là cả mệnh đề `catch`/`returns`, không thuộc riêng nút nào của nhóm (thân của nó là các nút riêng).

## 3. Chi tiết từng hàm có khác biệt

Cạnh ghi theo id nút của nhóm (0 = ENTRY; id lớn nhất = EXIT). "Chỉ nhóm" là cạnh nhóm có mà Slither không có, và ngược lại.

| Hàm | Chỉ nhóm | Chỉ Slither | Nhóm nguyên nhân |
| --- | --- | --- | --- |
| g03_while_break_continue@0.4.26 G03.loop | 5→2 | 5→8 | continue |
| g03_while_break_continue@0.8.34 G03.loop | 5→2 | 5→8 | continue |
| g04_do_while@0.4.26 G04.run | 4→6 | 4→5 | continue |
| g04_do_while@0.8.34 G04.run | 4→6 | 4→5 | continue |
| g05_for_loops@0.4.26 G05.sum | 3→8, 4→8, 6→8, 8→9 | 3→9, 4→9, 6→9 | no-slither-node |
| g05_for_loops@0.8.34 G05.sum | 3→8, 4→8, 6→8, 8→9 | 3→9, 4→9, 6→9 | no-slither-node |
| g07_revert_v08@0.8.34 G07.store | 3→7, 5→7 | 3→4, 5→6 | revert |
| g09_try_catch@0.8.34 G09.update | — | 1→5 | try-skip |
| g13_nested_loops@0.4.26 G13.scan | 8→3 | 8→11 | continue |
| g13_nested_loops@0.8.34 G13.scan | 8→3 | 8→11 | continue |
| s08_cfg_cases@0.8.34 S08.tryCases | 5→7 | 5→6 | revert |
| s08_cfg_cases@0.8.34 S08.spin | 1→2, 2→3, 3→2 | 1→3, 3→3 | no-slither-node |
| f08_r1b_if_revert_lock@0.8.34 FlashLender.flashLoan | 2→9 | 2→3 | revert |

## 4. Hàm trùng hoàn toàn

g01_seq_basic@0.4.26 G01.add, g01_seq_basic@0.8.34 G01.add, g02_if_else@0.4.26 G02.classify, g02_if_else@0.8.34 G02.classify, g06_return_mid@0.4.26 G06.pick, g06_return_mid@0.8.34 G06.pick, g08_v04_legacy@0.4.26 G08.pay, g10_assembly_unchecked@0.8.34 G10.bump, g11_multiline_unicode@0.4.26 G11.move, g11_multiline_unicode@0.8.34 G11.move, g12_crlf@0.4.26 G12.set, g12_crlf@0.8.34 G12.set, g14_calls_and_state@0.8.34 G14.settle, g15_function_kinds@0.8.34 G15.constructor, g15_function_kinds@0.8.34 G15.receive, g15_function_kinds@0.8.34 G15.fallback, g15_function_kinds@0.8.34 G15.reset, g16_empty_blocks@0.4.26 G16.choose, g16_empty_blocks@0.8.34 G16.choose, s08_cfg_cases@0.8.34 S08.nested, s08_cfg_cases@0.8.34 S08.loops, f01_r1a_oz_status@0.8.34 Vault.constructor, f01_r1a_oz_status@0.8.34 Vault.deposit, f01_r1a_oz_status@0.8.34 Vault.withdraw, f02_r1a_bool_custom_name@0.8.34 RewardPool.constructor, f02_r1a_bool_custom_name@0.8.34 RewardPool.claim, f02_r1a_bool_custom_name@0.8.34 RewardPool.poke, f03_r1a_name_without_lock@0.8.34 FakeGuard.constructor, f03_r1a_name_without_lock@0.8.34 FakeGuard.payout, f03_r1a_name_without_lock@0.8.34 FakeGuard.claimOnce, f04_r1a_helper_functions@0.8.34 Swapper.constructor, f04_r1a_helper_functions@0.8.34 Swapper._nonReentrantBefore, f04_r1a_helper_functions@0.8.34 Swapper._nonReentrantAfter, f04_r1a_helper_functions@0.8.34 Swapper.swap, f05_r1a_counter_guard@0.8.34 ShareVault.constructor, f05_r1a_counter_guard@0.8.34 ShareVault.previewRedeem, f05_r1a_counter_guard@0.8.34 ShareVault.redeem, f06_r1a_inherited_guard@0.8.34 Bank.constructor, f06_r1a_inherited_guard@0.8.34 Bank.withdrawTo, f06_r1a_inherited_guard@0.8.34 Bank.sweep, f06_r1a_inherited_guard@0.8.34 Bank.totalHeld, f07_r1b_inline_lock@0.8.34 Pool.constructor, f07_r1b_inline_lock@0.8.34 Pool.join, f07_r1b_inline_lock@0.8.34 Pool.exit, f08_r1b_if_revert_lock@0.8.34 FlashLender.constructor, f08_r1b_if_revert_lock@0.8.34 FlashLender.batchPay, f09_edge_call_in_if_condition@0.8.34 Releaser.constructor, f09_edge_call_in_if_condition@0.8.34 Releaser.release, f09_edge_call_in_if_condition@0.8.34 Releaser.drain, f10_edge_call_in_require_return@0.8.34 Relay.constructor, f10_edge_call_in_require_return@0.8.34 Relay.pull, f10_edge_call_in_require_return@0.8.34 Relay.push, f11_edge_multiline_unicode@0.8.34 Distributor.constructor, f11_edge_multiline_unicode@0.8.34 Distributor.distribute, f12_neutral_no_sbp@0.8.34 Escrow.constructor, f12_neutral_no_sbp@0.8.34 Escrow.credit, f12_neutral_no_sbp@0.8.34 Escrow.release, f13_edge_excluded_cases@0.8.34 Edge.constructor, f13_edge_excluded_cases@0.8.34 Edge.setFee, f13_edge_excluded_cases@0.8.34 Edge._pay, f13_edge_excluded_cases@0.8.34 Edge.claim, f13_edge_excluded_cases@0.8.34 Edge.touch, f13_edge_excluded_cases@0.8.34 Edge.refresh, f13_edge_excluded_cases@0.8.34 Edge.guardedTwice, f14_edge_loop_multi_calls@0.8.34 Airdropper.constructor, f14_edge_loop_multi_calls@0.8.34 Airdropper.airdrop, f15_v06_eth_calls@0.8.34 EtherBank.receive, f15_v06_eth_calls@0.8.34 EtherBank.withdrawCall, f15_v06_eth_calls@0.8.34 EtherBank.withdrawTransfer, f15_v06_eth_calls@0.8.34 EtherBank.withdrawSend, f15_v06_eth_calls@0.8.34 EtherBank.execute, f15_v06_eth_calls@0.8.34 EtherBank.delegate, f16_v06_wrappers_try@0.8.34 Address.sendValue, f16_v06_wrappers_try@0.8.34 SafeERC20.safeTransfer, f16_v06_wrappers_try@0.8.34 Treasury.constructor, f16_v06_wrappers_try@0.8.34 Treasury.payEth, f16_v06_wrappers_try@0.8.34 Treasury.payToken, f16_v06_wrappers_try@0.8.34 Treasury.tryPay, f17_v04_legacy_calls@0.4.26 LegacyBank.deposit, f17_v04_legacy_calls@0.4.26 LegacyBank.withdrawAll, f17_v04_legacy_calls@0.4.26 LegacyBank.withdrawSend, f17_v04_legacy_calls@0.4.26 LegacyBank.withdrawTransfer
