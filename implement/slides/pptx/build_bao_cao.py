# -*- coding: utf-8 -*-
"""
Dựng bộ slide báo cáo cuối kỳ (PPTX) theo template UIT Lab ở slide_template/pptx.

    python implement/slides/pptx/build_bao_cao.py

Dùng lại lớp Deck của slide_template/pptx/build_pptx.py nên giao diện giống hệt template.
Nội dung lấy từ các slide Marp (implement/slides/0N-*.md) và báo cáo (implement/report/0N-*.md).
Ô giữ chỗ ‹…› (chữ cam nghiêng) là số liệu chờ lần chạy chính thức run_full, hoặc thông tin nhóm cần điền.
Cần: python-pptx, Pillow, PyMuPDF; font Montserrat (slide_template/fonts).
"""
import re
import sys
from pathlib import Path

from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "slide_template" / "pptx"))
import build_pptx as T  # noqa: E402
from build_pptx import C, FONT, MARGIN, W, H, Deck, rect, tint, textbox  # noqa: E402

OUT = HERE / "bao-cao-cuoi-ky.pptx"
CODE = "Consolas"
ROUND = MSO_SHAPE.ROUNDED_RECTANGLE
L, R = MARGIN, W - MARGIN          # lề trái, lề phải
CW = R - L                          # bề rộng vùng nội dung
C2 = 6.85                           # x của cột thứ hai (như template)

SHORT = "Phát hiện reentrancy mức câu lệnh"
GROUP = "Nhóm ‹số›"
NHI, TRUONG, DANH = "Nhi", "Trường", "Danh"


# --------------------------------------------------------------- chữ: thêm `mã` vào cú pháp của template
TOKEN = re.compile(r"(\*\*[^*]+\*\*|‹[^›]+›|`[^`]+`)")


def add_runs(par, text, size, color="ink", bold=False, ph="orange"):
    """**đậm**, ‹ô giữ chỗ› (cam nghiêng), `mã` (Consolas). **‹…›** là ô giữ chỗ in đậm."""
    col = C[color] if isinstance(color, str) else color
    for part in TOKEN.split(text):
        if not part:
            continue
        if part.startswith("**"):
            add_runs(par, part[2:-2], size, color, True, ph)
            continue
        run = par.add_run()
        f = run.font
        f.name, f.size, f.bold = FONT, Pt(size), bold
        if part.startswith("‹"):
            run.text, f.italic, f.color.rgb = part, True, C[ph]
        elif part.startswith("`"):
            run.text, f.name, f.color.rgb = part[1:-1], CODE, col
        else:
            run.text, f.color.rgb = part, col


T.add_runs = add_runs   # textbox, box, table của template gọi qua tên này


def note(s, text):
    s.notes_slide.notes_text_frame.text = text


def arrow(s, x1, y1, x2, y2, color="grey", width=1.75, head=True):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = C[color]
    c.line.width = Pt(width)
    if head:
        end = c.line._get_or_add_ln().makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"})
        c.line._get_or_add_ln().append(end)
    return c


def lines_box(s, x, y, w, h, lines, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, spacing=1, ph="orange"):
    """Hộp chữ nhiều dòng, mỗi dòng (text, size, color, font) riêng."""
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for m in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, m, Inches(0.04))
    for i, (text, size, color, font) in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(spacing)
        add_runs(p, text, size, color, ph=ph)
        if font:
            for r in p.runs:
                r.font.name = font
    return tb


def node(s, x, y, w, h, color, title, sub=None, tsize=15, ssize=13, sub_font=None, strong=False):
    """Khối của sơ đồ: nền nhạt, viền màu, tên đậm, dòng phụ nhỏ."""
    rect(s, x, y, w, h, fill=C[color] if strong else tint(color, 0.12), line=C[color], shape=ROUND, lw=1.5)
    tc, sc = ("white", "white") if strong else (color, "ink")
    lines = [(f"**{title}**", tsize, tc, None)]
    if sub:
        lines += [(t, ssize, sc, sub_font) for t in ([sub] if isinstance(sub, str) else sub)]
    lines_box(s, x + 0.06, y + 0.04, w - 0.12, h - 0.08, lines, ph="white" if strong else "orange")


def code(s, x, y, w, h, lines, size=15, caption=None):
    """Khối mã nền tối. lines: chuỗi, hoặc (chuỗi, màu) để tô một dòng."""
    rect(s, x, y, w, h, fill=C["navy"], shape=ROUND, lw=1.0).adjustments[0] = 0.04
    tb = s.shapes.add_textbox(Inches(x + 0.18), Inches(y + 0.12), Inches(w - 0.36), Inches(h - 0.24))
    tf = tb.text_frame
    tf.word_wrap = False
    first = True
    if caption:
        p = tf.paragraphs[0]
        add_runs(p, caption, 13, "sky")
        p.space_after = Pt(6)
        first = False
    for ln in lines:
        text, col = (ln, None) if isinstance(ln, str) else ln
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.space_after = Pt(1)
        r = p.add_run()
        r.text = text if text else " "
        f = r.font
        f.name, f.size = CODE, Pt(size)
        f.color.rgb = C[col] if col else tint("light", 1.0)
        f.bold = bool(col) and col != "grey"


def caption(s, x, y, w, text, size=15, color="grey", h=0.45):
    textbox(s, x, y, w, h, text, size=size, color=color)


