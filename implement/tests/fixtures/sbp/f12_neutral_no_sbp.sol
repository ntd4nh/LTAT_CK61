// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// Fixture P-02 / F12 — hợp đồng không có SBP nào.
// Mọi hàm là neutral (contract_without_sbp), kể cả câu lệnh có lời gọi ra ngoài: nhãn 0.
// Neutral KHÔNG có nghĩa là an toàn: release ở đây vẫn cập nhật trạng thái sau lời gọi.

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
}

contract Escrow {
    IERC20 public token;
    mapping(address => uint256) public deposits;

    constructor(IERC20 _token) public {
        token = _token;
    }

    function credit(address who, uint256 amount) public {
        deposits[who] += amount;
    }

    function release(address to) public {
        uint256 amount = deposits[to];
        token.transfer(to, amount);
        deposits[to] = 0;
    }
}
