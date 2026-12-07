// SPDX-License-Identifier: MIT
// Fixture của E-02 (baseline B0). Đáp án viết tay ở b0_cases.expected.json: [B0a, B0b] cho từng câu lệnh theo dòng.
pragma solidity ^0.8.0;

interface IToken {
    function transfer(address to, uint256 v) external returns (bool);
}

contract B0Cases {
    mapping(address => uint256) public balances;
    uint256 public total;
    bool public lastOk;
    IToken public token;

    event Paid(address who);

    // Kinh điển: gọi ra ngoài rồi mới ghi trạng thái.
    function classic() external {
        uint256 amount = balances[msg.sender];
        (bool ok, ) = msg.sender.call{value: amount}("");
        require(ok);
        balances[msg.sender] = 0;
    }

    // Checks-effects-interactions: ghi trước, gọi sau, không còn lệnh ghi nào sau lời gọi.
    function cei() external {
        uint256 amount = balances[msg.sender];
        balances[msg.sender] = 0;
        payable(msg.sender).transfer(amount);
    }

    // Vòng lặp: lệnh ghi đứng trước lời gọi trong thân vòng, nhưng từ lời gọi quay lại đầu vòng thì tới được nó.
    function loop(address[] calldata to) external {
        for (uint256 i = 0; i < to.length; i++) {
            total += 1;
            token.transfer(to[i], 1);
        }
    }

    // Lời gọi nằm trong điều kiện if; nhánh true ghi trạng thái.
    function inCondition(uint256 v) external {
        if (token.transfer(msg.sender, v)) {
            total -= v;
        }
    }

    // Không có lời gọi ra ngoài.
    function noCall(uint256 v) external {
        total = v;
    }

    // Sau lời gọi chỉ có phát sự kiện, không ghi trạng thái.
    function callThenEmit() external {
        token.transfer(msg.sender, 1);
        emit Paid(msg.sender);
    }

    // Chính câu lệnh gọi ra ngoài ghi trạng thái, nhưng B0b cần đường đi ít nhất một cạnh tới một lệnh ghi.
    function callAndWrite() external {
        lastOk = token.transfer(msg.sender, 1);
    }
}
