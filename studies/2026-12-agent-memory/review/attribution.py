"""V3. Compare Git and the two historical review queues on a fixed catalog."""

import argparse
import re
from collections import Counter, defaultdict

if __package__:
    from .alerts import flag, needed
    from .change_review import P, csv_text, emit, encode, key, read
else:
    from alerts import flag, needed
    from change_review import P, csv_text, emit, encode, key, read

RADII = (0, 3, 10)


def check(f):
    hunks = f["hunks"]
    assert re.fullmatch("[0-9a-f]{64}", f["diff"])
    if not hunks:
        assert not f["runs"] and not f["deleted"] and f["length"] is None
        return {r: Counter() for r in RADII}
    assert not f["binary"] and re.fullmatch("[0-9a-f]{64}", f["blob"])
    windows = {r: set() for r in RADII}
    for i, n in hunks:
        # Zero-length edits insert between line i and line i+1.
        first = i if n else i + 1
        assert 1 <= first <= f["length"] + 1 and first + n - 1 <= f["length"]
        for r in RADII:
            windows[r].update(range(max(1, first - r), min(first + n + r, f["length"] + 1)))
    assert windows[0] <= windows[3] <= windows[10]
    assert len(windows[0]) == f["deleted"] == sum(n for _, n in hunks)
    attribution = {}
    last = 0
    prior = None
    for a, b, owner in f["runs"]:
        assert last < a <= b and re.fullmatch("[0-9a-f]{40}", owner)
        assert last + 1 != a or prior != owner
        for n in range(a, b + 1):
            attribution[n] = owner
        last, prior = b, owner
    assert set(attribution) == windows[10]
    return {r: Counter(attribution[n] for n in window) for r, window in windows.items()}


def scores(pairs):
    raw = read(P / "attribution.jsonl")
    assert len(raw) == 952 and len({j["id"] for j in raw}) == 952
    changes = read(P / "changes.jsonl")
    jobs = {r["id"]: r for p in changes for r in p["changes"]}
    pos = {r["id"]: r["position"] for r in raw}
    project = {r["id"]: p["project"] for p in changes for r in p["changes"]}
    assert pos.keys() == jobs.keys()
    paths = {}
    for p in read(P / "accumulation.jsonl"):
        ids = [w["id"] for w in p["writers"]]
        assert sorted(pos[i] for i in ids) == [pos[i] for i in ids]
        within = sorted(i for i in project if project[i] == p["project"])
        assert sorted(pos[i] for i in within) == list(range(len(within)))
        for w in p["writers"]:
            assert w["commit"] == jobs[w["id"]]["head"]
            paths[w["id"]] = {s.rsplit(":", 1)[0] for s in w["wider"]["registered"]}
    available = defaultdict(list)
    for k, v in pairs.items():
        t, e = k
        assert project[t] == project[e] and pos[e] < pos[t]
        if flag(v, "files"):
            available[t].append(e)
    assignments = {}
    paths_seen = Counter()
    total = {r: Counter() for r in RADII}
    distinct = {r: set() for r in RADII}
    for record in raw:
        t = record["id"]
        info = jobs[t]
        assert all(record[k] == info[k] for k in ("parent", "head"))
        assert [f["path"] for f in record["files"]] == info["paths"]
        by_path = {f["path"]: check(f) for f in record["files"]}
        paths_seen.update(
            dict(
                paths=len(by_path),
                binary=sum(f["binary"] for f in record["files"]),
                insert_only=sum(bool(f["hunks"]) and not f["deleted"] for f in record["files"]),
                no_hunks=sum(not f["hunks"] for f in record["files"]),
            )
        )
        for r in RADII:
            counts = Counter()
            for m in by_path.values():
                counts.update(m[r])
            total[r].update(
                dict(lines=sum(counts.values()), commits=len(counts), jobs=int(bool(counts)))
            )
            distinct[r].update(counts)
        for e in available[t]:
            candidate = jobs[e]["head"]
            overlap = paths[e].intersection(by_path)
            assert overlap
            assignments[t, e] = {r: sum(by_path[f][r][candidate] for f in overlap) for r in RADII}
    assert len(assignments) == 2038
    workload = dict(
        files=paths_seen, work={r: dict(**total[r], unique=len(distinct[r])) for r in RADII}
    )
    return pos, project, assignments, workload


