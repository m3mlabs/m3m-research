"""Rebuild the single Kiota intervention, charging every replacement to the operator."""

import argparse
import csv
import io

if __package__:
    from .kiota import FILTER, MOVE, POINTS, REGIMES, REVERSE, START, read, source_trace
    from .move_results import side
    from .move_sample import BINARY
    from .threads import check
else:
    from kiota import FILTER, MOVE, POINTS, REGIMES, REVERSE, START, read, source_trace
    from move_results import side
    from move_sample import BINARY
    from threads import check

ARMS = ("leave", "act", "follow")


def attempted(name, s, step, branch=None):
    pts = POINTS if name == "joint" else [name]
    paths = [s["loc"][k] for k in pts]
    assert step["attempt"] == [f"{f}:{n}" for f, n in paths]
    assert type(step["changed"]) is bool
    mode = step.get("action")
    if step.get("refusal"):
        assert step["refusal"] in ("selection", "same")
        if branch == "follow" and step["refusal"] == "same":
            assert mode in ("clean", "mismatch", "confirm", "update")
        else:
            assert not mode
    else:
        assert mode == ("replace" if branch else "create")
    assert step["changed"] == (mode in ("create", "replace", "update", "confirm"))
    assert step["writes"] == {"create": 2, "replace": 2, "confirm": 1, "update": 2}.get(mode, 0)
    if not step["changed"]:
        assert "recorded" not in step
        return
    assert 0 <= step["adjustments"] <= len(paths)
    recorded = step["recorded"]
    assert len(recorded) == len(paths)
    for t in recorded:
        side(t)
        assert t["resolution"] == "resolved" and not t["drifted"] and t["found"] is None
    if not step["adjustments"]:
        assert sorted(paths) == sorted([t["path"], t["start"]] for t in recorded)
    return (s["truth"], recorded)


def verify(index, s, view, prev, is_review):
    assert view["rule"] == prev[0]
    assert view["current"] == (view["rule"] == s["truth"])
    assert len(view["sites"]) == len(prev[1])
    assert sorted(v["path"] for v in view["sites"]) == sorted(v["path"] for v in prev[1])
    for v in view["sites"]:
        side(v)
    assert type(view["pending"]) is bool
    assert set(view["lookup"]) == set(POINTS)
    assert all(isinstance(n, int) and n >= 0 for n in view["lookup"].values())
    assert ("review" in view) == is_review
    if view.get("review"):
        review = view["review"]
        assert type(review["unchanged"]) is bool
        assert review["states"] and len(review["states"]) <= len(prev[1]), index


def summary():
    d = read("review")
    assert d["binary"] == BINARY
    assert set(d["policy"]) == set(REGIMES)
    for key, marker in zip(REGIMES, ["#4672", "#5118", "#5842"]):
        assert marker in d["policy"][key]
    series = source_trace()
    assert {int(k): v for k, v in d["sites"].items()} == {
        k: dict(v, tree="checked") for k, v in series.items()
    }
    schedule = iter(d["stages"])
    table = []
    ongoing = {}
    pending = {}

    def report(i, place, arm, phase, obs, step=None):
        rerun = "review" in obs
        hit = obs.get("review")
        see = obs["lookup"]
        previous = pending.get((place, arm))
        if rerun:
            assert previous is not None
        table.append(
            dict(
                position=i,
                revision=series[i]["head"],
                place=place,
                arm=arm,
                when=phase,
                action=(step or {}).get("action", "-"),
                refusal=(step or {}).get("refusal", "-"),
                writes=(step or {}).get("writes", 0),
                truth=series[i]["truth"],
                rule=obs["rule"],
                current=int(obs["current"]),
                lookup="".join("COT"[j] if see[k] else "-" for j, k in enumerate(POINTS)),
                scan=int(obs["pending"]),
                review=int(bool(hit)) if rerun else "-",
                unchanged=int(hit["unchanged"]) if hit else "-",
                fresh=int(bool(hit) and not previous) if rerun else "-",
            )
        )
        pending[place, arm] = obs["pending"]

    for i, s in series.items():
        for place in (*POINTS, "joint"):
            if i == START:
                r = next(schedule)
                assert r["index"] == START and r["place"] == place
                p = attempted(place, s, r["start"])
                if p:
                    assert r["view"]["sites"] == p[1]
                    verify(i, s, r["view"], p, False)
                    report(i, place, "shared", "initial", r["view"], r["start"])
                    for a in ARMS:
                        ongoing[place, a] = p
                continue
            if (place, "leave") not in ongoing:
                continue
            edit = i in (MOVE, REVERSE, FILTER)
            for arm in ARMS:
                r = next(schedule)
                assert (i, place, arm) == (r["index"], r["place"], r["arm"])
                old = ongoing[place, arm]
                verify(i, s, r["view"], old, edit)
                report(i, place, arm, "review" if edit else "visit", r["view"])
                act = edit and arm != "leave"
                assert ("action" in r) == ("after" in r) == act
                if arm == "leave":
                    initial = r["view"]
                elif i <= MOVE:
                    assert r["view"] == initial
                if act:
                    p = attempted(place, s, r["action"], arm)
                    if p:
                        ongoing[place, arm] = p
                        assert r["after"]["sites"] == p[1]
                    else:
                        assert r["after"] == {k: v for k, v in r["view"].items() if k != "review"}
                    verify(i, s, r["after"], p or old, False)
                    report(i, place, arm, "after", r["after"], r["action"])
    assert not list(schedule)
    return table


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    table = summary()
    f = io.StringIO()
    w = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(table)
    check("kiota-results.csv", f.getvalue(), a.write)
    print(
        len(table),
        "observations, including",
        sum(q["writes"] for q in table),
        "writes and",
        sum(q["refusal"] != "-" for q in table),
        "refusals",
    )
