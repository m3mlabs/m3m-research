"""Check path histories, material limits and eligibility for the cited-change comparison."""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

if __package__:
    from .citation_frame import PAPER, WEEK, build, histories, sha
else:
    from citation_frame import PAPER, WEEK, build, histories, sha

MAX_PATHS = 80
MAX_BLOB = 4 * 1024**2
PRODUCTION = set(
    ".py .ts .js .jsx .tsx .go .rs .php .cs .dart .swift .scala .jl .ex .exs .kt .r .java .vy .mjs .cjs .h .cc .cpp .c".split()
)
EXCLUDE = re.compile(
    r"(^|/)(?:tests?|testing|testdata|__tests__|specs?|docs?|examples?|fixtures?|vendor|benchmarks?)(/|$)",
    re.I,
)


def production(p):
    path = Path(p)
    return (
        path.suffix.lower() in PRODUCTION
        and not EXCLUDE.search(p)
        and not re.search(
            r"(^test_|^setup\.py$|^conftest\.py$|[_\.]test\.|\.spec\.)", path.name, re.I
        )
    )


def limit(path, old, new):
    if not (
        re.fullmatch(r"[\w./@+ -]+", path)
        and not path.startswith(("/", "-"))
        and not {".", "..", ".git"}.intersection(Path(path).parts)
        and path.rstrip() == path
    ):
        return "name"
    for mode, oid, size in (old, new):
        assert re.fullmatch("[0-9a-f]{40}", oid) and isinstance(size, int)
        if mode == "000000":
            assert oid == "0" * 40 and not size
        elif mode not in ("100644", "100755"):
            return "special"
        elif size > MAX_BLOB:
            return "size"
        else:
            assert size >= 0 and oid != "0" * 40
    return "ok"


def plan(pairs):
    selected = defaultdict(list)
    for d in pairs:
        if d["lag"] >= WEEK:
            selected[d["project"]].append(d)
    for inventory in histories():
        name = inventory["project"]
        if name not in selected:
            continue
        revs = [e[0] for e in inventory["events"]]
        sources = {r["old_pos"] for r in selected[name]}
        reviews = {r["pos"] for r in selected[name]}
        traffic = {
            i
            for i in range(max(reviews))
            if int(sha("traffic|" + name + "|" + revs[i])[:2], 16) < 4
        }
        yield name, revs, sources, traffic, reviews


def read(name):
    with (PAPER / ("citation-" + name + ".jsonl")).open(encoding="utf-8") as data:
        for line in data:
            yield json.loads(line)


def index_projects(pairs):
    yield from verify_projects(plan(pairs), read("history"))


def verify_projects(jobs, records):
    records = iter(records)
    for name, revs, sources, traffic, reviews in jobs:
        r = next(records)
        assert (r["project"], r["tip"]) == (name, revs[-1])
        assert (
            set(r["reviews"]) == reviews
            and set(r["sources"]) == sources
            and set(r["traffic"]) == traffic
        )
        sites = {s["pos"]: s for s in r["sites"]}
        assert len(sites) == len(r["sites"]) and list(sites) == sorted(sources | reviews | traffic)
        paths, logs = r["paths"], r["histories"]
        assert sorted(set(paths)) == paths and len(paths) == len(logs)
        assert set().union(*(s["paths"] for s in sites.values())) == set(range(len(paths)))
        touched = defaultdict(list)
        for p, history in enumerate(logs):
            assert history == sorted(set(history)) and 0 <= history[0] <= history[-1] <= max(
                reviews
            )
            for hit in history:
                if hit in sites:
                    touched[hit].append(p)
        for i, s in sites.items():
            assert s["paths"] == touched[i]
            names = [p for p in s["paths"] if production(paths[p])]
            assert s["production"] == names
            assert [f[0] for f in s["files"]] == names[:MAX_PATHS]
            for p, left, right, why in s["files"]:
                assert limit(paths[p], left, right) == why
            if i in reviews:
                assert i > 0
                if s["crosscheck"] is not None:
                    p, hits = s["crosscheck"]
                    assert p in s["paths"] and hits == [v for v in reversed(logs[p]) if v < i][:5]
                else:
                    assert not s["paths"]
        yield r, sites, revs
    assert not list(records)


def summary(pairs):
    result = {}
    for r, sites, revs in index_projects(pairs):
        counts = Counter()
        for role, items in (
            ("reviews", r["reviews"]),
            ("sources", r["sources"]),
            ("traffic", r["traffic"]),
        ):
            for pos in items:
                s = sites[pos]
                counts[role] += 1
                counts[role + "_files"] += len(s["paths"])
                counts[role + "_production"] += len(s["production"])
                counts[role + "_over_cap"] += int(len(s["production"]) > MAX_PATHS)
                counts[role + "_empty"] += int(not s["paths"])
                counts[role + "_root"] += int(not pos)
                counts.update(role + "_" + f[-1] for f in s["files"])
        counts["eligible"] = len(set(r["sources"]) | set(r["traffic"]))
        result[r["project"]] = counts
    total = sum(result.values(), Counter())
    assert len(result) == 50 and total["sources"] == 1816 and total["reviews"] == 1430
    return dict(total=total, projects=result)


if __name__ == "__main__":
    from threads import check

    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--write", action="store_true")
    args = a.parse_args()
    counts = summary(build()[1])
    check("citation-limits.json", json.dumps(counts, indent=2, sort_keys=True) + "\n", args.write)
    print(counts["total"])
