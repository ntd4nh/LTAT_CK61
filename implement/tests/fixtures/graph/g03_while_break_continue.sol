// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// P-03 g03: vòng while có break và continue
contract G03 {
    uint256 public count;

    function loop(uint256 n) public {
        uint256 i = 0;
        while (i < n) {
            i++;
            if (i == 3) {
                continue;
            }
            if (i > 7) break;
            count += i;
        }
        count = count * 2;
    }
}
