"""Check word lists, line counts, event filters and disclosure schedules."""

import argparse
import json
import re

if __package__:
    from .portfolios import emit, encode
    from .prediction import csv_text
    from .upkeep_calendar import validate
    from .upkeep_frame import P, read, sha
else:
    from portfolios import emit, encode
    from prediction import csv_text
    from upkeep_calendar import validate
    from upkeep_frame import P, read, sha


def terms_for(reason, terms):
    s, ending = reason.rsplit(" Original decision in ", 1)
    assert re.fullmatch("[0-9a-f]{40}[.]", ending)
    return [terms, sorted(set(re.findall(r"[a-zA-Z_][a-zA-Z_0-9]{4,}", s.lower())))]


CALENDAR = {"days30": 30 * 86400, "days90": 90 * 86400, "edits5": 5, "edits20": 20}
CUES = ("terms", "words")
RULES = (
    "file",
    "literal",
    "near",
    "drift",
    "fresh",
    *CALENDAR,
    *CUES,
    *("repeat_" + k for k in CUES),
    *("literal_" + k for k in CUES),
)


def timeline():
    records = iter(read(P / "upkeep-events.csv"))
    for (t, statement, terms, d), tests in zip_checked(
        list(validate()), read(P / "renew-terms.jsonl")
    ):
        assert tests["n"] == t["n"] and tests["words"] == terms_for(statement, terms)
        hits = {}
        for j, (v, z) in enumerate(zip_checked(d["events"], tests["events"]), 1):
            assert z["rev"] == v["rev"] and z["pos"] == v["pos"]
            assert re.fullmatch("[a-f0-9]{64}", z["text"]) and z["lines"] >= max(v["after"] + [0])
            if not v["new"]:
                assert z["lines"] == 0 and z["text"] == sha("")
            for k, m in zip_checked(tests["words"], z["matched"]):
                assert m == sorted(set(m)) and all(0 <= i < len(k) for i in m)
                assert not m or v["changed"]
            hits[v["pos"]] = j, z["matched"]
        last = {}
        seq = []
        ended = False
        for v in sorted(d["events"] + d["outside"], key=lambda v: v["pos"]):
            r = next(records)
            assert int(r["n"]) == t["n"] and v["rev"] == r["revision"] and int(r["pos"]) == v["pos"]
            if ended:
                continue
            ended = r["action"] == "!"
            j, m = hits.get(v["pos"], (None, [[], []]))
            q = {k: int(r[k]) for k in RULES[:5]}
            assert bool(q["file"]) == (j is not None)
            for k, threshold in CALENDAR.items():
                if q["drift"]:
                    clock = v["at"] if k.startswith("days") else j
                    now = q["fresh"] or (k in last and clock - last[k] >= threshold)
                    if now:
                        last[k] = clock
                    q[k] = int(now)
                else:
                    q[k] = 0
            for name, keys in zip_checked(CUES, m):
                q[name] = int(bool(keys))
                q["repeat_" + name] = int(bool(q["fresh"] or (q["drift"] and keys)))
                q["literal_" + name] = int(bool(q["literal"] or keys))
            seq.append(
                dict(n=t["n"], pos=v["pos"], index=j or 0, kind=r["kind"], action=r["action"], **q)
            )
        yield t, d, seq
    assert not list(records)


def zip_checked(a, b):
    assert len(a) == len(b)
    return zip(a, b)


def metrics(rows, k):
    chosen = [v for v in rows if v[k]]
    return dict(
        displays=len(chosen),
        records=len(set(v["n"] for v in chosen)),
        amends=[v["n"] for v in chosen if v["action"] == "!"],
        violates=[[v["n"], v["pos"]] for v in chosen if v["action"] == "^"],
        returns=sum(bool(v["kind"]) for v in chosen),
        others=sum(bool(v["kind"]) and v["action"] not in ("!", "^") for v in chosen),
    )


def build(write):
    rows = [v for t, d, seq in timeline() for v in seq]
    results = {k: metrics(rows, k) for k in RULES}
    control = json.loads((P / "upkeep-results.json").read_text(encoding="utf-8"))["all"]
    for k in RULES[:5]:
        assert results[k]["displays"] == control[k]["through"]
        assert len(results[k]["amends"]) == control[k]["hit"]
    assert sum(v["action"] == "!" for v in rows) == 7
    for k, x in results.items():
        print(k, x["displays"], x["amends"], len(x["violates"]), x["returns"])
    emit(P / "renew-screens.csv", csv_text(rows), write)
    emit(P / "renew-screens.json", encode(results), write)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    build(p.parse_args().write)
