// SPDX-License-Identifier: MIT
pragma solidity >=0.5.0 <0.9.0;

// G-01 s04: cùng nội dung với s03_legacy_builtins_v04.sol, viết bằng cú pháp từ 0.5 trở đi.
contract Builtins {
    address payable public owner;
    bytes32 public last;
    uint256 public gasSeen;
    event Done(bytes32 h);

    function run(bytes memory data, uint256 n) public {
        last = keccak256(data);
        last = blockhash(n);
        gasSeen = gasleft();
        emit Done(last);
        if (n == 0) revert();
        selfdestruct(owner);
    }
}
