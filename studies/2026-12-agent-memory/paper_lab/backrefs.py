"""Read already pinned public Git histories. Retain identities, dates and matched markers only."""

import argparse
import re
from collections import defaultdict
from pathlib import Path

from field_lab.history import git
from replay_lab.sources import RAW, repositories
from review.citation_frame import (
    WEEK,
    YEAR_START,
    YEAR_STOP,
    fragments,
    identify,
    numbers,
    sha,
    take,
    title,
)

from .design import ROOT
from .score import lines

FRAME = ROOT / "paper/citation-frame.jsonl"


def entries(repo, tip):
    raw = git(
        repo,
        "-c",
        "log.showSignature=false",
        "log",
        "-z",
        "--no-notes",
        "--no-decorate",
        "--first-parent",
        "--reverse",
        "--format=format:%H%x00%ct%x00%B",
        tip,
    )
    parts = raw.split(b"\0")
    assert len(parts) % 3 == 0
    for k in range(0, len(parts), 3):
        yield (
            parts[k].decode(),
            int(parts[k + 1]),
            parts[k + 2].decode("utf-8", "replace").replace("\r", ""),
        )


def collect(name, repo, tip, messages, first=YEAR_START, stop=YEAR_STOP):
    nodes = []
    prefixes = defaultdict(list)
    owners = defaultdict(list)
    for rev, date, msg in entries(repo, tip):
        current = sorted(set(int(m[1]) for m in title(msg)))
        ids, nums = [], []
        if first <= date < stop:
            for value, undo in sorted(set(fragments(msg))):
                match = [h for h in prefixes[value[:7]] if h.startswith(value)]
                if len(match) == 1:
                    ids.append([value, undo])
            nums = [list(r) for r in sorted(set(numbers(name, msg))) if len(owners[r[0]]) == 1]
        nodes.append([rev, date, current, ids, nums])
        messages[rev] = msg
        for n in current:
            owners[n].append(rev)
        prefixes[rev[:7]].append(rev)
    assert nodes[-1][0] == tip
    return dict(project=name, tip=tip, events=nodes)


def visible(msg):
    # Omit personal trailers, account metadata and link tokens from the local reading cards.
    msg = re.sub(
        r"(?im)^[ \t]*(?:signed-off-by|co-authored-by|coauthored-by|author|reported-by|authored-by|reviewed-by|ack(?:ed)?-by|tested-by|from|cc|thanks-to):[^\n]*",
        "",
        msg,
    )
    msg = re.sub(r"(?i)https?://[^\s)]+/notifications/[^\s)]+", "[removed]", msg)
    msg = re.sub(r"\S+@\S+\.\w+", "[address]", msg)
    msg = re.sub(
        r"(?i)\b(?:gh[pousr]_|sk-ant-|sk-proj-|github_pat_)[A-Za-z0-9_-]+", "[removed]", msg
    )
    return "".join(c if c == "\n" or c.isprintable() else " " for c in msg).strip()


def card(entry, messages):
    k, later = entry["earlier"], entry["later"]
    assert entry["lag"] >= WEEK
    return dict(
        **entry,
        before=visible(messages[k]),
        after=visible(messages[later]),
        old_body=sha(messages[k]),
        new_body=sha(messages[later]),
    )


def run(parent):
    results = []
    pairs = []
    cache = {}
    for name, repo, tip in repositories(RAW):
        messages = {}
        d = collect(name, repo, tip, messages)
        results.append(d)
        refs = list(identify(name, d["events"]))
        pairs.extend(refs)
        for r in refs:
            for key in ("earlier", "later"):
                rev = r[key]
                cache[name, rev] = messages[rev]
    selected = take(pairs)
    lines(FRAME, results)
    output = []
    for r in selected:
        source = {r[x]: cache[r["project"], r[x]] for x in ("earlier", "later")}
        output.append(card(r, source))
    lines(parent / "backrefs/cards.jsonl", output)
    lines(
        ROOT / "paper/citation-inputs.jsonl",
        ({k: v for k, v in c.items() if k not in ("before", "after")} for c in output),
    )
    print(len(results), "projects", len(pairs), "matches", len(output), "masked readings")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    run(p.parse_args().root.resolve())
