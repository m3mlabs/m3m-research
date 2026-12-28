"""Validate each paired move test and reconstruct warnings, returns and missingness."""

import argparse
import csv
import io
import json
import re
from collections import Counter, defaultdict
from statistics import median

if __package__:
    from .citation_frame import histories, sha
    from .citation_store import SKIPS
    from .move_sample import PANELS, TEXT, validate
    from .threads import check, rows
else:
    from citation_frame import histories, sha
    from citation_store import SKIPS
    from move_sample import PANELS, TEXT, validate
    from threads import check, rows

ENDPOINTS = ("fresh", "review", "lookup", "before", "after", "unchanged")
SIDES = ("leave", "act")


def inputs():
    batch = validate()
    data = rows("moves-input")
    assert len(batch) == len(data) == len({r["uid"] for r in data}) == 727
    revs = {r["project"]: [v[0] for v in r["events"]] for r in histories()}
    for item, src in zip(batch, data):
        assert src["uid"] == item["uid"]
        name = item["project"]
        for idx, key in (("history", "git"), ("origin", "blame")):
            assert 0 <= src[idx] <= item["pos"]
            assert revs[name][src[idx]] == src[key]
        assert src["line"] > 0
        assert len(src["trees"]) == 4 and set(src["trees"]) <= SKIPS | {"checked"}
        yield item, src


def side(d):
    if d is None:
        return
    assert set(d) == {"start", "end", "found", "drifted", "path", "resolution"}
    assert isinstance(d["path"], str) and d["path"]
    assert isinstance(d["drifted"], bool)
    assert d["resolution"] in {
        "moved",
        "resolved",
        "ambiguous",
        "broken",
        "missing",
        "unreadable",
        "unsupported",
    }, d
    assert (d["start"] is None) == (d["end"] is None)
    if d["start"] is not None:
        assert 1 <= d["start"] <= d["end"]


def covers(d, file, at):
    return (
        (d["found"] or d["path"]) == file
        and d["start"] is not None
        and d["start"] <= at <= d["end"]
    )


def assess(item, src, result):
    status = result["status"]
    assert status in ("safety", "refused", "converted", "done")
    assert (status == "safety") == (src["trees"] != ["checked"] * 4)
    if status == "safety":
        return
    assert result["message"] == sha(TEXT.format(base=item["base"]))
    for phase, d in result["expansion"].items():
        key = {"base": "old", "move": "current", "parent": "current", "later": "latest"}[phase]
        assert d["object_id"] == item[key]
        if "unmatched" in d:
            assert status == "converted"
        else:
            assert d["occurrences"] >= 1 and re.fullmatch("[0-9a-f]{64}", d["checkout_sha"])
    if status != "done":
        assert "act" not in result and "leave" not in result
        if status == "converted":
            assert result["expansion"]
        return
    at, dst = item["site"]["at"], item["destination"]
    for key in ("registered", "alert", "spot", "checked"):
        side(result.get(key))
    start = result["registered"]
    assert start["path"] == item["source"] and re.fullmatch("[0-9a-f]{64}", result["saved"])
    assert type(result["adjustment"]) is bool
    if not result["adjustment"]:
        assert covers(start, item["source"], item["site"]["start"])
    spot = result["spot"]
    assert spot["path"] == item["source"]
    if result["alert"] is not None:
        assert result["alert"] == spot
    if spot["resolution"] not in ("resolved", "moved"):
        assert result["action"] == "unresolved"
    elif (spot["found"] or spot["path"]) != dst:
        assert result["action"] == "elsewhere"
    elif not covers(spot, dst, at):
        assert result["action"] == "outside"
    elif spot["drifted"]:
        assert result["action"] == "changed"
    else:
        assert result["action"] in ("changed", "confirm")
    if result["action"] == "confirm":
        d = result["checked"]
        assert covers(d, dst, at) and d["path"] == dst and not d["drifted"]
    else:
        assert "checked" not in result and result["leave"] == result["act"]
    for branch in SIDES:
        state = result[branch]
        assert set(state) == {"lookup", "before", "review", "after"}
        assert type(state["lookup"]) is bool
        for key in ("before", "after"):
            side(state[key])
        entry = state["review"]
        if entry is not None:
            assert set(entry) == {"unchanged", "resolution"}
            assert type(entry["unchanged"]) is bool and entry["resolution"]


def flags(state):
    if state is None:
        return {e: 0 for e in ENDPOINTS}
    hit = state["review"] is not None
    prior = state["before"] is not None
    return dict(
        fresh=int(hit and not prior),
        review=int(hit),
        before=int(prior),
        after=int(state["after"] is not None),
        lookup=int(state["lookup"]),
        unchanged=int(hit and state["review"]["unchanged"]),
    )


