// SPDX-License-Identifier: MIT
pragma solidity >=0.5.0 <0.7.0;

// G-01 s01: cú pháp gửi kèm value/gas kiểu cũ (0.5–0.6) và `now`.
// Sau chuẩn hóa, AST của hàm pay phải cùng hình dạng với s02_modern_calls.sol.
interface IVault {
    function deposit(address who) external payable;
}

contract Calls {
    uint256 public last;

    function pay(address payable to, IVault vault, uint256 amount) public {
        (bool ok, ) = to.call.value(amount)("");
        require(ok);
        (ok, ) = to.call.gas(5000).value(amount)("");
        vault.deposit.value(amount)(to);
        vault.deposit.value(amount).gas(9000)(to);
        last = now;
    }
}