def policies(pairs, pos, counts):
    choices = {
        k: {p for p, v in pairs.items() if flag(v, k)}
        for k in ["files", "proposal", "raised", "new", "repeat", "automatic"]
    }
    assert choices["new"] <= choices["files"] == set(counts)
    assert choices["raised"] == choices["new"] | choices["repeat"]
    choices["alerts_or_read"] = choices["raised"] | choices["automatic"]
    choices["fresh_or_read"] = choices["new"] | choices["automatic"]
    jobs = defaultdict(list)
    for t, e in counts:
        jobs[t].append(e)
    for r in RADII:
        relevant = {p for p, c in counts.items() if c[r] > 0}
        choices[f"git{r}"] = relevant
        choices[f"union{r}"] = relevant | choices["new"]
        sizes = Counter(k[0] for k in relevant)
        recent, combined = set(), set()
        for t, ids in jobs.items():
            k = sizes[t]
            by_date = sorted(ids, key=lambda e: -pos[e])
            by_signal = sorted(
                ids, key=lambda e: ((t, e) not in choices["new"], -counts[t, e][r], -pos[e])
            )
            recent.update((t, e) for e in by_date[:k])
            combined.update((t, e) for e in by_signal[:k])
        assert sizes == Counter(t for t, e in recent) == Counter(t for t, e in combined)
        choices[f"recent{r}"] = recent
        choices[f"priority{r}"] = combined
    return choices


def summary():
    pairs, original, older, queues, repeat, ordered = needed()
    later = {key(r): r for r in read(P / "alert-ratings.csv")}
    ratings = {k: r["assessment"] for k, r in later.items()}
    ratings.update({k: r["assessment"] for k, (_, r) in older.items()})
    ratings.update({k: r["assessment"] for k, r in original.items()})
    assert set(ratings) == queues | original.keys() and set(later) == set(ordered)
    revise = {k for k, r in original.items() if r["assessment"] == "revise"}
    stable = {k for k in revise if later[k]["assessment"] == "revise"}
    assert len(revise) == 64 and len(stable) == 57 and revise <= repeat
    pos, project, counts, work = scores(pairs)
    choices = policies(pairs, pos, counts)
    misses = revise - choices["raised"]
    assert len(misses) == 9

    def report(group):
        return dict(
            records=len(group),
            jobs=len({k[0] for k in group}),
            distinct=len({k[1] for k in group}),
            original=len(revise & group),
            stable=len(stable & group),
            labels=Counter(ratings[k] for k in group),
            revised_jobs=len({k[0] for k in group if ratings[k] == "revise"}),
            decision_jobs=len({k[0] for k in group if ratings[k] in ("preserve", "revise")}),
            new=len(choices["new"] & group),
            pending_raises=len(choices["repeat"] & group),
            prior_missed=len(misses & group),
            recovered=sorted(misses & group),
        )

    methods = {}
    lose = []
    projects = set(project.values())
    for name, group in choices.items():
        once = {}
        assert group <= ratings.keys()
        for k in sorted(group, key=lambda k: (k[1], pos[k[0]])):
            once.setdefault(k[1], k)
        methods[name] = dict(all=report(group), first=report(set(once.values())))
        for omit in sorted(projects):
            keep = {k for k in group if project[k[0]] != omit}
            for policy, ids in [("all", keep), ("first", keep.intersection(once.values()))]:
                d = report(ids)
                denom = sum(project[t] != omit for t, e in revise)
                lose.append(
                    dict(
                        method=name,
                        frequency=policy,
                        excluded=omit,
                        records=len(ids),
                        jobs=d["jobs"],
                        preserve=d["labels"]["preserve"],
                        revise=d["labels"]["revise"],
                        original=d["original"],
                        stable=d["stable"],
                        denominator=denom,
                        fraction=d["original"] / denom,
                    )
                )
    details = []
    for k in sorted(set().union(*choices.values())):
        details.append(
            dict(
                id=k[0],
                earlier=k[1],
                position=pos[k[0]],
                prior_position=pos[k[1]],
                rating=ratings[k],
                original=int(k in revise),
                stable=int(k in stable),
                **{"lines" + str(r): counts.get(k, {}).get(r, 0) for r in RADII},
                **{name: int(k in grp) for name, grp in choices.items()},
            )
        )
    return details, lose, dict(work=work, policies=methods)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--write", action="store_true")
    write = cli.parse_args().write
    rows, omit, result = summary()
    emit(P / "attribution-pairs.csv", csv_text(rows), write)
    emit(P / "attribution-exclude.csv", csv_text(omit), write)
    emit(P / "attribution-results.json", encode(result), write)
    print("Queue  Records  Revisions  Stable  First only")
    for method, m in result["policies"].items():
        print(
            method,
            *[m["all"][k] for k in ("records", "original", "stable")],
            m["first"]["original"],
        )
