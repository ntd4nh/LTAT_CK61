pragma solidity ^0.4.24;

// G-01 s03: hàm dựng sẵn đã bị bỏ sau 0.4.x và sự kiện không có emit.
// Sau chuẩn hóa, AST của hàm run phải cùng hình dạng với s04_modern_builtins.sol (trừ throw).
contract Builtins {
    address public owner;
    bytes32 public last;
    uint256 public gasSeen;
    event Done(bytes32 h);

    function Builtins() public {
        owner = msg.sender;
    }

    function () public payable {
    }

    function run(bytes data, uint256 n) public {
        last = sha3(data);
        last = block.blockhash(n);
        gasSeen = msg.gas;
        Done(last);
        if (n == 0) throw;
        suicide(owner);
    }
}
