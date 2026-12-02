// SPDX-License-Identifier: MIT
pragma solidity ^0.8.4;

interface IToken {
    function transfer(address to, uint256 amount) external returns (bool);
    function balanceOf(address who) external view returns (uint256);
}

// P-03 g14: call_kind và writes_state của từng câu lệnh
contract G14 {
    struct Account { uint256 credit; bool active; }
    mapping(address => Account) public accounts;
    uint256[] public history;
    uint256 public total;

    function settle(IToken token, address payable to, address impl, uint256 amt) public {
        uint256 bal = token.balanceOf(address(this));
        Account storage acc = accounts[to];
        acc.credit = bal;
        (bool ok, ) = to.call{value: amt}("");
        require(ok, "send failed");
        if (!token.transfer(to, amt)) {
            history.push(amt);
        }
        impl.delegatecall("");
        to.transfer(1);
        require(to.send(1), "send");
        delete accounts[to];
        history.pop();
        uint256 local = total;
        local += 1;
    }
}
