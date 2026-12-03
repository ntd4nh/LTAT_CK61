// SPDX-License-Identifier: MIT
pragma solidity >=0.4.24 <0.9.0;

// G-01 s05: xuống dòng CRLF, thụt lề bằng tab, chú thích Unicode đứng trước câu lệnh trên cùng dòng.
contract S05 {
	uint256 public total;
	mapping(address => uint256) public paid;

	function add(uint256 x) public returns (uint256) {
		/* bước 1 — cộng dồn 🚀 */ total += x;
		uint256 y = /* giá trị 🙂 */ x * 2;	// tab trước chú thích
		if (y > 10) { /* nhánh lớn — ổn */ paid[msg.sender] = y; }
		paid[msg.sender] =
			paid[msg.sender] + /* ✓ */ 1;
		return total;
	}
}
