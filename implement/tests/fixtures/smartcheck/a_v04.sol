pragma solidity ^0.4.24;
contract Bank {
    mapping(address => uint) balances;
    function withdraw(uint amount) public {
        require(balances[msg.sender] >= amount);
        msg.sender.call.value(amount)();
        balances[msg.sender] -= amount;
    }
    function w2(uint a) public {
        require(msg.sender.call.value(a)());
        msg.sender.send(a);
        if (!msg.sender.send(a)) { revert(); }
        address(this).delegatecall(bytes4(keccak256("f()")));
    }
}
