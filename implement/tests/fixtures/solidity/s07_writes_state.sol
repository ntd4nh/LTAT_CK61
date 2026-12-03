// SPDX-License-Identifier: MIT
pragma solidity >=0.6.0 <0.9.0;

// G-02 s07: các ca khó của writes_state (đặc tả P-03 mục 6.2). Số ở cuối dòng là id nút, T/F là giá trị mong đợi.
contract S07 {
    struct Pos { uint256 amount; uint256[] marks; }
    uint256 public a;
    uint256 public b;
    mapping(address => Pos) public positions;
    uint256 public counter;

    function cases(uint256 x) public {
        (a, b) = (x, x + 1);                        // 1 T: tuple có biến trạng thái
        uint256 c;                                  // 2 F
        (c, ) = (x, 0);                             // 3 F: tuple chỉ có biến cục bộ
        Pos storage p = positions[msg.sender];      // 4 F: khai báo con trỏ storage chưa phải là ghi
        p.marks.push(x);                            // 5 T: push qua con trỏ storage
        Pos memory m = Pos(x, new uint256[](0));    // 6 F
        m.amount = x;                               // 7 F: ghi vào memory
        delete m;                                   // 8 F: delete biến memory
        while (counter++ < 3) {                     // 9 T: phần đầu có ghi trạng thái
            c += 1;                                 // 10 F
        }
        _bump(p);                                   // 11 F: không xét lời gọi hàm nội bộ
        for (uint256 i = 0; i < x; a++) {           // 12 T: phần cập nhật của for ghi a
            break;                                  // 13 F
        }
    }

    function _bump(Pos storage q) internal {
        q.amount += 1;                              // 1 T: tham số storage
    }
}
