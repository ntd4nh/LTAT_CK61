pragma solidity ^0.4.24;

// Tệp mẫu chỉ dùng để kiểm tra môi trường (việc P-05).
// Chú thích tiếng Việt có dấu để kiểm tra trình biên dịch đọc đúng UTF-8.
contract HelloV04 {
    mapping(address => uint256) public balances;

    function deposit() public payable {
        balances[msg.sender] += msg.value;
    }
}
