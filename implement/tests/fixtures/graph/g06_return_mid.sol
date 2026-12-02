// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// P-03 g06: return giữa hàm và mã chết sau return
contract G06 {
    uint256 public last;

    function pick(uint256 a, uint256 b) public returns (uint256) {
        if (a == b) {
            return a;
        }
        last = a;
        return b;
        last = b;
    }
}
