"""Retain a category for two kinds of masked links without returning the address."""

import argparse
import json
import re
from pathlib import Path

from review.channel_frame import P, isolated, locate, sha
from review.pack import PRIVATE

from .intent import excerpt
from .score import lines

LONG = re.compile(r"(?i)(?:[a-z]+://)[^\s<>]{100,}")


def classify(link):
    if link.startswith("https://chat.fhir.org/") and "/topic/" in link:
        return "chat"
    if link.startswith("https://forums.swift.org/t/"):
        return "forum"
    return ""


def visible(text, second=False):
    windows = [[0, len(text)]] if second else isolated(locate(text), len(text))
    reminders = []
    for n, s in excerpt(text, windows):
        for m in LONG.finditer(PRIVATE.sub("[redacted]", s)):
            venue = classify(m[0])
            if venue:
                reminders.append([n, venue])
    return reminders


def hints(root):
    frame = []
    for item in map(json.loads, (root / "questions/channels/full.jsonl").read_text().splitlines()):
        values = [visible(item["text"], x) for x in (False, True)]
        if any(values):
            frame.append(dict(sig=sha(item["url"]), initial=values[0], full=values[1]))
    return frame


def build(a):
    local = a.root / "questions/channels"
    table = hints(a.root)
    lines(P / "channel-hints.jsonl", table)
    records = {s["sig"]: s for s in table}
    for phase, name in (("initial", "cards"), ("full", "repeat")):
        if phase == "full" and not a.repeat:
            continue
        book = "channel-" + name
        cards = list(map(json.loads, (local / (book + ".jsonl")).read_text().splitlines()))
        plan = list(map(json.loads, (P / (book + ".jsonl")).read_text().splitlines()))
        tagged = []
        for v, p in zip(cards, plan, strict=True):
            assert sha(json.dumps(v, sort_keys=True, separators=(",", ":"))) == p["view"]
            v["hint"] = records.get(p["sig"], {}).get(phase, [])
            if v["hint"]:
                assert all(
                    any(k == n and "[long link]" in s for k, s in v["lines"]) for n, _ in v["hint"]
                )
                tagged.append(v["n"])
        if phase == "initial":
            assert [n for n in tagged if n <= 96] == [14, 82, 88]
        lines(local / (book + "-labeled.jsonl"), cards)
        print(len(cards), "cards", len(tagged), "with masked topic links")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path(".."))
    p.add_argument("--repeat", action="store_true")
    build(p.parse_args())
