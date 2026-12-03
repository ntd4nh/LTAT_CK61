// SPDX-License-Identifier: MIT
pragma solidity >=0.6.2 <0.9.0;

// G-01 multi: hợp đồng kế thừa khóa từ tệp khác 🔒 (tệp này LF, lib.sol CRLF).
import "./lib.sol";

contract Vault is Guard {
    mapping(address => uint256) public balances;

    function withdraw(uint256 amount) public nonReentrant {
        balances[msg.sender] -= amount;
        (bool ok, ) = msg.sender.call{value: amount}("");
        require(ok, "send failed");
    }
}
