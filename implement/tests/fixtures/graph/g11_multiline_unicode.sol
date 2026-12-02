// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// P-03 g11: câu lệnh trải nhiều dòng, chú thích tiếng Việt có dấu
contract G11 {
    mapping(address => uint256) public balances;
    event Moved(address from, address to, uint256 amount);

    // Chuyển số dư — ghi chú có dấu: ă â đ ê ô ơ ư, và ký tự 🙂
    function move(address to, uint256 amount) public {
        require(
            balances[msg.sender] >= amount, // kiểm tra đủ số dư
            "insufficient"
        );
        balances[msg.sender] =
            balances[msg.sender] - amount; // trừ 🙂
        balances[to] = balances[to]
            + amount;
        emit Moved(
            msg.sender,
            to,
            amount
        );
    }
}
