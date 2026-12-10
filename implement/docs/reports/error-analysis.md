# Phân tích cảnh báo nhầm và bỏ sót (E-05)

Sinh bằng `python -m sbpvd.eval.error_analysis report`. Không sửa tay. Giao thức: `docs/specs/error-analysis-protocol.md`.

**Người phân loại:** AI (Claude Opus 5.5).
Người phân loại là tác tử AI, không phải chuyên gia: bảng dưới là đánh giá của một mô hình ngôn ngữ theo giao thức viết trước khi có kết quả.

## 1. Mẫu

Lấy trên test của `data-v1`, với run final trong registry: tối đa 30 FP (dự đoán 1, nhãn 0) và 30 FN (dự đoán 0, nhãn 1) mỗi phương pháp, ngẫu nhiên có seed sau khi sắp theo câu lệnh.

| Phương pháp | Run | FP | FN |
| --- | --- | ---: | ---: |
| SS-GNN | `tune-ssgnn-16-75f279ea` | 30 | 30 |
| B0b | `b0b-data-v1` | 30 | 30 |

## 2. Nguyên nhân

| Nguyên nhân | SS-GNN FP | SS-GNN FN | B0b FP | B0b FN | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: |
| Lỗi ánh xạ (`loi_anh_xa`) | 0 (0,0%) | 0 (0,0%) | 0 (0,0%) | 0 (0,0%) | 0 (0,0%) |
| Nhiễu nhãn (`nhieu_nhan`) | 2 (6,7%) | 5 (16,7%) | 2 (6,7%) | 8 (26,7%) | 17 (14,2%) |
| Cấu trúc không hỗ trợ (`cau_truc`) | 0 (0,0%) | 0 (0,0%) | 0 (0,0%) | 0 (0,0%) | 0 (0,0%) |
| Thiếu ngữ cảnh ngoài hàm (`thieu_ngu_canh`) | 25 (83,3%) | 24 (80,0%) | 11 (36,7%) | 22 (73,3%) | 82 (68,3%) |
| Lỗi mô hình (`loi_mo_hinh`) | 3 (10,0%) | 1 (3,3%) | 17 (56,7%) | 0 (0,0%) | 21 (17,5%) |

Mục đánh dấu không chắc: 14/120.

## 3. Nguyên nhân theo loại lời gọi

| `call_kind` | Số mẫu | `loi_anh_xa` | `nhieu_nhan` | `cau_truc` | `thieu_ngu_canh` | `loi_mo_hinh` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `(không có)` | 1 | 0 | 0 | 0 | 1 | 0 |
| `delegatecall` | 1 | 0 | 0 | 0 | 1 | 0 |
| `external-call` | 68 | 0 | 16 | 0 | 46 | 6 |
| `low-level-call` | 1 | 0 | 0 | 0 | 1 | 0 |
| `low-level-call-value` | 2 | 0 | 0 | 0 | 1 | 1 |
| `send` | 2 | 0 | 0 | 0 | 0 | 2 |
| `transfer` | 18 | 0 | 0 | 0 | 6 | 12 |
| `wrapper` | 27 | 0 | 1 | 0 | 26 | 0 |

## 4. Đối chiếu với kiểm tra nhãn (D-07)

8 mẫu nằm trong 150 câu lệnh đã kiểm tra tay ở D-07 (`docs/reports/label-audit.md`).

| Mục | Nhóm | Mã D-07 | Nhãn tay | Nguyên nhân |
| --- | --- | --- | --- | --- |
| E014 | SS-GNN FP | `dung` | 0 | `thieu_ngu_canh` |
| E033 | SS-GNN FN | `khong_khai_thac` | 0 | `thieu_ngu_canh` |
| E038 | SS-GNN FN | `khong_lien_quan` | 0 | `nhieu_nhan` |
| E039 | SS-GNN FN | `khong_khai_thac` | 0 | `thieu_ngu_canh` |
| E041 | SS-GNN FN | `khong_khai_thac` | 0 | `thieu_ngu_canh` |
| E052 | SS-GNN FN | `khong_khai_thac` | 0 | `thieu_ngu_canh` |
| E055 | SS-GNN FN | `khong_khai_thac` | 0 | `thieu_ngu_canh` |
| E119 | B0b FN | `khong_khai_thac` | 0 | `thieu_ngu_canh` |

