"""Report the closed-world search benchmark, hook replay, and distant-line controls."""

import json
from collections import Counter
from math import comb
from statistics import mean, median

from .design import ROOT
from .ranking import index
from .score import stable, table
from .statistics import contrast

APPROACHES = ("recent", "bm25", "code", "combined")
SELECTIONS = ("first", "wider", "oracle")
CHANNELS = ("read", "file", "tree", "lookup")
FILES = ROOT / "paper"


def delivered(row, selection, channel):
    state = row[selection]
    if "failed" in state:
        return 0
    if channel == "lookup":
        return int(state["lookup"])
    assert state[channel]["rc"] == [0, 0] and not state[channel]["start"]
    return int(state[channel]["delivered"])


def hit(row, method, label="lines", depth=5):
    rank = row[label][method]
    if rank is None:
        return 0
    assert 1 <= rank <= row["n"]
    return int(rank <= depth)


def overlap(left, right):
    return dict(
        n=len(left),
        both=sum(a and b for a, b in zip(left, right, strict=True)),
        left_only=sum(a and not b for a, b in zip(left, right, strict=True)),
        right_only=sum(b and not a for a, b in zip(left, right, strict=True)),
        neither=sum(not a and not b for a, b in zip(left, right, strict=True)),
    )


def random_at_five(n, k):
    top = min(5, n)
    return 1 - comb(n - k, top) / comb(n, top)


def ranks(sample, label="lines"):
    groups = [s["repo"] for s in sample]
    out = {
        "n": len(groups),
        "repositories": len(set(groups)),
        "positives": sum(r[label]["eligible"] for r in sample),
        "random_at_five": mean(random_at_five(r["n"], r[label]["eligible"]) for r in sample),
        "median_pool": median(r["n"] for r in sample),
    }
    for name in APPROACHES:
        hits = [hit(r, name, label) for r in sample]
        out[name] = dict(
            first=sum(hit(r, name, label, 1) for r in sample),
            five=sum(hits),
            ten=sum(hit(r, name, label, 10) for r in sample),
            equal=mean(
                mean(x for g, x in zip(groups, hits, strict=True) if g == j) for j in set(groups)
            ),
            reciprocal=mean(1 / r[label][name] if r[label][name] else 0 for r in sample),
        )
    if len(sample) > 1:
        out["paired"] = contrast(
            [(hit(r, "combined", label), hit(r, "bm25", label)) for r in sample],
            groups=groups,
        )
    return out


def selections(sample, repaired):
    out = dict(n=len(sample))
    for method in SELECTIONS:
        states = [r[method] for r in sample]
        spans = [s.get("retry", s["spans"]) for s in states if "failed" not in s]
        out[method] = dict(
            delivered={k: sum(delivered(r, method, k) for r in sample) for k in CHANNELS},
            covered=sum(s["covered"] and "failed" not in s for s in states),
            visible=sum(bool(s.get("visible")) for s in states),
            spanning=sum(bool(s.get("adjusted")) for s in states),
            drifted=sum(bool(s.get("drift")) for s in states),
            missing=sum(bool(s.get("unsettled")) for s in states),
            refused=sum("failed" in s for s in states),
            retried=sum("retry" in s for s in states),
            median_spans=median(map(len, spans)),
            spans=sum(map(len, spans)),
            lines=sum(z - a + 1 for group in spans for _, a, z in group),
            warnings={
                k: sum(s[k]["warn"] and not s[k]["delivered"] for s in states if k in s)
                for k in ("read", "file", "tree")
            },
        )
        if repaired:
            out[method]["lines_before"] = sum(z - a + 1 for s in states for _, a, z in s["spans"])
            out[method]["lines_after"] = sum(
                z - a + 1 for s in states for _, a, z in s.get("retry", s["spans"])
            )
            out[method]["spans_dropped"] = sum(
                len(s["spans"]) - len(s.get("retry", s["spans"])) for s in states
            )
    out["paired"] = contrast(
        [(delivered(r, "wider", "read"), delivered(r, "first", "read")) for r in sample],
        groups=[r["repo"] for r in sample],
    )
    return out


