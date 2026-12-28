"""Match release replay rows against the fingerprint of the interrupted debug replay."""

import argparse
import json
from collections import Counter
from pathlib import Path

if __package__:
    from .citation_history import read, sha
    from .move_sample import BINARY
    from .threads import check
else:
    from citation_history import read, sha
    from move_sample import BINARY
    from threads import check

INTERRUPTED = "09a3e1c1a519345a1bff88f84457431ec1b5270b"
DEBUG = "86ba4345d3ccda6f333b7530af44d31f4005de2d1de698447d4605ae70c13be3"
ORIGINAL = "6567697a408b0aa72e29552e309b222feecb5e8a4f8c2cdc69879518b7abf7cf"


def digest(row):
    return sha(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def report(private=None):
    observed, first = {}, Counter()
    panel = iter(read("review"))
    seen_stop = False
    total, n = 0, 0
    for schedule in read("screen"):
        name, group = schedule["project"], next(panel)
        assert group["project"] == name
        n += 1
        slots = {e["pos"]: e for e in schedule["rows"] if e["read"] or e["write"]}
        assert list(slots) == [x["pos"] for x in group["rows"]]
        for row in group["rows"]:
            total += 1
            i = row["pos"]
            rev = slots[i]["head"]
            if rev == INTERRUPTED:
                assert not seen_stop and i == 3620 and name == "argoproj/argo"
                assert "alerts" in row
                seen_stop = True
            if not seen_stop:
                assert rev not in observed
                observed[rev] = digest(row)
                first[name] += 1
            if private is not None:
                other = private / ("review-" + BINARY) / "items" / (rev + ".json")
                assert json.loads(other.read_bytes()) == row
            if rev == "6df964239288312a1ecf4e5b6fc0b48f942536af":
                assert name == "apple/swift-syntax"
                detail = row["entry"]
                assert detail["first_oversize"] == detail["retry_oversize"] == 72228
                assert not detail["written"] and detail["spans"] == detail["retry"]
    assert n == 50 and not list(panel)
    assert seen_stop and len(observed) == 1477 and first["argoproj/argo"] == 142
    assert digest(sorted(observed.items())) == ORIGINAL
    if private is not None:
        assert observed == {
            f.stem: digest(json.loads(f.read_bytes()))
            for f in (private / "review/items").glob("*.json")
        }
    return dict(
        version="0.1.2",
        source="936837bca5d8fd777d70e27ebbf4fd8cfefc68ef",
        debug=DEBUG,
        optimized=BINARY,
        interrupted=INTERRUPTED,
        before_seconds=45,
        after_seconds=1800,
        observed=first,
        common=len(observed),
        fingerprint=ORIGINAL,
        complete=total,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--private", type=Path, help="Optional original backrefs directory")
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    out = report(args.private)
    check("citation-builds.json", json.dumps(out, sort_keys=True, indent=2) + "\n", args.write)
    print(out["common"], "interrupted rows agree with the complete set of", out["complete"])
