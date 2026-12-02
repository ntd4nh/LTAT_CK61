pragma solidity ^0.4.24;

// Fixture P-02 / F17 — cú pháp cũ chỉ có ở 0.4.x: .call.value(x)(), msg.sender.send / transfer
// (từ 0.5 msg.sender cần là address payable, từ 0.7 .call.value bị bỏ).
// Modifier kiểu OpenZeppelin 1.x (bool reentrancyLock).
// withdrawAll:      require(msg.sender.call.value(...)()) -> nhãn 1, low-level-call-value.
// withdrawSend:     lời gọi send nằm trong điều kiện if -> nhãn 1 ở phần đầu if.
// withdrawTransfer: msg.sender.transfer(...) -> nhãn 1, transfer.
// deposit:          không SBP -> neutral (unguarded_in_sbp_contract).

contract LegacyBank {
    mapping(address => uint256) public balances;
    bool private reentrancyLock = false;

    modifier nonReentrant() {
        require(!reentrancyLock);
        reentrancyLock = true;
        _;
        reentrancyLock = false;
    }

    function deposit() public payable {
        balances[msg.sender] += msg.value;
    }

    function withdrawAll() public nonReentrant {
        uint256 amount = balances[msg.sender];
        require(msg.sender.call.value(amount)());
        balances[msg.sender] = 0;
    }

    function withdrawSend(uint256 amount) public nonReentrant {
        balances[msg.sender] -= amount;
        if (!msg.sender.send(amount)) {
            balances[msg.sender] += amount;
        }
    }

    function withdrawTransfer(uint256 amount) public nonReentrant {
        balances[msg.sender] -= amount;
        msg.sender.transfer(amount);
    }
}
