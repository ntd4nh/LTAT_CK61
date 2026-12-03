// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

// Demo 1 (nhóm tự viết): reentrancy kinh điển — gửi tiền trước, trừ số dư sau.
contract ClassicBank {
    mapping(address => uint256) public balances;

    function deposit() external payable {
        balances[msg.sender] += msg.value;
    }

    function withdraw(uint256 amount) external {
        require(balances[msg.sender] >= amount, "insufficient");
        (bool ok, ) = msg.sender.call{value: amount}("");
        require(ok, "send failed");
        balances[msg.sender] -= amount;
    }
}