# --------------------------------------------------------------- bộ slide: chân trang theo người trình bày
class Report(Deck):
    def __init__(self):
        super().__init__("", SHORT, GROUP)
        self.who = {}

    def box(self, s, x, y, w, h, color, title, lines, size=18, icon="", spacing=7):
        """Như Deck.box của template, thêm khoảng cách giữa các ý."""
        rect(s, x, y, w, h, fill=tint(color), line=C[color], shape=ROUND, lw=1.25).adjustments[0] = 0.06
        tw = min(w - 0.3, 0.32 + 0.135 * len(icon + title))
        rect(s, x + 0.2, y - 0.2, tw, 0.4, fill=C[color], shape=ROUND).adjustments[0] = 0.3
        textbox(s, x + 0.2, y - 0.2, tw, 0.4, (icon + " " if icon else "") + title, size=15, color="white",
                bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, ph="white")
        textbox(s, x + 0.15, y + 0.27, w - 0.3, h - 0.35, lines, size=size, spacing=spacing)

    def slide(self, title, who, notes=""):
        s = self.content(title)
        self.who[id(s)] = who
        note(s, f"[{who}] {notes}".strip())
        return s

    def footers(self):
        y = H - T.FOOT
        n_total = sum(1 for k, _ in self.slides if k == "content")
        i = 0
        for kind, s in self.slides:
            if kind != "content":
                continue
            i += 1
            rect(s, 0.2, y + 0.05, 1.9, T.FOOT - 0.12, fill=C["navy"], shape=ROUND).adjustments[0] = 0.3
            textbox(s, 0.2, y + 0.04, 1.9, T.FOOT - 0.1, self.group_short, size=11, color="white", bold=True,
                    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, ph="white")
            rect(s, W - 7.4, y, 6.3, T.FOOT, fill=C["sky"], shape=ROUND).adjustments[0] = 0.5
            textbox(s, W - 7.4, y, 6.3, T.FOOT, f"{self.who[id(s)]} · {self.short}", size=12, color="white",
                    bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, ph="white")
            rect(s, W - 1.1, y, 1.1, T.FOOT, fill=tint("line", 0.7))
            textbox(s, W - 1.1, y, 1.1, T.FOOT, f"{i}/{n_total}", size=13, color="navy", bold=True,
                    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


FOOT_SEC = f"{GROUP} · {SHORT}"


# --------------------------------------------------------------- 0. bìa, mục lục
def opening(d):
    d.title("‹Tên môn học›  |  Báo cáo đồ án cuối kỳ",
            "Phát hiện lỗ hổng hợp đồng thông minh ở mức câu lệnh",
            "Hiện thực lại SS-GNN và cách xây dữ liệu dựa trên SBP cho lỗ hổng reentrancy",
            ["**Nhi · Trường · Danh**   |   GVHD: ‹Học hàm, học vị, họ tên GVHD›",
             "‹Lớp›, ‹dd/mm/yyyy›   |   Trường Đại học Công nghệ Thông tin, ĐHQG-HCM"],
            badge="BÁO CÁO\nCUỐI KỲ")
    note(d.slides[-1][1],"Bài báo: Cai và cộng sự, Fine-grained smart contract vulnerability detection by heterogeneous "
         "code feature learning and automated dataset construction, Journal of Systems and Software 209 (2024) 111919. "
         "Quy ước nhãn nguồn dùng suốt bài: [TL] theo bài báo kèm trang, [TLT] theo toàn văn, [NTC] nguồn thứ cấp hoặc "
         "mã của tác giả, [ĐX] nhóm đề xuất, [CXM] cần xác minh.")

    s = d.slide("Nội dung trình bày", NHI, "Giới thiệu nhóm và thứ tự trình bày. Mỗi người trình bày trụ cột mình "
                "hiện thực: Nhi phần dữ liệu, Trường phần đồ thị và demo, Danh phần mô hình và thực nghiệm.")
    for i, t in enumerate(["Đặt vấn đề", "Nghiên cứu liên quan", "Phương pháp", "Thực nghiệm và đánh giá", "Kết luận"]):
        rect(s, 1.0, 1.45 + i * 0.85, 0.5, 0.5, fill=C["blue"], shape=MSO_SHAPE.OVAL)
        textbox(s, 1.0, 1.45 + i * 0.85, 0.5, 0.5, str(i + 1), size=18, color="white", bold=True,
                align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        textbox(s, 1.7, 1.45 + i * 0.85, 5.0, 0.5, t, size=22, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    textbox(s, 7.0, 1.3, 5.66, 0.45, "Phân công trình bày", size=18, color="steel", bold=True)
    for i, (c, who, role, parts) in enumerate((
            ("orange", NHI, "Dữ liệu SBP", "Phần 1, 2; xây dữ liệu ở phần 3"),
            ("teal", TRUONG, "Đồ thị mã, demo", "Biểu diễn mã ở phần 3; phân tích lỗi, demo"),
            ("purple", DANH, "Mô hình SS-GNN", "Mô hình ở phần 3; thực nghiệm, kết luận"))):
        y = 1.9 + i * 1.45
        rect(s, 7.0, y, 5.66, 1.25, fill=tint(c, 0.1), line=C[c], shape=ROUND, lw=1.25).adjustments[0] = 0.12
        lines_box(s, 7.2, y + 0.08, 5.3, 1.1, [(f"**{who}** · {role}   ‹MSSV›", 18, c, None), (parts, 15, "ink", None)],
                  align=PP_ALIGN.LEFT, spacing=3)


# --------------------------------------------------------------- 1. đặt vấn đề
def part1(d):
    d.section("01", "Đặt vấn đề", FOOT_SEC)

    s = d.slide("Bối cảnh: vì sao bài toán này quan trọng", NHI,
                "Nhấn mạnh 'không sửa được': vì vậy phát hiện lỗi trước khi triển khai càng quan trọng (nhận định của "
                "nhóm, ĐX). Bản in không nói theDAO là lỗ hổng loại nào; ethereum.org nói đó là reentrancy (NTC).")
    for i, (c, big, lab) in enumerate((
            ("red", "≈ 70 triệu USD", "bị lấy trong vụ theDAO do một lỗ hổng của hợp đồng [TL, tr. 2]"),
            ("orange", "Không sửa được", "khi hợp đồng đã triển khai lên blockchain [TL, tr. 2]"),
            ("blue", "Cấp hợp đồng", "mức báo lỗi của cả 3 phương pháp học sâu mà bài báo so sánh [TL, tr. 2]"))):
        d.stat(s, L + i * 4.05, 1.3, 3.85, 2.15, c, big, lab)
    d.plain(s, L, 3.85, CW, 1.05, "orange",
            "Biết **hợp đồng** có lỗi là chưa đủ: người sửa cần biết **câu lệnh nào** gây lỗi, và người đọc cần "
            "kiểm chứng được từng cảnh báo **[ĐX]**.")
    caption(s, L, 5.2, CW, "Theo ethereum.org, vụ theDAO năm 2016 là một vụ tấn công reentrancy, làm mất 3,6 triệu ETH "
            "[NTC]. Bản in của bài báo không nêu loại lỗ hổng.", size=16, h=0.8)

    s = d.slide("Lỗ hổng reentrancy: lỗi nằm ở một câu lệnh", NHI,
                "Hàm lấy nguyên văn từ tệp demo d1 của nhóm. Kịch bản tấn công là nhóm suy ra từ cơ chế (ĐX). "
                "Phần 4 sẽ chạy demo trên đúng hàm này.")
    code(s, L, 1.3, 7.75, 2.8, [
        "function withdraw(uint256 amount) external {",
        "    require(balances[msg.sender] >= amount, \"insufficient\");",
        ("    (bool ok, ) = msg.sender.call{value: amount}(\"\");", "orange"),
        "    require(ok, \"send failed\");",
        ("    balances[msg.sender] -= amount;", "sky"),
        "}",
    ], caption="demo/samples/d1_classic_reentrancy.sol (nhóm tự viết)")
    d.box(s, 8.75, 1.5, 3.91, 2.6, "red", "Kịch bản gọi lại", [
        "1. Gửi tiền là trao quyền điều khiển cho bên nhận",
        "2. Bên nhận gọi lại `withdraw` khi số dư **chưa bị trừ**",
        "3. Lặp tới khi hợp đồng cạn tiền [ĐX]",
    ], size=16)
    d.box(s, L, 4.6, CW, 1.6, "blue", "Ý chính", [
        "Chỗ gây lỗi là **một câu lệnh**: lời gọi ra ngoài (cam) đứng **trước** lệnh ghi trạng thái (xanh). "
        "Cách phòng: Checks-Effects-Interactions, hoặc khóa chống gọi lại `nonReentrant`, một SBP (security "
        "best practice) [NTC]."], size=17)

    s = d.slide("Hai thách thức và hướng giải của bài báo", NHI,
                "Chỉ tóm lược. Mọi chi tiết cài đặt của nhóm ghi trong ba đặc tả P-02, P-03, P-04. "
                "Phần 3 trình bày lần lượt dữ liệu, đồ thị, mô hình.")
    for x, t1, b1, t2, b2 in (
            (L, "Thách thức 1: thiếu nhãn", [
                "Thiếu dữ liệu có nhãn **mức câu lệnh**: gán tay tốn công; công cụ không sinh được nhãn câu lệnh; "
                "chèn lỗi theo khuôn tách khỏi ngữ cảnh thật [TL, tr. 3]"],
             "Hướng giải: dữ liệu dựa trên SBP", [
                "Câu lệnh được SBP bảo vệ phản ánh hiểu biết của lập trình viên về chỗ **có thể** bị tấn công. "
                "Gỡ SBP để khôi phục mã dễ bị tấn công: câu lệnh được bảo vệ là **vulnerable**, mã không có SBP là "
                "**neutral** [TL, tr. 2–3]"]),
            (C2, "Thách thức 2: dữ liệu khác loại", [
                "Cú pháp (cây AST) và ngữ nghĩa (đồ thị như CFG) **khác loại**. Gộp AST vào đồ thị rồi gom theo "
                "láng giềng làm **phá cấu trúc cây** [TL, tr. 3]"],
             "Hướng giải: đồ thị mã và SS-GNN", [
                "Nút là cây AST con của từng câu lệnh, cạnh theo CFG. SS-GNN dùng **child-sum Tree-LSTM** học cú "
                "pháp **trước khi** truyền thông điệp giữa các nút [TL, tr. 1–3]"])):
        d.box(s, x, 1.45, 5.8, 2.0, "red", t1, b1, size=17)
        arrow(s, x + 2.9, 3.52, x + 2.9, 3.93, color="grey", width=2.5)
        d.box(s, x, 4.2, 5.8, 2.45, "green", t2, b2, size=17)

    s = d.slide("Bài toán và câu hỏi nghiên cứu", NHI,
                "Ví dụ F02 ở báo cáo mục 1.6: hàm claim gỡ modifier noReentrancy, nút rewardToken.transfer nhận nhãn 1, "
                "hai câu lệnh còn lại nhận nhãn 0. Không dùng accuracy đứng một mình vì nhãn 1 rất ít.")
    d.box(s, L, 1.45, 6.6, 3.85, "steel", "Phát biểu bài toán", [
        "**Đầu vào:** đồ thị của một hàm Solidity; nút là câu lệnh mang cây AST con, cạnh là luồng điều khiển",
        "**Nhãn (luật L1):** trong hàm vừa gỡ khóa, câu lệnh có lời gọi ra ngoài là 1, còn lại là 0",
        "**Đầu ra:** điểm p(v) ∈ [0, 1] cho từng câu lệnh; báo khi p(v) ≥ τ, τ chọn trên validation",
        "**Đo:** P, R, F1, PR-AUC ở mức câu lệnh, tập ứng viên, hợp đồng",
    ], size=16)
    caption(s, L, 5.33, 6.6, "Phân loại nút trên đồ thị từng hàm [TL, tr. 4–5]; chi tiết là [ĐX]", size=14, h=0.4)
    d.box(s, 7.6, 1.45, 5.06, 3.85, "purple", "Câu hỏi nghiên cứu", [
        "**Q1.** Tree-LSTM có giúp không?",
        "**Q2.** Ngữ cảnh đồ thị có giúp không?",
        "**Q3.** Có hơn luật đơn giản không?",
        "**Q4.** So với Slither thì sao?",
        "**Q5.** Nhiễu nhãn ảnh hưởng thế nào?",
    ], size=17)
    d.plain(s, L, 5.85, CW, 0.8, "orange",
            "Nhãn 1 nghĩa là “lập trình viên đã thấy câu lệnh này cần khóa”, **không** phải “chắc chắn khai thác "
            "được”.", size=18)

    s = d.slide("Phạm vi, nhánh rubric và đóng góp", NHI,
                "Bằng chứng ngược: một bài tổng hợp đánh dấu bài báo 'có mã' nhưng không chỉ ra repo; danh mục "
                "defect-datasets ghi 'available' nhưng trỏ tới dữ liệu. Không đủ để đổi quyết định (báo cáo mục 1.7).")
    d.box(s, L, 1.45, CW, 1.55, "blue", "Nhánh rubric: bài báo không có mã nguồn công khai [ĐX]", [
        "Không tìm thấy mã SS-GNN; repo BSP_SC của tác giả không có GNN trên CFG và thiếu module. Thứ công khai là "
        "bộ dữ liệu `sbp_dataset` (không có giấy phép: nhóm chỉ dùng để học, không phát hành lại) [NTC]."], size=17)
    d.box(s, L, 3.4, CW, 3.2, "green", "Nhóm tự hiện thực, cho lỗ hổng reentrancy", [
        "1. **Dữ liệu:** nhận và gỡ khóa chống gọi lại, gán nhãn câu lệnh, lọc trùng: `data-v1` có 130.520 hàm, "
        "7.208 câu lệnh nhãn 1",
        "2. **Biểu diễn:** đồ thị AST trong nút CFG cho solc 0.4–0.8, kiểm bằng đáp án viết tay và CFG của Slither",
        "3. **Mô hình:** SS-GNN theo pt. 1–6 của toàn văn, hai biến thể bỏ thành phần (B2, B3), luật B0, Slither B1",
        "4. **Đánh giá:** khóa tập test trong mã, mọi số truy về `run_id`; kiểm tra tay 150 nhãn; X-01 như RQ3",
    ], size=17)


# --------------------------------------------------------------- 2. nghiên cứu liên quan
def part2(d):
    d.section("02", "Nghiên cứu liên quan", FOOT_SEC)
    s = d.slide("So sánh với các hướng tiếp cận trước", NHI,
                "Ba phương pháp học sâu là TMP, Peculiar, CBGRU; bài báo so với chúng ở RQ1 (toàn văn, TLT-16). "
                "Lý do cần mức câu lệnh là lập luận của nhóm (ĐX), bản in không nêu trực tiếp.")
    d.table(s, L, 1.35, CW, [
        ["Hướng tiếp cận", "Cách làm", "Mức chỉ ra lỗi", "Hạn chế"],
        ["Dựa trên mẫu: Smartcheck, Slither", "Phân tích tĩnh, tìm mẫu định nghĩa sẵn",
         "Chi tiết [TL, tr. 2]", "Mẫu khó phủ ca phức tạp, dễ sai, tốn công [TL, tr. 2]"],
        ["Học sâu: TMP, Peculiar, CBGRU [TLT-16]", "Học mẫu lỗ hổng từ dữ liệu có nhãn",
         "Hợp đồng [TL, tr. 2]", "Không chỉ ra câu lệnh; cần dữ liệu có nhãn tốt"],
        ["**Bài báo: SS-GNN**", "Nhãn tự động từ SBP; Tree-LSTM trên AST, GNN trên CFG",
         "**Câu lệnh**", "Không công bố mã mô hình [NTC]"],
        ["**Nhóm hiện thực lại**", "Ba trụ cột của bài báo, cho reentrancy",
         "**Câu lệnh**, tập ứng viên, hợp đồng", "Chỉ reentrancy; còn 11 điểm khác bài báo"],
    ], [3.0, 3.3, 2.4, 3.3], size=16, row_h=0.55)
    d.plain(s, L, 5.55, CW, 1.0, "blue",
            "Khoảng trống bài báo lấp: **nhãn mức câu lệnh không cần gán tay**, và mô hình **giữ cấu trúc cây** của "
            "từng câu lệnh khi học trên đồ thị.", size=18)


# --------------------------------------------------------------- 3. phương pháp
def overview(d):
    d.section("03", "Phương pháp", FOOT_SEC)
    s = d.slide("Kiến trúc tổng thể: ba trụ cột", NHI,
                "Mỗi trụ cột ứng với một thách thức: dữ liệu SBP cho thách thức 1; đồ thị và SS-GNN cho thách thức 2. "
                "Sơ đồ do nhóm vẽ theo mô tả ở trang 2–3 của bài báo.")
    xs = [0.6, 2.62, 5.4, 8.18, 10.96]
    ws = [1.65, 2.4, 2.4, 2.4, 1.77]
    y, h = 1.45, 2.55
    node(s, xs[0], y, ws[0], h, "steel", "Hợp đồng Solidity", ["`sbp_dataset`", "SmartBugs-wild"], ssize=13)
    pillars = [
        ("1. Xây dữ liệu SBP", ["Nhận khóa R1a, R1b", "Gỡ khóa", "Gán nhãn L1"], NHI),
        ("2. Đồ thị mã", ["Cây AST trong nút CFG", "8 loại cạnh", "solc 0.4–0.8"], TRUONG),
        ("3. SS-GNN", ["Tree-LSTM", "GCN + attention theo loại câu lệnh", "MLP"], DANH),
    ]
    for (t, sub, who), x, w in zip(pillars, xs[1:4], ws[1:4]):
        node(s, x, y, w, h - 0.55, "orange", t, sub, tsize=16, ssize=14)
        rect(s, x + 0.35, y + h - 0.42, w - 0.7, 0.38, fill=C["navy"], shape=ROUND).adjustments[0] = 0.5
        textbox(s, x + 0.35, y + h - 0.42, w - 0.7, 0.38, who, size=13, color="white", bold=True,
                align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    node(s, xs[4], y, ws[4], h, "teal", "Điểm p(v)", ["cho từng câu lệnh", "báo khi p(v) ≥ τ"], ssize=13)
    for i in range(4):
        arrow(s, xs[i] + ws[i] + 0.04, y + h / 2, xs[i + 1] - 0.04, y + h / 2, width=2.25)
    for x, w, t in ((xs[1], ws[1], "`data-v1`: 130.520 hàm"), (xs[2], ws[2], "`graph-v1`, kiểm chứng"),
                    (xs[3], ws[3], "`registry.csv`, checkpoint")):
        caption(s, x - 0.1, y + h + 0.08, w + 0.2, t, size=13)
    d.readfig(s, L, 4.5, CW, "đi từ trái sang phải; khối cam là trụ cột của bài báo mà nhóm tự hiện thực, ô tối ghi "
              "người phụ trách, dòng xám là sản phẩm của bước đó.")
    d.box(s, L, 5.65, CW, 0.95, "blue", "Vì sao chia như vậy",
          ["Mỗi trụ cột trả lời một thách thức; mỗi người hiện thực, tự kiểm chứng và trình bày một trụ cột."], size=17)


def data_part(d):
    s = d.slide("Xây dữ liệu: lấy nhãn từ chỗ đặt khóa", NHI,
                "Điểm hay: không cần ai đọc từng câu lệnh, nhãn lấy từ quyết định lập trình viên đã làm sẵn là đặt khóa. "
                "Vì sao nhận theo hành vi: có hàm tên nonReentrant nhưng không khóa gì, và có khóa thật mang tên lock "
                "hay messageInProgressLocker.")
    d.box(s, L, 1.45, 5.8, 2.65, "blue", "Ý tưởng của bài báo", [
        "• SBP: cách làm an toàn được cộng đồng chấp nhận [TL, tr. 3]",
        "• Gỡ SBP để khôi phục mã dễ bị tấn công [TL, tr. 2]",
        "• Được bảo vệ → **vulnerable**; không có SBP → **neutral**",
    ], size=16)
    d.box(s, C2, 1.45, 5.8, 2.65, "orange", "Quy tắc của nhóm [ĐX]", [
        "• **R1a:** khóa nằm trong một modifier",
        "• **R1b:** khóa viết thẳng trong thân hàm",
        "• Nhận khóa **theo hành vi**, không theo tên: kiểm tra → đặt → thân hàm → mở",
    ], size=16)
    code(s, L, 4.45, 5.8, 1.45, [
        ("require(!locked);  locked = true;", "sky"),
        "    ... thân hàm ...",
        ("locked = false;", "sky"),
    ], size=15, caption="Mẫu khóa R1b (minh họa)")
    d.box(s, C2, 4.6, 5.8, 1.3, "steel", "Luật nhãn L1 [ĐX]", [
        "Trong hàm vừa gỡ khóa: câu lệnh có **lời gọi ra ngoài** → 1, còn lại → 0. Hàm không khóa: mọi câu lệnh → 0."],
          size=15)
    caption(s, L, 6.05, CW, "Bản in không nêu danh sách SBP hay quy tắc gỡ, nên quy tắc cụ thể là của nhóm (đặc tả P-02). "
            "Ngoài phạm vi: khóa bằng assembly, transient storage.", size=14, h=0.6)

    s = d.slide("Ví dụ thật: trước và sau khi gỡ khóa", NHI,
                "Tệp thật của SmartBugs-wild. Modifier nonReentrant ở hợp đồng cha ReentrancyGuard là dạng cờ của R1a. "
                "Bước gỡ chỉ xóa lời gọi modifier, giữ định nghĩa modifier và biến khóa để tệp biên dịch lại được; AST "
                "của hàm chỉ khác ở danh sách modifier. RefundVault.refund đặt deposited về 0 trước khi chuyển tiền, "
                "chuyển bằng transfer (2300 gas): khóa ở đây là khóa phòng xa.")
    caption(s, L, 1.2, CW, "`DataWalletCrowdsale.claimRefund` · SmartBugs-wild · solc 0.4.26 · tập train", size=14)
    code(s, L, 1.7, 6.9, 4.0, [
        ("// Trước", "grey"),
        ("function claimRefund() nonReentrant external {", "red"),
        "    require(isFinalized);",
        "    require(!goalReached());",
        "    vault.refund(msg.sender);",
        "}",
        "",
        ("// Sau khi gỡ: chỉ xóa \" nonReentrant\"", "grey"),
        "function claimRefund() external {",
        "    require(isFinalized);",
        "    require(!goalReached());",
        ("    vault.refund(msg.sender);", "orange"),
        "}",
    ], size=15)
    d.table(s, 7.85, 1.7, 4.81, [
        ["Câu lệnh sau khi gỡ", "Nhãn"],
        ["`require(isFinalized);`", "0"],
        ["`require(!goalReached());`", "0"],
        ["`vault.refund(msg.sender);`", "**1**"],
    ], [3.85, 0.96], size=14, row_h=0.45)
    d.box(s, 7.85, 3.85, 4.81, 1.85, "red", "Nhưng là khóa phòng xa", [
        "`RefundVault.refund` đã xóa số dư **trước** khi chuyển tiền bằng `transfer`. Nhãn 1 ở đây không có nghĩa "
        "là có lỗ hổng."], size=16)

    s = d.slide("Pipeline dữ liệu và bộ data-v1", NHI,
                "Hình đầy đủ ở báo cáo, Hình 2.1. Số mẫu giảm mạnh khi lọc trùng vì mã hợp đồng được sao chép rất nhiều: "
                "D-06 bỏ 69.583 mẫu của hợp đồng trùng và 900.969 mẫu là hàm trùng. Không giữ hàm gốc có khóa vì đồ "
                "thị không chứa modifier, nên bản gốc và bản đã gỡ trùng nhau. Bài báo có 21.183 / 103.585 dòng câu "
                "lệnh [TL, tr. 4]; không so trực tiếp vì cách đếm, lọc trùng, luật nhãn khác.")
    steps = [("D-01", "Thu thập"), ("D-02", "Biên dịch, AST"), ("D-03", "Nhận khóa"), ("D-04", "Gỡ khóa, so AST"),
             ("D-05", "Gán nhãn L1"), ("G-04", "Dựng đồ thị"), ("D-06", "Lọc trùng, chia nhóm")]
    bw, gap = 1.5, (CW - 7 * 1.5) / 6
    for i, (k, t) in enumerate(steps):
        x = L + i * (bw + gap)
        node(s, x, 1.3, bw, 1.05, "orange" if k != "G-04" else "steel", k, t, tsize=14, ssize=13)
        if i < 6:
            arrow(s, x + bw + 0.02, 1.825, x + bw + gap - 0.02, 1.825, width=1.75)
    caption(s, L, 2.42, CW, "Dựng theo mô tả ở trang 2–3 của bài báo; các bước cụ thể là của nhóm [ĐX]", size=14)
    d.stat(s, L, 3.0, 4.1, 2.35, "orange", "130.520 hàm",
           "từ 1.101.072 mẫu của 21.479 hợp đồng; chia 80/10/10 theo nhóm hợp đồng gần trùng")
    d.table(s, 5.05, 3.0, 7.61, [
        ["Tập", "Hợp đồng", "Hàm", "Câu lệnh", "Nhãn 1", "Tỷ lệ"],
        ["train", "17.157", "104.283", "774.083", "5.775", "0,75%"],
        ["val", "2.147", "13.100", "97.495", "716", "0,73%"],
        ["test", "2.175", "13.137", "96.032", "717", "0,75%"],
    ], [0.95, 1.35, 1.35, 1.5, 1.21, 1.25], size=15, row_h=0.45)
    d.plain(s, L, 5.65, CW, 0.95, "red",
            "**Rất lệch lớp:** khoảng 1 câu lệnh nhãn 1 trên 134 câu. Luật “báo mọi lời gọi ra ngoài” (B0a, val): "
            "recall 1,000 nhưng precision chỉ 0,106, nên cần học ngữ cảnh.", size=17)

    s = d.slide("Kiểm tra nhãn bằng tay: 150 câu lệnh", NHI,
                "Kết quả không mâu thuẫn với bài báo: bài báo nói câu lệnh được bảo vệ là câu lệnh CÓ THỂ bị tấn công. "
                "Phải nói rõ người chấm là mô hình ngôn ngữ; kappa chỉ là độ đồng thuận giữa hai lượt chấm của mô hình. "
                "Mẫu: 75 câu nhãn 1 và 75 câu nhãn 0 có lời gọi, lấy từ tập test.")
    for i, (c, big, lab) in enumerate((
            ("red", "2/75 = 2,7%", "câu lệnh nhãn 1 là reentrancy khai thác được (Wilson 95%: 0,7–9,2%)"),
            ("green", "73/75 = 97,3%", "câu lệnh nhãn 0 có lời gọi được chấm là đúng (90,8–99,3%)"),
            ("blue", "κ = 0,922", "đồng thuận giữa hai lượt chấm độc lập, phân xử 7 bất đồng"))):
        d.stat(s, L + i * 4.05, 1.3, 3.85, 2.15, c, big, lab)
    d.box(s, L, 3.85, 7.2, 2.75, "orange", "Hạn chế của dữ liệu", [
        "1. Nhãn 1 ≠ khai thác được: 56/75 không khai thác được",
        "2. Nhãn 0 ≠ an toàn: Slither cảnh báo 91/499 hàm neutral",
        "3. 58.567 câu lệnh nhãn 0 cùng dạng lời gọi với nhãn 1",
        "4. Chỉ reentrancy; dạng R1b chỉ có 27 hàm",
    ], size=16)
    d.box(s, 8.2, 3.85, 4.46, 2.75, "red", "Người chấm là tác tử AI", [
        "Không phải chuyên gia. Vì vậy chỉ số của mô hình nên đọc là **khả năng tìm lại chỗ đặt khóa**; phần 4 báo "
        "thêm chỉ số trên nhãn đã kiểm tra (Q5)."], size=16)


def graph_part(d):
    s = d.slide("Mỗi hàm thành một đồ thị", TRUONG,
                "Ý của bài báo: giữ nguyên cấu trúc cây của từng câu lệnh thay vì trộn AST vào đồ thị. Corpus trải từ "
                "solc 0.4 tới 0.8 nên bước chuẩn hóa là bắt buộc. Nút, cạnh theo bài báo [TL, tr. 1, 3, 5]; định nghĩa "
                "cụ thể là của nhóm (ĐX, đặc tả P-03).")
    d.table(s, L, 1.35, 6.3, [
        ["Bước", "Việc"],
        ["1", "Biên dịch bằng đúng solc mà tệp yêu cầu, lấy AST"],
        ["2", "Chuẩn hóa cú pháp 0.4–0.6 về dạng mới; byte → dòng–cột"],
        ["3", "Tách nút câu lệnh; câu lệnh điều khiển chỉ giữ phần điều kiện"],
        ["4", "Dựng CFG với 8 loại cạnh"],
        ["5", "Ghép nhãn vào nút chứa lời gọi ra ngoài"],
    ], [0.8, 5.5], size=15, row_h=0.5)
    d.box(s, L, 5.15, 6.3, 1.5, "blue", "8 loại cạnh", [
        "`seq`, `true`/`false`, `loop_back`, `break`, `continue`, `return`, `revert`. `require`, `assert` không có "
        "cạnh ngoại lệ; mã chết vẫn là nút."], size=15)
    # CFG của withdraw (demo d1): hàm tuần tự, mỗi câu lệnh một nút
    nodes = [("ENTRY", "steel"), ("require(balances[msg.sender] >= amount, ...)", "blue"),
             ("(bool ok, ) = msg.sender.call{value: amount}(\"\")", "orange"),
             ("require(ok, \"send failed\")", "blue"), ("balances[msg.sender] -= amount", "blue"), ("EXIT", "steel")]
    x, w, h, gap, y0 = 7.35, 5.31, 0.52, 0.2, 1.35
    for i, (t, c) in enumerate(nodes):
        y = y0 + i * (h + gap)
        ww = 1.6 if t in ("ENTRY", "EXIT") else w
        xx = x + (w - ww) / 2
        rect(s, xx, y, ww, h, fill=tint(c, 0.15), line=C[c], shape=ROUND, lw=1.5)
        lines_box(s, xx + 0.05, y, ww - 0.1, h, [(t, 12 if c != "steel" else 13, "ink", CODE if c != "steel" else None)])
        if i < len(nodes) - 1:
            arrow(s, x + w / 2, y + h + 0.01, x + w / 2, y + h + gap - 0.01, width=1.5)
    caption(s, x, y0 + 6 * (h + gap) - 0.05, w, "CFG của `withdraw` (demo d1). Nút cam có lời gọi ra ngoài; "
            "mô hình chấm điểm từng nút.", size=13, h=0.7)

    s = d.slide("Cây AST con của một câu lệnh", TRUONG,
                "Hình 3.1 trong báo cáo là cây đầy đủ, sinh tự động từ đầu ra của bộ dựng đồ thị (fixture g14). "
                "Mỗi nút cây có types (loại nút AST) và values (giá trị đã chuẩn hóa).")
    code(s, 7.25, 1.25, 5.41, 0.95, ["(bool ok, ) = to.call{value: amt}(\"\")"], size=15,
         caption="Câu lệnh của fixture g14, solc 0.8.34")
    tree = {  # id: (types, values, cx, level, parent)
        0: ("VariableDeclarationStatement", None, 3.8, 0, None),
        1: ("VariableDeclaration", "bool", 2.15, 1, 0),
        2: ("FunctionCall", "functionCall", 5.4, 1, 0),
        3: ("FunctionCallOptions", "value", 3.9, 2, 2),
        7: ("Literal", "EMPTY_STR", 7.1, 2, 2),
        4: ("MemberAccess", "call", 2.4, 3, 3),
        6: ("Identifier", "PARAM (amt)", 5.55, 3, 3),
        5: ("Identifier", "PARAM (to)", 2.4, 4, 4),
    }
    nw, nh, top, step = 2.95, 0.66, 1.35, 0.93
    pos = {}
    for k, (ty, val, cx, lv, par) in tree.items():
        x, y = cx - nw / 2, top + lv * step
        pos[k] = (cx, y)
        c = "orange" if k in (3, 4) else "blue"
        rect(s, x, y, nw, nh, fill=tint(c, 0.12), line=C[c], shape=ROUND, lw=1.5)
        lines = [(f"**{ty}**", 12, c, None)] + ([(val, 12, "ink", CODE)] if val else [])
        lines_box(s, x + 0.04, y + 0.02, nw - 0.08, nh - 0.04, lines)
    for k, (_, _, _, _, par) in tree.items():
        if par is not None:
            (cx, y), (px, py) = pos[k], pos[par]
            arrow(s, px, py + nh, cx, y, color="steel", width=1.25, head=False)
    d.box(s, 8.9, 3.45, 3.76, 2.35, "green", "Không học tên biến", [
        "Tên tự đặt (`to`, `amt`) → `PARAM`, `LOCAL_VAR`, `STATE_VAR`; tên dựng sẵn (`call`, `value`) giữ nguyên. "
        "Đổi tên mọi định danh thì cây không đổi."], size=15)
    d.plain(s, L, 6.05, CW, 0.6, "orange",
            "Tree-LSTM đọc cây này từ lá lên gốc; vector ở gốc là biểu diễn cú pháp `h_syn` của câu lệnh.", size=16)

    s = d.slide("Kiểm chứng bộ dựng đồ thị và hạn chế", TRUONG,
                "Điểm muốn nhấn: đồ thị không chỉ 'chạy được' mà được so với đáp án viết tay và với một công cụ độc lập. "
                "Hạn chế 1 là chủ ý: nhãn đặt ở hàm đã gỡ khóa, nếu mô hình thấy khóa thì bài toán trở nên tầm thường. "
                "Đổi lại, ở demo hàm có khóa vẫn có thể bị báo.")
    for i, (c, big, lab) in enumerate((
            ("green", "485 câu lệnh", "khớp đáp án viết tay về đoạn mã, dòng–cột (16 hợp đồng, 6 bản solc)"),
            ("blue", "23/23", "kiểu lỗi cố ý cài vào mã đều bị test bắt"),
            ("teal", "82/95 hàm", "có CFG trùng hoàn toàn với Slither 0.11.6; 40 cạnh khác đều giải thích được"))):
        d.stat(s, L + i * 4.05, 1.3, 3.85, 2.15, c, big, lab)
    d.box(s, L, 3.85, 5.8, 2.75, "blue", "Kiểm chứng gồm", [
        "• Ký tự nhiều byte, CRLF, tab vẫn đúng dòng–cột",
        "• Nhãn lời gọi rơi đúng nút: 60 nhãn dương, 62 nhãn 0",
        "• Slither nối `continue` của `while` sai đích (12 cạnh)",
    ], size=16)
    d.box(s, C2, 3.85, 5.8, 2.75, "orange", "Hạn chế của cách biểu diễn", [
        "1. Không có modifier: không thấy `nonReentrant`",
        "2. Không phân tích liên thủ tục",
        "3. Không có cạnh ngoại lệ cho `require`, `assert`",
        "4. `assembly` là một nút mờ; bỏ 9 hàm quá lớn",
    ], size=16)


def model_part(d):
    s = d.slide("SS-GNN: bài báo nói gì, nhóm làm gì", DANH,
                "Toàn văn lưu ngoài Git vì bản quyền; trang dẫn là trang của toàn văn (sổ căn cứ mục 13). Mô hình đã viết "
                "lại theo pt. 1–6. Kiến trúc cũ (Tree-LSTM rồi GGNN) vẫn nạp được nhưng không dùng cho E-04. "
                "Không mô tả Fig. 11.")
    d.box(s, L, 1.45, 5.8, 4.05, "blue", "Toàn văn bài báo [TLT, tr. 6–9]", [
        "• Nút: cây AST con + **loại câu lệnh** (State/Memory Assignment, External/Internal FunctionCall)",
        "• Cạnh CFG + def-use, có hướng; nút ảo `v_fun`, `v_loop`",
        "• Tree-LSTM → **GCN với attention theo loại câu lệnh** → MLP (pt. 1–6)",
        "• Embedding 100, ẩn 64, lô 1024, Adamax, warmup, dropout 0,1",
    ], size=16)
    d.box(s, C2, 1.45, 5.8, 4.05, "orange", "Nhóm khác ở đâu [ĐX]", [
        "• Không có cạnh def-use (`graph-v1` đã chuẩn hóa tên biến)",
        "• Embedding học từ đầu, không dùng InferCode",
        "• Cạnh tới nút ảo dùng hai chiều",
        "• Số lớp L, số đầu K, lr chọn trên validation",
    ], size=16)
    d.plain(s, L, 5.85, CW, 0.8, "red",
            "Kết quả là của **SS-GNN do nhóm hiện thực**: còn 11 điểm khác bài báo, ghi kèm tác động ở sổ căn cứ mục 14.",
            size=17)

    s = d.slide("Kiến trúc SS-GNN nhóm hiện thực", DANH,
                "Sơ đồ vẽ theo pt. 1–6 ở toàn văn trang 7–8 và đặc tả P-04 mục 3.1, không dựa trên Fig. 11. "
                "Tree-LSTM chạy một lần cho mỗi cây; h_syn vừa là đầu vào của GCN vừa đi thẳng tới đầu phân loại. "
                "Attention: trọng số phi_ij là trung bình 4 đầu, mỗi đầu là softmax trên hàng xóm, chỉ phụ thuộc loại "
                "câu lệnh của hai nút. B2, B3 khác SS-GNN đúng một thành phần, có test kiểm tra.")
    y1, y2 = 1.55, 3.75
    node(s, 0.6, y1, 2.2, 1.15, "steel", "Cây AST con", "của mỗi câu lệnh v", ssize=13)
    node(s, 3.2, y1, 2.55, 1.15, "blue", "Embedding token", "x = E_type + E_value, d = 100", ssize=13)
    node(s, 6.15, y1, 2.55, 1.15, "orange", "Tree-LSTM", "child-sum, từ lá lên gốc", ssize=13)
    node(s, 9.1, y1 + 0.2, 1.55, 0.75, "orange", "h_syn(v)", None, strong=True, tsize=15)
    node(s, 0.6, y2, 3.0, 1.35, "steel", "Loại câu lệnh + nút ảo", ["36 loại `stmt-types-v1`", "`v_fun`, `v_loop`"],
         ssize=13)
    node(s, 4.15, y2, 4.55, 1.35, "orange", "GCN + attention theo loại câu lệnh",
         ["L lớp, K = 4 đầu", "cạnh CFG và cạnh tới nút ảo, hai chiều"], ssize=13)
    node(s, 9.1, y2 + 0.3, 1.55, 0.75, "orange", "h_sem(v)", None, strong=True, tsize=15)
    node(s, 11.0, 2.15, 1.66, 2.0, "teal", "MLP", ["[h_syn | h_sem]", "2·d → d → 1"], ssize=12)
    node(s, 11.0, 4.6, 1.66, 1.05, "teal", "p(v) ≥ τ", "τ chọn trên val", ssize=12, strong=True)
    a = 0.04
    arrow(s, 2.8 + a, y1 + 0.575, 3.2 - a, y1 + 0.575)
    arrow(s, 5.75 + a, y1 + 0.575, 6.15 - a, y1 + 0.575)
    arrow(s, 8.7 + a, y1 + 0.575, 9.1 - a, y1 + 0.575)
    arrow(s, 9.6, y1 + 0.95 + a, 7.4, y2 - a)                     # h_syn vào GCN
    arrow(s, 3.6 + a, y2 + 0.675, 4.15 - a, y2 + 0.675)
    arrow(s, 8.7 + a, y2 + 0.675, 9.1 - a, y2 + 0.675)
    arrow(s, 10.65 + a, y1 + 0.575, 11.0 - a, 2.75)                # h_syn vào MLP
    arrow(s, 10.65 + a, y2 + 0.675, 11.0 - a, 3.65)                # h_sem vào MLP
    arrow(s, 11.83, 4.15 + a, 11.83, 4.6 - a)
    for x, y, t in ((8.25, y1 - 0.22, "B2"), (8.25, y2 - 0.22, "B3")):
        rect(s, x, y, 0.62, 0.4, fill=C["red"], shape=ROUND).adjustments[0] = 0.5
        textbox(s, x, y, 0.62, 0.4, t, size=13, color="white", bold=True, align=PP_ALIGN.CENTER,
                anchor=MSO_ANCHOR.MIDDLE)
    caption(s, L, 5.3, 10.2, "299.877 tham số (d_h 64, L 2) · B2: 264.101 · B3: 231.765", size=14)
    d.plain(s, L, 5.85, CW, 0.8, "red",
            "**B2:** thay Tree-LSTM bằng trung bình embedding token.   **B3:** L = 0, bỏ GCN; MLP chỉ trên `h_syn`.",
            size=16)

    s = d.slide("Ví dụ F02: mô hình đọc hàm claim", DANH,
                "Hàm claim của fixture F02 sau khi gỡ khóa. Loại câu lệnh do stmt_types.virtual_layout tính trên đồ thị "
                "mà demo dựng. Các tính chất (attention tính tay, phi chỉ đổi khi đổi loại câu lệnh, B3 không đổi điểm "
                "khi đổi đồ thị, B2 không đổi điểm khi đổi hình cây) được kiểm trong tests/test_ssgnn_paper.py. "
                "Hàm không có vòng lặp nên chỉ có một nút ảo v_fun, nhận cạnh từ cả 5 nút.")
    d.table(s, L, 1.35, CW, [
        ["Nút", "Câu lệnh", "Loại câu lệnh", "Nhãn"],
        ["1", "`uint256 amount = owed[msg.sender];`", "VariableDeclarationStatement", "0"],
        ["2", "`rewardToken.transfer(msg.sender, amount);`", "**External FunctionCall**", "**1**"],
        ["3", "`owed[msg.sender] = 0;`", "State Assignment", "0"],
        ["0, 4", "ENTRY, EXIT", "—", "không tính"],
    ], [1.0, 5.6, 3.9, 1.5], size=15, row_h=0.45)
    steps = [("Bước 1", "Tree-LSTM đọc cây của nút 2 → `h_syn(2)`"),
             ("Bước 2", "Lớp 1: nút 2 nhận nút 3 qua cạnh ngược; φ tính từ **loại** câu lệnh"),
             ("Bước 3", "`v_fun` gom mọi câu lệnh; từ lớp 2, nút 2 nhận ngữ cảnh cả hàm"),
             ("Bước 4", "MLP trên [h_syn | h_sem] → p(2); báo nếu p(2) ≥ τ")]
    bw, gap = 2.76, (CW - 4 * 2.76) / 3
    for i, (t, sub) in enumerate(steps):
        x = L + i * (bw + gap)
        node(s, x, 3.95, bw, 1.65, "teal", t, sub, tsize=15, ssize=14)
        if i < 3:
            arrow(s, x + bw + 0.03, 4.775, x + bw + gap - 0.03, 4.775, width=2.0)
    d.plain(s, L, 5.9, CW, 0.75, "purple",
            "**B3** (L = 0) chỉ có `h_syn(2)`, không biết nút 3.   **B2** có ngữ cảnh nhưng mất thứ tự cha–con "
            "trong cây.", size=16)


# --------------------------------------------------------------- 4. thực nghiệm
def part4(d):
    d.section("04", "Thực nghiệm và đánh giá", FOOT_SEC)
    s = d.slide("Mỗi phương pháp so sánh trả lời một câu hỏi", DANH,
                "Bốn GNN của RQ3 (GGNN, GCN, GAT, GATv2) để ở kịch bản điểm cộng X-01. Ở RQ1 bài báo so với TMP, "
                "Peculiar, CBGRU, Smartcheck, Slither; ở RQ2 (mức câu lệnh) với Smartcheck và Slither [TLT-16]. "
                "B0, B1 chỉ cho điểm 0 hoặc 1 nên không có PR-AUC.")
    d.table(s, L, 1.35, CW, [
        ["Mã", "Khác SS-GNN ở đâu", "Câu hỏi"],
        ["**B2**", "Thay Tree-LSTM bằng trung bình embedding token; đồ thị giữ nguyên", "Q1. Tree-LSTM có giúp không?"],
        ["**B3**", "L = 0: bỏ GCN và attention; MLP chỉ trên `h_syn`", "Q2. Ngữ cảnh đồ thị có giúp không?"],
        ["**B0a**", "Luật: báo mọi lời gọi ra ngoài", "Q3. Hơn luật đơn giản nhất không?"],
        ["**B0b**", "Luật: lời gọi có đường CFG tới lệnh ghi trạng thái", "Q3. Hơn mẫu reentrancy kinh điển không?"],
        ["**B1**", "Slither 0.11.6: `reentrancy-eth`, `reentrancy-no-eth`", "Q4. So với công cụ phân tích tĩnh?"],
    ], [1.2, 6.2, 4.6], size=15, row_h=0.5)
    d.box(s, L, 5.15, 5.8, 1.45, "green", "Đối chứng công bằng", [
        "B2, B3 khác SS-GNN **đúng một thành phần**; có test kiểm tra."], size=16)
    d.box(s, C2, 5.15, 5.8, 1.45, "blue", "Không dùng TMP, Peculiar, CBGRU", [
        "Ba phương pháp này chỉ báo cấp hợp đồng [TL, tr. 2]."], size=16)

    s = d.slide("Thiết lập thực nghiệm", DANH,
                "Một epoch có 102 bước tối ưu với lô 1024 hàm; warmup kéo dài đúng 102 bước đầu. Trên GPU, phép scatter "
                "có thể không tất định; lệnh chấp nhận F1 lệch tới 0,005 (ĐX). Thời gian chạy và dung sai đo được điền "
                "sau lần chạy chính thức.")
    d.table(s, L, 1.35, 6.4, [
        ["Thành phần", "Thiết lập"],
        ["Dữ liệu", "`data-v1`: 104.283 / 13.100 / 13.137 hàm; kiểm sha256 trước mỗi lần chạy"],
        ["Lệch lớp", "0,75% câu lệnh train có nhãn 1 → BCE có trọng số, w₊ = 50 (trần)"],
        ["Tối ưu", "Adamax, warmup 1 epoch, lô 1024; tối đa 100 epoch, dừng sau 10 epoch không tăng F1 val"],
        ["Chọn cấu hình", "Lưới đầy đủ 56 run trên validation, seed 0"],
        ["Test", "Cấu hình final, 3 seed (0, 1, 2); B0, B1 chạy một lần"],
        ["Phần cứng", "GPU RTX 5060 Laptop 8 GB; thời gian ‹chờ run_full›"],
    ], [1.75, 4.65], size=14, row_h=0.5)
    d.box(s, 7.4, 1.45, 5.26, 2.6, "blue", "Cách đo", [
        "• 3 mức: câu lệnh, tập ứng viên, hợp đồng",
        "• P, R, F1; PR-AUC nếu có điểm liên tục",
        "• Hiệu F1 có khoảng bootstrap 95%, lấy mẫu lại theo hợp đồng",
    ], size=15)
    d.box(s, 7.4, 4.4, 5.26, 2.2, "red", "Khóa tập test trong mã", [
        "Chỉ cấu hình `final: true` được đọc test, mỗi (phương pháp, seed) một lần. Mọi số truy về `run_id`."],
          size=15)

    s = d.slide("Kết quả chính trên tập test", DANH,
                "Thay ô giữ chỗ bằng số từ results/tables/main.md và hình results/figures/f1-statement.svg. Mỗi số phải có "
                "run_id trong registry. Kết luận theo luật đã chốt trước: 'có' khi khoảng bootstrap 95% của hiệu F1 nằm "
                "hẳn trên 0; chứa 0 thì nói 'chưa thấy khác biệt rõ'.")
    ph, pm = "‹…›", "‹… ± …›"
    d.table(s, L, 1.35, CW, [
        ["Phương pháp", "P", "R", "F1", "PR-AUC", "F1 ứng viên", "F1 hợp đồng"],
        ["**SS-GNN**", pm, pm, f"**{pm}**", pm, pm, pm],
        ["B2 (bỏ Tree-LSTM)", pm, pm, pm, pm, pm, pm],
        ["B3 (bỏ đồ thị)", pm, pm, pm, pm, pm, pm],
        ["B0a (mọi lời gọi)", ph, ph, ph, "—", ph, ph],
        ["B0b (gọi rồi ghi)", ph, ph, ph, "—", ph, ph],
        ["B1 (Slither)", ph, ph, ph, "—", ph, ph],
    ], [2.76] + [1.54] * 6, size=15, row_h=0.5)
    caption(s, L, 4.95, CW, "P, R, F1, PR-AUC ở mức câu lệnh; trung bình ± độ lệch chuẩn qua 3 seed. B1 chỉ tính trên "
            "2.321/2.327 tệp test Slither chạy được (99,74%).", size=13, h=0.6)
    d.box(s, L, 5.85, 5.8, 0.8, "teal", "Trả lời Q3 (so luật)", ["‹kết luận theo khoảng bootstrap›"], size=16)
    d.box(s, C2, 5.85, 5.8, 0.8, "teal", "Trả lời Q4 (so Slither)", ["‹kết luận, trên tệp Slither chạy được›"], size=16)

    s = d.slide("Tree-LSTM và ngữ cảnh đồ thị có giúp không?", DANH,
                "Thay bằng hình results/figures/bootstrap.svg và một câu kết luận cho Q1, Q2. Q5 đọc từ bảng E5-audit: "
                "F1 theo nhãn chấm tay và theo nhãn tự động trên cùng 150 câu lệnh; không có ngưỡng, chỉ báo chênh lệch.")
    d.table(s, L, 1.35, CW, [
        ["Cấu hình", "F1 câu lệnh", "PR-AUC", "Hiệu F1 so với đầy đủ [bootstrap 95%]"],
        ["SS-GNN đầy đủ", "**‹…›**", "**‹…›**", "—"],
        ["Bỏ Tree-LSTM (B2)", "‹…›", "‹…›", "‹…› [‹…; …›]"],
        ["Bỏ đồ thị (B3)", "‹…›", "‹…›", "‹…› [‹…; …›]"],
    ], [3.6, 2.0, 2.0, 4.4], size=16, row_h=0.55)
    d.box(s, L, 4.25, 5.8, 1.4, "teal", "Trả lời Q1, Q2", [
        "Q1: ‹có / chưa thấy khác biệt rõ›", "Q2: ‹có / chưa thấy khác biệt rõ›"], size=16)
    d.box(s, C2, 4.25, 5.8, 1.4, "blue", "Luật kết luận chốt trước", [
        "“Có” khi khoảng nằm hẳn trên 0; chứa 0 thì “chưa thấy khác biệt rõ”."], size=16)
    d.plain(s, L, 5.95, CW, 0.7, "orange",
            "**Q5, nhiễu nhãn:** trên 150 câu lệnh đã kiểm tra, F1 theo nhãn tay ‹…› so với nhãn tự động ‹…›.",
            size=16)

    s = d.slide("Điểm cộng X-01: so lớp GNN như RQ3", DANH,
                "RQ3 của bài báo so SS-GNN với GGNN, GCN, GAT, GATv2 ở mức câu lệnh (TLT-14). Bốn phương pháp rq3-* là B2 "
                "với lớp attention theo loại câu lệnh thay bằng lớp GNN tương ứng của PyTorch Geometric. Chỉ nói "
                "'đã thực nghiệm' khi registry có dòng X1-main.")
    d.table(s, L, 1.35, 6.5, [
        ["Phép so", "Đổi gì", "Câu hỏi"],
        ["B2 − rq3-*", "Chỉ lớp GNN", "Attention theo loại câu lệnh có hơn GNN phổ biến?"],
        ["SS-GNN − rq3-*", "Biểu diễn nút và lớp GNN, như Table 7", "Mô hình đầy đủ có hơn GNN phổ biến?"],
    ], [1.75, 2.15, 2.6], size=14, row_h=0.5)
    d.table(s, 7.45, 1.35, 5.21, [
        ["Lớp GNN", "F1 câu lệnh", "Hiệu so B2"],
        ["GCN", "‹…›", "‹…›"],
        ["GGNN", "‹…›", "‹…›"],
        ["GAT", "‹…›", "‹…›"],
        ["GATv2", "‹…›", "‹…›"],
        ["B2: attention theo loại", "‹…›", "—"],
    ], [2.35, 1.43, 1.43], size=14, row_h=0.45)
    d.box(s, L, 4.6, CW, 2.0, "green", "Thiết kế chốt trước khi chạy", [
        "• Cùng `data-v1`; lưới thu gọn (6 cấu hình mỗi phương pháp), 3 seed, khóa test và bootstrap như E-04",
        "• Chạy sau E-04: `run_full --x01 --grid reduced`, đã chạy thông trên dữ liệu giả",
        "• Không so với số của Table 7 trong bài báo",
    ], size=16)

    s = d.slide("Phân tích lỗi (E-05)", TRUONG,
                "Slide này điền từ docs/reports/error-analysis.md sau khi E-05 xong: một ca minh họa và tỷ lệ từng "
                "nguyên nhân. Mỗi mẫu chỉ gán một nguyên nhân, xét theo thứ tự 1 đến 5.")
    d.box(s, L, 1.45, 5.8, 3.3, "teal", "Một trường hợp mô hình sai", [
        "**Hàm, câu lệnh:** ‹…›", "**Điểm p(v), ngưỡng τ:** ‹…›", "**Nhãn thật:** ‹…›", "**Vì sao sai:** ‹…›"],
          size=16)
    d.box(s, C2, 1.45, 5.8, 3.3, "orange", "Nguyên nhân, xét theo thứ tự", [
        "1. Lỗi ánh xạ: ‹…%›",
        "2. Nhiễu nhãn: ‹…%›",
        "3. Cấu trúc không hỗ trợ: ‹…%›",
        "4. Thiếu ngữ cảnh ngoài hàm: ‹…%›",
        "5. Lỗi mô hình: ‹…%›",
    ], size=16)
    d.plain(s, L, 5.15, CW, 1.4, "blue",
            "Mẫu: 30 cảnh báo nhầm và 30 bỏ sót của SS-GNN và của luật B0b trên test. Tiêu chí viết **trước** khi có "
            "kết quả; nhiễu nhãn dùng cùng tiêu chí với đợt kiểm tra nhãn.", size=17)

    s = d.slide("Demo: tìm câu lệnh nghi reentrancy", TRUONG,
                "Kịch bản khoảng 3 phút (báo cáo mục 3.9). Nếu máy không chạy được: mở results/demo/*.html đã sinh với "
                "checkpoint final. Chưa có thì dùng bản mock và nói rõ.")
    code(s, L, 1.3, 7.45, 2.2, [
        "python -m sbpvd.demo demo/samples/d1_classic_reentrancy.sol",
        "python -m sbpvd.demo demo/samples/d2_checks_effects_interactions.sol",
        "python -m sbpvd.demo demo/samples/d3_nonreentrant_guard.sol",
        "python -m sbpvd.demo demo/samples/d4_multiline_unicode.sol \\",
        "    --format html --out d4.html",
    ], size=13, caption="Chạy trong implement/")
    d.box(s, L, 3.95, 7.45, 2.65, "blue", "Demo làm gì", [
        "• Chọn solc theo `pragma` → dựng đồ thị → dự đoán với τ",
        "• In hàm, dòng–cột, đoạn mã, điểm; HTML tô sáng dòng",
        "• Dự phòng: mở `results/demo/*.html`",
    ], size=15)
    d.box(s, 8.5, 1.45, 4.16, 5.15, "teal", "Kịch bản", [
        "**d1.** Gửi tiền rồi mới trừ số dư: câu lệnh gửi tiền phải có điểm cao",
        "**d2.** Sửa theo Checks-Effects-Interactions: so điểm với d1",
        "**d3.** Có `nonReentrant` vẫn có thể bị báo: mô hình không thấy modifier",
        "**d4.** HTML tô đúng dòng cho câu lệnh nhiều dòng",
        "Điểm: d1 ‹…›, d2 ‹…›, d3 ‹…›",
    ], size=15)


# --------------------------------------------------------------- 5. kết luận
def part5(d):
    d.section("05", "Kết luận", FOOT_SEC)
    s = d.slide("Ưu và nhược điểm của phương pháp", DANH,
                "Mỗi dòng là một nhận định cần kiểm, cột Kết quả điền sau lần chạy chính thức. Điểm nào kết quả không "
                "ủng hộ thì nói thẳng, không bỏ đi. Báo cáo mục 4.6 có thêm N5 (kết quả trên GPU lệch nhẹ giữa hai lần chạy).")
    d.table(s, L, 1.35, CW, [
        ["", "Nhận định", "Kiểm bằng", "Kết quả"],
        ["U1", "Chỉ ra câu lệnh, không chỉ hợp đồng", "F1 câu lệnh, demo", "‹…›"],
        ["U2", "Học cú pháp, không phụ thuộc tên biến", "Q1", "‹…›"],
        ["U3", "Dùng ngữ cảnh luồng điều khiển", "Q2, so với B0b", "‹…›"],
        ["U4", "Không cần luật viết tay", "Q3", "‹…›"],
        ["N1", "Tree-LSTM làm huấn luyện chậm hơn", "Thời gian epoch, so với B2", "‹…›"],
        ["N2", "Không thấy modifier, hàm nội bộ, def-use", "Phân tích lỗi E-05", "‹…›"],
        ["N3", "Học chỗ đặt khóa, không học lỗ hổng đã xác nhận", "Q5", "‹…›"],
        ["N4", "Phụ thuộc ngưỡng τ khi lệch lớp mạnh", "F1 so với PR-AUC", "‹…›"],
    ], [0.8, 5.9, 3.3, 2.0], size=15, row_h=0.5)

    s = d.slide("Kết luận và hạn chế", DANH,
                "Mục 5.2 của báo cáo (một câu cho mỗi câu hỏi Q1–Q5, kèm số và run_id) viết sau lần chạy chính thức.")
    d.box(s, L, 1.45, 5.8, 3.75, "blue", "Nhóm đã làm được", [
        "1. Hiện thực ba trụ cột của bài báo cho reentrancy",
        "2. Kiểm chứng bằng đáp án viết tay, Slither và dữ liệu của tác giả",
        "3. Chọn trên validation, khóa test, truy về `run_id`",
        "4. Q1–Q5: ‹một câu cho mỗi câu hỏi›",
    ], size=17, spacing=10)
    d.box(s, C2, 1.45, 5.8, 3.75, "orange", "Hạn chế", [
        "• Nhãn đo chỗ đặt khóa; người chấm nhãn là tác tử AI",
        "• Chỉ thấy thân hàm: không modifier, không def-use, không liên thủ tục",
        "• Chỉ reentrancy, Solidity 0.4–0.8; chỉ 3 seed",
        "• Còn 11 điểm khác bài báo (sổ căn cứ mục 14)",
    ], size=17, spacing=10)
    d.plain(s, L, 5.55, CW, 1.05, "green",
            "**Thông điệp:** ý tưởng SBP cho rất nhiều nhãn mức câu lệnh mà không cần gán tay, nhưng nhãn đo **chỗ lập "
            "trình viên đặt khóa**, chưa phải lỗ hổng đã xác nhận.", size=17)

    s = d.slide("Hướng phát triển và sản phẩm bàn giao", DANH,
                "Mỗi hướng phát triển gắn với một hạn chế ở slide trước.")
    d.box(s, L, 1.45, 5.8, 3.75, "orange", "Hướng phát triển", [
        "• Chuyên gia kiểm tra nhãn; báo chỉ số trên nhãn đã kiểm tra",
        "• Thêm cạnh def-use (X-05), phân tích liên thủ tục",
        "• Thêm một loại SBP hoặc lỗ hổng thứ hai",
        "• Embedding tiền huấn luyện thay cho học từ đầu",
    ], size=17, spacing=10)
    d.box(s, C2, 1.45, 5.8, 3.75, "green", "Sản phẩm bàn giao", [
        "• Mã nguồn `sbpvd`: dữ liệu → đồ thị → mô hình → demo",
        "• `data-v1` có tệp khóa sha256; registry ghi mọi lần chạy",
        "• Báo cáo và ngân hàng 24 câu hỏi phản biện",
    ], size=17, spacing=10)
    d.plain(s, L, 5.55, CW, 1.05, "blue",
            "**Tái lập bằng một lệnh:** `run-full.ps1 -Grid full -Device cuda` (Windows) hoặc `run-full.sh` (Linux); "
            "`--verify` đối chiếu mọi bảng với registry.", size=17)


# --------------------------------------------------------------- kết, dự phòng
def closing(d):
    d.closing("Xin chân thành cảm ơn!", "Kính mong nhận được ý kiến của quý thầy cô",
              ["Nhi · Trường · Danh", GROUP])
    d.section("+", "Slide dự phòng cho phần hỏi đáp", FOOT_SEC)

    s = d.slide("Dự phòng: lưới siêu tham số", DANH,
                "Chọn cấu hình có F1 câu lệnh trên validation cao nhất; hòa thì chọn mô hình ít tham số hơn. "
                "Lưới thu gọn chỉ dùng khi thiếu tài nguyên; E-04 chạy lưới đầy đủ.")
    d.table(s, L, 1.35, CW, [
        ["Tham số", "Lưới đầy đủ", "Lưới thu gọn", "Cấu hình chọn"],
        ["d_h", "{64, 128}", "64", "‹…›"],
        ["Số lớp L", "{1, 2, 3}; B3: 0", "{1, 2, 3}", "‹…›"],
        ["Dropout", "{0,1; 0,3}", "0,1", "‹…›"],
        ["lr", "{0,002; 0,0005}", "{0,002; 0,0005}", "‹…›"],
        ["Số run", "56 (SS-GNN 24, B2 24, B3 8)", "14", "—"],
    ], [2.4, 3.9, 2.9, 2.8], size=16, row_h=0.55)
    d.plain(s, L, 5.0, CW, 1.0, "blue",
            "Mọi lần chọn chỉ dùng **validation**, seed 0. Tập test chỉ đọc với cấu hình final.", size=17)

    s = d.slide("Dự phòng: không so với 91,40% / 89,77%", DANH,
                "Nếu bị hỏi 'mô hình của nhóm tốt hay kém hơn bài báo': không trả lời được bằng số, và nói rõ vì sao. "
                "Table 7 còn chỗ không nhất quán: P và R của SS-GNN đảo chỗ so với Table 5, F1 của GAT tính lại là 78,53 "
                "thay vì 75,52 (TLT-21).")
    d.box(s, L, 1.45, CW, 2.9, "orange", "Năm lý do", [
        "1. Đó là kết quả **cấp hợp đồng** [TL, tr. 5]; kết quả chính của nhóm là mức câu lệnh",
        "2. Khác dữ liệu: nhóm lọc trùng, chia theo nhóm; BSP_SC xáo rồi cắt theo đồ thị [NTC]",
        "3. Khác luật nhãn: nhóm đặt ở câu lệnh gọi ra ngoài; mẫu của tác giả đặt ở nút modifier [NTC]",
        "4. Khác mô hình: không def-use, không InferCode, tự chọn L, K, lr",
        "5. Bảng mức câu lệnh của bài báo gộp 7 loại lỗ hổng [TLT-19, TLT-20]",
    ], size=16)
    d.plain(s, L, 4.75, CW, 1.0, "green",
            "Phép so có ý nghĩa là **trong cùng dữ liệu, cùng nhãn, cùng cách đo**: SS-GNN với B0–B3.", size=18)

    s = d.slide("Dự phòng: đối chiếu dữ liệu của tác giả", NHI,
                "Dữ liệu của tác giả không có giấy phép: nhóm chỉ báo số tổng hợp, không chép mã. Vì đơn vị nhãn khác nhau, "
                "chỉ số của nhóm không so trực tiếp được với số của bài báo.")
    for i, (c, big, lab) in enumerate((
            ("blue", "12.013 hàm", "trong tệp nén của tác giả được gán `nonReentrant`"),
            ("green", "96,4%", "trong số đó nhóm cũng nhận là có khóa"),
            ("teal", "99,4%", "câu lệnh lời gọi tác giả gán nhãn cũng là nhãn 1 của nhóm"))):
        d.stat(s, L + i * 4.05, 1.3, 3.85, 2.15, c, big, lab)
    d.box(s, L, 3.85, CW, 2.2, "orange", "Khác nhau ở đâu", [
        "• Tác giả nhận khóa theo **tên**; nhóm theo **hành vi**: thêm 134 hàm khóa tên khác, từ chối 355 hàm "
        "(210 khóa bằng assembly)",
        "• Nhãn đặt ở chỗ khác: tác giả ở nút modifier, nhóm ở câu lệnh có lời gọi ra ngoài",
        "• Trong 12.013 hàm: 58,9% có mẫu đã gỡ khóa; 37,5% không có lời gọi ra ngoài trong thân",
    ], size=16)

    s = d.slide("Dự phòng: chuẩn hóa cú pháp solc", TRUONG,
                "Chuẩn hóa làm ngay khi đọc AST, để cùng một câu lệnh ở solc 0.4 và 0.8 cho cùng hình dạng cây.")
    d.table(s, L, 1.35, CW, [
        ["Cú pháp cũ (0.4–0.6)", "Dạng mới"],
        ["`.call.value(v).gas(g)(…)`", "`call{value: v, gas: g}(…)`"],
        ["`now`, `sha3`, `suicide`", "`block.timestamp`, `keccak256`, `selfdestruct`"],
        ["Gọi sự kiện không có `emit`", "`emit`"],
    ], [6.0, 6.0], size=16, row_h=0.55)
    d.plain(s, L, 4.1, CW, 1.2, "blue",
            "`msg.sender.call.value(x)()` (0.4.26) cho cùng hình dạng cây với cú pháp 0.8, chỉ thiếu đối số `\"\"` mà "
            "cú pháp cũ không có.", size=17)

    s = d.slide("Tài liệu tham khảo", DANH, "Mã TL, TLT, NTC tra ở implement/docs/evidence-log.md.")
    textbox(s, L, 1.3, CW, 5.4, [
        "[1] J. Cai, B. Li, T. Zhang, J. Zhang, X. Sun. Fine-grained smart contract vulnerability detection by "
        "heterogeneous code feature learning and automated dataset construction. Journal of Systems and Software 209, "
        "111919, 2024. doi:10.1016/j.jss.2023.111919",
        "[2] K. S. Tai, R. Socher, C. D. Manning. Improved semantic representations from tree-structured LSTM networks. "
        "ACL, 2015.",
        "[3] Y. Li và cộng sự. Gated graph sequence neural networks. 2015.",
        "[4] T. N. Kipf, M. Welling (2016); P. Veličković và cộng sự (2017); S. Brody và cộng sự (2021): GCN, GAT, GATv2.",
        "[5] J. Feist và cộng sự. Slither: a static analysis framework for smart contracts. 2019.",
        "[6] T. Durieux và cộng sự. Empirical review of automated analysis tools on 47,587 Ethereum smart contracts "
        "(SmartBugs-wild). ICSE, 2020.",
        "[7] `sbp_dataset` của nhóm tác giả: github.com/smartcontract-detect-yzu/sbp_dataset",
    ], size=15, spacing=8)


def main():
    d = Report()
    opening(d)
    part1(d)
    part2(d)
    overview(d)
    data_part(d)
    graph_part(d)
    model_part(d)
    part4(d)
    part5(d)
    closing(d)
    d.save(OUT)


if __name__ == "__main__":
    main()
