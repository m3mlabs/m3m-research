"""Compare citation identities across the print, Word and BibTeX editions."""

import ast
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def value(module, key):
    code = (HERE.parent / "manuscript" / (module + ".py")).read_text(encoding="utf-8")
    for node in ast.parse(code).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == key:
            return ast.literal_eval(node.value)
    raise KeyError(key)


def check():
    refs = value("related", "REFERENCES")
    names = value("journal", "AUTHORS")
    entries = (HERE / "references.bib").read_text(encoding="utf-8").strip().split("\n\n")
    assert len(refs) == len(entries) == len(names) == 42
    locators = set()
    for n, (entry, name, ref) in enumerate(zip(entries, names, refs), 1):
        _, year, title, link = ref
        start, *body, end = entry.splitlines()
        assert re.fullmatch(r"@(?:misc|inproceedings|article)\{mem%02d," % n, start)
        assert end == "}"
        fields = dict(re.fullmatch(r"  (\w+) = \{(.+)\},?", line).groups() for line in body)
        assert len(fields) == len(body)
        assert fields["title"] == "{" + title + "}" and fields["year"] == year
        author = fields["author"].split(" and ")[0].strip("{}")
        if ", " in author:
            author = " ".join(reversed(author.split(", ")))
        assert name == author or name.startswith((author + " ", author + ",")), (n, name)
        if link.startswith("https://doi.org/"):
            assert fields["doi"] == link[16:]
        if not link.startswith("https://"):
            assert fields["archivePrefix"] == "arXiv" and fields["eprint"] == link
            link = "https://arxiv.org/abs/" + link
        assert link == fields["url"] and link not in locators
        locators.add(link)
    print(len(refs), "matching references")


if __name__ == "__main__":
    check()
