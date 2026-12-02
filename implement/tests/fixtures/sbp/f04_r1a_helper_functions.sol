// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// Fixture P-02 / F04 — R1a kiểu OpenZeppelin 4.9/5.x: modifier gọi hàm trợ giúp private.
// Bộ nhận diện phải theo lời gọi hàm nội bộ (1–2 cấp) để thấy mẫu khóa.
// swap: được bảo vệ -> hai câu lệnh gọi ra ngoài đều mang nhãn 1.
// _nonReentrantBefore, _nonReentrantAfter: là phần cài đặt SBP -> bị loại khỏi mẫu (sbp_helper).

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
}

contract Swapper {
    uint256 private constant _NOT_ENTERED = 1;
    uint256 private constant _ENTERED = 2;
    uint256 private _status = _NOT_ENTERED;

    IERC20 public tokenIn;
    IERC20 public tokenOut;
    uint256 public rate = 990;

    constructor(IERC20 _tokenIn, IERC20 _tokenOut) public {
        tokenIn = _tokenIn;
        tokenOut = _tokenOut;
    }

    modifier nonReentrant() {
        _nonReentrantBefore();
        _;
        _nonReentrantAfter();
    }

    function _nonReentrantBefore() private {
        require(_status != _ENTERED, "ReentrancyGuard: reentrant call");
        _status = _ENTERED;
    }

    function _nonReentrantAfter() private {
        _status = _NOT_ENTERED;
    }

    function swap(address to, uint256 amountIn) public nonReentrant {
        uint256 amountOut = amountIn * rate / 1000;
        tokenIn.transferFrom(msg.sender, address(this), amountIn);
        tokenOut.transfer(to, amountOut);
    }
}
