// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// Fixture P-02 / F06 — R1a định nghĩa ở hợp đồng cha, dùng ở hợp đồng con; nhiều hàm cùng được bảo vệ.
// Bộ nhận diện phải giải referencedDeclaration của ModifierInvocation sang hợp đồng cha.
// withdrawTo: nhãn 1 ở vault.pay(...).
// sweep: balanceOf là lời gọi view -> nhãn 0; transfer -> nhãn 1.
// totalHeld: view, không SBP -> neutral (unguarded_in_sbp_contract).

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
    function balanceOf(address account) external view returns (uint256);
}

interface IPayer {
    function pay(address to, uint256 amount) external;
}

contract ReentrancyGuard {
    bool private _locked;

    modifier nonReentrant() {
        require(!_locked, "ReentrancyGuard: reentrant call");
        _locked = true;
        _;
        _locked = false;
    }
}

contract Bank is ReentrancyGuard {
    address public owner;
    uint256 public held;
    mapping(address => uint256) public credit;

    constructor() public {
        owner = msg.sender;
    }

    function withdrawTo(IPayer vault, uint256 amount) external nonReentrant {
        require(credit[msg.sender] >= amount, "credit");
        vault.pay(msg.sender, amount);
        credit[msg.sender] -= amount;
    }

    function sweep(IERC20 t) public nonReentrant {
        uint256 bal = t.balanceOf(address(this));
        t.transfer(owner, bal);
    }

    function totalHeld() public view returns (uint256) {
        return held;
    }
}
