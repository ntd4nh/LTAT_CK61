# Thống kê biên dịch corpus (D-02)

Sinh bởi `python -m sbpvd.solidity.compile batch` (chạy lại `... report` để sinh lại từ `data/compiled/units.csv` và `status.csv`). Không sửa tay.

- Manifest: `data/manifest.csv`, sha256 `51bb7b05fd8b6fe766017b63fc4cb8fa8e0a2aade4fd0e2eed69161a0c0ffeb4`
- Phiên bản solc được phép: 0.4.24 … 0.8.34 (76 bản), thử tối đa 4 bản cho mỗi đơn vị, timeout 120 giây

## 1. Tổng quan theo nguồn

Đơn vị biên dịch = một tệp gốc cùng các tệp nó import. Tệp = một dòng của manifest.

| Nguồn | Đơn vị | Đơn vị ok | Tỷ lệ | Tệp | Tệp ok | Tỷ lệ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `sbp_dataset` | 8579 | 8434 | 98.3% | 63649 | 63081 | 99.1% |
| `smartbugs_wild` | 47398 | 45001 | 94.9% | 47398 | 45001 | 94.9% |
| **Tổng** | 55977 | 53435 | 95.5% | 111047 | 108082 | 97.3% |

## 2. Tỷ lệ biên dịch theo phiên bản

Đơn vị ok: theo phiên bản đã dùng. Đơn vị lỗi: theo phiên bản thử đầu tiên (cột `tried`). Đơn vị lỗi trước khi gọi solc (`unsupported_version`, `etherscan_json`, `missing_import`, `not_solidity`, …) ghi ở dòng cuối.

| Phiên bản nhỏ | Đơn vị | Ok | Tỷ lệ ok | Lỗi |
| --- | ---: | ---: | ---: | ---: |
| 0.4 | 42657 | 42103 | 98.7% | 554 |
| 0.5 | 3427 | 3426 | 100.0% | 1 |
| 0.6 | 2820 | 2814 | 99.8% | 6 |
| 0.7 | 1013 | 992 | 97.9% | 21 |
| 0.8 | 4131 | 4100 | 99.2% | 31 |
| (chưa gọi solc) | 1929 | 0 | 0.0% | 1929 |

Phiên bản cụ thể của các đơn vị ok (10 bản dùng nhiều nhất):

| Phiên bản | Đơn vị ok |
| --- | ---: |
| 0.4.26 | 40196 |
| 0.5.17 | 2727 |
| 0.6.12 | 2354 |
| 0.4.24 | 1271 |
| 0.8.34 | 1174 |
| 0.4.25 | 636 |
| 0.7.6 | 593 |
| 0.8.7 | 435 |
| 0.8.9 | 435 |
| 0.8.4 | 372 |

Số phiên bản phải thử:

| Số bản đã thử | Ok | Lỗi |
| ---: | ---: | ---: |
| 0 | 0 | 1929 |
| 1 | 53089 | 27 |
| 2 | 334 | 263 |
| 3 | 12 | 13 |
| 4 | 0 | 310 |

Đơn vị có `solc_hint` (phiên bản tác giả ghi): 6913; biên dịch được bằng đúng bản đó: 6815 (98.6%).

## 3. Lỗi theo loại

| Loại | Ý nghĩa | `sbp_dataset` | `smartbugs_wild` | Tổng |
| --- | --- | ---: | ---: | ---: |
| `unsupported_version` | pragma không khớp phiên bản solc nào được hỗ trợ (hoặc không đọc được pragma) | 12 | 1763 | 1775 |
| `syntax_error` | solc báo lỗi cú pháp (ParserError, SyntaxError, ScannerError, DocstringParsingError) | 2 | 308 | 310 |
| `type_error` | solc báo lỗi khai báo hoặc kiểu (DeclarationError, TypeError) | 52 | 223 | 275 |
| `etherscan_json` | tệp .sol thực ra là JSON nhiều tệp (định dạng Etherscan), không phải mã Solidity | 41 | 73 | 114 |
| `missing_import` | tệp được import không có trong thư mục của hợp đồng | 38 | 0 | 38 |
| `compiler_error` | lỗi khác của solc (lỗi nội bộ, không ra JSON, …) | 0 | 24 | 24 |
| `not_solidity` | tệp không phải Solidity (có dòng bắt đầu bằng #, thường là Vyper) | 0 | 6 | 6 |

Thông báo lỗi gặp nhiều nhất (bỏ tên tệp và số):

| Loại | Thông báo | Số đơn vị |
| --- | --- | ---: |
| `unsupported_version` | không phiên bản nào trong N…N thỏa pragma (…) | 1774 |
| `syntax_error` | ParserError: Expected ';' but got '}' | 273 |
| `etherscan_json` | nội dung là JSON nhiều tệp (Etherscan), không phải mã Solidity | 114 |
| `type_error` | TypeError: Division by zero. | 75 |
| `type_error` | TypeError: Uninitialized mapping. Mappings cannot be created dynamically, you have to assign them from a state variable. | 45 |
| `type_error` | TypeError: This type is only supported in the new experimental ABI encoder. Use "…" to enable the feature. | 21 |
| `type_error` | TypeError: Type literal_string "…" is not implicitly convertible to expected type address. | 21 |
| `compiler_error` | CompilerError: Compiler error (D:\Et\Workspace\solidity_N\libsolidity\codegen\LValue.cpp:N):Stack too deep, try removing | 15 |
| `type_error` | DeclarationError: Undeclared identifier. | 12 |
| `type_error` | TypeError: No matching declaration found after variable lookup. | 12 |
| `type_error` | TypeError: Member "…" not found or not visible after argument-dependent lookup in contract IController. | 11 |
| `compiler_error` | InternalCompilerError: Internal compiler error (D:\Et\Workspace\solidity_N\libsolidity\analysis\TypeChecker.cpp:N):Reque | 9 |
| `type_error` | DeclarationError: Identifier not found. | 9 |
| `type_error` | TypeError: Contract with internal constructor cannot be created directly. | 9 |
| `syntax_error` | ParserError: Unexpected trailing comma. | 9 |

`unsupported_version`: 1775 đơn vị, trong đó 1775 có pragma chỉ cho phép bản cũ hơn 0.4.24. Pragma gặp nhiều nhất:

| Pragma của đơn vị | Số đơn vị |
| --- | ---: |
| `0.4.18` | 434 |
| `0.4.19` | 314 |
| `0.4.21` | 239 |
| `0.4.23` | 198 |
| `0.4.15` | 161 |
| `0.4.20` | 122 |
| `0.4.11` | 107 |
| `0.4.16` | 54 |
| `0.4.8` | 27 |
| `0.4.17` | 15 |

Đơn vị lỗi mà không tệp nào có `pragma solidity` (thường là mã viết cho solc trước 0.4, hoặc không phải Solidity): `syntax_error` 290, `etherscan_json` 114, `type_error` 18, `not_solidity` 6, `compiler_error` 1.

## 4. Tệp sau khi gộp theo đơn vị

Tệp được import thuộc nhiều đơn vị; tệp `ok` nếu ít nhất một đơn vị chứa nó biên dịch được.

| Trạng thái | Loại lỗi | Số tệp |
| --- | --- | ---: |
| error | compiler_error | 24 |
| error | etherscan_json | 114 |
| error | missing_import | 226 |
| error | not_solidity | 6 |
| error | syntax_error | 330 |
| error | type_error | 490 |
| error | unsupported_version | 1775 |
| ok | — | 108082 |
