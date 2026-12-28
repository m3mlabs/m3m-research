"""Read the sampled public messages, without retrieval flags, results or earlier grades."""

import argparse
import json
import re
from pathlib import Path

from review.citation_frame import sha

from .design import ROOT


def excerpts(s, card, width):
    if width:
        s = " ".join(s.split())
        s = s.replace("github-redirect.dependabot.com/", "redirect.github.com/")
        s = s.replace("<code>", "").replace("</code>", "")
        s = re.sub(
            r'<a href="https://(?:redirect\.)?github\.com/([\w.-]+/[\w.-]+)/(pull|issues)/(\d+)"[^>]*>[^<]*</a>',
            r"[\1/\2/\3]",
            s,
        )
        s = re.sub(
            r'<a href="https://github\.com/([\w.-]+/[\w.-]+)/commit/([0-9a-f]+)"[^>]*>[^<]*</a>',
            r"[\1/\2]",
            s,
        )
        s = re.sub(r'<a href="https://github\.com/[\w.-]+"[^>]*>.*?</a>', "contributor", s)
        s = re.sub(
            r"</?(?:li|p|div|ul|blockquote|details|summary|h\d|code|em|strong|del|ins|ol|b|hr|br)[^>]*>",
            " ",
            s,
        )
        s = " ".join(s.split())
    if not width or len(s) < width * 2:
        return s
    spans = [(0, min(width, len(s)))]
    if card:
        tests = []
        if card["shortest"]:
            tests.append(re.escape(card["earlier"][: card["shortest"]]))
        if card["number"]:
            tests.append(r"(?:#|/pull/|/issues/)" + str(card["number"]) + r"\b")
        for hit in re.finditer("|".join(tests), s, re.I):
            i, j = hit.span()
            reach = (
                min(width, 105) if "Bump" in s[:65] and len(s) > 1500 and width <= 250 else width
            )
            low = max(i - reach, 0)
            high = min(j + reach, len(s))
            if low <= spans[-1][1] + 40:
                spans[-1] = (spans[-1][0], max(high, spans[-1][1]))
            else:
                spans.append((low, high))
    else:
        spans = [(0, width * 2)]
    return " … ".join(s[a:b] for a, b in spans) + (" …" if spans[-1][1] < len(s) else "")


def run(args):
    directory = args.root / ("advance" if args.advance else "backrefs")
    roster = "advance" if args.advance else "citation"
    cards = [json.loads(r) for r in (directory / "cards.jsonl").read_text().splitlines()]
    ids = [json.loads(r) for r in (ROOT / f"paper/{roster}-inputs.jsonl").read_text().splitlines()]
    for n, (t, d) in enumerate(zip(cards, ids, strict=True), 1):
        assert t["index"] == n and all(t[k] == v for k, v in d.items())
    if args.again:
        cards = sorted(cards, key=lambda r: sha("again|" + r["project"] + "|" + r["later"]))[
            : (len(cards) + 9) // 10
        ]
    for i in range(args.start - 1, min(len(cards), args.start - 1 + args.count)):
        c = cards[i]
        link = (f"#{c['number']} " if c["number"] else "") + c["earlier"][: max(c["shortest"], 8)]
        print(i + 1, c["project"].split("/")[-1], link[:26])
        for title, body in [
            ("a", excerpts(c["before"], None, args.width)),
            ("b", excerpts(c["after"], c, args.width)),
        ]:
            print(title, " ".join(body.split()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--count", type=int, default=12)
    p.add_argument("--width", type=int, default=240)
    p.add_argument("--again", action="store_true")
    p.add_argument("--advance", action="store_true")
    run(p.parse_args())
