"""A small, fixed-page typesetter with guards on all table columns and page bottoms."""

import csv
import json
import os
import re
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics as fonts
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "paper"
W, H = 612, 842
L = 65
R = W - L
B = H - 64
TW = R - L
INK = "#142D3B"
BODY = "#162F39"
DIM = "#465F69"
FAINT = "#94A5A7"
LINE = "#CEDEDD"
TEAL = "#00685D"
LIGHT = "#E7F3EF"
WARM = "#AB4228"
OCHRE = "#A4630C"
WHITE = "#FFFFFF"
SERIF = "Book"
BOLD = "BookBold"
ITALIC = "BookItalic"
SANS = "Label"
HEAVY = "LabelBold"
MONO = "Digits"


def data(name):
    return json.loads((DATA / (name + ".json")).read_text())


def rows(name):
    with (DATA / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def load_fonts():
    folder = Path(os.environ.get("STUDY_FONTS", "fonts"))
    paths = {
        SERIF: "LinLibertine_R_G",
        BOLD: "LinLibertine_RB_G",
        ITALIC: "LinLibertine_RI_G",
        "BookBI": "LinLibertine_RBI_G",
        SANS: "NotoSans-Regular",
        HEAVY: "NotoSans-Bold",
        "LabelI": "NotoSans-Italic",
        "LabelBI": "NotoSans-BoldItalic",
        MONO: "LiberationMono-Regular",
    }
    for name, stem in paths.items():
        fonts.registerFont(TTFont(name, str(folder / (stem + ".ttf"))))
    fonts.registerFontFamily(SERIF, normal=SERIF, bold=BOLD, italic=ITALIC, boldItalic="BookBI")
    fonts.registerFontFamily(SANS, normal=SANS, bold=HEAVY, italic="LabelI", boldItalic="LabelBI")


def length(s, font, size):
    return fonts.stringWidth(str(s), font, size)


def mark(s):
    return re.sub(r"\[([0-9]+)\]", r'<link href="#ref\1" color="#00685D">[\1]</link>', s)


def link(url, body):
    return f'<link color="{TEAL}" href="{url}">{body}</link>'


def number(n, d=1):
    return f"{n:,.{d}f}"


def pct(x, d=1):
    return f"{x * 100:.{d}f}%"


def diff(x, d=1):
    return f"{x * 100:+.{d}f}" if abs(x) * 100 >= 0.5 * 10 ** (-d) else f"{0:.{d}f}"


def probability(x):
    if x is None:
        return "-"
    return "<0.001" if x < 0.001 else f"{x:.3f}"


def ci(r, d=1):
    return f"{r['lower'] * 100:.{d}f} to {r['upper'] * 100:.{d}f}"


class Book:
    def __init__(self, file):
        load_fonts()
        file.parent.mkdir(exist_ok=True, parents=True)
        self.pdf = Canvas(str(file), pagesize=(W, H), invariant=True, pageCompression=True)
        c = self.pdf
        c.setTitle("What should a coding agent remember?")
        c.setAuthor("m3m | Research working paper")
        c.setSubject("Persistent handoffs, search, upkeep and capture across coding sessions")
        c.setCreator("Longitudinal coding study | Reproducible research edition")
        c.setViewerPreference("DisplayDocTitle", "true")
        self.p = 0
        self.y = 0
        self.overs = []
        self.links = set()
        self.pages = {}
        self.section = None
        self.section_depth = 0
        self.verbose = True
        self.refs = set()
        self.warn = set()

    def text(self, x, y, s, font=SANS, size=10, color=INK, align="left", limit=None, track=0):
        assert align in ("left", "right", "middle"), align
        t = str(s)
        self.check_chars(t, font)
        w = length(t, font, size) + track * max(len(t) - 1, 0)
        if limit is not None and w > limit + 0.1:
            self.overs.append((self.p, "label", round(w - limit, 1), t[:70]))
        if align == "right":
            x -= w
        if align == "middle":
            x -= w / 2
        if x < 9 or x + w > W - 9:
            self.overs.append((self.p, "edges", t[:76]))
        obj = self.pdf.beginText(x, H - y)
        obj.setFillColor(HexColor(color))
        obj.setFont(font, size)
        obj.setCharSpace(track)
        obj.textOut(t)
        obj.setCharSpace(0)
        self.pdf.drawText(obj)

    def check_chars(self, text, name):
        glyphs = fonts.getFont(name).face.charToGlyph
        missing = sorted({c for c in text if not c.isspace() and not glyphs.get(ord(c))})
        if missing:
            self.overs.append((self.p, name, "missing characters", missing, text[:80]))

    def line(self, x, y, x2, y2, color=LINE, w=0.6):
        self.pdf.setLineWidth(w)
        self.pdf.setStrokeColor(HexColor(color))
        self.pdf.line(x, H - y, x2, H - y2)

    def rect(self, x, y, w, h, fill):
        self.pdf.setFillColor(HexColor(fill))
        self.pdf.rect(x, H - y - h, w, h, fill=1, stroke=0)

    def dot(self, x, y, r, fill):
        self.pdf.setFillColor(HexColor(fill))
        self.pdf.circle(x, H - y, r, fill=1, stroke=0)

    def anchor(self, code):
        assert code not in self.links
        self.pdf.bookmarkHorizontalAbsolute(code, H - self.y + 16)
        self.links.add(code)

    def page(self, code, section, title, short=None):
        assert code not in self.links, ("Repeated PDF destination", code)
        if self.p:
            self.end()
        self.p += 1
        self.pages[code] = self.p
        self.pdf.bookmarkPage(code)
        self.links.add(code)
        if self.section:
            key = "group-" + code
            self.pdf.bookmarkPage(key)
            self.pdf.addOutlineEntry(self.section, key, level=self.section_depth - 1, closed=True)
            self.section = None
        self.pdf.addOutlineEntry(short or title or "Abstract", code, level=self.section_depth)
        self.text(L, 36, "m3m", HEAVY, 11, TEAL)
        self.text(L + 34, 36, "RESEARCH  /  WORKING PAPER", SANS, 7.7, DIM, track=0.83)
        self.text(R, 36, "DECEMBER  2026", MONO, 8.7, DIM, align="right", track=0.55)
        self.line(L, 48, R, 48, INK, 0.85)
        self.text(L, H - 29, "WHAT SHOULD A CODING AGENT REMEMBER?", SANS, 7.35, DIM, track=0.73)
        self.text(R, H - 29, str(self.p).rjust(2, "0"), MONO, 9.4, TEAL, "right")
        self.line(L, H - 44, R, H - 44, LINE)
        self.y = 79
        self.text(L, self.y, section.upper(), HEAVY, 8.2, TEAL, track=1.13)
        self.y += 10
        if title:
            self.text(L, self.y + 26, title, BOLD, 27.5, limit=TW)
            self.y += 42

    def space(self, n=6):
        self.y += n

    def para(
        self, copy, *, x=L, w=TW, y=None, size=12.25, leading=16.15, font=SERIF, color=BODY, gap=8
    ):
        flow = y is None
        if flow:
            y = self.y
        self.refs.update("ref" + s for s in re.findall(r"\[([0-9]+)\]", copy))
        content = mark(" ".join(copy.split()))
        style = ParagraphStyle(
            name="Body",
            fontName=font,
            fontSize=size,
            leading=leading,
            textColor=HexColor(color),
            allowOrphans=0,
            spaceShrinkage=0,
            allowWidows=0,
            splitLongWords=False,
            hyphenationLang="",
            embeddedHyphenation=0,
            spaceBefore=0,
            spaceAfter=0,
        )
        p = Paragraph(content, style)
        for fragment in p.frags:
            self.check_chars(fragment.text, fragment.fontName)
        _, height = p.wrap(w, 2000)
        for line in p.blPara.lines:
            width = line.extraSpace if hasattr(line, "extraSpace") else line[0]
            if width < -1:
                self.overs.append((self.p, "paragraph", round(-width, 1), content[:67]))
        p.drawOn(self.pdf, x, H - y - height)
        if flow:
            self.y += height + gap
        return height

    def lead(self, copy):
        self.para(copy, size=13.95, leading=18.3, color=INK, gap=13)

    def note(self, copy, **kw):
        self.para(copy, font=SANS, size=8.6, leading=12.2, color=DIM, gap=9, **kw)

    def head(self, copy):
        self.y += 15.1
        self.text(L, self.y, copy, BOLD, 15.6, INK, limit=TW)
        self.y += 6.5

    def rule(self):
        self.line(L, self.y, R, self.y, LINE, 0.65)
        self.y += 9

    def caption(self, num, copy):
        self.y += 4
        self.para(
            f'<font color="{TEAL}"><b>{num}</b></font> &nbsp; {copy}',
            font=SANS,
            size=8.65,
            leading=12.25,
            color=DIM,
            gap=12,
        )

    def grid(
        self,
        headers,
        items,
        widths,
        *,
        align=None,
        highlight=(),
        size=9.4,
        dy=21,
        hs=8.4,
        accent=-1,
    ):
        assert len(widths) == len(headers) and abs(sum(widths) - TW) < 0.01
        if not align:
            align = "l" + "r" * (len(widths) - 1)
        self.space(2)
        self.line(L, self.y, R, self.y, INK, 1)
        for i, row in enumerate([headers] + items):
            assert len(row) == len(headers)
            step = dy if i else 21
            strong = i - 1 in highlight
            if strong:
                self.rect(L, self.y, TW, step, LIGHT)
            x = L
            for j, (v, width) in enumerate(zip(row, widths, strict=True)):
                right = align[j] == "r"
                col = TEAL if strong or (i and j == accent) else INK if i else DIM
                face = HEAVY if i == 0 or strong or j == accent else SANS
                fs = hs if i == 0 else size
                if isinstance(v, tuple):
                    v, col = v
                self.text(
                    x + width - 5 if right else x + 5,
                    self.y + step / 2 + fs * 0.35,
                    str(v),
                    face,
                    fs,
                    col,
                    "right" if right else "left",
                    limit=width - 10,
                )
                x += width
            self.y += step
            self.line(
                L,
                self.y,
                R,
                self.y,
                INK if i == len(items) else LINE,
                0.7 if i == len(items) else 0.45,
            )
        self.space(4)

    def end(self):
        if self.verbose:
            print(f"{self.p:02} space {B - self.y:.1f}", flush=True)
        if self.y > B + 4:
            self.overs.append((self.p, "body overflow", self.y - B))
        self.pdf.showPage()

    def finish(self):
        self.end()
        if self.refs - self.links:
            raise ValueError(sorted(self.refs - self.links))
        self.pdf.save()
        for err in self.overs:
            print("CHECK", err)
        if self.overs:
            raise ValueError("Inspect format")