## 5. Chỉ số trên tập con đã kiểm tra tay (E5-audit)

Tập con là 150 câu lệnh test đã kiểm tra tay ở D-07 (75 nhãn 1, 75 nhãn 0 có lời gọi ra ngoài). Tập này phân tầng, không đại diện cho cả tập test, nên chỉ dùng để so cùng một dự đoán với hai loại nhãn: nhãn tự động và nhãn tay. Mục `loi_anh_xa` của D-07 không có nhãn tay và bị loại.

| Phương pháp | Seed | Run | Số câu lệnh | F1 (nhãn tự động) | P (nhãn tay) | R (nhãn tay) | F1 (nhãn tay) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| SS-GNN | 0 | `tune-ssgnn-16-75f279ea` | 150 | 0,557 | 0,050 | 0,500 | 0,091 |
| SS-GNN | 1 | `main-ssgnn-s1-5bb645af` | 150 | 0,709 | 0,038 | 0,500 | 0,071 |
| SS-GNN | 2 | `main-ssgnn-s2-dcf884cd` | 150 | 0,607 | 0,043 | 0,500 | 0,078 |
| B2 | 0 | `tune-b2-22-c0d5c451` | 150 | 0,746 | 0,039 | 0,500 | 0,073 |
| B2 | 1 | `main-b2-s1-5c195957` | 150 | 0,698 | 0,037 | 0,500 | 0,069 |
| B2 | 2 | `main-b2-s2-69b354c2` | 150 | 0,632 | 0,048 | 0,500 | 0,087 |
| B3 | 0 | `tune-b3-04-26a0cd62` | 150 | 0,655 | 0,045 | 0,500 | 0,083 |
| B3 | 1 | `main-b3-s1-87b61acb` | 150 | 0,596 | 0,051 | 0,500 | 0,093 |
| B3 | 2 | `main-b3-s2-6600f745` | 150 | 0,609 | 0,050 | 0,500 | 0,091 |
| B0a | - | `b0a-data-v1` | 150 | 0,667 | 0,027 | 1,000 | 0,052 |
| B0b | - | `b0b-data-v1` | 150 | 0,242 | 0,125 | 0,750 | 0,214 |
| B1 (Slither) | - | `slither-test` | 150 | 0,191 | 0,158 | 0,750 | 0,261 |

Trung bình ± độ lệch chuẩn theo seed:

| Phương pháp | Số seed | F1 (nhãn tự động) | F1 (nhãn tay) |
| --- | ---: | ---: | ---: |
| SS-GNN | 3 | 0,624 ± 0,078 | 0,080 ± 0,010 |
| B2 | 3 | 0,692 ± 0,057 | 0,076 ± 0,009 |
| B3 | 3 | 0,620 ± 0,031 | 0,089 ± 0,005 |

## 6. Ca minh họa

### E030 · SS-GNN FP · Thiếu ngữ cảnh ngoài hàm

- `GuessBaseBiz.depositAgent`, dòng 452, `call_kind` external-call, nhãn tự động 0, điểm 0,978 (ngưỡng 0,974)
- Căn cứ: Lời gọi ở dòng 452 kéo token MOS, địa chỉ ghi cứng trong mã (dòng 131, 164), từ chính người gọi, trong hàm chỉ operator do chủ chỉ định gọi được (modifier ở dòng 438, định nghĩa ở dòng 28–31), nên dù cộng tổng cược sau lời gọi (dòng 457–459) vẫn không có đường gọi lại gây hại, nhãn 0 hợp lý. Các điều quyết định này nằm ở modifier và khai báo ngoài thân hàm, còn mô hình chỉ thấy mẫu gọi ra ngoài rồi ghi trạng thái.

