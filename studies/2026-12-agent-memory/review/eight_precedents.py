"""Trace the informed queries back to the exhaustive remaining set."""

import re
from collections import Counter

if __package__:
    from .citation_frame import PAPER, histories
    from .verify import records, rows
else:
    from citation_frame import PAPER, histories
    from verify import records, rows


def examine():
    projects = {r["project"]: {q[0]: i for i, q in enumerate(r["events"])} for r in histories()}
    left = {
        (r["earlier"], r["later"]) for r in rows("removed-lines") if r["gap"] == r["left"] == "1"
    }
    assert len(left) == 8
    full = records("eight-queries")
    receipts = records("eight-sites")
    assert len(full) == len(receipts) == 8
    plan = (PAPER / "eight-precedents.md").read_text()
    for r, t in zip(full, receipts):
        a, b = r["earlier"], r["later"]
        left.remove((a, b))
        assert (
            a[:7]
            + " | "
            + b[:7]
            + " | "
            + " and ".join(chr(96) + w + chr(96) for w in r["terms"])
            + " |"
            in plan
        )
        pos = projects[r["project"]]
        assert t["before"] == r["before"] and pos[t["before"]] + 1 == pos[b]
        order = [pos[k] for k in r["matches"]]
        assert order == sorted(set(order), reverse=True) and max(order) < pos[b]
        assert r["position"] == r["matches"].index(a) + 1
        assert len(r["terms"]) == len(r["present"]) == 2 and len(t["why"]) >= 80
        for s in t["points"]:
            assert re.fullmatch("[a-f0-9]{40}", s["blob"]) and re.fullmatch(
                "[a-f0-9]{64}", s["span"]
            )
            assert (
                1 <= s["first"] <= s["last"]
                and ".." not in s["path"]
                and not s["path"].startswith("/")
            )
    assert not left
    assert Counter(v["position"] for v in full) == {1: 7, 3: 1}
    assert Counter(sum(v["present"]) for v in full) == {0: 2, 1: 4, 2: 2}
    assert Counter(v["code"] for v in receipts) == {"D": 5, "P": 2, "C": 1}
    assert [len(q["matches"]) for q in full] == [2, 9, 3, 3, 1, 4, 2, 1]
    return sum(len(t["points"]) for t in receipts)


if __name__ == "__main__":
    print("Eight informed message searches and", examine(), "parent sites")
