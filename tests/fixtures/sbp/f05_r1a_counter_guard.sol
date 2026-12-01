// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// Fixture P-02 / F05 — R1a dạng bộ đếm (kiểu OpenZeppelin 2.x): tăng bộ đếm trước "_",
// so sánh lại sau "_". Lời gọi lồng nhau làm bộ đếm thay đổi nên lời gọi ngoài cùng bị revert.
// redeem: được bảo vệ -> nhãn 1 ở câu lệnh gọi asset.transfer.
// previewRedeem: view, không SBP -> neutral (unguarded_in_sbp_contract).

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
}

contract ShareVault {
    uint256 private _guardCounter = 1;
    IERC20 public asset;
    uint256 public pricePerShare = 2;
    mapping(address => uint256) public shares;

    constructor(IERC20 _asset) public {
        asset = _asset;
    }

    modifier nonReentrant() {
        _guardCounter += 1;
        uint256 localCounter = _guardCounter;
        _;
        require(localCounter == _guardCounter, "ReentrancyGuard: reentrant call");
    }

    function previewRedeem(uint256 amount) public view returns (uint256) {
        return amount * pricePerShare;
    }

    function redeem(uint256 amount) public nonReentrant {
        require(shares[msg.sender] >= amount, "shares");
        asset.transfer(msg.sender, amount * pricePerShare);
        shares[msg.sender] -= amount;
    }
}
