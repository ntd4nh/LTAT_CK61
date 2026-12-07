# Kiểm tra nhãn bằng tay (D-07, D-09)

Sinh bằng `python -m sbpvd.data.audit report`. Giao thức: `docs/specs/audit-protocol.md`.

**Người chấm là tác tử AI, không phải người.** Lượt 1: AI-1 (Claude Opus 5.5). Lượt 2: AI-2 (Claude Opus 5.5). Phân xử: AI-3 (Claude Opus 5.5). Đọc mọi con số dưới đây là mức đồng thuận giữa hai lượt chấm của mô hình ngôn ngữ, theo cùng một giao thức; chúng không thay được kiểm tra của chuyên gia.

## 1. Mẫu

- Lấy từ `test.jsonl` của `data-v1` (sha256 `a4c0e5c79e7e…`), seed 20261207, 75 câu lệnh mỗi tầng, ngẫu nhiên đơn không hoàn lại.
- Cỡ tổng thể: tầng dương N = 717. tầng neutral có lời gọi N = 5.871.
- Lượt 1 khóa bằng sha256 `c07d77512c9da6c7…` trước khi đọc lượt 2.

## 2. Tỷ lệ nhãn đúng

| Tầng | n | Đúng | Tỷ lệ đúng | Khoảng Wilson 95% | Phân bố kết quả cuối |
| --- | --- | --- | --- | --- | --- |
| Dương (nhãn tự động 1) | 75 | 2 | 2,7% | 0,7% – 9,2% | `dung` 2, `khong_khai_thac` 56, `khong_lien_quan` 17 |
| Neutral có lời gọi ra ngoài | 75 | 73 | 97,3% | 90,8% – 99,3% | `dung` 73, `nghi_lo_hong` 2 |

Tỷ lệ đúng chung, gia trọng theo cỡ tầng (trọng số dương 0,109, neutral 0,891): **87,0%**, khoảng bootstrap phân tầng 95% 83,5% – 89,6% (2000 lần lặp, seed 0).

Một mục được tính là đúng khi kết quả cuối là `dung`. `loi_anh_xa` được tính là không đúng.

## 3. Độ đồng thuận giữa hai lượt

| Thang | Tỷ lệ trùng | Cohen's κ | Khoảng bootstrap 95% |
| --- | --- | --- | --- |
| 5 mã kết quả | 95,3% | 0,922 | 0,859 – 0,968 |
| đúng / không đúng | 96,7% | 0,933 | 0,867 – 0,987 |

## 4. Phân xử (7 bất đồng)

