# Kiểm tra tay kết quả nhận diện SBP (D-03)

Mẫu sinh bằng `python -m sbpvd.data.sbp_detect audit --seed 0` từ `data/sbp_hits.jsonl`, phân tầng theo dạng (hàm được nhận) và theo lý do (hàm bị từ chối), mỗi nội dung tệp lấy tối đa một hàm cho mỗi loại SBP. Cột "Đúng?" và "Ghi chú" điền tay sau khi đọc mã nguồn theo đặc tả P-02 mục 3, 4.

## 1. Hàm được nhận

| # | Nguồn | Tệp | Hàm | Loại | Tên | Kết luận của D-03 | Dòng | Đúng? | Ghi chú |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | sbp_dataset | `0x4df1e2b94e4bc83e873e8f969cd4a4ee55bd1144/MiniWomen.sol` | `MiniWomen.withdraw` | R1a | `nonReentrant` | `flag` | 1790 | Đúng | Mẫu OZ chuẩn: CHECK, SET trước `_`, RESET sau |
| 2 | sbp_dataset | `0x4db2f986ca49d3938b472a3bf1aeba6168e61f7a/LarvaFrens.sol` | `LarvaFrens.mint` | R1a | `nonReentrant` | `flag` | 1444 | Đúng | Mẫu OZ chuẩn: CHECK, SET trước `_`, RESET sau |
| 3 | sbp_dataset | `0x0f7f90a5274ec882597be323f43347bf73e09bce/Jidori.sol` | `Jidori.withdraw` | R1a | `nonReentrant` | `flag` | 1623 | Đúng | Mẫu OZ chuẩn: CHECK, SET trước `_`, RESET sau |
| 4 | sbp_dataset | `0x8e4b1e38c082c7ceb638c084c102352421fe607f/fSHIB.sol` | `fSHIB._pullUnderlying` | R1a | `nonReentrant` | `flag` | 786 | Đúng | Mẫu OZ chuẩn: CHECK, SET trước `_`, RESET sau |
| 5 | sbp_dataset | `0xD8969609d81d4D72dc0a4cF533178Bf72788d9F3/SingleAssetVault.sol` | `SingleAssetVault.deposit` | R1a | `nonReentrant` | `flag` | 127 | Đúng | Mẫu OZ chuẩn: CHECK, SET trước `_`, RESET sau |
| 6 | sbp_dataset | `0x675CDdAc819D41C37331644047508822D764aBed/KomorebiNoSekai.sol` | `KomorebiNoSekai.withdrawMoney` | R1a | `nonReentrant` | `flag` | 187 | Đúng | Mẫu OZ chuẩn: CHECK, SET trước `_`, RESET sau |
| 7 | sbp_dataset | `0x0FB5fE3DacD91594F62e43A5c4fc4057F3e5E858/KeyPass.sol` | `KeyPass.claim` | R1a | `nonReentrant` | `flag` | 87 | Đúng | Mẫu OZ chuẩn: CHECK, SET trước `_`, RESET sau |
| 8 | sbp_dataset | `0x7a4058f9eae13ce1acb1975cadbba9f78b0b2b6f/RedX.sol` | `RedX.withdraw` | R1a | `nonReentrant` | `flag` | 1483 | Đúng | Mẫu OZ chuẩn: CHECK, SET trước `_`, RESET sau |
| 9 | smartbugs_wild | `0x5790f7a45b365579a9de0ef90c0d78e10280a426.sol` | `Crowdsale.buyTokens` | R1a | `nonReentrant` | `counter` | 369 | Đúng | Bộ đếm OZ 2.x, so sánh sau `_` |
| 10 | smartbugs_wild | `0x5493d008938d141156f65db90e907d3dfc61c36c.sol` | `Margin.openPosition` | R1a | `nonReentrant` | `counter` | 6205 | Đúng | Bộ đếm biến thể dYdX (`x = v + 1; v = x`) |
| 11 | sbp_dataset | `0xceda8318522d348f1d1aca48b24629b8fbf09020/RebalancingSetIssuanceModule.sol` | `RebalancingSetIssuanceModule.issueRebalancingSet` | R1a | `nonReentrant` | `counter` | 2414 | Đúng | Bộ đếm OZ 2.x, so sánh sau `_` |
| 12 | smartbugs_wild | `0x62f18c451af964197341d3c86d27e98c41bb8fcc.sol` | `CToken.transfer` | R1a | `nonReentrant` | `counter` | 1108 | Đúng | Bộ đếm OZ 2.x, so sánh sau `_` |
| 13 | sbp_dataset | `0xd4c7b015be4a70647cd6474dea4348b1249bd13c/LidToken.sol` | `LidCertifiedPresale.sendToUniswap` | R1a | `nonReentrant` | `counter` | 1883 | Đúng | Bộ đếm OZ 2.x, so sánh sau `_` |
| 14 | sbp_dataset | `0xae1887e035385d2f7d3ff057c6ee053842f30af6/yUSDC.sol` | `yUSDC.deposit` | R1a | `nonReentrant` | `counter` | 490 | Đúng | Bộ đếm OZ 2.x, so sánh sau `_` |
| 15 | smartbugs_wild | `0x18bead88a1ae0838a298f9404ea398b7346dfb07.sol` | `Crowdsale.buyTokens` | R1a | `nonReentrant` | `counter` | 369 | Đúng | Bộ đếm OZ 2.x, so sánh sau `_` |
| 16 | sbp_dataset | `0x813c74e97e891a6eb466551a1be2a344a214988b/yTUSD.sol` | `yTUSD.deposit` | R1a | `nonReentrant` | `counter` | 509 | Đúng | Bộ đếm OZ 2.x, so sánh sau `_` |
| 17 | sbp_dataset | `0xb0A395D8F3ae483d757EC1c83eFFc61DF96eCfa4/StructuredNoteFinancialProductLibrary.sol` | `StructuredNoteFinancialProductLibrary.setFinancialProductStrike` | R1a | `nonReentrant` | `flag-via-helpers` | 30 | Đúng | Qua hàm trợ giúp, khóa thật |
| 18 | sbp_dataset | `0xb0A395D8F3ae483d757EC1c83eFFc61DF96eCfa4/CoveredCallFinancialProductLibrary.sol` | `CoveredCallFinancialProductLibrary.setFinancialProductStrike` | R1a | `nonReentrant` | `flag-via-helpers` | 32 | Đúng | Qua hàm trợ giúp, khóa thật |
| 19 | sbp_dataset | `0x062138265bC254cd93362Ca956237469b9Da0d5C/AddressWhitelist.sol` | `AddressWhitelist.addToWhitelist` | R1a | `nonReentrant` | `flag-via-helpers` | 23 | Đúng | Qua hàm trợ giúp, khóa thật |
| 20 | sbp_dataset | `0x062138265bC254cd93362Ca956237469b9Da0d5C/Liquidatable.sol` | `Liquidatable.createLiquidation` | R1a | `nonReentrant` | `flag-via-helpers` | 231 | Đúng | Qua hàm trợ giúp, khóa thật |
| 21 | sbp_dataset | `0x06b356e7979864843c6A12297d20E2ff1b978F35/RetroFuturism.sol` | `RetroFuturism.withdraw` | R1a | `nonReentrant` | `flag-via-helpers` | 125 | Đúng | Qua hàm trợ giúp, khóa thật |
| 22 | sbp_dataset | `0x062138265bC254cd93362Ca956237469b9Da0d5C/FeePayer.sol` | `FeePayer.payRegularFees` | R1a | `nonReentrant` | `flag-via-helpers` | 103 | Đúng | Qua hàm trợ giúp, khóa thật |
| 23 | sbp_dataset | `0x5de20fbFF7E77961FE25B488d2a1A01bDC669C59/justchill.sol` | `justchill.withdraw` | R1a | `nonReentrant` | `flag-via-helpers` | 170 | Đúng | Qua hàm trợ giúp, khóa thật |
| 24 | sbp_dataset | `0xFC4060e4Fd5979f848b8EDc8505d2f89D83b9E04/Replica.sol` | `Replica.process` | R1b | `entered` | `flag` | 176 | Đúng | Khóa viết thẳng trong thân hàm, nhả ở câu cuối |
| 25 | smartbugs_wild | `0x94cd3981edba9306e60704b75aa6e4adf07384a6.sol` | `EscrowGoods.safeSend` | R1b | `atomicLock` | `flag` | 157 | Đúng | Khóa viết thẳng trong thân hàm, nhả ở câu cuối |
| 26 | smartbugs_wild | `0xf001f2be101bca44997a3d3fcd6327dc3d8bd45c.sol` | `ShareManager.etherPayout` | R1b | `processingPayout` | `flag` | 339 | Đúng | Khóa viết thẳng trong thân hàm, nhả ở câu cuối |
| 27 | smartbugs_wild | `0x7615882d2c0dba1913623c5a4c50fc345723d013.sol` | `Lottery.buyTickets` | R1b | `entry` | `flag` | 59 | Đúng | Khóa viết thẳng trong thân hàm, nhả ở câu cuối |
| 28 | smartbugs_wild | `0xda25e5b939643a51375eee932aed11b92a9bc003.sol` | `BytecodeExecutor.executeCall` | R1b | `underExecution` | `flag` | 588 | Đúng | Khóa viết thẳng trong thân hàm, nhả ở câu cuối |
| 29 | smartbugs_wild | `0x45250f268a3ef4adafc9275073d7fa126fb75101.sol` | `safeSend.doSafeSendWData` | R1b | `txMutex3847834` | `flag` | 55 | Đúng | Khóa viết thẳng trong thân hàm, nhả ở câu cuối |
| 30 | smartbugs_wild | `0x461f3a721b9cb587c061ee1e6cc2b6345e20fc6c.sol` | `PayeeShare.etherPayout` | R1b | `processingPayout` | `flag` | 209 | Đúng | Khóa viết thẳng trong thân hàm, nhả ở câu cuối |

