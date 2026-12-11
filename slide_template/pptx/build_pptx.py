# -*- coding: utf-8 -*-
"""
Dựng 2 tệp PPTX mẫu cho nhóm nghiên cứu (cùng hệ thiết kế với template LaTeX):
  JournalClub_Template.pptx   -- trình bày bài báo
  BaoVe_Template.pptx         -- bảo vệ khóa luận / báo cáo hội nghị
Mở bằng PowerPoint hoặc nhập vào Canva (Tạo thiết kế > Nhập tệp).

  python build_pptx.py

Cần: python-pptx, Pillow, PyMuPDF (để chuyển hình PDF của bản LaTeX sang PNG).
Chữ: Montserrat (cài từ ../fonts; Canva có sẵn). Kích thước tối thiểu 16 pt.
"""
import re
from pathlib import Path

import fitz
from PIL import Image, ImageDraw, ImageFilter
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
LATEX = HERE.parent / "latex"
ASSET = HERE / "assets"
ASSET.mkdir(exist_ok=True)
FONT = "Montserrat"

C = {k: RGBColor.from_string(v) for k, v in dict(
    blue="1591DA", sky="3BBDF2", steel="5E8FC6", navy="16233F", ink="1E2433", grey="5B6475",
    light="EEF5FC", line="C9DAEC", orange="E8871E", red="D9364B", green="1F9D6B",
    purple="7048C8", teal="0F9BA8", white="FFFFFF").items()}
HEX = dict(blue="1591DA", sky="3BBDF2", steel="5E8FC6", navy="16233F", light="EEF5FC", line="C9DAEC")
W, H = 13.333, 7.5          # inch, 16:9
BAND = 0.875                # dải tiêu đề
FOOT = 0.38                 # chân trang
MARGIN = 0.67


def tint(name, amount=0.07):
    """màu nhạt: trộn amount của màu với trắng (như colback=#2!6!white)."""
    r, g, b = C[name]
    mix = lambda v: int(round(255 - (255 - v) * amount))
    return RGBColor(mix(r), mix(g), mix(b))


# --------------------------------------------------------------- ảnh nền
def hex2rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def gradient(w, h, c1, c2):
    a, b = hex2rgb(c1), hex2rgb(c2)
    im = Image.new("RGB", (w, h))
    px = im.load()
    for x in range(w):
        t = x / max(1, w - 1)
        col = tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
        for y in range(h):
            px[x, y] = col
    return im


def netmotif(draw, ox, oy, s, color):
    L1 = [(0, y) for y in (0.0, 0.9, 1.8, 2.7)]
    L2 = [(1.3, y) for y in (0.45, 1.35, 2.25)]
    L3 = [(2.6, y) for y in (0.9, 1.8)]
    P = lambda p: (ox + p[0] * s, oy + p[1] * s)
    for A, B in ((L1, L2), (L2, L3)):
        for p in A:
            for q in B:
                draw.line([P(p), P(q)], fill=color, width=max(1, int(s * 0.04)))
    for p in L1 + L2 + L3:
        x, y = P(p)
        r = s * 0.11
        draw.ellipse([x - r, y - r, x + r, y + r], fill=color)


