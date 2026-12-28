"""Inspect the explanation for every pair of J submissions with different verdicts."""

import argparse
import json
from collections import Counter

if __package__:
    from .inspection import csv_text, emit, encode
    from .threads import YES, P, read, rows
else:
    from inspection import csv_text, emit, encode
    from threads import YES, P, read, rows

COMPARISONS = (("summary", "archive"), ("summary", "source"), ("source", "archive"))


def split_rows():
    frozen = [r for r in read("thread-effects") if r["changed"] == "1"]
    earlier = {r["id"]: r for r in read("strong-repairs") if r["arm"] == "archive"}
    reader = {(r["id"], r["arm"]): r for r in read("triage-repairs")}
    for task in frozen:
        k = task["id"]
        previous = earlier[k]
        assert task["repeat_base"] == previous["resolved"]
        fresh = reader[k, "archive"]
        splits = 0
        for a, b in COMPARISONS:
            left, right = reader[k, a], reader[k, b]
            assert left["resolved"] == task[a] and right["resolved"] == task[b]
            if task[a] != task[b]:
                loser, winner = (right, left) if int(task[a]) else (left, right)
                yield task, previous, fresh, loser, winner, a, b
                splits += 1
        assert splits == 2


def tally():
    names = ("Format", "None", "Different", "Shared", "Separate", "Open")
    splits = list(split_rows())
    evidence = rows("thread-sites")
    locations = {(r["id"], r["patch"]): r for r in evidence}
    assert len(locations) == len(evidence)
    assert set(locations) == {(r["id"], r["patch"]) for _, _, _, r, *_ in splits if r["patch"]}
    probes = {(r["id"], r["side"]): r for r in read("choices-study")}
    labels = {}
    for line in (P / "thread-reasons.tsv").read_text(encoding="utf-8").splitlines():
        number, key, one, two, reason = line.split("\t")
        assert one in names and two in names and len(reason) >= 60 and reason.endswith(".")
        assert number not in labels
        labels[number] = key, (one, two), reason
    assert len(labels) * 2 == len(splits)
    pairs = []
    results = Counter()
    for i, (task, earlier, fresh, lose, win, a, b) in enumerate(splits):
        k, n = task["id"], task["number"]
        pr, codes, reason = labels[n]
        assert k.endswith("-" + pr)
        code = codes[i % 2]
        assert (code == "Format") == (lose["status"] == "parse")
        if code != "Format":
            assert (code == "None") == (task["class_"] not in YES)
        place = locations.get((k, lose["patch"]))
        assert bool(place) == bool(lose["patch"])
        if place:
            assert place["original"] == lose["first_hash"]
            assert place["same"] == (place["original"] == place["diagnostic"])
        probes_here = task["class_"] == "choice" and task["check"] == "required"

        def probe(arm):
            if not probes_here:
                return ""
            record = probes[k, arm]
            return "/".join(record[f"trial{i}"] for i in (1, 2))

        delta = int(task[a]) - int(task[b])
        comparison = a + "_minus_" + b
        results[comparison + "/" + code + ("/win" if delta == 1 else "/loss")] += 1
        pairs.append(
            dict(
                number=n,
                id=k,
                comparison=comparison,
                delta=delta,
                base=task["archive"],
                thread=task["source"],
                handoff=task["summary"],
                previous=earlier["resolved"],
                base_identical=int(bool(fresh["patch"]) and fresh["patch"] == earlier["patch"]),
                proposed=bool(task["proposal"]),
                nominated=task["class_"],
                check=task["check"],
                transfer=task["note"],
                winner=win["arm"],
                loser=lose["arm"],
                failure=lose["status"],
                pass_patch=win["patch"],
                fail_patch=lose["patch"],
                diagnosis_agrees=int(place["same"]) if place else "",
                selectors=json.dumps(sorted(place["failed"])) if place else "",
                winning_probe=probe(win["arm"]),
                losing_probe=probe(lose["arm"]),
                constraint=task["point"],
                relation=code,
                reason=reason,
            )
        )
    summary = dict(
        jobs=len(labels),
        pairs=len(pairs),
        diagnostics=len(evidence),
        discrepancies=sum(not r["same"] for r in evidence),
        earlier_matches=sum(r["base_identical"] for r in pairs[::2]),
        previous_changes=sum(r["base"] != r["previous"] for r in pairs[::2]),
        counts=dict(results),
    )
    return pairs, summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    cli = parser.parse_args()
    pairs, summary = tally()
    emit(P / "thread-splits.csv", csv_text(pairs), cli.write)
    emit(P / "thread-splits.json", encode(summary), cli.write)
    print(summary)


if __name__ == "__main__":
    main()
