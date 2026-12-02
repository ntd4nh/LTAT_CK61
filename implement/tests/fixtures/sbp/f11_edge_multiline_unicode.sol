// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// Fixture P-02 / F11 — ca biên: câu lệnh trải nhiều dòng và chú thích tiếng Việt có dấu
// (offset "src" của solc tính theo byte UTF-8, không theo ký tự).
// distribute: hai câu lệnh nhiều dòng chứa lời gọi ra ngoài đều mang nhãn 1, span phủ đủ các dòng.

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
}

contract Distributor {
    bool private locked;
    IERC20 public token;

    constructor(IERC20 _token) public {
        token = _token;
    }

    modifier nonReentrant() {
        require(!locked, "reentrant");
        locked = true;
        _;
        locked = false;
    }

    function distribute(address a, address b, uint256 amount) public nonReentrant {
        // Chia đều số token cho hai người nhận — “nửa đầu” cho a, phần còn lại cho b.
        uint256 half = amount / 2;
        bool ok = token.transfer(
            a,
            half
        );
        require(ok, "a failed");
        /* Người nhận thứ hai: b — dùng transferFrom từ chính hợp đồng */
        token.transferFrom(
            address(this),
            b,
            amount - half
        );
    }
}
