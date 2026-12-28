"""Compile the local question cards from pinned public events. No discussion prose is exported."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from replay_lab.sources import RAW
from replay_lab.timeline import load
from review.intent import sheets
from review.intent_frame import locate, ranges, reread, sample, sha

from .design import ROOT
from .score import lines

PRIVATE = re.compile(
    r"(?im)^[ \t>]*(?:signed-off-by|co-authored-by|coauthored-by|author|reported-by|authored-by|"
    r"reviewed-by|ack(?:ed)?-by|tested-by|from|cc|to|sent|subject|thanks-to|reply-to):[^\n]*"
    r"|^[ \t>]*on [^\n]{0,300}wrote:[ \t\r]*$"
    r"|^[ \t>]*(?:reply to this email|you are receiving this|unsubscribe|manage your notification|"
    r"view it on github|sent from my|respond to this email)[^\n]*"
    r"|(?:https?://)?github\.com/notifications/\S+"
    r"|\S{1,128}@\S{1,192}\.\w+|@[\w-]+"
    r"|\b(?:gh[pousr]_|sk-ant-|sk-proj-|github_pat_)[a-z0-9_-]+"
    r"|https?://[^\s)]{250,}|https?://[^\s)]+[?&](?:token|key|signature|auth|code)=[^\s)]+"
    r"|(?:/Users/|/home/)[^/ \n]+"
    r"|\b[A-Za-z0-9_=-]{90,}"
)


def clean(body):
    # Maintain character offsets, newlines and redacted spans for the local viewer.
    scrubbed = PRIVATE.sub(lambda m: "•" * len(m[0]), body)
    assert len(scrubbed) == len(body) and scrubbed.count("\n") == body.count("\n")
    return "".join(c if c == "\n" or c.isprintable() else " " for c in scrubbed)


def excerpt(text, windows):
    for start, end in windows:
        for n, line in enumerate(text[start:end].split("\n"), 1 + text.count("\n", 0, start)):
            shown = " ".join(re.sub("•+", "[…]", line).split())
            if shown:
                yield [n, shown]


def create(root):
    tasks = {r["id"]: r for r in load(RAW) if r["request_status"] == "dated"}
    public = []
    bodies = []
    for p in sorted((RAW / "events").glob("*.json")):
        for task, events in sorted(json.loads(p.read_text()).items()):
            if task not in tasks:
                continue
            r = tasks[task]
            assert r["repo"].replace("/", "__") == p.stem
            for f in events:
                if f["at"] > r["available"]:
                    continue
                raw = f["body"]
                assert sha(raw) == f["sha"]
                matches = locate(raw)
                view = ranges(matches, len(raw))
                text = clean(raw)
                numbered = list(excerpt(text, view))
                public.append(
                    dict(
                        event=len(public) + 1,
                        task=task,
                        at=f["at"],
                        cut=r["available"],
                        partial=int(r["partial"]),
                        kind=f["kind"],
                        url=f["url"],
                        chars=len(raw),
                        lines=raw.count("\n") + 1,
                        raw=f["sha"],
                        scrubbed=sha(text),
                        matches=matches,
                        clip=int(view != [[0, len(raw)]]),
                        view=sha(json.dumps(numbered, separators=(",", ":"))),
                    )
                )
                bodies.append(text)
    selected = sample(public)
    assert len(public) == 33434 and len(set(r["url"] for r in public)) == len(public)
    assert len({r["task"] for r in public}) == len(tasks) == 2902
    cards = []
    for i, r in enumerate(selected, 1):
        text = bodies[r["event"] - 1]
        bits = list(excerpt(text, ranges(r["matches"], len(text))))
        cards.append(dict(n=i, kind=r["kind"], short=r["clip"], bits=bits))
    lines(ROOT / "paper/intent-frame.jsonl", public)
    lines(root / "questions" / "cards.jsonl", cards)
    lines(root / "questions" / "bodies.jsonl", bodies)
    print(
        len(public),
        Counter(r["kind"] for r in public if r["matches"]),
        len(selected),
        sum(r["clip"] for r in selected),
        sum(bool(r["matches"]) for r in public),
    )


def second(root):
    work = root / "questions"
    events = list(map(json.loads, (ROOT / "paper/intent-frame.jsonl").read_text().splitlines()))
    bodies = list(map(json.loads, (work / "bodies.jsonl").read_text().splitlines()))
    first = sheets("first", sample(events))
    cards = []
    for i, r in enumerate(reread(first), 1):
        body = bodies[r["event"] - 1]
        assert sha(body) == r["scrubbed"]
        cards.append(dict(n=i, kind=r["kind"], bits=list(excerpt(body, [(0, len(body))]))))
    lines(work / "again.jsonl", cards)
    for hits in (True, False):
        panel = [r for r in first if bool(r["matches"]) == hits]
        print(hits, len(panel), Counter(r["first"] for r in panel))
    print(len(cards), sum(sum(len(s) for _, s in row["bits"]) for row in cards))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--second", action="store_true")
    options = p.parse_args()
    (second if options.second else create)(options.root)
