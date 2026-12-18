pragma solidity ^0.4.24;

// OpenZeppelin 1.x (assert) và kiểu cũ viết trong hợp đồng (throw). Fixture của X-04, viết tay.
library SafeMath {
    function mul(uint256 a, uint256 b) internal pure returns (uint256) {
        if (a == 0) {
            return 0;
        }
        uint256 c = a * b;
        assert(c / a == b);
        return c;
    }

    function div(uint256 a, uint256 b) internal pure returns (uint256) {
        return a / b;
    }

    function sub(uint256 a, uint256 b) internal pure returns (uint256) {
        assert(b <= a);
        return a - b;
    }

    function add(uint256 a, uint256 b) internal pure returns (uint256) {
        uint256 c = a + b;
        assert(c >= a);
        return c;
    }
}

contract SafeMathOld {
    function safeMul(uint a, uint b) internal returns (uint) {
        uint c = a * b;
        if (!(a == 0 || c / a == b)) throw;
        return c;
    }

    function safeSub(uint a, uint b) internal returns (uint) {
        if (b > a) throw;
        return a - b;
    }

    function safeAdd(uint a, uint b) internal returns (uint) {
        uint c = a + b;
        if (c < a || c < b) throw;
        return c;
    }
}

contract Token is SafeMathOld {
    using SafeMath for uint256;
    mapping(address => uint256) public balances;
    uint256 public totalSupply;
    uint256 public price = 10;

    function transfer(address to, uint256 value) public returns (bool) {
        require(value <= balances[msg.sender]);
        balances[msg.sender] = balances[msg.sender].sub(value);
        balances[to] = balances[to].add(value);
        return true;
    }

    function buy(uint256 n) public payable {
        uint256 cost = n.mul(price);
        require(msg.value >= cost);
        totalSupply = totalSupply.add(n);
        balances[msg.sender] += n;
        uint256 fee = cost.mul(3).div(100);
        balances[address(this)] = SafeMath.add(balances[address(this)], fee);
    }

    function legacy(uint a, uint b, uint c) public returns (uint) {
        return safeSub(safeAdd(a, b), safeMul(b, c));
    }

    function plain(uint a, uint b) public pure returns (uint) {
        return a + b;
    }
}
