// SPDX-License-Identifier: MIT
pragma solidity >=0.6.2 <0.9.0;

// G-01 multi: khóa chống gọi lại đặt ở tệp riêng (giống import ReentrancyGuard) — chú thích có dấu.
contract Guard {
    bool private locked;

    modifier nonReentrant() {
        require(!locked, "reentrant");
        locked = true;
        _;
        locked = false;
    }
}
