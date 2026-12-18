// SPDX-License-Identifier: MIT
pragma solidity >=0.5.0 <0.9.0;
contract Loop {
    function total(uint256[] memory xs) public pure returns (uint256) {
        uint256 s = 0;
        for (uint256 i = 0; i < xs.length; i++) {
            s += xs[i];
        }
        return s;
    }
}
