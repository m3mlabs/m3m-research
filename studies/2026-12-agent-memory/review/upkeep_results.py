"""Can a notification policy find a change to the advice, and at what volume?"""

import argparse
import re
from collections import Counter
from statistics import median

if __package__:
    from .move_sample import BINARY
    from .portfolios import emit, encode
    from .prediction import csv_text
    from .upkeep_frame import P, read
    from .upkeep_labels import labels
else:
    from move_sample import BINARY
    from portfolios import emit, encode
    from prediction import csv_text
    from upkeep_frame import P, read
    from upkeep_labels import labels

METHODS = ("file", "literal", "near", "drift", "fresh")
GROUPS = {
    140: "replace",
    1337: "replace",
    1539: "replace",
    465: "retire",
    1190: "retire",
    1881: "retire",
    773: "exception",
}


def inspect(t, d, run):
    assert t["n"] == run["n"] and t["reason"] == run["reason"] and run["cli"] == BINARY
    steps = list(dict.fromkeys([t["line"], t["extend"]])) if t["line"] else []
    assert run["steps"] == steps[: len(run["steps"])]
    if run["status"] != "confirmed":
        assert run["status"] in (
            "refused",
            "no_site",
            "size",
            "encoding",
            "binary",
            "name",
            "absent",
            "mode",
        )
        assert not run["checks"] and (run["status"] == "no_site") == (not steps)
        assert run["steps"] == (steps if run["status"] == "refused" else [])
        return {}
    assert run["steps"] and run["adjusted"] >= 0
    revs = [t["landing"], *(k for v in d["events"] for k in (v["prev"], v["rev"])), t["tip"]]
    assert list(dict.fromkeys(revs)) == [v["rev"] for v in run["checks"]]
    by_rev = {v["rev"]: v for v in run["checks"]}
    assert not by_rev[t["landing"]]["raised"]
    for check in run["checks"]:
        assert type(check["raised"]) is bool
        if check["raised"]:
            assert re.fullmatch("[a-f0-9]{64}", check["path"])
            assert check["state"] and all(isinstance(x, str) for x in check["signals"])
        else:
            assert set(check) == {"raised", "rev"}
    if run["file"] == "ok":
        assert type(run["lookup"]) is type(run["elsewhere"]) is bool
        assert run["lookup"] + run["elsewhere"] <= 1
    else:
        assert "lookup" not in run and "elsewhere" not in run
    return by_rev


def points(t, d, flags, by_rev):
    for v in sorted(d["events"] + d["outside"], key=lambda v: v["pos"]):
        on = "before" in v
        x = flags.get(v["pos"], {})
        assert on or (x and v["returning"])
        pre = by_rev[v["prev"]]["raised"] if on and by_rev else False
        post = by_rev[v["rev"]] if on and by_rev else {}
        raised = post.get("raised", False)
        yield dict(
            n=t["n"],
            project=t["project"],
            pos=v["pos"],
            revision=v["rev"],
            gap=v["pos"] - t["pos"],
            days=(v["at"] - t["at"]) // 86400,
            earlier=int(bool(v["returning"])),
            kind=x.get("kind", ""),
            action=x.get("action", ""),
            label=x.get("label", ""),
            before=len(v["before"]) if on else "",
            after=len(v["after"]) if on else "",
            file=int(on),
            literal=int(on and len(v["before"]) != len(v["after"])),
            near=int(on and v["close"]),
            checked=int(bool(post)),
            prior=int(pre),
            drift=int(raised),
            fresh=int(raised and not pre),
            resolution=post.get("state", ""),
            signals="|".join(post.get("signals", [])),
        )


def first(rows, marks):
    return next((v for v in rows if v["action"] and v["action"] in marks), None)


def until(rows, end):
    return [v for v in rows if not end or v["pos"] <= end["pos"]]


