// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// Fixture P-02 / F07 — R1b: khóa viết thẳng trong thân hàm (kiểm tra, đặt, mở khóa).
// exit: được bảo vệ -> biến thể strip-R1b xóa 3 câu lệnh khóa; câu lệnh gọi token.transfer mang nhãn 1.
// join: không SBP -> neutral (unguarded_in_sbp_contract), lời gọi transferFrom mang nhãn 0.

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
}

contract Pool {
    bool private locked;
    IERC20 public token;
    mapping(address => uint256) public shares;

    constructor(IERC20 _token) public {
        token = _token;
    }

    function join(uint256 amount) public {
        require(token.transferFrom(msg.sender, address(this), amount), "join failed");
        shares[msg.sender] += amount;
    }

    function exit(uint256 amount) public {
        require(!locked, "locked");
        locked = true;
        require(shares[msg.sender] >= amount, "shares");
        token.transfer(msg.sender, amount);
        shares[msg.sender] -= amount;
        locked = false;
    }
}
