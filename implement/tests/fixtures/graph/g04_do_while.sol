// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// P-03 g04: vòng do-while có continue
contract G04 {
    uint256 public steps;

    function run(uint256 n) public {
        uint256 k = n;
        do {
            k = k - 1;
            if (k % 2 == 0) continue;
            steps += 1;
        } while (k > 0);
        steps = steps + k;
    }
}
