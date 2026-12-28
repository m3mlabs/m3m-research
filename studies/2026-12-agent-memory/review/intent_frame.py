"""Recover the wording screen and its masked reading schedule."""

import hashlib
import re

WORDS = (
    "why",
    "rationale",
    "intentional",
    "intentionally",
    "intended",
    "on purpose",
    "by design",
    "historical",
    "historically",
    "reason for",
    "reason behind",
    "reason to",
    "any reason",
    "reason why",
    "remember",
    "recall",
    "forgotten",
    "forgot",
    "previously decided",
    "original decision",
    "originally",
    "legacy",
    "git blame",
    "git log",
    "git history",
    "does anyone know",
    "do you know",
    "anyone remember",
    "supposed to",
    "backwards compatibility",
    "backward compatibility",
)
HIT = re.compile(r"\b(?=(" + "|".join(t.replace(" ", r"\s+") for t in WORDS) + r")\b)", re.I)


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def locate(body):
    # All offsets in Unicode characters. A term can start inside another phrase.
    data = body.replace("’", "'").replace("‘", "'").replace("ʼ", "'")
    return [
        [m.start(1), m.end(1), WORDS.index(" ".join(m[1].lower().split()))]
        for m in HIT.finditer(data)
    ]


def ranges(matches, n):
    if not matches:
        return [[0, min(n, 880)]]
    windows = []
    prev = -1
    for i, j, word in matches:
        assert prev < i < j <= n and 0 <= word < len(WORDS) and j - i >= len(WORDS[word])
        prev = i
        a, b = max(0, i - 380), min(n, j + 500)
        if windows and a <= windows[-1][1]:
            windows[-1][1] = b
        else:
            windows.append([a, b])
    return windows


def order(rows, key):
    return sorted(rows, key=lambda r: sha(key + "|" + r["url"]))


def sample(events):
    hits = order((r for r in events if r["matches"]), "intent")[:3072]
    controls = order((r for r in events if not r["matches"]), "quiet")[:512]
    return order(hits + controls, "mix")


def reread(first):
    more = [r for r in first if r["first"] != "N"]
    checks = order((r for r in first if r["first"] == "N"), "recheck")[:128]
    return order(more + checks, "again")
