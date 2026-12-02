// SPDX-License-Identifier: MIT
pragma solidity ^0.8.4;

interface IPing {
    function ping() external;
}

// P-03 g15: các loại hàm; hàm không thân hoặc thân rỗng bị bỏ qua; modifier không vào đồ thị
abstract contract Base {
    function hook() internal virtual;
}

contract G15 is Base {
    address public owner;
    uint256 public pings;

    modifier onlyOwner() {
        require(msg.sender == owner, "owner");
        _;
    }

    constructor() {
        owner = msg.sender;
    }

    receive() external payable {
        pings += 1;
    }

    fallback() external payable {
        pings += 2;
    }

    function hook() internal override {}

    function reset() public onlyOwner {
        pings = 0;
    }
}
