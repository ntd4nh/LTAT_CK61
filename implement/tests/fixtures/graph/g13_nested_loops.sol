// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// P-03 g13: vòng lặp lồng nhau; break, continue, return bên trong
contract G13 {
    uint256 public hits;

    function scan(uint256 n, uint256 target) public returns (bool) {
        for (uint256 i = 0; i < n; i++) {
            uint256 j = 0;
            while (j < i) {
                j++;
                if (j == target) {
                    return true;
                }
                if (j % 2 == 1) continue;
                if (j > 50) break;
                hits += 1;
            }
            if (i > 100) break;
        }
        return false;
    }
}
