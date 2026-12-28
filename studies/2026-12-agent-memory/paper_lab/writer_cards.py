"""Render the earlier evidence exactly as the release writer received it."""

import argparse
import re
from pathlib import Path

from review.prediction import digest
from review.writer_frame import assignments
from review.writer_labels import PHASES, checked, enrolled, labels

from .integration_author import output, parse_output
from .prospect_audit import passages, pretty
from .prospective import P
from .score import get, lines
from .writer_screen import frozen, packet


def parts(row, text):
    _, source = text.split("\n\nOriginal issue\n")
    issue, source = source.split("\n\nDiscussion through integration\n")
    thread, source = source.split("\n\nRegression test change\n")
    tests, listing = source.split("\n\nLocations in the merged production change")
    segments = dict(I=issue, D=thread, T=tests)
    blocks = re.split(r"\n\nSite [1-8]  ", listing)
    assert not blocks[0] and len(blocks) == len(row["menu"]) + 1
    for n, loc in enumerate(row["menu"], 1):
        assert blocks[n].startswith(row["spans"][loc] + "\n")
        segments["S" + str(n)] = blocks[n]
    return segments


def check_packets(root):
    from .prospective import schedule

    original = {r["id"]: r for r in schedule()}
    n = 0
    for row, msg in frozen(root):
        prepared = parts(original[row["id"]], msg[1]["content"])
        assert prepared["I"] and prepared["T"]
        evidence = passages(prepared)
        assert "S1.1" in evidence
        n += 1
    print("Complete screened inputs", n)


def select(root, mode, frame):
    authors, writers, schedules, decisions, _ = frame
    requests = assignments(authors)
    for required in PHASES[: PHASES.index(mode)]:
        checked(frame, required)
    queue = schedules[mode]

    def view(index):
        assert 1 <= index <= len(queue)
        pair = queue[index - 1]
        k = pair[0] if mode == "basis" else pair[1]
        row = authors[k]
        receipt = writers[k]
        assert receipt["status"] == "save"
        q, msg = packet(root, row, receipt["seq"])
        assert q == requests[k] and q["body"] == digest(msg[1]["content"])
        bits, text = parse_output(row, get(output(root, q)))
        assert all(receipt[name] == v for name, v in bits.items())
        blocks = parts(row, msg[1]["content"])
        card = dict(n=index, note=text, evidence=passages(blocks), parts=blocks)
        if mode == "basis":
            card["site"] = "S" + str(receipt["choice"] + 1)
        else:
            card.update(
                fact=decisions[pair]["interpretation"], relation=decisions[pair]["assessment"]
            )
        return card

    return view


def finish(mode, frame, show, start, partial):
    scores = labels(frame, mode, partial)
    citations = []
    for r in scores:
        if partial and r["number"] < start:
            continue
        n = r["number"]
        fields = show(n)["evidence"]
        for v in r["refs"].split():
            assert v in fields, (n, v)
            citations.append(dict(number=n, ref=v, sha256=digest(fields[v])))
    print(mode, len(scores), "of", len(frame[2][mode]), "validated references", len(citations))
    if not partial:
        lines(P / f"author-{mode}.jsonl", citations)


def main(a):
    if a.phase == "test":
        check_packets(a.root)
        return
    frame = enrolled()
    show = select(a.root, a.phase, frame)
    if a.action == "show":
        n = len(frame[2][a.phase])
        print("Total", n)
        for i in range(a.start, min(a.end or a.start, n) + 1):
            pretty(show(i), a.fields)
    else:
        finish(a.phase, frame, show, a.start, a.action != "finish")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["test", *PHASES])
    p.add_argument("action", choices=["show", "check", "finish"], nargs="?", default="show")
    p.add_argument("--root", type=Path, default=Path(".."))
    p.add_argument("--fields", default="all")
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--end", type=int)
    main(p.parse_args())
