// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

interface IToken {
    function transfer(address to, uint256 amount) external returns (bool);
}

// Demo 4: câu lệnh trải nhiều dòng, chú thích tiếng Việt và emoji 🚀 — kiểm tra tô sáng đúng dòng.
contract Distributor {
    IToken public token;
    mapping(address => uint256) public owed;

    constructor(IToken _token) {
        token = _token;
    }

    // Trả phần thưởng — ghi chú có dấu: ă â đ ê ô ơ ư
    function pay(address to) external {
        uint256 amount = owed[to]; /* số tiền 🙂 */
        bool ok = token.transfer(
            to,
            amount
        );
        require(ok, "transfer failed");
        owed[to] = 0;
    }
}
