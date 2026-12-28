"""Sensitivity to shared source commits and scale of reader workload. No agent calls."""

import argparse
import csv
import json
from collections import Counter
from statistics import median

from native_lab.bundle import require

from .pool import OUT, ROOT, TIPS, load, summarize


def components(rows):
    """Group reader commits transitively if a recorded witness chain shares a commit."""
    parents = {}

    def root(h):
        trail = []
        while h != parents.setdefault(h, h):
            trail.append(h)
            h = parents[h]
        for x in trail:
            parents[x] = h
        return h

    refs = Counter()
    for r in rows:
        commit = root(r["commit"])
        for prev in (r["prior"], r["older"]):
            if prev:
                refs[prev] += 1
                parents[root(prev)] = commit
    counts = Counter(root(r["commit"]) for r in rows)
    return dict(
        proxy_groups=len(counts),
        largest_group=max(counts.values(), default=0),
        test_groups=len({root(r["commit"]) for r in rows if r["test"]}),
        triple_groups=len({root(r["commit"]) for r in rows if r["older"]}),
        references=refs.most_common(3),
    )


def workload():
    # Only the preselected unprompted coding panel. Each model saw seven distinct assignments.
    with (OUT / "logs-capture.csv").open() as f:
        rows = list(csv.DictReader(f))
    result = {}
    require(len(rows) == 21, "Wrong pilot table")
    for model in ("sol", "sonnet", "opus"):
        cases = [r for r in rows if r["model"] == model]
        require(len(cases) == len({r["case"] for r in cases}) == 7, "Pilot mix")
        keys = ["input", "cache_read", "cache_write", "output"]
        result[model] = {key: median(int(r[key]) for r in cases) for key in keys}
    return result


def evidence():
    rows = load()
    groups = summarize(rows)
    for period in ("recent", "older"):
        subset = [r for r in rows if r["period"] == period]
        for p in [*TIPS, "total"]:
            group = [r for r in subset if p == "total" or r["project"] == p]
            groups[period][p].update(components(group))
    return dict(pool=groups, pilot=workload(), power=json.loads((OUT / "scale-power.json").read_text()))


def render():
    page = (ROOT / "templates/scale.html").read_text()
    require(page.count("__PLANNING__") == 1, "Missing report data")
    payload = json.dumps(evidence(), separators=(",", ":"), sort_keys=True).replace("<", "\\u003c")
    return page.replace("__PLANNING__", payload)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    name = OUT / "scale.html"
    content = render()
    if a.verify:
        require(name.read_text() == content, "Different study design page")
    else:
        name.write_text(content)
    print(name, len(content.encode()), "bytes")
