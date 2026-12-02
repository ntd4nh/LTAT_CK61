// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// Fixture P-02 / F03 — ca phải TỪ CHỐI.
// nonReentrant: tên giống khóa nhưng thân chỉ kiểm tra quyền chủ sở hữu -> không phải SBP (no_lock_pattern).
// oneShot:      kiểm tra và đặt khóa nhưng không bao giờ mở khóa -> không phải SBP (lock_not_released).
// Hợp đồng không còn SBP nào được chấp nhận -> mọi hàm là neutral (contract_without_sbp), mọi câu lệnh nhãn 0.

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
}

contract FakeGuard {
    address public owner;
    bool private entered;
    IERC20 public token;

    constructor(IERC20 _token) public {
        owner = msg.sender;
        token = _token;
    }

    modifier nonReentrant() {
        require(msg.sender == owner, "not owner");
        _;
    }

    modifier oneShot() {
        require(!entered, "already entered");
        entered = true;
        _;
    }

    function payout(address to, uint256 amount) public nonReentrant {
        token.transfer(to, amount);
    }

    function claimOnce() public oneShot {
        token.transfer(msg.sender, 1);
    }
}
