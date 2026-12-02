// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// P-03 g01: câu lệnh đơn nối tiếp nhau
contract G01 {
    uint256 public total;
    event Added(uint256 value);

    function add(uint256 x) public returns (uint256) {
        uint256 y = x + 1;
        total += y;
        emit Added(y);
        return total;
    }
}
