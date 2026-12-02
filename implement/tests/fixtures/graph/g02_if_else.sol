// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// P-03 g02: if có else, if không có else, if lồng nhau
contract G02 {
    uint256 public level;

    function classify(uint256 x) public returns (uint256) {
        if (x > 100) {
            level = 3;
        } else {
            if (x > 10) {
                level = 2;
            }
            level = level + 1;
        }
        if (x == 0) return 0;
        return level;
    }
}
