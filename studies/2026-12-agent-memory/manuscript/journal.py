"""Editable article. Native Word headings, footnotes, text and tables."""

import os
import re
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from lxml import etree

from .related import REFERENCES, VENUES

AUTHORS = (
    "Richard S. Sutton",
    "Di Wu et al.",
    "Darshan Deshpande et al.",
    "Carlos E. Jimenez et al.",
    "Ibragim Badertdinov et al.",
    "Ibragim Badertdinov et al.",
    "Jiayuan Zhu et al.",
    "Guorui Chen et al.",
    "Liyang Fan et al.",
    "Xinyi Lisa Chen et al.",
    "Hongming Xu et al.",
    "Thibaud Gloaguen et al.",
    "Zerui Yang et al.",
    "Lirui Luo et al.",
    "Doron Porat",
    "Tural Mehtiyev et al.",
    "Zipeng Ling et al.",
    "Yuvraj Sehgal, Mahsa Panahandeh, and Naser Ezzati-Jivan",
    "Ian Waudby-Smith and Aaditya Ramdas",
    "Thomas D. LaToza, Gina Venolia, and Robert DeLine",
    "Khadijah Al Safwan, Mohammed Elarnaoty, and Francisco Servant",
    "Rana Alkadhi et al.",
    "Mariam El Mezouar et al.",
    "Mehedi Sun et al.",
    "Nikitha Rao et al.",
    "Ivan Stetsenko",
    "Ripon Chandra Malo and Tong Qiu",
    "Wenhui Chu",
    "Mo Li et al.",
    "Anja Kleebaum et al.",
    "Sarthak Singh",
    "Xuyang Zheng et al.",
    "Yifan Wu et al.",
    "Jiangze Yan et al.",
    "Yanlin Li et al.",
    "Qirui Jin et al.",
    "Arthur Gretton et al.",
    "Andrew J. Ko, Robert DeLine and Gina Venolia",
    "Zexue He et al.",
    "Dongyang Fan et al.",
    "Yefan Zhou et al.",
    "Thomas Zimmermann et al.",
)
FONT = "Times New Roman"
TITLE = "What should a coding agent remember?"


def reference(index):
    _, year, title, locator = REFERENCES[index - 1]
    if locator.startswith("https:"):
        detail = year if index == 1 else f"{VENUES[index]} ({year})"
        link = locator
    else:
        detail = f"arXiv:{locator}, {year}, abstract"
        link = "https://arxiv.org/abs/" + locator
    return f"{AUTHORS[index - 1]}, “{title},” {detail}.", title, link


def tag(name, **attrs):
    element = OxmlElement("w:" + name)
    for k, v in attrs.items():
        element.set(qn("w:" + k), str(v))
    return element


def face(style, pt, bold=False):
    style.font.name = FONT
    target = style.element.get_or_add_rPr().rFonts
    for k in list(target.attrib):
        if "theme" in k.lower():
            del target.attrib[k]
    for k in ("ascii", "hAnsi", "eastAsia", "cs"):
        target.set(qn("w:" + k), FONT)
    style.font.size = Pt(pt)
    style.font.bold = bold
    style.font.color.rgb = RGBColor(0, 0, 0)
    style.font.italic = False
    style.font.underline = False