def analyze():
    runs = read(P / "upkeep-drift.jsonl")
    plans = list(labels())
    assert len(runs) == len(plans)
    claims = {int(r["n"]): r for r in read(P / "channel-choices.csv") if int(r["main"])}
    events, cases = [], []
    for (t, d, flags, state, note), run in zip(plans, runs):
        checks = inspect(t, d, run)
        rows = list(points(t, d, flags, checks))
        events.extend(rows)
        end = first(rows, "!")
        possible = first(rows, "!?")
        r = claims[t["n"]]
        tip = checks.get(t["tip"], {})
        assert bool(end) == (t["n"] in GROUPS)
        assert int(r["returns"]) == sum(v["earlier"] for v in rows)
        index = dict(
            n=t["n"],
            project=t["project"],
            path=t["path"],
            hint=int(t["hint"]),
            eligible=int(bool(t["line"])),
            status=run["status"],
            tries=len(run["steps"]),
            adjusted=run.get("adjusted", ""),
            checks=len(checks),
            available=run.get("file", ""),
            visits=len(d["events"]),
            outside=len(d["outside"]),
            patch_lines=sum(v["lines"] for v in d["events"]),
            shown=sum(len(v["show"]) for v in d["events"]),
            changed=sum(v["changed"] for v in d["events"]),
            truncated=sum(len(v["show"]) < v["changed"] for v in d["events"]),
            returns=len(flags),
            initial=int(r["returns"]),
            first_gap=next((v["gap"] for v in rows if v["kind"]), ""),
            first_days=next((v["days"] for v in rows if v["kind"]), ""),
            amend=GROUPS.get(t["n"], ""),
            first_amend=end["pos"] if end else "",
            possible=possible["pos"] if possible else "",
            violations=sum(v["action"] == "^" for v in rows),
            state=state,
            copies_at_tip=len(d["tip"]),
            tip_alert=int(tip["raised"]) if tip else "",
            tip_site=int(run["lookup"]) if "lookup" in run else "",
            tip_other=int(run["elsewhere"]) if "elsewhere" in run else "",
            tip_choice=int(r["tip_choice"]),
            has_reason=int(r["has_reason"]),
            tip_why=int(r["tip_why"]),
        )
        for k in METHODS:
            index[k] = sum(v[k] for v in rows)
            index[k + "_before"] = sum(v[k] for v in until(rows, end)[:-1]) if end else ""
            index[k + "_hit"] = end[k] if end else ""
            index[k + "_possible"] = possible[k] if possible else ""
            index[k + "_returns"] = sum(v[k] for v in rows if v["kind"])
        cases.append(index)
    return events, cases, claims


def counts(rows, k):
    return dict(Counter(v[k] for v in rows))


def summarize(cases, events):
    seen = {c["n"] for c in cases}
    ev = [v for v in events if v["n"] in seen]
    alerts = [c for c in cases if c["amend"]]
    possible = [c for c in cases if c["possible"]]
    out = dict(
        cases=len(seen),
        projects=len(counts(cases, "project")),
        events=len(ev),
        kinds=counts(ev, "kind"),
        actions=counts(ev, "action"),
        recurring=sum(bool(v["returns"]) for v in cases),
        amendments=counts(alerts, "amend"),
        possible=len(possible),
        status=counts(cases, "status"),
    )
    for k in METHODS:
        gross = sum(v[k] for v in ev)
        before = [v[k + "_before"] for v in alerts]
        hit = sum(v[k + "_hit"] for v in alerts)
        limit = sum(v[k] for v in cases if not v["amend"]) + sum(before) + hit
        assert gross == sum(v[k] for v in cases)
        out[k] = dict(
            gross=gross,
            ever=sum(v[k] > 0 for v in cases),
            median=median(v[k] for v in cases),
            maximum=max(v[k] for v in cases),
            through=limit,
            before=sum(before),
            hit=hit,
            if_possible=sum(v[k + "_possible"] for v in possible),
            returns=sum(v[k] for v in ev if v["kind"]),
            violations=sum(v[k] for v in ev if v["action"] == "^"),
            returns_in_records=sum(bool(v[k + "_returns"]) for v in cases),
            only_new=sum(v[k] for v in ev if v["kind"] and not v["earlier"]),
            underlying=counts([v for v in ev if v[k]], "kind"),
        )
    return out


