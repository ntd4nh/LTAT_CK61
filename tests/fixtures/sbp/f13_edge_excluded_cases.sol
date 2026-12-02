// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// Fixture P-02 / F13 — các ca bị loại hoặc không tính.
// setFee:    được bảo vệ nhưng không có lời gọi ra ngoài -> loại (no_external_call).
// claim:     được bảo vệ, lời gọi ra ngoài nằm trong hàm nội bộ _pay (không theo liên thủ tục) -> loại (no_external_call).
// _pay:      hàm nội bộ được gọi từ hàm có khóa -> loại khỏi neutral (reachable_from_guarded).
// refresh:   this.touch() là lời gọi tới chính hợp đồng -> nhãn 0; token.transfer -> nhãn 1.
// touch:     không SBP -> neutral (unguarded_in_sbp_contract).
// guardedTwice: vừa có modifier vừa có khóa nội tuyến -> loại (multiple_sbp_kinds).
// constructor: không thuộc tập mẫu.

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
}

contract Edge {
    bool private locked;
    bool private innerLock;
    IERC20 public token;
    uint256 public fee;
    uint256 public touches;
    mapping(address => uint256) public owed;

    constructor(IERC20 _token) public {
        token = _token;
        token.transfer(msg.sender, 0);
    }

    modifier nonReentrant() {
        require(!locked, "reentrant");
        locked = true;
        _;
        locked = false;
    }

    function setFee(uint256 newFee) public nonReentrant {
        fee = newFee;
    }

    function _pay(address to, uint256 amount) internal {
        token.transfer(to, amount);
    }

    function claim() public nonReentrant {
        _pay(msg.sender, owed[msg.sender]);
        owed[msg.sender] = 0;
    }

    function touch() external {
        touches += 1;
    }

    function refresh(uint256 amount) public nonReentrant {
        this.touch();
        token.transfer(msg.sender, amount);
    }

    function guardedTwice(uint256 amount) public nonReentrant {
        require(!innerLock, "inner");
        innerLock = true;
        token.transfer(msg.sender, amount);
        innerLock = false;
    }
}
