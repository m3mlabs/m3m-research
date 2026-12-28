"""Union the two independent observation routes without counting an event twice."""

from collections import Counter, defaultdict

if __package__:
    from .citation_frame import histories
    from .intent import sources
    from .portfolios import P, read
else:
    from citation_frame import histories
    from intent import sources
    from portfolios import P, read


def incidents():
    choices = {int(r["n"]): r for r in read(P / "channel-choices.csv") if int(r["main"])}
    additional = {int(r["n"]): r for r in read(P / "channel-updated.csv")}
    assert len(choices) == 55 and choices.keys() == additional.keys()
    overlap = {}
    for v in read(P / "channel-follow.csv"):
        n = int(v["n"])
        if n not in choices:
            continue
        k = n, v["revision"]
        assert k not in overlap
        overlap[k] = dict(
            earlier=True,
            file=False,
            kind=v["kind"],
            gap=int(v["positions"]),
            days=int(v["days"]),
            action="",
        )
    assert len(overlap) == 27
    for v in read(P / "upkeep-events.csv"):
        if not v["kind"]:
            continue
        n = int(v["n"])
        k = n, v["revision"]
        assert (k in overlap) == bool(int(v["earlier"]))
        event = dict(
            earlier=bool(int(v["earlier"])),
            file=bool(int(v["file"])),
            kind=v["kind"],
            gap=int(v["gap"]),
            days=int(v["days"]),
            action=v["action"],
        )
        if k in overlap:
            assert overlap[k] == dict(event, file=False, action="")
        overlap[k] = event
    assert len(overlap) == 62 and len(set(n for n, rev in overlap)) == 25
    first = defaultdict(list)
    for (n, rev), v in overlap.items():
        first[n].append(v["gap"])
    for (n, rev), v in sorted(overlap.items(), key=lambda pair: (pair[0][0], pair[1]["gap"])):
        t = choices[n]
        landing = int(t["position"])
        yield dict(
            n=n,
            project=t["project"],
            pos=landing + v["gap"],
            rev=rev,
            source=t["source"],
            target=landing,
            origin=t["landing"],
            discussion=int(t["event"]) if t["task"] else None,
            task=t["task"],
            first=v["gap"] == min(first[n]),
            landed=t["land"] == "L",
            why=bool(int(t["has_reason"])),
            gap_why=bool(int(t["has_reason"]) and not int(additional[n]["original_why"])),
            **v,
        )


def projects():
    groups = defaultdict(list)
    for data in incidents():
        groups[data["project"]].append(data)
    tasks, events = sources()
    history = {h["project"]: h["events"] for h in histories() if h["project"] in groups}
    for name in sorted(groups):
        log = history[name]
        positions = {r[0]: i for i, r in enumerate(log)}
        revs = [r[0] for r in log]
        ids = {
            k: positions[t["landing"]]
            for k, t in tasks.items()
            if k.rsplit("-", 1)[0].replace("__", "/") == name and t["landing"] in positions
        }
        messages = [r for r in events if r["task"] in ids]
        messages.sort(key=lambda r: (r["at"], r["event"]))
        examples = groups[name]
        for r in examples:
            assert r["pos"] > r["target"] == positions[r["origin"]]
            assert positions[r["rev"]] == r["pos"]
            if r["discussion"]:
                msg = events[r["discussion"] - 1]
                assert msg["task"] == r["task"] and ids[r["task"]] == r["target"]
        yield name, log, revs, ids, messages, examples


if __name__ == "__main__":
    items = list(projects())
    print(len(items), "projects")
    for k, log, revs, ids, messages, examples in items:
        print(
            k,
            len(examples),
            len(set(z["pos"] for z in examples)),
            max(z["pos"] for z in examples),
            len(ids),
            len(messages),
        )
    print(Counter(r["n"] for r in incidents() if r["gap_why"]))
