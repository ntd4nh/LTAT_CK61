pragma solidity ^0.4.24;
contract Broken {
    mapping(address => uint) balances;
    function withdraw(uint amount) public {
        require(balances[msg.sender] >= amount);
        msg.sender.call.value(amount)();
        balances[msg.sender] -= amount;
    
    function ok() public {
        msg.sender.send(1);
    }
}
