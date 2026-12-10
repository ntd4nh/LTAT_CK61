"""Ghép báo cáo tổng ``report/bao-cao.md`` (việc R-05).

Thứ tự ghép:

1. ``report/00-mo-dau.md`` — trang đầu, tóm tắt, cách đọc nhãn nguồn;
2. các phần ``report/01-*.md`` … ``report/05-*.md`` theo tên tệp;
3. ``report/90-doi-chieu-rubric.md`` — bảng đối chiếu rubric 1-3-5-1 (viết tay);
4. phụ lục sinh tự động:
   - **đóng góp của từng thành viên**, đọc nhật ký của ``plan/trang-thai-cong-viec.md`` và phân công cũ (chỉ còn là
     lịch sử) của ``plan/phan-cong-ban-dau.md``: người chính theo kế hoạch ban đầu, người thực hiện thật (dòng nhật
     ký "→ ✅ Xong"), những người khác cùng góp phần trước khi việc xong, và các lần sửa lỗi hay bổ sung sau đó;
   - **danh mục nguồn**, chép bảng nguồn S1, S2, … của ``docs/evidence-log.md`` mục 2 và thêm ``report/91-tai-lieu.md``;
   - **phần còn chờ**: mọi dấu "NHÁP", "(chưa chạy)", "(viết sau khi chạy)", … còn trong các phần.

``--check`` trả mã 1 nếu còn phần chờ (dùng trước khi xuất bản cuối). Tệp ``bao-cao.md`` do lệnh này sinh, không sửa tay;
sửa ở tệp phần rồi chạy lại::

    python -m sbpvd.scripts.build_report            # ghi report/bao-cao.md
    python -m sbpvd.scripts.build_report --check    # thêm: báo lỗi nếu còn phần chờ
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REPO = ROOT.parent

HEADER = "<!-- Tệp sinh bởi `python -m sbpvd.scripts.build_report`. Không sửa tay: sửa tệp phần trong report/ rồi chạy lại. -->"
PENDING = re.compile(r"NHÁP|\(chưa chạy\)|\(viết sau khi chạy|\(sau khi chạy|\(chờ[ )`]|[Cc]hờ E-05|[Cc]hờ `run_full`")
FENCE = re.compile(r"^\s*(```|~~~)")


class BuildError(RuntimeError):
    pass


@dataclass(frozen=True)
class Task:
    code: str
    name: str
    status: str


@dataclass(frozen=True)
class History:
    """Phân công cũ theo vai (``plan/phan-cong-ban-dau.md``): nhóm không còn chia vai, tệp chỉ để đọc nhật ký cũ."""
    members: dict[str, str]     # vai cũ → họ tên
    owners: dict[str, str]      # mã việc → vai cũ của người chính theo kế hoạch ban đầu
    milestones: list[tuple[str, str]]  # (từ dòng nhật ký, ghi chú)


_PIPE = re.compile(r"(?<!\\)\|")


def _cells(line: str) -> list[str]:
    return [c.strip() for c in _PIPE.split(line.strip().strip("|"))]


def _table_after(lines: list[str], heading: str) -> list[list[str]]:
    """Các dòng dữ liệu của bảng đầu tiên sau tiêu đề ``heading`` (bỏ dòng tiêu đề cột và dòng ``---``)."""
    try:
        i = next(k for k, ln in enumerate(lines) if ln.strip() == heading)
    except StopIteration as e:
        raise BuildError(f"không thấy mục {heading!r}") from e
    rows: list[list[str]] = []
    started = False
    for ln in lines[i + 1:]:
        if ln.startswith("## ") and started:
            break
        if ln.startswith("|"):
            started = True
            rows.append(_cells(ln))
        elif started:
            break
    return [r for r in rows[1:] if not set("".join(r)) <= set("-: ")]


def read_status(path: Path) -> tuple[list[Task], list[list[str]]]:
    """(việc cốt lõi, các dòng nhật ký) từ ``plan/trang-thai-cong-viec.md``. Cột của bảng việc tìm theo tên."""
    lines = path.read_text(encoding="utf-8").splitlines()
    i = next((k for k, ln in enumerate(lines) if ln.strip() == "## Việc cốt lõi"), None)
    head = next((_cells(ln) for ln in lines[(i or 0) + 1:] if ln.startswith("|")), []) if i is not None else []
    try:
        code, name, status = (head.index(c) for c in ("Mã", "Việc", "Trạng thái"))
    except ValueError as e:
        raise BuildError("bảng \"## Việc cốt lõi\" thiếu cột Mã, Việc hoặc Trạng thái") from e
    tasks = [Task(r[code], r[name], r[status]) for r in _table_after(lines, "## Việc cốt lõi") if len(r) > status]
    log = [r for r in _table_after(lines, "## Nhật ký bàn giao") if len(r) >= 4]
    return tasks, log


def read_history(path: Path) -> History:
    """Phân công cũ từ ``plan/phan-cong-ban-dau.md``."""
    if not path.exists():
        raise BuildError(f"thiếu {path.name}: cần để đọc các dòng nhật ký cũ ghi theo vai")
    lines = path.read_text(encoding="utf-8").splitlines()
    members = {r[0]: r[1] for r in _table_after(lines, "## Thành viên") if len(r) >= 2 and r[1]}
    owners = {r[0]: r[2] for r in _table_after(lines, "## Người chính theo kế hoạch ban đầu") if len(r) >= 3}
    milestones = [(r[0], r[1]) for r in _table_after(lines, "## Mốc") if len(r) >= 2]
    return History(members, owners, milestones)


_ROLE = re.compile(r"\b([ABC]) – ")


def plain(who: str, members: dict[str, str]) -> str:
    """Bỏ ký hiệu vai cũ khi in: "B – Trường (làm thay C – Danh)" → "Trường (làm thay Danh)"; "C" → "Danh"."""
    who = who.strip()
    return members.get(who, _ROLE.sub("", who))


def performer(who: str, members: dict[str, str]) -> str:
    """Họ tên người thực hiện của một dòng nhật ký (phần trước dấu ngoặc)."""
    return plain(who, members).split("(")[0].strip()


def contribution_md(history: History, tasks: list[Task], log: list[list[str]]) -> str:
    members = history.members
    done_by: dict[str, str] = {}
    later: dict[str, list[str]] = {}
    helpers: dict[str, list[str]] = {}
    for r in log:
        code, change, who = r[1], r[2], r[3]
        if "→ ✅" in change:
            done_by[code] = who
        elif code in done_by and ("sửa lỗi" in change or "bổ sung" in change):
            later.setdefault(code, []).append(f"{change.replace('✅ ', '').strip('() ')}: {plain(who, members)}")
        else:
            name = performer(who, members)
            if name and name not in helpers.setdefault(code, []):
                helpers[code].append(name)
    who_done = {c: performer(w, members) for c, w in done_by.items()}
    others = {t.code: [h for h in helpers.get(t.code, []) if h != who_done.get(t.code)] for t in tasks}
    owner = lambda c: members.get(history.owners.get(c, ""), "—")  # noqa: E731
    out = ["| Mã | Việc | Người chính (kế hoạch ban đầu) | Người thực hiện | Cùng góp phần | Trạng thái | "
           "Sửa lỗi, bổ sung sau |",
           "| --- | --- | --- | --- | --- | --- | --- |"]
    for t in tasks:
        done = plain(done_by[t.code], members) if t.code in done_by else "—"
        out.append(f"| {t.code} | {t.name} | {owner(t.code)} | {done} | {', '.join(others[t.code]) or '—'} | "
                   f"{t.status} | {'; '.join(later.get(t.code, [])) or '—'} |")
    out += ["", "| Thành viên | Việc chính theo kế hoạch ban đầu | Việc đã ✅ do người này thực hiện | "
            "Trong đó làm thay người khác | Việc có góp phần nhưng người khác đóng hoặc chưa xong |",
            "| --- | ---: | ---: | ---: | ---: |"]
    for v in sorted(members):
        name = members[v]
        own = sum(owner(t.code) == name for t in tasks)
        mine = [c for c, w in who_done.items() if w == name]
        instead = [c for c in mine if "làm thay" in done_by[c] or "làm hộ" in done_by[c]]
        helped = sum(name in others[t.code] for t in tasks)
        out.append(f"| {name} | {own} | {len(mine)} | {len(instead)} | {helped} |")
    return "\n".join(out) + "\n"


def milestone_md(history: History) -> str:
    return " ".join(f"Từ dòng nhật ký #{n} trở đi: {note.rstrip('.')}." for n, note in history.milestones)


def sources_md(evidence: Path, extra: Path | None) -> str:
    lines = evidence.read_text(encoding="utf-8").splitlines()
    rows = _table_after(lines, "## 2. Danh mục nguồn")
    out = ["| Mã | Nguồn | Loại |", "| --- | --- | --- |"]
    out += [f"| {r[0]} | {r[1]} | {r[2]} |" for r in rows if len(r) >= 3]
    text = "\n".join(out) + "\n"
    if extra is not None and extra.exists():
        text += "\n" + extra.read_text(encoding="utf-8").strip() + "\n"
    return text


def pending(parts: list[Path]) -> list[str]:
    """``tệp:dòng: nội dung`` của mọi dấu còn chờ, bỏ qua khối mã."""
    found = []
    for p in parts:
        inside = False
        for n, ln in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if FENCE.match(ln):
                inside = not inside
                continue
            if not inside and PENDING.search(ln):
                found.append(f"{p.name}:{n}: {ln.strip()[:100]}")
    return found


def parts_of(report_dir: Path) -> list[Path]:
    head = report_dir / "00-mo-dau.md"
    body = sorted(p for p in report_dir.glob("0[1-9]-*.md"))
    rubric = report_dir / "90-doi-chieu-rubric.md"
    missing = [p.name for p in (head, rubric) if not p.exists()]
    if missing or not body:
        raise BuildError(f"thiếu tệp trong {report_dir}: {', '.join(missing) or '01-…'}")
    return [head, *body, rubric]


def build(report_dir: Path, status: Path, evidence: Path, out: Path,
          history: Path | None = None) -> tuple[str, list[str]]:
    """``history`` mặc định là ``phan-cong-ban-dau.md`` cạnh tệp trạng thái."""
    parts = parts_of(report_dir)
    tasks, log = read_status(status)
    hist = read_history(history or status.with_name("phan-cong-ban-dau.md"))
    left = pending(parts)
    chunks = [HEADER, ""]
    for p in parts:
        chunks += [p.read_text(encoding="utf-8").rstrip(), ""]
    chunks += ["# Phụ lục A. Đóng góp của từng thành viên", "",
               "Sinh từ nhật ký của `plan/trang-thai-cong-viec.md` và phân công ban đầu ở `plan/phan-cong-ban-dau.md`. "
               "\"Người thực hiện\" lấy từ dòng nhật ký chuyển việc sang ✅; \"làm thay\" nghĩa là người đó làm việc mà "
               "kế hoạch ban đầu giao cho thành viên khác. \"Cùng góp phần\" là những người khác có dòng nhật ký của việc "
               "đó (bắt đầu, làm trước, bổ sung) trước khi việc xong. " + milestone_md(hist) + " "
               "Phần AI agent hỗ trợ ghi ở mục 8 của từng báo cáo việc trong `plan/bao-cao-viec/`.", "",
               contribution_md(hist, tasks, log),
               "# Phụ lục B. Danh mục nguồn", "",
               "Bảng nguồn chép từ sổ căn cứ (`implement/docs/evidence-log.md`, mục 2). Mã TL-xx, NTC-xx, CXM-xx trong "
               "báo cáo tra ở mục 3, 4 và 10 của sổ, kèm đoạn trích nguyên văn.", "",
               sources_md(evidence, report_dir / "91-tai-lieu.md"),
               "# Phụ lục C. Phần còn chờ", ""]
    chunks += ([f"- `{x}`" for x in left] if left else ["Không còn phần nào chờ."]) + [""]
    text = "\n".join(chunks)
    out.write_text(text, encoding="utf-8", newline="\n")
    return text, left


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Ghép báo cáo tổng report/bao-cao.md (R-05).")
    ap.add_argument("--report-dir", type=Path, default=ROOT / "report")
    ap.add_argument("--status", type=Path, default=REPO / "plan" / "trang-thai-cong-viec.md")
    ap.add_argument("--evidence", type=Path, default=ROOT / "docs" / "evidence-log.md")
    ap.add_argument("--history", type=Path, default=None,
                    help="phân công cũ (lịch sử); mặc định phan-cong-ban-dau.md cạnh tệp --status")
    ap.add_argument("--out", type=Path, default=None, help="mặc định <report-dir>/bao-cao.md")
    ap.add_argument("--check", action="store_true", help="trả mã 1 nếu còn phần chờ")
    args = ap.parse_args(argv)
    out = args.out or args.report_dir / "bao-cao.md"
    try:
        text, left = build(args.report_dir, args.status, args.evidence, out, args.history)
    except BuildError as e:
        print(f"[LỖI] {e}")
        return 2
    print(f"[OK] {out.name}: {len(text.splitlines())} dòng; còn {len(left)} chỗ chờ")
    for x in left:
        print(f"  - {x}")
    return 1 if args.check and left else 0


if __name__ == "__main__":
    sys.exit(main())