def table():
    trial = rows("moves-review")
    batch = list(inputs())
    assert len(trial) == len(batch)
    for (r, src), d in zip(batch, trial):
        assert d["uid"] == r["uid"]
        assess(r, src, d)
        entry = dict(
            uid=d["uid"],
            project=r["project"],
            move=r["move"],
            later=r["later"],
            line=r["site"]["start"],
            exact=int(r["exact"]),
            lost=int(not r["site"]["later"]),
            days=r["lag"] // 86400,
            between=r["between"],
            reused=int(r["reused"]),
            git_move=int(src["git"] == r["move"]),
            blame_earlier=int(src["origin"] < r["pos"]),
            status=d["status"],
            failure="|".join(sorted(set(src["trees"]) - {"checked"})),
            observed=int(d["status"] in ("refused", "done")),
            placed=int(d["status"] == "done"),
            adjusted=int(d.get("adjustment", False)),
            action=d.get("action", "-"),
            expanded=int(bool(d.get("expansion"))),
            alert=int(d.get("alert") is not None),
            confirmed=int(d.get("action") == "confirm"),
        )
        for branch in SIDES:
            entry.update({branch + "_" + k: v for k, v in flags(d.get(branch)).items()})
        for name in ENDPOINTS:
            entry[name + "_change"] = entry["act_" + name] - entry["leave_" + name]
        for panel in r["panels"]:
            yield dict(panel=panel, **entry)


def csvtext(data):
    f = io.StringIO()
    w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(data)
    return f.getvalue()


def pair(group, name):
    before = sum(r["leave_" + name] for r in group)
    after = sum(r["act_" + name] for r in group)
    wins = sum(r[name + "_change"] == 1 for r in group)
    losses = sum(r[name + "_change"] == -1 for r in group)
    assert after - before == wins - losses
    missed = sum(1 - r["observed"] for r in group)
    out = dict(
        leave=before,
        act=after,
        gains=wins,
        losses=losses,
        both=before - losses,
        difference=after - before,
        lower=after - before - missed,
        upper=after - before + missed,
    )
    return out


def describe(group):
    fields = (
        "exact lost reused git_move blame_earlier observed placed adjusted expanded alert confirmed"
    )
    out = dict(
        n=len(group),
        projects=len({r["project"] for r in group}),
        later=len({r["later"] for r in group}),
        days=median(r["days"] for r in group) if group else None,
        between=median(r["between"] for r in group) if group else None,
        status=Counter(r["status"] for r in group),
        actions=Counter(r["action"] for r in group),
        failure=Counter(r["failure"] for r in group if r["failure"]),
    )
    out.update({k: sum(r[k] for r in group) for k in fields.split()})
    out.update({k: pair(group, k) for k in ENDPOINTS})
    out["checks_per_gain"] = (
        round(out["confirmed"] / out["fresh"]["gains"], 4) if out["fresh"]["gains"] else None
    )
    for label, field in (("prior", "before"), ("scan", "after"), ("lookup", "lookup")):
        out[label + "_leave_among_gains"] = sum(
            r["leave_" + field] for r in group if r["fresh_change"] == 1
        )
    out["fresh_with_visibility_gain"] = sum(
        r["review_change"] == r["fresh_change"] == 1 for r in group
    )
    out["older_blame_among_gains"] = sum(
        r["blame_earlier"] for r in group if r["fresh_change"] == 1
    )
    return out


def weighting(by_project, name):
    sizes = [(v["n"], v[name]) for v in by_project.values()]

    def total(k):
        return sum(v[k] for n, v in sizes)

    n = sum(n for n, _ in sizes)
    equal = {
        k: round(sum(d[k] / count for count, d in sizes) / len(sizes), 8)
        for k in ("leave", "act", "gains", "losses", "difference", "lower", "upper")
    }
    omitted = {
        p: round((total("difference") - v[name]["difference"]) / (n - v["n"]), 8)
        for p, v in by_project.items()
    }
    return dict(
        equal=equal, omit_range=[min(omitted.values()), max(omitted.values())], omit=omitted
    )


def overview(group):
    projects = defaultdict(list)
    for row in group:
        projects[row["project"]].append(row)
    by_project = {name: describe(items) for name, items in projects.items()}
    result = dict(
        full=describe(group),
        projects=by_project,
        weights={k: weighting(by_project, k) for k in ENDPOINTS},
    )
    for field in ("placed", "confirmed", "lost", "exact", "observed", "alert"):
        result[field] = describe([r for r in group if r[field]])
        result["no_" + field] = describe([r for r in group if not r[field]])
    return result


def run(write):
    all_rows = list(table())
    assert Counter(r["panel"] for r in all_rows) == PANELS
    output = {p: overview([r for r in all_rows if r["panel"] == p]) for p in PANELS}
    assert output["early"]["full"]["lost"] == 41
    for name in ("exposed", "deletion"):
        assert output[name]["full"]["lost"] == PANELS[name]
    check("moves-comparison.csv", csvtext(all_rows), write)
    check("moves-results.json", json.dumps(output, indent=2, sort_keys=True) + "\n", write)
    for name, v in output.items():
        g = v["full"]
        print(name, g["n"], g["status"], g["actions"], g["fresh"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--input-only", action="store_true")
    a = ap.parse_args()
    if a.input_only:
        print(len(list(inputs())), "Git records verified")
    else:
        run(a.write)
