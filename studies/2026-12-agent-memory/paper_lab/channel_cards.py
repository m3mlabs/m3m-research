"""Read public channel reports at the pinned Git and discussion cutoffs."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from replay_lab.sources import RAW, repositories
from review.channel_frame import (
    YEAR_START,
    P,
    histories,
    isolated,
    locate,
    population,
    repeat,
    select,
    sha,
)
from review.pack import PRIVATE

from .backrefs import entries
from .intent import clean, excerpt
from .score import lines


def sources(root):
    for row in (root / "questions" / "bodies.jsonl").read_text().splitlines():
        yield json.loads(row)
    for h, (name, mirror, tip) in zip(histories(), repositories(RAW), strict=True):
        assert (name, tip) == (h["project"], h["tip"])
        for (k, t, msg), meta in zip(entries(mirror, tip), h["events"], strict=True):
            assert [k, t] == meta[:2]
            if t >= YEAR_START:
                yield clean(msg)


def read_windows(row, text, windows):
    assert sha(text) == row["sha"] and row["length"] == len(text)
    output = []
    for number, msg in excerpt(text, windows):
        body = PRIVATE.sub("[redacted]", msg)
        body = re.sub(r"(?i)(?:[a-z]+://)[^\s<>]{100,}", "[long link]", body)
        output.append([number, body])
    return output


def show(out, rows, texts, second):
    cards = []
    checks = []
    for i, r in enumerate(rows, 1):
        text = texts[r["url"]]
        assert r["matches"] == locate(text)
        full = [[0, len(text)]]
        segments = full if second else isolated(r["matches"], len(text))
        view = read_windows(r, text, segments)
        card = dict(n=i, kind=r["kind"], cut=int(full != segments), lines=view)
        cards.append(card)
        checks.append(
            dict(
                n=i,
                sig=sha(r["url"]),
                view=sha(json.dumps(card, sort_keys=True, separators=(",", ":"))),
                lines=[n for n, t in view],
                cut=card["cut"],
            )
        )
    base = "channel-repeat" if second else "channel-cards"
    lines(out / (base + ".jsonl"), cards)
    lines(P / (base + ".jsonl"), checks)
    print(
        "Cards",
        len(cards),
        Counter((r["source"], bool(r["matches"])) for r in rows),
        "shortened",
        sum(r["cut"] for r in cards),
        "characters",
        sum(len(line) for r in cards for _, line in r["lines"]),
    )


def first(root):
    out = root / "questions" / "channels"
    out.mkdir(parents=True, exist_ok=True)
    schedule = []
    texts = {}
    evidence = []
    for index, (r, t) in enumerate(zip(population(), sources(root), strict=True), 1):
        sig = sha(t)
        assert r.setdefault("sha", sig) == sig
        assert r.setdefault("lines", t.count("\n") + 1) == t.count("\n") + 1
        r["matches"] = locate(t)
        r["length"] = len(t)
        evidence.append([sig, len(t), r["lines"], r["matches"]])
        schedule.append(r)
        texts[r["url"]] = t
        if index % 10000 == 0:
            print("Examined", index, flush=True)
    assert len(schedule) == len(texts) == 151150
    selected = select(schedule)
    lines(P / "channel-frame.jsonl", evidence)
    lines(out / "full.jsonl", (dict(url=r["url"], text=texts[r["url"]]) for r in selected))
    print("Sources", Counter((r["source"], bool(r["matches"])) for r in schedule))
    show(out, selected, texts, False)


def second(root):
    from review.channel_readings import rated

    out = root / "questions" / "channels"
    cached = {
        b["url"]: b["text"] for b in map(json.loads, (out / "full.jsonl").read_text().splitlines())
    }
    show(out, repeat(rated()), cached, True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path(".."))
    p.add_argument("--repeat", action="store_true")
    a = p.parse_args()
    (second if a.repeat else first)(a.root)
