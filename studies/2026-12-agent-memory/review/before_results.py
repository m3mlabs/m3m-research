"""Score the two readings of the shortlists and the independent pass over earlier events."""

import argparse
import csv
import json
import re
from collections import Counter

from before_frame import schedule, shortlists, targets
from before_search import GROUPS, SEARCH, panels, verify
from threads import P, check, rows
from ticket_paths import emit_table


def parse_marks(s, kind, order=None, prior=None, events=None):
    out = {k: set() for k in "DPCU"}
    out["J"] = []
    if s == "N":
        return out
    assert s and s == s.strip()
    for part in s.split():
        key = part[0]
        assert key in out
        ids = part[1:].split(",")
        assert ids and len(ids) == len(set(ids))
        matches = set()
        for i in ids:
            if order is not None:
                assert re.fullmatch("[1-9][0-9]*", i) and int(i) <= len(order)
                matches.add(order[int(i) - 1])
            else:
                a, b = map(int, i.split("."))
                assert a in prior and 1 <= b <= events[a - 1]["lines"]
                assert i == f"{a}.{b}"
                matches.add(i)
        if key == "J":
            assert kind == "constraint" and len(matches) > 1 and matches <= out["P"]
            out[key].append(matches)
        else:
            assert not out[key]
            out[key] = matches
    assert not (out["P"] & out["D"])
    return out


def read(cases, schedule_numbers, stage, events=None):
    index = {r["number"]: r for r in cases}
    entries = {}
    files = sorted((P / "questions").glob(stage + "-*.tsv"))
    for file in files:
        assert file.stem == f"{stage}-{len(entries) + 1:04d}"
        with file.open(encoding="utf-8", newline="") as f:
            for num, marks, why in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
                n = int(num)
                assert n == schedule_numbers[len(entries)] and n not in entries
                assert why.endswith(".") and len(why) >= 22
                r = index[n]
                if stage == "earlier":
                    labels = parse_marks(marks, r["kind"], prior=r["same_task"], events=events)
                else:
                    order = shortlists(r, stage == "window2")
                    labels = parse_marks(marks, r["kind"], order=order)
                entries[n] = (labels, why)
    assert len(entries) == len(schedule_numbers)
    return entries


def grade(labels, seen):
    for k in "DJPU":
        if k == "J":
            if any(s <= seen for s in labels[k]):
                return k
        elif labels[k] & seen:
            return k
    return "N"


def code(labels, digest):
    return "".join(k for k in "DPCU" if digest in labels[k]) or "N"


def routes(r):
    groups = {}
    for q in SEARCH:
        union = set()
        git = set()
        for c in GROUPS:
            qinfo = r["collections"][c]["queries"][q]
            current = {a["digest"] for a in qinfo["positions"]}
            groups[q + "_" + c] = current
            union.update(current)
            if c != "discussions":
                git.update(current)
        groups[q] = union
        groups[q + "_git"] = git
    for c in (*GROUPS, "git"):
        groups["either_" + c] = groups["request_" + c] | groups["informed_" + c]
    groups["either"] = groups["request"] | groups["informed"]
    assert groups["either"] == set(shortlists(r))
    return groups


def repeat_read(cases, first, second):
    rematched = Counter()
    by_case = Counter()
    direct_count = 0
    n = 0
    for r in cases:
        i = r["number"]
        if i not in second:
            continue
        a = first[i][0]
        b = second[i][0]
        keys = set(shortlists(r))
        for h in keys:
            rematched[code(a, h) + "_" + code(b, h)] += 1
            direct_count += int((h in a["D"]) == (h in b["D"]))
            n += 1
        by_case[grade(a, keys) + "_" + grade(b, keys)] += 1

    def diag(x):
        return sum(c for k, c in x.items() if k.split("_")[0] == k.split("_")[1])

    return dict(
        windows=n,
        exact_labels=diag(rematched),
        exact_direct=direct_count,
        questions=len(second),
        highest_equal=diag(by_case),
        by_window=rematched,
        by_case=by_case,
    )


def addresses(cases, first, second):
    for r in cases:
        i = r["number"]
        a = first[i][0]
        b = second.get(i)
        ids = shortlists(r)
        ids2 = shortlists(r, True)
        for q in SEARCH:
            for c in GROUPS:
                for rank, item in enumerate(r["collections"][c]["queries"][q]["positions"], 1):
                    h = item["digest"]
                    yield dict(
                        number=i,
                        method=q,
                        collection=c,
                        rank=rank,
                        source=item["source"],
                        offset=item["offset"],
                        chars=item["chars"],
                        digest=h,
                        first_id=ids.index(h) + 1,
                        first=code(a, h),
                        second_id=ids2.index(h) + 1 if b else "",
                        second=code(b[0], h) if b else "",
                    )


