// SPDX-License-Identifier: MIT
pragma solidity >=0.6.12 <0.9.0;

// Fixture P-02 / F16 — hàm bọc (Address.sendValue, SafeERC20.safeTransfer) và try/catch.
// Chỉ biên dịch được từ 0.6.x (try/catch, call{value: ...}).
// payEth:   to.sendValue(...) -> nhãn 1, call_kind wrapper.
// payToken: token.safeTransfer(...) -> nhãn 1, call_kind wrapper.
// tryPay:   lời gọi trong phần đầu try -> nhãn 1 ở nút phần đầu try; câu lệnh trong thân nhãn 0.
// Hàm trong library bị loại khỏi tập mẫu (in_library).

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
}

library Address {
    function sendValue(address payable recipient, uint256 amount) internal {
        require(address(this).balance >= amount, "Address: insufficient balance");
        (bool success, ) = recipient.call{value: amount}("");
        require(success, "Address: unable to send value");
    }
}

library SafeERC20 {
    function safeTransfer(IERC20 token, address to, uint256 value) internal {
        require(token.transfer(to, value), "SafeERC20: transfer failed");
    }
}

contract Treasury {
    using Address for address payable;
    using SafeERC20 for IERC20;

    uint256 private constant _NOT_ENTERED = 1;
    uint256 private constant _ENTERED = 2;
    uint256 private _status = _NOT_ENTERED;
    IERC20 public token;
    uint256 public paid;
    uint256 public failures;

    constructor(IERC20 _token) public {
        token = _token;
    }

    modifier nonReentrant() {
        require(_status != _ENTERED, "ReentrancyGuard: reentrant call");
        _status = _ENTERED;
        _;
        _status = _NOT_ENTERED;
    }

    function payEth(address payable to, uint256 amount) external nonReentrant {
        to.sendValue(amount);
    }

    function payToken(address to, uint256 amount) external nonReentrant {
        token.safeTransfer(to, amount);
        paid += amount;
    }

    function tryPay(address to, uint256 amount) external nonReentrant {
        try token.transfer(to, amount) returns (bool ok) {
            if (ok) {
                paid += amount;
            }
        } catch {
            failures += 1;
        }
    }
}
