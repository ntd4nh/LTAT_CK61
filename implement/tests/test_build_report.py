"""R-05: ghép báo cáo tổng, bảng đóng góp từ nhật ký, danh mục nguồn, phần còn chờ (không cần data/)."""

from __future__ import annotations

from pathlib import Path

import pytest

from sbpvd.scripts import build_report as B

STATUS = """# Trạng thái công việc

## Người làm

Nhóm không chia vai.

## Việc cốt lõi

| Mã | Việc | Cần xong trước | Đợt | Trạng thái | Báo cáo |
| --- | --- | --- | --- | --- | --- |
| P-01 | Sổ căn cứ | — | 1 | ✅ Xong | [P-01](x) |
| P-03 | Đặc tả đồ thị | — | 1 | ✅ Xong | [P-03](x) |
| D-06 | Chia tập | P-01 | 5 | ✅ Xong | [D-06](x) |
| E-04 | Thực nghiệm | D-06 | 8 | 🟦 Đang làm | — |

## Việc mở rộng

| Mã | Việc | Cần xong trước | Đợt | Trạng thái | Báo cáo |
| --- | --- | --- | --- | --- | --- |
| X-01 | So GNN | E-04 | 11 | ⬜ Chưa sẵn sàng | — |

## Nhật ký bàn giao

| # | Mã | Thay đổi | Người thực hiện | Commit | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| 1 | P-01 | 🟦 → ✅ Xong | A – Nhi | — | |
| 2 | P-03 | 🟦 → ✅ Xong | C – Danh (làm hộ B – Trường) | — | |
| 3 | D-06 | 🟦 → ✅ Xong | B – Trường (làm thay C – Danh) | — | lệch \\|ΔF1\\| vẫn là một ô |
| 4 | P-01 | sửa lỗi | B – Trường | — | |
| 5 | P-03 | ✅ (bổ sung) | B – Trường | — | |
| 6 | E-04 | 🟦 (gộp phần không cần số liệu) | B – Trường (làm thay C – Danh) | — | |
| 7 | E-04 | 🟦 (có số liệu) | Danh | — | |
"""

HISTORY = """# Phân công ban đầu (lịch sử)

## Thành viên

| Vai cũ | Họ tên | Trụ cột theo kế hoạch ban đầu |
| --- | --- | --- |
| A | Nhi | Dữ liệu |
| B | Trường | Đồ thị |
| C | Danh | Mô hình |

## Mốc

| Từ dòng nhật ký | Ghi chú |
| --- | --- |
| 7 | Mọi việc làm trên máy của Danh |

## Người chính theo kế hoạch ban đầu

| Mã | Việc | Người chính | Loại |
| --- | --- | --- | --- |
| P-01 | Sổ căn cứ | A | cốt lõi |
| P-03 | Đặc tả đồ thị | B | cốt lõi |
| D-06 | Chia tập | C | cốt lõi |
| E-04 | Thực nghiệm | C | cốt lõi |
| X-01 | So GNN | C | mở rộng |
"""

EVIDENCE = """# Sổ căn cứ

## 2. Danh mục nguồn

| Mã | Nguồn | Loại | Ghi chú |
| --- | --- | --- | --- |
| S1 | `docs/paper.pdf` | Bài báo | Bản in |
| S5 | <https://example.org/sbp> | Dữ liệu của tác giả | Không có giấy phép |

## 3. Căn cứ theo bài báo [TL]
"""


def _setup(tmp: Path, *, draft: bool = True) -> tuple[Path, Path, Path]:
    rep = tmp / "report"
    rep.mkdir()
    (rep / "00-mo-dau.md").write_text("# Báo cáo\n\nMở đầu.\n", encoding="utf-8")
    (rep / "01-boi-canh.md").write_text("# 1. Bối cảnh\n\n```text\n(chưa chạy) trong khối mã thì bỏ qua\n```\n",
                                        encoding="utf-8")
    body = "# 4. Mô hình\n\n" + ("<!-- AUTO:main -->\n(chưa chạy)\n<!-- /AUTO:main -->\n\n**Nhận xét:** (viết sau khi chạy)\n"
                                 if draft else "Bảng đã điền.\n")
    (rep / "04-mo-hinh.md").write_text(body, encoding="utf-8")
    (rep / "90-doi-chieu-rubric.md").write_text("# Đối chiếu tiêu chí chấm\n", encoding="utf-8")
    (rep / "91-tai-lieu.md").write_text("**Công trình khác.** Tai và cộng sự (2015).\n", encoding="utf-8")
    status, evidence = tmp / "status.md", tmp / "evidence.md"
    status.write_text(STATUS, encoding="utf-8")
    (tmp / "phan-cong-ban-dau.md").write_text(HISTORY, encoding="utf-8")
    evidence.write_text(EVIDENCE, encoding="utf-8")
    return rep, status, evidence


