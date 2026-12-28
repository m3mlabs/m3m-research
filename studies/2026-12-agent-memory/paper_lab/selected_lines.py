"""Address the line selected in the earlier reading in each of the four displayed texts."""

import argparse
import json
from pathlib import Path

from review.citation_frame import PAPER, sha
from review.slate_support import ratings
from review.verify import records

from .lasting_cards import messages
from .score import lines


def collect(root):
    originals = messages(root)
    items, views, _, _ = ratings()
    displays = (root / "shortlist/support.jsonl").read_text().splitlines()
    assert len(displays) == len(views)
    inputs = {r["head"]: r for r in records("slate-material")}
    result = {}
    for (head, kind), v in views.items():
        case = items[head]
        source, body = originals[head]
        assert source == inputs[head]["log"]
        pos = int(case["origin_line"])
        text = body.split("\n")[pos - 1].strip()
        assert text
        d = json.loads(displays[v["pos"] - 1])
        assert d["claim"] == case["origin_note"] and sha(d["text"]) == v["text"]
        target = result.setdefault(
            head,
            dict(head=head, origin=pos, raw=source, line=sha(text), size=len(text), views={}),
        )
        assert target["line"] == sha(text)
        # Match whole lines only and save their lengths, positions and digests for replay.
        shown = d["text"].split("\n")
        actual = [
            [n, len(t), len(t.strip()), sha(t.strip())] for n, t in enumerate(shown, 1) if t.strip()
        ]
        assert [x[:2] for x in actual] == v["lines"]
        target["views"][kind] = actual
    assert len(result) == 343
    lines(PAPER / "selected-lines.jsonl", result.values())
    print(len(result), "line addresses checked across", len(displays), "displays")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    collect(p.parse_args().root)
