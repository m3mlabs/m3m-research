"""Check all seven gaps, matching URLs and version dates at every later observed action."""

import argparse
import re
from collections import defaultdict
from datetime import datetime, timezone

if __package__:
    from .portfolios import emit, encode
    from .prediction import csv_text
    from .upkeep_frame import P, anchors, read
else:
    from portfolios import emit, encode
    from prediction import csv_text
    from upkeep_frame import P, anchors, read


URL = re.compile(
    r"https://(?:github\.com/[\w.-]+/[\w.-]+/(?:issues|pull)/\d+|bugzilla\.redhat\.com/show_bug\.cgi\?id=\d+)(?!\d)"
)


def frame():
    sites = {s["n"]: s for s, _, _ in anchors()}
    later = defaultdict(list)
    dates = {int(r["n"]): int(r["integrated"]) for r in read(P / "channel-choices.csv")}
    for r in read(P / "report-ranks.csv"):
        if r["gap_why"] == "True":
            later[int(r["n"])].append(r)
    selection = [
        r
        for r in read(P / "channel-updated.csv")
        if r["has_reason"] == "1" and r["original_why"] == "0"
    ]
    assert len(selection) == 7 and len(later) == 3 and sum(map(len, later.values())) == 10
    schedule = {d["n"]: d["events"] for d in read(P / "upkeep-paths.jsonl")}
    for v in selection:
        n = int(v["n"])
        entries = []
        s = sites.get(n)
        if s:
            assert s["landing"] == v["landing"] and s["at"] == dates[n]
            entries.append(["at", s["landing"], 1, s["at"]])
            changes = {r["rev"]: r for r in schedule[n]}
            for j in later[n]:
                x = changes[j["rev"]]
                assert int(j["days"]) == (x["at"] - dates[n]) // 86400
                entries.extend(
                    [
                        ["before", x["prev"], x["old"], x["at"]],
                        ["after", x["rev"], x["new"], x["at"]],
                    ]
                )
            entries.append(["tip", s["tip"], schedule[n][-1]["new"] if schedule[n] else 1, 0])
        else:
            assert not later[n]
        yield n, v, s, entries


def audit(write):
    checks = read(P / "linked-addresses.jsonl")
    assert len(checks) == 7
    links = []
    hits = defaultdict(dict)
    for (n, v, s, entries), obs in zip(frame(), checks):
        assert obs["n"] == n
        assert len(obs["items"]) == len(entries)
        if not s:
            links.append(
                {"n": n, "role": "no line", "rev": "", "matches": "", "ticket": "", "line": ""}
            )
            continue
        targets = None
        for i, ((role, rev, available, at), item) in enumerate(zip(entries, obs["items"])):
            assert (
                item["rev"] == rev
                and item["role"] == role
                and bool(item["lines"]) == bool(available)
            )
            assert re.fullmatch("[0-9a-f]{64}", item["hash"])
            tickets = item["found"]
            if i == 0:
                targets = list(tickets)
                assert item["anchor"] == s["digest"]
                assert all(
                    URL.fullmatch(t) and t.lower() != v["url"].split("#")[0].lower()
                    for t in targets
                )
                assert all(
                    ix and all(abs(x - s["line"]) <= 10 for x in ix) for ix in tickets.values()
                )
            assert list(tickets) == targets
            for t, idx in tickets.items():
                assert idx == sorted(set(idx)) and all(1 <= p <= item["lines"] for p in idx)
                hits[n].setdefault(t, []).append((role, at, bool(idx)))
            for t, idx in (tickets or {"": []}).items():
                links.append(
                    dict(
                        n=n,
                        role=role,
                        rev=rev,
                        matches=len(idx),
                        ticket=t,
                        line="|".join(map(str, idx)),
                    )
                )
    result = {}
    for k, by_ticket in hits.items():
        assert len(by_ticket) == 1
        t = next(iter(by_ticket))
        a = by_ticket[t]
        result[k] = dict(
            url=t,
            before=[int(b) for role, _, b in a if role == "before"],
            after=[int(b) for role, _, b in a if role == "after"],
            tip=int(a[-1][2]),
            at=a[0][1],
            next=a[1][1],
        )
    emit(P / "linked-locations.csv", csv_text(links), write)
    external = read(P / "linked-sources.csv")
    assert len({v["url"] for v in external}) == len(external) == 8
    for e in external:
        k = int(e["n"])
        assert e["url"].startswith(result[k]["url"] + "#")
        d = datetime.fromisoformat(e["utc"]).replace(tzinfo=timezone.utc)
        assert d.timestamp() < result[k]["at"] < result[k]["next"]
        assert e["status"] in ("lead", "contrary", "context") and len(e["point"]) > 40
    assert {int(v["n"]) for v in external if v["status"] == "lead"} == set(result)
    emit(P / "linked-evidence.json", encode(result), write)
    print(result)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    audit(p.parse_args().write)
