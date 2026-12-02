// SPDX-License-Identifier: MIT
pragma solidity ^0.8.4;

// P-03 g07: revert lỗi tự định nghĩa, revert("..."), require
contract G07 {
    error TooLarge(uint256 value);
    uint256 public stored;

    function store(uint256 v) public {
        require(v != 1, "one");
        if (v > 1000) revert TooLarge(v);
        if (v == 7) {
            revert("seven");
        }
        stored = v;
    }
}
