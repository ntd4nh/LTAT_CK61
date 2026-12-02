// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// Fixture P-02 / F09 — ca biên: lời gọi ra ngoài nằm trong ĐIỀU KIỆN if và while.
// Nhãn đặt ở nút phần đầu của if / while (theo P-03), không ở thân.
// release: nhãn 1 ở phần đầu if; hai câu lệnh trong thân if/else nhãn 0.
// drain:   nhãn 1 ở phần đầu while (queue.pop()); câu lệnh trong thân nhãn 0.

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
}

interface IQueue {
    function pop() external returns (bool);
}

contract Releaser {
    bool private locked;
    IERC20 public token;
    uint256 public released;
    uint256 public failed;
    uint256 public popped;

    constructor(IERC20 _token) public {
        token = _token;
    }

    modifier nonReentrant() {
        require(!locked, "reentrant");
        locked = true;
        _;
        locked = false;
    }

    function release(address to, uint256 amount) public nonReentrant {
        if (token.transfer(to, amount)) {
            released += amount;
        } else {
            failed += 1;
        }
    }

    function drain(IQueue queue) public nonReentrant {
        while (queue.pop()) {
            popped += 1;
        }
    }
}
