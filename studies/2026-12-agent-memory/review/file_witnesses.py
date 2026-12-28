"""Independently verify address choices and delivery by looking backward from every target."""

from bisect import bisect_right
from collections import defaultdict
from itertools import chain

from verify import records, rows


def calendars():
    for i in range(1, 7):
        yield from records("other-files-" + str(i))


def paths(changes):
    # Build ordinary-file flags from the new mode only, and independent per-path postings.
    seen = defaultdict(list)
    state = defaultdict(list)
    inactive = defaultdict(list)
    samples = []
    for i, edits in enumerate(changes):
        current = set()
        for n in edits:
            p = n // 25
            on = n % 5 in (1, 2)
            seen[p].append(i)
            state[p].append(on)
            if not on:
                inactive[p].append(i)
            else:
                current.add(p)
        samples.append(current if i and len(edits) <= 20 else set())

    def active(p, revision):
        j = bisect_right(seen[p], revision) - 1
        return j >= 0 and state[p][j]

    def stays(p, start, end):
        return active(p, start) and bisect_right(inactive[p], end) == bisect_right(
            inactive[p], start
        )

    def pick(now, at):
        here = {n // 25 for n in changes[now] if active(n // 25, at)}
        sets = defaultdict(set)
        for k in range(max(1, now - 1024), now):
            for p in samples[k]:
                sets[p].add(k)
        other = set(chain.from_iterable(samples[k] for p in here for k in sets[p])) - here
        # Compare candidates with exact cross products. Break ties by count then path digest.
        ranked = []
        for v in other:
            if not active(v, at):
                continue
            count = 0
            size = 1
            for x in here:
                n = len(sets[v].intersection(sets[x]))
                if n < 2:
                    continue
                d = len(sets[v].union(sets[x]))
                if n * size > count * d or (n * size == count * d and n > count):
                    count, size = n, d
            if count:
                k = 0
                for a, b, w in ranked:
                    if count * b > a * size or (count * b == a * size and (count, -v) > (a, -w)):
                        break
                    k += 1
                ranked.insert(k, (count, size, v))
                ranked = ranked[:5]
        return here, [v for a, b, v in ranked]

    return seen, active, stays, pick


def work(data, checks, ledger):
    actions = data["changes"]
    seen, active, stays, pick = paths(actions)
    placements = defaultdict(list)
    for i, added in ledger.items():
        for n in actions[i]:
            if n % 5 in (1, 2):
                placements[n // 25].append((i, 0))
        for num, v in enumerate(added, 1):
            placements[v].append((i, num))
    for r in checks:
        i, j = r["position"], r["old"]
        first, extra = pick(j, j)
        last, back = pick(i, i - 1)
        assert extra == r["added"] and back == r["later"]
        query = {n // 25 for n in actions[i]}
        assert r["known"] == sorted(p for p in query if seen[p][0] <= j)
        assert r["available"] == sorted(p for p in query if active(p, j))
        assert r["stable"] == sorted(p for p in query if stays(p, j, i - 1))
        full = last | set(back)
        for kind, where, n in [
            ("base", last, 0),
            ("one", last, 1),
            ("five", last, 5),
            ("read", full, 0),
        ]:
            result = {
                s
                for p in where
                for s, b in placements[p]
                if s < i and b <= n and stays(p, s, i - 1)
            }
            assert sorted(result, reverse=True) == r["returns"][kind]
            possible = first | set(extra[:n])
            assert (j in result) == (
                j in ledger and any(stays(p, j, i - 1) for p in where & possible)
            )


if __name__ == "__main__":
    checks = defaultdict(list)
    placed = defaultdict(dict)
    for r in rows("file-suggestions"):
        entry = [int(v) for v in r["neighbors"].split(",") if v]
        assert len(entry) == int(r["extra"]) <= 5
        placed[r["project"]][int(r["pos"])] = entry
    for record in records("file-routes"):
        checks[record["project"]].append(record)
    complete = 0
    for d in calendars():
        target = checks.pop(d["project"], [])
        work(d, target, placed[d["project"]])
        complete += len(target)
    assert not checks and complete == 986
    print(complete, "independent prefix and return checks")
