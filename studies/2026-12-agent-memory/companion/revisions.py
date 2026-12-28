"""Deduplicate shared first-parent histories for the offline explorer."""

from collections import Counter, defaultdict


def runs(values):
    segments = []
    for i, value in enumerate(values):
        if segments and value == segments[-1][2]:
            segments[-1][1] += 1
        else:
            segments.append([i, 1, value])
    return segments


def calendar(evidence, lines, read, contents):
    tasks = {r["number"]: r for r in lines("sequence-links")}
    states = lines("sequence")
    primary = {(r["code"], r["head"]): r["status"] for r in lines("sequence-main")}
    reviews = {r["head"]: r for r in lines("sequence-review")}
    programs = contents("sequence-results")["programs"]
    assert len(tasks) == 24 and len(states) == 7205 and len(primary) == 25678
    events = defaultdict(list)
    for r in read("sequence-events"):
        events[int(r["code"])].append([int(r["gap"]), r["event"]])
    checked = defaultdict(list)
    project = {}
    for i, r in enumerate(states):
        project.setdefault(r["repo"], []).append([r["head"], r["time"], r["environment"][-1]])
        for n in r["active"]:
            checked[n].append(r["head"])
    for n, row in tasks.items():
        k = row["id"]
        tread = evidence[k]["thread"]
        heads = checked[n]
        assert heads[0] == row["commit"]
        assert n == int(tread["number"])
        source = project[evidence[k]["project"]]
        start = len(source) - len(heads)
        assert [p[0] for p in source[start:]] == heads
        for job in tread["later"]:
            assert heads[job["commits"]] == job["base"]
        gates = dict(direct=[], linked=[], raised=[], changed=[], new=[])
        for i, h in enumerate(heads[1:], 1):
            q = reviews[h]
            assert q["parent"] == heads[i - 1]
            for v in ("direct", "linked"):
                if n in q[v]:
                    gates[v].append(i)
            for flag in q["alerts"]:
                if n != flag["number"]:
                    continue
                gates["raised"].append(i)
                if not flag["unchanged"]:
                    gates["changed"].append(i)
                if n not in q["pending"]:
                    gates["new"].append(i)
        for name, indices in gates.items():
            assert len(indices) == programs[str(n)]["queues"][name]["reviews"]

        def profile(code):
            q = programs[str(code)]
            values = [primary[code, h] for h in heads]
            assert q["states"] == len(values) and Counter(values) == q["tests"]
            return dict(runs=runs(values), events=events[code])

        trace = dict(
            start=start,
            repo=evidence[k]["project"],
            gates=gates,
            original=profile(n),
            links=row["registered"],
        )
        if str(-n) in programs:
            trace["adapted"] = profile(-n)
        tread["trace"] = trace
    return project
