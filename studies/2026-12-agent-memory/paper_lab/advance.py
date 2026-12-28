"""Select records in stream order. No future receipt, label or matched reference is read."""

import argparse
import re
from pathlib import Path

from replay_lab.sources import RAW, repositories
from review.advance import FIRST, PAPER, PRINCIPAL, histories, selections, traffic
from review.citation_history import production

from .backrefs import entries, visible
from .citation_history import walk
from .collect import write
from .score import get, lines


def phrases(s):
    return re.compile(r"\b(?:" + s + r")\b")


REASON = phrases(
    "because|due to|otherwise|in order to|so that|prevents|prevent|avoiding|avoid|instead of|rationale|workaround|regression|breaks|breaking|incompatible|compatibility"
)
CONSTRAINT = phrases(
    "must|should|required|cannot|can't|only if|unless|expected|previously|deprecated|assume|assumes|necessary|guarantee|invariant|preserve|maintain"
)
AUTO = phrases(
    "dependabot|renovate|bump|version bump|update dependencies|automated update|release notes"
)
COMPONENTS = {"test", "tests", "testing", "spec", "specs", "__tests__"}


def test_path(path):
    parts = path.lower().split("/")
    return bool(
        COMPONENTS.intersection(parts)
        or parts[-1].startswith("test_")
        or re.search(r"_test\.|\.test\.|\.spec\.", parts[-1])
    )


def fields(msg):
    s = " ".join(visible(msg)[:4096].lower().split())
    return [
        int(bool(REASON.search(s))),
        int(bool(CONSTRAINT.search(s))),
        len(s),
        int(bool(AUTO.search(s))),
    ]


def decide(row, repo):
    name, events = row["project"], row["events"]
    revs = [e[0] for e in events]
    features = {}
    for i, (rev, date, body) in enumerate(entries(repo, revs[-1])):
        assert (rev, date) == tuple(events[i][:2])
        if date >= FIRST:
            features[i] = fields(body)
    assert i == len(events) - 1
    for i, paths in walk(repo, revs, len(revs) - 1, decode_errors="surrogateescape"):
        if i not in features:
            continue
        invalid = any(re.search(r"[\udc80-\udcff]", p) for p in paths)
        code = -1 if invalid else sum(production(p) for p in paths)
        features[i].extend([len(paths), code, int(any(map(test_path, paths)))])
    return dict(
        project=name,
        tip=revs[-1],
        data=[[i, *v] for i, v in features.items()],
        traffic=sorted(traffic(name, events)),
        selected=[i for i, _, options in selections(name, events, features) if options[PRINCIPAL]],
    )


def test():
    assert fields("MUST\navoid bump") == [1, 1, 15, 1]
    assert fields("becausex bumpy unnecessary")[::3] == [0, 0]
    assert fields("   so   \n that it can't fail")[0:2] == [1, 1]
    assert (
        test_path("src/__Tests__/x.js")
        and test_path("src/a.spec.ts")
        and not test_path("testpath/sub.py")
    )


def run(base):
    test()
    directory = base / "advance" / "decisions"
    directory.mkdir(exist_ok=True, parents=True)
    data = []
    repos = {p: r for p, r, _ in repositories(RAW)}
    for k, row in enumerate(histories(), 1):
        name = row["project"]
        output = directory / (name.replace("/", "__") + ".json")
        if not output.exists():
            write(output, decide(row, repos[name]))
        d = get(output)
        assert d["tip"] == row["tip"] and d["project"] == name
        data.append(d)
        print(k, "of 78", name, "checked", len(d["data"]), flush=True)
    lines(PAPER / "advance-offers.jsonl", data)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    run(p.parse_args().root.resolve())
