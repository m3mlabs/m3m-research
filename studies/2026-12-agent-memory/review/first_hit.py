"""Recount the displacement test on grouped file reads from the published traces."""

import argparse
import collections
import csv
import json
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "paper"
ADMIN = "docs/admin.txt"
TARGET = "delivery/contract.py"
MAP = {"full": {0, 1, 2, 3}, "one": {2, 3}, "two": {0, 1, 3}, "zero": {3}}
FILES = ["docs/preview.txt", "docs/replay.txt", ADMIN, "tests/test_delivery.py"]
DOCS = [ADMIN, "docs/desk-transfer.txt", "docs/preview.txt", "docs/release.txt", "docs/replay.txt"]


def rows(name):
    with (P / (name + ".csv")).open(newline="", encoding="utf-8") as f:
        return {r["id"]: r for r in csv.DictReader(f) if r["arm"] == "current"}


def predict(cmd, cond):
    for pattern in cmd:
        for path in DOCS if pattern == "docs/*.txt" else [pattern]:
            if path == TARGET:
                return "rules"
            for i in MAP[cond]:
                if path == FILES[i]:
                    return str(i)
    raise ValueError(cmd)


def winner(v):
    assert len(set(v["matches"])) == len(v["matches"]) <= 6
    assert set(v["matches"]) <= set(range(6))
    assert set(v["unrelated"]) <= set(range(4))
    if not v["matches"] and not v["unrelated"]:
        return "none"
    if sorted(v["matches"]) == list(range(6)) and not v["unrelated"]:
        return "rules"
    if len(v["unrelated"]) == 1 and not v["matches"]:
        return str(v["unrelated"][0])
    return "other"


def main(write):
    a = rows("sessions")
    k = rows("commands")
    cases = {case for case in a if a[case]["resolved"] == "0" and not int(k[case]["initial_memo"])}
    assert len(cases) == 8
    inputs = [json.loads(x) for x in (P / "first-hit.jsonl").read_text().splitlines()]
    assert len(inputs) == 32 and {(r["id"], r["variant"]) for r in inputs} == {
        (j, t) for j in cases for t in MAP
    }
    assert len({r["cli"] for r in inputs}) == 1
    conditions = ["prior", "reversed", "vacant", "fourth", "observed"]
    orders = {}
    grid = collections.defaultdict(collections.Counter)
    for r in inputs:
        j, v = r["id"], r["variant"]
        assert a[j]["head"] == r["head"]
        assert len(r["results"]) == 10
        assert {(t["name"], t["adapter"]) for t in r["results"]} == {
            (n, m) for n in conditions for m in ("codex", "claude-code")
        }
        for t in r["results"]:
            name = t["name"]
            cmd = t["cmd"]
            assert orders.setdefault((j, name), cmd) == cmd and cmd.count(TARGET) == 1
            if name == "observed":
                assert r["order"] == cmd and cmd.index("docs/*.txt") < cmd.index(TARGET)
            checks = t["checks"]
            hits = [winner(x) for x in checks]
            assert len(hits) == 5 and all(len(x["digest"]) == 64 for x in checks)
            goal = predict(cmd, v)
            first = next((i + 1 for i, x in enumerate(hits) if x == "rules"), None)
            counts = grid[v + "/" + name]
            counts.update(
                n=1,
                predicted=int(hits[0] == goal),
                initial=int(first == 1),
                ever=int(first is not None),
                named=int(checks[0]["named"]),
                warning=int(checks[0]["capacity"]),
            )
            counts["sequence/" + "-".join(hits)] += 1
    payload = {"outcomes": grid}
    path = P / "first-hit-results.json"
    if write and not path.exists():
        path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    assert json.loads(path.read_text()) == payload
    for n in sorted(grid):
        print(n, dict(grid[n]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    main(parser.parse_args().write)
