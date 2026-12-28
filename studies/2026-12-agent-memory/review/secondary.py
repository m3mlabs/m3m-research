"""Estimate selection sensitivity to the branch half of a Git merge."""

import argparse
import json
import re
from collections import Counter

if __package__:
    from .citation_frame import histories, sha
    from .cited_claims import marks
    from .lasting import complete
    from .verify import records
else:
    from citation_frame import histories, sha
    from cited_claims import marks
    from lasting import complete
    from verify import records


def plan():
    p = complete()
    main = {
        r["project"]: {
            q[0]: (q[1], r["events"][i - 1][0] if i else None) for i, q in enumerate(r["events"])
        }
        for r in histories()
    }
    index = records("secondary-parents")
    forks = {t["head"]: t["parents"] for t in index}
    hashes = {
        (r[side], r["project"]): r[b]
        for side, b in (("earlier", "old_body"), ("later", "new_body"))
        for r in p
    }
    assert {(t["head"], t["project"]) for t in index} == set(hashes)
    assert len(forks) == len(index) == 2140
    for d in index:
        h = d["head"]
        parents = forks[h]
        assert (parents[0] if parents else None) == main[d["project"]][h][1]
        assert all(re.fullmatch("[0-9a-f]{40}", t) for t in parents)
    merged = {h for h, parents in forks.items() if len(parents) > 1}
    a = [r for r in p if r["earlier"] in merged or r["later"] in merged]
    assert Counter(
        (r["grade"][0] == "B", r["earlier"] in merged, r["later"] in merged) for r in a
    ) == {
        (False, True, True): 5,
        (False, True, False): 25,
        (False, False, True): 3,
        (True, True, True): 3,
        (True, True, False): 4,
        (True, False, True): 3,
    }
    cards = records("secondary-branches")
    ix = {r["head"]: r for r in cards}
    assert ix.keys() == {r[k] for r in a for k in ("earlier", "later")}
    assert len(ix) == len(cards) == 85
    assert sum(len(r["nodes"]) - 1 for r in cards) == 246
    for h, r in ix.items():
        seq = r["nodes"]
        assert r["size"] < 16000 and seq[0]["head"] == h
        assert seq[0]["message"] == hashes[h, r["project"]]
        assert seq[0]["date"] == main[r["project"]][h][0]
        assert all(t["date"] <= seq[0]["date"] for t in seq)
        assert len({t["head"] for t in seq}) == len(seq)
        assert (len(seq) > 1) == (h in merged)
        assert sum(t["size"] for t in seq) + 2 * (len(seq) - 1) == r["size"]
        for j, t in enumerate(seq):
            assert t["first"] == (seq[j - 1]["last"] + 2 if j else 1)
            assert t["first"] <= t["last"]
            for k in ("message", "redacted"):
                assert re.fullmatch("[a-f0-9]{64}", t[k])
    src = sorted({r["earlier"] for r in a} & merged, key=lambda h: sha("behind|" + h))
    assert len(src) == 37
    return p, src, ix


def supplement():
    p, src, ix = plan()
    reads = dict(zip(src, marks("behind", "RGEU", len(src))))
    new = []
    priority = "RGEU"
    for r in p:
        d = r.copy()
        here = r["earlier"]
        o = r["origin_code"]
        d.update(
            merged=here in reads,
            add=False,
            merged_later=r["later"] in ix and len(ix[r["later"]]["nodes"]) > 1,
            selected=r["origin_note"],
            kind=o,
            line=r["origin_line"],
        )
        if here in reads:
            seen = reads[here]
            d.update(seen)
            line = seen["behind_line"]
            assert any(t["first"] <= line <= t["last"] for t in ix[here]["nodes"])
            k = seen["behind_code"]
            if priority.index(k) < priority.index(o) and line > ix[here]["nodes"][0]["last"]:
                d.update(add=True, selected=seen["behind_note"], kind=k, line=line)
        new.append(d)
    wanted = sorted(
        [d for d in new if (d["merged_later"] or d["add"]) and d["kind"] in "RG"],
        key=lambda r: sha("beside|" + r["later"]),
    )
    return new, wanted


def examine():
    data, wanted = supplement()
    marks2 = marks("beside", "SQLU", len(wanted))
    cards = {r["head"]: r for r in records("secondary-branches")}
    for r, a in zip(wanted, marks2):
        r.update(a)
        assert any(t["first"] <= a["beside_line"] <= t["last"] for t in cards[r["later"]]["nodes"])
    for d in data:
        d["status"] = d.get("beside_code", d["fate_code"])
    out = {}
    for name, group in (("engineering", "FCK"), ("rollback", "B")):
        p = [r for r in data if r["grade"][0] in group]
        q = [r for r in p if r["merged"] or r["merged_later"]]
        out[name] = dict(
            cases=len(p),
            changed=len(q),
            new_points=sum(r["add"] for r in q),
            old=Counter(r["fate_code"] for r in p),
            new=Counter(r["status"] for r in p),
            shifts=Counter(r["origin_code"] + r["kind"] for r in q),
            movement=Counter(r["fate_code"] + r["status"] for r in q),
            ceiling=sum(r["merged"] or r["merged_later"] or r["fate_code"] in "SQ" for r in p),
        )
    return [d for d in data if d["merged"] or d["merged_later"]], out


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    a = parser.parse_args()
    sample, report = examine()
    emit_table("secondary", sample, a.write)
    check("secondary.json", json.dumps(report, indent=2, sort_keys=True) + "\n", a.write)
    print("Secondary parents", report)
