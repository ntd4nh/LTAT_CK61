// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// P-03 g16: khối rỗng, khối đứng riêng, chuỗi else if
contract G16 {
    uint256 public mode;

    function choose(uint256 x) public {
        {
            mode = 0;
        }
        if (x == 1) {
        } else if (x == 2) {
            mode = 2;
        } else {
            mode = 3;
        }
        while (mode > 10) {}
        mode = mode + x;
    }
}
