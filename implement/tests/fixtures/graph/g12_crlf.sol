// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// P-03 g12: tệp dùng xuống dòng CRLF (Windows)
contract G12 {
    uint256 public value;

    function set(uint256 v) public {
        if (v > 5) {
            value = v;
        } else {
            value = 5;
        }
        value = value + 1;
    }
}