def test_parts_in_order_and_generated_appendices(tmp_path):
    rep, status, evidence = _setup(tmp_path)
    text, left = B.build(rep, status, evidence, rep / "bao-cao.md")
    assert text.startswith(B.HEADER) and (rep / "bao-cao.md").read_text(encoding="utf-8") == text
    order = [text.index(h) for h in ("# Báo cáo", "# 1. Bối cảnh", "# 4. Mô hình", "# Đối chiếu tiêu chí chấm",
                                     "# Phụ lục A.", "# Phụ lục B.", "# Phụ lục C.")]
    assert order == sorted(order)
    # Đóng góp: người chính lấy từ phân công ban đầu, người thực hiện từ dòng "→ ✅", sửa lỗi và bổ sung ghi riêng,
    # người khác có dòng nhật ký trước khi xong ghi ở "Cùng góp phần"; ký hiệu vai cũ (A –, B –, C –) không in ra
    contrib = text.split("# Phụ lục A.")[1].split("# Phụ lục B.")[0]
    assert "| P-01 | Sổ căn cứ | Nhi | Nhi | — | ✅ Xong | sửa lỗi: Trường |" in contrib
    assert "| P-03 | Đặc tả đồ thị | Trường | Danh (làm hộ Trường) | — | ✅ Xong | bổ sung: Trường |" in contrib
    assert "| D-06 | Chia tập | Danh | Trường (làm thay Danh) | — | ✅ Xong | — |" in contrib
    assert "| E-04 | Thực nghiệm | Danh | — | Trường, Danh | 🟦 Đang làm | — |" in contrib
    assert "X-01" not in contrib  # chỉ việc cốt lõi
    assert "| Nhi | 1 | 1 | 0 | 0 |" in contrib
    assert "| Trường | 1 | 1 | 1 | 1 |" in contrib
    assert "| Danh | 2 | 1 | 1 | 1 |" in contrib
    assert "Từ dòng nhật ký #7 trở đi: Mọi việc làm trên máy của Danh." in contrib
    assert not any(f"{v} – " in contrib for v in "ABC")
    # Danh mục nguồn: bảng S của sổ căn cứ + tệp 91
    assert "| S5 | <https://example.org/sbp> | Dữ liệu của tác giả |" in text and "Tai và cộng sự (2015)" in text
    # Phần còn chờ: hai dấu ở phần 4, không tính dấu trong khối mã
    assert len(left) == 2 and all(x.startswith("04-mo-hinh.md:") for x in left)


def test_check_exit_codes(tmp_path, capsys):
    rep, status, evidence = _setup(tmp_path)
    args = ["--report-dir", str(rep), "--status", str(status), "--evidence", str(evidence)]
    assert B.main(args) == 0
    assert B.main(args + ["--check"]) == 1
    assert "còn 2 chỗ chờ" in capsys.readouterr().out
    (rep / "04-mo-hinh.md").write_text("# 4. Mô hình\n\nBảng đã điền.\n", encoding="utf-8")
    assert B.main(args + ["--check"]) == 0
    assert "Không còn phần nào chờ." in (rep / "bao-cao.md").read_text(encoding="utf-8")


def test_missing_rubric_is_an_error(tmp_path):
    rep, status, evidence = _setup(tmp_path)
    (rep / "90-doi-chieu-rubric.md").unlink()
    with pytest.raises(B.BuildError, match="90-doi-chieu-rubric.md"):
        B.build(rep, status, evidence, tmp_path / "out.md")
    assert B.main(["--report-dir", str(rep), "--status", str(status), "--evidence", str(evidence)]) == 2


def test_missing_history_is_an_error(tmp_path):
    rep, status, evidence = _setup(tmp_path)
    (tmp_path / "phan-cong-ban-dau.md").unlink()
    with pytest.raises(B.BuildError, match="phan-cong-ban-dau.md"):
        B.build(rep, status, evidence, tmp_path / "out.md")


def test_builds_from_the_real_repository(tmp_path):
    """Chạy trên tệp thật của repo (chỉ đọc), ghi ra thư mục tạm."""
    text, _ = B.build(B.ROOT / "report", B.REPO / "plan" / "trang-thai-cong-viec.md",
                      B.ROOT / "docs" / "evidence-log.md", tmp_path / "bao-cao.md")
    for title in ("# 1. Bối cảnh", "# 2. Xây dữ liệu", "# 3. Biểu diễn mã", "# 4. Mô hình SS-GNN", "# 5. Kết luận"):
        assert title in text
    contrib = text.split("# Phụ lục A.")[1].split("# Phụ lục B.")[0]
    assert contrib.count("\n| P-0") >= 5 and "| S1 |" in text
    # nhật ký cũ ghi theo vai vẫn đọc được, nhưng không in ký hiệu vai; mốc chuyển sang máy của Danh có trong lời dẫn
    assert "Trường" in contrib and "Danh" in contrib and "Nhi" in contrib
    assert not any(f"{v} – " in contrib for v in "ABC")
    assert "Từ dòng nhật ký #93 trở đi" in contrib
