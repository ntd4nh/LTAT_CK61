// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// Fixture P-02 / F10 — ca biên: lời gọi ra ngoài nằm trong require(...) và trong return.
// pull: nhãn 1 ở câu lệnh require chứa token.transferFrom.
// push: nhãn 1 ở câu lệnh return chứa token.transfer.

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
}

contract Relay {
    uint256 private constant _NOT_ENTERED = 1;
    uint256 private constant _ENTERED = 2;
    uint256 private _status = _NOT_ENTERED;
    IERC20 public token;
    mapping(address => uint256) public pulled;
    mapping(address => uint256) public pushed;

    constructor(IERC20 _token) public {
        token = _token;
    }

    modifier nonReentrant() {
        require(_status != _ENTERED, "ReentrancyGuard: reentrant call");
        _status = _ENTERED;
        _;
        _status = _NOT_ENTERED;
    }

    function pull(address from, uint256 amount) public nonReentrant {
        require(token.transferFrom(from, address(this), amount), "pull failed");
        pulled[from] += amount;
    }

    function push(address to, uint256 amount) public nonReentrant returns (bool) {
        pushed[to] += amount;
        return token.transfer(to, amount);
    }
}
