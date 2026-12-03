// SPDX-License-Identifier: MIT
pragma solidity >=0.6.0 <0.9.0;

interface IFeed {
    function read() external returns (uint256);
}

// G-03 s08: các ca CFG khó ngoài bộ fixture P-03. Số trong chú thích là id nút; đáp án ở s08_cfg_cases.expected.json.
contract S08 {
    uint256 public total;

    function nested(uint256 n) public {
        uint256 i = 0;                      // 1
        while (i < n) {                     // 2
            do {
                i++;                        // 3
                if (i == 5) continue;       // 4, 5: continue về điều kiện của do-while
                if (i > 9) break;           // 6, 7: break ra khỏi do-while, sang câu lệnh 9
            } while (i % 3 != 0);           // 8
            {
                total += i;                 // 9: khối đứng riêng được làm phẳng
            }
        }
        total = 0;                          // 10
    }

    function tryCases(IFeed feed) public returns (uint256) {
        try feed.read() returns (uint256 v) {   // 1: khối thành công rỗng
        } catch {
            return 0;                       // 2
        }
        if (total > 1) {                    // 3
            return 1;                       // 4
        } else {
            revert("no");                   // 5
        }
        total = 7;                          // 6: mã chết
    }

    function loops(uint256 n) public {
        for (uint256 i = 0; i < n; i++) {   // 1
            if (i == 2) continue;           // 2, 3: continue về phần đầu for
            if (i % 2 == 0) {               // 4
                total += 1;                 // 5
            } else {
                total += 2;                 // 6
            }
        }
        uint256 k = 0;                      // 7
        while (k < 3) k++;                  // 8, 9: thân không có ngoặc
        do {} while (k > 100);              // 10: thân rỗng
        if (n == 0) revert();               // 11, 12
    }

    function spin(uint256 n) public {
        total = n;                          // 1
        for (;;) {                          // 2: không điều kiện, không break
            total += 1;                     // 3
        }
    }
}
