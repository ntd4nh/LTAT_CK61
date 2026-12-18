// SPDX-License-Identifier: MIT
pragma solidity >=0.5.0 <0.9.0;
contract Cases {
    mapping(address => uint256) bal;
    uint256[] arr;
    function f(address a, uint256 v) public returns (uint256) {
        uint256 x;
        uint256 y;
        (x, y) = (v, v + 1);
        bal[a] = x;
        bal[a] += y;
        arr.push(bal[a]);
        delete x;
        return x + bal[a];
    }
}
