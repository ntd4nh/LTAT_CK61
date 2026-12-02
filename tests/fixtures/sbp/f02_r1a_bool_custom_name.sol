// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// Fixture P-02 / F02 — R1a với modifier tên khác "nonReentrant" (noReentrancy) và biến khóa kiểu bool.
// Tên modifier không quyết định; thân modifier có đủ kiểm tra – đặt – mở khóa nên được chấp nhận.
// claim: được bảo vệ -> nhãn 1 ở câu lệnh gọi rewardToken.transfer.
// poke:  không có SBP, không có lời gọi ra ngoài -> neutral (unguarded_in_sbp_contract).

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
}

contract RewardPool {
    bool private locked;
    IERC20 public rewardToken;
    mapping(address => uint256) public owed;
    uint256 public lastPoke;

    constructor(IERC20 _rewardToken) public {
        rewardToken = _rewardToken;
    }

    modifier noReentrancy() {
        require(!locked, "no reentrancy");
        locked = true;
        _;
        locked = false;
    }

    function claim() public noReentrancy {
        uint256 amount = owed[msg.sender];
        rewardToken.transfer(msg.sender, amount);
        owed[msg.sender] = 0;
    }

    function poke() public {
        lastPoke = block.number;
    }
}
