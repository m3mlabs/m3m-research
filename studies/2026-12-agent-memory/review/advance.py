"""Check every dated offer, including changes with no citation or later opportunity."""

import argparse
import json
from collections import Counter, deque

if __package__:
    from .citation_frame import PAPER, YEAR_STOP, histories, sha
    from .threads import check
else:
    from citation_frame import PAPER, YEAR_STOP, histories, sha
    from threads import check

FIRST = 1577836800
POLICIES = ("rule", "text", "tie")
LIMITS = (8, 16, 32)
PRINCIPAL = "rule16"


def read(k):
    with (PAPER / ("advance-" + k + ".jsonl")).open(encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def selections(project, events, values):
    windows = {k: deque(maxlen=127) for k in POLICIES}
    for i, (q, when, *_) in enumerate(events):
        if when < FIRST:
            continue
        reason, constraint, length, auto, files, code, test = values[i]
        assert reason in (0, 1) and constraint in (0, 1) and auto in (0, 1)
        assert length >= 0 and test in (0, 1) and -1 <= code <= files
        if code <= 0 or not i:
            continue
        body = 3 * reason + 2 * constraint + (length >= 160) - 2 * auto
        points = body + (code >= 2) + test
        salt = sha("offer|" + project + "|" + q)
        out = {}
        for label, score in zip(POLICIES, (points, body, 0)):
            ledger = windows[label]
            key = (-score, salt)
            position = 1 + sum(1 for old in ledger if old < key)
            for limit in LIMITS:
                out[label + str(limit)] = int(position <= (1 + len(ledger)) // limit)
            ledger.append(key)
        yield i, points, out


def traffic(name, events):
    return {
        i
        for i, (rev, t, *_) in enumerate(events)
        if t >= YEAR_STOP and sha("attention|" + name + "|" + rev).startswith("0")
    }


def verified():
    records = iter(read("offers"))
    for row in histories():
        name, events = row["project"], row["events"]
        d = next(records)
        assert d["project"] == name and d["tip"] == events[-1][0]
        dated = {i for i, e in enumerate(events) if e[1] >= FIRST}
        vals = {i: v for i, *v in d["data"]}
        assert sorted(dated) == list(vals) and len(dated) == len(d["data"])
        choices = {i: c for i, _, c in selections(name, events, vals)}
        assert d["selected"] == [i for i, o in choices.items() if o[PRINCIPAL]]
        assert d["traffic"] == sorted(traffic(name, events))
        yield row, d, choices
    assert not list(records)


def report():
    projects = {}
    for row, d, options in verified():
        e = row["events"]
        sums = Counter(
            chain=len(e),
            frame=len(d["data"]),
            eligible=len(options),
            review=len(d["traffic"]),
            later=sum(x[1] >= YEAR_STOP for x in e),
            bad=sum(t[-2] < 0 for t in d["data"]),
        )
        for i, o in options.items():
            sums.update(o)
            if e[i][1] >= YEAR_STOP:
                sums["recent"] += o[PRINCIPAL]
        projects[row["project"]] = sums
    total = sum(projects.values(), Counter())
    assert len(projects) == 78 and total["chain"] == 240651 and total["later"] == 23979
    return dict(total=total, projects=projects)


def test():
    events = [(sha(str(i)), FIRST + i) for i in range(500)]
    values = {i: [1, 1, 201, 0, 4, 2, 1] for i in range(500)}
    result = list(selections("p", events, values))
    assert all(score == 8 and c["text16"] == c["rule16"] == c["tie16"] for _, score, c in result)
    assert not any(c["rule16"] for i, _, c in result if i < 16)
    for i, _, c in result:
        options = sorted((sha("offer|p|" + events[j][0]), j) for j in range(max(1, i - 127), i + 1))
        for den in LIMITS:
            assert c["tie" + str(den)] == (i in [j for _, j in options[: len(options) // den]])
    values[128] = [0, 0, 0, 1, 2, 0, 1]
    assert len(list(selections("p", events, values))) == 498


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    test()
    b = report()
    check(
        "advance-volume.json", json.dumps(b, sort_keys=True, indent=2) + "\n", p.parse_args().write
    )
    print(b["total"])
