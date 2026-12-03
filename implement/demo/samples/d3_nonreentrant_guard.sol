// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

// Demo 3: hàm đã có khóa nonReentrant. Đồ thị không chứa modifier (đặc tả P-03 mục 1), nên mô hình
// vẫn có thể báo lời gọi ra ngoài — minh họa hạn chế "mô hình không thấy modifier".
contract GuardedBank {
    mapping(address => uint256) public balances;
    bool private locked;

    modifier nonReentrant() {
        require(!locked, "reentrant");
        locked = true;
        _;
        locked = false;
    }

    function deposit() external payable {
        balances[msg.sender] += msg.value;
    }

    function withdraw(uint256 amount) external nonReentrant {
        require(balances[msg.sender] >= amount, "insufficient");
        (bool ok, ) = msg.sender.call{value: amount}("");
        require(ok, "send failed");
        balances[msg.sender] -= amount;
    }
}