def table(cases, first, second, earlier):
    for r in cases:
        i = r["number"]
        a, why = first[i]
        b = second.get(i)
        prior, comment = earlier[i]
        sets = routes(r)
        grades = {k: grade(a, seen) for k, seen in sets.items()}
        seen = {t for k in "DPCU" for t in prior[k]}
        keys = (
            "number",
            "task",
            "project",
            "kind",
            "reported",
            "leading",
            "cut",
            "question",
            "answer",
        )
        flags = {}
        for mode in (*SEARCH, "either"):
            flags[mode + "_contrary"] = int(bool(a["C"] & sets[mode]))
            flags[mode + "_windows"] = len(sets[mode])
            flags[mode + "_chars"] = sum(
                {
                    x["digest"]: x["chars"]
                    for c in GROUPS
                    for q in SEARCH
                    for x in r["collections"][c]["queries"][q]["positions"]
                    if x["digest"] in sets[mode]
                }.values()
            )
        for q in SEARCH:
            ctrl = r["collections"]["discussions"]["queries"][q]["witness"]
            flags[q + "_control"] = (ctrl["position"] or 0) if ctrl else ""
        yield {
            **{k: r[k] for k in keys},
            **grades,
            **flags,
            "earlier": grade(prior, seen),
            "earlier_events": len(r["same_task"]),
            "earlier_contrary": int(bool(prior["C"])),
            "again": grade(b[0], sets["either"]) if b else "",
            "reading": why,
            "rereading": b[1] if b else "",
            "thread_reading": comment,
        }


def counts(seq):
    answer = dict(
        questions=len(seq),
        assignments=len({r["task"] for r in seq}),
        projects=len({r["project"] for r in seq}),
    )
    for mode in (*SEARCH, "either", "earlier"):
        report = dict(
            highest=Counter(x[mode] for x in seq), contrary=sum(x[mode + "_contrary"] for x in seq)
        )
        if mode != "earlier":
            report["chars"] = sum(x[mode + "_chars"] for x in seq)
            report["windows"] = sum(x[mode + "_windows"] for x in seq)
            for c in (*GROUPS, "git"):
                k = mode + "_" + c
                report[c] = Counter(x[k] for x in seq)
            report["thread_adds"] = sum(x[mode] not in "DJ" and x["earlier"] in "DJ" for x in seq)
            report["discussion_adds"] = sum(
                x[mode] in "DJ" and x[mode + "_git"] not in "DJ" for x in seq
            )
            report["exclusive"] = {
                c: sum(
                    x[mode + "_" + c] in "DJ"
                    and all(x[mode + "_" + d] not in "DJ" for d in GROUPS if d != c)
                    for x in seq
                )
                for c in GROUPS
            }
        answer[mode] = report
    answer["pair"] = Counter(r["request"] + "_" + r["informed"] for r in seq)
    answer["with_earlier"] = Counter(r["either"] + "_" + r["earlier"] for r in seq)
    answer["all_no_prior"] = sum(r["either"] not in "DJ" and r["earlier"] not in "DJ" for r in seq)
    return answer


def main(write):
    cases = rows("before-question")
    full = verify(cases)
    _, events, reports = targets()
    order = [r["number"] for r in cases]
    first = read(cases, order, "window")
    second = read(cases, schedule(reports), "window2")
    earlier = read(cases, order, "earlier", events)
    repeats = repeat_read(cases, first, second)
    audit = list(addresses(cases, first, second))
    readings = list(table(cases, first, second, earlier))
    lookup = {r["number"]: r for r in readings}
    ids = []
    for i, x in enumerate(full, 1):
        sub = lookup.get(i, {})
        ids.append(
            dict(
                number=i,
                task=x["task"],
                project=x["project"],
                question=x["question"],
                reference=x["reference"],
                outcome=x["outcome"],
                audited=int(i in lookup),
                request=sub.get("request", ""),
                informed=sub.get("informed", ""),
                earlier=sub.get("earlier", ""),
                question_url=x["question_url"],
                reference_url=x["reference_url"],
            )
        )
    groups = panels(cases)
    for key, f in (
        ("outside", lambda r: r["project"] != "sympy/sympy"),
        ("sympy", lambda r: r["project"] == "sympy/sympy"),
        ("stable_dates", lambda r: not r["disordered"] and not r["late_messages"]),
        ("complete", lambda r: not int(full[r["number"] - 1]["partial"])),
    ):
        groups[key + "_clear"] = [r for r in groups["clear"] if f(r)]
    for kind in ("contract", "constraint", "reason"):
        groups[kind + "_clear"] = [r for r in groups["clear"] if r["kind"] == kind]
    for outcome in "LCPO":
        groups["reported_" + outcome] = [r for r in cases if r["reported"] == outcome]
    by_case = {k: counts([lookup[r["number"]] for r in panel]) for k, panel in groups.items()}
    by_project = {
        p: counts([x for x in readings if x["project"] == p]) for p in {r["project"] for r in cases}
    }
    report = dict(
        n=len(full),
        matched=repeats,
        panels=by_case,
        projects=by_project,
        distinct_earlier_events=len({e for x in cases for e in x["same_task"]}),
    )
    emit_table("before-addresses", audit, write)
    emit_table("before-support", readings, write)
    emit_table("before-flow", ids, write)
    check("before-results.json", json.dumps(report, sort_keys=True, indent=2) + "\n", write)
    print(repeats)
    for k in ("all", "clear", "outside_clear"):
        d = by_case[k]
        print(k, d["questions"], d["pair"], d["with_earlier"], d["either"]["contrary"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    main(p.parse_args().write)
