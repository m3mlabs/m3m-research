"""Reconstruct what an issue writer conveyed for one independently selected check per repair."""

import argparse
from collections import Counter
from itertools import product

from specification import digest, plan, read_table
from specification_language import SUPPORT, VERDICTS
from specification_results import tests
from test_evidence import assess
from ticket_paths import emit_table
from unmarked import ARMS
from verify import records, rows

EARLY = ("archive", "summary", "source")
METRICS = ("selected", "full", "selected_twice", "full_twice")


def readings(notes, group, size):
    cards = read_table(group, ["rank", "code", "reason"])
    assert len(cards) == size
    keys = sorted(notes, key=lambda k: digest(group + "-test|" + k))
    out = {}
    for i, (key, r) in enumerate(zip(keys, cards), 1):
        a = r["code"]
        assert i == int(r["rank"]) and a[0] in VERDICTS
        assert a[1:] == "" or (a[0] in SUPPORT and a[1:] == "!")
        assert a == "N" or not notes[key]["skipped"]
        assert len(r["reason"]) > 30 and r["reason"].endswith(".")
        out[key] = r
    return out


def classify():
    notes = {r["id"]: r for r in records("thread-notes")}
    by = {r["id"]: r for r in rows("specification-language") if int(r["has_thread"])}
    writers = {r["id"]: r for r in rows("triage-writers")}
    assert len(notes) == 114 and set(notes) == set(by) == set(writers)
    first = readings(notes, "carry", 114)
    second = readings(notes, "reread", 40)
    for k, x in first.items():
        y = second.get(k)
        r = by[k]
        txt = notes[k]
        assert txt["digest"] == writers[k]["memo"] and txt["skipped"] == int(writers[k]["abstain"])
        mark = x["code"]
        direct = int(mark[0] in SUPPORT)
        updated = int(y["code"][0] in SUPPORT) if y else direct
        assert int(r["new_early"]) == (r["timing"] == "comments")
        yield dict(
            id=k,
            specification=int(r["number"]),
            number=txt["number"],
            project=r["project"],
            obligation=r["obligation"],
            selector=r["selector"],
            memo=txt["digest"],
            abstain=int(txt["skipped"]),
            rank=int(x["rank"]),
            code=mark[0],
            sensitive=int(mark.endswith("!")),
            reason=x["reason"],
            repeated=int(y["rank"]) if y else "",
            repeat=y["code"] if y else "",
            second_reason=y["reason"] if y else "",
            direct=direct,
            narrow=int(mark in SUPPORT),
            updated=updated,
            request=r["request"],
            early=r["early"],
            timing=r["timing"],
            comment=int(r["new_early"]),
            firm=int(r["firm"]),
            writer_clipped=int(r["request_clipped"]),
        )


def subsets(d):
    valid = [r for r in d if r["comment"]]
    assert len(valid) == 32
    yield "all", d
    for category in ("request", "comments", "later", "uncited"):
        yield category, [r for r in d if r["timing"] == category]
    for k in ("direct", "narrow", "updated"):
        yield k, [r for r in valid if r[k]]
        yield "no_" + k, [r for r in valid if not r[k]]
    yield "firm", [r for r in valid if r["firm"]]
    yield "complete", [r for r in valid if not r["writer_clipped"]]


def transfer(d):
    for title, group in subsets(d):
        for omit in [""] + sorted({r["project"] for r in d}):
            sample = [r for r in group if r["project"] != omit]
            counts = Counter(r["code"] for r in sample)
            assert sum(counts.values()) == len(sample)
            yield dict(
                group=title,
                omit=omit,
                n=len(sample),
                projects=len({r["project"] for r in sample}),
                **{k: counts[k] for k in VERDICTS},
                **{
                    k: sum(r[k] for r in sample)
                    for k in (
                        "abstain",
                        "direct",
                        "sensitive",
                        "narrow",
                        "updated",
                        "writer_clipped",
                    )
                },
                again=sum(bool(r["repeat"]) for r in sample),
                mark_difference=sum(
                    bool(r["repeat"]) and r["repeat"][0] != r["code"] for r in sample
                ),
                direct_difference=sum(r["direct"] != r["updated"] for r in sample),
            )


