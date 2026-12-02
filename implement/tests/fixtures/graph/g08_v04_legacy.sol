pragma solidity ^0.4.24;

// P-03 g08: cú pháp cũ của 0.4.x
contract G08 {
    mapping(address => uint256) public balances;
    uint256 public lastTime;
    event Paid(address to, uint256 amount);

    function pay(uint256 amount) public {
        if (balances[msg.sender] < amount) throw;
        msg.sender.call.value(amount)();
        balances[msg.sender] -= amount;
        Paid(msg.sender, amount);
        lastTime = now;
        msg.sender.transfer(1);
    }
}
