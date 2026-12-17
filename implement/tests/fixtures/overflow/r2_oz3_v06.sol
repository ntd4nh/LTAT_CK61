// SPDX-License-Identifier: MIT
pragma solidity ^0.6.0;

// OpenZeppelin 3.x (có thông báo, sub/div chuyển tiếp) và DSMath (tham số trả về có tên). Fixture của X-04.
library SafeMath {
    function add(uint256 a, uint256 b) internal pure returns (uint256) {
        uint256 c = a + b;
        require(c >= a, "SafeMath: addition overflow");
        return c;
    }

    function sub(uint256 a, uint256 b) internal pure returns (uint256) {
        return sub(a, b, "SafeMath: subtraction overflow");
    }

    function sub(uint256 a, uint256 b, string memory errorMessage) internal pure returns (uint256) {
        require(b <= a, errorMessage);
        uint256 c = a - b;
        return c;
    }

    function mul(uint256 a, uint256 b) internal pure returns (uint256) {
        if (a == 0) {
            return 0;
        }
        uint256 c = a * b;
        require(c / a == b, "SafeMath: multiplication overflow");
        return c;
    }

    function div(uint256 a, uint256 b) internal pure returns (uint256) {
        return div(a, b, "SafeMath: division by zero");
    }

    function div(uint256 a, uint256 b, string memory errorMessage) internal pure returns (uint256) {
        require(b > 0, errorMessage);
        uint256 c = a / b;
        return c;
    }
}

library DSMath {
    function add(uint x, uint y) internal pure returns (uint z) {
        require((z = x + y) >= x, "ds-math-add-overflow");
    }

    function sub(uint x, uint y) internal pure returns (uint z) {
        require((z = x - y) <= x, "ds-math-sub-underflow");
    }

    function mul(uint x, uint y) internal pure returns (uint z) {
        require(y == 0 || (z = x * y) / y == x, "ds-math-mul-overflow");
    }
}

library Rejected {
    function add(uint256 a, uint256 b) internal pure returns (uint256) {
        return a + b;
    }

    function sub(uint256 a, uint256 b) internal pure returns (uint256) {
        require(a <= b, "sai thứ tự");
        return b - a;
    }

    function mul(int256 a, int256 b) internal pure returns (int256) {
        int256 c = a * b;
        require(a == 0 || c / a == b, "có dấu");
        return c;
    }

    function plus(uint256 a, uint256 b) public pure returns (uint256) {
        uint256 c = a + b;
        require(c >= a, "public");
        return c;
    }

    uint256 constant LIMIT = 10;

    function times(uint256 a, uint256 b) internal pure returns (uint256) {
        uint256 c = a * b;
        require(c / a == b, "thừa câu lệnh");
        require(c < LIMIT, "giới hạn");
        return c;
    }
}

contract Vault {
    using SafeMath for uint256;
    mapping(address => uint256) public shares;
    uint256 public total;

    function deposit(uint256 amount, uint256 rate) external {
        uint256 minted = amount.mul(rate).div(1e18);
        shares[msg.sender] = shares[msg.sender].add(minted);
        total = total.add(minted);
    }

    function withdraw(uint256 amount) external {
        shares[msg.sender] = shares[msg.sender].sub(amount, "Vault: not enough shares");
        total = DSMath.sub(total, amount);
    }

    function nested(uint256 a, uint256 b, uint256 c) external pure returns (uint256) {
        return a.sub(b.add(c)).mul(2);
    }

    function unsafe(uint256 a, uint256 b) external pure returns (uint256) {
        return Rejected.add(a, b);
    }

    function message(uint256 a, uint256 b, string calldata why) external pure returns (uint256) {
        return a.sub(b, why);
    }
}

contract Pool {
    using DSMath for uint;
    uint public reserve;

    function add(uint amount) external {
        reserve = reserve.add(amount);
    }

    function scale(uint x, uint y) external view returns (uint) {
        return reserve.mul(x).sub(y);
    }
}
