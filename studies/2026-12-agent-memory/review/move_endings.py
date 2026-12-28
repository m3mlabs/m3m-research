"""Describe the four differences between literal line loss and a new review after confirmation."""

import argparse
import json
import re
from collections import Counter, defaultdict

if __package__:
    from .move_results import check, rows, table, validate
else:
    from move_results import check, rows, table, validate

KINDS = {"none", "crlf", "lf"}


def report():
    selected = validate()
    scanned = rows("moves-content")
    alerts = rows("moves-review")
    assert len(selected) == len(scanned) == len(alerts)
    sizes = {}
    mismatches = []
    for item, s, d in zip(selected, scanned, alerts):
        k = item["uid"]
        p = item["site"]
        assert s["uid"] == d["uid"] == k and s["digest"] == p["digest"]
        assert re.fullmatch("[a-f0-9]{64}", s["text"]) and s["kind"] in KINDS
        if s["kind"] == "none":
            assert s["text"] == s["digest"]
        a = s["before"]
        assert a == sorted(set(a)) and p["at"] in a and min(a) > 0
        b = s["after"]
        assert [j for j, _ in b] == sorted({j for j, _ in b})
        assert all(j > 0 and end in KINDS for j, end in b)
        assert sum(end == s["kind"] for _, end in b) == p["later"]
        sizes[k] = len(b)
        if d.get("action") == "confirm":
            active = d["act"]
            fresh = active["review"] is not None and active["before"] is None
            if bool(p["later"]) == fresh:
                mismatches.append(
                    dict(
                        uid=k,
                        project=item["project"],
                        move=item["move"],
                        later=item["later"],
                        line=p["at"],
                        kind=s["kind"],
                        after=b,
                        status=active["review"],
                        prior=d["leave"]["review"],
                    )
                )
    out = defaultdict(Counter)
    for r in table():
        n = sizes[r["uid"]]
        state = "missing" if not n else "unique" if n == 1 else "several"
        tally = out[r["panel"]]
        tally[state] += 1
        tally["ending_only"] += int(bool(n) and r["lost"])
        if r["confirmed"]:
            tally["confirmed_" + state] += 1
            tally["new_" + state] += r["act_fresh"]
            tally["new_visible_" + state] += int(r["review_change"] > 0 and r["act_fresh"])
    return dict(panels=out, mismatches=mismatches)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    result = report()
    check("moves-endings.json", json.dumps(result, sort_keys=True, indent=2) + "\n", a.write)
    print(result["panels"])
