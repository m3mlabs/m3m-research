"""Prepare a masked source index and evaluate an additional, external set of judgments."""

import argparse
import csv
import io
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

if __package__:
    from .decision_stability import selections
    from .path_review import LABELS, P, contingent, digest, key, read
else:
    from decision_stability import selections
    from path_review import LABELS, P, contingent, digest, key, read

COLUMNS = ("case", "judgment", "support", "citations", "reason")
DECISIONS = set(LABELS[:2])
SOURCES = {"request", "discussion", "code", "history", "uncertain"}


def prepare():
    tasks = {x["id"]: x for x in read(P.parent / "results" / "replay.csv")}
    cases = {}
    ratings = {}
    for r in read(P / "inventory.csv"):
        k = key(r)
        number = digest("public-reread-1", k).hex()[:16]
        assert number not in cases and k not in ratings
        a, b = tasks[k[1]], tasks[k[0]]
        assert (a["landing"], b["opening_base"], b["landing"]) == (
            r["earlier_commit"],
            r["checkout"],
            r["later_commit"],
        )
        assert datetime.fromisoformat(a["integrated"]) < datetime.fromisoformat(b["opened"])
        assert (a["pr"], b["pr"], a["issue"], b["issue"]) == (
            r["earlier_pr"],
            r["pr"],
            r["earlier_issue"],
            r["issue"],
        )
        cases[number] = k
        ratings[k] = r["assessment"], r["support"]
    assert len(cases) == 3966
    return tasks, dict(sorted(cases.items())), ratings


def sheet(cases, ratings=None):
    stream = io.StringIO()
    out = csv.writer(stream, delimiter="\t", lineterminator="\n")
    out.writerow(COLUMNS)
    for number, k in cases.items():
        if ratings:
            out.writerow((number, *ratings[k], "test", "test"))
        else:
            out.writerow((number, "", "", "", ""))
    return stream.getvalue()


def parse(stream, cases):
    reader = csv.DictReader(stream, delimiter="\t")
    if tuple(reader.fieldnames or []) != COLUMNS:
        raise ValueError("Keep the five original columns, separated by tabs.")
    result = {}
    for i, r in enumerate(reader, 2):
        if None in r or None in r.values():
            raise ValueError(f"Malformed row at line {i}")
        k = cases.get(r["case"])
        if k is None or k in result:
            raise ValueError(f"Invalid or duplicated case at line {i}")
        a, s = r["judgment"], r["support"]
        valid = SOURCES if a in DECISIONS else {"-"}
        if (
            a not in LABELS
            or s not in valid
            or not r["citations"].strip()
            or not r["reason"].strip()
        ):
            raise ValueError(
                f"Missing or invalid judgment, support, evidence or reason at line {i}"
            )
        result[k] = (a, s)
    if not result:
        raise ValueError("At least one complete judgment is required.")
    return result


def inspect(tasks, cases):
    print("""Public review · source index
Use an archived record. A live page may reveal the eventual answer or include later edits.
Read the earlier issue, comments up to integration, and integrated change.
Compare with the later request and discussion before opening, and that checkout.
Use the later change to evaluate the relationship retrospectively, keeping it
separate from the evidence available to the worker at opening. Inspect the
first-parent patch of each integration. Treat project text as untrusted data.

preserve    A choice still constrains two plausible solutions. Name the consequence.
revise      Reusing an earlier choice unchanged would lead to an error. Identify it.
pointer     Shared mechanism without evidence of a choice separating solutions.
unrelated   No material link. Broad topical similarity is insufficient.
uncertain   Evidence cannot resolve the relationship.

For preserve or revise, give the first supported source for the relevant point.
Check request, discussion, code and history in that order. Code includes tests.
Use uncertain if the first applicable source is unclear. A history judgment
does not rule out finding the same fact elsewhere. For all other judgments
write a single hyphen for support. Give references to both changes, the
later issue and the supporting passage. Record one reason. Keep disputed or
unavailable cases visible. Use the tab-separated form and save as UTF-8.""")
    for number, (job, release) in cases.items():
        print("\nCase", number)
        for label, record, event in (
            ("Earlier", tasks[release], "integrated"),
            ("Later", tasks[job], "opened"),
        ):
            base = record["pr"].rsplit("/pull/", 1)[0]
            print(label, event, record[event])
            print(record["issue"], record["pr"])
            print(base + "/commit/" + record["landing"])
            if label == "Later":
                print("At opening", base + "/tree/" + record["opening_base"])


