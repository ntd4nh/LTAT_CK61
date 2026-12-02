// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// Fixture P-02 / F08 — R1b dạng "if (khóa) revert" với biến khóa kiểu uint.
// flashLoan: được bảo vệ -> strip-R1b xóa câu lệnh if, mutex = 1 và mutex = 0.
//            token.transfer và borrower.onLoan mang nhãn 1; hai lời gọi balanceOf (view) mang nhãn 0.
// batchPay:  đặt và mở khóa nhưng KHÔNG kiểm tra -> không phải R1b (no_lock_check)
//            -> neutral (unguarded_in_sbp_contract).

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
    function balanceOf(address account) external view returns (uint256);
}

interface IBorrower {
    function onLoan(uint256 amount) external;
}

contract FlashLender {
    uint256 private mutex;
    IERC20 public token;

    constructor(IERC20 _token) public {
        token = _token;
    }

    function flashLoan(IBorrower borrower, uint256 amount) public {
        if (mutex == 1) {
            revert("busy");
        }
        mutex = 1;
        uint256 before = token.balanceOf(address(this));
        token.transfer(address(borrower), amount);
        borrower.onLoan(amount);
        require(token.balanceOf(address(this)) >= before, "not repaid");
        mutex = 0;
    }

    function batchPay(address to, uint256 amount) public {
        mutex = 1;
        token.transfer(to, amount);
        mutex = 0;
    }
}
