// SPDX-License-Identifier: MIT
pragma solidity ^0.8.4;

// P-03 g10: inline assembly (nút mờ) và khối unchecked (được làm phẳng)
contract G10 {
    uint256 public counter;

    function bump(uint256 x) public returns (uint256 r) {
        unchecked {
            counter = counter + x;
            x = x * 2;
        }
        assembly {
            r := add(x, 1)
        }
        counter = r;
    }
}
