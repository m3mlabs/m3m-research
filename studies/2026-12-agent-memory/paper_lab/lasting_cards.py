"""Reread the earlier message alone, then inspect its claim against later work."""

import argparse
import json
from pathlib import Path

from review.lasting import complete, decisions, frame

from .claim_cards import validate


def messages(root):
    idx = {}
    for d in ("backrefs", "shortlist", "advance"):
        for row in (root / d / "cards.jsonl").read_text().splitlines():
            event = json.loads(row)
            for key, label, body in [
                ("earlier", "old_body", "before"),
                ("later", "new_body", "after"),
            ]:
                item = event[label], event[body]
                assert idx.setdefault(event[key], item) == item
    return idx


def view(root, phase):
    idx = messages(root)
    if phase == "statement":
        tasks = frame()[2]
        key, label = "earlier", "old_body"
    elif phase == "returning":
        base, tasks = decisions()
        for row in base:
            validate(idx[row["earlier"]], row, "old_body", "origin")
        key, label = "later", "new_body"
    else:
        pairs = complete()
        for row in pairs:
            validate(idx[row["earlier"]], row, "old_body", "origin")
            if row["fate"]:
                validate(idx[row["later"]], row, "new_body", "fate")
        print("Checked", len(pairs), "citations against pinned message cards")
        return
    for n, task in enumerate(tasks, 1):
        digest, text = idx[task[key]]
        assert digest == task[label]
        yield n, text, task.get("origin_note", "")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["statement", "returning", "check"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--count", type=int, default=20)
    p.add_argument("--width", type=int, default=1600)
    a = p.parse_args()
    for i, s, c in view(a.root, a.phase):
        if a.start <= i < a.start + a.count:
            print(f"\n{i} |", c, end="\n" if c else " ")
            for n, line in enumerate(s[: a.width].split("\n"), 1):
                if line.strip():
                    print(n, line.strip())
            if len(s) > a.width:
                print("…", len(s))
