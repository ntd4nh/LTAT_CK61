# Đầu ra SmartCheck ghi sẵn (X-08)

Dùng cho `tests/test_smartcheck_baseline.py`, để test bộ đọc đầu ra mà không cần Java hay SmartCheck.

- `a_v04.sol`, `d_syntax_error.sol`: hợp đồng nhóm tự viết (d thiếu một dấu `}` sau `withdraw`).
- `7b02010-*.out.txt`: đầu ra của SmartCheck dựng từ commit `7b02010c…` (`java -jar smartcheck-7b02010.jar -p <tệp>`,
  JDK 8u514). Bản này không in lỗi cú pháp nào (tệp `d` cho đầu ra như tệp hợp lệ).
- `npm-2.0.1-*.txt`: đầu ra của jar trong gói npm `@smartdec/smartcheck@2.0.1`. Tệp `d` in lỗi cú pháp ANTLR ra stderr
  (`*.stderr.txt`, mỗi dòng cắt còn 200 ký tự).

Đường dẫn tuyệt đối trên máy chạy đã được thay bằng tên tệp hoặc `<tools>`. Không chứa mã hay tệp luật của SmartCheck.
