"""Line choices of a researcher who has already read the historical outcomes."""

import argparse
import re
from collections import Counter, defaultdict
from pathlib import Path

if __package__:
    from .renew_terms import timeline, zip_checked
    from .upkeep_frame import P, read, sha, tsv
else:
    from renew_terms import timeline, zip_checked
    from upkeep_frame import P, read, sha, tsv


def jobs():
    plans = defaultdict(dict)
    for n, a, b, step, why in tsv("renew.tsv"):
        assert why.endswith(".") and (step in ("retire", "open") or int(step) > 0)
        assert int(a) <= int(b) and (step == "open" or a == b)
        for j in range(int(a), int(b) + 1):
            assert j not in plans[int(n)]
            plans[int(n)][j] = step
    assert len(plans) == 15
    controls = read(P / "upkeep-review.csv")
    for (t, d, seq), r in zip_checked(list(timeline()), controls):
        assert t["n"] == int(r["n"])
        chosen = plans.pop(t["n"], {})
        assert bool(chosen) == bool(int(r["drift"]))
        assert not chosen or r["status"] == "confirmed"
        assert set(chosen) <= {v["index"] for v in seq if v["drift"]}
        for v in seq:
            x = chosen.get(v["index"])
            assert (x == "retire") == bool(v["action"] == "!" and v["drift"])
            assert not (x and x.isdigit() and v["action"] in ("!", "^"))
        yield t, d, seq, chosen, r
    assert not plans


def positions(docs, line):
    target = docs[0][line - 1]
    assert docs[0].count(target) == 1
    return target


def simulate(t, d, seq, chosen, tests, private):
    data = read(private / "questions/channels/renew" / (str(t["n"]) + ".jsonl"))
    assert len(data) == len(d["events"]) + 1
    line = t["line"]
    target = positions(data, line)
    assert sha(target) == t["digest"]
    result = []
    for v in seq:
        j = v["index"]
        if not j:
            continue
        doc = data[j]
        assert tests["events"][j - 1]["text"] == sha("\n".join(doc))
        assert (doc.count(target) != 1) == (j in chosen), (t["n"], j)
        if j in chosen:
            op = chosen[j]
            if op.isdigit():
                target = doc[int(op) - 1]
                assert doc.count(target) == 1 and target.strip()
            result.append(
                dict(index=j, step=op, at=v["pos"], digest=sha(target) if op.isdigit() else "")
            )
    return result


def make(private=None):
    tests = read(P / "renew-terms.jsonl")
    for (t, d, seq, chosen, r), z in zip_checked(list(jobs()), tests):
        if not chosen:
            continue
        assert z["n"] == t["n"]
        ops = simulate(t, d, seq, chosen, z, private)
        yield dict(n=t["n"], steps=ops)


def validate():
    ledger = iter(read(P / "renew-plan.jsonl"))
    for t, d, seq, chosen, r in jobs():
        rows = {}
        if chosen:
            planned = next(ledger)
            assert t["n"] == planned["n"] and len(planned["steps"]) == len(chosen)
            for x in planned["steps"]:
                assert x["step"] == chosen[x["index"]] and x["index"] not in rows
                assert x["at"] == d["events"][x["index"] - 1]["pos"]
                if x["step"].isdigit():
                    assert re.fullmatch("[a-f0-9]{64}", x["digest"])
                else:
                    assert x["digest"] == ""
                rows[x["index"]] = x
        yield t, d, seq, rows, r
    assert not list(ledger)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--private", type=Path)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    if a.private:
        result = list(make(a.private))
        if a.write:
            from paper_lab.score import lines

            lines(P / "renew-plan.jsonl", result)
        assert result == read(P / "renew-plan.jsonl")
    else:
        assert not a.write
    print(
        Counter(
            "renew" if x["step"].isdigit() else x["step"]
            for t, d, seq, rows, r in validate()
            for x in rows.values()
        )
    )