def make_backgrounds():
    dpi = 150
    # dải tiêu đề
    bw, bh = int(W * dpi), int(BAND * dpi)
    band = gradient(bw, bh, HEX["blue"], HEX["steel"]).convert("RGBA")
    over = Image.new("RGBA", band.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    r = int(2.1 / 2.54 * 2.117 * dpi / 2.117)   # bán kính tương đương 2,1 cm trên slide beamer
    cx = bw - int(4.2 * 0.833 * dpi)
    d.ellipse([cx - r * 2, -r * 2, cx + r * 2, r * 2], fill=(255, 255, 255, 18))
    d.ellipse([int(1.0 * dpi) - r, bh - r, int(1.0 * dpi) + r, bh + r], fill=(255, 255, 255, 15))
    Image.alpha_composite(band, over).convert("RGB").save(ASSET / "band.png")
    # nền trang phần / trang kết
    sw, sh = int(W * dpi), int(H * dpi)
    sec = gradient(sw, sh, HEX["navy"], "176AA6").convert("RGBA")
    over = Image.new("RGBA", sec.size, (0, 0, 0, 0))
    netmotif(ImageDraw.Draw(over), sw * 0.78, sh * 0.30, dpi * 0.75, (255, 255, 255, 34))
    Image.alpha_composite(sec, over).convert("RGB").save(ASSET / "section_bg.png")
    over = Image.new("RGBA", sec.size, (0, 0, 0, 0))
    netmotif(ImageDraw.Draw(over), sw * 0.84, sh * 0.62, dpi * 0.6, (255, 255, 255, 26))
    Image.alpha_composite(sec, over).convert("RGB").save(ASSET / "closing_bg.png")
    # nền trang bìa
    tb = Image.new("RGBA", (sw, sh), (247, 251, 254, 255))
    d = ImageDraw.Draw(tb)
    step = int(0.6 / 2.54 * 2.117 * dpi)
    for x in range(step // 2, sw, step):
        for y in range(step // 2, sh, step):
            d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=hex2rgb(HEX["line"]))
    shp = Image.new("RGBA", tb.size, (0, 0, 0, 0))
    d2 = ImageDraw.Draw(shp)
    k = dpi * 0.833   # 1 cm beamer -> inch PPT
    d2.rounded_rectangle([-1.5 * k, -1.2 * k, 4.5 * k, 3.0 * k], radius=int(1.1 * k), fill=(59, 189, 242, 200))
    d2.polygon([(-1.4 * k, sh + 0.8 * k), (3.2 * k, sh + 0.8 * k), (1.0 * k, sh - 2.8 * k), (-1.4 * k, sh - 2.8 * k)],
               fill=(94, 143, 198, 190))
    shp = shp.filter(ImageFilter.GaussianBlur(1))
    tb = Image.alpha_composite(tb, shp)
    netmotif(ImageDraw.Draw(tb), 0.9 * k, sh - (3.35 + 2.7) * k, k, (255, 255, 255, 230))
    tb.convert("RGB").save(ASSET / "title_bg.png")
    # hình của bản LaTeX -> PNG
    for f in ("fig_method", "fig_results"):
        pdf = LATEX / "figs" / f"{f}.pdf"
        if pdf.exists():
            with fitz.open(str(pdf)) as doc:
                doc[0].get_pixmap(dpi=300).save(str(ASSET / f"{f}.png"))


# --------------------------------------------------------------- chữ
TOKEN = re.compile(r"(\*\*[^*]+\*\*|‹[^›]+›)")


def add_runs(par, text, size, color="ink", bold=False, ph="orange"):
    """**đậm**, ‹ô giữ chỗ› (cam nghiêng; trên nền tối dùng ph=màu chữ nền)."""
    for part in TOKEN.split(text):
        if not part:
            continue
        run = par.add_run()
        f = run.font
        f.name, f.size = FONT, Pt(size)
        if part.startswith("**"):
            run.text, f.bold, f.color.rgb = part[2:-2], True, C[color]
        elif part.startswith("‹"):
            run.text, f.italic, f.bold, f.color.rgb = part, True, bold, C[ph]
        else:
            run.text, f.bold, f.color.rgb = part, bold, C[color]


def textbox(slide, x, y, w, h, lines, size=18, color="ink", bold=False, align=PP_ALIGN.LEFT,
            anchor=MSO_ANCHOR.TOP, spacing=4, ph="orange"):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for m in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, m, Inches(0.04))
    if isinstance(lines, str):
        lines = [lines]
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(spacing)
        add_runs(p, ln, size, color, bold, ph)
    return tb


def rect(slide, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.RECTANGLE, radius=None, lw=1.0):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(lw)
    s.shadow.inherit = False
    return s


# --------------------------------------------------------------- thành phần slide
class Deck:
    def __init__(self, presenter, short, group_short):
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = Inches(W), Inches(H)
        self.presenter, self.short, self.group_short = presenter, short, group_short
        self.slides = []

    def blank(self):
        s = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        return s

    def content(self, title):
        s = self.blank()
        s.shapes.add_picture(str(ASSET / "band.png"), 0, 0, Inches(W), Inches(BAND))
        for img, x in (("vnuhcm_small.png", 0), ("uit_small.png", None)):
            pic_h = BAND - 0.08
            im = Image.open(LATEX / "assets" / img)
            pic_w = pic_h * im.width / im.height
            px = 0.04 if x == 0 else W - pic_w - 0.04
            rect(s, px - 0.04, 0, pic_w + 0.08, BAND, fill=C["white"])
            s.shapes.add_picture(str(LATEX / "assets" / img), Inches(px), Inches(0.04), Inches(pic_w), Inches(pic_h))
        textbox(s, 1.9, 0.08, W - 3.8, BAND - 0.16, title, size=26, color="white", bold=True,
                align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, ph="white")
        self.slides.append(("content", s))
        return s

    def footers(self):
        n_total = sum(1 for k, _ in self.slides if k == "content")
        i = 0
        for kind, s in self.slides:
            if kind != "content":
                continue
            i += 1
            y = H - FOOT
            pill = rect(s, 0.2, y + 0.05, 1.9, FOOT - 0.12, fill=C["navy"], shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.3)
            textbox(s, 0.2, y + 0.04, 1.9, FOOT - 0.1, self.group_short, size=11, color="white", bold=True,
                    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, ph="white")
            rect(s, W - 7.4, y, 6.3, FOOT, fill=C["sky"], shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.5)
            textbox(s, W - 7.4, y, 6.3, FOOT, f"{self.presenter} · {self.short}", size=12, color="white", bold=True,
                    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, ph="white")
            rect(s, W - 1.1, y, 1.1, FOOT, fill=tint("line", 0.7))
            textbox(s, W - 1.1, y, 1.1, FOOT, f"{i}/{n_total}", size=13, color="navy", bold=True,
                    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    def box(self, s, x, y, w, h, color, title, lines, size=18, icon=""):
        rect(s, x, y, w, h, fill=tint(color), line=C[color], shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06, lw=1.25)
        tw = min(w - 0.3, 0.32 + 0.135 * len(icon + title))
        rect(s, x + 0.2, y - 0.2, tw, 0.4, fill=C[color], shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.3)
        textbox(s, x + 0.2, y - 0.2, tw, 0.4, (icon + " " if icon else "") + title, size=15, color="white",
                bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, ph="white")
        textbox(s, x + 0.15, y + 0.27, w - 0.3, h - 0.35, lines, size=size)

    def plain(self, s, x, y, w, h, color, lines, size=19):
        rect(s, x, y, w, h, fill=tint(color), shape=MSO_SHAPE.RECTANGLE)
        rect(s, x, y, 0.07, h, fill=C[color])
        textbox(s, x + 0.2, y + 0.08, w - 0.3, h - 0.16, lines, size=size, anchor=MSO_ANCHOR.MIDDLE)

    def stat(self, s, x, y, w, h, color, big, label):
        rect(s, x, y, w, h, fill=tint(color, 0.08), shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08)
        rect(s, x + 0.12, y, w - 0.24, 0.06, fill=C[color])
        textbox(s, x + 0.1, y + 0.2, w - 0.2, 0.6, big, size=26, color=color, bold=True, align=PP_ALIGN.CENTER)
        textbox(s, x + 0.1, y + 0.85, w - 0.2, h - 0.95, label, size=16, color="grey", align=PP_ALIGN.CENTER)

    def table(self, s, x, y, w, rows, col_w, size=16, row_h=0.42):
        shape = s.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(row_h * len(rows)))
        tbl = shape.table
        for j, cw in enumerate(col_w):
            tbl.columns[j].width = Inches(cw)
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                cell = tbl.cell(i, j)
                cell.fill.solid()
                cell.fill.fore_color.rgb = C["navy"] if i == 0 else (C["white"] if i % 2 else tint("blue", 0.06))
                cell.margin_left = cell.margin_right = Inches(0.08)
                tf = cell.text_frame
                tf.paragraphs[0].text = ""
                add_runs(tf.paragraphs[0], val, size, "white" if i == 0 else "ink", bold=(i == 0),
                         ph="white" if i == 0 else "orange")
        return tbl

    def figure(self, s, name, x, y, max_w, max_h):
        p = ASSET / f"{name}.png"
        if not p.exists():
            return
        im = Image.open(p)
        sc = min(max_w / im.width, max_h / im.height)
        w, h = im.width * sc, im.height * sc
        s.shapes.add_picture(str(p), Inches(x + (max_w - w) / 2), Inches(y), Inches(w), Inches(h))
        return h

    def readfig(self, s, x, y, w, text):
        textbox(s, x, y, w, 0.7, "**Cách đọc hình:** " + text, size=16, color="grey")

    def section(self, num, title, footer):
        s = self.blank()
        s.shapes.add_picture(str(ASSET / "section_bg.png"), 0, 0, Inches(W), Inches(H))
        textbox(s, 0.95, 1.9, 6, 1.6, num, size=110, color="sky", bold=True)
        textbox(s, 1.0, 3.75, 9.5, 1.6, title, size=36, color="white", bold=True)
        textbox(s, 1.0, H - 1.0, 10, 0.4, footer, size=12, color="line", ph="line")
        self.slides.append(("section", s))

    def closing(self, big, sub, contact):
        s = self.blank()
        s.shapes.add_picture(str(ASSET / "closing_bg.png"), 0, 0, Inches(W), Inches(H))
        textbox(s, 0.5, 1.7, W - 1, 1.1, big, size=54, color="white", bold=True, align=PP_ALIGN.CENTER)
        textbox(s, 0.5, 2.85, W - 1, 0.6, sub, size=22, color="sky", align=PP_ALIGN.CENTER)
        textbox(s, 0.5, 3.6, W - 1, 0.9, contact, size=17, color="line", align=PP_ALIGN.CENTER, ph="line")
        rect(s, W / 2 - 1.55, H - 1.35, 3.1, 0.85, fill=C["white"])
        for img, x in (("vnuhcm_logo.png", W / 2 - 1.45), ("uit_logo.png", W / 2 + 0.25)):
            im = Image.open(LATEX / "assets" / img)
            hh = 0.7
            s.shapes.add_picture(str(LATEX / "assets" / img), Inches(x), Inches(H - 1.28), Inches(hh * im.width / im.height), Inches(hh))
        self.slides.append(("closing", s))

    def title(self, kicker, title, subtitle, info_lines, badge="JOURNAL\nCLUB"):
        s = self.blank()
        s.shapes.add_picture(str(ASSET / "title_bg.png"), 0, 0, Inches(W), Inches(H))
        im1 = Image.open(LATEX / "assets" / "uit_logo.png")
        im2 = Image.open(LATEX / "assets" / "vnuhcm_logo.png")
        hh = 0.8
        w1, w2 = hh * im1.width / im1.height, hh * im2.width / im2.height
        s.shapes.add_picture(str(LATEX / "assets" / "uit_logo.png"), Inches(W - 0.5 - w1), Inches(0.42), Inches(w1), Inches(hh))
        rect(s, W - 0.5 - w1 - 0.25, 0.55, 0.02, 0.55, fill=C["grey"])
        s.shapes.add_picture(str(LATEX / "assets" / "vnuhcm_logo.png"), Inches(W - 0.5 - w1 - 0.5 - w2), Inches(0.42), Inches(w2), Inches(hh))
        textbox(s, 3.4, 2.0, 9.4, 0.45, kicker, size=17, color="grey", bold=True, align=PP_ALIGN.RIGHT)
        textbox(s, 2.9, 2.45, 9.9, 1.5, title, size=36, color="navy", bold=True, align=PP_ALIGN.RIGHT,
                anchor=MSO_ANCHOR.MIDDLE)
        textbox(s, 3.4, 4.0, 9.4, 0.9, subtitle, size=19, color="blue", align=PP_ALIGN.RIGHT)
        rect(s, 2.9, H - 1.75, 9.9, 1.2, fill=C["white"], line=C["line"], shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.25)
        textbox(s, 3.1, H - 1.68, 9.5, 1.05, info_lines, size=17, color="navy", anchor=MSO_ANCHOR.MIDDLE, spacing=2)
        rect(s, 0.75, H - 1.95, 1.2, 1.2, fill=C["navy"], shape=MSO_SHAPE.OVAL)
        textbox(s, 0.75, H - 1.95, 1.2, 1.2, badge.split("\n"), size=12, color="white", bold=True,
                align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, spacing=0)
        self.slides.append(("title", s))
        return s

    def save(self, path):
        self.footers()
        self.prs.save(str(path))
        print("[OK ]", path.name, len(self.prs.slides._sldIdLst), "slide")


# --------------------------------------------------------------- nội dung mẫu
INFO = ["**‹Họ tên người trình bày›**   |   GVHD: ‹Học hàm, học vị, họ tên GVHD›",
        "‹Nơi trình bày›, ‹dd/mm/yyyy›   |   Trường Đại học Công nghệ Thông tin, ĐHQG-HCM"]
GROUP = "‹Tên nhóm nghiên cứu›"


def journal_club():
    d = Deck("‹Họ tên›", "‹Tên ngắn bài báo›", "‹Tên viết tắt›")
    d.title(f"{GROUP}  |  Journal club", "‹Tên bài báo được trình bày›",
            "‹Tác giả và cộng sự› · ‹Hội nghị hoặc tạp chí, năm›", INFO)

    s = d.content("Bài báo trong một slide")
    rect(s, MARGIN, 1.25, W - 2 * MARGIN, 2.6, fill=C["light"], line=C["blue"], shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06, lw=1.5)
    textbox(s, MARGIN + 0.25, 1.4, 8.6, 2.4, ["‹Tên đầy đủ của bài báo›", "‹Tác giả 1›, ‹Tác giả 2›, …",
            "‹Hội nghị hoặc tạp chí›, ‹năm› (‹hạng: A*, Q1, …›)", "https://doi.org/10.xxxx/xxxxx"], size=19)
    rect(s, W - MARGIN - 2.3, 1.45, 1.9, 1.9, fill=C["white"], line=C["grey"], lw=1.0)
    textbox(s, W - MARGIN - 2.3, 1.45, 1.9, 1.9, ["Mã QR", "(Canva: ứng dụng QR Code)"], size=14, color="grey",
            align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    d.box(s, MARGIN, 4.4, W - 2 * MARGIN, 1.5, "blue", "Một câu tóm tắt",
          ["Bài báo giải quyết **‹vấn đề gì›** bằng **‹ý tưởng chính›**, và cho thấy **‹kết quả quan trọng nhất, có con số›**."])

    s = d.content("Nội dung trình bày")
    for i, t in enumerate(["Bối cảnh và vấn đề", "Phương pháp", "Thực nghiệm", "Phân tích phê bình"]):
        rect(s, 1.4, 1.6 + i * 0.85, 0.5, 0.5, fill=C["blue"], shape=MSO_SHAPE.OVAL)
        textbox(s, 1.4, 1.6 + i * 0.85, 0.5, 0.5, str(i + 1), size=18, color="white", bold=True,
                align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        textbox(s, 2.1, 1.6 + i * 0.85, 7, 0.5, t, size=22, bold=True, anchor=MSO_ANCHOR.MIDDLE)

    d.section("01", "Bối cảnh và vấn đề", f"{GROUP} · ‹Tên ngắn bài báo›")
    s = d.content("Vấn đề mà bài báo giải quyết")
    d.plain(s, MARGIN, 1.2, W - 2 * MARGIN, 0.9, "orange",
            "**Vấn đề:** ‹Một câu hỏi mà người nghe cũng tự hỏi; ví dụ: vì sao IDS học sâu vẫn bỏ sót tấn công mới?›")
    d.box(s, MARGIN, 2.7, 5.8, 3.2, "steel", "Bối cảnh",
          ["‹2–3 câu: hệ thống, dữ liệu, người dùng. Dùng một tình huống cụ thể thay vì định nghĩa chung chung.›"])
    d.box(s, 6.85, 2.7, 5.8, 3.2, "red", "Vì sao các cách cũ chưa đủ",
          ["• ‹Hạn chế 1 của nghiên cứu trước, có trích dẫn›.", "• ‹Hạn chế 2›."])

    s = d.content("Câu hỏi nghiên cứu và đóng góp")
    d.box(s, MARGIN, 1.5, 5.8, 3.4, "purple", "Câu hỏi nghiên cứu", ["1. ‹RQ1: câu hỏi đo được›?", "2. ‹RQ2›?"])
    d.box(s, 6.85, 1.5, 5.8, 3.4, "green", "Đóng góp theo tác giả",
          ["1. ‹Đóng góp 1: phương pháp, dữ liệu hay đánh giá?›", "2. ‹Đóng góp 2›", "3. ‹Đóng góp 3›"])
    textbox(s, MARGIN, 5.2, W - 2 * MARGIN, 0.5,
            "Ghi đúng lời tác giả ở đây; nhận xét riêng để dành cho phần phân tích phê bình.", size=16, color="grey")

    d.section("02", "Phương pháp", f"{GROUP} · ‹Tên ngắn bài báo›")
    s = d.content("Tổng quan phương pháp")
    h = d.figure(s, "fig_method", MARGIN, 1.15, W - 2 * MARGIN, 3.0) or 2.7
    d.readfig(s, MARGIN, 1.2 + h, W - 2 * MARGIN,
              "đi theo luồng dữ liệu từ trái sang phải; thẻ cam là phần mới của bài, các thẻ xanh là bước đã có.")
    d.box(s, MARGIN, 5.25, W - 2 * MARGIN, 1.15, "blue", "Ý tưởng cốt lõi",
          ["‹Một câu giải thích vì sao mô-đun đề xuất giải quyết được hạn chế đã nêu ở phần 01.›"])

    d.section("03", "Thực nghiệm", f"{GROUP} · ‹Tên ngắn bài báo›")
    s = d.content("Thiết lập thực nghiệm")
    d.table(s, MARGIN, 1.3, W - 2 * MARGIN, [
        ["Thành phần", "Trong bài báo"],
        ["Dữ liệu", "‹tên tập dữ liệu, số mẫu, tỉ lệ lớp, khoảng thời gian›"],
        ["Cách chia", "‹ngẫu nhiên / theo thời gian / theo nhóm; vì sao›"],
        ["Baseline", "‹các phương pháp so sánh, có trích dẫn›"],
        ["Thước đo", "‹F1, PR-AUC, …; vì sao chọn›"],
        ["Tái lập", "‹mã nguồn công khai? siêu tham số? số lần chạy?›"]], [2.6, W - 2 * MARGIN - 2.6])
    d.box(s, MARGIN, 4.95, W - 2 * MARGIN, 1.25, "red", "Kiểm tra nhanh",
          ["Dữ liệu có thời gian mà chia ngẫu nhiên? Thiếu baseline mạnh? Chỉ báo accuracy với dữ liệu lệch lớp?"])

    s = d.content("Kết quả chính")
    d.figure(s, "fig_results", MARGIN, 1.2, 6.6, 4.6)
    d.box(s, 7.55, 1.5, 5.1, 2.0, "teal", "Đọc hình",
          ["Đề xuất đạt F1 ‹0,91›, hơn baseline mạnh nhất ‹0,05›; thanh lỗi không chồng nhau."])
    d.box(s, 7.55, 3.95, 5.1, 2.0, "blue", "Con số này nói gì?",
          ["‹Cải thiện này có ý nghĩa thực tế không, ví dụ bớt bao nhiêu cảnh báo giả mỗi ngày?›"])

    d.section("04", "Phân tích phê bình", f"{GROUP} · ‹Tên ngắn bài báo›")
    s = d.content("Điểm mạnh và điểm yếu")
    d.box(s, MARGIN, 1.4, 5.8, 2.6, "green", "Điểm mạnh", ["• ‹Điểm mạnh 1, kèm bằng chứng›.", "• ‹Điểm mạnh 2›."])
    d.box(s, 6.85, 1.4, 5.8, 2.6, "red", "Điểm yếu", ["• ‹Điểm yếu 1: giả định, dữ liệu, đánh giá›.", "• ‹Điểm yếu 2›."])
    d.box(s, MARGIN, 4.55, W - 2 * MARGIN, 1.35, "orange", "Mức tin cậy của kết luận",
          ["‹Kết luận nào được chứng minh chắc chắn, kết luận nào chỉ là gợi ý?›"])

    s = d.content("Liên hệ với nghiên cứu của nhóm")
    d.box(s, MARGIN, 1.5, 5.8, 3.2, "orange", "Áp dụng cho nhóm",
          ["• ‹Ý tưởng có thể dùng lại cho đề tài của nhóm›.", "• ‹Bộ dữ liệu hoặc mã nguồn có thể tận dụng›."])
    d.box(s, 6.85, 1.5, 5.8, 3.2, "purple", "Câu hỏi thảo luận", ["1. ‹Câu hỏi mở 1›?", "2. ‹Câu hỏi mở 2›?"])

    s = d.content("Tóm tắt")
    d.box(s, MARGIN, 1.6, W - 2 * MARGIN, 3.0, "blue", "3 điều cần nhớ về bài báo",
          ["1. ‹Vấn đề và ý tưởng chính, một câu›.", "2. ‹Kết quả quan trọng nhất, có con số›.",
           "3. ‹Hạn chế lớn nhất hoặc điều nhóm nên làm tiếp›."], size=20)

    d.closing("Xin cảm ơn!", "Câu hỏi và thảo luận", ["‹Họ tên người trình bày› · ‹MSSV›@gm.uit.edu.vn", GROUP])
    s = d.content("Tài liệu tham khảo")
    textbox(s, MARGIN, 1.4, W - 2 * MARGIN, 3, ["[1] ‹Tác giả›. ‹Tên bài báo được trình bày›. ‹Hội nghị›, ‹năm›.",
            "[2] ‹Tác giả›. ‹Bài liên quan›. ‹Nơi công bố›, ‹năm›."], size=17, spacing=8)
    d.save(HERE / "JournalClub_Template.pptx")


def defense():
    d = Deck("‹Họ tên›", "‹Tên ngắn của đề tài›", "‹Tên viết tắt›")
    d.title(f"{GROUP}  |  Bảo vệ khóa luận tốt nghiệp", "‹Tên đề tài: ngắn, nêu rõ bài toán và cách tiếp cận›",
            "‹Phụ đề nếu cần, ví dụ: ứng dụng cho phát hiện xâm nhập mạng›", INFO, badge="BẢO VỆ\nKHÓA LUẬN")

    s = d.content("Nội dung trình bày")
    for i, t in enumerate(["Đặt vấn đề", "Nghiên cứu liên quan", "Phương pháp đề xuất", "Thực nghiệm và đánh giá", "Kết luận"]):
        rect(s, 1.4, 1.45 + i * 0.85, 0.5, 0.5, fill=C["blue"], shape=MSO_SHAPE.OVAL)
        textbox(s, 1.4, 1.45 + i * 0.85, 0.5, 0.5, str(i + 1), size=18, color="white", bold=True,
                align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        textbox(s, 2.1, 1.45 + i * 0.85, 7, 0.5, t, size=22, bold=True, anchor=MSO_ANCHOR.MIDDLE)

    foot = f"{GROUP} · ‹Tên ngắn của đề tài›"
    d.section("01", "Đặt vấn đề", foot)
    s = d.content("Bối cảnh: vì sao bài toán này quan trọng")
    for i, (c, n) in enumerate((("red", "‹con số 1›"), ("orange", "‹con số 2›"), ("blue", "‹con số 3›"))):
        d.stat(s, MARGIN + i * 4.05, 1.3, 3.75, 1.9, c, n, "‹ý nghĩa của con số, có nguồn›")
    d.plain(s, MARGIN, 3.7, W - 2 * MARGIN, 1.0, "orange",
            "‹Một câu nối các con số với bài toán của đề tài: điều gì đang thiếu, ai chịu ảnh hưởng.›")

    s = d.content("Bài toán và câu hỏi nghiên cứu")
    d.box(s, MARGIN, 1.5, 5.8, 3.0, "steel", "Phát biểu bài toán",
          ["**Đầu vào:** ‹dữ liệu gì›.", "**Đầu ra:** ‹dự đoán hoặc quyết định gì›.", "**Ràng buộc:** ‹thời gian thực, ít nhãn, …›."])
    d.box(s, 6.85, 1.5, 5.8, 3.0, "purple", "Câu hỏi nghiên cứu", ["1. ‹RQ1›?", "2. ‹RQ2›?"])

    s = d.content("Đóng góp chính của đề tài")
    d.box(s, MARGIN, 1.5, W - 2 * MARGIN, 3.3, "green", "Đề tài đóng góp",
          ["1. **‹Phương pháp›:** ‹một câu, khác gì nghiên cứu trước›.", "2. **‹Dữ liệu hoặc công cụ›:** ‹một câu›.",
           "3. **‹Đánh giá›:** ‹kết quả chính, có con số›."], size=20)

    d.section("02", "Nghiên cứu liên quan", foot)
    s = d.content("So sánh với các nghiên cứu gần đây")
    d.table(s, MARGIN, 1.4, W - 2 * MARGIN, [
        ["Nghiên cứu", "‹Tiêu chí 1›", "‹Tiêu chí 2›", "‹Tiêu chí 3›", "‹Tiêu chí 4›"],
        ["‹Tác giả A› [1]", "✓", "✗", "✗", "một phần"],
        ["‹Tác giả B› [2]", "✓", "✓", "✗", "✗"],
        ["‹Tác giả C› [3]", "✗", "✓", "một phần", "✗"],
        ["**Đề tài này**", "✓", "✓", "✓", "✓"]], [4.0] + [(W - 2 * MARGIN - 4.0) / 4] * 4, size=17, row_h=0.55)
    textbox(s, MARGIN, 4.55, W - 2 * MARGIN, 0.5,
            "✓ có   ·   một phần   ·   ✗ không. Chọn tiêu chí làm nổi bật khoảng trống mà đề tài lấp đầy.", size=16, color="grey")

    d.section("03", "Phương pháp đề xuất", foot)
    s = d.content("Kiến trúc tổng thể")
    h = d.figure(s, "fig_method", MARGIN, 1.15, W - 2 * MARGIN, 3.0) or 2.7
    d.readfig(s, MARGIN, 1.2 + h, W - 2 * MARGIN,
              "dữ liệu đi từ trái sang phải; thẻ cam là phần đề tài đề xuất, các thẻ xanh là thành phần kế thừa.")
    d.box(s, MARGIN, 5.25, W - 2 * MARGIN, 1.15, "blue", "Vì sao thiết kế như vậy",
          ["‹Một câu nối mô-đun đề xuất với câu hỏi nghiên cứu RQ1.›"])

    s = d.content("‹Mô-đun đề xuất›: hoạt động thế nào")
    d.box(s, MARGIN, 1.45, 6.6, 4.3, "teal", "‹Tên thuật toán›",
          ["**Bước 1.** ‹mô tả, có ký hiệu›.", "**Bước 2.** ‹mô tả›.", "**Bước 3.** ‹mô tả›.",
           "**Ví dụ số:** ‹chạy tay thuật toán trên một đầu vào nhỏ›."])
    d.box(s, 7.65, 1.45, 5.0, 1.9, "blue", "Ký hiệu", ["x: ‹ý nghĩa›; θ: ‹ý nghĩa›; k: ‹ý nghĩa›."])
    d.box(s, 7.65, 3.85, 5.0, 1.9, "green", "Độ phức tạp", ["‹Thời gian và bộ nhớ, so với baseline.›"])

    d.section("04", "Thực nghiệm và đánh giá", foot)
    s = d.content("Thiết lập thực nghiệm")
    d.table(s, MARGIN, 1.4, 6.0, [["Tập dữ liệu", "Mô tả"], ["‹Tập 1›", "‹số mẫu, số lớp, thời gian›"],
                                  ["‹Tập 2›", "‹số mẫu, số lớp, thời gian›"]], [1.9, 4.1])
    d.box(s, 7.15, 1.45, 5.5, 3.6, "blue", "Giao thức đánh giá",
          ["• Chia dữ liệu: ‹theo thời gian, theo nhóm; lý do›.", "• Thước đo: ‹F1, PR-AUC, …›.",
           "• Mỗi cấu hình chạy ‹5› lần, báo trung bình và độ lệch chuẩn.", "• Phần cứng: ‹GPU, RAM›."])

    s = d.content("Kết quả chính")
    d.figure(s, "fig_results", MARGIN, 1.2, 6.6, 4.6)
    d.box(s, 7.55, 1.5, 5.1, 2.0, "teal", "Trả lời RQ1", ["‹Kết quả, có con số và so sánh với baseline mạnh nhất.›"])
    d.box(s, 7.55, 3.95, 5.1, 2.0, "blue", "Ý nghĩa thực tế", ["‹Ví dụ: giảm bao nhiêu cảnh báo giả mỗi ngày.›"])

    s = d.content("Nghiên cứu loại bỏ (ablation)")
    d.table(s, MARGIN, 1.4, W - 2 * MARGIN, [["Cấu hình", "F1", "PR-AUC", "Thay đổi"],
                                             ["Đầy đủ", "**‹0,91›**", "**‹0,94›**", "–"],
                                             ["Bỏ ‹thành phần A›", "‹0,87›", "‹0,90›", "−‹0,04›"],
                                             ["Bỏ ‹thành phần B›", "‹0,89›", "‹0,92›", "−‹0,02›"]],
            [5.0] + [(W - 2 * MARGIN - 5.0) / 3] * 3, size=17, row_h=0.5)
    d.box(s, MARGIN, 4.2, W - 2 * MARGIN, 1.3, "teal", "Trả lời RQ2", ["‹Thành phần nào đóng góp nhiều nhất, vì sao.›"])

    s = d.content("Phân tích lỗi")
    d.box(s, MARGIN, 1.5, 5.8, 3.0, "teal", "Một trường hợp mô hình sai",
          ["‹Mô tả một mẫu bị dự đoán sai: đầu vào, dự đoán, nhãn thật.›"])
    d.box(s, 6.85, 1.5, 5.8, 3.0, "orange", "Nguyên nhân",
          ["‹Giải thích vì sao sai và loại lỗi này chiếm bao nhiêu phần trăm.›"])

    d.section("05", "Kết luận", foot)
    s = d.content("Kết luận và hạn chế")
    d.box(s, MARGIN, 1.5, 5.8, 3.2, "blue", "Kết luận", ["1. ‹Trả lời RQ1, một câu›.", "2. ‹Trả lời RQ2, một câu›."])
    d.box(s, 6.85, 1.5, 5.8, 3.2, "orange", "Hạn chế",
          ["• ‹Hạn chế về dữ liệu›.", "• ‹Hạn chế về phương pháp hoặc đánh giá›."])
    s = d.content("Hướng phát triển và công bố liên quan")
    d.box(s, MARGIN, 1.5, 5.8, 3.2, "orange", "Hướng phát triển",
          ["• ‹Hướng 1, gắn với một hạn chế ở slide trước›.", "• ‹Hướng 2›."])
    d.box(s, 6.85, 1.5, 5.8, 3.2, "green", "Công bố", ["‹Tác giả›. ‹Tên bài›. ‹Hội nghị›, ‹năm›. (đã chấp nhận)"])

    d.closing("Xin chân thành cảm ơn!", "Kính mong nhận được ý kiến của quý thầy cô",
              ["‹Họ tên người trình bày› · ‹MSSV›@gm.uit.edu.vn", GROUP])
    s = d.content("Tài liệu tham khảo")
    textbox(s, MARGIN, 1.4, W - 2 * MARGIN, 3, ["[1] ‹Tác giả A›. ‹Tên bài›. ‹Nơi công bố›, ‹năm›.",
            "[2] ‹Tác giả B›. ‹Tên bài›. ‹Nơi công bố›, ‹năm›.", "[3] ‹Tác giả C›. ‹Tên bài›. ‹Nơi công bố›, ‹năm›."],
            size=17, spacing=8)
    d.save(HERE / "BaoVe_Template.pptx")


if __name__ == "__main__":
    make_backgrounds()
    journal_club()
    defense()