def analyze(directory=FILES):
    search = index(directory / "search.jsonl")
    routes = index(directory / "routes.jsonl")
    follow = index(directory / "repair-routes.jsonl")
    rows = list(search.values())
    assert len(search) == 2168 and len(routes) == len(follow) == 256
    assert set(follow) == set(routes) == {k for k, r in search.items() if r["lines"]["eligible"]}
    repeated = 0
    distant = []
    full = []
    for k, r in routes.items():
        t = follow[k]
        for key in set(r) - set(SELECTIONS):
            assert t[key] == r[key]
        for selection in SELECTIONS:
            if "failed" not in r[selection]:
                assert t[selection] == r[selection]
                repeated += 1
            else:
                assert "retry" in t[selection]
        d = t["distant"]
        if "absent" not in d:
            assert d["distance"] >= 30 and t["oracle"]["lookup"] and "retry" not in t["oracle"]
            assert d["file"]["rc"] == d["read"]["rc"] == [0, 0]
            distant.append(d)
        wide = dict(
            id=k,
            repo=r["repo"],
            prior=r["prior"],
            partition=search[k]["partition"],
            candidates=search[k]["n"],
            moved=int(r["now"] != r["old"]),
            distance=d.get("distance"),
            far_reason=d.get("absent"),
            far_file=int(d["file"]["delivered"]) if "file" in d else None,
            far_read=int(d["read"]["delivered"]) if "read" in d else None,
        )
        for name in APPROACHES:
            wide[name] = search[k]["lines"][name]
        for prefix, arm in [("", r), ("fixed_", t)]:
            for sel in SELECTIONS:
                key = prefix + sel + "_"
                wide[key + "refused"] = int("failed" in arm[sel])
                wide.update({key + route: delivered(arm, sel, route) for route in CHANNELS})
        full.append(wide)
    flow = dict(
        tasks=len(rows),
        with_prior=sum(r["n"] > 0 for r in rows),
        large=sum(r["n"] >= 20 for r in rows),
        projects=len(set(r["repo"] for r in rows)),
        multiple=sum(r["lines"]["eligible"] > 1 for r in rows),
    )
    findings = {}
    for label in ("lines", "issue_reference", "before_reference", "later_only"):
        valid = [r for r in rows if r[label]["eligible"]]
        for level, subset in [("all", valid), ("large", [r for r in valid if r["n"] >= 20])]:
            if subset:
                findings[label + "_" + level] = ranks(subset, label)
    large = [r for r in rows if r["n"] >= 20 and r["lines"]["eligible"]]
    assert len(large) == 187
    for part in sorted({r["partition"] for r in rows}):
        findings["large_" + part] = ranks([r for r in large if r["partition"] == part])
    for flag in (False, True):
        sample = [r for r in large if bool(r["issue_reference"]["eligible"]) == flag]
        findings["issue_named" if flag else "unnamed"] = ranks(sample)
    main = selections(list(routes.values()), False)
    repaired = selections(list(follow.values()), True)
    complement = {}
    for source, link in [("original", routes), ("repaired", follow)]:
        complement[source] = {}
        for q in ("bm25", "combined"):
            search_hits = [hit(r, q) for r in large]
            for sel in SELECTIONS:
                for name in CHANNELS:
                    memory = [delivered(link[r["id"]], sel, name) for r in large]
                    complement[source][q + "_" + sel + "_" + name] = overlap(search_hits, memory)
    controls = dict(
        repeated_successes=repeated,
        exclusions=Counter(
            t["distant"]["absent"] for t in follow.values() if "absent" in t["distant"]
        ),
        median_gap=median(d["distance"] for d in distant),
        paired=contrast(
            [(int(d["file"]["delivered"]), int(d["read"]["delivered"])) for d in distant]
        ),
        hits={z: sum(d[z]["delivered"] for d in distant) for z in ("read", "file")},
        near=overlap(
            [delivered(r, "oracle", "file") for r in routes.values()],
            [delivered(r, "oracle", "read") for r in routes.values()],
        ),
    )
    for m in SELECTIONS:
        repaired[m]["impact"] = contrast(
            [(delivered(follow[k], m, "read"), delivered(routes[k], m, "read")) for k in routes],
            groups=[r["repo"] for r in routes.values()],
        )
    stats = dict(
        flow=flow,
        search=findings,
        original=main,
        repaired=repaired,
        complement=complement,
        controls=controls,
    )
    table(directory / "hook-data.csv", full)
    stable(
        directory / "reach.json",
        json.dumps(stats, sort_keys=True, indent=2, allow_nan=False) + "\n",
    )
    return stats


if __name__ == "__main__":
    obj = analyze()
    print(obj["flow"])
    for k in ("original", "repaired"):
        print(k, {s: obj[k][s]["delivered"] for s in SELECTIONS})
    print(obj["controls"])
