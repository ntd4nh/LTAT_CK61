pragma solidity ^0.5.0;

// Các ca gỡ R2 của overflow-label-spec.md mục 4.1 (ngoặc tối thiểu, ép kiểu, thông báo). Fixture của X-04, viết tay.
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
        require(b > 0, "SafeMath: division by zero");
        return a / b;
    }
}

contract Cases {
    using SafeMath for uint256;
    uint256[] public arr;
    uint8 public small;
    event Moved(uint256 amount);

    function context(uint256 a, uint256 b, uint256 c, uint256 x) external view returns (uint256, uint256) {
        uint256 r1 = x - a.add(b);
        uint256 r2 = x + a.add(b);
        uint256 r3 = a.add(b) * c;
        uint256 r4 = c * a.add(b);
        uint256 r5 = a.add(b) - c;
        uint256 r6 = arr[a.add(b)];
        uint256 r7 = ~a.add(b);
        uint256 r8 = a.mul(b) ** 2;
        uint256 r9 = a.add(b) << 1;
        return (r1 + r2 + r3 + r4 + r5 + r6 + r7 + r8 + r9, (a.add(b)));
    }

    function operands(uint256 a, uint256 b, uint256 c, uint256 x, uint256 y, bool f) external pure returns (uint256) {
        uint256 s1 = SafeMath.mul(x + y, c);
        uint256 s2 = a.add(f ? x : y);
        uint256 s3 = a.sub(b - c);
        uint256 s4 = a.add(b * c);
        uint256 s5 = a.add(b).add(c);
        uint256 s6 = a.add(b.add(c));
        uint256 s7 = f ? a.add(b) : c;
        return s1 + s2 + s3 + s4 + s5 + s6 + s7;
    }

    function casts(uint256 x) external view returns (uint256) {
        uint256 t1 = SafeMath.add(1, x);
        uint256 t2 = SafeMath.mul(small, x);
        return t1.sub(t2, "casts: underflow");
    }

    function flow(uint256 n, uint256 limit) external {
        uint256 total;
        for (uint256 i = 0; i < n; i = i.add(1)) {
            total += i.mul(2);
        }
        if (total.add(n) > limit) {
            emit Moved(total.sub(limit));
        }
        arr.push(total.div(2).mul(3));
    }
}
