pragma solidity ^0.7.0;

// Gán trong điều kiện (solc 0.7) và hàm R2 nội bộ của hợp đồng cha. Fixture của X-04, viết tay.
library AssignMath {
    function add(uint128 a, uint128 b) internal pure returns (uint128 c) {
        require((c = a + b) >= a, "add");
    }

    function sub(uint128 a, uint128 b) internal pure returns (uint128 c) {
        require((c = a - b) <= a, "sub");
    }
}

contract Base {
    function plus(uint256 a, uint256 b) internal pure returns (uint256) {
        uint256 c = a + b;
        require(c >= a);
        return c;
    }
}

contract Ledger is Base {
    using AssignMath for uint128;
    uint128 public supply;
    uint256 public count;
    uint8 public tiny;

    function mint(uint128 amount) external {
        supply = supply.add(amount);
        count = plus(count, 1);
    }

    function burn(uint128 amount) external {
        supply = supply.sub(amount);
        count = plus(tiny, count);
    }

    function untouched(uint256 x) external view returns (uint256) {
        return count * x;
    }
}
