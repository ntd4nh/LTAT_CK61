// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

// Demo 2: cùng hợp đồng với demo 1 nhưng sửa theo checks-effects-interactions (trừ số dư trước khi gửi).
contract SafeBank {
    mapping(address => uint256) public balances;

    function deposit() external payable {
        balances[msg.sender] += msg.value;
    }

    function withdraw(uint256 amount) external {
        require(balances[msg.sender] >= amount, "insufficient");
        balances[msg.sender] -= amount;
        (bool ok, ) = msg.sender.call{value: amount}("");
        require(ok, "send failed");
    }
}