## 2. Hàm có tên giống khóa nhưng bị từ chối

| # | Nguồn | Tệp | Hàm | Loại | Tên | Kết luận của D-03 | Dòng | Đúng? | Ghi chú |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | smartbugs_wild | `0xe1e91a68dc8f0b888c462cc3f055e4d4f582552f.sol` | `lockEtherPay.lock` | R1b | `isLocked` | `lock_not_released` | 88 | Đúng | Khóa một chiều (khóa token), không nhả |
| 2 | smartbugs_wild | `0xdfa39fb7b06b9415cf1700d1d7b82ff10a916db7.sol` | `lockEtherPay.lock` | R1b | `isLocked` | `lock_not_released` | 88 | Đúng | Khóa một chiều (khóa token), không nhả |
| 3 | smartbugs_wild | `0xeb88f7ea2e30ccefffa26dbe428daf0385cd5e59.sol` | `lockEtherPay.lock` | R1b | `isLocked` | `lock_not_released` | 88 | Đúng | Khóa một chiều (khóa token), không nhả |
| 4 | smartbugs_wild | `0xc58ceeb70d4afe683516598e3b51ce1b67e98339.sol` | `lockEtherPay.lock` | R1b | `isLocked` | `lock_not_released` | 88 | Đúng | Khóa một chiều (khóa token), không nhả |
| 5 | smartbugs_wild | `0xf0cad85c1eaf68ba57d5715558251943bf2bdb1e.sol` | `LoligoToken.transfer` | R1a | `onlyWhenUnlocked` | `no_lock_pattern` | 218 | Đúng | Chỉ kiểm tra cờ khóa chuyển nhượng, không phải khóa reentrancy |
| 6 | smartbugs_wild | `0x4c2b12b0b55bb905d1ab300864213270033d361c.sol` | `Lockable.lock` | R1a | `whenNotLocked` | `no_lock_pattern` | 110 | Đúng | Chỉ kiểm tra cờ khóa chuyển nhượng, không phải khóa reentrancy |
| 7 | smartbugs_wild | `0x24626fd95ad815bab2136d6f91ca10562161cda3.sol` | `ContractResolver.init_register_contract` | R1a | `if_not_locked` | `no_lock_pattern` | 105 | Đúng | Chỉ kiểm tra cờ khóa chuyển nhượng, không phải khóa reentrancy |
| 8 | smartbugs_wild | `0x81dd35fef7020b129f72885fd2c261fd352f8e43.sol` | `StandardToken.transfer` | R1a | `whenNotLocked` | `no_lock_pattern` | 180 | Đúng | Chỉ kiểm tra cờ khóa chuyển nhượng, không phải khóa reentrancy |
| 9 | sbp_dataset | `0x6a7cce446728b7d714bcd2ccb7e317ca8d1ad904/WomenKidsInu.sol` | `WomenKidsInu.swapAndLiquify` | R1a | `lockTheSwap` | `no_lock_check` | 1282 | Đúng | `lockTheSwap`: không có CHECK, đúng quy tắc P-02 |
| 10 | sbp_dataset | `0x0e056ff95f68848ad6d1bc6a8681bb70db884829/Zeirishi.sol` | `Zeirishi.swapBack` | R1a | `lockTheSwap` | `no_lock_check` | 745 | Đúng | `lockTheSwap`: không có CHECK, đúng quy tắc P-02 |
| 11 | sbp_dataset | `0x0c85F22aC11FF6E46e1aCDF42D5b3E9bF5d3C31a/AlexaNaturalLanguageGeneration.sol` | `AlexaNaturalLanguageGeneration.swapAndLiquify` | R1a | `lockTheSwap` | `no_lock_check` | 237 | Đúng | `lockTheSwap`: không có CHECK, đúng quy tắc P-02 |
| 12 | smartbugs_wild | `0x06d855f451160b892e8d1d1c7d8879705aab1fec.sol` | `OMITokenLock.revokeLockByIndex` | R1b | `tokenLocks[_beneficiary].locks[_lockIndex].revoked` | `lock_var_not_state` | 761 | Đúng | Cờ theo từng phần tử mapping, không phải khóa reentrancy |
| 13 | smartbugs_wild | `0x8dedde6ca2ccf16fae7fd8d310016b55e24d0115.sol` | `ExternalLocking4Reputation.claim` | R1b | `externalLockers[beneficiary]` | `lock_var_not_state` | 1314 | Đúng | Cờ theo từng phần tử mapping, không phải khóa reentrancy |
| 14 | smartbugs_wild | `0x54ad74edeab48e09ccc43ee324f2603071dad72b.sol` | `DTOPToken.lock` | R1b | `locks[_holder]` | `lock_var_not_state` | 224 | Đúng | Cờ theo từng phần tử mapping, không phải khóa reentrancy |
| 15 | smartbugs_wild | `0x2d2f3a24239c5c5e14693e9a8e3630a5000e4c04.sol` | `MOEToken.transfer` | R1a | `lock` | `placeholder_count` | 123 | Đúng | Modifier có `_` trong nhánh `if`, không phải khóa |
| 16 | smartbugs_wild | `0x4d81198dc71ffd13917da27d1a3f8599ac690535.sol` | `DSG_Dice.play` | R1a | `checkBlockNumber` | `placeholder_count` | 58 | Đúng | Modifier có `_` trong nhánh `if`, không phải khóa |
| 17 | sbp_dataset | `0x6D73823ea4aEEAAB4820548Ba9FE2d34859955D1/TheRedRabbit.sol` | `TheRedRabbit.Liquify` | R1a | `lockTheSwap` | `placeholder_count` | 644 | Đúng | Khóa swap dạng `if (!x) { x = true; _; x = false; }`, không revert; cùng nhóm `lockTheSwap` |
| 18 | sbp_dataset | `0x226de75867B2f785BA19600e2a7e6eFccD57157B/VaultCore.sol` | `OUSD._mint` | R1a | `nonReentrant` | `assembly_lock` | 1595 | Sai | Khóa thật viết bằng `sload`/`sstore`; bỏ sót do thiết kế (P-02 `assembly_lock`) |
| 19 | sbp_dataset | `0xA050eBE34Be464902F7E0F7F451f4B5253d57114/AaveStrategy.sol` | `AaveStrategy.deposit` | R1a | `nonReentrant` | `assembly_lock` | 1420 | Sai | Khóa thật viết bằng `sload`/`sstore`; bỏ sót do thiết kế (P-02 `assembly_lock`) |
| 20 | sbp_dataset | `0x4F424C6f066ae74784f3595A3A84923ad36d5471/AaveStrategy.sol` | `AaveStrategy.deposit` | R1a | `nonReentrant` | `assembly_lock` | 66 | Sai | Khóa thật viết bằng `sload`/`sstore`; bỏ sót do thiết kế (P-02 `assembly_lock`) |
| 21 | smartbugs_wild | `0x7430984e1d05d5f447c747123dd26845f6f17544.sol` | `ZethrBankroll.receiveDividends` | R1b | `reEntered` | `nested_lock` | 757 | Sai | Khóa thật lồng trong `if (!reEntered)`; bỏ sót do R1b chỉ xét câu lệnh cấp cao nhất |
| 22 | smartbugs_wild | `0x0c7b8eedd028f3730e7b0f3dc032e916302f09b4.sol` | `CafeMaker.fallback` | R1b | `locked` | `nested_lock` | 47 | Đúng | Gán biến trong nhánh `if`, không phải khóa |
| 23 | smartbugs_wild | `0xaf31604f0a88f7fcebc7d4cf4dd14653f4a6773c.sol` | `TokenSafe.unlock` | R1b | `unlockTimeLine` | `nested_lock` | 90 | Đúng | Gán biến trong nhánh `if`, không phải khóa |
| 24 | sbp_dataset | `0xafF8a663442Ac8F7428668B7D76fD0547575D337/Settlement.sol` | `Settlement.fill` | R1a | `nonReentrant` | `lock_var_not_state` | 68 | Sai | Khóa thật nằm trong storage kiểu diamond (biến cục bộ `storage`); bỏ sót do thiết kế |
| 25 | sbp_dataset | `0xA4913914C0011f1e557fE41D4fBAB5399538fa97/Settlement.sol` | `Settlement.fill` | R1a | `nonReentrant` | `lock_var_not_state` | 77 | Sai | Khóa thật nằm trong storage kiểu diamond (biến cục bộ `storage`); bỏ sót do thiết kế |
| 26 | sbp_dataset | `0xfEb1F3d244f689A0512533eA9030e02e122D7921/HopFacet.sol` | `HopFacet.startBridgeTokensViaHop` | R1a | `nonReentrant` | `lock_var_not_state` | 75 | Sai | Khóa thật nằm trong storage kiểu diamond (biến cục bộ `storage`); bỏ sót do thiết kế |
| 27 | smartbugs_wild | `0x988b3a538b618c7a603e1c11ab82cd16dbe28069.sol` | `KlerosLiquid.execute` | R1b | `lockInsolventTransfers` | `no_lock_check` | 1637 | Đúng | Cờ nghiệp vụ, không có CHECK |
| 28 | smartbugs_wild | `0x395df49c20e34a7ea995cbf546e54f66172992ea.sol` | `KlerosLiquid.execute` | R1b | `lockInsolventTransfers` | `no_lock_check` | 1826 | Đúng | Cờ nghiệp vụ, không có CHECK |
| 29 | sbp_dataset | `0x17272538B5CeA9Ca211B63874FF09400289eed3B/PrimeRewards.sol` | `PrimeRewards.deposit` | R1b | `onReceiveLocked` | `no_lock_check` | 443 | Đúng | Cờ chặn `onERC1155Received`, không có CHECK trong hàm |
| 30 | smartbugs_wild | `0x62190802001819f42cb2eda7017d3c617af431c1.sol` | `INTIME.depositVault` | R1b | `keyLocked` | `reset_not_last` | 189 | Đúng | Khóa nhả trước lời gọi `deposit()`, không bao phần đuôi; đúng quy tắc `reset_not_last` |

## 3. Tỷ lệ chính xác

| Nhóm | Đúng | Tỷ lệ |
| --- | --- | --- |
| Hàm được nhận (độ chính xác của nhãn SBP) | 30/30 | 100% |
| Hàm có tên giống khóa bị từ chối (từ chối đúng) | 23/30 | 76.7% |

7 ca từ chối sai đều là khóa thật nằm ngoài quy tắc P-02 (3 khóa bằng assembly, 3 khóa trong storage kiểu diamond, 1 khóa lồng trong `if`). Lần đọc tay đầu (trước khi sửa) còn phát hiện 2 ca `delete __reMutex` bị từ chối nhầm; đã sửa (RESET nhận `delete v`) và chạy lại toàn bộ trước khi lấy mẫu này.
