// SPDX-License-Identifier: MIT
pragma solidity ^0.6.12;

// Tệp mẫu chỉ dùng để kiểm tra môi trường (việc P-05; thêm ở P-02 vì fixture SBP dùng solc 0.6.12).
// Chú thích tiếng Việt có dấu để kiểm tra trình biên dịch đọc đúng UTF-8.
contract HelloV06 {
    mapping(address => uint256) public balances;

    function deposit() external payable {
        balances[msg.sender] += msg.value;
    }
}
