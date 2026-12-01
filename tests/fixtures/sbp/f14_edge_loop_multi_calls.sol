// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// Fixture P-02 / F14 — ca biên: lời gọi trong thân vòng for, hai lời gọi trong cùng một câu lệnh,
// và lời gọi view trong emit.
// airdrop: câu lệnh token.transfer trong thân for -> nhãn 1 (phần đầu for nhãn 0);
//          require(... && ...) có 2 lời gọi -> MỘT nhãn 1 (call_kind lấy lời gọi đầu tiên);
//          emit có balanceOf (view) -> nhãn 0.

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
    function balanceOf(address account) external view returns (uint256);
}

contract Airdropper {
    uint256 private _status = 1;
    address public owner;
    IERC20 public token;
    IERC20 public rewardToken;
    uint256 public fee = 1;

    event Airdropped(uint256 count, uint256 remaining);

    constructor(IERC20 _token, IERC20 _rewardToken) public {
        owner = msg.sender;
        token = _token;
        rewardToken = _rewardToken;
    }

    modifier nonReentrant() {
        require(_status != 2, "reentrant");
        _status = 2;
        _;
        _status = 1;
    }

    function airdrop(address[] memory recipients, uint256 amount) public nonReentrant {
        for (uint256 i = 0; i < recipients.length; i++) {
            token.transfer(recipients[i], amount);
        }
        require(token.transfer(owner, fee) && rewardToken.transfer(owner, fee), "fee");
        emit Airdropped(recipients.length, token.balanceOf(address(this)));
    }
}
