// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// Fixture P-02 / F01 — R1a dạng cờ trạng thái (kiểu OpenZeppelin ReentrancyGuard 3.x–4.8).
// withdraw: được bảo vệ -> biến thể strip-R1a, câu lệnh gọi token.transfer mang nhãn 1.
// deposit:  không có SBP, hợp đồng có SBP -> neutral (unguarded_in_sbp_contract).

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
}

contract Vault {
    uint256 private constant _NOT_ENTERED = 1;
    uint256 private constant _ENTERED = 2;
    uint256 private _status = _NOT_ENTERED;

    IERC20 public token;
    mapping(address => uint256) public balances;

    constructor(IERC20 _token) public {
        token = _token;
    }

    modifier nonReentrant() {
        require(_status != _ENTERED, "ReentrancyGuard: reentrant call");
        _status = _ENTERED;
        _;
        _status = _NOT_ENTERED;
    }

    function deposit(uint256 amount) public {
        require(token.transferFrom(msg.sender, address(this), amount), "transferFrom failed");
        balances[msg.sender] += amount;
    }

    function withdraw(uint256 amount) public nonReentrant {
        require(balances[msg.sender] >= amount, "insufficient");
        token.transfer(msg.sender, amount);
        balances[msg.sender] -= amount;
    }
}
