# Thống kê nhận diện SBP (D-03)

Sinh tự động bằng `python -m sbpvd.data.sbp_detect report` từ `data/sbp_hits.jsonl`. Đặc tả: `docs/specs/sbp-label-spec.md` mục 3, 4. Đơn vị đếm là **hàm trong một tệp** (tệp trùng nội dung ở nhiều dự án được đếm nhiều lần; lọc trùng là việc của D-06).

## 1. Tổng quan

| Nguồn | Tệp đã phân tích | Hàm được xét | Tệp có SBP | Hàm có SBP được nhận | Tỷ lệ | Có R1a | Có R1b | Có cả hai |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sbp_dataset | 63081 | 369008 | 4213 | 14315 | 3.9% | 14310 | 5 | 0 |
| smartbugs_wild | 45001 | 786700 | 460 | 1325 | 0.2% | 1264 | 61 | 0 |
| **Tổng** | 108082 | 1155708 | 4673 | 15640 | 1.4% | 15574 | 66 | 0 |

Lỗi khi phân tích: 0 đơn vị biên dịch.

## 2. Ứng viên được nhận theo dạng

| Loại | Dạng | Số lời gọi / khóa |
| --- | --- | --- |
| R1a | counter | 1281 |
| R1a | flag | 13205 |
| R1a | flag-via-helpers | 1088 |
| R1b | flag | 66 |

Tên modifier R1a được nhận nhiều nhất:

| Tên | Số lời gọi |
| --- | --- |
| `nonReentrant` | 15139 |
| `noReentrancy` | 149 |
| `lock` | 105 |
| `preventReentry` | 57 |
| `preventReentrancy` | 27 |
| `synchronized` | 18 |
| `messageInProgressLocker` | 16 |
| `inExec` | 10 |
| `nonReentrantAndUnpaused` | 6 |
| `isRunning` | 6 |

Tên biến khóa nhiều nhất (R1a và R1b):

| Biến khóa | Số |
| --- | --- |
| `_status` | 10747 |
| `_notEntered` | 1952 |
| `_guardCounter` | 1266 |
| `reentrancyLock` | 299 |
| `locked` | 260 |
| `_guardValue` | 249 |
| `rentrancy_lock` | 146 |
| `reentrancy_lock` | 117 |
| `reentrancyStatus` | 105 |
| `notEntered` | 103 |

R1b được nhận: 54 khóa có lời gọi ra ngoài giữa SET và RESET; 12 khóa không có (D-05 sẽ loại với lý do `no_external_call`).

## 3. Ứng viên bị từ chối theo lý do

Chỉ ứng viên có dấu hiệu khóa hoặc có tên giống khóa mới được ghi (mẫu tên: `reentr|mutex|lock|entered`, không phân biệt hoa thường). Modifier như `onlyOwner` không được ghi.

| Loại | Lý do | Số | Trong đó tên giống khóa |
| --- | --- | --- | --- |
| R1a | `placeholder_count` | 131 | 130 |
| R1a | `no_lock_pattern` | 3260 | 3260 |
| R1a | `no_lock_check` | 661 | 541 |
| R1a | `lock_not_released` | 30 | 24 |
| R1a | `lock_var_not_state` | 66 | 37 |
| R1a | `assembly_lock` | 238 | 238 |
| R1b | `no_lock_check` | 135 | 7 |
| R1b | `lock_not_released` | 2582 | 2582 |
| R1b | `nested_lock` | 1010 | 41 |
| R1b | `reset_not_last` | 2 | 1 |
| R1b | `call_before_lock` | 12 | 0 |
| R1b | `lock_var_not_state` | 2695 | 410 |

Tên giống khóa nhưng bị từ chối, nhiều nhất:

| Tên | Số | Lý do chính |
| --- | --- | --- |
| `isLocked` | 2383 | lock_not_released |
| `lockTheSwap` | 453 | no_lock_check |
| `notLocked` | 442 | no_lock_pattern |
| `nonReentrant` | 438 | assembly_lock |
| `nonReentrantView` | 304 | no_lock_pattern |
| `whenNotLocked` | 159 | no_lock_pattern |
| `locks[_holder]` | 152 | lock_var_not_state |
| `isUnlocked` | 139 | no_lock_pattern |
| `onlyUnlocked` | 119 | no_lock_pattern |
| `noReentry` | 101 | no_lock_pattern |
| `unlocked` | 94 | no_lock_pattern |
| `onlyDelayedBlockNumber` | 90 | no_lock_pattern |
| `lockAffected` | 87 | no_lock_pattern |
| `locked` | 78 | lock_not_released |
| `onlyFromWalletOrOwnerWhenUnlocked` | 67 | no_lock_pattern |

## 4. Hàm trợ giúp và ghi đè

- Lời gọi R1a dạng `flag-via-helpers`: 1088; hàm trợ giúp (D-05 loại với lý do `sbp_helper`): `_preEntranceCheck` (1026), `_preEntranceSet` (1026), `_postEntranceReset` (1026), `_nonReentrantBefore` (62), `_nonReentrantAfter` (62).
- Lời gọi modifier bị ghi đè ở hợp đồng dẫn xuất: 6.