def extract(d):
    old = {j["id"]: j for j, _, _ in plan()}
    evidence = {r["id"]: r for r in records("unmarked-evidence")}
    scores = {(r["id"], r["arm"]): r for r in rows("unmarked-repairs")}
    sessions = {(r["id"], r["arm"]): r for r in rows("unmarked-sessions")}
    assert len(old) == len(evidence) == 167 and len(scores) == 446 and len(sessions) == 456
    seen = set()
    for label in d:
        k = label["id"]
        job, src = old[k], evidence[k]
        assert job["selector"] == label["selector"] and src["base"] == job["base"]
        # Extra parameterized tests can change the numeric position in a fresh replay.
        ix = src["names"].index(job["target"])
        assert src["roles"][ix] == "T" and src["roles"].index("T") == ix
        ctrl = next(
            c
            for c in src["calibration"]
            if assess(src["roles"], c["before"], c["after"])["resolved"]
        )
        assert ctrl["before"]["states"][ix] == "f" and ctrl["after"]["states"][ix] == "p"
        states = {(r["patch"], r["first"], r["second"]): r["trials"] for r in src["submissions"]}
        for arm in ARMS:
            s = sessions.pop((k, arm))
            key = k, s["reuse"] or arm
            r = scores[key]
            seen.add(key)
            assert s["session_hash"] == r["session"] and int(s["number"]) == label["number"]
            q = tests(dict(job, index=ix), states, src, ctrl, r)
            assert q["full"] == int(s["resolved"]) and q["full_twice"] == int(s["double"])
            yield dict(
                id=k,
                number=label["number"],
                specification=label["specification"],
                arm=arm,
                timing=label["timing"],
                direct=label["direct"],
                reuse=s["reuse"],
                session=r["session"],
                **{x: int(s[x]) if s[x] else None for x in ("pre_thread", "pre_handoff")},
                known=int(s["timing"]),
                **q,
            )
    assert seen == set(scores) and not sessions


def summarize(panel, d, index, metric):
    earlier = panel != "unmarked"
    arms = EARLY if earlier else ARMS
    assert set(index) == {(r["id"], a) for r in d for a in arms}
    pairs = (
        (("summary", "archive"), ("source", "archive"))
        if earlier
        else (
            ("preserved", "absent"),
            ("linked", "available"),
            ("available", "absent"),
            ("linked", "preserved"),
            ("preserved", "available"),
        )
    )
    for group, member in subsets(d):
        for a, b in pairs:
            cases = [(index[r["id"], a], index[r["id"], b]) for r in member]
            lower = upper = 0
            shift = []
            for x, y in cases:
                same = x["reuse"] == b or y["reuse"] == a

                def options(t):
                    if int(t["unclear"]) or (metric.startswith("selected") and int(t["changed"])):
                        return (0, 1)
                    return (int(t[metric]),)

                delta = int(x[metric]) - int(y[metric])
                assert not same or delta == 0
                shift.append(delta)
                possible = [0] if same else [u - v for u, v in product(options(x), options(y))]
                lower += min(possible)
                upper += max(possible)
            out = dict(
                panel=panel,
                metric=metric,
                group=group,
                n=len(member),
                plus=a,
                minus=b,
                start=sum(int(t[metric]) for _, t in cases),
                end=sum(int(t[metric]) for t, _ in cases),
                up=shift.count(1),
                down=shift.count(-1),
                minimum=lower,
                maximum=upper,
            )
            assert lower <= sum(shift) == out["end"] - out["start"] <= upper
            for name, i in (("plus", 0), ("minus", 1)):
                for c in ("absent", "changed", "unclear", "known", "pre_thread", "pre_handoff"):
                    out[name + "_" + c] = (
                        sum(int(q[i][c] or 0) for q in cases)
                        if not earlier or c in ("absent", "changed", "unclear")
                        else ""
                    )
            yield out


def compare(d, q):
    for panel in ("triage", "ticket", "unmarked"):
        view = (
            q
            if panel == "unmarked"
            else [r for r in rows("specification-edits") if r["panel"] == panel]
        )
        index = {(r["id"], r["arm"]): r for r in view}
        assert len(index) == len(view) == len(d) * (4 if panel == "unmarked" else 3)
        for measure in METRICS:
            yield from summarize(panel, d, index, measure)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", action="store_true")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    d = list(classify())
    emit_table("carried-notes", d, args.write)
    t = list(transfer(d))
    emit_table("carried-counts", t, args.write)
    print(
        "Confirmed",
        len(d),
        "handoffs and",
        sum(bool(r["repeat"]) for r in d),
        "additional readings",
    )
    if args.inputs:
        return
    obs = list(extract(d))
    emit_table("carried-sessions", obs, args.write)
    data = list(compare(d, obs))
    emit_table("carried-grades", data, args.write)
    for r in data:
        if r["panel"] == "unmarked" and r["group"] == "comments" and r["metric"] == "selected":
            print(r["plus"], r["minus"], r["n"], r["start"], r["end"], r["up"], r["down"])


if __name__ == "__main__":
    main()