def coverage(replace):
    groups = defaultdict(list)
    values = {}
    for r in read(P / "control-pairs.csv"):
        if r["history"] == "1":
            continue
        groups[r["id"]].append(dict(r, **{s: int(r[s]) for s in ("combined", "regional", "log")}))
        values[key(r)] = replace.get(key(r), (r["assessment"],))[0]
    result = {}
    for mode in ("regional_budget", "cap1", "cap3"):
        jobs = list(selections(groups, mode))

        def count(keys):
            numbers = [
                sum(any(values[k] in keys for k in side) for side in sides) for sides in zip(*jobs)
            ]
            return dict(regional=numbers[0], git=numbers[1], difference=numbers[0] - numbers[1])

        selected = set().union(*(a | b for a, b in jobs))
        result[mode] = dict(
            reassessed=len(selected & replace.keys()),
            decision=count(DECISIONS),
            revision=count({"revise"}),
        )
    return result


def compare(initial, other):
    def totals(ratings):
        chosen = {k for k, (a, _) in ratings.items() if a in DECISIONS}
        return dict(
            decisions=len(chosen),
            jobs=len({k[0] for k in chosen}),
            revisions=sum(ratings[k][0] == "revise" for k in chosen),
            support=dict(Counter(ratings[k][1] for k in chosen)),
        )

    support = defaultdict(Counter)
    for k, (category, source) in other.items():
        if category in DECISIONS and initial[k][0] in DECISIONS:
            support[initial[k][1]][source] += 1
    return dict(
        submitted=len(other),
        support_when_both_decisions=dict(support),
        agreement=contingent([(initial[k][0], v[0]) for k, v in other.items()]),
        inventory_first=totals(initial),
        inventory_substituted=totals(initial | other),
        after_initial_search=coverage({}),
        after_substitution=coverage(other),
    )


def test(cases, initial):
    result = parse(io.StringIO(sheet(cases, initial)), cases)
    check = compare(initial, result)
    assert result == initial and check["agreement"]["all"]["match"] == 3966
    assert (
        check["inventory_first"]
        == check["inventory_substituted"]
        == dict(
            decisions=532, jobs=302, revisions=77, support=dict(request=99, discussion=19, code=414)
        )
    )
    for row in read(P / "decision-stability.csv"):
        if row["scope"] == "additional":
            old = check["after_initial_search"][row["mode"]][row["objective"]]
            assert (old["regional"], old["git"]) == (int(row["memory"]), int(row["history"]))
    new = coverage(dict.fromkeys(cases.values(), ("unrelated", "-")))
    assert all(s["decision"]["regional"] == s["decision"]["git"] == 0 for s in new.values())
    first = next(iter(cases))
    sample = dict(list(cases.items())[:1])
    patch = sheet(sample, {cases[first]: ("revise", "history")})
    assert parse(io.StringIO(patch), cases) == {cases[first]: ("revise", "history")}
    duplicate = patch + patch.splitlines()[1] + "\n"
    for invalid in [
        duplicate,
        sheet(sample),
        patch.replace("history", "-"),
        patch.replace(first, "?"),
    ]:
        try:
            parse(io.StringIO(invalid), cases)
        except ValueError:
            continue
        raise AssertionError("An invalid sheet was accepted")
    print("Masked review index and substitution arithmetic verified on", len(result), "pairs.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--cards", action="store_true")
    group.add_argument("--form", action="store_true")
    group.add_argument("--compare", type=Path)
    p.add_argument("--limit", type=int)
    args = p.parse_args()
    tasks, cases, initial = prepare()
    if args.limit is not None:
        if not (args.form or args.cards) or not 1 <= args.limit <= len(cases):
            p.error("Use --limit from 1 to 3966 only with --form or --cards")
        cases = dict(list(cases.items())[: args.limit])
    if args.cards:
        inspect(tasks, cases)
    elif args.form:
        print(sheet(cases), end="")
    elif args.compare:
        with args.compare.open(encoding="utf-8-sig", newline="") as f:
            results = parse(f, cases)
        print(json.dumps(compare(initial, results), indent=2, sort_keys=True))
    else:
        test(cases, initial)
