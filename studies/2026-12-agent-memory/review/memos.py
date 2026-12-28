"""Export reader-facing historical handoffs from the local author audit. No trace fields."""

import argparse
import re
from difflib import SequenceMatcher
from pathlib import Path

from paper_lab.effects import DEST, data
from paper_lab.historical_notes import labels, one
from paper_lab.packets import tag
from paper_lab.score import lines

from .pack import PRIVATE

MARKER = re.compile(
    r"(?:^|\s)@[\w-]{2,}|https?://|/home/|[\w.-]+@\w+\.\w+|\b\d{9,16}\b"
    r"|(?i:password|credential|<script|</think|<think|access[ _-]?key|ssh-rsa|\bapi[ _-]?key\b|secret[_-]?key)"
)
HEADER = re.compile(r"\d{4}-\d\d-\d\d · [a-z0-9]{10} · [\w./+-]+")
HIDDEN = re.compile("[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]")


def export(args):
    first, second = labels("first"), labels("second")
    available = sorted(first.keys() & second.keys())
    if not args.partial:
        assert available == list(range(1, 168))
    out = []
    for n in available:
        s = one(args.out, args.work, n, True)
        note = s["note"]
        head, _, body = note.partition("\n")
        if note:
            assert HEADER.fullmatch(head) and head == s["source"].partition("\n")[0], n
        words = (
            SequenceMatcher(
                None, s["source"].partition("\n")[2].split(), body.split(), autojunk=False
            )
            .find_longest_match()
            .size
        )
        assert words <= 20 and not HIDDEN.search(note), n
        # The 16 digits following the decimal point in this public mpmath
        # doctest hit the numeric-identifier screen. Keep the delivered
        # record byte exact and allow only that literal from its source.
        screened = body
        if head.startswith("2010-07-28 · 27eab13de6 · mpmath/ctx_mp_python.py"):
            literal = "mpf('2.1000000000000001')"
            assert literal in s["source"]
            screened = body.replace(literal, "", 1)
        assert not MARKER.search(screened) and not PRIVATE.search(note), n
        assert (not note) == (first[n][0] == "empty")
        out.append(dict(id=s["id"], origin=s["origin"], note_sha=tag(note), text=note))
    assert len({s["id"] for s in out}) == len(available)
    if not args.partial:
        keys = {s["id"]: (s["note_sha"], s["origin"]) for s in data("note-review")}
        for s in out:
            assert keys[s["id"]] == (s["note_sha"], s["origin"])
        lines(DEST / "handoff-text.jsonl", out)
    print(len(out), "audited jobs,", len(set(s["origin"] for s in out)), "origins")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=Path("../real"))
    p.add_argument("--work", type=Path, default=Path("../noteaudit"))
    p.add_argument("--partial", action="store_true")
    export(p.parse_args())
