// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// P-03 g05: vòng for, for lồng trong if, for không có điều kiện
contract G05 {
    uint256 public acc;

    function sum(uint256 n, bool twice) public {
        for (uint256 i = 0; i < n; i++) {
            acc += i;
        }
        if (twice) {
            for (uint256 j = 0; j < n; j++) {
                if (j == 4) {
                    break;
                }
                acc += j;
            }
        }
        for (;;) {
            acc = acc + 1;
            break;
        }
        acc = acc * 2;
    }
}