```solidity
    MOS.transferFrom(msg.sender, address(this), totalBean);
```

### E055 · SS-GNN FN · Thiếu ngữ cảnh ngoài hàm

- `RefundableTokenOffering.projectOwnerContribution`, dòng 321, `call_kind` external-call, nhãn tự động 1, điểm 0,868 (ngưỡng 0,974)
- Căn cứ: D-07 chấm khong_khai_thac: thân hàm chỉ tra bộ điều khiển dự án của hệ thống rồi chuyển tiếp ETH của người gọi ở dòng 320–321, không trạng thái nào của hợp đồng này được dùng sau lời gọi. Khóa phòng xa nằm ở modifier đã gỡ (dòng 317 trống), còn `addCoveredProject` (dòng 283–301) chuyển tiếp ETH theo cùng dạng mà không có dấu vết khóa, nên mô hình không thể phân biệt từ thân hàm.

```solidity
function projectOwnerContribution(uint256 pid)
        external
        payable

        onlyOpen(pid)
    {
        ProjectController project = _projectControllerOfProject(pid);
        project.newOwnerContribution.value(msg.value)(pid, msg.sender);
    }
```

### E065 · B0b FP · Lỗi mô hình

- `Tiles.claimWinnings`, dòng 152, `call_kind` send, nhãn tự động 0, điểm 1,000 (ngưỡng 0,500)
- Căn cứ: Lời gọi ở dòng 152 là `send` chỉ chuyển 2300 gas nên việc xóa `pendingWithdrawals` sau đó ở dòng 154 không mở đường reentrancy, dù trông đúng mẫu rút tiền trước khi xóa số dư. Luật B0b bỏ qua loại lời gọi dù dấu hiệu này nằm ngay trong thân hàm.

```solidity
function claimWinnings() {
        if (pendingWithdrawals[msg.sender] != 0) {
            if (msg.sender.send(pendingWithdrawals[msg.sender])) {
                WinningsClaimed(msg.sender, pendingWithdrawals[msg.sender]);
                pendingWithdrawals[msg.sender] = 0;
            } else {
                FailedToClaim(msg.sender, pendingWithdrawals[msg.sender]);
            }
        }
    }
```

### E120 · B0b FN · Thiếu ngữ cảnh ngoài hàm

- `ChannelManager.hubContractWithdraw`, dòng 363, `call_kind` transfer, nhãn tự động 1, điểm 0,000 (ngưỡng 0,500)
- Căn cứ: Lời gọi ở dòng 363 là `transfer` 2300 gas tới `hub`, địa chỉ đặt trong constructor (dòng 348), trong hàm chỉ hub gọi được, và sau đó chỉ còn chuyển token rồi emit, không ghi trạng thái. Nhãn 1 đến từ modifier khóa `noReentrancy` (dòng 340–345) đã bị gỡ khỏi hàm, thân hàm không cho thấy, nên đây là FN điển hình của khóa phòng xa.

```solidity
function hubContractWithdraw(uint256 weiAmount, uint256 tokenAmount) public onlyHub {
        require(
            getHubReserveWei() >= weiAmount,
            "hubContractWithdraw: Contract wei funds not sufficient to withdraw"
        );
        require(
            getHubReserveTokens() >= tokenAmount,
            "hubContractWithdraw: Contract token funds not sufficient to withdraw"
        );

        hub.transfer(weiAmount);
        require(
            approvedToken.transfer(hub, tokenAmount),
            "hubContractWithdraw: Token transfer failure"
        );

        emit DidHubContractWithdraw(weiAmount, tokenAmount);
    }
```

## 7. Hạn chế của phân tích

- Mỗi nhóm chỉ có tối đa 30 mẫu: tỷ lệ theo nguyên nhân là ước lượng thô.
- Một người phân loại, không đo độ đồng thuận; mã được định nghĩa trước khi có kết quả (`error-analysis-protocol.md`).
- Mẫu lấy trên test chỉ để mô tả lỗi; không dùng để chọn ngưỡng, siêu tham số hay sửa mô hình.
