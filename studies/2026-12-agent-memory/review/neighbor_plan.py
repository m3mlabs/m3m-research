"""Define and audit two nested stores over all paired historical lookup assignments."""

import argparse
import json
import re
from collections import Counter, defaultdict
from itertools import chain

if __package__:
    from .citation_frame import histories
    from .citation_history import MAX_BLOB, MAX_PATHS
    from .file_calendar import ORDINARY, decode
    from .slate_orders import digest
    from .threads import check
    from .verify import records, rows
else:
    from citation_frame import histories
    from citation_history import MAX_BLOB, MAX_PATHS
    from file_calendar import ORDINARY, decode
    from slate_orders import digest
    from threads import check
    from verify import records, rows

ARMS = ("forward", "enriched")


def jobs():
    scores = defaultdict(dict)
    sources = defaultdict(set)
    for r in records("file-routes"):
        scores[r["project"]][r["position"]] = r
        sources[r["project"]].add(r["old"])
    proposed = defaultdict(set)
    for t in rows("file-suggestions"):
        proposed[t["project"]].add(int(t["pos"]))
    archive = iter(chain.from_iterable(records("other-files-" + str(i)) for i in range(1, 7)))
    for h in histories():
        d = next(archive)
        name = h["project"]
        assert name == d["project"] and d["tip"] == h["events"][-1][0]
        if name not in scores:
            continue
        reads = scores.pop(name)
        forward = {t for t in proposed[name] if t < max(reads)}
        assert all(t < max(reads) for t in sources[name])
        yield h, d, reads, forward, forward | sources[name]
    assert not scores and not list(archive)


def timeline(h, d, reads, forward, enriched):
    for i in sorted(enriched | reads.keys()):
        rev = h["events"][i][0]
        touched = [p for p, _, _ in map(decode, d["changes"][i]) if d["tags"][p] & 1]
        task = dict(i=i, rev=rev, paths=len(touched))
        if i in reads:
            assert reads[i]["id"] == rev and i >= 1
            task.update(parent=h["events"][i - 1][0], neighbors=reads[i]["later"])
        if i in enriched:
            task.update(save="forward" if i in forward else "enriched")
        yield task


def inspect(cells, modes, tags, total):
    for row in cells:
        p = row["p"]
        k = row["why"]
        assert p in modes or k == "absent"
        if not tags[p] & 1:
            assert k == "other"
        elif p not in modes:
            assert k == "absent"
        elif modes[p] not in ORDINARY:
            assert k == "special"
        else:
            assert k in ("name", "size", "binary", "encoding", "ok")
        if k in ("size", "binary", "encoding", "ok"):
            assert re.fullmatch("[0-9a-f]{40}", row["oid"])
            assert row["size"] >= 0 and (k == "size") == (row["size"] > MAX_BLOB)
        if k == "ok":
            digest(row["text"])
        total[k] += 1


def validate(plan, job):
    h, d, reads, forward, enriched = job
    assert d["project"] == plan["project"] and plan["tip"] == d["tip"]
    groups = list(timeline(*job))
    assert [r["task"] for r in plan["rows"]] == groups
    items = {r["task"]["i"]: r for r in plan["rows"]}
    total = Counter(projects=1, forward=len(forward), enriched=len(enriched), reads=len(reads))
    total["links"] = 0
    modes = {}
    for i, changes in enumerate(d["changes"]):
        if i > max(reads):
            break
        if i in items:
            item = items[i]
            task = item["task"]
            selected = item["production"]
            assert len(selected) == len(set(selected)) == min(task["paths"], MAX_PATHS)
            assert set(selected) <= {z // 25 for z in changes if d["tags"][z // 25] & 1}
            if task["paths"] > MAX_PATHS:
                total["short"] += 1
        if i in reads:
            assert [c["p"] for c in item["query"]] == selected
            assert [c["p"] for c in item["extra"]] == task["neighbors"]
            assert all(modes[p] in ORDINARY for p in task["neighbors"])
            assert not set(task["neighbors"]) & set(selected)
            for alias in ("query", "extra"):
                inspect(item[alias], modes, d["tags"], total)
                total[alias + "_tried"] += len(item[alias])
                total[alias + "_readable"] += sum(c["why"] == "ok" for c in item[alias])
        for p, lhs, rhs in map(decode, changes):
            assert lhs == modes.get(p, 0)
            if rhs:
                modes[p] = rhs
            else:
                del modes[p]
        if i in enriched:
            assert [c["p"] for c in item["source"]] == selected
            inspect(item["source"], modes, d["tags"], total)
            valid = {c["p"] for c in item["source"] if c["why"] == "ok"}
            assert min(8, item["blocks"]) == len(item["spans"]) and (i or not item["blocks"])
            for field in ("spans", "fallback"):
                for p, a, b in item[field]:
                    assert p in valid and 1 <= a <= b
            assert len(item["fallback"]) <= len(item["spans"])
            if item["spans"]:
                total["links"] += 1
                total["links_forward"] += int(i in forward)
    return total


def audit():
    plans = records("neighbor-plan")
    stats = {}
    pending = iter(plans)
    for job in jobs():
        plan = next(pending)
        stats[plan["project"]] = validate(plan, job)
    assert len(plans) == len(stats) == 45 and not list(pending)
    return stats


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    result = audit()
    total = sum(result.values(), Counter())
    assert total["reads"] == 986 and total["forward"] == 3797
    check(
        "neighbor-counts.json",
        json.dumps(dict(total=total, by_project=result), sort_keys=True, indent=2) + "\n",
        p.parse_args().write,
    )
    print(dict(total))
