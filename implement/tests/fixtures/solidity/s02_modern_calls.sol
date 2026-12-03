// SPDX-License-Identifier: MIT
pragma solidity >=0.6.2 <0.9.0;

// G-01 s02: cùng nội dung với s01_legacy_calls.sol, viết bằng cú pháp mới (0.6.2 trở lên).
interface IVault {
    function deposit(address who) external payable;
}

contract Calls {
    uint256 public last;

    function pay(address payable to, IVault vault, uint256 amount) public {
        (bool ok, ) = to.call{value: amount}("");
        require(ok);
        (ok, ) = to.call{gas: 5000, value: amount}("");
        vault.deposit{value: amount}(to);
        vault.deposit{value: amount, gas: 9000}(to);
        last = block.timestamp;
    }
}
