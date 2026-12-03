pragma solidity ^0.5.0;

// Tệp mẫu chỉ dùng để kiểm tra môi trường (thêm ở G-01: kiểm tra chuẩn hóa AST trên solc 0.5.x).
// Chú thích tiếng Việt có dấu để kiểm tra trình biên dịch đọc đúng UTF-8.
contract HelloV05 {
    mapping(address => uint256) public balances;

    function deposit() external payable {
        balances[msg.sender] += msg.value;
    }
}
