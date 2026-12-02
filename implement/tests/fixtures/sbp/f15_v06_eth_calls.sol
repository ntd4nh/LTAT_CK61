// SPDX-License-Identifier: MIT
pragma solidity >=0.6.12 <0.9.0;

// Fixture P-02 / F15 — các loại lời gọi chuyển ether / gọi cấp thấp theo cú pháp mới.
// Chỉ biên dịch được từ 0.6.x: call{value: ...} có từ 0.6.2, payable(...) có từ 0.6.0.
// Mỗi hàm có khóa có đúng một câu lệnh nhãn 1, ứng với một call_kind.
// receive: không SBP -> neutral (unguarded_in_sbp_contract).

contract EtherBank {
    mapping(address => uint256) public balances;
    bool private locked;

    modifier nonReentrant() {
        require(!locked, "reentrant");
        locked = true;
        _;
        locked = false;
    }

    receive() external payable {
        balances[msg.sender] += msg.value;
    }

    function withdrawCall(uint256 amount) external nonReentrant {
        require(balances[msg.sender] >= amount, "insufficient");
        (bool ok, ) = msg.sender.call{value: amount}("");
        require(ok, "call failed");
        balances[msg.sender] -= amount;
    }

    function withdrawTransfer(uint256 amount) external nonReentrant {
        balances[msg.sender] -= amount;
        payable(msg.sender).transfer(amount);
    }

    function withdrawSend(uint256 amount) external nonReentrant {
        balances[msg.sender] -= amount;
        bool sent = payable(msg.sender).send(amount);
        require(sent, "send failed");
    }

    function execute(address target, bytes calldata data) external nonReentrant {
        (bool ok, ) = target.call(data);
        require(ok, "execute failed");
    }

    function delegate(address impl, bytes memory data) public nonReentrant {
        (bool ok, ) = impl.delegatecall(data);
        require(ok, "delegatecall failed");
    }
}