def combined(claims, events):
    key = {n: [] for n in claims}
    for r in read(P / "channel-follow.csv"):
        n = int(r["n"])
        if n in key:
            key[n].append((int(r["positions"]), int(r["days"]), r["kind"]))
    assert all(len(key[n]) == int(r["returns"]) for n, r in claims.items())
    before = {n for n, v in key.items() if v}
    for e in events:
        entry = e["gap"], e["days"], e["kind"]
        s = key[e["n"]]
        if e["earlier"]:
            assert entry in s
        elif e["kind"]:
            assert all(entry[0] != x[0] for x in s)
            s.append(entry)
    select = {n: sorted(seq) for n, seq in key.items() if seq}
    return dict(
        choices=len(key),
        previous=len(before),
        any=len(select),
        extra=sorted(set(select) - before),
        why=sum(int(claims[n]["has_reason"]) for n in select),
        counts=dict(Counter(y[2] for v in select.values() for y in v)),
        decisions={k: sum(any(x[2] == k for x in v) for v in select.values()) for k in "CBR"},
        after90=sum(v[0][1] >= 90 for v in select.values()),
        median_days=median(v[0][1] for v in select.values()),
        median_gap=median(v[0][0] for v in select.values()),
    )


def build(write):
    rows, cases, claims = analyze()
    assert len(rows) == 1935 and sum(v["file"] for v in rows) == 1928
    checked = [v for v in rows if v["checked"]]
    # An observed equivalence on this single-line sample, not an API invariant.
    assert Counter((v["literal"], v["prior"], v["drift"], v["fresh"]) for v in checked) == {
        (1, 0, 1, 1): 15,
        (0, 1, 1, 0): 533,
        (0, 0, 0, 0): 1362,
    }
    assert sum(c["checks"] for c in cases) == 3192
    assert all(
        c["tip_alert"] == (c["copies_at_tip"] == 0) for c in cases if c["status"] == "confirmed"
    )
    assert (
        sum(
            c["has_reason"] and not c["tip_why"] and c["tip_site"] == 1 and c["state"] == "K"
            for c in cases
        )
        == 14
    )
    visits = Counter()
    for c in cases:
        visits[c["project"]] += c["visits"]
    big = max(cases, key=lambda c: c["visits"])["n"]
    many = max(counts(cases, "project"), key=counts(cases, "project").get)
    busy = visits.most_common(1)[0][0]
    assert (big, many, busy) == (1378, "fhir/sushi", "pydata/xarray")
    results = {
        sub: summarize([v for v in cases if use(v)], rows)
        for sub, use in {
            "all": lambda c: True,
            "omit_largest_path": lambda c: c["n"] != big,
            "omit_most_reports": lambda c: c["project"] != many,
            "omit_most_visits": lambda c: c["project"] != busy,
            "omit_hint": lambda c: not c["hint"],
            "omit_partial_unmask": lambda c: c["n"] != 140,
            "registered": lambda c: c["status"] == "confirmed",
        }.items()
    }
    results["combined"] = combined(claims, rows)
    results["tip"] = {}
    for state in ["K", "U", "A", "all"]:
        sel = [
            v
            for v in cases
            if (v["state"] == state or state == "all") and v["status"] == "confirmed"
        ]
        results["tip"][state] = dict(
            total=len(sel),
            files=counts(sel, "available"),
            verbatim=sum(bool(v["copies_at_tip"]) for v in sel),
            lookup=sum(v["tip_site"] or 0 for v in sel),
            elsewhere=sum(v["tip_other"] or 0 for v in sel),
            flagged=sum(v["tip_alert"] for v in sel),
            ranked=sum(v["tip_choice"] for v in sel),
            reasons=sum(v["has_reason"] for v in sel),
            ranked_reason=sum(v["tip_why"] for v in sel),
        )
    emit(P / "upkeep-events.csv", csv_text(rows), write)
    emit(P / "upkeep-review.csv", csv_text(cases), write)
    emit(P / "upkeep-results.json", encode(results), write)
    print(results["combined"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    build(p.parse_args().write)