def normalize(source, target):
    # Stable container metadata and the same typeface for footnotes in Word.
    with (
        zipfile.ZipFile(source) as saved,
        zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as output,
    ):
        for part in sorted(saved.namelist()):
            content = saved.read(part)
            if part == "word/styles.xml":
                tree = etree.fromstring(content)
                for item in tree.findall(qn("w:style")):
                    if item.get(qn("w:styleId")) == "FootnoteText":
                        prop = item.find(qn("w:rPr"))
                        if prop.find(qn("w:rFonts")) is None:
                            prop.insert(0, tag("rFonts", ascii=FONT, hAnsi=FONT, cs=FONT))
                content = etree.tostring(
                    tree, encoding="UTF-8", xml_declaration=True, standalone=True
                )
            zi = zipfile.ZipInfo(part, (2026, 12, 22, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            output.writestr(zi, content)


class Article:
    def __init__(self):
        self.doc = doc = Document()
        self.cites = []
        core = doc.core_properties
        core.author = "m3m research"
        core.title = TITLE
        core.subject = "Memory and search across coding sessions"
        core.comments = ""
        core.created = core.modified = datetime(2026, 12, 22)
        sec = doc.sections[0]
        sec.page_width = Inches(8.5)
        sec.page_height = Inches(11)
        sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Inches(1)
        for name, sz, heavy in [
            ("Normal", 12, False),
            ("Title", 18, True),
            ("Heading 1", 15, True),
            ("Heading 2", 13, True),
            ("Caption", 10.5, True),
            ("Footnote Text", 10, False),
            ("Methods note", 10.5, False),
            ("Table entry", 10.5, False),
            ("Footer", 10, False),
        ]:
            st = (
                doc.styles[name]
                if name in doc.styles
                else doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            )
            face(st, sz, heavy)
            fmt = st.paragraph_format
            fmt.space_before = Pt(
                12 if name.startswith("Heading") else 5 if name == "Caption" else 0
            )
            fmt.space_after = Pt(0 if name in {"Table entry", "Footnote Text", "Footer"} else 6)
            fmt.line_spacing = 1.0 if name in {"Table entry", "Footnote Text"} else 1.1
            fmt.keep_with_next = heavy
            fmt.widow_control = True
            for border in st.element.xpath("./w:pPr/w:pBdr/w:bottom"):
                border.set(qn("w:val"), "nil")
        footer = sec.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        footer._p.append(tag("fldSimple", instr="PAGE"))
        self.title = doc.add_paragraph(TITLE, "Title")
        self.by = doc.add_paragraph("Working paper for m3m, December 2026", "Methods note")
        self.by.paragraph_format.keep_with_next = True

    def head(self, text, level=1):
        return self.doc.add_heading(text, level)

    def p(self, *parts, style="Normal"):
        p = self.doc.add_paragraph(style=style)
        for part in parts:
            if isinstance(part, str):
                for chunk in re.split(r"(\*[^*]+\*)", part):
                    if chunk.startswith("*") and chunk.endswith("*"):
                        p.add_run(chunk[1:-1]).italic = True
                    elif chunk:
                        p.add_run(chunk)
            else:
                citation = reference(part) if isinstance(part, int) else part
                assert citation[1] in citation[0] and citation[2].startswith("https:")
                self.cites.append(citation)
                p.add_run(f"[[SOURCE{len(self.cites)}]]")
        return p

    def grid(self, title, columns, values, widths, comment="", aligned=None):
        assert all(len(r) == len(columns) for r in values)
        assert abs(sum(widths) - 6.5) < 0.001
        self.p(title, style="Caption")
        table = self.doc.add_table(rows=len(values) + 1, cols=len(columns))
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        if aligned is None:
            aligned = "l" + "r" * (len(columns) - 1)
        for c, w in zip(table.columns, widths, strict=True):
            c.width = Inches(w)
        borders = tag("tblBorders")
        for edge in ("top", "bottom", "left", "right", "insideV", "insideH"):
            borders.append(tag(edge, val="single", sz="5", color="D9D9D9"))
        table._tbl.tblPr.append(borders)
        margins = tag("tblCellMar")
        for side, n in [("left", 86), ("right", 86), ("top", 58), ("bottom", 58)]:
            margins.append(tag(side, w=n, type="dxa"))
        table._tbl.tblPr.append(margins)
        for i, (row, items) in enumerate(zip(table.rows, [columns, *values], strict=True)):
            tr = row._tr.get_or_add_trPr()
            tr.append(tag("cantSplit"))
            if not i:
                tr.append(tag("tblHeader"))
            for j, (c, value) in enumerate(zip(row.cells, items, strict=True)):
                c.width = Inches(widths[j])
                c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                if not i:
                    c._tc.get_or_add_tcPr().append(tag("shd", fill="E3EBF2", val="clear"))
                p = c.paragraphs[0]
                p.style = "Table entry"
                p.paragraph_format.keep_with_next = i < len(values) or bool(comment)
                p.paragraph_format.keep_together = True
                if aligned[j] == "r":
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                p.add_run(str(value)).bold = not i
        if comment:
            p = self.p(comment, style="Methods note")
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.keep_together = True

    def save(self, path):
        # The document skill's native note helper creates the note parts and hyperlinks.
        sys.path.insert(0, os.environ["DOCX_NOTE_HELPERS"])
        from insert_note import insert_note

        path = Path(path)
        path.parent.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "0.docx"
            self.doc.save(src)
            for n, (citation, title, link) in enumerate(self.cites, 1):
                to = Path(tmp) / f"{n}.docx"
                insert_note(
                    str(src),
                    str(to),
                    "footnote",
                    f"[[SOURCE{n}]]",
                    citation,
                    link_text=title,
                    link_url=link,
                )
                src = to
            normalize(src, path)
        print(path.name, len(self.cites), "notes", len(self.doc.tables), "tables")