| Mục | Tầng | Lượt 1 | Lượt 2 | Kết quả cuối | Lý do |
| --- | --- | --- | --- | --- | --- |
| A008 | duong | `dung` | `khong_khai_thac` | `khong_khai_thac` | isChargedBack được đặt ở dòng 470 trước lời gọi nên bid cũ không thể được hoàn hai lần, và việc ghi duy nhất sau lời gọi là _bids.push (dòng 479) của bid mới do chính msg.value của người gọi trả. Gọi lại makeOffer trong lúc này luôn revert vì người gọi không còn bid hoạt động, khiến vòng for giảm dần của _getMyLastOfferBid hoặc _getLastActiveBid (dòng 574, 593) tràn số; acceptOffer và removeLot chỉ người bán hoặc chủ gọi được, nên lời gọi đủ gas tới msg.sender này không mở đường cho reentrancy gây hại. Lượt 1 chọn dung vì đủ ba điều về hình thức, nhưng chính ghi chú của lượt 1 thừa nhận không có hoàn tiền hai lần và chỉ kẻ gọi lại tự chịu thiệt. |
| A021 | duong | `dung` | `khong_khai_thac` | `dung` | Dòng 1869 chuyển token cơ sở cho msg.sender khi cToken đã rút (dòng 1864) mà token B chưa burn (dòng 1884) và stake chưa giảm (dòng 1882), nên trong lúc gọi getTrancheBExchangeRate bị kéo thấp (getTotalValue đã giảm, totalSupply của B thì chưa) và buyTrancheBToken dùng tỷ giá đó đúc được B giá rẻ, lấy phần của người giữ B khác (reentrancy chéo hàm). Lập luận khoản phí treo của lượt 2 chỉ chặn việc gọi lại chính redeemTrancheBToken, không chặn đường qua buyTrancheBToken, vì hàm này chỉ gửi đúng _amount vào Compound và để nguyên khoản phí. Điều không thấy trong mã là token do admin cấu hình có hook hay không; Phụ lục B (F12, token đặt lúc triển khai) xử lý đúng trường hợp này theo hướng có lỗ hổng kèm khong_chac. |
| A039 | neutral | `nghi_lo_hong` | `dung` | `dung` | Trạng thái duy nhất ghi sau lời gọi là balances[tokenAddress][msg.sender] (dòng 1215) của chính token đang được gọi; approve của token chuẩn, kể cả ERC777, không gọi hook nên chỉ token do kẻ tấn công viết mới gọi lại được, và khi đó chỉ nhân đôi số dư của chính token đó, thứ kẻ tấn công vốn tự đúc được. ETH đã được xóa trước lời gọi trong migrateEthers (dòng 1188) và mỗi token khác được đọc rồi xóa trong cùng một vòng lặp, nên không tài sản thật nào bị tính hai lần và không có đường reentrancy gây hại. Lượt 1 chọn nghi_lo_hong vì đủ ba điều về hình thức, nhưng chính ghi chú của lượt 1 không chỉ ra được ai bị hại. |
| A054 | duong | `khong_lien_quan` | `khong_khai_thac` | `khong_lien_quan` | Nhánh else ở dòng 483 chỉ tới được qua externalBuyToken có onlyController (dòng 436), vì buyTokens luôn truyền Currency.ETH (dòng 422); wallet là ví ghi quỹ của chính crowdsale do owner đặt (setWallet, dòng 380), lời gọi không kèm ETH và theo interface (dòng 237–242) invested chỉ ghi nhận khoản đầu tư, nên lời gọi chỉ đi vào hệ thống của chính hợp đồng, không trao quyền cho mã do người khác viết: đúng trường hợp thứ hai của khong_lien_quan. Lý do của lượt 2 (bên được gọi không do người ngoài kiểm soát) chính là tiêu chí của khong_lien_quan, còn các tiêu chí của khong_khai_thac đều không khớp vì wallet không phải constant/immutable và hàm còn ghi trạng thái sau lời gọi (changeState, finishSale ở dòng 488–498). |
| A068 | neutral | `dung` | `nghi_lo_hong` | `nghi_lo_hong` | rewardToken là tham số của constructor (dòng 1020, 1036), loại token không thấy được trong mã, giống token của F12 ở Phụ lục B; qua lời gọi này setShare gọi distributeDividend (dòng 761–762), nơi rewardToken.transfer cho recipient (dòng 845) chạy trước khi cập nhật shareholderClaims và totalExcluded (dòng 846–852), nên nếu token thưởng có hook thì recipient gọi lại claimDividend hoặc transfer để nhận cổ tức nhiều lần, lấy phần của cổ đông khác. Lượt 1 dựa vào việc _balances đã cập nhật trước lời gọi, nhưng trạng thái dở dang nằm ở distributor do chính token tạo và vẫn bị hàm khác đọc; theo F12, token không rõ loại với trạng thái cập nhật sau lời gọi được chấm nghi_lo_hong kèm khong_chac. |
| A127 | duong | `khong_lien_quan` | `khong_khai_thac` | `khong_khai_thac` | Lời gọi ở dòng 321 là câu lệnh duy nhất của hàm và onlyOpen chỉ kiểm tra trước thân hàm, nên sau lời gọi hợp đồng không ghi hay đọc trạng thái nào: hàm thỏa checks-effects-interactions, đúng tiêu chí của khong_khai_thac và thấy được ngay trong mã. khong_lien_quan (lượt 1) đòi khẳng định newOwnerContribution không thể dẫn tới mã do người khác viết, nhưng tệp chỉ có interface của ProjectController (dòng 127) còn lời gọi lại chuyển msg.value đi, và chính lượt 1 cũng ghi không chắc điểm này. |
| A134 | duong | `khong_khai_thac` | `dung` | `khong_khai_thac` | multiswap chỉ ROLE_AGGREGATOR gọi được (dòng 96) và hợp đồng không giữ sổ số dư hay trạng thái người dùng nào qua các giao dịch (cuối hàm quét hết số dư cho receiver, dòng 125–131), nên target không thể gọi lại trực tiếp và không có tài sản của người khác để lấy; token đầu vào của bước đang chạy đã được approve vô hạn cho chính target (dòng 66–69), nên target độc hại lấy được nó mà không cần reentrancy. Kịch bản của lượt 2 cần aggregator chuyển nguyên target của người dùng và cho gọi lồng multiswap, điều không thấy trong mã, và kể cả khi đó cũng chỉ hại chính lượt hoán đổi đã tự đi qua mã độc. |

## 5. Dùng kết quả

- `results/audit/label-audit.csv`: nhãn tay (`manual_label`) của 150 câu lệnh cho E-05 (đánh giá lại trên nhãn tay). Mục `loi_anh_xa` để trống nhãn tay và bị loại khỏi phép tính.
- Kết quả này không được dùng để chọn siêu tham số hay ngưỡng.
